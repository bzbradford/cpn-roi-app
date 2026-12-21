"""Time drift in every crop's published model, exploratory: has the response to fungicide, or the products'
disease control, moved over the years in a way that would bias today's predictions?

    uv run python -m pipeline.fit.explore.time_drift [crop ...]   # corn soybean alfalfa soybean-foliar

The models are trained on trials spanning years (corn 2019–2025, soybean 2017–2024 as published, alfalfa
2013–2020, soybean foliar 2022–2026). Newer cultivars, active ingredients, fungicide resistance or rating
practice could make the older trials say something different from what a field sees today. Three
diagnostics per crop (D28: diagnostics, not gates; nothing here is published):

1. **A centred linear year trend** added to the published model as a fixed term (year still a random effect
   wherever D22 keeps it, so the trend is tested against the years' own scatter): on the intercept
   (yc = (year − the rows' mean year) / 10, per decade), on the disease term (yc × the published disease
   column), and both. Each scored as `response.moderator_test` scores a moderator: the ML likelihood-ratio
   test and ΔAIC, the leave-trial-out log-score gain with its paired SE (`response.loto`, variance
   components fixed), the REML estimate ± SE, and the CR2 cluster-robust SE by year and by trial on the
   variant's own V (`explore/robust.py`; few years means few df). D17's bar for adopting a fixed term:
   LOTO gain ≥ 2 paired SE and ΔAIC ≤ −4.
2. **Disease control over time.** Per row, log((T + c) / (C + c)) on the rows whose non-treated severity is
   at least `THETA_MIN` (c the crop's `THETA_OFFSET`: the ratings' resolution); per program spanning at
   least 4 years (and 5 trials), OLS on the centred year with a trial-clustered (CR1) SE; pooled over
   programs, OLS with program fixed effects and one common year slope, clustered by trial (and by year,
   few clusters). A negative slope: control improving; positive: eroding (resistance, or rating drift).
   The fitted θ are pooled ratios of sums (soybean, alfalfa) or the efficacy fit's (corn); this is a
   row-level check of the same quantity, not the model's θ.
3. **Recent years.** The published model refitted on every year but the latest two, predicting the latest
   two (`validate.predict_heldout`: BLUPs or the mean for a program not in training, θ from training, the
   field and sampling variance, every rule frozen as `validate.setup` freezes it): bias by pressure class
   and by year (obs − pred, trial-clustered SE), 95% coverage, mean z². Beside it the leave-one-year-out
   validation's per-year bias for the same years (`build/<crop>/validation.json`, where it exists).

Soybean foliar has no published model: its linear form (`explore/soybean_foliar.py` (ii): b0 + b1 ·
(1 − θ_p) · S / 100, S the main disease's non-treated severity, the D21 field SD, program deviations on both
terms) is built as a `published.Spec` here, on the rated rows of the programs that pass D14's minimum.

Writes pipeline/build/<crop>/time_drift.md and .json per crop.
"""

from __future__ import annotations

import pipeline.fit  # noqa: F401  (caps BLAS threads before numpy loads)

# isort: split
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy import stats

from pipeline import ingest
from pipeline.fit import prepare, response, yield_model
from pipeline.fit import published as pm
from pipeline.fit.explore import robust
from pipeline.fit.explore.corn_slopes import _jsonable
from pipeline.fit.meta import fit_meta
from pipeline.fit.report import md_table
from pipeline.fit.theta import fit_theta

CROPS = ("corn", "soybean", "alfalfa", "soybean-foliar")
THETA_MIN = {"corn": 2.0, "soybean": 5.0, "alfalfa": 2.0, "soybean-foliar": 1.0}  # non-treated severity
THETA_OFFSET = {"corn": 0.1, "soybean": 1.0, "alfalfa": 0.5, "soybean-foliar": 0.1}
MIN_YEARS, MIN_TRIALS = 4, 5  # a program's θ trend is reported when it spans this many years and trials
RECENT = 2  # the latest years predicted from the earlier ones
TIE_SE, AIC_MARGIN = response.TIE_SE, response.AIC_MARGIN


# ── fitting a published model with extra fixed columns ──


def fit_design(pub: pm.Published, X: pd.DataFrame, method: str = "REML"):
    """`published._fit` on `pub`'s rows (at the API's covariates) with design `X` (`method`: REML or ML)."""
    rows = pub.rows
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    labels = prepare.random_groups(rows, drop=False)
    slopes = {pm.slope_name(g, c): (labels[g], c) for g, c in pub.spec.slopes}
    return fit_meta(
        X, rows["yield_benefit"], rows["published"], list(pub.spec.random), S, prepare.random_groups(rows),
        cov="diagonal", slopes=slopes, method=method,
    )  # fmt: skip


def disease_term(pub: pm.Published) -> str:
    return next(c for c in pub.fit.random if c != "intercept")


def term_tests(pub: pm.Published, terms: dict[str, dict[str, np.ndarray]]) -> list[dict]:
    """Each {name: {column: values}} added to `pub`'s design: LRT and ΔAIC (ML), LOTO gain (paired SE),
    REML estimates, CR2 by year and trial for the added columns (module docstring, 1)."""
    X0 = pub.spec.design(pub.rows).reindex(columns=list(pub.fit.fixed))
    base_ml = fit_design(pub, X0, "ML")
    base_lo = response.loto(pub.fit)
    clusters = robust._clusters(pub.rows)
    out = []
    for name, cols in terms.items():
        X = X0.assign(**cols)
        reml = fit_design(pub, X)
        ml = fit_design(pub, X, "ML")
        lo = response.loto(reml)
        gain, gain_se, unscored = lo.diff(base_lo)
        lr = base_ml.reml - ml.reml
        V = reml.marginal_cov()
        est = {}
        for c in cols:
            i = list(reml.fixed).index(c)
            b, se = float(reml.beta[c]), float(np.sqrt(reml.cov_beta.loc[c, c]))
            e = {"estimate": b, "se": se, "z": b / se}
            for cl in ("year", "trial"):
                if cl not in clusters or len(set(clusters[cl])) < 3:
                    continue
                rb = robust.cr2(reml.X, reml.y, V, clusters[cl])
                a = np.eye(len(reml.fixed))[i]
                rse = float(np.sqrt(rb.cov_cr2[i, i]))
                df = float(rb.df(a))
                e[f"cr2_{cl}_se"] = rse
                e[f"cr2_{cl}_df"] = df
                e[f"cr2_{cl}_p"] = float(2 * stats.t.sf(abs(b) / rse, max(df, 1.0)))
            est[c] = e
        out.append(
            {
                "test": name,
                "terms": len(cols),
                "lr": float(lr),
                "p": float(stats.chi2.sf(max(lr, 0.0), len(cols))),
                "d_aic": float(ml.aic - base_ml.aic),
                "loto_gain": gain,
                "loto_gain_se": gain_se,
                "loto_unscored": unscored,
                "passes_d17": bool(gain >= TIE_SE * gain_se and ml.aic - base_ml.aic <= -AIC_MARGIN),
                "estimates": est,
                "beta": {t: float(reml.beta[t]) for t in reml.fixed},
                "beta_se": {t: float(np.sqrt(reml.cov_beta.loc[t, t])) for t in reml.fixed},
                "field_sd": float(reml.field_sd),
                "base_field_sd": float(pub.fit.field_sd),
            }
        )
    return out


def trend_terms(pub: pm.Published, centre: float | None = None) -> tuple[dict, float]:
    """The year-trend columns (per decade, centred at `centre`, default the rows' mean year)."""
    year = pub.rows["year"].to_numpy(float)
    c = float(year.mean()) if centre is None else centre
    yc = (year - c) / 10.0
    x = pub.spec.design(pub.rows)[disease_term(pub)].to_numpy(float)
    return {
        "year trend (intercept)": {"year_c": yc},
        "year trend (disease term)": {"year_c × disease": yc * x},
        "year trend (both)": {"year_c": yc, "year_c × disease": yc * x},
    }, c


# ── disease control over time ──


def cr1(X: np.ndarray, y: np.ndarray, cluster: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """OLS β and its CR1 cluster-robust covariance."""
    XtX_inv = np.linalg.pinv(X.T @ X)
    b = XtX_inv @ X.T @ y
    e = y - X @ b
    cl = pd.factorize(np.asarray(cluster))[0]
    k = cl.max() + 1
    meat = np.zeros((X.shape[1], X.shape[1]))
    for g in range(k):
        s = X[cl == g].T @ e[cl == g]
        meat += np.outer(s, s)
    n, p = X.shape
    adj = k / (k - 1) * (n - 1) / (n - p) if k > 1 and n > p else np.nan
    return b, adj * XtX_inv @ meat @ XtX_inv


def theta_trend(rows: pd.DataFrame, crop: str) -> dict:
    """Module docstring, 2. `rows` at observed severities (`*_obs` restored)."""
    c = THETA_OFFSET[crop]
    r = rows[(rows["severity_check"] >= THETA_MIN[crop]) & rows["severity_treated"].notna()].copy()
    r["lt"] = np.log((r["severity_treated"] + c) / (r["severity_check"] + c))
    r["yc"] = r["year"].astype(float) - r["year"].astype(float).mean()
    progs = []
    for p, g in r.groupby("published"):
        if g["year"].nunique() < MIN_YEARS or g["trial_id"].nunique() < MIN_TRIALS:
            continue
        X = np.column_stack([np.ones(len(g)), g["yc"]])
        b, V = cr1(X, g["lt"].to_numpy(), g["trial_id"].to_numpy())
        progs.append(
            {
                "program": p,
                "years": f"{int(g['year'].min())}–{int(g['year'].max())} ({g['year'].nunique()})",
                "trials": int(g["trial_id"].nunique()),
                "rows": len(g),
                "theta_raw": float(g["severity_treated"].sum() / g["severity_check"].sum()),
                "trend_per_year": float(b[1]),
                "se": float(np.sqrt(V[1, 1])),
            }
        )
    progs = pd.DataFrame(progs)
    out = {"rows": len(r), "trials": int(r["trial_id"].nunique()), "programs": progs}
    if r["published"].nunique() >= 1 and len(r) > 10:
        D = pd.get_dummies(r["published"], dtype=float).to_numpy()
        X = np.column_stack([D, r["yc"].to_numpy()])
        y = r["lt"].to_numpy()
        b, Vt = cr1(X, y, r["trial_id"].to_numpy())
        _, Vy = cr1(X, y, r["year"].to_numpy())
        out["pooled"] = {
            "trend_per_year": float(b[-1]),
            "se_trial": float(np.sqrt(Vt[-1, -1])),
            "se_year": float(np.sqrt(Vy[-1, -1])),
            "years": int(r["year"].nunique()),
        }
    return out


# ── predicting held-out rows ──


def summarize(
    test: pd.DataFrame, pr: pd.DataFrame, Sigma: np.ndarray, cuts, labels, by=("trial_id",)
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per pressure class and overall: rows, trials, observed and predicted means, bias with its
    trial-clustered SE, 95% and 80% coverage, mean z², and the joint log predictive density summed over
    trials (each trial's rows a block of `Sigma`); and the rows with pred, sd, resid, z and class."""
    from pipeline import validate

    d = test.reset_index(drop=True).copy()
    d["pred"] = pr["pred"].to_numpy()
    d["sd"] = np.sqrt(np.diag(Sigma))
    d["resid"] = d["yield_benefit"] - d["pred"]
    d["z"] = d["resid"] / d["sd"]
    d["class"] = validate.env_class(d, by, cuts)
    ls = np.zeros(len(d))
    for idx in d.groupby("trial_id").indices.values():
        S = Sigma[np.ix_(idx, idx)]
        ls[idx[0]] = stats.multivariate_normal(mean=np.zeros(len(idx)), cov=S, allow_singular=True).logpdf(
            d["resid"].to_numpy()[idx]
        )
    d["ls"] = ls
    out = []
    groups = [("all", np.ones(len(d), bool))] + [
        (lab, (d["class"] == j).to_numpy()) for j, lab in enumerate(labels)
    ]
    for lab, sel in groups:
        g = d[sel]
        if not len(g):
            continue
        m, se, _ = validate.clustered_mean(g["resid"].to_numpy(), g["trial_id"].to_numpy())
        out.append(
            {
                "class": lab,
                "rows": len(g),
                "trials": int(g["trial_id"].nunique()),
                "observed": float(g["yield_benefit"].mean()),
                "predicted": float(g["pred"].mean()),
                "bias": m,
                "bias_se": se,
                "cover95": float((g["z"].abs() < 1.959964).mean()),
                "cover80": float((g["z"].abs() < 1.281552).mean()),
                "z2": float((g["z"] ** 2).mean()),
                "log_score": float(g["ls"].sum()),
            }
        )
    return pd.DataFrame(out), d


def recent_check(st, rows: pd.DataFrame) -> dict:
    """Module docstring, 3: the latest `RECENT` years from the earlier ones."""
    from pipeline import validate

    years = sorted(rows["year"].astype(int).unique())
    latest = years[-RECENT:]
    tr = ~rows["year"].astype(int).isin(latest).to_numpy()
    te = (~tr) & rows["published"].isin(st.published).to_numpy()
    S_all = prepare.benefit_sampling_cov(rows, variance="moderated", trend=st.trend)
    with validate.frozen_trend(st.trend):
        th = None if st.theta_rows is None else st.theta_rows[~st.theta_rows["year"].astype(int).isin(latest)]
        pub = st.model(rows[tr].reset_index(drop=True), th)
    test = rows[te].reset_index(drop=True)
    ok = np.isfinite(test["yield_benefit"].to_numpy(float))
    pr, Sigma = validate.predict_heldout(pub, test, S_all.subset(te).dense())
    test, pr, Sigma = test[ok].reset_index(drop=True), pr[ok].reset_index(drop=True), Sigma[np.ix_(ok, ok)]
    by_class, d = summarize(test, pr, Sigma, st.cuts, st.labels, st.by)
    by_year = []
    for y, g in d.groupby("year"):
        m, se, _ = validate.clustered_mean(g["resid"].to_numpy(), g["trial_id"].to_numpy())
        by_year.append(
            {"year": int(y), "rows": len(g), "trials": int(g["trial_id"].nunique()), "observed": float(g["yield_benefit"].mean()),
             "predicted": float(g["pred"].mean()), "bias": m, "bias_se": se, "cover95": float((g["z"].abs() < 1.959964).mean())}
        )  # fmt: skip
    return {
        "train_years": [int(y) for y in years if y not in latest],
        "test_years": [int(y) for y in latest],
        "by_class": by_class,
        "by_year": pd.DataFrame(by_year),
        "basis": pr["basis"].value_counts().to_dict(),
    }


def loyo_years(crop: str, years: list[int]) -> pd.DataFrame | None:
    p = ingest.BUILD / crop / "validation.json"
    if not p.exists():
        return None
    v = json.loads(p.read_text())
    t = pd.DataFrame(v["point_by_year"])
    t = t[t["group"].isin(years)]
    z = dict(zip(v["held_out_years"], v["year_test"]["z"], strict=False)) if "held_out_years" in v else {}
    t = t.assign(year_z=t["group"].map(z))
    return t[["group", "rows", "trials", "observed", "predicted", "bias", "bias_se", "year_z"]].rename(
        columns={"group": "year"}
    )


# ── soybean foliar as a Spec ──


def soybean_foliar_setup():
    """A `validate.Setup`-like object for soybean foliar's linear form (module docstring)."""
    from types import SimpleNamespace

    from pipeline.fit.explore import soybean_foliar as sf

    all_rows, _, nc = sf.build_rows()
    flagged = set(nc.loc[nc["flagged"], "trial_id"]) if len(nc) else set()
    rows = all_rows[~all_rows["trial_id"].isin(flagged)]
    d = prepare.describe(rows)
    rows = rows[rows["published"].isin(list(d.index[d["publish"]]))]
    rows = rows[rows["severity_check"].notna() & rows["severity_treated"].notna()].reset_index(drop=True)
    form = response.linear_form()
    spec = pm.Spec(
        "soybean-foliar", lambda r: {"severity": fit_theta(r, program="published")}, yield_model.api_covariates,
        form.columns, yield_model.api_frame, ["intercept", "disease_diff"], ["intercept", "disease_diff"],
        sf.CUTS, sf.LABELS,
    )  # fmt: skip

    def model(r, _t):
        return pm.fit(spec, r, gradients=False)

    return SimpleNamespace(
        crop="soybean-foliar", rows=rows, theta_rows=None, model=model,
        published=sorted(rows["published"].unique()), by=("trial_id",), cuts=list(sf.CUTS),
        labels=list(sf.LABELS), trend=prepare.moderation(rows, scale="unit").trend is not None,
    )  # fmt: skip


def setup(crop: str):
    from pipeline import validate

    return soybean_foliar_setup() if crop == "soybean-foliar" else validate.setup(crop)


# ── one crop ──


def run_crop(crop: str) -> dict:
    from pipeline import validate

    t0 = time.time()
    st = setup(crop)
    rows = st.rows
    with validate.frozen_trend(st.trend):
        pub = st.model(rows, st.theta_rows)
        terms, centre = trend_terms(pub)
        tests = term_tests(pub, terms)
    obs = pm.observed_rows(pub.rows)
    res = {
        "crop": crop,
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "rows": len(pub.rows),
        "trials": int(pub.rows["trial_id"].nunique()),
        "years": sorted(int(y) for y in pub.rows["year"].unique()),
        "groupings": {k: int(pd.Series(v).nunique()) for k, v in prepare.random_groups(pub.rows).items()},
        "fixed": list(pub.fit.fixed),
        "beta": {t: float(pub.fit.beta[t]) for t in pub.fit.fixed},
        "beta_se": {t: float(np.sqrt(pub.fit.cov_beta.loc[t, t])) for t in pub.fit.fixed},
        "disease_term": disease_term(pub),
        "centre_year": centre,
        "tests": tests,
        "theta_trend": theta_trend(obs, crop),
        "raw_by_year": raw_by_year(obs, st),
    }
    res["recent"] = recent_check(st, rows)
    res["loyo_recent"] = loyo_years(crop, res["recent"]["test_years"])
    res["seconds"] = time.time() - t0
    return res


def raw_by_year(rows: pd.DataFrame, st) -> pd.DataFrame:
    """Per year: trials, the non-treated severity's median over trials, the mean of trial-mean benefits, and
    the same for the trials at or above the middle class cut (sanity numbers beside the model)."""
    t = (
        rows.groupby(["year", "trial_id"])
        .agg(b=("yield_benefit", "mean"), s=("severity_check", "mean"))
        .reset_index()
    )
    cut = st.cuts[len(st.cuts) // 2] if st.cuts else 0
    out = []
    for y, g in t.groupby("year"):
        hi = g[g["s"] >= cut]
        out.append(
            {"year": int(y), "trials": len(g), "non-treated severity (median)": float(g["s"].median()),
             "mean benefit": float(g["b"].mean()), f"trials ≥ {cut:g}": len(hi),
             f"mean benefit ≥ {cut:g}": float(hi["b"].mean()) if len(hi) else np.nan}
        )  # fmt: skip
    return pd.DataFrame(out)


# ── output ──


def _pm(x, se, d=3, scale=1.0):
    if x is None or not np.isfinite(x):
        return ""
    return f"{scale * x:+.{d}f} ± {scale * se:.{d}f}"


def tests_table(tests: list[dict]) -> pd.DataFrame:
    out = []
    for t in tests:
        for c, e in t["estimates"].items():
            out.append(
                {
                    "test": t["test"],
                    "term": c,
                    "estimate ± SE (REML)": _pm(e["estimate"], e["se"], 4),
                    "CR2 SE by year (df, p)": f"{e['cr2_year_se']:.4f} ({e['cr2_year_df']:.1f}, {e['cr2_year_p']:.2f})"
                    if "cr2_year_se" in e
                    else "",
                    "CR2 SE by trial (df)": f"{e['cr2_trial_se']:.4f} ({e['cr2_trial_df']:.0f})"
                    if "cr2_trial_se" in e
                    else "",
                    "LRT p (ML)": f"{t['p']:.3f}",
                    "ΔAIC": f"{t['d_aic']:+.1f}",
                    "LOTO gain": f"{t['loto_gain']:+.1f} ± {t['loto_gain_se']:.1f}",
                    "D17 bar": "passes" if t["passes_d17"] else "no",
                }
            )
    return pd.DataFrame(out)


def pct_table(t: pd.DataFrame, cols=("observed", "predicted")) -> pd.DataFrame:
    t = t.copy()
    for c in cols:
        if c in t:
            t[c] = (100 * t[c]).round(2)
    if "bias" in t:
        t["bias (points)"] = [
            _pm(b, s, 2, 100) if s is not None and np.isfinite(s) else f"{100 * b:+.2f}"
            for b, s in zip(t["bias"], t["bias_se"], strict=True)
        ]
        t = t.drop(columns=["bias", "bias_se"])
    for c in ("cover95", "cover80", "z2", "log_score"):
        if c in t:
            t[c] = t[c].round(2)
    return t


def markdown(res: dict) -> str:
    crop = res["crop"]
    L = [
        f"# {crop}: time drift (exploratory)",
        "",
        f"Generated {res['generated']}; module docstring: `pipeline/fit/explore/time_drift.py`. REML fits of the published",
        f"model ({res['rows']} rows, {res['trials']} trials, years {res['years'][0]}–{res['years'][-1]}; random groupings "
        + ", ".join(f"{k} {v}" for k, v in res["groupings"].items())
        + ").",
        "",
        "Published fixed effects: "
        + ", ".join(f"{t} {_pm(res['beta'][t], res['beta_se'][t], 4)}" for t in res["fixed"])
        + f". Year centred at {res['centre_year']:.1f}; the trend is per decade (yc = (year − centre) / 10).",
        "",
        "## 1. Year trend as a fixed term (year still random where D22 keeps it)",
        "",
        md_table(tests_table(res["tests"])),
        "",
        "## 2. Disease control over time: log((T + c) / (C + c)) on the centred year",
        "",
        f"Rows with non-treated severity ≥ {THETA_MIN[crop]:g}, c = {THETA_OFFSET[crop]:g}; per year (×100 ≈ % change in θ per year). "
        "Negative: control improving; positive: eroding.",
        "",
    ]
    tt = res["theta_trend"]
    if "pooled" in tt:
        p = tt["pooled"]
        L += [
            f"Pooled (program fixed effects, {tt['rows']} rows, {tt['trials']} trials, {p['years']} years): "
            f"{p['trend_per_year']:+.4f} per year (SE {p['se_trial']:.4f} by trial, {p['se_year']:.4f} by year).",
            "",
        ]
    if len(tt["programs"]):
        pt = tt["programs"].copy()
        pt["trend / year ± SE"] = [_pm(a, b, 3) for a, b in zip(pt["trend_per_year"], pt["se"], strict=True)]
        pt["|z| > 2"] = (pt["trend_per_year"].abs() > 2 * pt["se"]).map({True: "yes", False: ""})
        pt["theta_raw"] = pt["theta_raw"].round(3)
        L += [md_table(pt.drop(columns=["trend_per_year", "se"])), ""]
    else:
        L += [f"No program spans {MIN_YEARS} years and {MIN_TRIALS} trials.", ""]
    rc = res["recent"]
    L += [
        f"## 3. Recent years: trained on {rc['train_years'][0]}–{rc['train_years'][-1]}, predicting {', '.join(map(str, rc['test_years']))}",
        "",
        f"Basis of the predictions: {rc['basis']}. Bias = observed − predicted, points of benefit.",
        "",
        md_table(pct_table(rc["by_class"])),
        "",
        md_table(pct_table(rc["by_year"])),
        "",
    ]
    if res.get("loyo_recent") is not None and len(res["loyo_recent"]):
        L += [
            "The leave-one-year-out validation's per-year bias for the same years (`validation.json`, each year predicted from all the others):",
            "",
            md_table(pct_table(res["loyo_recent"]).round(2)),
            "",
        ]
    L += ["## Raw numbers by year (trial means)", "", md_table(res["raw_by_year"].round(4)), ""]
    return "\n".join(L)


def write(res: dict) -> None:
    out = ingest.BUILD / res["crop"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "time_drift.json").write_text(json.dumps(_jsonable(_strip(res)), indent=1, default=str))
    (out / "time_drift.md").write_text(markdown(res))


def _strip(o):
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, list):
        return [_strip(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return o.to_dict("records")
    return o


def main(argv: list[str]) -> None:
    crops = argv or list(CROPS)
    with ProcessPoolExecutor(max_workers=min(len(crops), 4)) as ex:
        results = list(ex.map(run_crop, crops))
    for r in results:
        write(r)
        print(r["crop"], f"{r['seconds']:.0f} s", ingest.BUILD / r["crop"] / "time_drift.md")


if __name__ == "__main__":
    main(sys.argv[1:])
