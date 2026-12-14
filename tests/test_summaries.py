"""The trial summaries' pure helpers (the book itself is rendered by `python -m pipeline.summaries`)."""

import math

import pandas as pd
import pytest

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
