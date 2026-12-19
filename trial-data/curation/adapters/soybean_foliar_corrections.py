"""Corrections to the 2022–25 soybean foliar pipeline input from the cooperators' own workbooks (DI54).

The pipeline input (`raw/2022-2025_uniform-trials_plots.xlsx`) was compiled from the cooperators' workbooks, an
intermediate compilation (`raw/2022-2025_uniform-trials_combined.xlsx`) and the 2024 template's state sheets
(`raw/2024_uniform-trials_state-sheets.xlsx`); the workbooks we have are in `raw/originals/` (2022–23, and
2024 Iowa). Checking each against the pipeline input (2026-12-16, DI54) found the values copied faithfully but
some put together wrongly. Each correction here edits the pipeline input's rows before the adapter reads them,
reading the value from the original where it comes from one; `soybean_foliar_uft.convert` records each change
in the trial's Provenance and the value replaced in Source extras.

What is corrected (key: year, state, location as written in the pipeline input):
- 2023 WI Arlington: treatments and reps in plot order (101–104 the check, 105–108 Topguard …), not the
  trial's randomization: both from the randomization; the second check (trt 12) is trt 1, as compiled.
- 2023 MI Lansing: 'FLS Severity' is the frogeye incidence (% DI upper canopy, 8/14 R5): the severity (% DS
  upper canopy, same rating) instead. The workbook states % (scales.STATED_TRIALS).
- 2024 IA Ames: frogeye from the R4 rating (8/16), brown spot and SDS from R5 (9/9): frogeye from R5 too,
  the cooperator's R5 'Av.FLSR5'.
- 2024 MO Columbia: the secondary disease, Septoria brown spot, is under 'FLS Severity': moved to SBS.
- 2024 MS Stoneville_2: 'CLB Severity' is the sheet's 'CLB incidence (1-4)', a class: removed, and CLB left
  blank rather than read as not found (`KEEP_BLANK`). 2025 IA Ames' CLB (on the intermediate compilation only,
  0–100 in thirds, scale unknown) likewise.
- 2023 MS Stoneville_2: target spot (1 on plot 407 at 10 DAA) dropped: added.
- 2023 ND Oakes: plot 401's yield (64.9) lost, and planting and harvest dates Fargo's: from the workbook.
- 2023 NE Harvard and Concord: yields on a dry-matter basis (bushels = weight × (1 − moisture) / 60): at 13%
  moisture (× 100/87).
- 2023 IN Vincennes trt 8: the cooperator notes Topsin applied at 4.5 fl oz/A (an ARM setting error), not 20.
- 2022 IL Shawneetown: frogeye on the cooperator's linear 0–9 scale (1 = 10% of leaf area) read as %: × 10.
- 2022 AR Kerr: applied 8/15 at early R4 and listed R4: R4, not R3.
- Plot notes the compiled sheet left out: 2023 MI Lansing's pivot-track plots, 2023 AL Shorter's two plots
  beside unharvested ones, 2023 IN West Lafayette plot 110's short harvested length.

From the 2025 template the cooperators filled in (`raw/2025_uniform-trials_state-sheets.xlsx`, 24 of 2025's 30
trials; 2026-12-18), where its yields all agree with the pipeline input:
- 2025 KY Princeton and Bowling Green: frogeye was the third of three readings at the last rating; the sheets
  have three readings a plot on three dates and the incidence: dated ratings, each the mean of its readings,
  with incidence (`SUPPLEMENTS`; the readings, Phyto % and defoliation in Source extras).
- 2025 NC Rocky Mount: rows 30 in, not Lewiston-Woodville's 36. (Its disease '.' is read as nothing found, DI50.)
- 2025 LA Winnsboro: Trivapro at R5, not R3; planted 2025-03-26 and harvested 2025-07-29, not 05-06 and 07-09.
- What the sheets add without correcting (`SUPPLEMENTS`): LA's and MS's Phyto ratings and MS Stoneville_2's
  target spot canopy position in Source extras; the cooperators' notes (MS Stoneville_2's scales, AR Kerr's
  products, AL Tallassee's check yields: withheld, `export.WITHHELD_TRIALS`) as the trials' notes.

Not corrected here: trials withheld instead (export.WITHHELD_TRIALS: 2023 MS Stoneville, 2024 LA Winnsboro,
2025 AL Tallassee), and what only the cooperators can settle (questions.md F15–F21).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from curation.adapters.common import DATA, Row, clean_value

ORIGINALS = DATA / "soybean-foliar/raw/originals"
Key = tuple[int, str, str]  # year, state, location as written


@dataclass(frozen=True)
class Change:
    row: Row
    column: str
    new: Any
    why: str


def sheet_rows(path: Path, sheet: str, header_row: int = 1) -> list[dict[str, Any]]:
    """A sheet's rows below `header_row` as dicts by header (cleaned values); blank rows skipped. A header that
    repeats names its first column; the later ones get their position appended."""
    wb = load_workbook(path, data_only=True, read_only=True)
    it = wb[sheet].iter_rows(min_row=header_row, values_only=True)
    header: list[str] = []
    for i, h in enumerate(next(it)):
        name = str(h).strip() if h is not None else f"_{i}"
        header.append(
            name if name not in header else f"{name}_{i}"
        )  # a repeated header: its first is the name
    out = [
        {h: clean_value(v) for h, v in zip(header, r, strict=False)}
        for r in it
        if any(clean_value(v) is not None for v in r)
    ]
    wb.close()
    return out


def by_plot(rows: list[Row]) -> dict[int, Row]:
    out = {}
    for r in rows:
        p = r.get("Plot")
        if isinstance(p, int | float) and float(p).is_integer():
            out[int(p)] = r
    return out


def set_all(rows: list[Row], column: str, new: Any, why: str) -> list[Change]:
    return [Change(r, column, new, why) for r in rows if r.get(column) != new]


def from_plots(rows: list[Row], column: str, values: dict[int, Any], why: str) -> list[Change]:
    """`column` ← values[plot] for every plot in `values` (and only those); a plot missing from the trial stops."""
    plots = by_plot(rows)
    missing = sorted(set(values) - set(plots))
    if missing:
        raise ValueError(f"{column}: plots {missing} not in the trial")
    return [Change(plots[p], column, v, why) for p, v in values.items() if plots[p].get(column) != v]


def wi_layout(randomization: list[tuple[int, int]], check_twin: int = 12) -> dict[int, tuple[int, int]]:
    """Plot → (rep, trt) from an ARM randomization (plot, trt); rep from the plot number (rep × 100 + n), the
    second check numbered as the first (trt 1, as the pipeline input numbers both checks)."""
    return {plot: (plot // 100, 1 if trt == check_twin else trt) for plot, trt in randomization}


def dry_to_13(bu_a: float) -> float:
    """A yield in dry-matter bushels at 13% moisture: the same dry matter in grain that is 13% water."""
    return bu_a * 100 / 87


# ── the corrections, one function per trial ──────────────────────────────────────────────────────────────


APP_COLUMNS = (
    *(f"Application {k} - {c}" for k in (1, 2) for c in ("Product", "rate (oz/ac)", "growth stage")),
    "Program 1",
    "Program ID",
)


def wi_2023(rows: list[Row]) -> list[Change]:
    rand = sheet_rows(ORIGINALS / "2023_WI_Arlington.xlsx", "Randomization")
    layout = wi_layout([(int(r["Plot"]), int(r["Trt"])) for r in rand])
    why = (
        "treatments and reps were assigned in plot order (101–104 the check, 105–108 Topguard …): from the "
        "trial's randomization (workbook 2023_WI_Arlington, sheet 'Randomization'; rep from the plot number) "
        "(DI54)"
    )
    # Each row carries its treatment's applications: they move with the treatment number.
    apps = {int(r["Trt - Environement Specific"]): tuple(r.get(c) for c in APP_COLUMNS) for r in rows}
    out = from_plots(rows, "Trt - Environement Specific", {p: t for p, (_, t) in layout.items()}, why)
    out += from_plots(rows, "Replication", {p: rep for p, (rep, _) in layout.items()}, why)
    for r in rows:
        new = apps[layout[int(r["Plot"])][1]]
        out += [Change(r, c, v, why) for c, v in zip(APP_COLUMNS, new, strict=True) if r.get(c) != v]
    return out


def mi_2023(rows: list[Row]) -> list[Change]:
    wb = load_workbook(ORIGINALS / "2023_MI_Lansing.xlsx", data_only=True, read_only=True)
    it = wb["Data"].iter_rows(values_only=True)
    dates, heads = next(it), next(it)
    # Each date's columns: % DI, % DS, DIX for the lower then the upper canopy.
    start = dates.index("FLS - 8/14/23 (R5)")
    col = next(i for i in range(start, start + 6) if heads[i] == "% DS - Upper")
    plot = heads.index("Plot")
    values = {int(r[plot]): r[col] for r in it if isinstance(r[plot], int | float)}
    wb.close()
    return from_plots(
        rows,
        "FLS Severity",
        values,
        "the frogeye column was the incidence (% DI upper canopy, 8/14/23 R5): the severity (% DS upper canopy, "
        "the same rating; workbook 2023_MI_Lansing, sheet 'Data') (DI54)",
    )


def ia_2024(rows: list[Row]) -> list[Change]:
    data = sheet_rows(ORIGINALS / "2024_IA_Ames.xlsx", "R.4_0")
    values = {int(r["Plot#"]): r.get("Av.FLSR5") for r in data if r.get("Plot#") is not None}
    return from_plots(
        rows,
        "FLS Severity",
        values,
        "frogeye was the R4 rating (8/16) while brown spot and SDS are R5 (9/9): frogeye from R5 too "
        "('Av.FLSR5', workbook 2024_IA_Ames, sheet 'R.4_0') (DI54)",
    )


def mo_2024(rows: list[Row]) -> list[Change]:
    why = (
        "the sheet's secondary disease, Septoria brown spot, was put under FLS: moved to SBS (2024 template, "
        "sheet 'Missouri') (DI54)"
    )
    return [Change(r, "SBS Severity", r.get("FLS Severity"), why) for r in rows] + [
        Change(r, "FLS Severity", None, why) for r in rows
    ]


def ms_2024_2(rows: list[Row]) -> list[Change]:
    why = (
        "'CLB Severity' is the sheet's 'CLB incidence (1-4)', a class, not a severity: removed, CLB left blank "
        "(2024 template, sheet 'MS #1') (DI54)"
    )
    return [Change(r, "CLB Severity", None, why) for r in rows if r.get("CLB Severity") is not None]


def ms_2023_2(rows: list[Row]) -> list[Change]:
    data = sheet_rows(ORIGINALS / "2023_MS_Stoneville_2.xlsx", "10DAA rate", header_row=2)
    values = {int(r["PLOT"]): r["TARG"] for r in data if isinstance(r.get("PLOT"), int)}
    return from_plots(
        rows,
        "Target Spot Severity",
        values,
        "target spot, rated with the other diseases 10 days after application (8/31/23), was left out "
        "(workbook 2023_MS_Stoneville_2, sheet '10DAA rate', column TARG) (DI54)",
    )


def nd_oakes_2023(rows: list[Row]) -> list[Change]:
    data = sheet_rows(ORIGINALS / "2023_ND_Oakes.xlsx", "Yield")
    yields = {int(r["plot #"]): r["yield"] for r in data if isinstance(r.get("plot #"), int)}
    src = "workbook 2023_ND_Oakes"
    return (
        from_plots(
            rows,
            "Yield (bu/ac)",
            {401: yields[401]},
            f"plot 401's yield was lost ({src}, sheet 'Yield') (DI54)",
        )
        + set_all(
            rows,
            "PlantingDate",
            datetime(2023, 5, 26),
            f"the planting date was Fargo's (2023-06-02); Oakes planted 2023-05-26 ({src}, sheet 'Trial Map') (DI54)",
        )
        + set_all(
            rows,
            "HarvestDate",
            datetime(2023, 10, 19),
            f"the harvest date was Fargo's (2023-10-12); Oakes harvested 2023-10-19 ({src}, sheet 'Yield') (DI54)",
        )
    )


def ne_2023(name: str) -> Callable[[list[Row]], list[Change]]:
    def fix(rows: list[Row]) -> list[Change]:
        data = sheet_rows(ORIGINALS / f"{name}.xlsx", "Raw Data")
        # The workbook's sixth treatment (Miravis Neo + Endigo ZCX, outside the protocol) was not compiled.
        values = {
            int(r["Plot"]): dry_to_13(r["Yield(bu/ac)"])
            for r in data
            if isinstance(r.get("Plot"), int)
            and r.get("Yield(bu/ac)") is not None
            and "Endigo" not in str(r["Entry"])
        }
        return from_plots(
            rows,
            "Yield (bu/ac)",
            values,
            "the workbook's yields are dry matter (its bushels = weight × (1 − moisture) / 60): at 13% moisture, "
            f"its 'Yield(bu/ac)' × 100/87 (workbook {name}, sheet 'Raw Data') (DI54)",
        )

    return fix


def in_vincennes_2023(rows: list[Row]) -> list[Change]:
    why = (
        "the cooperator notes 'Topsin applied with 4.5 fl oz (protocol says 20 fl oz)' (an ARM setting error; "
        "workbook 2023_IN_Vincennes): 4.5 (DI54)"
    )
    return [
        Change(r, "Application 1 - rate (oz/ac)", "36+4+4.5", why)
        for r in rows
        if r.get("Trt - Environement Specific") == 8 and r.get("Application 1 - rate (oz/ac)") == "36+4+20"
    ]


def il_2022(rows: list[Row]) -> list[Change]:
    why = (
        "frogeye is on the cooperator's 'linear severity rating scale 0-9, 0 = no symptoms, 1 = 10% of leaf area "
        "covered … 9 = 90%' (Septoria in %): the mean score × 10 (workbook 2022_IL_Shawneetown) (DI54)"
    )
    return [
        Change(r, "FLS Severity", round(r["FLS Severity"] * 10, 6), why)
        for r in rows
        if isinstance(r.get("FLS Severity"), int | float) and r["FLS Severity"] != 0
    ]


def ar_2022(rows: list[Row]) -> list[Change]:
    return set_all(
        [r for r in rows if r.get("Application 1 - growth stage") is not None],
        "Application 1 - growth stage",
        "R4",
        "applied 8/15/22 with the plants at early R4, every timing listed R4 (workbook 2022_AR_Kerr, sheet "
        "'Trial details'): R4, not R3 (DI54)",
    )


def notes(values: dict[int, str], source: str) -> Callable[[list[Row]], list[Change]]:
    def fix(rows: list[Row]) -> list[Change]:
        return from_plots(
            rows, "Notes", values, f"the cooperator's note or record, left out ({source}) (DI54)"
        )

    return fix


# ── 2025: the template the cooperators filled in, a sheet per state (DI54, 2026-12-18) ─────────────────────

TEMPLATE_2025 = DATA / "soybean-foliar/raw/2025_uniform-trials_state-sheets.xlsx"
T25 = "2025 template"


def sheet_2025(sheet: str, location: str | None = None) -> list[Row]:
    """A 2025 template sheet's plot rows (those with a plot number), each with '_row', its row in the sheet;
    only `location`'s where the sheet holds several trials (a blank location carries the one above)."""
    rows = sheet_rows(TEMPLATE_2025, sheet)
    out, at = [], None
    for i, r in enumerate(rows, start=2):
        at = str(r["Location"]).strip() if r.get("Location") is not None else at
        if isinstance(r.get("Plot"), int | float) and (location is None or at == location):
            out.append({**r, "_row": i})
    return out


def la_2025(rows: list[Row]) -> list[Change]:
    sheet = sheet_2025("Louisiana")
    stages = {r.get("Application Timing") for r in sheet if str(r.get("Fungicide")).upper() == "TRIVAPRO"}
    if stages != {"R5"}:
        raise ValueError(f"2025 LA Trivapro timings {stages}")
    planted = {r.get("Planting date") for r in sheet}
    harvested = {r.get("Harvest date") for r in sheet}
    if len(planted) != 1 or len(harvested) != 1:
        raise ValueError(f"2025 LA dates {planted}, {harvested}")
    src = f"{T25}, sheet 'Louisiana'"
    return (
        set_all(
            [r for r in rows if r.get("Application 1 - Product") == "Trivapro"],
            "Application 1 - growth stage",
            "R5",
            f"Trivapro (13.7 fl oz/A) was applied at R5 on all four plots, not R3 ({src}) (DI54)",
        )
        + set_all(
            rows,
            "PlantingDate",
            planted.pop(),
            f"planted 2025-03-26, not 2025-05-06, and harvested 2025-07-29, not 2025-07-09 (64 days after "
            f"the date given for planting) ({src}) (DI54)",
        )
        + set_all(
            rows,
            "HarvestDate",
            harvested.pop(),
            f"planted 2025-03-26, not 2025-05-06, and harvested 2025-07-29, not 2025-07-09 (64 days after "
            f"the date given for planting) ({src}) (DI54)",
        )
    )


def nc_rocky_mount_2025(rows: list[Row]) -> list[Change]:
    """Row width only. The sheet's '.' for the disease (severity blank, all 40 plots) is read as DI50 reads a
    blank: rated, nothing found (the maintainer, 2026-12-18), as the compiled sheet's frogeye 0s already say."""
    sheet = sheet_2025("North Carolina", "Rocky Mount")
    widths = {str(r.get("Row Spacing (in)")).strip() for r in sheet}
    if len(sheet) != 40 or widths != {"30 in"}:
        raise ValueError(f"2025 NC Rocky Mount: {len(sheet)} plots, row widths {widths}")
    return set_all(
        rows,
        "Row Width (in)",
        30,
        f"rows 30 in, not 36 (Lewiston-Woodville's; F20: the compiled sheet's 36 against the combined file's 30) "
        f"({T25}, sheet 'North Carolina', Rocky Mount) (DI54)",
    )


def ky_2025(rows: list[Row]) -> list[Change]:
    return [
        Change(
            r,
            "FLS Severity",
            None,
            "frogeye was the third of the plot's three readings at the last rating only: the sheet's three "
            f"ratings instead, each the mean of its three readings, with incidence (added from the {T25}) (DI54)",
        )
        for r in rows
        if r.get("FLS Severity") is not None
    ]


@dataclass(frozen=True)
class Supplement:
    """What a cooperator's sheet adds beside the corrections: ratings to add ('plot' the source's plot number;
    the source's ratings of those diseases are replaced), Source extras (plot number, column, value), the
    trial's notes, and what it is, for the Provenance."""

    ratings: list[Row]
    extras: list[Row]
    notes: str | None
    description: str


SEV = re.compile(r"FLS Sev% (\d) +\((\d+)/(\d+)/(\d+)\)")
INC = re.compile(r"FLS Inc % \((\d+)/(\d+)/(\d+)\)")


def ky_ratings(sheet: str) -> Supplement:
    """KY's frogeye: three readings per plot on each of three dates, and the incidence; each date's severity is
    the mean of its readings, the readings in Source extras with the sheet's Phyto % and defoliation."""
    data = sheet_2025(sheet)
    ratings, extras = [], []
    for r in data:
        plot = int(r["Plot"])
        by_date: dict[date, list[float]] = {}
        incidence: dict[date, float] = {}
        for col, v in r.items():
            if (m := SEV.fullmatch(col)) is not None and v is not None:
                by_date.setdefault(date(int(m[4]), int(m[2]), int(m[3])), []).append(float(v))
            elif (m := INC.fullmatch(col)) is not None and v is not None:
                incidence[date(int(m[3]), int(m[1]), int(m[2]))] = float(v)
        for when, readings in sorted(by_date.items()):
            if len(readings) != 3:
                raise ValueError(f"{sheet} plot {plot} {when}: {readings}")
            ratings.append(
                {
                    "plot": plot,
                    "date": when,
                    "disease": "frogeye leaf spot",
                    "severity_pct": round(sum(readings) / 3, 6),
                    "incidence_pct": incidence.get(when),
                }
            )
        for col, v in r.items():
            if v is not None and (SEV.fullmatch(col) or col.startswith(("Phyto", "Defoliation"))):
                extras.append({"plot": plot, "column": f"{T25} '{sheet}': {col}", "value": str(v)})
    return Supplement(
        ratings,
        extras,
        None,
        f"frogeye rated on three dates, three readings a plot (severity %) and the incidence (%) ({T25}, "
        f"sheet '{sheet}'): each date's severity the mean of its readings; the readings, Phyto % and "
        "defoliation in Source extras (DI54)",
    )


def sheet_extras(
    sheet: str, location: str | None, columns: tuple[str, ...], what: str
) -> Callable[[], Supplement]:
    def make() -> Supplement:
        extras = [
            {"plot": int(r["Plot"]), "column": f"{T25} '{sheet}': {c}", "value": str(r[c])}
            for r in sheet_2025(sheet, location)
            for c in columns
            if r.get(c) is not None
        ]
        return Supplement([], extras, None, f"{what} ({T25}, sheet '{sheet}'), in Source extras (DI54)")

    return make


def trial_note(text: str, what: str) -> Callable[[], Supplement]:
    return lambda: Supplement([], [], text, f"{what} ({T25}): the trial's notes (DI54)")


MS_TA_NOTES = (
    "The cooperator: diseases rated on a 0–9 scale; target spot severity on 0–9 within the canopy; the "
    "'incidence' column is target spot's position in the canopy (0–9: 1–3 lower, 4–6 middle, 7–9 upper), "
    "not a %."
)
AR_NOTES = (
    "The cooperator: the protocol's change of Delaro Complete for Miravis Top did not reach the technicians "
    "(Delaro Complete applied); Quilt and Quilt Xcel differ, and the product used was a Quilt Xcel ('QX'; the "
    "sheet writes 'Generic Quilt Xcel' at the generic Quilt's codes 6 and 9: the generic, DI55)."
)
AL_NOTES = (
    "The cooperator cannot explain the low yields of the check plots: perhaps a plant health effect during a "
    "hot, dry pod fill; parts of some plots were lost to the irrigation wheel; significant damage from taproot "
    "decline and southern blight. Withheld from the export (DI46)."
)

# Per trial: (the file, what it adds), after the corrections.
SUPPLEMENTS: dict[Key, list[tuple[Path, Callable[[], Supplement]]]] = {
    (2025, "KY", "Princeton"): [(TEMPLATE_2025, lambda: ky_ratings("Kentucky - Princeton"))],
    (2025, "KY", "Bowling_Green"): [(TEMPLATE_2025, lambda: ky_ratings("Kentucky - Bowling Green"))],
    (2025, "LA", "Winnsboro"): [
        (TEMPLATE_2025, sheet_extras("Louisiana", None, ("Phyto (0-9)",), "a Phyto score (0–9) per plot"))
    ],
    (2025, "MS", "Stoneville_1"): [
        (
            TEMPLATE_2025,
            sheet_extras("Mississippi-TW", None, ("MISC.-PHYTO",), "a Phyto rating per plot"),
        )
    ],
    (2025, "MS", "Stoneville_2"): [
        (
            TEMPLATE_2025,
            sheet_extras(
                "Mississippi-TA",
                None,
                ("Primary Disease Incidence (%)", "MISC.-PHYTO"),
                "target spot's position in the canopy (0–9, headed 'incidence') and a Phyto rating per plot",
            ),
        ),
        (TEMPLATE_2025, trial_note(MS_TA_NOTES, "the cooperator's notes on the scales")),
    ],
    (2025, "AR", "Kerr"): [(TEMPLATE_2025, trial_note(AR_NOTES, "the cooperator's notes"))],
    (2025, "AL", "Tallassee"): [(TEMPLATE_2025, trial_note(AL_NOTES, "the cooperator's note"))],
}


# ── The 2024 and 2025 templates' treatment codes and protocols (DI55) ───────────────────────────────────────

COMBINED = DATA / "soybean-foliar/raw/2022-2025_uniform-trials_combined.xlsx"
TEMPLATES = {2024: DATA / "soybean-foliar/raw/2024_uniform-trials_state-sheets.xlsx", 2025: TEMPLATE_2025}
PROTOCOL_SHEET = "Trt List and Codes"
STATE_NAMES = {"kentucky": "KY", "north carolina": "NC"}


@dataclass(frozen=True)
class CodedPlot:
    """A plot of a template's state sheet: the cooperator's treatment code and what they wrote for it."""

    sheet: str
    row: int
    year: int
    state: str
    location: str | None
    plot: int | None
    code: int | None
    code_written: Any  # the cell as written ('.' where TN 2024 gives none)
    fungicide: Any
    rate: Any
    timing: Any
    yield_bu_a: float | None


def protocol_rows(path: Path) -> list[tuple[int, Any, Any, Any]]:
    """A template's treatment list ('Trt List and Codes'): (code, fungicide, rate, timing) as written."""
    return [
        (int(r[0]), r[1], r[2], r[3])
        for r in sheet_values(path, PROTOCOL_SHEET)[1:]
        if isinstance(r[0], int | float)
    ]


def master_rows() -> list[tuple[int, Any, Any, Any]]:
    """The original analyst's code list for 2022–25 (the combined file's 'Trt and State Codes', 'Treatment
    Codes': 1–36, assigned from the products' names): (code, name, rate, timing) as written."""
    rows = sheet_values(COMBINED, "Trt and State Codes")
    start = next(i for i, r in enumerate(rows) if r[0] == "Trt" and r[1] == "Trt Name") + 1
    out = []
    for r in rows[start:]:
        if not isinstance(r[0], int | float):
            break
        out.append((int(r[0]), r[1], r[2], r[3]))
    return out


def sheet_values(path: Path, sheet: str) -> list[list[Any]]:
    wb = load_workbook(path, data_only=True, read_only=True)
    rows = [list(r) for r in wb[sheet].iter_rows(values_only=True)]
    wb.close()
    return rows


def _column(header: list[str], *starts: str) -> int | None:
    return next((j for j, h in enumerate(header) if h.lower().startswith(starts)), None)


def _number(v: Any) -> float | None:
    v = clean_value(v)
    if isinstance(v, int | float):
        return float(v)
    try:
        return float(str(v)) if v is not None else None
    except ValueError:
        return None


def coded_plots(year: int) -> list[CodedPlot]:
    """Every plot of the year's template state sheets ('Template', a sample sheet, left out), with the code the
    cooperator recorded, and its location (the county where a sheet has no location column); the year the template's (OH's year column is a fill-down series), but for a sheet of an
    earlier trial (2024's 2023 VA Suffolk). Where a sheet's code and product columns are swapped (2024 MO and others: the product
    under the code heading), they are read the right way round; SD 2024's rows repeat per rating: once a plot."""
    path = TEMPLATES[year]
    wb = load_workbook(path, data_only=True, read_only=True)
    out: list[CodedPlot] = []
    for name in wb.sheetnames:
        if name in (PROTOCOL_SHEET, "Template"):
            continue
        rows = [list(r) for r in wb[name].iter_rows(values_only=True)]
        header = [str(h).strip() if h is not None else "" for h in rows[0]]
        col = {
            "code": _column(header, "treatment code", "treatment #"),
            "fungicide": _column(header, "fungicide"),
            "rate": _column(header, "rate", "fungicide application rate"),
            "timing": _column(header, "application timing", "fungicide application tim"),
            "plot": _column(header, "plot"),
            "year": _column(header, "year"),
            "state": _column(header, "state"),
            "location": _column(header, "location"),
            "county": _column(header, "county"),
            "yield": _column(header, "yield"),
        }
        if header[col["fungicide"] or 0].lower().startswith("fungicide application"):
            col["fungicide"] = header.index("Fungicide")
        seen: set[tuple[Any, ...]] = set()
        location, state = None, ""
        for i, r in enumerate(rows[1:], start=2):

            def get(k: str, r: list[Any] = r, col: dict[str, int | None] = col) -> Any:
                j = col[k]
                return r[j] if j is not None and j < len(r) else None

            plot = _number(get("plot"))
            if plot is None or not plot.is_integer() or (get("code") is None and get("fungicide") is None):
                continue
            place = get("location") if col["location"] is not None else get("county")
            location = str(place).strip() if clean_value(place) is not None else location
            same = (location, plot, get("code"), get("fungicide"), get("timing"), get("yield"))
            if same in seen:  # SD 2024: a row per plot and rating
                continue
            seen.add(same)
            code, fungicide = get("code"), get("fungicide")
            if isinstance(code, str) and _number(code) is None and _number(fungicide) is not None:
                code, fungicide = fungicide, code  # the two columns swapped
            state = str(get("state")).strip() if clean_value(get("state")) is not None else state
            if state.lower() in STATE_NAMES:
                state = STATE_NAMES[state.lower()]
            elif (m := re.match(r"[A-Z]{2}\b", state)) is not None:
                state = m[0]
            number = _number(code)
            out.append(
                CodedPlot(
                    name,
                    i,
                    # The template's year; a sheet of an earlier year's trial says so (2024's 2023 VA Suffolk).
                    # OH's year column runs 2024, 2025, 2026 … down the rows (a fill-down series).
                    int(y) if (y := _number(get("year"))) is not None and y < year else year,
                    state,
                    location,
                    int(plot),
                    int(number) if number is not None and number.is_integer() else None,
                    code,
                    fungicide,
                    get("rate"),
                    get("timing"),
                    _number(get("yield")),
                )
            )
    wb.close()
    return out


PIVOT = "pivot track through the plot (highlighted in the cooperator's sheet)"
CARRY = "weight and test weight unlike the other plots, beside an unharvested plot: combine carry-over?"

TEMPLATE_2024 = DATA / "soybean-foliar/raw/2024_uniform-trials_state-sheets.xlsx"


def original(name: str) -> Path:
    return ORIGINALS / f"{name}.xlsx"


# Per trial: (the file the corrections come from, the corrections).
CORRECTIONS: dict[Key, list[tuple[Path, Callable[[list[Row]], list[Change]]]]] = {
    (2022, "AR", "Kerr"): [(original("2022_AR_Kerr"), ar_2022)],
    (2022, "IL", "Shawneetown"): [(original("2022_IL_Shawneetown"), il_2022)],
    (2023, "WI", "Arlington"): [(original("2023_WI_Arlington"), wi_2023)],
    (2023, "MI", "Lansing"): [
        (original("2023_MI_Lansing"), mi_2023),
        (
            original("2023_MI_Lansing"),
            notes(
                dict.fromkeys((204, 205, 303, 304, 311, 401, 402), PIVOT),
                "workbook 2023_MI_Lansing, sheet 'Data'",
            ),
        ),
    ],
    (2023, "MS", "Stoneville_2"): [(original("2023_MS_Stoneville_2"), ms_2023_2)],
    (2023, "ND", "Oakes"): [(original("2023_ND_Oakes"), nd_oakes_2023)],
    (2023, "NE", "Harvard"): [(original("2023_NE_Harvard"), ne_2023("2023_NE_Harvard"))],
    (2023, "NE", "Concord"): [(original("2023_NE_Concord"), ne_2023("2023_NE_Concord"))],
    (2023, "IN", "Vincennes"): [(original("2023_IN_Vincennes"), in_vincennes_2023)],
    (2023, "IN", "West_Lafayette"): [
        (
            original("2023_IN_West-Lafayette"),
            notes(
                {
                    110: "harvested length 20.9 ft against about 30 ft on the other plots: yield per acre inflated?"
                },
                "workbook 2023_IN_West-Lafayette, sheet 'Harvest Data'",
            ),
        )
    ],
    (2023, "AL", "Shorter"): [
        (
            original("2023_AL_Shorter"),
            notes({107: CARRY, 410: CARRY}, "workbook 2023_AL_Shorter, sheet 'Data'"),
        )
    ],
    (2024, "IA", "Ames"): [(original("2024_IA_Ames"), ia_2024)],
    (2024, "MO", "Columbia"): [(TEMPLATE_2024, mo_2024)],
    (2024, "MS", "Stoneville_2"): [(TEMPLATE_2024, ms_2024_2)],
    (2025, "LA", "Winnsboro"): [(TEMPLATE_2025, la_2025)],
    (2025, "NC", "Edgecomb"): [(TEMPLATE_2025, nc_rocky_mount_2025)],
    (2025, "KY", "Princeton"): [(TEMPLATE_2025, ky_2025)],
    (2025, "KY", "Bowling_Green"): [(TEMPLATE_2025, ky_2025)],
}

# Diseases rated but not usable, left blank rather than read as not found (common.zero_unrated, DI50).
KEEP_BLANK: dict[Key, dict[str, str]] = {
    (2024, "MS", "Stoneville_2"): {
        "Cercospora leaf blight": "rated as incidence classes 1–4 and on a 0–6 scale, neither a severity (DI54)"
    },
    (2025, "IA", "Ames"): {
        "Cercospora leaf blight": "rated (0, 33.3, 66.7, 100 on the intermediate compilation, scale unknown) but "
        "not in the pipeline input (DI54)"
    },
}


def correct(key: Key, rows: list[Row]) -> tuple[list[tuple[Change, Any]], list[Path]]:
    """Apply the trial's corrections to its rows in place: (change, value replaced) for each, and the files
    they came from."""
    done, sources = [], []
    for source, fix in CORRECTIONS.get(key, []):
        changes = fix(rows)
        for c in changes:
            old = c.row.get(c.column)
            c.row[c.column] = c.new
            done.append((c, old))
        if changes and source not in sources:
            sources.append(source)
    return done, sources


def supplement(key: Key) -> list[tuple[Path, Supplement]]:
    """What the cooperators' sheets add to the trial (`SUPPLEMENTS`), with the file each comes from."""
    return [(source, make()) for source, make in SUPPLEMENTS.get(key, [])]
