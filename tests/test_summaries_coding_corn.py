"""Corn's program components (`pipeline.summaries.coding_corn`): stage classes and coded programs, on made-up
rows."""

import pandas as pd
import pytest

from pipeline.summaries import coding_corn as K
from pipeline.summaries import components as C

TABLES = {
    "products": pd.DataFrame(
        {
            "product": ["Trivapro", "Headline AMP", "Xyway LFR", "Impact SIX", "VJR90", "Topguard EQ"],
            "type": ["fungicide", "fungicide", "fungicide", "other", "experimental", "fungicide"],
        }
    ),
    "ingredients": pd.DataFrame(
        {
            "product": [
                *["Trivapro"] * 3,
                *["Headline AMP"] * 2,
                "Xyway LFR",
                *["Topguard EQ"] * 2,
            ],
            "moa_scheme": ["FRAC"] * 8,
            "moa_group": ["3", "7", "11", "3", "11", "3", "3", "11"],
        }
    ),
}
TYPES, GROUPS = C.product_parts(TABLES)
DMI, SDHI, QOI = "FRAC 3: DMI (triazole)", "FRAC 7: SDHI", "FRAC 11: QoI (strobilurin)"


def comps(products: str, timing: str, methods: str = "") -> set[str]:
    row = pd.Series({"products": products, "timing": timing, "methods": methods or None})
    return C.components(row, K.CODING, TYPES, GROUPS)


@pytest.mark.parametrize(
    ("stage", "cls"),
    [
        ("planting", K.PLANTING),
        ("V5", K.EARLY_V),
        ("V6", K.EARLY_V),
        ("V8", K.EARLY_V),
        ("V10", K.LATE_V),
        ("V15", K.LATE_V),
        ("VT", K.VT_R1),
        ("VT/R1", K.VT_R1),
        ("R1", K.VT_R1),
        ("R2", K.R2),
        ("R3", K.R3_LATER),
        ("R4", K.R3_LATER),
        ("?", K.NOT_RECORDED),
    ],
)
def test_stage_classes(stage: str, cls: str) -> None:
    assert K.corn_stage(stage) == cls
    assert cls in K.CODING.stage_order


def test_coded_programs() -> None:
    assert comps("Trivapro", "VT/R1", "foliar") == {DMI, SDHI, QOI, K.VT_R1}
    assert comps("Headline AMP", "R3", "foliar") == {DMI, QOI, K.R3_LATER}
    # Xyway in-furrow, then a foliar spray: two timings; in-furrow is the baseline placement
    assert comps("Xyway LFR fb Topguard EQ", "planting [in-furrow] fb VT", "in-furrow fb foliar") == {
        DMI,
        QOI,
        K.PLANTING,
        K.VT_R1,
        C.TWO_TIMINGS,
    }
    assert comps("Xyway LFR", "planting [2x2]", "2x2") == {DMI, K.PLANTING, K.BESIDE_ROW}
    assert comps("Xyway LFR", "planting [2x0]", "2x0") == {DMI, K.PLANTING, K.BESIDE_ROW}
    # a 2025 additive with a foliar fungicide; an experimental code without ingredients
    assert comps("Impact SIX + Headline AMP", "V5") == {
        "other product (not a fungicide)",
        DMI,
        QOI,
        K.EARLY_V,
    }
    assert comps("VJR90", "?") == {C.UNKNOWN_FUNGICIDE, K.NOT_RECORDED}
    # VT and R1 are one class: a VT fb R1 program is not two timings
    assert C.TWO_TIMINGS not in comps("Trivapro fb Trivapro", "VT fb R1")
    assert C.TWO_TIMINGS in comps("Trivapro fb Trivapro", "V10 fb R1")
