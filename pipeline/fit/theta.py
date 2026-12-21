"""Disease control θ: treated severity as a proportion of the check's, per program (D14, Q11).

θ_p = Σ treated / Σ check over the program's rows with check severity above 0. Rows whose check had no
disease carry no information on the proportion remaining and are dropped (and counted); zeros and treated
above check stay in, so the estimate needs no likelihood that fails at the bounds (L20). Its SE is the
ratio estimator's, clustered by trial (delta method). Programs are then pooled on the log scale by a
random-effects model fitted by REML: log θ_p ~ N(μ, τ² + s_p²), and each program's pooled estimate is
its empirical-Bayes mean, with a variance that includes the uncertainty in μ. τ is the between-program
SD on the log scale; the legacy τ (SD of treated severity as a proportion of non-treated) is not kept.

This is the θ of soybean's and alfalfa's yield models. Corn's comes from the efficacy fit by disease
(`pipeline.fit.efficacy`, `corn.efficacy_thetas`, D27); corn's pooled θ from here is still reported but
does not enter its model.

Few clusters (D21): a clustered SE from k trials is itself uncertain (k − 1 df), and too small on average
when k is small, so each program's log-scale SE is widened by t_{0.975, k−1} / z_{0.975} before pooling (an
interval with the right width under a t reference: 1.62× at 4 trials, 1.21× at 8, 1.04× at 30). Set before
looking at its effect, for the intervals that now carry θ's uncertainty (`SMALL_SAMPLE`).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import optimize

SMALL_SAMPLE = True  # widen each program's clustered log-scale SE by t_{0.975, k−1} / z_{0.975} (docstring)


@dataclass
class ThetaFit:
    table: pd.DataFrame  # per program: rows, trials, dropped, theta_raw, se_raw, theta, se, log_theta, log_se
    mu: float  # pooled mean of log θ
    mu_se: float
    tau: float  # between-program SD of log θ
    notes: list[str]


def ratio_estimate(treated: np.ndarray, check: np.ndarray, cluster: np.ndarray) -> tuple[float, float, int]:
    """Σ treated / Σ check with its trial-clustered SE (NaN with fewer than 2 clusters)."""
    t, c = np.asarray(treated, float), np.asarray(check, float)
    r = t.sum() / c.sum()
    resid = pd.Series(t - r * c).groupby(np.asarray(cluster)).sum().to_numpy()
    k = len(resid)
    if k < 2:
        return float(r), float("nan"), k
    var = k / (k - 1) * (resid**2).sum() / c.sum() ** 2
    return float(r), float(np.sqrt(var)), k


def mean_of_ratios(df: pd.DataFrame, program: str = "program", trial: str = "trial_id") -> pd.DataFrame:
    """Sensitivity check for θ: the mean of per-trial ratios (each trial's Σ treated / Σ check, so
    every trial counts once whatever its disease level), with its SE across trials."""
    d = df.dropna(subset=["severity_treated", "severity_check"])
    d = d[d["severity_check"] > 0]
    per_trial = d.groupby([program, trial])[["severity_treated", "severity_check"]].sum()
    r = (per_trial["severity_treated"] / per_trial["severity_check"]).groupby(level=0)
    out = pd.DataFrame(
        {"trials": r.size(), "theta_mor": r.mean(), "se_mor": r.std(ddof=1) / np.sqrt(r.size())}
    )
    out.index.name = "program"
    return out


def _reml_tau2(y: np.ndarray, s2: np.ndarray) -> float:
    def crit(log_tau2: float) -> float:
        v = np.exp(log_tau2) + s2
        w = 1 / v
        mu = (w * y).sum() / w.sum()
        return float(np.log(v).sum() + np.log(w.sum()) + (w * (y - mu) ** 2).sum())

    lo = np.log(max(1e-10, 1e-6 * np.median(s2)))
    res = optimize.minimize_scalar(crit, bounds=(lo, np.log(10.0)), method="bounded")
    tau2 = float(np.exp(res.x))
    return 0.0 if crit(lo) <= res.fun + 1e-9 else tau2


def fit_theta(df: pd.DataFrame, program: str = "program", trial: str = "trial_id") -> ThetaFit:
    """`df` has `severity_treated`, `severity_check`, a program column and a trial column."""
    notes = []
    rows = []
    for p, g in df.groupby(program, sort=True):
        g = g.dropna(subset=["severity_treated", "severity_check"])
        keep = g[g["severity_check"] > 0]
        theta, se, k = (
            ratio_estimate(keep["severity_treated"], keep["severity_check"], keep[trial])
            if len(keep)
            else (np.nan, np.nan, 0)
        )
        rows.append(
            {
                "program": p,
                "rows": len(keep),
                "trials": k,
                "dropped_check_zero": int((g["severity_check"] <= 0).sum()),
                "treated_zero": int((keep["severity_treated"] == 0).sum()),
                "treated_above_check": int((keep["severity_treated"] > keep["severity_check"]).sum()),
                "theta_raw": theta,
                "se_raw": se,
            }
        )
    t = pd.DataFrame(rows).set_index("program")
    ok = t["se_raw"].notna() & (t["theta_raw"] > 0) & (t["se_raw"] > 0)
    if (~ok).any():
        notes.append(
            f"θ not estimated (fewer than 2 trials, or θ or its SE at 0; θ is null): {sorted(t.index[~ok])}"
        )
    if not ok.any():
        raise ValueError("no program has θ from at least 2 trials: nothing to pool")
    y = np.log(t.loc[ok, "theta_raw"].to_numpy())
    s2 = (t.loc[ok, "se_raw"] / t.loc[ok, "theta_raw"]).to_numpy() ** 2  # delta method on the log scale
    t["se_inflation"] = 1.0
    if SMALL_SAMPLE:
        from scipy.stats import norm
        from scipy.stats import t as t_dist

        k = t.loc[ok, "trials"].to_numpy(float)
        f = t_dist.ppf(0.975, k - 1) / norm.ppf(0.975)
        t.loc[ok, "se_inflation"] = f
        s2 = s2 * f**2
    tau2 = _reml_tau2(y, s2) if ok.sum() >= 3 else 0.0
    if ok.sum() < 3:
        notes.append("fewer than 3 programs to pool: no shrinkage")
    w = 1 / (tau2 + s2)
    mu = float((w * y).sum() / w.sum())
    var_mu = float(1 / w.sum())
    B = s2 / (tau2 + s2)  # shrinkage toward μ
    post = (1 - B) * y + B * mu
    post_var = s2 * (1 - B) + B**2 * var_mu
    t["log_theta"] = np.nan
    t["log_se"] = np.nan
    t.loc[ok, "log_theta"] = post
    t.loc[ok, "log_se"] = np.sqrt(post_var)
    t["theta"] = np.exp(t["log_theta"])
    t["se"] = t["theta"] * t["log_se"]
    return ThetaFit(table=t, mu=mu, mu_se=float(np.sqrt(var_mu)), tau=float(np.sqrt(tau2)), notes=notes)
