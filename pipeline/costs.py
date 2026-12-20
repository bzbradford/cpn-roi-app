"""Cost-survey ingest: a fungicide cost summary (xlsx) → per-product U.S. medians, $/acre and $ per unit.

    uv run python -m pipeline.costs             # print the survey's columns

**The survey.** The 2024–25 U.S. fungicide cost summary (`SURVEY`, created 2025-04-01): one column per
product, headed with the product and the rate it was priced at ('Adastrio 8 fl oz', 'Lucento, 5 fl oz',
'Endura 8 oz/A'; 'Delaro' gives no rate); one row per location, $/acre at that rate; summary rows below.
The value used is the "U.S.Median" row (the workbook's own `MEDIAN` over the location rows). The quotes are
the filled cells of the 22 location rows (MW1–12, NE, S1–9); the reader recomputes their median and stops if
it disagrees with the workbook's, so a misread row or column can't pass. `$ per unit` is the median over the
heading's rate. A heading's unit is read as written, except where `UNIT_READ` corrects it ('Trivapro 13.7 oz'
is a liquid, fl oz).

**Where it is read from.** `trial-data/data/costs/raw/` (gitignored, backed up outside git, as the trial
data), verified against the SHA-256 in `trial-data/data/manifest.csv` (committed). Cost surveys are not part
of the trial-data export contract, so `bin/import-trial-data` doesn't copy them; the fits read
`trial-data/data/<system>/reference/` the same way for their parity checks. The workbook's checksum goes in
`Survey.provenance()`.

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


def main(argv: list[str]) -> None:
    survey = read_survey(Path(argv[0])) if argv else read_survey()
    print(f"{survey.title} ({survey.path.name}, created {survey.created}, sha256 {survey.sha256[:12]})")
    for c in survey.columns.values():
        rate = f"{c.rate:g} {UNIT_READ.get(c.heading, c.unit)}" if c.rate else "no rate"
        med = f"{c.median:.3f}" if c.median is not None else "-"
        print(f"  {c.letter:>2} {c.heading:<32} {rate:<12} median {med:>7}  quotes {c.n_quotes:>2}")


if __name__ == "__main__":
    main(sys.argv[1:])
