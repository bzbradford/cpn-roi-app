"""What every adapter shares: a trial as records, written into the template; provenance; name lookups."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from curation.schema import CURATION_SHEETS, Sheet, aliases, products, system_spec
from curation.template import build

ROOT = Path(__file__).resolve().parent.parent.parent  # trial-data/
DATA = ROOT / "data"

Row = dict[str, Any]


@dataclass
class CleanTrial:
    """One trial in the template's terms: column id → value, per sheet."""

    system: str
    trial: Row
    treatments: list[Row] = field(default_factory=list)
    plots: list[Row] = field(default_factory=list)
    harvests: list[Row] = field(default_factory=list)
    ratings: dict[str, list[Row]] = field(default_factory=dict)  # sheet name → rows
    provenance: list[Row] = field(default_factory=list)
    extras: list[Row] = field(default_factory=list)

    def note(self, description: str, step: str = "adapted", tool: str = "") -> None:
        self.provenance.append({"date": date.today(), "step": step, "tool": tool, "description": description})


def _fill_table(ws: Any, sheet: Sheet, rows: list[Row]) -> None:
    for r, row in enumerate(rows, start=2):
        unknown = set(row) - {c.id for c in sheet.columns}
        assert not unknown, f"{sheet.name}: no columns {unknown}"
        for i, c in enumerate(sheet.columns, start=1):
            v = row.get(c.id)
            if v is not None:
                cell = ws.cell(r, i, v)
                if isinstance(v, date):
                    cell.number_format = "yyyy-mm-dd"


def write(ct: CleanTrial, path: Path) -> None:
    spec = system_spec(ct.system)
    wb = build(ct.system)
    ws = wb["Trial"]
    labels = {c.label: c.id for c in spec.sheet("Trial").columns}
    for row in ws.iter_rows(min_row=2):
        cid = labels.get(str(row[0].value).removesuffix(" *"))
        if cid and ct.trial.get(cid) is not None:
            row[1].value = ct.trial[cid]
            if isinstance(ct.trial[cid], date):
                row[1].number_format = "yyyy-mm-dd"
    _fill_table(wb["Treatments"], spec.sheet("Treatments"), ct.treatments)
    _fill_table(wb["Plots"], spec.sheet("Plots"), ct.plots)
    _fill_table(wb["Harvests"], spec.sheet("Harvests"), ct.harvests)
    for name, rows in ct.ratings.items():
        _fill_table(wb[name], spec.sheet(name), rows)
    for sheet, rows in zip(CURATION_SHEETS, (ct.provenance, ct.extras), strict=True):
        ws = wb.create_sheet(sheet.name, index=wb.sheetnames.index("Lists"))
        for i, c in enumerate(sheet.columns, start=1):
            ws.cell(1, i, c.label)
        _fill_table(ws, sheet, rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


_manifest: dict[str, str] | None = None


def checksum(path: Path) -> str:
    """The file's SHA-256 as recorded in data/manifest.csv."""
    global _manifest
    if _manifest is None:
        with (DATA / "manifest.csv").open() as f:
            _manifest = {r["path"]: r["sha256"] for r in csv.DictReader(f)}
    return _manifest[path.relative_to(DATA).as_posix()]


def collected(ct: CleanTrial, source: Path, tool: str) -> None:
    ct.provenance.append(
        {
            "date": date.today(),
            "step": "adapted",
            "source": source.relative_to(DATA).as_posix(),
            "sha256": checksum(source),
            "tool": tool,
            "description": "converted from the source file to the data template",
        }
    )


def treatment(name: str) -> tuple[list[list[str]], str | None]:
    """A legacy product name → applications (each a list of products), and a note if the name was changed.

    Uses schema/aliases.csv; ' fb ' separates applications, ' + ' products applied together.
    """
    if name in products():
        return [[name]], None
    if name in aliases():
        expr = aliases()[name]
        apps = [[p for p in re.split(r" \+ ", a) if p] for a in expr.split(" fb ")] if expr else []
        return apps, f"'{name}' → '{expr}'" if expr else f"'{name}' is not a product"
    return [[name]], f"'{name}' is not in the product list: kept as written"


def slug(text: str) -> str:
    """'O'Brien' → 'OBrien', 'St. Joseph' → 'St-Joseph'."""
    text = re.sub(r"['.]", "", str(text).strip())
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")


def clean_value(v: Any) -> Any:
    """Legacy missing-value tokens → None; strings stripped."""
    if v is None:
        return None
    if isinstance(v, float) and v != v:  # NaN
        return None
    if isinstance(v, str):
        v = v.strip()
        if v.lower() in {"", "na", "n/a", ".", "-", "nan", "none"}:
            return None
    return v


def as_date(v: Any) -> date | None:
    v = clean_value(v)
    if v is None:
        return None
    if hasattr(v, "date"):
        return v.date()
    if isinstance(v, date):
        return v
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(str(v), fmt).date()
        except ValueError:
            continue
    return None
