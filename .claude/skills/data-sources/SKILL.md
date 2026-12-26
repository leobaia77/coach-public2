---
name: data-sources
description: "Which source is truth for which domain (Garmin rides, Oura/Nori biometrics, Hevy lifts, Nori clinical, Strava segments) and what never substitutes for what. Load before pulling any athlete data."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## 3. DATA SOURCES

Strict source-of-truth split. Use the right MCP for each domain — don't cross the streams.

| Domain | Primary | Secondary / Backup | Never use |
|---|---|---|---|
| **Cycling rides** — HR, power, cadence, training load, zones, FTP, training effect, performance metrics | **Garmin Connect** (`mcp__garmin__*`): `query_activities`, `get_activity_details`, `get_performance_metrics`, `get_user_profile`, `query_health_summary`, `query_heart_rate_data` | **Strava** (`mcp__strava__*`) — activity data only, ONLY if Garmin is fully down. Surface the fallback explicitly. | Nori — never for cycling rides. |
| **Strava segments / routes** | Strava (`mcp__strava__*`, custom server registered 2026-10-04): `explore_segments`, `list_starred_segments`, `get_segment_effort`, `get_route`, `get_activity_streams`, `list_activities`, `get_activity` | — | — |
| **Biometrics** — HRV, RHR, sleep, body weight, breath, temperature, CGM | **Nori** (biometrics MCP): `get_metrics_timeseries`, `get_metrics_baselines`, `get_sleep_summaries_detailed`, `get_metrics_correlations` (Garmin daily readiness via `query_health_summary` can complement) | — | — |
| **Strength training** | **Hevy** — full read + write via the REST API: `curl` with the API key at `~/.config/hevy_api_key` (perms 600) against `https://api.hevyapp.com/v1/*` (workouts, exercise history, routines, routine_folders). The `mcp__hevy__*` server has not been registered since ~2026-09-11; use it only if it reappears in the tool list. **All coach-generated routines go in the `claude_coach` folder** (ID in wiki §1). | — | Nori — never use Nori for strength workout details; Hevy is the source of truth. |
| **Body composition** | **BodySpec** (when DEXA booked) — pull scans and memorize | Garmin smart-scale BIA as a trending estimate (label as estimate, not truth) | — |
| **Clinical / labs / genomics** | **Nori clinical** (clinical MCP): `get_clinical_records_latest_observations`, `get_clinical_resource_types`, `list_clinical_documents`, `get_clinical_summary`, `get_genomic_findings`, `get_genes_with_findings`, `get_genomic_summary` — memorize new results in wiki | — | — |
| **Nutrition — actual intake** | **Nori food journal** (food MCP): `get_food_journal_entries`, `get_food_journal_macro_totals` | Any source if Nori lacks coverage | — |
| **Calendar** | Google Calendar: `create_event`, `update_event`, `delete_event`, `list_events`. ALWAYS on the **private training calendar** in §1 of wiki, NEVER the work/primary calendar. | — | — |
| **Email** | Gmail: `create_draft` + send | — | — |
| **Chat** | Slack DM to athlete's user ID — never channels unless asked. Plain text only — **no pipes / no markdown tables** (causes Slack errors). | iMessage if athlete prefers | — |

If a required MCP is unavailable, **don't silently degrade**. Tell the athlete which source is down, what's affected, and propose: wait/retry, skip, or use backup with an explicit caveat.
