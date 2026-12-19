"""Soybean foliar trials against their year's protocol: each plot's treatment code → the protocol's product, rate
and timing, against what the plot records (DI55).

    uv run python -m curation.checks.soybean_foliar_protocol [--out PATH]

Run it on new data that comes with a protocol, or for a year that has one, before writing or changing an adapter
(README, Workflow): it finds the substitutions, renumberings and name variants an adapter has to handle.

Protocols with codes: 2024 and 2025 (the templates' 'Trt List and Codes', codes 1–13 and 1–14), 2026 (the 2026
workbook's 'Treatment Codes', in the original analyst's master codes). 2022–23 have none: the cooperators'
workbooks number their own treatments, and the master list (the combined file's 'Trt and State Codes', 1–36) was
assigned from the products' names after the fact. Plots: every plot of the 2024 and 2025 templates' state sheets,
with the code the cooperator recorded (2025: 24 of its 30 trials; 2024: all 25 and 2023 VA Suffolk), and of the
2026 sheets (read as `adapters/soybean_foliar_uft_2026` reads them, names as written).

Each plot is classified by `curation.protocol.classify` (match, name variant, same active ingredients, same actives
at another concentration, unknown, substitution; code not in the protocol; no code), with whether its rate or
timing differ from the code's, and the protocol's code its program is, when not its own. For 2024–25, each
template plot is found in the compiled sheet (`raw/2022-2025_uniform-trials_plots.xlsx`, by state, plot number
and yield), and the cooperator's code is set against the compiled sheet's master code (the master code of the
protocol's program for that code), and the compiled product, rate and timing against the cooperator's.

Writes a markdown report (default `docs/soybean-foliar-protocol-check.md`) and prints the counts. Diagnostics, not
a gate: exit 0, but 1 if a template plot can't be found in the compiled sheet.
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from curation.adapters import soybean_foliar_uft_2026 as y26
from curation.adapters.common import ROOT, clean_value, slug
from curation.adapters.soybean_environments import num, read
from curation.adapters.soybean_foliar_corrections import (
    TEMPLATES,
    CodedPlot,
    coded_plots,
    master_rows,
    protocol_rows,
)
from curation.adapters.soybean_foliar_uft import SOURCE, TRT, location_of, product_name
from curation.protocol import (
    KINDS,
    NO_CODE,
    NOT_IN_PROTOCOL,
    SAME,
    Finding,
    Item,
    Program,
    classify,
    code_for,
    products,
    program,
    same_rate,
    stages,
)

OUT = ROOT / "docs/soybean-foliar-protocol-check.md"
CLASSES = (*KINDS, NOT_IN_PROTOCOL, NO_CODE)


def resolver(year: int) -> Any:
    return lambda name: product_name(name, year)


def label(prog: Program) -> str:
    if not prog:
        return "untreated"
    out = []
    for i in prog:
        rate = f" {i.rate:g}{(' ' + i.unit) if i.unit else ''}" if i.rate is not None else ""
        out.append(f"{i.name}{rate} @ {i.stage or '?'}")
    return " + ".join(out)


def codes_table(rows: list[tuple[int, Any, Any, Any]], year: int) -> dict[int, Program]:
    resolve = resolver(year)
    return {code: program(name, rate, stage, resolve)[0] for code, name, rate, stage in rows}


@dataclass
class PlotCheck:
    year: int
    trial: str
    plot: str
    code: int | None
    code_written: Any
    prog: Program
    finding: Finding
    compiled: Program | None = None  # the compiled sheet's program for the plot (2024–25)
    compiled_code: int | None = None  # the compiled sheet's master code
    notes: list[str] = field(default_factory=list)
    numbering: str = "the protocol's codes"  # how the trial's numbers are read (`numberings`)


# ── The compiled sheet (2024–25) ──


def compiled_trials() -> tuple[dict[tuple[int, str, int], list[dict[str, Any]]], dict[int, str]]:
    """The compiled sheet's rows by (year, state, plot number), and each environment's trial ID as the 2022–25
    adapter gives it."""
    rows = read(SOURCE)
    by_env: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_env[int(num(r["Environment"]))].append(r)
    base = {}
    for env, rs in sorted(by_env.items()):
        r = rs[0]
        town, _, _ = location_of(int(num(r["Year"])), str(r["State"]), str(r["Location"]), r.get("County"))
        base[env] = f"{int(num(r['Year']))}_{r['State']}_{slug(town)}"
    counts, seen, ids = Counter(base.values()), Counter[str](), {}
    for env in sorted(base):
        seen[base[env]] += 1
        ids[env] = (
            base[env] if counts[base[env]] == 1 or seen[base[env]] == 1 else f"{base[env]}_{seen[base[env]]}"
        )
    index: dict[tuple[int, str, int], list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        p = num(r.get("Plot"))
        if p is not None and p.is_integer():
            index[(int(num(r["Year"])), str(r["State"]), int(p))].append(r)
    return index, ids


def match_compiled(
    plots: list[CodedPlot], index: dict[tuple[int, str, int], list[dict[str, Any]]]
) -> dict[int, dict[str, Any]]:
    """Each template plot's compiled row (by `id`): same year, state and plot number, and the same yield (to
    0.06 bu/A, the sheets' rounding) where that picks one row; then, for the rest, the row of that plot number
    in the trials the sheet's other plots were found in (or, with no yields to go by, in the trial whose
    location or county is the sheet's)."""

    def same_yield(p: CodedPlot, r: dict[str, Any]) -> bool:
        y = num(r.get("Yield (bu/ac)"))
        return y is not None and p.yield_bu_a is not None and abs(y - p.yield_bu_a) <= 0.06

    found: dict[int, dict[str, Any]] = {}
    for p in plots:
        rows = [r for r in index.get((p.year, p.state, p.plot or -1), []) if same_yield(p, r)]
        if len(rows) == 1:
            found[id(p)] = rows[0]
    groups: dict[tuple[str, str | None, int], list[CodedPlot]] = defaultdict(list)
    for p in plots:
        groups[(p.sheet, p.location, p.year)].append(p)
    for ps in groups.values():
        envs = Counter(int(num(found[id(p)]["Environment"])) for p in ps if id(p) in found)
        keep = {e for e, n in envs.items() if n >= max(3, len(ps) // 10)}
        # Without yields to go by (2024 ND Oakes' sheet), the trial whose location or county is the sheet's.
        place = slug(ps[0].location or "").lower() if all(p.yield_bu_a is None for p in ps) else ""
        for p in ps:
            if id(p) in found and int(num(found[id(p)]["Environment"])) in keep:
                continue
            found.pop(id(p), None)
            rows = [
                r
                for r in index.get((p.year, p.state, p.plot or -1), [])
                if (int(num(r["Environment"])) in keep)
                or (
                    not keep
                    and place
                    and place
                    in {slug(str(r.get("Location") or "")).lower(), slug(str(r.get("County") or "")).lower()}
                )
            ]
            best = [r for r in rows if same_yield(p, r)] or rows
            if len(best) == 1 or (best and len({int(num(r["Environment"])) for r in best}) == 1):
                found[id(p)] = best[0]
    return found


def compiled_program(r: dict[str, Any], year: int) -> Program:
    out: list[Item] = []
    for k in (1, 2):
        name = r.get(f"Application {k} - Product")
        if clean_value(name) is None or str(name).strip().lower() == "non-treated":
            continue
        prog, _ = program(
            name, r.get(f"Application {k} - rate (oz/ac)"), r.get(f"Application {k} - growth stage")
        )
        out.extend(prog)
    return tuple(out)


# ── Reading each year ──


@dataclass(frozen=True)
class Protocol:
    year: int
    source: str
    codes: dict[int, Program]
    order: list[int]  # the codes in the order the sheet lists them


def protocols() -> dict[int, Protocol]:
    out = {}
    for year, path in TEMPLATES.items():
        rows = protocol_rows(path)
        out[year] = Protocol(
            year, f"the {year} template's 'Trt List and Codes'", codes_table(rows, year), [r[0] for r in rows]
        )
    _, rows26 = y26.read_sheets(y26.SOURCE)
    start = next(i for i, r in enumerate(rows26) if y26.norm(r[0]) == "trt #") + 1
    rows = [(int(r[0]), r[1], r[2], r[3]) for r in rows26[start:] if isinstance(r[0], int | float)]
    out[2026] = Protocol(
        2026, "the 2026 workbook's 'Treatment Codes'", codes_table(rows, 2026), [r[0] for r in rows]
    )
    return out


def numberings(year: int, protos: dict[int, Protocol]) -> dict[str, dict[int, Program]]:
    """The ways a trial's numbers may be meant: the protocol's codes; their places in the protocol's list (where
    those differ from the codes: 2026, whose codes run 1, 9, 14 …); the previous year's codes."""
    p = protos[year]
    out = {"the protocol's codes": p.codes}
    places = {i: p.codes[c] for i, c in enumerate(p.order, start=1)}
    if places != p.codes:
        out[f"their places in the protocol's list (1–{len(p.order)})"] = places
    if year - 1 in protos:
        out[f"the {year - 1} protocol's codes"] = protos[year - 1].codes
    return out


def choose_numbering(plots: list[PlotCheck], tables: dict[str, dict[int, Program]], resolve: Any) -> str:
    """The numbering that makes the most of a trial's plots the code's program (by the rule, at its timing); the
    protocol's codes where others do no better."""

    def score(table: dict[int, Program]) -> int:
        return sum(
            1
            for p in plots
            if p.code in table
            and (f := classify(p.prog, p.code, table, resolve)).kind in SAME
            and not f.timing_differs
        )

    return max(tables, key=lambda name: score(tables[name]))


def read_template(year: int) -> tuple[list[PlotCheck], list[CodedPlot]]:
    """Each template plot (finding to come), and the plots not found in the compiled sheet."""
    resolve = resolver(year)
    index, ids = compiled_trials()
    out, lost = [], []
    plots = coded_plots(year)
    found = match_compiled(plots, index)
    # A plot not in the compiled sheet (a treatment the compiler left out) belongs to its sheet's trial.
    envs: dict[tuple[str, str | None, int], Counter[int]] = defaultdict(Counter)
    for p in plots:
        if id(p) in found:
            envs[(p.sheet, p.location, p.year)][int(num(found[id(p)]["Environment"]))] += 1
    for p in plots:
        prog, notes = program(p.fungicide, p.rate, p.timing, resolve)
        row = found.get(id(p))
        if row is None:
            lost.append(p)
            env = envs[(p.sheet, p.location, p.year)].most_common(1)
            trial = (
                ids[env[0][0]] if env else f"{p.year}_{p.state}_{slug(p.location or '')} (sheet '{p.sheet}')"
            )
        else:
            trial = ids[int(num(row["Environment"]))]
        out.append(
            PlotCheck(
                p.year,
                trial,
                str(p.plot),
                p.code,
                p.code_written,
                prog,
                Finding(NOT_IN_PROTOCOL),
                compiled_program(row, p.year) if row is not None else None,
                int(num(row[TRT])) if row is not None else None,
                notes,
            )
        )
    return out, lost


def read_2026() -> list[PlotCheck]:
    """Each plot of the 2026 sheets, read as the 2026 adapter reads them but with the names as written."""
    sheets, rows = y26.read_sheets(y26.SOURCE)
    adapter_protocol = y26.protocol_programs(rows)
    base = {}
    for s in sheets:
        first = y26.plot_rows(s)[1][0]
        state = y26.STATES.get(y26.norm(first["state"]), str(first["state"]).strip())
        written = str(first["location"]).strip()
        base[s.key] = f"2026_{state}_{slug(y26.STATIONS.get((state, written), (written, None))[0])}"
    counts, seen = Counter(base.values()), Counter[str]()
    out = []
    for s in sheets:
        b = base[s.key]
        seen[b] += 1
        trial = b if counts[b] == 1 or seen[b] == 1 else f"{b}_{seen[b]}"
        for r in y26.plot_rows(s)[1]:
            notes: set[str] = set()
            apps, _ = y26.applications(
                r, adapter_protocol, notes, resolve=lambda w: (re.sub(r"\s+", " ", w).strip(), None)
            )
            prog = tuple(Item(a.product, a.rate, a.unit, a.stage) for a in apps)
            trt = clean_value(r.get("trt"))
            plot = r.get("plot")
            out.append(
                PlotCheck(
                    2026,
                    f"{trial} (sheet {s.key})",
                    str(int(plot)) if isinstance(plot, int | float) else str(plot),
                    int(trt) if isinstance(trt, int | float) else None,
                    trt,
                    prog,
                    Finding(NOT_IN_PROTOCOL),
                    notes=sorted(notes),
                )
            )
    return out


def check(year: int, plots: list[PlotCheck], protos: dict[int, Protocol]) -> dict[str, str]:
    """Classify the year's plots, each trial under the numbering that fits it best; → trial: numbering."""
    resolve = resolver(year)
    tables = numberings(year, protos)
    by_trial: dict[str, list[PlotCheck]] = defaultdict(list)
    for p in plots:
        if p.year == year:
            by_trial[p.trial].append(p)
    chosen = {}
    for trial, ps in by_trial.items():
        chosen[trial] = choose_numbering(ps, tables, resolve)
        for p in ps:
            p.numbering = chosen[trial]
            p.finding = classify(p.prog, p.code, tables[chosen[trial]], resolve)
    return chosen


# ── The report ──


def flags(f: Finding) -> str:
    return ", ".join(x for x, on in (("rate", f.rate_differs), ("timing", f.timing_differs)) if on)


def summary(plots: list[PlotCheck]) -> list[str]:
    by_plot = Counter(p.finding.kind for p in plots)
    treatments: dict[str, set[tuple[str, Any, str]]] = defaultdict(set)
    for p in plots:
        treatments[p.finding.kind].add((p.trial, p.code, label(p.prog)))
    rate = [p for p in plots if p.finding.rate_differs]
    timing = [p for p in plots if p.finding.timing_differs]
    out = ["| Class | Plots | Treatments |", "| --- | ---: | ---: |"]
    for k in CLASSES:
        if by_plot[k]:
            out.append(f"| {k} | {by_plot[k]} | {len(treatments[k])} |")
    for name, ps in (("rate differs", rate), ("timing differs", timing)):
        out.append(f"| *{name}* | {len(ps)} | {len({(p.trial, p.code, label(p.prog)) for p in ps})} |")
    return out


def treatment_rows(plots: list[PlotCheck], tables: dict[str, dict[int, Program]], keep: Any) -> list[str]:
    groups: dict[tuple[str, Any, str], list[PlotCheck]] = defaultdict(list)
    for p in plots:
        if keep(p):
            groups[(p.trial, p.code if p.code is not None else p.code_written, label(p.prog))].append(p)
    out = [
        "| Trial | Code | As written | The code's program | Class | Differs | Its program is code | Plots |",
        "| --- | --- | --- | --- | --- | --- | --- | ---: |",
    ]
    for (trial, code, written), ps in sorted(groups.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        f, table = ps[0].finding, tables[ps[0].numbering]
        proto = label(table[ps[0].code]) if ps[0].code in table else ""
        kinds = "; ".join(f"{w} → {k}" for w, _, k in f.pairs) if f.pairs else f.kind
        code_text = "" if code is None else str(code)
        other = str(f.other_code) if f.other_code is not None else ""
        out.append(
            f"| {trial} | {code_text} | {written} | {proto} | {kinds} | {flags(f)} | {other} | {len(ps)} |"
        )
    return out


def variants(plots: list[PlotCheck]) -> list[str]:
    seen: Counter[tuple[str, str, str]] = Counter()
    for p in plots:
        for w, q, k in p.finding.pairs:
            if k != "match":
                seen[(w, q, k)] += 1
    return [f"- '{w}' for '{q}' ({k}): {n} plots" for (w, q, k), n in sorted(seen.items())]


def compiled_section(year: int, plots: list[PlotCheck], tables: dict[str, dict[int, Program]]) -> list[str]:
    resolve = resolver(year)
    master = codes_table(master_rows(), year)
    agree, uncoded = 0, 0
    disagree: dict[tuple[str, int, Any, Any, str], list[PlotCheck]] = defaultdict(list)
    differ: dict[tuple[str, Any, str, str, str], list[PlotCheck]] = defaultdict(list)
    for p in plots:
        if p.compiled is None:
            continue
        table = tables[p.numbering]
        if p.code is None or p.code not in table:
            uncoded += 1
        else:
            want = code_for(table[p.code], master, resolve)
            if want == p.compiled_code:
                agree += 1
            else:
                if code_for(p.prog, master, resolve) == p.compiled_code:
                    why = "the master code of the product as written"
                elif p.compiled_code == p.code:
                    why = "the cooperator's code, not a master code"
                else:
                    why = "neither"
                disagree[(p.trial, p.code, want, p.compiled_code, why)].append(p)
        # The compiled program against the cooperator's.
        what = []
        pc, pw = products(p.compiled), products(p.prog)
        if [resolve(x) for x in pc] != [resolve(x) for x in pw]:
            what.append("product")
        if stages(p.prog) and stages(p.compiled) != stages(p.prog):
            what.append("timing")
        if len(pc) == len(pw) and any(
            same_rate(a, b) is False
            for x, y in zip(pc, pw, strict=True)
            for a in [next(i for i in p.compiled if i.name == x)]
            for b in [next(i for i in p.prog if i.name == y)]
        ):
            what.append("rate")
        if what:
            differ[(p.trial, p.code, label(p.prog), label(p.compiled), ", ".join(what))].append(p)
    n = agree + sum(len(v) for v in disagree.values())
    out = [
        f"Of the {n} plots found in the compiled sheet with a code in the protocol, the compiled master code is "
        f"the master code of the code's program on {agree}; {uncoded} have no code or one outside the protocol. "
        "Where not ('Compiled is'): the master code of the product as written (the compiler coded by the name), "
        "the cooperator's own code, or neither. '(none)': the master list has no program the code's is (the "
        "master list's 17 and 20 are the generic Quilt, its 25 and 26 Quilt Xcel; '(none)' where both fit).",
        "",
    ]
    if disagree:
        out += [
            "| Trial | Code | The code's master code | Compiled | Compiled is | Plots |",
            "| --- | --- | --- | --- | --- | ---: |",
        ]
        for (trial, code, want, got, why), ps in sorted(
            disagree.items(), key=lambda kv: (kv[0][0], kv[0][1])
        ):
            out.append(
                f"| {trial} | {code} | {want if want is not None else '(none)'} | {got} | {why} | {len(ps)} |"
            )
        out.append("")
    out += ["The compiled sheet's product, rate or timing against the cooperator's:", ""]
    if differ:
        out += [
            "| Trial | Code | The cooperator's sheet | The compiled sheet | Differs | Plots |",
            "| --- | --- | --- | --- | --- | ---: |",
        ]
        for (trial, code, w, c, what), ps in sorted(differ.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
            out.append(f"| {trial} | {'' if code is None else code} | {w} | {c} | {what} | {len(ps)} |")
    else:
        out.append("None.")
    return out


def protocol_list(p: Protocol) -> str:
    return "; ".join(f"{c} {label(p.codes[c])}" for c in p.order)


def report() -> tuple[str, dict[int, Counter[str]]]:
    lines = [
        "# Soybean foliar: the trials against their protocols",
        "",
        "Generated by `uv run python -m curation.checks.soybean_foliar_protocol` (DI55); do not edit. Classes: "
        "`curation/protocol.py`. 'The code's program': the protocol's program for the plot's number, read as the "
        "trial numbers its treatments (Numbering). 'Its program is code': the protocol's code whose products (by "
        "the rule) and timings the plot's are, when not its own. 'Treatments': distinct trial × code × program. "
        "2022–23 have no protocol with codes.",
        "",
    ]
    protos = protocols()
    counts: dict[int, Counter[str]] = {}
    for year in (2024, 2025, 2026):
        plots, lost = read_template(year) if year in TEMPLATES else (read_2026(), [])
        tables = numberings(year, protos)
        chosen = check(year, plots, protos)
        mine = [p for p in plots if p.year == year]
        other = [p for p in plots if p.year != year]
        counts[year] = Counter(p.finding.kind for p in mine)
        lines += [
            f"## {year}",
            "",
            f"Protocol ({protos[year].source}): {protocol_list(protos[year])}.",
            "",
            f"{len(mine)} plots in {len(chosen)} trials.",
            "",
            *summary(mine),
            "",
            "Numbering: "
            + "; ".join(
                f"{name}: {', '.join(sorted(t for t, n in chosen.items() if n == name))}"
                for name in tables
                if any(n == name for n in chosen.values())
            )
            + ".",
            "",
            "### Not the protocol's product, or a rate or timing that differs",
            "",
            *treatment_rows(
                mine,
                tables,
                lambda p: (
                    p.finding.kind not in ("match", "name variant")
                    or p.finding.rate_differs
                    or p.finding.timing_differs
                ),
            ),
            "",
            "### Names that differ from the protocol's",
            "",
            *(variants(mine) or ["None."]),
            "",
        ]
        if year in TEMPLATES:
            lines += [
                f"### The cooperators' codes against the compiled sheet ({year})",
                "",
                *compiled_section(year, mine, tables),
                "",
            ]
            if lost:
                by_group = Counter(f"{p.sheet} {p.location}" for p in lost)
                lines += [
                    f"Not in the compiled sheet: {len(lost)} plots ("
                    + ", ".join(f"{g} {n}" for g, n in sorted(by_group.items()))
                    + "): treatments the compiler left out, or a trial it doesn't have.",
                    "",
                ]
        if other:
            lines += [
                f"The {year} template also holds {len(other)} plots of "
                + ", ".join(sorted({p.trial for p in other}))
                + ", not checked against this protocol.",
                "",
            ]
    return "\n".join(lines).rstrip() + "\n", counts


def main(argv: list[str]) -> int:
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else OUT
    text, counts = report()
    out.write_text(text, encoding="utf-8")
    for year, c in counts.items():
        print(f"{year}: " + ", ".join(f"{k} {c[k]}" for k in CLASSES if c[k]))
    print(f"report: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
