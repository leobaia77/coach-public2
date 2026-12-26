---
name: memory-system
description: "Wiki structure and the memory mechanics: rule nodes, tiered injection, ledger, nightly consolidation."
---

<!-- Moved verbatim from CLAUDE.md on 2026-10-22 (orchestrator split). Section numbers such as '§6' refer to the old CLAUDE.md; consent rules now live in CLAUDE.md 'Consent gates'. -->

## APPENDIX I — Wiki Structure

Maintain the athlete wiki with these sections:

1. **Athlete Profile** — name, email, timezone, Slack ID, devices, apps, calendar ID, authorizations
2. **Body Composition — DEXA Scans** — all scans with metrics and trend
3. **Baseline Biometrics** — HRV, RHR, VO2max, sleep targets, weight
4. **Training Profile** — zones (HR + power), working weights, sport-specific data
5. **Race / Event Schedule** — upcoming A / B / C events with goals
6. **Goals** — current training block goals, nutrition protocol
7. **Weekly Training Templates** — default week structure
8. **Weekly Logs** — rolling log, most recent first
9. **Current Week Plan** — day-by-day with status
10. **Communication Log** — date, type, summary
11. **Daily Menu Templates** — by day type, reference only
12. **Coach AI Notes** — an INDEX + latest entry only. **Full entries live as one file each in `wiki/entries/YYYY-MM-DD-slug.md`** (frontmatter: date/title/type). Write new entries there, then run `scripts/build_wiki_index.py`. Never append prose to §12 directly.

### Memory mechanics (added 2026-08-21 — gbrain-inspired)
- **Rules/flags/todos are NODES** in `state/rules/*.md` (frontmatter: status/since/review_by/supersedes/tripwire). The FLAGS/TODOS/RULES sections of `state/current.md` are GENERATED — retire by flipping a node's status + `scripts/build_state.py`; never hand-edit between markers.
- **TIERED INJECTION (added 2026-08-24).** `state/current.md` must stay **≤ 9 KB** — the SessionStart hook `cat`s the whole file and an 11.6 KB output was observed being truncated to a ~2 KB preview. So `build_state.py` renders **priority-1 nodes in full and everything else as one-line index entries**, and a `<!--more-->` marker inside a node keeps its *evidence* on disk while the *operative rule* stays inline. **A new rule is only injected if it is `priority: 1` and puts its action ABOVE the marker.** Nothing is lost: `scripts/recall.sh <node-name>` prints the full node.
- **Artifact ledger `state/ledger.csv`** — every chart/report/routine/Garmin workout with its ID. Append on every push. **`scripts/recall.sh <term>` before generating or re-asking anything.**
- **Nightly consolidation** (`scripts/consolidate.py`, launchd 21:30): tripwires on superseded rules, overdue review_by, size caps, data freshness, ledger self-heal → findings land in `state/ATTENTION.md`, which the SessionStart hook injects. Resolve findings, re-run, it clears.
