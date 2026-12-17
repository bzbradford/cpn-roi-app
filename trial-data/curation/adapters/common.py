"""What every adapter shares: a trial as records, written into the template; provenance; name lookups."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from curation import scales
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


# ── Blank ratings read as zero (DI50); severity scales (DI51) ──

BLANK_IS_ZERO_NOTE = (
    "the trial teams scout for every foliar disease at each rating and record only those they find, leaving "
    "the rest blank or without a column (DI50)"
)
_SOY = ("severity_pct", "incidence_pct")
CORN_LEAVES = ("whole_plot", "ear", "ear_minus_2", "ear_minus_1", "ear_plus_1", "ear_plus_2")
# Per system: every disease scouted at each foliar rating (white mold is not: its own protocol), with the
# measures a 0 may go in (the first where the rating records none of them). The diseases are those any
# trial of the system records; 'total foliar' is a sum or overall rating, never filled.
SCOUTED: dict[str, dict[str, tuple[str, ...]]] = {
    "soybean-foliar": {
        "frogeye leaf spot": _SOY,
        "Septoria brown spot": _SOY,
        "Cercospora leaf blight": _SOY,
        "target spot": _SOY,
        "soybean rust": _SOY,
        "downy mildew": _SOY,  # first recorded in 2026
        "sudden death syndrome": ("index_0_100",),
    },
    "corn-foliar": dict.fromkeys(
        (
            "gray leaf spot",
            "northern corn leaf blight",
            "southern rust",
            "common rust",
            "tar spot",
            "Curvularia leaf spot",
            "southern corn leaf blight",
            "Bizarro spot",
            "bacterial leaf streak",
            "Goss's wilt",
            "Holcus leaf spot",
            "Physoderma brown spot",
            "Diplodia leaf streak",
            "eyespot",
            "Langston leaf spot",
        ),
        CORN_LEAVES,
    ),
}
SEVERITY_MEASURES = {"soybean-foliar": ("severity_pct",), "corn-foliar": CORN_LEAVES}


def zero_unrated(
    ct: CleanTrial, sheet: str = "Foliar disease", keep_blank: dict[str, str] | None = None
) -> dict[str, int]:
    """Read a disease not recorded at a rating as 0 on the plots rated then (DI50). Returns counts.

    A rating is one (date, growth stage) of `sheet`; the 2022–25 soybean sheet and most corn trials have one,
    undated. At each, a scouted disease (`SCOUTED`) with no value on any plot gets 0 on every plot (and
    subsample) rated then, in the measures the rating uses (corn: the leaf positions; soybean: severity, and
    incidence where recorded), or else its first measure. A trial without a rating in `sheet` gets one undated
    rating of 0s on its plots with a yield.

    A disease the trial records at another of its ratings is filled only at ratings dated before its first
    value (not there yet); elsewhere its absence says the team rated other diseases that day (a disease
    doesn't vanish), and an undated rating can't be placed. A rating of 'total foliar' alone separated no
    diseases: nothing is filled there. Blanks in a disease's column at a rating where it has values stay
    blank: cells not filled in (lost plots, a rep not rated); they are counted here. `keep_blank` names
    diseases the trial rated in a form that can't be used (disease → why): never filled.
    """
    keep_blank = keep_blank or {}
    scouted = {d: ms for d, ms in SCOUTED[ct.system].items() if d not in keep_blank}
    for disease, why in keep_blank.items():
        ct.note(f"{disease} left blank, not read as not found: {why}")
    allowed = {m for ms in scouted.values() for m in ms}
    rows = ct.ratings.get(sheet, [])
    recorded = [r for r in rows if any(r.get(m) is not None for m in allowed)]
    events: dict[tuple[Any, Any], list[Row]] = {}
    for r in recorded:
        events.setdefault((r.get("date"), r.get("growth_stage")), []).append(r)
    first: dict[str, Any] = {}  # disease → its first rating's date (None when undated)
    for (when, _), at in sorted(events.items(), key=lambda kv: (kv[0][0] is not None, kv[0][0] or date.min)):
        for r in at:
            first.setdefault(r["disease"], when)
    unrated_trial = not events
    if unrated_trial:
        events[(None, None)] = []
    with_yield = [
        h["plot"] for h in ct.harvests if any(v is not None for k, v in h.items() if k.endswith("_a"))
    ]
    order = {p["plot"]: i for i, p in enumerate(ct.plots)}
    added: list[Row] = []
    by_disease: dict[str, int] = {}
    counts = {"filled": 0, "ratings": 0 if unrated_trial else len(events), "blank_cells": 0, "not_filled": 0}
    for (when, stage), at in events.items():
        present = {r["disease"] for r in at}
        if at and present <= scales.NOT_A_DISEASE:
            continue
        units = (
            [(p, None) for p in with_yield]
            if unrated_trial
            else sorted(
                {(r["plot"], r.get("subsample")) for r in at}, key=lambda u: (order.get(u[0], 0), str(u[1]))
            )
        )
        used = {m for r in at for m in allowed if r.get(m) is not None}
        for disease, measures in scouted.items():
            if disease in present:
                have = {(r["plot"], r.get("subsample")) for r in at if r["disease"] == disease}
                counts["blank_cells"] += len(set(units) - have)
                continue
            if disease in first and not (
                when is not None and first[disease] is not None and when < first[disease]
            ):
                counts["not_filled"] += 1
                continue
            fill = [m for m in measures if m in used] or [measures[0]]
            for plot, sub in units:
                row: Row = {"plot": plot, "date": when, "growth_stage": stage, "disease": disease}
                if sub is not None:
                    row["subsample"] = sub
                row.update(dict.fromkeys(fill, 0.0))
                added.append(row)
            by_disease[disease] = by_disease.get(disease, 0) + 1
    if added:
        ct.ratings[sheet] = rows + added
        counts["filled"] = len(added)
        where = (
            "the trial has no foliar rating: read as one undated rating with every disease 0 on its plots "
            "with a yield"
            if unrated_trial
            else f"at {len(events)} rating(s), diseases without a value then set to 0 on the plots rated"
        )
        filled = ", ".join(f"{d} ({n})" if len(events) > 1 else d for d, n in by_disease.items())
        ct.note(
            f"blank ratings read as 0: {BLANK_IS_ZERO_NOTE}; {where}: {filled}; {len(added)} rows added",
            "corrected",
        )
    if counts["not_filled"]:
        ct.note(
            "diseases rated at some ratings and not at others: no 0 at a rating after their first value or "
            "an undated one (the team rated other diseases then; DI50)"
        )
    if counts["blank_cells"]:
        ct.note(
            f"{counts['blank_cells']} blank cells in rated disease columns left blank (a disease rated on other "
            "plots at the same rating: a cell not filled in, not a 0; DI50)"
        )
    return counts


def rate_scale(ct: CleanTrial, sheet: str = "Foliar disease") -> scales.Decision | None:
    """Decide the scale of a trial's severities and convert class scores to % in place (`curation.scales`,
    DI51), naming the scale in the trial's Severity scale ('unknown' where it is: the export withholds the
    trial); the raw file keeps the scores. Run before `zero_unrated`: its 0s are not scores."""
    rows = ct.ratings.get(sheet, [])
    measures = SEVERITY_MEASURES[ct.system]
    by_disease: dict[str, list[float]] = {}
    for r in rows:
        for m in measures:
            if r.get(m) is not None:
                by_disease.setdefault(r["disease"], []).append(r[m])
    if not by_disease:
        return None
    decision = scales.decide(ct.system, ct.trial["state"], by_disease)
    key = (
        ct.system,
        ct.trial.get("year"),
        ct.trial["state"],
        ct.trial.get("location") or ct.trial.get("county"),
    )
    if (doubt := scales.UNKNOWN_TRIALS.get(key)) is not None:
        decision = scales.Decision(scales.PERCENT, f"unknown: {doubt}", known=False)
    if (stated := scales.STATED_TRIALS.get(key)) is not None:
        decision = scales.Decision(stated[0], f"stated: {stated[1]}")
    n = scales.rescale(rows, decision, measures)
    if n:
        ct.trial["severity_scale"] = decision.scale.name
        ct.note(
            f"severities rated on a class scale ({decision.rule}; DI51): {n} converted to % by "
            f"{decision.scale.describe()}; the scores are in the source file",
            "corrected",
        )
    if not decision.known:
        ct.trial["severity_scale"] = scales.UNKNOWN
        ct.note(
            f"severity scale unknown ({decision.rule}; DI51): Severity scale '{scales.UNKNOWN}', the trial "
            "withheld from the export (curation.export)"
        )
    return decision
