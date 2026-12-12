"""The trial summaries' pure helpers (the book itself is rendered by `python -m pipeline.summaries`)."""

import math

import pandas as pd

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
