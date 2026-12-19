"""Soybean foliar disease uniform fungicide trials, 2022–2025 → data template.

    uv run python -m curation.adapters.soybean_foliar_uft [--force] [TRIAL_ID ...]

With trial IDs, only those trials' workbooks are written (the rest are still converted, to number them).

Source: data/soybean-foliar/raw/2022-2025_uniform-trials_plots.xlsx, the original analyst's pipeline input:
one sheet, one row per plot, 91 environments (trials), in the layout of the white mold environment files
(adapters/soybean_environments.py): up to two applications as product / rate / growth stage, the trial's
own treatment number, the analyst's program label and ID (formulas), one column per disease rated, yield,
and trial details repeated on every row. No rating dates, growth stages at rating, or harvest moisture.

First, the errors the cooperators' workbooks show are corrected in the source rows (`soybean_foliar_corrections`,
DI54: 2023 WI's layout, diseases in the wrong column or from the wrong rating, NE's dry-matter yields …); each
change is in the trial's Provenance, the value replaced in Source extras, the workbook among its sources. The
2025 template adds what the pipeline input lacks (`SUPPLEMENTS`: 2025 KY's dated ratings, Phyto ratings and
other columns in Source extras, the cooperators' notes as the trial's notes).

What the conversion does, recorded in each file's Provenance sheet (problems: DI41–DI46):
- trials: one per environment; location as the town (underscores to spaces, the `_1`, `_2` that number
  several trials at a site dropped; the trial ID numbers them instead); five rows whose location and county
  are swapped or misspelt are corrected (LOCATIONS); trial details that vary between a trial's rows (two
  Excel fill-down errors) take the first row's value, every row's value kept in Source extras;
- treatments: the file's own numbers; where one number carries two different programs (2025 MO Columbia),
  the second gets the next free number; tank mixes ('Echo+Folicur+Topsin', '36+4+20') split into one row
  per product, each name through schema/aliases.csv; the products the 2022–23 cooperators' workbooks
  identify (IDENTITIES, DI54: 'Topguard' Topguard EQ, 'Echo' Echo 720, 'Equus' Equus 720 SST, 'Topsin'
  Topsin 4.5 FL) read so in every year, 2024–26 an inference pending F5; names the product list can't pin
  down (Revylok, Fortuna 75 WDG, SYG-1001) kept as written (DI43); 2025's 'Badge' is Badge SC and 'Oxidate'
  OxiDate 2.0 by the 2025 protocol (PROTOCOL_IDENTITIES: one protocol within a year, the maintainer); where the
  2024 or 2025 template gives the plot's code and the cooperator wrote the code's product, a name of it or a
  product with its active ingredients, the protocol's product and its master code (`by_protocol`, the code rule,
  DI55: 2025 NC's and AR's Quilt Xcel at the generic Quilt's codes 6 and 9 are the generic, 25/26 → 17/20); a
  trial without codes keeps what it wrote (2025 OK, PA Landisville: Quilt Xcel), said so in its Provenance;
- rate units: the column is 'oz/ac'; a liquid product's ounces are read as fl oz/A, a dry one's as oz/A
  (from IDENTITIES, the product's label units or formulation, else AS_WRITTEN_UNITS); written units
  ('1.5 pts') kept; OxiDate's 128 is a concentration, fl oz/100 gal of water (CONCENTRATIONS, F10);
- the at-planting timing '2x0' → growth stage 'planting', method 2x0;
- plots: numbers as recorded; missing ('.') or repeated numbers → R<rep>-T<trt> for every plot concerned,
  the recorded number kept in Source extras (DI42);
- ratings: each disease column → Foliar disease rows (FLS, SBS, CLB, rust, target spot as Severity (%),
  SDS as Disease index), without rating dates (not in the source); the scales are as the file gives them,
  inferred per trial (or as the trial's workbook states it, DI54) and class scores converted to % (`common.rate_scale`,
  DI51); a disease without a value on any plot is 0 on every plot (but those rated in a form we can't use, DI54)
  (`common.zero_unrated`, DI50: the teams scout for every disease and leave the ones not found blank), a trial
  with no rating 0 for every disease; blanks in a disease's column stay blank;
- the analyst's program label and ID per plot to Source extras.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from functools import cache
from pathlib import Path
from typing import Any

from curation.adapters.common import (
    DATA,
    CleanTrial,
    Row,
    as_date,
    clean_value,
    collected,
    is_liquid,
    parse_rates,
    rate_scale,
    slug,
    treatment,
    write,
    zero_unrated,
)
from curation.adapters.soybean_environments import num, read
from curation.adapters.soybean_foliar_corrections import (
    KEEP_BLANK,
    TEMPLATES,
    Change,
    CodedPlot,
    coded_plots,
    correct,
    master_rows,
    protocol_rows,
    supplement,
)
from curation.protocol import SAME, Program, code_for, compare, is_protocol_product, program, stages
from curation.schema import aliases, products, system_spec
from curation.validate import validate

OTHER_CONCENTRATION = "same actives, other concentration"  # `protocol.compare`: another product
TOOL = "adapters/soybean_foliar_uft.py"
SYSTEM = "soybean-foliar"
SOURCE = DATA / "soybean-foliar/raw/2022-2025_uniform-trials_plots.xlsx"
OUT = DATA / "soybean-foliar/clean"

TRT = "Trt - Environement Specific"  # sic
CHECKS = {"non-treated", "nontreated", "untreated", "control"}
# Disease columns → (disease, rating column).
DISEASES = {
    "FLS Severity": ("frogeye leaf spot", "severity_pct"),
    "SBS Severity": ("Septoria brown spot", "severity_pct"),
    "CLB Severity": ("Cercospora leaf blight", "severity_pct"),
    "Rust Severity": ("soybean rust", "severity_pct"),
    "Target Spot Severity": ("target spot", "severity_pct"),
    "SDS Index": ("sudden death syndrome", "index_0_100"),
}
# Trial details repeated on every row: (source column, trial field).
TRIAL_FIELDS = {
    "Seed Variety": "hybrid_variety",
    "PlantingDate": "planting_date",
    "Row Width (in)": "row_spacing_in",
    "SeedingRate (seeds/ac)": "seeding_rate",
    "Irrigated": "irrigated",
    "Inoculated": "inoculated",
}
# (year, state, location as written) → (town, county): location and county swapped, or misspelt (DI45).
LOCATIONS = {
    (2023, "NC", "Edgecombe"): ("Rocky Mount", "Edgecombe"),
    (2024, "NC", "Rocky_Mount"): ("Rocky Mount", "Edgecombe"),
    (2025, "NC", "Edgecomb"): ("Rocky Mount", "Edgecombe"),
    (2025, "DE", "Sussex"): ("Georgetown", "Sussex"),
    (2025, "PA", "Centre"): ("Rock Springs", "Centre"),
    (2025, "PA", "Lancaster"): ("Landisville", "Lancaster"),
    (2025, "OK", "Payne"): ("Perkins", "Payne"),  # DI47: county 'Perkins', location 'Payne'
}
# Products the 2022–23 cooperators' workbooks identify (DI54, F5): name as written → (product, rate unit, the
# workbooks' evidence). One protocol, so read so in every year 2022–26; for 2024–26 an inference until F5 is
# answered. Soybean foliar only: the 2009–16 white mold trials' 'Topguard' is flutriafol alone (the product
# 'Topguard') and their 'Topsin' follows its unit, so the global aliases stay as they are. Brands as written
# ('Echo', 'Equus'): pooling equivalent generics is the consumer's choice, not curation's.
IDENTITIES: dict[str, tuple[str, str, str]] = {
    "Topguard": (
        "Topguard EQ",
        "fl oz/A",
        "the 2022–23 workbooks that name it write Topguard EQ (WI's protocol, among others)",
    ),
    "Echo": (
        "Echo 720",
        "fl oz/A",
        "the 2022–23 workbooks write the 36 fl oz chlorothalonil of the Echo + Folicur + Topsin mix as a 720 SC "
        "(Equus 720 in MS, ND, LA, MO, NC; Chlorothalonil in WI): the 720, in fl oz/A, the brand as written",
    ),
    "Equus": (
        "Equus 720 SST",
        "fl oz/A",
        "the 2022–23 workbooks write the 36 fl oz chlorothalonil of the Echo + Folicur + Topsin mix as Equus 720 "
        "(MS, ND, LA, MO, NC): a 720 SC, in fl oz/A",
    ),
    "Topsin": (
        "Topsin 4.5 FL",
        "fl oz/A",
        "the 2022–23 workbooks write 'Topsin' at 20 as Topsin 4.5 FL in fl oz/A (IA, IN, SD, IL; WI 'Topsin M "
        "SC'), not the dry Topsin M the global alias gives",
    ),
}
# Names of 2025 settled by the 2025 protocol's treatment list (the 2025 template's 'Trt List and Codes') or by the
# maintainer (2026-12-18), on the rule that within a year the trials follow one protocol: name → (product, rate
# unit or None to keep the written one, why). Where a cooperator's code says which product a plot had, the code
# rule decides (`by_protocol`, DI55: NC's and AR's Quilt Xcel at the generic Quilt's codes are the generic).
PROTOCOL_IDENTITIES: dict[str, tuple[str, str | None, str]] = {
    "Badge": (
        "Badge SC",
        "pt/A",
        "the protocol's 'Badge' at 1.5 pt is Badge SC, as the 2026 sheets write it (DI48); the 2025 trials follow "
        "the same protocol (the maintainer, 2026-12-18)",
    ),
    "Oxidate": (
        "Oxidate 2.0",
        None,
        "the 2025 protocol's treatment list names 'Oxidate 2.0' at '128 floz/100 gal of water', as the 2026 "
        "sheets do",
    ),
}
IDENTITY_UNITS = {product: unit for product, unit, _ in IDENTITIES.values()}
IDENTITY_UNITS |= {product: unit for product, unit, _ in PROTOCOL_IDENTITIES.values() if unit}
IDENTITIES_INFERRED_FROM = 2024  # later years: the 2022–23 workbooks' reading carried forward, pending F5


def identity(name: str, year: int) -> tuple[str, str, str] | None:
    """A name the 2022–23 workbooks (`IDENTITIES`) or the 2025 protocol (`PROTOCOL_IDENTITIES`) identify →
    (product, rate unit, note for the trial's provenance)."""
    if name in PROTOCOL_IDENTITIES and year >= 2025:
        product, unit, why = PROTOCOL_IDENTITIES[name]
        return product, unit or "", f"'{name}' → '{product}': {why} (DI43, F5)"
    if name not in IDENTITIES:
        return None
    product, unit, why = IDENTITIES[name]
    note = f"'{name}' → '{product}', rate in {unit}: {why} (DI54, F5)"
    if year >= IDENTITIES_INFERRED_FROM:
        note += f"; for {year} inferred from the 2022–23 workbooks (one protocol), pending F5 (DI43)"
    return product, unit, note


GENERIC_QUILT = "azoxystrobin & propiconazole (generic)"
# The generic azoxystrobin + propiconazole as the sheets write it (the maintainer, 2026-12-18: one product): the
# protocols' 'Generic Quilt' (2025's 'Generic Quite' a typo), 'Generic Quilt Xcel' (AR 2025: a generic of Quilt
# Xcel), and the brands Tigris Azoxyprop, AzoxyProp and Trevo P.
GENERIC_NAMES = re.compile(r"generic qui(?:lt|te)\b.*|(?:tigris )?azoxy ?prop|trevo p", re.IGNORECASE)
# Misspellings in the cooperators' sheets → the name meant.
SPELLINGS = {
    "marivis top": "Miravis Top",
    "top guard": "Topguard",
    "equus720": "Equus",
    "equus 720": "Equus",
    "affliance": "Affiance",  # the master code list's 16
}


def product_name(written: str, year: int) -> str | None:
    """A product name as a soybean foliar sheet writes it → the product it is (the generic Quilt's names,
    `IDENTITIES` and `PROTOCOL_IDENTITIES`, the product list and its aliases, any case); None when the list can't
    tell. For the protocol check and the code rule (`curation.protocol`): not how the adapters read names."""
    name = re.sub(r"\s+", " ", str(written)).strip()
    if GENERIC_NAMES.fullmatch(name):
        return GENERIC_QUILT
    name = SPELLINGS.get(name.lower(), name)
    key = name.lower()
    known = next((k for k in (*IDENTITIES, *PROTOCOL_IDENTITIES) if k.lower() == key), None)
    if known is not None and (found := identity(known, year)) is not None:
        return found[0]
    if (p := next((p for p in products() if p.lower() == key), None)) is not None:
        return p
    alias = next((t for a, t in aliases().items() if a.lower() == key), None)
    if alias and " + " not in alias and " fb " not in alias and alias in products():
        return alias
    return None


# ── The code rule (DI55) ──
# Where the cooperator recorded the protocol's code and wrote the protocol's product, a name of it or a product with
# its active ingredients, the treatment is the protocol's product (the maintainer, 2026-12-18: the code decides;
# `curation.protocol`); a product with other active ingredients is a substitution and stays as written, and so
# does every product of a trial without codes. The 2024 and 2025 templates hold the codes for 24 of 2025's trials
# and all of 2024's; the compiled sheet the adapter reads has products as the compiler named them.


@cache
def _codes(year: int) -> tuple[list[CodedPlot], dict[int, Program], dict[int, Program]]:
    """The year's template plots, its protocol and the master code list, programs with names as written."""
    resolve = lambda name: product_name(name, year)  # noqa: E731
    protocol = {c: program(n, r, s, resolve)[0] for c, n, r, s in protocol_rows(TEMPLATES[year])}
    master = {c: program(n, r, s, resolve)[0] for c, n, r, s in master_rows()}
    return coded_plots(year), protocol, master


def template_plots(year: int, state: str, rows: list[Row]) -> dict[int, CodedPlot]:
    """Each source row's plot in the year's template (by row index): the state sheet most of whose plots have the
    rows' plot numbers and yields (to 0.06 bu/A), then within it the plot of that number and yield, or of that
    number alone where only one has it (a sheet can hold several trials: ND's four, NC's two)."""
    plots = [p for p in _codes(year)[0] if p.year == year and p.state == state]

    def same(p: CodedPlot, r: Row) -> bool:
        y = num(r.get("Yield (bu/ac)"))
        return p.plot == num(r.get("Plot")) and (
            (y is None and p.yield_bu_a is None)
            or (y is not None and p.yield_bu_a is not None and abs(y - p.yield_bu_a) <= 0.06)
        )

    groups: dict[str, list[CodedPlot]] = {}
    for p in plots:
        groups.setdefault(p.sheet, []).append(p)
    votes = {g: sum(any(same(p, r) for p in ps) for r in rows) for g, ps in groups.items()}
    if not votes or max(votes.values()) < len(rows) // 2:
        return {}
    best = groups[max(votes, key=votes.__getitem__)]
    out = {}
    for i, r in enumerate(rows):
        hits = [p for p in best if same(p, r)] or [p for p in best if p.plot == num(r.get("Plot"))]
        if len(hits) == 1:
            out[i] = hits[0]
    return out


def by_protocol(
    key: tuple[int, str, str], rows: list[Row]
) -> tuple[list[tuple[Change, Any]], list[str], Path | None]:
    """The code rule on a trial's source rows, applied in place: (change, value replaced) for each product (and
    master code) it changes, notes for the trial's provenance, and the template the codes come from."""
    year, state, _ = key
    if year not in TEMPLATES:
        return [], [], None
    resolve = lambda name: product_name(name, year)  # noqa: E731
    _, protocol, master = _codes(year)
    coded = template_plots(year, state, rows)
    path = TEMPLATES[year]
    done: list[tuple[Change, Any]] = []
    notes: list[str] = []
    uncoded: set[str] = set()
    used = {int(num(r[TRT])): apps_of(r) for r in rows}
    for i, r in enumerate(rows):
        cp = coded.get(i)
        if cp is None or cp.code not in protocol:
            # No code: as written. Say so where the product has a protocol product's active ingredients.
            for k in (1, 2):
                name, stage = (
                    r.get(f"Application {k} - Product"),
                    clean_value(r.get(f"Application {k} - growth stage")),
                )
                for want in protocol.values():
                    q = next((x for x in want if x.stage == stage), None)
                    if name and q and compare(str(name), q.name, resolve) == "same active ingredients":
                        uncoded.add(f"'{name}' at {stage} (the protocol's {resolve(q.name) or q.name} there)")
            continue
        want = protocol[cp.code]
        have, _ = program(cp.fungicide, cp.rate, cp.timing, resolve)
        pw, pq = list(dict.fromkeys(x.name for x in have)), list(dict.fromkeys(x.name for x in want))
        if (
            have
            and len(pw) == len(pq)
            and (not stages(have) or stages(have) == stages(want))
            and (kinds := [compare(a, b, resolve) for a, b in zip(pw, pq, strict=True)])
            and OTHER_CONCENTRATION in kinds
            and all(k == OTHER_CONCENTRATION or k in SAME for k in kinds)
        ):
            # The same actives at another concentration (KY's OxiDate 5.0 at OxiDate 2.0's code): another product,
            # so the cooperator's, not the protocol's (the maintainer, 2026-12-18: a program of its own).
            for k in (1, 2):
                col = f"Application {k} - Product"
                cell = clean_value(r.get(col))
                if cell is None or str(cell).lower() in CHECKS:
                    continue
                parts = [x.strip() for x in str(cell).split("+")]
                if len(parts) != len(pw):
                    continue
                new = [
                    (resolve(a) or a) if kind == OTHER_CONCENTRATION else x
                    for x, a, kind in zip(parts, pw, kinds, strict=True)
                ]
                if new != parts:
                    why = (
                        f"the cooperator's sheet gives '{' + '.join(pw)}' at the protocol's code {cp.code} (its "
                        f"'{' + '.join(pq)}'): the same active ingredients at another concentration, another product, "
                        f"so the cooperator's (the maintainer, 2026-12-18: its own program); the compiled sheet's "
                        f"'{cell}' read so ({year} template, sheet '{cp.sheet}') (DI55)"
                    )
                    done.append((Change(r, col, "+".join(new), why), cell))
                    r[col] = "+".join(new)
            continue
        if (
            not have
            or len(pw) != len(pq)
            or not all(is_protocol_product(a, b, resolve) for a, b in zip(pw, pq, strict=True))
            or (stages(have) and stages(have) != stages(want))
        ):
            continue  # a substitution, another program or another timing: as written
        changed = []
        for k in (1, 2):
            col = f"Application {k} - Product"
            cell = clean_value(r.get(col))
            if cell is None or str(cell).lower() in CHECKS:
                continue
            parts = [x.strip() for x in str(cell).split("+")]
            if len(parts) != len(pq):
                continue
            new = [
                (resolve(q) or q) if resolve(x) != resolve(q) and is_protocol_product(x, q, resolve) else x
                for x, q in zip(parts, pq, strict=True)
            ]
            if new != parts:
                changed.append((col, cell, "+".join(new)))
        if not changed:
            continue
        code = code_for(want, master, resolve)
        old_code = int(num(r[TRT]))
        if code is not None and code != old_code and code in used and used[code] != apps_of(r):
            code = None  # the trial has the master code for another program: the number stays
        renumber = code is not None and code != old_code
        protocol_names = " + ".join(resolve(q) or q for q in pq)
        why = (
            f"the cooperator's sheet gives the protocol's code {cp.code} (its '{' + '.join(pq)}', "
            f"{protocol_names}, at {' fb '.join(stages(want))}) with '{' + '.join(pw)}' "
            f"({compare(pw[0], pq[0], resolve)}): the code decides, the treatment is the protocol's product (the "
            f"maintainer, 2026-12-18); the compiled sheet's "
            f"{' and '.join(sorted({repr(str(old)) for _, old, _ in changed}))} read so"
            + (f", and its master code {old_code} → {code}, the protocol's program's" if renumber else "")
            + f" ({year} template, sheet '{cp.sheet}') (DI55)"
        )
        for col, old, new in changed:
            done.append((Change(r, col, new, why), old))
            r[col] = new
        if renumber:
            done.append((Change(r, TRT, code, why), r[TRT]))
            r[TRT] = code
    if uncoded:
        notes.append(
            f"kept as written: {'; '.join(sorted(uncoded))}, products with the active ingredients of the protocol's "
            f"at that timing. The trial has no sheet with the protocol's codes (not in the {year} template), so "
            "whether it was the protocol's product can't be told (the code rule, DI55; F22)"
        )
    return done, notes, path if done else None


# Units for names kept as written whose every candidate product has the same form (DI43).
AS_WRITTEN_UNITS = {
    "Fortuna 75 WDG": ("oz/A", "a WDG is a dry formulation"),
    "azoxystrobin & propiconazole (generic)": (
        "fl oz/A",
        "the 2025 protocol's rate column is in fl oz ('Generic Quilt' 12), OH writes '12 fl oz/A', and the 2026 "
        "sheets 12 fl oz/A",
    ),
}
# Names whose number in the 'oz/ac' column is a concentration, not a rate per acre (F10): name → (unit, why).
# The per-acre rate is unknown (the spray volume is not recorded), so no rate per acre is given.
CONCENTRATIONS = {
    "Oxidate 2.0": (
        "fl oz/100 gal",
        "OxiDate's 128 is a concentration, fl oz per 100 gal of water (the label's 1:100 curative dilution; the "
        "2026 sheets write it '128 fl oz/100 gal of water'), not a rate per acre: the spray volume, and so the "
        "rate per acre, not recorded (F10)",
    ),
    "Oxidate 5.0": (
        "fl oz/100 gal",
        "OxiDate's 128 is a concentration, fl oz per 100 gal of water (the label's 1:100 curative dilution; the "
        "2026 sheets write it '128 fl oz/100 gal of water'), not a rate per acre: the spray volume, and so the "
        "rate per acre, not recorded (F10)",
    ),
}
AT_PLANTING = {"2x0": "2x0", "2x2": "2x2", "in-furrow": "in-furrow"}


def location_of(year: int, state: str, written: str, county: str | None) -> tuple[str, str | None, bool]:
    """(town, county, corrected) for a location as written; '_<n>' (a trial number) dropped."""
    if (year, state, written) in LOCATIONS:
        town, cty = LOCATIONS[(year, state, written)]
        return town, cty, True
    return re.sub(r"_\d+$", "", written).replace("_", " "), county, False


def products_in(cell: str, year: int) -> tuple[list[str], list[str]]:
    """'Echo+Folicur+Topsin' → (['Echo 720', 'Folicur', 'Topsin 4.5 FL'], notes on the names changed or kept)."""
    names, notes = [], []
    for part in (p.strip() for p in cell.split("+")):
        if (known := identity(part, year)) is not None:
            names.append(known[0])
            notes.append(known[2])
            continue
        apps, change = treatment(part)
        flat = [p for a in apps for p in a]
        assert len(flat) == 1, f"{part!r} resolves to {flat}"
        names.append(flat[0])
        if change:
            notes.append(change)
    return names, notes


def application(
    trt: int, label: str, n: int, product_cell: Any, rate_cell: Any, stage_cell: Any, year: int
) -> tuple[list[Row], list[str]]:
    """The treatment rows of one application, and notes for the trial's provenance."""
    names, notes = products_in(str(product_cell), year)
    stage_raw = clean_value(stage_cell)
    method = AT_PLANTING.get(str(stage_raw).lower()) if stage_raw is not None else None
    stage = "planting" if method else stage_raw
    row_notes = []
    if stage is not None and stage not in system_spec(SYSTEM).lists["growth_stage"]:
        row_notes.append(f"timing as written: {stage}")
        stage = None
    rates = parse_rates(rate_cell)
    if rates is None or (rates and len(rates) != len(names)):
        row_notes.append(f"rate as written: {rate_cell}")
        notes.append(f"trt {trt} ({label}): rate '{rate_cell}' does not match {names}: left blank")
        rates = []
    out = []
    for i, product in enumerate(names):
        value, unit = rates[i] if rates else (None, None)
        note = "; ".join(row_notes) if row_notes and i == 0 else None
        if value is not None and unit is None and product in CONCENTRATIONS:
            unit, why = CONCENTRATIONS[product]
            notes.append(f"{product}: {value:g} read as {unit}, {why}")
            concentration = f"{value:g} in the 'oz/ac' column: {unit} of water, not a rate per acre (F10)"
            note = f"{note}; {concentration}" if note else concentration
        elif value is not None and unit is None:
            liquid = is_liquid(product) if product in products() else None
            if product in IDENTITY_UNITS:
                unit = IDENTITY_UNITS[product]
            elif liquid is not None:
                unit = "fl oz/A" if liquid else "oz/A"
            elif product in AS_WRITTEN_UNITS:
                unit, why = AS_WRITTEN_UNITS[product]
                notes.append(f"{product}: rate read as {unit} ({why})")
            else:
                notes.append(f"{product}: liquid or dry unknown, rate unit left blank")
        out.append(
            {
                "trt": trt,
                "trt_label": label,
                "application": n,
                "product": product,
                "rate": value,
                "rate_unit": unit,
                "growth_stage": stage,
                "method": method,  # foliar sprays: the method is not in the file
                "notes": note,
            }
        )
    return out, notes


def apps_of(r: Row) -> tuple[tuple[Any, ...], ...]:
    out = []
    for k in (1, 2):
        cells = tuple(r.get(f"Application {k} - {c}") for c in ("Product", "rate (oz/ac)", "growth stage"))
        if cells[0] is not None and str(cells[0]).strip().lower() not in CHECKS:
            out.append(cells)
    return tuple(out)


def label_of(apps: tuple[tuple[Any, ...], ...]) -> str:
    """'Delaro Complete 8 @ R3 fb Delaro Complete 8 @ R5'; 'Nontreated' for the check."""
    if not apps:
        return "Nontreated"
    return " fb ".join(
        f"{p} {r if r is not None else ''} @ {s if s is not None else '?'}".replace("  ", " ")
        for p, r, s in apps
    )


def plot_id(v: Any) -> str | None:
    v = clean_value(v)
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def balanced(trts: list[int], reps: list[int]) -> bool:
    """Every treatment has the same number of plots in every rep."""
    counts = Counter(zip(trts, reps, strict=True))
    return all(len({counts[(t, r)] for r in set(reps)}) == 1 for t in set(trts))


def reps_from_plots(rows: list[Row]) -> list[int] | None:
    """The reps the plot numbers give (rep × 100 + n), where the Replication column leaves the layout
    unbalanced and the plot numbers balance it with the same reps; else None (DI42)."""
    trts = [int(num(r[TRT])) for r in rows]
    reps = [int(num(r["Replication"])) for r in rows]
    if balanced(trts, reps):
        return None
    plots = [num(r.get("Plot")) for r in rows]
    if any(p is None or not p.is_integer() for p in plots):
        return None
    hundreds = [int(p) // 100 for p in plots]
    if set(hundreds) != set(reps) or not balanced(trts, hundreds):
        return None
    return hundreds


def convert(env: int, rows: list[Row]) -> CleanTrial:
    first = rows[0]
    year, state = int(num(first["Year"])), str(first["State"])
    written = str(first["Location"])
    env_key = (year, state, written)
    # Corrections from the cooperators' workbooks, before anything is read (DI54).
    corrected, originals = correct(env_key, rows)
    # The code rule (DI55), on the corrected rows.
    by_code, code_notes, template = by_protocol(env_key, rows)
    corrected += by_code
    if template is not None and template not in originals:
        originals.append(template)
    town, county, fixed = location_of(year, state, written, first.get("County"))
    trial: Row = {
        "year": year,
        "state": state,
        "county": county,
        "location": town,
        "legacy_id": f"Environment {env} ({str(first.get('Location ID') or '').removesuffix(' NA')})",
        "reps": max(int(num(r["Replication"])) for r in rows),
        "trial_type": "uniform",
    }
    for col, fid in TRIAL_FIELDS.items():
        v = first.get(col)
        trial[fid] = (
            as_date(v)
            if fid == "planting_date"
            else num(v)
            if fid in ("row_spacing_in", "seeding_rate")
            else v
        )
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, SOURCE, TOOL)
    ct.note(f"environment {env} of the source sheet, rows {rows[0]['_row']}–{rows[-1]['_row']}")
    for path in originals:
        collected(ct, path, TOOL)
        ct.provenance[-1]["step"] = "corrected"
        ct.provenance[-1]["description"] = (
            "values corrected from this file (DI54; adapters/soybean_foliar_corrections.py)"
        )
    supplements = supplement(env_key)
    for path, sup in supplements:
        if path not in originals:
            collected(ct, path, TOOL)
            ct.provenance[-1]["step"] = "corrected"
            ct.provenance[-1]["description"] = (
                "values added from this file (DI54; adapters/soybean_foliar_corrections.py)"
            )
            originals.append(path)
        ct.note(sup.description, "corrected")
        if sup.notes:
            ct.trial["notes"] = f"{ct.trial['notes']} {sup.notes}" if ct.trial.get("notes") else sup.notes
    if corrected:
        by_why: dict[str, list[str]] = {}
        for change, old in corrected:
            by_why.setdefault(change.why, []).append(change.column)
            ct.extras.append(
                {
                    "source_row": change.row["_row"],
                    "column": change.column,
                    "value": "(blank)" if old is None else str(old),
                }
            )
        for why, cols in by_why.items():
            ct.note(f"{len(cols)} values corrected ({', '.join(sorted(set(cols)))}): {why}", "corrected")
        ct.note("each corrected value's source value in Source extras ('(blank)' where the source had none)")
    if fixed:
        ct.note(
            f"location '{written}', county '{first.get('County')}' as written: read as {town}, {county} County "
            "(the two swapped, or misspelt; DI45)",
            "corrected",
        )
    for col in TRIAL_FIELDS:
        values = [r.get(col) for r in rows]
        if len(set(values)) > 1:
            ct.note(
                f"{col} differs between the trial's rows ({len(set(values))} values, e.g. {values[0]!r}, "
                f"{values[1]!r}, {values[2]!r}: an Excel fill-down series?): the first row's value used, every "
                "row's in Source extras (DI45)",
                "corrected",
            )
            for r in rows:
                if r.get(col) is not None:
                    ct.extras.append({"source_row": r["_row"], "column": col, "value": str(r[col])})

    planted = trial["planting_date"]
    if planted is not None and planted.year != year:
        harvested = {d.year for r in rows if (d := as_date(r.get("HarvestDate"))) is not None}
        if harvested == {year}:
            trial["planting_date"] = planted.replace(year=year)
            ct.note(
                f"planting date {planted} is not in {year} (harvested {year}): read as "
                f"{trial['planting_date']} (DI45)",
                "corrected",
            )
    fixed_reps = reps_from_plots(rows)
    for i, r in enumerate(rows):
        r["_rep"] = fixed_reps[i] if fixed_reps else int(num(r["Replication"]))
    if fixed_reps:
        moved = [r for r in rows if r["_rep"] != int(num(r["Replication"]))]
        ct.note(
            f"the Replication column leaves the layout unbalanced; the plot numbers (rep × 100 + n) balance it: "
            f"reps from the plot numbers, {len(moved)} of {len(rows)} plots moved, their recorded rep in "
            "Source extras (DI42)",
            "corrected",
        )

    # Treatments: the file's numbers, one per distinct set of applications.
    numbers: dict[tuple[int, tuple[Any, ...]], int] = {}
    taken = {int(num(r[TRT])) for r in rows}
    for r in rows:
        r["_apps"] = apps_of(r)
        own = int(num(r[TRT]))
        key = (own, r["_apps"])
        if key not in numbers:
            if any(k[0] == own for k in numbers):
                new = max(taken) + 1
                taken.add(new)
                ct.note(
                    f"trt {own} is two programs in the file ({label_of(next(k[1] for k in numbers if k[0] == own))}; "
                    f"{label_of(r['_apps'])}): the second numbered {new} (DI42)",
                    "corrected",
                )
                numbers[key] = new
            else:
                numbers[key] = own
        r["_trt"] = numbers[key]
    names_noted: set[str] = set()
    for (_, apps), t in sorted(numbers.items(), key=lambda kv: kv[1]):
        label = label_of(apps)
        if not apps:
            ct.treatments.append({"trt": t, "trt_label": label, "product": "Nontreated"})
            continue
        for n, (product, rate, stage) in enumerate(apps, start=1):
            out, notes = application(t, label, n, product, rate, stage, year)
            ct.treatments.extend(out)
            names_noted.update(notes)
    for note in sorted(names_noted):
        ct.note(note)
    for note in code_notes:
        ct.note(note)
    ct.note("treatment numbers from the file (Trt - Environment Specific)")

    # Plots, harvests, ratings.
    ids = [plot_id(r.get("Plot")) for r in rows]
    counts = Counter(ids)
    made: Counter[str] = Counter()
    seen_made: Counter[str] = Counter()
    ratings: list[Row] = []
    for r, pid in zip(rows, ids, strict=True):
        if pid is None or counts[pid] > 1:
            base = f"R{r['_rep']}-T{r['_trt']}"
            seen_made[base] += 1
            new = base if seen_made[base] == 1 else f"{base}{chr(ord('a') + seen_made[base] - 1)}"
            made["missing" if pid is None else "repeated"] += 1
            if pid is not None:  # a repeated number ('.' for missing is not kept)
                ct.extras.append({"source_row": r["_row"], "plot": new, "column": "Plot", "value": pid})
            pid = new
        r["_plot"] = pid
        ct.plots.append(
            {"plot": pid, "rep": r["_rep"], "trt": r["_trt"], "notes": clean_value(r.get("Notes"))}
        )
        if r["_rep"] != int(num(r["Replication"])):
            ct.extras.append(
                {
                    "source_row": r["_row"],
                    "plot": pid,
                    "column": "Replication",
                    "value": str(r["Replication"]),
                }
            )
        ct.harvests.append(
            {
                "plot": pid,
                "harvest": 1,
                "harvest_date": as_date(r.get("HarvestDate")),
                "yield_bu_a": num(r.get("Yield (bu/ac)")),
            }
        )
        for col, (disease, measure) in DISEASES.items():
            v = num(r.get(col))
            if v is not None:
                ratings.append({"plot": pid, "disease": disease, measure: v})
        for col in ("Program 1", "Program ID"):
            if clean_value(r.get(col)) is not None:
                ct.extras.append({"source_row": r["_row"], "plot": pid, "column": col, "value": str(r[col])})
    # Ratings and extras from the cooperators' sheets (DI54), by the source's plot numbers.
    pids = {int(n): r["_plot"] for r in rows if (n := num(r.get("Plot"))) is not None and n.is_integer()}
    for _, sup in supplements:
        for x in sup.ratings:
            ratings.append({**{k: v for k, v in x.items() if v is not None}, "plot": pids[x["plot"]]})
        ct.extras.extend({**x, "plot": pids[x["plot"]]} for x in sup.extras)
    if made:
        ct.note(
            f"{sum(made.values())} plots with a missing or repeated plot number ({dict(made)}): numbered "
            "R<rep>-T<trt>, the recorded number in Source extras (DI42)",
            "corrected",
        )
    # Ratings sorted by disease, then plot order.
    order = {d: i for i, (d, _) in enumerate(DISEASES.values())}
    ratings.sort(key=lambda x: order[x["disease"]])
    if ratings:
        ct.ratings["Foliar disease"] = ratings
        rated = sorted({x["disease"] for x in ratings}, key=order.__getitem__)
        ct.note(
            f"ratings as plot values, {', '.join(rated)}; no rating dates or stages in the file; scales as the "
            "file gives them (DI44)"
        )
    rate_scale(ct)  # before the 0s for unrated diseases: those are not scores
    zero_unrated(ct, keep_blank=KEEP_BLANK.get(env_key))
    bad = [
        r["_row"]
        for r in rows
        if clean_value(r.get("Yield (bu/ac)")) is not None and num(r.get("Yield (bu/ac)")) is None
    ]
    if bad:
        ct.note(f"yield not a number on source rows {bad}: left blank")
    missing = sum(1 for h in ct.harvests if h["yield_bu_a"] is None)
    if missing:
        ct.note(f"{missing} plots without a yield")
    return ct


def trials() -> list[CleanTrial]:
    rows = read(SOURCE)
    by_env: dict[int, list[Row]] = {}
    for r in rows:
        by_env.setdefault(int(num(r["Environment"])), []).append(r)
    out = [convert(env, rs) for env, rs in sorted(by_env.items())]
    base = {id(t): f"{t.trial['year']}_{t.trial['state']}_{slug(t.trial['location'])}" for t in out}
    counts = Counter(base.values())
    seen: Counter[str] = Counter()
    for t in out:  # environment order: the source's own order of a site's trials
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
    print(f"soybean_foliar_uft: {dict(totals)} from {len(made)} environments")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
