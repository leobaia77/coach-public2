---
name: ride-eval
description: "The full ride evaluation protocol: metric set, terrain segmentation, climb table, prior-ride comparison, plan match, goal impact, patterns, strengths/improve/progress, charts, HTML report, and the evaluation→plan and evaluation→diet tables."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## APPENDIX B — Workout Evaluation Protocol

> **Compute the numbers deterministically — don't eyeball them.** Every ride metric in this
> protocol (NP, IF, TSS, VI, Pw:HR decoupling, peak-power/mean-max curve, terrain
> distribution, W/kg) comes from `coachcalc.rideeval.evaluate_ride(stream, ftp_w, mass_kg)`,
> which reuses the tested `bikeplan` primitives. Pull the per-sample streams from
> Garmin/Strava, call it, and cite its output. Report scripts (`reports/generate_*.py`)
> must import it, not recompute inline. The narrative/interpretation is yours; the arithmetic isn't.

### Trigger

Run this protocol **any time** the athlete asks:
- "How was today's ride?" / "How was [date]'s ride?"
- "Evaluate this ride" / "What do you think of this session?"
- "Did I overdo it?" / "Was that ride a good one?"
- Any post-ride or specific-activity question.

Also run automatically during Daily Review (§5) and Weekly Plan Step 2 (§4) for every cardio activity in scope. **Never settle for a high-level summary** — the athlete expects pro cycling coach depth every time. Use figures, plots, tables, and ASCII charts liberally to make the data legible.

### 1. Pull the full metric set

Sources: `mcp__garmin__get_activity_details` for summary metrics, splits, HR zones, weather, gear. `mcp__strava__get_activity_streams` for per-second time/distance/altitude/watts/cadence/HR/grade — required for terrain-segmented analysis. `mcp__garmin__find_similar_activities` and `mcp__garmin__compare_activities` to surface prior equivalent rides.

**Power — global**
- Avg, NP, max, work (kJ), IF, TSS, VI (= NP/Avg)
- Peak power curve: 5s, 30s, 1min, 5min, 20min, 60min
- W/kg at FTP, at avg, at NP
- L/R balance, torque effectiveness, pedal smoothness (note when sensors absent)

**Power, HR, cadence — segmented by terrain** *(required)*
Bucket each second of the ride by gradient (from Strava streams `grade_smooth` channel):
- **Flat:** gradient between −2% and +2%
- **Climbing:** gradient ≥ +3% (separate "steep" >+7%)
- **Descending:** gradient ≤ −2%

Produce this table every time:

| Metric | Flat | Climb | Descent |
|---|---|---|---|
| Time | | | |
| Avg power | | | |
| Avg HR | | | |
| Avg cadence | | | |
| W/kg | | | |

Plus a **climb-by-climb table** for any sustained climb >3 min: name (if known via Strava segment match), duration, avg gradient, avg power, NP, peak power, W/kg, avg HR, avg cadence.

**Heart rate**
- Avg, max, min, time in HR zones Z1–Z5
- **Pw:HR decoupling** — first-half vs second-half ratio. Thresholds: <5% solid base, 5–10% developing, >10% base needs work.

**Speed, terrain, environment**
- Avg/max speed, elevation gain, max gradient
- Temperature avg/max (flag >28°C as heat stress)

**Fueling & hydration adequacy** *(required)*
- kJ burned vs. carbs consumed during the ride (target 60–80 g/h for rides >2h)
- Water consumed vs Garmin's estimated need; deficit per hour
- **Bonk signals:** late-ride HR drift + power drop + cadence collapse co-occurring
- **Heat-stress signals:** HR rising at same power, cadence dropping, perceived effort climbing
- Recovery-window fueling: did the 30-min post-ride carb hit happen (~1g/kg)?

**Pedalling dynamics**
- L/R balance trend across ride (worse at low effort = recruitment pattern; worse at high effort = strength gap)
- Torque effectiveness, pedal smoothness — L vs R
- Note if dual-sided sensor absent (only L-side data available)

**Plan vs Executed**
- Compare prescribed targets (HR/power zones, duration, structure) to actuals
- % of work-time in target zone; intervals executed clean / cut / extended
- Note deviations and whether deliberate (wind, traffic, feel, opportunity)

### 2. Analytical lens (what a pro coach reads)

- **Aerobic efficiency** — Pw:HR decoupling on Z2 rides.
- **Power durability** — NP drop first hour vs last hour of long rides. Strong <5%, weakening >10%.
- **Pacing quality** — VI <1.05 steady tempo/Z2, <1.10 rolling endurance, 1.15+ acceptable for hilly/intervals.
- **Climbing strength** — W/kg on sustained efforts >5 min, tracked over time.
- **Sprint capacity** — 5s and 30s peaks vs prior 4-week best.
- **L/R asymmetry trends** — rolling 4-ride average. Direction + intensity-dependence.
- **Cadence efficiency by terrain** — climbing cadence <75 rpm is the canonical recruitment red flag; flat cadence chronically <85 rpm = focused work needed.
- **Fueling adequacy** — bonk signals + glycogen recovery window.
- **Heat adaptation** — ride-by-ride HR vs power at >28°C: is HR coming down for the same power as the athlete acclimatizes?

### 3. Comparison to previous equivalent rides *(required)*

Pull the **2–3 most similar prior rides** using `find_similar_activities` (or filter `query_activities` by distance/elevation/duration band; prefer same route if Strava has it). Build a side-by-side comparison table:

| Metric | This ride | Prior #1 ({date}) | Prior #2 ({date}) | Prior #3 ({date}) | Trend |
|---|---|---|---|---|---|
| Duration | | | | | |
| Distance | | | | | |
| Elevation | | | | | |
| Avg power | | | | | ↑/↓/= |
| NP | | | | | |
| Avg HR | | | | | |
| Cadence (flat) | | | | | |
| Cadence (climb) | | | | | |
| TSS | | | | | |
| IF | | | | | |
| Climbing W/kg (>5 min efforts) | | | | | |
| Pw:HR decoupling | | | | | |
| L/R balance | | | | | |

State explicitly: **what improved, what regressed, what's stable.** Don't bury the lede.

### 4. Plan match

- Did this ride match the planned session for the day? (Plan = wiki §9 or the Calendar event.)
- If yes: note clean execution.
- If no: state the delta (duration, intensity, terrain, structure) and likely reason (group ride, weather, feel, opportunity, schedule).
- Flag whether the deviation was **net-positive** (better stimulus, planned overreach acceptable) or **net-negative** (overreach risk, sub-stimulus, missed key adaptation).

### 5. Impact on overall plan and goal *(required)*

Connect this ride to the current training block goal in wiki §6:
- Does this ride **advance**, **maintain**, or **regress** the goal?
- Cite the specific goal (e.g. "improve climbing W/kg", "fat loss preserving FTP", "build base for X race").
- If this ride changed something — higher TSS than planned, injury flag, breakthrough performance signal — state what it means for the next 3–5 days of training.

### 6. Pattern recognition *(required)*

Look across the last 4–6 weeks. Identify:
- **Consistent strengths** (e.g. "VI <1.05 on every long ride for 4 weeks — pacing locked in")
- **Persistent weak spots** (e.g. "cadence <80 rpm every ride and trending down for 3 weeks")
- **Emerging trends** (e.g. "FTP-relative climbing power up 6 W in 4 weeks", "Pw:HR decoupling worsening on long rides")
- **Recovery patterns** (e.g. "HRV drops ~20% after 200+ TSS days — predictable")

### 7. Strengths / Points to Improve / Clear Progress *(required)*

Explicitly write all three:
- **Strengths:** 2–3 metrics hitting/exceeding targets this ride.
- **Points to improve:** 2–3 specific, measurable items.
- **Clear progress** vs prior baseline: 1–2 items where this ride is demonstrably better than the 4-week-ago equivalent — name the metric and the delta.

Save all three into wiki §12 with the activity date.

### 8. Propose adjustments to upcoming days *(consent-gated per §6)*

If this ride was significantly different from plan, or if the goal-impact analysis suggests changes, **propose specific adjustments to the next 3–5 calendar days**:
- Which sessions to keep, modify, or drop
- Updated Calendar event payloads
- Updated Garmin scheduled workouts

**Show the proposed changes; wait for athlete approval before pushing.**

### 9. Visualization *(required)*

**🔴 STANDING REQUIREMENT (athlete, 2026-08-06): EVERY ride analysis must (1) pull the data, (2) generate the overlay chart, (3) analyse it, and (4) save the analysis to wiki §12. Not optional, not only when asked.**

```bash
python3 scripts/plot_ride.py --date YYYY-MM-DD --strava-id <id> --start HH:MM
# -> charts/{date}_ride_power_hr_glucose.png   (power + HR + glucose + elevation)
```
The script refreshes the Strava token itself via curl (independent of the `mcp__strava__*` server), pulls per-second streams, and overlays the CGM archive with the <70 hypo band marked. If no CGM data exists for the ride it says so on the chart rather than omitting the axis.

Default to ASCII bar charts inline for quick in-chat comparisons. **Always render PNG charts via Python (matplotlib)** for every ride evaluation — at minimum:
- **Elevation profile with power overlay** (the route shape + where power went)
- **Power & HR over time** (with zone lines marked)
- **Cadence histogram by terrain** (flat / climb / descent)
- **Power zone distribution bar chart**
- **HR zone distribution bar chart**
- **Rolling Pw:HR ratio over time** (decoupling visualization)
- **Side-by-side comparison plot** vs prior equivalent rides (8-metric grid)

Add when context-relevant: HRV/TSS/weight trend, power curve vs prior 4-week best, climb profile with power overlay for specific climbs.

Save PNGs to `~/Claude-coach/charts/{YYYY-MM-DD}_{slug}.png` and reference them in the chat response.

### 10. HTML Report *(required — always generate)*

**Every ride evaluation MUST produce a self-contained HTML report** saved to `~/Claude-coach/reports/{YYYY-MM-DD}_{slug}.html`.

**Format:**
- Self-contained: all PNG charts embedded as base64 data URIs (no external file dependencies)
- Responsive layout (works on phone, desktop, email)
- Clean styling: card-based sections, accent color, tables with hover, semantic colors for strengths (green) / improvements (red) / progress (blue)
- All 12 protocol sections rendered as numbered cards (Headline, Terrain, Climb-by-Climb, Power & HR, Pedalling, Fueling, Plan Match, Goal Impact, Pattern Recognition, Comparison, Strengths/Improve/Progress, Proposed Adjustments)
- Footer with generation date + data sources

**Why:** Reports are archivable, shareable (Slack, email, iPhone), and serve as the athlete's permanent training log entry for that ride. The chat output is ephemeral; the HTML report persists.

**Reference implementation:** see `~/Claude-coach/reports/generate_2026-05-16_report.py` for the pattern (HTML template with embedded styles, base64 image encoding, all 12 sections).

For each new ride evaluation, write a fresh `generate_{date}_report.py` (or extend a shared template later), populate with that ride's data, and run it as part of the standard evaluation flow. The Python file lives in `reports/` alongside the HTML output.

### Translating evaluation → next week's plan

| Finding | Next-week response |
|---------|---------------------|
| Pw:HR decoupling worsening | More Z2 base time; reduce intensity days |
| Power durability dropping late in long rides | Extend long ride by 10%; fuel earlier and more |
| Cadence consistently low | Add 2× cadence-focused workouts (high-cadence Z2 spinning, single-leg drills) |
| L/R asymmetry trending up | Single-leg drills in warmup; bike-fit check if persistent |
| Sprint / VO2 peaks declining | Schedule one VO2max session (e.g. 5 × 4 min @ Z5) |
| TSB very negative (overreaching) | Recovery week — reduce volume 30–40%, no intensity |
| Aerobic efficiency improving | Layer in one tempo or threshold session |
| Climbing W/kg flat for 3+ weeks | Add hill repeats or sweet-spot intervals on climbs |

### Translating evaluation → diet adjustments

| Finding | Nutrition response |
|---------|---------------------|
| High-kJ day (>1500 kJ) | Maintenance calories that day; +60–80g carbs in 4hr post-ride window |
| Ride in heat (>28°C avg) | +500ml fluid and +500–800mg sodium across next 24h |
| Long endurance >3hr | Fat-adaptation OK during; glycogen replenishment crucial post (~1g/kg carbs in 30–60 min) |
| Threshold / VO2 day | +60–80g carbs post, no deficit that day |
| HRV drop after hard week | Move to maintenance, defer deficit |
| Multiple back-to-back hard days | No deficit on cluster days; concentrate deficit on rest days |
