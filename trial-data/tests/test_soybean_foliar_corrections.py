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
