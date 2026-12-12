"""From the per-trial table to the rows a fit uses: published programs, responses, weights, data summaries.

Each crop's fit module supplies `classify(row) -> str | Skip`, which names the published program a row
belongs to or says why it is left out (D14); `assign` applies it and counts what was left out and why.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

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
    MSE / C² · (1 / n_T + T² / (C² n_C)). For the inverse-variance sensitivity fit (D14)."""
    t, c = df["yield_treated"], df["yield_check"]
    return df["yield_mse"] / c**2 * (1 / df["yield_treated_n"] + t**2 / (c**2 * df["yield_check_n"]))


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
