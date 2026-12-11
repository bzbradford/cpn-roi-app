"""Alfalfa trials from the legacy upload tool → data template.

    uv run python -m curation.adapters.alfalfa_upload [--force]

Sources: data/alfalfa-foliar/raw/upload-tool/*.xlsx, one workbook per trial × cut (× cutting interval ×
variety), sheet `user_input`, one row per plot, no plot numbers. Files are grouped into site-year trials
by the name before `_cut` (e.g. `15218_Arl`).

What the conversion does, recorded in each file's Provenance sheet:
- a plot is rep × treatment × cutting interval × variety, the same plot in every cut (question A1;
  the maintainer judged this sound, 2026-12-11); plot IDs are built from those (`R1-T3-D30-V2`);
- treatments: one per distinct fungicide, rate, insecticide and rate; where one rep has two rows with
  the same products and rates (3 trials), they are kept as separate treatments in order of appearance
  (question A5);
- each cut's spraying is an application of the treatment, dated from the source; the legacy
  'Application Timing' (Early / Mid / Late: the cut's place in the season) goes to its notes;
- rates have no units in the source (question A2): the unit is taken from the product's label rates when
  the value lies in the label's range, otherwise left blank;
- the cutting interval ('Duration', 30 or 40 days) and the alfalfa class go on the plot; regrowth days
  at harvest ('Duration Since Last Harvest') on the harvest;
- disease severities and defoliation go to Foliar disease per cut; defoliation, not tied to a disease,
  on a 'total foliar' row; rating dates are not in the source.
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from curation.adapters.common import (
    DATA,
    CleanTrial,
    Row,
    as_date,
    clean_value,
    collected,
    slug,
    treatment,
    write,
)
from curation.schema import SCHEMA_DIR, system_spec
from curation.validate import validate

TOOL = "adapters/alfalfa_upload.py"
SYSTEM = "alfalfa-foliar"
SOURCES = sorted((DATA / "alfalfa-foliar/raw/upload-tool").glob("*.xlsx"))
OUT = DATA / "alfalfa-foliar/clean"

COLUMNS = {
    "Year": "year",
    "State": "state",
    "Location": "location",
    "Inseason Crop": "cut",
    "Duration": "interval",
    "Application Timing": "season",
    "Duration Since Last Harvest (Days)": "regrowth_days",
    "Rep": "rep",
    "Alfalfa Class (Conventional or Low Lignin)": "class",
    "Fungicide": "fungicide",
    "Fungicide Rate (per acre)": "f_rate",
    "Insecticide": "insecticide",
    "Insecticide Rate (per acre)": "i_rate",
    "Primary Disease": "disease1",
    "Primary Disease Severity (%)": "severity1",
    "Secondary Disease": "disease2",
    "Secondary Disease Severity (%)": "severity2",
    "Tertiary Disease": "disease3",
    "Tertiary Disease Severity (%)": "severity3",
    "Quaternary Disease": "disease4",
    "Quaternary Disease Severity (%)": "severity4",
    "Defoliation (%)": "defoliation",
    "DMYield (T/A)": "yield",
    "RFQ": "rfq",
    "Alfalfa Variety": "variety",
    "Fungicide/Insecticide Application Date": "app_date",
    "Harvest Date": "harvest_date",
}
DISEASES = {
    "spring black stem and leaf spot": "spring black stem",
    "common leaf spot": "common leaf spot",
    "leptosphaerulina leaf spot": "Lepto leaf spot",
    "foliar disease severity": "total foliar",
    "downy mildew": "downy mildew",
    "stem rot": "stem rot",
}
NO_PRODUCT = {"none", "nontreated", "untreated", "control"}


def num(v: Any) -> float | None:
    v = clean_value(v)
    if v is None:
        return None
    m = re.match(r"^\s*(\d+(?:\.\d+)?)", str(v))  # '30 days' → 30
    return float(m[1]) if m else None


def label_ranges() -> dict[str, list[tuple[float, float, str]]]:
    out: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    with (SCHEMA_DIR / "label-rates.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                lo, hi = float(r["rate_min"]), float(r["rate_max"])
            except ValueError:
                continue
            # alfalfa rows first: they decide when a product has several
            out[r["product"]].insert(
                0 if r["crop"] == "alfalfa" else len(out[r["product"]]), (lo, hi, r["rate_unit"])
            )
    return out


LABELS = label_ranges()


def unit_from_label(product: str, rate: float) -> str | None:
    for lo, hi, unit in LABELS.get(product, []):
        if lo <= rate <= hi:
            return unit
    return None


def read_rows(path: Path) -> tuple[list[Row], list[tuple[int, str, Any]]]:
    wb = load_workbook(path, data_only=True, read_only=True)
    it = wb["user_input"].iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(it)]
    rows, extras = [], []
    for i, values in enumerate(it, start=2):
        if all(clean_value(v) is None for v in values):
            continue
        row: Row = {"_row": i, "_file": path}
        for h, v in zip(header, values, strict=False):
            if h in COLUMNS:
                row[COLUMNS[h]] = clean_value(v)
            elif clean_value(v) is not None:
                extras.append((i, h or "(no header)", v))
        if row.get("year") is None and row.get("rep") is None:
            extras.extend(
                (i, h or "(no header)", v)
                for h, v in zip(header, values, strict=False)
                if clean_value(v) is not None
            )
            continue
        rows.append(row)
    wb.close()
    return rows, extras


def product_of(name: Any) -> str | None:
    name = clean_value(name)
    return None if name is None or str(name).lower() in NO_PRODUCT else str(name)


def convert(legacy_id: str, paths: list[Path]) -> CleanTrial:
    rows, extras = [], []
    for path in paths:
        r, e = read_rows(path)
        rows += r
        extras += [(path, *x) for x in e]
    years = {int(r["year"]) for r in rows if r.get("year") is not None}
    locations = {r["location"] for r in rows if r.get("location")}
    trial: Row = {
        "year": years.pop() if len(years) == 1 else None,
        "state": next(iter({r["state"] for r in rows if r.get("state")}), None),
        "location": locations.pop() if len(locations) == 1 else None,
        "legacy_id": legacy_id,
        "reps": max(int(r["rep"]) for r in rows),
    }
    ct = CleanTrial(SYSTEM, trial)
    for path in paths:
        collected(ct, path, TOOL)

    # Treatments: fungicide, rate, insecticide, rate; a repeat within one rep and cut is a further treatment.
    seen: Counter[tuple[Any, ...]] = Counter()
    for r in rows:
        f, i = product_of(r.get("fungicide")), product_of(r.get("insecticide"))
        fr = num(r.get("f_rate")) if f else None
        ir = num(r.get("i_rate")) if i else None
        base = (f, r.get("f_rate") if f else None, i, r.get("i_rate") if i else None)
        place = (path_cut(r), r.get("rep"), r.get("interval"), r.get("variety"), base)
        seen[place] += 1
        check = f is None and i is None
        r["_key"] = (*base, 1 if check else seen[place])  # repeated checks: one treatment, several plots
        r["_dup"] = seen[place] if check else 1
        r["_products"] = (f, fr, r.get("f_rate"), i, ir, r.get("i_rate"))
    keys = sorted(
        {r["_key"] for r in rows},
        key=lambda k: (k[0] is not None or k[2] is not None, [r["_key"] for r in rows].index(k)),
    )
    trt_of = {k: n for n, k in enumerate(keys, start=1)}
    repeats = sorted({k for k in keys if k[-1] > 1}, key=keys.index)
    if repeats:
        ct.note(
            f"{len(repeats)} treatments repeat the products and rates of another within one rep and cut: kept apart "
            "in order of appearance, as the source distinguishes them by nothing else (question A5)"
        )
    cuts = sorted({path_cut(r) for r in rows})
    renamed: set[str] = set()
    unitless: set[str] = set()
    for k in keys:
        trt = trt_of[k]
        sample = next(r for r in rows if r["_key"] == k)
        f, fr, fr_raw, i, ir, ir_raw = sample["_products"]
        label = " + ".join(f"{p} {raw}" for p, raw in ((f, fr_raw), (i, ir_raw)) if p) or "Nontreated"
        if k[-1] > 1:
            label += f" (repeat {k[-1]})"
        if not f and not i:
            ct.treatments.append({"trt": trt, "trt_label": label, "product": "Nontreated"})
            continue
        applied = sorted({path_cut(r) for r in rows if r["_key"] == k})
        for n, cut in enumerate(applied, start=1):
            at = next(r for r in rows if r["_key"] == k and path_cut(r) == cut)
            for name, rate, raw in ((f, fr, fr_raw), (i, ir, ir_raw)):
                if not name:
                    continue
                apps, change = treatment(name)
                if change:
                    renamed.add(change)
                parts = [p for a in apps for p in a]
                rates = [num(x) for x in str(raw).split("+")] if raw is not None else []
                if len(rates) != len(parts):
                    rates = [rate] + [None] * (len(parts) - 1) if len(parts) == 1 else [None] * len(parts)
                for product, value in zip(parts, rates, strict=True):
                    unit = unit_from_label(product, value) if value is not None else None
                    if value is not None and unit is None:
                        unitless.add(f"{product} {value:g}")
                    ct.treatments.append(
                        {
                            "trt": trt,
                            "trt_label": label,
                            "application": n,
                            "product": product,
                            "rate": value,
                            "rate_unit": unit,
                            "application_date": as_date(at.get("app_date")),
                            "notes": f"before cut {cut}"
                            + (f"; legacy timing: {at['season']}" if at.get("season") else ""),
                        }
                    )
    for c in sorted(renamed):
        ct.note(f"product name {c} (schema/aliases.csv)")
    ct.note(
        f"treatment numbers assigned by the adapter (the source has none); each cut's spraying ({', '.join(map(str, cuts))}) "
        "is an application, dated from the source"
    )
    ct.note(
        "rate units taken from the product's label rates where the value lies in the label's range (the source has none, question A2)"
    )
    if unitless:
        ct.note(f"rates outside every label range, unit left blank: {sorted(unitless)}")

    # Plots: rep × treatment × cutting interval × variety, the same plot in every cut.
    varieties = sorted({r.get("variety") for r in rows if r.get("variety")}, key=str)
    intervals = sorted({int(num(r["interval"])) for r in rows if num(r.get("interval")) is not None})
    one_variety = len(varieties) <= 1
    if one_variety and varieties:
        trial["hybrid_variety"] = varieties[0]
    plots: dict[tuple[Any, ...], str] = {}
    for r in rows:
        interval = num(r.get("interval"))
        pkey = (int(r["rep"]), trt_of[r["_key"]], interval, r.get("variety"), r["_dup"])
        if pkey not in plots:
            pid = f"R{pkey[0]}-T{pkey[1]}" + ("" if pkey[4] == 1 else chr(ord("a") + pkey[4] - 1))
            if len(intervals) > 1:
                pid += f"-D{int(interval)}" if interval is not None else "-D?"
            if not one_variety:
                pid += f"-V{varieties.index(r['variety']) + 1}" if r.get("variety") else "-V?"
            plots[pkey] = pid
            plot: Row = {"plot": pid, "rep": pkey[0], "trt": pkey[1]}
            if not one_variety:
                plot["hybrid_variety"] = r.get("variety")
            if interval is not None:
                plot["cutting_interval_days"] = int(interval)
            if r.get("class") in ("Conventional", "Low Lignin"):
                plot["alfalfa_class"] = r["class"]
            ct.plots.append(plot)
        r["_plot"] = plots[pkey]
    ct.note(
        "plots are rep × treatment"
        + (" × cutting interval" if len(intervals) > 1 else "")
        + (" × variety" if not one_variety else "")
        + ", the same plot in every cut (the source has no plot numbers; question A1)"
    )

    # Harvests and ratings, per cut.
    ratings: list[Row] = []
    unknown_diseases: set[str] = set()
    for r in rows:
        cut = path_cut(r)
        ct.harvests.append(
            {
                "plot": r["_plot"],
                "harvest": cut,
                "harvest_date": as_date(r.get("harvest_date")),
                "dm_yield_t_a": num(r.get("yield")),
                "rfq": num(r.get("rfq")),
                "days_since_last_harvest": int(d) if (d := num(r.get("regrowth_days"))) is not None else None,
            }
        )
        defol = num(r.get("defoliation"))
        total_row = None
        for n in range(1, 5):
            raw, sev = clean_value(r.get(f"disease{n}")), num(r.get(f"severity{n}"))
            if raw is None and sev is None:
                continue
            name = DISEASES.get(str(raw).strip().lower()) if raw else None
            if raw and name is None:
                unknown_diseases.add(str(raw))
                name = str(raw)
            if name is None:
                ct.extras.append(
                    {
                        "source_row": r["_row"],
                        "plot": r["_plot"],
                        "column": f"disease severity {n} (no disease name)",
                        "value": str(sev),
                    }
                )
                continue
            row = {"plot": r["_plot"], "harvest": cut, "disease": name, "severity_pct": sev}
            if name == "total foliar":
                total_row = row
            ratings.append(row)
        if defol is not None:
            if total_row is None:
                ratings.append(
                    {"plot": r["_plot"], "harvest": cut, "disease": "total foliar", "defoliation_pct": defol}
                )
            else:
                total_row["defoliation_pct"] = defol
    if ratings:
        ct.ratings["Foliar disease"] = ratings
        ct.note(
            "severities and defoliation per cut, without rating dates (not in the source); defoliation on the 'total foliar' row"
        )
    if unknown_diseases:
        ct.note(f"disease names not in the list, kept as written: {sorted(unknown_diseases)}")
    for path, i, col, v in extras:
        ct.extras.append({"source_row": i, "column": f"{path.name}: {col}", "value": str(v)})
    return ct


def path_cut(r: Row) -> int:
    """The cut: the 'Inseason Crop' column, or the file name's cutN."""
    if r.get("cut") is not None:
        return int(r["cut"])
    return int(re.search(r"_cut(\d)", r["_file"].name)[1])


def main(argv: list[str]) -> int:
    force = "--force" in argv
    groups: dict[str, list[Path]] = defaultdict(list)
    for path in SOURCES:
        groups[re.match(r"(.+?)_cut", path.stem)[1]].append(path)
    trials = [convert(legacy, paths) for legacy, paths in sorted(groups.items())]
    base = {
        t.trial[
            "legacy_id"
        ]: f"{t.trial['year']}_{t.trial['state']}_{slug(t.trial.get('location') or 'unknown')}"
        for t in trials
    }
    counts = Counter(base.values())
    seen: Counter[str] = Counter()
    for t in trials:
        b = base[t.trial["legacy_id"]]
        seen[b] += 1
        t.trial["trial_id"] = b if counts[b] == 1 or seen[b] == 1 else f"{b}_{seen[b]}"
    totals: Counter[str] = Counter()
    for t in trials:
        out = OUT / f"{t.trial['trial_id']}.xlsx"
        if out.exists() and not force:
            totals["exists"] += 1
            continue
        write(t, out)
        errors = [i for i in validate(out) if i.level == "error"]
        totals["written"] += 1
        totals["with errors"] += bool(errors)
        if errors:
            print(f"{out.name} ({t.trial['legacy_id']}): {len(errors)} errors")
            for i in errors[:6]:
                print(f"  {i}")
    print(f"alfalfa_upload: {dict(totals)} from {len(SOURCES)} files")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    assert system_spec(SYSTEM)
    sys.exit(main(sys.argv[1:]))
