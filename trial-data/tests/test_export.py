"""The export: a small clean trial in a temporary data folder → tables and export.json."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date
from pathlib import Path

import openpyxl
import pytest

from curation.adapters.common import CleanTrial, write
from curation.export import copied_trials, export, non_treated


def trial() -> CleanTrial:
    ct = CleanTrial(
        "corn-foliar",
        {
            "trial_id": "2025_IA_Boone",
            "year": 2025,
            "state": "IA",
            "county": "Boone",
            "reps": 1,
            "planting_date": date(2025, 5, 1),
            "irrigated": "No",
            "inoculated": "No",
        },
    )
    ct.treatments = [
        {"trt": 1, "trt_label": "Untreated control", "product": "Nontreated"},
        {
            "trt": 2,
            "application": 1,
            "product": "Veltyma",
            "rate": 7,
            "rate_unit": "fl oz/A",
            "growth_stage": "VT",
        },
    ]
    ct.plots = [
        {"plot": "101", "rep": 1, "trt": 1},
        {"plot": "102", "rep": 1, "trt": 2, "notes": "hail, a, b"},
    ]
    ct.harvests = [{"plot": p, "harvest": 1, "yield_bu_a": y} for p, y in (("101", 200.0), ("102", 212.5))]
    ct.ratings["Foliar disease"] = [
        {"plot": "101", "date": date(2025, 8, 20), "disease": "tar spot", "ear": 12.0, "whole_plot": 8.0},
        {"plot": "102", "date": date(2025, 8, 20), "disease": "tar spot", "ear": 3.5},
    ]
    ct.note("test trial")
    return ct


def read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def exported(tmp_path: Path) -> tuple[Path, dict]:
    write(trial(), tmp_path / "data/corn-foliar/clean/2025_IA_Boone.xlsx")
    meta = export("corn-foliar", tmp_path / "data", tmp_path / "exports")
    return tmp_path / "exports/corn-foliar", meta


def test_tables(exported: tuple[Path, dict]) -> None:
    out, meta = exported
    trials = read(out / "trials.csv")
    assert [(t["trial_id"], t["planting_date"], t["reps"]) for t in trials] == [
        ("2025_IA_Boone", "2025-05-01", "1")
    ]
    assert [(r["trt"], r["product"], r["rate"]) for r in read(out / "treatments.csv")] == [
        ("1", "Nontreated", ""),
        ("2", "Veltyma", "7"),
    ]
    assert [r["trt_label"] for r in read(out / "treatments.csv")] == ["Non-treated control", ""]
    assert read(out / "plots.csv")[1]["notes"] == "hail, a, b"
    assert [h["yield_bu_a"] for h in read(out / "harvests.csv")] == ["200", "212.5"]
    ratings = [
        (r["plot"], r["date"], r["disease"], r["measure"], r["value"]) for r in read(out / "ratings.csv")
    ]
    assert ratings == [
        ("101", "2025-08-20", "tar spot", "ear", "12"),
        ("101", "2025-08-20", "tar spot", "whole_plot", "8"),
        ("102", "2025-08-20", "tar spot", "ear", "3.5"),
    ]
    assert meta["tables"]["ratings.csv"]["rows"] == 3
    assert meta["sources"][0]["file"] == "corn-foliar/clean/2025_IA_Boone.xlsx"


@pytest.mark.parametrize(
    ("written", "exported"),
    [
        ("Untreated", "Non-treated"),
        ("Inoculated untreated", "Inoculated non-treated"),
        ("Nontreated (inoculated)", "Non-treated (inoculated)"),
        ("NONTREATED CHECK", "NON-TREATED CHECK"),
        ("Non-Treated Check", "Non-treated Check"),
        ("Non treated control", "Non-treated control"),
        ("Un-treated", "Non-treated"),
        ("Non-treated Control 2", "Non-treated Control 2"),
        ("Checknoninoculated", "Checknoninoculated"),
        ("Trivapro 13.7 R1", "Trivapro 13.7 R1"),
        (None, None),
    ],
)
def test_non_treated(written: str | None, exported: str | None) -> None:
    assert non_treated(written) == exported


def test_workbook(exported: tuple[Path, dict]) -> None:
    out, meta = exported
    wb = openpyxl.load_workbook(out / "corn-foliar.xlsx")
    assert wb.sheetnames == [
        "Readme",
        *("Trials", "Treatments", "Plots", "Harvests", "Ratings", "Trial means"),
        *("Products", "Ingredients", "Label rates", "Dictionary"),
    ]
    assert "corn-foliar.xlsx" not in meta["tables"]  # for people; the CSVs are the contract
    for sheet, table in (("Trials", "trials"), ("Harvests", "harvests"), ("Ratings", "ratings")):
        rows = list(wb[sheet].iter_rows(values_only=True))
        assert len(rows) - 1 == meta["tables"][f"{table}.csv"]["rows"]
    harvests = wb["Harvests"]
    assert [c.value for c in harvests[1]][:5] == [
        "Trial ID",
        "Plot",
        "Harvest",
        "Harvest date",
        "Yield (bu/A)",
    ]
    assert harvests["E1"].comment.text.startswith("yield_bu_a")  # the CSV column id
    assert [c.value for c in harvests[2]][:5] == [
        "2025_IA_Boone",
        "101",
        1,
        None,
        200,
    ]  # typed; missing blank
    trials = wb["Trials"]
    planting = [c.value for c in trials[1]].index("Planting date") + 1
    assert trials.cell(2, planting).value.date() == date(2025, 5, 1)
    assert trials.cell(2, planting).number_format == "yyyy-mm-dd"
    assert [c.value for c in wb["Ratings"][2]][-3:] == ["ear", 12, None]


def test_checksums_and_stable_date(exported: tuple[Path, dict], tmp_path: Path) -> None:
    out, meta = exported
    for name, t in meta["tables"].items():
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == t["sha256"]
    first = (out / "export.json").read_text()
    stored = json.loads(first)
    stored["exported"] = "2000-01-01"
    (out / "export.json").write_text(json.dumps(stored))
    again = export("corn-foliar", tmp_path / "data", tmp_path / "exports")
    assert again["exported"] == "2000-01-01"  # nothing changed, so the date stays


def test_errors_stop_the_export(tmp_path: Path) -> None:
    bad = trial()
    bad.plots[1]["trt"] = 9  # no such treatment
    write(bad, tmp_path / "data/corn-foliar/clean/2025_IA_Boone.xlsx")
    with pytest.raises(SystemExit):
        export("corn-foliar", tmp_path / "data", tmp_path / "exports")


def test_trial_means(tmp_path: Path) -> None:
    ct = trial()
    ct.plots, ct.harvests, ct.ratings = [], [], {}
    ct.means = [
        {"trt": 1, "measure": "yield_bu_a", "n": 4, "mean": 200.0, "mse": 50.0},
        {"trt": 2, "measure": "yield_bu_a", "n": 4, "mean": 210.5, "mse": 50.0},
    ]
    write(ct, tmp_path / "data/corn-foliar/clean/2025_IA_Boone.xlsx")
    export("corn-foliar", tmp_path / "data", tmp_path / "exports")
    out = tmp_path / "exports/corn-foliar"
    assert read(out / "trials.csv")[0]["data_level"] == "means"
    assert [(m["trt"], m["mean"]) for m in read(out / "trial_means.csv")] == [("1", "200"), ("2", "210.5")]


def test_trial_means_need_their_treatments(tmp_path: Path) -> None:
    ct = trial()
    ct.plots, ct.harvests, ct.ratings = [], [], {}
    ct.means = [{"trt": 3, "measure": "yield_bu_a", "mean": 200.0}]
    write(ct, tmp_path / "data/corn-foliar/clean/2025_IA_Boone.xlsx")
    with pytest.raises(SystemExit):
        export("corn-foliar", tmp_path / "data", tmp_path / "exports")


def test_source_files(tmp_path: Path) -> None:
    ct = trial()
    for name in ("a_cut1.xlsx", "a_cut2.xlsx", "a_cut1.xlsx"):  # one file named twice is listed once
        ct.provenance.append(
            {
                "date": date(2025, 1, 1),
                "step": "adapted",
                "source": f"corn-foliar/raw/upload-tool/{name}",
                "description": "converted",
            }
        )
    write(ct, tmp_path / "data/corn-foliar/clean/2025_IA_Boone.xlsx")
    export("corn-foliar", tmp_path / "data", tmp_path / "exports")
    assert read(tmp_path / "exports/corn-foliar/trials.csv")[0]["source_files"] == (
        "corn-foliar/raw/upload-tool/a_cut1.xlsx; corn-foliar/raw/upload-tool/a_cut2.xlsx"
    )


def test_no_source_files(exported: tuple[Path, dict]) -> None:
    out, _ = exported
    assert read(out / "trials.csv")[0]["source_files"] == ""  # missing is blank


def plot_rows(trial_id: str, yields: list[float], first_plot: int = 101) -> list[dict]:
    return [
        {"trial_id": trial_id, "plot": str(first_plot + i), "harvest": 1, "yield_bu_a": y}
        for i, y in enumerate(yields)
    ]


def test_copied_trials_are_found() -> None:
    a = [180.0 + 1.37 * i for i in range(12)]
    other = [201.0 + 0.91 * i for i in range(12)]
    assert copied_trials(plot_rows("A", a) + plot_rows("B", other)) == []
    # the same plots, listed in another order
    found = copied_trials(plot_rows("A", a) + plot_rows("B", a)[::-1])
    assert found == ["A and B: 12 of 12 yields the same, 12 of them on the same plot number"]
    # the same yields under other plot numbers
    assert len(copied_trials(plot_rows("A", a) + plot_rows("B", a, first_plot=501))) == 1
    # half the plots copied into a longer trial
    assert len(copied_trials(plot_rows("A", a) + plot_rows("B", a[:6] + other))) == 1


def test_a_few_equal_yields_are_not_a_copy() -> None:
    a = [180.0 + i for i in range(12)]
    b = a[:4] + [220.0 + i for i in range(8)]  # a third of the plots agree
    assert copied_trials(plot_rows("A", a) + plot_rows("B", b)) == []
    # too few plots to tell
    assert copied_trials(plot_rows("A", a[:4]) + plot_rows("B", a[:4])) == []
    # missing yields are not equal yields
    none = [{"trial_id": t, "plot": str(i), "yield_bu_a": None} for t in "AB" for i in range(12)]
    assert copied_trials(none) == []


def test_a_copied_trial_stops_the_export(tmp_path: Path) -> None:
    for name in ("Boone", "Story"):
        ct = trial()
        ct.trial = ct.trial | {"trial_id": f"2025_IA_{name}", "county": name}
        ct.plots = [{"plot": str(101 + i), "rep": 1, "trt": 1 + i % 2} for i in range(12)]
        ct.harvests = [{"plot": str(101 + i), "harvest": 1, "yield_bu_a": 200.0 + 1.3 * i} for i in range(12)]
        write(ct, tmp_path / f"data/corn-foliar/clean/2025_IA_{name}.xlsx")
    with pytest.raises(SystemExit, match="2025_IA_Boone and 2025_IA_Story"):
        export("corn-foliar", tmp_path / "data", tmp_path / "exports")
