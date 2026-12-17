"""The export as one Excel workbook: exports/<system>/<system>.xlsx, a sheet per CSV table.

Written by `curation.export` beside the CSVs, for people who'd rather open one file than ten. The sheets
look like the data template's: the same green header row of column labels (hover for the column's id,
as in the CSVs and the dictionary, and its description), frozen, with real numbers and dates. Treatments,
Plots and Harvests are the template's sheets with a Trial ID column in front; Trials has one trial per row;
Ratings is long, as in ratings.csv. A Readme sheet says what the export is, and Dictionary lists every
column as export.json does.

The CSVs and export.json stay the contract: the workbook isn't in export.json's tables or checksums, and
isn't byte-for-byte reproducible (Excel files carry timestamps), so consumers read the CSVs.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet._write_only import WriteOnlyWorksheet

from curation.schema import SCHEMA_DIR
from curation.template import DATE_FORMAT, HEADER_FILL, HEADER_FONT, HELP_FONT, REQUIRED_FONT

# CSV table → sheet name, in the workbook's order
SHEETS = {
    "trials": "Trials",
    "treatments": "Treatments",
    "plots": "Plots",
    "harvests": "Harvests",
    "ratings": "Ratings",
    "trial_means": "Trial means",
    "products": "Products",
    "ingredients": "Ingredients",
    "label-rates": "Label rates",
}
# Labels for the columns the export adds (the rest come from the dictionary)
EXTRA_LABELS = {
    "trial_id": "Trial ID",
    "rating": "Rating sheet",
    "measure": "Measure",
    "value": "Value",
    "notes": "Notes",
}
# Numeric columns of the reference tables (read from CSV as text)
REFERENCE_NUMBERS = {"concentration_pct", "rate_min", "rate_max", "max_per_season"}


def _number(v: str) -> float | str | None:
    if not v.strip():
        return None
    try:
        return float(v)
    except ValueError:
        return v


def _header(ws: WriteOnlyWorksheet, columns: list[tuple[str, str, str]]) -> list[WriteOnlyCell]:
    """Header cells for (id, label, help) columns, styled as the template's."""
    cells = []
    for i, (cid, label, text) in enumerate(columns, start=1):
        c = WriteOnlyCell(ws, label)
        c.fill, c.font = HEADER_FILL, HEADER_FONT
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.comment = Comment(f"{cid}" + (f": {text}" if text else ""), "export", width=300, height=120)
        cells.append(c)
        ws.column_dimensions[get_column_letter(i)].width = max(10, min(32, len(label) + 4))
    return cells


def _value(ws: WriteOnlyWorksheet, v: Any) -> Any:
    if isinstance(v, date):
        c = WriteOnlyCell(ws, v)
        c.number_format = DATE_FORMAT
        return c
    return v


def _table(wb: Workbook, name: str, columns: list[tuple[str, str, str]], rows: list[list[Any]]) -> None:
    ws = wb.create_sheet(name)
    ws.freeze_panes = "B2" if columns and columns[0][0] == "trial_id" else "A2"
    ws.row_dimensions[1].height = 32
    ws.append(_header(ws, columns))
    for r in rows:
        ws.append([_value(ws, v) for v in r])


def _readme(wb: Workbook, meta: dict[str, Any]) -> None:
    ws = wb.create_sheet("Readme")
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 100
    lines: list[tuple[Any, ...]] = [
        (f"{meta['title']}: trial data export", Font(bold=True, size=14)),
        (
            f"Exported {meta['exported']} from {len(meta['sources'])} trial workbooks "
            f"(template version {meta['template_version']}).",
            HELP_FONT,
        ),
        (f"System: {meta['system']}. Yield basis: {meta['yield_basis']}.", HELP_FONT),
        ("",),
        ("A sheet per table of the export's CSV files, the same rows and columns.", REQUIRED_FONT),
        ("Headers are the template's labels; hover over one for the column's id and description.",),
        ("Blank means missing, never 0. Excluded plots stay, with their flag.",),
        ("",),
        ("Sheet", REQUIRED_FONT, "Table, rows"),
    ]
    for table, sheet in SHEETS.items():
        t = meta["tables"].get(f"{table}.csv")
        if t is not None:
            lines.append((sheet, None, f"{table}.csv, {t['rows']} rows"))
    lines.append(("Dictionary", None, "every column: its table, id, label, type, range and description"))
    if meta.get("withheld"):
        lines += [("",), ("Trials withheld from the export", REQUIRED_FONT)]
        lines += [(w["trial_id"], None, w["reason"]) for w in meta["withheld"]]
    for text, font, *rest in (line + (None,) * (2 - len(line)) for line in lines):
        a = WriteOnlyCell(ws, text)
        if font:
            a.font = font
        ws.append([a, *rest])


def _dictionary(wb: Workbook, meta: dict[str, Any]) -> None:
    d = meta["dictionary"]
    keys = ("table", "id", "label", "type", "min", "max", "vocabulary", "rating", "description")
    rows = [[c.get("table"), c["id"], c["label"], c["type"], c.get("min"), c.get("max"),
             c.get("vocabulary"), None, c.get("description")] for c in d["columns"]]  # fmt: skip
    rows += [["ratings (measure)", c["id"], c["label"], c["type"], c.get("min"), c.get("max"),
              c.get("vocabulary"), c["rating"], c.get("description")] for c in d["rating_measures"]]  # fmt: skip
    _table(wb, "Dictionary", [(k, k.capitalize(), "") for k in keys], rows)


def write(
    path: Path, columns: dict[str, list[str]], rows: dict[str, list[dict[str, Any]]], meta: dict[str, Any]
) -> None:
    """Write the workbook from the export's tables (`Export.columns`, `Export.rows`) and its export.json."""
    described = {(c["table"], c["id"]): c for c in meta["dictionary"]["columns"]}
    wb = Workbook(write_only=True)
    _readme(wb, meta)
    for table, sheet in SHEETS.items():
        if table in columns:
            cols = []
            for cid in columns[table]:
                c = described.get((table, cid), {})
                label = c.get("label") or EXTRA_LABELS.get(cid, cid)
                cols.append((cid, label, c.get("description", "")))
            _table(wb, sheet, cols, [[r.get(cid) for cid in columns[table]] for r in rows[table]])
        else:  # a reference table, copied from curation/schema/
            with (SCHEMA_DIR / f"{table}.csv").open(newline="", encoding="utf-8") as f:
                header, *body = list(csv.reader(f))
            _table(
                wb,
                sheet,
                [(h, h, "") for h in header],
                [
                    [
                        (_number(v) if h in REFERENCE_NUMBERS else v or None)
                        for h, v in zip(header, r, strict=True)
                    ]
                    for r in body
                ],
            )
    _dictionary(wb, meta)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
