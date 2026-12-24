"""Leave-one-year-out validation of the published models, every rule frozen (D21, Q12).

`uv run python -m pipeline.validate [crop ...]` (add `--group summaries` for the reliability figures) writes
`pipeline/build/<crop>/validation.json` and `validation.md`. The write-up for the maintainer is
`docs/reviews/2026-12-12-loyo-validation.md`; the same run, with 2026 held out, is the 2026 check.

**What is frozen.** Everything a fit chose: the form and its constants (`fit.json` `model.form`: corn's log
damage scale k = 10, soybean's intercept, alfalfa's terms and nuisance term), the heterogeneity's covariate
(`prepare.HET_K`), the moderation's CV trend (decided on all the data and held, `frozen_trend`; the fits
would otherwise re-run its F test per fold), the negative-control screen and D14's minimum (applied once to
all the data, by `<crop>.fit_rows`), the pressure-class cut points, the soybean program rule and the
published programs (the parameter files' programs), the diagonal program covariance. **What is
re-estimated per fold:** θ, and the REML fit (variance components, the heterogeneity's slope, corn's site
slope, β, BLUPs) on the training years. For soybean and alfalfa θ is the pooled ratio of sums on the
training years; corn's θ by disease comes from the efficacy fit (`corn.efficacy_thetas`, D27), which is
fitted on all the years and not refitted per fold (only the disease mix's shares come from the training
rows). What is validated is the REML fit (`published.fit`), not the Bayesian posterior the
parameter files carry: publishing reports how far the two part (D28: a diagnostic, `publish.AGREE_SE`).

**A held-out row's prediction** is its program's coefficients (β + u_p, the BLUP) at the row's own
covariates (its non-treated severity; alfalfa's cutting interval and unlabelled-interval indicator), θ
the program's training estimate. A program without training rows gets the mean (β, its deviation drawn
from G) and the pooled θ (soybean, alfalfa: exp μ, variance θ² (τ² + SE(μ)²) from `theta.fit_theta`; every
corn program has its efficacy-fit θ); the `basis` column says
which. The prediction error's covariance across the held-out rows is exact for the Gaussian model given the
variance components (universal kriging: for new trials, Cov = Z_t G Z_tᵀ − k V⁻¹ kᵀ + A (XᵀV⁻¹X)⁻¹ Aᵀ with
k = Z_t G Z_rᵀ and A = X_t − k V⁻¹ X_r; its diagonal is the Henderson prediction-error variance of the
program's coefficients, checked), plus θ's uncertainty by the delta method through every program's θ (the
coefficients refitted at θ_q ± h, as `published.fit`), plus the field variance at the row's severity (the
design's groupings and the residual, scaled by the heterogeneity function, and corn's site slope, σ_s² x²,
D30) and the row's sampling
covariance V₀ (moderated, from all the rows; the shared check within a unit). The rows of a year share the
coefficients' and θ's errors, which `year_test` uses.

**The chance to break even, two ways.** (1) As a trial sees it: P(observed benefit > c) uses the whole
predictive, plot noise included, and is compared with how often the observed benefit cleared c. (2) The
published chance: P(true benefit > c) excludes plot noise (D16), so it cannot be compared with observed
results directly. Under the model the observed residual is the true residual plus independent sampling
error of known variance V₀, so the true residual's mean and variance are identified: per class, the bias
b = mean(obs − pred) and κ² = (mean((obs − pred − b)²) − mean V₀) / mean(τ²), τ² the published variance
(coefficients, θ and field). The chance implied by the held-out data is Φ((pred + b − c) / (κ τ)); it equals
the published chance when b = 0 and κ = 1 (`deconvolve`, `implied_chance`). As a check that needs no
moment estimate, `posterior_chance` gives each row's probability that its true benefit cleared c given its
observed benefit (the model's predictive as the prior): its mean matches the published mean under the
model, and shrinks toward it otherwise, so it understates a gap.

Pass/fail criteria (`CRITERIA`) were set before the first run (the write-up records when). C4 was amended on
2026-12-23 (D47): the implied chance rests on a bias and a κ estimated from a few dozen trials after
subtracting plot noise larger than the signal, so a correct model's gap passes 0.10 most of the time. It is
now judged against its distribution under the model, each fold's residuals simulated from their joint
predictive covariance (`simulate_residuals`, `null_gaps`), over the rows predicted as the API serves them
(`as_served`: naturally infected trials for corn). It fails a correct model about 1 time in 20, and has
little power: a pass says the held-out trials don't contradict the published chance, not that they confirm it.

**Added after the results (2026-12-13, review C R3 and R7): diagnostics, not criteria.** (1) The year as
the unit of the chance's reliability: each bin's SE clustered by held-out year beside the trial-clustered
one (C3 still uses the trial-clustered SE, as set), the predicted and observed shares by held-out year, and
the mean of the years' gaps with its SE over years. The model has had a year term since D22, so the trials
of a year are not independent. (2) Which field SD: the criteria score each fold's REML field SD, while the
chance a user sees uses the published one (the posterior's, on all the years). The held-out rows are
scored again with the published field SD function (the parameter file's `field_sd`, at each row's
severity; coefficients and θ still the fold's), and C2 to C4 are shown for both. The published function
saw the held-out year, so that version is not out of sample for the spread.
"""

from __future__ import annotations

import pipeline.fit  # noqa: F401  (caps BLAS threads before numpy loads: pipeline/fit/__init__.py)

# isort: split
import argparse
import json
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import linalg
from scipy.stats import chi2, norm, spearmanr

from cpn_roi.products import default_costs
from pipeline.fit import pool, prepare, response
from pipeline.fit import published as pm

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "pipeline" / "build"
PARAMS = ROOT / "params"
ACCURACY = ROOT / "web" / "src" / "lib" / "accuracy"
CROPS = ("corn", "soybean", "alfalfa", "soybean-foliar")  # soybean foliar needs its params file (phase 3)

# ── the criteria, set 2026-12-12 before the first run (docs/reviews/2026-12-12-loyo-validation.md) ──
MIN_JUDGED = 10  # a class is judged with at least this many held-out environments
BIAS_POINTS = 0.01  # C1: |bias| over 1 point of benefit ...
BIAS_SE = 2.0  # ... and over 2 SE fails
COVER_95 = (0.90, 0.98)  # C2
COVER_80 = (0.72, 0.88)
Z2_RANGE = (0.5, 2.0)
BSS_MIN = 0.0  # C3: Brier skill against the training years' class frequency
BIN_MIN_ROWS, BIN_MIN_TRIALS, BIN_TOL, BIN_SE = 30, 10, 0.15, 2.0
CHANCE_TOL = 0.10  # C4: published vs implied chance, per judged class at the default costs ...
CHANCE_P = 0.05  # ... and beyond what a correct model gives (D47), family-wise over the judged classes
NULL_DRAWS = 4000  # held-out years simulated from the model for C4's reference (`null_gaps`)
SERVED_AT = {"inoculated": 0.0}  # a nuisance term the calculator holds at a value: C4 scores the rows there
C3_SERVED_FROM = 2026  # and C3 does for the trials of this year on (D47 (4), set before any was seen)
YEAR_P = 0.05  # C5: χ² test of the years' standardised mean residuals
YEAR_Z_2026 = 2.0  # C5 with one held-out year: |the year's standardised mean residual| ≤ 2
CRITERIA = {
    "set": "2026-12-12T18:40-06:00, before any held-out prediction was computed",
    "judged_class": f"at least {MIN_JUDGED} held-out environments pooled over the folds",
    "C1": "in each judged class, |mean(obs − pred)| > 1 point and > 2 SE (trial-clustered) fails",
    "C2": "95% predictive interval covers 90–98% and 80% covers 72–88% of held-out rows; mean z² 0.5–2.0 in "
    "each judged class",
    "C3": "Brier skill score against the training years' class frequency ≥ 0, pooled over the thresholds (the "
    "program's default cost, 2/4/6/8% of the yield's value); no bin of predicted chance with ≥ 30 rows "
    "(row × threshold) from ≥ 10 trials misses by > 0.15 and > 2 SE. Trials of 2026 on count only where "
    "predicted as served (natural infection): set 2026-12-23 (D47), before any 2026 corn trial was seen; the "
    "earlier years stay on every row, as they were scored",
    "C4": "in each judged class, at the default costs, |mean published chance − mean chance implied by the "
    "held-out residuals without plot noise| > 0.10 fails when it is also beyond what a correct model gives: "
    "two-sided p < 0.05 / judged classes against the gap's distribution over held-out years simulated from the "
    "model; over the rows predicted as served (natural infection). Amended 2026-12-23 (D47), before any 2026 "
    "corn trial was seen; until then the 0.10 alone, over every row",
    "C5": "χ² test of the per-year standardised mean residuals (model SE including what a year's rows share) "
    "p ≥ 0.05 (one held-out year, 2026: |z| ≤ 2)",
    "verdict": "passes if C1–C5 all pass; the decisions and ranking are descriptive",
}

HIGH_CHANCE = 0.7  # the About page's "chances of 70% or more"
THRESHOLD_GRID = (0.02, 0.04, 0.06, 0.08)  # share of the yield's value at default yield and price
LEVELS = (0.5, 0.8, 0.95)
P_BINS = tuple(np.round(np.linspace(0, 1, 11), 1))
SEED = 20261212
BOOT = 1000
THETA_H = pm.THETA_STEP


# ── pure parts (tested on synthetic data, tests/test_validate.py) ──


def year_folds(years: Sequence[int] | np.ndarray) -> list[tuple[int, np.ndarray, np.ndarray]]:
    """[(year, train mask, test mask)] for each year present, in order: the test rows are the year's, the
    training rows every other year's."""
    y = np.asarray(years)
    return [(int(v), y != v, y == v) for v in sorted(pd.unique(y))]


def clustered_mean(x: np.ndarray, cluster: np.ndarray) -> tuple[float, float, int]:
    """(mean of x, its SE clustered by `cluster` (the sandwich over cluster sums), clusters)."""
    x, cluster = np.asarray(x, float), np.asarray(cluster)
    ok = np.isfinite(x)
    x, cluster = x[ok], cluster[ok]
    n = len(x)
    if n == 0:
        return float("nan"), float("nan"), 0
    m = float(x.mean())
    s = pd.Series(x - m).groupby(cluster).sum().to_numpy()
    k = len(s)
    se = float(np.sqrt(k / (k - 1) * (s**2).sum()) / n) if k > 1 else float("nan")
    return m, se, k


def predictive_z(obs, pred, pred_var, field_var, sampling_var) -> np.ndarray:
    """z = (obs − pred) / √(prediction variance + field variance + the row's sampling variance)."""
    return (np.asarray(obs, float) - np.asarray(pred, float)) / np.sqrt(
        np.asarray(pred_var, float) + np.asarray(field_var, float) + np.asarray(sampling_var, float)
    )


def coverage(z: np.ndarray, levels: Sequence[float] = LEVELS) -> dict[float, float]:
    """Share of |z| inside each central normal interval."""
    z = np.asarray(z, float)
    z = z[np.isfinite(z)]
    return {
        lv: float((np.abs(z) <= norm.ppf(0.5 + lv / 2)).mean()) if len(z) else float("nan") for lv in levels
    }


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def brier_skill(p: np.ndarray, y: np.ndarray, reference: np.ndarray) -> float:
    """1 − Brier(p) / Brier(reference): above 0 when p beats the reference forecast."""
    b0 = brier(reference, y)
    return float(1 - brier(p, y) / b0) if b0 > 0 else float("nan")


def climatology(
    train_benefit: np.ndarray, train_class: np.ndarray, threshold: np.ndarray, test_class: np.ndarray
) -> np.ndarray:
    """Per test row, the training rows' frequency of a benefit above the row's threshold in the row's class
    (all training rows where the class has none)."""
    tb, tc = np.asarray(train_benefit, float), np.asarray(train_class)
    out = np.empty(len(threshold))
    for i, (c, k) in enumerate(zip(np.asarray(threshold, float), np.asarray(test_class), strict=True)):
        ref = tb[tc == k] if (tc == k).any() else tb
        out[i] = float((ref > c).mean())
    return out


def reliability(
    p: np.ndarray,
    y: np.ndarray,
    cluster: np.ndarray,
    bins: Sequence[float] = P_BINS,
    year: np.ndarray | None = None,
) -> pd.DataFrame:
    """Per bin of predicted chance: rows, trials, mean predicted, observed frequency, the gap and its SE
    clustered by trial, and whether the bin misses (C3: ≥ 30 rows from ≥ 10 trials, gap > 0.15 and > 2 SE).
    With `year` (the rows' held-out year): the bin's years and the gap's SE clustered by year, `se_year`, a
    diagnostic beside the trial-clustered `se` that the miss rule uses (module docstring)."""
    p, y, cluster = np.asarray(p, float), np.asarray(y, float), np.asarray(cluster)
    b = np.clip(np.digitize(p, bins[1:-1], right=False), 0, len(bins) - 2)
    out = []
    for j in range(len(bins) - 1):
        s = b == j
        if not s.any():
            continue
        gap, se, k = clustered_mean(y[s] - p[s], cluster[s])
        judged = bool(s.sum() >= BIN_MIN_ROWS and k >= BIN_MIN_TRIALS)
        row = {
            "bin": f"{bins[j]:.1f}–{bins[j + 1]:.1f}",
            "rows": int(s.sum()),
            "trials": k,
            "predicted": float(p[s].mean()),
            "observed": float(y[s].mean()),
            "gap": gap,
            "se": se,
            "judged": judged,
            "misses": bool(judged and abs(gap) > BIN_TOL and abs(gap) > BIN_SE * se),
        }
        if year is not None:
            _, se_y, ky = clustered_mean(y[s] - p[s], np.asarray(year)[s])
            row |= {"years": ky, "se_year": se_y}
        out.append(row)
    return pd.DataFrame(out)


def chance_by_year(p: np.ndarray, y: np.ndarray, year: np.ndarray, trial: np.ndarray) -> pd.DataFrame:
    """Per held-out year: rows, trials, the mean predicted chance, the share that paid and the gap."""
    d = pd.DataFrame({"p": np.asarray(p, float), "y": np.asarray(y, float), "year": year, "trial": trial})
    out = [
        {
            "year": k,
            "rows": len(g),
            "trials": int(g["trial"].nunique()),
            "predicted": float(g["p"].mean()),
            "paid": float(g["y"].mean()),
            "gap": float((g["y"] - g["p"]).mean()),
        }
        for k, g in d.groupby("year")
    ]
    return pd.DataFrame(out)


def year_gap(gaps: np.ndarray) -> dict:
    """The years' gaps (paid − predicted) with the year as the unit: their mean, its SE over years (SD / √n)
    and the mean in SEs."""
    g = np.asarray(gaps, float)
    n = len(g)
    mean = float(g.mean()) if n else float("nan")
    se = float(g.std(ddof=1) / np.sqrt(n)) if n > 1 else float("nan")
    return {"years": n, "mean_gap": mean, "se": se, "z": mean / se if n > 1 and se > 0 else float("nan")}


def published_field_var(params: dict) -> Callable[[np.ndarray], np.ndarray]:
    """The parameter file's field variance as a function of the non-treated severity (`cpn_roi.params.FieldSd`):
    exp(c₀ + c₁ z + c₂ z²), z = log(1 + S / k)."""
    c0, c1, c2 = params["field_sd"]["log_variance"]
    k = float(params["field_sd"]["k"])

    def var(severity) -> np.ndarray:
        z = np.log1p(np.clip(np.asarray(severity, float), 0.0, None) / k)
        return np.exp(c0 + c1 * z + c2 * z * z)

    return var


def deconvolve(resid: np.ndarray, sampling_var: np.ndarray, tau2: np.ndarray) -> tuple[float, float]:
    """(bias, κ): the true residual's mean, and its SD as a multiple of the published SD τ (module
    docstring): κ² = (mean((r − b)²) − mean V₀) / mean τ², 0 if negative."""
    r = np.asarray(resid, float)
    b = float(r.mean())
    k2 = (float(np.mean((r - b) ** 2)) - float(np.mean(sampling_var))) / float(np.mean(tau2))
    return b, float(np.sqrt(max(k2, 0.0)))


def implied_chance(pred, threshold, tau, bias: float, kappa: float) -> np.ndarray:
    """P(true benefit > threshold) with the true benefit ~ N(pred + bias, (κ τ)²); a step at κ = 0."""
    m = np.asarray(pred, float) + bias - np.asarray(threshold, float)
    s = kappa * np.asarray(tau, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(s > 0, norm.cdf(m / np.where(s > 0, s, 1.0)), (m > 0).astype(float))


def posterior_chance(obs, pred, tau2, sampling_var, threshold) -> np.ndarray:
    """P(true benefit > threshold | observed benefit), the prior N(pred, τ²), the noise N(0, V₀)."""
    obs, pred, tau2, v0 = (np.asarray(a, float) for a in (obs, pred, tau2, sampling_var))
    w = tau2 / (tau2 + v0)
    m = pred + w * (obs - pred)
    s = np.sqrt(tau2 * v0 / (tau2 + v0))
    return norm.sf(np.asarray(threshold, float), m, s)


def year_test(mean_resid: np.ndarray, model_sd: np.ndarray) -> dict:
    """The years' standardised mean residuals z_y = r̄_y / SD_y against N(0, 1): Σ z_y² ~ χ²_Y (the folds'
    estimates overlap, so the χ² reference is approximate), and the moment estimate of an extra year SD,
    √max(0, mean(r̄_y² − SD_y²))."""
    r, sd = np.asarray(mean_resid, float), np.asarray(model_sd, float)
    z = r / sd
    x2 = float((z**2).sum())
    k = len(z)
    return {
        "years": k,
        "chi2": x2,
        "df": k,
        "p": float(chi2.sf(x2, k)) if k else float("nan"),
        "extra_year_sd": float(np.sqrt(max(0.0, float(np.mean(r**2 - sd**2))))) if k else float("nan"),
        "z": z.tolist(),
    }


def trial_log_density(d: pd.DataFrame, Sigma: np.ndarray) -> pd.DataFrame:
    """Per held-out trial: the log predictive density of its rows' benefits, jointly (`Sigma`, the
    prediction error's covariance over the fold's rows, block by trial: what the rows of a trial share with
    other trials is ignored, so the trials' scores can be paired across models, R3)."""
    out = []
    resid = d["resid"].to_numpy(float)
    for t, idx in d.groupby("trial_id", sort=False).indices.items():
        S = Sigma[np.ix_(idx, idx)]
        r = resid[idx]
        try:
            L = linalg.cholesky(S, lower=True)
        except linalg.LinAlgError:
            out.append({"trial_id": t, "rows": len(idx), "log_density": np.nan})
            continue
        z = linalg.solve_triangular(L, r, lower=True)
        ld = float(-np.log(np.diag(L)).sum() - 0.5 * len(idx) * np.log(2 * np.pi) - 0.5 * z @ z)
        out.append({"trial_id": t, "rows": len(idx), "log_density": ld})
    return pd.DataFrame(out)


def heldout_calibration(d: pd.DataFrame, st: Setup) -> pd.DataFrame:
    """R5 (reporting): `response.calibration`'s class table on the held-out predictions (each environment
    once, its mean observed − predicted benefit, the SE over environments), pooled over the folds; with the
    gap in $/acre at the default revenue. Reported, not a criterion. On the log scale the observed
    proportional benefit e^y − 1 carries the plot noise as well as the field's spread, so it is compared
    with e^{η + (τ² + v)/2} − 1 (`pred_p_plots`), not the field's lognormal mean e^{η + τ²/2} − 1 alone
    (about 0.1 point for corn; fixed 2026-12-18)."""
    obs = d["obs_p"] if "obs_p" in d else d["yield_benefit"]
    pred = next((d[c] for c in ("pred_p_plots", "pred_p", "pred") if c in d), None)
    e = d.assign(
        _obs=obs.to_numpy(float),
        _pred=pred.to_numpy(float),
        _obs_u=(d["yield_treated"] - d["yield_check"]).to_numpy(float),
        _pred_u=(pred * d["yield_check"]).to_numpy(float),
    )
    env = e.groupby(["fold", "env"], sort=False).agg(
        obs=("_obs", "mean"), pred=("_pred", "mean"), check=("yield_check", "mean"),
        obs_units=("_obs_u", "mean"), pred_units=("_pred_u", "mean"), rows=("_obs", "size"),
        cls=("class", "first"),
    )  # fmt: skip
    env["gap"] = env["obs"] - env["pred"]
    env["gap_units"] = env["obs_units"] - env["pred_units"]
    t = response._bins(env, env["cls"].to_numpy(int), st.labels, response.THIN_CLASS)
    t["gap_dollars"] = t["gap"] * st.revenue
    t["se_dollars"] = t["se"] * st.revenue
    return t.drop(columns=["fails"]).rename(columns={"gated": "judged_if_gated"})


def ml_aic(pub: pm.Published, scale: str = "proportion") -> dict:
    """The published structure refitted by ML on all the rows (`pub.rows`): its AIC, and on the log scale
    the AIC of the implied proportional benefit (the Jacobian: + 2 Σ ln(1 + y) = + 2 Σ of the log
    responses), so the two scales compare on the same data (the form rule's last tie-break, `response.RULE`)."""
    from pipeline.fit.meta import fit_meta

    r, spec = pub.rows, pub.spec
    S = prepare.benefit_sampling_cov(r, variance="moderated")
    labels = prepare.random_groups(r, drop=False)
    slopes = {pm.slope_name(g, c): (labels[g], c) for g, c in spec.slopes}
    f = fit_meta(spec.design(r), r["yield_benefit"], r["published"], list(spec.random), S,
                 prepare.random_groups(r), cov="diagonal", slopes=slopes, method="ML")  # fmt: skip
    jac = 2 * float(r["yield_benefit"].sum()) if scale == "log" else 0.0
    return {"aic": f.aic, "aic_proportion_scale": f.aic + jac, "rows": int(f.n), "params": int(f.n_params)}


# ── challenger against incumbent (D35, R3) ──

SYMMETRIC_RULE = (
    "Challenger and incumbent are refitted on the same folds (`run_crop` with each one's `Setup`) and scored "
    "on the same held-out rows: the log predictive density per held-out trial, paired (the summed gain and "
    "its SE over trials), and C1–C5 for each. The incumbent's own failures and overrides are listed beside "
    "the result (`INCUMBENT_EXCEPTIONS`, and its C1–C5 failures). Credit for fixing a failure: a challenger "
    "that passes a criterion the incumbent fails, and fails none the incumbent passes, *fixes* it; for a form "
    "(`response.RULE`) a fix breaks a tie on the arbiter (within 2 paired SE) before ML AIC does, and never "
    "outweighs a clear loss (2 SE or more). For an adjustment or a moderator a fix is reported; its own rule "
    "(`response.TIERED_RULE`) decides. Set 2026-12-17 (D35, package 3) before any comparison it decides."
)
INCUMBENT_EXCEPTIONS = {  # the published models' recorded exceptions to the rules (review §2)
    "corn": [
        "form: the maintainer's choice against `response.RULE` (Q14, `corn.FORM_CHOICE`)",
        "D25: the skewed chance frozen, to be tested on the 2026 trials",
        "rules set after seeing results: D17's AIC tie-break, D19, D22, D23's prior, D30",
    ],
    "soybean": ["rules set after seeing results: D17's AIC tie-break, D19, D22, D23's prior"],
    "alfalfa": [
        "published miscalibrated by override (Q9, D32)",
        "rules set after seeing results: D19, D22, D23's prior, D32",
    ],
    "soybean-foliar": [
        "the plan's §3 choices decided after the first fit had been seen (D39); rules set after seeing "
        "results: the generics grouped (D38)",
    ],
}


def compare_runs(incumbent: dict, challenger: dict) -> dict:
    """R3 (`SYMMETRIC_RULE`): two `run_crop` results on the same folds. The paired per-trial log-density gain
    of the challenger (sum, SE over trials, trials), each one's C1–C5, the failures the challenger fixes and
    those it adds, and the incumbent's exceptions."""
    a = pd.DataFrame(incumbent["trial_scores"]).set_index(["year", "trial_id"])["log_density"]
    b = pd.DataFrame(challenger["trial_scores"]).set_index(["year", "trial_id"])["log_density"]
    dd = (b - a.reindex(b.index)).dropna()
    n = len(dd)
    gain = float(dd.sum())
    se = float(np.sqrt(n) * dd.std(ddof=1)) if n > 1 else float("nan")
    crit = ("C1", "C2", "C3", "C4", "C5")
    ja, jb = incumbent["judgement"], challenger["judgement"]
    fixes = [c for c in crit if not ja[c]["pass"] and jb[c]["pass"]]
    adds = [c for c in crit if ja[c]["pass"] and not jb[c]["pass"]]
    return {
        "rule": SYMMETRIC_RULE,
        "trials": n,
        "gain": gain,
        "gain_se": se,
        "gain_z": gain / se if se and np.isfinite(se) else float("nan"),
        "share_better": float((dd > 0).mean()) if n else float("nan"),
        "detectable": response.detectable(se) if np.isfinite(se) else float("nan"),
        "incumbent": {c: ja[c]["pass"] for c in crit},
        "challenger": {c: jb[c]["pass"] for c in crit},
        "fixes": fixes,
        "adds": adds,
        "fixes_failure": bool(fixes and not adds),
        "incumbent_exceptions": INCUMBENT_EXCEPTIONS.get(incumbent["crop"], []),
        "d_aic_proportion_scale": (
            challenger["aic_ml"]["aic_proportion_scale"] - incumbent["aic_ml"]["aic_proportion_scale"]
            if "aic_ml" in challenger and "aic_ml" in incumbent
            else float("nan")
        ),
    }


def form_verdict(cmp: dict) -> str:
    """For a form or scale (`SYMMETRIC_RULE`): 'challenger' or 'incumbent' when the leave-one-year-out
    gain is 2 paired SE or more either way, else the fix tie-break, else 'tie' (`response.RULE`'s remaining
    steps decide)."""
    g, se = cmp["gain"], cmp["gain_se"]
    if np.isfinite(se) and g >= response.TIE_SE * se:
        return "challenger"
    if np.isfinite(se) and -g >= response.TIE_SE * se:
        return "incumbent"
    if cmp["fixes_failure"]:
        return "challenger"
    if cmp["adds"] and not cmp["fixes"]:
        return "incumbent"
    return "tie"


def bootstrap_trials(
    stat: Callable[[np.ndarray], float], trials: np.ndarray, reps: int = BOOT, seed: int = SEED
) -> tuple[float, float]:
    """95% percentile interval of `stat(weights)` over a trial-cluster bootstrap: `stat` takes a per-row
    weight (how many times the row's trial was drawn)."""
    rng = np.random.default_rng(seed)
    labels, codes = np.unique(np.asarray(trials), return_inverse=True)
    vals = []
    for _ in range(reps):
        draw = rng.multinomial(len(labels), np.full(len(labels), 1 / len(labels)))
        vals.append(stat(draw[codes].astype(float)))
    v = np.asarray(vals, float)
    v = v[np.isfinite(v)]
    return (float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))) if len(v) else (np.nan, np.nan)


def null_gaps(pred, threshold, tau, sampling_var, published, draws: np.ndarray) -> np.ndarray:
    """C4's gap (mean published − mean implied chance) under the model: `draws` (rows × draws) are held-out
    residuals simulated from its own predictive covariance, each put through `deconvolve` and
    `implied_chance` as the observed ones are."""
    pred, c, tau, v0 = (np.asarray(a, float) for a in (pred, threshold, tau, sampling_var))
    b = draws.mean(0)
    k2 = (((draws - b) ** 2).mean(0) - v0.mean()) / np.mean(tau**2)
    kappa = np.sqrt(np.maximum(k2, 0.0))
    imp = implied_chance(pred[:, None], c[:, None], tau[:, None], b, kappa)
    return float(np.mean(published)) - imp.mean(0)


def null_p(gap: float, null: np.ndarray) -> float:
    """Two-sided p of `gap` in the simulated `null` (twice the smaller tail, the observed one counted)."""
    n = len(null) + 1
    return float(min(1.0, 2 * min((null >= gap).sum() + 1, (null <= gap).sum() + 1) / n))


# ── the model side ──


@contextmanager
def frozen_trend(flag: bool) -> Iterator[None]:
    """Every sampling covariance in the block uses the moderation trend decision `flag` (made once on all
    the data), instead of re-running its F test on each fold's rows."""
    orig = prepare.benefit_sampling_cov

    def patched(df, *args, trend=None, **kw):
        return orig(df, *args, trend=flag if trend is None else trend, **kw)

    prepare.benefit_sampling_cov = patched
    try:
        yield
    finally:
        prepare.benefit_sampling_cov = orig


@dataclass
class Setup:
    crop: str
    rows: pd.DataFrame  # every fit row (observed covariates)
    theta_rows: pd.DataFrame | None  # alfalfa: the rows θ comes from
    model: Callable[[pd.DataFrame, pd.DataFrame | None], pm.Published]
    published: list[str]  # the parameter file's programs
    costs: dict[str, float]  # total cost per priced program at the default application cost
    revenue: float  # default yield × price
    by: tuple[str, ...]
    cuts: list[float]
    labels: list[str]
    trend: bool
    form: str
    field_var: Callable[[np.ndarray], np.ndarray]  # the parameter file's field variance at a severity
    version: str  # the parameter file's
    # the parameter file's random-slope variances (D30): term → variance of a field's coefficient on it
    slope_var: dict[str, float] = field(default_factory=dict)
    # the response scale (`SCALES`): the proportional benefit, or the log response ratio (D35, package 6)
    scale: str = "proportion"
    published_scale: str = "proportion"  # the parameter file's `form.scale` (its field SD is on it)
    severity_max: float = (
        np.inf
    )  # the severity input's maximum: the published classes hold their trials at it (D44)


SCALES = prepare.SCALES
SCALE_NOTE = (
    "On the log scale the model is refitted on ln(1 + benefit) = ln(Y_t / Y_c), the same "
    "form, groupings, heterogeneity and V₀ (the delta method's variance at the unit's mean yield is exact for "
    "the log ratio). Scores are on the proportion scale where they compare with the incumbent: C1 and the "
    "held-out calibration use the lognormal mean, e^{η + τ²/2} − 1 (τ² the coefficients', θ's and the field's "
    "variance), against the observed benefit; the trial log density carries the Jacobian, −Σ ln(1 + y); the "
    "chance to break even is P(ln(1 + B) > ln(1 + c)), exact, so C3 and C4 judge the same events on either "
    "scale; C2 and C5 are judged on the model's own (log) scale. The decisions and ranking tables (section 4) "
    "price the class predictions as the API does (`published.class_economics`: the lognormal mean, the "
    "chance at ln(1 + c)), and the observed side of the decisions is the trials' mean proportional benefit. "
    "On a scale other than the parameter file's (`form.scale`) the published-field-SD diagnostic (section 7) "
    "is skipped: that field SD is on the other scale."
)


def published_scale(crop: str) -> str:
    """The parameter file's response scale (`form.scale`; D37)."""
    params = json.loads((PARAMS / f"{crop}.json").read_text())
    return (params.get("form") or {}).get("scale", "proportion")


def other_scale(scale: str) -> str:
    """The challenger's scale against an incumbent on `scale` (`--compare-scales`)."""
    return "proportion" if scale == "log" else "log"


def setup(crop: str, scale: str | None = None) -> Setup:
    """The published model's setup on `scale` (default the parameter file's, `published_scale`): the fit's
    rows with the response on it (`prepare.on_scale`), and the model refitted on them."""
    from pipeline.fit import alfalfa, corn, soybean, soybean_foliar

    params = json.loads((PARAMS / f"{crop}.json").read_text())
    pub_scale = (params.get("form") or {}).get("scale", "proportion")
    scale = scale or pub_scale
    if scale not in SCALES:
        raise ValueError(f"scale {scale!r}: one of {SCALES}")

    fj = json.loads((BUILD / crop / "fit.json").read_text())
    form_spec = fj["model"]["form"].get("spec")
    nuisance = fj["model"]["form"].get("nuisance") or []
    theta_rows = None
    if crop == "corn":
        rows = corn.fit_rows()

        def model(r, _t):
            return corn.published_model(r, form_spec, nuisance, gradients=False, scale=scale)

        sp = corn.spec(response.form_from_spec(form_spec), nuisance)
    elif crop == "soybean":
        rows = soybean.fit_rows()

        def model(r, _t):
            return soybean.published_model(r, form_spec, gradients=False, scale=scale)

        sp = soybean.spec(response.form_from_spec(form_spec))
    elif crop == "soybean-foliar":
        rows = soybean_foliar.fit_rows()

        def model(r, _t):
            return soybean_foliar.published_model(r, form_spec, nuisance, gradients=False, scale=scale)

        sp = soybean_foliar.spec(response.form_from_spec(form_spec), nuisance)
    elif crop == "alfalfa":
        rows, theta_rows = alfalfa.fit_rows()

        def model(r, t):
            return alfalfa.published_model(r, t, gradients=False)

        sp = alfalfa.spec()
    else:
        raise ValueError(crop)
    inp = params["inputs"]
    revenue = float(inp["yield"]["default"]) * float(inp["price"]["default"])
    appl = float(inp["application_cost"]["default"])
    product = default_costs(params["programs"])  # the catalog's default prices (D41)
    costs = {
        p["name"]: product[p["name"]] + appl * int(p["applications"])  # type: ignore[operator]
        for p in params["programs"]
        if product[p["name"]] is not None
    }
    trend = prepare.moderation(rows, scale="unit").trend is not None
    rows = prepare.on_scale(rows, scale)  # corn's and soybean's rows come on their own scale (D37)
    if scale == "log" and theta_rows is not None and "yield_benefit" in theta_rows:
        theta_rows = theta_rows.assign(yield_benefit=np.log1p(theta_rows["yield_benefit"].to_numpy(float)))
    return Setup(
        crop, rows.reset_index(drop=True), theta_rows, model, [p["name"] for p in params["programs"]], costs,
        revenue, tuple(sp.by), list(sp.cuts), list(sp.labels), trend, fj["model"]["form"]["expression"],
        published_field_var(params), params["version"],
        {t["name"]: float(t["field_variance"]) for t in params["form"]["terms"] if t.get("field_variance")},
        scale, pub_scale, float(inp[params["severity_input"]]["max"]),
    )  # fmt: skip


def env_class(rows: pd.DataFrame, by: Sequence[str], cuts: Sequence[float]) -> np.ndarray:
    """Per row, its environment's pressure class (the environment's mean non-treated severity over `rows`)."""
    sev = rows.groupby(list(by), dropna=False)["severity_check"].transform("mean").to_numpy(float)
    return response.class_codes(sev, cuts)


def env_key(rows: pd.DataFrame, by: Sequence[str]) -> np.ndarray:
    return rows[list(by)].apply(lambda r: "|".join(map(str, r)), axis=1).to_numpy()


def _training_cov(f) -> np.ndarray:
    n = f.n
    rs = f.row_scale if f.row_scale is not None else np.ones(n)
    V = f.V0.dense() + f.sigma2 * np.diag(rs**2)
    for g, labels in f.group_labels.items():
        V += f.group_var[g] * np.outer(rs, rs) * (labels[:, None] == labels[None, :])
    for g, (labels, col) in f.slope_labels.items():  # random slopes on groupings (D30)
        x = f.X[:, f.fixed.index(col)]
        V += f.slope_var[g] * np.outer(x, x) * (labels[:, None] == labels[None, :])
    return V


def _zmat(X: np.ndarray, codes: np.ndarray, ri: list[int], levels: int) -> np.ndarray:
    q = len(ri)
    Z = np.zeros((len(X), levels * q))
    for k, j in enumerate(ri):
        Z[np.arange(len(X)), codes * q + k] = X[:, j]
    return Z


def predict_heldout(
    pub: pm.Published, test: pd.DataFrame, V0_test: np.ndarray, variance: bool = True
) -> tuple[pd.DataFrame, np.ndarray]:
    """Per held-out row (module docstring): pred, basis, the variance parts (coefficients, θ, field,
    sampling) and the joint covariance of obs − pred over the rows. `test` has observed covariates.
    `variance=False`: the predictions only (the variance columns and covariance are not computed)."""
    f, spec = pub.fit, pub.spec
    fixed, ri = list(f.fixed), [list(f.fixed).index(c) for c in f.random]
    progs_fit = set(map(str, f.programs))
    test = test.reset_index(drop=True)
    tprogs = test["published"].astype(str).to_numpy()
    # θ: the program's training estimate, else the pooled mean
    theta, theta_var = {}, {}
    for k, tf in pub.thetas.items():
        th = pub.theta[k].copy()
        var = (pub.theta_se[k] ** 2).copy()
        pooled = float(np.exp(tf.mu))
        pooled_var = pooled**2 * (tf.tau**2 + tf.mu_se**2)
        for p in set(tprogs) - set(map(str, th.index)):
            th[p] = pooled
            var[p] = pooled_var
        theta[k], theta_var[k] = th, var

    def design(rows: pd.DataFrame, th: dict[str, pd.Series]) -> np.ndarray:
        return spec.design(spec.covariates(rows, th)).reindex(columns=fixed).fillna(0.0).to_numpy(float)

    Xt = design(test, theta)
    if not variance:
        coef = f.coefficients
        pred = np.array(
            [
                Xt[i] @ (coef.loc[p].to_numpy() if p in progs_fit else f.beta.to_numpy())
                for i, p in enumerate(tprogs)
            ]
        )
        return pd.DataFrame({"pred": pred}), np.empty((0, 0))
    Xr, y = f.X, f.y
    levels = sorted(map(str, np.unique(f.program_labels)))
    new = sorted(set(tprogs) - set(levels))
    all_levels = levels + new
    idx = {p: i for i, p in enumerate(all_levels)}
    L = len(all_levels)
    G = f.program_cov.to_numpy()
    Gb = np.kron(np.eye(L), G)
    Zr = _zmat(Xr, np.array([idx[str(p)] for p in f.program_labels]), ri, L)
    Zt = _zmat(Xt, np.array([idx[p] for p in tprogs]), ri, L)
    V = _training_cov(f) + Zr @ Gb @ Zr.T
    cf = linalg.cho_factor(V, lower=True, check_finite=False)
    ViX = linalg.cho_solve(cf, Xr, check_finite=False)
    M = np.linalg.inv(Xr.T @ ViX)
    beta = M @ (ViX.T @ y)
    k = Zt @ Gb @ Zr.T
    kVi = linalg.cho_solve(cf, k.T, check_finite=False).T
    A = Xt - kVi @ Xr
    cov_mm = Zt @ Gb @ Zt.T - kVi @ k.T + A @ M @ A.T
    pred = Xt @ beta + kVi @ (y - Xr @ beta)
    # checks: the BLUP prediction and its Henderson variance from the fit's coefficients
    infit = np.array([p in progs_fit for p in tprogs])
    coef_pred = np.array(
        [Xt[i] @ f.coefficients.loc[p].to_numpy() if infit[i] else Xt[i] @ beta for i, p in enumerate(tprogs)]
    )
    coef_var = np.array(
        [
            Xt[i] @ f.coefficient_cov[p].to_numpy() @ Xt[i] if infit[i] else np.nan
            for i, p in enumerate(tprogs)
        ]
    )
    check = {
        "max_abs_pred_diff": float(np.max(np.abs(pred - coef_pred))) if len(pred) else 0.0,
        "max_rel_var_diff": float(np.nanmax(np.abs(np.diag(cov_mm)[infit] / coef_var[infit] - 1)))
        if infit.any()
        else 0.0,
    }
    # θ by the delta method through every program's θ
    D = []
    dvar = []
    for kk in theta:
        for q in sorted(set(map(str, theta[kk].index)) & (progs_fit | set(tprogs))):
            dv = float(theta_var[kk][q])
            if not np.isfinite(dv) or dv <= 0:
                continue
            up = {m: s.copy() for m, s in theta.items()}
            dn = {m: s.copy() for m, s in theta.items()}
            up[kk][q] += THETA_H
            dn[kk][q] -= THETA_H
            d = np.zeros(len(test))
            own = tprogs == q
            if own.any():
                dXt = (design(test[own], up) - design(test[own], dn)) / (2 * THETA_H)
                b_own = f.coefficients.loc[q].to_numpy() if q in progs_fit else beta
                d[own] += dXt @ b_own
            if q in progs_fit:
                J = (f.coefficients_at(design(pub.rows, up)) - f.coefficients_at(design(pub.rows, dn))) / (
                    2 * THETA_H
                )
                for p in set(tprogs[infit]):
                    s = tprogs == p
                    d[s] += Xt[s] @ J.loc[p].to_numpy()
            D.append(d)
            dvar.append(dv)
    D = np.array(D).T if D else np.zeros((len(test), 0))
    cov_theta = (D * np.asarray(dvar)) @ D.T
    # field: each grouping's shared effect (the held-out year's, its sites', its trials'…) and the residual,
    # scaled by the heterogeneity function. A site or program × site seen in training is taken as new, as
    # the API takes a grower's field: its effect is not predicted from the training trials there.
    sev = prepare.unit_severity(test)
    s = f.field_sd_at(sev) / f.field_sd
    labels = prepare.random_groups(test, drop=False)
    cov_field = f.sigma2 * np.diag(s**2)
    for g, var in f.group_var.items():
        lab = labels[g]
        cov_field = cov_field + var * np.outer(s, s) * (lab[:, None] == lab[None, :])
    for g, c in spec.slopes:  # random slopes on groupings (D30): new levels, as the intercepts
        lab, x = labels[g], Xt[:, fixed.index(c)]
        cov_field = cov_field + f.slope_var[pm.slope_name(g, c)] * np.outer(x, x) * (
            lab[:, None] == lab[None, :]
        )
    Sigma = cov_mm + cov_theta + cov_field + V0_test
    out = pd.DataFrame(
        {
            "pred": pred,
            "basis": np.where(infit, "program", "mean (program not in training)"),
            "var_coef": np.diag(cov_mm),
            "var_theta": np.diag(cov_theta),
            "var_field": np.diag(cov_field),
            "var_sampling": np.diag(V0_test),
            "severity_unit": sev,
            # each published term's value, for the published random slopes' variance (D30, `_pf`)
            **{f"x:{c}": Xt[:, fixed.index(c)] for c in fixed},
        }
    )
    out.attrs["check"] = check
    return out, Sigma


def as_served(d: pd.DataFrame) -> np.ndarray:
    """Per row, whether its prediction is one the calculator gives: every term of `SERVED_AT` in the model
    at the value the API holds it at (corn's inoculated trials are not: the API answers for natural
    infection). Alfalfa's unlabelled cutting interval is not among them: nearly every trial has it."""
    ok = np.ones(len(d), bool)
    for t, value in SERVED_AT.items():
        if f"x:{t}" in d:
            ok &= d[f"x:{t}"].to_numpy(float) == value
    return ok


def c3_rows(thr: pd.DataFrame) -> pd.DataFrame:
    """The cases C3 scores (`C3_SERVED_FROM`): every one before 2026, those predicted as served from it on."""
    return thr[thr["served"] | (thr["year"] < C3_SERVED_FROM)]


def simulate_residuals(Sigma: np.ndarray, year: int, draws: int = NULL_DRAWS) -> np.ndarray:
    """rows × draws of a fold's observed − predicted from the model's joint predictive covariance (`Sigma`,
    `predict_heldout`: what the year's rows, trials, sites and the coefficients' errors share included).
    Seeded by the year, so the folds' order and number of processes don't matter."""
    w, U = np.linalg.eigh(Sigma)
    rng = np.random.default_rng([SEED, year])
    return ((U * np.sqrt(np.maximum(w, 0.0))) @ rng.standard_normal((len(w), draws))).astype(np.float32)


# ── one crop ──


def run_crop(crop: str, years: Sequence[int] | None = None, st: Setup | None = None) -> dict:
    """Every fold (`years`: only those held out), and the summaries. `st`: a challenger's setup in place of
    the published model's (`setup`), for `compare_runs`."""
    from pipeline.fit.report import _clean

    st = st or setup(crop)
    rows = st.rows
    S_all = prepare.benefit_sampling_cov(rows, variance="moderated", trend=st.trend)
    cls_all = env_class(rows, st.by, st.cuts)
    with frozen_trend(st.trend):
        full = st.model(rows, st.theta_rows)
    full_rank = rank_table(full, st)

    def one_fold(fold: tuple[int, np.ndarray, np.ndarray]) -> dict:
        year, tr, te = fold
        thr_rows = []
        th_rows = None if st.theta_rows is None else st.theta_rows[st.theta_rows["year"] != year]
        with frozen_trend(st.trend):
            pub = st.model(rows[tr].reset_index(drop=True), th_rows)
        test = rows[te].reset_index(drop=True)
        ok = np.isfinite(test["yield_benefit"].to_numpy(float))
        V0 = S_all.subset(te).dense()
        pr, Sigma = predict_heldout(pub, test, V0)
        free = prepare.moderation(rows[tr], scale="unit").trend is not None
        check = {"year": year, **pr.attrs["check"], "trend_if_free": free, "trend_frozen": st.trend}
        d = pd.concat([test, pr], axis=1)
        d["class"] = cls_all[te]
        d["env"] = env_key(test, st.by)
        d["fold"] = year
        d["in_sample_pred"] = predict_heldout(full, test, V0, variance=False)[0]["pred"].to_numpy()
        d["tau2"] = d["var_coef"] + d["var_theta"] + d["var_field"]
        d["sd_obs"] = np.sqrt(np.diag(Sigma))
        d["resid"] = d["yield_benefit"] - d["pred"]
        d["z"] = d["resid"] / d["sd_obs"]
        # the same rows with the published field SD in place of the fold's (R7; `_pf`)
        d["var_field_pf"] = st.field_var(d["severity_unit"].to_numpy(float)) + sum(
            v * d[f"x:{t}"].to_numpy(float) ** 2 for t, v in st.slope_var.items()
        )
        if st.scale != st.published_scale:  # the published field SD is on the other scale: not comparable
            d["var_field_pf"] = d["var_field"]
        d["tau2_pf"] = d["var_coef"] + d["var_theta"] + d["var_field_pf"]
        # the proportion scale (the lognormal mean on the log scale)
        if st.scale == "log":
            d["obs_p"] = np.expm1(d["yield_benefit"])
            d["pred_p"] = np.expm1(d["pred"] + d["tau2"] / 2)
            # what the plots' observed proportional benefit averages to: the plot noise has its own Jensen
            # term (`heldout_calibration`)
            d["pred_p_plots"] = np.expm1(d["pred"] + (d["tau2"] + d["var_sampling"]) / 2)
        else:
            d["obs_p"], d["pred_p"] = d["yield_benefit"], d["pred"]
        d["resid_p"] = d["obs_p"] - d["pred_p"]
        d["sd_obs_pf"] = np.sqrt(d["tau2_pf"] + d["var_sampling"])
        d["served"] = as_served(d)
        d = d[ok].reset_index(drop=True)
        Sigma = Sigma[np.ix_(ok, ok)]
        draws = simulate_residuals(Sigma, year)
        ts = trial_log_density(d, Sigma).assign(year=year)
        if st.scale == "log":  # the density of the proportional benefit: the Jacobian of y = e^x − 1
            jac = d.groupby("trial_id", sort=False)["yield_benefit"].sum()
            ts["log_density"] = ts["log_density"] - ts["trial_id"].map(jac).to_numpy()
        # the year's trial-weighted mean residual and its model SD
        w = 1 / d.groupby("trial_id")["trial_id"].transform("size").to_numpy() / d["trial_id"].nunique()
        year_out = {
            "year": year,
            "trials": int(d["trial_id"].nunique()),
            "rows": len(d),
            "mean_resid": float(w @ d["resid"].to_numpy()),
            "model_sd": float(np.sqrt(w @ Sigma @ w)),
            "mean_z_rows": float(d["z"].mean()),
        }
        # thresholds
        train = rows[tr & rows["published"].isin(st.published).to_numpy()]
        train_cls = cls_all[tr & rows["published"].isin(st.published).to_numpy()]
        for name, c in [("program cost", None), *[(f"{g:.0%} of value", g) for g in THRESHOLD_GRID]]:
            cc = d["published"].map(st.costs) / st.revenue if c is None else pd.Series(c, index=d.index)
            if st.scale == "log":  # the same event on the log scale
                cc = np.log1p(cc)
            sel = cc.notna().to_numpy()
            e = d[sel]
            cv = cc[sel].to_numpy(float)
            thr_rows.append(
                pd.DataFrame(
                    {
                        "threshold": name,
                        "row": e.index.to_numpy(),  # in the fold's rows; `run_crop` makes it the run's
                        "served": e["served"].to_numpy(),
                        "env": f"{year}|" + e["env"].astype(str).to_numpy(),
                        "c": cv,
                        "year": year,
                        "trial_id": e["trial_id"].to_numpy(),
                        "published": e["published"].to_numpy(),
                        "class": e["class"].to_numpy(),
                        "p_obs": norm.sf(cv, e["pred"], e["sd_obs"]),
                        "p_pub": norm.sf(cv, e["pred"], np.sqrt(e["tau2"])),
                        "p_post": posterior_chance(e["yield_benefit"], e["pred"], e["tau2"], e["var_sampling"], cv),
                        "p_obs_pf": norm.sf(cv, e["pred"], e["sd_obs_pf"]),
                        "p_pub_pf": norm.sf(cv, e["pred"], np.sqrt(e["tau2_pf"])),
                        "p_post_pf": posterior_chance(e["yield_benefit"], e["pred"], e["tau2_pf"], e["var_sampling"], cv),
                        "tau_pf": np.sqrt(e["tau2_pf"].to_numpy()),
                        "paid": (e["yield_benefit"].to_numpy() > cv).astype(float),
                        "clim": climatology(train["yield_benefit"].to_numpy(), train_cls, cv, e["class"].to_numpy()),
                        "pred": e["pred"].to_numpy(),
                        "tau": np.sqrt(e["tau2"].to_numpy()),
                        "var_sampling": e["var_sampling"].to_numpy(),
                        "resid": e["resid"].to_numpy(),
                    }
                )
            )  # fmt: skip
        return {
            "d": d,
            "thr": pd.concat(thr_rows, ignore_index=True),
            "draws": draws,
            "decisions": decision_table(pub, d, st, year),
            "ranks": rank_table(pub, st).assign(year=year),
            "year_out": year_out,
            "check": check,
            "trial_scores": ts,
        }

    published = rows["published"].isin(st.published).to_numpy()
    folds = [
        (year, tr, te & published)
        for year, tr, te in year_folds(rows["year"].to_numpy())
        if (years is None or year in years) and (te & published).any()
    ]
    # independent refits: side by side with CPN_FIT_WORKERS (`pool`); the numbers are the serial run's
    *out, aic = pool.each(lambda f: ml_aic(full, st.scale) if f is None else one_fold(f), [*folds, None])
    long = pd.concat([o["d"] for o in out], ignore_index=True)
    offsets = np.cumsum([0, *[len(o["d"]) for o in out]])
    thr = pd.concat([o["thr"].assign(row=o["thr"]["row"] + k) for o, k in zip(out, offsets, strict=False)],
                    ignore_index=True)  # fmt: skip
    years_out = [o["year_out"] for o in out]
    one_year = years is not None and len(years_out) == 1
    res = summarise(
        st, long, thr, pd.concat([o["decisions"] for o in out]), pd.concat([o["ranks"] for o in out]),
        full_rank, years_out, [o["check"] for o in out], one_year, np.vstack([o["draws"] for o in out]),
    )  # fmt: skip
    res["trial_scores"] = pd.concat([o["trial_scores"] for o in out], ignore_index=True).to_dict("records")
    res["scale"] = st.scale
    res["published_scale"] = st.published_scale
    res["aic_ml"] = aic
    res["calibration_heldout"] = _clean(heldout_calibration(long, st))
    return res


def rank_table(pub: pm.Published, st: Setup) -> pd.DataFrame:
    """Per class × priced program in the fit: the API's class prediction (the mixture over the class's
    training environments, each held at the severity input's maximum, D44) at the default inputs, priced:
    expected net and the chance to break even."""
    progs = [p for p in st.published if p in set(map(str, pub.fit.programs)) and p in st.costs]
    keep = [j for j, s in enumerate(pub.classes.severities) if len(s)]
    if not progs or not keep:
        return pd.DataFrame(columns=["program", "class", "net", "p_breakeven"])
    held = [[min(x, st.severity_max) for x in s] for s in pub.classes.severities]
    pub = replace(pub, classes=replace(pub.classes, severities=held))
    preds = pm.class_predictions(pub, progs)
    preds = preds[preds["class"].isin([pub.classes.labels[j] for j in keep])]
    eco = pm.class_economics(preds, {p: st.costs[p] for p in progs}, st.revenue, st.scale)
    return eco[["program", "class", "benefit", "net", "p_breakeven"]].reset_index(drop=True)


def decision_table(pub: pm.Published, d: pd.DataFrame, st: Setup, year: int) -> pd.DataFrame:
    """Per class × priced program with held-out trials: whether the training model says it pays (expected
    net > 0 at the defaults, the class mixture), against whether it paid on average over the year's trials
    of the class (each trial's mean benefit, then their mean, priced)."""
    rk = rank_table(pub, st).set_index(["program", "class"])
    out = []
    for (p, j), g in d[d["published"].isin(st.costs)].groupby(["published", "class"]):
        lab = st.labels[int(j)]
        tm = g.groupby("trial_id")["obs_p" if "obs_p" in g else "yield_benefit"].mean()  # proportional
        obs_net = float(tm.mean()) * st.revenue - st.costs[p]
        key = (p, lab)
        out.append(
            {
                "year": year,
                "class": lab,
                "program": p,
                "trials": len(tm),
                "basis": g["basis"].iloc[0],
                "predicted_net": float(rk.loc[key, "net"]) if key in rk.index else np.nan,
                "observed_net": obs_net,
            }
        )
    t = pd.DataFrame(out)
    if len(t):
        t["says_pays"] = np.where(t["predicted_net"].notna(), t["predicted_net"] > 0, np.nan)
        t["paid"] = t["observed_net"] > 0
    return t


# ── summaries ──


def _class_name(st: Setup, j) -> str:
    return st.labels[int(j)]


def point_table(d: pd.DataFrame, st: Setup, by: str | None) -> pd.DataFrame:
    groups = [("all", d)] if by is None else [(k, g) for k, g in d.groupby(by)]
    out = []
    for k, g in groups:
        bias, se, nt = clustered_mean(g["resid"].to_numpy(), g["trial_id"].to_numpy())
        out.append(
            {
                "group": _class_name(st, k) if by == "class" else k,
                "rows": len(g),
                "trials": nt,
                "environments": int(g["env"].nunique()),
                "observed": float(g["yield_benefit"].mean()),
                "predicted": float(g["pred"].mean()),
                "bias": bias,
                "bias_se": se,
                "rmse": float(np.sqrt((g["resid"] ** 2).mean())),
                "rows_mean_basis": int((g["basis"] != "program").sum()),
            }
        )
    return pd.DataFrame(out)


def spread_table(d: pd.DataFrame, st: Setup, by: str | None) -> pd.DataFrame:
    groups = [("all", d)] if by is None else [(k, g) for k, g in d.groupby(by)]
    out = []
    for k, g in groups:
        z2, z2se, _ = clustered_mean(g["z"].to_numpy() ** 2, g["trial_id"].to_numpy())
        mz, mzse, _ = clustered_mean(g["z"].to_numpy(), g["trial_id"].to_numpy())
        row = {
            "group": _class_name(st, k) if by == "class" else k,
            "rows": len(g),
            "environments": int(g["env"].nunique()),
            "mean_z": mz,
            "mean_z_se": mzse,
            "z2": z2,
            "z2_se": z2se,
        }
        for lv in LEVELS:
            inside = (np.abs(g["z"]) <= norm.ppf(0.5 + lv / 2)).astype(float).to_numpy()
            c, cse, _ = clustered_mean(inside, g["trial_id"].to_numpy())
            row[f"cover{int(lv * 100)}"] = c
            row[f"cover{int(lv * 100)}_se"] = cse
        row["sd_coef"] = float(np.sqrt(g["var_coef"].mean()))
        row["sd_theta"] = float(np.sqrt(g["var_theta"].mean()))
        row["sd_field"] = float(np.sqrt(g["var_field"].mean()))
        row["sd_sampling"] = float(np.sqrt(g["var_sampling"].mean()))
        out.append(row)
    return pd.DataFrame(out)


def brier_table(thr: pd.DataFrame, st: Setup, by: str | None) -> pd.DataFrame:
    groups = [("all", thr)] if by is None else [(k, g) for k, g in thr.groupby(by)]
    out = []
    for k, g in groups:
        p, y, c = g["p_obs"].to_numpy(), g["paid"].to_numpy(), g["clim"].to_numpy()
        tr = g["trial_id"].to_numpy()

        def bss(w, p=p, y=y, c=c):
            b0 = (w * (c - y) ** 2).sum()
            return float(1 - (w * (p - y) ** 2).sum() / b0) if b0 > 0 else np.nan

        lo, hi = bootstrap_trials(bss, tr)
        out.append(
            {
                "group": _class_name(st, k) if by == "class" else k,
                "rows": len(g),
                "trials": int(g["trial_id"].nunique()),
                "predicted": float(p.mean()),
                "observed": float(y.mean()),
                "climatology": float(c.mean()),
                "brier": brier(p, y),
                "brier_climatology": brier(c, y),
                "skill": brier_skill(p, y, c),
                "skill_lo95": lo,
                "skill_hi95": hi,
            }
        )
    return pd.DataFrame(out)


def chance_table(thr: pd.DataFrame, st: Setup, draws: np.ndarray) -> pd.DataFrame:
    """C4: per class, at the default costs, over the rows predicted as served (`as_served`): mean published
    chance, the chance implied by the held-out residuals without plot noise (bias, κ), and the posterior
    check; a trial bootstrap of the gap; and the gap's distribution under the model (`draws`, rows of the
    run × draws: `simulate_residuals`): its central 95%, the gap's p in it, and how often a correct model's
    gap passes `CHANCE_TOL` and its κ comes out 0 (`null_over_tol`, `null_kappa_zero`)."""
    g0 = thr[(thr["threshold"] == "program cost") & thr["served"]]
    out = []
    for j, g in [("all", g0), *list(g0.groupby("class"))]:
        r, v0, tau = g["resid"].to_numpy(), g["var_sampling"].to_numpy(), g["tau"].to_numpy()
        pred, c, pub = g["pred"].to_numpy(), g["c"].to_numpy(), g["p_pub"].to_numpy()
        b, kap = deconvolve(r, v0, tau**2)
        imp = implied_chance(pred, c, tau, b, kap)

        def gap(w, r=r, v0=v0, tau=tau, pred=pred, c=c, pub=pub):
            if w.sum() == 0:
                return np.nan
            bw = float((w * r).sum() / w.sum())
            k2 = ((w * (r - bw) ** 2).sum() / w.sum() - (w * v0).sum() / w.sum()) / (
                (w * tau**2).sum() / w.sum()
            )
            iw = implied_chance(pred, c, tau, bw, float(np.sqrt(max(k2, 0.0))))
            return float((w * (pub - iw)).sum() / w.sum())

        lo, hi = bootstrap_trials(gap, g["trial_id"].to_numpy())
        R = draws[g["row"].to_numpy()].astype(float)
        null = null_gaps(pred, c, tau, v0, pub, R)
        out.append(
            {
                "class": "all" if j == "all" else _class_name(st, j),
                "rows": len(g),
                "trials": int(g["trial_id"].nunique()),
                "environments": int(g["env"].nunique()),
                "published": float(pub.mean()),
                "implied": float(imp.mean()),
                "gap": float(pub.mean() - imp.mean()),
                "gap_lo95": lo,
                "gap_hi95": hi,
                "null_lo95": float(np.quantile(null, 0.025)),
                "null_hi95": float(np.quantile(null, 0.975)),
                "null_p": null_p(float(pub.mean() - imp.mean()), null),
                "null_over_tol": float((np.abs(null) > CHANCE_TOL).mean()),
                "null_kappa_zero": float((R.var(0) <= v0.mean()).mean()),
                "bias": b,
                "kappa": kap,
                "posterior": float(g["p_post"].mean()),
                "observed_with_noise": float(g["paid"].mean()),
            }
        )
    return pd.DataFrame(out)


def served_reliability(thr: pd.DataFrame, draws: np.ndarray) -> pd.DataFrame:
    """`reliability` over the rows predicted as served, with each bin's gap against a correct model's
    (`draws`): its central 95% and the gap's p (`null_p`; per bin, not corrected for looking at several)."""
    t = thr[thr["served"]]
    p = t["p_obs"].to_numpy()
    out = reliability(p, t["paid"].to_numpy(), t["trial_id"].to_numpy(), year=t["year"].to_numpy())
    lo = np.array([float(b.split("–")[0]) for b in out["bin"]])
    null = [
        _null_reliability(t[(p >= a - 1e-9) & ((p < b - 1e-9) | (b >= 1))], draws)
        for a, b in zip(lo, lo + 0.1, strict=True)
    ]
    return out.assign(
        null_lo95=[float(np.quantile(g, 0.025)) for g in null],
        null_hi95=[float(np.quantile(g, 0.975)) for g in null],
        null_p=[null_p(gap, g) for gap, g in zip(out["gap"], null, strict=True)],
    )


def _null_reliability(t: pd.DataFrame, draws: np.ndarray) -> np.ndarray:
    """Per draw, the share of `t`'s cases that clear their threshold less their mean predicted chance."""
    margin = (t["c"] - t["pred"]).to_numpy()[:, None]
    return (draws[t["row"].to_numpy()] > margin).mean(0) - t["p_obs"].mean()


def high_chances(thr: pd.DataFrame, draws: np.ndarray, at: float = HIGH_CHANCE) -> dict | None:
    """The cases given a chance of `at` or more, among the rows predicted as served: how often they paid (a
    trial's own result, plot noise included), against a correct model's. The About page quotes it."""
    t = thr[thr["served"] & (thr["p_obs"] >= at)]
    if t.empty:
        return None
    gap = float((t["paid"] - t["p_obs"]).mean())
    return {
        "from": at,
        "cases": len(t),
        "trials": int(t["trial_id"].nunique()),
        "predicted": float(t["p_obs"].mean()),
        "paid": float(t["paid"].mean()),
        "null_p": null_p(gap, _null_reliability(t, draws)),
    }


def year_adjusted(d: pd.DataFrame) -> np.ndarray:
    """Per row, its residual minus the mean residual of the *other* programs' rows in the same held-out year
    and class (NaN where there are none): how far the program missed beyond what that year did to every
    program in the class."""
    key = d["fold"].astype(str) + "|" + d["class"].astype(str)
    tot = d.groupby(key)["resid"].transform("sum")
    n = d.groupby(key)["resid"].transform("size")
    own_key = key + "|" + d["published"].astype(str)
    own_tot = d.groupby(own_key)["resid"].transform("sum")
    own_n = d.groupby(own_key)["resid"].transform("size")
    other = (tot - own_tot) / (n - own_n).replace(0, np.nan)
    return (d["resid"] - other).to_numpy(float)


def program_table(d: pd.DataFrame, st: Setup) -> pd.DataFrame:
    out = []
    d = d.assign(resid_adj=year_adjusted(d))
    for (p, j), g in d.groupby(["published", "class"]):
        m, se, k = clustered_mean(g["resid"].to_numpy(), g["trial_id"].to_numpy())
        ma, sea, _ = clustered_mean(g["resid_adj"].to_numpy(), g["trial_id"].to_numpy())
        out.append(
            {
                "program": p,
                "class": _class_name(st, j),
                "trials": k,
                "years": int(g["year"].nunique()),
                "observed": float(g["yield_benefit"].mean()),
                "predicted": float(g["pred"].mean()),
                "in_sample_predicted": float(g["in_sample_pred"].mean()),
                "resid": m,
                "se": se,
                "z": m / se if se and se > 0 else np.nan,
                "resid_vs_year": ma,
                "z_vs_year": ma / sea if sea and sea > 0 else np.nan,
                "rows_mean_basis": int((g["basis"] != "program").sum()),
            }
        )
    t = pd.DataFrame(out)
    t["flag"] = np.where(
        (t["trials"] >= 3) & (t["z"].abs() > 2),
        np.where(t["resid"] < 0, "over-predicted", "under-predicted"),
        "",
    )
    return t


def program_overall(d: pd.DataFrame) -> pd.DataFrame:
    """Per program across every class and fold: mean residual, its trial-clustered SE and the share of
    folds where it was over-predicted (mean residual < 0)."""
    out = []
    for p, g in d.groupby("published"):
        m, se, k = clustered_mean(g["resid"].to_numpy(), g["trial_id"].to_numpy())
        fold = g.groupby("fold")["resid"].mean()
        out.append({"program": p, "trials": k, "folds": len(fold), "resid": m, "se": se,
                    "z": m / se if se and se > 0 else np.nan, "folds_over": int((fold < 0).sum())})  # fmt: skip
    return pd.DataFrame(out).sort_values("z")


def ranking_summary(ranks: pd.DataFrame, full: pd.DataFrame, st: Setup) -> tuple[pd.DataFrame, pd.DataFrame]:
    out, tops = [], []
    for (year, lab), g in ranks.groupby(["year", "class"]):
        f = full[full["class"] == lab].set_index("program")["net"]
        g = g.set_index("program")["net"]
        common = g.index.intersection(f.index)
        rho = float(spearmanr(g[common], f[common]).statistic) if len(common) >= 3 else np.nan
        out.append({"year": year, "class": lab, "programs": len(common), "spearman_vs_full": rho,
                    "top": g.idxmax(), "top_full": f.idxmax() if len(f) else None,
                    "pays": int((g > 0).sum())})  # fmt: skip
    t = pd.DataFrame(out)
    for lab, g in t.groupby("class"):
        for prog, n in g["top"].value_counts().items():
            tops.append({"class": lab, "program": prog, "folds_top": int(n), "folds": len(g)})
    return t, pd.DataFrame(tops)


def decision_summary(dec: pd.DataFrame, st: Setup) -> pd.DataFrame:
    out = []
    dec = dec[dec["says_pays"].notna()]
    for lab in st.labels:
        g = dec[dec["class"] == lab]
        if g.empty:
            continue
        sp = g["says_pays"].astype(bool)
        out.append(
            {
                "class": lab,
                "program_years": len(g),
                "trials": int(g["trials"].sum()),
                "says_pays": int(sp.sum()),
                "says_pays_and_paid": int((sp & g["paid"]).sum()),
                "says_not_and_paid": int((~sp & g["paid"]).sum()),
                "says_not": int((~sp).sum()),
                "agree": float((sp == g["paid"]).mean()),
                "agree_trial_weighted": float(((sp == g["paid"]) * g["trials"]).sum() / g["trials"].sum()),
            }
        )
    return pd.DataFrame(out)


def bins_by_year(thr: pd.DataFrame, bins: Sequence[str], edges: Sequence[float] = P_BINS) -> pd.DataFrame:
    """For the named bins of predicted chance (those that miss): per held-out year, the rows, trials, mean
    predicted chance and the share that paid."""
    p = thr["p_obs"].to_numpy(float)
    b = np.clip(np.digitize(p, edges[1:-1], right=False), 0, len(edges) - 2)
    names = np.array([f"{edges[j]:.1f}–{edges[j + 1]:.1f}" for j in b])
    out = []
    for name in bins:
        for year, g in thr[names == name].groupby("year"):
            out.append(
                {
                    "bin": name,
                    "year": year,
                    "rows": len(g),
                    "trials": int(g["trial_id"].nunique()),
                    "predicted": float(g["p_obs"].mean()),
                    "paid": float(g["paid"].mean()),
                }
            )
    return pd.DataFrame(out, columns=["bin", "year", "rows", "trials", "predicted", "paid"])


def judge(st: Setup, res: dict, one_year: bool = False) -> dict:
    """The criteria (`CRITERIA`) on the results."""
    pc = pd.DataFrame(res["point_by_class"]).rename(columns={"group": "class"})
    sc = pd.DataFrame(res["spread_by_class"]).rename(columns={"group": "class"})
    sa = res["spread_all"][0]
    judged = pc["environments"] >= MIN_JUDGED
    c1_fail = pc[judged & (pc["bias"].abs() > BIAS_POINTS) & (pc["bias"].abs() > BIAS_SE * pc["bias_se"])]
    z2_bad = sc[(sc["environments"] >= MIN_JUDGED) & ((sc["z2"] < Z2_RANGE[0]) | (sc["z2"] > Z2_RANGE[1]))]
    c2 = bool(
        COVER_95[0] <= sa["cover95"] <= COVER_95[1]
        and COVER_80[0] <= sa["cover80"] <= COVER_80[1]
        and z2_bad.empty
    )
    ba = res["brier_all"][0]
    rel = pd.DataFrame(res["reliability"])
    c3 = bool(ba["skill"] >= BSS_MIN and not rel["misses"].any())
    ch = pd.DataFrame(res["chance_by_class"])
    ch = ch[ch["class"] != "all"]
    chj = ch[ch["environments"] >= MIN_JUDGED]  # those with rows predicted as served
    c4_limit = CHANCE_P / max(len(chj), 1)
    c4_fail = chj[(chj["gap"].abs() > CHANCE_TOL) & (chj["null_p"] < c4_limit)]
    yt = res["year_test"]
    c5 = bool(abs(yt["z"][0]) <= YEAR_Z_2026) if one_year else bool(yt["p"] >= YEAR_P)
    out = {
        "judged_classes": list(pc.loc[judged, "class"]),
        "C1": {"pass": c1_fail.empty, "failing": c1_fail["class"].tolist()},
        "C2": {
            "pass": c2,
            "cover95": sa["cover95"],
            "cover80": sa["cover80"],
            "z2_outside": z2_bad["class"].tolist(),
        },
        "C3": {"pass": c3, "skill": ba["skill"], "bins_missing": rel.loc[rel["misses"], "bin"].tolist()},
        "C4": {
            "pass": c4_fail.empty,
            "failing": c4_fail["class"].tolist(),
            "judged": chj["class"].tolist(),
            "p": dict(zip(chj["class"], chj["null_p"].round(4), strict=True)),
            "p_limit": round(c4_limit, 4),
        },
        "C5": {"pass": c5, "p": yt["p"], "z": yt["z"]},
    }
    out["verdict"] = "pass" if all(out[c]["pass"] for c in ("C1", "C2", "C3", "C4", "C5")) else "fail"
    out["failed"] = [c for c in ("C1", "C2", "C3", "C4", "C5") if not out[c]["pass"]]
    return out


def summarise(
    st, d, thr, dec, ranks, full_rank, years_out, checks, one_year: bool, draws: np.ndarray
) -> dict:
    from pipeline.fit.report import _clean

    yr = pd.DataFrame(years_out)
    yt = year_test(yr["mean_resid"].to_numpy(), yr["model_sd"].to_numpy())
    yr["z"] = yt["z"]
    rk, tops = ranking_summary(ranks, full_rank, st)
    t3 = c3_rows(thr)
    dp = d.assign(resid=d["resid_p"], yield_benefit=d["obs_p"], pred=d["pred_p"]) if "resid_p" in d else d
    res = {
        "crop": st.crop,
        "criteria": CRITERIA,
        "frozen": {
            "form": st.form,
            "moderation_trend": st.trend,
            "het_k": prepare.HET_K,
            "class_cuts": st.cuts,
            "published_programs": st.published,
            "validated": "the REML fit (published.fit) per fold; the parameter files carry the Bayesian posterior, "
            "checked against REML at publishing (coefficients and field SD); `published_field_sd` scores the "
            "same rows with the published field SD (a diagnostic)",
        },
        "defaults": {"revenue": st.revenue, "costs": st.costs, "threshold_grid": list(THRESHOLD_GRID)},
        "folds": yr,
        "checks": checks,
        "point_all": point_table(dp, st, None),
        "point_by_class": point_table(dp, st, "class"),
        "point_by_year": point_table(dp, st, "year"),
        "point_by_year_class": point_table(dp.assign(yc=dp["year"].astype(str) + " · " + dp["class"].map(lambda j: st.labels[j])), st, "yc"),
        "spread_all": spread_table(d, st, None),
        "spread_by_class": spread_table(d, st, "class"),
        "spread_by_year": spread_table(d, st, "year"),
        "brier_all": brier_table(t3, st, None),
        "brier_by_threshold": brier_table(t3, st, "threshold"),
        "brier_by_class": brier_table(t3, st, "class"),
        "reliability": reliability(t3["p_obs"].to_numpy(), t3["paid"].to_numpy(), t3["trial_id"].to_numpy(),
                                   year=t3["year"].to_numpy()),
        "reliability_cost": reliability(
            *(t3.loc[t3["threshold"] == "program cost", c].to_numpy() for c in ("p_obs", "paid", "trial_id")),
            year=t3.loc[t3["threshold"] == "program cost", "year"].to_numpy(),
        ),
        "chance_by_year": chance_by_year(t3["p_obs"].to_numpy(), t3["paid"].to_numpy(), t3["year"].to_numpy(),
                                         t3["trial_id"].to_numpy()),
        "chance_by_class": chance_table(thr, st, draws),
        # the chances users are given (corn: natural infection), beside C3's over every row; a diagnostic
        "reliability_served": served_reliability(thr, draws),
        "high_chances": high_chances(thr, draws),
        "decisions": decision_summary(dec, st),
        "decisions_detail": dec,
        "ranking": rk,
        "ranking_top": tops,
        "full_ranking": full_rank,
        "programs": program_table(d, st),
        "programs_overall": program_overall(d),
        "year_test": yt,
    }  # fmt: skip
    res["year_gap"] = year_gap(res["chance_by_year"]["gap"].to_numpy())
    rel = res["reliability"]
    miss = [b for b, m in zip(rel["bin"], rel["misses"], strict=True) if m]
    res["missed_bins_by_year"] = bins_by_year(t3, miss)
    # the published field SD in place of each fold's (R7): C2 to C4 again, a diagnostic
    alt_d = d.assign(var_field=d["var_field_pf"], z=d["resid"] / d["sd_obs_pf"])
    alt_thr = thr.assign(
        p_obs=thr["p_obs_pf"], p_pub=thr["p_pub_pf"], p_post=thr["p_post_pf"], tau=thr["tau_pf"]
    )
    alt3 = c3_rows(alt_thr)
    alt = {
        "spread_all": spread_table(alt_d, st, None),
        "spread_by_class": spread_table(alt_d, st, "class"),
        "brier_all": brier_table(alt3, st, None),
        "reliability": reliability(alt3["p_obs"].to_numpy(), alt3["paid"].to_numpy(),
                                   alt3["trial_id"].to_numpy(), year=alt3["year"].to_numpy()),
        # the model's draws at the published spread: each row's scaled to it, what the rows share kept
        "chance_by_class": chance_table(
            alt_thr, st, draws * (d["sd_obs_pf"] / d["sd_obs"]).to_numpy(np.float32)[:, None]
        ),
    }  # fmt: skip
    res["field_sd_by_fold"] = pd.DataFrame(
        [
            {
                "year": k,
                "rows": len(g),
                "fold_reml": float(np.sqrt(g["var_field"].mean())),
                "published": float(np.sqrt(g["var_field_pf"].mean())),
                "ratio": float(np.sqrt(g["var_field_pf"].mean() / g["var_field"].mean())),
            }
            for k, g in [*d.groupby("fold"), ("all", d)]
        ]
    )
    res["parameters_version"] = st.version
    res = _clean(res)
    res["judgement"] = judge(st, res, one_year)
    alt = _clean(alt)
    alt["judgement"] = {
        k: v for k, v in judge(st, {**res, **alt}, one_year).items() if k in ("C2", "C3", "C4")
    }
    res["published_field_sd"] = alt
    res["held_out_years"] = [y["year"] for y in years_out]
    res["_thr"] = thr  # for the figure; dropped before writing
    return res


# ── writing ──


def _md(rows, digits=3, cols=None) -> str:
    from pipeline.fit.report import md_table

    df = pd.DataFrame(rows)
    if cols:
        df = df[[c for c in cols if c in df.columns]]
    return md_table(df, digits)


def markdown(res: dict) -> str:
    j = res["judgement"]
    crop = res["crop"]
    parts = [
        f"# {crop.capitalize()}: leave-one-year-out validation\n",
        "Generated by `pipeline/validate.py` (module docstring: what is frozen, what is re-estimated, the "
        "predictive). The write-up is `docs/reviews/2026-12-12-loyo-validation.md`. Benefits are proportions "
        "(0.01 = 1% of the non-treated yield). Every SE is clustered by trial unless it says otherwise; "
        "*environments* are trials (alfalfa: trial × cut × interval). **Which field SD:** sections 1 to 6 and the "
        "verdict use each fold's REML field SD (the frozen procedure); section 7 scores the same rows with the "
        f"published field SD (parameters {res.get('parameters_version', '?')}).\n",
        f"**Verdict: {j['verdict'].upper()}**"
        + (f" (failed: {', '.join(j['failed'])})" if j["failed"] else "")
        + f". Judged classes (≥ {MIN_JUDGED} held-out environments): {', '.join(j['judged_classes']) or 'none'}.\n",
        "| criterion | pass | detail |\n| --- | --- | --- |",
    ]
    for c in ("C1", "C2", "C3", "C4", "C5"):
        detail = {k: v for k, v in j[c].items() if k != "pass"}
        parts.append(f"| {c} | {'yes' if j[c]['pass'] else '**no**'} | {json.dumps(detail, default=str)} |")
    parts.append("\nCriteria (set before the first run):\n")
    parts += [f"- **{k}**: {v}" for k, v in res["criteria"].items()]
    parts.append(f"\nFrozen: {json.dumps(res['frozen'], ensure_ascii=False)}\n")
    parts.append("## Folds\n")
    parts.append(_md(res["folds"], 3))
    ck = pd.DataFrame(res["checks"])
    parts.append(
        f"Checks: the kriging prediction against the fit's BLUPs, max |Δ| {ck['max_abs_pred_diff'].max():.2g}; its "
        f"variance against the Henderson variance, max relative Δ {ck['max_rel_var_diff'].max():.2g}. The "
        f"moderation's CV trend is frozen at {'on' if res['frozen']['moderation_trend'] else 'off'}; left free, "
        f"its F test would have flipped it in "
        f"{', '.join(str(y) for y in ck.loc[ck['trend_if_free'] != ck['trend_frozen'], 'year']) or 'no'} fold(s).\n"
    )
    parts.append("## 1. Point predictions\n")
    parts.append("Pooled over the folds, by class (`rows_mean_basis`: rows predicted from the mean, their program "
                 "absent from the training years):\n")  # fmt: skip
    parts.append(_md(res["point_all"] + res["point_by_class"]))
    parts.append("By held-out year:\n")
    parts.append(_md(res["point_by_year"]))
    parts.append("By year and class:\n")
    parts.append(_md(res["point_by_year_class"]))
    parts.append("## 2. Interval calibration\n")
    parts.append("z = (obs − pred) / √(prediction variance (coefficients, θ) + field variance at S + the row's "
                 "sampling variance); the RMS of each part:\n")  # fmt: skip
    parts.append(_md(res["spread_all"] + res["spread_by_class"]))
    parts.append(_md(res["spread_by_year"]))
    parts.append("## 3. The chance to break even\n")
    parts.append("**With plot noise** (the observed row's predictive), pooled over thresholds; skill against the "
                 "training years' class frequency, 95% trial-bootstrap interval:\n")  # fmt: skip
    parts.append(_md(res["brier_all"] + res["brier_by_threshold"]))
    parts.append(_md(res["brier_by_class"]))
    parts.append("Reliability, every threshold (`se`: clustered by trial, the one C3's miss rule uses, as the "
                 "criteria were set; `se_year`: clustered by held-out year, added 2026-12-13 after the results "
                 "(review C, R3): the model has had a year term since D22, so the trials of a year are not "
                 "independent and the trial-clustered SE is too small):\n")  # fmt: skip
    parts.append(_md(res["reliability"]))
    parts.append("Reliability, the programs' default costs only:\n")
    parts.append(_md(res["reliability_cost"]))
    yg = res["year_gap"]
    parts.append("By held-out year, every threshold (predicted: the mean chance with plot noise; paid: the share "
                 "of row × threshold cases that cleared the threshold):\n")  # fmt: skip
    parts.append(_md(res["chance_by_year"]))
    if yg["years"] > 1:
        parts.append(
            f"With the year as the unit: the mean of the {yg['years']} years' gaps is {yg['mean_gap']:+.3f} (SE "
            f"{yg['se']:.3f} over years, {yg['mean_gap'] / yg['se']:+.1f} SE). A diagnostic, not a criterion.\n"
        )
    if res["missed_bins_by_year"]:
        parts.append("The bins that miss, by held-out year:\n")
        parts.append(_md(res["missed_bins_by_year"]))
    parts.append("Reliability over the rows predicted as served (corn: naturally infected trials), every "
                 "threshold: the chances users are given (a diagnostic, C3 is judged on every row before 2026). `null_…`: the "
                 "gap when the model is right, and the observed gap's p in that, bin by bin:\n")  # fmt: skip
    parts.append(_md(res["reliability_served"]))
    if hc := res["high_chances"]:
        parts.append(
            f"Chances of {hc['from']:.0%} or more: {hc['cases']} cases from {hc['trials']} trials, predicted "
            f"{hc['predicted']:.3f}, paid {hc['paid']:.3f} (p {hc['null_p']:.3f} under a correct model).\n"
        )
    parts.append("**The published chance (a field's true benefit, no plot noise)** at the default costs, over the "
                 "rows predicted as served: the chance implied by the held-out residuals (bias, κ = the true "
                 "residual SD over the published SD), the posterior check, and the observed frequency with plot "
                 "noise for reference. `null_…`: the same gap when the model is right, over "
                 f"{NULL_DRAWS} held-out years simulated from it: its central 95%, the observed gap's p, the share "
                 f"of a correct model's gaps beyond {CHANCE_TOL:.2f} (the rule before D47) and with κ = 0 (the spread "
                 "not estimable):\n")  # fmt: skip
    parts.append(_md(res["chance_by_class"]))
    parts.append("## 4. Decisions and ranking\n")
    parts.append("Per class, programs × held-out years: the training model's call at the defaults (expected net "
                 "> 0, the class mixture) against whether the program paid on average in that year's trials of "
                 "the class:\n")  # fmt: skip
    parts.append(_md(res["decisions"]))
    parts.append("Detail:\n")
    parts.append(_md(res["decisions_detail"]))
    parts.append("Ranking by expected net per fold and class, against the all-years ranking:\n")
    parts.append(_md(res["ranking"]))
    parts.append(_md(res["ranking_top"]))
    parts.append("## 5. Programs over- or under-predicted\n")
    parts.append("Per program across folds (residual = obs − pred; `folds_over`: folds with a negative mean "
                 "residual):\n")  # fmt: skip
    parts.append(_md(res["programs_overall"]))
    parts.append("Per program and class (flag: ≥ 3 trials and |z| > 2; `in_sample_predicted`: the all-years "
                 "fit's prediction for the same rows; `resid_vs_year`: the residual minus the other programs' mean "
                 "residual in the same held-out year and class, i.e. beyond what that year did to every program; "
                 "the SEs are clustered by trial and ignore the year effect, so the z's are optimistic):\n")  # fmt: skip
    parts.append(_md(res["programs"]))
    parts.append("## 6. Year as a unit\n")
    yt = res["year_test"]
    parts.append(
        f"Per held-out year, the trial-weighted mean residual against its model SD (what the year's rows share: "
        f"the coefficients' and θ's errors, plus each trial's field and sampling terms): χ² = {yt['chi2']:.2f} on "
        f"{yt['df']} df, p = {yt['p']:.3g}; moment estimate of an extra between-year SD "
        f"{yt['extra_year_sd']:.4f} (benefit proportion). Table: `folds` above (`z`).\n"
    )
    if res.get("calibration_heldout"):
        parts.append("## 6b. Calibration by class on the held-out predictions\n")
        parts.append(
            "R5 (D35; added 2026-12-17, a report, not a criterion): `response.calibration`'s class table on "
            "the held-out predictions, each environment of each fold once (gap = observed − predicted mean "
            f"benefit; `gap_dollars` at the default revenue, ${res['defaults']['revenue']:.0f}/acre). The fit "
            "reports' calibration gate uses in-sample predictions.\n"
        )
        parts.append(_md(res["calibration_heldout"], 4))
    alt = res["published_field_sd"]
    parts.append("## 7. Which field SD: each fold's REML fit, or the published one\n")
    parts.append(
        "The criteria above score each fold's REML field SD. The chance a user sees uses the published field SD "
        f"(the Bayesian posterior's, parameters {res.get('parameters_version', '?')}). Here the held-out rows are "
        "scored again with the published field SD function at each row's severity, the coefficients and θ still "
        "the fold's (review C, R7; added 2026-12-13 after the results: a diagnostic, the verdict is unchanged). "
        "The published function was estimated on all the years, the held-out one included, so this version is "
        "not out of sample for the spread.\n"
    )
    parts.append("Field SD over each fold's held-out rows (root mean square):\n")
    parts.append(_md(res["field_sd_by_fold"], 4))
    parts.append("| criterion | fold REML field SD | published field SD |\n| --- | --- | --- |")
    for c in ("C2", "C3", "C4"):
        cells = []
        for jj in (j, alt["judgement"]):
            detail = {k: v for k, v in jj[c].items() if k != "pass"}
            cells.append(
                f"{'pass' if jj[c]['pass'] else '**fail**'} {json.dumps(detail, default=str, ensure_ascii=False)}"
            )
        parts.append(f"| {c} | {cells[0]} | {cells[1]} |")
    parts.append("\nWith the published field SD: interval calibration, the reliability of the chance (every "
                 "threshold) and the published chance against the implied one:\n")  # fmt: skip
    parts.append(_md(alt["spread_all"] + alt["spread_by_class"]))
    parts.append(_md(alt["reliability"]))
    parts.append(_md(alt["chance_by_class"]))
    return "\n".join(parts)


def figure(res: dict, path: Path) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    thr = res["_thr"]
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2))
    for ax, (title, sub) in zip(
        axes,
        [("every threshold", thr), ("default program costs", thr[thr["threshold"] == "program cost"])],
        strict=True,
    ):
        rel = reliability(sub["p_obs"].to_numpy(), sub["paid"].to_numpy(), sub["trial_id"].to_numpy())
        ax.plot([0, 1], [0, 1], color="#999", lw=1)
        ax.errorbar(rel["predicted"], rel["observed"], yerr=1.96 * rel["se"].fillna(0), fmt="o", color="#1b6b3a",
                    ms=4, capsize=2)  # fmt: skip
        for _, r in rel.iterrows():
            ax.annotate(str(r["rows"]), (r["predicted"], r["observed"]), fontsize=7, xytext=(4, -8),
                        textcoords="offset points", color="#555")  # fmt: skip
        ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="predicted chance (plot noise included)",
               ylabel="observed frequency", title=f"{res['crop']}: {title}")  # fmt: skip
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return True


def write(res: dict) -> Path:
    out = BUILD / res["crop"]
    out.mkdir(parents=True, exist_ok=True)
    scale, pub = res.get("scale", "proportion"), res.get("published_scale", "proportion")
    stem = "validation" if scale == pub else f"validation_{scale}"
    has_fig = figure(res, out / f"{stem}_reliability.png")
    res = {k: v for k, v in res.items() if k != "_thr"}
    md = markdown(res)
    if scale != "proportion":
        md = md.replace("\n**Verdict", f"\n**Scale: {res['scale']}.** {SCALE_NOTE}\n\n**Verdict", 1)
    if has_fig:
        md += f"\n![Reliability]({stem}_reliability.png)\n"
    (out / f"{stem}.json").write_text(json.dumps(res, indent=1, allow_nan=False, default=str) + "\n")
    (out / f"{stem}.md").write_text(md)
    return out


def write_accuracy(res: dict, folder: Path = ACCURACY) -> Path:
    """The few figures the About page quotes (`web/src/lib/accuracy/<crop>.json`, committed): a test compares
    its parameters version with the published file's, so a publish needs its validation rerun."""
    sa, years = res["spread_all"][0], res["held_out_years"]
    out = {
        "crop": res["crop"],
        "parameters_version": res["parameters_version"],
        "years": [min(years), max(years)],
        "trials": res["point_all"][0]["trials"],
        "cover95": sa["cover95"],
        "high_chances": res["high_chances"],
        "failed": res["judgement"]["failed"],
        "judged_classes": res["judgement"]["judged_classes"],
    }
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{res['crop']}.json"
    path.write_text(json.dumps(_round(out), indent=2, ensure_ascii=False) + "\n")
    return path


def _round(x):
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    return round(x, 4) if isinstance(x, float) else x


def compare_markdown(crop: str, name: str, cmp: dict, verdict: str) -> str:
    """The symmetric comparison's report (`compare_runs`, `form_verdict`)."""
    crit = ("C1", "C2", "C3", "C4", "C5")
    lines = [
        f"# {crop.capitalize()}: {name} against the published model, leave-one-year-out\n",
        "Generated by `pipeline/validate.py` (`compare_runs`). " + SYMMETRIC_RULE + "\n",
        f"- Held-out trials paired: {cmp['trials']}",
        f"- Log predictive density gain (challenger − incumbent, proportion scale): {cmp['gain']:+.1f} ± "
        f"{cmp['gain_se']:.1f} ({cmp['gain_z']:+.2f} SE); the challenger better in {cmp['share_better']:.0%} "
        f"of trials; detectable at 80%: {cmp['detectable']:.1f}",
        f"- ML AIC on the proportion scale (Jacobian-adjusted), challenger − incumbent: "
        f"{cmp['d_aic_proportion_scale']:+.1f}",
        f"- Fixes: {', '.join(cmp['fixes']) or 'none'}; adds: {', '.join(cmp['adds']) or 'none'}",
        f"- **Verdict for a form (`form_verdict`): {verdict}**\n",
        "| | " + " | ".join(crit) + " |",
        "| --- | " + " | ".join("---" for _ in crit) + " |",
        "| incumbent | " + " | ".join("pass" if cmp["incumbent"][c] else "**fail**" for c in crit) + " |",
        "| challenger | " + " | ".join("pass" if cmp["challenger"][c] else "**fail**" for c in crit) + " |",
        "\nThe incumbent's recorded exceptions:\n",
        *[f"- {e}" for e in cmp["incumbent_exceptions"]],
    ]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # by default every crop with a parameter file (soybean foliar has none until phase 3)
    ap.add_argument("crops", nargs="*", default=[c for c in CROPS if (PARAMS / f"{c}.json").exists()])
    ap.add_argument(
        "--years", type=int, nargs="+", help="hold out only these years (one year, e.g. 2026: C5 as |z| ≤ 2)"
    )
    ap.add_argument(
        "--scale", choices=SCALES, default=None,
        help="the response scale (default the parameter file's `form.scale`; SCALE_NOTE)",
    )  # fmt: skip
    ap.add_argument(
        "--compare-scales", action="store_true",
        help="run both scales and compare the other scale (challenger) with the published one (D35, R3)",
    )  # fmt: skip
    args = ap.parse_args(argv)
    for crop in args.crops:
        if args.compare_scales:
            inc_scale = published_scale(crop)
            ch_scale = other_scale(inc_scale)
            inc = run_crop(crop, args.years, setup(crop, inc_scale))
            ch = run_crop(crop, args.years, setup(crop, ch_scale))
            write(inc)
            out = write(ch)
            cmp = compare_runs(inc, ch)
            verdict = form_verdict(cmp)
            name = {"log": "the log response ratio", "proportion": "the proportional benefit"}[ch_scale]
            (out / f"validation_compare_{ch_scale}.md").write_text(compare_markdown(crop, name, cmp, verdict))
            (out / f"validation_compare_{ch_scale}.json").write_text(
                json.dumps(cmp, indent=1, default=str) + "\n"
            )
            print(f"{crop}: {ch_scale} against {inc_scale}: {cmp['gain']:+.1f} ± {cmp['gain_se']:.1f}; fixes "
                  f"{cmp['fixes']}, adds {cmp['adds']}; ΔAIC {cmp['d_aic_proportion_scale']:+.1f}; {verdict}")  # fmt: skip
            continue
        res = run_crop(crop, args.years, setup(crop, args.scale))
        out = write(res)
        if args.years is None and res["scale"] == res["published_scale"]:  # the full run of what is published
            write_accuracy(res)
        j = res["judgement"]
        print(
            f"{crop}: {j['verdict']}"
            + (f" (failed {', '.join(j['failed'])})" if j["failed"] else "")
            + f" → {out}"
        )


if __name__ == "__main__":
    main()
