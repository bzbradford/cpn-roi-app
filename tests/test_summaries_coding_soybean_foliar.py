"""Soybean foliar's program components' coding (`pipeline.summaries.coding_soybean_foliar`), on made-up rows."""

import pandas as pd

from pipeline.summaries import components as C
from pipeline.summaries.coding_soybean_foliar import CODING, stage

TABLES = {
    "products": pd.DataFrame(
        {
            "product": ["Delaro Complete", "Topsin M", "Folicur", "Badge SC", "Maxentis", "Xyway LFR"],
            "type": ["fungicide"] * 6,
        }
    ),
    "ingredients": pd.DataFrame(
        {
            "product": [
                "Delaro Complete",
                "Delaro Complete",
                "Delaro Complete",
                "Topsin M",
                "Folicur",
                "Badge SC",
                "Xyway LFR",
            ],
            "moa_scheme": ["FRAC"] * 7,
            "moa_group": ["3", "7", "11", "1", "3", "M01", "3"],
        }
    ),
}
TYPES, GROUPS = C.product_parts(TABLES)


def comps(products: str, timing: str, methods: str = "foliar") -> set[str]:
    row = pd.Series({"products": products, "timing": timing, "methods": methods})
    return C.components(row, CODING, TYPES, GROUPS)


def test_stage_classes() -> None:
    assert stage("R3") == "at R3"
    assert stage("R4") == stage("R5") == "at R4–R5"  # the late protocol, sprayed at R4 by one site
    assert stage("R6.5") == "at R6 or later"
    assert stage("planting") == "at planting"
    assert stage("?") == "timing not recorded"
    assert set(map(stage, ["R1", "V4", "R2"])) <= set(CODING.stage_order)


def test_programs() -> None:
    assert comps("Delaro Complete", "R3") == {
        "FRAC 3: DMI (triazole)",
        "FRAC 7: SDHI",
        "FRAC 11: QoI (strobilurin)",
        "at R3",
    }
    assert comps("Delaro Complete fb Delaro Complete", "R3 fb R5", "foliar fb foliar") == {
        "FRAC 3: DMI (triazole)",
        "FRAC 7: SDHI",
        "FRAC 11: QoI (strobilurin)",
        "at R3",
        "at R4–R5",
        C.TWO_TIMINGS,
    }
    # the names kept as written: chlorothalonil (Echo, Equus), copper (Badge), no FRAC group (Oxidate)
    assert comps("Echo + Folicur + Topsin M", "R3") == {
        "FRAC M05: chlorothalonil",
        "FRAC 3: DMI (triazole)",
        "FRAC 1: MBC (thiophanate-methyl)",
        "at R3",
    }
    assert comps("Equus", "R3") == {"FRAC M05: chlorothalonil", "at R3"}
    assert comps("Badge", "R3") == comps("Badge SC", "R3") == {"FRAC M01: copper", "at R3"}
    assert comps("Oxidate", "R3") == {C.NO_GROUP, "at R3"}
    # unidentified: a draft product without ingredients, a code, a name the curation can't place
    for p in ("Maxentis", "SYG-1001", "Fortuna 75 WDG"):
        assert comps(p, "R3") == {C.UNKNOWN_FUNGICIDE, "at R3"}
    # a treatment whose product wasn't recorded: no chemistry, only its unknown timing
    assert comps("not recorded", "?") == {"timing not recorded"}
    # in-furrow at planting: no method component, the planting class marks it
    assert comps("Xyway LFR", "planting [2x0]", "2x0") == {"FRAC 3: DMI (triazole)", "at planting"}
