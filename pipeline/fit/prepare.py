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

from pipeline import ingest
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
# The heterogeneity's covariate (D21): every row carries z = log(1 + S / HET_K) of its unit's non-treated
# severity S (percent, or DIX), and the meta-analytic model lets the field SD grow or shrink as a power of
# 1 + S / HET_K (`meta`). HET_K = 1 on every crop's severity scale, set before the fits (as the moderation's
# trend, log(1 + S)); HETEROGENEITY False gives one field SD for every severity (the fits before D21).
HET_K = 1.0
HETEROGENEITY = True


# The random effects of every yield model (D22): the trials' design, set by the design and not by tests.
# Trials are crossed by year (weather) and site (soils, disease history, the team's methods); a site's
# trials in one year share both; and a program's response can differ by year. A grouping whose labels split
# the rows exactly as an earlier one does (soybean's site-years are its trials), with a level per row, or
# with fewer than RANDOM_MIN_LEVELS levels (whose variance a few levels cannot estimate: alfalfa's three
# sites took every trial-level difference) is left out, and so is program × year when year has too few.
# Program × site was in the design too, and improves corn's fit (REML −15), but its 556 levels made every
# corn fit about 40 times slower (the dense penalised system); left out by the maintainer, 2026-12-12. The
# program deviations on the form's terms (G) come on top. Year was never a fixed moderator (a grower can't
# say what year is coming, README); as a random effect it is the year-to-year spread a grower faces.
# The harvest event (D32, 2026-12-16), trial × harvest × cutting interval: one cutting of one interval's
# plots on one day, under that day's weather and disease (alfalfa's cuts; the pressure classes' environment).
# Corn and soybean have one harvest per trial, so it splits their rows as the trial does and is left out.
RANDOM_GROUPS = ("trial", "site_year", "year", "site", "program_year", "harvest")
RANDOM_MIN_LEVELS = 5
RANDOM_WORDS = (
    "the design's random intercepts (trial, site-year, year, site, program × year, harvest event; those that "
    "split the rows as an earlier one, have under 5 levels (program × year: its years) or one per row, left "
    "out; D22, D32)"
)
_TRIAL_ID = (
    r"^(?P<year>\d{4})_(?P<site>[A-Z]{2}_.+?)(?:_\d+)?$"  # `<year>_<state>_<site>[_<n>]` (data template)
)


def site(df: pd.DataFrame) -> pd.Series:
    """Per row, its trial's site, `<state>_<site>` from the trial id (`<year>_<state>_<site>[_<n>]`, as the
    trial-data template requires: `_2`, `_3` … are further trials at the site that year). An id not in
    that form (synthetic test data) is its own site."""
    tid = df["trial_id"].astype(str)
    return tid.str.extract(_TRIAL_ID)["site"].fillna(tid).rename("site")


def random_groups(df: pd.DataFrame, program: str = "published", drop: bool = True) -> dict[str, np.ndarray]:
    """The random-intercept groupings of the yield model (`RANDOM_GROUPS`, D22, D32) for the rows of `df`, in
    order: trial, site-year, year, site, program × year (`program`: the program column), harvest event
    (trial × harvest × cutting interval, where the rows have those columns),
    less any that partition the rows exactly as an earlier one, have under `RANDOM_MIN_LEVELS` levels or a
    level per row, and program × year when year has too few levels (`drop`
    False: every one, to label new rows)."""
    d = df.reset_index(drop=True)
    s = site(d)
    p = d[program].astype(str)
    cand = {"trial": d["trial_id"].astype(str), "site": s}
    # state: a candidate only if `RANDOM_GROUPS` names it (not in force: D35's R10 tests it first)
    cand["state"] = d["state"].astype(str) if "state" in d.columns else s.str.split("_").str[0]
    if "year" in d.columns:  # (synthetic test data may have none)
        y = d["year"].astype(int).astype(str)
        cand |= {"site_year": y + "_" + s, "year": y, "program_year": p + "|" + y}
    if {"harvest", "cutting_interval_days"} <= set(d.columns):
        # (a missing interval is a label of its own: NaN.astype(str) is missing under pandas 3)
        interval = d["cutting_interval_days"].map(lambda x: "unlabelled" if pd.isna(x) else f"{float(x):g}")
        cand["harvest"] = d["trial_id"].astype(str) + "|" + d["harvest"].astype(str) + "|" + interval
    out: dict[str, np.ndarray] = {}
    seen: list[np.ndarray] = []
    for name in (n for n in RANDOM_GROUPS if n in cand):
        codes = pd.factorize(cand[name])[0]
        k = int(codes.max()) + 1 if len(codes) else 0
        main = {"program_year": "year"}.get(name)
        few = main is not None and cand[main].nunique() < RANDOM_MIN_LEVELS
        if drop and (
            few or k < RANDOM_MIN_LEVELS or k == len(codes) or any(np.array_equal(codes, c) for c in seen)
        ):
            continue
        seen.append(codes)
        out[name] = cand[name].to_numpy()
    return out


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


# The response scales (D35, D37): `proportion`, the proportional benefit T / C − 1; `log`, the log response
# ratio ln(T / C). Each crop's fit module names its own (`<crop>.SCALE`); the parameter file's `form.scale`.
SCALES = ("proportion", "log")


def on_scale(df: pd.DataFrame, scale: str) -> pd.DataFrame:
    """The rows with `yield_benefit` on the response `scale` (`SCALES`) and the proportional benefit kept
    beside it as `benefit_proportion`: ln(1 + benefit) on the log scale. Applied after `responses` and the
    negative-control screen (which judges proportional benefits); idempotent, and `on_scale(rows,
    'proportion')` undoes it. V₀ (`benefit_sampling_cov`) needs no change: the delta method's variance at
    the unit's mean yield is the same for T / C − 1 and ln(T / C) (at a row's own means, the `row` weights
    of the reports' comparison, it is not: there it is the proportional one)."""
    if scale not in SCALES:
        raise ValueError(f"scale {scale!r}: one of {SCALES}")
    p = df["benefit_proportion"] if "benefit_proportion" in df.columns else df["yield_benefit"]
    p = p.to_numpy(float)
    if scale == "log" and (bad := p <= -1).any():
        where = df.loc[bad, [c for c in ("trial_id", "published", "trt") if c in df]].to_dict("records")
        raise ValueError(f"a treated yield of 0 has no log response ratio: {where[:5]}")
    return df.assign(benefit_proportion=p, yield_benefit=np.log1p(p) if scale == "log" else p)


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
    s̃² = (d₀ s₀² + d s²) / (d₀ + d). d₀ and s₀² by the method of moments on log s².

    With a `trend` (limma-trend, `squeezeVar(covariate=)`), the prior s₀²(x) is a smooth function of the
    unit's non-treated severity x (a natural cubic spline in log(1 + x), `TREND_DF` basis columns), so a crop
    whose plot CV rises or falls with disease pressure is not moderated toward one CV for every pressure."""

    s02: float  # prior squared CV (the units' typical CV²; with a trend, at the units' median severity)
    d0: float  # prior df: how many error df the prior is worth (∞: every unit gets s₀²)
    units: pd.DataFrame  # per unit: s2, df, df_imputed, severity, s02 (its prior), s2_moderated
    trend: Trend | None = None

    @property
    def cv(self) -> float:
        return float(np.sqrt(self.s02))


@dataclass(frozen=True)
class Trend:
    """The prior's trend in severity (`Moderation`): log s₀²(x) = B(log(1 + x)) · coef + digamma(d₀/2) −
    log(d₀/2), with B a natural cubic spline basis on `knots` (in log(1 + x)); `cov` the coefficients'
    covariance (OLS on the units' bias-corrected log s², for the trend's SE); `p` the F test of the trend
    against a constant prior."""

    knots: np.ndarray
    coef: np.ndarray
    cov: np.ndarray
    offset: float  # digamma(d₀/2) − log(d₀/2)
    p: float
    units: int

    def log_s02(self, severity) -> tuple[np.ndarray, np.ndarray]:
        """(log s₀² at `severity`, its SE)."""
        B = ns_basis(np.log1p(np.atleast_1d(np.asarray(severity, float))), self.knots)
        m = B @ self.coef + self.offset
        se = np.sqrt(np.einsum("ij,jk,ik->i", B, self.cov, B))
        return m, se

    def cv(self, severity) -> tuple[np.ndarray, np.ndarray]:
        """(prior CV at `severity`, its SE by the delta method)."""
        m, se = self.log_s02(severity)
        cv = np.exp(m / 2)
        return cv, cv * se / 2


TREND_DF = 3  # basis columns of the severity trend (intercept, linear, one interior knot)


def ns_basis(x: np.ndarray, knots: np.ndarray) -> np.ndarray:
    """Natural cubic spline basis with an intercept (Hastie, Tibshirani & Friedman, eq. 5.4–5.5): len(knots)
    columns, cubic between the knots and linear beyond the boundary knots (so it extrapolates as a line)."""
    x = np.asarray(x, float)
    k = np.asarray(knots, float)
    K = len(k)
    cols = [np.ones_like(x), x]

    def d(j: int) -> np.ndarray:
        return (np.clip(x - k[j], 0, None) ** 3 - np.clip(x - k[-1], 0, None) ** 3) / (k[-1] - k[j])

    for j in range(K - 2):
        cols.append(d(j) - d(K - 2))
    return np.column_stack(cols)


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


def moderate(
    s2: np.ndarray, d: np.ndarray, covariate: np.ndarray | None = None, trend_df: int = TREND_DF
) -> tuple[float, float] | tuple[np.ndarray, float, Trend]:
    """(s₀², d₀) from unit variances `s2` on `d` df (`Moderation`). d₀ = ∞ when the spread of log s² is no
    more than the χ² sampling alone gives. With `covariate` (the units' non-treated severity): (s₀² per unit,
    d₀, the `Trend`), the prior's mean a natural spline in log(1 + covariate) fitted by OLS to the
    bias-corrected log s² (limma's `fitFDist` with a covariate)."""
    from scipy.special import digamma, polygamma
    from scipy.stats import f as f_dist

    s2, d = np.asarray(s2, float), np.asarray(d, float)
    ok = np.isfinite(s2) & (s2 > 0) & np.isfinite(d) & (d > 0)
    if covariate is not None:
        ok &= np.isfinite(np.asarray(covariate, float))
    e = np.log(s2[ok]) - digamma(d[ok] / 2) + np.log(d[ok] / 2)
    tri = float(np.mean(polygamma(1, d[ok] / 2)))
    if covariate is None:
        emean = float(e.mean())
        evar = float(((e - emean) ** 2).sum() / (len(e) - 1) - tri)
        if evar <= 0:
            return float(np.exp(emean)), np.inf
        d0 = 2 * _trigamma_inverse(evar)
        s02 = float(np.exp(emean + digamma(d0 / 2) - np.log(d0 / 2)))
        return s02, float(d0)
    u = np.log1p(np.asarray(covariate, float))
    n = int(ok.sum())
    k = max(2, min(trend_df, n - 2, len(np.unique(u[ok]))))
    knots = np.quantile(u[ok], np.linspace(0, 1, k))
    B = ns_basis(u[ok], knots)
    coef, *_ = np.linalg.lstsq(B, e, rcond=None)
    res = e - B @ coef
    rss = float(res @ res)
    evar = rss / (n - k) - tri
    rss0 = float(((e - e.mean()) ** 2).sum())
    F = ((rss0 - rss) / (k - 1)) / (rss / (n - k))
    p = float(f_dist.sf(F, k - 1, n - k))
    cov = rss / (n - k) * np.linalg.inv(B.T @ B)
    d0 = 2 * _trigamma_inverse(evar) if evar > 0 else np.inf
    offset = float(digamma(d0 / 2) - np.log(d0 / 2)) if np.isfinite(d0) else 0.0
    trend = Trend(knots, coef, cov, offset, p, n)
    return np.exp(ns_basis(u, knots) @ coef + offset), float(d0), trend


TREND_P = 0.05  # the prior follows severity when the trend's F test against a constant prior has p below this


def unit_severity(df: pd.DataFrame) -> np.ndarray:
    """Per row, its trial unit's non-treated severity (the mean of `severity_check` over the unit's rows:
    they share the check)."""
    d = df.reset_index(drop=True)
    keys = [k for k in UNIT if k in d.columns]
    return d.groupby(keys, dropna=False, sort=False)["severity_check"].transform("mean").to_numpy(float)


def moderation(df: pd.DataFrame, scale: Scale = SCALE, trend: bool | None = None) -> Moderation:
    """`Moderation` of the yield MSE over the trial units of `df` (on the CV² scale, MSE / check², or
    MSE / the unit's mean yield² with `scale="unit"`, `benefit_sampling_cov`). Units
    without error df (the means-only trials) enter the posterior, not the prior, with df imputed as
    (n_C − 1) · (treatments in the unit's rows): an RCBD's (r − 1)(t − 1) counting only the rows given,
    so a lower bound.

    `trend`: the prior's CV a smooth function of the unit's non-treated severity (`Trend`) or one constant;
    None (the default, published): the trend when its F test against a constant prior has p < `TREND_P`
    (plot CV that varies systematically with disease pressure), else constant."""
    keys = [k for k in UNIT if k in df.columns]
    d = df.reset_index(drop=True)
    if scale == "unit":
        d = d.assign(yield_check=unit_mean_yield(d))
    for c in ("yield_df", "yield_check_n"):
        if c not in d:
            d[c] = np.nan
    d = d.assign(_sev=unit_severity(d)) if "severity_check" in d else d.assign(_sev=np.nan)
    g = d.groupby(keys, dropna=False, sort=False)
    u = g.agg(mse=("yield_mse", "first"), check=("yield_check", "first"), n_c=("yield_check_n", "first"),
              df=("yield_df", "first"), k=("yield_treated", "size"), severity=("_sev", "first"))  # fmt: skip
    u["s2"] = u["mse"] / u["check"] ** 2
    u["df_imputed"] = u["df"].isna() & u["s2"].notna()
    u.loc[u["df_imputed"], "df"] = (u["n_c"] - 1).clip(lower=1) * u["k"]
    prior = u[~u["df_imputed"] & u["s2"].notna() & (u["df"] > 0)]
    if len(prior) < 3:  # nothing to estimate a prior from: every unit keeps its own MSE
        u["s02"] = u["s2"]
        u["s2_moderated"] = u["s2"]
        return Moderation(float(u["s2"].mean()), 0.0, u.reset_index())
    s02, d0 = moderate(prior["s2"].to_numpy(), prior["df"].to_numpy())
    tr = None
    if trend is not False and prior["severity"].notna().all() and len(prior) >= 6:
        _, d0_t, tr_fit = moderate(
            prior["s2"].to_numpy(), prior["df"].to_numpy(), prior["severity"].to_numpy()
        )
        if trend or tr_fit.p < TREND_P:
            tr, d0 = tr_fit, d0_t
    if tr is not None:
        u["s02"] = np.exp(tr.log_s02(u["severity"].fillna(prior["severity"].median()).to_numpy())[0])
        s02 = float(np.exp(tr.log_s02(float(prior["severity"].median()))[0][0]))
    else:
        u["s02"] = s02
    if np.isfinite(d0):
        u["s2_moderated"] = (d0 * u["s02"] + u["df"] * u["s2"]) / (d0 + u["df"])
    else:
        u["s2_moderated"] = u["s02"]
    u.loc[u["s2"].isna(), "s2_moderated"] = u["s02"]
    return Moderation(s02, d0, u.reset_index(), tr)


Variance = Literal["own", "pooled", "moderated"]


def benefit_sampling_cov(
    df: pd.DataFrame,
    pooled: bool = False,
    variance: Variance = "own",
    scale: Scale = SCALE,
    trend: bool | None = None,
    heterogeneity: bool | None = None,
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
    crop's by its error df (`moderation`; `trend` as there: toward a CV that follows non-treated severity when
    the crop's plot CV does).

    `heterogeneity` (default `HETEROGENEITY`): carry each row's z = log(1 + S / `HET_K`) of its unit's
    non-treated severity, so the meta-analytic model lets the field SD vary with severity (D21)."""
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
        mod = moderation(d, scale="row", trend=trend)  # d already at the scale asked for
        keys = [k for k in UNIT if k in d.columns]
        s2m = d[keys].merge(mod.units[[*keys, "s2_moderated"]], on=keys, how="left")["s2_moderated"]
        mse = s2m.to_numpy(float) * c**2
        if not np.isfinite(mse).all():  # units without an MSE and no prior: the pooled CV
            mse = np.where(np.isfinite(mse), mse, pooled_cv2(d) * c**2)
        n_t[~np.isfinite(n_t)] = np.nanmedian(n_t)
        n_c[~np.isfinite(n_c)] = np.nanmedian(n_c)
        notes.append(
            f"MSEs moderated toward the crop's CV {mod.cv:.3f}"
            + (" (a smooth trend in non-treated severity)" if mod.trend is not None else "")
            + " with prior df "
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
    het = HETEROGENEITY if heterogeneity is None else heterogeneity
    z = None
    if het and "severity_check" in d:
        sev = unit_severity(d)
        if np.isfinite(sev).all():
            z = np.log1p(np.clip(sev, 0, None) / HET_K)
    return SamplingCov(blocks, covs, imputed, notes, z, HET_K)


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


# ── the negative-control screen (D21, review B I4) ──

# Treatments none of whose products is meant to control disease or to act on the crop like a fungicide:
# additives and foliar nutrients (the export's product types). Biologicals and herbicides are not negative
# controls: in soybean they are white-mold programs (Cobra, Heads Up, Contans).
NEGATIVE_TYPES = frozenset({"other", "nutrient"})
NEGATIVE_Z = 3.0
NEGATIVE_RULE = (
    "a treatment whose products are all additives or foliar nutrients (product types 'other' and "
    "'nutrient'; adjuvants ignored) is a negative control: it should yield about what the non-treated check "
    "does. Per trial with negative controls, the GLS mean of their yield benefits (T / C − 1) over the trial's "
    "rows, with each unit's own sampling covariance (its MSE at the unit's mean yield, rows sharing the "
    "check), and its z = mean / SE; a trial with |z| > 3 has a check (or plots) that cannot be trusted and is "
    "left out of the fit whole, pending its trial team. Set on 2026-12-12 (D21) before looking at which "
    "trials it catches."
)


def negative_control(products: str, types: dict[str, str]) -> bool:
    """True when every product of the treatment (`products`: ' fb '-joined applications of ' + '-joined
    products) is a negative control's (`NEGATIVE_TYPES`); adjuvants are ignored, at least one product left."""
    names = [p.strip() for a in str(products).split(" fb ") for p in a.split(" + ") if p.strip()]
    named = [p for p in names if types.get(p) != "adjuvant"]
    return bool(named) and all(types.get(p) in NEGATIVE_TYPES for p in named)


def negative_controls(df: pd.DataFrame, types: dict[str, str]) -> pd.DataFrame:
    """`NEGATIVE_RULE` over the ingested rows `df` (every treatment, with `products`, yields, MSE, plot
    counts): one row per trial with negative controls: rows, their products, mean benefit, SE, z, and
    `flagged`."""
    d = df[df["yield_treated"].notna() & df["yield_check"].notna() & (df["yield_check"] > 0)].reset_index(
        drop=True
    )
    neg = d["products"].map(lambda s: negative_control(s, types)).to_numpy(bool)
    if not neg.any():
        return pd.DataFrame(columns=["trial_id", "rows", "products", "mean_benefit", "se", "z", "flagged"])
    trials = set(d.loc[neg, "trial_id"])
    sub = d[d["trial_id"].isin(trials)].reset_index(drop=True)
    neg = sub["products"].map(lambda s: negative_control(s, types)).to_numpy(bool)
    y = (sub["yield_treated"] / sub["yield_check"] - 1).to_numpy(float)
    V = benefit_sampling_cov(sub, variance="own", heterogeneity=False).dense()
    out = []
    for t in sorted(trials):
        idx = np.flatnonzero((sub["trial_id"] == t).to_numpy() & neg)
        Vk = V[np.ix_(idx, idx)]
        one = np.ones(len(idx))
        w = np.linalg.solve(Vk, one)
        se = float(1 / np.sqrt(one @ w))
        mean = float(w @ y[idx] / (one @ w))
        out.append(
            {
                "trial_id": t,
                "rows": len(idx),
                "products": "; ".join(sorted(set(sub.loc[idx, "products"]))),
                "check_yield": float(sub.loc[idx, "yield_check"].mean()),
                "mean_benefit": mean,
                "se": se,
                "z": mean / se,
                "flagged": bool(abs(mean / se) > NEGATIVE_Z),
            }
        )
    return pd.DataFrame(out)


def crop_negative_controls(
    crop: str, df: pd.DataFrame | None = None, export: dict[str, pd.DataFrame] | None = None
) -> pd.DataFrame:
    """`negative_controls` over every ingested treatment of a crop, with its export's product types (`df`
    and `export`: the ingested table and the export's tables, if already read)."""
    df = ingest.load(crop) if df is None else df
    export = ingest.read_export(ingest.CROPS[crop].system)[0] if export is None else export
    types = dict(zip(export["products"]["product"], export["products"]["type"], strict=True))
    return negative_controls(df, types)


# ── a rate against its soybean label range (white mold and soybean foliar) ──

RATE_TOL = 0.01  # a rate within 1% of a bound is on the label


def rate_status(
    product: str, rate: str, unit: str, labels: pd.DataFrame, units: dict[tuple[str, str], float]
) -> tuple[str, str]:
    """('on', '') | ('off', why) | ('unknown', why) | ('unchecked', why) for one product's rate. `labels`: the
    soybean rows of label-rates.csv by product; `units`: the factor from a rate's unit to the label's, for
    the pairs the crop converts."""
    if product not in labels.index:
        return "unchecked", f"{product}: no soybean label range"
    lab = labels.loc[product]
    try:
        r = float(rate)
    except ValueError:
        return "unknown", f"{product}: rate not recorded"
    lo, hi, lunit = lab["rate_min"], lab["rate_max"], lab["rate_unit"]
    factor = 1.0 if unit == lunit else units.get((unit, lunit))
    try:
        lo, hi = float(lo), float(hi)
    except ValueError:
        factor = None
    if factor is None:
        return "unchecked", f"{product}: {rate} {unit or '(no unit)'} vs label {lo}–{hi} {lunit}"
    v = r * factor
    if v < lo * (1 - RATE_TOL) or v > hi * (1 + RATE_TOL):
        return "off", f"{product} {rate} {unit} (label {lo:g}–{hi:g} {lunit})"
    return "on", ""
