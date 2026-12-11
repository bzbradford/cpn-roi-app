"""Write the blank Excel template for a crop system, from `schema.system_spec`.

    uv run python -m curation.template            # all systems → templates/<system>.xlsx
    uv run python -m curation.template corn-foliar

Dropdowns, number and date checks are Excel data validation; header notes carry each column's
description. Product dropdowns warn rather than block, so a product missing from the list can still be
entered (the validator then asks for it to be added to `schema/products.csv`).
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from curation.schema import TEMPLATE_VERSION, Column, Sheet, SystemSpec, system_spec, systems

ROOT = Path(__file__).resolve().parent.parent
ROWS = 2000  # rows covered by data validation on the table sheets
LISTS_SHEET = "Lists"

HEADER_FILL = PatternFill("solid", fgColor="1F5C2E")  # CPN dark green
HEADER_FONT = Font(bold=True, color="FFFFFF")
REQUIRED_FONT = Font(bold=True)
HELP_FONT = Font(italic=True, color="555555")
DATE_FORMAT = "yyyy-mm-dd"


def _list_ranges(wb: Workbook, spec: SystemSpec) -> dict[str, str]:
    ws = wb.create_sheet(LISTS_SHEET)
    ranges = {}
    for i, (name, values) in enumerate(sorted(spec.lists.items()), start=1):
        col = get_column_letter(i)
        ws.cell(1, i, name).font = REQUIRED_FONT
        for j, v in enumerate(values, start=2):
            ws.cell(j, i, v)
        ranges[name] = f"={LISTS_SHEET}!${col}$2:${col}${len(values) + 1}"
    ws.sheet_state = "hidden"
    return ranges


def _validation(c: Column, ranges: dict[str, str]) -> DataValidation | None:
    if c.type == "list":
        assert c.list is not None
        dv = DataValidation(type="list", formula1=ranges[c.list], allow_blank=True)
        dv.errorStyle = "stop" if c.strict else "warning"
        dv.error = (
            "Choose from the list."
            if c.strict
            else "Not in the list: check the spelling, or keep it if it's new."
        )
    elif c.type in ("integer", "number"):
        kind = "whole" if c.type == "integer" else "decimal"
        lo = c.min if c.min is not None else -1e12
        hi = c.max if c.max is not None else 1e12
        dv = DataValidation(
            type=kind, operator="between", formula1=str(lo), formula2=str(hi), allow_blank=True
        )
        dv.error = (
            f"A number between {lo:g} and {hi:g}." if kind == "decimal" else f"A whole number, {lo:g}–{hi:g}."
        )
    elif c.type == "date":
        dv = DataValidation(
            type="date", operator="greaterThan", formula1="32874", allow_blank=True
        )  # > 1990-01-01
        dv.error = "A date (yyyy-mm-dd)."
    else:
        return None
    dv.showErrorMessage = True
    dv.errorTitle = c.label
    return dv


def _help(c: Column) -> str:
    bits = [c.description] if c.description else []
    if c.required:
        bits.append("Required.")
    if c.type in ("integer", "number") and (c.min is not None or c.max is not None):
        bits.append(f"{c.min:g} to {c.max:g}." if c.min is not None and c.max is not None else "")
    return " ".join(b for b in bits if b)


def _table_sheet(ws: Worksheet, sheet: Sheet, ranges: dict[str, str]) -> None:
    for i, c in enumerate(sheet.columns, start=1):
        cell = ws.cell(1, i, c.label + (" *" if c.required else ""))
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if text := _help(c):
            cell.comment = Comment(text, "template")
        letter = get_column_letter(i)
        ws.column_dimensions[letter].width = max(10, min(32, len(c.label) + 4))
        if dv := _validation(c, ranges):
            dv.add(f"{letter}2:{letter}{ROWS}")
            ws.add_data_validation(dv)
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 32


def _trial_sheet(ws: Worksheet, spec: SystemSpec, ranges: dict[str, str]) -> None:
    for i, h in enumerate(("Field", "Value", "Notes", "Help"), start=1):
        cell = ws.cell(1, i, h)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    prefill = {"template_version": TEMPLATE_VERSION, "system": spec.system, "yield_basis": spec.yield_basis}
    for r, c in enumerate(spec.sheet("Trial").columns, start=2):
        ws.cell(r, 1, c.label + (" *" if c.required else "")).font = REQUIRED_FONT if c.required else Font()
        if c.id in prefill:
            ws.cell(r, 2, prefill[c.id])
        if c.type == "date":
            ws.cell(r, 2).number_format = DATE_FORMAT
        if dv := _validation(c, ranges):
            dv.add(f"B{r}")
            ws.add_data_validation(dv)
        ws.cell(r, 4, _help(c)).font = HELP_FONT
    for col, width in zip("ABCD", (26, 34, 30, 70), strict=True):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "B2"


def _readme(ws: Worksheet, spec: SystemSpec) -> None:
    rating_sheets = [s.name for s in spec.sheets if not s.required]
    lines = [
        (f"{spec.title}: data template", Font(bold=True, size=14)),
        (f"Template version {TEMPLATE_VERSION}, generated {date.today().isoformat()}.", HELP_FONT),
        ("", None),
        ("One workbook per trial (one site-year experiment). Please fill in:", REQUIRED_FONT),
        ("• Trial: the trial's details, one value per field.", None),
        (
            "• Treatments: one row per treatment × application × product (tank-mix partners and adjuvants are rows of their own).",
            None,
        ),
        ("• Plots: one row per plot (plot, rep, treatment).", None),
        ("• Harvests: one row per plot × harvest.", None),
        (f"• Ratings: {', '.join(rating_sheets)}. Use the sheets you rated; leave the others empty.", None),
        ("", None),
        ("Rules", REQUIRED_FONT),
        (
            "• Leave a cell blank when a value is missing. Never type 0, NA or '.' for missing: 0 means a measured zero.",
            None,
        ),
        ("• Columns marked * are required. Hover over a header for what it means and its unit.", None),
        ("• Use the dropdowns. If a product isn't in the list, type its label name; we'll add it.", None),
        ("• Dates as yyyy-mm-dd. Numbers only in number columns (units are in the header).", None),
        ("• Keep the sheet and column names as they are; add anything else in the Notes columns.", None),
    ]
    for r, (text, font) in enumerate(lines, start=1):
        cell = ws.cell(r, 1, text)
        if font:
            cell.font = font
    ws.column_dimensions["A"].width = 120


def build(system: str) -> Workbook:
    spec = system_spec(system)
    wb = Workbook()
    readme = wb.active
    assert readme is not None
    readme.title = "Readme"
    _readme(readme, spec)
    ranges = _list_ranges(wb, spec)
    for sheet in spec.sheets:
        ws = wb.create_sheet(sheet.name)
        if sheet.vertical:
            _trial_sheet(ws, spec, ranges)
        else:
            _table_sheet(ws, sheet, ranges)
    wb.move_sheet(LISTS_SHEET, offset=len(wb.sheetnames))
    return wb


def main(argv: list[str]) -> None:
    out = ROOT / "templates"
    out.mkdir(exist_ok=True)
    for system in argv or systems():
        path = out / f"{system}.xlsx"
        build(system).save(path)
        print(f"template: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main(sys.argv[1:])
