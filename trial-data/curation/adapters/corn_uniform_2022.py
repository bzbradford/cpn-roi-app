"""Corn 2022 uniform fungicide trials from the coordinator's compiled workbook → data template.

    uv run python -m curation.adapters.corn_uniform_2022 [--force]

Source: data/corn-foliar/raw/coordinator/2022_uniform-trials_plots.xlsx. One sheet per state as each
cooperator sent it (Iowa holds six trials, Ontario two), the protocol's treatment codes ('Trt List and
Codes': five products at two timings, untreated checks 1 and 7) and '22_Compiled', the coordinator's
restacking of the state sheets. The state sheets are converted: they carry what the compiled sheet
dropped (rating dates, leaf position, moisture and test weight, notes); the compiled sheet is a
cross-check (checks/corn_uniform_2022_parity.py).

What the conversion does, recorded in each file's Provenance sheet:
- trial IDs <year>_<state>_<county>, mapped to the legacy analysis IDs (22_IA_1 …) by TRIALS (DI5);
- treatments: the cooperator's treatment codes; product names through schema/aliases.csv; rates in
  fl oz/A; timings as recorded (the legacy analysis relabelled them V10 and R1);
- severities to the Foliar disease sheet as 'Whole plot (%)' unless the sheet names the leaf; dated
  where the sheet dates them; 'Total foliar disease severity' as disease 'total foliar';
- the 'Fungicide class' column is not kept (the product list carries FRAC groups);
- per-sheet fixes in FIXES, each noted where it applies.

After the conversion, every adapter of a foliar system: class-scale severities to % (`common.rate_scale`,
DI51), then diseases not recorded at a rating as 0 (`common.zero_unrated`, DI50).
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from typing import Any

from openpyxl import load_workbook

from curation.adapters.common import (
    DATA,
    CleanTrial,
    Row,
    as_date,
    clean_value,
    collected,
    rate_scale,
    write,
    zero_unrated,
)
from curation.adapters.corn_upload import disease_name, num, plot_id, treatment_rows
from curation.schema import system_spec
from curation.validate import validate

TOOL = "adapters/corn_uniform_2022.py"
SYSTEM = "corn-foliar"
SOURCE = DATA / "corn-foliar/raw/coordinator/2022_uniform-trials_plots.xlsx"
OUT = DATA / "corn-foliar/clean"
YEAR = 2022

# (sheet, county as written, trial ID, legacy analysis ID, county corrected). The legacy IDs follow from
# matching each trial's untreated-check mean and plot count to the legacy fit input (DI5).
TRIALS = [
    ("AL-2022", "Baldwin", "2022_AL_Baldwin", "22_AL_1", None),
    ("AR_2022", "Jefferson", "2022_AR_Jefferson", "22_AR_1", None),
    ("IA_2022", "Boone-1", "2022_IA_Boone_2", "22_IA_0", "Boone"),
    ("IA_2022", "Boone", "2022_IA_Boone_3", "22_IA_1", None),
    ("IA_2022", "Floyd", "2022_IA_Floyd", "22_IA_2", None),
    ("IA_2022", "O'Brien", "2022_IA_OBrien", "22_IA_3", None),
    ("IA_2022", "Washington", "2022_IA_Washington", "22_IA_4", None),
    ("IA_2022", "Hancock", "2022_IA_Hancock", "22_IA_5", None),
    ("IN_2020", "Tippacanoe", "2022_IN_Tippecanoe", "22_IN_1", "Tippecanoe"),
    ("KS-2022", "Shawnee", "2022_KS_Shawnee", "22_KS_1", None),
    ("KY-2022", "Caldwell", "2022_KY_Caldwell", "22_KY_1", None),
    ("LA_2022", "Franklin", "2022_LA_Franklin_2", "22_LA_1", None),
    ("MI_2022", "Ingham", "2022_MI_Ingham_2", "22_MI_1", None),
    ("MS-2022", "Washington", "2022_MS_Washington", "22_MS_1", None),
    ("ND_2022", "Cass", "2022_ND_Cass", "22_ND_1", None),
    ("NE_2022", "Clay", "2022_NE_Clay", "22_NE_1", None),
    ("ON_2022", "Chatham-Kent-1", "2022_ON_Chatham-Kent", "22_ON_1", "Chatham-Kent"),
    ("ON_2022", "Chatham-Kent-2", "2022_ON_Chatham-Kent_2", "22_ON_2", "Chatham-Kent"),
    ("TN-2022", "Gibson", "2022_TN_Gibson", "22_TN_1", None),
    ("VA_2022", "Nottoway", "2022_VA_Nottoway", "22_VA_1", None),
    ("VA2_2022", "Suffolk", "2022_VA_Suffolk", "22_VA_2", None),
]

# The protocol's rates (fl oz/A), as every site but Ontario recorded them.
PROTOCOL_RATES = {"Headline AMP": 10, "Veltyma": 7, "Trivapro": 13.7, "Delaro Complete": 8, "Lucento": 5}

MISSING = {"…", "???"}

# Sheets where each timing was its own experiment: own check, own plot numbers 101–606.
TWO_EXPERIMENTS = {"VA_2022", "VA2_2022"}
YES_NO = {"yes": "Yes", "y": "Yes", "no": "No", "n": "No"}


def header_key(h: Any) -> tuple[str, date | None] | None:
    """A state sheet's column header → (our key, rating date if the header dates it)."""
    if isinstance(h, datetime):
        return "sev1", h.date()  # Tennessee: dated primary severities
    if h is None:
        return None
    text = str(h).strip().lower()
    m = re.search(r"rating (\d+/\d+/\d+)", text)
    when = datetime.strptime(m[1], "%m/%d/%y").date() if m else None
    for prefix, key in (
        ("year", "year"),
        ("state", "state"),
        ("county", "county"),
        ("plot", "plot"),
        ("rep", "rep"),
        ("treatment code", "code"),
        ("trt", "code"),
        ("rate", "rate"),
        ("application timing", "timing"),
        ("primary foliar disease severity", "sev1"),
        ("primary disease severity", "sev1"),
        ("primary foliar disease", "dis1"),
        ("secondary disease severity", "sev2"),
        ("secondary foliar disease", "dis2"),
        ("tertiary disease severity", "sev3"),
        ("tertiay disease severity", "sev3"),
        ("tertiary foliar disease", "dis3"),
        ("total foliar disease severity", "total"),
        ("yield", "yield"),
        ("hybrid", "hybrid"),
        ("planting", "planting_date"),
        ("harvest date", "harvest_date"),
        ("inoculated", "inoculated"),
        ("irrigated", "irrigated"),
        ("misc", "misc"),
        ("note", "note"),
    ):
        if text == prefix or (prefix not in ("plot", "rep", "year") and text.startswith(prefix)):
            return key, when
    if text.startswith("fung") and "class" in text:
        return "class", None
    if text.startswith("fung"):  # 'Fungicide', 'Fungcide'
        return "fungicide", None
    if disease_name(text) in system_spec(SYSTEM).lists["corn_foliar_disease"]:
        return f"named:{disease_name(text)}", None  # Louisiana: a column per further disease
    return None


def value(v: Any) -> Any:
    v = clean_value(v)
    return None if isinstance(v, str) and v in MISSING else v


def read_sheet(ws: Any) -> tuple[list[Row], list[tuple[int, str, Any]]]:
    """Rows as dicts: our keys, plus 'sevs': [(disease as written, date, leaf column, value, note)]."""
    raw = list(ws.iter_rows(values_only=True))
    if ws.title == "AL-2022":
        return read_alabama(raw)
    header = raw[0]
    keys = [header_key(h) for h in header]
    rows, extras = [], []
    for i, values in enumerate(raw[1:], start=2):
        if all(value(v) is None for v in values):
            continue
        row: Row = {"_row": i, "sevs": []}
        sevs: dict[str, list[tuple[date | None, Any]]] = defaultdict(list)
        for k, h, v in zip(keys, header, values, strict=False):
            v = value(v)
            if v is None:
                continue
            if k is None:
                extras.append((i, str(h or "(no header)").strip(), v))
            elif k[0].startswith(("sev", "total", "named:")):
                sevs[k[0]].append((k[1], v))
            else:
                row[k[0]] = v
        if row.get("code") is None and row.get("fungicide") is None:
            # cells below the data (Kansas: 12 yields; Mississippi: a note): kept verbatim
            extras.extend(
                (i, str(h or "(no header)").strip(), v)
                for h, v in zip(header, values, strict=False)
                if value(v) is not None
            )
            continue
        for slot in ("1", "2", "3"):
            for when, v in sevs.get(f"sev{slot}", []):
                row["sevs"].append((row.get(f"dis{slot}"), when, "whole_plot", v, None))
        for k, vs in sevs.items():
            if k.startswith("named:"):
                row["sevs"].extend((k.removeprefix("named:"), None, "whole_plot", v, None) for _, v in vs)
        row["sevs"].extend(("total foliar", None, "whole_plot", v, None) for _, v in sevs.get("total", []))
        rows.append(row)
    return rows, extras


def read_alabama(raw: list[tuple[Any, ...]]) -> tuple[list[Row], list[tuple[int, str, Any]]]:
    """Alabama's own layout: four header rows, no rep column, ear-leaf ratings on three dates as a
    score and a percentage, plot weight, moisture, test weight."""
    rows, extras = [], []
    for i, v in enumerate(raw[4:], start=5):
        if value(v[0]) is None:
            continue
        plot = int(v[3])
        rows.append(
            {
                "_row": i,
                "year": v[0],
                "state": v[1],
                "county": v[2],
                "plot": plot,
                "rep": plot // 100,
                "code": v[4],
                "fungicide": v[5],
                "rate": value(v[6]),
                "timing": value(v[8]),
                "hybrid": v[22],
                "planting_date": v[23],
                "inoculated": v[24],
                "irrigated": v[25],
                "harvest_date": v[26],
                "yield": v[21],
                "moisture": v[18],
                "test_weight": v[20],
                "sevs": [
                    ("southern rust", date(2022, 7, 6), "ear", v[12], None),
                    ("southern rust", date(2022, 7, 15), "ear", v[14], None),
                    (
                        "total foliar",
                        date(2022, 7, 22),
                        "ear",
                        v[16],
                        "southern rust + southern corn leaf blight",
                    ),
                ],
            }
        )
        for col, label in (
            (11, "ear leaf southern rust score 2022-07-06"),
            (13, "ear leaf southern rust score 2022-07-15"),
            (15, "ear leaf total disease score 2022-07-22"),
            (17, "plot wt."),
            (19, "adj"),
        ):
            extras.append((i, label, v[col]))
    return rows, extras


def protocol(wb: Any) -> dict[int, tuple[str, str | None]]:
    """The protocol's code → (product, timing)."""
    out = {}
    for r in wb["Trt List and Codes"].iter_rows(min_row=2, values_only=True):
        if isinstance(r[0], int | float):
            out[int(r[0])] = (r[1], value(r[4]))
    return out


def yes_no(v: Any) -> tuple[str | None, str | None]:
    """'Y' → 'Yes'; 'Yes (GLS only)' → ('Yes', 'GLS only')."""
    if v is None:
        return None, None
    m = re.match(r"^\s*(\w+)\s*(?:\((.*)\))?\s*$", str(v))
    return (YES_NO.get(m[1].lower()), m[2]) if m else (None, None)


def single(rows: list[Row], key: str) -> Any:
    values = {r.get(key) for r in rows} - {None}
    return next(iter(values)) if len(values) == 1 else None


def fmt(v: Any) -> Any:
    return int(v) if isinstance(v, float) and v.is_integer() else v


def convert(
    sheet: str, rows: list[Row], extras: list[tuple[int, str, Any]], spec: tuple, codes: dict
) -> CleanTrial:
    _, county_raw, trial_id, legacy_id, county_fixed = spec
    reps = {int(r["rep"]) for r in rows if r.get("rep") is not None}
    trial: Row = {
        "trial_id": trial_id,
        "year": YEAR,
        "state": single(rows, "state"),
        "county": county_fixed or county_raw,
        "legacy_id": legacy_id,
        "trial_type": "uniform",
        "reps": max(reps) if reps else None,
        "planting_date": as_date(single(rows, "planting_date")),
        "hybrid_variety": single(rows, "hybrid"),
    }
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, SOURCE, TOOL)
    ct.note(
        f"sheet '{sheet}', county '{county_raw}'; the compiled sheet calls it '22-{trial['state']}-{county_raw}'"
    )
    if county_fixed and county_fixed != county_raw.split("-")[0]:
        ct.note(f"county '{county_raw}' corrected to '{county_fixed}'", "corrected")
    notes: list[str] = []

    for key in ("irrigated", "inoculated"):
        answer, detail = yes_no(single(rows, key))
        trial[key] = answer
        if detail:
            trial["inoculum"] = detail
            ct.note(f"{key} '{single(rows, key)}': '{answer}', with the rest as inoculum")
    for key in ("misc", "note"):
        texts = Counter(r[key] for r in rows if r.get(key))
        for text, n in texts.items():
            if m := re.match(r"previous crop was (\w+)", text):
                trial["previous_crop"] = m[1]
            elif text == "Please see note at bottom":
                pass
            elif n == len(rows) or (n == 1 and rows[0].get(key) == text):
                notes.append(text.strip())  # the whole trial, or written once on the first row
            else:
                for r in rows:
                    if r.get(key) == text:
                        r["_plot_note"] = text.strip()
    if any("no foliar diseases detected" in str(r.get("dis1", "")).lower() for r in rows):
        notes.append("No foliar diseases detected in the trial (cooperator's note)")
        for r in rows:
            r.pop("dis1", None)

    # Treatments: the cooperator's codes.
    fix_codes(ct, rows, codes)
    if sheet == "AL-2022":
        ct.note("rep read from the plot number's hundreds digit (the sheet has no rep column)")
    by_code: dict[int, set[tuple[Any, Any, Any]]] = defaultdict(set)
    for r in rows:
        by_code[int(r["code"])].add((r["fungicide"], fmt(r.get("rate")), r.get("timing")))
    renamed: set[str] = set()
    for code in sorted(by_code):
        combos = by_code[code]
        assert len(combos) == 1, f"{trial_id}: code {code} names {combos}"
        name, rate, timing = next(iter(combos))
        rate, timing = fix_treatment(ct, code, name, rate, timing)
        ct.treatments.extend(treatment_rows(ct, code, name, rate, timing, renamed))
    for n in sorted(renamed):
        ct.note(f"product name {n} (schema/aliases.csv)")
    for t in ct.treatments:
        if t.get("product") in PROTOCOL_RATES and t.get("rate") is None:
            t["rate"], t["rate_unit"] = PROTOCOL_RATES[t["product"]], "fl oz/A"
            t["notes"] = "rate from the protocol: the sheet's rate column gives the FRAC groups"

    # Plots.
    seen: Counter[str] = Counter()
    halves = sheet in TWO_EXPERIMENTS
    if halves:
        ct.note(
            "the V12 and VT treatments are two experiments, each with its own untreated check (1 and 7) "
            "and plots numbered 101–606: plot IDs prefixed V12- or VT-, and the Experiment column set"
        )
        notes.append(
            "Run as two experiments, one per timing (V12: treatments 1–6; VT: 7–12), each with its own "
            "untreated check and plot numbering (question C13)"
        )
    for r in rows:
        base = plot_id(r.get("plot")) or f"R{fmt(r.get('rep'))}-T{fmt(r['code'])}"
        if halves:
            base = f"{'V12' if int(r['code']) <= 6 else 'VT'}-{base}"
        pid = base if not seen[base] else f"{base}{chr(ord('a') + seen[base])}"
        seen[base] += 1
        r["_plot"] = pid
        plot: Row = {"plot": pid, "rep": int(r["rep"]), "trt": int(r["code"])}
        if halves:
            plot["experiment"] = "V12" if int(r["code"]) <= 6 else "VT"
        if r.get("_plot_note"):
            plot["notes"] = r["_plot_note"]
        ct.plots.append(plot)
    if missing := sum(1 for r in rows if plot_id(r.get("plot")) is None):
        ct.note(f"{missing} plots had no plot number: numbered R<rep>-T<trt>")
    if repeated := [p["plot"] for p in ct.plots if re.search(r"\d[b-z]$", p["plot"])]:
        ct.note(
            f"plot numbers given to two plots: the second of each is {', '.join(repeated)}",
            "corrected",
        )
        notes.append(f"{len(repeated)} plot numbers given to two plots in the source (question C14)")

    # Harvests and ratings.
    foliar: list[Row] = []
    known = set(system_spec(SYSTEM).lists["corn_foliar_disease"])
    unlisted: Counter[str | None] = Counter()
    for r in rows:
        harvest: Row = {
            "plot": r["_plot"],
            "harvest": 1,
            "harvest_date": as_date(r.get("harvest_date")),
            "yield_bu_a": num(r.get("yield")),
        }
        if r.get("moisture") is not None:
            harvest["moisture_pct"] = num(r["moisture"])
            harvest["test_weight_lb_bu"] = num(r.get("test_weight"))
        ct.harvests.append(harvest)
        for disease, when, leaf, v, note in r["sevs"]:
            name, sev = disease_name(disease), num(v)
            if sev is None:
                continue
            if name not in known:
                # no disease named, or one not in the list (Suffolk's 'Phomopsis sp.'): kept verbatim
                unlisted[name] += 1
                ct.extras.append(
                    {
                        "source_row": r["_row"],
                        "plot": r["_plot"],
                        "column": f"{disease or 'no disease named'} severity{f' {when}' if when else ''}",
                        "value": str(v),
                    }
                )
                continue
            existing = next(
                (
                    f
                    for f in foliar
                    if f["plot"] == r["_plot"]
                    and f["disease"] == name
                    and f.get("date") == when
                    and leaf not in f
                ),
                None,
            )
            if existing:
                existing[leaf] = sev
            else:
                foliar.append({"plot": r["_plot"], "date": when, "disease": name, leaf: sev, "notes": note})
    for name, n in unlisted.items():
        what = f"disease '{name}', not in the list" if name else "no disease named"
        ct.note(f"{n} severities with {what}: kept in Source extras, not as ratings")
    if foliar:
        ct.ratings["Foliar disease"] = [{k: v for k, v in f.items() if v is not None} for f in foliar]
        dated = any(f.get("date") for f in foliar)
        ct.note(
            "severities with the dates the sheet gives them; undated ones (incl. the total) have no rating date"
            if dated
            else "severities as plot-level values (Whole plot): the sheet gives no leaf position or rating date"
        )
    rate_scale(ct)  # class scores to % (DI51), before the 0s for diseases not recorded (DI50)
    zero_unrated(ct)
    for i, col, v in extras:
        ct.extras.append({"source_row": i, "column": col, "value": str(v)})
    stray = [x for x in extras if x[0] > max(r["_row"] for r in rows)]
    if stray:
        ct.note(f"{len(stray)} cells below the data, not plots: kept in Source extras")
    if sheet == "MS-2022":
        notes.append(
            "The cooperator added Tilt (propiconazole) 4 fl oz/A as treatments 7 and 14, an inexpensive "
            "standard beside the newer products (their note below the data, in Source extras)"
        )
    trial["notes"] = "; ".join(notes) or None
    return ct


def fix_codes(ct: CleanTrial, rows: list[Row], codes: dict[int, tuple[str, str | None]]) -> None:
    """Suffolk, VA lists codes 1–6 twice: the second time for the VT half of the protocol (codes 7–12)."""
    seen: set[tuple[int, int]] = set()
    moved = 0
    for r in rows:
        key = (int(r["code"]), int(r["rep"]))
        if key in seen:
            new = key[0] + 6
            assert codes[new][1] == (r.get("timing") or codes[new][1]), (r, codes[new])
            r["code"] = new
            moved += 1
        seen.add((int(r["code"]), int(r["rep"])))
    if moved:
        ct.note(
            f"{moved} plots repeat a treatment code within a rep: the second set (VT and its check) "
            "renumbered 7–12 as in the protocol",
            "corrected",
        )


def fix_treatment(ct: CleanTrial, code: int, name: Any, rate: Any, timing: Any) -> tuple[Any, Any]:
    if isinstance(rate, str) and re.fullmatch(r"[\d+]+", rate):
        rate = None  # Ontario: the FRAC groups in the rate column (filled from the protocol below)
    if name == "Tilt" and timing is None:
        ct.note(f"trt {code} (Tilt): no timing recorded; trt 14 is Tilt at R1, so this is probably V12")
    return rate, timing


def main(argv: list[str]) -> int:
    force = "--force" in argv
    wb = load_workbook(SOURCE, data_only=True, read_only=True)
    codes = protocol(wb)
    sheets = {s: read_sheet(wb[s]) for s in dict.fromkeys(t[0] for t in TRIALS)}
    totals: Counter[str] = Counter()
    for spec in TRIALS:
        sheet, county = spec[0], spec[1]
        rows_all, extras_all = sheets[sheet]
        rows = [r for r in rows_all if r.get("county") == county]
        multi = len({r.get("county") for r in rows_all}) > 1
        if multi:
            span = (min(r["_row"] for r in rows), max(r["_row"] for r in rows))
            extras = [x for x in extras_all if span[0] <= x[0] <= span[1]]
        else:
            extras = extras_all
        ct = convert(sheet, rows, extras, spec, codes)
        out = OUT / f"{ct.trial['trial_id']}.xlsx"
        if out.exists() and not force:
            totals["exists"] += 1
            continue
        if out.exists():
            other = load_workbook(out, read_only=True)
            legacy = next(
                (r[1] for r in other["Trial"].iter_rows(values_only=True) if r[0] == "Legacy trial ID"), None
            )
            assert legacy == ct.trial["legacy_id"], f"{out.name} belongs to {legacy}"
        write(ct, out)
        errors = [i for i in validate(out) if i.level == "error"]
        totals["written"] += 1
        totals["with errors"] += bool(errors)
        if errors:
            print(f"{out.name}: {len(errors)} errors")
            for i in errors[:5]:
                print(f"  {i}")
    print(f"corn_uniform_2022: {dict(totals)}")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
