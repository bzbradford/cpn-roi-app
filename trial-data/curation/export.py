"""Clean trial workbooks → one export per crop system: tidy CSV tables plus export.json.

    uv run python -m curation.export [SYSTEM ...] [--no-xlsx]

Reads data/<system>/clean/*.xlsx through the validator (a workbook with errors stops the export, and so do
two trials that are copies of each other, `copied_trials`) and writes exports/<system>/:

- trials.csv       one row per trial: the Trial sheet's fields, its data level and the source files it
                   was curated from (from its Provenance sheet)
- treatments.csv   one row per trial × treatment × application × product
- plots.csv        one row per plot
- harvests.csv     one row per plot × harvest, a column per harvest measure
- ratings.csv      long: one row per plot × rating sheet × date × subsample × disease × measure
- products.csv, ingredients.csv, label-rates.csv   the product list the treatments refer to
- export.json      what the export is: system, date, template version, a data dictionary, row counts and
                   the SHA-256 of every table and of every clean workbook it was built from; the trials
                   kept out (`WITHHELD`) and why
- <system>.xlsx    the same tables in one workbook, a sheet each, styled as the data template
                   (`curation.export_workbook`; for people, not part of the contract: no checksum)

The treatment names (`trt_label`) say "non-treated" for the check, however the workbook spells it
("Untreated", "Nontreated", "Non Treated", …; `non_treated`): the Crop Protection Network's term. The clean
workbooks keep the names as recorded; only the export is worded the one way.

CSV: UTF-8, ISO dates, blank for missing, columns by id (the dictionary gives labels and units). Rows
keep the workbooks' order, trials sorted by ID, so an unchanged input gives byte-identical tables; the
export date only moves when a table changes.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import Any

from curation import export_workbook
from curation.adapters.common import DATA, ROOT
from curation.schema import (
    PROVENANCE,
    SCHEMA_DIR,
    TEMPLATE_VERSION,
    TRIAL_MEANS,
    Column,
    SystemSpec,
    system_spec,
    systems,
)
from curation.validate import load

EXPORTS = ROOT / "exports"
REFERENCE_TABLES = ("products.csv", "ingredients.csv", "label-rates.csv")
# Trials kept out of a system's export, with the reason: (state, first year, last year) → why. Their clean
# workbooks stay in data/ (fixed or reinstated there if the doubt is resolved); export.json lists them.
WITHHELD: dict[str, dict[tuple[str, int, int], str]] = {
    "corn-foliar": {
        ("NC", 2024, 2026): (
            "ratings and yields thought invalid (the trial coordinator and the maintainer, 2026-12-16; DI52)"
        ),
    },
}


# Single trials kept out, by trial ID → why (DI54: the cooperators' workbooks contradict the compiled sheet in
# a way only they can settle; DI46: the cooperator's own account makes the trial's response untrustworthy;
# DI56: a copy of another trial).
WITHHELD_TRIALS: dict[str, dict[str, str]] = {
    "corn-foliar": {
        "2019_WI_Columbia_2": (
            "a copy of 2019_WI_Columbia: its workbook ('19_WI_Foliar Rodeo') has the same 96 plots, treatments, "
            "ratings and yields, in another order (DI56)"
        ),
    },
    "soybean-foliar": {
        "2023_MS_Stoneville": (
            "the cooperator's harvest and rating sheets give different treatments for 29 of 40 plots, and 19 "
            "yields were computed at 0% moisture (DI54)"
        ),
        "2024_LA_Winnsboro": (
            "not the trial in the 2024 Louisiana sheet or the older compilation; its own workbook not found (DI54)"
        ),
        "2025_AL_Tallassee": (
            "the cooperator cannot explain the check plots' low yields (18–23 bu/A against 24–79) and reports "
            "plots partly lost to the irrigation wheel and significant taproot decline and southern blight "
            "(2025 template; the maintainer, 2026-12-18; DI46)"
        ),
    },
}


# Trials whose severity scale curation couldn't establish (Severity scale 'unknown', curation.scales, DI51) are
# withheld: the maintainer's advice, 2026-12-16, is to drop a trial whose rating scheme isn't known. False
# brings them back (as %).
WITHHOLD_UNKNOWN_SCALE = True


# The check's word in treatment names: "non-treated" (the Crop Protection Network's term), from any of
# untreated, un-treated, nontreated, non treated, non-treated, in any case.
_CHECK_WORD = re.compile(r"\b(?:un|non)[- ]?treated\b", re.IGNORECASE)


def non_treated(text: Any) -> Any:
    """A treatment name with the check's word as "non-treated", in the case it was written: all capitals
    stay capitals, a capital first letter stays capital ("Untreated control" → "Non-treated control")."""
    if not isinstance(text, str):
        return text

    def word(m: re.Match[str]) -> str:
        w = m.group(0)
        if w.isupper():
            return "NON-TREATED"
        return "Non-treated" if w[0].isupper() else "non-treated"

    return _CHECK_WORD.sub(word, text)


def withheld(system: str, trial: dict[str, Any]) -> str | None:
    """Why a trial is kept out of the export, or None."""
    if WITHHOLD_UNKNOWN_SCALE and trial.get("severity_scale") == "unknown":
        return "severity scale unknown (DI51)"
    if (why := WITHHELD_TRIALS.get(system, {}).get(trial.get("trial_id", ""))) is not None:
        return why
    for (state, first, last), why in WITHHELD.get(system, {}).items():
        year = trial.get("year")
        if trial.get("state") == state and year is not None and first <= int(year) <= last:
            return why
    return None


FACTOR_TYPES = ("text", "list")  # rating columns that identify a rating (disease) rather than measure it


def cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    return str(v)


def to_csv(columns: list[str], rows: list[dict[str, Any]]) -> bytes:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow([cell(r.get(c)) for c in columns])
    return out.getvalue().encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def describe(c: Column, table: str) -> dict[str, Any]:
    d: dict[str, Any] = {"id": c.id, "label": c.label, "type": c.type}
    for key in ("min", "max"):
        if getattr(c, key) is not None:
            d[key] = getattr(c, key)
    if c.description:
        d["description"] = c.description
    if c.list and c.list != "product":
        d["vocabulary"] = c.list
    return d | {"table": table}


class Export:
    def __init__(self, spec: SystemSpec) -> None:
        self.spec = spec
        self.ratings = [s for s in spec.sheets if not s.required]
        self.factors = list(
            dict.fromkeys(
                c.id
                for s in self.ratings
                for c in s.columns
                if c.type in FACTOR_TYPES and c.id not in ("plot", "growth_stage", "notes")
            )
        )
        rating_ids = [
            c.id for c in self.ratings[0].columns if c.id in ("date", "growth_stage", "harvest", "subsample")
        ]
        self.columns: dict[str, list[str]] = {
            "trials": [*(c.id for c in spec.sheet("Trial").columns), "data_level", "source_files"],
            "treatments": ["trial_id", *(c.id for c in spec.sheet("Treatments").columns)],
            "plots": ["trial_id", *(c.id for c in spec.sheet("Plots").columns)],
            "harvests": ["trial_id", *(c.id for c in spec.sheet("Harvests").columns)],
            "ratings": [
                "trial_id",
                "plot",
                "rating",
                *rating_ids,
                *self.factors,
                "measure",
                "value",
                "notes",
            ],
            "trial_means": ["trial_id", *(c.id for c in TRIAL_MEANS.columns)],
        }
        self.rows: dict[str, list[dict[str, Any]]] = {k: [] for k in self.columns}

    def add(self, trial: dict[str, Any], data: dict[str, list[dict[str, Any]]]) -> None:
        tid = trial["trial_id"]
        sources = dict.fromkeys(r["source"] for r in data.get(PROVENANCE.name, []) if r.get("source"))
        self.rows["trials"].append(
            trial
            | {
                "data_level": "means" if data.get(TRIAL_MEANS.name) else "plots",
                "source_files": "; ".join(sources) or None,
            }
        )
        self.rows["trial_means"].extend({"trial_id": tid, **r} for r in data.get(TRIAL_MEANS.name, []))
        self.rows["treatments"].extend(
            {"trial_id": tid, **r, "trt_label": non_treated(r.get("trt_label"))}
            for r in data.get("Treatments", [])
        )
        for table, sheet in (("plots", "Plots"), ("harvests", "Harvests")):
            self.rows[table].extend({"trial_id": tid, **r} for r in data.get(sheet, []))
        for s in self.ratings:
            measures = [
                c
                for c in s.columns
                if c.type in ("integer", "number") and c.id not in ("harvest", "subsample")
            ]
            for r in data.get(s.name, []):
                base = {k: v for k, v in r.items() if k in self.columns["ratings"]}
                for m in measures:
                    if r.get(m.id) is not None:
                        self.rows["ratings"].append(
                            {"trial_id": tid, **base, "rating": s.name, "measure": m.id, "value": r[m.id]}
                        )

    def dictionary(self) -> dict[str, Any]:
        spec = self.spec
        cols = [describe(c, "trials") for c in spec.sheet("Trial").columns]
        cols.append(
            {
                "id": "data_level",
                "label": "Data level",
                "type": "text",
                "description": "plots: plot data in plots, harvests, ratings; means: only the trial's "
                "treatment means, in trial_means (legacy trials whose plot data is lost)",
                "table": "trials",
            }
        )
        cols.append(
            {
                "id": "source_files",
                "label": "Source files",
                "type": "text",
                "description": "the raw files the trial was curated from, as paths under the trial data's "
                "data/ folder (data/manifest.csv gives each one's checksum), separated by '; ' in the "
                "order the trial's Provenance sheet names them; blank for a trial entered directly",
                "table": "trials",
            }
        )
        cols += [describe(c, "trial_means") for c in TRIAL_MEANS.columns]
        cols += [
            describe(c, "treatments")
            | (
                {"description": f"{c.description}; the check's word as 'non-treated' (however recorded)"}
                if c.id == "trt_label"
                else {}
            )
            for c in spec.sheet("Treatments").columns
        ]
        cols += [describe(c, "plots") for c in spec.sheet("Plots").columns]
        cols += [describe(c, "harvests") for c in spec.sheet("Harvests").columns]
        cols += list(
            {
                c.id: describe(c, "ratings")
                for s in self.ratings
                for c in s.columns
                if c.id in self.columns["ratings"] and c.id not in ("plot", "notes")
            }.values()
        )
        measures = [
            describe(c, "ratings") | {"rating": s.name}
            for s in self.ratings
            for c in s.columns
            if c.type in ("integer", "number") and c.id not in ("harvest", "subsample")
        ]
        return {
            "columns": cols,
            "rating_measures": measures,
            "vocabularies": {
                k: v
                for k, v in spec.lists.items()
                if k != "product" and any(c.get("vocabulary") == k for c in cols)
            },
        }


# Two trials are copies when at least COPY_PLOTS of the smaller one's harvested plots have the same plot number
# and yield in the other, or COPY_YIELDS the same yields whatever the plot number (a copy renumbered). Real
# pairs share at most 19% and 67% (short trials with yields rounded to whole bushels); the one copy shared all.
COPY_PLOTS = 0.5
COPY_YIELDS = 0.9
COPY_MIN = 8  # plots with a yield: fewer can agree by chance


def copied_trials(harvests: list[dict[str, Any]]) -> list[str]:
    """Pairs of trials in a system's harvests that look like one trial entered twice (DI56), described."""
    plots: dict[str, Counter[Any]] = {}
    yields: dict[str, Counter[Any]] = {}
    for r in harvests:
        y = next((v for k, v in r.items() if "yield" in k and v is not None), None)
        if y is None:
            continue
        plots.setdefault(r["trial_id"], Counter())[(r.get("harvest"), str(r["plot"]), y)] += 1
        yields.setdefault(r["trial_id"], Counter())[(r.get("harvest"), y)] += 1
    out = []
    for a, b in combinations(sorted(plots), 2):
        n = min(plots[a].total(), plots[b].total())
        if n < COPY_MIN:
            continue
        same_plots = (plots[a] & plots[b]).total()
        same_yields = (yields[a] & yields[b]).total()
        if same_plots >= COPY_PLOTS * n or same_yields >= COPY_YIELDS * n:
            out.append(
                f"{a} and {b}: {same_yields} of {n} yields the same, {same_plots} of them on the same plot number"
            )
    return out


def export(
    system: str, data_dir: Path = DATA, exports_dir: Path = EXPORTS, workbook: bool = True
) -> dict[str, Any]:
    spec = system_spec(system)
    files = sorted((data_dir / system / "clean").glob("*.xlsx"))
    ex = Export(spec)
    sources, errors, kept_out = [], [], []
    for path in files:
        issues, trial, data = load(path, system)
        bad = [i for i in issues if i.level == "error"]
        if bad:
            errors.append(f"{path.name}: {len(bad)} errors, e.g. {bad[0]}")
            continue
        if why := withheld(system, trial):
            kept_out.append({"trial_id": trial.get("trial_id"), "reason": why})
            continue
        data = {k: [{c: v for c, v in r.items() if c != "_row"} for r in rows] for k, rows in data.items()}
        ex.add(trial, data)
        sources.append({"file": path.relative_to(data_dir).as_posix(), "sha256": sha256(path.read_bytes())})
    if errors:
        raise SystemExit(f"{system}: workbooks with errors, nothing exported:\n  " + "\n  ".join(errors))
    if copies := copied_trials(ex.rows["harvests"]):
        raise SystemExit(
            f"{system}: trials that look like copies, nothing exported (withhold one: WITHHELD_TRIALS):\n  "
            + "\n  ".join(copies)
        )
    ex.rows["trials"].sort(key=lambda t: t["trial_id"])

    out = exports_dir / system
    out.mkdir(parents=True, exist_ok=True)
    tables = {f"{name}.csv": to_csv(ex.columns[name], rows) for name, rows in ex.rows.items()}
    for name in REFERENCE_TABLES:
        tables[name] = (SCHEMA_DIR / name).read_bytes()
    for name, data in tables.items():
        (out / name).write_bytes(data)
    stale = {p.name for p in out.glob("*.csv")} - set(tables)
    for name in stale:
        (out / name).unlink()

    meta_path = out / "export.json"
    meta = {
        "system": system,
        "title": spec.title,
        "yield_basis": spec.yield_basis,
        "template_version": TEMPLATE_VERSION,
        "exported": date.today().isoformat(),
        "tables": {
            name: {"rows": len(list(csv.reader(io.StringIO(data.decode())))) - 1, "sha256": sha256(data)}
            for name, data in sorted(tables.items())
        },
        "sources": sources,
        **({"withheld": kept_out} if kept_out else {}),
        "dictionary": ex.dictionary(),
    }
    if meta_path.exists():
        old = json.loads(meta_path.read_text())
        if {k: v for k, v in old.items() if k != "exported"} == {
            k: v for k, v in meta.items() if k != "exported"
        }:
            meta["exported"] = old["exported"]  # nothing changed
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    if workbook:
        export_workbook.write(out / f"{system}.xlsx", ex.columns, ex.rows, meta)
    return meta


def main(argv: list[str]) -> int:
    workbook = "--no-xlsx" not in argv
    for system in [a for a in argv if not a.startswith("--")] or systems():
        if not (DATA / system / "clean").is_dir():
            print(f"{system}: no clean data, skipped")
            continue
        meta = export(system, workbook=workbook)
        counts = ", ".join(
            f"{k.removesuffix('.csv')} {v['rows']}"
            for k, v in meta["tables"].items()
            if k not in REFERENCE_TABLES
        )
        xlsx = f", {system}.xlsx" if workbook else ""
        print(f"{system}: {len(meta['sources'])} trials → exports/{system}/ ({counts}{xlsx})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
