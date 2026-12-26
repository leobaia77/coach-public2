"""
Ride-evaluation math (Appendix B) — the single deterministic source of truth for every
number a ride report cites. Report scripts (reports/generate_*.py) should import this
instead of recomputing NP/decoupling/terrain inline, so two rides never use subtly
different formulas.

Reuses the tested bikeplan primitives (normalized_power, tss, mean_max_power,
gradient_distribution) and adds Pw:HR decoupling + a one-call evaluate_ride() wrapper.
Operates on per-sample stream arrays the coach pulls from Garmin/Strava.

Stopped time (fixed 2026-10-22, flag `rideeval-stopped-time`): a raw stream includes the
café stop. Left in, it drags average power down, inflates VI and decoupling, and lets a mean-max
window span a stop (a "best" that was never ridden). evaluate_ride now
  - keeps only MOVING samples for duration, average, NP, IF, TSS, VI and decoupling, and
  - computes the mean-max curve inside CONTINUOUS blocks only (split wherever the recording
    gap or a stationary run exceeds `gap_s`), taking the best across blocks.
Moving comes from the stream's `moving` flags (Strava `moving`), else speed > 0.5 m/s, else
all samples. Block breaks come from `t` (elapsed seconds per sample), else from per-sample
`dt` gaps, plus stationary runs.
"""
from __future__ import annotations
from bikeplan.physics import normalized_power, tss as _tss
from bikeplan.analyze import mean_max_power, gradient_distribution

STOP_SPEED_MPS = 0.5     # below ~1.8 km/h the bike is stopped (track-stands included)
GAP_S = 30               # recording gap or stationary run longer than this = a stop
DECOUPLING_BANDS = ((-0.02, 0.02), (0.02, 0.06), (0.06, 0.09), (0.09, 0.12), (0.12, 1.0))
MIN_BAND_S = 300         # a band needs 5 min of riding to say anything about drift


def _dt_list(dt, n):
    return [float(dt)] * n if isinstance(dt, (int, float)) else [float(d) for d in dt[:n]]


def _resample_1hz(values, dt_list):
    """Repeat each sample for its dt (rounded, min 1 s) so downstream windowed math
    (30 s NP window, mean-max, half-splits) sees a ~1 Hz stream regardless of the
    recording interval."""
    if all(abs(d - 1.0) < 1e-9 for d in dt_list):
        return list(values)
    out = []
    for v, d in zip(values, dt_list):
        out.extend([v] * max(1, int(round(d))))
    return out


def decoupling(power_w, hr_bpm, dt=1.0) -> float:
    """Pw:HR decoupling %: how much aerobic efficiency (power/HR) fell from the first half
    to the second (halves split by ride TIME, honouring dt). >5% developing, >10% base
    needs work. Positive = HR drifted up for the same power (fatigue).
    Only meaningful on steady efforts; on variable terrain use decoupling_banded."""
    n = min(len(power_w), len(hr_bpm))
    dts = _dt_list(dt, n)
    pw = _resample_1hz(power_w[:n], dts)
    hr = _resample_1hz(hr_bpm[:n], dts)
    n = len(pw)
    if n < 4:
        return 0.0
    half = n // 2
    def ef(a, b):
        p = sum(pw[a:b]); h = sum(hr[a:b])
        return (p / (b - a)) / (h / (b - a)) if h > 0 else 0.0
    ef1, ef2 = ef(0, half), ef(half, n)
    return round((ef1 - ef2) / ef1 * 100, 1) if ef1 > 0 else 0.0


def decoupling_banded(power_w, hr_bpm, grade, dt=1.0, bands=DECOUPLING_BANDS, min_band_s=MIN_BAND_S):
    """Decoupling computed WITHIN gradient bands, then time-weighted.

    A naive first-half/second-half split on a hilly ride compares climbing in one half with
    flat or descending in the other and reads terrain as fatigue (naive can read high while each band is steady). Each band's samples, in time order, are split
    in two halves by time. Descents are excluded. Returns
    {"bands": {"lo..hi": pct or None}, "weighted_pct": float or None, "band_s": {...}}."""
    n = min(len(power_w), len(hr_bpm), len(grade))
    dts = _dt_list(dt, n)
    per_band, secs = {}, {}
    for lo, hi in bands:
        idx = [i for i in range(n) if lo <= grade[i] < hi]
        key = f"{lo:+.0%}..{hi:+.0%}" if hi < 1 else f"{lo:+.0%}+"
        t = sum(dts[i] for i in idx)
        secs[key] = round(t)
        if t < min_band_s:
            per_band[key] = None
            continue
        per_band[key] = decoupling([power_w[i] for i in idx], [hr_bpm[i] for i in idx],
                                   [dts[i] for i in idx])
    used = [(per_band[k], secs[k]) for k in per_band if per_band[k] is not None]
    w = sum(s for _, s in used)
    return {"bands": per_band, "band_s": secs,
            "weighted_pct": round(sum(v * s for v, s in used) / w, 1) if w else None}


def _stream_segments(stream, dt):
    """Adapt a per-sample stream to gradient_distribution's segment shape."""
    grade = stream.get("grade"); sp = stream.get("speed_mps"); pw = stream["power_w"]
    n = len(pw)
    if isinstance(dt, (int, float)):
        dt = [float(dt)] * n
    segs = []
    for i in range(n):
        v = sp[i] if sp else 0.0
        segs.append({"grade": grade[i] if grade else 0.0, "length_m": v * dt[i],
                     "power_w": pw[i], "speed_mps": v, "time_s": dt[i]})
    return segs


def moving_mask(stream) -> list[bool]:
    n = len(stream["power_w"])
    if stream.get("moving") is not None:
        return [bool(x) for x in stream["moving"][:n]]
    if stream.get("speed_mps") is not None:
        return [(v or 0.0) > STOP_SPEED_MPS for v in stream["speed_mps"][:n]]
    return [True] * n


def continuous_blocks(stream, gap_s=GAP_S) -> list[tuple[int, int]]:
    """[start, end) index ranges of continuous moving riding. Breaks at a recording gap
    > gap_s (from `t`, else per-sample `dt`) and at a stationary run > gap_s."""
    n = len(stream["power_w"])
    mv = moving_mask(stream)
    t = stream.get("t")
    dts = _dt_list(stream.get("dt", 1.0), n)
    out, start, still = [], None, 0.0
    for i in range(n):
        gap = (t[i] - t[i - 1]) if (t is not None and i > 0) else dts[i]
        if gap > gap_s and start is not None:
            out.append((start, i)); start = None
        if mv[i]:
            if start is None:
                start = i
            still = 0.0
        else:
            still += dts[i]
            if still > gap_s and start is not None:
                # end the block at the first stationary sample of this run
                j = i
                while j > start and not mv[j - 1]:
                    j -= 1
                out.append((start, j)); start = None
    if start is not None:
        out.append((start, n))
    return [(a, b) for a, b in out if b - a >= 5]


def _best_across_blocks(pw, dts, blocks):
    best = {}
    for a, b in blocks:
        mm = mean_max_power(_resample_1hz(pw[a:b], dts[a:b]), dt=1.0)
        for d, v in mm.items():
            if d == "_ride_s" or v is None:
                continue
            best[d] = max(best.get(d) or 0, v)
    durations = [k for k in mean_max_power([0.0], dt=1.0) if k != "_ride_s"]
    out = {d: best.get(d) for d in durations}
    out["_longest_block_s"] = max((round(sum(dts[a:b])) for a, b in blocks), default=0)
    out["_ride_s"] = round(sum(sum(dts[a:b]) for a, b in blocks))   # kept: the dashboard reads it
    return out


def evaluate_ride(stream, ftp_w: float, mass_kg: float | None = None) -> dict:
    """Full deterministic metric set for a ride, on MOVING time.
    stream: {'power_w':[...], optional 'hr_bpm','speed_mps','grade','dt','t','moving'}.
    Returns NP/IF/TSS/VI, avg/max power, W/kg, continuous-block mean-max curve,
    decoupling (naive + gradient-banded), terrain distribution, and moving/stopped time."""
    pw_all = stream["power_w"]
    n_all = len(pw_all)
    dt_all = _dt_list(stream.get("dt", 1.0), n_all)
    mv = moving_mask(stream)
    keep = [i for i in range(n_all) if mv[i]]
    pw = [pw_all[i] for i in keep]
    dt_list = [dt_all[i] for i in keep]
    n = len(pw)
    dur_s = sum(dt_list)
    avg = sum(pw[i] * dt_list[i] for i in range(n)) / dur_s if dur_s else 0.0
    pw_1hz = _resample_1hz(pw, dt_list)
    np_ = normalized_power(pw_1hz)
    if_ = np_ / ftp_w if ftp_w else 0.0
    blocks = continuous_blocks(stream)
    t = stream.get("t")
    elapsed = (t[-1] - t[0] + dt_all[-1]) if t is not None and n_all else sum(dt_all)
    out = {
        "duration_s": round(dur_s),
        "elapsed_s": round(elapsed),
        "stopped_s": round(max(0.0, elapsed - dur_s)),
        "n_blocks": len(blocks),
        "avg_power_w": round(avg),
        "max_power_w": round(max(pw)) if pw else 0,
        "np_w": round(np_),
        "if": round(if_, 3),
        "vi": round(np_ / avg, 3) if avg else 0.0,        # variability index
        "tss": round(_tss(np_, if_, dur_s, ftp_w)) if ftp_w else None,
        "work_kj": round(avg * dur_s / 1000),
        "peak_power_curve": _best_across_blocks(pw_all, dt_all, blocks),
    }
    if mass_kg:
        out["wkg_avg"] = round(avg / mass_kg, 2)
        out["wkg_np"] = round(np_ / mass_kg, 2)
    if stream.get("hr_bpm"):
        hr = [stream["hr_bpm"][i] for i in keep if i < len(stream["hr_bpm"])]
        m = min(len(hr), n)
        hr_dur = sum(dt_list[:m])
        out["avg_hr"] = round(sum(hr[i] * dt_list[i] for i in range(m)) / hr_dur) if hr_dur else 0
        out["decoupling_pct"] = decoupling(pw[:m], hr[:m], dt_list[:m])
        if stream.get("grade") is not None:
            g = [stream["grade"][i] for i in keep][:m]
            out["decoupling_banded"] = decoupling_banded(pw[:m], hr[:m], g, dt_list[:m])
    if stream.get("grade") is not None and stream.get("speed_mps") is not None:
        moving_stream = {"power_w": pw, "grade": [stream["grade"][i] for i in keep],
                         "speed_mps": [stream["speed_mps"][i] for i in keep]}
        out["terrain"] = gradient_distribution(_stream_segments(moving_stream, dt_list))
    return out


if __name__ == "__main__":
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    # synthetic Z2 ride that decouples: steady 200 W, HR drifts 130 -> 145 (fatigue)
    n = 3600
    power = [200] * n
    hr = [130 + int(15 * i / n) for i in range(n)]
    grade = [0.0] * 1800 + [0.05] * 900 + [-0.05] * 900
    speed = [9.0] * 1800 + [5.0] * 900 + [14.0] * 900
    stream = {"power_w": power, "hr_bpm": hr, "grade": grade, "speed_mps": speed, "dt": 1.0}
    ev = evaluate_ride(stream, ftp_w=250, mass_kg=75)
    assert ev["np_w"] == 200 and ev["avg_power_w"] == 200, ev   # steady -> NP≈avg, VI≈1
    assert ev["vi"] == 1.0, ev
    assert ev["decoupling_pct"] > 5, ev                          # HR drift caught
    assert "climb" in ev["terrain"] or "steep climb" in ev["terrain"], ev["terrain"]
    assert ev["tss"] is not None and ev["wkg_np"] == round(200/75, 2), ev
    assert ev["stopped_s"] == 0 and ev["n_blocks"] == 1, ev
    # a surgy ride has VI > 1
    surgy = {"power_w": ([100]*1800 + [300]*1800)}
    assert evaluate_ride(surgy, ftp_w=250)["vi"] > 1.03
    # dt-awareness: a 30 s-sampled recording must evaluate like its 1 Hz expansion
    alt = {"power_w": [100, 300] * 60, "hr_bpm": [120, 150] * 60, "dt": 30.0}
    alt_1hz = {"power_w": [p for p in [100, 300] * 60 for _ in range(30)],
               "hr_bpm": [h for h in [120, 150] * 60 for _ in range(30)], "dt": 1.0}
    ea, e1 = evaluate_ride(alt, ftp_w=250), evaluate_ride(alt_1hz, ftp_w=250)
    assert ea["np_w"] == e1["np_w"] and ea["duration_s"] == e1["duration_s"], (ea, e1)
    assert ea["avg_hr"] == e1["avg_hr"] == 135, (ea["avg_hr"], e1["avg_hr"])
    assert ea["decoupling_pct"] == e1["decoupling_pct"], (ea, e1)
    assert ea["peak_power_curve"][30] == e1["peak_power_curve"][30] == 300, ea["peak_power_curve"]

    # STOPPED TIME (the café-stop bug): 20 min at 250 W, a 15-min café stop (0 W, 0 m/s), 20 min at 250 W
    ride = [250] * 1200 + [0] * 900 + [250] * 1200
    spd = [8.0] * 1200 + [0.0] * 900 + [8.0] * 1200
    st = {"power_w": ride, "speed_mps": spd, "hr_bpm": [150] * 3300, "dt": 1.0}
    es = evaluate_ride(st, ftp_w=250)
    assert es["duration_s"] == 2400 and es["stopped_s"] == 900, es       # moving time only
    assert es["avg_power_w"] == 250 and es["np_w"] == 250 and es["vi"] == 1.0, es
    assert es["n_blocks"] == 2, es
    # mean-max may not span the stop: the 30-min best does not exist in one continuous block
    assert es["peak_power_curve"][1200] == 250 and es["peak_power_curve"][3600] is None, es
    assert es["peak_power_curve"]["_longest_block_s"] == 1200, es
    # timer paused (Edge auto-pause): elapsed-time stream jumps 600 s, no stationary samples
    t = list(range(1200)) + [1800 + i for i in range(1200)]
    ep = evaluate_ride({"power_w": [240] * 2400, "t": t, "dt": 1.0}, ftp_w=250)
    assert ep["n_blocks"] == 2 and ep["stopped_s"] == 600, ep
    assert ep["peak_power_curve"][1200] == 240 and ep["peak_power_curve"][3600] is None, ep

    # BANDED DECOUPLING (the terrain artifact): steady climbing then steady flat, no fatigue at all.
    # On the climb he rides 280 W @ HR 160; on the flat 200 W @ HR 140. Naive halves read the
    # terrain switch as fatigue; within each band power/HR never changes.
    pw2 = [280] * 1800 + [200] * 1800
    hr2 = [160] * 1800 + [140] * 1800
    g2 = [0.08] * 1800 + [0.0] * 1800
    naive = decoupling(pw2, hr2)
    banded = decoupling_banded(pw2, hr2, g2)
    assert naive > 10, naive
    assert banded["weighted_pct"] == 0.0 and banded["bands"]["+6%..+9%"] == 0.0, banded
    print("NP", ev["np_w"], "IF", ev["if"], "VI", ev["vi"], "TSS", ev["tss"],
          "decoup", ev["decoupling_pct"], "%", "W/kg-NP", ev["wkg_np"])
    print("stopped-time ride:", {k: es[k] for k in ("duration_s", "stopped_s", "n_blocks", "np_w", "vi")})
    print("banded decoupling:", banded["weighted_pct"], "% vs naive", naive, "%")
    print("rideeval self-test OK")
