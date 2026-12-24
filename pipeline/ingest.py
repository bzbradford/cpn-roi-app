"""Trial-data exports → one row per trial × unit × treatment: treated and non-treated means, plots, MSE.

    uv run python -m pipeline.ingest [CROP ...]

Reads pipeline/data/<system>/ (the trial-data export, copied by bin/import-trial-data; checksums verified
against its export.json) and writes pipeline/build/<crop>/trials.csv with ingest.json (the export it came
from, counts, what was dropped and why); for corn also diseases.csv, the same per named disease rated
(`ingest_diseases`, read by `load_diseases`). The model fits read the table through `load`, which checks
its schema.

How a trial becomes rows (decided with the maintainer, 2026-12-11):
- **Unit.** The non-treated check a treatment is compared with is the one in the same experiment: within a
  trial, plots split by `experiment` (trials run as several experiments side by side), by plot-level
  hybrid or variety, alfalfa cutting interval and class, and by harvest (alfalfa cut). Two non-treated
  treatments in one unit (the corn protocol's 1 and 7) are pooled as the check.
- **Program.** Each treatment's applications in order, each as its products with rates, growth stage and
  method (plain foliar sprays carry no method). Different rates or methods are different programs; the
  fits decide what to pool, from `products` and `timing`, and say so.
- **Alfalfa: fungicides only** (D14). Insecticides are treated as absent: an insecticide-only treatment is
  a non-treated check, and a treatment that loses an insecticide is pooled, plot by plot, with the trial's
  treatment it now equals (e.g. "Headline + Warrior" with "Headline"; repeated treatments that never had
  an insecticide stay apart, DI18), under one `trt` ("2+3"), before means and MSE. An application's
  timing is the cut it preceded ("before cut 2", from the treatment notes).
- **Means and error.** Arithmetic means and plot counts per treatment; the MSE and its degrees of freedom
  from an additive model, value ~ treatment + rep, fitted per unit and measure (rep as blocks; without
  reps, treatment alone). Excluded plots are left out and counted.
- **Severity.** Corn: the 'total foliar' rating where the trial recorded one, else the trial's main
  disease (highest mean on the non-treated plots), each plot's last rating, leaf position whole plot, else
  the ear leaf, else the mean of the leaves around it. Soybean: the white mold disease index (0–100),
  from the class counts or incidence × severity / 3 where the index itself is missing. Alfalfa:
  defoliation (%) on the 'total foliar' row of each cut.
- **Trials known only from their means** (`data_level` = means, from the export's `trial_means` table):
  the trial's own treatment means, plot counts and MSE (degrees of freedom unknown). Corn's 2019–22
  means-only trials were replaced by their plot data in the 2026-12-14 export (DI1, DI39), so no crop
  has any now; the code keeps the path for an export that does.

The table: one row per trial × unit × treatment. `program` is the full label (rates, stages, non-broadcast
methods); `products`, `timing`, `rates`, `methods` and `applications` are its parts, to pool on.
`check_program` is the treatment it is compared with (non-treated, or a unit's one treatment without a
fungicide where it has no non-treated plots). Per measure (`yield`, `severity`, alfalfa `rfq`): `_treated`,
`_check`, their plot counts `_treated_n` and `_check_n`, the unit's `_mse` and its `_df` (blank for
means-only trials). `severity_source` says which rating the severity came from (corn).
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
BUILD = ROOT / "build"

UNIT = ["trial_id", "experiment", "hybrid_variety", "cutting_interval_days", "alfalfa_class", "harvest"]
PLAIN_METHODS = {"", "ground", "aerial", "chemigation"}  # broadcast foliar sprays: not part of the program


@dataclass(frozen=True)
class Crop:
    crop: str
    system: str
    yield_column: str
    yield_unit: str
    severity_unit: str
    extra: tuple[str, ...] = ()  # further harvest measures, e.g. alfalfa RFQ
    fungicide_only: bool = False  # insecticides treated as absent (alfalfa, D14)


CROPS = {
    "corn": Crop("corn", "corn-foliar", "yield_bu_a", "bu/A", "%"),
    "soybean": Crop("soybean", "soybean-white-mold", "yield_bu_a", "bu/A", "DIX (0–100)"),
    "alfalfa": Crop(
        "alfalfa", "alfalfa-foliar", "dm_yield_t_a", "T/A", "% defoliation", ("rfq",), fungicide_only=True
    ),
    "soybean-foliar": Crop(
        "soybean-foliar", "soybean-foliar", "yield_bu_a", "bu/A", "% (main foliar disease, as recorded)"
    ),
}

# Trials whose severities still don't read as % leaf area after the export's scale conversion (DI44, F6;
# trial-data DI51 converts the rating scales it infers, `class_scale_trials`, and withholds the trials whose
# scale it can't establish, 2023 MO Columbia's brown spot 25 / 50 / 75 among them). Kept as recorded; the
# summaries mark them and the exploratory fits try leaving them out. None at present.
SCALE_SUSPECT: dict[str, tuple[str, ...]] = {"soybean-foliar": ()}


def class_scale_trials(crop: str, data: Path = DATA) -> tuple[str, ...]:
    """The trials whose severities the export converted from a rating scale (trials.csv's `severity_scale`,
    trial-data DI51): an inference from the values, the site and the state, so the exploratory fits try
    leaving them out."""
    path = data / CROPS[crop].system / "trials.csv"
    if not path.exists():
        return ()
    t = pd.read_csv(path, dtype=str, keep_default_na=False)
    if "severity_scale" not in t:
        return ()
    return tuple(sorted(t.loc[t["severity_scale"] != "", "trial_id"]))


MEASURE_STATS = ("treated", "treated_n", "check", "check_n", "mse", "df")


def columns(crop: Crop) -> list[str]:
    measures = ["yield", "severity", *crop.extra]
    return [
        "crop",
        "trial_id",
        "year",
        "state",
        "trial_type",
        "data_level",
        *UNIT[1:],
        "trt",
        "program",
        "check_program",
        "products",
        "timing",
        "rates",
        "methods",
        "applications",
        "severity_source",
        *(f"{m}_{s}" for m in measures for s in MEASURE_STATS),
    ]


@dataclass
class Report:
    rows: int = 0
    trials: int = 0
    dropped: Counter[str] = field(default_factory=Counter)
    # the units counted there as without a check, by name: trial (and unit), measure
    without_check: list[str] = field(default_factory=list)


# ── reading the export ──


def read_export(system: str, data: Path = DATA) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    folder = data / system
    meta = json.loads((folder / "export.json").read_text())
    tables = {}
    for name, t in meta["tables"].items():
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != t["sha256"]:
            raise ValueError(
                f"{folder / name} is not the table export.json describes: run bin/import-trial-data"
            )
        tables[name.removesuffix(".csv")] = pd.read_csv(folder / name, dtype=str, keep_default_na=False)
    for df in tables.values():
        df.replace("", np.nan, inplace=True)
    return tables, meta


def num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


# ── programs ──


def fmt(x: float) -> str:
    return f"{x:g}"


def programs(treatments: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """One row per trial × treatment: the program key and its parts, and whether it has a fungicide."""
    kind = dict(zip(products["product"], products["type"], strict=True))
    t = treatments.copy()
    t["application"] = num(t["application"])
    t["rate"] = num(t["rate"])
    out = []
    for (tid, trt), g in t.groupby(["trial_id", "trt"], sort=False):
        if (g["product"] == "Nontreated").all():
            out.append(
                {"trial_id": tid, "trt": trt, "program": "Nontreated", "check": True, "fungicide": False}
            )
            continue
        apps, products, timing, rates, methods = [], [], [], [], []
        for _, a in g.sort_values(["application", "product"]).groupby("application", sort=True):
            names = list(a["product"])
            rate_txt = [
                f"{fmt(r)} {u}".strip() if pd.notna(r) else "rate ?"
                for r, u in zip(a["rate"], a["rate_unit"].fillna(""), strict=True)
            ]
            stage = a["growth_stage"].dropna().iloc[0] if a["growth_stage"].notna().any() else "?"
            method = a["method"].dropna().iloc[0] if a["method"].notna().any() else ""
            how = "" if method in PLAIN_METHODS else f" [{method}]"
            apps.append(
                " + ".join(f"{n} {r}".replace(" rate ?", "") for n, r in zip(names, rate_txt, strict=True))
                + f" @ {stage}{how}"
            )
            products.append(" + ".join(names))
            timing.append(stage + how)
            rates.append(" + ".join(rate_txt))
            methods.append(method or "foliar")
        out.append(
            {
                "trial_id": tid,
                "trt": trt,
                "program": " fb ".join(apps),
                "products": " fb ".join(products),
                "timing": " fb ".join(timing),
                "rates": " fb ".join(rates),
                "methods": " fb ".join(methods),
                "applications": len(apps),
                "check": False,
                # products not in the list count as fungicides: never mistaken for a check
                "fungicide": any(kind.get(p, "fungicide") == "fungicide" for p in g["product"]),
            }
        )
    return pd.DataFrame(out)


def cut_timing(treatments: pd.DataFrame) -> pd.DataFrame:
    """The treatments with a blank growth stage filled with the cut the application preceded ("before cut 2"),
    where its notes say so (alfalfa)."""
    if "notes" not in treatments:
        return treatments
    cut = treatments["notes"].astype("string").str.extract(r"(before cut \d+)")[0]
    return treatments.assign(growth_stage=treatments["growth_stage"].fillna(cut))


def fungicide_only(
    treatments: pd.DataFrame, products: pd.DataFrame
) -> tuple[pd.DataFrame, dict[tuple[str, str], str], Counter[str]]:
    """Alfalfa (D14): the treatments with insecticides treated as absent; the new `trt` of each pooled
    treatment, (trial, trt) → "2+3"; counts. Within a trial, the treatments that lost an insecticide pool
    with the others now equal to them and the first that never had one (an insecticide-only treatment with
    the non-treated check). Timing: the cut each application preceded, from its notes."""
    kind = dict(zip(products["product"], products["type"], strict=True))
    t = cut_timing(treatments.assign(trt=treatments["trt"].astype(str)))
    ins = t["product"].map(kind).eq("insecticide")
    lost = set(zip(t.loc[ins, "trial_id"], t.loc[ins, "trt"], strict=True))
    order = list(dict.fromkeys(zip(t["trial_id"], t["trt"], strict=True)))  # in order of appearance
    t = t[~ins]
    left = set(zip(t["trial_id"], t["trt"], strict=True))
    gone = pd.DataFrame([k for k in order if k not in left], columns=["trial_id", "trt"])
    t = pd.concat([t, gone.assign(product="Nontreated")], ignore_index=True)
    label = programs(t, products).set_index(["trial_id", "trt"])["program"]
    groups: dict[tuple[str, str], list[str]] = {}
    for tid, trt in order:
        groups.setdefault((tid, label[(tid, trt)]), []).append(trt)
    new: dict[tuple[str, str], str] = {}
    counts: Counter[str] = Counter()
    for (tid, program), trts in groups.items():
        had = [x for x in trts if (tid, x) in lost]
        if not had:
            continue
        pure = [x for x in trts if (tid, x) not in lost][:1]
        pooled = [x for x in trts if x in had or x in pure]
        became = "checks" if program == "Nontreated" else "fungicide programs"
        counts[f"treatments without their insecticide: {became}"] += len(had)
        if len(pooled) > 1:
            new |= {(tid, x): "+".join(pooled) for x in pooled}
    key = list(zip(t["trial_id"], t["trt"], strict=True))
    first = [k not in new or new[k].split("+")[0] == k[1] for k in key]  # one copy of a pooled treatment
    t = t[first].assign(trt=[new.get(k, k[1]) for k, f in zip(key, first, strict=True) if f])
    return t, new, counts


# ── plot values per measure ──


def corn_ratings(ratings: pd.DataFrame) -> pd.DataFrame:
    """Per plot and disease ('total foliar' included): each plot's last rating of the disease, leaf
    position whole plot, else the ear leaf, else the mean of the leaves around it; subsamples (plants)
    averaged. Columns trial_id, plot, disease, value."""
    r = ratings[ratings["rating"] == "Foliar disease"].copy()
    if r.empty:
        return pd.DataFrame(columns=["trial_id", "plot", "disease", "value"])
    r["value"] = num(r["value"])
    keys = ["trial_id", "plot", "date", "disease", "subsample"]
    wide = r.pivot_table(
        index=keys, columns="measure", values="value", aggfunc="first", dropna=False
    ).reset_index()
    wide = wide.dropna(axis=0, how="all", subset=[c for c in wide.columns if c not in keys])
    around = [c for c in ("ear_minus_2", "ear_minus_1", "ear_plus_1", "ear_plus_2") if c in wide]
    value = pd.Series(np.nan, index=wide.index)
    for col in ("whole_plot", "ear"):
        if col in wide:
            value = value.fillna(wide[col])
    if around:
        value = value.fillna(wide[around].mean(axis=1))
    wide["value"] = value
    wide = wide.dropna(subset=["value"])
    # subsamples (plants) → plot means; then each plot's last rating of each disease (dated before undated)
    per = wide.groupby(["trial_id", "plot", "date", "disease"], dropna=False)["value"].mean().reset_index()
    per["_order"] = pd.to_datetime(per["date"])
    per = per.sort_values("_order", na_position="first").groupby(["trial_id", "plot", "disease"]).tail(1)
    return per[["trial_id", "plot", "disease", "value"]].reset_index(drop=True)


NO_DISEASE = "none found"


def corn_severity(ratings: pd.DataFrame, plots: pd.DataFrame) -> pd.DataFrame:
    """Per plot: the severity the analysis uses, and which disease it is (`NO_DISEASE` where every
    severity of the chosen rating is 0)."""
    per = corn_ratings(ratings)
    if per.empty:
        return pd.DataFrame(columns=["trial_id", "plot", "harvest", "value", "source"])
    checks = set(zip(plots.loc[plots["check"], "trial_id"], plots.loc[plots["check"], "plot"], strict=True))
    chosen = {}
    for tid, g in per.groupby("trial_id"):
        if (g["disease"] == "total foliar").any():
            chosen[tid] = "total foliar"
        else:
            on_checks = g[[(t, p) in checks for t, p in zip(g["trial_id"], g["plot"], strict=True)]]
            means = (on_checks if not on_checks.empty else g).groupby("disease")["value"].mean()
            chosen[tid] = means.idxmax()
    per = per[[chosen[t] == d for t, d in zip(per["trial_id"], per["disease"], strict=True)]]
    out = per.assign(harvest="1", source=per["disease"])[["trial_id", "plot", "harvest", "value", "source"]]
    # A trial with every severity 0 (the exports read diseases not recorded as 0, trial-data DI50) has no
    # main disease: its rows' source says so rather than naming whichever disease came first.
    clean = out.groupby("trial_id")["value"].max().eq(0)
    out.loc[out["trial_id"].map(clean).fillna(False).astype(bool), "source"] = NO_DISEASE
    return out


def white_mold_index(ratings: pd.DataFrame, plots: pd.DataFrame) -> pd.DataFrame:
    r = ratings[ratings["rating"] == "White mold"].copy()
    r["value"] = num(r["value"])
    keys = ["trial_id", "plot", "date", "subsample"]
    w = r.pivot_table(
        index=keys, columns="measure", values="value", aggfunc="first", dropna=False
    ).reset_index()
    for c in (
        "index_0_100",
        "incidence_pct",
        "severity_0_3",
        "class_1",
        "class_2",
        "class_3",
        "plants_rated",
    ):
        if c not in w:
            w[c] = np.nan
    from_counts = 100 * (w["class_1"] + 2 * w["class_2"] + 3 * w["class_3"]) / (3 * w["plants_rated"])
    from_summary = w["incidence_pct"] * w["severity_0_3"] / 3
    w["value"] = w["index_0_100"].fillna(from_counts).fillna(from_summary)
    w = w.dropna(subset=["value"])
    per = w.groupby(["trial_id", "plot", "date"], dropna=False)["value"].mean().reset_index()
    per["_order"] = pd.to_datetime(per["date"])
    per = per.sort_values("_order", na_position="first").groupby(["trial_id", "plot"]).tail(1)
    return per.assign(harvest="1", source="white mold index")[
        ["trial_id", "plot", "harvest", "value", "source"]
    ]


def defoliation(ratings: pd.DataFrame, plots: pd.DataFrame) -> pd.DataFrame:
    r = ratings[
        (ratings["rating"] == "Foliar disease")
        & (ratings["disease"] == "total foliar")
        & (ratings["measure"] == "defoliation_pct")
    ].copy()
    r["value"] = num(r["value"])
    per = r.groupby(["trial_id", "plot", "harvest"])["value"].mean().reset_index()
    return per.assign(source="defoliation")


def soybean_foliar_severity(ratings: pd.DataFrame, plots: pd.DataFrame) -> pd.DataFrame:
    """Per plot: the trial's main foliar disease's severity (`corn_severity`'s rule) from the `severity_pct`
    ratings (whole plot, one value per plot); SDS's `index_0_100` is not a foliar pressure (DI44)."""
    r = ratings[(ratings["rating"] == "Foliar disease") & (ratings["measure"] == "severity_pct")].copy()
    r["measure"] = "whole_plot"
    return corn_severity(r, plots)


SEVERITY = {
    "corn": corn_severity,
    "soybean": white_mold_index,
    "alfalfa": defoliation,
    "soybean-foliar": soybean_foliar_severity,
}


# ── statistics ──


def anova_design(n: int, trts: np.ndarray | None, reps: np.ndarray | None) -> np.ndarray:
    """The design matrix of value ~ treatment + rep: intercept and treatment-coded factors, a factor
    dropped when it is missing on any plot (a single level adds no column)."""
    cols = [np.ones(n)]
    for f in (trts, reps):
        if f is None or pd.isna(f).any():
            continue
        levels = pd.unique(f)
        cols += [(f == lv).astype(float) for lv in levels[1:]]
    return np.column_stack(cols)


def anova_mse(values: np.ndarray, trts: np.ndarray, reps: np.ndarray) -> tuple[float | None, int]:
    """Error mean square and its df of value ~ treatment + rep (rep dropped when it is missing or single)."""
    x = anova_design(len(values), trts, reps)
    rank = np.linalg.matrix_rank(x)
    df = len(values) - rank
    if df <= 0:
        return None, 0
    beta, *_ = np.linalg.lstsq(x, values, rcond=None)
    resid = values - x @ beta
    return float(resid @ resid / df), int(df)


def unit_check(g: pd.DataFrame) -> tuple[pd.DataFrame, str | None]:
    """The unit's check plots, and the check's program: the non-treated plots, else (a trial where every
    plot got e.g. an insecticide) the plots of its one treatment without a fungicide."""
    if g["check"].any():
        return g[g["check"]], "Nontreated"
    base = g[~g["fungicide"]]
    if base["program"].nunique() == 1:
        return base, base["program"].iloc[0]
    return g.iloc[0:0], None


def summarise(values: pd.DataFrame, measure: str, unit_mean: bool = False) -> pd.DataFrame:
    """values: one row per plot (UNIT columns, trt, rep, program, check, fungicide, value) → one row per
    unit × treatment compared with the unit's check (`unit_mean`: with the mean over all the unit's plots)."""
    out = []
    for unit, g in values.groupby(UNIT, dropna=False):
        checks, check_program = unit_check(g)
        if checks.empty:
            continue
        mse, df = anova_mse(g["value"].to_numpy(float), g["trt"].to_numpy(), g["rep"].to_numpy())
        for trt, t in g[~g.index.isin(checks.index)].groupby("trt"):
            out.append(
                dict(zip(UNIT, unit, strict=True))
                | {
                    "trt": trt,
                    f"check_program_{measure}": check_program,
                    f"{measure}_treated": t["value"].mean(),
                    f"{measure}_treated_n": len(t),
                    f"{measure}_check": checks["value"].mean(),
                    f"{measure}_check_n": len(checks),
                    f"{measure}_mse": mse,
                    f"{measure}_df": df,
                }
                | ({f"{measure}_mean": g["value"].mean()} if unit_mean else {})
            )
    return pd.DataFrame(out)


# ── the crop ──


def prepared_plots(
    crop: Crop, tables: dict[str, pd.DataFrame], report: Report
) -> tuple[pd.DataFrame, pd.DataFrame, dict[tuple[str, str], str]]:
    """The kept plots with their treatment's program and check flags; the programs; the pooled treatments."""
    treatments, pooled = tables["treatments"], {}
    if crop.fungicide_only:
        treatments, pooled, counts = fungicide_only(treatments, tables["products"])
        report.dropped.update({f"{k} (kept)": v for k, v in counts.items()})
    progs = programs(treatments, tables["products"])
    plots = tables["plots"].copy()
    plots["trt"] = [pooled.get(k, k[1]) for k in zip(plots["trial_id"], plots["trt"], strict=True)]
    for c in UNIT[1:]:
        if c not in plots:
            plots[c] = np.nan
    excluded = plots["excluded"].eq("Yes") if "excluded" in plots else pd.Series(False, index=plots.index)
    report.dropped["excluded plots"] = int(excluded.sum())
    plots = plots[~excluded].copy()
    plots = plots.merge(
        progs[["trial_id", "trt", "program", "check", "fungicide"]], on=["trial_id", "trt"], how="left"
    )
    return plots, progs, pooled


def _plot_values(plots: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    v = df.merge(plots.drop(columns=["harvest"]), on=["trial_id", "plot"], how="inner")
    return v.dropna(subset=["value"])


def measure_values(
    crop: Crop, tables: dict[str, pd.DataFrame], plots: pd.DataFrame
) -> tuple[dict[str, pd.DataFrame], pd.Series]:
    """Per measure (yield, the extra harvest measures, severity), the plot values `summarise` reads: one row
    per kept plot with a value (UNIT columns, plot, trt, rep, program, check, fungicide, value); and each
    trial's severity source. Also read by `pipeline.outliers`."""

    def plot_values(df: pd.DataFrame) -> pd.DataFrame:
        return _plot_values(plots, df)

    harvests = tables["harvests"]
    measures: dict[str, pd.DataFrame] = {}
    for name, column in (("yield", crop.yield_column), *((m, m) for m in crop.extra)):
        h = harvests[["trial_id", "plot", "harvest", column]].rename(columns={column: "value"})
        measures[name] = plot_values(h.assign(value=num(h["value"])))
    sev = SEVERITY[crop.crop](tables["ratings"], plots)
    measures["severity"] = plot_values(sev.drop(columns="source"))
    return measures, sev.groupby("trial_id")["source"].first()


def ingest(crop: Crop, data: Path = DATA) -> tuple[pd.DataFrame, dict[str, Any], Report]:
    tables, meta = read_export(crop.system, data)
    report = Report()
    trials = tables["trials"].set_index("trial_id")
    plots, progs, pooled = prepared_plots(crop, tables, report)
    is_check = progs.set_index(["trial_id", "trt"])["check"]
    measures, source = measure_values(crop, tables, plots)

    merged = None
    for name, values in measures.items():
        s = summarise(values, name)
        if s.empty:
            continue
        merged = s if merged is None else merged.merge(s, on=[*UNIT, "trt"], how="outer")
    rows = merged if merged is not None else pd.DataFrame(columns=[*UNIT, "trt"])

    means = tables.get("trial_means")
    if means is not None and not means.empty:
        hit = [k for k in zip(means["trial_id"], means["trt"].astype(str), strict=True) if k in pooled]
        if hit:  # treatment means can't be pooled plot by plot; nothing does this yet
            raise ValueError(
                f"{crop.crop}: trial means for treatments the fungicide-only rule pools: {hit[:5]}"
            )
        rows = pd.concat([rows, from_trial_means(means, is_check, trials)], ignore_index=True)

    for name, values in measures.items():
        for key, g in values.groupby(UNIT, dropna=False):
            checks, check_program = unit_check(g)
            if checks.empty:
                report.dropped["units without a check (unit × measure)"] += 1
                report.without_check.append(f"{' · '.join(str(k) for k in key if pd.notna(k))}: {name}")
            elif check_program != "Nontreated":
                report.dropped[
                    "units compared with a treatment without fungicide, not non-treated (kept)"
                ] += 1
    cp = [c for c in rows.columns if c.startswith("check_program_")]
    rows["check_program"] = rows[cp].bfill(axis=1).iloc[:, 0] if cp else np.nan
    rows = rows.drop(columns=cp)

    rows = rows.merge(progs.drop(columns="check"), on=["trial_id", "trt"], how="left")
    info = trials[["year", "state", "trial_type", "data_level"]]
    rows = rows.join(info, on="trial_id")
    rows["crop"] = crop.crop
    rows["severity_source"] = rows["trial_id"].map(source).astype(object)
    if "data_level" in rows:
        rows.loc[rows["data_level"] == "means", "severity_source"] = (
            "trial means (foliar severity, all diseases)"
        )
    rows["harvest"] = rows["harvest"].fillna("1")
    cols = columns(crop)
    for c in cols:
        if c not in rows:
            rows[c] = np.nan
    rows = rows[cols].sort_values(["trial_id", *UNIT[1:], "trt"], key=_sort_key).reset_index(drop=True)
    report.rows, report.trials = len(rows), rows["trial_id"].nunique()
    return rows, meta, report


DISEASE_STATS = ("treated", "treated_n", "check", "check_n", "mean", "mse", "df")


def disease_columns() -> list[str]:
    return ["trial_id", *UNIT[1:], "trt", "disease", *(f"severity_{s}" for s in DISEASE_STATS)]


def ingest_diseases(crop: Crop, data: Path = DATA) -> pd.DataFrame:
    """Corn: one row per trial × unit × treatment × disease rated (named diseases and 'total foliar'), from
    the plot data (means-only trials carry no ratings by disease): treated and check means, plot counts, the
    unit's mean over all its plots of the disease (`severity_mean`), and the MSE and df of value ~ treatment
    + rep within the unit and disease. The units, checks and programs are the main table's (`ingest`), so its
    rows join on trial_id, the unit columns and trt."""
    if crop.crop != "corn":
        raise ValueError(f"{crop.crop}: ratings by disease are corn's")
    tables, _ = read_export(crop.system, data)
    plots, _, _ = prepared_plots(crop, tables, Report())
    per = corn_ratings(tables["ratings"])
    out = []
    for disease, g in per.groupby("disease"):
        values = _plot_values(plots, g.drop(columns="disease").assign(harvest="1"))
        s = summarise(values, "severity", unit_mean=True)
        if s.empty:
            continue
        out.append(s.drop(columns="check_program_severity").assign(disease=disease))
    cols = disease_columns()
    if not out:
        return pd.DataFrame(columns=cols)
    rows = pd.concat(out, ignore_index=True)
    rows["harvest"] = rows["harvest"].fillna("1")
    return (
        rows[cols]
        .sort_values(["trial_id", *UNIT[1:], "disease", "trt"], key=_sort_key)
        .reset_index(drop=True)
    )


def _sort_key(s: pd.Series) -> pd.Series:
    n = pd.to_numeric(s, errors="coerce")
    return n if n.notna().all() else s.astype(str)


def from_trial_means(means: pd.DataFrame, is_check: pd.Series, trials: pd.DataFrame) -> pd.DataFrame:
    m = means.copy()
    for c in ("n", "mean", "mse"):
        m[c] = num(m[c])
    m["measure"] = m["measure"].map({"yield_bu_a": "yield", "foliar_severity_pct": "severity"})
    out = []
    for tid, g in m.groupby("trial_id"):
        checks = g[[bool(is_check.get((tid, t), False)) for t in g["trt"]]]
        for trt, t in g[~g.index.isin(checks.index)].groupby("trt"):
            row: dict[str, Any] = {"trial_id": tid, "trt": trt, "check_program_yield": "Nontreated"}
            for _, r in t.iterrows():
                c = checks[checks["measure"] == r["measure"]]
                if c.empty:
                    continue
                k = r["measure"]
                row |= {
                    f"{k}_treated": r["mean"],
                    f"{k}_treated_n": r["n"],
                    f"{k}_check": c["mean"].iloc[0],
                    f"{k}_check_n": c["n"].iloc[0],
                    f"{k}_mse": r["mse"],
                    f"{k}_df": np.nan,
                }
            out.append(row)
    return pd.DataFrame(out)


# ── output and loading ──


def write(
    crop: Crop,
    rows: pd.DataFrame,
    meta: dict[str, Any],
    report: Report,
    build: Path = BUILD,
    diseases: pd.DataFrame | None = None,
) -> Path:
    out = build / crop.crop
    out.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out / "trials.csv", index=False, float_format="%.6g", lineterminator="\n")
    by_disease = None
    if diseases is not None:
        diseases.to_csv(out / "diseases.csv", index=False, float_format="%.6g", lineterminator="\n")
        by_disease = {
            "rows": len(diseases),
            "trials": int(diseases["trial_id"].nunique()),
            "diseases": diseases.groupby("disease")["trial_id"]
            .nunique()
            .sort_values(ascending=False)
            .to_dict(),
            "sha256": hashlib.sha256((out / "diseases.csv").read_bytes()).hexdigest(),
        }
    info = {
        "crop": crop.crop,
        "export": {
            "system": meta["system"],
            "exported": meta["exported"],
            "tables": {k: v["sha256"] for k, v in meta["tables"].items()},
        },
        "rows": report.rows,
        "trials": report.trials,
        "programs": int(rows["program"].nunique()),
        "dropped": dict(report.dropped),
        "without_check": report.without_check,
        "units": {"yield": crop.yield_unit, "severity": crop.severity_unit},
        "sha256": hashlib.sha256((out / "trials.csv").read_bytes()).hexdigest(),
    }
    if by_disease is not None:
        info["by_disease"] = by_disease
    (out / "ingest.json").write_text(json.dumps(info, indent=2) + "\n")
    return out


def load(crop: str, build: Path = BUILD) -> pd.DataFrame:
    """The ingested table for a crop, checked: its columns, one row per trial × unit × treatment, counts
    and MSE non-negative, means present where counts are."""
    c = CROPS[crop]
    path = build / crop / "trials.csv"
    info = json.loads((build / crop / "ingest.json").read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
        raise ValueError(f"{path} changed since it was ingested: run python -m pipeline.ingest {crop}")
    df = pd.read_csv(path, dtype={"trial_id": str, "trt": str, "experiment": str, "hybrid_variety": str})
    expected = columns(c)
    if list(df.columns) != expected:
        raise ValueError(f"{path}: columns {list(df.columns)} are not {expected}")
    key = ["trial_id", *UNIT[1:], "trt"]
    if df.duplicated(key).any():
        raise ValueError(f"{path}: repeated {key}: {df[df.duplicated(key)][key].head().to_dict('records')}")
    for m in ("yield", "severity", *c.extra):
        for s in ("treated_n", "check_n", "mse"):
            if (df[f"{m}_{s}"] < 0).any():
                raise ValueError(f"{path}: negative {m}_{s}")
        if df[f"{m}_treated_n"].notna().ne(df[f"{m}_treated"].notna()).any():
            raise ValueError(f"{path}: {m} means and plot counts disagree")
    return df


def load_diseases(crop: str, build: Path = BUILD) -> pd.DataFrame:
    """Corn's table by disease (`ingest_diseases`), checked: its checksum, columns and key."""
    path = build / crop / "diseases.csv"
    info = json.loads((build / crop / "ingest.json").read_text())
    if "by_disease" not in info:
        raise ValueError(f"{crop}: no table by disease: run python -m pipeline.ingest {crop}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != info["by_disease"]["sha256"]:
        raise ValueError(f"{path} changed since it was ingested: run python -m pipeline.ingest {crop}")
    df = pd.read_csv(path, dtype={"trial_id": str, "trt": str, "experiment": str, "hybrid_variety": str})
    if list(df.columns) != disease_columns():
        raise ValueError(f"{path}: columns {list(df.columns)} are not {disease_columns()}")
    key = ["trial_id", *UNIT[1:], "trt", "disease"]
    if df.duplicated(key).any():
        raise ValueError(f"{path}: repeated {key}")
    return df


def main(argv: list[str]) -> int:
    for name in argv or list(CROPS):
        crop = CROPS[name]
        if not (DATA / crop.system / "export.json").is_file():
            print(f"{name}: no export in pipeline/data/{crop.system}/ (run bin/import-trial-data)")
            continue
        rows, meta, report = ingest(crop)
        diseases = ingest_diseases(crop) if name == "corn" else None
        out = write(crop, rows, meta, report, diseases=diseases)
        load(name)
        if diseases is not None:
            load_diseases(name)
        levels = rows.groupby("data_level")["trial_id"].nunique().to_dict()
        print(
            f"{name}: {report.rows} rows, {report.trials} trials {levels}, {rows['program'].nunique()} programs "
            f"→ {out.relative_to(ROOT.parent)}/; dropped {dict(report.dropped)}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
