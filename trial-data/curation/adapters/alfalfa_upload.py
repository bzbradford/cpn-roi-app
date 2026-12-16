"""Alfalfa trials from the legacy upload tool → data template.

    uv run python -m curation.adapters.alfalfa_upload [--force]

Sources: data/alfalfa-foliar/raw/upload-tool-2024-11/*.xlsx (since 2026-12-16; before, the copies in
`upload-tool/`, the same rows rounded to 1–2 decimals and 30 files fewer, DI49), one workbook per trial × cut
(× cutting interval × variety), sheet `user_input`, one row per plot, no plot numbers. Files are grouped into
site-year trials by the name before `_cut` (e.g. `15218_Arl`).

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

What the research station's own workbooks (`raw/originals/`, their protocols) settle, DI49:
- `PROGRAMS`: three trials whose upload sheets misstate the programs (a product listed in cuts it was not
  sprayed before, or 'None' for a plot sprayed in other cuts, read as extra untreated plots). Their rows are
  matched to the original's plots by cut, rep and yield (exact, at full precision), and take the plot number
  and the protocol's treatment; the treatments are the protocol's, applied before the cuts it says.
- `RENAMES`, `UNITS`: product names and rate units the protocols give where the upload sheets don't.
- `APPLIED_CUTS`: the cuts a trial's treatments were applied before, where an original says fewer than the
  upload sheets list.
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
SOURCES = sorted((DATA / "alfalfa-foliar/raw/upload-tool-2024-11").glob("*.xlsx"))
ORIGINALS = DATA / "alfalfa-foliar/raw/originals"
OUT = DATA / "alfalfa-foliar/clean"
# Trials received after the first curation (2026-12-15) are numbered after the others at their site and year,
# so the trial IDs curated before stay as they were.
LATER = {"17219_ArlKoch", "17_Arl_Priaxor", "18_Arl_Priaxor"}
# Files that copy another trial's plots, not converted (DI49): every plot record of 14_Arl (check, Quadris 6,
# Headline 6; 4 reps, 3 cuts) is one of 14219's, the same cut, rep, product, yield and defoliation; the
# station's 2011–2014 compiled sheet numbers them 1, 3 and 4, as 14219's protocol does.
DUPLICATES = {"14_Arl": "14219_Arl"}
# The blend's rows have no variety; the file name says which (the 2018 original's map: '55V50/HF3400').
BLENDS = {"55V50 or HF3400": "55V50/HF3400"}

# ── What the originals' protocols settle (DI49) ──
# Protocol treatments: trt → (products, the cuts each is applied before, notes). A product is
# (name, rate, unit); the cuts are those of the trial's harvests the application precedes.
Product = tuple[str, float, str]
PROGRAMS: dict[str, dict[str, Any]] = {
    "16213_Arl": {
        "original": "16213_foliar.xlsx",
        "treatments": {
            1: ([], (), ""),
            2: ([("Aproach", 6, "fl oz/A")], (1, 2, 3), "at 6–8 in., with surfactant 0.25% v/v"),
            3: (
                [("Aproach", 6, "fl oz/A"), ("Fontelis", 16, "fl oz/A"), ("Aproach", 6, "fl oz/A")],
                (1, 2, 3),
                "Aproach before cut 1, Fontelis before cut 2, Aproach before cut 3; at 6–8 in., with surfactant 0.25% v/v",
            ),
            4: ([("Aproach", 9, "fl oz/A")], (1, 2, 3), "at 6–8 in., with surfactant 0.25% v/v"),
            5: ([("Quadris", 6, "fl oz/A")], (1, 2, 3), "at 6–8 in., with surfactant 0.25% v/v"),
            6: ([("Headline", 6, "fl oz/A")], (1, 2, 3), "at 6–8 in., with surfactant 0.25% v/v"),
            7: ([("Serenade ASO", 48, "fl oz/A")], (1,), "at 6–8 in., first cut only"),
            8: ([("QRD001.109", 10.7, "fl oz/A")], (1,), "at 6–8 in., first cut only"),
            9: ([("Serenade ASO", 16, "fl oz/A")], (1,), "at 6–8 in., first cut only"),
            10: ([("Serenade ASO", 32, "fl oz/A")], (1, 2, 3), "at 6–8 in."),
        },
    },
    "17218_ArlBayer": {
        "original": "17218_bayer.xlsx",
        "treatments": {
            1: ([], (), ""),
            2: ([("Serenade ASO", 32, "fl oz/A")], (2, 3), "to the stubble after the previous harvest"),
            3: ([("QST 713 HICFU 150FS", 6.4, "fl oz/A")], (3,), "at 6–8 in., third cut only"),
            4: ([("Serenade ASO", 32, "fl oz/A")], (3,), "at 6–8 in., third cut only"),
            5: ([("Headline", 6, "fl oz/A")], (3,), "at 6–8 in., third cut only"),
        },
    },
    "19208_Arl": {  # the protocol's six treatments are variety × fungicide: here the fungicide, variety on the plot
        "original": "19208_long-term-strips.xlsx",
        "trt_map": {1: 1, 3: 1, 5: 1, 2: 2, 4: 2, 6: 2},
        "treatments": {
            1: ([], (), ""),
            2: (
                [("Priaxor", 4, "fl oz/A")],
                (1, 3, 4),
                "at 6–8 in.; not sprayed before cut 2 (the original's spray record: 'Crop 2 Spray: Not Sprayed')",
            ),
        },
    },
    "17219_ArlKoch": {
        "original": "17219_koch.xlsx",
        "treatments": {
            1: ([], (), ""),
            2: ([("MBI106-12", 8, "fl oz/A")], (1,), "first cut only"),
            3: ([("MBI106-12", 8, "fl oz/A")], (1, 2), "first and second cuts"),
            4: ([("MBI106-12", 8, "fl oz/A")], (1, 2, 3), "first, second and third cuts"),
            5: ([("MBI106-12", 12, "fl oz/A")], (1,), "first cut only"),
            6: ([("MBI106-12", 12, "fl oz/A")], (1, 2), "first and second cuts"),
            7: ([("MBI106-12", 12, "fl oz/A")], (1, 2, 3), "first, second and third cuts"),
        },
    },
}
# (legacy trial, name in the upload sheets) → the protocol's product
RENAMES = {
    ("17221_ArlDup", "Warrior"): "Warrior II",  # protocol 17221: Warrior II 1.6 fl oz/a
    ("16213_Arl", "Serenade"): "Serenade ASO",  # protocol 16213: Serenade ASO 16, 32, 48 fl oz/a
}
# (legacy trial, product, rate) → the protocol's unit, where the label rule leaves it blank
UNITS = {
    # 15218's protocol, which the 16212 workbook carries (reused in 2016): Fontelis 1.5 pt/a
    ("15218_Arl", "Fontelis", 1.5): "pt/A",
    ("16212_Arl", "Fontelis", 1.5): "pt/A",
    ("18224_Arl", "Fontelis", 6.0): "fl oz/A",  # protocol 18224: Aproach 6 + Fontelis 6 fl oz/a, one pass
}
# legacy trial → (the cuts its treatments were applied before, the original that says so), where an original
# says fewer than the sheets list. The 2018 original's map: 'Treat with Priaxor- 4 fl oz/acre plus 0.25% v/v NIS
# after 1st, 2nd, and 3rd cut'.
APPLIED_CUTS: dict[str, tuple[set[int], str]] = {"18_Arl_Priaxor": ({2, 3, 4}, "2018_arlington-priaxor.xlsx")}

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
    "combo common leaf spot & stemphylium": "common + Stemphylium leaf spot",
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
    header = [re.sub(r"\s+", " ", str(h)).strip() if h is not None else "" for h in next(it)]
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
        if row.get("variety") is None:
            row["variety"] = next((v for k, v in BLENDS.items() if path.stem.endswith(k)), None)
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

    cuts = sorted({path_cut(r) for r in rows})
    if legacy_id in PROGRAMS:
        trt_of = program_treatments(ct, legacy_id, rows)
    else:
        trt_of = upload_treatments(ct, legacy_id, rows, cuts)
    plot_rows(ct, trial, rows, trt_of)
    harvest_rows(ct, rows)
    for path, i, col, v in extras:
        ct.extras.append({"source_row": i, "column": f"{path.name}: {col}", "value": str(v)})
    return ct


def upload_treatments(ct: CleanTrial, legacy_id: str, rows: list[Row], cuts: list[int]) -> dict[Any, int]:
    """Treatments as the upload sheets give them: fungicide, rate, insecticide, rate; a repeat within one rep
    and cut is a further treatment. Returns each row key's treatment number."""
    seen: Counter[tuple[Any, ...]] = Counter()
    for r in rows:
        f, i = product_of(r.get("fungicide")), product_of(r.get("insecticide"))
        f, i = (RENAMES.get((legacy_id, x), x) if x else x for x in (f, i))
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
    renamed: set[str] = set()
    unitless: set[str] = set()
    only, original = APPLIED_CUTS.get(legacy_id, (None, None))
    if original:
        collected(ct, ORIGINALS / original, TOOL)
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
        applied = sorted(
            {path_cut(r) for r in rows if r["_key"] == k and (only is None or path_cut(r) in only)}
        )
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
                    unit = (
                        UNITS.get((legacy_id, product, value)) or unit_from_label(product, value)
                        if value is not None
                        else None
                    )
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
        "treatment numbers assigned by the adapter (the source has none); each cut's spraying "
        f"({', '.join(map(str, sorted(only) if only else cuts))}) "
        "is an application, dated from the source"
    )
    ct.note(
        "rate units taken from the product's label rates where the value lies in the label's range (the source has none, question A2)"
    )
    if unitless:
        ct.note(f"rates outside every label range, unit left blank: {sorted(unitless)}")
    fixed = sorted({f"{p} {v:g} {u}" for (t, p, v), u in UNITS.items() if t == legacy_id})
    if fixed:
        ct.note(f"rate units from the trial's protocol (raw/originals/): {fixed}")
    for (t, old), new in RENAMES.items():
        if t == legacy_id:
            ct.note(f"'{old}' is '{new}' by the trial's protocol (raw/originals/)")
    if only is not None:
        ct.note(
            f"applications only before cuts {sorted(only)}, as the trial's original says ({original}: Priaxor "
            "with NIS 0.25% v/v after the 1st, 2nd and 3rd cut); the upload sheets list the product in every cut"
        )
    return trt_of


Plot = tuple[float, float | None, float | None]  # yield (T/A), defoliation, mean canopy severity


def original_plots(path: Path) -> tuple[dict[int, dict[int, Plot]], dict[int, int]]:
    """An original's plots: {cut: {plot: (yield T/A, defoliation, the canopy severities' mean)}} from its
    harvest sheets ('Harvest #N …', 'Crop #N …', not the quality sheets), and {plot: treatment} from its
    'Randomization' sheet."""
    wb = load_workbook(path, read_only=True, data_only=True)
    harvests: dict[int, dict[int, Plot]] = defaultdict(dict)
    trt_of: dict[int, int] = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        header = [str(x).strip().lower() if x is not None else "" for x in rows[0]]
        if ws.title.strip() == "Randomization":
            pc, tc = header.index("plot"), header.index("trt")
            trt_of |= {int(r[pc]): int(r[tc]) for r in rows[1:] if isinstance(r[pc], int | float)}
            continue
        m = re.match(r"(?:Harvest|Crop) #?(\d)", ws.title)
        if not m or "quality" in ws.title.lower():
            continue
        first = next((r for r in rows[1:] if any(v is not None for v in r)), ())
        pc = next(
            (j for j, x in enumerate(header) if x.startswith("plot") and isinstance(first[j], int | float)),
            None,
        )
        yc = next((j for j, x in enumerate(header) if x == "dmyield" or ("yield" in x and "ton" in x)), None)
        if pc is None or yc is None:  # a disease-rating sheet
            continue
        dc = next((j for j, x in enumerate(header) if x.startswith("def")), None)
        sc = [
            j for j, x in enumerate(header) if re.search(r"canopy|sev|low|upp|high", x) and j not in (dc, yc)
        ]
        for r in rows[1:]:
            if isinstance(r[pc], int | float) and isinstance(r[yc], int | float):
                d = r[dc] if dc is not None and isinstance(r[dc], int | float) else None
                sev = [r[j] for j in sc if isinstance(r[j], int | float)]
                mean = round(sum(sev) / len(sev), 6) if sev and len(sev) == len(sc) else None
                harvests[int(m[1])][int(r[pc])] = (round(float(r[yc]), 9), d, mean)
    wb.close()
    return harvests, trt_of


def match_plots(rows: list[Row], harvests: dict[int, dict[int, Plot]]) -> None:
    """Each row's plot in the original (`_plotno`): same cut, the rep (the plot's hundreds) and the yield,
    exactly; ties settled by elimination within the cut and rep, then by defoliation, then by severity (the
    sheets give the canopies' mean)."""
    groups: dict[tuple[int, int], list[Row]] = defaultdict(list)
    for r in rows:
        groups[(path_cut(r), int(r["rep"]))].append(r)
    for (cut, rep), rs in groups.items():
        plots = {pl: v for pl, v in harvests[cut].items() if pl // 100 == rep}
        free, done = set(plots), {}
        progress = True
        while progress:
            progress = False
            for n, r in enumerate(rs):
                if n in done:
                    continue
                y = round(float(r["yield"]), 9) if isinstance(r.get("yield"), int | float) else None
                c = [pl for pl in sorted(free) if plots[pl][0] == y]
                if len(c) > 1:
                    c = [pl for pl in c if plots[pl][1] == num(r.get("defoliation"))] or c
                if len(c) > 1 and (sev := num(r.get("severity1"))) is not None:
                    c = [pl for pl in c if plots[pl][2] is not None and abs(plots[pl][2] - sev) < 1e-6] or c
                if len(c) == 1:
                    done[n] = c[0]
                    free.discard(c[0])
                    progress = True
        if len(done) < len(rs):
            raise ValueError(
                f"cut {cut}, rep {rep}: {len(rs) - len(done)} rows match no single plot of the original"
            )
        for n, r in enumerate(rs):
            r["_plotno"] = done[n]


def canonical(legacy_id: str, name: str | None) -> str | None:
    """A sheet's product name as the product list and the trial's protocol call it."""
    if name is None:
        return None
    name = RENAMES.get((legacy_id, name), name)
    apps, _ = treatment(name)
    return apps[0][0] if len(apps) == 1 and len(apps[0]) == 1 else name


def program_treatments(ct: CleanTrial, legacy_id: str, rows: list[Row]) -> dict[Any, int]:
    """`PROGRAMS`: rows matched to the original's plots, treatments from its protocol. Checks that every row's
    listed product agrees with the protocol (the product applied before that cut, 'None' where nothing was,
    or, as some sheets do, the treatment's product in a cut it was not sprayed before)."""
    spec = PROGRAMS[legacy_id]
    original = ORIGINALS / spec["original"]
    harvests, plot_trt = original_plots(original)
    match_plots(rows, harvests)
    collected(ct, original, TOOL)
    listed_not_applied: Counter[int] = Counter()
    trt_map = spec.get("trt_map", {})
    for r in rows:
        trt = trt_map.get(plot_trt[r["_plotno"]], plot_trt[r["_plotno"]])
        products, cuts, _ = spec["treatments"][trt]
        listed = canonical(legacy_id, product_of(r.get("fungicide")))
        cut = path_cut(r)
        if cut in cuts:
            want = (products[cuts.index(cut)] if len(products) == len(cuts) else products[0])[0]
            if listed != want:
                raise ValueError(
                    f"plot {r['_plotno']} cut {cut}: the sheet lists {listed!r}, the protocol {want}"
                )
        elif listed is not None:
            if listed not in {p[0] for p in products}:
                raise ValueError(
                    f"plot {r['_plotno']} cut {cut}: the sheet lists {listed!r}, the protocol nothing"
                )
            listed_not_applied[trt] += 1
        r["_key"] = ("protocol", trt)
        r["_dup"] = 1
        r["_plotid"] = str(r["_plotno"])
    for trt, (products, cuts, note) in sorted(spec["treatments"].items()):
        if not products:
            ct.treatments.append({"trt": trt, "trt_label": "Nontreated", "product": "Nontreated"})
            continue
        names = [f"{p} {v:g}" for p, v, _ in products]
        label = " fb ".join(names) if len(products) > 1 else names[0]
        if len(products) == 1 and len(cuts) < len({path_cut(r) for r in rows}):
            label += f" (before cut{'s' if len(cuts) > 1 else ''} {', '.join(map(str, cuts))})"
        for n, cut in enumerate(cuts, start=1):
            product, rate, unit = products[n - 1] if len(products) == len(cuts) else products[0]
            at = [r for r in rows if r["_key"] == ("protocol", trt) and path_cut(r) == cut]
            dates = {as_date(r.get("app_date")) for r in at} - {None}
            ct.treatments.append(
                {
                    "trt": trt,
                    "trt_label": label,
                    "application": n,
                    "product": product,
                    "rate": rate,
                    "rate_unit": unit,
                    "application_date": dates.pop() if len(dates) == 1 else None,
                    "notes": f"before cut {cut}; {note}"
                    + (f"; legacy timing: {at[0]['season']}" if at and at[0].get("season") else ""),
                }
            )
    ct.note(
        f"plots and treatments from the trial's original ({spec['original']}): each row matched to its plot by cut, "
        "rep and yield (exact); treatments, products, rates, units and the cuts they were applied before from its "
        "protocol and spray record (DI49)"
    )
    if listed_not_applied:
        ct.note(
            f"the upload sheets list a product in cuts the protocol applied none before ({sum(listed_not_applied.values())} "
            f"rows of treatments {sorted(listed_not_applied)}): not applications"
        )
    return {("protocol", t): t for t in spec["treatments"]}


def plot_rows(ct: CleanTrial, trial: Row, rows: list[Row], trt_of: dict[Any, int]) -> None:
    """Plots: the original's plot numbers where matched (`PROGRAMS`), else rep × treatment × cutting interval ×
    variety, the same plot in every cut."""
    varieties = sorted({r.get("variety") for r in rows if r.get("variety")}, key=str)
    intervals = sorted({int(num(r["interval"])) for r in rows if num(r.get("interval")) is not None})
    one_variety = len(varieties) <= 1
    if one_variety and varieties:
        trial["hybrid_variety"] = varieties[0]
    plots: dict[tuple[Any, ...], str] = {}
    for r in rows:
        interval = num(r.get("interval"))
        pkey = (int(r["rep"]), trt_of[r["_key"]], interval, r.get("variety"), r["_dup"], r.get("_plotid"))
        if pkey not in plots:
            pid = f"R{pkey[0]}-T{pkey[1]}" + ("" if pkey[4] == 1 else chr(ord("a") + pkey[4] - 1))
            if len(intervals) > 1:
                pid += f"-D{int(interval)}" if interval is not None else "-D?"
            if not one_variety:
                pid += f"-V{varieties.index(r['variety']) + 1}" if r.get("variety") else "-V?"
            pid = r.get("_plotid") or pid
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
    if not any(r.get("_plotid") for r in rows):
        ct.note(
            "plots are rep × treatment"
            + (" × cutting interval" if len(intervals) > 1 else "")
            + (" × variety" if not one_variety else "")
            + ", the same plot in every cut (the source has no plot numbers; question A1)"
        )


def harvest_rows(ct: CleanTrial, rows: list[Row]) -> None:
    """Harvests and ratings, per cut."""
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
    for legacy, of in DUPLICATES.items():
        if groups.pop(legacy, None):
            print(f"alfalfa_upload: {legacy} not converted: a copy of {of}'s plots (DI49)")
    trials = [
        convert(legacy, paths)
        for legacy, paths in sorted(groups.items(), key=lambda g: (g[0] in LATER, g[0]))
    ]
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
