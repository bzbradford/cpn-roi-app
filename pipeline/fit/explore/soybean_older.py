"""The 2009–2016 white mold trials (trial-data DI53) in the soybean fit, exploratory: what they add, whether the
response to fungicide has drifted between the eras, and what including them would do to today's predictions.

    uv run python -m pipeline.fit.explore.soybean_older [job ...]   # main loyo-new loyo-all paired

The published soybean fit starts at `soybean.FIRST_YEAR` = 2017. Here the module's `FIRST_YEAR` is patched
(0: every year) in each worker process, so `soybean.fit_rows` applies every other rule unchanged (the
negative-control screen, D14's program classification and minimum); nothing in the module is edited. Every
fit is the published model (`soybean.published_model`: the linear form, θ the pooled ratio of sums, the D21
field SD, D22's groupings, REML). Nothing is published from here. Writes pipeline/build/soybean/older.md
and .json.

**What the older trials add.** Rows, trials and programs by era under the same rules; the old rows left out
and why (no index, rates off label, unrecorded stages, D14's minimum...); which programs D14 and the
`PROGRAM_RULE` would now publish; D22's groupings on each row set.

**Drift between the eras, on the all-years rows** (`time_drift.term_tests`: the fixed term added to the
published design; ML LRT and ΔAIC, leave-trial-out gain with paired SE, REML estimate, CR2 by year and
trial): (a) an era indicator (before 2017) on the intercept, on the disease term, both; (b) a centred
linear year trend (per decade) on each; (c) θ by era for the programs with at least 2 trials with white mold
in each era (same products and timings): the ratio of sums per era, the log ratio old / new with the ratio
estimator's trial-clustered SEs, pooled by inverse variance; and the row-level efficacy trend
(`time_drift.theta_trend`); (d) the yield-loss relation in the raw rows: the through-origin slope of the
observed benefit on the observed disease prevented, (C − T) / 100, by era and by the trial's non-treated DIX
band, trial-clustered (CR1); (e) per era, the non-treated DIX distribution, non-treated yield, mean benefit by
pressure class (trial means), and the pooled θ.

**Prediction across eras** (`validate.predict_heldout`, the leave-one-year-out machinery): the model fitted
on 2009–16 predicting every 2017+ fit row, and the published 2017+ fit predicting the 2009–16 rows; bias by
pressure class, coverage, mean z², summed log predictive density. **Paired leave-one-year-out for today**
(job `paired`): each year from 2017 on held out, predicted (A) from the other 2017+ years and (B) from every
other year (2009–2016 included), the same held-out rows (the parameter file's programs) and sampling
covariance: does adding the old years help or hurt the predictions of recent years? The full validation
(`validate.run_crop`, C1–C5) is also run on both row sets (jobs `loyo-new`, `loyo-all`).

**What the served numbers become**: each priced program's expected net and chance to break even at the
defaults (55 bu/A, $12/bu, $10/A application), for the default class (the mixture over the published
file's moderate-or-high severities, so like for like) and at DIX 32, for: the 2017+ fit; every year; every
year less the industry screens (DI53); every year with an era term on the intercept and slope (evaluated at
the recent era); every year with θ from the 2017+ trials where a program has them. REML, not the posterior
the parameter file carries, so the 2017+ line differs a little from the API's.
"""

from __future__ import annotations

import pipeline.fit  # noqa: F401  (caps BLAS threads before numpy loads)

# isort: split
import copy
import dataclasses
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy import linalg, stats

from pipeline import ingest
from pipeline.fit import prepare, soybean
from pipeline.fit import published as pm
from pipeline.fit.explore import time_drift as td
from pipeline.fit.explore.corn_slopes import _jsonable
from pipeline.fit.prepare import Skip
from pipeline.fit.report import md_table
from pipeline.fit.theta import fit_theta

OUT = ingest.BUILD / "soybean"
SPLIT = 2017  # the first year of the published fit
# DI53's industry or product-screening protocols among the older trials (sponsor codes in WI 15226 and 16230,
# the 2014 Cercobin trials in IL, MI and WI; ADAMA's 2015 Iowa trial and 14208 have no index anyway)
SCREENS = (
    "2015_WI_15226",
    "2016_WI_16230",
    "2014_IL_DeKalb",
    "2014_MI_unknown",
    "2014_WI_14208",
    "2015_IA_ADAMA",
)
JOBS = ("main", "loyo-new", "loyo-all", "paired")


def _params() -> dict:
    from pipeline.fit.soybean import ROOT

    return json.loads((ROOT / "params" / "soybean.json").read_text())


def rows_for(first_year: int) -> pd.DataFrame:
    soybean.FIRST_YEAR = first_year
    return soybean.fit_rows()


def era(rows: pd.DataFrame) -> np.ndarray:
    return np.where(rows["year"].astype(int) < SPLIT, "2009–16", "2017+")


# ── what the older trials add ──


def data_section() -> dict:
    df = ingest.load("soybean")
    export, _ = ingest.read_export(soybean.SYSTEM)
    nc = prepare.crop_negative_controls("soybean", df, export)
    flagged = set(nc.loc[nc["flagged"], "trial_id"])
    ann = soybean.annotate(df, export)
    old = ann[ann["year"].astype(int) < SPLIT]

    def cls(r):
        return Skip(soybean.NEGATIVE_REASON) if r["trial_id"] in flagged else soybean.classify(r)

    kept, left = prepare.assign(old, cls)
    rows_all = rows_for(0)
    fit_old = rows_all[rows_all["year"].astype(int) < SPLIT]
    d14 = kept[~kept.set_index(["trial_id", "trt"]).index.isin(fit_old.set_index(["trial_id", "trt"]).index)]
    left = pd.concat(
        [
            left.reset_index(),
            pd.DataFrame(
                [
                    {
                        "reason": "program under D14's minimum (5 trials, 2 years) over all years",
                        "rows": len(d14),
                        "trials": d14["trial_id"].nunique(),
                        "programs": d14["published"].nunique(),
                    }
                ]
            ),
        ]
    )
    trials_old = old.groupby("trial_id").agg(
        rows=("trt", "size"),
        untreated_dix=("severity_check", "mean"),
        untreated_yield=("yield_check", "mean"),
    )
    trials_old["fit_rows"] = (
        fit_old.groupby("trial_id").size().reindex(trials_old.index).fillna(0).astype(int)
    )
    trials_old["screen"] = trials_old.index.isin(SCREENS)
    trials = export["trials"]
    all_trials = sorted(trials.loc[trials["year"].astype(int) < SPLIT, "trial_id"])
    trials_old = trials_old.reindex(all_trials)
    # programs over every year: D14, PROGRAM_RULE
    soybean.FIRST_YEAR = 0
    k_all, _ = soybean.load_rows()
    k_all = prepare.responses(k_all)
    desc = prepare.describe(k_all, inputs=("severity_check", "yield_check", "disease_diff", "yield_benefit"))
    heavy = soybean.heavy_trials(rows_all)
    soybean.FIRST_YEAR = SPLIT
    k_new, _ = soybean.load_rows()
    desc_new = prepare.describe(prepare.responses(k_new))
    rows_new = soybean.fit_rows()
    heavy_new = soybean.heavy_trials(rows_new)
    published = [p["name"] for p in _params()["programs"]]
    progs = []
    e = pd.Series(era(rows_all), index=rows_all.index)
    for p in desc.index[desc["publish"]]:
        g = rows_all[rows_all["published"] == p]
        progs.append(
            {
                "program": p,
                "trials 2009–16": int(g.loc[e[g.index] == "2009–16", "trial_id"].nunique()),
                "trials 2017+": int(g.loc[e[g.index] == "2017+", "trial_id"].nunique()),
                "heavy trials (all years)": int(heavy.get(p, 0)),
                "heavy trials (2017+)": int(heavy_new.get(p, 0)),
                "D14 (2017+)": bool(desc_new["publish"].get(p, False)),
                "published now": p in published,
                "published with all years": int(heavy.get(p, 0)) >= soybean.PROGRAM_MIN_HEAVY,
            }
        )
    groupings = {
        name: {k: int(pd.Series(v).nunique()) for k, v in prepare.random_groups(r).items()}
        for name, r in (("2017+", rows_new), ("all years", rows_all))
    }
    return {
        "old_ingested_rows": len(old),
        "old_trials_ingested": int(old["trial_id"].nunique()),
        "old_trials_export": len(all_trials),
        "old_left": left,
        "old_trials": trials_old.reset_index(),
        "programs": pd.DataFrame(progs).sort_values(["published now", "trials 2017+"], ascending=False),
        "groupings": groupings,
        "rows": {
            "2017+": {
                "rows": len(rows_new),
                "trials": int(rows_new["trial_id"].nunique()),
                "programs": int(rows_new["published"].nunique()),
            },
            "all years": {
                "rows": len(rows_all),
                "trials": int(rows_all["trial_id"].nunique()),
                "programs": int(rows_all["published"].nunique()),
            },
            "all years, 2017+ part": {
                "rows": int((e == "2017+").sum()),
                "trials": int(rows_all.loc[e == "2017+", "trial_id"].nunique()),
            },
            "all years, 2009–16 part": {
                "rows": int((e == "2009–16").sum()),
                "trials": int(rows_all.loc[e == "2009–16", "trial_id"].nunique()),
                "programs": int(rows_all.loc[e == "2009–16", "published"].nunique()),
            },
        },
    }


# ── fits and served numbers ──


def era_spec(spec: pm.Spec, which: tuple[str, ...] = ("intercept", "slope")) -> pm.Spec:
    """`spec` with an era indicator (before 2017) on the intercept and/or disease term, evaluated at the
    recent era (0) by the API (as nuisance columns)."""
    base = spec.design
    cols = [c for w, c in (("intercept", "era_old"), ("slope", "era_old × disease")) if w in which]

    def design(r: pd.DataFrame) -> pd.DataFrame:
        X = base(r)
        old = (r["year"].astype(int) < SPLIT).to_numpy(float) if "year" in r else np.zeros(len(r))
        if "era_old" in cols:
            X["era_old"] = old
        if "era_old × disease" in cols:
            X["era_old × disease"] = old * X["disease_diff"].to_numpy(float)
        return X

    return dataclasses.replace(spec, design=design, nuisance=[*spec.nuisance, *cols])


def fit_summary(pub: pm.Published) -> dict:
    f = pub.fit
    return {
        "rows": int(f.n),
        "trials": int(pub.rows["trial_id"].nunique()),
        "programs": len(f.programs),
        "beta": {t: float(f.beta[t]) for t in f.fixed},
        "se": {t: float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed},
        "components": {r.component: float(r.sd) for r in f.components.itertuples()},
        "het_b": f.het_b,
        "field_sd": {f"DIX {s}": float(f.field_sd_at(s)) for s in (0, 5, 20, 40)},
        "reml": float(f.reml),
    }


def served(pub: pm.Published, params: dict) -> pd.DataFrame:
    """Per priced program: expected net and chance to break even at the default class (the mixture over the
    parameter file's class severities) and at DIX 32 (module docstring)."""
    inp = params["inputs"]
    revenue = float(inp["yield"]["default"]) * float(inp["price"]["default"])
    appl = float(inp["application_cost"]["default"])
    from cpn_roi.products import default_costs

    product = default_costs(params["programs"])  # the catalog's default prices (D41)
    costs = {
        p["name"]: product[p["name"]] + appl * int(p["applications"])  # type: ignore[operator]
        for p in params["programs"]
        if product[p["name"]] is not None and p["name"] in set(map(str, pub.fit.programs))
    }
    dflt = params["default_pressure_class"]
    pc = next(c for c in params["pressure_classes"] if c["id"] == dflt)
    j = next(i for i, lab in enumerate(pub.classes.labels) if lab.startswith(pc["name"]))
    sev = list(pub.classes.severities)
    sev[j] = list(pc["severities"])
    p2 = copy.copy(pub)
    p2.classes = dataclasses.replace(pub.classes, severities=sev)
    preds = pm.class_predictions(p2, list(costs))
    eco = pm.class_economics(preds, costs, revenue)
    eco = eco[eco["class"] == pub.classes.labels[j]].set_index("program")
    out = []
    for p, c in costs.items():
        pr = pub.predict(p, pd.DataFrame({"severity": [32.0]})).iloc[0]
        sd = float(np.hypot(pr["se"], pr["field_sd"]))
        out.append(
            {
                "program": p,
                "theta": float(pub.theta["severity"][p]),
                "cost": c,
                "class net": float(eco.loc[p, "net"]),
                "class net 95%": (float(eco.loc[p, "net_lo95"]), float(eco.loc[p, "net_hi95"])),
                "class chance": float(eco.loc[p, "p_breakeven"]),
                "DIX 32 benefit": float(pr["benefit"]),
                "DIX 32 net": float(revenue * pr["benefit"] - c),
                "DIX 32 chance": float(stats.norm.sf(c / revenue, pr["benefit"], sd)),
            }
        )
    return pd.DataFrame(out)


def theta_by_era(rows: pd.DataFrame) -> dict:
    """(c): the ratio of sums per program × era, for programs with ≥ 2 trials with white mold in each."""
    r = rows.assign(era=era(rows))
    r = r[r["severity_check"] > 0]
    n = r.groupby(["published", "era"])["trial_id"].nunique().unstack(fill_value=0)
    both = [p for p in n.index if n.loc[p].get("2009–16", 0) >= 2 and n.loc[p].get("2017+", 0) >= 2]
    rb = r[r["published"].isin(both)].assign(pe=lambda d: d["published"] + " | " + d["era"])
    th = fit_theta(rb, program="pe").table
    out = []
    for p in both:
        o, nw = th.loc[f"{p} | 2009–16"], th.loc[f"{p} | 2017+"]
        lr = np.log(o["theta_raw"] / nw["theta_raw"])
        se = np.hypot(o["se_raw"] / o["theta_raw"], nw["se_raw"] / nw["theta_raw"])
        out.append(
            {"program": p, "trials 2009–16": int(o["trials"]), "θ 2009–16": float(o["theta_raw"]),
             "trials 2017+": int(nw["trials"]), "θ 2017+": float(nw["theta_raw"]), "log ratio": float(lr), "se": float(se)}
        )  # fmt: skip
    t = pd.DataFrame(out)

    def pool(ok: pd.DataFrame) -> dict:
        if not len(ok):
            return {}
        w = 1 / ok["se"] ** 2
        m = float((w * ok["log ratio"]).sum() / w.sum())
        q = float((w * (ok["log ratio"] - m) ** 2).sum())
        return {"log_ratio": m, "se": float(1 / np.sqrt(w.sum())), "ratio": float(np.exp(m)), "Q": q, "df": len(ok) - 1,
                "Q_p": float(stats.chi2.sf(q, len(ok) - 1)) if len(ok) > 1 else np.nan, "programs": len(ok)}  # fmt: skip

    ok = t[np.isfinite(t["se"]) & (t["se"] > 0)] if len(t) else t
    pooled = pool(ok)
    # a ratio estimator's clustered SE on 2 trials is unreliable: the same pooled over cells with ≥ 3 each
    pooled3 = pool(ok[(ok["trials 2009–16"] >= 3) & (ok["trials 2017+"] >= 3)]) if len(ok) else {}
    overall = {e: float(g["severity_treated"].sum() / g["severity_check"].sum()) for e, g in r.groupby("era")}
    return {"programs": t, "pooled": pooled, "pooled_min3": pooled3, "overall_raw": overall}


def yield_loss(rows: pd.DataFrame) -> pd.DataFrame:
    """(d): through-origin slope of the observed benefit on the observed disease prevented, CR1 by trial."""
    r = rows.assign(era=era(rows))
    tdix = r.groupby("trial_id")["severity_check"].transform("mean")
    r["band"] = pd.cut(tdix, [-1, 5, 20, 40, 101], labels=["DIX < 5", "5–20", "20–40", "≥ 40"], right=False)
    out = []
    for e in ("2009–16", "2017+", "all"):
        g0 = r if e == "all" else r[r["era"] == e]
        for band in ("all", "≥ 5", "5–20", "20–40", "≥ 40"):
            if band == "all":
                g = g0
            elif band == "≥ 5":
                g = g0[g0["band"] != "DIX < 5"]
            else:
                g = g0[g0["band"] == band]
            g = g[np.isfinite(g["disease_diff"]) & np.isfinite(g["yield_benefit"])]
            if g["trial_id"].nunique() < 2:
                continue
            X = g[["disease_diff"]].to_numpy(float)
            b, V = td.cr1(X, g["yield_benefit"].to_numpy(float), g["trial_id"].to_numpy())
            out.append(
                {"era": e, "trial DIX": band, "trials": int(g["trial_id"].nunique()), "rows": len(g),
                 "mean disease prevented (DIX)": float(100 * g["disease_diff"].mean()),
                 "mean benefit (%)": float(100 * g["yield_benefit"].mean()),
                 "slope": float(b[0]), "se": float(np.sqrt(V[0, 0]))}
            )  # fmt: skip
    return pd.DataFrame(out)


def era_table(rows: pd.DataFrame) -> pd.DataFrame:
    """(e): per era, the trials' non-treated DIX and yield, and mean benefit by class (trial means)."""
    t = (
        rows.assign(era=era(rows))
        .groupby(["era", "trial_id"])
        .agg(dix=("severity_check", "mean"), y=("yield_check", "mean"), b=("yield_benefit", "mean"))
    )
    t = t.reset_index()
    t["class"] = pd.cut(t["dix"], [-1, 5, 20, 1000], labels=soybean.CLASS_LABELS, right=False)
    out = []
    for e, g in t.groupby("era"):
        r = {
            "era": e,
            "trials": len(g),
            "non-treated DIX median": float(g["dix"].median()),
            "DIX IQR": f"{g['dix'].quantile(0.25):.1f}–{g['dix'].quantile(0.75):.1f}",
            "DIX max": float(g["dix"].max()),
            "trials > DIX 40": int((g["dix"] > 40).sum()),
            "non-treated yield median (bu/A)": float(g["y"].median()),
        }
        for lab in soybean.CLASS_LABELS:
            gg = g[g["class"] == lab]
            r[f"{lab.split(' (')[0]}: trials, mean benefit %"] = (
                f"{len(gg)}, {100 * gg['b'].mean():.1f}" if len(gg) else "0"
            )
        out.append(r)
    return pd.DataFrame(out)


def transfer(pub_train: pm.Published, test: pd.DataFrame, subsets: dict[str, list[str] | None]) -> dict:
    """`pub_train` predicting `test` (observed covariates), summarised by class for each program subset."""
    from pipeline import validate

    test = test.reset_index(drop=True)
    S = prepare.benefit_sampling_cov(test, variance="moderated")
    pr, Sigma = validate.predict_heldout(pub_train, test, S.dense())
    out = {"basis": pr["basis"].value_counts().to_dict()}
    for name, progs in subsets.items():
        sel = np.ones(len(test), bool) if progs is None else test["published"].isin(progs).to_numpy()
        if not sel.any():
            continue
        t, _ = td.summarize(
            test[sel],
            pr[sel].reset_index(drop=True),
            Sigma[np.ix_(sel, sel)],
            soybean.CLASS_CUTS,
            soybean.CLASS_LABELS,
        )
        out[name] = t
    return out


def job_main() -> dict:
    from pipeline import validate

    t0 = time.time()
    params = _params()
    published = [p["name"] for p in params["programs"]]
    res: dict = {"generated": time.strftime("%Y-%m-%d %H:%M")}
    res["data"] = data_section()
    rows_new = rows_for(SPLIT)
    rows_all = rows_for(0)
    rows_old = rows_all[rows_all["year"].astype(int) < SPLIT].reset_index(drop=True)
    fj = json.loads((soybean.ROOT / "pipeline" / "build" / "soybean" / "fit.json").read_text())
    form = soybean.response.form_from_spec(fj["model"]["form"]["spec"])
    spec = soybean.spec(form)
    fits: dict[str, pm.Published] = {}
    fits["2017+ (published rows)"] = pm.fit(spec, rows_new)
    fits["all years"] = pm.fit(spec, rows_all)
    no_scr = rows_all[~rows_all["trial_id"].isin(SCREENS)].reset_index(drop=True)
    fits["all years less the industry screens"] = pm.fit(spec, no_scr)
    fits["all years + era (intercept and slope)"] = pm.fit(era_spec(spec), rows_all)
    fits["all years + era (intercept)"] = pm.fit(era_spec(spec, ("intercept",)), rows_all)
    # θ from the 2017+ trials where a program has them, else from its older ones
    new_progs = set(rows_new["published"]) | set(rows_all.loc[era(rows_all) == "2017+", "published"])
    th_rows = rows_all[(era(rows_all) == "2017+") | ~rows_all["published"].isin(new_progs)]
    fits["all years, θ from 2017+ where available"] = pm.fit(spec, rows_all, theta_rows=th_rows)
    fits["2009–16 only"] = pm.fit(spec, rows_old, gradients=False)
    res["fits"] = {k: fit_summary(v) for k, v in fits.items()}
    res["served"] = {k: served(v, params) for k, v in fits.items() if k != "2009–16 only"}
    # θ per published program, per fit
    res["theta"] = pd.DataFrame(
        {k: v.theta["severity"].reindex(published) for k, v in fits.items()}
    ).reset_index(names="program")
    # drift tests on the all-years rows
    pa = fits["all years"]
    old = (pa.rows["year"].astype(int) < SPLIT).to_numpy(float)
    x = pa.spec.design(pa.rows)["disease_diff"].to_numpy(float)
    terms = {
        "(a) era (intercept)": {"era_old": old},
        "(a) era (disease term)": {"era_old × disease": old * x},
        "(a) era (both)": {"era_old": old, "era_old × disease": old * x},
    }
    trend, centre = td.trend_terms(pa)
    terms |= {f"(b) {k}": v for k, v in trend.items()}
    with validate.frozen_trend(prepare.moderation(rows_all, scale="unit").trend is not None):
        res["drift_tests"] = td.term_tests(pa, terms)
        # the era slope without the trials above DIX 40 (the input cap, D15), and without the industry screens
        tdix = rows_all.groupby("trial_id")["severity_check"].transform("mean")
        for name, sub in (
            ("trials at DIX 40 or less", rows_all[tdix <= 40]),
            ("less the industry screens", no_scr),
        ):
            ps = pm.fit(spec, sub.reset_index(drop=True), gradients=False)
            o = (ps.rows["year"].astype(int) < SPLIT).to_numpy(float)
            xx = ps.spec.design(ps.rows)["disease_diff"].to_numpy(float)
            res["drift_tests"] += [
                {
                    **t,
                    "test": f"(a2) {t['test']}, {name} ({len(ps.rows)} rows, {ps.rows['trial_id'].nunique()} trials)",
                }
                for t in td.term_tests(ps, {"era (disease term)": {"era_old × disease": o * xx}})
            ]
    res["centre_year"] = centre
    obs_all = pm.observed_rows(pa.rows)
    res["theta_by_era"] = theta_by_era(obs_all)
    res["theta_trend"] = td.theta_trend(obs_all, "soybean")
    res["yield_loss"] = yield_loss(obs_all)
    res["era_table"] = era_table(obs_all)
    # across eras
    both = sorted(set(rows_old["published"]) & set(rows_new["published"]))
    res["transfer_old_to_new"] = transfer(
        fits["2009–16 only"], rows_new, {"every 2017+ fit row": None, "the parameter file's programs": published, "programs in both eras": both}
    )  # fmt: skip
    res["transfer_new_to_old"] = transfer(
        fits["2017+ (published rows)"], rows_old, {"every 2009–16 fit row": None, "programs in both eras": both}
    )  # fmt: skip
    res["both_era_programs"] = both
    res["seconds"] = time.time() - t0
    return res


def job_loyo(first_year: int) -> dict:
    from pipeline import validate

    t0 = time.time()
    soybean.FIRST_YEAR = first_year
    r = validate.run_crop("soybean")
    keep = (
        "judgement",
        "point_by_class",
        "point_by_year",
        "spread_all",
        "spread_by_class",
        "brier_all",
        "year_test",
        "held_out_years",
    )
    return {k: r[k] for k in keep if k in r} | {"seconds": time.time() - t0}


def job_paired() -> dict:
    """Each year from 2017 held out, predicted from (A) the other 2017+ years, (B) every other year."""
    from pipeline import validate

    t0 = time.time()
    params = _params()
    published = [p["name"] for p in params["programs"]]
    rows_new = rows_for(SPLIT).reset_index(drop=True)
    rows_all = rows_for(0).reset_index(drop=True)
    tr_a = prepare.moderation(rows_new, scale="unit").trend is not None
    tr_b = prepare.moderation(rows_all, scale="unit").trend is not None
    S_new = prepare.benefit_sampling_cov(rows_new, variance="moderated", trend=tr_a)
    tests, preds, sigmas = [], {"A": [], "B": []}, {"A": [], "B": []}
    for y in sorted(rows_new["year"].astype(int).unique()):
        te = (rows_new["year"].astype(int) == y).to_numpy() & rows_new["published"].isin(published).to_numpy()
        if not te.any():
            continue
        test = rows_new[te].reset_index(drop=True)
        V0 = S_new.subset(te).dense()
        for k, rows, flag in (("A", rows_new, tr_a), ("B", rows_all, tr_b)):
            with validate.frozen_trend(flag):
                pub = soybean.published_model(
                    rows[rows["year"].astype(int) != y].reset_index(drop=True), gradients=False
                )
            pr, Sig = validate.predict_heldout(pub, test, V0)
            preds[k].append(pr)
            sigmas[k].append(Sig)
        tests.append(test)
    test = pd.concat(tests, ignore_index=True)
    out = {}
    per_trial = {}
    for k in ("A", "B"):
        pr = pd.concat(preds[k], ignore_index=True)
        Sig = linalg.block_diag(*sigmas[k])
        t, d = td.summarize(test, pr, Sig, soybean.CLASS_CUTS, soybean.CLASS_LABELS)
        out[k] = t
        per_trial[k] = d.groupby("trial_id")["ls"].sum()
        out[f"{k}_by_year"] = (
            d.groupby("year").apply(lambda g: pd.Series({"rows": len(g), "observed": g["yield_benefit"].mean(), "predicted": g["pred"].mean(), "bias": g["resid"].mean()}), include_groups=False).reset_index()
        )  # fmt: skip
    diff = (per_trial["B"] - per_trial["A"]).dropna()
    out["log_score_gain_B_minus_A"] = {
        "gain": float(diff.sum()), "se": float(np.sqrt(len(diff)) * diff.std(ddof=1)), "trials": len(diff),
    }  # fmt: skip
    out["seconds"] = time.time() - t0
    return out


def run_job(name: str) -> tuple[str, dict]:
    if name == "main":
        return name, job_main()
    if name == "loyo-new":
        return name, job_loyo(SPLIT)
    if name == "loyo-all":
        return name, job_loyo(0)
    if name == "paired":
        return name, job_paired()
    raise ValueError(name)


# ── output ──


def _money(x) -> str:
    return f"{x:+.2f}"


def served_table(served: dict, at: str = "class") -> pd.DataFrame:
    served = {k: pd.DataFrame(v) for k, v in served.items()}
    progs = list(next(iter(served.values()))["program"])
    out = []
    for p in progs:
        r = {"program": p}
        for k, t in served.items():
            row = t.set_index("program").loc[p] if p in set(t["program"]) else None
            if row is None:
                r[k] = ""
                continue
            r[k] = (
                f"{_money(row['class net'])} ({row['class chance']:.2f})"
                if at == "class"
                else f"{_money(row['DIX 32 net'])} ({row['DIX 32 chance']:.2f})"
            )
        out.append(r)
    return pd.DataFrame(out)


def markdown(res: dict) -> str:
    m = res["main"]
    D = m["data"]
    L = [
        "# Soybean: the 2009–2016 white mold trials in the fit (exploratory)",
        "",
        f"Generated {m['generated']}; module docstring: `pipeline/fit/explore/soybean_older.py`. REML fits of the published model.",
        "",
        "## What the older trials add",
        "",
        f"The export has {D['old_trials_export']} trials from 2009–2016 ({D['old_trials_ingested']} with ingested rows, "
        f"{D['old_ingested_rows']} rows).",
        "",
        md_table(pd.DataFrame(D["rows"]).T.reset_index(names="row set").fillna("")),
        "",
        "Older rows left out, by reason (the same rules as the published fit):",
        "",
        md_table(pd.DataFrame(D["old_left"])),
        "",
        "Older trials (screen: DI53's industry or product-screening protocols):",
        "",
        md_table(pd.DataFrame(D["old_trials"]).round(1)),
        "",
        "D22's groupings (levels): "
        + "; ".join(
            f"{k}: " + ", ".join(f"{g} {n}" for g, n in v.items()) for k, v in D["groupings"].items()
        ),
        "",
        "Programs that pass D14's minimum over all years (heavy: trials at non-treated DIX ≥ 20; `PROGRAM_RULE` needs 5):",
        "",
        md_table(pd.DataFrame(D["programs"])),
        "",
        "## Fits",
        "",
    ]
    rows = []
    for k, f in m["fits"].items():
        comps = ", ".join(f"{c.split(' (')[0]} {100 * v:.1f}" for c, v in f["components"].items())
        rows.append(
            {
                "fit": k,
                "rows / trials / programs": f"{f['rows']} / {f['trials']} / {f['programs']}",
                "intercept": f"{f['beta']['intercept']:+.4f} ± {f['se']['intercept']:.4f}",
                "disease slope β₁": f"{f['beta']['disease_diff']:.3f} ± {f['se']['disease_diff']:.3f}",
                "era terms": ", ".join(f"{t} {f['beta'][t]:+.3f} ± {f['se'][t]:.3f}" for t in f["beta"] if t.startswith("era")),
                "het b": f"{f['het_b']:.2f}" if f["het_b"] is not None else "",
                "field SD at DIX 0 / 20 / 40": " / ".join(f"{100 * f['field_sd'][s]:.1f}" for s in ("DIX 0", "DIX 20", "DIX 40")),
                "SDs (points)": comps,
            }
        )  # fmt: skip
    L += [md_table(pd.DataFrame(rows)), ""]
    L += ["θ per published program, by fit:", "", md_table(pd.DataFrame(m["theta"]).round(3)), ""]
    L += [
        "## Drift between the eras (all-years rows; year random)",
        "",
        md_table(td.tests_table(m["drift_tests"])),
        "",
    ]
    L += [f"Year trend centred at {m['centre_year']:.1f}, per decade.", ""]
    tb = m["theta_by_era"]
    L += ["### (c) θ by era, programs with ≥ 2 trials with white mold in each era", ""]
    if len(tb["programs"]):
        L += [md_table(pd.DataFrame(tb["programs"]).round(3)), ""]
    if tb["pooled"]:
        p = tb["pooled"]
        L += [
            f"Pooled log(θ 2009–16 / θ 2017+) = {p['log_ratio']:+.3f} ± {p['se']:.3f} (ratio {p['ratio']:.2f}); heterogeneity Q {p['Q']:.1f} on {p['df']} df (p {p['Q_p']:.2f}).",
            "",
        ]
        if tb.get("pooled_min3"):
            p = tb["pooled_min3"]
            L += [
                f"Over the {p['programs']} programs with ≥ 3 trials in each era: {p['log_ratio']:+.3f} ± {p['se']:.3f} (ratio {p['ratio']:.2f}); Q {p['Q']:.1f} on {p['df']} df (p {p['Q_p']:.2f}).",
                "",
            ]
    L += [
        "Overall ratio of sums (every program) by era: "
        + ", ".join(f"{k} {v:.3f}" for k, v in tb["overall_raw"].items()),
        "",
    ]
    tt = m["theta_trend"]
    if "pooled" in tt:
        L += [
            f"Row-level efficacy trend over all years: {tt['pooled']['trend_per_year']:+.4f} per year in log θ (SE {tt['pooled']['se_trial']:.4f} by trial, {tt['pooled']['se_year']:.4f} by year).",
            "",
        ]
    if len(tt["programs"]):
        pt = pd.DataFrame(tt["programs"])
        pt["trend / year ± SE"] = [
            f"{a:+.3f} ± {b:.3f}" for a, b in zip(pt["trend_per_year"], pt["se"], strict=True)
        ]
        L += [md_table(pt.drop(columns=["trend_per_year", "se"]).round(3)), ""]
    yl = pd.DataFrame(m["yield_loss"])
    yl["slope ± SE"] = [f"{a:.3f} ± {b:.3f}" for a, b in zip(yl["slope"], yl["se"], strict=True)]
    L += [
        "### (d) The yield-loss relation in the raw rows",
        "",
        "Through-origin slope of the observed benefit on the observed disease prevented ((C − T) / 100), by era and trial DIX band (β₁'s units):",
        "",
        md_table(yl.drop(columns=["slope", "se"]).round(2)),
        "",
        "### (e) Per era",
        "",
        md_table(pd.DataFrame(m["era_table"]).round(1)),
        "",
        "## Prediction across eras",
        "",
    ]
    for key, title in (
        ("transfer_old_to_new", "Fitted on 2009–16, predicting 2017+"),
        ("transfer_new_to_old", "The 2017+ fit predicting 2009–16"),
    ):
        t = m[key]
        L += [f"**{title}** (basis: {t['basis']}):", ""]
        for name, tab in t.items():
            if name == "basis":
                continue
            L += [f"*{name}*", "", md_table(td.pct_table(pd.DataFrame(tab))), ""]
    L += [f"Programs in both eras: {', '.join(m['both_era_programs'])}.", ""]
    if "paired" in res:
        P = res["paired"]
        g = P["log_score_gain_B_minus_A"]
        L += [
            "## Paired leave-one-year-out for the 2017+ years",
            "",
            "Each year from 2017 held out; the parameter file's programs predicted (A) from the other 2017+ years, (B) from every other year.",
            "",
            "**A: training on 2017+ only**",
            "",
            md_table(td.pct_table(pd.DataFrame(P["A"]))),
            "",
            "**B: training on every year (2009–16 included)**",
            "",
            md_table(td.pct_table(pd.DataFrame(P["B"]))),
            "",
            f"Summed log predictive density, B − A: {g['gain']:+.1f} ± {g['se']:.1f} (paired over {g['trials']} trials; positive: the older years help).",
            "",
            "By held-out year (points of benefit):",
            "",
            md_table(
                pd.DataFrame(P["A_by_year"]).merge(pd.DataFrame(P["B_by_year"]), on=["year", "rows", "observed"], suffixes=(" A", " B")).assign(
                    **{c: lambda d, c=c: (100 * d[c]).round(2) for c in ("observed", "predicted A", "bias A", "predicted B", "bias B")}
                )
            ),
            "",
        ]  # fmt: skip
    for k, title in (("loyo-new", "2017+ rows"), ("loyo-all", "all years")):
        if k in res:
            v = res[k]
            j = v["judgement"]
            L += [
                f"**Full leave-one-year-out validation, {title}:** verdict {j['verdict']}"
                + (f" (failed {', '.join(j['failed'])})" if j["failed"] else "")
                + f"; cover 95/80 {v['spread_all'][0]['cover95']:.3f} / {v['spread_all'][0]['cover80']:.3f}; year test p {v['year_test']['p']:.2f}.",
                "",
                md_table(
                    td.pct_table(
                        pd.DataFrame(v["point_by_class"]).drop(
                            columns=["rows_mean_basis", "rmse"], errors="ignore"
                        )
                    )
                ),
                "",
            ]
    L += [
        "## What the served numbers become",
        "",
        "Net $/acre (chance to break even), 55 bu/A, $12/bu, $10/A application; the default class is the mixture over the published file's moderate-or-high severities (like for like).",
        "",
        "Default class (mixture):",
        "",
        md_table(served_table(m["served"], "class")),
        "",
        "At DIX 32:",
        "",
        md_table(served_table(m["served"], "point")),
        "",
        "θ beside each (the program's θ in that fit) is in the θ table above.",
        "",
    ]
    return "\n".join(L)


def main(argv: list[str]) -> None:
    names = argv or list(JOBS)
    with ProcessPoolExecutor(max_workers=min(len(names), 4)) as ex:
        res = dict(ex.map(run_job, names))
    prev = OUT / "older.json"
    if argv and prev.exists():  # a partial run keeps the other jobs' results
        old = json.loads(prev.read_text())
        res = {**{k: v for k, v in old.items() if k not in res}, **_strip(res)}
    (OUT / "older.json").write_text(json.dumps(_jsonable(_strip(res)), indent=1, default=str))
    (OUT / "older.md").write_text(markdown(json.loads((OUT / "older.json").read_text())))
    for k, v in res.items():
        print(k, f"{v.get('seconds', 0):.0f} s")
    print(OUT / "older.md")


def _strip(o):
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, list | tuple):
        return [_strip(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return _strip(o.to_dict("records"))
    if isinstance(o, pd.Series):
        return _strip(o.to_dict())
    return o


if __name__ == "__main__":
    main(sys.argv[1:])
