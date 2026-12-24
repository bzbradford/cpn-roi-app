"""The soybean fit's program rules and design (synthetic rows; a smoke test on the build when present)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from pipeline import ingest
from pipeline.fit import prepare
from pipeline.fit import soybean as sb
from pipeline.fit.prepare import Skip


def row(**kw) -> pd.Series:
    base = {
        "trial_id": "t1",
        "trt": "2",
        "program": "Endura 8 oz/A @ R3",
        "products": "Endura",
        "timing": "R3",
        "methods": "ground",
        "yield_treated": 55.0,
        "yield_check": 50.0,
        "severity_treated": 10.0,
        "severity_check": 30.0,
        "app_notes": "",
        "rate_status": "on",
        "code_names": "",
        "not_applied": False,
        "adjuvants": "crop oil concentrate;nonionic surfactant",
    }
    return pd.Series({**base, **kw})


@pytest.mark.parametrize(
    ("kw", "expected"),
    [
        ({}, "Endura @ R3"),
        ({"timing": "V5"}, "Endura @ V4/V5"),
        ({"timing": "V4/V5"}, "Endura @ V4/V5"),
        (
            {"products": "Endura fb Endura", "timing": "R1 fb R3", "methods": "ground fb ground"},
            "Endura @ R1 fb R3",
        ),
        (
            {
                "products": "fluazinam (Omega 500F or Lektivar) fb Miravis Neo",
                "timing": "R1 fb R3",
                "methods": "ground fb ground",
            },
            "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3",
        ),
        (
            {"timing": "?", "app_notes": "timed by Sporecaster (white mold risk advisory)"},
            "Endura @ Sporecaster",
        ),
        ({"timing": "?", "app_notes": "timing as written: AfterPlanting"}, "Endura @ after planting"),
        (
            {"products": "Heads Up", "timing": "planting [seed treatment]", "methods": "seed treatment"},
            "Heads Up @ planting (seed treatment)",
        ),
        (
            {
                "products": "Heads Up fb Domark",
                "timing": "planting [seed treatment] fb R3",
                "methods": "seed treatment fb ground",
            },
            "Heads Up @ planting (seed treatment) fb Domark @ R3",
        ),
        ({"products": "Cobra + crop oil concentrate", "timing": "R1"}, "Cobra @ R1"),
        ({"products": "Delaro", "timing": "R1", "code_names": "USF0728"}, "USF0728 @ R1"),
        (
            {"products": "Propulse fb Delaro", "timing": "R1 fb R3", "code_names": "USF0728"},
            "Propulse @ R1 fb USF0728 @ R3",
        ),
        ({"products": "Delaro Complete", "code_names": "USF0728"}, "Delaro Complete @ R3"),
        ({"rate_status": "unknown"}, "Endura @ R3"),
        ({"rate_status": "unchecked"}, "Endura @ R3"),
    ],
)
def test_classify_programs(kw, expected):
    assert sb.classify(row(**kw)) == expected


@pytest.mark.parametrize(
    ("kw", "reason"),
    [
        ({"timing": "R3 [360 Undercover]", "methods": "360 Undercover"}, "360 Undercover"),
        ({"timing": "R1 fb R3 [drop nozzle]", "products": "Endura fb Endura"}, "drop-nozzle"),
        ({"timing": "?", "app_notes": "timing as written: SC or R3"}, "growth stage not recorded"),
        ({"timing": "?"}, "growth stage not recorded"),
        ({"rate_status": "off"}, "label range"),
        ({"not_applied": True}, "not applied"),
        ({"severity_check": np.nan}, "no white mold index"),
        ({"severity_treated": np.nan}, "no white mold index"),
        ({"yield_treated": np.nan}, "no yield"),
        ({"products": "crop oil concentrate"}, "adjuvant only"),
    ],
)
def test_classify_skips(kw, reason):
    out = sb.classify(row(**kw))
    assert isinstance(out, Skip) and reason in out.reason


def test_rate_status_against_label():
    labels = pd.DataFrame(
        {
            "rate_min": ["5.5", "1", "4", "10"],
            "rate_max": ["11", "2", "5", "16"],
            "rate_unit": ["oz/A", "lb/A", "pt/A", "g/cwt seed"],
        },
        index=["Endura", "Topsin M", "Phostrol", "Heads Up"],
    )
    assert prepare.rate_status("Endura", "8", "oz/A", labels, sb.UNIT_TO_LABEL)[0] == "on"
    assert prepare.rate_status("Endura", "12", "oz/A", labels, sb.UNIT_TO_LABEL)[0] == "off"
    assert prepare.rate_status("Topsin M", "20", "oz/A", labels, sb.UNIT_TO_LABEL)[0] == "on"  # 1.25 lb/A
    assert prepare.rate_status("Topsin M", "40", "oz/A", labels, sb.UNIT_TO_LABEL)[0] == "off"  # 2.5 lb/A
    assert prepare.rate_status("Phostrol", "64", "fl oz/A", labels, sb.UNIT_TO_LABEL)[0] == "on"  # 4 pt/A
    assert prepare.rate_status("Heads Up", "", "", labels, sb.UNIT_TO_LABEL)[0] == "unknown"
    assert prepare.rate_status("Heads Up", "3", "fl oz/A", labels, sb.UNIT_TO_LABEL)[0] == "unchecked"
    assert prepare.rate_status("NanoStress", "4", "", labels, sb.UNIT_TO_LABEL)[0] == "unchecked"


def test_annotate_from_export():
    df = pd.DataFrame({"trial_id": ["t1", "t1", "t1"], "trt": ["2", "3", "4"]})
    tr = pd.DataFrame(
        {
            "trial_id": ["t1"] * 5,
            "trt": ["1", "2", "3", "3", "4"],
            "trt_label": ["Nontreated", "Endura SC", "App1: USF0728-8-R1", "App1: USF0728-8-R1", "Cobra"],
            "application": [np.nan, "1", "1", "2", "1"],
            "product": ["Nontreated", "Endura", "Delaro", "Delaro", "Cobra"],
            "rate": [np.nan, "8", "8", "20", "8"],
            "rate_unit": [np.nan, "oz/A", "fl oz/A", "fl oz/A", "fl oz/A"],
            "notes": [np.nan, "timed by Sporecaster (white mold risk advisory)", np.nan, np.nan, np.nan],
        }
    )
    labels = pd.DataFrame(
        {
            "product": ["Endura", "Delaro", "Cobra"],
            "crop": ["soybean"] * 3,
            "rate_min": [5.5, 8, 6],
            "rate_max": [11, 11, 12.5],
            "rate_unit": ["oz/A", "fl oz/A", "fl oz/A"],
        }
    )
    products = pd.DataFrame({"product": ["Endura", "nonionic surfactant"], "type": ["fungicide", "adjuvant"]})
    plots = pd.DataFrame(
        {
            "trial_id": ["t1"] * 4,
            "trt": ["4", "4", "4", "2"],
            "excluded": [np.nan, np.nan, "Yes", np.nan],
            "notes": ["Cobra not applied", "Cobra not applied", np.nan, np.nan],
        }
    )
    a = sb.annotate(
        df, {"treatments": tr, "label-rates": labels, "products": products, "plots": plots}
    ).set_index("trt")
    assert a.loc["2", "app_notes"] == "timed by Sporecaster (white mold risk advisory)"
    assert a.loc["3", "code_names"] == "USF0728"
    assert a.loc["3", "rate_status"] == "off" and "Delaro 20" in a.loc["3", "rate_note"]
    assert a.loc["4", "not_applied"] and not a.loc["2", "not_applied"]  # the excluded plot doesn't count
    assert a.loc["2", "adjuvants"] == "nonionic surfactant"


def test_design_matches_the_app():
    # cpn_roi.roi: benefit = b0 + b1 (1 − θ) severity, severity as a proportion; DIX is 0–100
    design = sb.make_design(pd.Series({"P": 0.6}))
    assert design("P", {"severity": 40}) == pytest.approx([1.0, 0.16])


def test_ols_and_within_trial_slopes():
    x = np.array([0.0, 0.1, 0.2, 0.3])
    r = sb.ols(np.column_stack([np.ones(4), x]), 0.01 + 0.5 * x)
    assert (r["b0"], r["b1"]) == pytest.approx((0.01, 0.5))
    rows = pd.DataFrame(
        {
            "trial_id": ["a"] * 4 + ["b"] * 4,
            "disease_diff": [0, 0.1, 0.2, 0.3] * 2,
            "yield_benefit": [0, 0.1, 0.2, 0.3, 0.5, 0.5, 0.5, 0.5],
        }
    )
    s = sb.within_trial_slopes(rows)
    assert s["a"] == pytest.approx(1.0) and s["b"] == pytest.approx(0.0, abs=1e-12)


@pytest.mark.skipif(
    not (ingest.BUILD / "soybean" / "trials.csv").is_file()
    or not (ingest.DATA / sb.SYSTEM / "export.json").is_file(),
    reason="no soybean build or export",
)
def test_smoke_on_the_build():
    kept, left = sb.load_rows()
    assert "drop-nozzle or 360 Undercover spray (D14)" in left.index
    assert {"Endura @ R3", "Endura @ R1 fb R3", "Cobra @ V4/V5"} <= set(kept["published"])
    assert not kept["program"].str.contains("Undercover|drop nozzle").any()
