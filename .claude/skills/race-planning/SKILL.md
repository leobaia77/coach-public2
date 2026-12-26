---
name: race-planning
description: "Race pacing and fuelling plans with the bikeplan tool: optimizer, goal-time solver, CdA calibration, plan-vs-actual."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## APPENDIX J — Race Planning (`bikeplan` tool)

Forward race planning (Best Bike Split-style), for Phase 2 racing. Tool lives at `~/Claude-coach/bikeplan/` (dependency-free Python). Use it whenever the athlete names a target race + has a course file, or wants a pacing/fueling plan for an event.

**Run:**
```bash
python3 -m bikeplan.plan --gpx <course.gpx> --ftp <FTP> --weight-lb <bw> \
    --target-if <0.72–0.85> --temp <°C> [--cda 0.32 --crr 0.004 --headwind <m/s> --elevation <m>] \
    --out reports/<YYYY-MM-DD>_<race>_plan.html --title "<Race>"
```
Outputs an HTML report (power plan, predicted time, NP/IF/TSS/kJ, climb-by-climb targets, fueling) **and** a `<...>_garmin.json`. Pull FTP from wiki §4 (Garmin), body weight from latest scale/DEXA. Pick `--target-if` by event length: ~0.85 for <1h, ~0.80 for ~2h, ~0.72–0.75 for long/century. CdA default 0.32 (hoods); use ~0.24 only if he's confirmed on aero bars.

**Then (consent-gated per §6):** push the `_garmin.json` power targets to his Edge via `manage_workouts` upload+schedule, and drop the fueling block into the race-day calendar event (Appendix C format). The fueling plan already applies sodium before and during — keep it.

**Pacing = TRUE optimizer (default).** `--strategy optimized` (default) runs a W'bal dynamic program (Skiba critical-power model): minimizes time, rides climbs/headwinds harder + descents easier, spends the anaerobic reserve W' optimally and never exhausts it (Sundström-style DP; rigorous form of Gordon 2005 / variational approach). `--target-if`×FTP = the sustainable anchor (CP); `--w-prime` = surge reserve (default 20 kJ); `--cp` overrides. Grade-banded heuristic still available via `--strategy heuristic`. Saves ~3% vs constant on hilly courses (matches literature).

**Goal-time solver:** `--goal-time H:MM:SS` inverse-solves the sustainable power (CP/IF) needed to hit a finish time (bisects the optimizer), then builds the plan to it — use it for cutoff/target-time races. `bikeplan.goaltime.solve_for_time(course, rider, rho, goal_s)` is the library entry.

**CdA calibration (do this before trusting predicted time):** pull a steady ride's per-sample streams (dt, speed, power, elevation) from Garmin/Strava and run `bikeplan.cda.estimate_cda(...)` → a real CdA to feed `--cda`. Cleanest on a sustained steady effort; coasting/braking biases it.

**Ride analysis vs a plan** (`bikeplan.analyze`): `gradient_distribution` (%time/power/speed by grade band — also rendered in every report), `mean_max_power` (power-duration curve from a power stream), `plan_vs_actual(plan_segments, actual_stream)` (aligns a committed plan to the executed ride by gradient band → per-band + total deltas + first/second-half **fade %**; use it post-race to check whether he held pacing or blew the early climbs — early overpacing).

**Report sections:** KPI grid · optimizer card · **race-day cheat sheet** (glanceable per-climb power) · climb-by-climb table · **gradient distribution** · fueling · sampled segments.

**Still honest limits** (see bikeplan/README): only as good as inputs (CdA/Crr/W'/CP are estimates — calibrate CdA vs a real ride, now supported); single scalar `--headwind` (no direction-vs-heading); `plan_vs_actual` aligns by gradient band, not per-second GPS. Predicted time is a model, not a guarantee.

**Status:** Tier 1 + Tier 2 complete (optimizer, goal-time, CdA estimation, gradient distribution, mean-max curve, plan-vs-actual, cheat sheet). Tier 3 not being built (per the athlete). See the plan addendum in `~/.claude/plans/`.
