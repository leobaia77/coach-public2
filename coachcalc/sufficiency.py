"""Data sufficiency — say what the data can and cannot support BEFORE quoting a number.

The PHA paper's biggest single gain came here: a base model noticed missing or unreliable data
5% of the time, a planning step that checks for it 66%. This module makes the check code:
the data-analyst prints `verdict_line(...)` ahead of any metric, and the answer's confidence
follows the verdict.

    stream_sufficiency(stream)            a ride's per-sample stream
    series_sufficiency(points, ...)       a daily series (HRV nights, weigh-ins, sleep)
    freshness(last_iso, max_age_h, now)   has the device synced recently enough?
"""
from __future__ import annotations

import datetime as dt

from coachcalc.rideeval import continuous_blocks, moving_mask, _dt_list

MAX_PLAUSIBLE_W = 2000       # a non-sprinting amateur above this is a power-meter spike
HR_DROPOUT_S = 10            # HR missing or 0 for longer than this while moving = a dropout


def _runs(flags, dts):
    """Durations of consecutive True runs."""
    out, cur = [], 0.0
    for f, d in zip(flags, dts):
        if f:
            cur += d
        elif cur:
            out.append(cur); cur = 0.0
    if cur:
        out.append(cur)
    return out


def stream_sufficiency(stream: dict, expected_s: float | None = None) -> dict:
    """Coverage and artefacts of one ride stream. Verdict: ok / limited / insufficient."""
    pw = stream["power_w"]
    n = len(pw)
    dts = _dt_list(stream.get("dt", 1.0), n)
    mv = moving_mask(stream)
    moving_s = sum(d for d, m in zip(dts, mv) if m)
    t = stream.get("t")
    elapsed = (t[-1] - t[0] + dts[-1]) if t is not None and n else sum(dts)
    reasons, verdict = [], "ok"

    def cov(key):
        vals = stream.get(key)
        if vals is None:
            return None
        ok = sum(d for v, d, m in zip(vals, dts, mv) if m and v not in (None, 0))
        return ok / moving_s if moving_s else 0.0

    power_cov, hr_cov, cad_cov = cov("power_w"), cov("hr_bpm"), cov("cadence")
    spikes = sum(1 for v in pw if v and v > MAX_PLAUSIBLE_W)
    hr = stream.get("hr_bpm")
    dropouts = ([r for r in _runs([m and (h in (None, 0)) for h, m in zip(hr, mv)], dts) if r > HR_DROPOUT_S]
                if hr is not None else [])
    blocks = continuous_blocks(stream)

    if moving_s < 600:
        verdict = "insufficient"; reasons.append(f"only {moving_s/60:.0f} min of moving data")
    if expected_s and moving_s < 0.8 * expected_s:
        verdict = max(verdict, "limited", key=_rank); reasons.append(
            f"{moving_s/60:.0f} of ~{expected_s/60:.0f} expected min recorded")
    if power_cov is not None and power_cov < 0.9:
        verdict = max(verdict, "limited", key=_rank); reasons.append(f"power present {power_cov:.0%} of moving time")
    if hr is None:
        reasons.append("no HR stream — no decoupling or HR-at-power")
    elif hr_cov < 0.9 or dropouts:
        verdict = max(verdict, "limited", key=_rank)
        reasons.append(f"HR present {hr_cov:.0%}" + (f", {len(dropouts)} dropout(s) >{HR_DROPOUT_S}s" if dropouts else ""))
    if spikes:
        verdict = max(verdict, "limited", key=_rank); reasons.append(f"{spikes} power sample(s) >{MAX_PLAUSIBLE_W} W")
    stopped = max(0.0, elapsed - moving_s)
    if stopped >= 60:
        reasons.append(f"{stopped/60:.0f} min stopped — excluded; {len(blocks)} continuous block(s)")
    return {"verdict": verdict, "reasons": reasons, "moving_s": round(moving_s), "elapsed_s": round(elapsed),
            "stopped_s": round(stopped), "n_blocks": len(blocks), "power_coverage": _r(power_cov),
            "hr_coverage": _r(hr_cov), "cadence_coverage": _r(cad_cov), "hr_dropouts": len(dropouts),
            "power_spikes": spikes}


def series_sufficiency(points: dict, window_days: int, min_points: int, today: dt.date,
                       max_last_age_days: int = 2) -> dict:
    """points: {date: value or None}. Is there enough of a daily series to call a trend?"""
    lo = today - dt.timedelta(days=window_days - 1)
    have = sorted(d for d, v in points.items() if v is not None and lo <= d <= today)
    reasons, verdict = [], "ok"
    if len(have) < min_points:
        verdict = "insufficient"
        reasons.append(f"{len(have)} of {window_days} days have data (need ≥{min_points})")
    elif len(have) < window_days:
        reasons.append(f"{len(have)}/{window_days} days have data")
    last = have[-1] if have else None
    if last is None or (today - last).days > max_last_age_days:
        verdict = "insufficient" if last is None else max(verdict, "limited", key=_rank)
        reasons.append("no data in the window" if last is None else f"latest point {last} ({(today - last).days} d old)")
    if len(have) == 1:
        reasons.append("one point is not a trend")
    return {"verdict": verdict, "reasons": reasons, "n": len(have), "window_days": window_days,
            "last": last.isoformat() if last else None}


def freshness(last_iso: str | None, max_age_h: float, now: dt.datetime) -> dict:
    if not last_iso:
        return {"verdict": "insufficient", "reasons": ["never synced"], "age_h": None}
    last = dt.datetime.fromisoformat(last_iso.replace("Z", "+00:00"))
    age = (now - last).total_seconds() / 3600
    stale = age > max_age_h
    return {"verdict": "limited" if stale else "ok", "age_h": round(age, 1),
            "reasons": [f"last sync {age:.0f} h ago (> {max_age_h} h)"] if stale else []}


def verdict_line(name: str, res: dict) -> str:
    """One line the data-analyst prints before any number: 'DATA <name>: ok — reason; reason'."""
    return f"DATA {name}: {res['verdict']}" + (" — " + "; ".join(res["reasons"]) if res["reasons"] else "")


def _rank(v):
    return {"ok": 0, "limited": 1, "insufficient": 2}[v]


def _r(x):
    return None if x is None else round(x, 3)


if __name__ == "__main__":
    # clean 1-h ride
    ok = stream_sufficiency({"power_w": [220] * 3600, "hr_bpm": [140] * 3600, "speed_mps": [8.0] * 3600})
    assert ok["verdict"] == "ok" and ok["reasons"] == [], ok
    # a café stop, an HR dropout and a spike
    pw = [220] * 1800 + [0] * 900 + [220] * 1800
    pw[100] = 2500
    hr = [140] * 4500
    for i in range(2000, 2030):
        hr[i] = 0
    spd = [8.0] * 1800 + [0.0] * 900 + [8.0] * 1800
    s = stream_sufficiency({"power_w": pw, "hr_bpm": hr, "speed_mps": spd})
    assert s["verdict"] == "limited" and s["stopped_s"] == 900 and s["n_blocks"] == 2, s
    assert s["power_spikes"] == 1 and s["hr_dropouts"] == 0, s     # the dropout fell in the stop
    hr2 = [140] * 4500
    for i in range(3000, 3030):
        hr2[i] = 0
    s2 = stream_sufficiency({"power_w": [220] * 4500, "hr_bpm": hr2, "speed_mps": [8.0] * 4500})
    assert s2["hr_dropouts"] == 1 and s2["verdict"] == "limited", s2
    assert stream_sufficiency({"power_w": [200] * 300})["verdict"] == "insufficient"
    # daily series
    today = dt.date(2026, 10, 22)
    full = {today - dt.timedelta(days=i): 40.0 for i in range(7)}
    assert series_sufficiency(full, 7, 5, today)["verdict"] == "ok"
    sparse = {today - dt.timedelta(days=6): 40.0}
    r = series_sufficiency(sparse, 7, 5, today)
    assert r["verdict"] == "insufficient" and "one point is not a trend" in r["reasons"], r
    f = freshness("2026-10-21T08:00:00+00:00", 24, dt.datetime(2026, 10, 22, 12, tzinfo=dt.timezone.utc))
    assert f["verdict"] == "limited" and f["age_h"] == 28.0, f
    print(verdict_line("10/18 ride (synthetic)", s))
    print("sufficiency self-test OK")
