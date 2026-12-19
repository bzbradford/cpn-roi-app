"""Corn 2019 and 2020 uniform fungicide trials from the coordinator's plot workbooks → data template.

    uv run python -m curation.adapters.corn_uniform_2019_2020 [--force] [TRIAL_ID ...]

Sources: data/corn-foliar/raw/coordinator/2019_uniform-trials_plots.xlsx and 2020_uniform-trials_plots.xlsx,
one sheet per state, each the cooperators' plots restacked by the trial coordinator (2020 adds 'Treatment
codes', the protocol's codes 1–19). These are the plots behind the coordinator's ANOVA workbook, from which
the 44 trials of these years were first curated as means only (adapters/corn_trial_means.py, DI1). Each
workbook written here takes the means-only workbook's trial ID and legacy ID and replaces it (a means-only
workbook is replaced without --force; one with plots is not). Run it before corn_trial_means, which skips
trials that have plots. checks/corn_uniform_2019_2020_parity.py compares the plots with the ANOVA means
and the legacy fit.

What the conversion does, recorded in each file's Provenance sheet:
- trials as listed in TRIALS; two the ANOVA workbook lacks are new (2019 AL Baldwin's second planting,
  2020 MO Knox; DI26, DI27);
- treatments: the sheet's own codes where it has them (2019 LA, 2019 ON, 2020 IL), else the untreated check
  first and the rest in order of first appearance; a treatment listed twice is two treatments where the
  sheet tells the entries apart (ENTRIES), else one with two plots per rep; product names through
  schema/aliases.csv; rates in fl oz/A unless the sheet says otherwise; timings as recorded;
- severities to the Foliar disease sheet as 'Whole plot (%)' unless the header names the leaf, dated where
  the header dates them; 'Total foliar disease severity' as disease 'total foliar'; disease names not in
  the list are kept in Source extras;
- yield in bu/A; the derived 'lbs' (yield × 56) and 'metricyield' (yield × 62.77) columns are not kept
  (values that disagree with the yield are kept in Source extras), nor 'Fungicide class' (the product list
  carries FRAC groups);
- entry fixes in FIXES, each noted where it applies (DI28–DI30); every plot is kept.

After the conversion, every adapter of a foliar system: class-scale severities to % (`common.rate_scale`,
DI51), then diseases not recorded at a rating as 0 (`common.zero_unrated`, DI50).
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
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
    parse_rates,
    rate_scale,
    treatment,
    write,
    zero_unrated,
)
from curation.adapters.corn_trial_means import legacy_id as anova_trial
from curation.adapters.corn_trial_means import read as read_anova
from curation.adapters.corn_uniform_2022 import header_key as header_key_2022
from curation.adapters.corn_uniform_2022 import yes_no
from curation.adapters.corn_upload import disease_name, num, plot_id, treatment_rows
from curation.schema import system_spec
from curation.validate import validate

TOOL = "adapters/corn_uniform_2019_2020.py"
SYSTEM = "corn-foliar"
SOURCES = {
    2019: DATA / "corn-foliar/raw/coordinator/2019_uniform-trials_plots.xlsx",
    2020: DATA / "corn-foliar/raw/coordinator/2020_uniform-trials_plots.xlsx",
}
OUT = DATA / "corn-foliar/clean"
BU = 56  # lb per bushel of corn
METRIC = 62.77  # kg/ha per bu/A, as the sheets compute it


@dataclass(frozen=True)
class Spec:
    """One trial: where it is in the workbooks, and what it is called."""

    year: int
    sheet: str
    county: (
        str | None
    )  # the County column as written (spaces normalized); None where the sheet leaves it blank
    trial_id: str  # the means-only workbook's (DI1), so this one replaces it
    legacy_id: str | None
    county_fixed: str | None = None  # the county, where the sheet's is misspelt or missing
    location: str | None = None
    planted: date | None = None  # only the rows with this planting date (2019 AL: two plantings in one block)


TRIALS = [
    Spec(2019, "Alabama", "Baldwin", "2019_AL_Baldwin", "19_AL_1", planted=date(2019, 3, 19)),
    Spec(2019, "Alabama", "Baldwin", "2019_AL_Baldwin_2", None, planted=date(2019, 5, 1)),
    Spec(2019, "Arkansas", "Jefferson", "2019_AR_Jefferson", "19_AR_1"),
    Spec(2019, "Delaware", "Sussex", "2019_DE_Sussex", "19_DE_1"),
    Spec(2019, "Iowa", "O'Brien", "2019_IA_OBrien", "19_IA_1"),
    Spec(2019, "Iowa", "Boone", "2019_IA_Boone", "19_IA_2"),
    Spec(2019, "Iowa", "Floyd", "2019_IA_Floyd", "19_IA_3"),
    Spec(2019, "Iowa", "Washington", "2019_IA_Washington", "19_IA_4"),
    Spec(2019, "Iowa", "Hancock", "2019_IA_Hancock", "19_IA_5"),
    Spec(2019, "Illinois", "Stephenson", "2019_IL_Stephenson", "19_IL_2"),
    Spec(2019, "Illinois", "White", "2019_IL_White", "19_IL_3"),
    Spec(2019, "Illinois", "Warren", "2019_IL_Warren", "19_IL_4"),
    Spec(2019, "Illinois", "Champaign", "2019_IL_Champaign", "19_IL_5"),
    Spec(2019, "Indiana", "Tippacanoe", "2019_IN_Tippecanoe", "19_IN_1", "Tippecanoe"),
    Spec(2019, "Indiana", "Knox", "2019_IN_Knox", "19_IN_2"),
    Spec(2019, "Kentucky", "Caldwell", "2019_KY_Caldwell_2", "19_KY_1"),
    Spec(2019, "Kentucky", "Fayette", "2019_KY_Fayette", "19_KY_2"),
    Spec(2019, "Louisiana", "Franklin", "2019_LA_Franklin", "19_LA_1"),
    Spec(2019, "Michigan", "Ingham", "2019_MI_Ingham", "19_MI_1"),
    Spec(2019, "Missouri", "Boone", "2019_MO_Boone", "19_MO_1"),
    Spec(2019, "Mississippi", "Washington", "2019_MS_Washington", "19_MS_1"),
    Spec(2019, "North Dakota", "Cass", "2019_ND_Cass", "19_ND_1"),
    Spec(2019, "Ontario", "ChathamKent", "2019_ON_Chatham-Kent", "19_ON_1", "Chatham-Kent"),
    Spec(2019, "South Dakota", "Brookings", "2019_SD_Brookings", "19_SD_1"),
    Spec(2019, "Tennessee", "Gibson", "2019_TN_Gibson", "19_TN_1"),
    Spec(2019, "Virginia", "Suffolk", "2019_VA_Suffolk", "19_VA_1"),
    Spec(2020, "Arkansas", "Jefferson", "2020_AR_Jefferson", "20_AR_1"),
    Spec(2020, "Delaware", "Sussex", "2020_DE_Sussex_2", "20_DE_1"),
    Spec(2020, "Iowa", "Obrien", "2020_IA_OBrien", "20_IA_1", "O'Brien"),
    Spec(2020, "Iowa", "Washington", "2020_IA_Washington", "20_IA_2"),
    Spec(2020, "Iowa", "Boone", "2020_IA_Boone", "20_IA_3"),
    Spec(2020, "Illinois", "StClair", "2020_IL_StClair", "20_IL_1", "St. Clair"),
    Spec(2020, "Indiana", "Knox", "2020_IN_Knox", "20_IN_1"),
    Spec(2020, "Indiana", "Tippecanoe", "2020_IN_Tippecanoe_2", "20_IN_2"),
    Spec(2020, "Kentucky", "Caldwell", "2020_KY_Caldwell_2", "20_KY_1"),
    Spec(2020, "Louisiana", "Franklin", "2020_LA_Franklin_2", "20_LA_1"),
    Spec(2020, "Michigan", "Ingham", "2020_MI_Ingham_4", "20_MI_1"),
    Spec(2020, "Missouri", "Boone", "2020_MO_Boone", "20_MO_1"),
    Spec(2020, "Missouri", "Knox", "2020_MO_Knox", None),
    Spec(2020, "Mississippi", "Washington", "2020_MS_Washington", "20_MS_1"),
    Spec(2020, "North Dakota", "Cass", "2020_ND_Cass", "20_ND_1"),
    Spec(2020, "Nebraska", "Clay", "2020_NE_Clay", "20_NE_1"),
    Spec(2020, "Ohio", None, "2020_OH_Columbus", "20_OH_1", location="Columbus"),
    Spec(2020, "Ontario", "Ridgetown", "2020_ON_Chatham-Kent", "20_ON_1", "Chatham-Kent", "Ridgetown"),
    Spec(2020, "South Dakota", "Brookings", "2020_SD_Brookings", "20_SD_1"),
    Spec(2020, "Tennessee", None, "2020_TN_Gibson", "20_TN_1", "Gibson"),
]

# Where the county comes from elsewhere: why.
COUNTY_SOURCE = {
    "2020_TN_Gibson": "no county in the sheet: Gibson, as the legacy fit input has it (C18)",
    "2020_OH_Columbus": "no county in the sheet: the town Columbus, as the legacy fit input has it (C18)",
    "2020_ON_Chatham-Kent": "the sheet's county 'Ridgetown' is the town; the municipality is Chatham-Kent",
}

# Trials the ANOVA workbook lacks, and other trial-level findings: Provenance notes.
NOTES = {
    "2019_AL_Baldwin": "the sheet's rows planted 2019-03-19; those planted 2019-05-01 are 2019_AL_Baldwin_2 (DI26)",
    "2019_AL_Baldwin_2": "not in the ANOVA workbook: the sheet's rows planted 2019-05-01, a second planting beside "
    "19_AL_1 (DI26, C19)",
    "2020_MO_Knox": "not in the ANOVA workbook or the legacy fit; no untreated check: Aproach Prima VT/R1 is where "
    "Boone has the check (DI27, C22)",
    "2020_MO_Boone": "planting and harvest dates split by treatment, not plot: 2020-06-04 and 2020-10-19 for the first "
    "ten treatments in the sheet's order, 2020-06-17 and 2020-11-09 for the rest (DI27, C22)",
}

# Trials whose 'Total foliar disease severity' column is not the total of the ratings (Delaware: 0–10
# beside GLS ratings of 45–85; the ANOVA workbook's severities are the GLS rating in 2019, GLS + Curvularia
# in 2020): kept in Source extras, not as 'total foliar' (DI30).
NOT_TOTAL = {"2019_DE_Sussex", "2020_DE_Sussex_2"}

# Disease names as written → the list's (beyond corn_upload.DISEASES).
DISEASE_NAMES = {
    "cr": "common rust",
    "commonrust": "common rust",
    "common corn rust": "common rust",
    "southernrust": "southern rust",
    "bls": "bacterial leaf streak",
    "goss's": "Goss's wilt",
    "diplodia leaf streak": "Diplodia leaf streak",
}


# ── Reading ──────────────────────────────────────────────────────────────────────────────────────────

LEAVES = {"ear leaf +2": "whole_plot", "ear leaf": "ear"}  # 'ear leaf +2' (MI 2019): the leaves together


def header_key(h: Any, year: int) -> tuple[str, date | None, str] | None:
    """A header → (our key, rating date if the header dates it, leaf column), or None (Source extras)."""
    if h is None:
        return None
    text = " ".join(str(h).split()).lower()
    when: date | None = None
    if m := re.search(r"\b(\d{1,2})/(\d{1,2})$", text):  # Louisiana 2019: 'Primary … (%) 8/1'
        when = date(year, int(m[1]), int(m[2]))
    elif m := re.search(r"\b(\d{1,2}) (aug|sep|oct)\b", text):  # Michigan 2019: '… ear leaf +2 26 Sep'
        when = datetime.strptime(f"{m[1]} {m[2]} {year}", "%d %b %Y").date()
    leaf = next((col for words, col in LEAVES.items() if words in text), "whole_plot")
    if m := re.match(r"avg gls % severity (\d+) daa (\d+)\.(\d+)\.(\d+)$", text):  # Delaware 2020
        return "gls", date(2000 + int(m[4]), int(m[2]), int(m[3])), "whole_plot"
    for prefix, key in (
        ("replicate", "rep"),
        ("treatment code", "code"),
        ("treatment", "code"),
        ("total disease severity", "total"),
        ("primiary foliar disease", "dis1"),
        ("lbs", "lbs"),
        ("metricyield", "metric"),
        ("test weight", "test_weight"),
        ("moisture", "moisture"),
        ("additional foliar disease_1", "dis4"),
        ("additional disease_1 severity", "sev4"),
        ("additional foliar disease_2", "dis5"),
        ("additional disease_2 severity", "sev5"),
    ):
        if text == prefix or text.startswith((prefix + " ", prefix + "_")):
            return key, when, leaf
    if text.startswith("weight "):
        return None  # Delaware 2020's plot weight: Source extras
    k = header_key_2022(text)
    if k is None or k[0].startswith("named:"):
        return None
    return k[0], when or k[1], leaf


@dataclass
class Block:
    """A header row and the rows under it (2020 AR and ON repeat the header above a second block)."""

    header_row: int
    header: tuple[Any, ...]
    rows: list[tuple[int, tuple[Any, ...]]]


def blocks(ws: Any) -> tuple[list[Block], list[tuple[int, tuple[Any, ...]]]]:
    """The sheet's header rows (any row with 'Year' and 'County') and the rows under each; rows above
    the first header (banners)."""
    out: list[Block] = []
    above = []
    for i, values in enumerate(ws.iter_rows(values_only=True), start=1):
        if all(clean_value(v) is None for v in values):
            continue
        cells = [" ".join(str(v).split()).lower() if v is not None else "" for v in values]
        if "year" in cells and "county" in cells:
            out.append(Block(i, values, []))
        elif out:
            out[-1].rows.append((i, values))
        else:
            above.append((i, values))
    return out, above


def severity(v: Any) -> tuple[float | None, str | None]:
    """A severity cell → (value, note): '2 (trace)' → (2, …)."""
    if (x := num(v)) is not None:
        return x, None
    if isinstance(v, str) and (m := re.match(r"^\s*(\d+(?:\.\d+)?)\s*\((.+)\)\s*$", v)):
        return float(m[1]), f"'{v}' read as {m[1]}"
    return None, None


def read_rows(bs: list[Block], year: int) -> tuple[list[Row], list[tuple[int, str, Any]]]:
    """Every data row as a dict (our keys; 'sevs': [(disease, date, leaf, value, column)]), and unmapped
    cells (source row, header, value). Later blocks are read with the first block's header (2020 AR's
    second header row is garbled). Rows without a year (formula leftovers below the data) are skipped."""
    header = bs[0].header
    keys = [header_key(h, year) for h in header]
    rows, extras = [], []
    for k, b in enumerate(bs, start=1):
        for i, values in b.rows:
            if clean_value(values[[str(h).strip() if h else "" for h in header].index("Year")]) is None:
                continue
            row: Row = {"_row": i, "_block": k, "sevs": []}
            unmapped = []
            for key, h, v in zip(keys, header, values, strict=False):
                v = clean_value(v)
                if v is None:
                    continue
                name = " ".join(str(h).split()) if h is not None else "(no header)"
                if key is None:
                    unmapped.append((i, name, v))
                elif key[0].startswith(("sev", "total", "gls")):
                    row["sevs"].append((key[0], key[1], key[2], v, name))
                else:
                    row.setdefault(key[0], v)
            sevs = []
            for slot, when, leaf, v, name in row["sevs"]:
                disease = {"total": "total foliar", "gls": "gray leaf spot"}.get(slot) or row.get(
                    f"dis{slot.removeprefix('sev')}"
                )
                sevs.append((disease, when, leaf, v, name))
            # Indiana 2019: 'TAR SPOT' in MISC with a severity in the unnamed column beside it
            if (d := known_disease(row.get("misc"))) and any(n == "(no header)" for _, n, _ in unmapped):
                v = next(v for _, n, v in unmapped if n == "(no header)")
                sevs.append((d, None, "whole_plot", v, f"MISC ('{row['misc']}') and the column beside it"))
                unmapped = [u for u in unmapped if u[1] != "(no header)"]
                row.pop("misc")
            row["sevs"] = sevs
            rows.append(row)
            extras.extend(unmapped)
    return rows, extras


def text(v: Any) -> str | None:
    v = clean_value(v)
    return " ".join(str(v).split()) if v is not None else None


def known_disease(raw: Any) -> str | None:
    """The list's name for a disease as written, or None if it is not in the list."""
    t = text(raw)
    if t is None:
        return None
    name = disease_name(DISEASE_NAMES.get(t.lower(), t))
    return name if name in system_spec(SYSTEM).lists["corn_foliar_disease"] else None


def trial_rows(spec: Spec, wb: Any) -> tuple[list[Row], list[tuple[int, str, Any]], list[Any]]:
    """The trial's rows, its unmapped cells, and the banner rows above the sheet's header."""
    bs, above = blocks(wb[spec.sheet])
    rows, extras = read_rows(bs, spec.year)
    mine = [
        r
        for r in rows
        if text(r.get("county")) == spec.county
        and (spec.planted is None or as_date(r.get("planting_date")) == spec.planted)
    ]
    ids = {r["_row"] for r in mine}
    return mine, [x for x in extras if x[0] in ids], above


# ── Entry fixes ──────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Fix:
    """Set fields on the rows `match` selects; `note` goes to Provenance (step 'corrected')."""

    match: Callable[[Row], bool]
    set: dict[str, Any]
    note: str


def where(**fields: Any) -> Callable[[Row], bool]:
    """Rows whose fields equal these (text compared with spaces normalized); '_row' selects source rows."""

    def ok(r: Row) -> bool:
        for k, want in fields.items():
            have = r.get(k)
            if k == "_row":
                if have not in (want if isinstance(want, tuple | set) else (want,)):
                    return False
            elif callable(want):
                if not want(have):
                    return False
            elif (text(have) if isinstance(want, str) else num(have)) != want:
                return False
        return True

    return ok


def fill_series(t: Any) -> bool:
    return bool(re.fullmatch(r"IF \+ VT/R[234]", text(t) or ""))


PROTOCOL_2019_RATE = "the protocol's rate, as on the other reps"
QUILT_XCEL = (
    "'Quilt' is Quilt Xcel: the old Quilt has not been sold since Quilt Xcel replaced it in 2010 (the maintainer, "
    "2026-12-18; D38)"
)
FIXES: dict[str, list[Fix]] = {
    "2019_ON_Chatham-Kent": [
        Fix(
            where(fungicide="Quilt"),
            {"fungicide": "QuiltXcel"},
            f"{QUILT_XCEL}; the trial is Ontario's own design and the 2019 sheets have no treatment code table",
        ),
    ],
    "2020_ON_Chatham-Kent": [
        Fix(
            where(fungicide="Quilt"),
            {"fungicide": "QuiltXcel"},
            f"{QUILT_XCEL}; the sheet lists its treatments in the 2020 protocol's order (Lucento, Trivapro, Miravis "
            "Neo, Veltyma, Delaro, then 'Quilt'), the 'Treatment codes' table's 2–7, where 7 is Quilt Xcel at VT",
        ),
    ],
    "2019_IA_Boone": [
        Fix(
            where(fungicide="Trivapro", rate=14.7),
            {"rate": 13.7},
            f"Trivapro 14.7 → 13.7 fl oz/A ({PROTOCOL_2019_RATE})",
        ),
        Fix(
            where(fungicide="MiravisNeo", rate=14.7),
            {"rate": 13.7},
            f"Miravis Neo 14.7 → 13.7 ({PROTOCOL_2019_RATE})",
        ),
        Fix(where(fungicide="Veltyma", rate=9), {"rate": 8}, f"Veltyma 9 → 8 ({PROTOCOL_2019_RATE})"),
        Fix(
            where(fungicide="QuiltXcel", rate=11.5),
            {"rate": 10.5},
            f"Quilt Xcel 11.5 → 10.5 ({PROTOCOL_2019_RATE})",
        ),
    ],
    "2019_IL_White": [
        Fix(
            where(fungicide="AproachTilt", rate=6.8),
            {"rate": "6.8 + 4"},
            "AproachTilt rate 6.8 → 6.8 + 4, as on the other reps",
        ),
        Fix(
            where(_row=(55, 58, 83, 99)),
            {"fungicide": "None (second)"},
            "each rep has two untreated plots: the second (by plot number) is trt 'None (second)'; the ANOVA "
            "workbook's check mean is the first's (DI29)",
        ),
    ],
    "2019_IL_Warren": [
        Fix(
            where(fungicide="AproachTilt", rate=6.8),
            {"rate": "6.8 + 4"},
            "AproachTilt rate 6.8 → 6.8 + 4, as on the other reps",
        ),
    ],
    "2019_KY_Caldwell_2": [
        Fix(
            where(rep=1, timing="VT"),
            {"timing": "R1"},
            "rep 1 gives the first timing as VT, reps 2–4 as R1: read as R1 throughout (C21)",
        ),
        Fix(
            where(fungicide="Veltyma", rate=8),
            {"rate": 7},
            "Veltyma 8 → 7 fl oz/A (plot 302), as on the other reps",
        ),
    ],
    "2019_LA_Franklin": [
        Fix(
            where(fungicide="MIRAVISNEO", rate=3.7),
            {"rate": 13.7},
            "Miravis Neo 3.7 → 13.7 fl oz/A, the protocol's and label rate (C21)",
        ),
    ],
    "2019_MS_Washington": [
        Fix(
            where(_row=6),
            {"fungicide": "Lucento", "rate": 5, "timing": "VT/R1"},
            "plot 102 (rep 1) is labelled None, a fifth untreated plot; it sits with Lucento VT/R1's reps 2–4, "
            "which lack rep 1, and the ANOVA workbook's Lucento and check means agree only with it as Lucento",
        ),
    ],
    "2020_AR_Jefferson": [
        Fix(
            where(fungicide="XywayLFR", rate=8.35),
            {"fungicide": "Xyway LFR + Lucento", "rate": "8.35, 5", "timing": "IF + VT/R1"},
            "'XywayLFR' at 8.35 with timings 'IF + VT/R1', 'IF + VT/R2' … 'IF + VT/R4' down the reps (a "
            "spreadsheet fill series): the protocol's trt 11, Xyway LFR in furrow fb Lucento 5 fl oz/A at VT/R1",
        ),
    ],
    "2020_IA_OBrien": [
        Fix(
            where(timing=fill_series),
            {"timing": "IF + VT/R1"},
            "timings 'IF + VT/R2' … 'IF + VT/R4' (a spreadsheet fill series) → IF + VT/R1",
        ),
    ],
    "2020_IA_Washington": [
        Fix(
            where(timing=fill_series),
            {"timing": "IF + VT/R1"},
            "timings 'IF + VT/R2' … 'IF + VT/R4' (a spreadsheet fill series) → IF + VT/R1",
        ),
    ],
    "2020_KY_Caldwell_2": [
        Fix(
            where(timing=fill_series),
            {"timing": "IF + VT/R1"},
            "timings 'IF + VT/R2' … 'IF + VT/R4' (a spreadsheet fill series) → IF + VT/R1",
        ),
    ],
}
FIXES["2019_IA_Floyd"] = FIXES["2019_IA_Boone"]

# How plots map to treatments where a product, rate and timing appear more than once per rep:
# 'position': the sheet lists each rep's plots in entry order (the k-th plot of every rep is entry k);
# 'groups': each entry's plots are a contiguous run of rows (a second run of the same treatment is a
# second entry; a run ends where its reps start over). Elsewhere a repeated treatment is one treatment with two plots per rep (DI29).
ENTRIES = {"2019_IL_Champaign": "position", "2019_MO_Boone": "groups"}

# Trials run as several experiments side by side: the plot's experiment, and why.
EXPERIMENTS: dict[str, tuple[Callable[[Row], str], str]] = {
    "2020_AR_Jefferson": (
        lambda r: f"B{r['_block']}",
        "the sheet holds two blocks of 19 treatments × 4 reps under repeated headers, with the same plot "
        "numbers and different yields (the second block has the Xyway plots as untreated): read as two "
        "experiments, B1 and B2, plot IDs prefixed; the ANOVA workbook pooled them as one trial (DI28, C23)",
    ),
    "2020_ON_Chatham-Kent": (
        lambda r: f"planted {as_date(r.get('planting_date'))}",
        "two plantings (2020-05-05 and 2020-05-26), each 15 treatments × 4 reps in its own block: two "
        "experiments; the ANOVA workbook pooled them as one trial with 4 reps (DI28)",
    ),
    "2019_TN_Gibson": (
        lambda r: "E1" if as_date(r.get("harvest_date")) == date(2019, 9, 13) else "E2",
        "two experiments, each with its own untreated check and plots numbered from 101: E1 (source rows "
        "2–25, harvested 2019-09-13: Headline AMP and Trivapro at V10 and R1, Trivapro at both) and E2 (rows "
        "26–61, harvested 2019-09-16: Aproach Prima, Trivapro, Topguard EQ, Stratego YLD, Quadris); plot IDs "
        "prefixed; the ANOVA workbook pooled them, checks and Trivapro included (DI28)",
    ),
    "2019_ON_Chatham-Kent": (
        lambda r: "not inoculated" if text(r.get("fungicide")) == "Checknoninoculated" else "inoculated",
        "the trial was inoculated except for one untreated check ('Checknoninoculated'): that check is "
        "its own experiment ('not inoculated'), so the treatments are compared with the inoculated check",
    ),
}


# ── Treatments ──────────────────────────────────────────────────────────────────────────────────────


def fmt(v: Any) -> Any:
    return int(v) if isinstance(v, float) and v.is_integer() else v


def is_check(name: Any) -> bool:
    """'None' (read as missing), 'None 2', 'Untreated', 'Checkinoculated' …"""
    t = text(name)
    return t is None or t.lower().startswith(("none", "untreated", "check"))


def treatment_key(r: Row) -> tuple[Any, ...]:
    """What makes two plots the same treatment: product (case and spaces aside), rates, timing."""
    name = text(r.get("fungicide"))
    if is_check(name):
        label = re.sub(r"[^a-z0-9()]", "", name.lower()) if name else None
        return ("check", None if label in (None, "untreated") else label)
    rates = parse_rates(r.get("rate"))
    timing = text(r.get("timing"))
    return (
        " fb ".join(" + ".join(a) for a in treatment(str(name))[0]),
        tuple(v for v, _ in rates) if rates else text(r.get("rate")),
        re.sub(r"\s+", "", timing).upper().replace("-", "/") if timing else None,
    )


def entries(rows: list[Row], mode: str | None) -> list[tuple[Any, ...]]:
    """Each row's entry: its treatment key, made distinct where the same key is several entries."""
    keys = [treatment_key(r) for r in rows]
    if mode == "position":
        seen: Counter[Any] = Counter()
        out = []
        for r in rows:
            seen[r.get("rep")] += 1
            out.append(("entry", seen[r.get("rep")]))
        return out
    if mode == "groups":
        runs: Counter[tuple[Any, ...]] = Counter()
        out, prev, reps = [], None, set()
        for k, r in zip(keys, rows, strict=True):
            if k != prev or r.get("rep") in reps:
                runs[k] += 1
                prev, reps = k, set()
            reps.add(r.get("rep"))
            out.append((*k, runs[k]) if runs[k] > 1 else k)
        return out
    return keys


def most_common(values: list[Any]) -> Any:
    values = [v for v in values if v is not None]
    return Counter(values).most_common(1)[0][0] if values else None


# ── Conversion ───────────────────────────────────────────────────────────────────────────────────────


_anova: dict[str, list[Row]] | None = None


def anova_rows(legacy: str) -> list[Row]:
    """The ANOVA workbook's rows for a legacy trial (the means-only source), for trial facts the plot
    sheet lacks."""
    global _anova
    if _anova is None:
        _anova = defaultdict(list)
        for r in read_anova():
            _anova[anova_trial(r)[0]].append(r)
    return _anova.get(legacy, [])


def single(rows: list[Row], key: str) -> Any:
    values = {r.get(key) for r in rows} - {None}
    return next(iter(values)) if len(values) == 1 else None


def convert(spec: Spec, rows: list[Row], extras: list[tuple[int, str, Any]], above: list[Any]) -> CleanTrial:
    tid = spec.trial_id
    states = {text(r.get("state")) for r in rows} - {None}
    assert len(states) == 1, (tid, states)
    trial: Row = {
        "trial_id": tid,
        "year": spec.year,
        "state": states.pop(),
        "county": spec.county_fixed or spec.county,
        "location": spec.location,
        "legacy_id": spec.legacy_id,
        "trial_type": "uniform",
        "design": "RCBD",
    }
    ct = CleanTrial(SYSTEM, trial)
    collected(ct, SOURCES[spec.year], TOOL)
    first, last = min(r["_row"] for r in rows), max(r["_row"] for r in rows)
    where_ = f"sheet '{spec.sheet}', county '{spec.county or '(blank)'}'" + (
        f", planting date {spec.planted}" if spec.planted else ""
    )
    ct.note(f"{where_}: source rows {first}–{last}, {len(rows)} plots")
    if spec.legacy_id:
        ct.note(f"replaces the means-only workbook of {spec.legacy_id} (from the ANOVA workbook, DI1)")
    if spec.county_fixed and spec.county_fixed != spec.county:
        ct.note(
            COUNTY_SOURCE.get(tid, f"county '{spec.county}' corrected to '{spec.county_fixed}'"),
            "corrected",
        )
    elif tid in COUNTY_SOURCE:
        ct.note(COUNTY_SOURCE[tid], "corrected")
    notes: list[str] = []
    if tid in NOTES:
        ct.note(NOTES[tid])

    # Fixes.
    for fix in FIXES.get(tid, []):
        hit = [r for r in rows if fix.match(r)]
        if not hit:
            raise ValueError(f"{tid}: fix matches no rows (the source changed?): {fix.note}")
        for r in hit:
            r.update(fix.set)
        plots = ", ".join(str(plot_id(r.get("plot")) or f"row {r['_row']}") for r in hit)
        ct.note(f"{fix.note} ({len(hit)} plots: {plots})", "corrected")
    if tid == "2019_ON_Chatham-Kent":
        for r in rows:
            r["code"], r["rep"] = r["rep"], int(num(r["plot"])) // 100 - 46
        ct.note(
            "the 'Replicate' column holds the treatment number (1–14; no 13), and the plot numbers "
            "47xx–50xx the rep: trt from the former, rep from the latter",
            "corrected",
        )

    # Trial fields.
    for key, field, anova_key in (
        ("planting_date", "planting_date", "planting date"),
        ("hybrid", "hybrid_variety", "hybrid"),
    ):
        values = {as_date(r.get(key)) if key == "planting_date" else text(r.get(key)) for r in rows} - {None}
        if len(values) == 1:
            trial[field] = values.pop()
        elif values:
            ct.note(f"{key.replace('_', ' ')} differs between plots: {sorted(map(str, values))}; left blank")
        elif spec.legacy_id and (
            theirs := {text(r.get(anova_key)) for r in anova_rows(spec.legacy_id)} - {None}
        ):
            value = theirs.pop() if len(theirs) == 1 else None
            if value is not None:
                trial[field] = as_date(value) if key == "planting_date" else value
                ct.note(
                    f"no {key.replace('_', ' ')} in the plot sheet: the ANOVA workbook's ({trial[field]})"
                )
    for key in ("irrigated", "inoculated"):
        raw = {text(r.get(key)) for r in rows} - {None}
        if len(raw) == 1:
            value = raw.pop()
            answer, detail = yes_no(value)
            trial[key] = answer
            if detail:
                notes.append(f"{key.capitalize()}: {value}")
        elif raw:
            ct.note(f"{key} differs between plots: {sorted(raw)}; left blank")
    reps = {int(num(r["rep"])) for r in rows if num(r.get("rep")) is not None}
    trial["reps"] = max(reps) if reps else None
    texts: dict[str, list[int]] = defaultdict(list)
    for k, r in enumerate(rows):
        for key in ("misc", "note"):
            if r.get(key):
                texts[text(r[key])].append(k)
    for t, at in texts.items():
        if len(at) == len(rows) or max(at) < 3:
            notes.append(t)  # the whole trial, or written on its first rows
        else:
            for k in at:
                rows[k]["_plot_note"] = t
    if above:
        for i, values in above:
            for v in values:
                if clean_value(v) is not None:
                    ct.extras.append(
                        {"source_row": i, "column": "(above the header)", "value": str(v).strip()}
                    )
        ct.note(
            "the sheet's first row ('Plant 5/24/19', 'Harvest 11/8/19', 'Hybrid PO306Q') doesn't say which of "
            "its four trials it describes: kept in Source extras; the ANOVA workbook gives all four that planting date (C20)"
            if spec.sheet == "Illinois"
            else "rows above the header kept in Source extras"
        )

    # Treatments.
    mode = ENTRIES.get(tid)
    ents = entries(rows, mode)
    if mode == "position":
        by_pos: dict[Any, set[Any]] = defaultdict(set)
        for e, r in zip(ents, rows, strict=True):
            by_pos[e].add(treatment_key(r) if not is_check(r.get("fungicide")) else "check")
        assert all(len(v) == 1 for v in by_pos.values()), (tid, by_pos)
        ct.note(
            "each rep lists its plots in the same treatment order (28 entries, several repeated: Trivapro VT "
            "three times, Miravis Neo VT three times, the check four times …): entry k of every rep is trt k"
        )
    seconds = (
        sorted({e[:-1] for e in ents if isinstance(e[-1], int) and e[0] != "entry"})
        if mode == "groups"
        else []
    )
    if seconds:
        names = [" ".join(str(fmt(x)) for x in (k[0], *(k[1] or ()), k[2]) if x) for k in seconds]
        ct.note(
            f"listed twice, each time as its own run of one plot per rep: two treatments each ({'; '.join(names)}; C21)"
        )
    has_codes = any(r.get("code") is not None for r in rows)
    trt_of: dict[Any, int] = {}
    if has_codes:
        for e, r in zip(ents, rows, strict=True):
            code = int(num(r["code"]))
            assert trt_of.get(e, code) == code, (tid, e, code)
            trt_of[e] = code
        assert len(set(trt_of.values())) == len(trt_of), (tid, trt_of)
        ct.note("treatment numbers: the sheet's own")
    elif mode == "position":
        trt_of = {e: e[1] for e in ents}
        ct.note("treatment numbers: the entry's position in each rep")
    else:
        order = list(dict.fromkeys(ents))
        checks = [
            e
            for e in order
            if e[0] == "check" or (mode == "position" and is_check(rows[ents.index(e)].get("fungicide")))
        ]
        for k, e in enumerate(checks + [e for e in order if e not in checks], start=1):
            trt_of[e] = k
        ct.note("treatments numbered by the adapter: the untreated check first, then in order of appearance")
    by_trt: dict[int, list[Row]] = defaultdict(list)
    for e, r in zip(ents, rows, strict=True):
        r["_trt"] = trt_of[e]
        by_trt[trt_of[e]].append(r)
    renamed: set[str] = set()
    for trt in sorted(by_trt):
        rs = by_trt[trt]
        name = most_common([text(r.get("fungicide")) for r in rs])
        rate = most_common([fmt(clean_value(r.get("rate"))) for r in rs])
        timing = most_common([text(r.get("timing")) for r in rs])
        spellings = sorted({text(r.get("fungicide")) for r in rs} - {name, None})
        if is_check(name):
            label = name or "Nontreated"  # 'None' would read as missing
            label = (
                label
                if not spellings
                else f"{label} (also written {', '.join(s or 'None' for s in spellings)})"
            )
            ct.treatments.append({"trt": trt, "trt_label": label, "product": "Nontreated"})
            continue
        unit = None
        if isinstance(rate, str) and re.search(r"L/ha", rate):
            unit, rate = "L/ha", re.sub(r"\s*L/ha", "", rate)
        if tid == "2020_ON_Chatham-Kent" and name == "Acapela(Approach)":
            name = "Acapela"
            ct.note(
                f"trt {trt}: 'Acapela(Approach)' read as Acapela, the Canadian picoxystrobin product (Ontario)"
            )
        apps = treatment_rows(ct, trt, name, rate, timing, renamed)
        for a in apps:
            if unit and a.get("rate") is not None:
                a["rate_unit"] = unit
            if spellings:
                a["notes"] = "; ".join(
                    x for x in (a.get("notes"), f"also written {', '.join(spellings)}") if x
                )
        if (
            mode in ("groups", "position")
            and sum(
                1
                for t in by_trt
                if by_trt[t][0].get("fungicide") and treatment_key(by_trt[t][0]) == treatment_key(rs[0])
            )
            > 1
        ):
            apps[0]["notes"] = "; ".join(
                x for x in (apps[0].get("notes"), "the same product, rate and timing as another entry") if x
            )
        ct.treatments.extend(apps)
    for n in sorted(renamed):
        ct.note(f"product name {n} (schema/aliases.csv)")
    if tid == "2020_IL_StClair":
        rates = {
            "Lucento": 5,
            "Trivapro": 13.7,
            "Miravis Neo": 13.7,
            "Veltyma": 7,
            "Delaro": 8,
            "Quilt Xcel": 10.5,
            "Headline AMP": 10,
            "Revytek": 8,
        }
        for t in ct.treatments:
            if t.get("product") in rates and t.get("rate") is None:
                t["rate"], t["rate_unit"] = rates[t["product"]], "fl oz/A"
                t["notes"] = "rate from the 2020 protocol: the sheet gives none"
        ct.note(
            "no rates in the sheet: the protocol's rates filled in, noted on each application", "corrected"
        )
    if tid == "2020_MS_Washington":
        notes.append(
            "Tilt replaced Veltyma (VT/R1 at 4, R3 at 7 fl oz/A): the cooperator ran out of Veltyma (their note)"
        )

    # Plots.
    exp_of, exp_note = EXPERIMENTS.get(tid, (None, None))
    if exp_note:
        ct.note(exp_note)
    seen: Counter[str] = Counter()
    for r in rows:
        raw_plot = r.get("plot")
        if tid == "2020_ON_Chatham-Kent" and isinstance(raw_plot, float):
            base = f"{raw_plot:.2f}"  # range.plot: 8.3 is plot 8.30
        else:
            base = plot_id(raw_plot) or f"R{fmt(num(r.get('rep')))}-T{r['_trt']}"
        exp = exp_of(r) if exp_of else None
        r["_base"], r["_exp"] = base, exp
    shared = {r["_base"] for r in rows if len({x["_exp"] for x in rows if x["_base"] == r["_base"]}) > 1}
    for r in rows:
        base = f"{r['_exp']}-{r['_base']}" if shared else r["_base"]
        exp = r["_exp"]
        pid = base if not seen[base] else f"{base}{chr(ord('a') + seen[base])}"
        seen[base] += 1
        r["_plot"] = pid
        plot: Row = {"plot": pid, "rep": int(num(r["rep"])), "trt": r["_trt"], "experiment": exp}
        if r.get("_plot_note"):
            plot["notes"] = r["_plot_note"]
        ct.plots.append({k: v for k, v in plot.items() if v is not None})
    if tid == "2020_ON_Chatham-Kent":
        ct.note(
            "plot numbers are range.plot (1.30–16.37): written with two decimals (the sheet's 8.3 is 8.30)",
            "corrected",
        )
    if missing := sum(1 for r in rows if plot_id(r.get("plot")) is None):
        ct.note(f"{missing} plots had no plot number: numbered R<rep>-T<trt>")
    if repeated := [p["plot"] for p in ct.plots if re.search(r"\d[b-z]$", p["plot"])]:
        ct.note(f"plot numbers given to two plots: the second of each is {', '.join(repeated)}", "corrected")
        notes.append(f"{len(repeated)} plot numbers given to two plots in the source")
    if tid == "2019_AL_Baldwin_2":
        exclude_copies(ct, rows)
    per_rep = Counter((r["_exp"], r["_trt"], r.get("rep")) for r in rows)
    if doubled := sorted({t for (_, t, _), n in per_rep.items() if n > 1}):
        labels = [next(x["trt_label"] for x in ct.treatments if x["trt"] == t) for t in doubled]
        ct.note(
            f"more than one plot per rep for trt {', '.join(map(str, doubled))} ({'; '.join(labels)}): "
            "the sheet gives no way to tell the entries apart, so each is one treatment (DI29)"
        )

    # Harvests, ratings, extras.
    off = 0
    for r in rows:
        y = num(r.get("yield"))
        harvest: Row = {
            "plot": r["_plot"],
            "harvest": 1,
            "harvest_date": as_date(r.get("harvest_date")),
            "yield_bu_a": y,
            "moisture_pct": num(r.get("moisture")),
            "test_weight_lb_bu": num(r.get("test_weight")),
        }
        ct.harvests.append({k: v for k, v in harvest.items() if v is not None})
        for key, factor in (("lbs", BU), ("metric", METRIC)):
            d = num(r.get(key))
            if d is not None and (y is None or abs(y * factor - d) > max(1.0, 0.002 * d)):
                off += 1
                ct.extras.append(
                    {
                        "source_row": r["_row"],
                        "plot": r["_plot"],
                        "column": "lbs" if key == "lbs" else "metricyield",
                        "value": str(r[key]),
                    }
                )
    if tid in NOT_TOTAL:
        for r in rows:
            r["sevs"] = [(f"{d} (as written)" if d == "total foliar" else d, *rest) for d, *rest in r["sevs"]]
        ct.note(
            "the 'Total foliar disease severity' column (0–10) is not the total of the ratings (GLS 45–85 in "
            "2019): kept in Source extras, not as total foliar (DI30)",
            "corrected",
        )
    rate_rows(ct, rows)
    for i, col, v in extras:
        if col.lower() in ("fungicide class",):
            continue
        if col == "(no header)" and isinstance(v, str) and len(v) > 40:
            notes.append(v.strip())  # a comment beside the data (2019 AR)
            continue
        # unnamed columns are not plot data: a row counter (2019 IL), a 0–9 → % table (MS)
        plot = None if col == "(no header)" else next((r["_plot"] for r in rows if r["_row"] == i), None)
        ct.extras.append({"source_row": i, "plot": plot, "column": col, "value": str(v)})
    if spec.sheet == "Mississippi":
        ct.note(
            "the unnamed columns beside the first rows hold a table '0-9 scale' → '% conversion' (0 → 0, 1 → 2.5 …): "
            "the severities are those percentages (the 2020 header says '(0-9)'); the table is in Source extras"
        )
    ct.note(
        "not kept: 'lbs' (yield × 56), 'metricyield' (yield × 62.77)"
        + (f" ({off} values that disagree with the yield are in Source extras)" if off else "")
        + ", 'Fungicide class' (the product list carries FRAC groups)"
    )
    trial["notes"] = "; ".join(dict.fromkeys(n for n in notes if n)) or None
    return ct


def exclude_copies(ct: CleanTrial, rows: list[Row]) -> None:
    """2019 AL Baldwin's May planting: four plots repeat another plot's number and yield (DI26)."""
    copies = {"107", "205", "410", "410b"}
    for p in ct.plots:
        if p["plot"] in copies:
            p["excluded"] = "Yes"
            p["exclusion_reason"] = (
                "plot number and yield repeat another plot's in the sheet (the March planting's check, or this "
                "planting's Headline AMP): which is real is unknown (DI26)"
            )
    ct.note(
        "plots 107, 205, 410 (Headline AMP) and 410 (None) repeat the plot number and yield of other plots: "
        "excluded, with the reason (DI26)",
        "corrected",
    )


def rate_rows(ct: CleanTrial, rows: list[Row]) -> None:
    """Severities → the Foliar disease sheet; unknown diseases and unnamed severities → Source extras."""
    foliar: list[Row] = []
    unlisted: Counter[str] = Counter()
    parsed: set[str] = set()
    leaves: set[str] = set()
    for r in rows:
        for disease, when, leaf, v, column in r["sevs"]:
            sev, how = severity(v)
            if how:
                parsed.add(how)
            name = known_disease(disease)
            if sev is None or name is None:
                if clean_value(v) is not None:
                    unlisted[text(disease) or "no disease named"] += 1
                    ct.extras.append(
                        {
                            "source_row": r["_row"],
                            "plot": r["_plot"],
                            "column": f"{column} ({text(disease) or 'no disease named'})",
                            "value": str(v),
                        }
                    )
                continue
            if leaf != "whole_plot" or "ear leaf" in column.lower():
                leaves.add(column)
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
                foliar.append({"plot": r["_plot"], "date": when, "disease": name, leaf: sev})
    for name, n in unlisted.items():
        ct.note(
            f"{n} severities with disease '{name}' (not in the list, or not a number): kept in Source extras"
        )
    for how in sorted(parsed):
        ct.note(f"severity {how}", "corrected")
    for column in sorted(leaves):
        ct.note(
            f"'{column}': "
            + (
                "Ear leaf (%)"
                if "ear leaf +2" not in column.lower()
                else "the ear leaf and two above together, as Whole plot (%)"
            )
        )
    if foliar:
        ct.ratings["Foliar disease"] = [{k: v for k, v in f.items() if v is not None} for f in foliar]
        if not any(f.get("date") for f in foliar):
            ct.note("severities as plot-level values: the sheet gives no rating date")
    rate_scale(ct)  # class scores to % (DI51), before the 0s for diseases not recorded (DI50)
    zero_unrated(ct)


def replaceable(path: Any, legacy: str | None) -> bool:
    """A means-only workbook of the same legacy trial (adapters/corn_trial_means.py) is replaced."""
    wb = load_workbook(path, read_only=True)
    means = "Trial means" in wb.sheetnames
    old = next((r[1] for r in wb["Trial"].iter_rows(values_only=True) if r[0] == "Legacy trial ID"), None)
    prov = [r for r in wb["Provenance"].iter_rows(min_row=2, values_only=True) if any(r)]
    wb.close()
    tools = {r[4] for r in prov if r[4]}
    dates = {r[0] for r in prov}
    # the means adapter writes all its rows at once; a later row (with or without a tool) is a hand
    # fix, and the workbook is then left alone without --force
    return means and old == legacy and tools <= {"adapters/corn_trial_means.py"} and len(dates) <= 1


def main(argv: list[str]) -> int:
    force = "--force" in argv
    only = {a for a in argv if not a.startswith("--")}  # trial IDs: write only these
    wbs = {y: load_workbook(p, data_only=True, read_only=True) for y, p in SOURCES.items()}
    totals: Counter[str] = Counter()
    for spec in TRIALS:
        if only and spec.trial_id not in only:
            continue
        rows, extras, above = trial_rows(spec, wbs[spec.year])
        ct = convert(spec, rows, extras, above)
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
    print(f"corn_uniform_2019_2020: {dict(totals)}")
    return 1 if totals["with errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
