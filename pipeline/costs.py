"""Cost-survey ingest: a fungicide cost summary (xlsx) → per-product U.S. medians, $/acre and $ per unit.

    uv run python -m pipeline.costs             # print the survey's columns

**The survey.** The 2024–25 U.S. fungicide cost summary (`SURVEY`, created 2025-04-01): one column per
product, headed with the product and the rate it was priced at ('Adastrio 8 fl oz', 'Lucento, 5 fl oz',
'Endura 8 oz/A'; 'Delaro' gives no rate); one row per location, $/acre at that rate; summary rows below.
The value used is the "U.S.Median" row (the workbook's own `MEDIAN` over the location rows). The quotes are
the filled cells of the 22 location rows (MW1–12, NE, S1–9); the reader recomputes their median and stops if
it disagrees with the workbook's, so a misread row or column can't pass. `$ per unit` is the median over the
heading's rate. A heading's unit is read as written, except where `UNIT_READ` corrects it ('Trivapro 13.7 oz'
is a liquid, fl oz). A cell is read otherwise only where `QUOTE_FIX` says so, checked against the value as
written: MW10's Endura, $4.48, is a price per oz, read as $35.84/acre at 8 oz; the column's median is then
recomputed ($35.72, the workbook's $33.425).

**Where it is read from.** `cpn-trial-data/data/costs/raw/` (gitignored, backed up outside git, as the trial
data), verified against the SHA-256 in `cpn-trial-data/data/manifest.csv` (committed). Cost surveys are not part
of the trial-data export contract, so `bin/import-trial-data` doesn't copy them; the fits read
`cpn-trial-data/data/<system>/reference/` the same way for their parity checks. The workbook's checksum goes in
`Survey.provenance()`.

**The retailer quotes** (`RETAILER`, `read_retailer`): the soybean program cost workbook (white mold's legacy
source, L8; created 2025-04-25), its "Product Price Points" sheet: one row per product with the rate it was
priced at ('Applied Rate', in fl oz or oz) and up to three retailers' prices as quoted ('243.75 per gal',
'6.23 per oz', '2400 per 200 oz'; '.' for none). Each quote is read as $ per the row's unit (`PER`: a gallon
is 128 fl oz), and checked against the workbook's own per-acre median ('Median', to the cent).

**What uses it.** The product catalog (`pipeline/products.py`, D41): each product's default price per unit is
its column's U.S. median ÷ the column's rate, by the rules there (one column per product; the units must
agree). Until D41 this module held soybean foliar's per-program cost rules (D39 (6)); they became the
catalog's per-product rules, with the same matches and the same nulls.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import re
import statistics
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from pipeline.trial_data import TRIAL_DATA

DATA = TRIAL_DATA / "data"
MANIFEST = DATA / "manifest.csv"
SURVEY = DATA / "costs/raw/2024-25_fungicide-costs_US_all.xlsx"
SURVEY_TITLE = "2024–25 U.S. fungicide cost summary"
RETAILER = DATA / "costs/raw/soybean-program-costs.xlsx"
RETAILER_TITLE = "soybean program cost workbook"
RETAILER_SHEET = "Product Price Points"

MEDIAN_ROW = "U.S.Median"
LOCATION = re.compile(r"^(MW\d+|NE|S\d+)$")
LOCATIONS = 22  # MW1–12, NE, S1–9
HEADING = re.compile(
    r"^(?P<product>.+?)[,\s]+(?P<rate>\d+(?:\.\d+)?)\s*(?P<unit>fl oz|oz|pt|qt|gal|lb)(?:/A)?\s*$",
    re.IGNORECASE,
)

# A heading's unit read otherwise, where the heading is wrong (a liquid written in oz)
UNIT_READ = {"Trivapro 13.7 oz": "fl oz"}


@dataclass(frozen=True)
class QuoteFix:
    """One survey cell read otherwise: the value as written (checked, so a new workbook can't inherit the fix
    silently), the value used, and why."""

    written: float
    used: float
    why: str


# (column heading, location) → the fix. The workbook's own median is checked against the cells as written;
# the column's median is then recomputed with the fix (the maintainer, 2026-12-20).
QUOTE_FIX = {
    ("Endura 8 oz/A", "MW10"): QuoteFix(
        4.48,
        4.48 * 8,
        "a price per oz, not per acre at 8 oz: $0.56/oz against the other quotes' $3.91–$6.12/oz, and MW10's "
        "other cells are per-acre prices; read as $4.48/oz × 8 oz = $35.84/acre",
    ),
}


class CostError(ValueError):
    """A survey that doesn't read as expected."""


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
    fixes: tuple[str, ...] = ()  # the cells read otherwise (`QUOTE_FIX`), in words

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
    """The checksum `cpn-trial-data/data/manifest.csv` records for a file under `cpn-trial-data/data/` (None: not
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


def read_survey(
    path: Path = SURVEY, title: str = SURVEY_TITLE, fixes: Mapping[tuple[str, str], QuoteFix] | None = None
) -> Survey:
    """Read a cost summary workbook's first sheet (see the module docstring). Verified against the
    manifest's checksum when the file is listed there."""
    import openpyxl

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"{path}: the cost survey is not here (cpn-trial-data/data/ is gitignored and backed up outside git: "
            "restore it and check it against cpn-trial-data/data/manifest.csv)"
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

    # QUOTE_FIX belongs to the survey it was written for; another workbook (a test's) gets none
    if fixes is None:
        fixes = QUOTE_FIX if path.resolve() == SURVEY.resolve() else {}
    columns: dict[str, Column] = {}
    applied: set[tuple[str, str]] = set()
    for j in range(1, len(header)):
        heading = header[j]
        if heading is None or not str(heading).strip():
            continue
        heading = str(heading).strip()
        quotes: list[float] = []
        at: dict[str, int] = {}  # location → its quote's index
        for i in locations:
            v = rows[i][j] if j < len(rows[i]) else None
            if v is None or (isinstance(v, str) and not v.strip()):
                continue
            x = _number(v)
            if x is None:
                raise CostError(f"{path.name}: {heading!r}, {labels[i]}: {v!r} is not a price")
            at[labels[i]] = len(quotes)
            quotes.append(x)
        median = _number(med_row[j] if j < len(med_row) else None)
        if quotes and (median is None or abs(median - statistics.median(quotes)) > 1e-6):
            raise CostError(
                f"{path.name}: {heading!r}: {MEDIAN_ROW} {median!r} is not the median of its "
                f"{len(quotes)} quotes ({statistics.median(quotes)})"
            )
        if not quotes:
            median = None
        # the workbook's median checked on the cells as written; then the fixes, and the median recomputed
        fixed = []
        for (h, loc), fix in fixes.items():
            if h != heading or loc not in at:
                continue
            k = at[loc]
            if abs(quotes[k] - fix.written) > 1e-9:
                raise CostError(
                    f"{path.name}: {heading!r}, {loc}: {quotes[k]!r}, not the {fix.written!r} the fix "
                    "corrects (a new workbook? check QUOTE_FIX)"
                )
            quotes[k] = fix.used
            fixed.append(f"{loc}'s ${fix.written:.2f} read as ${fix.used:.2f}: {fix.why}")
            applied.add((h, loc))
        if fixed:
            median = statistics.median(quotes)
        product, rate, unit = parse_heading(heading)
        if heading in columns:
            raise CostError(f"{path.name}: two columns headed {heading!r}")
        columns[heading] = Column(
            heading, get_column_letter(j + 1), product, rate, unit, median, tuple(quotes), tuple(fixed)
        )
    if stale := sorted(set(fixes) - applied):
        raise CostError(f"{path.name}: fixes for cells not in the survey: {stale}")
    return Survey(path, digest, created.date() if created else None, title, columns)


# ---- the retailer quotes -----------------------------------------------------------------------------------

RETAILER_UNITS = {"floz": "fl oz", "oz": "oz"}  # the 'Applied Rate' unit as written → the catalog's
# A quote's unit as written → (the row unit it needs, how many of that unit it is for)
PER = {
    "per gal": ("fl oz", 128.0),
    "per floz": ("fl oz", 1.0),
    "per oz": ("oz", 1.0),
    "per 200 oz": ("oz", 200.0),
}
QUOTE_COLUMNS = ((3, 4), (8, 9), (13, 14))  # (price, its unit) per retailer, 0-based: D/E, I/J, N/O
MEDIAN_COLUMN = 21  # V, the workbook's median $/acre at the applied rate, rounded to the cent


@dataclass(frozen=True)
class RetailerRow:
    """One product of the retailer workbook: its name as written, the rate it was priced at and its unit, the
    quotes in $ per that unit, and the workbook's median $/acre (None where it gives none)."""

    product: str
    rate: float
    unit: str
    quotes: tuple[float, ...]
    median_acre: float | None

    @property
    def per_unit(self) -> float | None:
        return statistics.median(self.quotes) if self.quotes else None


@dataclass(frozen=True)
class Retailer:
    path: Path
    sha256: str
    created: dt.date | None
    title: str
    rows: dict[str, RetailerRow] = field(repr=False)

    def row(self, product: str) -> RetailerRow:
        if product not in self.rows:
            raise CostError(f"{self.path.name}: no product {product!r}")
        r = self.rows[product]
        if not r.quotes:
            raise CostError(f"{self.path.name}: {product!r} has no quotes")
        if (
            r.median_acre is None
            or round(statistics.median(q * r.rate for q in r.quotes), 2) != r.median_acre
        ):
            raise CostError(
                f"{self.path.name}: {product!r}: the quotes' median at {r.rate:g} {r.unit} is not the "
                f"workbook's {r.median_acre!r}"
            )
        return r

    def provenance(self) -> dict:
        return {
            "title": self.title,
            "file": self.path.name,
            "sha256": self.sha256,
            "created": self.created.isoformat() if self.created else None,
        }


def read_retailer(path: Path = RETAILER, title: str = RETAILER_TITLE) -> Retailer:
    """Read the retailer workbook's price points (see the module docstring), verified against the manifest's
    checksum when the file is listed there. A row whose quote units it doesn't know is an error."""
    import openpyxl

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"{path}: the retailer workbook is not here (cpn-trial-data/data/ is gitignored and backed up outside "
            "git: restore it and check it against cpn-trial-data/data/manifest.csv)"
        )
    digest = sha256(path)
    want = manifest_sha256(path)
    if want is not None and want != digest:
        raise CostError(f"{path.name}: SHA-256 {digest} is not the manifest's {want}")
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        created = wb.properties.created
        rows = list(wb[RETAILER_SHEET].iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows or rows[0][0] != "Product" or rows[0][1] != "Applied Rate":
        raise CostError(f"{path.name}: {RETAILER_SHEET!r} should start with 'Product', 'Applied Rate'")
    out: dict[str, RetailerRow] = {}
    for r in rows[1:]:
        name = str(r[0]).strip() if r and r[0] is not None else ""
        rate = _number(r[1]) if len(r) > 1 else None
        unit = RETAILER_UNITS.get(str(r[2]).strip()) if len(r) > 2 else None
        if not name or rate is None or unit is None or name in out:
            continue  # no rate (Puroxi), or a second row of a name (Procidic at 3 and 6 fl oz): not read
        quotes = []
        for j, k in QUOTE_COLUMNS:
            v, per = (r[j], r[k]) if k < len(r) else (None, None)
            x = _number(v)
            if x is None:
                continue
            if str(per).strip() not in PER:
                raise CostError(f"{path.name}: {name!r}: a quote {v!r} {per!r} in an unknown unit")
            need, n = PER[str(per).strip()]
            if need != unit:
                raise CostError(f"{path.name}: {name!r}: a quote {per!r}, the rate in {unit}")
            quotes.append(x / n)
        median = _number(r[MEDIAN_COLUMN]) if len(r) > MEDIAN_COLUMN else None
        out[name] = RetailerRow(name, rate, unit, tuple(quotes), median)
    return Retailer(path, digest, created.date() if created else None, title, out)


def main(argv: list[str]) -> None:
    survey = read_survey(Path(argv[0])) if argv else read_survey()
    print(f"{survey.title} ({survey.path.name}, created {survey.created}, sha256 {survey.sha256[:12]})")
    for c in survey.columns.values():
        rate = f"{c.rate:g} {UNIT_READ.get(c.heading, c.unit)}" if c.rate else "no rate"
        med = f"{c.median:.3f}" if c.median is not None else "-"
        print(f"  {c.letter:>2} {c.heading:<32} {rate:<12} median {med:>7}  quotes {c.n_quotes:>2}")


if __name__ == "__main__":
    main(sys.argv[1:])
