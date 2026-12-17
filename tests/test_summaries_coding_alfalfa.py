"""Alfalfa's program components (`pipeline.summaries.coding_alfalfa`), on made-up rows."""

import pandas as pd

from pipeline.summaries import components as C
from pipeline.summaries.coding_alfalfa import CODING, alfalfa_stage, before_this_cut

TABLES = {
    "products": pd.DataFrame(
        {
            "product": ["Headline", "Fontelis", "Priaxor", "Serenade ASO", "MBI106-12", "Induce"],
            "type": ["fungicide", "fungicide", "fungicide", "biological", "experimental", "adjuvant"],
        }
    ),
    "ingredients": pd.DataFrame(
        {
            "product": ["Headline", "Fontelis", "Priaxor", "Priaxor", "Serenade ASO"],
            "moa_scheme": ["FRAC"] * 5,
            "moa_group": ["11", "7", "7", "11", "BM02"],
        }
    ),
}
TYPES, GROUPS = C.product_parts(TABLES)
QOI, SDHI = "FRAC 11: QoI (strobilurin)", "FRAC 7: SDHI"


def comps(products: str, timing: str, harvest: int) -> set[str]:
    row = pd.Series({"products": products, "timing": timing, "methods": None, "harvest": harvest})
    return C.components(row, CODING, TYPES, GROUPS)


def test_stage_classes():
    assert alfalfa_stage("before cut 1") == "at cut 1"
    assert alfalfa_stage(" before cut 4 ") == "at cut 4"
    assert alfalfa_stage("at harvest") == "timing not recorded"
    assert CODING.stage_order[:4] == ("at cut 1", "at cut 2", "at cut 3", "at cut 4")


def test_only_the_spray_before_the_rows_cut_counts():
    timing = "before cut 1 fb before cut 2 fb before cut 3"
    row = pd.Series({"harvest": 2})
    assert before_this_cut(row, timing.split(" fb ")) == [1]
    # Fontelis before cut 2 only: the Headline before cuts 1 and 3 doesn't count for cut 2
    assert comps("Headline fb Fontelis fb Headline", timing, 2) == {SDHI, "at cut 2"}
    assert comps("Headline fb Fontelis fb Headline", timing, 3) == {QOI, "at cut 3"}


def test_one_class_per_row_so_never_two_timings():
    timing = "before cut 1 fb before cut 2 fb before cut 3"
    for cut in (1, 2, 3):
        got = comps("Priaxor fb Priaxor fb Priaxor", timing, cut)
        assert got == {QOI, SDHI, f"at cut {cut}"}
        assert C.TWO_TIMINGS not in got


def test_no_spray_before_the_cut_has_no_component():
    # sprayed before cut 1 only: cut 2 has nothing of its own
    assert comps("Serenade ASO", "before cut 1", 2) == set()
    # first spray before cut 2: cut 1 has none
    assert comps("Priaxor fb Priaxor", "before cut 2 fb before cut 3", 1) == set()


def test_products_and_unidentified_codes():
    assert comps("Serenade ASO", "before cut 1", 1) == {"FRAC BM02: biological (FRAC BM02)", "at cut 1"}
    assert comps("MBI106-12 + Induce", "before cut 1", 1) == {C.UNKNOWN_FUNGICIDE, "at cut 1"}
    assert comps("Fontelis + Headline", "before cut 4", 4) == {QOI, SDHI, "at cut 4"}
