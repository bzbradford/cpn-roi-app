"""Measurement error in the non-treated severity S, corrected by SIMEX (exploratory; the trial coordinator's
statistics plan, `tmp/~reference/statistical-methods/plan-soybean-foliar.md`, §7.1, §11.5).

    uv run python -m pipeline.fit.explore.simex [crop ...]      # corn soybean alfalfa soybean-foliar

**The problem.** Every yield model's disease covariate is computed from the trial unit's non-treated severity S
(the mean of a few check plots) and the program's θ: (1 − θ) · S / 100 (soybean white mold, soybean foliar;
alfalfa without the /100) or corn's k · [log(1 + S/k) − log(1 + θS/k)] / 100, k = 10 (D21). S has sampling
error, Var ≈ σ²_sev / n_check, which attenuates the disease slope (regression dilution) and pushes the
benefit toward the intercept.

**Error variance per unit.** The unit's severity MSE (ingest's value ~ treatment + rep, `severity_mse`, on
`severity_df`) moderated as the yield MSEs are (`prepare.moderate`, Smyth 2004), with the prior's mean a
natural spline in log(1 + S) (limma-trend; plot variance grows steeply with severity, so the trend is always
on here and its F test reported); units without an MSE take the prior at their S. The check mean's error
variance is s̃² / n_check, the treated mean's s̃² / n_treated (the observed-covariate version). Sensitivity
`check-scaled`: the pooled MSE mixes the check's plots with the (less diseased, so less variable) treated
plots, so the check's own variance is likely larger; s̃² · S_check / S̄_unit (variance ∝ mean, Poisson-like)
puts it there.

**SIMEX** (Cook & Stefanski 1994; heteroscedastic known error variances). For λ in `LAMBDAS`, `B`
replicates: S*_u = S_u + √λ · σ_u · Z_u, one draw per unit (every program of a unit shares its check),
kept in [0, 100] by reflection at 0 (|S + e|; `clip` as a sensitivity: max(0, ·)) and clipping at 100.
Reflection and clipping both bias S* upward where S is near 0 (a trace check), stated, small: there the
covariate is near 0 whatever θ. The covariate is recomputed from S* with θ fixed (corn: each row's
disease-mix θ, the efficacy fit's, and its mix weights, fixed), and β refitted by GLS with the variance
components held at the full fit's (`gls`; V rebuilt where it depends on X: the program deviations on the
disease term and corn's site slope). The heterogeneity's severity function z = log(1 + S) and the
moderation trend in V₀ stay at the observed S (they are the variance model, held). The shortcut is checked
by full REML refits at λ = 1 and 2 (`REML_CHECK` draws each, the same draws). β(λ), averaged over the
replicates, is extrapolated to λ = −1: quadratic (the reported one), linear and rational (a + b / (c + λ)).
SE by Stefanski & Cook (1995): the replicates' mean model variance minus their sample variance, extrapolated
the same way (quadratic).

**Observed-covariate version** (what the plan corrects on soybean foliar, β 0.18 → 0.23): the covariate is
each row's observed check − treated difference (corn: g(S_check) − g(S_treated)); the check error shared by
the unit's rows and an independent error per treated mean are simulated. Its own full REML fit first. (It
also carries the check plots' error shared with the yield, which SIMEX does not address; D21 moved to the
API covariate for that reason.)

**Served numbers.** Each class's expected benefit as the API serves it (the mean of the predictions over the
class's environments' severities, `published.class_predictions`' average design), for the population line
(β, with its naive and SIMEX SE) and for a typical program (the one whose θ is the median over programs,
β + u_p by GLS/BLUP), naive and corrected, in points of benefit and in $/acre at the default yield and
price. Note what a corrected slope means: E[benefit | true S]. The API is evaluated at a grower's S (or a
class's trial severities, themselves observed); the naive slope is right for E[benefit | observed S]
measured as the trials measure it, so the correction matters to the degree a grower's S is "true".

Not on the pipeline's path. Seeded (`SEED`). Writes pipeline/build/<crop>/simex.md and .json.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import linalg, optimize

from pipeline import ingest
from pipeline.fit import prepare
from pipeline.fit import published as pm
from pipeline.fit.explore.corn_slopes import _jsonable
from pipeline.fit.meta import MetaFit, SamplingCov, fit_meta
from pipeline.fit.report import md_table

CROPS = ("corn", "soybean", "alfalfa", "soybean-foliar")
LAMBDAS = (0.5, 1.0, 1.5, 2.0, 3.0)
B = 50
SEED = 20261217
REML_CHECK = 2  # full REML refits per λ in (1, 2), to check the GLS shortcut
SEV_MAX = 100.0
# the default yield × price ($/acre of revenue) for the served numbers: params/<crop>.json's defaults
# (soybean foliar has no file: the white-mold defaults)
REVENUE = {"corn": 180 * 5.0, "soybean": 55 * 12.0, "alfalfa": 1.0 * 150.0, "soybean-foliar": 55 * 12.0}
THETA_KEY = {
    "corn": "severity",
    "soybean": "severity",
    "alfalfa": "defoliation",
    "soybean-foliar": "severity",
}


# ── the crops' published models ──


def soybean_foliar_published(gradients: bool = False) -> pm.Published:
    """Soybean foliar's linear form (ii) of `explore/soybean_foliar.py` (the rated rows, θ pooled per program
    over the main disease, program deviations on both terms, the design's groupings, the D21 field SD) as a
    `published.Published`, so every crop goes through the same machinery."""
    from pipeline.fit import yield_model
    from pipeline.fit.explore import soybean_foliar as sf
    from pipeline.fit.theta import fit_theta

    all_rows, _, nc = sf.build_rows()
    flagged = set(nc.loc[nc["flagged"], "trial_id"]) if len(nc) else set()
    rows = all_rows[~all_rows["trial_id"].isin(flagged)]
    d = prepare.describe(rows)
    rows = rows[rows["published"].isin(list(d.index[d["publish"]]))]
    rated = rows[rows["severity_check"].notna()].reset_index(drop=True)
    spec = pm.Spec(
        "soybean-foliar", lambda r: {"severity": fit_theta(r, program="published")}, yield_model.api_covariates,
        lambda r: sf.design(r, "linear"), yield_model.api_frame, ["intercept", "disease_diff"],
        ["intercept", "disease_diff"], sf.CUTS, sf.LABELS,
    )  # fmt: skip
    return pm.fit(spec, rated, gradients=gradients)


def published(crop: str) -> pm.Published:
    if crop == "corn":
        from pipeline.fit import corn

        return corn.published_model(gradients=False)
    if crop == "soybean":
        from pipeline.fit import soybean

        return soybean.published_model(gradients=False)
    if crop == "alfalfa":
        from pipeline.fit import alfalfa

        return alfalfa.published_model(gradients=False)
    if crop == "soybean-foliar":
        return soybean_foliar_published()
    raise ValueError(crop)


def sampling(pub: pm.Published) -> SamplingCov:
    """V₀ as `published._fit` builds it."""
    return prepare.benefit_sampling_cov(pub.rows, variance="moderated")


def api_design(pub: pm.Published, severity: np.ndarray) -> pd.DataFrame:
    """The fit's design with every row's non-treated severity replaced (θ, corn's mix weights fixed)."""
    r = pub.rows.copy()
    r["severity_check"] = severity
    X = pub.spec.design(pub.spec.covariates(r, pub.theta))
    return X.reindex(columns=list(pub.fit.fixed)).fillna(0.0)


def observed_design(pub: pm.Published, check: np.ndarray, treated: np.ndarray) -> pd.DataFrame:
    """The design on the observed covariate: each row's check − treated difference (corn: on its damage
    scale), at the given check and treated severities."""
    r = pm.observed_rows(pub.rows)
    r["severity_check"] = check
    r["severity_treated"] = treated
    r["disease_diff"] = (check - treated) / 100.0
    r["defoliation_diff"] = check - treated  # alfalfa's (percent points)
    X = pub.spec.design(r)
    return X.reindex(columns=list(pub.fit.fixed)).fillna(0.0)


def refit(pub: pm.Published, X: pd.DataFrame, V0: SamplingCov) -> MetaFit:
    """Full REML refit of the published structure on design `X` (V₀ and groupings as published)."""
    rows = pub.rows
    labels = prepare.random_groups(rows, drop=False)
    slopes = {pm.slope_name(g, c): (labels[g], c) for g, c in pub.spec.slopes}
    return fit_meta(
        X, rows["yield_benefit"], rows["published"], list(pub.spec.random), V0, prepare.random_groups(rows),
        cov="diagonal", slopes=slopes,
    )  # fmt: skip


# ── GLS with the variance components held ──


@dataclass
class Gls:
    """V = V_base + Σ_k G_kk (x_k x_kᵀ ∘ same program) + Σ_slopes σ² (x xᵀ ∘ same level), V_base the part that
    does not depend on X (V₀, the residual and the grouping intercepts, all scaled by the severity function);
    as `MetaFit.coefficients_at`."""

    fit: MetaFit

    def __post_init__(self):
        f = self.fit
        n = f.n
        rs = f.row_scale if f.row_scale is not None else np.ones(n)
        V = f.V0.dense() + f.sigma2 * np.diag(rs**2)
        for g, lab in f.group_labels.items():
            V += f.group_var[g] * np.outer(rs, rs) * (lab[:, None] == lab[None, :])
        self.V_base = V
        self.same_prog = f.program_labels[:, None] == f.program_labels[None, :]
        self.G = np.diag(f.program_cov.to_numpy())
        self.ri = [f.fixed.index(c) for c in f.random]
        self.slopes = [
            (f.slope_var[g], f.fixed.index(col), lab[:, None] == lab[None, :])
            for g, (lab, col) in f.slope_labels.items()
        ]

    def __call__(self, X: np.ndarray, program: str | None = None) -> dict:
        f = self.fit
        X = np.asarray(X, float)
        V = self.V_base.copy()
        for k, j in enumerate(self.ri):
            V += self.G[k] * np.outer(X[:, j], X[:, j]) * self.same_prog
        for v, j, same in self.slopes:
            V += v * np.outer(X[:, j], X[:, j]) * same
        cf = linalg.cho_factor(V, lower=True, check_finite=False)
        ViX = linalg.cho_solve(cf, X, check_finite=False)
        cov = linalg.inv(X.T @ ViX)
        beta = cov @ (ViX.T @ f.y)
        out = {"beta": beta, "cov": cov}
        if program is not None:
            m = (f.program_labels == program).astype(float)
            r = linalg.cho_solve(cf, f.y - X @ beta, check_finite=False)
            u = self.G * ((X[:, self.ri] * m[:, None]).T @ r)
            b = beta.copy()
            b[self.ri] += u
            out["coef"] = b
        return out


# ── the severity's error variance ──


def severity_error(rows: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Per row: `var_check` (the check mean's error variance, s̃² / n_check), `var_treated` (s̃² / n_treated),
    `var_check_scaled` (the `check-scaled` sensitivity) and `unit` (code); and the moderation's summary."""
    d = rows.reset_index(drop=True)
    keys = [k for k in ingest.UNIT if k in d.columns]
    unit = d.groupby(keys, dropna=False, sort=False).ngroup().to_numpy()
    g = d.assign(_u=unit).groupby("_u")
    u = pd.DataFrame(
        {
            "mse": g["severity_mse"].first(),
            "df": g["severity_df"].first(),
            "S": g["severity_check"].first(),
            "n_c": g["severity_check_n"].first(),
            "treated_sum": g["severity_treated_obs"].sum()
            if "severity_treated_obs" in d
            else g["severity_treated"].sum(),
            "k": g.size(),
        }
    )
    u["mean_sev"] = (u["treated_sum"] + u["S"]) / (u["k"] + 1)
    s2 = u["mse"].to_numpy(float)
    df = u["df"].to_numpy(float)
    S = u["S"].to_numpy(float)
    s0, d0, trend = prepare.moderate(s2, df, covariate=S)
    s0 = np.asarray(s0, float)
    ok = np.isfinite(s2) & np.isfinite(df) & (df > 0)
    if np.isfinite(d0):
        mod = np.where(ok, (d0 * s0 + np.where(ok, df * s2, 0)) / (d0 + np.where(ok, df, 0)), s0)
    else:
        mod = s0
    u["s2_moderated"] = mod
    n_c = u["n_c"].fillna(u["n_c"].median()).to_numpy(float)
    u["var_check"] = mod / n_c
    ratio = np.where(u["mean_sev"] > 0, u["S"] / u["mean_sev"].where(u["mean_sev"] > 0), 0.0)
    u["var_check_scaled"] = mod * ratio / n_c
    n_t = d["severity_treated_n"].fillna(d["severity_treated_n"].median()).to_numpy(float)
    out = pd.DataFrame(
        {
            "unit": unit,
            "var_check": u["var_check"].to_numpy()[unit],
            "var_check_scaled": u["var_check_scaled"].to_numpy()[unit],
            "var_treated": mod[unit] / n_t,
        }
    )
    # reliability of S over units (the simple-regression attenuation factor, a sanity check)
    vs = float(np.var(S, ddof=1))
    summary = {
        "units": len(u),
        "units_with_mse": int(ok.sum()),
        "prior_df": float(d0),
        "trend_p": float(trend.p),
        "median_check_se": float(np.median(np.sqrt(u["var_check"]))),
        "rms_check_se": float(np.sqrt(np.mean(u["var_check"]))),
        "sd_S_over_units": float(np.sqrt(vs)),
        "reliability_S": float(1 - np.mean(u["var_check"]) / vs),
        "reliability_S_scaled": float(1 - np.mean(u["var_check_scaled"]) / vs),
        "check_se_by_S": [
            {
                "S": lab,
                "units": int(sel.sum()),
                "median_S": float(np.median(S[sel])) if sel.any() else np.nan,
                "median_se": float(np.median(np.sqrt(u["var_check"].to_numpy()[sel])))
                if sel.any()
                else np.nan,
                "median_se_scaled": float(np.median(np.sqrt(u["var_check_scaled"].to_numpy()[sel])))
                if sel.any()
                else np.nan,
            }
            for lab, sel in (
                ("under 1", S < 1),
                ("1–5", (S >= 1) & (S < 5)),
                ("5–20", (S >= 5) & (S < 20)),
                ("20 or more", S >= 20),
            )
        ],
    }
    return out, summary


def keep_in_range(s: np.ndarray, how: str) -> np.ndarray:
    s = np.abs(s) if how == "reflect" else np.clip(s, 0, None)
    return np.minimum(s, SEV_MAX)


# ── extrapolation ──


def extrapolate(lam: np.ndarray, val: np.ndarray) -> dict[str, float]:
    """β(λ) at λ = −1: quadratic, linear, rational (a + b / (c + λ), NaN where it fails or c ≤ 1)."""
    lam, val = np.asarray(lam, float), np.asarray(val, float)
    out = {
        "quadratic": float(np.polyval(np.polyfit(lam, val, 2), -1.0)),
        "linear": float(np.polyval(np.polyfit(lam, val, 1), -1.0)),
    }
    try:
        q = np.polyfit(lam, val, 2)

        def f(x, a, b, c):
            return a + b / (c + x)

        # start: match the quadratic's level and slope at 0 with c = 2
        c0 = 2.0
        b0 = -np.polyval(np.polyder(q), 0.0) * c0**2
        p, _ = optimize.curve_fit(f, lam, val, p0=(val[0] - b0 / c0, b0, c0), maxfev=20000)
        out["rational"] = float(f(-1.0, *p)) if p[2] > 1.05 else float("nan")
    except (RuntimeError, ValueError, FloatingPointError):
        out["rational"] = float("nan")
    return out


# ── one crop ──


def class_designs(pub: pm.Published, program: str) -> tuple[list[str], list[float], np.ndarray]:
    """(labels, median severities, the average design over each class's environments) for `program`, as
    `published.class_predictions` evaluates a class."""
    labels, meds, Xbars = [], [], []
    for lab, sev in zip(pub.classes.labels, pub.classes.severities, strict=True):
        sev = np.asarray(sev, float)
        if not len(sev):
            continue
        frame = pd.DataFrame(
            {**{k: np.full(len(sev), v) for k, v in pub.spec.defaults.items()}, pub.spec.severity_input: sev}
        )
        Xbars.append(pub.design_at(program, frame).mean(0))
        labels.append(lab)
        meds.append(float(np.median(sev)))
    return labels, meds, np.array(Xbars)


def typical_program(pub: pm.Published, key: str) -> str:
    th = pub.theta[key].reindex(pub.programs).dropna()
    return str((th - th.median()).abs().idxmin())


def simulate(
    pub: pm.Published,
    gls: Gls,
    err: pd.DataFrame,
    version: str,
    variance: str,
    how: str,
    program: str,
    Xbar: np.ndarray,
    seed: int,
) -> dict:
    """SIMEX replicates for one setting: per λ the replicates' β, model variances and class benefits."""
    rows = pub.rows
    S = rows["severity_check"].to_numpy(float)
    St = rows["severity_treated_obs"].to_numpy(float) if "severity_treated_obs" in rows else None
    if version == "observed" and St is None:  # alfalfa keeps the observed treated severity in place
        St = rows["severity_treated"].to_numpy(float)
    sd_c = np.sqrt(err[variance].to_numpy(float))
    sd_t = np.sqrt(err["var_treated"].to_numpy(float))
    unit = err["unit"].to_numpy()
    nu = unit.max() + 1
    out = {}
    for li, lam in enumerate(LAMBDAS):
        betas, vars_, benefits, pop = [], [], [], []
        for b in range(B):
            rng = np.random.default_rng([seed, li, b])
            zu = rng.standard_normal(nu)[unit]
            zt = rng.standard_normal(len(S))
            Sc = keep_in_range(S + np.sqrt(lam) * sd_c * zu, how)
            if version == "api":
                X = api_design(pub, Sc).to_numpy(float)
            else:
                Stn = keep_in_range(St + np.sqrt(lam) * sd_t * zt, how)
                X = observed_design(pub, Sc, Stn).to_numpy(float)
            g = gls(X, program)
            betas.append(g["beta"])
            vars_.append(np.diag(g["cov"]))
            benefits.append(Xbar @ g["coef"])
            pop.append((Xbar @ g["beta"], np.einsum("ij,jk,ik->i", Xbar, g["cov"], Xbar)))
        out[lam] = {
            "beta": np.mean(betas, 0),
            "beta_sd": np.std(betas, 0, ddof=1),
            "model_var": np.mean(vars_, 0),
            "sample_var": np.var(betas, 0, ddof=1),
            "benefit": np.mean(benefits, 0),
            "pop": np.mean([p[0] for p in pop], 0),
            "pop_model_var": np.mean([p[1] for p in pop], 0),
            "pop_sample_var": np.var([p[0] for p in pop], 0, ddof=1),
        }
    return out


def summarise(base: dict, sims: dict, fixed: list[str], classes: list[str]) -> dict:
    """Extrapolations of β, the class benefits, and the Stefanski–Cook variances."""
    lam = np.array([0.0, *LAMBDAS])
    res = {"beta": {}, "classes": []}
    for i, t in enumerate(fixed):
        curve = np.array([base["beta"][i], *[sims[x]["beta"][i] for x in LAMBDAS]])
        tau = np.array(
            [base["var"][i], *[sims[x]["model_var"][i] - sims[x]["sample_var"][i] for x in LAMBDAS]]
        )
        ex = extrapolate(lam, curve)
        v = float(np.polyval(np.polyfit(lam, tau, 2), -1.0))
        res["beta"][t] = {
            "naive": float(base["beta"][i]),
            "naive_se": float(np.sqrt(base["var"][i])),
            "curve": curve.tolist(),
            "replicate_sd": [float(sims[x]["beta_sd"][i]) for x in LAMBDAS],
            **ex,
            "simex_se": float(np.sqrt(v)) if v > 0 else float("nan"),
        }
    for j, lab in enumerate(classes):
        curve = np.array([base["benefit"][j], *[sims[x]["benefit"][j] for x in LAMBDAS]])
        pcurve = np.array([base["pop"][j], *[sims[x]["pop"][j] for x in LAMBDAS]])
        tau = np.array(
            [
                base["pop_var"][j],
                *[sims[x]["pop_model_var"][j] - sims[x]["pop_sample_var"][j] for x in LAMBDAS],
            ]
        )
        v = float(np.polyval(np.polyfit(lam, tau, 2), -1.0))
        res["classes"].append(
            {
                "class": lab,
                "program_naive": float(curve[0]),
                "program_curve": curve.tolist(),
                "program_corrected": extrapolate(lam, curve)["quadratic"],
                "line_naive": float(pcurve[0]),
                "line_naive_se": float(np.sqrt(base["pop_var"][j])),
                "line_corrected": extrapolate(lam, pcurve)["quadratic"],
                "line_simex_se": float(np.sqrt(v)) if v > 0 else float("nan"),
            }
        )
    return res


def run_crop(crop: str) -> dict:
    t0 = time.time()
    pub = published(crop)
    f = pub.fit
    fixed = list(f.fixed)
    V0 = sampling(pub)
    rows = pub.rows
    S = rows["severity_check"].to_numpy(float)
    X_api = api_design(pub, S)
    assert np.allclose(X_api.to_numpy(float), f.X, atol=1e-10), "the design does not reproduce the fit's"
    err, err_summary = severity_error(rows)
    program = typical_program(pub, THETA_KEY[crop])
    labels, meds, Xbar = class_designs(pub, program)

    # observed-covariate fit (its own REML)
    St = (
        rows["severity_treated_obs"].to_numpy(float)
        if "severity_treated_obs" in rows
        else rows["severity_treated"].to_numpy(float)
    )
    X_obs = observed_design(pub, S, St)
    f_obs = refit(pub, X_obs, V0)

    fits = {"api": (f, X_api), "observed": (f_obs, X_obs)}
    settings = [
        ("api", "var_check", "reflect"),
        ("api", "var_check", "clip"),
        ("api", "var_check_scaled", "reflect"),
        ("observed", "var_check", "reflect"),
    ]
    out = {
        "crop": crop,
        "rows": int(f.n),
        "trials": int(rows["trial_id"].nunique()),
        "fixed": fixed,
        "program": program,
        "program_theta": float(pub.theta[THETA_KEY[crop]][program]),
        "class_labels": labels,
        "class_medians": meds,
        "revenue": REVENUE[crop],
        "error": err_summary,
        "settings": [],
    }
    for version, variance, how in settings:
        fv, Xv = fits[version]
        gls = Gls(fv)
        g0 = gls(Xv.to_numpy(float), program)
        assert np.allclose(g0["beta"], fv.beta.to_numpy(), atol=1e-6 * (1 + np.abs(fv.beta.to_numpy()).max())), (
            crop, version, g0["beta"], fv.beta.to_numpy())  # fmt: skip
        base = {
            "beta": g0["beta"],
            "var": np.diag(g0["cov"]),
            "benefit": Xbar @ g0["coef"],
            "pop": Xbar @ g0["beta"],
            "pop_var": np.einsum("ij,jk,ik->i", Xbar, g0["cov"], Xbar),
        }
        # common random numbers across settings: the same seed
        sims = simulate(pub, gls, err, version, variance, how, program, Xbar, SEED)
        s = summarise(base, sims, fixed, labels)
        s |= {"version": version, "variance": variance, "keep": how}
        s["components"] = [
            {"component": r.component, "sd": float(r.sd), "boundary": bool(r.boundary)}
            for r in fv.components.itertuples()
        ]
        out["settings"].append(s)

    # the shortcut against full REML refits, at λ = 1 and 2 (the first draws of the main setting)
    sd_c = np.sqrt(err["var_check"].to_numpy(float))
    unit = err["unit"].to_numpy()
    gls = Gls(f)
    check = []
    for lam in (1.0, 2.0):
        li = LAMBDAS.index(lam)
        for b in range(REML_CHECK):
            rng = np.random.default_rng([SEED, li, b])
            zu = rng.standard_normal(unit.max() + 1)[unit]
            Sc = keep_in_range(S + np.sqrt(lam) * sd_c * zu, "reflect")
            X = api_design(pub, Sc)
            g = gls(X.to_numpy(float))
            fr = refit(pub, X, V0)
            check.append(
                {
                    "lambda": lam,
                    "draw": b,
                    **{f"gls {t}": float(g["beta"][i]) for i, t in enumerate(fixed)},
                    **{f"reml {t}": float(fr.beta[t]) for t in fixed},
                    **{f"gls se {t}": float(np.sqrt(g["cov"][i, i])) for i, t in enumerate(fixed)},
                    **{f"reml se {t}": float(np.sqrt(fr.cov_beta.loc[t, t])) for t in fixed},
                    "reml components": {r.component: float(r.sd) for r in fr.components.itertuples()},
                }
            )
    out["reml_check"] = check
    out["components"] = [
        {"component": r.component, "sd": float(r.sd), "boundary": bool(r.boundary)}
        for r in f.components.itertuples()
    ]
    out["seconds"] = time.time() - t0
    return out


# ── report ──


def _term(crop: str) -> str:
    return {"alfalfa": "defoliation"}.get(crop, "disease_diff")


def markdown(r: dict) -> str:
    crop, term = r["crop"], _term(r["crop"])
    e = r["error"]
    L = [
        f"# {crop}: SIMEX correction for measurement error in the non-treated severity (exploratory)",
        "",
        "Module docstring: `pipeline/fit/explore/simex.py`. Benefits are proportions of the non-treated yield, "
        "shown in points (%). λ = 0 is the naive (published-structure REML) fit.",
        "",
        f"{r['rows']} rows, {r['trials']} trials. Typical program (θ nearest the median): **{r['program']}** "
        f"(θ {r['program_theta']:.3f}). Seed {SEED}, {B} replicates per λ, λ ∈ {list(LAMBDAS)}. "
        f"Run time {r['seconds']:.0f} s.",
        "",
        "## The severity's error",
        "",
        f"{e['units']} units ({e['units_with_mse']} with a severity MSE); moderation prior df "
        f"{e['prior_df']:.1f}, trend in log(1 + S) F test p {e['trend_p']:.2g}. SE of the check mean: median "
        f"{e['median_check_se']:.2f}, RMS {e['rms_check_se']:.2f} points; SD of S over units "
        f"{e['sd_S_over_units']:.1f}. Reliability of S (1 − mean error variance / variance of S over units, the "
        f"attenuation a simple regression would show): **{e['reliability_S']:.3f}** "
        f"({e['reliability_S_scaled']:.3f} check-scaled).",
        "",
        md_table(pd.DataFrame(e["check_se_by_S"]).round(3)),
        "",
        "## Coefficients: naive and corrected",
        "",
    ]
    rows = []
    for s in r["settings"]:
        for t in r["fixed"]:
            if t not in ("intercept", term):
                continue
            b = s["beta"][t]
            shift = b["quadratic"] - b["naive"]
            rows.append(
                {
                    "covariate": s["version"],
                    "error variance": s["variance"].replace("var_", ""),
                    "S ≥ 0 by": s["keep"],
                    "term": t,
                    "naive ± REML SE": f"{b['naive']:.4f} ± {b['naive_se']:.4f}",
                    "quadratic (λ = −1)": f"{b['quadratic']:.4f}",
                    "linear": f"{b['linear']:.4f}",
                    "rational": f"{b['rational']:.4f}" if np.isfinite(b["rational"]) else "–",
                    "SIMEX SE": f"{b['simex_se']:.4f}",
                    "shift / naive SE": f"{shift / b['naive_se']:+.2f}",
                    "shift (%)": f"{100 * shift / b['naive']:+.1f}" if b["naive"] != 0 else "",
                }
            )
    L += [md_table(pd.DataFrame(rows)), ""]
    L += [
        "## Extrapolation curves (mean over replicates; λ = 0, then " + ", ".join(map(str, LAMBDAS)) + ")",
        "",
    ]
    rows = []
    for s in r["settings"]:
        for t in r["fixed"]:
            if t not in ("intercept", term):
                continue
            b = s["beta"][t]
            rows.append(
                {
                    "setting": f"{s['version']}, {s['variance'].replace('var_', '')}, {s['keep']}",
                    "term": t,
                    "β(λ)": ", ".join(f"{v:.4f}" for v in b["curve"]),
                    "replicate SD": ", ".join(f"{v:.4f}" for v in b["replicate_sd"]),
                }
            )
    L += [md_table(pd.DataFrame(rows)), ""]
    L += [
        "## The served numbers: each class's expected benefit (points), naive and corrected",
        "",
        f"The class as the API serves it (mean over its environments' severities). Population line β and the "
        f"typical program's β + u_p; $ at the default revenue (${r['revenue']:.0f}/acre).",
        "",
    ]
    rows = []
    for s in r["settings"]:
        for c, med in zip(s["classes"], r["class_medians"], strict=True):
            d = c["program_corrected"] - c["program_naive"]
            rows.append(
                {
                    "setting": f"{s['version']}, {s['variance'].replace('var_', '')}, {s['keep']}",
                    "class (median S)": f"{c['class'].split(' (')[0]} ({med:.3g})",
                    "line naive ± SE": f"{100 * c['line_naive']:.2f} ± {100 * c['line_naive_se']:.2f}",
                    "line corrected ± SIMEX SE": f"{100 * c['line_corrected']:.2f} ± {100 * c['line_simex_se']:.2f}",
                    "program naive": f"{100 * c['program_naive']:.2f}",
                    "program corrected": f"{100 * c['program_corrected']:.2f}",
                    "Δ $/acre": f"{r['revenue'] * d:+.2f}",
                }
            )
    L += [md_table(pd.DataFrame(rows)), ""]
    L += [
        "## The GLS shortcut against full REML refits (same draws)",
        "",
        md_table(
            pd.DataFrame(
                [{k: v for k, v in c.items() if k != "reml components"} for c in r["reml_check"]]
            ).round(5)
        ),
        "",
        "Variance components (SD) of the published-structure fit and of the observed-covariate fit:",
        "",
    ]
    comp = pd.DataFrame(
        {
            "component": [c["component"] for c in r["components"]],
            "API covariate": [f"{c['sd']:.4f}" for c in r["components"]],
        }
    )
    obs = next(s for s in r["settings"] if s["version"] == "observed")["components"]
    comp = comp.merge(
        pd.DataFrame(
            {"component": [c["component"] for c in obs], "observed": [f"{c['sd']:.4f}" for c in obs]}
        ),
        how="outer",
    )
    L += [md_table(comp), ""]
    return "\n".join(L)


def main(argv: list[str]) -> None:
    crops = argv or list(CROPS)
    with ProcessPoolExecutor(max_workers=min(4, len(crops))) as ex:
        results = list(ex.map(run_crop, crops))
    for r in results:
        out = ingest.BUILD / r["crop"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "simex.json").write_text(json.dumps(_jsonable(r), indent=1, default=str))
        (out / "simex.md").write_text(markdown(r))
        print(r["crop"], f"{r['seconds']:.0f} s", out / "simex.md")


if __name__ == "__main__":
    main(sys.argv[1:])
