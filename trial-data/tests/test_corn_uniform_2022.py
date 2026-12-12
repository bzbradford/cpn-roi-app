"""The 2022 uniform-trial adapter's helpers. No data files needed."""

from __future__ import annotations

from datetime import date, datetime

from curation.adapters.common import CleanTrial
from curation.adapters.corn_uniform_2022 import fix_codes, fix_treatment, header_key, yes_no


def test_headers() -> None:
    assert header_key("Treatment code (use codes on tab)") == ("code", None)
    assert header_key("Fungcide") == ("fungicide", None)
    assert header_key("Fungicide class") == ("class", None)
    assert header_key("Tertiay disease severity %") == ("sev3", None)
    assert header_key("Primary disease Severity (%) Rating 8/12/22") == ("sev1", date(2022, 8, 12))
    assert header_key(datetime(2022, 8, 22)) == ("sev1", date(2022, 8, 22))
    assert header_key("Bizarro Spot ") == ("named:Bizarro spot", None)
    assert header_key("Plot wt.") is None


def test_yes_no() -> None:
    assert yes_no("Y") == ("Yes", None)
    assert yes_no("NO") == ("No", None)
    assert yes_no("Yes (GLS only)") == ("Yes", "GLS only")


def test_repeated_codes_become_the_second_half() -> None:
    codes = {
        1: ("Nontreated", None),
        2: ("Headline Amp", "V12"),
        7: ("Nontreated", None),
        8: ("Headline Amp", "VT"),
    }
    rows = [
        {"code": 1, "rep": 1, "timing": None},
        {"code": 2, "rep": 1, "timing": "V12"},
        {"code": 1, "rep": 1, "timing": None},
        {"code": 2, "rep": 1, "timing": "VT"},
    ]
    fix_codes(CleanTrial("corn-foliar", {}), rows, codes)
    assert [r["code"] for r in rows] == [1, 2, 7, 8]


def test_frac_groups_in_the_rate_column() -> None:
    ct = CleanTrial("corn-foliar", {})
    assert fix_treatment(ct, 2, "Headline Amp", "3+11", "V12") == (None, "V12")
    assert fix_treatment(ct, 2, "Headline Amp", 10, "V12") == (10, "V12")
