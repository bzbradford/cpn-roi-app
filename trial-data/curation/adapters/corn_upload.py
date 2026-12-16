"""Corn trials from the legacy upload tool → data template.

    uv run python -m curation.adapters.corn_upload [--force]

Sources: data/corn-foliar/raw/upload-tool/2023-2025/*.xlsx and 2019-2022/*.xlsx (the edited versions;
`originals/` and `dropped/` wait on DI3 and DI4). One workbook is one trial, sheet `user_input`, one row
per plot: product, rate and timing as text, up to two foliar diseases as plot-level severities, yield.

What the conversion does, recorded in each file's Provenance sheet:
- treatments: one per distinct (product, rate, timing) as written, numbered in order of appearance
  with the untreated check first (the source has no treatment numbers);
- product names through schema/aliases.csv; ' fb ' and '_' in names and timings are sequences;
- rates split on '+', 'fb' and '/' and matched to products in order, units read from the text
  (default fl oz/A); when the parts don't match the products, the rate is left blank and the text kept;
- timings 'IF' and '2x2' become growth stage 'planting' with that method;
- severities go to the Foliar disease sheet as 'Whole plot (%)' (leaf position not recorded) with no
  rating date (not recorded); disease names are normalised;
- plots without a plot number get one built from rep and treatment ('R1-T3', 'R1-T3b');
- counties misspelt or written with the trial's number, or as the town, corrected (`COUNTIES`, DI47).

After the conversion, every adapter of a foliar system: class-scale severities to % (`common.rate_scale`,
DI51), then diseases not recorded at a rating as 0 (`common.zero_unrated`, DI50).
"""

from __future__ import annotations

import re
import sys
from collections import Counter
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
    parse_rates,
    rate_scale,
    slug,
    treatment,
    write,
    zero_unrated,
)
from curation.schema import products, system_spec
from curation.validate import validate

TOOL = "adapters/corn_upload.py"
SYSTEM = "corn-foliar"
SOURCES = [
    *sorted((DATA / "corn-foliar/raw/upload-tool/2023-2025").glob("*.xlsx")),
    *sorted((DATA / "corn-foliar/raw/upload-tool/2019-2022").glob("*.xlsx")),
]
OUT = DATA / "corn-foliar/clean"

# Sources not converted, and why.
SKIP = {
    "24_GA_UFT.xlsx": "2024 GA, the uploaded file: 4 of the trial's programs (DI2, question C7)",
    "24_GA_UFT(1).xlsx": "2024 GA, a working copy: 12 plots without a product name, 5 stray yields (DI2, question C7)",
}

# Upload-tool trials that are also in the coordinator's ANOVA workbook under another ID (DI35): curated
# once, from these plots; adapters/corn_trial_means.py skips the workbook's means for them.
ANOVA_IDS = {"2021_MI_Foliar728": "21_MI_1-Xy"}

# County as written → (county, nearest town): misspellings, a trial number written into the county, a town
# in place of its county (DI47, from the validator's place check). The trial ID follows the county.
COUNTIES = {
    "Shwanee": ("Shawnee", None),
    "Tippacanoe": ("Tippecanoe", None),
    "Boone2": ("Boone", None),
    "Cass1": ("Cass", None),
    "Cass2": ("Cass", None),
    "Milan": ("Gibson", "Milan"),
}

COLUMNS = {
    "Year": "year",
    "State": "state",
    "County": "county",
    "Plot": "plot",
    "Replication": "rep",
    "Fungicide": "fungicide",
    "Fungicide application rate (fl oz/ac)": "rate",
    "Fungicide application timing": "timing",
    "Primary foliar disease": "disease1",
    "Primary disease severity (%)": "severity1",
    "Secondary foliar disease": "disease2",
    "Secondary disease severity (%)": "severity2",
    "Yield (bu/a)": "yield",
    "Seed hybrid": "hybrid",
    "Planting date": "planting_date",
    "Harvest date": "harvest_date",
    "Irrigated": "irrigated",
    "Inoculated": "inoculated",
    "Primary Mycotoxin": "mycotoxin",
    "Primary Mycotoxin Concentration (ppm)": "mycotoxin_ppm",
    "Remarks": "remarks",
}

DISEASES = {
    "gls": "gray leaf spot",
    "grey leaf spot": "gray leaf spot",
    "nclb": "northern corn leaf blight",
    "nothern corn leaf blight": "northern corn leaf blight",
    "nlb": "northern corn leaf blight",
    "sclb": "southern corn leaf blight",
    "sr": "southern rust",
    "ts": "tar spot",
    "curvularia": "curvularia leaf spot",
}
EAR_ROTS = {
    "fusarium ear rot": "fusarium_pct",
    "gibberella ear rot": "gibberella_pct",
    "diplodia ear rot": "diplodia_pct",
}
MYCOTOXINS = {
    "don": "don_ppm",
    "deoxynivalenol": "don_ppm",
    "fumonisin": "fumonisin_ppm",
    "fumonisins": "fumonisin_ppm",
}

PLANTING = {"if": "in-furrow", "in furrow": "in-furrow", "in-furrow": "in-furrow", "2x2": "2x2", "2x0": "2x0"}
STAGE_SPELLINGS = {"VT-R1": "VT/R1"}
GENERIC_PREMIX = "azoxystrobin & propiconazole (generic)"
GENERIC_PARTS = ("azoxystrobin (generic)", "propiconazole (generic)")


def parse_timing(text: Any) -> list[tuple[str | None, str | None, str]]:
    """'IF + VT/R1' → [('planting', 'in-furrow', 'IF'), ('VT/R1', None, 'VT/R1')]."""
    text = clean_value(text)
    if text is None:
        return []
    stages = set(system_spec(SYSTEM).lists["growth_stage"])
    out: list[tuple[str | None, str | None, str]] = []
    for part in re.split(r"\s*(?:\+|\bfb\b|_fb_|\bthen\b)\s*", str(text), flags=re.IGNORECASE):
        part = STAGE_SPELLINGS.get(part.strip(), part.strip())
        if not part:
            continue
        if part.lower() in PLANTING:
            out.append(("planting", PLANTING[part.lower()], part))
        else:
            out.append((part if part in stages else None, None, part))
    return out


def disease_name(raw: Any) -> str | None:
    raw = clean_value(raw)
    if raw is None:
        return None
    key = str(raw).strip().lower()
    key = DISEASES.get(key, key)
    for d in system_spec(SYSTEM).lists["corn_foliar_disease"]:
        if d.lower() == key:
            return d
    return key


def plot_id(v: Any) -> str | None:
    v = clean_value(v)
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def read_source(path: Path) -> tuple[list[Row], list[tuple[int, str, Any]]]:
    """Rows of user_input as dicts (our keys), and extras: (source row, column, value) for unknown columns."""
    wb = load_workbook(path, data_only=True, read_only=True)
    rows_iter = wb["user_input"].iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(rows_iter)]
    rows, extras = [], []
    for i, values in enumerate(rows_iter, start=2):
        if all(clean_value(v) is None for v in values):
            continue
        row: Row = {"_row": i}
        for h, v in zip(header, values, strict=False):
            if h in COLUMNS:
                row[COLUMNS[h]] = clean_value(v)
            elif clean_value(v) is not None:
                extras.append((i, h or "(no header)", v))
        if row.get("year") is None and row.get("fungicide") is None and row.get("plot") is None:
            # stray cells below the data: kept verbatim, not read as plots
            extras.extend(
                (i, h or "(no header)", v)
                for h, v in zip(header, values, strict=False)
                if clean_value(v) is not None
            )
            continue
        rows.append(row)
    wb.close()
    return rows, extras


def single(rows: list[Row], key: str) -> tuple[Any, bool]:
    """The value shared by all rows (or None), and whether rows disagree."""
    values = {r.get(key) for r in rows} - {None}
    return (next(iter(values)) if len(values) == 1 else None), len(values) > 1


def convert(path: Path) -> CleanTrial:
    rows, extras = read_source(path)
    legacy_id = path.stem
    named_year = re.match(r"^(\d{2}|\d{4})_", legacy_id)
    year, _ = single(rows, "year")
    state, _ = single(rows, "state")
    county, many_counties = single(rows, "county")
    trial: Row = {
        "year": int(year) if year is not None else None,
        "state": state,
        "county": county,
        "legacy_id": legacy_id,
        "reps": max((int(r["rep"]) for r in rows if r.get("rep") is not None), default=None),
        "trial_type": "coordinated" if "xyway" in legacy_id.lower() or legacy_id in ANOVA_IDS else None,
    }
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, path, TOOL)
    if legacy_id in ANOVA_IDS:
        ct.note(
            f"also {ANOVA_IDS[legacy_id]} in the coordinator's ANOVA workbook (the same plots: every treatment"
            " mean agrees); curated once, from these plots (DI35)"
        )
    if named_year and trial["year"] is not None:
        expected = 2000 + int(named_year[1]) % 100
        planted = as_date(single(rows, "planting_date")[0])
        if trial["year"] != expected and planted is not None and planted.year == expected:
            ct.note(
                f"Year {trial['year']} corrected to {expected} (the file name and planting date say {expected})",
                "corrected",
            )
            trial["year"] = expected
    if county in COUNTIES:
        trial["county"], town = COUNTIES[county]
        if town:
            trial["location"] = town
        ct.note(
            f"County '{county}' read as {trial['county']}"
            + (f", nearest town {town}" if town else "")
            + " (DI47)",
            "corrected",
        )
    if many_counties:
        ct.note(f"rows name several counties: {sorted({r['county'] for r in rows if r.get('county')})}")

    for key, field in (
        ("planting_date", "planting_date"),
        ("harvest_date", None),
        ("hybrid", "hybrid_variety"),
    ):
        value, varies = single(rows, key)
        if field and not varies:
            trial[field] = as_date(value) if key.endswith("date") else value
        if varies and key != "hybrid":
            ct.note(f"{key.replace('_', ' ')} differs between rows; kept per row")
    for key in ("irrigated", "inoculated"):
        value, varies = single(rows, key)
        trial[key] = value if value in ("Yes", "No") and not varies else None
        if varies:
            ct.note(f"{key} differs between rows: {sorted({r[key] for r in rows if r.get(key)})}")
    remarks, remarks_vary = single(rows, "remarks")
    if remarks and not remarks_vary:
        trial["notes"] = f"Source remarks: {remarks}"

    # Treatments: one per distinct (product, rate, timing) as written.
    combos: dict[tuple[Any, Any, Any], int] = {}
    for r in rows:
        r["_check"] = (r.get("fungicide") or "").lower() in ("nontreated", "non-treated", "untreated")
    for r in sorted(rows, key=lambda r: not r["_check"]):  # the check first, then in order of appearance
        key = (
            ("Nontreated", None, None)
            if r["_check"]
            else (r.get("fungicide"), r.get("rate"), r.get("timing"))
        )
        combos.setdefault(key, len(combos) + 1)
        r["_trt"] = combos[key]
    renamed = set()
    for (name, rate, timing), trt in combos.items():
        ct.treatments.extend(treatment_rows(ct, trt, name, rate, timing, renamed))
    for n in sorted(renamed):
        ct.note(f"product name {n} (schema/aliases.csv)")
    ct.note("treatment numbers assigned by the adapter, in order of appearance (the source has none)")

    # Plots: number them where the source has none.
    seen: Counter[str] = Counter()
    made = 0
    for r in rows:
        pid = plot_id(r.get("plot"))
        if pid is None or seen[pid]:
            base = f"R{r.get('rep')}-T{r['_trt']}"
            k = sum(1 for x in rows if x.get("_plot", "").startswith(base))
            pid = base + ("" if k == 0 else chr(ord("a") + k))
            made += 1
        seen[pid] += 1
        r["_plot"] = pid
        plot: Row = {
            "plot": pid,
            "rep": int(r["rep"]) if r.get("rep") is not None else None,
            "trt": r["_trt"],
        }
        if single(rows, "hybrid")[1]:
            plot["hybrid_variety"] = r.get("hybrid")
        if remarks_vary and r.get("remarks"):
            plot["notes"] = str(r["remarks"])
        ct.plots.append(plot)
    if made:
        ct.note(f"{made} plots had no plot number (or a repeated one): numbered R<rep>-T<trt>")

    # Harvests and ratings.
    foliar, ear, myco = [], [], []
    unnamed: list[float | None] = []
    for r in rows:
        y = r.get("yield")
        h_date = as_date(r.get("harvest_date"))
        if y is not None or h_date is not None:
            ct.harvests.append(
                {"plot": r["_plot"], "harvest": 1, "harvest_date": h_date, "yield_bu_a": num(y)}
            )
        for d_key, s_key in (("disease1", "severity1"), ("disease2", "severity2")):
            name, sev = disease_name(r.get(d_key)), num(r.get(s_key))
            if name is None and sev is None:
                continue
            if name is None:
                unnamed.append(sev)
                ct.extras.append(
                    {
                        "source_row": r["_row"],
                        "plot": r["_plot"],
                        "column": s_key.replace("severity", "disease severity "),
                        "value": str(sev),
                    }
                )
                continue
            if name in EAR_ROTS:
                ear.append({"plot": r["_plot"], EAR_ROTS[name]: sev})
            elif any(f["plot"] == r["_plot"] and f["disease"] == name for f in foliar):
                ct.note(
                    f"plot {r['_plot']}: {name} recorded twice; the second severity ({sev}) dropped",
                    "corrected",
                )
            else:
                foliar.append({"plot": r["_plot"], "disease": name, "whole_plot": sev})
        tox = (clean_value(r.get("mycotoxin")) or "").lower()
        if tox and r.get("mycotoxin_ppm") is not None:
            if tox in MYCOTOXINS:
                myco.append({"plot": r["_plot"], MYCOTOXINS[tox]: num(r["mycotoxin_ppm"])})
            else:
                ct.extras.append(
                    {
                        "source_row": r["_row"],
                        "plot": r["_plot"],
                        "column": f"mycotoxin {tox}",
                        "value": r["mycotoxin_ppm"],
                    }
                )
    if unnamed:
        ct.note(
            f"{len(unnamed)} severities without a disease name (values {sorted(set(unnamed), key=str)[:5]}): kept in Source extras, not as ratings"
        )
    if foliar:
        ct.ratings["Foliar disease"] = foliar
        ct.note(
            "severities as plot-level values (Whole plot): the source gives no leaf position or rating date"
        )
    rate_scale(ct)  # class scores to % (DI51), before the 0s for diseases not recorded (DI50)
    zero_unrated(ct)
    if ear:
        ct.ratings["Ear rot"] = ear
        ct.note("ear rot recorded as a 'foliar disease' in the source: moved to Ear rot")
    if myco:
        ct.ratings["Mycotoxins"] = myco
    unknown = sorted({f["disease"] for f in foliar} - set(system_spec(SYSTEM).lists["corn_foliar_disease"]))
    if unknown:
        ct.note(f"disease names not in the list, kept as written: {unknown}")
    for i, col, v in extras:
        ct.extras.append({"source_row": i, "column": col, "value": str(v)})
    return ct


def num(v: Any) -> float | None:
    v = clean_value(v)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def treatment_rows(
    ct: CleanTrial, trt: int, name: Any, rate: Any, timing: Any, renamed: set[str]
) -> list[Row]:
    if name == "Nontreated":
        return [{"trt": trt, "trt_label": "Nontreated", "product": "Nontreated"}]
    label = " ".join(str(x) for x in (name, rate, timing) if x is not None)
    apps, change = treatment(str(name))
    if change:
        renamed.add(change)
    times = parse_timing(timing)
    rates = parse_rates(rate)
    repeated = False
    if apps == [[GENERIC_PREMIX]] and rates and len(rates) == 2:
        apps = [list(GENERIC_PARTS)]
        ct.note(f"trt {trt} ({label}): two rates: the generics tank-mixed, not a premix", "corrected")
    if len(times) > len(apps) and len(apps) == 1:
        apps = apps * len(times)  # the same product at each timing
        repeated = True
    elif len(times) == 1 and len(apps) > 1:
        ct.note(
            f"trt {trt} ({label}): one timing for {len(apps)} applications: treated as a tank mix",
            "corrected",
        )
        apps = [[p for a in apps for p in a]]
    if times and len(times) != len(apps):
        ct.note(f"trt {trt} ({label}): {len(times)} timings for {len(apps)} applications: stages left blank")
        times = []
    flat = [(i, p) for i, a in enumerate(apps) for p in a]
    if rates is None or (rates and len(rates) not in (len(flat), 1)):
        ct.note(f"trt {trt} ({label}): rate '{rate}' does not match the products: left blank (see Notes)")
        rates_for = {}
    elif len(rates) == 1 and len(flat) > 1 and repeated:
        rates_for = dict.fromkeys(range(len(flat)), rates[0])  # one product, the same rate at each timing
    elif len(rates) == 1 and len(flat) > 1:
        ct.note(f"trt {trt} ({label}): one rate for {len(flat)} products: left blank (see Notes)")
        rates_for = {}
    else:
        rates_for = dict(enumerate(rates))
    out = []
    for k, (i, product) in enumerate(flat):
        stage, method, raw = times[i] if times else (None, None, None)
        r, unit = rates_for.get(k, (None, None))
        if r is not None and unit is None:
            # The column is in fl oz/ac; adjuvants are usually rated by volume of spray, so theirs stays unknown.
            unit = None if products().get(product, {}).get("type") == "adjuvant" else "fl oz/A"
        row: Row = {
            "trt": trt,
            "trt_label": label,
            "application": i + 1,
            "product": product,
            "rate": r,
            "rate_unit": unit,
            "growth_stage": stage,
            "method": method,
        }
        if raw and stage is None:
            row["notes"] = f"timing as written: {raw}"
        if not rates_for and rate is not None and k == 0:
            row["notes"] = "; ".join(x for x in (row.get("notes"), f"rate as written: {rate}") if x)
        out.append(row)
    return out


def legacy_site(legacy_id: str) -> str:
    """'2020_MI_Tarspot1' → 'Tarspot1': the part after year and state, for trials without a county."""
    return legacy_id.split("_", 2)[-1]


def trial_ids(trials: list[CleanTrial]) -> None:
    """<year>_<state>_<county>, with _2, _3 … where several trials share one."""
    base = {
        id(
            t
        ): f"{t.trial['year']}_{t.trial['state']}_{slug(t.trial.get('county') or legacy_site(t.trial['legacy_id']))}"
        for t in trials
    }
    counts = Counter(base.values())
    seen: Counter[str] = Counter()
    for t in sorted(trials, key=lambda t: t.trial["legacy_id"]):
        b = base[id(t)]
        seen[b] += 1
        t.trial["trial_id"] = b if counts[b] == 1 or seen[b] == 1 else f"{b}_{seen[b]}"


def main(argv: list[str]) -> int:
    force = "--force" in argv
    trials = []
    for path in SOURCES:
        if path.name in SKIP:
            print(f"skip {path.name}: {SKIP[path.name]}")
            continue
        trials.append(convert(path))
    trial_ids(trials)
    totals = Counter()
    for t in trials:
        out = OUT / f"{t.trial['trial_id']}.xlsx"
        if out.exists() and not force:
            totals["exists"] += 1
            continue
        write(t, out)
        issues = validate(out)
        errors = [i for i in issues if i.level == "error"]
        totals["written"] += 1
        totals["with errors"] += bool(errors)
        if errors:
            print(f"{out.name} ({t.trial['legacy_id']}): {len(errors)} errors")
            for i in errors[:5]:
                print(f"  {i}")
    print(f"corn_upload: {dict(totals)}")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
