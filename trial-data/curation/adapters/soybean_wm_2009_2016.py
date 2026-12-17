"""Soybean white mold trials 2009–2016 (IL, IA, MI, WI) from the compiled dataset → data template.

    uv run python -m curation.adapters.soybean_wm_2009_2016 [--force]

Source: data/soybean-white-mold/raw/2009-2016/2009-2016_full-dataset.xlsx (brought by the maintainer
2026-12-16, unchecked). Its sheets:

- 'All Data': one row per plot of 26 trials (2,180 plots): year, location, the trial's name and number, rep,
  plot, treatment number, the cross-trial treatment code (a lookup into 'Treatment Master List'), the analyst's
  class, active-ingredient and timing codes (lookups of that code), white mold incidence, severity (0-3) and
  index (DSI), yield (bu/A) and the same in kg/ha (a formula of it). Only the recorded columns are kept; the
  codes and kg/ha are formulas of them (the cross-trial code is kept per plot in Source extras).
- 'Treatment Master List': each trial's treatments, a row per product (name, rate, unit, timing): the
  treatments' source here.
- 'Illinois', 'Iowa', 'Michigan', 'Wisconsin': the treatment lists the master list was compiled from (not for
  2013–2014 IL), some with adjuvants, application dates and notes. Compared with the master list treatment by
  treatment (2026-12-16, a scratch script: rate numbers, timings, product names): the same, but for WI 16227
  treatment 7 (below) and extra untreated checks only the master list names (2016 IA Manilla 10 and 19, 14208
  33–40), whose plots exist. Michigan's application dates are taken from them.
- 'ABC Master Lists': the analyst's coding of products, active ingredients and timings. Not data.

The white mold columns do not mean the same thing in every trial (DI53). Each trial's reading, from the
columns' internal consistency (severity on diseased plants is ≥ 1 where incidence > 0; a whole-plot mean is
≤ 3 × incidence; the index is incidence × severity / 3) and from the original analyst's corrected version
(raw/2009-2016/2009-2016_primary-anova_analysed.xlsx), is in `TRIALS`; the codes are explained at `RATINGS`.

Other corrections, each recorded in the trial's Provenance sheet (DI53):
- 2013 IL: three check plots entered one rep low (plot 216 as rep 1 …): the rep from the plot number.
- Plot numbers entered twice in a rep (13WI1 219, 15WI1 315, 15WI3 206, each with another number missing
  from that rep): both plots keep their number with the treatment appended ('219-T6').
- 2013 WI DS9_MANA: the yields are a generated series (each treatment's value the same in every rep, rising
  by treatment number from 8.7 to 123.9 bu/A): the analysed workbook's yields instead.
- 2015 IA Manilla: the untreated check's four plots (yield and incidence) are a copy of 2015 IA ADAMA's:
  left blank, the values kept in Source extras.
- 2014 IA: a 65th plot without a treatment number: kept in Source extras, not as a plot.
- WI 16227 treatment 7: the master list's 'Cadet 0.9 pt/a' is not a Cadet rate (label 0.4–0.9 fl oz/A); the
  Wisconsin sheet's 'Ultra Blazer 0.75 pt/a' is used.
- 2015 IA Nashua treatment 11: Trivapro was a co-pack in 2015 (Trivapro A, 4.1 fl oz, and Trivapro B, 10.5);
  the master list split it into 'Trivapro' and 'Quilt Xcel + Solatenol': one product, 14.6 fl oz/A.
- Units: ounces of a dry product (Endura) written fl oz, or of a liquid one (Cobra, Priaxor, Domark, Vida)
  written oz, are read in the product's unit; Proline in g ai/a is converted at 480 g/L; 1 gal/100 gal of
  COC is 1% v/v. 'Topsin' in fl oz is Topsin 4.5 FL; 'Stratego' at 4–4.65 fl oz/A is Stratego YLD.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date
from typing import Any

from openpyxl import load_workbook

from curation.adapters.common import (
    DATA,
    CleanTrial,
    Row,
    as_date,
    checksum,
    clean_value,
    collected,
    is_liquid,
    treatment,
    write,
)
from curation.schema import products, system_spec
from curation.validate import validate

TOOL = "adapters/soybean_wm_2009_2016.py"
SYSTEM = "soybean-white-mold"
RAW = DATA / "soybean-white-mold/raw/2009-2016"
SOURCE = RAW / "2009-2016_full-dataset.xlsx"
ANALYSED = RAW / "2009-2016_primary-anova_analysed.xlsx"
OUT = DATA / "soybean-white-mold/clean"

# How each trial's white mold columns are read (DI53). I, S, D: the source's Incidence (%), Severity (0-3)
# and DSI (0-100).
RATINGS = {
    "recorded": "incidence, severity (on diseased plants) and index as recorded; they agree (D = I × S / 3)",
    "whole-plot": "severity is the mean class over all plants (S < 1 where I > 0 on some plots), and the index "
    "was computed as I × S / 3, counting incidence twice: index corrected to S × 100 / 3, severity on diseased "
    "plants S / (I / 100); where S > 3 × I / 100 (impossible for a whole-plot mean) the severity is left blank",
    "swapped": "the incidence and severity columns are swapped (incidence ≤ 3, severity up to 72.5, "
    "D = I × S / 3): read the other way round",
    "fraction": "incidence recorded as a fraction (≤ 1): × 100. The index is not I × S / 3 (it is lower on 98 "
    "of 105 plots, by a factor down to 0.24): the three summaries were not computed from the same numbers; "
    "all kept as recorded (question S15)",
    "scale-1-4": "severity on a 1–4 scale (1 on every plot without disease; D = I × (S − 1) / 3 on every plot): "
    "severity − 1",
    "incidence": "incidence only (no severity or index)",
    "count": "incidence only; the 'DSI' column holds whole numbers of diseased plants (incidence = count / "
    "2.574, so not an index): kept in Source extras",
    "plot-incidence": "incidence counted over the plot's whole stand (exact fractions of 100–270 plants), "
    "severity the mean class of a 30-plant sample (index S × 100 / 3, multiples of 1.11 = 1/90): incidence "
    "and index as recorded, but they come from different plants, so the severity on diseased plants can't be "
    "derived and the sample's mean class is kept in Source extras (question S15)",
    "withheld": "two incompatible versions (this dataset's severity column repeats the index, and its "
    "diseased plots are not the analysed version's): no ratings, the values kept in Source extras "
    "(question S15)",
}


@dataclass(frozen=True)
class T:
    key: str  # the block in 'Treatment Master List'
    trial_id: str
    ratings: str
    location: str | None = None
    county: str | None = None
    site: str | None = None
    inoculated: str | None = None


DEKALB = {"location": "DeKalb", "county": "DeKalb", "inoculated": "Yes"}
TRIALS = {  # by the dataset's ID (year, state and trial number)
    "09IL1": T("2009 IL Dekalb", "2009_IL_DeKalb", "whole-plot", **DEKALB),
    "10IL1": T("2010 IL Dekalb", "2010_IL_DeKalb", "whole-plot", **DEKALB),
    "11IL1": T("2011 IL Dekalb", "2011_IL_DeKalb", "whole-plot", **DEKALB),
    "13IL1": T("2013 IL Dekalb", "2013_IL_DeKalb", "recorded", **DEKALB),
    "14IL1": T("2014 IL Dekalb", "2014_IL_DeKalb", "whole-plot", **DEKALB),
    "14IA1": T("2014 IA 1", "2014_IA_unknown", "recorded"),
    "15IA1": T("2015 IA Manilla", "2015_IA_Manilla", "incidence", location="Manilla"),
    "15IA2": T("2015 IA Nashua", "2015_IA_Nashua", "incidence", location="Nashua"),
    "15IA3": T("2015 IA ADAMA", "2015_IA_ADAMA", "count"),
    "16IA1": T("2016 IA Manilla", "2016_IA_Manilla", "scale-1-4", location="Manilla"),
    "13MI1": T("2013 MI Montcalm", "2013_MI_Montcalm", "swapped", county="Montcalm", site="Montcalm"),
    "14MI1": T("2014 MI 1", "2014_MI_unknown", "fraction"),
    "15MI1": T("2015 MI 1", "2015_MI_unknown", "recorded"),
    "16MI1": T("2016 MI 1", "2016_MI_unknown", "recorded"),
    "16MI2": T("2016 MI 2", "2016_MI_unknown_2", "recorded"),
    "13WI1": T("2013 WI DS2-4", "2013_WI_DS2-4", "recorded"),
    "13WI2": T("2013 WI DS9_MANA", "2013_WI_DS9-MANA", "recorded"),
    "14WI1": T("2014 WI 14208", "2014_WI_14208", "withheld"),
    "15WI1": T("2015 WI 15208", "2015_WI_15208", "plot-incidence"),
    "15WI2": T("2015 WI 15209", "2015_WI_15209", "plot-incidence"),
    "15WI3": T("2015 WI 15226", "2015_WI_15226", "plot-incidence"),
    "15WI4": T("2015 WI 15231", "2015_WI_15231", "plot-incidence"),
    "16WI1": T("2016 WI 16224", "2016_WI_16224", "plot-incidence"),
    "16WI2": T("2016 WI 16227", "2016_WI_16227", "plot-incidence"),
    "16WI3": T("2016 WI 16229", "2016_WI_16229", "plot-incidence"),
    "16WI4": T("2016 WI 16230", "2016_WI_16230", "plot-incidence"),
}
YIELDS_FROM_ANALYSED = {"13WI2"}
# Plot numbers the dataset gets wrong: (trial, plot, trt) → (plot, why).
PLOT_FIXES = {
    ("14IL1", "101", 2): (
        "102",
        "rep 1's plots are numbered 100 + treatment (103 … 128), 101 would be treatment 1 (the uninoculated check, "
        "which has no plots), and the analysed version numbers it 102",
    ),
}
COPIED_CHECK = ("15IA1", 1, "15IA3")  # trial, treatment, the trial its values were copied from

# Treatments the master list gets wrong (DI53): (block, trt) → rows (name, rate, unit, timing), and why.
OVERRIDES: dict[tuple[str, int], tuple[list[tuple[str, Any, str, str]], str]] = {
    ("2016 WI 16227", 7): (
        [("Ultra Blazer", 0.75, "pt/a", "R1")],
        "the master list has 'Cadet 0.9 pt/a', not a Cadet rate (label 0.4–0.9 fl oz/A); the Wisconsin sheet "
        "lists Ultra Blazer 0.75 pt/a",
    ),
    ("2015 IA Nashua", 11): (
        [("Trivapro", 14.6, "fl oz/A", "R3")],
        "Trivapro was a co-pack in 2015 (Trivapro A, 4.1 fl oz/A, with Trivapro B, 10.5 fl oz/A; the Iowa "
        "sheet: 'Trivapro (Quilt Xcel + Solatenol) 10.5 + 4.1'): the master list's 'Trivapro 10.5' and "
        "'Quilt Xcel + Solatenol 4.1' read as one product at 14.6 fl oz/A",
    ),
}

CHECK_NAMES = {
    "inoculated untreated",
    "uninoculated untreated",
    "untreated control",
    "untreated",
    "untreated check",
    "utc",
    "check",
    "non-treated",
    "non-treated check",
}
UNITS = {
    "fl oz/a": "fl oz/A",
    "fl.oz.": "fl oz/A",
    "oz/a": "oz/A",
    "oz": "oz/A",
    "oz wt/a": "oz/A",
    "pt/a": "pt/A",
    "pint/a": "pt/A",
    "lb/a": "lb/A",
    "gal/a": "gal/A",
    "% v/v": "% v/v",
    "%v/v": "% v/v",
    "% (v/v)": "% v/v",
    "fl oz/cwt": "fl oz/cwt seed",
}
STAGES = {"V4 or V5": "V4/V5", "At Plant": "planting", "At-Plant": "planting", "SETRLI": "planting"}
STAGE_NOTES = {
    "V5/6": "timing as written: V5/6",
    "10 Post R1": "10 days after the first application (as written: '10 Post R1'; the Wisconsin sheet: 'Apply "
    "10 days after Cobra App')",
}
PROLINE_G_PER_FL_OZ = 480 / 33.814  # Proline 480 SC: 480 g prothioconazole per litre


# ── Reading ──


def _num(v: Any) -> float | None:
    v = clean_value(v)
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def _int(v: Any) -> int | None:
    x = _num(v)
    return None if x is None or not x.is_integer() else int(x)


def read_plots(wb: Any) -> list[Row]:
    it = wb["All Data"].iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(it)]
    out = []
    for i, values in enumerate(it, start=2):
        r = dict(zip(header, values, strict=False))
        if clean_value(r.get("ID")) is None:
            continue
        out.append({k: clean_value(v) for k, v in r.items() if k} | {"_row": i})
    return out


def read_master_list(wb: Any) -> tuple[dict[str, dict[int, list[tuple[Any, ...]]]], dict[str, list[str]]]:
    """Blocks of 'Treatment Master List': key → trt → [(name, rate, unit, timing, row)], and footnotes."""
    blocks: dict[str, dict[int, list[tuple[Any, ...]]]] = {}
    notes: dict[str, list[str]] = {}
    key = trt = None
    for i, r in enumerate(wb["Treatment Master List"].iter_rows(min_row=2, values_only=True), start=2):
        a, b, name, rate, unit, timing = (clean_value(v) for v in r[:6])
        if a not in (None, "*"):
            key, trt = str(a).strip(), None
            blocks[key], notes[key] = {}, []
        if key is None:
            continue
        if isinstance(name, str) and name.startswith("*"):
            notes[key].append(name.strip())
            continue
        if _int(b) is not None:
            trt = _int(b)
            blocks[key].setdefault(trt, [])
        if name is not None and trt is not None:
            blocks[key][trt].append((re.sub(r"\s+", " ", str(name)).strip(), rate, unit, timing, i))
    return blocks, notes


def read_mi_dates(wb: Any) -> dict[tuple[str, int, str], date]:
    """Application dates in the 'Michigan' sheet: (block key, trt, growth stage) → date."""
    out: dict[tuple[str, int, str], date] = {}
    key = None
    stage_col = date_col = None
    trt = None
    for r in wb["Michigan"].iter_rows(values_only=True):
        cells = [clean_value(v) for v in r]
        if _int(cells[0]) in range(2009, 2017) and cells[1] is not None:
            name = str(cells[1]).replace("Trial", "").strip()
            name = str(int(float(name))) if re.fullmatch(r"[\d.]+", name) else name
            key, stage_col, date_col, trt = f"{_int(cells[0])} MI {name}", None, None, None
            continue
        labels = [str(c).lower() if c is not None else "" for c in cells]
        if any("application date" in c for c in labels):
            stage_col = next(i for i, c in enumerate(labels) if "stage" in c)
            date_col = next(i for i, c in enumerate(labels) if "application date" in c)
            continue
        if key is None or date_col is None:
            continue
        if _int(cells[0]) is not None:
            trt = _int(cells[0])
        when, stage = as_date(cells[date_col]), cells[stage_col]
        if trt is not None and when is not None and stage is not None:
            out[(key, trt, str(stage).strip())] = when
    return out


def read_analysed() -> dict[tuple[str, str, int], tuple[int | None, float | None]]:
    """The analysed workbook's plots: (ID, plot, trt) → (rep, yield in bu/A)."""
    wb = load_workbook(ANALYSED, read_only=True, data_only=True)
    it = wb["All Data"].iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(it)]
    next(it)  # the SAS names
    out = {}
    for values in it:
        r = dict(zip(header, values, strict=False))
        if clean_value(r.get("ID")) is None:
            continue
        out[(r["ID"], plot_id(r), _int(r["Trt"]))] = (_int(r["Rep"]), _num(r["Yield (bu/a)"]))
    wb.close()
    return out


# ── Treatments ──


def product_of(name: str, unit: str | None, rate: float | None) -> tuple[str, str | None]:
    """(product, note) for a name as written in the master list."""
    if name == "Topsin" and unit != "lb/A":
        return "Topsin 4.5 FL", "'Topsin' dosed in fl oz/A: the liquid Topsin 4.5 FL"
    if name == "Stratego" and rate is not None and rate <= 5:
        return "Stratego YLD", f"'Stratego' at {rate:g} fl oz/A: Stratego YLD (the original Stratego is ~10)"
    apps, _ = treatment(name)
    parts = [p for a in apps for p in a]
    if len(parts) == 1 and parts[0] in products():
        return parts[0], None
    return name, None  # kept as written (validator warning)


def rate_of(product: str, rate: Any, unit: Any) -> tuple[float | None, str | None, str | None]:
    """(rate, unit, note) in the template's units."""
    value, written = _num(rate), clean_value(unit)
    if value is None:
        return None, None, None
    u = str(written).strip() if written is not None else ""
    if u.lower() == "g ai/a" and product == "Proline":
        fl = round(value / PROLINE_G_PER_FL_OZ, 2)
        return fl, "fl oz/A", f"{value:g} g ai/a, converted at 480 g/L"
    if u.upper() == "GAL/100 GAL":
        return value, "% v/v", f"{value:g} gal/100 gal as written"
    if u.lower() in ("g ai/cwt", "g ai/gal", "ppm"):
        return None, None, f"rate as written: {value:g} {u}"
    std = UNITS.get(u.lower())
    if std is None:
        return None, None, f"rate as written: {value:g} {u}"
    if std in ("fl oz/A", "oz/A"):
        liquid = is_liquid(product)
        right = None if liquid is None else ("fl oz/A" if liquid else "oz/A")
        if right and right != std:
            return value, right, f"written '{u}' ({'a liquid' if liquid else 'a dry'} product)"
    return value, std, None


def stage_of(timing: Any) -> tuple[str | None, str | None, str | None]:
    """(growth stage, method, note)."""
    t = clean_value(timing)
    if t is None:
        return None, None, None
    t = str(t).strip()
    method = "seed treatment" if t == "SETRLI" else None
    if t in STAGES:
        return STAGES[t], method, None
    if t in system_spec(SYSTEM).lists["growth_stage"]:
        return t, None, None
    return None, None, STAGE_NOTES.get(t, f"timing as written: {t}")


def treatments(
    ct: CleanTrial, key: str, block: dict[int, list[tuple[Any, ...]]], used: set[int], dates: dict
) -> None:
    for trt, items in sorted(block.items()):
        if trt not in used:
            ct.note(f"treatment {trt} ({items[0][0]}) has no plots in the dataset: not written")
            continue
        if (key, trt) in OVERRIDES:
            rows, why = OVERRIDES[(key, trt)]
            items = [(*r, None) for r in rows]
            ct.note(f"treatment {trt}: {why}", "corrected")
        else:
            why = None
        if len(items) == 1 and items[0][0].lower() in CHECK_NAMES:
            ct.treatments.append({"trt": trt, "trt_label": items[0][0], "product": "Nontreated"})
            continue
        assert not any(i[0].lower() in CHECK_NAMES for i in items), (key, trt, items)
        timings: list[Any] = []
        for i in items:
            if clean_value(i[3]) not in timings:
                timings.append(clean_value(i[3]))
        label = " fb ".join(
            " + ".join(
                f"{n} {r:g} {u}" if isinstance(r, int | float) else n
                for n, r, u, t, _ in items
                if clean_value(t) == tm
            )
            + (f" {tm}" if tm else "")
            for tm in timings
        )
        for n_app, tm in enumerate(timings, start=1):
            stage, method, stage_note = stage_of(tm)
            when = dates.get((key, trt, str(tm))) if tm else None
            for k, (name, rate, unit, _, _) in enumerate(i for i in items if clean_value(i[3]) == tm):
                product, name_note = product_of(name, UNITS.get(str(unit).strip().lower()), _num(rate))
                value, std, rate_note = rate_of(product, rate, unit)
                notes = [x for x in (stage_note if k == 0 else None, name_note, rate_note) if x]
                if why and k == 0 and n_app == 1:
                    notes.append(why)
                ct.treatments.append(
                    {
                        "trt": trt,
                        "trt_label": label,
                        "application": n_app,
                        "product": product,
                        "rate": value,
                        "rate_unit": std,
                        "growth_stage": stage,
                        "application_date": when,
                        "method": method,
                        "notes": "; ".join(notes) or None,
                    }
                )


# ── Ratings ──


def _r(x: float | None) -> float | None:
    return None if x is None else round(x, 6)


def rating(
    conv: str, i: float | None, s: float | None, d: float | None
) -> tuple[Row, list[tuple[str, Any]], str]:
    """(White mold values, (source column, value) for Source extras, flag) for one plot."""
    extras: list[tuple[str, Any]] = []
    flag = ""
    inc, sev, idx = i, s, d
    if conv == "whole-plot":
        idx = None if s is None else s * 100 / 3
        if s is None or i is None:
            sev = None
        elif i == 0:
            sev = 0.0 if s == 0 else None
            flag = "" if s == 0 else f"severity {s:g} recorded with no incidence: severity left blank"
        elif s > 3 * i / 100 + 1e-9:
            sev = None
            flag = f"whole-plot severity {s:g} is more than incidence {i:g}% allows (3 × {i / 100:g}): severity left blank"
        else:
            sev = s / (i / 100)
    elif conv == "swapped":
        inc, sev = s, i
    elif conv == "fraction":
        inc = None if i is None else i * 100
    elif conv == "scale-1-4":
        sev = None if s is None else s - 1
    elif conv == "incidence":
        sev = idx = None
    elif conv == "count":
        sev, idx = None, None
        if d is not None:
            extras.append(("DSI (0-100)", d))
    elif conv == "plot-incidence":
        sev = None
        if s is not None:
            extras.append(("Severity (0-3)", s))
    elif conv == "withheld":
        inc = sev = idx = None
        extras += [
            (c, v)
            for c, v in (("Incidence (%)", i), ("Severity (0-3)", s), ("DSI (0-100)", d))
            if v is not None
        ]
    values = {"incidence_pct": _r(inc), "severity_0_3": _r(sev), "index_0_100": _r(idx)}
    return values, extras, flag


def consistency(conv: str, rows: list[tuple[float | None, float | None, float | None]]) -> int:
    """Plots whose recorded columns do not fit the reading chosen for the trial (0 expected)."""
    bad = 0
    for i, s, d in rows:
        if None in (i, s, d):
            continue
        expect = {
            "recorded": i * s / 3,
            "whole-plot": i * s / 3,  # how the index was (mis)computed
            "swapped": i * s / 3,
            "scale-1-4": i * (s - 1) / 3,
            "plot-incidence": s * 100 / 3,
        }.get(conv)
        if expect is not None and abs(expect - d) > 0.06:
            bad += 1
    return bad


# ── A trial ──


def plot_id(r: Row) -> str | None:
    p = clean_value(r.get("Plot"))
    if p is None:
        return None
    return str(int(p)) if isinstance(p, float) and p.is_integer() else str(p).strip()


def convert(
    tid: str,
    rows: list[Row],
    block: dict[int, list[tuple[Any, ...]]],
    notes: list[str],
    dates: dict,
    analysed: dict,
    copies: dict[str, list[Row]],
) -> CleanTrial:
    spec = TRIALS[tid]
    first = rows[0]
    trial: Row = {
        "trial_id": spec.trial_id,
        "year": int(first["Year"]),
        "state": first["Loc"],
        "county": spec.county,
        "location": spec.location,
        "site": spec.site,
        "inoculated": spec.inoculated,
        "legacy_id": f"{tid} ({first['Location']}, trial '{first['Trial']}')",
        "notes": "; ".join(n.lstrip("* ") for n in notes) or None,
    }
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, SOURCE, TOOL)
    if spec.location is None and spec.county is None:
        ct.note(f"location not recorded (the dataset names the trial '{first['Trial']}'; question S13)")
    if spec.location == "DeKalb":
        ct.note("'Dekalb' in the source: the town and county of DeKalb, IL")
    if spec.inoculated:
        ct.note("inoculated: the checks are 'Inoculated Untreated'")

    # Plots: repair what the dataset gets wrong, before anything refers to them.
    keep = []
    for r in rows:
        if _int(r.get("Trt")) is None:
            for c in ("Rep", "Plot", "Trt", "Incidence (%)", "Severity (0-3)", "DSI (0-100)", "Yield (bu/a)"):
                if r.get(c) is not None:
                    ct.extras.append({"source_row": r["_row"], "column": c, "value": str(r[c])})
            ct.note(
                f"source row {r['_row']} (plot {plot_id(r)}, rep {r['Rep']}) has no treatment number: kept in Source extras, not as a plot",
                "corrected",
            )
            continue
        r["_rep"], r["_trt"] = int(r["Rep"]), int(r["Trt"])
        keep.append(r)
    rows = keep
    pids = [plot_id(r) for r in rows]
    numeric = [int(p) for p in pids if p is not None and p.isdigit()]
    rep_coded = (
        numeric
        and all(p >= 100 for p in numeric)
        and sum(int(p) // 100 == r["_rep"] for p, r in zip(pids, rows, strict=True) if p and p.isdigit())
        >= 0.9 * len(rows)
    )
    for r, p in zip(rows, pids, strict=True):
        if rep_coded and p and p.isdigit() and int(p) // 100 != r["_rep"]:
            assert analysed[(tid, p, r["_trt"])][0] == int(p) // 100, (
                tid,
                p,
                "the analysed version's rep differs",
            )
            ct.note(
                f"plot {p} (trt {r['_trt']}) entered as rep {r['_rep']}: rep {int(p) // 100}, from its plot number (the analysed version agrees)",
                "corrected",
            )
            r["_rep"] = int(p) // 100
    for k, r in enumerate(rows):
        fix = PLOT_FIXES.get((tid, pids[k], r["_trt"]))
        if fix:
            assert analysed[(tid, fix[0], r["_trt"])][0] == r["_rep"]
            ct.note(
                f"plot {pids[k]} (trt {r['_trt']}, rep {r['_rep']}) renumbered {fix[0]}: {fix[1]}",
                "corrected",
            )
            pids[k] = fix[0]
            r["Plot"] = fix[0]
    dup = Counter(p for p in pids if p is not None)
    for r, p in zip(rows, pids, strict=True):
        if p is None:
            r["_plot"] = f"R{r['_rep']}-T{r['_trt']}"
        elif dup[p] > 1:
            r["_plot"] = f"{p}-T{r['_trt']}"
        else:
            r["_plot"] = p
    if any(p is None for p in pids):
        ct.note("no plot numbers in the source: numbered R<rep>-T<trt>")
    for p, n in dup.items():
        if n > 1:
            rep = next(r["_rep"] for r in rows if plot_id(r) == p)
            in_rep = sorted(
                int(q) for r, q in zip(rows, pids, strict=True) if r["_rep"] == rep and q and q.isdigit()
            )
            missing = sorted(set(range(in_rep[0], in_rep[-1] + 1)) - set(in_rep))
            trts = [r["_trt"] for r in rows if plot_id(r) == p]
            ct.note(
                f"plot {p} entered for treatments {trts} in rep {rep} (as in the analysed version); "
                f"{'plot ' + ', '.join(map(str, missing)) + ' is missing from that rep' if missing else 'no number is missing'}: "
                f"both kept as {', '.join(f'{p}-T{t}' for t in trts)} (question S14)",
                "corrected",
            )

    used = {r["_trt"] for r in rows}
    treatments(ct, spec.key, block, used, dates)
    for t in sorted(used - set(block)):
        raise AssertionError(f"{tid}: treatment {t} has plots but is not in the master list")
    if spec.key.startswith(("2013 MI", "2015 MI", "2016 MI")):
        ct.note("application dates from the Michigan sheet")

    copied = tid == COPIED_CHECK[0]
    if copied:
        src = {(r["_rep"]): r for r in copies[COPIED_CHECK[2]] if r["_trt"] == COPIED_CHECK[1]}
        mine = [r for r in rows if r["_trt"] == COPIED_CHECK[1]]
        assert all(
            src[r["_rep"]].get("Yield (bu/a)") == r.get("Yield (bu/a)")
            and src[r["_rep"]].get("Incidence (%)") == r.get("Incidence (%)")
            for r in mine
        ), "the copied check no longer matches"
        ct.note(
            f"the untreated check's {len(mine)} plots (trt {COPIED_CHECK[1]}) repeat 2015 IA ADAMA's check plot for plot, "
            "yield and incidence to full precision: a copy, not this trial's data. Left blank, the values kept in "
            "Source extras (question S12)",
            "corrected",
        )

    conv = spec.ratings
    wm = []
    flags: Counter[str] = Counter()
    for r in rows:
        pid = r["_plot"]
        ct.plots.append({"plot": pid, "rep": r["_rep"], "trt": r["_trt"]})
        y = _num(r.get("Yield (bu/a)"))
        i, s, d = (_num(r.get(c)) for c in ("Incidence (%)", "Severity (0-3)", "DSI (0-100)"))
        if copied and r["_trt"] == COPIED_CHECK[1]:
            for c, v in (("Yield (bu/a)", y), ("Incidence (%)", i)):
                if v is not None:
                    ct.extras.append({"source_row": r["_row"], "plot": pid, "column": c, "value": str(v)})
            y = i = None
        if tid in YIELDS_FROM_ANALYSED:
            ct.extras.append(
                {"source_row": r["_row"], "plot": pid, "column": "Yield (bu/a)", "value": str(y)}
            )
            rep, y = analysed[(tid, plot_id(r), r["_trt"])]
            assert rep == r["_rep"]
        if y is not None and y < 0:
            ct.extras.append(
                {"source_row": r["_row"], "plot": pid, "column": "Yield (bu/a)", "value": str(y)}
            )
            ct.note(
                f"plot {pid} (trt {r['_trt']}): yield {y:g} bu/A (as in the analysed version), not a yield: left "
                "blank, kept in Source extras",
                "corrected",
            )
            y = None
        if y is not None:
            ct.harvests.append({"plot": pid, "harvest": 1, "yield_bu_a": y})
        values, extras, flag = rating(conv, i, s, d)
        for c, v in extras:
            ct.extras.append({"source_row": r["_row"], "plot": pid, "column": c, "value": str(v)})
        if flag:
            flags["no incidence" if "no incidence" in flag else "more than incidence allows"] += 1
        if any(v is not None for v in values.values()):
            wm.append({"plot": pid, **values, "notes": flag or None})
        if clean_value(r.get("Treatment")) is not None:
            ct.extras.append(
                {
                    "source_row": r["_row"],
                    "plot": pid,
                    "column": "Treatment (cross-trial code)",
                    "value": str(_int(r["Treatment"]) or r["Treatment"]),
                }
            )
    if tid in YIELDS_FROM_ANALYSED:
        ct.provenance.append(
            {
                "date": date.today(),
                "step": "adapted",
                "source": ANALYSED.relative_to(DATA).as_posix(),
                "sha256": checksum(ANALYSED),
                "tool": TOOL,
                "description": "2013 WI DS9_MANA's yields (see below)",
            }
        )
        ct.note(
            "yields: the dataset's are a generated series (every plot of a treatment the same value, rising "
            "with the treatment number from 8.7 to 123.9 bu/A); the analysed version's yields used instead "
            "(raw/2009-2016/2009-2016_primary-anova_analysed.xlsx), the dataset's kept in Source extras",
            "corrected",
        )
    bad = consistency(
        conv,
        [
            (_num(r.get("Incidence (%)")), _num(r.get("Severity (0-3)")), _num(r.get("DSI (0-100)")))
            for r in rows
        ],
    )
    if wm:
        ct.ratings["White mold"] = wm
        ct.note(
            f"white mold: {RATINGS[conv]}. Plot summaries without rating date or growth stage (not in the source)"
            + (f"; {bad} plots do not fit this reading" if bad else ""),
            "corrected" if conv not in ("recorded", "incidence") else "adapted",
        )
    elif conv == "withheld":
        ct.note(f"white mold: {RATINGS[conv]}")
    for f, n in flags.items():
        ct.note(
            f"{n} plot{'s' if n > 1 else ''}: severity left blank, the whole-plot severity {f} (the plot's note)"
        )
    ct.note(
        "kept from the source: rep, plot, treatment, the white mold columns, yield (bu/A); not kept: the "
        "analyst's class, active-ingredient and timing codes and yield in kg/ha (formulas of the kept columns)"
    )
    per_rep = Counter(r["_rep"] for r in rows)
    top = max(per_rep)
    trial["reps"] = top
    if per_rep[top] == 1 and len(per_rep) > 1:
        r = next(r for r in rows if r["_rep"] == top)
        ct.note(
            f"plot {r['_plot']} (trt {r['_trt']}) is the only plot in rep {top}, its yield and index unlike the "
            f"treatment's other plots: kept as recorded, Replications {top} (the analysed version has it too, and "
            "its treatment means shift by it; question S14)"
        )
    if len(set(per_rep.values())) > 1:
        ct.note(
            "plots per rep: "
            + ", ".join(f"rep {k} {n}" for k, n in sorted(per_rep.items()))
            + f" ({len(used)} treatments): plots missing from the source"
        )
    return ct


def main(argv: list[str]) -> int:
    force = "--force" in argv
    wb = load_workbook(SOURCE, data_only=True)
    plots = read_plots(wb)
    blocks, notes = read_master_list(wb)
    dates = read_mi_dates(wb)
    analysed = read_analysed()
    by_id: dict[str, list[Row]] = {}
    for r in plots:
        by_id.setdefault(r["ID"], []).append(r)
    assert set(by_id) == set(TRIALS), set(by_id) ^ set(TRIALS)
    for rows in by_id.values():
        for r in rows:
            r["_rep"], r["_trt"] = _int(r["Rep"]), _int(r.get("Trt"))
    totals: Counter[str] = Counter()
    for tid, spec in TRIALS.items():
        ct = convert(tid, by_id[tid], blocks[spec.key], notes[spec.key], dates, analysed, by_id)
        out = OUT / f"{spec.trial_id}.xlsx"
        if out.exists() and not force:
            totals["exists"] += 1
            continue
        write(ct, out)
        errors = [i for i in validate(out) if i.level == "error"]
        totals["written"] += 1
        totals["with errors"] += bool(errors)
        if errors:
            print(f"{out.name}: {len(errors)} errors")
            for i in errors[:8]:
                print(f"  {i}")
    print(f"soybean_wm_2009_2016: {dict(totals)} from {SOURCE.name} ({len(TRIALS)} trials)")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
