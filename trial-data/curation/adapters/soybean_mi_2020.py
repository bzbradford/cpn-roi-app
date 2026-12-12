"""Soybean environment 12 (2020 MI Entrican), rebuilt from its originals (problem DI25).

Used by `soybean_environments.py`, not run on its own. `Environment_12.csv` has the plots' ratings, yields
and sclerotia but no treatments (every application column empty, one program ID for all 55 plots). Its
originals fill the gap:

- `raw/yearly/2020/2020_MI.xlsx` ('Field Data'): the same 55 plots with their treatment number (Trt), rep,
  field position (pass, range), white mold class counts, moisture and yield. Each environment row is
  matched to one of these on rep, incidence, index and yield.
- `raw/master/wm-uft-master-data_2019-2023.csv`: for 2020 Entrican, each treatment number's program
  (TrialTrt → Fung, e.g. CobraV5EnduraR3) and its cross-environment program code (Treat).
- the other environment files: the program code's full definition (products, rates, stages, spray
  method), from the plots of other environments whose master rows carry the same code.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from curation.adapters.common import DATA, CleanTrial, Row, clean_value, collected

RAW = DATA / "soybean-white-mold/raw"
YEARLY = RAW / "yearly/2020/2020_MI.xlsx"
MASTER = RAW / "master/wm-uft-master-data_2019-2023.csv"
APP_COLUMNS = [
    f"Application {k} - {c}" for k in (1, 2, 3) for c in ("Product", "rate (oz/ac)", "growth stage", "type")
]


def num(v: Any) -> float | None:
    v = clean_value(v)
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def r4(v: Any) -> float | None:
    x = num(v)
    return None if x is None else round(x, 3)


def yearly() -> tuple[list[Row], list[str]]:
    """The Field Data rows, and the Trial Info sheet's text (timings and the cooperator's note)."""
    wb = load_workbook(YEARLY, data_only=True, read_only=True)
    it = wb["Field Data"].iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(it)]
    rows = [
        {h: clean_value(v) for h, v in zip(header, values, strict=False) if h} | {"_row": i}
        for i, values in enumerate(it, start=2)
        if any(clean_value(v) is not None for v in values)
    ]
    info = [
        " ".join(str(v.date() if hasattr(v, "date") else v) for v in r if v is not None)
        for r in wb["Trial Info"].iter_rows(values_only=True)
        if any(v is not None for v in r)
    ]
    wb.close()
    return rows, info


def master_programs() -> tuple[dict[int, tuple[str, int]], list[Row]]:
    """2020 Entrican's TrialTrt → (program name, program code), and every master row."""
    with MASTER.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    mine = {}
    for r in rows:
        if r["Location"] == "Entrican" and num(r["Year"]) == 2020:
            mine[int(num(r["TrialTrt"]))] = (r["Fung"], int(num(r["Treat"])))
    return mine, rows


def definitions(master: list[Row], environments: list[tuple[Path, list[Row]]], year: int) -> dict[int, Row]:
    """Program code → an environment row carrying its applications. The master's codes hold within a year,
    not across years (code 4 is Cobra V4/V5 in 2020, Cobra R1 in 2021), so only that year's master rows
    are matched to the environment files' plots (location, year, rep and yield); each code takes the
    application set more of its matched plots share than any other (a stray match on a shared yield can't decide it)."""
    by_place: dict[tuple[str, int, int], list[Row]] = {}
    for _, rows in environments:
        for r in rows:
            ry, rep = num(r.get("Year")), num(r.get("Replication"))
            if ry is None or rep is None:
                continue
            by_place.setdefault((str(r.get("Location")), int(ry), int(rep)), []).append(r)
    votes: dict[int, Counter[tuple[Any, ...]]] = {}
    example: dict[tuple[Any, ...], Row] = {}
    for m in master:
        code, rep, y = num(m["Treat"]), num(m["Rep"]), r4(m["Ybu"])
        if None in (code, rep, y) or num(m["Year"]) != year:
            continue
        hits = [
            r for r in by_place.get((m["Location"], year, int(rep)), []) if r4(r.get("Yield (bu/ac)")) == y
        ]
        if len(hits) == 1:
            apps = (str(hits[0].get("Program 1")),)  # the analyst's label of the application columns
            votes.setdefault(int(code), Counter())[apps] += 1
            example.setdefault(apps, hits[0])
    out = {}
    for code, c in votes.items():
        (apps, n), *rest = c.most_common()
        if rest and rest[0][1] >= n:
            continue  # a tie: leave the code undefined
        out[code] = example[apps]
    return out


def rebuild(rows: list[Row], environments: list[tuple[Path, list[Row]]]) -> tuple[list[Row], dict[str, Any]]:
    """Environment 12's rows with their treatment numbers and applications filled in."""
    field, info = yearly()
    programs, master = master_programs()
    defs = definitions(master, environments, 2020)

    def key(rep: Any, di: Any, dix: Any, y: Any) -> tuple[Any, ...]:
        return (int(num(rep)), r4(di), r4(dix), r4(y))

    index: dict[tuple[Any, ...], list[Row]] = {}
    for f in field:
        index.setdefault(key(f["Rep"], f["DI"], f["DIX"], f["Yield"]), []).append(f)
    used: Counter[int] = Counter()
    out = []
    for r in rows:
        hits = index.get(
            key(r["Replication"], r["Disease Incidence"], r["Disease Index"], r.get("Yield (bu/ac)")), []
        )
        hits = [h for h in hits if not used[h["_row"]]]
        assert hits, (
            f"environment 12 row {r['_row']}: no plot in {YEARLY.name} with its rep, incidence, index and yield"
        )
        f = hits[0]
        used[f["_row"]] += 1
        trt = int(num(f["Trt"]))
        name, code = programs[trt]
        new = dict(r) | {
            "Trt - Environement Specific": trt,
            "Program ID": None,
            "Program 1": None,
            "_field": f,
        }
        if name != "NT":
            donor = defs[code]
            new |= {c: donor.get(c) for c in APP_COLUMNS} | {"Program 1": donor.get("Program 1")}
        out.append(new)
    assert len(used) == len(field) == len(rows), (
        "environment 12 and the yearly workbook should match one to one"
    )
    return out, {
        "programs": programs,
        "info": info,
        "codes": {c: defs[c].get("Program 1") for _, c in programs.values() if c in defs},
    }


def finish(ct: CleanTrial, rows: list[Row], meta: dict[str, Any]) -> None:
    """After the usual conversion: class counts and moisture from the yearly workbook, the cooperator's
    note on treatment 5, provenance."""
    collected(ct, YEARLY, "adapters/soybean_mi_2020.py")
    collected(ct, MASTER, "adapters/soybean_mi_2020.py")
    ct.note(
        "treatments rebuilt (DI25): each plot matched to the yearly workbook's Field Data on rep, incidence, "
        "index and yield (55 of 55, one to one) for its treatment number; the master file names each "
        "treatment's program and code, and other environments' plots with that code give its applications",
        "corrected",
    )
    # labels and extras from the donor rows are not this trial's: use the master's program names
    ct.extras = [e for e in ct.extras if e["column"] not in ("Program 1", "Program ID")]
    for t in ct.treatments:
        t["trt_label"] = meta["programs"][t["trt"]][0]
    names = ", ".join(f"{t} {n}" for t, (n, _) in sorted(meta["programs"].items()))
    ct.note(f"treatments as the master file names them: {names}")
    by_plot = {r["_plot"]: r["_field"] for r in rows}
    wm = []
    for h in ct.harvests:
        f = by_plot[h["plot"]]
        h["moisture_pct"] = num(f.get("Moisture"))
        counts = [num(f.get(c)) for c in ("_0", "_1", "_2", "_3")]
        if None not in counts:
            wm.append(
                {
                    "plot": h["plot"],
                    "plants_rated": int(num(f["Total"])),
                    **{f"class_{k}": int(c) for k, c in enumerate(counts)},
                }
            )
        for col in ("Pass", "Range", "Weight"):
            if clean_value(f.get(col)) is not None:
                ct.extras.append(
                    {
                        "source_row": f["_row"],
                        "plot": h["plot"],
                        "column": f"2020_MI.xlsx {col}",
                        "value": str(f[col]),
                    }
                )
    ct.ratings["White mold"] = wm
    ct.provenance = [
        p for p in ct.provenance if not str(p["description"]).startswith("white mold as plot summaries")
    ]
    ct.note(
        "white mold as the yearly workbook's class counts (plants in classes 0–3 of 30); the environment file's incidence, severity and index are derived from them"
    )
    ct.note(
        "harvest moisture from the yearly workbook; its plot weight and field position (pass, range) in Source extras"
    )
    note = next((t for t in meta["info"] if "Treatment 5" in t), None)
    if note:
        for p in ct.plots:
            if p["trt"] == 5:
                p["excluded"] = "Yes"
                p["exclusion_reason"] = f"cooperator's note: {note.removeprefix('Note: ')}"
        ct.note(f"trt 5 plots excluded, as the cooperator's note asks: '{note}'")
    timings = [t for t in meta["info"] if t[:2] in ("V3", "V5", "R1", "R3")]
    if timings:
        ct.trial["notes"] = (
            "Application dates in the yearly workbook's Trial Info: "
            + "; ".join(timings)
            + " (dated 2023 in a 2020 workbook: not used, question S10)"
        )
