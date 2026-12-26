"""Population reference values, each with its source — context for HIS numbers, never a target
on its own.

The PHA paper's data-science agent placed personal numbers against population tables (wearable
percentiles by age and sex). We have no population dataset, so this module carries only
published, citable reference values. Rule: no value goes in here without a `source` a reader can
check; anything else is the coach's judgment and belongs in a rule node.
"""
from __future__ import annotations

# ── Cycling: FTP ratings (W/kg) ─────────────────────────────────────────────────────────────
# Garmin "FTP Ratings" table (Edge / Fenix manuals), which cites Allen & Coggan, Training and
# Racing with a Power Meter (2010). The Edge shows the same label on the device.
FTP_RATINGS = {
    "source": "Garmin FTP Ratings (Edge 530 manual), after Allen & Coggan 2010 — "
              "https://www8.garmin.com/manuals/webhelp/edge530/EN-US/GUID-1F58FA8E-09FF-4E51-B9B4-C4B83ED1D6CE.html",
    "male": [("Superior", 5.05), ("Excellent", 3.93), ("Good", 2.79), ("Fair", 2.23), ("Untrained", 0.0)],
    "female": [("Superior", 4.30), ("Excellent", 3.33), ("Good", 2.36), ("Fair", 1.90), ("Untrained", 0.0)],
}


def ftp_rating(wkg: float, sex: str = "male") -> dict:
    tiers = FTP_RATINGS[sex]
    for i, (label, lo) in enumerate(tiers):
        if wkg >= lo:
            hi = tiers[i - 1][1] if i else None
            nxt = {"label": tiers[i - 1][0], "at_wkg": hi, "gap_wkg": round(hi - wkg, 2)} if i else None
            return {"label": label, "band": (lo, hi), "next": nxt, "source": FTP_RATINGS["source"]}
    raise ValueError(wkg)


# ── Lipids (mg/dL) ──────────────────────────────────────────────────────────────────────────
# NCEP ATP III (2002) classification — the familiar lab-report categories.
ATP3_SOURCE = "NCEP ATP III Final Report, Circulation 2002;106:3143 (Table II.2-1 / ATP III classification)"
LDL_ATP3 = [("optimal", 0), ("near optimal", 100), ("borderline high", 130), ("high", 160), ("very high", 190)]
TG_ATP3 = [("normal", 0), ("borderline high", 150), ("high", 200), ("very high", 500)]
HDL_LOW_MALE = 40
# ESC/EAS 2019 dyslipidaemia guideline: ApoB targets by cardiovascular risk tier (mg/dL).
APOB_ESC_SOURCE = "2019 ESC/EAS Guidelines for the management of dyslipidaemias, Eur Heart J 2020;41:111"
APOB_ESC_TARGETS = {"very high risk": 65, "high risk": 80, "moderate risk": 100}


def _band(value, table):
    label = table[0][0]
    for name, lo in table:
        if value >= lo:
            label = name
    return label


def lipid_context(ldl=None, tg=None, hdl=None, apob=None) -> dict:
    out = {"sources": [ATP3_SOURCE, APOB_ESC_SOURCE]}
    if ldl is not None:
        out["ldl"] = _band(ldl, LDL_ATP3)
    if tg is not None:
        out["tg"] = _band(tg, TG_ATP3)
    if hdl is not None:
        out["hdl"] = "low" if hdl < HDL_LOW_MALE else "not low"
    if apob is not None:
        out["apob_meets"] = [tier for tier, t in APOB_ESC_TARGETS.items() if apob < t]
        out["apob_above"] = [tier for tier, t in APOB_ESC_TARGETS.items() if apob >= t]
    return out


# ── Glucose (CGM) ───────────────────────────────────────────────────────────────────────────
# Battelino et al., International Consensus on Time in Range, Diabetes Care 2019;42:1593.
# The same thresholds are the constants in coachcalc.glucose (HYPO_L1 / HYPO_L2).
CGM_SOURCE = "Battelino T et al. Diabetes Care 2019;42(8):1593-1603 (International Consensus on Time in Range)"
CGM = {"level1_hypo_lt": 70, "level2_hypo_lt": 54, "range_low": 70, "range_high": 180}


if __name__ == "__main__":
    r = ftp_rating(2.60)                                       # a "Fair" rider one band below "Good"
    assert r["label"] == "Fair" and r["next"]["label"] == "Good" and r["next"]["at_wkg"] == 2.79, r
    assert ftp_rating(3.10)["label"] == "Good"                
    assert ftp_rating(5.05)["label"] == "Superior" and ftp_rating(5.05)["next"] is None
    assert ftp_rating(2.0)["label"] == "Untrained"
    lc = lipid_context(ldl=175, tg=120, hdl=45, apob=132)    # synthetic panel
    assert lc["ldl"] == "high" and lc["tg"] == "normal" and lc["hdl"] == "not low", lc
    assert lc["apob_meets"] == [] and set(lc["apob_above"]) == set(APOB_ESC_TARGETS), lc
    assert lipid_context(apob=90)["apob_meets"] == ["moderate risk"]
    from coachcalc.glucose import HYPO_L1, HYPO_L2
    assert (HYPO_L1, HYPO_L2) == (CGM["level1_hypo_lt"], CGM["level2_hypo_lt"])
    print(f"FTP rating at 2.60 W/kg: {r['label']} "
          f"(Good from {r['next']['at_wkg']}, +{r['next']['gap_wkg']} W/kg)")
    print("norms self-test OK")
