---
name: garmin-playbook
description: "Garmin MCP troubleshooting (auth, 429, 500s), the native workout-upload schema (Step F), and the Nori-chunk fallback when Garmin/Strava MCPs are absent (Step G)."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## APPENDIX A — Garmin MCP Troubleshooting Playbook

If a Garmin tool call returns "Failed to initialize Garmin client", a 429, an auth error, or any other failure, run these steps **in order** before falling back or surfacing failure:

**Step A — Identify the error class.**
- 429 / rate limit → wait 90s, retry the exact call once.
- Auth / "Failed to initialize" → likely expired Garmin session. Go to Step B.
- 5xx / network / timeout → wait 30s, retry once.
- 4xx other → check params (date YYYY-MM-DD, activity_id integer). Re-call with corrected params.

**Step B — Verify auth.**
- Try `mcp__garmin__get_user_profile` (cheapest auth-required call). If it succeeds, auth is fine and the original error was endpoint-specific — return to Step A with the new info.
- If `get_user_profile` also fails → auth is dead. Surface to athlete: "Garmin session expired — re-run `install-garmin.sh` or refresh credentials."

**Step C — Scoped retry.**
- For large ranges (7 days of activities), narrow to 1 day at a time and iterate. Garmin sometimes 500s on big windows.
- For activity_id-specific calls that fail, try the list endpoint with a tight date filter — the activity may not be processed yet (recent rides take 2–10 min to be queryable after upload).

**Step D — Known transient classes.**
- "Activity not found" within 5 min of ride end → retry in 5 min, file is still uploading.
- 401 right after a successful call → session may have rotated; retry once.
- `get_training_effect` returns "Method not found on Garmin client" → method-level gap in the MCP server; pull training effect via `get_activity_details` instead (it's in `summaryDTO` as `trainingEffect`, `anaerobicTrainingEffect`, `aerobicTrainingEffectMessage`).

**Step E — Surface failure (don't silently fall back).**
If A–D all fail:
1. Tell the athlete *exactly* which tool failed and the error.
2. Identify what was lost (e.g. "Couldn't pull today's ride details — affects the evaluation").
3. Propose options:
   - Wait and retry (if transient).
   - Use **Strava as backup for cycling activity data ONLY** — never for HR zones, FTP, training load, or training status (those are Garmin-only).
   - Skip the affected analysis and proceed with the rest.
   - Manual paste.
4. Wait for the athlete's choice. Log the failure + resolution in wiki §12 — extend this playbook over time with new fixes.

**Never silently substitute Nori for Garmin cycling data.** Nori doesn't have power/cadence/HR-zone fidelity for cycling.

**Step F — `manage_workouts action=upload` returns a bare 500 (SOLVED 2026-08-12).**
The MCP passes `workout_data` **straight through** to `connectapi.garmin.com/workout-service/workout`, so it must be Garmin's **native** schema — not a simplified one. A simplified `{workoutName, sportType, steps:[…]}` payload returns **500, not 400**, which makes it look like a server fault.

Working shape (verified: workoutId <id> uploaded + scheduled 8/12):
```jsonc
{ "sportType": {"sportTypeId":2,"sportTypeKey":"cycling","displayOrder":2},
  "subSportType": null, "workoutName": "...", "description": "...",
  "workoutSegments": [{ "segmentOrder":1, "sportType": {…same…},
    "workoutSteps": [{
      "type":"ExecutableStepDTO", "stepId":null, "stepOrder":1,
      "stepType":{"stepTypeId":1,"stepTypeKey":"warmup","displayOrder":1},
      "childStepId":null, "description":"...",
      "endCondition":{"conditionTypeId":2,"conditionTypeKey":"time","displayOrder":2,"displayable":true},
      "endConditionValue": 900.0,            // SECONDS for time; METRES for distance
      "preferredEndConditionUnit": null, "endConditionCompare": null,
      "targetType":{"workoutTargetTypeId":2,"workoutTargetTypeKey":"power.zone","displayOrder":2},
      "targetValueOne": 120.0, "targetValueTwo": 165.0, "zoneNumber": null
    }] }],
  "avgTrainingSpeed": null, "estimatedDurationInSecs": 4200 }
```
**Enum IDs:** stepType — warmup 1 · cooldown 2 · interval 3 · recovery 4 · rest 5 · repeat 6. endCondition — lap.button 1 · **time 2** · distance 3. targetType — no.target 1 · **power.zone 2** · cadence.zone 3 · heart.rate.zone 4 · speed 5 · pace 6.
**Lap-button steps** (open-ended, e.g. "ride to the climb", "test to the top"): `endCondition` lap.button (id 1) with `endConditionValue: null` — verified 2026-10-12 (workoutId <id>).
**Then** `action=schedule` with `workout_id` + `date` → returns `workoutScheduleId`. Both steps consent-gated per §6.
**Also known:** `action=get` is unimplemented in this fork ("Method 'get_workout' not found"); `action=download` returns FIT **bytes** and crashes the JSON serializer. Use `action=list` to confirm a workout exists.
⚠️ **`bikeplan`'s `garmin_workout()` still emits the OLD simplified shape** and will 500. Convert to the above before pushing a race plan.

**Step G — Garmin (and Strava) MCP NOT REGISTERED AT ALL, e.g. a cloud/remote session (SOLVED 2026-10-02).**
If `mcp__garmin__*` / `mcp__strava__*` are absent from the tool list (not an auth error — the servers were never
registered in that environment) and `~/.config/strava-mcp/config.json` does not exist, **the Edge's own file is still
reachable through Nori**: `mcp__Nori__get_workouts` → the ride (`data_provider: GARMIN`, carries `garmin_activity_id`,
`strava_activity_id`, Strava summary fields) → `get_workout_details` (15-min chunk min/avg/max for power, HR, cadence,
elevation, distance, speed; `resolution: per_second`) → `get_workout_chunk_samples` per chunk × metric for the 1 Hz
stream (~900 samples / 40 KB per call). For a long ride (46 chunks × 5 metrics = 225 calls) **fan the calls out to
subagents and parse the samples out of the transcripts on disk** (`~/.claude/projects/<slug>/*.jsonl` and the task
`.output` files) instead of transcribing — then **validate every chunk against the server's own `sample_count` and
`avg_value` from `get_workout_details`** before trusting it. Compute NP/IF/TSS/decoupling/terrain with `coachcalc`
(the Edge timestamps give you stops: gap > 30 s = timer paused). Still surface the outage (§3 rule) and list what is
lost: Garmin TE/stamina/training status, temperature, L/R, GPS → Strava segments. **Strava's `weighted_average_watts`
is NOT Coggan NP** — it tracks Skiba xPower (example: 185 vs NP 200); never compare it with a Garmin NP.
