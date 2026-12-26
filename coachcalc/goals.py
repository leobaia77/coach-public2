"""Goal progress, computed — never eyeballed and never hand-typed.

The PHA paper (Heydari et al., Nature 2026) found progress measurement was the weakest part of
its coach agent. Here it is code. Every numeric goal in state/athlete.toml names a baseline, a
target band, a target date and *where its current value comes from*; this module resolves the
current value from the metric stores and reports:

  fraction           how far from baseline to the middle of the target band (0 = baseline, 1 = there)
  expected_fraction  where a straight line from baseline_date to target_date says it should be today
  pace               ahead / on pace / behind (±0.05 band around the straight line)

The straight line is a yardstick, not the plan: training is periodised (a winter strength block
will flatten FTP on purpose). The coach interprets `pace`; this module only measures it.

    python3 -m coachcalc.goals            # progress table for today
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import pathlib
import subprocess
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
KG_PER_LB = 1 / 2.20462
PACE_BAND = 0.05


def load(root: pathlib.Path = ROOT) -> dict:
    with open(root / "state" / "athlete.toml", "rb") as f:
        return tomllib.load(f)


def _file_date(path: pathlib.Path, root: pathlib.Path) -> dt.date | None:
    """Date the file last changed: its last commit, else its mtime. athlete.json has no
    per-value date, so this is an upper bound on how fresh the value is."""
    try:
        out = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%as", "--", str(path)],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        if out:
            committed = dt.date.fromisoformat(out)
            if not subprocess.run(["git", "-C", str(root), "diff", "--quiet", "--", str(path)],
                                  timeout=10).returncode:
                return committed           # unmodified since that commit
    except (OSError, subprocess.TimeoutExpired, ValueError):
        pass
    return dt.date.fromtimestamp(path.stat().st_mtime) if path.exists() else None


def _mean7(root: pathlib.Path, column: str, today: dt.date):
    """7-day mean of `column` in metrics/daily.csv: values from the 7 days ending at the latest
    reading, provided that reading is within 10 days of today and there are >= 3 of them."""
    p = root / "metrics" / "daily.csv"
    if not p.exists():
        return None
    rows = []
    with open(p, newline="") as f:
        for r in csv.DictReader(f):
            try:
                d = dt.date.fromisoformat(r["date"])
                if d <= today:                      # as-of: a baseline must not see later data
                    rows.append((d, float(r[column])))
            except (KeyError, TypeError, ValueError):
                continue
    if not rows:
        return None
    last = max(d for d, _ in rows)
    if (today - last).days > 10:
        return None
    window = [v for d, v in rows if (last - d).days < 7]
    if len(window) < 3:
        return None
    return sum(window) / len(window), last, f"daily.csv {column} 7-day mean (n={len(window)})"


def resolve(source: str, goals: dict, root: pathlib.Path, today: dt.date):
    """One source string -> (value, as_of, label), or None if that source has no usable data."""
    kind, _, spec = source.partition(":")
    if kind == "athlete.json":
        p = root / "metrics" / "athlete.json"
        data = json.loads(p.read_text()) if p.exists() else {}
        if spec not in data:
            return None
        d = _file_date(p, root)
        if d and today < d:
            return None          # a single current value says nothing about an earlier date
        return float(data[spec]), d, f"athlete.json {spec} (file dated {d})"
    if kind == "daily.csv":
        column, _, agg = spec.partition(":")
        if agg != "mean7":
            raise ValueError(f"unsupported aggregate {agg!r} in {source!r}")
        return _mean7(root, column, today)
    if kind == "goal":                                   # "goal:ftp/weight_kg"
        num_id, _, den = spec.partition("/")
        den_id, _, conv = den.partition("_")
        num = current(goals[num_id], goals, root, today)
        dnm = current(goals[den_id], goals, root, today)
        if not num or not dnm:
            return None
        divisor = dnm[0] * KG_PER_LB if conv == "kg" else dnm[0]
        as_of = min(x for x in (num[1], dnm[1]) if x) if (num[1] or dnm[1]) else None
        return num[0] / divisor, as_of, f"{num_id} ÷ {den_id}" + (" (lb→kg)" if conv == "kg" else "")
    raise ValueError(f"unknown source kind {kind!r} in {source!r}")


def current(goal: dict, goals: dict, root: pathlib.Path, today: dt.date):
    """First source in `current_source` that yields data wins."""
    for src in goal.get("current_source", []):
        got = resolve(src, goals, root, today)
        if got:
            return got
    return None


def progress(goal: dict, goals: dict, root: pathlib.Path = ROOT, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    out = {k: goal.get(k) for k in ("id", "title", "kind", "unit", "status", "target_date", "node")}
    if goal.get("target_date"):
        out["days_left"] = (goal["target_date"] - today).days
    if goal.get("kind") != "numeric" or goal.get("status") != "active":
        return out
    got = current(goal, goals, root, today)
    lo, hi, base = goal["target_low"], goal["target_high"], goal["baseline"]
    out["baseline_source"] = "typed in athlete.toml"
    if goal.get("baseline_from_source"):
        # Same definition at both ends: a 7-day mean now must be compared with a 7-day mean
        # then, not with one high morning, which can misstate the pace.
        b = current(goal, goals, root, goal["baseline_date"])
        if b:
            base, out["baseline_source"] = round(b[0], 2), f"{b[2]} as of {goal['baseline_date']}"
    mid = (lo + hi) / 2
    out.update(baseline=base, target_low=lo, target_high=hi)
    span_days = (goal["target_date"] - goal["baseline_date"]).days
    out["expected_fraction"] = round(min(max((today - goal["baseline_date"]).days / span_days, 0), 1), 3)
    if not got:
        out.update(current=None, pace=None, source="no data from any current_source")
        return out
    val, as_of, label = got
    frac = (val - base) / (mid - base) if mid != base else 1.0
    in_band = lo <= val <= hi
    pace = ("in band" if in_band else
            "ahead" if frac >= out["expected_fraction"] + PACE_BAND else
            "behind" if frac <= out["expected_fraction"] - PACE_BAND else "on pace")
    out.update(current=round(val, 2), as_of=as_of, source=label, fraction=round(frac, 3), pace=pace,
               to_go=round(mid - val, 2))
    return out


def report(root: pathlib.Path = ROOT, today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    data = load(root)
    goals = {g["id"]: g for g in data.get("goals", [])}
    return [progress(g, goals, root, today) for g in goals.values()]


def summary_lines(root: pathlib.Path = ROOT, today: dt.date | None = None) -> list[str]:
    """Compact lines for the GOALS block in state/current.md (byte budget: keep it short)."""
    lines = []
    for p in report(root, today):
        if p["kind"] == "numeric" and p["status"] == "active":
            if p.get("current") is None:
                lines.append(f"- **{p['id']}**: no current data → {p['source']}")
                continue
            fmt = (lambda v: f"{v:.2f}") if p["unit"] == "W/kg" else (lambda v: f"{v:g}")
            unit = f" {p['unit']}" if p["unit"] != "W/kg" else ""
            # athlete.json holds no per-value date: its file date is only an upper bound
            when = ("≤" if p["source"].startswith(("athlete.json", "ftp", "weight")) else "") + str(p["as_of"])
            lines.append(
                f"- **{p['id']}** {fmt(p['current'])}{unit} → {fmt(p['target_low'])}–{fmt(p['target_high'])}"
                f" · {p['fraction']:.0%} of the way, schedule says {p['expected_fraction']:.0%}"
                f" → **{p['pace']}** · as of {when}")
        elif p["kind"] == "event" and p["status"] == "active":
            lines.append(f"- **{p['id']}** in {p['days_left']} days ({p['target_date']})")
    return lines


if __name__ == "__main__":
    import sys, tempfile
    sys.path.insert(0, str(ROOT))
    # synthetic store: FTP up, weight down, ratio derived
    t = pathlib.Path(tempfile.mkdtemp())
    (t / "state").mkdir(); (t / "metrics").mkdir()
    (t / "metrics" / "athlete.json").write_text(json.dumps({"ftp_w": 214, "mass_lb": 170.0}))
    (t / "state" / "athlete.toml").write_text("""
[[goals]]
id = "ftp"
kind = "numeric"
unit = "W"
baseline = 200
baseline_date = 2026-01-01
target_low = 220
target_high = 240
target_date = 2027-01-01
current_source = ["athlete.json:ftp_w"]
status = "active"
[[goals]]
id = "weight"
kind = "numeric"
unit = "lb"
baseline = 180
baseline_date = 2026-01-01
target_low = 150
target_high = 160
target_date = 2027-01-01
current_source = ["daily.csv:weight_lb:mean7", "athlete.json:mass_lb"]
status = "active"
[[goals]]
id = "wkg"
kind = "numeric"
unit = "W/kg"
baseline = 2.5
baseline_date = 2026-01-01
target_low = 3.0
target_high = 3.2
target_date = 2027-01-01
current_source = ["goal:ftp/weight_kg"]
status = "active"
[[goals]]
id = "big-day"
kind = "event"
target_date = 2027-01-01
status = "active"
""")
    today = dt.date(2026, 7, 2)                      # 182 of 365 days → expected ≈ 0.499
    import os
    def backdate():                                  # the fixture "existed" before the test's today
        ts = dt.datetime(2026, 1, 1).timestamp()
        os.utime(t / "metrics" / "athlete.json", (ts, ts))
    backdate()
    r = {p["id"]: p for p in report(t, today)}
    # FTP: 214 is 14/30 of the way to 230 → 0.467, inside ±0.05 of 0.499 → on pace
    assert r["ftp"]["current"] == 214 and abs(r["ftp"]["fraction"] - 14 / 30) < 1e-3, r["ftp"]
    assert r["ftp"]["pace"] == "on pace", r["ftp"]
    # weight (direction down): no daily.csv → falls back to athlete.json 170; 10/25 = 0.4 → behind
    assert r["weight"]["current"] == 170 and r["weight"]["source"].startswith("athlete.json"), r["weight"]
    assert abs(r["weight"]["fraction"] - 0.4) < 1e-3 and r["weight"]["pace"] == "behind", r["weight"]
    # W/kg derived: 214 / (170 / 2.20462) = 2.775
    assert abs(r["wkg"]["current"] - 2.78) < 0.01, r["wkg"]
    assert r["big-day"]["days_left"] == 183, r["big-day"]
    # a fresh 7-day weight series wins over athlete.json
    rows = ["date,weight_lb"] + [f"2026-06-{d:02d},{166 + (d % 2)}" for d in range(26, 31)]
    (t / "metrics" / "daily.csv").write_text("\n".join(rows) + "\n")
    w = {p["id"]: p for p in report(t, today)}["weight"]
    assert w["source"].startswith("daily.csv") and abs(w["current"] - 166.4) < 0.01, w
    # like-for-like baseline: a 7-day mean as of baseline_date, blind to later readings
    rows += [f"2025-12-{d},{v}" for d, v in ((27, 178), (29, 180), (31, 179))] + ["2026-01-01,183"]
    (t / "metrics" / "daily.csv").write_text("\n".join(["date,weight_lb"] + sorted(rows[1:])) + "\n")
    g2 = load(t)
    for g in g2["goals"]:
        if g["id"] == "weight":
            g["baseline_from_source"] = True
    goals2 = {g["id"]: g for g in g2["goals"]}
    wb = progress(goals2["weight"], goals2, t, today)
    assert wb["baseline"] == 180.0 and "as of 2026-01-01" in wb["baseline_source"], wb   # mean(178,180,179,183)
    assert abs(wb["fraction"] - (166.4 - 180) / (155 - 180)) < 1e-3, wb
    # in-band beats pace
    (t / "metrics" / "athlete.json").write_text(json.dumps({"ftp_w": 230, "mass_lb": 170.0}))
    backdate()
    assert {p["id"]: p for p in report(t, today)}["ftp"]["pace"] == "in band"
    # a value with no history cannot answer for an earlier date
    assert {p["id"]: p for p in report(t, dt.date(2025, 12, 1))}["ftp"]["current"] is None
    assert summary_lines(t, today), "summary must render"
    print("goals self-test OK")
    if "--no-live" not in sys.argv and (ROOT / "state" / "athlete.toml").exists():
        print("\n".join(summary_lines()))
