"""The soybean foliar fit's pure rules (`pipeline/fit/soybean_foliar.py`): program classification, rate
checks, regions, the materiality rejudging without prices. Synthetic rows only: no export, no network."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from pipeline.fit import prepare, response
from pipeline.fit import soybean_foliar as sf
from pipeline.fit.prepare import Skip

ADJ = "crop oil concentrate;nonionic surfactant"


def row(products: str, timing: str, methods: str | None = None, **kw) -> pd.Series:
    base = {
        "yield_treated": 60.0,
        "yield_check": 55.0,
        "severity_treated": 1.0,
        "severity_check": 5.0,
        "products": products,
        "timing": timing,
        "methods": methods if methods is not None else " fb ".join("foliar" for _ in timing.split(" fb ")),
        "rate_status": "on",
        "adjuvants": ADJ,
        "unidentified": "",
    }
    return pd.Series(base | kw)


def test_single_spray():
    assert sf.classify(row("Delaro Complete", "R3")) == "Delaro Complete @ R3"
    assert sf.classify(row("Miravis Top", "R5")) == "Miravis Top @ R5"


def test_same_product_twice():
    r = row("Delaro Complete fb Delaro Complete", "R3 fb R5")
    assert sf.classify(r) == "Delaro Complete @ R3 fb R5"


def test_different_products_per_application():
    r = row("Xyway LFR fb Lucento", "planting [2x0] fb R3", "2x0 fb foliar")
    assert sf.classify(r) == "Xyway LFR @ at planting (2x0) fb Lucento @ R3"


def test_at_planting_alone():
    assert sf.classify(row("Xyway LFR", "planting [2x0]", "2x0")) == "Xyway LFR @ at planting (2x0)"


def test_adjuvants_dropped_and_adjuvant_only():
    assert sf.classify(row("Viatude + nonionic surfactant", "R3")) == "Viatude @ R3"
    assert isinstance(sf.classify(row("crop oil concentrate", "R3")), Skip)


def test_rate_off_label_left_out():
    out = sf.classify(row("Lucento", "R3", rate_status="off"))
    assert isinstance(out, Skip) and "label" in out.reason
    assert sf.classify(row("Lucento", "R3", rate_status="unchecked")) == "Lucento @ R3"


def test_equivalent_generics_pool():
    a = sf.classify(row("Echo 720 + Folicur + Topsin 4.5 FL", "R3"))
    b = sf.classify(row("Equus 720 SST + Folicur + Topsin 4.5 FL", "R3"))
    assert a == b == f"{sf.CHLOROTHALONIL_720} + Folicur + Topsin 4.5 FL @ R3"
    assert sf.classify(row("Equus 720 SST", "R3")) == f"{sf.CHLOROTHALONIL_720} @ R3"


def test_the_azoxystrobin_propiconazole_generics_are_one_program():
    """The maintainer, 2026-12-18: every generic grouped; branded Quilt Xcel and the old Quilt stay apart."""
    g = sf.classify(row("azoxystrobin & propiconazole (generic)", "R3"))
    assert g == "Generic (azoxystrobin + propiconazole) @ R3"
    assert sf.classify(row("Quilt Xcel", "R3")) == "Quilt Xcel @ R3"
    assert sf.classify(row("Quilt", "R3")) == "Quilt @ R3"
    # every generic with its ingredients is grouped the same way (the shared rule, `pipeline.fit.products`);
    # one the product list doesn't have is left out as unidentified, one without ingredients stays out
    assert sf.classify(row("tebuconazole (generic)", "R3")) == "Generic (tebuconazole) @ R3"
    assert isinstance(
        sf.classify(row("tebuconazole (generic)", "R3", unidentified="tebuconazole (generic)")), Skip
    )
    assert isinstance(sf.classify(row("(generic)", "R3")), Skip)


def test_left_out_products_and_rows():
    assert isinstance(sf.classify(row("Badge", "R3", unidentified="Badge")), Skip)
    assert isinstance(sf.classify(row("not recorded", "?")), Skip)
    assert isinstance(sf.classify(row("Lucento", "?")), Skip)
    assert isinstance(sf.classify(row("Lucento", "R3", yield_treated=np.nan)), Skip)
    assert isinstance(sf.classify(row("Lucento", "R3", severity_check=np.nan)), Skip)


def test_rate_status():
    labels = pd.DataFrame(
        {"rate_min": [3.0, 0.75], "rate_max": [5.5, 2.5], "rate_unit": ["fl oz/A", "lb/A"]},
        index=["Lucento", "Badge X2"],
    )
    assert prepare.rate_status("Lucento", "5", "fl oz/A", labels, sf.UNIT_TO_LABEL)[0] == "on"
    assert prepare.rate_status("Lucento", "5.55", "fl oz/A", labels, sf.UNIT_TO_LABEL)[0] == "on"  # within 1%
    assert prepare.rate_status("Lucento", "6", "fl oz/A", labels, sf.UNIT_TO_LABEL)[0] == "off"
    assert prepare.rate_status("Lucento", "", "fl oz/A", labels, sf.UNIT_TO_LABEL)[0] == "unknown"
    assert prepare.rate_status("Badge X2", "32", "oz/A", labels, sf.UNIT_TO_LABEL)[0] == "on"  # 2 lb/A
    assert prepare.rate_status("Lucento", "0.3", "pt/A", labels, sf.UNIT_TO_LABEL)[0] == "on"  # 4.8 fl oz/A
    assert prepare.rate_status("Trivapro", "13.7", "fl oz/A", labels, sf.UNIT_TO_LABEL)[0] == "unchecked"
    assert prepare.rate_status("Lucento", "5", "", labels, sf.UNIT_TO_LABEL)[0] == "unchecked"


def test_regions():
    s = pd.Series(["AL", "KY", "IA", "NC", "MO"])
    assert list(sf.region3(s)) == ["South", "Mid", "North", "Mid", "Mid"]
    assert [("South" if x in sf.SOUTH else "North") for x in s] == [
        "South",
        "South",
        "North",
        "South",
        "North",
    ]


def test_decided_constants():  # D39
    assert sf.CLASS_CUTS == [1.0, 5.0, 20.0] and len(sf.CLASS_LABELS) == 4
    assert sf.SCALE == "log"
    assert sf.ECON.threshold == response.MATERIAL_MIN and sf.ECON.costs == {}
    assert sf.ECON.revenue == pytest.approx(660.0)  # 55 bu/A × $12/bu
    assert sf.DEFAULTS_ECON == {"yield": 55.0, "price": 12.0, "application_cost": 10.0}
    assert sf.DAMAGE_KS == (2.5, 5.0, 10.0, 20.0, 50.0, 100.0)


def _mat(dnet: float, flips: float) -> response.Materiality:
    return response.Materiality(pd.DataFrame(), "High", dnet, flips, 0.0, 0.0, 2.0, True)


def test_rejudge_counts_the_dnet_clause_only():
    tests = {
        "a (intercept)": response.Test({"x": np.zeros(3)}, family="a"),
        "b (intercept)": response.Test({"y": np.zeros(3)}, family="b"),
        "inoc": response.Test({"z": np.zeros(3)}, kind="adjustment", family="inoc"),
    }
    base = {"loto_gain": 10.0, "loto_gain_se": 2.0, "detectable_gain": 5.7, "arbiter": "leave-site-out",
            "wald_p": 0.01}  # fmt: skip
    detail = {
        "a (intercept)": base | {"materiality": _mat(1.0, 0.5)},  # material only by flips
        "b (intercept)": base | {"materiality": _mat(3.0, 0.0)},  # material by |Δ net|
        "inoc": base | {"materiality": _mat(0.1, 0.0)},
    }
    t = pd.DataFrame(
        {"moderator": list(tests), "kind": ["moderator", "moderator", "adjustment"], "family": ["a", "b", "inoc"],
         "terms": [1, 1, 1], "loto_gain": [10.0, 10.0, 10.0], "material": [True, True, False],
         "passes": [True, True, True], "why": ["", "", ""]}
    )  # fmt: skip
    out = sf.rejudge(t, detail, tests)
    got = out.set_index("moderator")
    assert not got.loc["a (intercept)", "passes"] and not got.loc["a (intercept)", "adopted"]
    assert got.loc["b (intercept)", "passes"] and got.loc["b (intercept)", "adopted"]
    assert got.loc["inoc", "passes"] and got.loc["inoc", "adopted"]  # adjustments: materiality reported only


def test_ld_severity_sums_fls_and_sbs():
    ratings = pd.DataFrame(
        {
            "trial_id": ["t"] * 4,
            "plot": ["1", "1", "1", "2"],
            "rating": ["Foliar disease"] * 4,
            "measure": ["severity_pct"] * 4,
            "disease": [
                "frogeye leaf spot",
                "Septoria brown spot",
                "Cercospora leaf blight",
                "frogeye leaf spot",
            ],
            "value": ["2", "3", "40", "1"],
        }
    )
    ratings["date"] = ""
    ratings["subsample"] = ""
    out = sf.ld_severity(ratings, pd.DataFrame())
    v = out.set_index("plot")["value"]
    assert v["1"] == pytest.approx(5.0) and v["2"] == pytest.approx(1.0)
