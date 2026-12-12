"""Corn 2019–2022 trials known only from their ANOVA means → data template (Trial means sheet).

    uv run python -m curation.adapters.corn_trial_means [--force]

Source: data/corn-foliar/raw/coordinator/2019-2022_trial-means_anovas.xlsx, sheet 'Compiled': the trial
coordinator's per-year ANOVA sheets (and the Xyway sheet) stacked, one row per treatment with its mean
yield and disease severity beside the check's, the trial's error mean square and F-test p-value, and
trial facts (county, reps, hybrid, planting date, inoculated, irrigated). Run it after the plot-level
adapters: only trials without plot data are converted (DI1); for the others the plots are the source,
and checks/corn_trial_means_parity.py compares the two.

What the conversion does, recorded in each file's Provenance sheet:
- one trial per legacy ID (three ID slips fixed, DI23); trial IDs <year>_<state>_<county>, numbered on
  from the clean trials already there;
- treatments: the untreated check as trt 1, then one per row in order; product names through
  schema/aliases.csv, rates in fl oz/A, timings as recorded; the coordinator's ANOVA code in the notes;
- Trial means: yield (bu/A) and foliar disease severity (%, all diseases) per treatment and for the
  check, with the plots behind each (the trial's reps), MSE and p-value;
- not kept, as derived by the analyses: metric yield (yield × 62.77), effect sizes, variances, weights,
  disease and yield categories, the planting-time category, the FRAC class.
"""

from __future__ import annotations

import sys
from collections import Counter
from typing import Any

from openpyxl import load_workbook

from curation.adapters.common import DATA, CleanTrial, Row, as_date, clean_value, collected, slug, write
from curation.adapters.corn_upload import ANOVA_IDS, num, treatment_rows
from curation.validate import validate

TOOL = "adapters/corn_trial_means.py"
SYSTEM = "corn-foliar"
SOURCE = DATA / "corn-foliar/raw/coordinator/2019-2022_trial-means_anovas.xlsx"
OUT = DATA / "corn-foliar/clean"
METRIC = 62.77  # kg/ha per bu/A of corn (56 lb/bu)

# Trials the workbook gives no county: (county, nearest town) as the legacy fit input has them.
PLACE_FROM_FIT = {"20_TN_1": ("Gibson", None), "20_OH_1": (None, "Columbus")}

DERIVED = (
    "yield effect size",
    "yield variance (univariate)",
    "yield variance (network)",
    "myield effect size",
    "myield variance (univariate)",
    "myield variance (network)",
    "R",
    "L",
    "1/Yt2",
    "1/Yc2",
    "s2+t2",
    "VL",
    "disease wt",
    "disease diff (%)",
    "disease variance (univariate)",
    "disease variance (network)",
    "base disease category",
    "base yield category",
    "planting date.1",
    "class",
    "trial no.",
    "Unnamed: 1",
)


def legacy_id(r: Row) -> tuple[str, str | None]:
    """The row's trial, with the workbook's two ID slips fixed (DI23), and a note when fixed."""
    tid = str(r["Trial"]).strip()
    if tid == "20_MO_2":
        return (
            "20_MO_1",
            "one row (Veltyma) labelled 20_MO_2; the rest of the trial, its check and MSE are 20_MO_1",
        )
    if tid == "22_IA_1" and str(r.get("hybrid")).strip() == "NK1082-5222A":
        return (
            "22_IA_0",
            "the Boone-1 trial (hybrid NK1082-5222A, 22_IA_0 in the legacy fit) labelled 22_IA_1",
        )
    if tid == "21_MO_1" and str(r["county"]).strip() == "Boone":
        return "21_MO_2", "labelled 21_MO_1 like the Knox trial; Boone County is 21_MO_2 in the legacy fit"
    return tid, None


def read() -> list[Row]:
    wb = load_workbook(SOURCE, data_only=True, read_only=True)
    rows = list(wb["Compiled"].iter_rows(values_only=True))
    header, seen = [], Counter()
    for h in rows[0]:  # make headers unique like pandas does ('planting date', 'planting date.1')
        h = str(h).strip() if h is not None else f"Unnamed: {len(header)}"
        header.append(h if not seen[h] else f"{h}.{seen[h]}")
        seen[h] += 1
    out = []
    for i, values in enumerate(rows[1:], start=2):
        r = {h: clean_value(v) for h, v in zip(header, values, strict=False)}
        if r.get("Trial") is None:
            continue
        r["_row"] = i
        out.append(r)
    wb.close()
    return out


def yes_no(v: Any) -> str | None:
    return {"yes": "Yes", "no": "No"}.get(str(v).strip().lower()) if v is not None else None


def single(rows: list[Row], key: str) -> tuple[Any, bool]:
    values = {r.get(key) for r in rows} - {None}
    return (next(iter(values)) if len(values) == 1 else None), len(values) > 1


def convert(lid: str, rows: list[Row], fixes: list[str]) -> CleanTrial:
    first = rows[0]
    trial: Row = {
        "year": int(first["year"]),
        "state": str(first["state"]).strip(),
        "county": str(first["county"]).strip() if first.get("county") is not None else None,
        "legacy_id": lid,
        "trial_type": "coordinated" if lid.endswith("-Xy") else "uniform",
    }
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, SOURCE, TOOL)
    if lid in PLACE_FROM_FIT and trial["county"] is None:
        trial["county"], trial["location"] = PLACE_FROM_FIT[lid]
        place = f"county {trial['county']}" if trial["county"] else f"town {trial['location']}"
        ct.note(f"no county in the workbook: {place} from the legacy fit input", "corrected")
    ct.note(
        f"sheet 'Compiled', rows {rows[0]['_row']}–{rows[-1]['_row']}: the trial's ANOVA means, no plot data (DI1)"
    )
    for f in sorted(set(fixes)):
        ct.note(f"trial ID: {f}", "corrected")
    for key, field in (("hybrid", "hybrid_variety"), ("planting date", "planting_date")):
        value, varies = single(rows, key)
        if varies:
            values = sorted({str(r[key]) for r in rows if r.get(key) is not None})
            ct.note(f"{key} differs between rows (each row's in Source extras): {values}")
            ct.extras.extend(
                {"source_row": r["_row"], "column": key, "value": str(r[key])}
                for r in rows
                if r.get(key) is not None
            )
        trial[field] = (
            int(value)
            if key == "rep" and value is not None
            else as_date(value)
            if key == "planting date"
            else value
        )
    for key, field in (("inoculated (yes/no)", "inoculated"), ("irrigated (yes/no)", "irrigated")):
        value, varies = single(rows, key)
        trial[field] = yes_no(value) if not varies else None
    row_reps = [int(num(r["rep"])) for r in rows if num(r.get("rep")) is not None]
    trial["reps"] = max(row_reps, default=None)
    reps = Counter(row_reps).most_common(1)[0][0] if row_reps else None  # the check's plots
    if len(set(row_reps)) > 1:
        ct.note(
            f"reps differ between treatments: each mean has its own; the check's taken as {reps}, the most common"
        )

    # The check: its means are repeated on every row.
    for key in (
        "check yield",
        "yield mse",
        "p-value  yield",
        "check disease",
        "disease mse",
        "p-value  disease",
    ):
        value, varies = single(rows, key)
        if varies:
            ct.note(
                f"'{key}' differs between rows: {sorted({r[key] for r in rows if r.get(key) is not None})}; the first row's is used"
            )
    ct.treatments.append({"trt": 1, "trt_label": "Nontreated", "product": "Nontreated"})
    means = [mean_row(1, "yield_bu_a", reps, first, "check yield", "yield mse", "p-value  yield")]
    if num(first.get("check disease")) is not None:
        means.append(
            mean_row(
                1, "foliar_severity_pct", reps, first, "check disease", "disease mse", "p-value  disease"
            )
        )

    renamed: set[str] = set()
    metric_off = 0
    for k, r in enumerate(rows, start=2):
        name = str(r["fungicide"]).strip()
        rate = r.get("rate (floz/a)")
        timing = str(r["timing"]).strip() if r.get("timing") is not None else None
        apps = treatment_rows(ct, k, name, rate, timing, renamed)
        code = num(r.get("Code used for first ANOVAS*"))
        if code is not None:
            apps[0]["notes"] = "; ".join(
                x for x in (apps[0].get("notes"), f"coordinator's ANOVA code {int(code)}") if x
            )
        ct.treatments.extend(apps)
        n = int(num(r["rep"])) if num(r.get("rep")) is not None else reps
        means.append(mean_row(k, "yield_bu_a", n, r, "yield", "yield mse", "p-value  yield"))
        if num(r.get("disease severity (all)")) is not None:
            means.append(
                mean_row(
                    k,
                    "foliar_severity_pct",
                    n,
                    r,
                    "disease severity (all)",
                    "disease mse",
                    "p-value  disease",
                )
            )
        y, m = num(r.get("yield")), num(r.get("metric yield"))
        if y is not None and m is not None and abs(y * METRIC - m) > max(2.0, 0.002 * m):
            metric_off += 1
            ct.extras.append(
                {"source_row": r["_row"], "column": "metric yield", "value": str(r["metric yield"])}
            )
        for key, v in r.items():
            if v is not None and not key.startswith("_") and key not in USED and key not in DERIVED:
                ct.extras.append({"source_row": r["_row"], "column": key, "value": str(v)})
    for n in sorted(renamed):
        ct.note(f"product name {n} (schema/aliases.csv)")
    ct.note(
        "treatments numbered by the adapter: the check 1, then the rows in order (the coordinator's codes in the notes)"
    )
    ct.means = [m for m in means if m["mean"] is not None]
    empty = sorted({m["trt"] for m in means} - {m["trt"] for m in ct.means})
    if empty:
        ct.note(f"no means recorded for trt {', '.join(map(str, empty))} (blank in the workbook)")
    ct.note(
        "not kept, derived by the analyses: metric yield (yield × 62.77"
        + (f"; {metric_off} rows that differ are in Source extras" if metric_off else "")
        + "), effect sizes, variances, weights, disease and yield categories, planting-time category, FRAC class"
    )
    return ct


USED = {
    "Trial",
    "year",
    "state",
    "county",
    "rep",
    "hybrid",
    "fungicide",
    "rate (floz/a)",
    "timing",
    "Code used for first ANOVAS*",
    "yield",
    "check yield",
    "yield mse",
    "p-value  yield",
    "metric yield",
    "check metric yield",
    "metric yield mse",
    "p-value  myield",
    "disease severity (all)",
    "check disease",
    "disease mse",
    "p-value  disease",
    "inoculated (yes/no)",
    "irrigated (yes/no)",
    "planting date",
}


def mean_row(trt: int, measure: str, n: int | None, r: Row, mean: str, mse: str, p: str) -> Row:
    return {
        "trt": trt,
        "measure": measure,
        "n": n,
        "mean": num(r.get(mean)),
        "mse": num(r.get(mse)),
        "p_value": num(r.get(p)),
    }


def plot_level() -> dict[str, str]:
    """Legacy ID → trial ID of the clean trials with plot data, and trial ID → legacy ID of all."""
    out = {}
    for path in sorted(OUT.glob("*.xlsx")):
        wb = load_workbook(path, read_only=True)
        legacy = next(
            (r[1] for r in wb["Trial"].iter_rows(values_only=True) if r[0] == "Legacy trial ID"), None
        )
        out[path.stem] = (legacy, "Trial means" in wb.sheetnames)
        wb.close()
    return out


def main(argv: list[str]) -> int:
    force = "--force" in argv
    groups: dict[str, list[Row]] = {}
    fixes: dict[str, list[str]] = {}
    for r in read():
        lid, fix = legacy_id(r)
        groups.setdefault(lid, []).append(r)
        if fix:
            fixes.setdefault(lid, []).append(fix)
    existing = plot_level()
    with_plots = {legacy for legacy, means in existing.values() if not means}
    with_plots |= {ANOVA_IDS[legacy] for legacy in with_plots if legacy in ANOVA_IDS}  # DI35
    mine = {legacy: tid for tid, (legacy, means) in existing.items() if means}
    taken = set(existing)
    totals: Counter[str] = Counter()
    for lid in sorted(groups):
        if lid in with_plots:
            totals["has plot data"] += 1
            continue
        ct = convert(lid, groups[lid], fixes.get(lid, []))
        if lid in mine:
            tid = mine[lid]
        else:
            base = (
                f"{ct.trial['year']}_{ct.trial['state']}_{slug(ct.trial['county'] or ct.trial['location'])}"
            )
            tid = next(t for t in (base, *(f"{base}_{k}" for k in range(2, 20))) if t not in taken)
            taken.add(tid)
        ct.trial["trial_id"] = tid
        out = OUT / f"{tid}.xlsx"
        if out.exists() and not force:
            totals["exists"] += 1
            continue
        write(ct, out)
        errors = [i for i in validate(out) if i.level == "error"]
        totals["written"] += 1
        totals["with errors"] += bool(errors)
        if errors:
            print(f"{out.name} ({lid}): {len(errors)} errors")
            for i in errors[:5]:
                print(f"  {i}")
    print(f"corn_trial_means: {dict(totals)}")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
