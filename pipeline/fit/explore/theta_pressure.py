"""Does disease control θ depend on disease pressure, in every crop system, and does θ(pressure) improve the yield
models? Exploratory: nothing is published.

    uv run python -m pipeline.fit.explore.theta_pressure [crop ...] [--force-yield] [--quick]

Crops: corn, soybean (white mold), alfalfa, soybean-foliar. Writes pipeline/build/<crop>/theta_pressure.md and
.json. A soybean foliar statistics plan (a trial coordinator's, section 10) found that the log ratio of treated to
check severity falls with log check severity (slope −0.20, about −0.05 of it the "check on both sides" artifact),
and read the gap between the ratio-of-sums θ and the mean-of-log-ratios θ as that dependence. Our θ is constant
per program everywhere (docs/methods.md §3, §4). This script tests the claim on each crop's data.

**1. Efficacy meta-regression with a pressure slope.** Rows: one per trial unit × treatment (corn: × named
disease), the program the yield fit publishes, the unit's check mean C ≥ `CHECK_MIN` (2%, corn's efficacy rule,
D26: below it the ratio is mostly rating noise; 1% and 5% as sensitivity, 1% the plan's choice). Response y =
log((T + c) / (C + c)), c = 0.1 (efficacy.OFFSET). Covariate z = log C − z₀, z₀ the median of log C over the
units (blocks) at the primary threshold. Sampling covariance as efficacy.py: each unit's plot variance (MSE) as
a squared CV of the unit's mean severity M, moderated toward the crop's (corn: the disease's) median CV² with 4
prior df, then Var = s̃² / (M + c)² · (1/n_T + 1/n_C), rows sharing a check covarying by the check's part.
Corn: the published efficacy model (disease means, program × disease deviations with an unstructured G, trial
and trial × disease intercepts, residual) plus a slope common to the diseases, or one per disease. Other crops:
intercept + slope, program random intercepts, trial intercepts, plus the trial unit (soybean, alfalfa: one cut
of one interval's plots) and the site where they partition the rows differently and have ≥ 5 levels, residual.
REML for estimates; ML for the likelihood-ratio test and AIC against the constant model (the fixed effects
differ). CR2 cluster-robust SE by trial (`explore/robust.py`, Satterthwaite df).

**2. The artifact under a true slope of 0.** Each crop's data are simulated with θ constant per program (×
disease): the true check mean is each unit's observed check mean (every unit with C > 0, so the threshold acts
on simulated checks, with its selection effect), log θ_true = the constant REML fit's program (× disease) level
plus trial / unit / site / residual deviations drawn at the fitted SDs, the true treated mean θ_true · C; the
means are observed with normal noise at the unit's moderated plot variance over the plot counts, the check's
noise shared by the unit's rows, truncated at 0. Each replicate is refitted by GLS with the variance
components held at the constant fit's (V = the random part + V₀ at the replicate's unit means): the slope's
null distribution (mean, SD) and its false-positive rate at p < 0.05 by the model SE and by CR2 (t on
trials − 1 df). A noise-free replicate isolates the offset's own contribution (with c > 0 a constant θ is not
a constant log((θC + c)/(C + c))). Small crops also get full REML refits (`N_REFIT`) to check the shortcut.
**SIMEX** for the error in log C (shared by every row of a unit, since all compare with one check): extra
noise of variance λ · s̃²/(n_C C²) added to log C, which moves both the response and the covariate, λ = 0.5, 1,
1.5, 2, `SIMEX_B` replicates each, GLS with the slope fit's components held; the mean slope per λ is fitted by a
quadratic (and a linear) in λ and extrapolated to λ = −1. SIMEX is also run on null replicates to show how
much of the artifact it removes (it corrects for the shared error, not for selection, truncation or the
offset). Seed `SEED`; every random stream derives from it.

**3. The rating-floor explanation.** The raw slope and its null mean at check ≥ 1%, 2%, 5% (and 10% where the
data allow): a slope driven by treated plots that cannot be rated below the scale's resolution at low pressure
should fade as the threshold rises. Raw θ by pressure class (ratio of sums, and the geometric mean of
(T + c)/(C + c)) per program and pooled, as the sanity check on the model.

**4. The yield model with θ_p(S)** (run where the slope survives the artifact check, or with `--force-yield`).
The crop's published model (`<crop>.published_model`'s Spec; soybean foliar: the linear form of
explore/soybean_foliar.py on its rated rows) refitted with each row's θ a function of the unit's non-treated
severity S, monkeypatched through the Spec's `thetas` and `covariates` (shared modules not edited):

- *hard*: θ_p(S) = [exp(η_p(S)) · (S + c) − c] / S, η_p(S) = a_p + b · (log S − z₀) with log S held at the
  efficacy data's edges beyond them, then θ clipped to [0, 1] (the plan's §10.6);
- *smooth*: log θ_p(S) = a_p + b · G · tanh(g(S) / G), g(S) = log((S + k) / (S₀ + k)), k = `CHECK_MIN` (flat
  below the data, where θ is not measured), S₀ = exp(z₀), G = g at the data's largest check (bounded above
  smoothly), then a smooth cap θ / (1 + θ^m)^(1/m), m = `SOFT_CAP_M`: no corner anywhere.
- *constant (log-ratio scale)*: exp(a_p) from the constant meta-regression: separates the change of scale
  (typical trial, a median) from the pressure dependence. Corn's published θ is already on this scale.

Corn: each row's θ is its disease mix, Σ_d w_d θ_p,d(w_d · S) + w_other θ_p,mix(S) (D27), with the common
slope. Scored against the published constant-θ fit by D17/D19/D20's metrics: leave-trial-out log score
(paired), ML AIC (θ(S) adds no yield parameters: b comes from the efficacy fit), calibration by pressure
class, and the realism check's shape tests (kink, monotone, intervals) on the severity sweep with the
coefficients' SE (θ's uncertainty not carried).

Caveats: normal noise at the means is rough at low severity (ratings are skewed and bounded); the GLS
shortcut holds the variance components; corn's yield step uses the mix θ only (not each disease named).
"""

from __future__ import annotations

import dataclasses
import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy import linalg, stats

from pipeline import ingest
from pipeline.fit import checks, prepare, response, yield_model
from pipeline.fit import published as pm
from pipeline.fit.explore import robust
from pipeline.fit.explore.corn_slopes import _jsonable
from pipeline.fit.meta import MetaFit, SamplingCov, fit_meta
from pipeline.fit.report import md_table
from pipeline.fit.theta import ThetaFit, fit_theta

CROPS = ("corn", "soybean", "alfalfa", "soybean-foliar", "soybean-foliar-ld")
OFFSET = 0.1
DF_PRIOR = 4.0
CHECK_MIN = 2.0
THRESHOLDS = (1.0, 2.0, 5.0, 10.0)
MIN_TRIALS_AT_THRESHOLD = 10
SEED = 20261217
N_NULL = 400  # GLS null replicates at the primary threshold
N_NULL_SENS = 150  # at the other thresholds
N_REFIT = 40  # full REML refits of null replicates (small crops)
SIMEX_LAMBDAS = (0.5, 1.0, 1.5, 2.0)
SIMEX_B = 100
SIMEX_NULL = 40  # null replicates SIMEX is run on
SOFT_CAP_M = 10.0
PRESSURE_CLASSES = (2.0, 5.0, 10.0, 20.0)  # raw θ by check class: [2, 5), [5, 10), [10, 20), ≥ 20
OUT = ingest.BUILD


# ── rows ──


def _key(s: pd.Series) -> pd.Series:
    def one(v) -> str:
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return ""
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v)

    return s.map(one)


def _unit(d: pd.DataFrame) -> pd.Series:
    return pd.concat([_key(d[k]) for k in ingest.UNIT], axis=1).agg("|".join, axis=1)


def _moderate(cv2: np.ndarray, df: np.ndarray, prior: np.ndarray) -> np.ndarray:
    ok = np.isfinite(cv2) & (df > 0)
    return np.where(
        ok,
        (np.where(ok, df, 0) * np.nan_to_num(cv2) + DF_PRIOR * prior) / (np.where(ok, df, 0) + DF_PRIOR),
        prior,
    )


def corn_pool() -> tuple[pd.DataFrame, dict]:
    """Every corn efficacy row (in-fit rows × named fitted disease) with a check above 0."""
    from pipeline.fit import efficacy

    d = efficacy.rows(settings=efficacy.Settings(check_min=0.0))
    diseases, _ = efficacy.fitted_diseases(d[d["severity_check"] >= efficacy.CHECK_MIN])
    d = d[d["disease"].isin(diseases) & (d["severity_check"] > 0)].reset_index(drop=True)
    M = d["severity_mean"].to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv2 = np.where((M > 0) & np.isfinite(d["severity_mse"]), d["severity_mse"] / M**2, np.nan)
    d = d.assign(_cv2=cv2)
    prim = d[d["severity_check"] >= CHECK_MIN].drop_duplicates("block")
    prior = d["disease"].map(prim.groupby("disease")["_cv2"].median()).to_numpy(float)
    s2 = _moderate(cv2, d["severity_df"].fillna(0).to_numpy(float), prior) * M**2
    out = pd.DataFrame(
        {
            "trial_id": d["trial_id"].astype(str),
            "unit": d["unit"],
            "block": d["block"],
            "program": d["published"],
            "disease": d["disease"],
            "C": d["severity_check"].astype(float),
            "T": d["severity_treated"].clip(lower=0).astype(float),
            "nT": d["severity_treated_n"].astype(float),
            "nC": d["severity_check_n"].astype(float),
            "M": M,
            "s2": s2,
            "year": d["year"].astype(int),
            "state": d["state"],
        }
    )
    return out, {"diseases": diseases}


def _generic_pool(d: pd.DataFrame) -> pd.DataFrame:
    """Rows of a crop without diseases (`published`, severities, the unit's MSE): one block per unit."""
    d = d[d["severity_check"].notna() & d["severity_treated"].notna()].copy()
    d = d[(d["severity_treated_n"].fillna(0) >= 1) & (d["severity_check_n"].fillna(0) >= 1)]
    d["unit"] = _unit(d)
    d["T"] = d["severity_treated"].clip(lower=0).astype(float)
    d["C"] = d["severity_check"].astype(float)
    # the unit's mean severity: its check once and each treated mean once
    g = d.groupby("unit")
    M = (g["C"].first() + g["T"].sum()) / (1 + g["T"].size())
    d["M"] = d["unit"].map(M)
    d = d[d["C"] > 0].reset_index(drop=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv2 = np.where((d["M"] > 0) & np.isfinite(d["severity_mse"]), d["severity_mse"] / d["M"] ** 2, np.nan)
    d["_cv2"] = cv2
    prim = d[d["C"] >= CHECK_MIN].drop_duplicates("unit")
    prior = float(np.nanmedian(prim["_cv2"]))
    s2 = _moderate(cv2, d["severity_df"].fillna(0).to_numpy(float), np.full(len(d), prior)) * d["M"] ** 2
    return pd.DataFrame(
        {
            "trial_id": d["trial_id"].astype(str),
            "unit": d["unit"],
            "block": d["unit"],
            "program": d["published"].astype(str),
            "disease": "all",
            "C": d["C"],
            "T": d["T"],
            "nT": d["severity_treated_n"].astype(float),
            "nC": d["severity_check_n"].astype(float),
            "M": d["M"].astype(float),
            "s2": s2.astype(float),
            "year": d["year"].astype(int),
            "state": d["state"],
        }
    )


def soybean_rows() -> pd.DataFrame:
    from pipeline.fit import soybean

    return soybean.fit_rows()


def alfalfa_rows() -> tuple[pd.DataFrame, pd.DataFrame]:
    from pipeline.fit import alfalfa

    return alfalfa.fit_rows()


def foliar_rows() -> pd.DataFrame:
    """Soybean foliar: the rated rows of the programs explore/soybean_foliar.py fits (D14's minimum, screen)."""
    from pipeline.fit.explore import soybean_foliar as sf

    rows, _, nc = sf.build_rows()
    flagged = set(nc.loc[nc["flagged"], "trial_id"]) if len(nc) else set()
    rows = rows[~rows["trial_id"].isin(flagged)]
    d = prepare.describe(rows)
    rows = rows[rows["published"].isin(list(d.index[d["publish"]]))]
    return rows[rows["severity_check"].notna()].reset_index(drop=True)


LD_DISEASES = ("frogeye leaf spot", "Septoria brown spot")


def ld_severity(ratings: pd.DataFrame, plots: pd.DataFrame) -> pd.DataFrame:
    """The statistics plan's leaf disease, LD = frogeye leaf spot + Septoria brown spot severity per plot (%):
    patched into `ingest.SEVERITY` in this process for the `soybean-foliar-ld` variant."""
    r = ratings[(ratings["rating"] == "Foliar disease") & (ratings["measure"] == "severity_pct")].copy()
    r = r[r["disease"].isin(LD_DISEASES)]
    r["measure"] = "whole_plot"
    per = ingest.corn_ratings(r)
    out = per.groupby(["trial_id", "plot"], as_index=False)["value"].sum()
    return out.assign(harvest="1", source="LD (FLS + SBS)")[
        ["trial_id", "plot", "harvest", "value", "source"]
    ]


def use_ld() -> None:
    ingest.SEVERITY["soybean-foliar"] = ld_severity


def pool(crop: str) -> tuple[pd.DataFrame, dict]:
    if crop == "soybean-foliar-ld":
        use_ld()
        return _generic_pool(foliar_rows()), {}
    if crop == "corn":
        return corn_pool()
    if crop == "soybean":
        return _generic_pool(soybean_rows()), {}
    if crop == "alfalfa":
        rows, theta_rows = alfalfa_rows()
        t = theta_rows[theta_rows["published"].isin(rows["published"].unique())]
        return _generic_pool(t), {}
    if crop == "soybean-foliar":
        return _generic_pool(foliar_rows()), {}
    raise ValueError(crop)


def _same_partition(a: np.ndarray, b: np.ndarray) -> bool:
    pairs = pd.Series(list(zip(a, b, strict=True))).nunique()
    return pairs == pd.Series(a).nunique() == pd.Series(b).nunique()


def groups_for(d: pd.DataFrame, crop: str) -> dict[str, np.ndarray]:
    trial = d["trial_id"].to_numpy(str)
    if crop == "corn":
        return {"trial": trial, "trial × disease": (d["trial_id"] + "|" + d["disease"]).to_numpy(str)}
    g = {"trial": trial}
    unit = d["unit"].to_numpy(str)
    if pd.Series(unit).nunique() >= 5 and not _same_partition(unit, trial):
        g["unit"] = unit
    site = prepare.site(d).to_numpy(str)
    if pd.Series(site).nunique() >= 5 and not _same_partition(site, trial):
        g["site"] = site
    return g


# ── the meta-regression ──


def v0(d: pd.DataFrame, M: np.ndarray | None = None) -> SamplingCov:
    """Known sampling covariance of y (module docstring); `M` replaces the unit means (simulation)."""
    M = d["M"].to_numpy(float) if M is None else M
    scale = d["s2"].to_numpy(float) / (M + OFFSET) ** 2
    nt, nc = d["nT"].to_numpy(float), d["nC"].to_numpy(float)
    blocks, covs = [], []
    for _, idx in d.groupby("block", sort=False).indices.items():
        idx = np.asarray(idx)
        f = scale[idx[0]]
        c = np.full((len(idx), len(idx)), f / nc[idx[0]])
        c[np.diag_indices(len(idx))] = f * (1 / nt[idx] + 1 / nc[idx])
        blocks.append(idx)
        covs.append(c)
    return SamplingCov(blocks, covs, np.zeros(len(d), bool), [])


def v0_dense(d: pd.DataFrame, M: np.ndarray | None = None) -> np.ndarray:
    return v0(d, M).dense()


def response_y(T: np.ndarray, C: np.ndarray) -> np.ndarray:
    return np.log((T + OFFSET) / (C + OFFSET))


def design(d: pd.DataFrame, crop: str, slope: str | None, z0: float, logC: np.ndarray | None = None):
    """(X, random columns, cov) for the meta-regression; `slope` None, 'common' or 'disease'."""
    z = (np.log(d["C"].to_numpy(float)) if logC is None else logC) - z0
    if crop == "corn":
        dis = d["disease"].to_numpy(str)
        levels = sorted(pd.unique(dis), key=list(DISEASE_ORDER).index if DISEASE_ORDER else None)
        X = pd.DataFrame({f"d:{x}": (dis == x).astype(float) for x in levels})
        if slope == "common":
            X["z"] = z
        elif slope == "disease":
            for x in levels:
                X[f"z:{x}"] = z * (dis == x)
        return X, [c for c in X.columns if c.startswith("d:")], "unstructured"
    X = pd.DataFrame({"intercept": np.ones(len(d))})
    if slope:
        X["z"] = z
    return X, ["intercept"], "diagonal"


DISEASE_ORDER: tuple[str, ...] = ()


def fit_eff(d: pd.DataFrame, crop: str, slope: str | None, z0: float, method: str = "REML") -> MetaFit:
    X, random, cov = design(d, crop, slope, z0)
    y = response_y(d["T"].to_numpy(float), d["C"].to_numpy(float))
    return fit_meta(X, y, d["program"], random, v0(d), groups_for(d, crop), cov=cov, method=method, het=False)


def slope_summary(f: MetaFit, d: pd.DataFrame, col: str = "z") -> dict:
    """The slope's estimate, model SE and p, CR2 SE by trial with its Satterthwaite df and p."""
    j = list(f.fixed).index(col)
    b = float(f.beta[col])
    se = float(np.sqrt(f.cov_beta.loc[col, col]))
    rb = robust.cr2(f.X, f.y, f.marginal_cov(), d["trial_id"].to_numpy(str))
    se2 = float(np.sqrt(rb.cov_cr2[j, j]))
    df = float(rb.df(np.eye(len(f.fixed))[j]))
    return {
        "slope": b,
        "se": se,
        "p": float(2 * stats.norm.sf(abs(b / se))),
        "cr2_se": se2,
        "cr2_df": df,
        "cr2_p": float(2 * stats.t.sf(abs(b / se2), df)),
    }


def components(f: MetaFit) -> dict[str, float]:
    out = {f"{k} SD": float(np.sqrt(v)) for k, v in f.group_var.items()}
    out["residual SD"] = float(np.sqrt(f.sigma2))
    pc = f.program_cov.to_numpy()
    out["program SD (mean over terms)"] = float(np.sqrt(np.mean(np.diag(pc))))
    return out


# ── GLS with the variance components held ──


def v_random(f: MetaFit, d: pd.DataFrame, crop: str) -> np.ndarray:
    """The random part of V (program deviations, groupings, residual) for rows `d`, at `f`'s components."""
    n = len(d)
    prog = d["program"].to_numpy(str)
    same = prog[:, None] == prog[None, :]
    G = f.program_cov
    if crop == "corn":
        cols = [f"d:{x}" for x in d["disease"]]
        idx = np.array([list(G.columns).index(c) for c in cols])
        V = same * G.to_numpy()[np.ix_(idx, idx)]
    else:
        V = same * float(G.to_numpy()[0, 0])
    for g, lab in groups_for(d, crop).items():
        if g in f.group_var:
            V = V + f.group_var[g] * (lab[:, None] == lab[None, :])
    return V + f.sigma2 * np.eye(n)


def gls(X: np.ndarray, y: np.ndarray, V: np.ndarray, cf=None):
    cf = cf or linalg.cho_factor(V, lower=True, check_finite=False)
    WX = linalg.cho_solve(cf, X, check_finite=False)
    M = linalg.inv(X.T @ WX)
    beta = M @ (WX.T @ y)
    return beta, M, WX, cf


def cr2_se(X, y, V, clusters, beta, M, WX) -> np.ndarray:
    """CR2 SEs (no df), as robust.cr2's, for the simulations."""
    e = y - X @ beta
    WXM = WX @ M
    p = X.shape[1]
    meat = np.zeros((p, p))
    codes, _ = pd.factorize(pd.Series(clusters))
    for c in range(codes.max() + 1):
        idx = np.flatnonzero(codes == c)
        Vcc = V[np.ix_(idx, idx)]
        D = linalg.cholesky(Vcc, lower=False)
        B = Vcc - X[idx] @ M @ X[idx].T
        A = D.T @ robust._inv_sqrt_psd(D @ B @ D.T) @ D
        g = WXM[idx].T @ (A @ e[idx])
        meat += np.outer(g, g)
    return np.sqrt(np.diag(meat))


# ── simulation ──


@dataclasses.dataclass(frozen=True)
class Truth:
    """What the null simulation holds fixed: per pool row, the true check mean and true log θ level."""

    mu_C: np.ndarray
    level: np.ndarray  # program (× disease) log θ
    group_sd: dict[str, float]
    resid_sd: float


def truth_from(f: MetaFit, d: pd.DataFrame, crop: str) -> Truth:
    coef = f.coefficients
    if crop == "corn":
        level = np.array([coef.loc[p, f"d:{x}"] for p, x in zip(d["program"], d["disease"], strict=True)])
    else:
        level = coef.loc[d["program"], "intercept"].to_numpy(float)
    return Truth(
        d["C"].to_numpy(float),
        level,
        {g: float(np.sqrt(v)) for g, v in f.group_var.items()},
        float(np.sqrt(f.sigma2)),
    )


def simulate(d: pd.DataFrame, gl: dict, tr: Truth, rng: np.random.Generator, noise: bool = True):
    """One null replicate on the pool: (T, C, M) simulated (module docstring); `gl` its groupings."""
    n = len(d)
    lt = tr.level.copy()
    for g, lab in gl.items():
        sd = tr.group_sd.get(g, 0.0)
        codes, uniq = pd.factorize(pd.Series(lab))
        lt = lt + rng.normal(0, sd, len(uniq))[codes]
    lt = lt + rng.normal(0, tr.resid_sd, n)
    mu_T = np.exp(lt) * tr.mu_C
    s = np.sqrt(d["s2"].to_numpy(float))
    bcodes, buniq = pd.factorize(d["block"])
    eC = rng.normal(0, 1, len(buniq))[bcodes] * s / np.sqrt(d["nC"].to_numpy(float))
    eT = rng.normal(0, 1, n) * s / np.sqrt(d["nT"].to_numpy(float))
    if not noise:
        eC, eT = eC * 0, eT * 0
    C = np.maximum(tr.mu_C + eC, 0.0)
    T = np.maximum(mu_T + eT, 0.0)
    # the unit mean moves by the block's mean noise (check once, each treated mean once)
    dfb = pd.DataFrame({"b": bcodes, "eC": C - tr.mu_C, "eT": T - mu_T})
    first = dfb.groupby("b")["eC"].first()
    sumT = dfb.groupby("b")["eT"].sum()
    cnt = dfb.groupby("b").size()
    shift = ((first + sumT) / (1 + cnt)).to_numpy()[bcodes]
    M = np.maximum(d["M"].to_numpy(float) + shift, 1e-6)
    return T, C, M


def null_gls(
    d: pd.DataFrame,
    crop: str,
    f0: MetaFit,
    threshold: float,
    z0: float,
    n: int,
    seed: int,
    cr2: bool = True,
    keep: int = 0,
) -> dict:
    """The slope's null distribution by GLS with f0's components held (module docstring)."""
    rng = np.random.default_rng(seed)
    tr = truth_from(f0, d, crop)
    gl = groups_for(d, crop)
    Vr_full = v_random(f0, d, crop)
    slopes, ses, cses, kept = [], [], [], []
    for r in range(n):
        T, C, M = simulate(d, gl, tr, rng)
        sel = threshold <= C
        ds = d[sel].reset_index(drop=True)
        X, _, _ = design(ds, crop, "common", z0, np.log(C[sel]))
        X = X.to_numpy(float)
        y = response_y(T[sel], C[sel])
        V = Vr_full[np.ix_(sel, sel)] + v0_dense(ds, M[sel])
        beta, Mi, WX, _ = gls(X, y, V)
        j = X.shape[1] - 1
        slopes.append(beta[j])
        ses.append(np.sqrt(Mi[j, j]))
        if cr2:
            cses.append(cr2_se(X, y, V, ds["trial_id"].to_numpy(str), beta, Mi, WX)[j])
        if r < keep:
            kept.append((T, C, M))
    s, se = np.array(slopes), np.array(ses)
    ntr = d[d["C"] >= threshold]["trial_id"].nunique()
    out = {
        "replicates": n,
        "mean": float(s.mean()),
        "sd": float(s.std(ddof=1)),
        "mc_se": float(s.std(ddof=1) / np.sqrt(n)),
        "fpr_model": float((np.abs(s / se) > stats.norm.isf(0.025)).mean()),
        "mean_model_se": float(se.mean()),
    }
    if cr2:
        cs = np.array(cses)
        out["fpr_cr2"] = float((np.abs(s / cs) > stats.t.isf(0.025, ntr - 1)).mean())
        out["mean_cr2_se"] = float(cs.mean())
    # the offset's own part, deterministic: no sampling noise, no heterogeneity, T = θ_p · C exactly
    sel = d["C"].to_numpy(float) >= threshold
    ds = d[sel].reset_index(drop=True)
    C = ds["C"].to_numpy(float)
    X, _, _ = design(ds, crop, "common", z0)
    V = Vr_full[np.ix_(sel, sel)] + v0_dense(ds)
    beta, *_ = gls(X.to_numpy(float), response_y(np.exp(tr.level[sel]) * C, C), V)
    out["noise_free_mean"] = float(beta[-1])
    out["_kept"] = kept
    return out


def null_refit(
    d: pd.DataFrame, crop: str, f0: MetaFit, threshold: float, z0: float, n: int, seed: int
) -> dict:
    """Full REML refits of null replicates (the shortcut's check)."""
    rng = np.random.default_rng(seed)
    tr = truth_from(f0, d, crop)
    gl = groups_for(d, crop)
    slopes, ps = [], []
    for _ in range(n):
        T, C, M = simulate(d, gl, tr, rng)
        sel = threshold <= C
        ds = d[sel].reset_index(drop=True).assign(T=T[sel], C=C[sel], M=M[sel])
        try:
            f = fit_eff(ds, crop, "common", z0)
        except Exception:
            continue
        b, se = float(f.beta["z"]), float(np.sqrt(f.cov_beta.loc["z", "z"]))
        slopes.append(b)
        ps.append(2 * stats.norm.sf(abs(b / se)))
    s = np.array(slopes)
    return {
        "replicates": len(s),
        "mean": float(s.mean()) if len(s) else None,
        "sd": float(s.std(ddof=1)) if len(s) > 1 else None,
        "fpr_model": float((np.array(ps) < 0.05).mean()) if len(s) else None,
    }


def simex(
    d: pd.DataFrame, crop: str, f: MetaFit, z0: float, seed: int, T=None, C=None, M=None, B: int = SIMEX_B
) -> dict:
    """SIMEX for the shared error in log C (module docstring), on rows `d` (already at the threshold), with
    `f`'s components held; T, C, M replace the observed (null replicates)."""
    rng = np.random.default_rng(seed)
    T = d["T"].to_numpy(float) if T is None else T
    C = d["C"].to_numpy(float) if C is None else C
    dd = d if M is None else d.assign(M=M)
    V = v_random(f, d, crop) + v0_dense(dd)
    cf = linalg.cho_factor(V, lower=True, check_finite=False)
    sd_log = np.sqrt(d["s2"].to_numpy(float) / d["nC"].to_numpy(float)) / C
    bcodes, buniq = pd.factorize(d["block"])
    lc = np.log(C)

    def slope(logC):
        X, _, _ = design(d, crop, "common", z0, logC)
        y = np.log(T + OFFSET) - np.log(np.exp(logC) + OFFSET)
        beta, *_ = gls(X.to_numpy(float), y, V, cf)
        return beta[-1]

    lam = [0.0, *SIMEX_LAMBDAS]
    means = [slope(lc)]
    for lm in SIMEX_LAMBDAS:
        vals = [slope(lc + np.sqrt(lm) * sd_log * rng.normal(0, 1, len(buniq))[bcodes]) for _ in range(B)]
        means.append(float(np.mean(vals)))
    lam, means = np.array(lam), np.array(means)
    q = np.polyfit(lam, means, 2)
    li = np.polyfit(lam, means, 1)
    return {
        "lambda": lam.tolist(),
        "mean_slope": means.tolist(),
        "quadratic": float(np.polyval(q, -1.0)),
        "linear": float(np.polyval(li, -1.0)),
    }


# ── raw θ by pressure class ──


def raw_by_class(d: pd.DataFrame, top: int = 8) -> pd.DataFrame:
    cuts = [*PRESSURE_CLASSES, np.inf]
    labels = [f"{a:g}–{b:g}%" if np.isfinite(b) else f"≥ {a:g}%" for a, b in itertools.pairwise(cuts)]
    d = d[d["C"] >= cuts[0]].assign(cls=pd.cut(d["C"], cuts, right=False, labels=labels))
    d = d.assign(lr=response_y(d["T"].to_numpy(float), d["C"].to_numpy(float)))
    progs = d.groupby("program")["trial_id"].nunique().sort_values(ascending=False).index[:top]
    out = []
    for name, g in [("all programs", d), *[(p, d[d["program"] == p]) for p in progs]]:
        r = {"program": name}
        for lab in labels:
            h = g[g["cls"] == lab]
            if len(h) == 0:
                r[lab] = ""
                continue
            r[lab] = (
                f"{h['T'].sum() / h['C'].sum():.2f} / {np.exp(h['lr'].mean()):.2f} ({h['trial_id'].nunique()})"
            )
        out.append(r)
    return pd.DataFrame(out)


# ── θ as a function of severity ──


@dataclasses.dataclass
class ThetaS:
    """θ_p(S) from a slope fit: per program (× disease) level a at the centre, the common slope b."""

    levels: dict  # program → level (non-corn) or program → {disease: level}
    b: float
    z0: float
    lo: float  # log C edges of the efficacy rows
    hi: float
    kind: str  # hard | smooth | constant

    def theta(self, level: np.ndarray, S: np.ndarray) -> np.ndarray:
        S = np.asarray(S, float)
        level = np.asarray(level, float)
        if self.kind == "constant":
            return np.minimum(np.exp(level), 1.0) * np.ones_like(S)
        if self.kind == "hard":
            ls = np.clip(np.log(np.maximum(S, 1e-12)), self.lo, self.hi)
            e = np.exp(level + self.b * (ls - self.z0))
            with np.errstate(divide="ignore", invalid="ignore"):
                th = np.where(S > 0, (e * (S + OFFSET) - OFFSET) / S, e)
            return np.clip(th, 0.0, 1.0)
        # smooth: g saturates smoothly at the data's edges (each side its own bound; tanh'' (0) = 0, so the
        # two halves join with matching first and second derivatives)
        k = CHECK_MIN
        s0 = np.exp(self.z0)
        g_hi = np.log((np.exp(self.hi) + k) / (s0 + k))
        g_lo = -np.log((np.exp(self.lo) + k) / (s0 + k))
        g = np.log((np.maximum(S, 0) + k) / (s0 + k))
        gs = np.where(g > 0, g_hi * np.tanh(g / g_hi), g_lo * np.tanh(g / g_lo))
        th = np.exp(level + self.b * gs)
        return th / (1 + th**SOFT_CAP_M) ** (1 / SOFT_CAP_M)


def theta_s_from(
    f: MetaFit, d: pd.DataFrame, crop: str, z0: float, kind: str, f_const: MetaFit | None = None
) -> ThetaS:
    src = f_const if kind == "constant" else f
    coef = src.coefficients
    if crop == "corn":
        dis = [c[2:] for c in coef.columns if c.startswith("d:")]
        levels = {p: {x: float(coef.loc[p, f"d:{x}"]) for x in dis} for p in coef.index}
    else:
        levels = {p: float(coef.loc[p, "intercept"]) for p in coef.index}
    b = 0.0 if kind == "constant" else float(f.beta["z"])
    lc = np.log(d["C"].to_numpy(float))
    return ThetaS(levels, b, z0, float(lc.min()), float(lc.max()), kind)


def generic_covariates(ts: ThetaS, column: str, scale: float):
    """Spec.covariates: each row's θ_p(S_row); `column` the disease term's column, scaled by `scale`."""

    def cov(rows: pd.DataFrame, theta) -> pd.DataFrame:
        out = rows.copy()
        for c in ("severity_treated", column):
            if f"{c}_obs" not in out and c in out:
                out[f"{c}_obs"] = out[c]
        S = out["severity_check"].to_numpy(float)
        lev = out["published"].map(ts.levels).to_numpy(float)
        t = ts.theta(lev, S)
        out["theta_row"] = t
        out["severity_treated"] = t * S
        out[column] = (1 - t) * S * scale
        return out

    return cov


def corn_covariates(ts: ThetaS, shares: dict[str, float], names: dict[str, str]):
    """Corn's mix (D27) with θ_p,d(w_d · S) per fitted disease and θ_p,mix(S) for the rest and the API."""

    def cov(rows: pd.DataFrame, theta) -> pd.DataFrame:
        out = rows.copy()
        for c in ("severity_treated", "disease_diff"):
            if f"{c}_obs" not in out and c in out:
                out[f"{c}_obs"] = out[c]
        S = out["severity_check"].to_numpy(float)
        progs = out["published"].to_numpy(str)
        mix_level = np.array([sum(shares[x] * ts.levels[p][x] for x in shares) for p in progs])
        t_mix = ts.theta(mix_level, S)
        if "w:other" in out:
            t = out["w:other"].to_numpy(float) * t_mix
            for i, name in names.items():
                w = out[f"w:{i}"].to_numpy(float)
                lev = np.array([ts.levels[p][name] for p in progs])
                t = t + w * ts.theta(lev, np.where(w > 0, w * S, S))
        else:
            t = t_mix
        out["theta_row"] = t
        out["severity_treated"] = t * S
        out["disease_diff"] = (1 - t) * S / 100
        return out

    return cov


def _thetafit(programs) -> ThetaFit:
    tab = pd.DataFrame({"theta": 0.5, "se": 0.0}, index=pd.Index(sorted(programs), name="program"))
    return ThetaFit(tab, np.nan, np.nan, np.nan, [])


# ── the yield model ──


def base_spec_and_rows(crop: str):
    """(Spec, rows, theta_rows, ranges, defaults, discrete) of the crop's published yield model."""
    if crop == "corn":
        from pipeline.fit import corn

        fj = json.loads((corn.ROOT / "pipeline" / "build" / "corn" / "fit.json").read_text())
        spec = corn.spec(
            response.form_from_spec(fj["model"]["form"]["spec"]), fj["model"]["form"].get("nuisance", [])
        )
        return spec, corn.fit_rows(), None, corn.RANGES, {"severity": 9.7}, {}
    if crop == "soybean":
        from pipeline.fit import soybean

        fj = json.loads((soybean.ROOT / "pipeline" / "build" / "soybean" / "fit.json").read_text())
        spec = soybean.spec(response.form_from_spec(fj["model"]["form"]["spec"]))
        return spec, soybean.fit_rows(), None, soybean.RANGES, {"severity": 32.0}, {}
    if crop == "alfalfa":
        from pipeline.fit import alfalfa

        rows, theta_rows = alfalfa.fit_rows()
        return (
            alfalfa.spec(),
            rows,
            theta_rows,
            alfalfa.RANGES,
            {"defoliation": 7.0, "cutting_interval": 30.0},
            {"cutting_interval": [30.0, 40.0]},
        )
    # soybean foliar (and its LD variant, severity patched by `pool`): the linear form on the rated rows
    # (explore/soybean_foliar.py's (ii))
    from pipeline.fit.explore import soybean_foliar as sf

    rows = foliar_rows()
    spec = pm.Spec(
        "soybean-foliar", lambda r: {"severity": fit_theta(r, program="published")}, yield_model.api_covariates,
        lambda r: pd.DataFrame({"intercept": 1.0, "disease_diff": r["disease_diff"].to_numpy(float)}, index=r.index),
        yield_model.api_frame, ["intercept", "disease_diff"], ["intercept", "disease_diff"], sf.CUTS, sf.LABELS,
    )  # fmt: skip
    return spec, rows, None, {"severity": (0.0, 50.0)}, {"severity": 10.0}, {}


def ml_fit(pub: pm.Published) -> MetaFit:
    rows, spec = pub.rows, pub.spec
    X = spec.design(rows)
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    labels = prepare.random_groups(rows, drop=False)
    slopes = {pm.slope_name(g, c): (labels[g], c) for g, c in spec.slopes}
    return fit_meta(
        X, rows["yield_benefit"], rows["published"], list(spec.random), S, prepare.random_groups(rows),
        cov="diagonal", slopes=slopes, method="ML",
    )  # fmt: skip


def realism(pub: pm.Published, ranges, defaults, discrete) -> dict:
    sev_input = pub.spec.severity_input
    f = pub.fit

    def curve(p, inp, xs, base):
        frame_in = pd.DataFrame({k: np.full(len(xs), float(v)) for k, v in base.items()})
        frame_in[inp] = xs
        X = pub.design_at(p, frame_in)
        return f.predict(p, X)

    classes = {
        lab: float(np.median(s))
        for lab, s in zip(pub.classes.labels, pub.classes.severities, strict=True)
        if len(s)
    }
    r = checks.realism(
        curve, list(f.programs), {sev_input: ranges[sev_input]}, defaults, sev_input, classes, discrete
    )
    t = r.table
    return {
        "violations": r.gated[:12],  # (1) smooth, (2) monotone, (5) intervals: what gates publishing (D28)
        "n_violations": len(r.gated),
        "zero_at_zero": len(r.zero_violations),
        "max_kink": float(t["kink"].max()),
        "sweeps": len(t),
        "not_monotone": int((t["monotone"] == False).sum()) if "monotone" in t else 0,  # noqa: E712
    }


def yield_variant(
    crop: str, name: str, ts: ThetaS | None, extra: dict, programs: list[str] | None = None
) -> dict:
    """The published model with θ_p(S) (`ts`; None: as published), scored; `programs` restricts the rows to
    the published fit's programs (the same rows for every variant)."""
    spec, rows, theta_rows, ranges, defaults, discrete = base_spec_and_rows(crop)
    if programs is not None:
        rows = rows[rows["published"].isin(programs)].reset_index(drop=True)
    if ts is not None:
        if crop == "corn":
            cov = corn_covariates(ts, extra["shares"], extra["names"])
        elif crop == "alfalfa":
            cov = generic_covariates(ts, "defoliation_diff", 1.0)
        else:
            cov = generic_covariates(ts, "disease_diff", 0.01)
        progs = set(ts.levels)
        key = "defoliation" if crop == "alfalfa" else "severity"
        spec = dataclasses.replace(
            spec, thetas=lambda r, progs=progs, key=key: {key: _thetafit(progs)}, covariates=cov
        )
    pub = pm.fit(spec, rows, theta_rows, gradients=False)
    f = pub.fit
    ml = ml_fit(pub)
    lo = response.loto(f)
    cal = response.calibration(f, pub.rows, spec.design(pub.rows), spec.cuts, spec.labels, by=spec.by)
    real = realism(pub, ranges, defaults, discrete)
    term = "defoliation" if crop == "alfalfa" else "disease_diff"
    th = (
        pub.rows["theta_row"]
        if "theta_row" in pub.rows
        else pub.rows["published"].map(next(iter(pub.theta.values())))
    )
    return {
        "variant": name,
        "programs": list(f.programs),
        "rows": int(f.n),
        "trials": int(pub.rows["trial_id"].nunique()),
        "reml": float(f.reml),
        "ml_aic": float(ml.aic),
        "beta": {t: float(f.beta[t]) for t in f.fixed},
        "se": {t: float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed},
        "term": term,
        "loto": lo.log_score,
        "_loto": lo.per_trial[["trial", "log_score"]].to_dict("list"),
        "calibration": {"p": cal.p, "passed": cal.passed, "failures": cal.failures,
                        "classes": cal.classes[["class", "environments", "observed", "predicted", "gap", "se"]]},
        "realism": real,
        "theta_rows": {"mean": float(np.mean(th)), "min": float(np.min(th)), "max": float(np.max(th))},
    }  # fmt: skip


# ── one crop ──


def run_crop(crop: str, force_yield: bool = False, quick: bool = False) -> dict:
    global DISEASE_ORDER
    t0 = time.time()
    seed = SEED + CROPS.index(crop) * 1000
    d_all, info = pool(crop)
    if crop == "corn":
        DISEASE_ORDER = tuple(info["diseases"])
    prim = d_all[d_all["C"] >= CHECK_MIN].reset_index(drop=True)
    z0 = float(np.median(np.log(prim.drop_duplicates("block")["C"])))
    res: dict = {
        "crop": crop,
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "check_min": CHECK_MIN,
        "offset": OFFSET,
        "z0": z0,
        "median_check": float(np.exp(z0)),
        "pool": {"rows": len(d_all), "trials": int(d_all["trial_id"].nunique())},
        "rows": len(prim),
        "trials": int(prim["trial_id"].nunique()),
        "programs": int(prim["program"].nunique()),
        "groups": {k: int(pd.Series(v).nunique()) for k, v in groups_for(prim, crop).items()},
        "check_range": [float(prim["C"].min()), float(prim["C"].max())],
    }
    print(crop, "rows", len(prim), flush=True)
    # 1. the fits at the primary threshold
    f0 = fit_eff(prim, crop, None, z0)
    d_all = d_all[d_all["program"].isin(f0.coefficients.index)].reset_index(drop=True)
    f1 = fit_eff(prim, crop, "common", z0)
    m0 = fit_eff(prim, crop, None, z0, "ML")
    m1 = fit_eff(prim, crop, "common", z0, "ML")
    res["constant"] = {"reml": f0.reml, "components": components(f0), "ml_aic": m0.aic}
    res["slope"] = {**slope_summary(f1, prim), "reml": f1.reml, "components": components(f1), "ml_aic": m1.aic,
                    "lrt": float(m0.reml - m1.reml), "lrt_p": float(stats.chi2.sf(m0.reml - m1.reml, 1)),
                    "d_aic": float(m1.aic - m0.aic)}  # fmt: skip
    print(crop, "slope", res["slope"]["slope"], flush=True)
    if crop == "corn":
        f2 = fit_eff(prim, crop, "disease", z0)
        m2 = fit_eff(prim, crop, "disease", z0, "ML")
        res["by_disease"] = {
            "slopes": {c[2:]: {"slope": float(f2.beta[c]), "se": float(np.sqrt(f2.cov_beta.loc[c, c])),
                               "trials": int(prim[prim["disease"] == c[2:]]["trial_id"].nunique())}
                       for c in f2.fixed if c.startswith("z:")},
            "lrt_vs_common": float(m1.reml - m2.reml),
            "lrt_p": float(stats.chi2.sf(m1.reml - m2.reml, len(info["diseases"]) - 1)),
            "d_aic_vs_common": float(m2.aic - m1.aic),
            "d_aic_vs_constant": float(m2.aic - m0.aic),
        }  # fmt: skip
    # θ levels: constant fit vs slope fit's centre
    res["raw_by_class"] = raw_by_class(prim)
    # ratio of sums vs log-ratio constant vs θ(S) check-weighted
    ts_hard = theta_s_from(f1, prim, crop, z0, "hard")
    lev = []
    for p, g in prim.groupby("program"):
        if crop == "corn":
            l1 = np.array([ts_hard.levels[p][x] for x in g["disease"]])
            l0 = np.array([f0.coefficients.loc[p, f"d:{x}"] for x in g["disease"]])
        else:
            l1 = np.full(len(g), ts_hard.levels[p])
            l0 = np.full(len(g), f0.coefficients.loc[p, "intercept"])
        C = g["C"].to_numpy(float)
        th_s = ts_hard.theta(l1, C)
        lev.append({
            "program": p, "trials": g["trial_id"].nunique(),
            "ratio_of_sums": g["T"].sum() / g["C"].sum(),
            "log_ratio_constant": float(np.exp(np.mean(l0))),
            "theta_S_check_weighted": float((th_s * C).sum() / C.sum()),
            "theta_S_at_median": float(np.mean(ts_hard.theta(l1, np.full(len(g), np.exp(z0))))),
            "theta_S_at_q10": float(np.mean(ts_hard.theta(l1, np.full(len(g), np.quantile(prim['C'], 0.1))))),
            "theta_S_at_q90": float(np.mean(ts_hard.theta(l1, np.full(len(g), np.quantile(prim['C'], 0.9))))),
        })  # fmt: skip
    res["theta_scales"] = pd.DataFrame(lev).sort_values("trials", ascending=False)
    # 2. the null and SIMEX
    nn = 60 if quick else N_NULL
    nul = null_gls(d_all, crop, f0, CHECK_MIN, z0, nn, seed + 1, keep=0 if quick else SIMEX_NULL)
    kept = nul.pop("_kept")
    res["null"] = nul
    print(crop, "null", nul["mean"], flush=True)
    if crop != "corn" and not quick:
        res["null_refit"] = null_refit(d_all, crop, f0, CHECK_MIN, z0, N_REFIT, seed + 2)
    B = 20 if quick else SIMEX_B
    res["simex"] = simex(prim, crop, f1, z0, seed + 3, B=B)
    # SIMEX on null replicates: does it remove the artifact?
    sn = []
    for i, (T, C, M) in enumerate(kept):
        sel = C >= CHECK_MIN
        ds = d_all[sel].reset_index(drop=True)
        s = simex(ds, crop, f0, z0, seed + 100 + i, T[sel], C[sel], M[sel], B=25)
        sn.append((s["mean_slope"][0], s["quadratic"]))
    if sn:
        a = np.array(sn)
        res["simex_null"] = {"replicates": len(a), "naive_mean": float(a[:, 0].mean()), "corrected_mean": float(a[:, 1].mean()),
                             "corrected_sd": float(a[:, 1].std(ddof=1))}  # fmt: skip
    # 3. thresholds
    th_rows = []
    for t in THRESHOLDS:
        dt = d_all[d_all["C"] >= t].reset_index(drop=True)
        ntr = dt["trial_id"].nunique()
        if ntr < MIN_TRIALS_AT_THRESHOLD:
            th_rows.append({"threshold": t, "rows": len(dt), "trials": ntr, "note": "too few trials"})
            continue
        if t == CHECK_MIN:
            s, n0 = res["slope"], nul
        else:
            ft = fit_eff(dt, crop, "common", z0)
            s = slope_summary(ft, dt)
            n0 = null_gls(
                d_all, crop, f0, t, z0, 40 if quick else N_NULL_SENS, seed + 10 + int(t * 10), cr2=False
            )
        th_rows.append({"threshold": t, "rows": len(dt), "trials": ntr, "slope": s["slope"], "se": s["se"],
                        "cr2_se": s["cr2_se"], "cr2_p": s["cr2_p"], "null_mean": n0["mean"],
                        "corrected": s["slope"] - n0["mean"]})  # fmt: skip
    res["thresholds"] = th_rows
    # survival: the slope less its null mean, and SIMEX's, both clear of 0 by 2 CR2 SE
    s = res["slope"]
    corr = s["slope"] - nul["mean"]
    se = max(s["cr2_se"], s["se"])  # the larger of the model and CR2 SEs (CR2 is unreliable with few trials)
    res["corrected"] = {"minus_null": corr, "simex": res["simex"]["quadratic"], "se": se,
                        "z_minus_null": corr / se, "z_simex": res["simex"]["quadratic"] / se}  # fmt: skip
    survives = bool(abs(corr) > 2 * se and abs(res["simex"]["quadratic"]) > 2 * se
                    and np.sign(corr) == np.sign(s["slope"]) == np.sign(res["simex"]["quadratic"]))  # fmt: skip
    res["survives"] = survives
    # 4. the yield model
    if survives or force_yield:
        extra = {}
        if crop == "corn":
            from pipeline.fit import corn

            rows = corn.fit_rows()
            names = corn.fitted_diseases()
            extra = {"names": names, "shares": None}
            sh = {names[i]: float(rows[f"w:{i}"].mean()) for i in names}
            tot = sum(sh.values())
            extra["shares"] = {k: v / tot for k, v in sh.items()}
        variants = [
            ("published (constant θ)", None),
            ("constant θ, log-ratio fit", theta_s_from(f1, prim, crop, z0, "constant", f0)),
            ("θ(S) hard", ts_hard),
            ("θ(S) smooth", theta_s_from(f1, prim, crop, z0, "smooth")),
        ]
        out = []
        for name, ts in variants:
            print(crop, "yield", name, flush=True)
            out.append(yield_variant(crop, name, ts, extra, out[0]["programs"] if out else None))
        base = out[0]
        bt = pd.Series(base["_loto"]["log_score"], index=base["_loto"]["trial"])
        for r in out:
            lt = pd.Series(r["_loto"]["log_score"], index=r["_loto"]["trial"])
            dd = (lt - bt).dropna()
            r["loto_gain"] = float(dd.sum())
            r["loto_gain_se"] = float(np.sqrt(len(dd)) * dd.std(ddof=1)) if len(dd) > 1 else 0.0
            r["d_aic"] = r["ml_aic"] - base["ml_aic"]
        res["yield"] = out
        # θ curves for a few programs, for the report
        S = np.array([0.5, 1, 2, 5, 10, 20, 40])
        curves = []
        for p in list(res["theta_scales"]["program"])[:6]:
            for name, ts in variants[1:]:
                if crop == "corn":
                    lev_ = sum(extra["shares"][x] * ts.levels[p][x] for x in extra["shares"])
                else:
                    lev_ = ts.levels[p]
                curves.append(
                    {
                        "program": p,
                        "variant": name,
                        **{
                            f"S={s:g}": float(v)
                            for s, v in zip(S, ts.theta(np.full(len(S), lev_), S), strict=True)
                        },
                    }
                )
        res["theta_curves"] = pd.DataFrame(curves)
    res["seconds"] = time.time() - t0
    return res


# ── report ──


def markdown(res: dict) -> str:
    c = res["crop"]
    s = res["slope"]
    n = res["null"]
    L = [
        f"# {c}: does disease control θ depend on disease pressure? (exploratory)",
        "",
        f"Generated {res['generated']} by `pipeline/fit/explore/theta_pressure.py` (method in its docstring). "
        f"Response log((T + {OFFSET})/(C + {OFFSET})) on log C − {res['z0']:.2f} (median check {res['median_check']:.1f}%), "
        f"rows with check ≥ {CHECK_MIN:g}%: {res['rows']} rows, {res['trials']} trials, {res['programs']} programs; "
        f"random intercepts {res['groups']}; checks {res['check_range'][0]:.1f}–{res['check_range'][1]:.1f}%.",
        "",
        "## 1. The pressure slope",
        "",
        md_table(
            pd.DataFrame(
                [
                    {
                        "slope (REML)": f"{s['slope']:+.3f}",
                        "model SE": f"{s['se']:.3f}",
                        "p": f"{s['p']:.2g}",
                        "CR2 SE (trial)": f"{s['cr2_se']:.3f}",
                        "CR2 df": f"{s['cr2_df']:.0f}",
                        "CR2 p": f"{s['cr2_p']:.2g}",
                        "ML LRT": f"{s['lrt']:.2f} (p {s['lrt_p']:.2g})",
                        "ΔAIC vs constant": f"{s['d_aic']:+.1f}",
                    }
                ]
            )
        ),
        "",
        "Components (constant → slope): "
        + ", ".join(
            f"{k} {res['constant']['components'][k]:.3f} → {v:.3f}" for k, v in s["components"].items()
        ),
        "",
    ]
    if "by_disease" in res:
        b = res["by_disease"]
        L += ["Slope by disease (REML):", "",
              md_table(pd.DataFrame([{"disease": k, "slope": f"{v['slope']:+.3f} ± {v['se']:.3f}", "trials": v["trials"]} for k, v in b["slopes"].items()])),
              "", f"By disease vs common: LRT {b['lrt_vs_common']:.2f} (p {b['lrt_p']:.2g}), ΔAIC {b['d_aic_vs_common']:+.1f}; vs constant ΔAIC {b['d_aic_vs_constant']:+.1f}.", ""]  # fmt: skip
    L += [
        "## 2. The artifact (true slope 0) and SIMEX",
        "",
        f"Null by GLS, components held ({n['replicates']} replicates): mean {n['mean']:+.3f} (MC SE {n['mc_se']:.3f}), "
        f"SD {n['sd']:.3f}; false positives at p < 0.05: {n['fpr_model']:.2f} by the model SE"
        + (f", {n['fpr_cr2']:.2f} by CR2" if "fpr_cr2" in n else "")
        + f". The offset alone (no sampling noise or heterogeneity, T = θ_p · C exactly): {n['noise_free_mean']:+.3f}.",
    ]
    if "null_refit" in res:
        r = res["null_refit"]
        L.append(
            f"Full REML refits ({r['replicates']}): mean {r['mean']:+.3f}, SD {r['sd']:.3f}, false positives {r['fpr_model']:.2f}."
        )
    sx = res["simex"]
    L += [
        "",
        "SIMEX (shared error in log C): mean slope by λ "
        + ", ".join(f"{lm:g}: {m:+.3f}" for lm, m in zip(sx["lambda"], sx["mean_slope"], strict=True))
        + f"; extrapolated to λ = −1: quadratic {sx['quadratic']:+.3f}, linear {sx['linear']:+.3f}.",
    ]
    if "simex_null" in res:
        sn = res["simex_null"]
        L.append(
            f"SIMEX on {sn['replicates']} null replicates: naive mean {sn['naive_mean']:+.3f}, corrected mean {sn['corrected_mean']:+.3f} (SD {sn['corrected_sd']:.3f}): the share of the artifact SIMEX removes."
        )
    cr = res["corrected"]
    L += [
        "",
        f"**Corrected slope:** raw − null mean {cr['minus_null']:+.3f} ({cr['z_minus_null']:+.1f} SE); SIMEX {cr['simex']:+.3f} ({cr['z_simex']:+.1f} SE), "
        f"SE the larger of the model's and CR2's ({cr['se']:.3f}). "
        f"**Survives** (both beyond 2 SE, same sign as raw): **{'yes' if res['survives'] else 'no'}**.",
        "",
        "## 3. Check thresholds (the rating floor)",
        "",
        md_table(
            pd.DataFrame(
                [
                    {
                        k: (f"{v:+.3f}" if isinstance(v, float) and k not in ("threshold",) else v)
                        for k, v in r.items()
                    }
                    for r in res["thresholds"]
                ]
            )
        ),
        "",
        "Raw θ by check class: ratio of sums / geometric mean of (T + c)/(C + c) (trials). The geometric mean is what the log-ratio model averages.",
        "",
        md_table(res["raw_by_class"]),
        "",
        "## θ on each scale (per program, by trials)",
        "",
        "Ratio of sums (soybean's and alfalfa's published θ), the constant log-ratio θ (typical trial, corn's scale), θ(S) (hard) "
        "weighted by check severity (what a ratio of sums estimates if θ(S) is right), and θ(S) at the checks' 10th percentile, median and 90th percentile.",
        "",
        md_table(res["theta_scales"].round(3)),
        "",
    ]
    if "yield" in res:
        L += ["## 4. The yield model with θ(S)", "",
              "Against the published constant-θ model on the same rows. LOTO gain: summed leave-trial-out log score minus the published (paired SE). "
              "ΔAIC by ML (θ(S) adds no yield parameters). Realism: the shape tests on the severity sweep (coefficient SE only).", ""]  # fmt: skip
        rows = []
        for r in res["yield"]:
            t = r["term"]
            rows.append({
                "variant": r["variant"], "rows": r["rows"],
                "slope": f"{r['beta'][t]:.4f} ± {r['se'][t]:.4f}", "intercept": f"{r['beta']['intercept']:.4f} ± {r['se']['intercept']:.4f}",
                "LOTO gain": f"{r['loto_gain']:+.1f} ± {r['loto_gain_se']:.1f}", "ΔAIC": f"{r['d_aic']:+.1f}",
                "calibration p": f"{r['calibration']['p']:.3f}" + ("" if r["calibration"]["passed"] else " FAIL"),
                "max kink": f"{r['realism']['max_kink']:.2f}", "shape violations": r["realism"]["n_violations"],
                "zero at zero (diag.)": r["realism"]["zero_at_zero"],
                "θ rows mean (min–max)": f"{r['theta_rows']['mean']:.2f} ({r['theta_rows']['min']:.2f}–{r['theta_rows']['max']:.2f})",
            })  # fmt: skip
        L += [md_table(pd.DataFrame(rows)), ""]
        for r in res["yield"]:
            if r["realism"]["violations"]:
                L.append(f"- {r['variant']}: " + "; ".join(r["realism"]["violations"][:4]))
        L += ["", "Calibration gaps by class (observed − predicted, SE), points:", ""]
        for r in res["yield"]:
            cl = pd.DataFrame(r["calibration"]["classes"])
            L.append(
                f"- {r['variant']}: "
                + ", ".join(
                    f"{100 * g:+.2f} ({100 * se:.2f})" for g, se in zip(cl["gap"], cl["se"], strict=True)
                )
            )
        L += [
            "",
            "θ_p(S) for the most-tested programs (corn: the mix):",
            "",
            md_table(res["theta_curves"].round(3)),
            "",
        ]
    L += [f"Run time {res['seconds']:.0f} s.", ""]
    return "\n".join(L)


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    return o


def one(args) -> dict:
    crop, force, quick = args
    res = run_crop(crop, force, quick)
    out = OUT / crop.removesuffix("-ld")
    stem = "theta_pressure_ld" if crop.endswith("-ld") else "theta_pressure"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{stem}.json").write_text(json.dumps(_jsonable(_clean(res)), indent=1, default=str))
    (out / f"{stem}.md").write_text(markdown(res))
    print(crop, f"{res['seconds']:.0f} s →", out / f"{stem}.md", flush=True)
    return {"crop": crop, "slope": res["slope"]["slope"], "survives": res["survives"]}


def main(argv: list[str]) -> None:
    force = "--force-yield" in argv
    quick = "--quick" in argv
    crops = [a for a in argv if not a.startswith("--")] or list(CROPS)
    if len(crops) == 1:
        print(one((crops[0], force, quick)))
        return
    with ProcessPoolExecutor(max_workers=min(4, len(crops))) as ex:
        for r in ex.map(one, [(c, force, quick) for c in crops]):
            print(r)


if __name__ == "__main__":
    main(sys.argv[1:])
