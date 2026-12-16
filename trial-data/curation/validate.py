"""Check a trial workbook against the data template.

    uv run python -m curation.validate path/to/trial.xlsx [...]

Errors make a workbook unusable as clean data; warnings are things to look at (a product not yet in
the product list, a value outside the usual range for its column). Every check comes from
`schema.system_spec`, the same definition the template is generated from.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from curation import places
from curation.schema import (
    CURATION_SHEETS,
    TRIAL_MEANS,
    Column,
    Sheet,
    SystemSpec,
    aliases,
    products,
    system_spec,
    systems,
)

MISSING_TOKENS = {"na", "n/a", ".", "-", "--", "nan", "null", "none", "missing"}
TRIAL_ID = re.compile(r"^(\d{4})_([A-Z]{2})_[A-Za-z0-9-]+(_\d+)?$")


@dataclass(frozen=True)
class Issue:
    level: str  # "error" or "warning"
    sheet: str
    row: int | None  # spreadsheet row number
    column: str | None  # column label
    message: str

    def __str__(self) -> str:
        where = (
            self.sheet
            + (f" row {self.row}" if self.row else "")
            + (f", {self.column}" if self.column else "")
        )
        return f"{self.level}: {where}: {self.message}"


Record = dict[str, Any]  # column id → parsed value; "_row" → spreadsheet row


# In curated files (those with a Provenance sheet), a required value the legacy source never recorded
# is a warning, except for the values that identify records.
KEYS = {
    "template_version",
    "system",
    "trial_id",
    "year",
    "state",
    "plot",
    "rep",
    "trt",
    "product",
    "harvest",
    "disease",
}


class Checker:
    def __init__(self, spec: SystemSpec, curated: bool = False) -> None:
        self.spec = spec
        self.curated = curated
        self.issues: list[Issue] = []

    def missing(self, sheet: str, row: int | None, c: Column) -> None:
        if self.curated and c.id not in KEYS:
            self.warn(sheet, row, c.label, "required, but not in the source")
        else:
            self.err(sheet, row, c.label, "required")

    def err(self, sheet: str, row: int | None, col: str | None, msg: str) -> None:
        self.issues.append(Issue("error", sheet, row, col, msg))

    def warn(self, sheet: str, row: int | None, col: str | None, msg: str) -> None:
        self.issues.append(Issue("warning", sheet, row, col, msg))

    # ── cells ──
    def parse(self, sheet: str, row: int, c: Column, v: Any) -> Any:
        """The cell's value as its column's type, or None (blank or invalid; invalid is reported)."""
        if isinstance(v, str):
            v = v.strip()
            if v == "":
                return None
            if v.lower() in MISSING_TOKENS:
                self.err(sheet, row, c.label, f"'{v}' for missing: leave the cell blank")
                return None
        if v is None:
            return None
        if c.type == "text":
            return str(v).removesuffix(".0") if isinstance(v, float) and v.is_integer() else str(v)
        if c.type == "date":
            if isinstance(v, datetime):
                return v.date()
            if isinstance(v, date):
                return v
            try:
                return date.fromisoformat(str(v))
            except ValueError:
                self.err(sheet, row, c.label, f"'{v}' is not a date (yyyy-mm-dd)")
                return None
        if c.type == "list":
            assert c.list is not None
            value = str(v)
            if c.list == "product":
                return self.product(sheet, row, c, value)
            if value not in self.spec.lists[c.list]:
                self.err(sheet, row, c.label, f"'{value}' is not one of the choices for {c.label}")
                return None
            return value
        try:  # integer, number
            x = float(v)
        except (TypeError, ValueError):
            self.err(sheet, row, c.label, f"'{v}' is not a number")
            return None
        if c.type == "integer" and not x.is_integer():
            self.err(sheet, row, c.label, f"{x:g} is not a whole number")
            return None
        if (c.min is not None and x < c.min) or (c.max is not None and x > c.max):
            self.warn(sheet, row, c.label, f"{x:g} is outside the expected range {c.min:g}–{c.max:g}")
        return int(x) if c.type == "integer" else x

    def product(self, sheet: str, row: int, c: Column, value: str) -> str:
        if value in products():
            if value not in self.spec.lists["product"]:
                self.warn(
                    sheet, row, c.label, f"'{value}' is not listed for {self.spec.crop}: check the product"
                )
            return value
        if value in aliases():
            self.err(sheet, row, c.label, f"'{value}' is a legacy spelling: use '{aliases()[value]}'")
        else:
            self.warn(sheet, row, c.label, f"'{value}' is not in the product list (schema/products.csv)")
        return value

    # ── sheets ──
    def read_table(self, ws: Any, sheet: Sheet) -> list[Record]:
        header = [
            str(h).strip().removesuffix("*").strip() if h is not None else ""
            for h in next(ws.iter_rows(max_row=1, values_only=True), ())
        ]
        index = {}
        for c in sheet.columns:
            if c.label in header:
                index[c.id] = header.index(c.label)
            elif c.required:
                self.err(sheet.name, 1, c.label, "column is missing")
            elif not self.curated:  # a curated file may predate an optional column: nothing to fix there
                self.warn(sheet.name, 1, c.label, "column is missing")
        known = {c.label for c in sheet.columns}
        for h in header:
            if h and h not in known:
                self.warn(sheet.name, 1, h, "column is not in the template (put extra information in Notes)")
        records = []
        for r, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if all(v is None or (isinstance(v, str) and not v.strip()) for v in values):
                continue
            rec: Record = {"_row": r}
            for c in sheet.columns:
                if c.id in index:
                    rec[c.id] = self.parse(
                        sheet.name, r, c, values[index[c.id]] if index[c.id] < len(values) else None
                    )
                    if c.required and rec[c.id] is None:
                        self.missing(sheet.name, r, c)
            records.append(rec)
        return records

    def read_trial(self, ws: Any, sheet: Sheet) -> Record:
        by_label = {}
        for r, values in enumerate(ws.iter_rows(min_row=2, max_col=2, values_only=True), start=2):
            if values[0] is not None:
                by_label[str(values[0]).strip().removesuffix("*").strip()] = (r, values[1])
        rec: Record = {}
        for c in sheet.columns:
            if c.label not in by_label:
                (self.err if c.required else self.warn)(sheet.name, None, c.label, "field is missing")
                continue
            r, v = by_label[c.label]
            rec[c.id] = self.parse(sheet.name, r, c, v)
            if c.required and rec[c.id] is None:
                self.missing(sheet.name, r, c)
        return rec

    # ── cross-sheet checks ──
    def check_trial(self, t: Record, path: Path) -> None:
        if t.get("system") not in (None, self.spec.system):
            self.err("Trial", None, "Trial system", f"'{t['system']}' does not match {self.spec.system}")
        tid = t.get("trial_id")
        if tid:
            m = TRIAL_ID.match(tid)
            if not m:
                self.err("Trial", None, "Trial ID", f"'{tid}' is not <year>_<state>_<site>[_<n>]")
            else:
                if t.get("year") and int(m[1]) != t["year"]:
                    self.err("Trial", None, "Trial ID", f"year {m[1]} in the ID, {t['year']} in Year")
                if t.get("state") and m[2] != t["state"]:
                    self.err("Trial", None, "Trial ID", f"state {m[2]} in the ID, {t['state']} in State")
            if path.stem != tid:
                self.warn("Trial", None, "Trial ID", f"file name '{path.stem}' differs from the trial ID")
        for column, message in places.check(t.get("state"), t.get("county"), t.get("location")):
            self.warn("Trial", None, column, message)
        if t.get("planting_date") and t.get("year") and t["planting_date"].year != t["year"]:
            self.warn("Trial", None, "Planting date", f"{t['planting_date']} is not in {t['year']}")

    def check_treatments(self, rows: list[Record]) -> set[int]:
        by_trt: dict[int, list[Record]] = {}
        for r in rows:
            if r.get("trt") is not None:
                by_trt.setdefault(r["trt"], []).append(r)
        for trt, rs in by_trt.items():
            checks = [r for r in rs if r.get("product") == "Nontreated"]
            if checks and len(rs) > 1:
                self.err(
                    "Treatments",
                    checks[0]["_row"],
                    "Product",
                    f"trt {trt} is the untreated check but has other rows",
                )
            for r in rs:
                if r.get("product") in (None, "Nontreated"):
                    continue
                if r.get("application") is None:
                    self.err(
                        "Treatments", r["_row"], "Application", "applied products need an application number"
                    )
                if r.get("rate") is not None and r.get("rate_unit") is None:
                    if self.curated:
                        self.warn(
                            "Treatments",
                            r["_row"],
                            "Rate unit",
                            "a rate without its unit (not in the source)",
                        )
                    else:
                        self.err("Treatments", r["_row"], "Rate unit", "a rate needs its unit")
            apps = sorted({r["application"] for r in rs if r.get("application") is not None})
            if apps and apps != list(range(1, len(apps) + 1)):
                self.warn(
                    "Treatments",
                    rs[0]["_row"],
                    "Application",
                    f"trt {trt}: applications {apps} skip a number",
                )
            labels = {r.get("trt_label") for r in rs} - {None}
            if len(labels) > 1:
                self.warn(
                    "Treatments",
                    rs[0]["_row"],
                    "Treatment name",
                    f"trt {trt} has several names: {sorted(labels)}",
                )
        if by_trt and not any(r.get("product") == "Nontreated" for r in rows):
            self.warn("Treatments", None, "Product", "no untreated check (product 'Nontreated')")
        return set(by_trt)

    def check_plots(self, rows: list[Record], trts: set[int], reps: int | None) -> set[str]:
        counts = Counter(r.get("plot") for r in rows if r.get("plot"))
        for p, n in counts.items():
            if n > 1:
                self.err("Plots", None, "Plot", f"plot {p} appears {n} times")
        for r in rows:
            if r.get("trt") is not None and r["trt"] not in trts:
                self.err("Plots", r["_row"], "Trt", f"trt {r['trt']} is not on the Treatments sheet")
            if reps and r.get("rep") is not None and r["rep"] > reps:
                self.err("Plots", r["_row"], "Rep", f"rep {r['rep']} but the trial has {reps} replications")
        cells = Counter((r.get("trt"), r.get("rep")) for r in rows)
        for (trt, rep), n in cells.items():
            if n > 1 and trt is not None:
                self.warn("Plots", None, "Trt", f"trt {trt} appears {n} times in rep {rep}")
        return set(counts)

    def check_measured(self, sheet: Sheet, rows: list[Record], plots: set[str]) -> None:
        # Growth stage too: undated ratings at R5, R6 and R6.5 are three ratings (the export keys them the same way).
        keys = [
            c.id
            for c in sheet.columns
            if c.id in ("plot", "date", "growth_stage", "harvest", "subsample", "disease")
        ]
        seen: dict[tuple[Any, ...], int] = {}
        for r in rows:
            if r.get("plot") and r["plot"] not in plots:
                self.err(sheet.name, r["_row"], "Plot", f"plot {r['plot']} is not on the Plots sheet")
            key = tuple(r.get(k) for k in keys)
            if key in seen:
                self.err(sheet.name, r["_row"], None, f"same {', '.join(keys)} as row {seen[key]}")
            seen.setdefault(key, r["_row"])
        if sheet.name == "White mold":
            self.check_white_mold(rows)

    def check_white_mold(self, rows: list[Record]) -> None:
        classes = ("class_0", "class_1", "class_2", "class_3")
        summaries = ("incidence_pct", "severity_0_3", "index_0_100")
        for r in rows:
            counts = [r.get(c) for c in classes]
            if any(x is not None for x in counts):
                if any(x is None for x in counts):
                    self.err("White mold", r["_row"], None, "fill all four class counts, or none")
                elif r.get("plants_rated") is not None and sum(counts) != r["plants_rated"]:
                    self.err(
                        "White mold",
                        r["_row"],
                        "Plants rated",
                        f"class counts sum to {sum(counts)}, not {r['plants_rated']}",
                    )
                if any(r.get(s) is not None for s in summaries):
                    self.warn(
                        "White mold",
                        r["_row"],
                        None,
                        "both counts and summaries: summaries are derived from the counts",
                    )


def system_of(wb: Any) -> str | None:
    if "Trial" not in wb.sheetnames:
        return None
    for label, value in wb["Trial"].iter_rows(min_row=2, max_col=2, values_only=True):
        if label and str(label).strip().removesuffix("*").strip() == "Trial system":
            return str(value).strip() if value else None
    return None


def validate(path: Path, system: str | None = None) -> list[Issue]:
    return load(path, system)[0]


def load(path: Path, system: str | None = None) -> tuple[list[Issue], Record, dict[str, list[Record]]]:
    """Read and check a trial workbook: its issues, the Trial fields, and each table's rows, typed
    (column id → value; '_row' is the sheet row), the curation sheets' included. The export reads
    workbooks through this."""
    wb = load_workbook(path, data_only=True, read_only=True)
    system = system or system_of(wb)
    if system not in systems():
        issue = Issue("error", "Trial", None, "Trial system", f"unknown or missing trial system {system!r}")
        return [issue], {}, {}
    spec = system_spec(system)
    curated = "Provenance" in wb.sheetnames
    ck = Checker(spec, curated)
    data: dict[str, list[Record]] = {}
    trial: Record = {}
    for sheet in spec.sheets:
        if sheet.name not in wb.sheetnames:
            if sheet.required:
                ck.err(sheet.name, None, None, "sheet is missing")
            elif not curated:  # likewise an optional sheet (a rating protocol it did not rate)
                ck.warn(sheet.name, None, None, "sheet is missing")
            continue
        if sheet.vertical:
            trial = ck.read_trial(wb[sheet.name], sheet)
        else:
            data[sheet.name] = ck.read_table(wb[sheet.name], sheet)
    allowed = (
        {s.name for s in spec.sheets}
        | {s.name for s in (*CURATION_SHEETS, TRIAL_MEANS)}
        | {"Readme", "Lists"}
    )
    for sheet in CURATION_SHEETS:
        if sheet.name in wb.sheetnames:
            data[sheet.name] = ck.read_table(wb[sheet.name], sheet)
    if TRIAL_MEANS.name in wb.sheetnames:
        data[TRIAL_MEANS.name] = ck.read_table(wb[TRIAL_MEANS.name], TRIAL_MEANS)
    for name in wb.sheetnames:
        if name not in allowed:
            ck.warn(name, None, None, "sheet is not in the template")
    ck.check_trial(trial, path)
    trts = ck.check_treatments(data.get("Treatments", []))
    plots = ck.check_plots(data.get("Plots", []), trts, trial.get("reps"))
    for sheet in spec.sheets:
        if not sheet.vertical and sheet.name not in ("Treatments", "Plots"):
            ck.check_measured(sheet, data.get(sheet.name, []), plots)
    means = data.get(TRIAL_MEANS.name, [])
    seen_means: dict[tuple[Any, Any], int] = {}
    for r in means:
        if r.get("trt") is not None and r["trt"] not in trts:
            ck.err(TRIAL_MEANS.name, r["_row"], "Trt", f"trt {r['trt']} is not on the Treatments sheet")
        key = (r.get("trt"), r.get("measure"))
        if key in seen_means:
            ck.err(TRIAL_MEANS.name, r["_row"], None, f"same trt and measure as row {seen_means[key]}")
        seen_means.setdefault(key, r["_row"])
    if means and data.get("Plots"):
        ck.warn(
            TRIAL_MEANS.name,
            None,
            None,
            "trial means and plots: the means should be for trials without plots",
        )
    if (
        not means
        and not data.get("Harvests")
        and not any(data.get(s.name) for s in spec.sheets if not s.required)
    ):
        ck.warn("Harvests", None, None, "no harvests or ratings: is the workbook filled in?")
    wb.close()
    return ck.issues, trial, data


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    failed = 0
    for arg in argv:
        issues = validate(Path(arg))
        errors = sum(i.level == "error" for i in issues)
        failed += errors > 0
        print(f"{arg}: {errors} errors, {len(issues) - errors} warnings")
        for i in issues:
            print(f"  {i}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
