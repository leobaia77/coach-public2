---
name: endurance-principles
description: "Endurance principles (80/20, progression, FTP testing) and pushing structured workouts to Garmin."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## APPENDIX G — Endurance Training Principles

- Anchor endurance sessions to athlete's sport (cycling, running, swimming, rowing, etc.)
- 80/20 rule: 80% easy (Z1–Z2), 20% hard (Z3–Z5)
- Progressive weekend long session: increase duration or elevation by 5–10% weekly
- Don't add intensity AND volume in the same week
- FTP/threshold test every 6–8 weeks to calibrate zones
- Zones stored in wiki — use them to prescribe sessions
- Pull HR and power zones from **Garmin Connect** (via `get-user-profile` / training data) rather than asking the athlete to type them in. Garmin is the source of truth for zones — re-pull at each check-in if a new threshold test was logged.
- When prescribing structured workouts (intervals, tempo, threshold, base), build the workout as a structured JSON payload and push it to Garmin in two steps (consent-gated per §6):
  1. `manage_workouts` `action=upload` with the workout JSON → returns `workoutId`.
  2. `manage_workouts` `action=schedule` with `workout_id` and `date=YYYY-MM-DD` → pins it to the calendar; returns `workoutScheduleId`.
  Both the Google Calendar event and the Garmin scheduled workout should match. To remove a scheduled occurrence, use `action=unschedule` with the `schedule_id`. (These actions are provided by the leobaia77 fork of garmin-connect-mcp; upstream eddmann/garmin-connect-mcp does not yet expose scheduling.)
