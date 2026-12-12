"""From the per-trial table to the rows a fit uses: published programs, responses, weights, data summaries.

Each crop's fit module supplies `classify(row) -> str | Skip`, which names the published program a row
belongs to or says why it is left out (D14); `assign` applies it and counts what was left out and why.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from pipeline.fit.meta import SamplingCov
from pipeline.ingest import UNIT  # the trial unit: its rows are compared with the same check plots

PUBLISH_MIN_TRIALS = 5  # D14
PUBLISH_MIN_YEARS = 2
THIN_TRIALS = 10
Scale = Literal["row", "unit"]
# The yield the delta method is evaluated at (D16 step 2, revisited): `unit`, every row of a trial unit at
# the unit's mean yield (`unit_mean_yield`), so a row's weight does not depend on its own estimate; `row`,
# each row's own treated and check means (the textbook formula; the metafor oracle's).
SCALE: Scale = "unit"


def unit_mean_yield(df: pd.DataFrame) -> np.ndarray:
    """Per row, its trial unit's mean yield: the mean of the check's mean and every treated mean of the
    unit's rows in `df`, each treatment once (so the check counts once whatever the number of rows)."""
    d = df.reset_index(drop=True)
    keys = [k for k in UNIT if k in d.columns]
    g = d.groupby(keys, dropna=False, sort=False)
    k = g["yield_treated"].transform("size")
    return ((g["yield_treated"].transform("sum") + d["yield_check"]) / (k + 1)).to_numpy(float)


@dataclass(frozen=True)
class Skip:
    reason: str


def assign(
    df: pd.DataFrame, classify: Callable[[pd.Series], str | Skip]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rows kept with their `published` program, and a table of left-out rows by reason."""
    out = df.apply(classify, axis=1)
    skipped = out.map(lambda o: isinstance(o, Skip))
    kept = df[~skipped].assign(published=out[~skipped].astype(str))
    left = (
        df[skipped]
        .assign(reason=out[skipped].map(lambda s: s.reason))
        .groupby("reason")
        .agg(rows=("trial_id", "size"), trials=("trial_id", "nunique"), programs=("program", "nunique"))
        .sort_values("rows", ascending=False)
    )
    return kept, left


def responses(df: pd.DataFrame) -> pd.DataFrame:
    """Adds `yield_benefit` ((treated − check) / check, proportional) and `disease_diff`
    ((check − treated) / 100, in proportion-of-leaf units), the legacy model's response and term."""
    return df.assign(
        yield_benefit=(df["yield_treated"] - df["yield_check"]) / df["yield_check"],
        disease_diff=(df["severity_check"] - df["severity_treated"]) / 100.0,
    )


def benefit_sampling_var(df: pd.DataFrame) -> pd.Series:
    """Sampling variance of `yield_benefit` within its trial, by the delta method on treated / check:
    MSE / C² · (1 / n_T + T² / (C² n_C)): V₀'s diagonal (`benefit_sampling_cov`), and the weights of
    D14's inverse-variance sensitivity fit."""
    t, c = df["yield_treated"], df["yield_check"]
    return df["yield_mse"] / c**2 * (1 / df["yield_treated_n"] + t**2 / (c**2 * df["yield_check_n"]))


def pooled_cv2(df: pd.DataFrame) -> float:
    """The crop's pooled squared CV of yield: MSE / check² over units, weighted by their error df (units
    without df, the means-only ones, left out of the pool)."""
    u = df.drop_duplicates([c for c in UNIT if c in df.columns])
    ok = u["yield_mse"].notna() & (u["yield_check"] > 0)
    df_w = u["yield_df"].where(ok) if "yield_df" in u else pd.Series(np.nan, index=u.index)
    if df_w.notna().any() and (df_w > 0).any():
        sel = ok & df_w.notna() & (df_w > 0)
        return float(
            (df_w[sel] * u.loc[sel, "yield_mse"] / u.loc[sel, "yield_check"] ** 2).sum() / df_w[sel].sum()
        )
    return float((u.loc[ok, "yield_mse"] / u.loc[ok, "yield_check"] ** 2).mean())


@dataclass(frozen=True)
class Moderation:
    """Empirical-Bayes moderation of the units' squared CVs (Smyth 2004, limma's `squeezeVar`): each unit's
    s² = MSE / C² on d error df is taken as s₀² · χ²_d / d around its true σ², and the σ² as scaled
    inverse-χ² with prior df d₀ around s₀² across units; the posterior mean of 1/σ² gives the moderated
    s̃² = (d₀ s₀² + d s²) / (d₀ + d). d₀ and s₀² by the method of moments on log s²."""

    s02: float  # prior squared CV (the units' typical CV²)
    d0: float  # prior df: how many error df the prior is worth (∞: every unit gets s₀²)
    units: pd.DataFrame  # per unit: s2, df, df_imputed, s2_moderated

    @property
    def cv(self) -> float:
        return float(np.sqrt(self.s02))


def _trigamma_inverse(x: float) -> float:
    """y with trigamma(y) = x (Newton on 1/y, as limma's trigammaInverse)."""
    from scipy.special import polygamma

    if x > 1e7:
        return 1 / np.sqrt(x)
    if x < 1e-6:
        return 1 / x
    y = 0.5 + 1 / x
    for _ in range(50):
        tri = float(polygamma(1, y))
        dif = tri * (1 - tri / x) / float(polygamma(2, y))
        y += dif
        if -dif / y < 1e-8:
            break
    return y


def moderate(s2: np.ndarray, d: np.ndarray) -> tuple[float, float]:
    """(s₀², d₀) from unit variances `s2` on `d` df (`Moderation`). d₀ = ∞ when the spread of log s² is no
    more than the χ² sampling alone gives."""
    from scipy.special import digamma, polygamma

    s2, d = np.asarray(s2, float), np.asarray(d, float)
    ok = np.isfinite(s2) & (s2 > 0) & np.isfinite(d) & (d > 0)
    s2, d = s2[ok], d[ok]
    e = np.log(s2) - digamma(d / 2) + np.log(d / 2)
    emean = float(e.mean())
    evar = float(((e - emean) ** 2).sum() / (len(e) - 1) - np.mean(polygamma(1, d / 2)))
    if evar <= 0:
        return float(np.exp(emean)), np.inf
    d0 = 2 * _trigamma_inverse(evar)
    s02 = float(np.exp(emean + digamma(d0 / 2) - np.log(d0 / 2)))
    return s02, float(d0)


def moderation(df: pd.DataFrame, scale: Scale = SCALE) -> Moderation:
    """`Moderation` of the yield MSE over the trial units of `df` (on the CV² scale, MSE / check², or
    MSE / the unit's mean yield² with `scale="unit"`, `benefit_sampling_cov`). Units
    without error df (the means-only trials) enter the posterior, not the prior, with df imputed as
    (n_C − 1) · (treatments in the unit's rows): an RCBD's (r − 1)(t − 1) counting only the rows given,
    so a lower bound."""
    keys = [k for k in UNIT if k in df.columns]
    d = df.reset_index(drop=True)
    if scale == "unit":
        d = d.assign(yield_check=unit_mean_yield(d))
    for c in ("yield_df", "yield_check_n"):
        if c not in d:
            d[c] = np.nan
    g = d.groupby(keys, dropna=False, sort=False)
    u = g.agg(mse=("yield_mse", "first"), check=("yield_check", "first"), n_c=("yield_check_n", "first"),
              df=("yield_df", "first"), k=("yield_treated", "size"))  # fmt: skip
    u["s2"] = u["mse"] / u["check"] ** 2
    u["df_imputed"] = u["df"].isna() & u["s2"].notna()
    u.loc[u["df_imputed"], "df"] = (u["n_c"] - 1).clip(lower=1) * u["k"]
    prior = u[~u["df_imputed"] & u["s2"].notna() & (u["df"] > 0)]
    if len(prior) < 3:  # nothing to estimate a prior from: every unit keeps its own MSE
        u["s2_moderated"] = u["s2"]
        return Moderation(float(u["s2"].mean()), 0.0, u.reset_index())
    s02, d0 = moderate(prior["s2"].to_numpy(), prior["df"].to_numpy())
    if np.isfinite(d0):
        u["s2_moderated"] = (d0 * s02 + u["df"] * u["s2"]) / (d0 + u["df"])
    else:
        u["s2_moderated"] = s02
    u.loc[u["s2"].isna(), "s2_moderated"] = s02
    return Moderation(s02, d0, u.reset_index())


Variance = Literal["own", "pooled", "moderated"]


def benefit_sampling_cov(
    df: pd.DataFrame, pooled: bool = False, variance: Variance = "own", scale: Scale = SCALE
) -> SamplingCov:
    """V₀, the sampling covariance of `yield_benefit` = T / C − 1 (delta method), block-diagonal by trial
    unit (`UNIT`): Var = MSE / (C² n_T) + a², and two rows of one unit share the check's error,
    Cov = a_i a_j, with a = √(MSE / n_C) · T / C² (`benefit_sampling_var` is the diagonal).

    `scale` says where the delta method is evaluated. `row`: at each row's own T and C, the textbook
    formula. `unit` (published, `SCALE`): T = C = the unit's mean yield (`unit_mean_yield`), so
    Var = s² (1 / n_T + 1 / n_C) and Cov = s² / n_C with s² = MSE / mean², the same for every row of the
    unit. At the row's own means the weight is a function of the estimate it weights: a check lowered by
    disease or by chance raises both the benefit and its variance (through C² and T / C), so the trials
    with the largest losses are down-weighted (Doncaster & Spake 2018 discuss the bias this gives in
    meta-analyses of few-replicate studies). The moderation (`variance="moderated"`) then works on the same
    s² = MSE / mean².

    `variance` says which MSE: `own`, the unit's (a row without an MSE or plot counts gets the crop's pooled
    CV, `pooled_cv2`, MSE = CV² · C², and the median plot counts, flagged `imputed`); `pooled`, every row
    the pooled CV's (`pooled=True` is the same); `moderated`, the unit's squared CV moderated toward the
    crop's by its error df (`moderation`)."""
    if pooled:
        variance = "pooled"
    d = df.reset_index(drop=True)
    if scale == "unit":
        m = unit_mean_yield(d)
        d = d.assign(yield_treated=m, yield_check=m)
    elif scale != "row":
        raise ValueError(f"unknown scale {scale!r}")
    t, c = d["yield_treated"].to_numpy(float), d["yield_check"].to_numpy(float)
    mse = d["yield_mse"].to_numpy(float).copy()
    n_t, n_c = d["yield_treated_n"].to_numpy(float).copy(), d["yield_check_n"].to_numpy(float).copy()
    imputed = ~(np.isfinite(mse) & np.isfinite(n_t) & np.isfinite(n_c) & (mse > 0))
    notes = []
    pooled = variance == "pooled"
    if variance == "moderated":
        mod = moderation(d, scale="row")  # d already at the scale asked for
        keys = [k for k in UNIT if k in d.columns]
        s2m = d[keys].merge(mod.units[[*keys, "s2_moderated"]], on=keys, how="left")["s2_moderated"]
        mse = s2m.to_numpy(float) * c**2
        if not np.isfinite(mse).all():  # units without an MSE and no prior: the pooled CV
            mse = np.where(np.isfinite(mse), mse, pooled_cv2(d) * c**2)
        n_t[~np.isfinite(n_t)] = np.nanmedian(n_t)
        n_c[~np.isfinite(n_c)] = np.nanmedian(n_c)
        notes.append(
            f"MSEs moderated toward the crop's CV {mod.cv:.3f} with prior df "
            + (f"{mod.d0:.1f}" if np.isfinite(mod.d0) else "∞")
            + " (empirical Bayes, prepare.moderation)"
        )
    elif imputed.any() or pooled:
        cv2 = pooled_cv2(d)
        fill = imputed | pooled
        mse[fill] = cv2 * c[fill] ** 2
        n_t[~np.isfinite(n_t)] = np.nanmedian(n_t)
        n_c[~np.isfinite(n_c)] = np.nanmedian(n_c)
        if imputed.any():
            notes.append(
                f"{int(imputed.sum())} rows without an MSE or plot counts: sampling variance from the pooled "
                f"CV {np.sqrt(cv2):.3f} and median plot counts (flagged)"
            )
        if pooled:
            notes.append(f"every row's MSE from the pooled CV {np.sqrt(cv2):.3f} (sensitivity)")
    if not (np.isfinite(t).all() and (c > 0).all()):
        raise ValueError("treated and check yields must be finite, checks positive")
    a = np.sqrt(mse / n_c) * t / c**2
    own = mse / (c**2 * n_t)
    keys = [k for k in UNIT if k in d.columns]
    codes = d.groupby(keys, dropna=False, sort=False).ngroup().to_numpy()
    blocks, covs = [], []
    for k in np.unique(codes):
        b = np.flatnonzero(codes == k)
        if len(set(np.round(c[b], 9))) > 1 or len(set(np.round(mse[b], 9))) > 1 or len(set(n_c[b])) > 1:
            raise ValueError(f"rows of one unit with different checks: {d.loc[b[0], keys].to_dict()}")
        blocks.append(b)
        covs.append(np.diag(own[b]) + np.outer(a[b], a[b]))
    return SamplingCov(blocks, covs, imputed, notes)


def describe(df: pd.DataFrame, by: str = "published", inputs: tuple[str, ...] = ()) -> pd.DataFrame:
    """Per program: rows, trials, years, states, data levels, and the observed range of each input
    column (min, 5%, median, 95%, max), with the D14 publishing flags."""

    def one(g: pd.DataFrame) -> pd.Series:
        years = sorted(g["year"].dropna().astype(int).unique())
        s = {
            "rows": len(g),
            "trials": g["trial_id"].nunique(),
            "years": len(years),
            "first_year": years[0] if years else np.nan,
            "last_year": years[-1] if years else np.nan,
            "states": g["state"].nunique(),
            "means_rows": int((g["data_level"] == "means").sum()),
        }
        for col in inputs:
            v = g[col].dropna()
            q = v.quantile([0, 0.05, 0.5, 0.95, 1.0]).to_numpy() if len(v) else [np.nan] * 5
            s.update({f"{col}_{k}": x for k, x in zip(("min", "p05", "p50", "p95", "max"), q, strict=True)})
        return pd.Series(s)

    d = df.groupby(by).apply(one, include_groups=False)
    d["publish"] = (d["trials"] >= PUBLISH_MIN_TRIALS) & (d["years"] >= PUBLISH_MIN_YEARS)
    d["thin"] = d["trials"] < THIN_TRIALS
    return d.sort_values("trials", ascending=False)
