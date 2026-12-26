Run the weekly coaching check-in and planning cycle (Sunday, or when the athlete asks). This is the core loop.
You are the orchestrator (CLAUDE.md): delegate in the order below, check with the reflection list,
push only after his OK. The detailed protocol is the `weekly-plan` skill (the coach preloads it).

## 0. Before starting
- The injected `state/current.md` is canonical; read `state/ATTENTION.md` if present and clear what you can.
- Week number N = the current `state/w<N>_plan.md`. Next week is N+1.

## 1. data-analyst — the week as it happened (one brief, one JSON back)
Ask it to:
- Pull 7 days: Garmin rides (`ride-eval` metrics per cardio session; full report only for key rides),
  Hevy via `python3 scripts/hevy.py workouts --since <Mon> --upsert`, Oura HRV / RHR / sleep / breathing
  rate and scale weight via Nori → `coachcalc.datastore.upsert_daily`.
- Compute load with `coachcalc.pmc` from daily TSS (never Garmin's own training-load trend), HRV vs baseline
  (`recovery-monitoring`), weight as a 7-day mean.
- Run `python3 scripts/reconcile_week.py --week N --hevy` (adherence, swapped/missed days) and
  `python3 -m coachcalc.goals` (progress vs goals).
- Return `data/analyses/<date>_week<N>.data-analyst.json` with sufficiency verdicts first.
If Garmin is down: `garmin-playbook`, then surface it. **Never use Nori for cycling power or HR.**

## 2. domain-expert — only if needed
Run it when a physician item, a flag with a review date this week, a new lab result, or a symptom is in
play. It returns risk class, handoff text and training implications.

## 3. Check-in questions (send per `communication`; routine check-ins need no extra consent)
1. Energy and heaviness? 2. Pain, soreness or injuries? 3. Sleep, how did it feel? 4. Motivation?
5. Events or schedule conflicts? 6. Anything to change in the plan?
Record his answers as one row in `state/checkins.csv`. **Wait for them before proposing.**

## 4. coach — next week, as a PROPOSAL
Give it the data-analyst JSON, the domain-expert output and his answers. It writes
`state/w<N+1>_plan.md` (committed-table format under "## The week", marked PROPOSED), the payloads in
`state/w<N+1>_payloads/` (Calendar per `calendar-format`, Garmin native JSON per `garmin-playbook` Step F,
Hevy routines per `strength-principles`, weights in lb from `coachcalc.strength`), the menus
(`coachcalc.nutrition`), and logs its forecasts in `state/recommendations.csv`. It must state progress vs
goals and last week's adherence in numbers.

## 5. Reflection, then show him
Run the CLAUDE.md reflection checklist on the proposal. Show the week table, what changed and why,
progress numbers, and the payload summary. Ask for one OK for the batch.

## 6. Push — only after his explicit OK
Calendar (the training calendar only), Garmin upload + schedule for structured rides, Hevy routines in
`claude_coach` (YOUR_HEVY_FOLDER_ID) via `python3 scripts/hevy.py post|put`; retire last week's routines by moving
them to folder YOUR_HEVY_ARCHIVE_FOLDER_ID (there is no DELETE). Write every ID into the week file and `state/ledger.csv`.
Mark the week COMMITTED.

## 7. Memory
Fill `actual` for last week's forecasts in `state/recommendations.csv`; wiki entry
`wiki/entries/<date>-week<N>-review.md` + `python3 scripts/build_wiki_index.py`; update rule nodes that
changed + `python3 scripts/build_state.py`; refresh the hand-written header of `state/current.md`.
