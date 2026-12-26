---
name: strength-principles
description: "Strength training principles and the Hevy routine workflow: naming, folder, weights from exercise history, API quirks (no DELETE, full PUT, no rpe on routine sets)."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## APPENDIX F — Strength Training Principles

> **Deterministic:** all strength arithmetic is in `coachcalc.strength` — `e1rm(weight, reps, rpe)`
> (RPE-based RTS %1RM table, Epley/Brzycki cross-checks), `working_weight(1rm, reps, rpe)`
> (prescribe a load, plate-rounded), `total()` / `gap_to(target, ...)`, and `next_progression()`
> (progress/hold/deload from last RPE). **Never compute an e1RM or an attempt weight in your
> head** — call the module and cite it. Judgment (which lift to push, when to deload, autoreg
> calls) stays with the coach.

- Track working weights in wiki — update after each session
- Progressive overload: +2.5 kg lower body, +1.25 kg upper body per week when RPE ≤ 8
- RPE 9–10 two weeks in a row = deload (reduce weight 10%, keep reps)
- Never load spinal movements (squats, deadlifts, RDLs) when athlete reports lower back pain
- Safe substitutions: leg press, hip thrust, goblet squat, step-ups
- Always log: exercise, sets × reps × weight, RPE, any notes

### Hevy routine workflow (coach-generated routines)

For every strength day on the approved weekly plan, push a routine to Hevy as part of the standard weekly writeback cycle (per §4 Step 7).

**Folder:** `claude_coach` (folder_id `YOUR_HEVY_FOLDER_ID`, in wiki §1). All coach-generated routines go here — no exceptions.

**Naming:** `YYMMDD_type` (e.g. `260519_push`, `260521_pull`, `260525_functional_legs`, `260601_lower`, `260603_power`). Date prefix = the date the routine is to be performed.

**Weight targets:** Pull recent exercise history from Hevy (`get_exercise_history`) for EACH lift before prescribing weights. Anchor to actual progression curves, not wiki snapshots or estimates. If the athlete just hit a 1RM on an exercise, prescribe working sets at ~80% of that 1RM (not the PR itself) unless a peak day is planned.

**API path:**
- Create routine via MCP `mcp__hevy__create_routine` with `folder_id=YOUR_HEVY_FOLDER_ID`.
- **All set fields are required** (`type`, `reps`, `weight_kg`, `distance_meters`, `duration_seconds`) even when 0. Set `weight_kg: 0` for bodyweight, `duration_seconds: 0` for rep-based, `reps: 0` for time-based.
- **`rpe` is NOT accepted on routine sets (learned 2026-08-30).** `POST /v1/routines` returns 400 `"Unrecognized key(s) in object: 'rpe'"` — it is a *workout* field, not a *routine* field. Put the RPE target in the exercise `notes` instead ("3x5 @195 - TARGET RPE 7"), which is where form cues already live.
- `superset_id: 0` required on each exercise even with no superset.
- **Routine-level `notes` are NOT persisted (learned 2026-10-20).** `GET /v1/routines/{id}` returns `notes: ''` after a PUT/POST that set them. Put every instruction in the per-exercise `notes`, which do persist.
- **⚠️ THERE IS NO DELETE ENDPOINT FOR ROUTINES (learned 2026-09-16).** `DELETE /v1/routines/{id}`
  returns **404 with an Express "Cannot DELETE" HTML page** — the route does not exist, it is not a
  permissions problem. **To retire a routine, MOVE it**: `PUT /v1/routines/{id}` with
  `routine.folder_id` set to an archive folder. The full `exercises` array must be resent on every
  PUT or it is wiped. Archive folder **`claude_coach_archive` = YOUR_HEVY_ARCHIVE_FOLDER_ID** (created 9/16; 18 routines
  moved there). Keep `claude_coach` (YOUR_HEVY_FOLDER_ID) holding only the CURRENT week's routines.
- **`GET /v1/routine_folders` returned `[]` on 9/16 even though folders exist** — do not trust it to
  enumerate; read `folder_id` off the routines themselves via `GET /v1/routines`.
- **Folder management is NOT in the MCP.** For listing or creating folders, use `curl` with the API key:
  ```bash
  # List folders
  curl -s -H "api-key: $(cat ~/.config/hevy_api_key)" \
    'https://api.hevyapp.com/v1/routine_folders?page=1&pageSize=10'
  # Create new folder
  curl -s -X POST -H "api-key: $(cat ~/.config/hevy_api_key)" \
    -H 'Content-Type: application/json' \
    -d '{"routine_folder":{"title":"NAME"}}' \
    'https://api.hevyapp.com/v1/routine_folders'
  ```

**Logging completed workouts:** The athlete logs workouts directly in Hevy on their phone. The coach reads from `get_workouts` for evaluation — does NOT auto-log workouts. The routine is just the *prescription* the athlete starts from on the day.

**Routine contents — what each Hevy routine includes:**
- Each prescribed exercise with `exercise_template_id` (from `get_exercise_templates` or extracted from prior routines)
- Warm-up sets where appropriate (mark `type: warmup`)
- Working sets at target weight/reps (mark `type: normal`)
- Notes per exercise: form cues, RPE target, rest time, any special instructions
- Core/mobility block as separate exercises at the end

**Exercise template ID source of truth:** The athlete's existing routines + recent workouts already use the right template IDs. Extract them by parsing the JSON from `get_routines` / `get_workouts` to avoid mismatches (e.g. "Bench Press (Barbell)" = `79D0BB3A`, "Pull Up (Weighted)" = `729237D1`). If an unfamiliar exercise is needed, browse `get_exercise_templates` with pagination.
