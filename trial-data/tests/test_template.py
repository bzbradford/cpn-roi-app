"""The generated templates, filled in as a collaborator would, pass the validator; broken ones don't."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook

from curation.schema import aliases, products, split_treatment, system_spec, systems
from curation.template import build
from curation.validate import validate


def fill(path: Path, system: str, edit: Any = None) -> Path:
    """Generate the system's template, fill a small valid trial into it, optionally break it, save."""
    build(system).save(path)
    wb = load_workbook(path)
    crop = system_spec(system).crop
    trial = {
        "Trial ID": "2025_IA_SERF",
        "Year": 2025,
        "State or province": "IA",
        "County": "Washington",
        "Nearest town": "Crawfordsville",
        "Site": "SERF",
        "Organization": "A university",
        "Contact name": "A cooperator",
        "Trial type": "uniform",
        "Experimental design": "RCBD",
        "Replications": 2,
        "Planting date": date(2025, 5, 1),
        "Irrigated": "No",
        "Inoculated": "No",
    }
    ws = wb["Trial"]
    for row in ws.iter_rows(min_row=2):
        label = str(row[0].value).removesuffix(" *")
        if label in trial:
            row[1].value = trial[label]
    product = {"corn": "Veltyma", "soybean": "Endura", "alfalfa": "Headline"}[crop]
    stage = {"corn": "R1", "soybean": "R3", "alfalfa": "bud"}[crop]
    t = wb["Treatments"]
    t.append([1, "Untreated", None, "Nontreated"])
    t.append([2, product, 1, product, 7, "fl oz/A", stage, date(2025, 7, 10), "ground"])
    p = wb["Plots"]
    for plot, rep, trt in (("101", 1, 1), ("102", 1, 2), ("201", 2, 2), ("202", 2, 1)):
        p.append([plot, rep, trt])
    h = wb["Harvests"]
    for plot in ("101", "102", "201", "202"):
        h.append([plot, 1, date(2025, 10, 1), 1.5 if crop == "alfalfa" else 50])
    if edit:
        edit(wb)
    wb.save(path)
    return path


def errors(path: Path) -> list[str]:
    return [i.message for i in validate(path) if i.level == "error"]


@pytest.mark.parametrize("system", systems())
def test_filled_template_is_valid(tmp_path: Path, system: str) -> None:
    path = fill(tmp_path / "2025_IA_SERF.xlsx", system)
    issues = validate(path)
    assert [i for i in issues if i.level == "error"] == []
    assert [str(i) for i in issues] == []


def test_template_has_every_sheet_and_hidden_lists(tmp_path: Path) -> None:
    wb = build("corn-foliar")
    assert wb.sheetnames == [
        "Readme",
        "Trial",
        "Treatments",
        "Plots",
        "Harvests",
        "Foliar disease",
        "Ear rot",
        "Mycotoxins",
        "Lists",
    ]
    assert wb["Lists"].sheet_state == "hidden"
    assert wb["Treatments"]["D1"].value == "Product *"


def test_missing_written_as_na_is_an_error(tmp_path: Path) -> None:
    path = fill(tmp_path / "2025_IA_SERF.xlsx", "corn-foliar", lambda wb: wb["Harvests"].cell(2, 4, "NA"))
    assert errors(path) == ["'NA' for missing: leave the cell blank"]


def test_plot_with_unknown_treatment(tmp_path: Path) -> None:
    path = fill(tmp_path / "2025_IA_SERF.xlsx", "corn-foliar", lambda wb: wb["Plots"].append(["301", 2, 9]))
    assert "trt 9 is not on the Treatments sheet" in errors(path)


def test_legacy_product_spelling(tmp_path: Path) -> None:
    path = fill(
        tmp_path / "2025_IA_SERF.xlsx", "corn-foliar", lambda wb: wb["Treatments"].cell(3, 4, "HeadlineAMP")
    )
    assert "'HeadlineAMP' is a legacy spelling: use 'Headline AMP'" in errors(path)


def test_new_product_is_a_warning(tmp_path: Path) -> None:
    path = fill(
        tmp_path / "2025_IA_SERF.xlsx", "corn-foliar", lambda wb: wb["Treatments"].cell(3, 4, "Brand New")
    )
    assert errors(path) == []
    assert any("not in the product list" in i.message for i in validate(path))


def test_ratings_reference_known_plots_once(tmp_path: Path) -> None:
    def edit(wb: Any) -> None:
        ws = wb["Foliar disease"]
        ws.append(["101", date(2025, 8, 20), "R5", 1, "tar spot", None, None, 5])
        ws.append(["101", date(2025, 8, 20), "R5", 1, "tar spot", None, None, 6])
        ws.append(["999", date(2025, 8, 20), "R5", 1, "tar spot", None, None, 6])

    found = errors(fill(tmp_path / "2025_IA_SERF.xlsx", "corn-foliar", edit))
    assert any(m.startswith("same plot, date, growth_stage, subsample, disease as row 2") for m in found)
    assert "plot 999 is not on the Plots sheet" in found


def test_white_mold_counts_must_add_up(tmp_path: Path) -> None:
    def edit(wb: Any) -> None:
        wb["White mold"].append(["101", date(2025, 8, 20), "R6", None, 30, 20, 5, 3, 1])

    assert "class counts sum to 29, not 30" in errors(
        fill(tmp_path / "2025_IA_SERF.xlsx", "soybean-white-mold", edit)
    )


def test_trial_id_must_match_year_and_state(tmp_path: Path) -> None:
    def edit(wb: Any) -> None:
        for row in wb["Trial"].iter_rows(min_row=2):
            if row[0].value == "Trial ID *":
                row[1].value = "2024_WI_SERF"

    found = errors(fill(tmp_path / "2024_WI_SERF.xlsx", "corn-foliar", edit))
    assert "year 2024 in the ID, 2025 in Year" in found
    assert "state WI in the ID, IA in State" in found


def test_check_with_other_products_is_an_error(tmp_path: Path) -> None:
    path = fill(
        tmp_path / "2025_IA_SERF.xlsx",
        "corn-foliar",
        lambda wb: wb["Treatments"].append([1, None, 1, "Tilt"]),
    )
    assert "trt 1 is the untreated check but has other rows" in errors(path)


def test_aliases_resolve_to_known_products() -> None:
    known = set(products())
    for legacy, treatment in aliases().items():
        assert all(p in known for p in split_treatment(treatment)), legacy
