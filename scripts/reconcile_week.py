#!/usr/bin/env python3
"""Plan vs executed, per day, for one week — computed from data, not remembered.

Reads the committed table under "## The week" in state/w<N>_plan.md and what actually happened in
metrics/sessions.csv (optionally refreshed from Hevy first). Writes:
  - a GENERATED:RECONCILE block in the week file, above the hand-kept "🧾 EXECUTION" table
    (that table holds his words and the reasons; this script never touches it)
  - one row per day in state/adherence.csv (upsert on week+date)

    python3 scripts/reconcile_week.py --week 10 [--hevy] [--today 2026-10-22]

`--hevy` first merges Hevy strength workouts for the week into sessions.csv. Rides land in
sessions.csv from the data-analyst's Garmin/Strava pulls; if a ride is missing, run that pull
first — a missing row reads as "missed".
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATE = ROOT / "state"
ADHERENCE = STATE / "adherence.csv"
ADH_COLS = ["week", "date", "planned", "executed", "status", "planned_tss", "actual_tss"]

EMOJI_TYPE = [("🏋", "strength"), ("🚴", "ride"), ("🧠", "ride"), ("⭐", "ride"), ("😴", "rest")]
OPTIONAL = re.compile(r"optional|or nothing", re.I)
DAY_ROW = re.compile(r"^\|\s*\*\*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+(\d{1,2})/(\d{1,2})\*\*\s*\|(.*)$")


def _headline(seg: str) -> str:
    """The session's own headline: through its first bold phrase (or the first 40 chars).
    "Optional" later in the cell usually qualifies an add-on, not the session itself
    (Tue 10/20: "🏋️ **Upper** … Optional 30 min Z1." — the lift was not optional)."""
    m = re.search(r"\*\*.+?\*\*", seg)
    return seg[: m.end()] if m else seg[:40]


def _short(s: str, n: int = 60) -> str:
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def parse_week(text: str) -> list[dict]:
    """Planned days from the "## The week" table: date, sessions [(type, optional)], planned TSS."""
    year = int(re.search(r"20\d\d", text.splitlines()[0]).group())
    section = text.split("## The week", 1)[1].split("\n## ", 1)[0]
    days = []
    for line in section.splitlines():
        m = DAY_ROW.match(line.strip())
        if not m:
            continue
        cells = [c.strip() for c in m.group(3).split("|")]
        session, tss_cell = cells[0], (cells[1] if len(cells) > 1 else "")
        hits = sorted((session.find(e), t) for e, t in EMOJI_TYPE if e in session)
        sessions = []
        for i, (pos, typ) in enumerate(hits):
            seg = session[pos: hits[i + 1][0] if i + 1 < len(hits) else len(session)]
            sessions.append((typ, bool(OPTIONAL.search(_headline(seg)))))
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", tss_cell)]
        days.append({"date": dt.date(year, int(m.group(1)), int(m.group(2))),
                     "sessions": sessions or [("rest", False)],
                     "planned_tss": sum(nums) / len(nums) if nums else 0.0,
                     "label": _short(re.sub(r"\*\*|\[\[|\]\]", "", session))})
    if not days:
        raise ValueError("no day rows found under '## The week'")
    return days


def reconcile(days: list[dict], sessions: list[dict], today: dt.date) -> list[dict]:
    by_date: dict[dt.date, list[dict]] = {}
    for s in sessions:
        by_date.setdefault(dt.date.fromisoformat(s["date"]), []).append(s)
    out = []
    for d in days:
        done = by_date.get(d["date"], [])
        etypes = {s["type"] for s in done}
        req = [t for t, opt in d["sessions"] if t != "rest" and not opt]
        opt = [t for t, o in d["sessions"] if t != "rest" and o]
        met = [t for t in req if t in etypes]
        extra = etypes - set(req) - set(opt)
        if d["date"] >= today and not done:
            status = "pending"
        elif not req and not opt:
            status = "rest kept" if not done else "extra on rest day"
        elif req and len(met) == len(req):
            status = "done" + (" + extra" if extra else "")
        elif req and met:
            status = "partial"
        elif req and done:
            status = "swapped"
        elif req:
            status = "missed"
        else:
            status = "optional done" if etypes & set(opt) else "optional skipped"
        actual = sum(float(s["tss"]) for s in done if s.get("tss"))
        out.append({"date": d["date"], "planned": d["label"],
                    "executed": "; ".join(f"{s['type']}: {s['title']}" for s in done) or "—",
                    "status": status, "planned_tss": round(d["planned_tss"]),
                    "actual_tss": round(actual), "required": len(req), "met": len(met)})
    return out


def summary(rows: list[dict], today: dt.date) -> dict:
    due = [r for r in rows if r["date"] < today]
    req = sum(r["required"] for r in due)
    met = sum(r["met"] for r in due)
    return {"required_due": req, "required_met": met,
            "adherence": round(met / req, 2) if req else None,
            "planned_tss_due": sum(r["planned_tss"] for r in due),
            "actual_tss_due": sum(r["actual_tss"] for r in due),
            "swapped": sum(r["status"] == "swapped" for r in due),
            "missed": sum(r["status"] == "missed" for r in due)}


def render(rows: list[dict], s: dict, today: dt.date) -> str:
    icon = {"done": "✅", "done + extra": "✅➕", "partial": "🟡", "swapped": "🔁", "missed": "❌",
            "pending": "⏳", "rest kept": "😴", "extra on rest day": "➕", "optional done": "✅",
            "optional skipped": "▫️"}
    lines = [f"### 🔢 Reconciled from data ({today}, `scripts/reconcile_week.py`)",
             f"Required sessions done: **{s['required_met']}/{s['required_due']}** due"
             + (f" ({s['adherence']:.0%})" if s["adherence"] is not None else "")
             + f" · swapped {s['swapped']} · missed {s['missed']}"
             + f" · TSS to date **{s['actual_tss_due']}** vs ~{s['planned_tss_due']} planned",
             "", "| day | planned | executed | status | TSS plan/actual |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['date']:%a %m/%d} | {r['planned']} | {r['executed']} | "
                     f"{icon.get(r['status'], '')} {r['status']} | {r['planned_tss']} / {r['actual_tss']} |")
    return "\n".join(lines)


def write_block(path: pathlib.Path, block: str):
    text = path.read_text()
    start, end = "<!-- GENERATED:RECONCILE -->", "<!-- /GENERATED:RECONCILE -->"
    new = f"{start}\n{block}\n{end}"
    if start in text:
        text = re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: new, text, flags=re.S)
    elif "## 🧾 EXECUTION" in text:
        text = text.replace("## 🧾 EXECUTION", new + "\n\n## 🧾 EXECUTION", 1)
    else:
        text = text.rstrip() + "\n\n" + new + "\n"
    path.write_text(text)


def write_adherence(week: int, rows: list[dict]):
    keep = []
    if ADHERENCE.exists():
        with open(ADHERENCE, newline="") as f:
            keep = [r for r in csv.DictReader(f) if r["week"] != str(week)]
    keep += [{"week": week, **{k: r[k] for k in ADH_COLS if k != "week"}} for r in rows]
    keep.sort(key=lambda r: (int(r["week"]), str(r["date"])))
    with open(ADHERENCE, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ADH_COLS)
        w.writeheader(); w.writerows(keep)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--hevy", action="store_true", help="merge Hevy strength sessions first")
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    a = ap.parse_args(argv)
    plan = STATE / f"w{a.week}_plan.md"
    days = parse_week(plan.read_text())
    sys.path.insert(0, str(ROOT))
    if a.hevy:
        sys.path.insert(0, str(ROOT / "scripts"))
        import hevy
        from coachcalc.datastore import upsert_sessions
        got = [hevy.to_session(w) for w in hevy.workouts_since(days[0]["date"])]
        if got:
            upsert_sessions(got)
        print(f"hevy: {len(got)} workout(s) since {days[0]['date']}")
    from coachcalc.datastore import load_sessions
    week_dates = {d["date"].isoformat() for d in days}
    sessions = [s for s in load_sessions() if s["date"] in week_dates]
    rows = reconcile(days, sessions, a.today)
    s = summary(rows, a.today)
    block = render(rows, s, a.today)
    write_block(plan, block)
    write_adherence(a.week, rows)
    print(block)


if __name__ == "__main__":
    main()
