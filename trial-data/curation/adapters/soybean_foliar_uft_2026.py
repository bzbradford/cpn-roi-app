"""Soybean foliar disease uniform fungicide trials, 2026 → data template.

    uv run python -m curation.adapters.soybean_foliar_uft_2026 [--force] [TRIAL_ID ...]

With trial IDs, only those trials' workbooks are written.

Source: data/soybean-foliar/raw/2026_uniform-trials.xlsx, the cooperators' sheets gathered into one workbook:
a 'Treatment Codes' sheet (the protocol: 12 programs by code, rates in fl oz) and one sheet per trial (19),
one row per plot, each starting from the 2022–25 compiled layout (adapters/soybean_foliar_uft.py) and each
changed by its cooperator: headings spelt and ordered differently, columns added (white mold, incidence,
rating dates in the heading, lodging, treatment details), shifted (MI) or left empty, and notes, dates and
coordinates below the plots (NE). Sheets are named for the state, some with a number and one with a person's
name; code and provenance use only the state part (`MS-1`).

What the conversion does, recorded in each file's Provenance sheet (problems: DI48; questions: F9–F14):
- headings matched after spacing and case are normalised (HEADINGS); a rating heading gives the disease, the
  measure and, where written into it, the rating date ('FLS severity 9/4', 'FLS Severity (Sept 3)', NE's
  date row below the plots) or growth stage ('WHITE MOLD INCIDENCE R6'); other columns go to Source extras;
- trials: the state's code for a written-out name; a station name as the town (PBU, SWPAC, WARS) → the town
  the site's earlier trials use, the station kept as Site (STATIONS); trial details that vary between rows
  (fill-down series) take the most common value, every row's kept in Source extras; written units and typos
  in numbers ('30 inch', '140,00 seeds/A') read as numbers; NE's 'Row width' 10 is the plot width (its notes:
  'Plot width (ft): 10''); notes below NE's plots → coordinates, previous crop, seeding rate, application
  dates and the trial notes, every cell in Source extras;
- treatments: each plot's applications as recorded, names cleaned (2026's 'Badge' is Badge SC; 'Generic
  Quilt' with or without a brand, and 'Azoxyprop', the generic azoxystrobin + propiconazole; 'Topguard',
  'Echo', 'Equus' and 'Topsin' as the 2022–23 workbooks identify them, `soybean_foliar_uft.IDENTITIES`), a timing
  written into the name ('Delaro Complete R5', '(R3)') over the timing column (NE's R5, R6, R7, R8 fill-down
  series), a timing one column to the right (AL), 'R#' as R3, a product name alone beside the plot's real
  application dropped (SD), 'R3 + R5' with '8 + 8' as two applications (MI), OxiDate's '128 fl oz/100 gal of
  water' as a concentration; a bare rate is fl oz/A (the protocol's unit) unless the protocol gives the
  product's rate in other units (Badge's 1.5 pt);
- treatment numbers: the file's own; where one number's plots disagree, a value missing on some plots is
  filled from the others, then a number that is a protocol code takes the protocol's program if one of its
  plots has it (NY's R5 programs recorded at R3 on three reps, a fill-down), then what still differs gets
  new numbers; plots whose note says they were sprayed otherwise than planned are a treatment of their own
  (AR); a timing or rate missing on every plot is the protocol's for that product; unnumbered treatments
  (OH's OxiDate, MO's and WI's Stratego YLD) get the next number after the protocol's codes; MI has no
  numbers and gets the protocol's codes (its Quilt Xcel, by inference, in the generic Quilt's places 17 and 20,
  the product as written: without a code the code rule doesn't apply, DI55);
- application dates: from MI's column, from IA's and IL's note ('R3 (7-28-2026), R5 (8-10-2026)') and NE's
  notes below the plots, by growth stage;
- plots, harvests: plot numbers as recorded; yields '.' and 'NA' blank; plot notes to the plot;
- ratings: Foliar disease (frogeye leaf spot, Septoria brown spot, Cercospora leaf blight, target spot,
  downy mildew: Severity (%), Incidence (%); sudden death syndrome: Disease index) and White mold (NY:
  incidence and index at R5, R6 and R6.5), as recorded; severity scales inferred and class scores converted to
  % (`common.rate_scale`, DI51); at each foliar rating
  (date or stage), a foliar disease without a value on any plot is 0 on the plots rated then, a trial without a
  foliar rating 0 for every foliar disease (`common.zero_unrated`, DI50); white mold is never filled.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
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
from curation.adapters.soybean_foliar_uft import IDENTITIES, identity
from curation.schema import products
from curation.validate import validate

TOOL = "adapters/soybean_foliar_uft_2026.py"
SYSTEM = "soybean-foliar"
YEAR = 2026
SOURCE = DATA / "soybean-foliar/raw/2026_uniform-trials.xlsx"
OUT = DATA / "soybean-foliar/clean"
PROTOCOL_SHEET = "Treatment Codes"
GENERIC_QUILT = "azoxystrobin & propiconazole (generic)"
NOT_RECORDED = "not recorded"  # a treatment whose products the sheet leaves blank (AL 8 and 9)

STATES = {"alabama": "AL", "nebraska": "NE"}
# (state, location as written) → (town, site): station names as the town; the town the site's 2024–25 trials use.
STATIONS = {
    ("AL", "PBU"): ("Tallassee", "PBU"),
    ("IN", "SWPAC"): ("Vincennes", "SWPAC"),
    ("OH", "WARS"): ("South Charleston", "WARS"),
}
CHECKS = {
    "non-treated",
    "nontreated",
    "non-treated control",
    "nontreated control",
    "control (untrt)",
    "check",
    "untreated",
}
# Headings (lower case, spaces collapsed) → field.
HEADINGS = {
    "year": "year",
    "state": "state",
    "location": "location",
    "county": "county",
    "trial": "trial",
    "plot": "plot",
    "replication": "rep",
    "trt": "trt",
    "application 1 - product": "p1",
    "application 1 - rate (oz/ac)": "r1",
    "application 1 - growth stage": "s1",
    "application 2 - product": "p2",
    "application 2 - rate (oz/ac)": "r2",
    "application 2 - growth stage": "s2",
    "seed variety": "variety",
    "variety": "variety",
    "plantingdate": "planting",
    "planting date": "planting",
    "harvestdate": "harvest",
    "harvest date": "harvest",
    "irrigated": "irrigated",
    "irrigated (yes/no)": "irrigated",
    "inoculated": "inoculated",
    "inoculated (yes/no)": "inoculated",
    "row width (in)": "row_width",
    "row width": "row_width",
    "seedingrate (seeds/ac)": "seeding",
    "yield (bu/ac)": "yield",
    "yield": "yield",
    "notes": "notes",
    "": "notes",  # AR's and OH's unheaded last column holds plot notes
}
# MI moved the first application into the treatment columns and left 'Application 1 - growth stage' empty.
SHIFTED = {
    "MI": {
        "trt": "p1",
        "application time": "s1",
        "application date": "d1",
        "application rate (oz/ac)": "r1",
        "application 1 - growth stage": None,
    }
}
# Treatments without numbers that the protocol's codes can't name by their products (MI). The number is an
# inference from the program (the generic Quilt's rate and timing, its active ingredients); with no code to say
# so, the product stays Quilt Xcel as written (the code rule, DI55).
NUMBERS = {
    ("MI", f"Quilt Xcel 12 fl oz/A @ {s}"): (
        c,
        "numbered as the protocol's generic Quilt at its rate and timing, an inference: the sheet has no "
        "numbers, so the product stays Quilt Xcel as written (DI55)",
    )
    for s, c in (("R3", 17), ("R5", 20))
}

DISEASES = {
    "fls": "frogeye leaf spot",
    "sbs": "Septoria brown spot",
    "clb": "Cercospora leaf blight",
    "target spot": "target spot",
    "sds": "sudden death syndrome",
    "dm": "downy mildew",
    "white mold": "white mold",
}
RATING = re.compile(
    r"^(fls|sbs|clb|target spot|sds|dm|white mold)[ _](severity index|incidence|severity|index|inc|sev)\b\s*(.*)$"
)
MONTHS = {"sept": 9, "sep": 9, "aug": 8, "oct": 10, "jul": 7}
STAGE = re.compile(r"^R\d(?:\.\d)?$")
# A plot note saying the plot was sprayed otherwise than planned (AR): such plots are a treatment of their own.
DEVIATION = re.compile(r"instead of", re.IGNORECASE)
# A note on the first plot row that is about the trial, not that plot.
TRIAL_NOTE = re.compile(r"fungicide application|couldn't get", re.IGNORECASE)
APP_DATES = re.compile(r"(R\d)\s*\((\d{1,2})-(\d{1,2})-(\d{4})\)")


def norm(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def sheet_key(title: str) -> str:
    """'MS-1-<name>' → 'MS-1'; 'IN-2' → 'IN-2'; 'NY' → 'NY'."""
    m = re.match(r"[A-Z]{2}(?:-\d+)?", title)
    assert m, title
    return m[0]


# ── Ratings headings ──


@dataclass(frozen=True)
class Rating:
    sheet: str  # Foliar disease, White mold
    disease: str
    measure: str  # incidence_pct, severity_pct, index_0_100
    date: date | None = None
    stage: str | None = None
    qualifier: str = ""  # the heading's rest, when not a date or stage ('(avg.%)')
    heading: str = ""


def rating_of(heading: str, when: date | None = None) -> Rating | None:
    """A rating column's heading → what it holds; None when the heading is not a rating."""
    m = RATING.match(norm(heading))
    if not m:
        return None
    disease, measure, rest = DISEASES[m[1]], m[2], m[3].strip()
    if disease == "white mold":
        # 'SEVERITY INDEX R5', 'SEVERITY INDEX R6', then 'SEVERITY R6.5': read as the same index (F11).
        measure = "incidence_pct" if measure in ("incidence", "inc") else "index_0_100"
    elif disease == "sudden death syndrome":
        measure = "index_0_100"
    else:
        measure = {"incidence": "incidence_pct", "inc": "incidence_pct"}.get(measure, "severity_pct")
    stage = None
    if (s := rest.upper()) and STAGE.match(s):
        stage, rest = s, ""
    if m2 := re.fullmatch(r"(\d{1,2})/(\d{1,2})", rest):
        when, rest = date(YEAR, int(m2[1]), int(m2[2])), ""
    elif m2 := re.fullmatch(r"\((\w+)\.? (\d{1,2})\)", rest):
        when, rest = date(YEAR, MONTHS[m2[1]], int(m2[2])), ""
    return Rating(
        "White mold" if disease == "white mold" else "Foliar disease",
        disease,
        measure,
        when,
        stage,
        rest,
        str(heading).strip(),
    )


# ── Reading a sheet ──


@dataclass
class Sheet:
    key: str
    header: list[str]
    plots: list[tuple[int, list[Any]]]  # (row number, values)
    below: list[tuple[int, list[Any]]]  # rows under the plots: units, dates, notes


def read_sheets(path: Path) -> tuple[list[Sheet], list[list[Any]]]:
    """The trial sheets, and the protocol sheet's rows."""
    wb = load_workbook(path, data_only=True)
    protocol: list[list[Any]] = []
    out = []
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        if ws.title == PROTOCOL_SHEET:
            protocol = rows
            continue
        header = [str(h).strip() if h is not None else "" for h in rows[0]]
        plots, below = [], []
        for i, r in enumerate(rows[1:], start=2):
            if not any(clean_value(v) is not None for v in r):
                continue
            (plots if isinstance(r[0], int | float) and r[0] == YEAR else below).append((i, r))
        out.append(Sheet(sheet_key(ws.title), header, plots, below))
    wb.close()
    return out, protocol


# ── Products and programs ──


@dataclass(frozen=True)
class App:
    product: str
    rate: float | None
    unit: str | None
    stage: str | None
    date: date | None = None

    def text(self) -> str:
        rate = f" {self.rate:g} {self.unit or ''}".rstrip() if self.rate is not None else ""
        return f"{self.product}{rate} @ {self.stage or '?'}"


Program = tuple[App, ...]  # () is the untreated check


def label(program: Program) -> str:
    return " fb ".join(a.text() for a in program) if program else "Nontreated"


def product_of(written: str) -> tuple[str, str | None]:
    """A product name as written → (product, a note when it was changed)."""
    name = re.sub(r"\s+", " ", written).strip()
    key = re.sub(r"[\s()]+", " ", name).strip().lower()
    if key.startswith("generic quilt") or key == "azoxyprop":
        brand = re.search(r"\(\s*([^)]+?)\s*\)", name)
        return GENERIC_QUILT, (
            f"'{written.strip()}' → '{GENERIC_QUILT}'"
            + (
                f" (brand as written: {brand[1]})"
                if brand
                else ""
                if key.startswith("generic")
                else " (brand as written: Azoxyprop)"
            )
        )
    written_as = next((k for k in IDENTITIES if k.lower() == key), None)
    if written_as is not None and (known := identity(written_as, YEAR)) is not None:
        return known[0], known[2]
    if key == "quilt":  # the protocol's 'Generic Quilt' (the maintainer, 2026-12-18)
        return GENERIC_QUILT, (
            f"'{name}' → '{GENERIC_QUILT}': written in the protocol's places for the generic Quilt (MS numbers "
            "its treatments by their places in the protocol's list, as the protocol check finds: its 6 and 11 are "
            "the protocol's codes 17 and 20, the generic Quilt at R3 and R5), as 2025 MS wrote 'Quilt' at the "
            "generic's codes; a product with the generic's active ingredients at its code is the generic (the code "
            "rule, DI55); the old Quilt is not sold since Quilt Xcel replaced it in 2010 (the maintainer, 2026-12-18)"
        )
    if key in ("badge", "badge sc"):
        return (
            "Badge SC",
            None if key == "badge sc" else f"'{name}' → 'Badge SC' (the protocol's Badge at 1.5 pt)",
        )
    for p in products():
        if p.lower() == key:
            return p, None if p == name else f"'{written.strip()}' → '{p}'"
    apps, note = treatment(name)
    flat = [p for a in apps for p in a]
    return (
        (flat[0], note) if len(flat) == 1 else (name, f"'{name}' is not in the product list: kept as written")
    )


CONCENTRATION = re.compile(r"(\d+(?:\.\d+)?)\s*fl\.?\s*oz\s*/\s*100\s*gal", re.IGNORECASE)


def rate_of(written: Any) -> tuple[float | None, str | None, str | None]:
    """A rate as written → (value, unit if written, note if unreadable)."""
    text = clean_value(written)
    if text is None:
        return None, None, None
    if isinstance(text, str) and (m := CONCENTRATION.search(text)):
        return float(m[1]), "fl oz/100 gal", None
    rates = parse_rates(text)
    if not rates or len(rates) != 1:
        return None, None, f"rate as written: '{written}'"
    return rates[0][0], rates[0][1], None


def protocol_programs(rows: list[list[Any]]) -> dict[int, Program]:
    """The protocol sheet: code → program, rates in fl oz unless written otherwise."""
    start = next(i for i, r in enumerate(rows) if norm(r[0]) == "trt #") + 1
    out: dict[int, Program] = {}
    for r in rows[start:]:
        if not isinstance(r[0], int | float):
            continue
        code, written, rate, stage = int(r[0]), str(r[1]), r[2], clean_value(r[3])
        if norm(written) in CHECKS:
            out[code] = ()
            continue
        product, _ = product_of(written)
        value, unit, _ = rate_of(rate)
        stages = [s.strip() for s in str(stage).split("+")]
        out[code] = tuple(App(product, value, unit or "fl oz/A", s) for s in stages)
    return out


def protocol_unit(product: str, rate: float, protocol: dict[int, Program]) -> str:
    """The unit of a bare rate: the protocol's, where it gives the product at this rate; else fl oz/A."""
    for prog in protocol.values():
        for a in prog:
            if a.product == product and a.rate == rate:
                return a.unit or "fl oz/A"
    return "fl oz/A"


@dataclass
class Plot:
    row: int
    plot: str
    rep: int
    trt: int | None  # as recorded
    program: Program
    deviation: str | None  # a note saying the plot was sprayed otherwise than planned
    notes: str | None
    values: dict[str, Any]


def applications(
    r: dict[str, Any],
    protocol: dict[int, Program],
    notes: set[str],
    resolve: Callable[[str], tuple[str, str | None]] | None = None,
) -> tuple[Program, bool]:
    """One plot's applications as recorded, cleaned (module docstring); and whether it is the check. `resolve`
    reads a product name (default `product_of`; the protocol check passes one that keeps the name as written)."""
    resolve = resolve or product_of
    slots = []
    for k in (1, 2):
        p, rate, stage = (clean_value(r.get(f"{c}{k}")) for c in ("p", "r", "s"))
        slots.append([p, rate, stage, as_date(r.get(f"d{k}"))])
    (p1, _, s1, _), (p2, r2, s2, _) = slots
    # AL: the first application's timing one column to the right, in 'Application 2 - Product'.
    if (
        p1
        and s1 is None
        and isinstance(p2, str)
        and re.fullmatch(r"R[\d#]", p2)
        and r2 is None
        and s2 is None
    ):
        slots[0][2], slots[1][0] = p2, None
        notes.add("the timing of OxiDate's application one column to the right, in Application 2 - Product")
    if any(isinstance(p, str) and norm(p) in CHECKS for p, *_ in slots) or any(
        p is None and isinstance(s, str) and norm(s) in CHECKS for p, _, s, _ in slots
    ):
        return (), True
    filled = [s for s in slots if s[0] is not None]
    if len(filled) > 1:  # SD: a product name alone (no rate, no timing) beside the plot's application
        stray = [s for s in filled if s[1] is None and s[2] is None]
        if stray and len(stray) < len(filled):
            notes.add(
                "a product name without rate or timing in Application 1, beside the plot's application in "
                "Application 2: read as the one application"
            )
            filled = [s for s in filled if s not in stray]
    out: list[App] = []
    for product, rate, stage, when in filled:
        written = str(product)
        if m := re.match(r"^(.*?)\s*\((\d+(?:\.\d+)?% ai)\)\s*(.*)$", written):  # OH: the rate in the name
            written = m[1]
            if rate is None:
                rate = m[3]
        stage_in_name = None
        if m := re.match(r"^(.*?)\s*\(?\b(R\d(?:\.\d)?)\)?$", written.strip()):  # NE: 'Delaro Complete R5'
            written, stage_in_name = m[1], m[2]
        name, note = resolve(written)
        if note:
            notes.add(note)
        stage = str(stage).strip() if stage is not None else None
        if stage == "R#":
            notes.add("timing 'R#' read as R3 (the same key)")
            stage = "R3"
        if stage_in_name and stage != stage_in_name:
            if stage is not None:
                notes.add(
                    "the timing written in the product's name ('Delaro Complete R5') used where the timing "
                    "column differs (it runs R5, R6, R7, R8 down a treatment's reps: a fill-down)"
                )
            stage = stage_in_name
        stages = [s.strip() for s in stage.split("+")] if stage else [None]
        rates = [x.strip() for x in str(rate).split("+")] if rate is not None and "+" in str(rate) else [rate]
        if len(stages) > 1:  # MI: 'R3 + R5' with '8 + 8'
            notes.add(f"'{product}' at '{stage}', rate '{rate}': two applications")
            if len(rates) == 1:
                rates = rates * len(stages)
        for st, rt in zip(stages, rates, strict=True):
            value, unit, bad = rate_of(rt)
            if bad:
                notes.add(f"{name}: {bad}, left blank")
            if value is not None and unit is None:
                unit = protocol_unit(name, value, protocol)
            out.append(App(name, value, unit, st, when))
    if not out:
        return (App(NOT_RECORDED, None, None, None),), False
    return tuple(out), False


# ── Treatments ──


def fill_missing(programs: list[Program], filled: list[str] | None = None) -> list[Program]:
    """Within one treatment number: a rate or timing missing on some plots, taken from the plots that have it
    (when they agree); `filled` collects what was filled. Programs with different products are left alone."""
    shapes = {tuple(a.product for a in p) for p in programs}
    if len(shapes) != 1 or not programs[0]:
        return programs
    out = [list(p) for p in programs]
    for i in range(len(programs[0])):
        for attr in ("rate", "stage"):
            seen = {getattr(p[i], attr) for p in programs} - {None}
            if len(seen) == 1:
                v = seen.pop()
                for p in out:
                    if getattr(p[i], attr) is None:
                        if filled is not None:
                            filled.append(
                                f"{p[i].product}'s {attr} {v:g}"
                                if attr == "rate"
                                else f"{p[i].product}'s timing {v}"
                            )
                        unit = p[i].unit or next(q[i].unit for q in programs if q[i].rate == v)
                        p[i] = App(
                            p[i].product,
                            v if attr == "rate" else p[i].rate,
                            unit if attr == "rate" else p[i].unit,
                            v if attr == "stage" else p[i].stage,
                            p[i].date,
                        )
    return [tuple(p) for p in out]


def from_protocol(program: Program, protocol: dict[int, Program]) -> tuple[Program, list[str]]:
    """A rate or timing missing from every plot of a treatment: the protocol's, where the protocol has the
    product once."""
    out, notes = [], []
    for a in program:
        uses = {(b.rate, b.unit, b.stage) for p in protocol.values() for b in p if b.product == a.product}
        if (a.rate is None or a.stage is None) and len(uses) == 1:
            rate, unit, stage = uses.pop()
            b = App(
                a.product, a.rate if a.rate is not None else rate, a.unit or unit, a.stage or stage, a.date
            )
            notes.append(f"{a.text()}: rate or timing not recorded on any plot: the protocol's ({b.text()})")
            a = b
        out.append(a)
    return tuple(out), notes


def without_dates(program: Program) -> Program:
    return tuple(App(a.product, a.rate, a.unit, a.stage) for a in program)


def number_treatments(
    key: str, plots: list[Plot], protocol: dict[int, Program], ct: CleanTrial
) -> dict[int, Program]:
    """Each plot's treatment number (Plot.trt is set) → the treatment's program."""
    coded = all(p.trt is None or p.trt in protocol for p in plots) and any(p.trt is not None for p in plots)
    taken = {p.trt for p in plots if p.trt is not None} | (set(protocol) if coded else set())
    programs: dict[int, Program] = {}
    # Numbered plots: resolve disagreements within a number.
    by_trt: dict[int, list[Plot]] = {}
    for p in plots:
        if p.trt is not None:
            by_trt.setdefault(p.trt, []).append(p)
    for trt, ps in sorted(by_trt.items()):
        groups: dict[str | None, list[Plot]] = {}
        for p in ps:
            groups.setdefault(p.deviation, []).append(p)
        for dev, gs in groups.items():
            filled: list[str] = []
            progs = fill_missing([without_dates(p.program) for p in gs], filled)
            if filled:
                ct.note(
                    f"trt {trt}: {len(filled)} plots without {', '.join(sorted(set(filled)))} where the "
                    "treatment's other plots have it: filled from them (DI48)",
                    "corrected",
                )
            if len({*progs}) > 1 and coded and trt in protocol and protocol[trt] in progs:
                odd = sorted(p.plot for p, g in zip(gs, progs, strict=True) if g != protocol[trt])
                ct.note(
                    f"trt {trt}: plots {', '.join(odd)} recorded as "
                    f"{'; '.join(sorted({label(g) for g in progs if g != protocol[trt]}))}, the others as the "
                    f"protocol's {label(protocol[trt])}: all read as the protocol's (a fill-down in the timing "
                    "column; DI48)",
                    "corrected",
                )
                progs = [protocol[trt]] * len(gs)
            variants = Counter(progs)
            for n, (prog, _) in enumerate(variants.most_common()):
                number = trt
                if dev is not None or n > 0 or trt in programs:
                    number = max(taken) + 1
                    taken.add(number)
                    why = (
                        f"its plots' note: '{dev}'"
                        if dev is not None
                        else f"trt {trt} is also {label(programs.get(trt) or variants.most_common()[0][0])}"
                    )
                    ct.note(
                        f"trt {trt}'s plots with {label(prog)} ({why}): numbered {number} (DI48)", "corrected"
                    )
                programs[number] = prog
                for p, g in zip(gs, progs, strict=True):
                    if g == prog:
                        p.trt = number
    # Unnumbered plots: the protocol's code for their program, else a new number.
    unnumbered: dict[Program, list[Plot]] = {}
    for p in plots:
        if p.trt is None:
            unnumbered.setdefault(without_dates(p.program), []).append(p)
    named: list[str] = []
    for prog, ps in unnumbered.items():
        code = next((c for c, q in protocol.items() if q == prog and c not in programs), None)
        how = "the protocol's code for the program"
        if code is None and (key, label(prog)) in NUMBERS:
            code, how = NUMBERS[(key, label(prog))]
        if code is None:
            code = max(taken | set(protocol)) + 1
            how = "the next number after the protocol's codes"
        taken.add(code)
        programs[code] = prog
        for p in ps:
            p.trt = code
        named.append(f"{code} {label(prog)} ({how})")
    if named:
        ct.note(
            f"treatments without a number in the sheet, numbered: {'; '.join(sorted(named, key=lambda s: int(s.split()[0])))} (DI48)",
            "corrected",
        )
    # Rates and timings missing on every plot of a treatment.
    for trt, prog in programs.items():
        fixed, notes = from_protocol(prog, protocol)
        for n in notes:
            ct.note(f"trt {trt}: {n} (DI48)", "corrected")
        programs[trt] = fixed
    return programs


# ── A trial ──


def as_number(v: Any) -> tuple[float | None, str | None]:
    """'30 inch' → 30, '140,00 seeds/A' → 140000 (a typo for 140,000), '140k' → 140000; a note if changed."""
    v = clean_value(v)
    if v is None or isinstance(v, int | float):
        return v, None
    text = str(v).strip()
    if m := re.fullmatch(r"(\d+)k", text, re.IGNORECASE):
        return float(m[1]) * 1000, f"'{text}' read as {float(m[1]) * 1000:g}"
    if m := re.fullmatch(r"(\d{2,3}),(\d{2,3})\s*seeds/A", text, re.IGNORECASE):
        value = float(m[1]) * 1000
        return value, f"'{text}' read as {value:g} (a digit short of {m[1]},000)"
    if m := re.match(r"^(\d+(?:\.\d+)?)\s*(inch|in\b|')", text, re.IGNORECASE):
        return float(m[1]), f"'{text}' read as {m[1]}"
    try:
        return float(text), None
    except ValueError:
        return None, f"'{text}' is not a number: left blank"


def yes_no(v: Any) -> tuple[str | None, str | None]:
    text = norm(v)
    if text in ("yes", "y"):
        return "Yes", None
    if text in ("no", "n"):
        return "No", None
    if text == "none":
        return "No", "'None' read as No"
    return None, None if not text else f"'{v}' left blank"


def below_pairs(below: list[tuple[int, list[Any]]]) -> list[tuple[int, int, str, Any]]:
    """Rows under the plots → (row, column, label, the value to its right) for each labelled cell."""
    out = []
    for i, r in below:
        for j, v in enumerate(r):
            if isinstance(v, str) and v.strip() and j + 1 < len(r) and clean_value(r[j + 1]) is not None:
                out.append((i, j, v.strip(), r[j + 1]))
    return out


def coordinate(text: Any) -> float | None:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([NSEW])", str(text).strip())
    if not m:
        return None
    return float(m[1]) * (-1 if m[2] in "SW" else 1)


def plot_rows(sheet: Sheet) -> tuple[list[str | Rating | None], list[dict[str, Any]]]:
    """Each column's field (HEADINGS, SHIFTED, a Rating, or None for Source extras), and the plot rows as dicts
    by field ('_row' the sheet row)."""
    shifted = SHIFTED.get(sheet.key[:2], {})
    fields: list[str | Rating | None] = []
    dates_row = next((r for _, r in sheet.below if norm(r[0]) == "date obj"), None)
    for j, h in enumerate(sheet.header):
        n = norm(h)
        if n in shifted:
            fields.append(shifted[n])
        elif rating := rating_of(h, as_date(dates_row[j]) if dates_row and j < len(dates_row) else None):
            fields.append(rating)
        else:
            fields.append(HEADINGS.get(n))
    rows = []
    for i, values in sheet.plots:
        r: dict[str, Any] = {"_row": i}
        for f, v in zip(fields, values, strict=False):
            if isinstance(f, str) and f not in r:
                r[f] = v
        rows.append(r)
    return fields, rows


def convert(sheet: Sheet, protocol: dict[int, Program]) -> CleanTrial:
    key = sheet.key
    fields, rows = plot_rows(sheet)

    first = rows[0]
    state = STATES.get(norm(first["state"]), str(first["state"]).strip())
    written = str(first["location"]).strip()
    town, site = STATIONS.get((state, written), (written, None))
    trial: Row = {"year": YEAR, "state": state, "county": str(first["county"]).strip(), "location": town}
    if site:
        trial["site"] = site
    trial["trial_type"] = "uniform"
    trial["reps"] = max(int(r["rep"]) for r in rows)
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, SOURCE, TOOL)
    ct.note(f"sheet {key}, rows {rows[0]['_row']}–{rows[-1]['_row']}")
    if state != first["state"]:
        ct.note(f"state '{first['state']}' → {state}", "corrected")
    if site:
        ct.note(
            f"location '{written}' is the station: town {town} (the site's 2024–25 trials), site {site}",
            "corrected",
        )
    extras = ct.extras
    notes: set[str] = set()
    trial_notes: list[str] = []

    # Trial details repeated on every row: the most common value.
    def detail(name: str, raw: bool = False) -> Any:
        values = [r.get(name) for r in rows]
        counts = Counter(
            show(v) for v in values if (str(v).strip() if raw and v is not None else clean_value(v))
        )
        if not counts:
            return None
        top = counts.most_common(1)[0][0]
        heading = heading_of(sheet, fields, name)
        if len(counts) == len(rows) > 2:
            ct.note(
                f"{heading} runs {show(values[0])}, {show(values[1])} … {show(values[-1])} down the rows (a fill-down "
                "series): left out, every row's in Source extras (DI48)",
                "corrected",
            )
            top = None
        elif len(counts) > 1:
            ct.note(
                f"{heading} differs between the trial's rows ({', '.join(f'{v} ×{c}' for v, c in counts.items())}): "
                f"{top}, the most common, used; every row's in Source extras (DI48)",
                "corrected",
            )
        if len(counts) > 1:
            for r in rows:
                extras.append({"source_row": r["_row"], "column": heading, "value": show(r.get(name))})
        return next((v for v in values if show(v) == top), None)

    code = detail("trial")
    trial["legacy_id"] = f"2026 workbook, sheet {key}" + (f", trial {code}" if code is not None else "")
    trial["hybrid_variety"] = clean_value(detail("variety"))
    trial["planting_date"] = as_date(detail("planting"))
    for name, fid in (("irrigated", "irrigated"), ("inoculated", "inoculated")):
        value, note = yes_no(detail(name, raw=True))
        trial[fid] = value
        if note:
            ct.note(f"{name.capitalize()}: {note}", "corrected")
    width, note = as_number(detail("row_width"))
    if key.startswith("NE") and width == 10:
        trial["plot_width_ft"] = 10.0
        ct.note(
            "'Row width' 10 read as the plot width in feet (NE-1's notes: \"Plot width (ft): 10'\"; the site's "
            "2025 trials had 30-inch rows): row spacing left blank (F12)",
            "corrected",
        )
    else:
        trial["row_spacing_in"] = width
        if note:
            ct.note(f"Row width: {note}", "corrected")
    harvested = as_date(detail("harvest"))
    seeding, note = as_number(detail("seeding"))
    trial["seeding_rate"] = seeding
    if note:
        ct.note(f"Seeding rate: {note}", "corrected")

    # Below the plots (NE): coordinates, seeding rate, previous crop, application dates, notes.
    app_dates: dict[str, date] = {}
    for _i, _j, text, value in below_pairs(sheet.below):
        t = norm(text).rstrip(":")
        if t == "latitude":
            trial["latitude"] = coordinate(value)
        elif t == "longitude":
            trial["longitude"] = coordinate(value)
        elif t == "seeding rate" and trial.get("seeding_rate") is None:
            trial["seeding_rate"], note = as_number(value)
            ct.note(f"seeding rate from the notes below the plots: {note or value}")
        elif t == "previous crop":
            trial["previous_crop"] = str(value).strip().lower()
        elif STAGE.match(text) and isinstance(value, datetime):
            app_dates[text] = value.date()
        elif t in ("emergence date", "induce", "nozzle", "carrier volume"):
            v = value.date().isoformat() if isinstance(value, datetime) else str(value).strip()
            trial_notes.append(f"{text.rstrip(':')}: {v}")
    for i, r in sheet.below:
        for j, v in enumerate(r):
            if clean_value(v) is not None:
                text = v.date().isoformat() if isinstance(v, datetime) else str(v)
                extras.append({"source_row": i, "column": f"below the plots, column {j + 1}", "value": text})
                if isinstance(v, str) and re.search(r"lodging :|missing yield", v, re.IGNORECASE):
                    trial_notes.append(re.sub(r"\s+", " ", v).strip())
    if any(t.startswith(("Induce", "Nozzle", "Carrier")) for t in trial_notes):
        ct.note(
            "the spray setup given once below the plots (Induce 0.25% v/v, nozzle, carrier volume): in the "
            "trial notes, not as an adjuvant row in every treatment (no other trial records its adjuvant)"
        )
    for r in rows:
        note = clean_value(r.get("notes"))
        if note and TRIAL_NOTE.search(str(note)):
            trial_notes.append(str(note).strip())
            r["notes"] = None
            for st, mo, d, y in APP_DATES.findall(str(note)):
                app_dates[st] = date(int(y), int(mo), int(d))
    trial["notes"] = "; ".join(dict.fromkeys(trial_notes)) or None

    # Plots and their programs.
    plots: list[Plot] = []
    for r in rows:
        program, _ = applications(r, protocol, notes)
        note = clean_value(r.get("notes"))
        trt = clean_value(r.get("trt"))
        number = int(trt) if isinstance(trt, int | float) else None
        if trt is not None and number is None and key[:2] not in SHIFTED:
            notes.add(f"treatment number '{trt}' read as none")
        plots.append(
            Plot(
                r["_row"],
                str(int(r["plot"])) if isinstance(r["plot"], float | int) else str(r["plot"]),
                int(r["rep"]),
                number,
                program,
                str(note).strip() if note and DEVIATION.search(str(note)) else None,
                str(note).strip() if note else None,
                r,
            )
        )
    plot_dates = {(a.stage, a.date) for p in plots for a in p.program if a.date and a.stage}
    by_stage = {s: {d for st, d in plot_dates if st == s} for s, _ in plot_dates}
    for s, ds in by_stage.items():
        if len(ds) == 1 and s not in app_dates:
            app_dates[s] = ds.pop()
    if app_dates:
        ct.note(
            "application dates by growth stage from the sheet (its notes, or the plots' dates): "
            + ", ".join(f"{s} {d.isoformat()}" for s, d in sorted(app_dates.items()))
        )
    for n in sorted(notes):
        ct.note(n)
    notes.clear()
    programs = number_treatments(key, plots, protocol, ct)
    for trt, prog in sorted(programs.items()):
        dev = next((p.deviation for p in plots if p.trt == trt and p.deviation), None)
        name = label(prog) + (f" (as applied; the plots' note: '{dev}')" if dev else "")
        if not prog:
            ct.treatments.append({"trt": trt, "trt_label": name, "product": "Nontreated"})
            continue
        dates = {a.stage: a.date for p in plots if p.trt == trt for a in p.program if a.date}
        for n, a in enumerate(prog, start=1):
            ct.treatments.append(
                {
                    "trt": trt,
                    "trt_label": name,
                    "application": n,
                    "product": a.product,
                    "rate": a.rate,
                    "rate_unit": a.unit,
                    "growth_stage": a.stage,
                    "application_date": dates.get(a.stage) or (app_dates.get(a.stage) if not dev else None),
                    "notes": "products not recorded in the sheet (F9)" if a.product == NOT_RECORDED else None,
                }
            )

    # Plots, harvests, ratings, extras.
    foliar: list[Row] = []
    white: list[Row] = []
    for p in plots:
        r = p.values
        ct.plots.append({"plot": p.plot, "rep": p.rep, "trt": p.trt, "notes": p.notes})
        y = clean_value(r.get("yield"))
        ct.harvests.append(
            {
                "plot": p.plot,
                "harvest": 1,
                "harvest_date": harvested,
                "yield_bu_a": float(y) if isinstance(y, int | float) else None,
            }
        )
        merged: dict[tuple[str, str, date | None, str | None], Row] = {}
        for f, v in zip(fields, sheet_row(sheet, p.row), strict=False):
            if not isinstance(f, Rating):
                continue
            value = clean_value(v)
            if value is None:
                continue
            if not isinstance(value, int | float):
                notes.add(f"rating '{v}' in {f.heading} is not a number: left out")
                continue
            k = (f.sheet, f.disease, f.date, f.stage)
            row = merged.setdefault(
                k,
                {"plot": p.plot, "date": f.date, "growth_stage": f.stage}
                | ({"disease": f.disease} if f.sheet == "Foliar disease" else {}),
            )
            row[f.measure] = float(value)
        for (sh, *_), row in merged.items():
            (foliar if sh == "Foliar disease" else white).append(row)
        for j, f in enumerate(fields):
            value = clean_value(sheet_row(sheet, p.row)[j]) if j < len(sheet_row(sheet, p.row)) else None
            if f is None and value is not None:
                text = value.date().isoformat() if isinstance(value, datetime) else str(value)
                extras.append({"source_row": p.row, "plot": p.plot, "column": sheet.header[j], "value": text})
    if any(f.date is None and f.stage is None for f in fields if isinstance(f, Rating)) and (foliar or white):
        ct.note("ratings without a date or growth stage where the heading gives neither (F6)")
    qualified = sorted({f.heading for f in fields if isinstance(f, Rating) and f.qualifier})
    if qualified:
        ct.note(f"rating headings with a qualifier, kept here: {'; '.join(qualified)}")
    order = {"frogeye leaf spot": 0, "Septoria brown spot": 1, "Cercospora leaf blight": 2, "target spot": 3}
    foliar.sort(key=lambda x: (order.get(x["disease"], 9), x["disease"], x["date"] or date.min))
    white.sort(key=lambda x: (x["growth_stage"] or "", x["date"] or date.min))
    if foliar:
        ct.ratings["Foliar disease"] = foliar
    if white:
        ct.ratings["White mold"] = white
    rate_scale(ct)  # before the 0s for unrated diseases: those are not scores
    zero_unrated(ct)  # foliar diseases only: white mold is not read as 0 where unrated (DI50)
    for heading in [f.heading for f in fields if isinstance(f, Rating) and f.disease == "white mold"][-1:]:
        if "index" not in heading.lower():
            ct.note(
                f"'{heading}' read as the disease index (0–100), like the earlier stages' 'SEVERITY INDEX' "
                "columns: its values are on that scale, not 0–3 (F11)",
                "corrected",
            )
    for n in sorted(notes):
        ct.note(n)
    missing = sum(1 for h in ct.harvests if h["yield_bu_a"] is None)
    if missing:
        ct.note(f"{missing} plots without a yield ('.', 'NA' or blank)")
    return ct


def sheet_row(sheet: Sheet, row: int) -> list[Any]:
    return next(v for i, v in sheet.plots if i == row)


def show(v: Any) -> str:
    return v.date().isoformat() if isinstance(v, datetime) else str(v).strip()


def heading_of(sheet: Sheet, fields: list[Any], name: str) -> str:
    return next((sheet.header[j] for j, f in enumerate(fields) if f == name), name)


def trials() -> list[CleanTrial]:
    sheets, protocol_rows = read_sheets(SOURCE)
    protocol = protocol_programs(protocol_rows)
    out = [convert(s, protocol) for s in sheets]
    base = {id(t): f"{YEAR}_{t.trial['state']}_{slug(t.trial['location'])}" for t in out}
    counts = Counter(base.values())
    seen: Counter[str] = Counter()
    for t in out:
        b = base[id(t)]
        seen[b] += 1
        t.trial["trial_id"] = b if counts[b] == 1 or seen[b] == 1 else f"{b}_{seen[b]}"
    return out


def main(argv: list[str]) -> int:
    force = "--force" in argv
    only = {a for a in argv if not a.startswith("--")}  # trial IDs: write only these
    totals: Counter[str] = Counter()
    made = trials()
    if unknown := only - {t.trial["trial_id"] for t in made}:
        print(f"no such trials: {sorted(unknown)}")
        return 1
    for t in made:
        if only and t.trial["trial_id"] not in only:
            continue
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
    print(f"soybean_foliar_uft_2026: {dict(totals)} from {len(made)} sheets")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
