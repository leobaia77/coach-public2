#!/usr/bin/env python3
"""Nightly consolidation (the poor-man's gbrain dream cycle).

Deterministic checks, no LLM:
  1. TRIPWIRES — superseded rule nodes carry a `tripwire:` regex; a hit in live
     surfaces means retired guidance has resurfaced (the "No CGM talk" class).
  2. REVIEW-BY — active nodes past their review_by date.
  3. SIZE — state/current.md must stay <= 9,000 B (injection cap), wiki.md <= 95 KB.
  4. FRESHNESS — glucose_raw stale > 36 h (sensor/capture died), sleep_daily > 3 d.
  5. DUPES — duplicate (night,date,time) keys in sleep_intervals.csv.
  6. LEDGER — new files in charts/ and reports/ are auto-appended (self-healing).
  7. SYNC — local commits not on GitHub, or main/origin diverged (the Stop-hook push failed).

Findings -> state/ATTENTION.md (injected at session start); clean run removes it.
"""
import csv, os, re, pathlib, subprocess
from datetime import datetime, timedelta, date
ROOT = pathlib.Path(__file__).resolve().parent.parent
findings = []

# 1+2. rule nodes
LIVE = ["state/current.md", "CLAUDE.md", "scripts", "templates", ".claude"]
for p in sorted((ROOT / "state" / "rules").glob("*.md")):
    s = p.read_text()
    fm = dict(l.split(":", 1) for l in s.split("---")[1].splitlines() if ":" in l)
    fm = {k.strip(): v.strip() for k, v in fm.items()}
    if fm.get("status") != "active" and fm.get("tripwire"):
        # .claude/worktrees holds disposable copies of the repo (eval runs): old text there is not live
        r = subprocess.run(["grep", "-rlIE", "--exclude-dir=__pycache__", "--exclude-dir=worktrees",
                            fm["tripwire"]] + [str(ROOT / x) for x in LIVE],
                           capture_output=True, text=True)
        hits = [h for h in r.stdout.splitlines() if "/state/rules/" not in h and "/state/archive/" not in h
                and "consolidate.py" not in h]
        if hits:
            findings.append(f"TRIPWIRE `{fm['name']}` (retired {fm.get('since','?')}): stale text resurfaced in {', '.join(os.path.relpath(h, ROOT) for h in hits)}")
    if fm.get("status") == "active" and fm.get("review_by"):
        if date.fromisoformat(fm["review_by"]) < date.today():
            findings.append(f"REVIEW OVERDUE: node `{fm['name']}` was due {fm['review_by']} — resolve or extend it")

# 3. sizes
sz = (ROOT / "state" / "current.md").stat().st_size
if sz > 9000: findings.append(f"SIZE: state/current.md is {sz:,} B (> 9,000) — injection at risk, archive something")
wz = (ROOT / "wiki.md").stat().st_size
if wz > 95000: findings.append(f"SIZE: wiki.md is {wz:,} B (> 95 KB) — move content into wiki/entries/ or sections")
# Every sub-agent re-reads CLAUDE.md, and preloaded skills land in each owner's context: keep the
# orchestrator at the Claude Code docs' ~200-line target and skills small.
cl = len((ROOT / "CLAUDE.md").read_text().splitlines())
if cl > 200: findings.append(f"SIZE: CLAUDE.md is {cl} lines (> 200) — move protocol text into a skill")
for sk in sorted((ROOT / ".claude" / "skills").glob("*/SKILL.md")):
    n = len(sk.read_text().splitlines())
    if n > 250: findings.append(f"SIZE: skill {sk.parent.name} is {n} lines (> 250) — split it")

# 4. freshness
def last_ts_glucose():
    with open(ROOT / "metrics" / "glucose_raw.csv") as f:
        last = None
        for r in csv.DictReader(f): last = r
    return datetime.fromisoformat(last["timestamp_utc"].replace("Z", "+00:00")) if last else None
# The CGM can be deliberately off (see state/rules/cgm-active.md). Staleness is
# expected while it is dark, so only flag it when the node says a sensor should be running.
cgm_dark = "CGM DARK" in (ROOT / "state" / "rules" / "cgm-active.md").read_text()
ts = last_ts_glucose()
if ts and not cgm_dark and (datetime.now(ts.tzinfo) - ts) > timedelta(hours=36):
    findings.append(f"FRESHNESS: last CGM reading {ts:%Y-%m-%d %H:%M}Z (>36 h) — sensor or capture is down")
with open(ROOT / "metrics" / "sleep_daily.csv") as f:
    last_sleep = list(csv.DictReader(f))[-1]["date"]
if (date.today() - date.fromisoformat(last_sleep)).days > 3:
    findings.append(f"FRESHNESS: sleep_daily last row {last_sleep} (>3 d) — pull Oura in-session")

# 5. dupes
seen, dupes = set(), 0
with open(ROOT / "metrics" / "sleep_intervals.csv") as f:
    for r in csv.DictReader(f):
        k = (r["night"], r["local_date"], r["local_time"])
        if k in seen: dupes += 1
        seen.add(k)
if dupes: findings.append(f"DUPES: {dupes} duplicate interval keys in sleep_intervals.csv")

# 6. ledger self-heal
LEDGER = ROOT / "state" / "ledger.csv"
rows = list(csv.reader(open(LEDGER))) if LEDGER.exists() else [["date", "kind", "ref", "subject"]]
# Repair, losslessly: rows written by hand with unquoted commas in the subject get their extra
# fields joined back into `subject` (csv.writer quotes them on the way out), and `kind` spellings
# converge (garmin-workout / garmin_workout, entry / wiki-entry / wiki). 44 rows and 7 aliases
# were broken on 2026-10-22.
KIND_ALIAS = {"entry": "wiki", "wiki_entry": "wiki"}
def _repair(r):
    r = r[:3] + [", ".join(x.strip() for x in r[3:])] if len(r) > 4 else r + [""] * (4 - len(r))
    k = r[1].strip().replace("-", "_")
    return [r[0], KIND_ALIAS.get(k, k), r[2], r[3]]
repaired = [_repair(r) for r in rows[1:]]
ledger_changed = repaired != rows[1:]
rows = [rows[0]] + repaired
known = {r[2] for r in rows[1:]}
added = 0
for d, kind in (("charts", "chart"), ("reports", "report"), ("routes", "route")):
    for p in sorted((ROOT / d).glob("*")):
        if p.suffix in (".png", ".html", ".gpx", ".json") and f"{d}/{p.name}" not in known:
            m = re.match(r"(\d{4}-\d{2}-\d{2})", p.name)
            rows.append([m.group(1) if m else datetime.fromtimestamp(p.stat().st_mtime).date().isoformat(),
                         kind, f"{d}/{p.name}", p.stem.replace("_", " ")])
            added += 1
if added or ledger_changed:
    rows = [rows[0]] + sorted(rows[1:], key=lambda r: (r[0], r[2]))
    with open(LEDGER, "w", newline="") as f: csv.writer(f).writerows(rows)

# 8. references. A [[link]] in an active node, a superseded_by target, or a node/memory named in
#    state/athlete.toml must exist as a rule node or a memory file. A dangling one means a rename
#    or a retirement left a pointer to nothing — the agents would follow it and find nothing.
import tomllib
MEM_DIRS = [ROOT / "memory",
            pathlib.Path.home() / ".claude" / "projects" / str(ROOT).replace("/", "-") / "memory"]
slugs = {p.stem for p in (ROOT / "state" / "rules").glob("*.md")}
slugs |= {p.stem for d in MEM_DIRS if d.exists() for p in d.glob("*.md")}
dangling = []
for p in sorted((ROOT / "state" / "rules").glob("*.md")):
    head, _, body = p.read_text().partition("---")[2].partition("---")
    fm = {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in head.splitlines() if ":" in l)}
    if fm.get("status") == "active":
        dangling += [f"{p.stem} → [[{l}]]" for l in re.findall(r"\[\[([^\]|]+)\]\]", body) if l not in slugs]
    sb = fm.get("superseded_by")
    if sb and sb not in slugs and sb not in ("n-a", "none"):
        dangling.append(f"{p.stem} superseded_by → {sb}")
ATHLETE = ROOT / "state" / "athlete.toml"
if ATHLETE.exists():
    t = tomllib.loads(ATHLETE.read_text())
    for sec in ("goals", "barriers", "preferences", "physician_items"):
        for e in t.get(sec, []):
            refs = [e[k] for k in ("node", "limiter_node", "memory") if k in e] + e.get("nodes", [])
            dangling += [f"athlete.toml {sec}.{e['id']} → {r}" for r in refs if r not in slugs]
if dangling:
    findings.append(f"DANGLING REFERENCES ({len(dangling)}): " + "; ".join(dangling[:8])
                    + (" …" if len(dangling) > 8 else ""))

# 9. wiki path. CLAUDE.md and /weekly-checkin read ~/.coach_memory/wiki.md; without the symlink
#    the check-in stops and asks for /coach-setup.
WIKI_LINK = pathlib.Path.home() / ".coach_memory" / "wiki.md"
if not WIKI_LINK.exists():
    findings.append(f"WIKI LINK: {WIKI_LINK} does not resolve — ln -sf {ROOT / 'wiki.md'} {WIKI_LINK}")

# INFO only (log, not ATTENTION): active nodes older than 60 days with no review_by. A nightly
# finding for each would bury the real ones; the count in metrics/consolidate.log shows the trend.
old = []
for p in (ROOT / "state" / "rules").glob("*.md"):
    head = p.read_text().split("---")[1]
    fm = {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in head.splitlines() if ":" in l)}
    if fm.get("status") == "active" and not fm.get("review_by") and fm.get("since") \
            and (date.today() - date.fromisoformat(fm["since"])).days > 60:
        old.append(p.stem)
print(f"info: {len(old)} active node(s) >60 days old without review_by")

# 7. sync. The Stop hook pushes every turn; from 10/15 to 10/22 every push was rejected
#    (diverged branch) and the old hook swallowed the error. Offline is not a finding: the
#    counts then use the last-known origin/main, which a successful push keeps current.
def _git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, timeout=30)
try:
    _git("fetch", "-q", "origin", "main")
except subprocess.TimeoutExpired:
    pass
ahead = int(_git("rev-list", "--count", "origin/main..main").stdout.strip() or 0)
behind = int(_git("rev-list", "--count", "main..origin/main").stdout.strip() or 0)
# Commits made mid-session are normal until the turn ends and the hook pushes; only an
# unpushed commit older than SYNC_GRACE_H means the hook has had its chances and failed.
SYNC_GRACE_H = 2
oldest = _git("log", "--format=%ct", "origin/main..main").stdout.split()
stale_h = (datetime.now().timestamp() - int(oldest[-1])) / 3600 if oldest else 0
if ahead and behind:
    findings.append(f"SYNC: main and origin/main have DIVERGED ({ahead} local / {behind} remote commits) — merge, then push")
elif ahead and stale_h > SYNC_GRACE_H:
    findings.append(f"SYNC: {ahead} local commit(s) not on GitHub, oldest {stale_h:.0f} h — the Stop-hook push is failing; see metrics/sync.log")

ATT = ROOT / "state" / "ATTENTION.md"
if findings:
    ATT.write_text(f"# ⚠️ CONSOLIDATION FINDINGS — {date.today()}\n\n"
                   + "\n".join(f"- {x}" for x in findings)
                   + "\n\nResolve each (fix, or update the node), then re-run scripts/consolidate.py.\n")
    print(f"{len(findings)} finding(s) -> state/ATTENTION.md" + (f" · ledger +{added}" if added else ""))
else:
    if ATT.exists(): ATT.unlink()
    print(f"clean" + (f" · ledger +{added}" if added else ""))
