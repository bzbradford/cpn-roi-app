"""Corrections to the 2022–25 soybean foliar pipeline input from the cooperators' workbooks (DI54). The
functions that read the workbooks need the data folder; these test the rules around them, without it."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook

from curation.adapters import soybean_foliar_corrections as sfc


def test_wi_layout_from_the_randomization() -> None:
    # Rep from the plot number; the second check (trt 12) numbered as the first, as the pipeline input does.
    assert sfc.wi_layout([(101, 5), (107, 12), (110, 1), (208, 1)]) == {
        101: (1, 5),
        107: (1, 1),
        110: (1, 1),
        208: (2, 1),
    }


def test_dry_matter_to_13_percent() -> None:
    # 2023 NE Harvard plot 101: 14.87 lb at 11.75% moisture on 0.003855 acre is 56.74 dry bu/A.
    dry = 14.87 * (1 - 0.1175) / 60 / 0.003855
    assert sfc.dry_to_13(dry) == pytest.approx(14.87 * (100 - 11.75) / 87 / 60 / 0.003855)
    assert sfc.dry_to_13(87.0) == pytest.approx(100.0)


def test_from_plots_and_correct() -> None:
    rows = [{"_row": 2, "Plot": 101.0, "FLS Severity": 4}, {"_row": 3, "Plot": 102.0, "FLS Severity": 1}]
    changes = sfc.from_plots(rows, "FLS Severity", {101: 1, 102: 1}, "why")
    assert [(c.row["Plot"], c.new) for c in changes] == [(101.0, 1)]  # unchanged values aren't changes
    with pytest.raises(ValueError, match="plots \\[103\\]"):
        sfc.from_plots(rows, "FLS Severity", {103: 1}, "why")


def test_correct_records_old_values(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [{"_row": 2, "Plot": 101, "Yield (bu/ac)": None}]
    fix = lambda rs: sfc.from_plots(rs, "Yield (bu/ac)", {101: 64.9}, "lost")  # noqa: E731
    monkeypatch.setitem(sfc.CORRECTIONS, (2099, "ND", "Oakes"), [(Path("x.xlsx"), fix)])
    done, sources = sfc.correct((2099, "ND", "Oakes"), rows)
    assert rows[0]["Yield (bu/ac)"] == 64.9
    assert [(c.column, old) for c, old in done] == [("Yield (bu/ac)", None)] and sources == [Path("x.xlsx")]
    assert sfc.correct((2099, "ND", "Fargo"), rows) == ([], [])


def test_sheet_rows_repeated_headers(tmp_path: Path) -> None:
    # 2023 MS Stoneville_2's '10DAA rate' repeats its rating columns as treatment means to the right.
    wb = Workbook()
    ws = wb.active
    ws.title = "10DAA rate"
    ws.append(["PLOT", "TARG", None, "TARG"])
    ws.append([407, 1, None, 0.25])
    wb.save(tmp_path / "x.xlsx")
    assert sfc.sheet_rows(tmp_path / "x.xlsx", "10DAA rate") == [
        {"PLOT": 407, "TARG": 1, "_2": None, "TARG_3": 0.25}
    ]


def test_every_correction_names_its_trial_and_source() -> None:
    for (year, state, location), fixes in sfc.CORRECTIONS.items():
        assert 2022 <= year <= 2025 and len(state) == 2 and location
        assert all(src.suffix == ".xlsx" and "soybean-foliar/raw" in src.as_posix() for src, _ in fixes)


def ky_sheet(path: Path) -> None:
    """A two-plot Kentucky sheet in the 2025 template's layout: three readings and an incidence per date."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Kentucky - Princeton"
    dates = ("8/15/2025", "8/29/2025", "9/11/2025")
    head = ["State", "Location", "Plot", "Rep", "Primary Disease"]
    for i, d in enumerate(dates):
        gap = "  " if i == 2 else " "  # the sheet's last date has two spaces before its first reading
        head += [f"FLS Sev% 1{gap}({d})", f"FLS Sev% 2 ({d})", f"FLS Sev% 3 ({d})", f"FLS Inc % ({d})"]
    ws.append([*head, "Yield (bu/a)", "Phyto % (8/15/2025)", "Defoliation (%) (9/15/2025)"])
    ws.append(
        [
            "Kentucky",
            "Princeton",
            17101,
            1,
            "Frogeye leaf spot",
            7,
            8,
            5,
            85,
            15,
            12,
            12,
            100,
            20,
            25,
            25,
            100,
            40.1,
            0,
            85,
        ]
    )
    ws.append(
        [None, None, 17102, 1, "Frogeye leaf spot", 1, 1, 1, 35, 2, 1, 1, 60, 2, 2, 3, 85, 48.0, ".", 75]
    )
    wb.save(path)


def test_ky_2025_ratings_are_the_mean_of_three_readings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ky_sheet(tmp_path / "t.xlsx")
    monkeypatch.setattr(sfc, "TEMPLATE_2025", tmp_path / "t.xlsx")
    sup = sfc.ky_ratings("Kentucky - Princeton")
    first = [r for r in sup.ratings if r["plot"] == 17101]
    assert [(r["date"].isoformat(), r["severity_pct"], r["incidence_pct"]) for r in first] == [
        ("2025-08-15", pytest.approx(20 / 3), 85.0),
        ("2025-08-29", pytest.approx(13.0), 100.0),
        ("2025-09-11", pytest.approx(70 / 3), 100.0),  # the compiled sheet had 25, the third reading
    ]
    cols = {x["column"].split(": ", 1)[1] for x in sup.extras if x["plot"] == 17102}
    assert "Defoliation (%) (9/15/2025)" in cols and not any(
        c.startswith("Phyto") for c in cols
    )  # '.' is blank
    assert len([x for x in sup.extras if x["plot"] == 17101]) == 11  # nine readings, Phyto, defoliation


def test_nc_rocky_mount_2025_row_width_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "North Carolina"
    ws.append(["State", "Location", "Plot", "Primary Disease", "Row Spacing (in)"])
    ws.append(["NC", "Lewiston-Woodville", 101, "Frogeye Leaf Spot", "36 in."])
    for plot in range(40):
        ws.append(["NC", "Rocky Mount", 101 + plot, ".", "30 in"])
    wb.save(tmp_path / "t.xlsx")
    monkeypatch.setattr(sfc, "TEMPLATE_2025", tmp_path / "t.xlsx")
    rows = [
        {"_row": 2, "Plot": 101, "FLS Severity": 0, "Row Width (in)": 36},
        {"_row": 3, "Plot": 205, "FLS Severity": 0, "Row Width (in)": 30},
    ]
    # the frogeye 0s stay (DI50: '.' read as nothing found); only the row width changes
    assert [(c.row["Plot"], c.column, c.new) for c in sfc.nc_rocky_mount_2025(rows)] == [
        (101, "Row Width (in)", 30)
    ]
    assert (2025, "NC", "Edgecomb") not in sfc.KEEP_BLANK


def test_every_supplement_names_its_trial() -> None:
    for (year, state, location), adds in sfc.SUPPLEMENTS.items():
        assert year == 2025 and len(state) == 2 and location
        assert all(src == sfc.TEMPLATE_2025 for src, _ in adds)
