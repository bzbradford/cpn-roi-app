"""The tables behind the trial summaries: pure pandas over the ingested table and the export."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from pipeline import ingest
from pipeline.fit import prepare
from pipeline.ingest import UNIT
from pipeline.summaries import wording
from pipeline.trial_data import TRIAL_DATA

REPO = Path(__file__).resolve().parents[2]
PROBLEMS = TRIAL_DATA / "problems.md"
MIN_TRIALS = 5  # programs with fewer trials are listed, not plotted


@dataclass(frozen=True)
class System:
    crop: str  # the ingest's crop key
    title: str
    severity: str  # what the non-treated severity is, in words
    severity_short: str  # axis label
    unit: str  # the pressure classes' scale, in words
    cuts: tuple[float, ...]  # pressure-class cut points on the non-treated severity
    class_note: str  # how the classes were chosen (how many trials each holds is the table's to say)


SYSTEMS = {
    "corn": System(
        "corn",
        "Corn: foliar diseases",
        "foliar disease severity on the non-treated plots (% of leaf area; total foliar where the trial "
        "rated it, otherwise the trial's main disease)",
        "Non-treated foliar severity (%)",
        "% foliar severity",
        (1, 5, 10, 20, 50),
        "The classes are the ones used to look at the first corn fit (under 1%, 1–5, 5–10, 10–20, 20–50, "
        "50% and over).",
    ),
    "soybean": System(
        "soybean",
        "Soybean: white mold",
        "the white mold disease index (DIX, 0–100) on the non-treated plots",
        "Non-treated white mold index (DIX)",
        "white mold index, 0–100",
        (1, 10, 30),
        "The classes were picked from the spread of the non-treated index: essentially no white mold (under 1), "
        "a little (1–10), and either side of 30, where the index of most diseased checks sits (10–30 and 30 "
        "and over).",
    ),
    "alfalfa": System(
        "alfalfa",
        "Alfalfa: foliar diseases",
        "defoliation on the non-treated plots at each cut (%)",
        "Non-treated defoliation (%)",
        "% defoliation",
        (1, 5, 10),
        "The classes were picked from the spread of non-treated defoliation (under 1%, 1–5, 5–10, 10% and "
        "over).",
    ),
    "soybean-foliar": System(
        "soybean-foliar",
        "Soybean: foliar diseases",
        "the severity of the trial's main foliar disease on the non-treated plots (the rated disease with the "
        "highest non-treated mean: frogeye leaf spot, Septoria brown spot, Cercospora leaf blight and a few "
        "others), as recorded: the trials did not state their scale (DI44)",
        "Non-treated severity of the main foliar disease (as recorded)",
        "severity of the main foliar disease, as recorded",
        (1, 5, 20),
        "The classes are the calculator's provisional ones, the same as corn's (under 1%, 1–5, 5–20, 20% and over).",
    ),
}


def class_labels(cuts: tuple[float, ...]) -> list[str]:
    edges = [f"{c:g}" for c in cuts]
    return [
        f"under {edges[0]}",
        *(f"{a}–{b}" for a, b in pairwise(edges)),
        f"{edges[-1]}+",
    ]


def pressure_class(severity: pd.Series, cuts: tuple[float, ...]) -> pd.Series:
    """Non-treated severity → class label: [0, c1), [c1, c2), …, [c_last, ∞). Missing stays missing."""
    bins = [-np.inf, *cuts, np.inf]
    return pd.cut(severity, bins=bins, labels=class_labels(cuts), right=False)


def unit_key(df: pd.DataFrame) -> pd.Series:
    text = df[UNIT].apply(lambda c: c.map(lambda v: "" if pd.isna(v) else str(v)))
    return text.agg("|".join, axis=1)


# ── the rows ──


def program_group(row: pd.Series, crop: str) -> str:
    """The label rows are grouped by in the summaries. Corn: the products (rates and timings pooled);
    soybean: products with the growth stage of each application; alfalfa: the fungicide applied before
    the row's cut."""
    if not isinstance(row["products"], str):
        return "?"
    products = row["products"].split(" fb ")
    timing = str(row["timing"]).split(" fb ")
    if crop in ("soybean", "soybean-foliar"):
        return " fb ".join(f"{p} @ {t}" for p, t in zip(products, timing, strict=False))
    if crop == "alfalfa":
        before = [p for p, t in zip(products, timing, strict=False) if t == f"before cut {row['harvest']}"]
        return " + ".join(before) if before else "nothing before this cut"
    return row["products"]


def rows(crop: str, build: Path = ingest.BUILD) -> pd.DataFrame:
    """The ingested table with each row's observed benefit (treated − non-treated), its 95% sampling
    interval from the trial's own error, the non-treated severity class, the disease prevented (non-treated −
    treated severity, `prevented`) and the program group."""
    d = ingest.load(crop, build)
    sys_ = SYSTEMS[crop]
    d["unit"] = unit_key(d)
    d["benefit"] = d["yield_treated"] - d["yield_check"]
    d["benefit_pct"] = 100 * d["benefit"] / d["yield_check"]
    se = np.sqrt(d["yield_mse"] * (1 / d["yield_treated_n"] + 1 / d["yield_check_n"]))
    df = d["yield_df"]
    q = np.where(df.notna() & (df > 0), stats.t.ppf(0.975, df.fillna(1).clip(lower=1)), stats.norm.ppf(0.975))
    d["half_width"] = q * se
    d["half_width_pct"] = 100 * d["half_width"] / d["yield_check"]
    d["pressure"] = pressure_class(d["severity_check"], sys_.cuts)
    d["prevented"] = d["severity_check"] - d["severity_treated"]
    d["group"] = [program_group(r, crop) for _, r in d.iterrows()]
    return d


def units(d: pd.DataFrame) -> pd.DataFrame:
    """One row per non-treated check (trial × unit): year, state, non-treated yield and severity, class."""
    agg = {
        c: (c, "first")
        for c in ("trial_id", "year", "state", "harvest", "data_level", "severity_check", "yield_check")
    }
    u = d.groupby("unit", sort=False).agg(**agg, pressure=("pressure", "first"), rows=("trt", "size"))
    return u.reset_index()


# ── the export ──


# The export's free text and contact details: written for the project, not for the book's readers.
INTERNAL_COLUMNS = ("notes", "exclusion_reason", "contact", "contact_email", "source_files")


def public_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """The export's tables without their internal text (`INTERNAL_COLUMNS`), so none of it can reach a page.
    What the summaries need from it is kept in another form: `plots` gets `why`, the reviewed wording of each
    exclusion (`wording.exclusion`), and `waiting`, the key of a reason without one; `treatments` the cut each application preceded."""
    out = dict(tables)
    if "treatments" in out:
        out["treatments"] = ingest.cut_timing(out["treatments"])
    if "excluded" in out.get("plots", ()):
        p = out["plots"]
        reasons = p["exclusion_reason"] if "exclusion_reason" in p else pd.Series(None, index=p.index)
        said = [
            wording.exclusion(t, r) if x == "Yes" else (None, "")
            for t, x, r in zip(p["trial_id"], p["excluded"], reasons, strict=True)
        ]
        out["plots"] = p.assign(why=[w for w, _ in said], waiting=[k for _, k in said])
    return {k: t.drop(columns=[c for c in INTERNAL_COLUMNS if c in t]) for k, t in out.items()}


def export_tables(crop: str, data: Path = ingest.DATA) -> dict[str, pd.DataFrame]:
    """The crop's export tables as the book may show them (`public_tables`). The export's own description
    (export.json, with the reasons trials were withheld) is not passed on: see `withheld_trials`."""
    return public_tables(ingest.read_export(ingest.CROPS[crop].system, data)[0])


def withheld_trials(crop: str, data: Path = ingest.DATA) -> pd.DataFrame:
    """The trials curation keeps out of the export (export.json's `withheld`), by year and state: `why` is the
    reviewed wording (`wording.withheld`), `waiting` the reason's key where there is none yet. They are in none
    of the export's tables, so their year and state come from the ID (2025_NC_Rowan_2)."""
    out = []
    for w in ingest.read_export(ingest.CROPS[crop].system, data)[1].get("withheld", []):
        tid = w["trial_id"]
        m = re.match(r"(\d{4})_([A-Z]{2})_", tid)
        year, state = m.groups() if m else ("–", "–")
        why, waiting = wording.withheld(tid, w["reason"])
        if why is None:  # a copy of another trial
            continue
        out.append({"trial_id": tid, "year": year, "state": state, "why": why, "waiting": waiting})
    t = pd.DataFrame(out, columns=["trial_id", "year", "state", "why", "waiting"])
    return t.sort_values(["year", "state", "trial_id"], ignore_index=True)


def screened_trials(crop: str, tables: dict[str, pd.DataFrame], build: Path = ingest.BUILD) -> dict[str, str]:
    """The trials the calculator's negative-control screen flags (`prepare.crop_negative_controls`, D21), each
    with why in plain words. The book lists them but leaves them out of everything it averages or draws."""
    nc = prepare.crop_negative_controls(crop, ingest.load(crop, build), tables)
    if nc.empty:
        return {}
    return {
        r.trial_id: "products in it that should not change yield much, such as additives and nutrients, yielded "
        f"{abs(100 * r.mean_benefit):.0f}% {'more' if r.mean_benefit > 0 else 'less'} than the non-treated "
        "check, so its comparisons with that check can't be relied on"
        for r in nc[nc["flagged"].astype(bool)].itertuples()
    }


def plot_counts(d: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> pd.Series:
    """Plots per trial with a yield: kept plots from the export; for means-only trials, the sum of the
    yield means' plot counts."""
    crop = ingest.CROPS[d["crop"].iloc[0]]
    plots = tables["plots"]
    kept = plots[~plots["excluded"].eq("Yes")] if "excluded" in plots else plots
    h = tables["harvests"]
    with_yield = h[pd.to_numeric(h[crop.yield_column], errors="coerce").notna()][["trial_id", "plot"]]
    n = kept.merge(with_yield.drop_duplicates(), on=["trial_id", "plot"]).groupby("trial_id").size()
    means = tables.get("trial_means")
    if means is not None and not means.empty:
        m = means[means["measure"] == "yield_bu_a"]
        n = pd.concat([n, pd.to_numeric(m["n"]).groupby(m["trial_id"]).sum()])
    return n.groupby(level=0).sum().astype(int)


def dominant_disease(crop: str, tables: dict[str, pd.DataFrame]) -> pd.Series:
    """The disease most severe on the non-treated plots, per trial (corn, from the trial's last rating of each
    disease) or per trial and cut (alfalfa, index 'trial_id|harvest'); 'total foliar' ratings set aside."""
    ratings, products = tables["ratings"], tables["products"]
    treatments, pooled = tables["treatments"], {}
    if ingest.CROPS[crop].fungicide_only:
        treatments, pooled, _ = ingest.fungicide_only(treatments, products)
    progs = ingest.programs(treatments, products)
    plots = tables["plots"].copy()
    plots["trt"] = [
        pooled.get(k, k[1]) for k in zip(plots["trial_id"], plots["trt"].astype(str), strict=True)
    ]
    progs["trt"] = progs["trt"].astype(str)
    plots = plots.merge(progs[["trial_id", "trt", "check"]], on=["trial_id", "trt"], how="left")
    plots["check"] = plots["check"].eq(True)
    if "disease" not in ratings:
        return pd.Series(dtype=object)
    named = ratings[ratings["disease"].notna() & (ratings["disease"] != "total foliar")]
    if crop == "corn":
        per = ingest.corn_severity(named, plots)
        return per.groupby("trial_id")["source"].first()
    r = named[named["measure"] == "severity_pct"].copy()
    r["value"] = pd.to_numeric(r["value"], errors="coerce")
    checks = plots.loc[plots["check"], ["trial_id", "plot"]]
    r = r.merge(checks, on=["trial_id", "plot"])
    means = r.groupby(["trial_id", "harvest", "disease"])["value"].mean().reset_index()
    best = means.sort_values("value").groupby(["trial_id", "harvest"]).tail(1)
    best["disease"] = best["disease"].where(best["value"] > 0, "none seen")
    return best.set_index(best["trial_id"] + "|" + best["harvest"].astype(str))["disease"]


def left_out(universe: Any, used: Any) -> list[str]:
    """The trials of `universe` (ids) with nothing in `used` (ids), sorted."""
    return sorted(set(universe) - set(used))


def severity_gaps(crop: str, trial_ids: list[str], tables: dict[str, pd.DataFrame]) -> dict[str, str]:
    """Why each trial has no non-treated pressure, by the crop's own pressure rule (`ingest.SEVERITY`): no
    ratings in the export at all; the pressure rated, but on no non-treated plot; or only ratings the rule can't
    use (e.g. white mold incidence without severity), named with their measures."""
    r, plots, tr = tables.get("ratings"), tables["plots"], tables["treatments"]
    if r is None or r.empty:
        return dict.fromkeys(trial_ids, "no disease ratings in the source data")
    checks = set(
        zip(
            tr.loc[tr["product"] == "Nontreated", "trial_id"],
            tr.loc[tr["product"] == "Nontreated", "trt"].astype(str),
            strict=True,
        )
    )
    plots = plots.assign(
        check=[(a, str(b)) in checks for a, b in zip(plots["trial_id"], plots["trt"], strict=True)]
    )
    mine = r[r["trial_id"].isin(trial_ids)]
    usable = ingest.SEVERITY[crop](mine, plots[plots["trial_id"].isin(trial_ids)])
    usable = usable.dropna(subset=["value"])
    check_plots = set(
        zip(plots.loc[plots["check"], "trial_id"], plots.loc[plots["check"], "plot"], strict=True)
    )
    out = {}
    for tid in trial_ids:
        rated = mine[mine["trial_id"] == tid]
        used = usable[usable["trial_id"] == tid]
        if rated.empty:
            out[tid] = "no disease ratings in the source data"
        elif not used.empty:
            mp = plots[plots["trial_id"] == tid]
            on = sum((tid, pl) in check_plots for pl in used["plot"])
            trts = sorted(
                set(mp.loc[mp["plot"].isin(used["plot"]) & ~mp["check"], "trt"].astype(str)), key=str
            )
            out[tid] = (
                f"pressure rated on {used['plot'].nunique()} of {mp['plot'].nunique()} plots, none of them "
                "non-treated"
                if on == 0
                else f"pressure rated on only {used['plot'].nunique()} of {mp['plot'].nunique()} plots (the "
                f"non-treated{' and trt ' + ', '.join(trts) if trts else ''}), so no comparison carries it"
            )
        else:
            what = rated["disease"] if "disease" in rated else pd.Series(np.nan, index=rated.index)
            what = what.fillna(rated["rating"]).astype(str).str.lower() + " " + rated["measure"].astype(str)
            out[tid] = f"rated only {', '.join(sorted(set(what)))}: not this chapter's pressure measure"
    return out


def absent_reasons(
    trial_ids: list[str], tables: dict[str, pd.DataFrame], yield_column: str
) -> dict[str, str]:
    """Why a trial in the export has no comparison: no non-treated check, no yields, or neither found."""
    tr, h = tables["treatments"], tables["harvests"]
    out = {}
    for tid in trial_ids:
        y = pd.to_numeric(h.loc[h["trial_id"] == tid, yield_column], errors="coerce")
        if not (tr.loc[tr["trial_id"] == tid, "product"] == "Nontreated").any():
            out[tid] = "no non-treated check"
        elif y.notna().sum() == 0:
            out[tid] = "no yields"
        else:
            out[tid] = "no comparison with a yield on both sides"
    return out


def excluded_plots(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """The excluded plots per trial and reason, in the book's own words (`public_tables`)."""
    p = tables["plots"]
    if "excluded" not in p:
        return p.iloc[0:0]
    x = p[p["excluded"].eq("Yes")]
    return (
        x.groupby(["trial_id", "why", "waiting"], dropna=False)["plot"]
        .agg(lambda s: ", ".join(map(str, s)))
        .reset_index()
    )


# ── summaries ──


def benefit_summary(g: pd.DataFrame) -> dict[str, Any]:
    b = g["benefit_pct"].dropna()
    return {
        "trials": g.loc[g["benefit_pct"].notna(), "trial_id"].nunique(),
        "comparisons": len(b),
        "mean": b.mean() if len(b) else np.nan,
        "median": b.median() if len(b) else np.nan,
        "positive": (b > 0).mean() if len(b) else np.nan,
        "half_width": g["half_width_pct"].median(),
        "mean_abs": g["benefit"].mean(),
    }


def unit_benefit(d: pd.DataFrame) -> pd.DataFrame:
    """One row per non-treated check with a yield benefit: its trial, year, non-treated yield and severity,
    pressure class, the mean benefit (% of non-treated) over its comparisons and how many there are."""
    b = d.dropna(subset=["benefit_pct"])
    return (
        b.groupby("unit", sort=False)
        .agg(
            trial_id=("trial_id", "first"),
            year=("year", "first"),
            yield_check=("yield_check", "first"),
            severity_check=("severity_check", "first"),
            pressure=("pressure", "first"),
            benefit_pct=("benefit_pct", "mean"),
            comparisons=("benefit_pct", "size"),
        )
        .reset_index()
    )


def relative_benefit(d: pd.DataFrame, min_comparisons: int = 3) -> pd.DataFrame:
    """Each comparison's benefit minus the mean benefit of every comparison against the same non-treated check
    (`relative`, percentage points), for checks with at least `min_comparisons`: what is left once the
    trial's overall response is taken out, so programs compare within trials."""
    b = d.dropna(subset=["benefit_pct"])
    g = b.groupby("unit")["benefit_pct"]
    b = b[g.transform("size") >= min_comparisons]
    return b.assign(relative=b["benefit_pct"] - b.groupby("unit")["benefit_pct"].transform("mean"))


def program_year(d: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Per program group (of `groups`, in that order) and year: the median benefit (% of non-treated) and the
    trials with a benefit."""
    b = d[d["group"].isin(groups)].dropna(subset=["benefit_pct"])
    t = b.groupby(["group", "year"]).agg(median=("benefit_pct", "median"), trials=("trial_id", "nunique"))
    t = t.reset_index()
    t["group"] = pd.Categorical(t["group"], categories=groups, ordered=True)
    return (
        t.sort_values(["group", "year"]).assign(group=lambda x: x["group"].astype(str)).reset_index(drop=True)
    )


def conditions(d: pd.DataFrame, trials: pd.DataFrame, south: set[str]) -> pd.Series:
    """Each row's region and irrigation, in words ('South, irrigated'), aligned to `d`: the region from the
    trial's state (`south`, corn's split, Q7), irrigation from the export's trials table ('not recorded'
    where blank). The region is left out when every row is in one."""
    irr = d["trial_id"].map(trials.set_index("trial_id")["irrigated"])
    irr = irr.map({"Yes": "irrigated", "No": "not irrigated"}).fillna("irrigation not recorded")
    region = pd.Series(np.where(d["state"].isin(south), "South", "North"), index=d.index)
    if region.nunique() == 1:
        return irr
    return region + ", " + irr


def inoculation(d: pd.DataFrame, trials: pd.DataFrame) -> pd.Series:
    """Each row's trial as 'inoculated' or 'natural infection' from the export's trials table (`inoculated`
    Yes or No), aligned to `d`; missing where the table does not say."""
    inoc = d["trial_id"].map(trials.set_index("trial_id")["inoculated"])
    return inoc.map({"Yes": "inoculated", "No": "natural infection"})


def inoculation_note(crop: str, build: Path = ingest.BUILD) -> str:
    """A sentence on how the crop's yield fit treats inoculated trials, from its fit.json (`model.beta`'s
    `inoculated` term, D37), or '' without one."""
    path = build / crop / "fit.json"
    if not path.exists():
        return ""
    model = json.loads(path.read_text())["model"]
    beta = model.get("beta", {})
    if "inoculated" not in beta:
        return ""
    fixed, cov = model.get("fixed", list(beta)), model.get("cov_beta")
    se = cov[fixed.index("inoculated")][fixed.index("inoculated")] if cov and "inoculated" in fixed else None
    est = f"{100 * beta['inoculated']:.1f}" + (f" ± {100 * se**0.5:.1f}" if se else "")
    if model.get("form", {}).get("scale") == "log":  # the term multiplies treated / check (D37)
        gained = f"a treated-to-non-treated yield ratio about {est}% higher (on the log scale)"
    else:
        gained = f"{est} points more"
    return (
        f" The yield model carries the difference as an adjustment term (D37): at the same disease pressure, "
        f"inoculated trials gained {gained}. The calculator answers for natural infection, so it "
        "serves the model with that term at zero."
    )


def inoculation_by_class(d: pd.DataFrame) -> pd.DataFrame:
    """Per pressure class (`pclass`) and inoculation (`inoc`): trials, comparisons, median and mean benefit
    (`benefit_summary`), and per class the inoculated median minus the natural one."""
    t = pd.DataFrame(
        [
            {"pclass": c, "inoc": i, **benefit_summary(g)}
            for (c, i), g in d.groupby(["pclass", "inoc"], observed=True)
        ]
    )
    if t.empty:
        return t
    med = t.pivot(index="pclass", columns="inoc", values="median")
    if {"inoculated", "natural infection"} <= set(med.columns):
        diff = (med["inoculated"] - med["natural infection"]).rename("difference")
        t = t.merge(diff, left_on="pclass", right_index=True, how="left")
    return t


def precision(d: pd.DataFrame) -> pd.DataFrame:
    """One row per non-treated check with an error estimate: its trial, year, state and the trial's
    coefficient of variation for yield, 100 · √MSE / the check's yield (%)."""
    u = d.dropna(subset=["yield_mse", "yield_check"]).groupby("unit", sort=False).first().reset_index()
    u = u[u["yield_check"] > 0]
    return u.assign(cv=100 * np.sqrt(u["yield_mse"]) / u["yield_check"])[
        ["unit", "trial_id", "year", "state", "cv"]
    ]


def by_group(d: pd.DataFrame, key: str) -> pd.DataFrame:
    out = [{key: k, **benefit_summary(g)} for k, g in d.groupby(key, observed=True, dropna=False)]
    return pd.DataFrame(out)


def provenance(crop: str, build: Path = ingest.BUILD) -> dict[str, Any]:
    return json.loads((build / crop / "ingest.json").read_text())


# ── problems.md ──

_ROW = re.compile(r"^\|\s*(DI\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")


def in_system(cell: str, crop: str) -> bool:
    """Whether a problem's System cell covers the crop: one system or a list of them ("soybean foliar, corn
    foliar"), each spelled as the crop key or the export's name with spaces, or "all"."""
    names = {"all", *(k.replace("-", " ") for k in (crop, ingest.CROPS[crop].system))}
    return not names.isdisjoint(s.strip().lower() for s in re.split(r"[,;/&]|\band\b", cell))


def problems(crop: str, path: Path = PROBLEMS) -> pd.DataFrame:
    """The index of cpn-trial-data/problems.md, for one crop (and those for all systems), in the book's own words:
    `problem` is the reviewed wording (`wording.problem`; `waiting` holds the note's key where there is none yet), and the
    other columns keep only their fixed terms and question IDs. Which crops an entry
    covers: `in_system`."""
    out = []
    for line in path.read_text().splitlines():
        m = _ROW.match(line)
        if not m:
            continue
        pid, system, problem, kind, status, questions = (s.strip() for s in m.groups())
        if in_system(system, crop):
            text, waiting = wording.problem(pid, problem)
            if text is None:
                continue
            out.append(
                {
                    "id": pid,
                    "problem": text,
                    "kind": wording.terms(kind, wording.KINDS),
                    "status": wording.status(status),
                    "questions": wording.question_ids(questions),
                    "waiting": waiting,
                }
            )
    return pd.DataFrame(out, columns=["id", "problem", "kind", "status", "questions", "waiting"])


# ── fungicide efficacy by disease (corn, from pipeline/fit/efficacy.py) ──


def efficacy(path: Path = ingest.BUILD / "corn" / "efficacy.json") -> dict[str, Any] | None:
    """The efficacy fit's result (`pipeline.fit.efficacy`), or None when it has not been run: the
    summaries do not require it."""
    return json.loads(path.read_text()) if path.is_file() else None


def control_cells(eff: dict[str, Any]) -> pd.DataFrame:
    """The reported program × disease cells as percent control, 100 · (1 − θ), with the 95% interval on
    the mean (`lo`, `hi`) and for a new trial (`pi_lo`, `pi_hi`): the bounds swap, as control falls when θ
    rises. `raw` is the unpooled control for comparison. One row per reported cell, diseases in the fit's
    order, programs by control within each."""
    cols = [
        "program",
        "disease",
        "trials",
        "control",
        "lo",
        "hi",
        "pi_lo",
        "pi_hi",
        "raw",
        "thin",
        "first_year",
        "last_year",
    ]
    cells = [c for c in eff.get("cells", []) if c.get("reported")]
    if not cells:
        return pd.DataFrame(columns=cols)
    c = pd.DataFrame(cells)

    def ctl(col: str) -> pd.Series:
        return 100 * (1 - pd.to_numeric(c[col], errors="coerce"))  # missing stays missing

    out = pd.DataFrame(
        {
            "program": c["program"],
            "disease": c["disease"],
            "trials": c["trials"].astype(int),
            "control": ctl("theta"),
            "lo": ctl("ci_hi"),
            "hi": ctl("ci_lo"),
            "pi_lo": ctl("pi_hi"),
            "pi_hi": ctl("pi_lo"),
            "raw": ctl("raw_theta") if "raw_theta" in c else np.nan,
            "thin": c["thin"].astype(bool),
            "first_year": c.get("first_year"),
            "last_year": c.get("last_year"),
        }
    )
    order = [d["name"] for d in eff.get("diseases", [])]
    order += [d for d in out["disease"].unique() if d not in order]
    out["disease"] = pd.Categorical(out["disease"], categories=order, ordered=True)
    out = out.sort_values(["disease", "control"], ascending=[True, False]).reset_index(drop=True)
    out["disease"] = out["disease"].astype(str)
    return out[cols]


def control_diseases(eff: dict[str, Any]) -> pd.DataFrame:
    """The fitted diseases' mean control over programs with its 95% interval, in the fit's order."""
    cols = ["disease", "trials", "rows", "programs", "control", "lo", "hi"]
    ds = eff.get("diseases", [])
    if not ds:
        return pd.DataFrame(columns=cols)
    d = pd.DataFrame(ds)
    return pd.DataFrame(
        {
            "disease": d["name"],
            "trials": d["trials"].astype(int),
            "rows": d["rows"].astype(int),
            "programs": d["programs"].astype(int),
            "control": 100 * (1 - d["theta"]),
            "lo": 100 * (1 - d["ci_hi"]),
            "hi": 100 * (1 - d["ci_lo"]),
        }
    )[cols]
