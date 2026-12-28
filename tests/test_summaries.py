"""The trial summaries' pure helpers (the book itself is rendered by `python -m pipeline.summaries`)."""

import json
import math
import re
from pathlib import Path

import pandas as pd
import pytest

from pipeline.summaries import book
from pipeline.summaries import data as D


def test_pressure_classes_are_closed_below():
    cuts = (1, 5, 10)
    s = pd.Series([0, 0.99, 1, 4.9, 5, 10, 80, math.nan])
    got = D.pressure_class(s, cuts)
    assert list(got.astype(object).iloc[:-1]) == ["under 1", "under 1", "1–5", "1–5", "5–10", "10+", "10+"]
    assert pd.isna(got.iloc[-1])  # missing stays missing
    assert D.class_labels(cuts) == ["under 1", "1–5", "5–10", "10+"]


def test_program_groups():
    corn = pd.Series(
        {"products": "Xyway LFR fb Topguard EQ", "timing": "planting [in-furrow] fb R1", "harvest": 1}
    )
    assert D.program_group(corn, "corn") == "Xyway LFR fb Topguard EQ"
    soy = pd.Series({"products": "Cobra fb Endura", "timing": "V5 fb R1", "harvest": 1})
    assert D.program_group(soy, "soybean") == "Cobra @ V5 fb Endura @ R1"
    alf = pd.Series(
        {"products": "Headline fb Priaxor", "timing": "before cut 2 fb before cut 3", "harvest": 3}
    )
    assert D.program_group(alf, "alfalfa") == "Priaxor"
    alf_none = alf.copy()
    alf_none["harvest"] = 1
    assert D.program_group(alf_none, "alfalfa") == "nothing before this cut"


def test_problems_index(tmp_path):
    md = tmp_path / "problems.md"
    md.write_text(
        "| ID | System | Problem | Kind | Status | Questions |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| DI1 | corn | plots missing | data | open | C1 |\n"
        "| DI9 | soybean | stages | data | worked around | |\n"
        "| DI12 | all | `NA` as missing | data | worked around | |\n"
    )
    p = D.problems("corn", md)
    assert list(p["id"]) == ["DI1", "DI12"]
    assert p.iloc[0]["status"] == "open"


def _efficacy() -> dict:
    cell = {"rows": 1, "log_theta": 0.0, "log_se": 0.1, "first_year": 2020, "last_year": 2024}
    return {
        "diseases": [
            {
                "name": "tar spot",
                "trials": 12,
                "rows": 40,
                "programs": 2,
                "theta": 0.5,
                "ci_lo": 0.4,
                "ci_hi": 0.6,
            },
            {
                "name": "gray leaf spot",
                "trials": 8,
                "rows": 20,
                "programs": 1,
                "theta": 0.3,
                "ci_lo": 0.2,
                "ci_hi": 0.4,
            },
        ],
        "cells": [
            {
                **cell,
                "program": "A",
                "disease": "gray leaf spot",
                "trials": 6,
                "theta": 0.3,
                "ci_lo": 0.2,
                "ci_hi": 0.45,
                "pi_lo": 0.05,
                "pi_hi": 1.2,
                "raw_theta": 0.25,
                "reported": True,
                "thin": False,
            },
            {
                **cell,
                "program": "A",
                "disease": "tar spot",
                "trials": 3,
                "theta": 0.6,
                "ci_lo": 0.4,
                "ci_hi": 0.8,
                "pi_lo": 0.1,
                "pi_hi": 1.5,
                "raw_theta": None,
                "reported": True,
                "thin": True,
            },
            {
                **cell,
                "program": "B",
                "disease": "tar spot",
                "trials": 9,
                "theta": 0.4,
                "ci_lo": 0.3,
                "ci_hi": 0.5,
                "pi_lo": 0.1,
                "pi_hi": 1.1,
                "raw_theta": 0.4,
                "reported": True,
                "thin": False,
            },
            {
                **cell,
                "program": "C",
                "disease": "tar spot",
                "trials": 2,
                "theta": 0.1,
                "ci_lo": 0.05,
                "ci_hi": 0.2,
                "pi_lo": 0.01,
                "pi_hi": 0.9,
                "raw_theta": 0.1,
                "reported": False,
                "thin": True,
            },
        ],
    }


def test_efficacy_absent_is_none(tmp_path):
    assert D.efficacy(tmp_path / "efficacy.json") is None
    p = tmp_path / "e.json"
    p.write_text('{"cells": []}')
    assert D.efficacy(p) == {"cells": []}


def test_control_cells_flip_the_bounds_and_keep_reported_only():
    c = D.control_cells(_efficacy())
    assert "C" not in set(c["program"])  # under the reporting minimum
    # diseases in the fit's order, programs by control within each
    assert list(zip(c["disease"], c["program"], strict=True)) == [
        ("tar spot", "B"),
        ("tar spot", "A"),
        ("gray leaf spot", "A"),
    ]
    a = c[(c["program"] == "A") & (c["disease"] == "gray leaf spot")].iloc[0]
    assert a["control"] == pytest.approx(70)
    assert (a["lo"], a["hi"]) == (pytest.approx(55), pytest.approx(80))  # 100(1 − ci_hi), 100(1 − ci_lo)
    assert (a["pi_lo"], a["pi_hi"]) == (pytest.approx(-20), pytest.approx(95))  # control can be negative
    assert a["raw"] == pytest.approx(75)
    t = c[(c["program"] == "A") & (c["disease"] == "tar spot")].iloc[0]
    assert bool(t["thin"]) and pd.isna(t["raw"])  # missing stays missing, not 100
    assert (c["lo"] <= c["control"]).all() and (c["control"] <= c["hi"]).all()


def test_control_cells_empty():
    assert D.control_cells({"cells": []}).empty


def test_control_diseases():
    d = D.control_diseases(_efficacy())
    assert list(d["disease"]) == ["tar spot", "gray leaf spot"]
    r = d.iloc[1]
    assert (r["control"], r["lo"], r["hi"]) == (pytest.approx(70), pytest.approx(60), pytest.approx(80))


def test_problems_index_spells_the_system_with_spaces(tmp_path):
    md = tmp_path / "problems.md"
    md.write_text(
        "| ID | System | Problem | Kind | Status | Questions |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| DI9 | soybean | stages | data | open | |\n"
        "| DI44 | soybean foliar | scales | data | open | F6 |\n"
    )
    assert list(D.problems("soybean-foliar", md)["id"]) == ["DI44"]
    assert list(D.problems("soybean", md)["id"]) == ["DI9"]


def test_soybean_foliar_program_groups_keep_the_stage():
    row = pd.Series({"products": "Delaro Complete fb Delaro Complete", "timing": "R3 fb R5", "harvest": 1})
    assert D.program_group(row, "soybean-foliar") == "Delaro Complete @ R3 fb Delaro Complete @ R5"


def _rows() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "unit": ["a", "a", "a", "b", "b", "c", "c", "c"],
            "trial_id": ["t1", "t1", "t1", "t2", "t2", "t3", "t3", "t3"],
            "year": [2020, 2020, 2020, 2021, 2021, 2021, 2021, 2021],
            "yield_check": [100.0, 100, 100, 50, 50, 80, 80, 80],
            "severity_check": [2.0, 2, 2, math.nan, math.nan, 10, 10, 10],
            "pressure": ["1–5", "1–5", "1–5", None, None, "10+", "10+", "10+"],
            "benefit_pct": [1.0, 2.0, 6.0, 4.0, 8.0, -1.0, 1.0, math.nan],
            "group": ["A", "B", "C", "A", "B", "A", "B", "C"],
        }
    )


def test_unit_benefit_is_one_row_per_check_with_a_benefit():
    u = D.unit_benefit(_rows()).set_index("unit")
    assert list(u.index) == ["a", "b", "c"]
    assert u.loc["a", "benefit_pct"] == pytest.approx(3.0)
    assert u.loc["c", "benefit_pct"] == pytest.approx(0.0)  # the missing benefit is left out, not 0
    assert list(u["comparisons"]) == [3, 2, 2]
    assert math.isnan(u.loc["b", "severity_check"])


def test_relative_benefit_takes_out_the_checks_mean():
    r = D.relative_benefit(_rows())
    assert set(r["unit"]) == {"a"}  # b and c have fewer than 3 comparisons with a benefit
    assert list(r["relative"]) == pytest.approx([-2.0, -1.0, 3.0])
    assert set(D.relative_benefit(_rows(), min_comparisons=2)["unit"]) == {"a", "b", "c"}


def test_benefit_summary_counts_trials_with_a_benefit():
    d = _rows()
    d.loc[d["unit"] == "b", "benefit_pct"] = math.nan
    d = d.assign(half_width_pct=10.0, benefit=d["benefit_pct"])
    s = D.benefit_summary(d)
    assert s["trials"] == 2
    assert s["comparisons"] == 5


def test_program_year_keeps_the_order_and_counts_trials():
    t = D.program_year(_rows(), ["B", "A"])
    assert list(t["group"]) == ["B", "B", "A", "A"]
    assert list(t["year"]) == [2020, 2021, 2020, 2021]
    a21 = t[(t["group"] == "A") & (t["year"] == 2021)].iloc[0]
    assert a21["median"] == pytest.approx(1.5) and a21["trials"] == 2


def test_conditions_drop_the_region_when_there_is_one():
    d = pd.DataFrame({"trial_id": ["t1", "t2", "t3"], "state": ["WI", "MS", "WI"]})
    trials = pd.DataFrame({"trial_id": ["t1", "t2", "t3"], "irrigated": ["Yes", "No", None]})
    got = D.conditions(d, trials, {"MS"})
    assert list(got) == ["North, irrigated", "South, not irrigated", "North, irrigation not recorded"]
    assert list(D.conditions(d.iloc[[0, 2]], trials, {"MS"})) == ["irrigated", "irrigation not recorded"]


def test_precision_is_the_cv_per_check():
    d = pd.DataFrame(
        {
            "unit": ["a", "a", "b", "c"],
            "trial_id": ["t1", "t1", "t2", "t3"],
            "year": [2020, 2020, 2021, 2021],
            "state": ["WI"] * 4,
            "yield_mse": [25.0, 25.0, math.nan, 4.0],
            "yield_check": [50.0, 50.0, 40.0, 0.0],
        }
    )
    p = D.precision(d)
    assert list(p["unit"]) == ["a"]  # b has no error, c no positive yield
    assert p["cv"].iloc[0] == pytest.approx(10.0)


def _tables():
    """Four soybean-foliar trials: A rated on every plot; B never rated; C rated white mold only; D rated on
    its checks alone; E has no check and F no yields."""
    plots = pd.DataFrame(
        [(t, f"{t}{i}", trt) for t in "ABCDEF" for i, trt in enumerate(["1", "2", "1", "2"])],
        columns=["trial_id", "plot", "trt"],
    )
    treatments = pd.DataFrame(
        [(t, "1", "Nontreated") for t in "ABCDF"] + [(t, "2", "Delaro Complete") for t in "ABCDEF"],
        columns=["trial_id", "trt", "product"],
    )
    fol = [("A", f"A{i}", "Foliar disease", "frogeye leaf spot", "severity_pct", "2") for i in range(4)]
    fol += [("D", f"D{i}", "Foliar disease", "frogeye leaf spot", "severity_pct", "2") for i in (0, 2)]
    wm = [("C", "C0", "White mold", None, "incidence_pct", "5")]
    ratings = pd.DataFrame(
        [(*r[:2], None, None, *r[2:]) for r in fol + wm],
        columns=["trial_id", "plot", "date", "subsample", "rating", "disease", "measure", "value"],
    )
    harvests = pd.DataFrame(
        [(t, f"{t}{i}", None if t == "F" else 50.0) for t in "ABCDEF" for i in range(4)],
        columns=["trial_id", "plot", "yield_bu_a"],
    )
    return {"plots": plots, "treatments": treatments, "ratings": ratings, "harvests": harvests}


def test_left_out_names_the_trials_without_anything_used():
    assert D.left_out(["A", "B", "C", "B"], ["A"]) == ["B", "C"]
    assert D.left_out(["A"], ["A", "Z"]) == []


def test_severity_gaps_say_why_by_the_crops_rule():
    why = D.severity_gaps("soybean-foliar", ["B", "C", "D"], _tables())
    assert why["B"] == "no disease ratings in the source data"
    assert why["C"].startswith("rated only white mold incidence_pct")
    assert why["D"].startswith("pressure rated on only 2 of 4 plots (the non-treated)")


def test_absent_reasons():
    why = D.absent_reasons(["E", "F"], _tables(), "yield_bu_a")
    assert why == {"E": "no non-treated check", "F": "no yields"}


def test_left_out_note_groups_trials_by_reason():
    from pipeline.summaries.text import left_out_note

    assert left_out_note("the map", [], 5, "x") == ""
    note = left_out_note("the map", ["B", "C", "D"], 5, {"B": "none", "C": "none", "D": "partial"})
    assert note.startswith("::: {.callout-warning}\n## 3 of 5 trials left out of the map")
    assert "- none (2): B, C\n" in note and "- partial (1): D\n" in note


def test_inoculation_labels_and_class_differences():
    trials = pd.DataFrame({"trial_id": ["a", "b", "c"], "inoculated": ["Yes", "No", ""]})
    d = pd.DataFrame({"trial_id": ["a", "a", "b", "b", "c"], "benefit_pct": [4.0, 6.0, 1.0, 2.0, 3.0],
                      "half_width_pct": 1.0, "benefit": 0.0})  # fmt: skip
    lab = D.inoculation(d, trials)
    assert lab.tolist()[:4] == ["inoculated", "inoculated", "natural infection", "natural infection"]
    assert pd.isna(lab.iloc[4])
    t = D.inoculation_by_class(d.assign(inoc=lab, pclass="low").dropna(subset=["inoc"]))
    r = t.set_index("inoc")
    assert r.loc["inoculated", "median"] == 5.0 and r.loc["natural infection", "median"] == 1.5
    assert r.loc["inoculated", "difference"] == pytest.approx(3.5)


def test_inoculation_note_reads_the_fit(tmp_path):
    (tmp_path / "corn").mkdir()
    fit = {"model": {"fixed": ["intercept", "inoculated"], "beta": {"intercept": 0.01, "inoculated": 0.0258},
                     "cov_beta": [[1e-5, 0.0], [0.0, 0.0079**2]]}}  # fmt: skip
    (tmp_path / "corn" / "fit.json").write_text(json.dumps(fit))
    assert "2.6 ± 0.8 points" in D.inoculation_note("corn", tmp_path)
    fit["model"]["beta"].pop("inoculated")
    (tmp_path / "corn" / "fit.json").write_text(json.dumps(fit))
    assert D.inoculation_note("corn", tmp_path) == ""


def test_the_book_does_not_call_a_published_crop_missing() -> None:
    """Every system with a chapter is a crop of the calculator now (D39), with classes of its own (D16)."""
    root = Path(__file__).resolve().parents[1]
    text = (root / "reports/trial-summaries/index.qmd").read_text() + (
        root / "pipeline/summaries/book.py"
    ).read_text()
    for stale in ("still to be decided", "doesn't offer that system", "Not yet a crop"):
        assert stale not in text


def test_every_page_gets_the_tools_header(tmp_path) -> None:
    (tmp_path / "a.html").write_text('<html><body class="x"><main>text</main></body></html>')
    book.add_header(tmp_path, r"<header>\1</header>")
    assert (
        (tmp_path / "a.html")
        .read_text()
        .startswith(r'<html><body class="x">' "\n" r'<header>\1</header><nav class="chapter-tabs"')
    )
    header = (book.SOURCES / "_header.html").read_text()
    assert "/trial-summaries/" in header and "What the fungicide trials show" in header


def test_the_tabs_are_the_books_chapters_with_the_page_being_read_marked() -> None:
    config = (book.SOURCES / "_quarto.yml").read_text()
    assert re.findall(r"^    - (\S+)\.qmd$", config, re.M) == list(book.TABS)
    tabs = book.chapter_tabs("corn-foliar")
    assert tabs.count("aria-current") == 1
    assert '<a href="./corn-foliar.html" aria-current="page">Corn</a>' in tabs


def test_rows_have_the_checks_error_in_the_interval_and_disease_prevented_as_a_reduction(monkeypatch):
    d = pd.DataFrame(
        {"trial_id": ["2024_WI_A"], "yield_treated": [210.0], "yield_check": [200.0], "yield_mse": [100.0],
         "yield_treated_n": [4], "yield_check_n": [2], "yield_df": [10.0], "severity_check": [30.0],
         "severity_treated": [12.0]}
    )  # fmt: skip
    monkeypatch.setattr(D.ingest, "load", lambda crop, build: d.copy())
    monkeypatch.setattr(D, "unit_key", lambda d: d["trial_id"])
    monkeypatch.setattr(D, "program_group", lambda r, crop: "P")
    r = D.rows("corn").iloc[0]
    assert r["half_width"] == pytest.approx(2.228139 * math.sqrt(100 * (1 / 4 + 1 / 2)), rel=1e-6)
    assert r["half_width_pct"] == pytest.approx(r["half_width"] / 2)
    assert r["prevented"] == 18.0 and r["benefit_pct"] == pytest.approx(5.0)


def test_the_figures_have_the_tools_colors_and_fonts() -> None:
    from pipeline.summaries import figures as F

    header = (book.SOURCES / "_header.html").read_text()
    tokens = dict(re.findall(r"--color-([\w-]+): (#[0-9a-f]{3,6});", header))
    assert (tokens["brand-600"], tokens["brand-700"]) == (F.GREEN, F.BRAND)
    assert (tokens["ink"], tokens["ink-muted"], tokens["line"]) == (F.INK, F.MUTED, F.LINE)
    for family, weight, style in (
        (F.SANS, 400, "normal"),
        (F.SANS, 400, "italic"),
        (F.HEADING, 700, "normal"),
    ):
        found = F.font_manager.findfont(
            F.font_manager.FontProperties(family=family, weight=weight, style=style),
            fallback_to_default=False,
        )
        assert found.startswith(F._fonts.name)
