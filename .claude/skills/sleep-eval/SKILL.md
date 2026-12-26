---
name: sleep-eval
description: "Sleep evaluation protocol: Oura-only pull, granular archive, chart, analysis, wiki entry."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## APPENDIX K — Sleep Evaluation Protocol

**🔴 STANDING REQUIREMENT (athlete, 2026-08-06): every time sleep is analysed — (1) pull the data, (2) generate the chart, (3) analyse it, (4) save to wiki §12.**

### 1. Pull (Oura only — NEVER Garmin, see memory `device-quirks-data-truth`)
- `get_metrics_timeseries` daily: `heart_rate_variability`, `respiratory_rate`, `total_sleep`, `deep_sleep`, `rem_sleep`, `sleep_efficiency`, `awakening_count`, `sleep_latency`
- `get_sleep_intervals` — the 5-minute DEEP/CORE/REM/AWAKE blocks (the granular record)
- `get_metrics_timeseries` **hourly** `heart_rate` for the overnight HR curve
- Glucose from `metrics/glucose_raw.csv` (captured by cron; see `scripts/capture_glucose.mjs`)

### 2. Archive granularly (never averages only)
`metrics/sleep_intervals.csv` (5-min blocks) · `metrics/sleep_daily.csv` (per-night metrics) · `metrics/glucose_overnight.csv` (nightly glucose summary, sleep columns backfilled).
**Oura is a remote connector and CANNOT be cron-scheduled** — sleep must be captured in-session. Glucose and Garmin are scriptable; Oura is not.

### 3. Chart (required)
```bash
python3 scripts/plot_sleep.py --date YYYY-MM-DD --hr "0:mean,min,max;1:…"
# -> charts/{date}_sleep_hr_stage_glucose.png   (hypnogram + HR + glucose)
```

### 4. Analyse
Architecture (is DEEP front-loaded? REM lengthening late?) · efficiency + latency + awakenings vs baseline · HR nadir and timing · **overnight glucose: nadir, minutes <80/<70, dawn rise** · how it maps to next-day HRV and the day's training gate. Flag any night where the CGM window is partial.

### 5. Save to wiki §12
One dated entry per night analysed: the numbers, the chart path, and the interpretation.
