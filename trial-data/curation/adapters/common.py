"""What every adapter shares: a trial as records, written into the template; provenance; name lookups."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from curation.schema import CURATION_SHEETS, SCHEMA_DIR, TRIAL_MEANS, Sheet, aliases, products, system_spec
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
    means: list[Row] = field(default_factory=list)  # Trial means, for trials without plot data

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
    if ct.means:
        ws = wb.create_sheet(TRIAL_MEANS.name, index=wb.sheetnames.index("Provenance"))
        for i, c in enumerate(TRIAL_MEANS.columns, start=1):
            ws.cell(1, i, c.label)
        _fill_table(ws, TRIAL_MEANS, ct.means)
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
    apps = [[p for p in re.split(r" \+ ", a) if p] for a in name.split(" fb ")]
    parts = [p for a in apps for p in a]
    if len(parts) > 1 and all(p in products() for p in parts):  # 'Xyway LFR fb Topguard EQ': listed products
        return apps, None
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


# ── Rates and units ──

UNITS = [  # (pattern, unit), checked in order
    (r"fl\.?\s*oz", "fl oz/A"),
    (r"qt", "qt/A"),
    (r"pt|pint", "pt/A"),
    (r"%", "% v/v"),
    (r"oz", "fl oz/A"),  # the column is fl oz/ac; a bare 'oz' is read as fl oz
    (r"lb", "lb/A"),
]


def split_parts(text: str) -> list[str]:
    return [
        p.strip()
        for p in re.split(r"\s*(?:\+|&|,|\bfb(?=\b|\d)|_fb_|/(?![Aa]\b))\s*", text, flags=re.IGNORECASE)
        if p.strip()
    ]


def parse_rates(text: Any) -> list[tuple[float, str | None]] | None:
    """'1 qt/A + 10.5 fl oz/A' → [(1, 'qt/A'), (10.5, 'fl oz/A')]; unit None when not written; None when unreadable."""
    text = clean_value(text)
    if text is None:
        return []
    if isinstance(text, int | float):
        return [] if text == 0 else [(float(text), None)]
    out = []
    for part in split_parts(str(text)):
        m = re.match(r"^(\d+(?:\.\d+)?|\.\d+)\s*(.*)$", part)
        if not m:
            return None
        unit = next((u for pat, u in UNITS if re.search(pat, m[2], re.IGNORECASE)), None)
        out.append((float(m[1]), unit))
    if len(out) > 1 and out[-1][1] not in (None, "% v/v") and all(u is None for _, u in out[:-1]):
        out = [(v, out[-1][1]) for v, _ in out]  # '10/5 fl oz/A': one unit for all
    return out


LIQUID_UNITS = {"fl oz/A", "pt/A", "qt/A", "gal/A", "L/ha", "fl oz/100 gal"}
DRY_UNITS = {"oz/A", "lb/A"}


def _label_units() -> dict[str, list[tuple[str, float | None, float | None, str]]]:
    out: dict[str, list[tuple[str, float | None, float | None, str]]] = {}
    with (SCHEMA_DIR / "label-rates.csv").open() as f:
        for r in csv.DictReader(f):
            lo = float(r["rate_min"]) if re.fullmatch(r"[\d.]+", r["rate_min"]) else None
            hi = float(r["rate_max"]) if re.fullmatch(r"[\d.]+", r["rate_max"]) else None
            out.setdefault(r["product"], []).append((r["crop"], lo, hi, r["rate_unit"]))
    return out


_LABEL_UNITS = _label_units()


def unit_in_label_range(product: str, rate: float, crop: str) -> str | None:
    """The label's unit when the rate lies in a label range for the product (this crop's ranges first)."""
    rows = sorted(_LABEL_UNITS.get(product, []), key=lambda r: r[0] != crop)
    for _, lo, hi, unit in rows:
        if lo is not None and hi is not None and lo <= rate <= hi:
            return unit
    return None


def is_liquid(product: str) -> bool | None:
    """From the product's label rate units, else its formulation; None when unknown."""
    units = {u for _, _, _, u in _LABEL_UNITS.get(product, [])}
    if units & LIQUID_UNITS and not units & DRY_UNITS:
        return True
    if units & DRY_UNITS and not units & LIQUID_UNITS:
        return False
    form = products().get(product, {}).get("formulation", "").upper()
    if re.match(r"(SC|EC|SE|SL|CS|ME|F\b|EW|OD)", form):
        return True
    if re.match(r"(WG|WDG|DF|WP|SP|G\b|WSB)", form):
        return False
    return None
