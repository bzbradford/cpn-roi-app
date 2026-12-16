"""Corn 2021 uniform and 2021–2022 Xyway comparison trials from the coordinator's workbooks → data template.

    uv run python -m curation.adapters.corn_uniform_2021_2022 [--force]

Sources (data/corn-foliar/raw/coordinator/): 2021_uniform-trials_plots.xlsx, 2021_xyway-trials_plots.xlsx and
2022_xyway-trials_plots.xlsx, each one sheet per state as the cooperators sent it, the protocol's treatment
codes, and the coordinator's restacking of the state sheets ('21_combined', 'Xyway_21_comp',
'Xyway-2022_Comp'). These are the plots behind the coordinator's ANOVA workbook, from which the 42 trials
were first curated as means only (adapters/corn_trial_means.py, DI1). The state sheets are converted (they
carry rating dates, notes and columns the compiled sheets dropped); the compiled sheets are a cross-check.
Each workbook written here takes the means-only workbook's trial ID and legacy ID and replaces it (a
means-only workbook is replaced without --force; one with plots is not). Run it before corn_trial_means,
which skips trials that have plots. checks/corn_uniform_2021_2022_parity.py compares the plots with the
ANOVA means (refitting the coordinator's mixed model) and the legacy fit.

Not converted: the 2021 Xyway workbook's Michigan sheet (21_MI_1-Xy, already curated from its upload-tool
workbook, DI35).

What the conversion does, recorded in each file's Provenance sheet:
- trials as listed in TRIALS (sheets are named by state; where a sheet's name carries a person's name it is
  matched by its prefix, so the name stays out of git);
- treatments: the sheet's own codes (the protocol's), assigned by FIXES where the sheet has none; each
  treatment's product, rate and timing are the ones most of its plots carry, and plots that say otherwise
  (spreadsheet fill series, scrambled cells) are listed; product names through schema/aliases.csv and
  NAMES, case and spaces aside; rates in fl oz/A; timings as recorded;
- severities to the Foliar disease sheet as 'Whole plot (%)', dated where the header (or a date above it)
  dates them; 'Total foliar disease severity' as disease 'total foliar'; disease names not in the list are
  kept in Source extras;
- 'Fungicide class' is not kept (the product list carries FRAC groups); other columns the template lacks,
  and cells outside the plot rows, are kept in Source extras;
- entry fixes in FIXES, each noted where it applies; every plot is kept.

After the conversion, every adapter of a foliar system: class-scale severities to % (`common.rate_scale`,
DI51), then diseases not recorded at a rating as 0 (`common.zero_unrated`, DI50).
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from fnmatch import fnmatch
from itertools import pairwise
from typing import Any

from openpyxl import load_workbook

from curation.adapters.common import (
    DATA,
    CleanTrial,
    Row,
    aliases,
    as_date,
    clean_value,
    collected,
    parse_rates,
    products,
    rate_scale,
    write,
    zero_unrated,
)
from curation.adapters.corn_uniform_2019_2020 import anova_rows, known_disease, replaceable, severity, text
from curation.adapters.corn_uniform_2019_2020 import header_key as header_key_2019
from curation.adapters.corn_uniform_2022 import yes_no
from curation.adapters.corn_upload import num, plot_id, treatment_rows
from curation.validate import validate

TOOL = "adapters/corn_uniform_2021_2022.py"
SYSTEM = "corn-foliar"
RAW = DATA / "corn-foliar/raw/coordinator"
SOURCES = {
    "u21": RAW / "2021_uniform-trials_plots.xlsx",
    "x21": RAW / "2021_xyway-trials_plots.xlsx",
    "x22": RAW / "2022_xyway-trials_plots.xlsx",
}
YEAR = {"u21": 2021, "x21": 2021, "x22": 2022}
TRIAL_TYPE = {"u21": "uniform", "x21": "coordinated", "x22": "coordinated"}  # as the means-only workbooks
OUT = DATA / "corn-foliar/clean"


@dataclass(frozen=True)
class Spec:
    """One trial: where it is in the workbooks, and what it is called."""

    source: str
    sheet: str  # the sheet's name, or a pattern ('IA*') where the name carries a person's name
    trial_id: str  # the means-only workbook's (DI1), so this one replaces it
    legacy_id: str
    county: str | None = None  # only the rows of this county (a sheet with two trials)
    county_fixed: str | None = None  # the county, where the sheet's is misspelt


TRIALS = [
    Spec("u21", "AL", "2021_AL_Baldwin", "21_AL_1"),
    Spec("u21", "AR*", "2021_AR_Jefferson_2", "21_AR_1"),
    Spec("u21", "DE", "2021_DE_Sussex_2", "21_DE_1"),
    Spec("u21", "IA*", "2021_IA_Boone_3", "21_IA_1"),
    Spec("u21", "IN central", "2021_IN_Tippecanoe_4", "21_IN_1", county_fixed="Tippecanoe"),
    Spec("u21", "IN southern", "2021_IN_Knox", "21_IN_2"),
    Spec("u21", "KS", "2021_KS_Shawnee", "21_KS_1"),
    Spec("u21", "KY", "2021_KY_Caldwell_3", "21_KY_1"),
    Spec("u21", "LA*", "2021_LA_Franklin_4", "21_LA_1"),
    Spec("u21", "MI", "2021_MI_Ingham_4", "21_MI_1"),
    Spec("u21", "MO North Central", "2021_MO_Knox", "21_MO_1"),
    Spec("u21", "MO Central", "2021_MO_Boone", "21_MO_2"),
    Spec("u21", "MS*", "2021_MS_Washington", "21_MS_1"),
    Spec("u21", "ND", "2021_ND_Cass", "21_ND_1"),
    Spec("u21", "NE", "2021_NE_Clay", "21_NE_1"),
    Spec("u21", "ON - HY1", "2021_ON_Chatham-Kent", "21_ON_1"),
    Spec("u21", "ON - HY2", "2021_ON_Chatham-Kent_2", "21_ON_2"),
    Spec("u21", "SD", "2021_SD_Brookings", "21_SD_1"),
    Spec("u21", "TN", "2021_TN_Gibson", "21_TN_1"),
    Spec("x21", "AR*", "2021_AR_Jefferson_3", "21_AR_1-Xy"),
    Spec("x21", "IA*", "2021_IA_Boone_4", "21_IA_1-Xy"),
    Spec("x21", "IN central", "2021_IN_Tippecanoe_5", "21_IN_1-Xy", county_fixed="Tippecanoe"),
    Spec("x21", "IN northern", "2021_IN_Porter_3", "21_IN_2-Xy"),
    Spec("x21", "KS", "2021_KS_Shawnee_2", "21_KS_1-Xy"),
    Spec("x21", "KY", "2021_KY_Caldwell_4", "21_KY_1-Xy"),
    Spec("x21", "LA*", "2021_LA_Franklin_5", "21_LA_1-Xy"),
    Spec("x21", "MS", "2021_MS_Washington_2", "21_MS_1-Xy"),
    Spec("x21", "NE", "2021_NE_Clay_2", "21_NE_1-Xy"),
    Spec("x21", "SD", "2021_SD_Brookings_2", "21_SD_1-Xy"),
    Spec("x21", "TN", "2021_TN_Gibson_2", "21_TN_1-Xy"),
    Spec("x22", "AL-2022", "2022_AL_Baldwin_2", "22_AL_1-Xy"),
    Spec("x22", "AR_2022", "2022_AR_Pulaski", "22_AR_1-Xy"),
    Spec("x22", "IA_2022", "2022_IA_Muscatine", "22_IA_1-Xy", county="Muscatine"),
    Spec("x22", "IA_2022", "2022_IA_Washington_2", "22_IA_2-Xy", county="Washington"),
    Spec("x22", "IN1_2022", "2022_IN_Tippecanoe_2", "22_IN_1-Xy", county_fixed="Tippecanoe"),
    Spec("x22", "IN2_2022", "2022_IN_Porter", "22_IN_2-Xy"),
    Spec("x22", "KY-2022", "2022_KY_Caldwell_2", "22_KY_1-Xy"),
    Spec("x22", "LA_2022", "2022_LA_Franklin_3", "22_LA_1-Xy"),
    Spec("x22", "MI_2022", "2022_MI_Ingham_3", "22_MI_1-Xy"),
    Spec("x22", "MS-2022", "2022_MS_Washington_2", "22_MS_1-Xy"),
    Spec("x22", "NE_2022", "2022_NE_Clay_2", "22_NE_1-Xy"),
    Spec("x22", "VA-2022", "2022_VA_Suffolk_2", "22_VA_1-Xy"),
]

STATES = {"Alabama": "AL"}

# Product names as written that the aliases don't cover: the protocol's treatment descriptions (2021 Xyway,
# South Dakota and Nebraska), a cooperator's remark, an application method in the name.
NAMES = {
    "Headline AMP (Standard Product": "Headline AMP",
    "Xyway LFR, 15.2 fl oz": "Xyway LFR",
    "Xyway LFR IF, 8.35 fl oz fb Lucento 5 fl oz at VT/R1": "Xyway LFR fb Lucento",
    "Xyway LFR IF 10.5 fl oz, fb Topguard EQ 5 fl oz at VT/R1": "Xyway LFR fb Topguard EQ",
    "Lucento, 5 fl oz, VT/R1": "Lucento",
    "Topguard EQ 5 fl oz, VT/R1": "Topguard EQ",
    "Veltyma, 7 fl oz, VT/R1": "Veltyma",
    "Xyway LFR 2 x 2 application": "Xyway LFR",
}

# Disease names as written → the list's (beyond corn_upload.DISEASES and the 2019–20 adapter's).
DISEASES = {
    "tarspot": "tar spot",
    "tar": "tar spot",
    "ts (tar spot)": "tar spot",
    "bizarro leaf spot": "Bizarro spot",
}


def disease(raw: Any) -> str | None:
    t = text(raw)
    return known_disease(DISEASES.get(t.lower(), t)) if t else None


CHECK = re.compile(r"^(non-?\s?treated|untreated|ntc\b|control\b|check\b)", re.IGNORECASE)


def is_check(name: Any) -> bool:
    t = text(name)
    return t is not None and bool(CHECK.match(t))


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9+_]", "", name.lower())


_lookup: dict[str, str] | None = None


def canonical(raw: Any) -> str | None:
    """A product name as written → a name schema.treatment() reads: a product, an alias, or products joined
    by ' fb ' and ' + '. Case, spaces and punctuation aside; None if it can't be read."""
    global _lookup
    if _lookup is None:
        _lookup = {_norm(k): k for k in (*aliases(), *products())}
        _lookup.update({_norm(k): k for k in products()})  # a product wins over an alias spelt alike
    name = text(raw)
    if name is None:
        return None
    name = NAMES.get(name, name)
    if (hit := _lookup.get(_norm(name))) is not None:
        hit = aliases().get(hit, hit) if hit not in products() else hit
        return hit or None
    split = [re.split(r"\s+\+\s+", a) for a in re.split(r"\s+fb\s+", name, flags=re.I)]
    if sum(len(a) for a in split) == 1:
        return None  # one name, not in the list
    parts = [[canonical(p) for p in a] for a in split]
    if all(p in products() for a in parts for p in a):
        return " fb ".join(" + ".join(a) for a in parts)
    return None


# ── Reading ──────────────────────────────────────────────────────────────────────────────────────────

# Columns read by position, where the sheet's headers are shifted: (source, sheet) → {column index: key}.
POSITIONS = {
    # The headers sit one column right of their data: the 'MISC. NCLB and Tar spot in plots …' column holds the
    # third disease's name, 'Tertiary Disease Severity %' its severity, the unnamed column the fourth disease's
    # name, '4th Disease Severity %' its severity.
    ("u21", "IN southern"): {21: "dis3", 22: "sev3", 23: "dis4", 24: "sev4"},
}


@dataclass
class Column:
    key: str | None  # our key; None: Source extras
    when: date | None = None  # the rating date the header (or a date above it) gives
    note: str | None = None  # what else the header says about the rating
    name: str = ""


def header_key(h: Any, year: int) -> Column:
    """A header → our key, the rating date it gives, and anything else it says ('28 daa VT')."""
    if clean_value(h) is None:
        return Column(None, name="(no header)")
    name = " ".join(str(h).split())
    t = name.lower()
    when, note = None, None
    if m := re.search(r"\s*(?:rated|rating collected)?\s*\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b", t):
        y = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
        when, t = date(y, int(m[1]), int(m[2])), t.replace(m[0], "")
    elif m := re.search(r"\s+(\d{1,2})/(\d{1,2})$", t):
        when, t = date(year, int(m[1]), int(m[2])), t.replace(m[0], "")
    if m := re.search(r"\s+(\d+) daa (\w+)$", t):
        note, t = f"{m[1]} days after the {m[2].upper()} application", t.replace(m[0], "")
    if t.startswith("secondar disease severity"):
        return Column("sev2", when, note, name)
    if t.startswith("misc"):
        return Column("misc", name=name)
    if disease(t):  # Louisiana 2022: a column per further disease
        return Column(f"named:{disease(t)}", when, note, name)
    k = header_key_2019(t, year)
    if k is None:
        return Column(None, name=name)
    return Column(k[0], when or k[1], note, name)


@dataclass
class Sheet:
    rows: list[Row]  # plot rows: our keys, '_row', 'sevs' [(disease as written, date, value, column, note)]
    extras: list[tuple[int, str, Any]]  # (source row, column, value): unmapped cells of the plot rows
    stray: list[tuple[int, str, Any]] = field(default_factory=list)  # cells outside the plot rows
    header_notes: list[str] = field(default_factory=list)


def read_sheet(ws: Any, source: str, year: int) -> Sheet:
    raw = list(ws.iter_rows(values_only=True))
    hi = next(
        i
        for i, r in enumerate(raw)
        if sum(header_key(c, year).key in ("yield", "plot", "rep", "fungicide") for c in r) >= 3
    )
    cols = [header_key(c, year) for c in raw[hi]]
    if cols[0].key is None and cols[1].key == "state":  # a blank header over the Year column
        cols[0] = Column("year", name="(no header)")
    for i, key in POSITIONS.get((source, ws.title), {}).items():
        while len(cols) <= i:
            cols.append(Column(None, name="(no header)"))
        cols[i] = Column(key, name=cols[i].name)
    out = Sheet([], [])
    for i, values in enumerate(raw[:hi], start=1):  # banner rows: a date above a severity header dates it
        for c, v in enumerate(values):
            if isinstance(v, datetime) and c < len(cols) and (cols[c].key or "").startswith("sev"):
                cols[c].when = v.date()
                out.header_notes.append(
                    f"'{cols[c].name}': rated {v.date()}, the date written above the header (row {i})"
                )
            elif clean_value(v) is not None:
                out.stray.append((i, "(above the header)", v))
    for c in cols:
        if c.key == "misc" and len(c.name) > 6:
            out.header_notes.append(f"the MISC header reads '{c.name}'")
    for i, values in enumerate(raw[hi + 1 :], start=hi + 2):
        cells = [(c, clean_value(v)) for c, v in zip(cols, values, strict=False)]
        if all(v is None for _, v in cells):
            continue
        row: Row = {"_row": i, "sevs": []}
        unmapped = []
        for c, v in cells:
            if v is None:
                continue
            if c.key is None:
                unmapped.append((i, c.name, v))
            elif c.key.startswith(("sev", "total", "named:")):
                row["sevs"].append((c.key, c.when, v, c.name, c.note))
            else:
                row.setdefault(c.key, v)
        if row.get("fungicide") is None and (row.get("code") is None or row.get("plot") is None):
            out.stray.extend((i, c.name, v) for c, v in cells if v is not None)  # not a plot
            continue
        sevs = []
        for key, when, v, name, note in row["sevs"]:
            if key == "total":
                dis = "total foliar"
            elif key.startswith("named:"):
                dis = key.removeprefix("named:")
            else:
                dis = row.get(f"dis{key.removeprefix('sev')}")
            sevs.append((dis, when, v, name, note))
        row["sevs"] = sevs
        out.rows.append(row)
        out.extras.extend(unmapped)
    return out


def sheet_name(wb: Any, spec: Spec) -> str:
    names = [s for s in wb.sheetnames if fnmatch(s, spec.sheet)]
    assert len(names) == 1, (spec, names)
    return names[0]


# ── Entry fixes ──────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Fix:
    """Change the trial's rows in place; `note` goes to Provenance (step 'corrected')."""

    apply: Callable[[list[Row]], int]  # returns the number of plots changed
    note: str


def codes_by_runs(rows: list[Row]) -> int:
    """The sheet lists each treatment's plots as one run, in the protocol's order: run k is code k."""
    k, prev, reps = 0, None, set()
    for r in rows:
        key = (text(r.get("fungicide")), text(r.get("timing")))
        if key != prev or r.get("rep") in reps:
            k, prev, reps = k + 1, key, set()
        reps.add(r.get("rep"))
        r["code"] = k
    return len(rows)


def codes_for_extras(rows: list[Row]) -> int:
    """Alabama 2021: two treatments beyond the protocol's twelve, without a code."""
    n = 0
    for r in rows:
        if r.get("code") is None:
            r["code"] = 13 if not is_check(r.get("fungicide")) else 14
            n += 1
    return n


def swap_rep_and_code(rows: list[Row]) -> int:
    for r in rows:
        r["rep"], r["code"] = r["code"], r["rep"]
    return len(rows)


def rep_from_plot(rows: list[Row]) -> int:
    n = 0
    for r in rows:
        if r.get("rep") is None and (p := num(r.get("plot"))) is not None and p >= 100:
            r["rep"] = int(p) // 100
            n += 1
    return n


def protocol_2022_codes(rows: list[Row]) -> int:
    """Codes 3–5 → 4–6: the 2022 protocol's (3 is the 2x2 placement the trial didn't run)."""
    n = 0
    for r in rows:
        if (c := num(r.get("code"))) is not None and c >= 3:
            r["code"] = int(c) + 1
            n += 1
    return n


def state(name: str) -> Callable[[list[Row]], int]:
    def fix(rows: list[Row]) -> int:
        for r in rows:
            r["state"] = name
        return len(rows)

    return fix


PROTOCOL_2022 = (
    "codes 1–5 as in the 2021 protocol (no 2x2 treatment): 3–5 renumbered 4–6, the 2022 protocol's codes, "
    "as the compiled sheet and the trials without the 2x2 (KY, AR) number them"
)
FIXES: dict[str, list[Fix]] = {
    "2021_AL_Baldwin": [
        Fix(state("AL"), "state 'Alabama' → AL"),
        Fix(
            codes_for_extras,
            "two treatments beyond the protocol's twelve have no code ('.'): Headline AMP R1 fb R3 as trt 13 "
            "(the coordinator's ANOVA code 13) and a third untreated check as trt 14",
        ),
    ],
    "2021_MS_Washington": [
        Fix(
            codes_by_runs,
            "no treatment codes: the sheet lists the twelve treatments as runs of six plots in the protocol's "
            "order (the untreated check, the five products at V14, the check again, the five at VT/R1), so "
            "run k is the protocol's code k",
        ),
    ],
    "2021_TN_Gibson": [
        Fix(rep_from_plot, "one plot without a rep: the rep from the plot number (402 → rep 4)")
    ],
    "2022_IA_Washington_2": [
        Fix(
            swap_rep_and_code,
            "the 'Rep' and 'Treatment code' columns are swapped (each 'Rep' holds one product, and each "
            "'Treatment code' the hundreds digit of the plot number, as in Muscatine above): swapped back",
        ),
        Fix(protocol_2022_codes, PROTOCOL_2022),
    ],
    "2022_AL_Baldwin_2": [Fix(protocol_2022_codes, PROTOCOL_2022)],
}

# Trial-level findings: Provenance notes; and notes for the Trial sheet.
NOTES: dict[str, str] = {
    "2021_MS_Washington_2": "rates and timings of a few plots of trts 1, 3 and 5 (reps 2–5) are other "
    "treatments' (the check given '15.2 IF', '10.5 fb 5 IF fb R1', '5 VT', '7 VT'); plot 203 (code 5, "
    "Veltyma elsewhere) is named Topguard EQ: each plot's treatment is its code, as in the ANOVA workbook",
    "2022_AL_Baldwin_2": "trts 4 and 5 (Xyway LFR fb Topguard EQ, Topguard EQ) have no plot numbers, "
    "ratings or yields: kept as plots without data (the ANOVA workbook has no means for them)",
}
TRIAL_NOTES: dict[str, str] = {
    "2022_MS_Washington_2": "Trt 3, 'Xyway LFR 2 x 2 application', was not applied as a 2x2 (the cooperator's "
    "note on its plots): in-furrow, like trt 2",
    "2022_AL_Baldwin_2": "Trts 4 and 5 (Xyway LFR fb Topguard EQ, Topguard EQ) have no plot numbers or data in "
    "the source",
}


# ── Treatments ──────────────────────────────────────────────────────────────────────────────────────


def fmt(v: Any) -> Any:
    return int(v) if isinstance(v, float) and v.is_integer() else v


def rate_key(v: Any) -> Any:
    rates = parse_rates(v)
    return tuple(x for x, _ in rates) if rates else text(v)


def timing_key(v: Any) -> Any:
    t = text(v)
    return re.sub(r"\s+", "", t).upper().replace("-", "/") if t else None


def is_fill(value: Any, base: Any) -> bool:
    """`value` continues `base` as a spreadsheet fill series: the same text with a larger last number."""
    if isinstance(value, int | float) and isinstance(base, int | float):
        d = value - base
        return d > 0 and abs(d - round(d)) < 1e-9  # 13.7 → 14.7, 15.7
    a, b = str(fmt(value)), str(fmt(base))
    ma, mb = re.search(r"(\d+)(\D*)$", a), re.search(r"(\d+)(\D*)$", b)
    return bool(
        ma and mb and a[: ma.start()] == b[: mb.start()] and ma[2] == mb[2] and int(ma[1]) > int(mb[1])
    )


def majority(values: list[Any]) -> Any:
    """The value most plots carry; on a tie, the one the others continue as a fill series."""
    counts = Counter(v for v in values if v is not None)
    if not counts:
        return None
    top = max(counts.values())
    best = [v for v, n in counts.items() if n == top]
    if len(best) > 1:
        bases = [b for b in best if all(v == b or is_fill(v, b) for v in counts)]
        if bases:
            return bases[0]
    return best[0]


def convert(spec: Spec, sheet_title: str, sheet: Sheet) -> CleanTrial:
    tid, year = spec.trial_id, YEAR[spec.source]
    rows = [r for r in sheet.rows if spec.county is None or text(r.get("county")) == spec.county]
    ids = {r["_row"] for r in rows}
    trial: Row = {
        "trial_id": tid,
        "year": year,
        "legacy_id": spec.legacy_id,
        "trial_type": TRIAL_TYPE[spec.source],
        "design": "RCBD",
    }
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, SOURCES[spec.source], TOOL)
    first, last = min(ids), max(ids)
    ct.note(
        f"sheet '{sheet_title}'" + (f", county '{spec.county}'" if spec.county else "") + f": source rows "
        f"{first}–{last}, {len(rows)} plots"
    )
    ct.note(f"replaces the means-only workbook of {spec.legacy_id} (from the ANOVA workbook, DI1)")
    if tid in NOTES:
        ct.note(NOTES[tid])
    notes: list[str] = []
    if tid in TRIAL_NOTES:
        notes.append(TRIAL_NOTES[tid])
    for n in sheet.header_notes:
        ct.note(n)

    for fix in FIXES.get(tid, []):
        n = fix.apply(rows)
        if not n:
            raise ValueError(f"{tid}: fix changes no rows (the source changed?): {fix.note}")
        ct.note(f"{fix.note} ({n} plots)", "corrected")

    # Trial fields.
    states = {text(r.get("state")) for r in rows} - {None}
    assert len(states) == 1, (tid, states)
    trial["state"] = STATES.get(s := states.pop(), s)
    counties = {text(r.get("county")) for r in rows} - {None}
    assert len(counties) == 1, (tid, counties)
    county = counties.pop()
    trial["county"] = spec.county_fixed or county
    if spec.county_fixed and spec.county_fixed != county:
        ct.note(f"county '{county}' corrected to '{spec.county_fixed}'", "corrected")
    years = {num(r.get("year")) for r in rows} - {None}
    if not years:
        ct.note(f"no year in the sheet: {year}, the workbook's year")
    assert years <= {year}, (tid, years)
    for key in ("planting_date", "harvest_date"):
        if date_series(rows, key):
            ct.note(
                f"{key.replace('_', ' ')}s rise by one day per row ({as_date(rows[0][key])} … "
                f"{as_date(rows[-1][key])}, a spreadsheet fill series): read as {as_date(rows[0][key])} for every plot",
                "corrected",
            )
            for r in rows:
                r[key] = rows[0][key]
    for key, fld, anova_key in (
        ("planting_date", "planting_date", "planting date"),
        ("hybrid", "hybrid_variety", "hybrid"),
    ):
        values = {as_date(r.get(key)) if key == "planting_date" else text(r.get(key)) for r in rows} - {None}
        if len(values) == 1:
            trial[fld] = values.pop()
        elif values:
            ct.note(f"{key.replace('_', ' ')} differs between plots: {sorted(map(str, values))}; left blank")
        elif len(theirs := {text(r.get(anova_key)) for r in anova_rows(spec.legacy_id)} - {None}) == 1:
            v = theirs.pop()
            trial[fld] = as_date(v) if key == "planting_date" else v
            ct.note(f"no {key.replace('_', ' ')} in the plot sheet: the ANOVA workbook's ({trial[fld]})")
    for key in ("irrigated", "inoculated"):
        raw = sorted({text(r.get(key)) for r in rows} - {None})
        answers = {yes_no(INOCULATED.get(v, v))[0] for v in raw}
        if len(answers) == 1 and None not in answers:
            trial[key] = answers.pop()
            if raw != [trial[key]]:
                notes.append(f"{key.capitalize()}: {' / '.join(raw)}")
        elif raw:
            ct.note(f"{key} differs between plots, or can't be read: {raw}; left blank")
    reps = {int(num(r["rep"])) for r in rows if num(r.get("rep")) is not None}
    trial["reps"] = max(reps) if reps else None
    texts: dict[str, list[int]] = defaultdict(list)
    for k, r in enumerate(rows):
        if r.get("misc"):
            texts[text(r["misc"])].append(k)
    for t, at in texts.items():
        if len(at) == len(rows) or (len(at) == 1 and at[0] == 0 and not plot_remark(t)):
            notes.append(t)  # the whole trial, or written once on the first row
        else:
            for k in at:
                rows[k]["_plot_note"] = t

    # Treatments: the sheet's codes; each treatment's product, rate and timing as most of its plots have them.
    by_trt: dict[int, list[Row]] = defaultdict(list)
    for r in rows:
        by_trt[int(num(r["code"]))].append(r)
        r["_trt"] = int(num(r["code"]))
    renamed: dict[str, str] = {}
    odd: list[str] = []
    for trt in sorted(by_trt):
        rs = by_trt[trt]
        check = majority([is_check(r.get("fungicide")) for r in rs])
        written = [text(r.get("fungicide")) for r in rs]
        if check:
            label = majority(written) or "Nontreated"
            others = sorted({w for w in written if w and w != label})
            ct.treatments.append(
                {
                    "trt": trt,
                    "trt_label": label if not others else f"{label} (also written {', '.join(others)})",
                    "product": "Nontreated",
                }
            )
            for r in rs:
                if not is_check(r.get("fungicide")):
                    odd.append(
                        f"plot {plot_id(r.get('plot'))} ('{r.get('fungicide')}', trt {trt} by its code)"
                    )
            continue
        names = [canonical(w) for w in written]
        name = majority(names)
        if name is None:
            raise ValueError(f"{tid}: trt {trt}: no product read from {sorted(set(map(str, written)))}")
        rate = majority([rate_key(r.get("rate")) for r in rs])
        timing = majority([timing_key(r.get("timing")) for r in rs])
        rate_as = next(fmt(clean_value(r.get("rate"))) for r in rs if rate_key(r.get("rate")) == rate)
        timing_as = next(text(r.get("timing")) for r in rs if timing_key(r.get("timing")) == timing)
        fills, others = [], []
        for r, n in zip(rs, names, strict=True):
            what = []
            if n != name:
                what.append(f"'{r.get('fungicide')}'")
            if rate_key(r.get("rate")) != rate:
                what.append(f"rate '{fmt(r.get('rate'))}'")
            if timing_key(r.get("timing")) != timing:
                what.append(f"timing '{text(r.get('timing'))}'")
            if not what:
                continue
            fill = n == name and all(
                (rate_key(r.get(k)) == rate if k == "rate" else timing_key(r.get(k)) == timing)
                or is_fill(r.get(k), rate_as if k == "rate" else timing_as)
                for k in ("rate", "timing")
            )
            (fills if fill else others).append(
                f"{plot_id(r.get('plot')) or 'row ' + str(r['_row'])} ({', '.join(what)})"
            )
        if fills:
            ct.note(
                f"trt {trt}: plots {', '.join(fills)} continue the others' rate or timing as a spreadsheet fill "
                f"series: read as {rate_as} {timing_as}",
                "corrected",
            )
        odd.extend(f"plot {o}, trt {trt} by its code" for o in others)
        for w in sorted({w for w in written if w and canonical(w) == name and w != name}):
            renamed[w] = name
        apps = treatment_rows(ct, trt, name, rate_as, timing_as, set())
        spellings = sorted({w for w, n in zip(written, names, strict=True) if w and n == name})
        if spellings != [name]:
            apps[0]["notes"] = "; ".join(
                x for x in (apps[0].get("notes"), f"written {', '.join(spellings)}") if x
            )
        ct.treatments.extend(apps)
    for w, n in sorted(renamed.items()):
        ct.note(f"product name '{w}' read as {n}")
    if odd:
        ct.note(
            f"plots whose product, rate or timing is not their treatment's: {'; '.join(odd)}; each plot's "
            "treatment is its code",
            "corrected",
        )

    # Plots.
    seen: Counter[str] = Counter()
    for r in rows:
        raw = r.get("plot")
        if isinstance(raw, float) and not raw.is_integer() and spec.sheet.startswith("ON"):
            base = f"{raw:.2f}"  # range.plot: 7.1 is plot 7.10
        else:
            base = plot_id(raw) or f"R{fmt(num(r.get('rep')))}-T{r['_trt']}"
        pid = base if not seen[base] else f"{base}{chr(ord('a') + seen[base])}"
        seen[base] += 1
        r["_plot"] = pid
        plot: Row = {"plot": pid, "rep": int(num(r["rep"])), "trt": r["_trt"]}
        if r.get("_plot_note"):
            plot["notes"] = r["_plot_note"]
        ct.plots.append(plot)
    if spec.sheet.startswith("ON"):
        ct.note(
            "plot numbers are range.plot: written with two decimals (the sheet's 7.1 is 7.10)", "corrected"
        )
    if missing := sum(1 for r in rows if plot_id(r.get("plot")) is None):
        ct.note(f"{missing} plots had no plot number: numbered R<rep>-T<trt>")
    if repeated := [p["plot"] for p in ct.plots if re.search(r"\d[b-z]$", p["plot"])]:
        ct.note(f"plot numbers given to two plots: the second of each is {', '.join(repeated)}", "corrected")
        notes.append(f"{len(repeated)} plot numbers given to two plots in the source")
    per_rep = Counter((r["_trt"], r.get("rep")) for r in rows)
    if doubled := sorted({t for (t, _), n in per_rep.items() if n > 1}):
        ct.note(f"more than one plot per rep for trt {', '.join(map(str, doubled))}")

    # Harvests, ratings, extras.
    for r in rows:
        harvest: Row = {
            "plot": r["_plot"],
            "harvest": 1,
            "harvest_date": as_date(r.get("harvest_date")),
            "yield_bu_a": num(r.get("yield")),
        }
        ct.harvests.append({k: v for k, v in harvest.items() if v is not None})
        if (y := clean_value(r.get("yield"))) is not None and num(y) is None:
            ct.extras.append(
                {"source_row": r["_row"], "plot": r["_plot"], "column": "yield", "value": str(y)}
            )
    rate_rows(ct, rows)
    plot_of = {r["_row"]: r["_plot"] for r in rows}
    for i, col, v in sheet.extras:
        if i in ids and col.lower() != "fungicide class":
            ct.extras.append({"source_row": i, "plot": plot_of.get(i), "column": col, "value": str(v)})
    stray = [x for x in sheet.stray if spec.county is None or first <= x[0] <= last + 20]
    if spec.county and spec.county != text(sheet.rows[-1].get("county")):
        stray = [x for x in stray if x[0] < first]  # the other trial's
    for i, col, v in stray:
        ct.extras.append({"source_row": i, "column": col, "value": str(v)})
    if stray:
        ct.note(
            f"{len(stray)} cells outside the plot rows (above the header, or below the data): kept in Source extras"
        )
    ct.note("not kept: 'Fungicide class' (the product list carries FRAC groups)")
    trial["notes"] = "; ".join(dict.fromkeys(n for n in notes if n)) or None
    return ct


INOCULATED = {"GLS only": "Yes (GLS only)"}  # Michigan 2022: inoculated with the gray leaf spot fungus only


def date_series(rows: list[Row], key: str) -> bool:
    """The column rises by one day per row: a spreadsheet fill series, not dates by plot."""
    ds = [as_date(r.get(key)) for r in rows]
    return len(rows) > 2 and None not in ds and all((b - a).days == 1 for a, b in pairwise(ds))


def plot_remark(t: str) -> bool:
    """A remark about one plot ('Yield was off in this plot …'), not the trial."""
    return bool(re.search(r"\bthis plot\b|\bdiscard", t, re.IGNORECASE))


def rate_rows(ct: CleanTrial, rows: list[Row]) -> None:
    """Severities → the Foliar disease sheet; unknown diseases and unnamed severities → Source extras."""
    foliar: list[Row] = []
    unlisted: Counter[str] = Counter()
    parsed: set[str] = set()
    for r in rows:
        for dis, when, v, column, note in r["sevs"]:
            sev, how = severity(v)
            if how:
                parsed.add(how)
            name = disease(dis)
            if sev is None or name is None:
                if clean_value(v) is not None:
                    unlisted[text(dis) or "no disease named"] += 1
                    ct.extras.append(
                        {
                            "source_row": r["_row"],
                            "plot": r["_plot"],
                            "column": f"{column} ({text(dis) or 'no disease named'})",
                            "value": str(v),
                        }
                    )
                continue
            foliar.append(
                {"plot": r["_plot"], "date": when, "disease": name, "whole_plot": sev, "notes": note}
            )
    # Two undated ratings of one disease (Delaware 2021: 28 and 42 days after the VT application): the last
    # is the rating, the earlier ones go to Source extras.
    last: dict[tuple[Any, ...], int] = {}
    for k, f in enumerate(foliar):
        last[f["plot"], f["date"], f["disease"]] = k
    earlier = [k for k, f in enumerate(foliar) if last[f["plot"], f["date"], f["disease"]] != k]
    if earlier:
        row_of = {r["_plot"]: r["_row"] for r in rows}
        for k in earlier:
            f = foliar[k]
            ct.extras.append(
                {
                    "source_row": row_of[f["plot"]],
                    "plot": f["plot"],
                    "column": f"{f['disease']} severity, {f['notes'] or 'an earlier rating'}",
                    "value": str(fmt(f["whole_plot"])),
                }
            )
        notes = sorted({foliar[k]["notes"] or "an earlier rating" for k in earlier})
        ct.note(
            f"two undated ratings of the same disease: the last is kept as the rating; the earlier "
            f"({', '.join(notes)}; {len(earlier)} values) in Source extras",
            "corrected",
        )
        foliar = [f for k, f in enumerate(foliar) if k not in set(earlier)]
    for name, n in unlisted.items():
        ct.note(
            f"{n} severities with disease '{name}' (not in the list, or not a number): kept in Source extras"
        )
    for how in sorted(parsed):
        ct.note(f"severity {how}", "corrected")
    if foliar:
        ct.ratings["Foliar disease"] = [{k: v for k, v in f.items() if v is not None} for f in foliar]
        if not any(f.get("date") for f in foliar):
            ct.note("severities as plot-level values (Whole plot): the sheet gives no rating date")
        elif not all(f.get("date") for f in foliar):
            ct.note("severities with the dates the headers give; the others undated")
    rate_scale(ct)  # class scores to % (DI51), before the 0s for diseases not recorded (DI50)
    zero_unrated(ct)


def main(argv: list[str]) -> int:
    force = "--force" in argv
    wbs = {s: load_workbook(p, data_only=True, read_only=True) for s, p in SOURCES.items()}
    sheets: dict[tuple[str, str], tuple[str, Sheet]] = {}
    totals: Counter[str] = Counter()
    for spec in TRIALS:
        if (spec.source, spec.sheet) not in sheets:
            title = sheet_name(wbs[spec.source], spec)
            sheets[spec.source, spec.sheet] = (
                title,
                read_sheet(wbs[spec.source][title], spec.source, YEAR[spec.source]),
            )
        title, sheet = sheets[spec.source, spec.sheet]
        ct = convert(spec, title, sheet)
        out = OUT / f"{spec.trial_id}.xlsx"
        if out.exists() and not force:
            if not replaceable(out, spec.legacy_id):
                totals["exists"] += 1
                continue
            totals["replaced a means-only workbook"] += 1
        write(ct, out)
        errors = [i for i in validate(out) if i.level == "error"]
        totals["written"] += 1
        totals["with errors"] += bool(errors)
        if errors:
            print(f"{out.name}: {len(errors)} errors")
            for i in errors[:5]:
                print(f"  {i}")
    print(f"corn_uniform_2021_2022: {dict(totals)}")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
