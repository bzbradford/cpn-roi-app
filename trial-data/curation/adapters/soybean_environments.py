"""Soybean white mold trials from the standardised environment files → data template.

    uv run python -m curation.adapters.soybean_environments [--force]

Sources: data/soybean-white-mold/raw/environments/Environment_*.xlsx (31, the original analyst's
standardised plot data, 2017–2024) and Environment_12.csv (2020 MI Entrican, only as csv; its treatments
rebuilt from the 2020 MI yearly workbook and the master file, adapters/soybean_mi_2020.py, DI25). One file is
one environment (trial), one row per plot, up to three applications as product / rate / growth stage /
type columns, white mold incidence, severity and index, sclerotia and yield.

What the conversion does, recorded in each file's Provenance sheet:
- treatments: the trial's own numbers where the file has them (2022 on), else one per distinct set of
  applications, numbered in order of appearance with the untreated check first;
- product names through schema/aliases.csv; a cell naming several products is one application of
  them together; rates in a cell are matched to its products (an adjuvant's % v/v by its unit);
- rate units: the column is 'oz/ac'; a liquid product's ounces are read as fl oz/A, a dry one's as
  oz/A (liquid or dry from the product's label units or formulation); written units are kept;
- growth stages as recorded, with at-planting timings as 'planting'; timings that are not a stage
  (Sporecaster, 'after planting', 'SC or R3', 'V2 + V4') go to the application's notes;
- application type → method (Standard Above → ground, Drop Nozzle, 360 Undercover, seed treatment,
  in-furrow, banded);
- incidence, severity (0–3) and index (0–100) to the White mold sheet as plot summaries (the class
  counts were not kept), without rating dates (not in the source);
- the analyst's program label and ID per plot to Source extras; the files' notes to plot notes.
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from curation.adapters import soybean_mi_2020
from curation.adapters.common import (
    DATA,
    CleanTrial,
    Row,
    as_date,
    clean_value,
    collected,
    is_liquid,
    parse_rates,
    slug,
    treatment,
    write,
)
from curation.schema import products, system_spec
from curation.validate import validate

TOOL = "adapters/soybean_environments.py"
SYSTEM = "soybean-white-mold"
SRC = DATA / "soybean-white-mold/raw/environments"
SOURCES = [
    *sorted(SRC.glob("Environment_*.xlsx"), key=lambda p: int(p.stem.split("_")[1])),
    SRC / "Environment_12.csv",
]
# Environment 12 has no treatment columns: rebuilt from its originals (DI25, adapters/soybean_mi_2020.py).
REBUILT = "Environment_12.csv"
OUT = DATA / "soybean-white-mold/clean"

STAGES = {"planting": "planting", "at plant": "planting", "in-furrow": "planting"}
METHODS = {
    "standard above": "ground",
    "standard abnove": "ground",
    "broadcast": "ground",
    "drop nozzle": "drop nozzle",
    "360 under cover": "360 Undercover",
    "360 undercover": "360 Undercover",
    "seedtrt": "seed treatment",
    "in-furrow": "in-furrow",
    "furrow jet": "in-furrow",
    "banded": "banded",
}
CHECKS = {"non-treated", "nontreated", "untreated", "control"}


def read(path: Path) -> list[Row]:
    if path.suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as f:
            return [
                {k: clean_value(v) for k, v in r.items()} | {"_row": i}
                for i, r in enumerate(csv.DictReader(f), start=2)
            ]
    wb = load_workbook(path, data_only=True, read_only=True)
    it = wb.worksheets[0].iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(it)]
    rows = []
    for i, values in enumerate(it, start=2):
        if any(clean_value(v) is not None for v in values):
            rows.append({h: clean_value(v) for h, v in zip(header, values, strict=False)} | {"_row": i})
    wb.close()
    return rows


def num(v: Any) -> float | None:
    v = clean_value(v)
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def stage_of(raw: Any) -> tuple[str | None, str | None]:
    """(growth stage, note) for a recorded timing."""
    raw = clean_value(raw)
    if raw is None:
        return None, None
    text = str(raw).strip()
    if text.lower() in STAGES:
        return STAGES[text.lower()], None
    if text in system_spec(SYSTEM).lists["growth_stage"]:
        return text, None
    if text.lower() == "sporecaster":
        return None, "timed by Sporecaster (white mold risk advisory)"
    return None, f"timing as written: {text}"


def application_rows(
    ct: CleanTrial,
    trt: int,
    label: str,
    n: int,
    product_cell: Any,
    rate_cell: Any,
    stage_cell: Any,
    type_cell: Any,
    renamed: set[str],
) -> list[Row]:
    apps, change = treatment(str(product_cell))
    if change:
        renamed.add(change)
    names = [p for a in apps for p in a]  # one cell, one application
    stage, stage_note = stage_of(stage_cell)
    type_raw = clean_value(type_cell)
    method = METHODS.get(str(type_raw).strip().lower()) if type_raw else None
    if type_raw and str(type_raw).strip().lower() == "at plant":
        stage = stage or "planting"
    notes = [
        x
        for x in (
            stage_note,
            f"type as written: {type_raw}"
            if type_raw and not method and str(type_raw).lower() != "at plant"
            else None,
        )
        if x
    ]
    rates = parse_rates(rate_cell)
    main = [i for i, p in enumerate(names) if products().get(p, {}).get("type") != "adjuvant"]
    given: dict[int, tuple[float, str | None]] = {}
    if rates and len(rates) > len(names) and all(u == "% v/v" for _, u in rates[len(names) :]):
        extra = rates[len(names) :]
        notes.append("plus an adjuvant not named: " + ", ".join(f"{v:g}% v/v" for v, _ in extra))
        rates = rates[: len(names)]
    if rates is None:
        notes.append(f"rate as written: {rate_cell}")
    elif len(rates) == len(names):
        given = dict(enumerate(rates))
    elif len(rates) == 1 and len(main) == 1:
        given = {main[0]: rates[0]}  # the adjuvant's rate was not recorded
    elif rates:
        notes.append(f"rate as written: {rate_cell}")
        ct.note(f"trt {trt} ({label}): rate '{rate_cell}' does not match {names}: left blank")
    out = []
    for i, product in enumerate(names):
        value, unit = given.get(i, (None, None))
        if value is not None and unit is None:
            liquid = is_liquid(product)
            unit = None if liquid is None else ("fl oz/A" if liquid else "oz/A")
        out.append(
            {
                "trt": trt,
                "trt_label": label,
                "application": n,
                "product": product,
                "rate": value,
                "rate_unit": unit,
                "growth_stage": stage,
                "method": method,
                "notes": "; ".join(notes) if notes and i == 0 else None,
            }
        )
    return out


def apps_of(r: Row) -> tuple[tuple[Any, ...], ...]:
    out = []
    for k in (1, 2, 3):
        cells = tuple(
            r.get(f"Application {k} - {c}") for c in ("Product", "rate (oz/ac)", "growth stage", "type")
        )
        if cells[0] is not None and str(cells[0]).strip().lower() not in CHECKS:
            out.append(cells)
    return tuple(out)


# Towns misspelt in the source (DI47, from the validator's place check); the trial ID follows the town.
TOWNS = {"Stewertville": "Stewartville"}


def convert(path: Path, rows: list[Row] | None = None) -> CleanTrial:
    rows = read(path) if rows is None else rows
    first = rows[0]
    env = int(num(first.get("Environment")) or path.stem.split("_")[1])
    trial_no = first.get("Trial")
    if isinstance(trial_no, float) and trial_no.is_integer():
        trial_no = int(trial_no)  # 17250.0 → 17250
    trial: Row = {
        "year": int(num(first["Year"])),
        "state": first.get("State"),
        "county": first.get("County"),
        "location": first.get("Location"),
        "legacy_id": f"Environment {env}" + (f" (trial {trial_no})" if trial_no else ""),
        "reps": max(int(num(r["Replication"])) for r in rows),
        "trial_type": "uniform" if int(num(first["Year"])) >= 2019 else None,
        "hybrid_variety": first.get("Seed Variety"),
        "planting_date": as_date(first.get("PlantingDate")),
        "row_spacing_in": num(first.get("Row Width (in)")),
        "seeding_rate": num(first.get("SeedingRate (seeds/ac)")),
        "irrigated": first.get("Irrigated") if first.get("Irrigated") in ("Yes", "No") else None,
        "inoculated": first.get("Inoculated") if first.get("Inoculated") in ("Yes", "No") else None,
    }
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, path, TOOL)
    if trial["location"] in TOWNS:
        written, trial["location"] = trial["location"], TOWNS[trial["location"]]
        ct.note(f"Location '{written}' read as {trial['location']} (DI47)", "corrected")
    for key in ("Seed Variety", "PlantingDate", "HarvestDate", "Row Width (in)", "SeedingRate (seeds/ac)"):
        if len({r.get(key) for r in rows}) > 1:
            ct.note(f"{key} differs between rows; the first row's value used")

    # Treatments.
    own = [num(r.get("Trt - Environement Specific")) for r in rows]
    use_own = all(t is not None for t in own)
    for r in rows:
        r["_apps"] = apps_of(r)
    if use_own:
        by_trt: dict[int, set[tuple[Any, ...]]] = {}
        for r, t in zip(rows, own, strict=True):
            r["_trt"] = int(t)
            by_trt.setdefault(int(t), set()).add(r["_apps"])
        for t, keys in by_trt.items():
            if len(keys) > 1:
                ct.note(
                    f"trt {t} has {len(keys)} different application sets in the file: the first used",
                    "corrected",
                )
        ct.note("treatment numbers from the file (Trt - Environment Specific)")
    else:
        order: dict[tuple[Any, ...], int] = {}
        for r in sorted(rows, key=lambda r: bool(r["_apps"])):  # the check first
            order.setdefault(r["_apps"], len(order) + 1)
            r["_trt"] = order[r["_apps"]]
        ct.note("treatment numbers assigned by the adapter, in order of appearance (the file has none)")
    renamed: set[str] = set()
    done: set[int] = set()
    for r in sorted(rows, key=lambda r: r["_trt"]):
        t = r["_trt"]
        if t in done:
            continue
        done.add(t)
        label = clean_value(r.get("Program 1")) or " fb ".join(str(a[0]) for a in r["_apps"]) or "Nontreated"
        if not r["_apps"]:
            ct.treatments.append({"trt": t, "trt_label": "Nontreated", "product": "Nontreated"})
            continue
        for n, cells in enumerate(r["_apps"], start=1):
            ct.treatments.extend(application_rows(ct, t, str(label), n, *cells, renamed))
    for c in sorted(renamed):
        ct.note(f"product name {c} (schema/aliases.csv)")

    # White mold columns: check the scales before reading them.
    col = {
        k: [num(r.get(k)) for r in rows] for k in ("Disease Incidence", "Disease Severity", "Disease Index")
    }
    mx = {k: max((x for x in v if x is not None), default=None) for k, v in col.items()}
    swap = (
        mx["Disease Incidence"] is not None
        and mx["Disease Incidence"] <= 3
        and (mx["Disease Severity"] or 0) > 3
        and all(
            abs(i * s / 3 - x) < 0.5
            for i, s, x in zip(
                col["Disease Incidence"], col["Disease Severity"], col["Disease Index"], strict=True
            )
            if None not in (i, s, x)
        )
    )
    other_scale = (
        not swap
        and (mx["Disease Severity"] or 0) > 3
        and mx["Disease Incidence"] is None
        and mx["Disease Index"] is None
    )
    if swap:
        ct.note(
            "incidence and severity columns are swapped in the file (incidence ≤ 3, severity up to "
            f"{mx['Disease Severity']:g}, index = incidence × severity / 3): read the other way round",
            "corrected",
        )
    if other_scale:
        ct.note(
            f"severity up to {mx['Disease Severity']:g} with no incidence or index: not the 0–3 class scale; "
            "kept in Source extras, not as a rating (question S8)"
        )

    # Plots, harvests, ratings.
    seen: Counter[str] = Counter()
    made = 0
    wm = []
    for r in rows:
        pid = clean_value(r.get("Plot"))
        pid = (
            None
            if pid is None
            else str(int(pid))
            if isinstance(pid, float) and pid.is_integer()
            else str(pid)
        )
        if pid is None or seen[pid]:
            base = f"R{int(num(r['Replication']))}-T{r['_trt']}"
            k = sum(1 for x in rows if str(x.get("_plot", "")).startswith(base))
            pid = base + ("" if k == 0 else chr(ord("a") + k))
            made += 1
        seen[pid] += 1
        r["_plot"] = pid
        ct.plots.append(
            {
                "plot": pid,
                "rep": int(num(r["Replication"])),
                "trt": r["_trt"],
                "notes": clean_value(r.get("Notes")),
            }
        )
        ct.harvests.append(
            {
                "plot": pid,
                "harvest": 1,
                "harvest_date": as_date(r.get("HarvestDate")),
                "yield_bu_a": num(r.get("Yield (bu/ac)")),
                "sclerotia_lb_a": num(r.get("Sclerotial load (lb/ac)")),
            }
        )
        di, ds, dix = (
            num(r.get("Disease Incidence")),
            num(r.get("Disease Severity")),
            num(r.get("Disease Index")),
        )
        if swap:
            di, ds = ds, di
        if other_scale:
            if ds is not None:
                ct.extras.append(
                    {"source_row": r["_row"], "plot": pid, "column": "Disease Severity", "value": str(ds)}
                )
            ds = None
        if any(x is not None for x in (di, ds, dix)):
            wm.append({"plot": pid, "incidence_pct": di, "severity_0_3": ds, "index_0_100": dix})
        for col in ("Program 1", "Program ID"):
            if clean_value(r.get(col)) is not None:
                ct.extras.append({"source_row": r["_row"], "plot": pid, "column": col, "value": str(r[col])})
    if made:
        ct.note(f"{made} plots had no plot number (or a repeated one): numbered R<rep>-T<trt>")
    if wm:
        ct.ratings["White mold"] = wm
        ct.note(
            "white mold as plot summaries (incidence, severity, index): the class counts and rating dates are not in the file"
        )
    notes = sorted({str(r["Notes"]) for r in rows if clean_value(r.get("Notes"))})
    if notes:
        ct.note(f"the file's notes kept on their plots: {notes}")
    if path.suffix == ".csv":
        ct.note("read from the csv (no xlsx was kept for this environment)")
    return ct


def main(argv: list[str]) -> int:
    force = "--force" in argv
    read_all = [(p, read(p)) for p in SOURCES]
    trials = []
    for p, rows in read_all:
        if p.name == REBUILT:
            rows, meta = soybean_mi_2020.rebuild(rows, [(q, r) for q, r in read_all if q.name != REBUILT])
            ct = convert(p, rows)
            soybean_mi_2020.finish(ct, rows, meta)
        else:
            ct = convert(p, rows)
        trials.append(ct)
    for t in trials:  # a file without treatment columns reads as all-untreated: refuse it
        assert any(r["product"] != "Nontreated" for r in t.treatments), (
            f"{t.trial['legacy_id']}: no treated plots"
        )
    base = {
        id(t): f"{t.trial['year']}_{t.trial['state']}_{slug(t.trial.get('location') or 'unknown')}"
        for t in trials
    }
    counts = Counter(base.values())
    seen: Counter[str] = Counter()
    for t in sorted(trials, key=lambda t: int(re.search(r"\d+", t.trial["legacy_id"])[0])):
        b = base[id(t)]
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
    print(f"soybean_environments: {dict(totals)} from {len(SOURCES)} files")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
