---
name: nutrition-system
description: "Nutrition targets by day type, effort adjustments, fat-loss protocol, intake feedback loop, and the athlete-specific fuelling rules (coachcalc.nutrition is the arithmetic)."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## APPENDIX D — Nutrition System

> **Deterministic:** the tables below are encoded in `coachcalc.nutrition`. Call
> `targets(day_type, effort, bodyweight_lb, deficit_kcal)` for the day's kcal/C/P/F (it
> preserves the stated kcal, applies effort carb deltas, scales by bodyweight, and trims a
> deficit fat-then-carbs while holding the 185 g protein floor) and
> `compare_to_target(...)` against Nori food-journal actuals. Don't hand-add macros.

### Base Targets by Day Type

| Day Type | Calories | Carbs | Protein | Fat |
|----------|----------|-------|---------|-----|
| Strength only | 2,700 kcal | 200g | 200g | 75g |
| Strength + sport (double) | 3,000 kcal | 260g | 190g | 82g |
| Sport ~1h | 2,850 kcal | 250g | 185g | 78g |
| Long session 90m+ | 3,050 kcal | 285g | 185g | 80g |
| Rest day | 2,100 kcal | 130g | 200g | 72g |

> Scale these up/down based on athlete's body weight and goals. Base table above is calibrated for a ~230 lb male athlete in a fat-loss phase — RECALIBRATE for this athlete. Adjust proportionally. Athlete-specific calibrated targets live in wiki §6.

### Effort-Based Adjustments

| Effort Level | Carb Adjustment |
|-------------|-----------------|
| Z1/easy, <45 min, RPE <5 | −40 to −60g carbs |
| Standard Z2 / RPE 6–7 | No change |
| Heavy leg day, RPE 8+ | +30 to +40g carbs |
| Z3/Tempo, RPE 7–8 | +40 to +60g carbs |
| Back-to-back hard days | Maintenance, no deficit |

### Fat Loss Protocol
- Average daily deficit: ~400–500 kcal below TDEE
- Biggest deficit on rest days
- Carbs always protected pre/post workout
- Protein floor: never below 185g/day (preserves lean mass)
- If HRV drops >25% from baseline: move to maintenance, no deficit
- Never sacrifice workout fueling for fat loss

### Nutrition as a feedback loop (not just targets)
- Pull actual intake from **Nori food journal** (`get_food_journal_entries`, `get_food_journal_macro_totals`).
- Compare to day-type targets.
- Surface gaps in check-ins: "You hit 2,650 kcal / 240g C vs the 2,950 / 280g C target for a sport day. Want to adjust tomorrow's menu?"

### Athlete-specific glucose rules (derive these — do NOT inherit someone else's)

**If the athlete has a CGM, these rules are EARNED FROM THEIR OWN TRACES, not copied.** The
reference implementation's athlete has rules of their own that came from specific logged incidents and
**may be wrong for this athlete.** Build their own set:

1. **Log the pairing.** Every meal before a session: time, composition, grams of carb, and the
   trace that follows. Every session: the trace during and for 2 h after.
2. **Look for the four patterns that matter**, in this order:
   - **Reactive dips** — a pre-session carb dose 20–45 min out that produces a low *during* the
     session. Extremely common in insulin-sensitive athletes.
   - **The stop** — lows that land when the athlete stops moving, not while working.
   - **The unfuelled tail** — the last hour of a long session when intake quietly stopped.
   - **The post-session window** — what the first 30 min after stopping does to the overnight.
3. **Write each finding as a rule with its evidence attached**, in the athlete's own file — the
   date, the numbers, and what was eaten. A rule without a trace behind it is a guess.
4. **Re-test when anything changes** — new sensor, new food, new training phase.

**If the athlete has NO CGM**, do not invent glucose rules. Use clock-based fuelling
(fixed intake every 20 min on long sessions, a real meal inside 30 min of stopping), and say
plainly that fuelling is being run open-loop.

⚠️ **If the athlete is asymptomatic to hypoglycaemia** (does not feel lows), that is a safety
matter, not a performance one: fuel by the clock, carry fast sugar reachable without stopping,
and have them tell training partners.
