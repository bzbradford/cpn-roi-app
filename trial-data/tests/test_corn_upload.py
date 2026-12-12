"""The corn upload-tool adapter's parsing: rates, timings, products, treatments. No data files needed."""

from __future__ import annotations

from curation.adapters.common import CleanTrial, parse_rates
from curation.adapters.corn_upload import disease_name, parse_timing, treatment_rows


def test_rates_with_units_and_separators() -> None:
    assert parse_rates("1 qt/A + 10.5 fl oz/A") == [(1.0, "qt/A"), (10.5, "fl oz/A")]
    assert parse_rates("6/2.3") == [(6.0, None), (2.3, None)]
    assert parse_rates("10/5 fl oz/A") == [(10.0, "fl oz/A"), (5.0, "fl oz/A")]
    assert parse_rates("10.5 fb 5") == [(10.5, None), (5.0, None)]
    assert parse_rates("1.0 pt + 10.5 fl oz") == [(1.0, "pt/A"), (10.5, "fl oz/A")]
    assert parse_rates(13.7) == [(13.7, None)]
    assert parse_rates(0) == []  # the check's rate
    assert parse_rates("NA") == []
    assert parse_rates("about ten") is None


def test_timings() -> None:
    assert parse_timing("IF + VT/R1") == [("planting", "in-furrow", "IF"), ("VT/R1", None, "VT/R1")]
    assert parse_timing("IF_fb_R2") == [("planting", "in-furrow", "IF"), ("R2", None, "R2")]
    assert parse_timing("2x2 + R3") == [("planting", "2x2", "2x2"), ("R3", None, "R3")]
    assert parse_timing("V5 +VT") == [("V5", None, "V5"), ("VT", None, "VT")]
    assert parse_timing("tassel") == [(None, None, "tassel")]


def test_disease_names() -> None:
    assert disease_name("GLS") == "gray leaf spot"
    assert disease_name("Grey Leaf Spot ") == "gray leaf spot"
    assert disease_name("Nothern corn leaf blight") == "northern corn leaf blight"
    assert disease_name("Tar Spot") == "tar spot"
    assert disease_name("NA") is None


def rows(name: str, rate: object, timing: object) -> tuple[list[dict], CleanTrial]:
    ct = CleanTrial("corn-foliar", {})
    return treatment_rows(ct, 2, name, rate, timing, set()), ct


def test_sequence_from_legacy_name() -> None:
    out, _ = rows("XywayLFR_TopguardEQ", "10.5+5.0", "IF + VT/R1")
    assert [(r["application"], r["product"], r["rate"], r["growth_stage"], r["method"]) for r in out] == [
        (1, "Xyway LFR", 10.5, "planting", "in-furrow"),
        (2, "Topguard EQ", 5.0, "VT/R1", None),
    ]


def test_tank_mix_with_adjuvant() -> None:
    out, _ = rows("Trivapro/Induce", "13.7/2.3", "R1")
    assert [(r["application"], r["product"], r["rate"], r["rate_unit"]) for r in out] == [
        (1, "Trivapro", 13.7, "fl oz/A"),
        (1, "Induce", 2.3, None),  # an adjuvant's unit is not assumed
    ]


def test_same_product_at_two_timings_gets_the_rate_twice() -> None:
    out, _ = rows("MiravisNeo", "13.7", "VT/R1+R3")
    assert [(r["application"], r["product"], r["rate"], r["growth_stage"]) for r in out] == [
        (1, "Miravis Neo", 13.7, "VT/R1"),
        (2, "Miravis Neo", 13.7, "R3"),
    ]


def test_one_rate_for_two_products_is_left_blank() -> None:
    out, ct = rows("TopguardEQ_Lucento", "5.0", "V5 +VT")
    assert [r["rate"] for r in out] == [None, None]
    assert out[0]["notes"] == "rate as written: 5.0"
    assert any("left blank" in p["description"] for p in ct.provenance)


def test_generic_premix_with_two_rates_is_two_generics() -> None:
    out, _ = rows("Generic azoxystrobin + propiconazole", "10.5 + 2.5", "VT/R1")
    assert [(r["product"], r["rate"]) for r in out] == [
        ("azoxystrobin (generic)", 10.5),
        ("propiconazole (generic)", 2.5),
    ]


def test_check() -> None:
    out, _ = rows("Nontreated", None, None)
    assert out == [{"trt": 2, "trt_label": "Nontreated", "product": "Nontreated"}]
