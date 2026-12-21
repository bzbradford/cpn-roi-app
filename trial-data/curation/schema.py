"""The data template's definition: sheets, columns and vocabularies, per crop system.

Structure (which sheets, which columns) is defined here; vocabularies (products, growth stages, lists,
harvest measures, rating protocols) come from the CSV files in `schema/`. The template generator
(`template.py`) and the validator (`validate.py`) both build on `system_spec`, so they cannot disagree.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parent / "schema"
TEMPLATE_VERSION = "0.1"

TYPES = ("text", "integer", "number", "date", "list")
SEPARATORS = re.compile(r" fb | \+ ")


@dataclass(frozen=True)
class Column:
    id: str
    label: str  # the header people see; the validator matches on it
    type: str = "text"
    required: bool = False
    list: str | None = None  # vocabulary name, for type "list"
    min: float | None = None
    max: float | None = None
    description: str = ""
    strict: bool = True  # list columns: reject values outside the list (False: warn, e.g. new products)

    def __post_init__(self) -> None:
        assert self.type in TYPES, self.type
        assert (self.type == "list") == (self.list is not None), self.id


@dataclass(frozen=True)
class Sheet:
    name: str
    columns: tuple[Column, ...]
    description: str = ""
    vertical: bool = False  # the trial sheet: one field per row (Field / Value / Notes)
    required: bool = True

    def column(self, id_: str) -> Column:
        return next(c for c in self.columns if c.id == id_)


@dataclass(frozen=True)
class SystemSpec:
    system: str
    crop: str
    title: str
    yield_basis: str
    sheets: tuple[Sheet, ...]
    lists: dict[str, list[str]] = field(default_factory=dict)

    def sheet(self, name: str) -> Sheet:
        return next(s for s in self.sheets if s.name == name)


def _read(name: str) -> list[dict[str, str]]:
    with (SCHEMA_DIR / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(v: str) -> float | None:
    return float(v) if v.strip() else None


@cache
def products() -> dict[str, dict[str, str]]:
    return {r["product"]: r for r in _read("products.csv")}


@cache
def aliases() -> dict[str, str]:
    """Legacy name → treatment in clean names ('' when the legacy value is not a product)."""
    return {r["legacy_name"]: r["treatment"] for r in _read("aliases.csv")}


def systems() -> list[str]:
    return [r["system"] for r in _read("systems.csv")]


def _vocabularies(crop: str) -> dict[str, list[str]]:
    lists: dict[str, list[str]] = {}
    for r in _read("lists.csv"):
        lists.setdefault(r["list"], []).append(r["value"])
    stages = sorted(
        (r for r in _read("growth-stages.csv") if r["crop"] == crop), key=lambda r: int(r["order"])
    )
    lists["growth_stage"] = [r["stage"] for r in stages]
    crop_products = [p for p, r in products().items() if crop in r["crops"].split("; ")]
    lists["product"] = ["Nontreated", *sorted((p for p in crop_products if p != "Nontreated"), key=str.lower)]
    return lists


# ── Common sheets ────────────────────────────────────────────────────────────────────────────────

TRIAL = Sheet(
    "Trial",
    vertical=True,
    description="One value per field. Required fields are marked *.",
    columns=(
        Column(
            "template_version", "Template version", required=True, description="Filled in by the template"
        ),
        Column("system", "Trial system", required=True, description="Filled in by the template"),
        Column(
            "trial_id",
            "Trial ID",
            required=True,
            description="<year>_<state>_<site>, with _2, _3 … for further trials at the site, e.g. 2025_IA_SERF",
        ),
        Column("year", "Year", "integer", True, min=1990, max=2100),
        Column("state", "State or province", "list", True, list="state"),
        Column("county", "County", required=True),
        Column("location", "Nearest town", required=True),
        Column("site", "Site", required=True, description="Station or farm name, as you call it"),
        Column("latitude", "Latitude", "number", min=-90, max=90, description="Decimal degrees"),
        Column(
            "longitude",
            "Longitude",
            "number",
            min=-180,
            max=180,
            description="Decimal degrees (negative west)",
        ),
        Column("organization", "Organization", required=True),
        Column("contact", "Contact name", required=True),
        Column("contact_email", "Contact email"),
        Column("trial_type", "Trial type", "list", True, list="trial_type"),
        Column("design", "Experimental design", "list", True, list="design"),
        Column("reps", "Replications", "integer", True, min=1, max=20),
        Column("plot_length_ft", "Plot length (ft)", "number", min=1, max=2000),
        Column("plot_width_ft", "Plot width (ft)", "number", min=1, max=200),
        Column("rows_per_plot", "Rows per plot", "integer", min=1, max=48),
        Column("row_spacing_in", "Row spacing (in)", "number", min=1, max=60),
        Column("harvested_rows", "Harvested rows", "integer", min=1, max=48),
        Column("planting_date", "Planting date", "date", True),
        Column("seeding_rate", "Seeding rate (seeds/A)", "number", min=0, max=2_000_000),
        Column(
            "hybrid_variety",
            "Hybrid or variety",
            description="Leave blank if it varies by plot (Plots sheet)",
        ),
        Column("previous_crop", "Previous crop"),
        Column("tillage", "Tillage", "list", list="tillage"),
        Column("residue", "Residue", "list", list="residue"),
        Column("irrigated", "Irrigated", "list", True, list="yes_no"),
        Column("inoculated", "Inoculated", "list", True, list="yes_no"),
        Column("inoculum", "Inoculum", description="Pathogen and method, if inoculated"),
        Column("soil_type", "Soil type"),
        Column(
            "severity_scale",
            "Severity scale",
            description="Filled in by curation: the scale the foliar severities were rated on where not % leaf "
            "area (they are converted to %)",
        ),
        Column(
            "yield_basis",
            "Yield basis",
            required=True,
            description="Filled in by the template; change if different",
        ),
        Column(
            "notes",
            "Notes",
            description="Weather events, hail, lodging, anything that affects how to read the data",
        ),
        Column(
            "legacy_id",
            "Legacy trial ID",
            description="Filled in by curation: the trial's ID in earlier datasets",
        ),
    ),
)

# Curation-only sheets: added by adapters, not part of the template people fill in.
PROVENANCE = Sheet(
    "Provenance",
    description="One row per curation step: where the data came from and every change made to it.",
    required=False,
    columns=(
        Column("date", "Date", "date", True),
        Column("step", "Step", required=True, description="collected, adapted, corrected, validated"),
        Column("source", "Source", description="Path under data/, as in data/manifest.csv"),
        Column("sha256", "SHA-256"),
        Column("tool", "Tool", description="Adapter or person (by role)"),
        Column("description", "Description", required=True),
    ),
)
SOURCE_EXTRAS = Sheet(
    "Source extras",
    description="Source values the template has no place for, verbatim.",
    required=False,
    columns=(
        Column("source_row", "Source row", "integer"),
        Column("plot", "Plot"),
        Column("column", "Source column", required=True),
        Column("value", "Value"),
    ),
)
CURATION_SHEETS = (PROVENANCE, SOURCE_EXTRAS)
# For legacy trials whose plot data is lost: the treatment means of the trial's own analysis (DI1).
TRIAL_MEANS = Sheet(
    "Trial means",
    description="One row per treatment × measure: the mean over its plots, from the trial's own analysis.",
    required=False,
    columns=(
        Column("trt", "Trt", "integer", True, min=1, max=999),
        Column("measure", "Measure", "list", True, list="trial_mean_measure"),
        Column("n", "Plots", "integer", min=1, max=20, description="plots (reps) behind the mean"),
        Column("mean", "Mean", "number", True),
        Column("mse", "MSE", "number", min=0, description="the trial's ANOVA error mean square"),
        Column("p_value", "P-value", "number", min=0, max=1, description="the trial's ANOVA F-test"),
        Column("notes", "Notes"),
    ),
)

TREATMENTS = Sheet(
    "Treatments",
    description=(
        "One row per treatment × application × product. Products applied together (tank mix, adjuvant) "
        "are separate rows with the same application number. The non-treated check is one row, product "
        "'Nontreated', with no application number."
    ),
    columns=(
        Column(
            "trt", "Trt", "integer", True, min=1, max=999, description="Treatment number as in the protocol"
        ),
        Column("trt_label", "Treatment name", description="The protocol's name for the treatment"),
        Column("application", "Application", "integer", min=1, max=10, description="1, 2, 3 … in order"),
        Column("product", "Product", "list", True, list="product", strict=False),
        Column("rate", "Rate", "number", min=0, max=10_000),
        Column("rate_unit", "Rate unit", "list", list="rate_unit"),
        Column("growth_stage", "Growth stage", "list", list="growth_stage"),
        Column("application_date", "Application date", "date"),
        Column("method", "Method", "list", list="method"),
        Column("notes", "Notes"),
    ),
)

PLOTS = Sheet(
    "Plots",
    description="One row per plot.",
    columns=(
        Column("plot", "Plot", required=True),
        Column("rep", "Rep", "integer", True, min=1, max=20),
        Column("trt", "Trt", "integer", True, min=1, max=999),
        Column(
            "experiment",
            "Experiment",
            description="Only where the trial is several experiments side by side, each with its own "
            "non-treated check and randomization (e.g. one per timing)",
        ),
        Column("hybrid_variety", "Hybrid or variety", description="Only if it varies by plot"),
        Column(
            "excluded", "Excluded", "list", list="yes_no", description="Yes for plots you consider invalid"
        ),
        Column("exclusion_reason", "Reason excluded"),
        Column("notes", "Notes"),
    ),
)

# Plot columns some systems add after 'Hybrid or variety': design factors other than the treatments.
PLOT_FACTORS = {
    "alfalfa-foliar": (
        Column(
            "cutting_interval_days",
            "Cutting interval (days)",
            "integer",
            min=20,
            max=60,
            description="The plot's harvest schedule, where it is a factor of the design",
        ),
        Column("alfalfa_class", "Alfalfa class", "list", list="alfalfa_class"),
    ),
}


def _plots(system: str) -> Sheet:
    cols = list(PLOTS.columns)
    at = next(i for i, c in enumerate(cols) if c.id == "hybrid_variety") + 1
    return Sheet(PLOTS.name, (*cols[:at], *PLOT_FACTORS.get(system, ()), *cols[at:]), PLOTS.description)


def _harvests(system: str) -> Sheet:
    measures = tuple(
        Column(
            r["id"],
            r["label"],
            r["type"],
            min=_num(r["min"]),
            max=_num(r["max"]),
            description=r["description"],
        )
        for r in _read("harvest-measures.csv")
        if r["system"] == system
    )
    return Sheet(
        "Harvests",
        description="One row per plot × harvest (harvest 1 for grain; the cut number for alfalfa).",
        columns=(
            Column("plot", "Plot", required=True),
            Column("harvest", "Harvest", "integer", True, min=1, max=10),
            Column("harvest_date", "Harvest date", "date"),
            *measures,
            Column("notes", "Notes"),
        ),
    )


def _protocols(system: str, crop: str) -> list[Sheet]:
    cols = _read("protocol-columns.csv")
    sheets = []
    for p in (r for r in _read("protocols.csv") if r["system"] == system):
        values = tuple(
            Column(
                c["id"],
                c["label"],
                c["type"],
                c["required"] == "yes",
                list=c["list"] or None,
                min=_num(c["min"]),
                max=_num(c["max"]),
                description=c["description"],
            )
            for c in cols
            if c["system"] == system and c["sheet"] == p["sheet"]
        )
        ids = (
            Column("plot", "Plot", required=True),
            Column("date", "Rating date", "date", True),
            Column("growth_stage", "Growth stage", "list", list="growth_stage"),
            *((Column("harvest", "Cut", "integer", True, min=1, max=10),) if crop == "alfalfa" else ()),
            Column(
                "subsample",
                f"{p['subsample'].capitalize()}",
                "integer",
                min=1,
                max=1000,
                description=f"{p['subsample']} number, when subsamples are rated; blank for a plot-level value",
            ),
        )
        sheets.append(
            Sheet(p["sheet"], (*ids, *values, Column("notes", "Notes")), p["description"], required=False)
        )
    return sheets


@cache
def system_spec(system: str) -> SystemSpec:
    row = next((r for r in _read("systems.csv") if r["system"] == system), None)
    if row is None:
        raise ValueError(f"unknown system {system!r}; known: {', '.join(systems())}")
    crop = row["crop"]
    sheets = (TRIAL, TREATMENTS, _plots(system), _harvests(system), *_protocols(system, crop))
    spec = SystemSpec(system, crop, row["title"], row["yield_basis"], sheets, _vocabularies(crop))
    for s in sheets:
        for c in s.columns:
            assert c.list is None or c.list in spec.lists, f"{s.name}.{c.id}: no list {c.list!r}"
    return spec


def split_treatment(treatment: str) -> list[str]:
    """'Xyway LFR fb Topguard EQ + Induce' → product names."""
    return [p for p in SEPARATORS.split(treatment) if p]
