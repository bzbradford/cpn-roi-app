"""Fungicide efficacy by disease (corn): how much of each disease each program leaves, from the trials (D26).

    uv run python -m pipeline.fit.efficacy

Reads the ingest's table by disease (`ingest.load_diseases("corn")`: per trial unit × treatment × disease,
treated and check means, plot counts, the unit's mean and MSE) and the corn fit's rows
(`pipeline/build/corn/fit_rows.csv`, from `python -m pipeline.fit.corn`), which say which treatments are in
the yield fit and which published program each belongs to. Writes pipeline/build/corn/efficacy.json,
efficacy.md and efficacy_rows.csv; `pipeline.publish_efficacy` turns efficacy.json into
params/efficacy/corn.json for the API.

Every rule below was set on 2026-12-13 (D26) before the fit was run; the exploratory table that led to it
(mean of trial ratios, check ≥ 2%) had been seen.

- **What is measured.** θ, the disease left on treated plots as a share of the non-treated check's, per
  program and disease, at the plot's last rating (the ingest's leaf position: whole plot, else the ear
  leaf, else the mean of the leaves around it). Reported as percent control, 100 · (1 − θ). The model
  averages log θ, so a program's θ is its control in a typical trial: the median over trials (with the
  between-trial spread of about 0.67 on the log scale, the mean of θ over trials is about 25% higher,
  i.e. the mean percent control lower). It is not
  yield. The corn ROI model takes its θ from this fit (D27): each program × fitted disease's estimate,
  capped at 1 there (D29), weighted by each yield row's disease mix, and the program's θ over the trials'
  mix where no disease is named (`pipeline.fit.corn.efficacy_thetas`).
- **Rows.** The corn fit's in-fit rows (label rates, V10–R3 foliar timings or at planting, the published
  programs, the negative-control screen's exclusions: `pipeline.fit.corn`), joined with every named
  disease the trial rated on those plots. 'Total foliar' is a composite of the named diseases on the same
  plots and is left out. Means-only trials, if an export carried any, would have no ratings by disease
  (none in corn since the 2026-12-14 export).
- **Enough disease.** A row enters when its unit's non-treated check averaged at least `CHECK_MIN` (2%) of
  that disease: below it, the ratio is mostly rating noise.
- **The response.** y = log((T + c) / (C + c)), T and C the treated and check means, c = `OFFSET` (0.1
  percentage points, the ratings' usual resolution) so that complete control stays finite.
- **Sampling error.** Each unit × disease's MSE as a squared CV of its mean over all plots (M), moderated
  toward the disease's median CV² with `DF_PRIOR` (4) prior degrees of freedom (no MSE: the median), then
  by the delta method at M, not at each row's own means (as D19 for yield: a row's own small T would make
  good control count for less): Var = CV²ₘ · (M / (M + c))² · (1/n_T + 1/n_C), rows sharing a check
  covarying by the check's part.
- **The model** (`pipeline.fit.meta`, REML): log θ = β_disease + u_program,disease + v_trial +
  v_trial×disease + e + ε. β is each disease's mean over programs; u_p is the program's deviation for each
  disease, with an unstructured covariance between diseases (a program good on one disease tends to be
  good on another), diagonal only if the unstructured fit does not converge; trial and trial × disease
  intercepts, and e, the leftover heterogeneity. A program's θ for a disease is exp(β_d + u_pd), partially
  pooled toward the disease's mean and the program's other diseases. *Changed after the first fit:* the
  rule first fell back to a diagonal G also when G was singular, as the yield fits do at the boundary.
  The first fit's G was singular (rank about 3 of 5: the diseases' program effects correlate 0.6–1.0) but
  its REML criterion was 26.5 lower than the diagonal fit's for 10 more parameters; a singular G is a
  boundary estimate, not a failure, and the diagonal G pooled each disease alone (Curvularia's programs
  all at one value). Kept as a sensitivity.
- **Diseases fitted.** Named diseases with at least `MIN_DISEASE_TRIALS` (10) trials at the check
  threshold; the others are listed with their counts.
- **Intervals.** 95% on the typical trial's θ (the median over trials), from the prediction-error variance
  of β + u (normal on the log scale);
  95% prediction for a new trial adds the trial, trial × disease and residual variances.
- **Reported cells.** A program × disease with at least `REPORT_MIN` (3) trials; under `THIN_BELOW` (5),
  flagged as thin.
- **Sensitivity** (reported, not used): check threshold 1% and 5%, offset 0.5, a diagonal G, and foliar
  programs restricted to VT–R1 applications.
"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from pipeline import ingest
from pipeline.fit.meta import MetaFit, SamplingCov, fit_meta
from pipeline.fit.report import md_table

CROP = "corn"
CHECK_MIN = 2.0  # % on the non-treated check, per unit and disease
OFFSET = 0.1  # percentage points added to both means before the log ratio
DF_PRIOR = 4.0  # prior degrees of freedom of the CV² moderation
MIN_DISEASE_TRIALS = 10
REPORT_MIN = 3
THIN_BELOW = 5
LEVEL = 0.95
Z = float(stats.norm.ppf(0.5 + LEVEL / 2))
EXCLUDED_DISEASES = {"total foliar"}
VERSION = "pipeline.fit.efficacy 2"  # 2: `covariance`, each program's estimates over the diseases
MEASURE = (
    "θ: disease severity on treated plots as a share of the non-treated check's, at the last rating, in a typical "
    "trial (the median over trials: the model averages log θ); percent control = 100 · (1 − θ)"
)


@dataclass(frozen=True)
class Settings:
    check_min: float = CHECK_MIN
    offset: float = OFFSET
    cov: str = "unstructured"
    vt_r1_only: bool = False
    label: str = "published"


def slug(name: str) -> str:
    return "-".join("".join(ch if ch.isalnum() else " " for ch in name.lower()).split())


# ── rows ──


def fit_rows(build: Path = ingest.BUILD) -> pd.DataFrame:
    path = build / CROP / "fit_rows.csv"
    if not path.is_file():
        raise FileNotFoundError(f"{path}: run python -m pipeline.fit.corn --rows first")
    dtype = {"trial_id": str, "trt": str, "experiment": str, "hybrid_variety": str}
    return pd.read_csv(path, dtype=dtype)


def file_sha(path: Path) -> str | None:
    return _sha(path) if path.is_file() else None


def mismatches(build: Path = ingest.BUILD) -> list[str]:
    """Why efficacy.json does not describe the rows now in the build directory; empty when it does. Both
    publish steps ask (pipeline/publish.py, publish_efficacy.py), so the efficacy table and the calculator's θ
    can't come from different data."""
    path = build / CROP / "efficacy.json"
    if not path.is_file():
        return [f"no {path}: run `python -m pipeline.fit.efficacy`"]
    src = json.loads(path.read_text())["source"]
    return [
        f"the efficacy fit used another {name}: rerun `python -m pipeline.fit.efficacy`"
        for name, key in (("fit_rows.csv", "fit_rows_sha256"), ("diseases.csv", "diseases_sha256"))
        if src[key] != file_sha(build / CROP / name)
    ]


def _key(s: pd.Series) -> pd.Series:
    def one(v: Any) -> str:
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return ""
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v)

    return s.map(one)


def rows(build: Path = ingest.BUILD, settings: Settings = Settings()) -> pd.DataFrame:
    """The rows the fit uses: one per trial unit × treatment × disease, with the response and the columns
    the sampling covariance needs."""
    dz = ingest.load_diseases(CROP, build)
    fr = fit_rows(build)
    fr = fr[fr["in_fit"].astype(str) == "True"]
    keys = ["trial_id", *ingest.UNIT[1:], "trt"]
    for k in keys:  # one text form per key on both sides (missing keys match missing keys)
        dz[k], fr[k] = _key(dz[k]), _key(fr[k])
    info = ["published", "year", "state", "timing", "timing_group", "products", "program"]
    d = dz.merge(fr[keys + info], on=keys, how="inner")
    d = d[~d["disease"].isin(EXCLUDED_DISEASES)]
    d = d[d["severity_check"] >= settings.check_min]
    d = d[(d["severity_treated_n"] >= 1) & (d["severity_check_n"] >= 1)]
    if settings.vt_r1_only:
        d = d[d["timing_group"].isin(["VT–R1", "at planting"]) | d["published"].str.contains("at planting")]
    c = settings.offset
    d = d.assign(y=np.log((d["severity_treated"] + c) / (d["severity_check"] + c)))
    d["unit"] = d[["trial_id", *ingest.UNIT[1:]]].agg("|".join, axis=1)
    d["block"] = d["unit"] + "|" + d["disease"]
    return d.reset_index(drop=True)


def sampling(d: pd.DataFrame, offset: float = OFFSET) -> SamplingCov:
    """V₀: per unit × disease, the moderated CV² at the unit's mean (module docstring)."""
    m = d["severity_mean"].to_numpy(float)
    mse = d["severity_mse"].to_numpy(float)
    dfree = d["severity_df"].fillna(0).to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv2 = np.where((m > 0) & np.isfinite(mse) & (dfree > 0), mse / m**2, np.nan)
    d = d.assign(_cv2=cv2, _df=np.where(np.isfinite(cv2), dfree, 0.0))
    prior = d.drop_duplicates("block").groupby("disease")["_cv2"].median()
    p = d["disease"].map(prior).to_numpy(float)
    cv2m = np.where(
        np.isfinite(cv2), (d["_df"] * np.nan_to_num(cv2) + DF_PRIOR * p) / (d["_df"] + DF_PRIOR), p
    )
    scale = cv2m * (m / (m + offset)) ** 2
    blocks, covs = [], []
    nt = d["severity_treated_n"].to_numpy(float)
    nc = d["severity_check_n"].to_numpy(float)
    for _, idx in d.groupby("block", sort=False).indices.items():
        idx = np.asarray(idx)
        f = scale[idx[0]]
        cov = np.full((len(idx), len(idx)), f / nc[idx[0]])
        cov[np.diag_indices(len(idx))] = f * (1 / nt[idx] + 1 / nc[idx])
        blocks.append(idx)
        covs.append(cov)
    imputed = ~np.isfinite(cv2)
    notes = [f"{int(imputed.sum())} of {len(d)} rows without their unit's MSE: the disease's median CV²"]
    return SamplingCov(blocks, covs, imputed, notes)


def fitted_diseases(d: pd.DataFrame) -> tuple[list[str], pd.Series]:
    trials = d.groupby("disease")["trial_id"].nunique().sort_values(ascending=False)
    return [k for k, n in trials.items() if n >= MIN_DISEASE_TRIALS], trials


# ── the fit ──


@dataclass
class EfficacyFit:
    settings: Settings
    rows: pd.DataFrame
    diseases: list[str]
    disease_trials: pd.Series  # every disease at the threshold, fitted or not
    fit: MetaFit
    cov: str  # the covariance structure used

    @property
    def new_trial_var(self) -> float:
        return float(self.fit.sigma2 + sum(self.fit.group_var.values()))


def singular(fit: MetaFit) -> bool:
    ev = np.linalg.eigvalsh(fit.program_cov.to_numpy())
    return bool(ev.min() < 1e-6 * max(ev.max(), 1e-12))


def fit(build: Path = ingest.BUILD, settings: Settings = Settings()) -> EfficacyFit:
    d0 = rows(build, settings)
    diseases, trials = fitted_diseases(d0)
    d = d0[d0["disease"].isin(diseases)].reset_index(drop=True)
    cols = {f"d:{x}": (d["disease"] == x).astype(float) for x in diseases}
    design = pd.DataFrame(cols)
    groups = {
        "trial": d["trial_id"].to_numpy(),
        "trial × disease": (d["trial_id"] + "|" + d["disease"]).to_numpy(),
    }
    v0 = sampling(d, settings.offset)
    cov = settings.cov
    f = fit_meta(design, d["y"], d["published"], list(cols), v0, groups, cov=cov, het=False)
    if cov == "unstructured" and not f.converged:
        cov = "diagonal"
        f = fit_meta(design, d["y"], d["published"], list(cols), v0, groups, cov=cov, het=False)
    return EfficacyFit(settings, d, diseases, trials, f, cov)


def cells(ef: EfficacyFit) -> pd.DataFrame:
    """One row per program × fitted disease: θ with its intervals, counts and the raw comparison."""
    d, f = ef.rows, ef.fit
    out = []
    for p in f.programs:
        cv = f.coefficient_cov[p]
        for dis in ef.diseases:
            col = f"d:{dis}"
            g = d[(d["published"] == p) & (d["disease"] == dis)]
            n_trials = g["trial_id"].nunique()
            lt = float(f.coefficients.loc[p, col])
            se = float(np.sqrt(cv.loc[col, col]))
            pse = float(np.sqrt(se**2 + ef.new_trial_var))
            per_trial = g.groupby("trial_id")["y"].mean()
            out.append(
                {
                    "program": p,
                    "disease": dis,
                    "trials": n_trials,
                    "rows": len(g),
                    "log_theta": lt,
                    "log_se": se,
                    "theta": np.exp(lt),
                    "ci_lo": np.exp(lt - Z * se),
                    "ci_hi": np.exp(lt + Z * se),
                    "pi_lo": np.exp(lt - Z * pse),
                    "pi_hi": np.exp(lt + Z * pse),
                    "raw_theta": float(np.exp(per_trial.mean())) if n_trials else np.nan,
                    "first_year": int(g["year"].min()) if n_trials else None,
                    "last_year": int(g["year"].max()) if n_trials else None,
                    "states": int(g["state"].nunique()),
                    "median_check": float(g.drop_duplicates("block")["severity_check"].median())
                    if n_trials
                    else np.nan,
                    "timing": g.drop_duplicates(["trial_id", "trt"])["timing_group"]
                    .fillna("?")
                    .value_counts()
                    .to_dict(),
                    "reported": n_trials >= REPORT_MIN,
                    "thin": n_trials < THIN_BELOW,
                }
            )
    return pd.DataFrame(out)


def disease_means(ef: EfficacyFit) -> pd.DataFrame:
    f, d = ef.fit, ef.rows
    out = []
    for dis in ef.diseases:
        col = f"d:{dis}"
        b = float(f.beta[col])
        se = float(np.sqrt(f.cov_beta.loc[col, col]))
        g = d[d["disease"] == dis]
        out.append(
            {
                "disease": dis,
                "trials": g["trial_id"].nunique(),
                "rows": len(g),
                "programs": g["published"].nunique(),
                "log_theta": b,
                "log_se": se,
                "theta": np.exp(b),
                "ci_lo": np.exp(b - Z * se),
                "ci_hi": np.exp(b + Z * se),
                "program_sd": float(np.sqrt(f.program_cov.loc[col, col])),
            }
        )
    return pd.DataFrame(out)


SENSITIVITY = {
    "check ≥ 1%": Settings(check_min=1.0, label="check ≥ 1%"),
    "check ≥ 5%": Settings(check_min=5.0, label="check ≥ 5%"),
    "offset 0.5": Settings(offset=0.5, label="offset 0.5"),
    "diagonal G": Settings(cov="diagonal", label="diagonal G"),
    "VT–R1 foliar only": Settings(vt_r1_only=True, label="VT–R1 foliar only"),
}


def sensitivity(base: pd.DataFrame, build: Path = ingest.BUILD) -> pd.DataFrame:
    """Each variant's percent control for the published cells against the main fit's: median and largest
    absolute shift (points), and how many reported cells moved by more than their own 95% interval's half
    width."""
    rep = base[base["reported"]].set_index(["program", "disease"])
    out = []
    for name, s in SENSITIVITY.items():
        c = cells(fit(build, s)).set_index(["program", "disease"])
        j = rep.join(c[["theta", "trials"]].add_suffix("_v"), how="inner")
        shift = 100 * (j["theta"] - j["theta_v"]).abs()
        half = 100 * (j["ci_hi"] - j["ci_lo"]) / 2
        out.append(
            {
                "variant": name,
                "cells": len(j),
                "median_shift_points": float(shift.median()),
                "max_shift_points": float(shift.max()),
                "beyond_half_ci": int((shift > half).sum()),
                "largest": f"{shift.idxmax()[0]}, {shift.idxmax()[1]}" if len(j) else "",
            }
        )
    return pd.DataFrame(out)


# ── output ──


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def result(
    ef: EfficacyFit, c: pd.DataFrame, means: pd.DataFrame, sens: pd.DataFrame | None, build: Path
) -> dict:
    f = ef.fit
    info = json.loads((build / CROP / "ingest.json").read_text())
    excluded = {k: int(v) for k, v in ef.disease_trials.items() if k not in ef.diseases}
    return {
        "crop": CROP,
        "fitted": date.today().isoformat(),
        "version": VERSION,
        "measure": MEASURE,
        "level": LEVEL,
        "rules": {
            "check_min": ef.settings.check_min,
            "offset": ef.settings.offset,
            "df_prior": DF_PRIOR,
            "min_disease_trials": MIN_DISEASE_TRIALS,
            "report_min": REPORT_MIN,
            "thin_below": THIN_BELOW,
            "excluded_ratings": sorted(EXCLUDED_DISEASES),
        },
        "source": {
            "export": info["export"],
            "diseases_sha256": info["by_disease"]["sha256"],
            "fit_rows_sha256": _sha(build / CROP / "fit_rows.csv"),
        },
        "data": {
            "rows": len(ef.rows),
            "trials": int(ef.rows["trial_id"].nunique()),
            "first_year": int(ef.rows["year"].min()),
            "last_year": int(ef.rows["year"].max()),
            "states": int(ef.rows["state"].nunique()),
            "diseases_not_fitted": excluded,
        },
        "model": {
            "name": f.model,
            "covariance": ef.cov,
            "covariance_singular": singular(f),
            "reml": f.reml,
            "converged": bool(f.converged),
            "residual_sd": float(np.sqrt(f.sigma2)),
            "group_sd": {k: float(np.sqrt(v)) for k, v in f.group_var.items()},
            "new_trial_sd": float(np.sqrt(ef.new_trial_var)),
            "program_cov": f.program_cov.rename(index=lambda s: s[2:], columns=lambda s: s[2:]).to_dict(),
            "sampling_sd": f.sampling_sd,
            "notes": [*f.notes, *f.V0.notes] if f.V0 is not None else list(f.notes),
        },
        "diseases": [
            {
                "id": slug(r["disease"]),
                "name": r["disease"],
                **{k: _py(r[k]) for k in means.columns if k != "disease"},
            }
            for _, r in means.iterrows()
        ],
        "cells": [
            {**{k: _py(v) for k, v in r.items()}, "disease_id": slug(r["disease"])} for _, r in c.iterrows()
        ],
        # program → disease → disease: the prediction-error covariance of the cells' log θ (their `log_se`
        # squared on the diagonal); the diseases share their trials, so they are not independent
        "covariance": {
            p: {
                slug(a): {slug(b): float(cv.loc[f"d:{a}", f"d:{b}"]) for b in ef.diseases}
                for a in ef.diseases
            }
            for p, cv in f.coefficient_cov.items()
        },
        "sensitivity": []
        if sens is None
        else [{k: _py(v) for k, v in r.items()} for _, r in sens.iterrows()],
    }


def _py(v: Any) -> Any:
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, dict):
        return {str(k): _py(x) for k, x in v.items()}
    return v


def control(theta: float) -> float:
    return 100 * (1 - theta)


def report(res: dict, c: pd.DataFrame, means: pd.DataFrame, sens: pd.DataFrame | None) -> str:
    m = res["model"]
    lines = [
        "# Corn: fungicide efficacy by disease\n",
        f"`pipeline.fit.efficacy` ({res['fitted']}). {res['measure']}. Rules: module docstring (D26). "
        f"{res['data']['rows']} rows from {res['data']['trials']} trials, {res['data']['first_year']}–"
        f"{res['data']['last_year']}, {res['data']['states']} states.\n",
        "## Diseases\n",
        md_table(
            pd.DataFrame(
                {
                    "disease": means["disease"],
                    "trials": means["trials"],
                    "programs": means["programs"],
                    "control (%)": [f"{control(t):.0f}" for t in means["theta"]],
                    "95% CI": [
                        f"{control(h):.0f}–{control(lo):.0f}"
                        for lo, h in zip(means["ci_lo"], means["ci_hi"], strict=True)
                    ],
                    "between-program SD (log θ)": means["program_sd"].round(2),
                }
            )
        ),
        "\nNot fitted (under "
        f"{MIN_DISEASE_TRIALS} trials at the check threshold): "
        + (", ".join(f"{k} ({v})" for k, v in res["data"]["diseases_not_fitted"].items()) or "none")
        + ".\n",
        "## Model\n",
        f"Covariance between a program's diseases: {m['covariance']}; REML {m['reml']:.1f}, converged "
        f"{m['converged']}. SDs on the log scale: residual {m['residual_sd']:.3f}, "
        + ", ".join(f"{k} {v:.3f}" for k, v in m["group_sd"].items())
        + f"; a new trial's spread {m['new_trial_sd']:.3f} (×{np.exp(Z * m['new_trial_sd']):.1f} either way at 95%); "
        f"typical sampling SD {m['sampling_sd']:.3f}.\n",
        "\nBetween-program correlation of log θ across diseases:\n",
    ]
    g = pd.DataFrame(m["program_cov"])
    sd = np.sqrt(np.diag(g.to_numpy()))
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = g / np.outer(sd, sd)
    lines.append(md_table(corr.round(2).reset_index(names="disease")))
    lines.append("\n## Percent control by program (reported cells)\n")
    lines.append(
        f"Estimate [95% CI] (trials); † thin (under {THIN_BELOW} trials). Raw: each trial's log ratio averaged, "
        "back-transformed, for comparison (no pooling, no weights).\n"
    )
    r = c[c["reported"]].copy()
    r["cell"] = [
        f"{control(t):.0f} [{control(h):.0f}–{control(lo):.0f}] ({n}){' †' if th else ''}"
        for t, lo, h, n, th in zip(r["theta"], r["ci_lo"], r["ci_hi"], r["trials"], r["thin"], strict=True)
    ]
    lines.append(
        md_table(r.pivot(index="program", columns="disease", values="cell").fillna("").reset_index())
    )
    lines.append("\n## Pooled against raw\n")
    r["shift"] = 100 * (r["raw_theta"] - r["theta"])
    lines.append(
        f"Raw minus pooled θ, in points of control: median {r['shift'].abs().median():.1f}, largest "
        f"{r['shift'].abs().max():.1f}; correlation of log θ {np.corrcoef(np.log(r['raw_theta']), r['log_theta'])[0, 1]:.2f}.\n"
    )
    big = r.reindex(r["shift"].abs().sort_values(ascending=False).index).head(8)
    lines.append(
        md_table(
            big[["program", "disease", "trials", "theta", "raw_theta"]].assign(
                theta=lambda x: x["theta"].round(2), raw_theta=lambda x: x["raw_theta"].round(2)
            )
        )
    )
    if sens is not None:
        lines.append("\n## Sensitivity\n")
        lines.append(md_table(sens.round(2)))
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    build = ingest.BUILD
    quick = "--quick" in argv
    ef = fit(build)
    c = cells(ef)
    means = disease_means(ef)
    sens = None if quick else sensitivity(c, build)
    res = result(ef, c, means, sens, build)
    out = build / CROP
    (out / "efficacy.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    (out / "efficacy.md").write_text(report(res, c, means, sens))
    ef.rows.drop(columns=["block"]).to_csv(out / "efficacy_rows.csv", index=False, float_format="%.6g")
    print(
        f"corn efficacy: {res['data']['rows']} rows, {res['data']['trials']} trials, diseases {ef.diseases}, "
        f"G {ef.cov}, {int(c['reported'].sum())} reported cells → {out}/efficacy.json, efficacy.md"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
