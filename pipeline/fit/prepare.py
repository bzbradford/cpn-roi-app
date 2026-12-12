"""From the per-trial table to the rows a fit uses: published programs, responses, weights, data summaries.

Each crop's fit module supplies `classify(row) -> str | Skip`, which names the published program a row
belongs to or says why it is left out (D14); `assign` applies it and counts what was left out and why.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from pipeline.fit.meta import SamplingCov
from pipeline.ingest import UNIT  # the trial unit: its rows are compared with the same check plots

PUBLISH_MIN_TRIALS = 5  # D14
PUBLISH_MIN_YEARS = 2
THIN_TRIALS = 10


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


def benefit_sampling_cov(df: pd.DataFrame, pooled: bool = False) -> SamplingCov:
    """V₀, the sampling covariance of `yield_benefit` = T / C − 1 (delta method), block-diagonal by trial
    unit (`UNIT`): Var = MSE / (C² n_T) + a², and two rows of one unit share the check's error,
    Cov = a_i a_j, with a = √(MSE / n_C) · T / C² (`benefit_sampling_var` is the diagonal).

    A row without an MSE or plot counts gets the crop's pooled CV (`pooled_cv2`, MSE = CV² · C²) and the
    median plot counts, and is flagged `imputed`. With `pooled`, every row's MSE is the pooled CV's (a
    sensitivity check on noisy MSEs from few error df)."""
    d = df.reset_index(drop=True)
    t, c = d["yield_treated"].to_numpy(float), d["yield_check"].to_numpy(float)
    mse = d["yield_mse"].to_numpy(float).copy()
    n_t, n_c = d["yield_treated_n"].to_numpy(float).copy(), d["yield_check_n"].to_numpy(float).copy()
    imputed = ~(np.isfinite(mse) & np.isfinite(n_t) & np.isfinite(n_c) & (mse > 0))
    notes = []
    if imputed.any() or pooled:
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
