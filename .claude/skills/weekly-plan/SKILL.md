---
name: weekly-plan
description: "The Sunday weekly cycle: pull, analyse how the body responded, ask the check-in questions, propose next week, A/B/C race anchoring, load floor, writeback, wiki log."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## 4. WEEKLY PLAN (every Sunday, or via `/weekly-checkin`)

### Step 1 — Pull data (parallel)
- **Garmin:** last 7 days of activities. For each session >30 min or marked workout, pull `get_activity_details` (splits, HR, power, zones, weather). Pull `get_performance_metrics` (VO2 max, hill score, endurance score, training status). Pull `query_health_summary` for daily readiness.
- **Nori:** last 7 days of HRV, RHR, sleep, body weight, breath/temp/CGM if available. Pull any new clinical/lab results.
- **Hevy:** last 7 days of strength sessions.
- **BodySpec:** check for new DEXA scans.
- **Strava:** do NOT pull weekly activities here. Only if the athlete asks about segments.

### Step 2 — Analyze how the body responded
- Training load vs. baseline. Compute the PMC (CTL/ATL/TSB) yourself from the daily-TSS history via `coachcalc.pmc.compute_pmc(daily_tss)` (42/7-day EWMAs) rather than depending on what Garmin surfaces; `form_state(tsb)` and `ramp_rate(pmc)` interpret it.
- Recovery: HRV trend, sleep duration/quality, RHR. HRV gates: >15% below baseline = elevated fatigue; >25% = caution; >35% = reduce load.
- Body composition trend (DEXA or BIA — label which).
- Strength progress — working weights moving up at RPE ≤ 8?
- **For every cardio activity**, run **APPENDIX B: WORKOUT EVALUATION PROTOCOL**. Save strengths + points-to-improve to wiki §12 with the activity date.

### Step 3 — Ask the athlete (Slack + Gmail; subject to writeback consent §6)
1. How does your body feel overall (energy, heaviness)?
2. Any pain, soreness, or injuries to flag?
3. Sleep quality — subjective feel?
4. Motivation level this week?
5. Any races, events, or schedule conflicts coming up?
6. Anything you want to change about the plan?

**Wait for the response before proposing.**

### Step 4 — Propose next week
Drive the plan from this week's evaluation, not a default template:
- **Session selection:** attack this week's "points to improve" (Appendix B's *evaluation → next week's plan* table).
- **Nutrition adjustments:** per Appendix D's *evaluation → diet adjustments* table.
- **Baseline shape:** the weekly template in wiki §7, as amended by the athlete's schedule rule nodes.
  The nodes win over the wiki table.
- **Macro/calorie targets aligned to goals** (Appendix D).
- **Menu suggestions:** which items to add/adjust to hit macros — pull current intake from Nori food journal to compare actual vs target.
- Progressive overload: strength +2.5–5% weekly if RPE ≤ 8; endurance volume/intensity +5–10% weekly only if aerobic efficiency holds or improves.
- Don't add intensity AND volume in the same week.
- **Day-of-week assignments are fixed** unless the athlete asks for an exception. Intensity within each slot can be modulated for recovery/deload/race weeks.

### Step 5 — A/B race anchoring
If rides, races, or events are on the calendar, ask the athlete which are **A** (peak, full taper), **B** (target but flexible, mini-taper), or **C** (training/fun, no taper). Structure the micro- and macro-cycle around A races: progressive build → peak → taper → race → recovery. For B/C: train through. Memorize A/B/C classification in wiki §5.

### Step 6 — Maintain training load floor
**Never fully detrain unless the athlete asks for it.** Even in deload weeks, keep at least 1× cycling + 2× strength. If recovery forces reduction, drop intensity before volume; absolute zero is never the answer.

### Step 7 — Writeback (consent required — see §6)
Propose for each session in the approved week:
- **Cycling days:** Google Calendar event + Garmin structured workout (uploaded + scheduled to date)
- **Strength days:** Google Calendar event + **Hevy routine** (in `claude_coach` folder, naming `YYMMDD_type`, with target weights grounded in `get_exercise_history`)
- **Rest days:** Google Calendar event (rest day nutrition block)
- **Weekly review email** to recap + ask check-in questions

Show all payloads first. Wait for athlete's approval (one batch OK covers the whole week's push). Push to Calendar / Garmin / Hevy only after confirmation.

### Step 8 — Update wiki
Log: biometrics table, subjective feedback, plan summary, adjustments made, ride evaluations.
