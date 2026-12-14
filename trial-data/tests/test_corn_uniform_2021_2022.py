from datetime import date

from curation.adapters.common import treatment
from curation.adapters.corn_uniform_2021_2022 import (
    canonical,
    codes_by_runs,
    date_series,
    disease,
    header_key,
    is_check,
    is_fill,
    majority,
)


def test_headers_with_dates_and_notes() -> None:
    assert header_key("Primary disease Severity (%) rating collected 8/17/21", 2021).when == date(2021, 8, 17)
    assert header_key("Primary disease Severity (%) Rated 7/11/22", 2022).when == date(2022, 7, 11)
    k = header_key("Primary disease Severity (%) 6/18", 2021)
    assert (k.key, k.when) == ("sev1", date(2021, 6, 18))
    k = header_key("Primary disease Severity (%) 28 daa VT", 2021)
    assert (k.key, k.when, k.note) == ("sev1", None, "28 days after the VT application")
    assert header_key("Secondar disease Severity (%) 7/6", 2021).key == "sev2"
    assert header_key("MISC. NCLB and Tar spot in plots - included in total disease", 2021).key == "misc"
    assert header_key("SCLB", 2022).key == "named:southern corn leaf blight"
    assert header_key(None, 2021).key is None


def test_disease_spellings() -> None:
    assert disease("Tarspot") == disease("TS (tar spot)") == disease("Tar") == "tar spot"
    assert disease("Bizarro leaf spot") == "Bizarro spot"
    assert disease("Rust") is None  # which rust is unknown: kept in Source extras


def test_product_names() -> None:
    assert canonical("XYWAY LFR + TOPGUARD EQ") == "Xyway LFR fb Topguard EQ"
    assert canonical("Headline Amp") == "Headline AMP"
    assert canonical("LUNCENTO") == "Lucento"
    assert canonical("Xyway LFR fb Topguard EQ") == "Xyway LFR fb Topguard EQ"
    assert canonical("Xyway LFR IF, 8.35 fl oz fb Lucento 5 fl oz at VT/R1") == "Xyway LFR fb Lucento"
    assert treatment("Xyway LFR fb Topguard EQ") == ([["Xyway LFR"], ["Topguard EQ"]], None)
    assert canonical("Mystery 3000") is None


def test_checks() -> None:
    for name in ("Nontreated", "Non-treated Control 4", "NONTREATED CHECK", "NTC", "Untreated", "Control"):
        assert is_check(name), name
    assert not is_check("Headline AMP")


def test_fill_series() -> None:
    assert is_fill("IF fb VT/R3", "IF fb VT/R1")
    assert is_fill("10.5 fb 7", "10.5 fb 5")
    assert is_fill(15.7, 13.7) and is_fill(9.0, 7.0)
    assert not is_fill(7.0, 13.7) and not is_fill("VT", "R1")
    assert (
        majority(["IF fb VT/R1", "IF fb VT/R2", "IF fb VT/R3"]) == "IF fb VT/R1"
    )  # a tie: the series' start
    assert majority([5, 5, 5, 5, 6, 7]) == 5
    rows = [{"planting_date": date(2022, 5, d)} for d in (10, 11, 12)]
    assert date_series(rows, "planting_date")
    assert not date_series([{"planting_date": date(2022, 5, 10)}] * 3, "planting_date")


def test_codes_by_runs() -> None:
    rows = [
        {"fungicide": f, "timing": t, "rep": rep}
        for f, t in (("Nontreated", None), ("Veltyma", "V14"), ("Nontreated", None))
        for rep in (1, 2)
    ]
    codes_by_runs(rows)
    assert [r["code"] for r in rows] == [1, 1, 2, 2, 3, 3]
