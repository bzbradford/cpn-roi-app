"""Cost-survey ingest: a fungicide cost summary (xlsx) → per-product U.S. medians → programs' default costs.

    uv run python -m pipeline.costs [crop]      # print the survey's columns, or a crop's default costs

**The survey.** The 2024–25 U.S. fungicide cost summary (`SURVEY`, created 2025-04-01): one column per
product, headed with the product and the rate it was priced at ('Adastrio 8 fl oz', 'Lucento, 5 fl oz',
'Endura 8 oz/A'; 'Delaro' gives no rate); one row per location, $/acre at that rate; summary rows below.
The value used is the "U.S.Median" row (the workbook's own `MEDIAN` over the location rows). The quotes are
the filled cells of the 22 location rows (MW1–12, NE, S1–9); the reader recomputes their median and stops if
it disagrees with the workbook's, so a misread row or column can't pass. `$ per unit` is the median over the
heading's rate.

**Where it is read from.** `trial-data/data/costs/raw/` (gitignored, backed up outside git, as the trial
data), verified against the SHA-256 in `trial-data/data/manifest.csv` (committed). Cost surveys are not part
of the trial-data export contract, so `bin/import-trial-data` doesn't copy them; the fits read
`trial-data/data/<system>/reference/` the same way for their parity checks. The workbook's checksum goes in
`Survey.provenance()`.

**Default costs (`program_costs`).** Per crop, every published program has a rule (`RULES`): `Priced`, one
product in one survey column, or `NoDefault`, with the reason (missing is null, never 0: the user gives the
cost). A program's cost is the product's cost per application, rounded to the cent (L18), times its
applications. The match is either the same product at the same rate (the column's median) or the same
product, or a generic of the same active ingredients, at another rate: the median scaled per unit of product
(the survey's $ per unit × the trials' rate). Units must agree; `UNIT_READ` reads a heading's unit where the
heading is wrong ('Trivapro 13.7 oz' is a liquid, fl oz). Every published program must have a rule and every
rule a published program (`CostError` otherwise), so a new program can't publish without a decision on its
cost.

**Soybean foliar (D39, item 6; interim until the maintainer's price request is answered).** The survey's
U.S. medians at the trials' rates; Affiance scaled 15 → 14 fl oz, the generic azoxystrobin + propiconazole
10.5 → 12 fl oz; times the applications (R3 fb R5: two). Null for Viatude, Badge SC (not in the survey, no
price on file), the chlorothalonil 720 + Folicur + Topsin 4.5 FL mix (no chlorothalonil price), Topsin 4.5 FL
(its column is 'Topsin M 20 fl oz', 3 quotes from $1.94 to $19.90) and OxiDate 2.0 (rate per 100 gal of spray,
no per-acre rate). No averages of other products: the single sprays' prices straddle the breakeven product
cost, so a stand-in would decide the answer (D39). Program names match case-insensitively.

The interface for `pipeline/publish.py`: `program_costs(crop, programs)` → `{name: ProgramCost}`, whose
fields are publish's `Cost` (default, basis "survey" or None, source, rate, applications, notes).
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import re
import statistics
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "trial-data/data"
MANIFEST = DATA / "manifest.csv"
SURVEY = DATA / "costs/raw/2024-25_fungicide-costs_US_all.xlsx"
SURVEY_TITLE = "2024–25 U.S. fungicide cost summary"

MEDIAN_ROW = "U.S.Median"
LOCATION = re.compile(r"^(MW\d+|NE|S\d+)$")
LOCATIONS = 22  # MW1–12, NE, S1–9
HEADING = re.compile(
    r"^(?P<product>.+?)[,\s]+(?P<rate>\d+(?:\.\d+)?)\s*(?P<unit>fl oz|oz|pt|qt|gal|lb)(?:/A)?\s*$",
    re.IGNORECASE,
)

# A heading's unit read otherwise, where the heading is wrong (a liquid written in oz)
UNIT_READ = {"Trivapro 13.7 oz": "fl oz"}


class CostError(ValueError):
    """A survey that doesn't read as expected, or a program without a cost rule."""


# ---- the survey -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Column:
    """One product column of the survey: its heading as written, the product, rate and unit parsed from it
    (None where the heading gives no rate), the U.S. median $/acre at that rate, $ per unit, the quotes."""

    heading: str
    letter: str
    product: str
    rate: float | None
    unit: str | None
    median: float | None
    quotes: tuple[float, ...]

    @property
    def per_unit(self) -> float | None:
        if self.median is None or not self.rate:
            return None
        return self.median / self.rate

    @property
    def n_quotes(self) -> int:
        return len(self.quotes)

    @property
    def min(self) -> float | None:
        return min(self.quotes) if self.quotes else None

    @property
    def max(self) -> float | None:
        return max(self.quotes) if self.quotes else None


@dataclass(frozen=True)
class Survey:
    path: Path
    sha256: str
    created: dt.date | None
    title: str
    columns: dict[str, Column] = field(repr=False)

    def column(self, heading: str) -> Column:
        if heading not in self.columns:
            raise CostError(f"{self.path.name}: no column {heading!r}")
        return self.columns[heading]

    def provenance(self) -> dict:
        return {
            "title": self.title,
            "file": self.path.name,
            "sha256": self.sha256,
            "created": self.created.isoformat() if self.created else None,
            "value": f"the {MEDIAN_ROW!r} row ($/acre at the rate in each column heading)",
        }


def parse_heading(heading: str) -> tuple[str, float | None, str | None]:
    """'Lucento, 5 fl oz' → ('Lucento', 5.0, 'fl oz'); 'Endura 8 oz/A' → ('Endura', 8.0, 'oz');
    'Delaro' → ('Delaro', None, None). The unit as written (lower case), before `UNIT_READ`."""
    h = " ".join(str(heading).split())
    m = HEADING.match(h)
    if not m:
        return h.rstrip(", "), None, None
    return m["product"].rstrip(", "), float(m["rate"]), m["unit"].lower()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest_sha256(path: Path, manifest: Path = MANIFEST) -> str | None:
    """The checksum `trial-data/data/manifest.csv` records for a file under `trial-data/data/` (None: not
    there, or not listed)."""
    try:
        rel = path.resolve().relative_to(DATA.resolve()).as_posix()
    except ValueError:
        return None
    if not manifest.exists():
        return None
    with manifest.open(newline="") as f:
        return next((r["sha256"] for r in csv.DictReader(f) if r["path"] == rel), None)


def _number(v) -> float | None:
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else None


def read_survey(path: Path = SURVEY, title: str = SURVEY_TITLE) -> Survey:
    """Read a cost summary workbook's first sheet (see the module docstring). Verified against the
    manifest's checksum when the file is listed there."""
    import openpyxl

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"{path}: the cost survey is not here (trial-data/data/ is gitignored and backed up outside git: "
            "restore it and check it against trial-data/data/manifest.csv)"
        )
    digest = sha256(path)
    want = manifest_sha256(path)
    if want is not None and want != digest:
        raise CostError(f"{path.name}: SHA-256 {digest} is not the manifest's {want}")

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        created = wb.properties.created
        rows = list(wb.worksheets[0].iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows or str(rows[0][0]).strip() != "Location":
        raise CostError(f"{path.name}: the first row should start with 'Location'")
    header = rows[0]
    labels = {i: str(r[0]).strip() for i, r in enumerate(rows) if r and r[0] is not None}
    locations = [i for i, s in labels.items() if LOCATION.match(s)]
    if len(locations) != LOCATIONS:
        raise CostError(f"{path.name}: {len(locations)} location rows, expected {LOCATIONS}")
    medians = [i for i, s in labels.items() if s == MEDIAN_ROW]
    if len(medians) != 1:
        raise CostError(f"{path.name}: expected one {MEDIAN_ROW!r} row, found {len(medians)}")
    med_row = rows[medians[0]]

    from openpyxl.utils import get_column_letter

    columns: dict[str, Column] = {}
    for j in range(1, len(header)):
        heading = header[j]
        if heading is None or not str(heading).strip():
            continue
        heading = str(heading).strip()
        quotes = []
        for i in locations:
            v = rows[i][j] if j < len(rows[i]) else None
            if v is None or (isinstance(v, str) and not v.strip()):
                continue
            x = _number(v)
            if x is None:
                raise CostError(f"{path.name}: {heading!r}, {labels[i]}: {v!r} is not a price")
            quotes.append(x)
        median = _number(med_row[j] if j < len(med_row) else None)
        if quotes and (median is None or abs(median - statistics.median(quotes)) > 1e-6):
            raise CostError(
                f"{path.name}: {heading!r}: {MEDIAN_ROW} {median!r} is not the median of its "
                f"{len(quotes)} quotes ({statistics.median(quotes)})"
            )
        if not quotes:
            median = None
        product, rate, unit = parse_heading(heading)
        if heading in columns:
            raise CostError(f"{path.name}: two columns headed {heading!r}")
        columns[heading] = Column(
            heading, get_column_letter(j + 1), product, rate, unit, median, tuple(quotes)
        )
    return Survey(path, digest, created.date() if created else None, title, columns)


# ---- default costs ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Priced:
    """One product per application, priced from one survey column at the trials' rate."""

    product: str  # as the published program names it
    column: str  # the survey column's heading, as written
    rate: float  # per application, in the trials
    unit: str
    applications: int = 1
    note: str | None = None  # how the match was made, where it isn't the same product (a generic)


@dataclass(frozen=True)
class NoDefault:
    rate: str
    reason: str
    applications: int = 1


Rule = Priced | NoDefault


@dataclass(frozen=True)
class ProgramCost:
    """A program's default cost: the fields of `pipeline.publish.Cost`."""

    default: float | None
    basis: str | None  # "survey" or None (no default)
    source: str | None
    rate: str
    applications: int
    notes: list[str]


def _p(product: str, column: str, rate: float, unit: str = "fl oz", **kw) -> Priced:
    return Priced(product, column, rate, unit, **kw)


GENERIC_NOTE = "a generic of the same active ingredients"
SOYBEAN_FOLIAR: dict[str, Rule] = {
    "Adastrio @ R3": _p("Adastrio", "Adastrio 8 fl oz", 8),
    "Affiance @ R3": _p("Affiance", "Affiance 15 fl oz", 14),
    "Aproach Prima @ R3": _p("Aproach Prima", "Aproach Prima 6.8 fl oz", 6.8),
    "Delaro Complete @ R3": _p("Delaro Complete", "Delaro Complete 8 fl oz", 8),
    "Delaro Complete @ R5": _p("Delaro Complete", "Delaro Complete 8 fl oz", 8),
    "Delaro Complete @ R3 fb R5": _p("Delaro Complete", "Delaro Complete 8 fl oz", 8, applications=2),
    "Generic (azoxystrobin + propiconazole) @ R3": _p(
        "Generic (azoxystrobin + propiconazole)", "Generic azox+propi 10.5 fl oz", 12, note=GENERIC_NOTE
    ),
    "Generic (azoxystrobin + propiconazole) @ R5": _p(
        "Generic (azoxystrobin + propiconazole)", "Generic azox+propi 10.5 fl oz", 12, note=GENERIC_NOTE
    ),
    "Lucento @ R3": _p("Lucento", "Lucento, 5 fl oz", 5),
    "Miravis Neo @ R3": _p("Miravis Neo", "Miravis Neo 13.7 fl oz", 13.7),
    "Miravis Top @ R3": _p("Miravis Top", "Miravis Top 13.7 fl oz", 13.7),
    "Miravis Top @ R5": _p("Miravis Top", "Miravis Top 13.7 fl oz", 13.7),
    "Miravis Top @ R3 fb R5": _p("Miravis Top", "Miravis Top 13.7 fl oz", 13.7, applications=2),
    "Quadris @ R3": _p("Quadris", "Quadris 6 fl oz", 6),
    "Revytek @ R3": _p("Revytek", "Revytek 8 fl oz", 8),
    "Topguard EQ @ R3": _p("Topguard EQ", "Topguard EQ 5 fl oz", 5),
    "Trivapro @ R3": _p("Trivapro", "Trivapro 13.7 oz", 13.7),
    "Veltyma @ R3": _p("Veltyma", "Velytma, 7 fl oz", 7),
    "Viatude @ R3": NoDefault(
        "16 fl oz", f"No default cost: Viatude is not in the {SURVEY_TITLE} and no other price is on file."
    ),
    "Badge SC @ R3": NoDefault(
        "1.5 pt (24 fl oz)",
        f"No default cost: Badge SC is not in the {SURVEY_TITLE} and no other price is on file.",
    ),
    "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3": NoDefault(
        "36 + 4 + 20 fl oz",
        f"No default cost: the {SURVEY_TITLE} has no chlorothalonil price, and its Topsin price is "
        "unreliable (see Topsin 4.5 FL).",
    ),
    "Topsin 4.5 FL @ R3": NoDefault(
        "20 fl oz",
        f"No default cost: the {SURVEY_TITLE}'s only thiophanate-methyl column is headed 'Topsin M 20 fl oz' "
        "(Topsin M is a wettable powder), with 3 quotes from $1.94 to $19.90 per acre: too few and too "
        "spread to use.",
    ),
    "OxiDate 2.0 @ R3": NoDefault(
        "128 fl oz/100 gal of spray",
        "No default cost: its rate is per 100 gal of spray, not per acre, so a price gives no cost per acre "
        f"without the spray volume; it is not in the {SURVEY_TITLE}.",
    ),
}

RULES: dict[str, dict[str, Rule]] = {"soybean-foliar": SOYBEAN_FOLIAR}


def _money(x: float) -> str:
    return f"${x:.2f}" if abs(round(x, 2) - x) < 1e-9 else f"${x:.3f}"


def _rate(x: float, unit: str) -> str:
    return f"{x:g} {unit}"


def priced(rule: Priced, survey: Survey) -> ProgramCost:
    """The cost of a `Priced` rule from the survey, with its source."""
    col = survey.column(rule.column)
    unit = UNIT_READ.get(col.heading, col.unit)
    if col.median is None or col.rate is None or unit is None:
        raise CostError(f"{rule.product}: column {col.heading!r} has no median or no rate")
    if unit != rule.unit:
        raise CostError(
            f"{rule.product}: column {col.heading!r} is in {unit}, the trials' rate in {rule.unit}"
        )
    same_rate = abs(col.rate - rule.rate) < 1e-9
    per_app = round(col.median if same_rate else col.median / col.rate * rule.rate, 2)
    total = round(per_app * rule.applications, 2)
    quotes = f"{col.n_quotes} quote{'' if col.n_quotes == 1 else 's'}, {_money(col.min)}–{_money(col.max)}"
    created = f", {survey.created:%Y-%m-%d}" if survey.created else ""
    src = (
        f"{survey.title}{created}, column '{col.heading}': U.S. median {_money(col.median)}/acre at "
        f"{_rate(col.rate, unit)} ({quotes})"
    )
    if not same_rate:
        src += f", scaled to {_rate(rule.rate, rule.unit)} (${col.median / col.rate:.4f}/{rule.unit})"
    if rule.note:
        src += f"; {rule.note}"
    if rule.applications > 1:
        src = f"{rule.applications} × {_money(per_app)}: " + src
    rate = _rate(rule.rate, rule.unit) + (" ea." if rule.applications > 1 else "")
    return ProgramCost(total, "survey", src, rate, rule.applications, [])


def _name(p: str | Mapping) -> str:
    return p if isinstance(p, str) else str(p["name"])


def program_costs(
    crop: str, programs: Iterable[str | Mapping], survey: Survey | None = None
) -> dict[str, ProgramCost]:
    """Each published program's default cost, keyed by the program's name as given. `programs`: names, or
    fit.json's program records (`name`, and `applications`, checked against the rule's). Raises `CostError`
    if a program has no rule or a rule no program."""
    if crop not in RULES:
        raise CostError(f"{crop}: no cost rules (its default costs come from elsewhere)")
    rules = {k.casefold(): v for k, v in RULES[crop].items()}
    programs = list(programs)
    names = [_name(p) for p in programs]
    missing = [n for n in names if n.casefold() not in rules]
    stale = sorted(set(rules) - {n.casefold() for n in names})
    if missing or stale:
        raise CostError(
            f"{crop}: programs without a cost rule: {missing or 'none'}; rules without a published program: "
            f"{stale or 'none'} (pipeline/costs.py, RULES)"
        )
    if survey is None and any(isinstance(r, Priced) for r in rules.values()):
        survey = read_survey()
    out: dict[str, ProgramCost] = {}
    for p in programs:
        name = _name(p)
        rule = rules[name.casefold()]
        if isinstance(rule, NoDefault):
            c = ProgramCost(None, None, None, rule.rate, rule.applications, [rule.reason])
        else:
            assert survey is not None
            c = priced(rule, survey)
        fitted = None if isinstance(p, str) else p.get("applications")
        if fitted is not None and int(fitted) != c.applications:
            raise CostError(
                f"{crop}: {name}: {p['applications']} applications in the fit, {c.applications} in its "
                "cost rule"
            )
        out[name] = c
    return out


def main(argv: list[str]) -> None:
    survey = read_survey()
    if not argv:
        print(f"{survey.title} ({survey.path.name}, created {survey.created}, sha256 {survey.sha256[:12]})")
        for c in survey.columns.values():
            rate = f"{c.rate:g} {UNIT_READ.get(c.heading, c.unit)}" if c.rate else "no rate"
            med = f"{c.median:.3f}" if c.median is not None else "-"
            print(f"  {c.letter:>2} {c.heading:<32} {rate:<12} median {med:>7}  quotes {c.n_quotes:>2}")
        return
    for crop in argv:
        for name, c in program_costs(crop, list(RULES[crop]), survey).items():
            cost = f"${c.default:.2f}" if c.default is not None else "null"
            print(f"{name:<66} {cost:>8}  {c.source or c.notes[0]}")


if __name__ == "__main__":
    main(sys.argv[1:])
