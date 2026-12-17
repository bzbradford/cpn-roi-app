"""Blank ratings read as 0 (DI50) and severity scales (DI51): `common.zero_unrated`, `common.rate_scale`."""

from __future__ import annotations

from datetime import date

from curation.adapters.common import CleanTrial, rate_scale, zero_unrated

D1, D2, D3 = date(2026, 7, 1), date(2026, 8, 1), date(2026, 9, 1)


def trial(system: str, plots: tuple[str, ...] = ("101", "102", "103"), state: str = "IA") -> CleanTrial:
    ct = CleanTrial(system, {"state": state})
    ct.plots = [{"plot": p} for p in plots]
    ct.harvests = [{"plot": p, "yield_bu_a": 50.0} for p in plots[:-1]] + [{"plot": plots[-1]}]
    return ct


def added(ct: CleanTrial, before: int) -> set[tuple]:
    return {(r["plot"], r["date"], r["disease"]) for r in ct.ratings["Foliar disease"][before:]}


def test_soybean_one_rating() -> None:
    ct = trial("soybean-foliar")
    ct.ratings["Foliar disease"] = [
        {
            "plot": "101",
            "date": D1,
            "disease": "frogeye leaf spot",
            "severity_pct": 4.0,
            "incidence_pct": 20.0,
        },
        {
            "plot": "102",
            "date": D1,
            "disease": "frogeye leaf spot",
            "severity_pct": 2.0,
            "incidence_pct": 10.0,
        },
    ]
    ct.ratings["White mold"] = [{"plot": "101", "growth_stage": "R6", "incidence_pct": 5.0}]
    zero_unrated(ct)
    new = ct.ratings["Foliar disease"][2:]
    assert {(r["plot"], r["disease"]) for r in new if r["disease"] == "target spot"} == {
        ("101", "target spot"),
        ("102", "target spot"),  # the plots rated then; not 103
    }
    leaf = next(r for r in new if r["disease"] == "target spot")
    assert leaf["severity_pct"] == 0 and leaf["incidence_pct"] == 0  # the rating's measures
    sds = next(r for r in new if r["disease"] == "sudden death syndrome")
    assert sds["index_0_100"] == 0 and "severity_pct" not in sds  # its own measure
    assert ct.ratings["White mold"] == [{"plot": "101", "growth_stage": "R6", "incidence_pct": 5.0}]
    assert any("blank ratings read as 0" in p["description"] for p in ct.provenance)


def test_no_rating_at_all() -> None:
    ct = trial("soybean-foliar")
    zero_unrated(ct)
    rows = ct.ratings["Foliar disease"]
    assert {r["plot"] for r in rows} == {"101", "102"}  # 103 has no yield
    assert all(r["date"] is None and (r.get("severity_pct", 0) == 0) for r in rows)


def test_a_disease_rated_at_other_ratings() -> None:
    """Corn: gray leaf spot on three dates, rust on the last two: rust 0 on the first date only (before its
    first value), never after; a disease never rated 0 on every date."""
    ct = trial("corn-foliar", ("1", "2"))
    ct.ratings["Foliar disease"] = [
        {"plot": p, "date": d, "disease": "gray leaf spot", "whole_plot": 1.0}
        for d in (D1, D2, D3)
        for p in "12"
    ] + [
        {"plot": p, "date": d, "disease": "southern rust", "whole_plot": 2.0} for d in (D2, D3) for p in "12"
    ]
    n = len(ct.ratings["Foliar disease"])
    zero_unrated(ct)
    new = added(ct, n)
    assert ("1", D1, "southern rust") in new and ("1", D2, "southern rust") not in new
    assert all(("1", d, "tar spot") in new for d in (D1, D2, D3))
    assert all(r["whole_plot"] == 0 for r in ct.ratings["Foliar disease"][n:])


def test_undated_and_total_foliar() -> None:
    """An undated rating can't be placed: a disease it has gets no 0 at the dated ones; a 'total foliar'-only
    rating separated no diseases: no 0s there; 'total foliar' itself is never filled."""
    ct = trial("corn-foliar", ("1", "2"))
    ct.ratings["Foliar disease"] = [
        {"plot": "1", "date": D1, "disease": "gray leaf spot", "ear": 1.0},
        {"plot": "1", "date": None, "disease": "Curvularia leaf spot", "whole_plot": 9.0},
        {"plot": "1", "date": D2, "disease": "total foliar", "whole_plot": 20.0},
    ]
    zero_unrated(ct)
    new = added(ct, 3)
    assert ("1", D1, "Curvularia leaf spot") not in new
    assert not any(d == D2 for _, d, _ in new)
    assert not any(dis == "total foliar" for *_, dis in new)
    tar = next(r for r in ct.ratings["Foliar disease"][3:] if r["date"] == D1 and r["disease"] == "tar spot")
    assert tar.get("ear") == 0 and "whole_plot" not in tar  # the leaf rated that day


def test_subsamples() -> None:
    ct = trial("corn-foliar", ("1", "2"))
    ct.ratings["Foliar disease"] = [
        {"plot": "1", "subsample": s, "disease": "tar spot", "ear": 1.0} for s in (1, 2)
    ]
    zero_unrated(ct)
    gls = [r for r in ct.ratings["Foliar disease"] if r["disease"] == "gray leaf spot"]
    assert sorted(r["subsample"] for r in gls) == [1, 2]


def test_blank_cells_stay_blank() -> None:
    ct = trial("soybean-foliar")
    ct.ratings["Foliar disease"] = [
        {"plot": "101", "disease": "frogeye leaf spot", "severity_pct": 4.0},
        {"plot": "102", "disease": "Septoria brown spot", "severity_pct": 2.0},
    ]
    counts = zero_unrated(ct)
    rows = ct.ratings["Foliar disease"]
    assert not any(r["plot"] == "102" and r["disease"] == "frogeye leaf spot" for r in rows)
    assert counts["blank_cells"] == 2


def test_rate_scale_converts_in_place() -> None:
    ct = trial("soybean-foliar", state="MS")
    ct.ratings["Foliar disease"] = [
        {"plot": "101", "disease": "frogeye leaf spot", "severity_pct": 3.0},
        {"plot": "102", "disease": "frogeye leaf spot", "severity_pct": 0.0},
    ]
    decision = rate_scale(ct)
    assert decision is not None and decision.scale.id == "ms_0_9"
    assert [r["severity_pct"] for r in ct.ratings["Foliar disease"]] == [20.0, 0.0]
    assert set(ct.ratings["Foliar disease"][0]) == {"plot", "disease", "severity_pct"}  # % only
    assert "Mississippi 0–9 (0 → 0%, 1 → 2.5%" in ct.provenance[-1]["description"]


def test_unknown_scale_is_named() -> None:
    ct = trial("soybean-foliar", state="KS")
    ct.ratings["Foliar disease"] = [{"plot": "101", "disease": "frogeye leaf spot", "severity_pct": 2.0}]
    rate_scale(ct)
    assert ct.trial["severity_scale"] == "unknown"
    assert ct.ratings["Foliar disease"][0]["severity_pct"] == 2.0  # kept as %


def test_export_withholds() -> None:
    from curation.export import withheld

    assert withheld("soybean-foliar", {"severity_scale": "unknown"}) is not None
    assert withheld("soybean-foliar", {"severity_scale": "Mississippi 0–9"}) is None
    assert withheld("corn-foliar", {"state": "NC", "year": "2025"}) is not None


def test_keep_blank_is_not_filled() -> None:
    # A disease rated in a form that can't be used (DI54): left blank, not read as not found.
    ct = trial("soybean-foliar")
    ct.ratings["Foliar disease"] = [{"plot": "101", "disease": "frogeye leaf spot", "severity_pct": 4.0}]
    zero_unrated(ct, keep_blank={"Cercospora leaf blight": "incidence classes"})
    diseases = {r["disease"] for r in ct.ratings["Foliar disease"]}
    assert "Cercospora leaf blight" not in diseases and "Septoria brown spot" in diseases
    assert any("Cercospora leaf blight left blank" in p["description"] for p in ct.provenance)


def test_stated_scale_over_the_rules() -> None:
    # 2023 ND Oakes: small half scores would be 'unknown'; its workbook heads each 'Sev%' (DI54).
    ct = trial("soybean-foliar", state="ND")
    ct.trial |= {"year": 2023, "location": "Oakes"}
    ct.ratings["Foliar disease"] = [{"plot": "101", "disease": "frogeye leaf spot", "severity_pct": 2.5}]
    decision = rate_scale(ct)
    assert decision is not None and decision.known and decision.scale.id == "percent"
    assert ct.ratings["Foliar disease"][0]["severity_pct"] == 2.5
    assert "severity_scale" not in ct.trial


def test_export_withholds_single_trials() -> None:
    from curation.export import withheld

    assert withheld("soybean-foliar", {"trial_id": "2024_LA_Winnsboro"}) is not None
    assert withheld("soybean-foliar", {"trial_id": "2025_LA_Winnsboro"}) is None
