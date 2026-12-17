"""Why is soybean foliar's intercept (the benefit with no disease prevented) so high? Exploratory; nothing is
published.

    uv run python -m pipeline.fit.explore.soybean_foliar_intercept

**Background.** The trial coordinator's statistics plan (`tmp/~reference/statistical-methods/
plan-soybean-foliar.md`, §§ 4.2, 8.2, 11, 13.2, 17, Appendix A) fits the benefit as a + a_region + b · (disease
prevented), with no year random effect (its year variance was 0 on 2022–25), unrated diseases as 0 and no
trial screens. Its intercept ≈ 2.8% sits well above the 0.2–0.8% the lowest-pressure trials gained. The authors name
three suspects for the high intercept: (1) trials with no disease rated entering at 0, (2) the year effect, (3) the
+134% 2025 AL Tallassee rust trial (DI46). This script puts a number on each, on today's rows (2022–2026).

**Rows.** As `explore/simex.soybean_foliar_published` (the linear form's rows): `explore/soybean_foliar.
build_rows` (ingest; severity the main foliar disease), the negative-control screen (D21), the programs
D14 publishes on all rows (frozen for every variant, as the leave-one-year-out validation freezes them), the
rated rows. θ (pooled ratio of sums per program, `theta.fit_theta`) is re-estimated on each variant's rows
and the disease term computed as the API computes it, (1 − θ_p) · S / 100 (D21).

**Forms.** *Linear*: b0 + b1 · (1 − θ_p) · S / 100, program random intercept and slope (diagonal G).
*Pressure-free*: b0 with a program random intercept. Both with the D21 field SD (the heterogeneity a
function of severity), the moderated V₀, REML (`meta.fit_meta`).

**Groupings.** `prepare.random_groups`' rule (D22): trial, site-year, year, site, program × year, each with
≥ 5 levels and not partitioning the rows as an earlier one; program × year only when year has ≥ 5 levels.
With 2022–2026 soybean foliar has 5 years, so year and program × year are candidates now.

**Variants** (each for both forms):

1. *baseline*: the groupings by the rule.
2. *the plan's structure*: (a) the rule's groupings without year and program × year; (b) trial, site and
   state only (the plan's state / site / trial).
3. *year*: (a) year out, the others as the rule; (b) year forced in (= 1 when the rule keeps it); (c) year as
   fixed effects, effects-coded so b0 is the unweighted mean over years (a diagnostic; the API can't know
   the year, so calibration evaluates the year columns at 0).
4. *unrated trials out*: (a) the main disease 'none found' (every foliar severity 0, `ingest.NO_DISEASE`);
   (b) trials with no foliar rating at all; (c) trials where neither frogeye leaf spot nor Septoria brown
   spot was recorded; (d) trials where neither was found above 0. The export cannot tell a recorded 0 from a
   0 added for a disease not recorded (DI50: the teams record only the diseases they find), so (b) and (c)
   read each clean workbook's Provenance (`trial-data/data/soybean-foliar/clean/<trial>.xlsx`, the
   'blank ratings read as 0' line: "the trial has no foliar rating", or the diseases set to 0). Read only.
5. *odd trials out*: (a) DI46's two (`soybean_foliar.ODD`: 2025 AL Tallassee, 2024 MS Stoneville);
   (b) Tallassee alone.
6. *all suspects together, year in*: (a) 4a + 5a with year forced in; (b) 4c + 5a, year in.
7. *log response ratio* of 1 and 6a: y = ln(T/C) with the same V₀ (`explore/log_ratio.py`); b0 back-
   transformed as the median e^b0 − 1 and the mean over fields e^{b0 + F₀²/2} − 1 (F₀ the field SD at S =
   0); calibration on the proportion scale with each row's mean over fields, e^{η + F²/2} − 1.
8. *the plan's disease measure*, LD = frogeye + brown spot severity (`explore/theta_pressure.ld_severity`,
   patched into `ingest.SEVERITY` in its own worker process) in place of the main disease, for 1 and for 6
   (LD all 0 and DI46's two out, year in); with Tallassee alone out (8-5b: its rust is not LD, so under LD
   it sits in the lowest class); and in the plan's setting, 2022–25 with trial, site and state groupings,
   with and without Tallassee (8-plan, 8-plan-T; 2c the same on the main disease).
9. *a concave disease term* (diagnostic, linear form only): corn's log damage scale, k · [ln(1 + S/k) −
   ln(1 + θS/k)] / 100, k = 10 (`CONCAVE_K`), for 1 and 6a: is the intercept a linear form's extrapolation
   under a response that rises fastest at low severity?

**Reported per fit.** b0 and the slope with REML SEs, and b0's CR2 cluster-robust SE by state and by year
(`explore/robust.cr2`, V the fit's marginal covariance, Satterthwaite df); the groupings that entered with
their REML SDs and the year BLUPs; the field SD (at the mean severity and at 0); calibration by the main
disease's pressure class (`CUTS` 1 / 5 / 20%, D19's rule: each trial once, observed − predicted, a class
fails at |gap| > 2 SE and > 1 point, the joint χ² at p < 0.05); and in the lowest class (< 1%) the raw mean
benefit, trial-weighted (the mean of the trials' mean benefits) and the GLS mean (an intercept-only REML fit
on the class's rows, program random intercepts, the rule's groupings, one field SD).

**Leave-one-year-out** (baseline and 6a, both forms; `pipeline.validate` does not cover this system): per
year, the variant refitted on the other four (θ too; groupings by the rule on the training rows, so year
drops out of the baseline's training fits with four years, as it would for a new year; 6a keeps it forced),
each held-out row predicted by its program's BLUP coefficients at its covariates, its predictive variance
xᵀC_p x + the field variance at its unit's severity (every grouping's variance and the residual, so the year's
too where the training fit has it) + its V₀ (from V₀ on all the variant's rows). Reported: 95% and 80%
coverage of the rows, bias (observed − predicted, each trial once) by class with its SE, per-year mean gap.

Nothing random is drawn. Writes pipeline/build/soybean-foliar/intercept.md and .json.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import multiprocessing as mp  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from pipeline import ingest  # noqa: E402
from pipeline.fit import prepare, response, yield_model  # noqa: E402
from pipeline.fit.explore import robust  # noqa: E402
from pipeline.fit.explore import soybean_foliar as sf  # noqa: E402
from pipeline.fit.explore.corn_slopes import _jsonable  # noqa: E402
from pipeline.fit.meta import MetaFit, fit_meta  # noqa: E402
from pipeline.fit.report import md_table  # noqa: E402
from pipeline.fit.theta import fit_theta  # noqa: E402

SYSTEM = "soybean-foliar"
OUT = ingest.BUILD / SYSTEM
ROOT = Path(__file__).resolve().parents[3]
CLEAN = ROOT / "trial-data" / "data" / SYSTEM / "clean"
CUTS, LABELS = sf.CUTS, sf.LABELS
ODD = sf.ODD
TALLASSEE = ("2025_AL_Tallassee",)
FLS, SBS = "frogeye leaf spot", "Septoria brown spot"
WORKERS = 4
PLAN_YEARS = (2022, 2023, 2024, 2025)  # the plan's data years
CONCAVE_K = 10.0  # corn's damage-scale constant (D21, docs/methods.md §6.1), as a diagnostic form
Z95, Z80 = stats.norm.ppf(0.975), stats.norm.ppf(0.90)


@dataclass(frozen=True)
class Variant:
    key: str
    label: str
    drop: tuple[str, ...] = ()  # trials left out
    groups: str = "rule"  # rule | rule-noyear | rule-year | rule+year | plan
    year_fixed: bool = False
    log: bool = False
    ld: bool = False
    loyo: bool = False
    forms: tuple[str, ...] = ("linear", "pressure-free")
    note: str = ""
    extra: dict = field(default_factory=dict)


# ── rows ──


def rated_rows(ld: bool = False) -> pd.DataFrame:
    """The linear form's rows (module docstring); `ld`: the severity is frogeye + brown spot (this process's
    `ingest.SEVERITY` patched)."""
    if ld:
        from pipeline.fit.explore import theta_pressure

        theta_pressure.use_ld()
    all_rows, _, nc = sf.build_rows()
    flagged = set(nc.loc[nc["flagged"], "trial_id"]) if len(nc) else set()
    rows = all_rows[~all_rows["trial_id"].isin(flagged)]
    d = prepare.describe(rows)
    rows = rows[rows["published"].isin(list(d.index[d["publish"]]))]
    return rows[rows["severity_check"].notna()].reset_index(drop=True)


def provenance() -> pd.DataFrame:
    """Per clean workbook: whether the trial had any foliar rating, and the foliar diseases the curation set
    to 0 because they were not recorded (DI50), from the Provenance sheet."""
    import openpyxl

    out = []
    for p in sorted(CLEAN.glob("*.xlsx")):
        wb = openpyxl.load_workbook(p, read_only=True)
        filled: set[str] = set()
        no_rating = False
        if "Provenance" in wb.sheetnames:
            for row in wb["Provenance"].iter_rows(values_only=True):
                desc = str(row[5]) if len(row) > 5 and row[5] else ""
                if "blank ratings read as 0" not in desc:
                    continue
                if "has no foliar rating" in desc:
                    no_rating = True
                m = re.search(
                    r"(?:set to 0 on the plots rated|with every disease 0 on its plots with a yield): ([^;]+)",
                    desc,
                )
                if m:
                    filled |= {s.strip() for s in m.group(1).split(",")}
        wb.close()
        out.append(
            {
                "trial_id": p.stem,
                "no_foliar_rating": no_rating,
                "fls_recorded": not no_rating and FLS not in filled,
                "sbs_recorded": not no_rating and SBS not in filled,
                "not_recorded": ", ".join(sorted(filled)),
            }
        )
    return pd.DataFrame(out)


def found_above_zero(rows: pd.DataFrame) -> pd.DataFrame:
    """Per trial in `rows`: the largest frogeye and brown spot severity on any plot (the export)."""
    ex, _ = ingest.read_export(SYSTEM)
    r = ex["ratings"]
    r = r[
        (r["rating"] == "Foliar disease") & (r["measure"] == "severity_pct") & r["disease"].isin([FLS, SBS])
    ]
    r = r.assign(value=pd.to_numeric(r["value"], errors="coerce"))
    m = r.pivot_table(index="trial_id", columns="disease", values="value", aggfunc="max")
    return m.reindex(sorted(rows["trial_id"].unique()))


# ── fits ──


def design(rows: pd.DataFrame, form: str, year_fixed: bool = False) -> pd.DataFrame:
    X = pd.DataFrame({"intercept": np.ones(len(rows))})
    if form == "linear":
        X["disease_diff"] = rows["disease_diff"].to_numpy(float)
    if year_fixed:
        years = sorted(rows["year"].astype(int).unique())
        y = rows["year"].astype(int).to_numpy()
        for yr in years[:-1]:  # effects coding: the last year is −1 on every column
            X[f"year {yr}"] = (y == yr).astype(float) - (y == years[-1]).astype(float)
    return X


def groupings(rows: pd.DataFrame, mode: str) -> dict[str, np.ndarray]:
    rule = prepare.random_groups(rows)
    cand = prepare.random_groups(rows, drop=False)
    if mode == "rule":
        return rule
    if mode == "rule-noyear":
        return {k: v for k, v in rule.items() if k not in ("year", "program_year")}
    if mode == "rule-year":
        return {k: v for k, v in rule.items() if k != "year"}
    if mode == "rule+year":
        out = dict(rule)
        if "year" not in out:
            out["year"] = cand["year"]
        return out
    if mode == "plan":
        return {"trial": cand["trial"], "site": cand["site"], "state": rows["state"].astype(str).to_numpy()}
    raise ValueError(mode)


def at_api(rows: pd.DataFrame) -> pd.DataFrame:
    """θ on these rows, the rows at the API's covariate (programs without a θ dropped)."""
    th = fit_theta(rows, program="published").table["theta"].dropna()
    rows = rows[rows["published"].isin(th.index)].reset_index(drop=True)
    return yield_model.api_covariates(rows, th)


def fit_form(
    rows: pd.DataFrame, form: str, mode: str, year_fixed=False, log=False, het=True, S=None, method="REML"
) -> MetaFit:
    X = design(rows, form, year_fixed)
    y = rows["yield_benefit"].to_numpy(float)
    if log:
        y = np.log1p(y)
    if S is None:
        S = prepare.benefit_sampling_cov(rows, variance="moderated")
    random = ["intercept", "disease_diff"] if form == "linear" else ["intercept"]
    return fit_meta(
        X, y, rows["published"], random, S, groupings(rows, mode), cov="diagonal", het=het, method=method
    )


def trial_classes(rows: pd.DataFrame) -> pd.Series:
    sev = rows.groupby("trial_id")["severity_check"].mean()
    return pd.Series(response.class_codes(sev.to_numpy(), CUTS), index=sev.index)


def lowest_raw(rows: pd.DataFrame, log: bool) -> dict:
    """The lowest class's raw mean benefit: trial-weighted, and the GLS mean (module docstring)."""
    cls = trial_classes(rows)
    mask = rows["trial_id"].map(cls).eq(0).to_numpy()
    low = rows[mask].reset_index(drop=True)
    # V₀ as in the variant's fit (moderated over all its units), its lowest-class blocks
    S_low = prepare.benefit_sampling_cov(rows, variance="moderated").subset(mask)
    tm = low.groupby("trial_id")["yield_benefit"].mean()
    out = {
        "trials": len(tm),
        "rows": len(low),
        "trial_weighted": float(tm.mean()) if len(tm) else np.nan,
        "trial_weighted_se": float(tm.std(ddof=1) / np.sqrt(len(tm))) if len(tm) > 1 else np.nan,
        "trial_median": float(tm.median()) if len(tm) else np.nan,
    }
    if len(tm) >= 3:
        f = fit_form(low, "pressure-free", "rule", log=log, het=False, S=S_low)
        b, se = float(f.beta["intercept"]), float(np.sqrt(f.cov_beta.loc["intercept", "intercept"]))
        if log:
            out["gls_log"] = (b, se)
            b, se = float(np.expm1(b + f.field_sd**2 / 2)), float(np.exp(b) * se)
        out["gls"], out["gls_se"] = b, se
        out["gls_groupings"] = {r.component: float(r.sd) for r in f.components.itertuples()}
    return out


def calib_pred(rows: pd.DataFrame, pred: np.ndarray) -> dict:
    """D19's calibration bins on the proportion scale for given row predictions (as `log_ratio.calibration`)."""
    d = rows.assign(
        _pred=pred,
        _gap=rows["yield_benefit"].to_numpy(float) - pred,
        _obs_u=(rows["yield_treated"] - rows["yield_check"]).to_numpy(float),
        _pred_u=pred * rows["yield_check"].to_numpy(float),
    )
    d["_gap_u"] = d["_obs_u"] - d["_pred_u"]
    env = d.groupby("trial_id").agg(
        sev=("severity_check", "mean"), obs=("yield_benefit", "mean"), pred=("_pred", "mean"), gap=("_gap", "mean"),
        obs_units=("_obs_u", "mean"), pred_units=("_pred_u", "mean"), gap_units=("_gap_u", "mean"),
        check=("yield_check", "mean"), rows=("yield_benefit", "size"),
    )  # fmt: skip
    classes = response._bins(
        env, response.class_codes(env["sev"].to_numpy(), CUTS), LABELS, response.THIN_CLASS
    )
    g = classes[classes["gated"] & classes["z"].notna()]
    chi2 = float((g["z"] ** 2).sum())
    p = float(stats.chi2.sf(chi2, len(g))) if len(g) else float("nan")
    passed = not classes["fails"].any() and not (len(g) and p < response.CALIBRATION_P)
    return {"classes": classes, "p": p, "chi2": chi2, "passed": bool(passed)}


def cr2_b0(f: MetaFit, rows: pd.DataFrame) -> dict:
    V = f.marginal_cov()
    out = {}
    e0 = np.zeros(len(f.fixed))
    e0[0] = 1.0
    for name, lab in (("state", rows["state"].astype(str)), ("year", rows["year"].astype(str))):
        rb = robust.cr2(f.X, f.y, V, lab.to_numpy())
        out[name] = {
            "se": float(np.sqrt(rb.cov_cr2[0, 0])),
            "model_se": float(np.sqrt(rb.cov_model[0, 0])),
            "df": rb.df(e0),
            "clusters": int(rb.clusters),
        }
    return out


def summarise(v: Variant, rows: pd.DataFrame, form: str) -> dict:
    f = fit_form(rows, form, v.groups, v.year_fixed, v.log)
    X = design(rows, form)  # the API's design (year columns, if any, at 0: missing → 0)
    progs = rows["published"].to_numpy()
    if v.log:
        eta = response.predict_rows(f, X, progs)
        F2 = f.field_sd_x(prepare.unit_severity(rows), X.reindex(columns=f.fixed).fillna(0.0).to_numpy()) ** 2
        cal = calib_pred(rows, np.exp(eta + F2 / 2) - 1)
    else:
        c = response.calibration(f, rows, X, CUTS, LABELS)
        cal = {"classes": c.classes, "p": c.p, "chi2": c.chi2, "passed": c.passed}
    cl = cal["classes"]
    b0, se0 = float(f.beta["intercept"]), float(np.sqrt(f.cov_beta.loc["intercept", "intercept"]))
    out = {
        "variant": v.key,
        "label": v.label,
        "form": form,
        "rows": int(f.n),
        "trials": int(rows["trial_id"].nunique()),
        "years": sorted(int(y) for y in rows["year"].unique()),
        "programs": len(f.programs),
        "b0": b0,
        "b0_se": se0,
        "slope": float(f.beta["disease_diff"]) if "disease_diff" in f.fixed else None,
        "slope_se": float(np.sqrt(f.cov_beta.loc["disease_diff", "disease_diff"]))
        if "disease_diff" in f.fixed
        else None,
        "fixed_other": {
            t: (float(f.beta[t]), float(np.sqrt(f.cov_beta.loc[t, t])))
            for t in f.fixed
            if t not in ("intercept", "disease_diff")
        },
        "components": {r.component: float(r.sd) for r in f.components.itertuples()},
        "boundary": list(f.boundary),
        "groupings": list(f.group_var),
        "year_sd": float(np.sqrt(f.group_var["year"])) if "year" in f.group_var else None,
        "year_blups": {str(k): float(x) for k, x in f.group_effects["year"].items()}
        if "year" in f.group_effects
        else None,
        "field_sd": float(f.field_sd),
        "field_sd_zero": float(f.field_sd_zero),
        "het_b": f.het_b,
        "reml": float(f.reml),
        "calibration": {"p": cal["p"], "passed": cal["passed"], "classes": cl},
        "lowest": {
            k: (float(cl.iloc[0][k]) if k in cl else None)
            for k in ("environments", "observed", "predicted", "gap", "se")
        }
        | {"fails": bool(cl.iloc[0]["fails"]), "gated": bool(cl.iloc[0]["gated"])},
        "cr2": cr2_b0(f, rows),
        "ml_aic": float(fit_form(rows, form, v.groups, v.year_fixed, v.log, method="ML").aic),
        "loto_per_trial": response.loto(f).per_trial.set_index("trial")["log_score"].to_dict(),
    }
    if v.log:
        out["b0_median"] = float(np.expm1(b0))
        out["b0_mean"] = float(np.expm1(b0 + f.field_sd_zero**2 / 2))
        out["b0_se_prop"] = float(np.exp(b0) * se0)
    return out


def loyo(v: Variant, rows: pd.DataFrame, form: str) -> dict:
    """Leave-one-year-out (module docstring). `rows` at the API's covariates; θ is refitted per fold from the
    observed severities."""
    from pipeline.fit.published import observed_rows

    rows = observed_rows(rows)
    v0_all = pd.Series(prepare.benefit_sampling_cov(rows, variance="moderated").var, index=rows.index)
    recs = []
    for yr in sorted(rows["year"].astype(int).unique()):
        tr_raw = rows[rows["year"].astype(int) != yr]
        ho_raw = rows[rows["year"].astype(int) == yr]
        th = fit_theta(tr_raw, program="published").table["theta"].dropna()
        tr = yield_model.api_covariates(tr_raw[tr_raw["published"].isin(th.index)].reset_index(drop=True), th)
        ho_raw = ho_raw[ho_raw["published"].isin(th.index)]
        ho = yield_model.api_covariates(ho_raw.reset_index(drop=True), th)
        f = fit_form(tr, form, v.groups)
        progs = [p for p in ho["published"] if p in f.coefficients.index]
        keep = ho["published"].isin(f.coefficients.index).to_numpy()
        ho, ho_idx = ho[keep].reset_index(drop=True), ho_raw.index[keep]
        Xh = design(ho, form).reindex(columns=f.fixed).fillna(0.0).to_numpy(float)
        coef = f.coefficients.loc[progs].to_numpy(float)
        pred = (Xh * coef).sum(1)
        xcx = np.array([x @ f.coefficient_cov[p].to_numpy() @ x for x, p in zip(Xh, progs, strict=True)])
        F2 = f.field_sd_x(prepare.unit_severity(ho), Xh) ** 2
        var = xcx + F2 + v0_all.loc[ho_idx].to_numpy()
        recs.append(
            pd.DataFrame(
                {
                    "year": yr,
                    "trial_id": ho["trial_id"].to_numpy(),
                    "sev": ho["severity_check"].to_numpy(float),
                    "obs": ho["yield_benefit"].to_numpy(float),
                    "pred": pred,
                    "var": var,
                    "train_groupings": ", ".join(f"{g} {np.sqrt(s):.4f}" for g, s in f.group_var.items()),
                    "train_b0": float(f.beta["intercept"]),
                }
            )
        )
    d = pd.concat(recs, ignore_index=True)
    z = (d["obs"] - d["pred"]) / np.sqrt(d["var"])
    env = (
        d.assign(gap=d["obs"] - d["pred"])
        .groupby("trial_id")
        .agg(sev=("sev", "mean"), gap=("gap", "mean"), year=("year", "first"))
    )
    env["cls"] = response.class_codes(env["sev"].to_numpy(), CUTS)
    row_cls = d["trial_id"].map(env["cls"]).to_numpy()
    by_class = []
    for j, lab in enumerate(LABELS):
        e = env[env["cls"] == j]["gap"]
        by_class.append(
            {
                "class": lab,
                "trials": len(e),
                "bias": float(e.mean()) if len(e) else np.nan,
                "se": float(e.std(ddof=1) / np.sqrt(len(e))) if len(e) > 1 else np.nan,
                "cover95": float((z[row_cls == j].abs() < Z95).mean()) if len(e) else np.nan,
                "cover80": float((z[row_cls == j].abs() < Z80).mean()) if len(e) else np.nan,
            }
        )
    by_year = []
    for yr, e in env.groupby("year")["gap"]:
        by_year.append(
            {
                "year": int(yr),
                "trials": len(e),
                "mean_gap": float(e.mean()),
                "se": float(e.std(ddof=1) / np.sqrt(len(e))),
                "train_b0": float(d.loc[d["year"] == yr, "train_b0"].iloc[0]),
                "train_groupings": d.loc[d["year"] == yr, "train_groupings"].iloc[0],
            }
        )
    by = pd.DataFrame(by_year)
    chi2 = float(((by["mean_gap"] / by["se"]) ** 2).sum())
    return {
        "variant": v.key,
        "form": form,
        "rows": len(d),
        "cover95": float((z.abs() < Z95).mean()),
        "cover80": float((z.abs() < Z80).mean()),
        "z2": float((z**2).mean()),
        "by_class": pd.DataFrame(by_class),
        "by_year": by,
        "year_chi2": chi2,
        "year_p": float(stats.chi2.sf(chi2, len(by))),
    }


def run_variant(args) -> list[dict]:
    v, rows = args
    if v.ld:
        rows = rated_rows(ld=True)
        drop = set(v.drop)
        if v.extra.get("drop_ld_zero"):
            t = rows.groupby("trial_id").agg(c=("severity_check", "max"), t=("severity_treated", "max"))
            drop |= set(t.index[(t["c"] == 0) & (t["t"].fillna(0) == 0)])
        rows = rows[~rows["trial_id"].isin(drop)].reset_index(drop=True)
    else:
        rows = rows[~rows["trial_id"].isin(v.drop)].reset_index(drop=True)
    if v.extra.get("years"):
        rows = rows[rows["year"].astype(int).isin(v.extra["years"])].reset_index(drop=True)
    rows = at_api(rows)
    if v.extra.get("concave"):
        k = CONCAVE_K
        S, T = rows["severity_check"].to_numpy(float), rows["severity_treated"].to_numpy(float)
        rows["disease_diff"] = k * (np.log1p(S / k) - np.log1p(T / k)) / 100
    out = []
    for form in v.forms:
        s = summarise(v, rows, form)
        s["lowest_raw"] = lowest_raw(rows, v.log)
        if v.year_fixed or v.key in ("1", "6a"):
            tm = (
                rows.groupby(["year", "trial_id"])
                .agg(b=("yield_benefit", "mean"), s=("severity_check", "mean"))
                .reset_index()
            )
            tm["cls"] = response.class_codes(tm["s"].to_numpy(), CUTS)
            s["raw_by_year"] = (
                tm.groupby("year")
                .apply(
                    lambda g: pd.Series(
                        {
                            "trials": len(g),
                            "mean benefit (%)": 100 * g["b"].mean(),
                            "lowest-class trials": int((g["cls"] == 0).sum()),
                            "lowest-class mean (%)": 100 * g.loc[g["cls"] == 0, "b"].mean(),
                            "median severity": g["s"].median(),
                        }
                    ),
                    include_groups=False,
                )
                .reset_index()
            )
        if v.loyo:
            s["loyo"] = loyo(v, rows, form)
        out.append(s)
    if v.ld:
        out[0]["ld_dropped"] = sorted(set(v.drop) | (drop if v.ld else set()))
    return out


# ── run ──


def variants(rows: pd.DataFrame, prov: pd.DataFrame, found: pd.DataFrame) -> tuple[list[Variant], dict]:
    trials = set(rows["trial_id"])
    none_found = sorted(set(rows.loc[rows["severity_source"] == ingest.NO_DISEASE, "trial_id"]))
    p = prov.set_index("trial_id").reindex(sorted(trials))
    no_rating = sorted(p.index[p["no_foliar_rating"].fillna(False).astype(bool)])
    neither_rec = sorted(
        p.index[~p["fls_recorded"].fillna(False).astype(bool) & ~p["sbs_recorded"].fillna(False).astype(bool)]
    )
    f = found.reindex(sorted(trials)).fillna(0)
    neither_found = sorted(f.index[(f.get(FLS, 0) <= 0) & (f.get(SBS, 0) <= 0)])
    missing_prov = sorted(trials - set(prov["trial_id"]))
    sets = {
        "none found (main disease)": none_found,
        "no foliar rating (Provenance)": no_rating,
        "neither FLS nor SBS recorded (Provenance)": neither_rec,
        "neither FLS nor SBS above 0 (export)": neither_found,
        "DI46 odd": list(ODD),
        "no clean workbook found": missing_prov,
    }
    V = [
        Variant("1", "baseline: groupings by the rule", loyo=True),
        Variant("2a", "plan: no year, no program × year", groups="rule-noyear"),
        Variant("2b", "plan: trial + site + state", groups="plan"),
        Variant("3a", "year out (others by the rule)", groups="rule-year"),
        Variant("3b", "year forced in", groups="rule+year"),
        Variant("3c", "year as fixed effects (effects-coded)", groups="rule-year", year_fixed=True),
        Variant("4a", "'none found' trials out", drop=tuple(none_found)),
        Variant("4b", "no-foliar-rating trials out", drop=tuple(no_rating)),
        Variant("4c", "neither FLS nor SBS recorded out", drop=tuple(neither_rec)),
        Variant("4d", "neither FLS nor SBS above 0 out", drop=tuple(neither_found)),
        Variant("5a", "DI46's two odd trials out", drop=ODD),
        Variant("5b", "Tallassee out", drop=TALLASSEE),
        Variant(
            "6a", "4a + 5a, year in", drop=tuple(sorted({*none_found, *ODD})), groups="rule+year", loyo=True
        ),
        Variant("6b", "4c + 5a, year in", drop=tuple(sorted({*neither_rec, *ODD})), groups="rule+year"),
        Variant("7-1", "log ratio: baseline", log=True),
        Variant(
            "7-6a",
            "log ratio: 4a + 5a, year in",
            drop=tuple(sorted({*none_found, *ODD})),
            groups="rule+year",
            log=True,
        ),
        Variant("8-1", "LD (FLS + SBS): baseline", ld=True),
        Variant(
            "8-6",
            "LD: LD all 0 + DI46 out, year in",
            ld=True,
            drop=ODD,
            groups="rule+year",
            extra={"drop_ld_zero": True},
        ),
        Variant("8-5b", "LD: Tallassee out", ld=True, drop=TALLASSEE),
        Variant(
            "8-plan",
            "LD, 2022–25, trial + site + state (the plan's setting)",
            ld=True,
            groups="plan",
            extra={"years": PLAN_YEARS},
        ),
        Variant(
            "8-plan-T",
            "LD, 2022–25, trial + site + state, Tallassee out",
            ld=True,
            groups="plan",
            drop=TALLASSEE,
            extra={"years": PLAN_YEARS},
        ),
        Variant(
            "2c", "main disease, 2022–25, trial + site + state", groups="plan", extra={"years": PLAN_YEARS}
        ),
        Variant(
            "9-1", "concave (corn's log damage, k = 10): baseline", forms=("linear",), extra={"concave": True}
        ),
        Variant(
            "9-6a",
            "concave: 4a + 5a, year in",
            forms=("linear",),
            drop=tuple(sorted({*none_found, *ODD})),
            groups="rule+year",
            extra={"concave": True},
        ),
    ]
    return V, sets


def run() -> dict:
    t0 = time.time()
    rows = rated_rows()
    prov = provenance()
    found = found_above_zero(rows)
    V, sets = variants(rows, prov, found)
    ctx = mp.get_context("spawn")
    with ProcessPoolExecutor(max_workers=WORKERS, mp_context=ctx) as ex:
        res = list(ex.map(run_variant, [(v, rows) for v in V]))
    fits = [s for r in res for s in r]
    # sanity: the baseline's REML fit is simex.soybean_foliar_published's
    tcls = trial_classes(rows)
    by_class = (
        rows.groupby("trial_id")
        .agg(b=("yield_benefit", "mean"), s=("severity_check", "mean"), src=("severity_source", "first"))
        .assign(cls=lambda d: d.index.map(tcls))
    )
    raw = by_class.groupby("cls").agg(
        trials=("b", "size"),
        mean_benefit=("b", "mean"),
        median_benefit=("b", "median"),
        median_sev=("s", "median"),
    )
    raw.index = [LABELS[i] for i in raw.index]
    low_src = by_class[by_class["cls"] == 0]["src"].value_counts()
    prov_t = prov[prov["trial_id"].isin(set(rows["trial_id"]))]
    return {
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "rows": len(rows),
        "trials": int(rows["trial_id"].nunique()),
        "years": rows["year"].astype(int).value_counts().sort_index().to_dict(),
        "sets": sets,
        "provenance": prov_t,
        "raw_classes": raw.reset_index(names="class"),
        "lowest_sources": low_src.to_dict(),
        "variants": [v.__dict__ | {"drop": list(v.drop)} for v in V],
        "fits": fits,
        "seconds": time.time() - t0,
    }


# ── output ──


def _p(x, se=None, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return ""
    return f"{100 * x:.{d}f}" + (f" ± {100 * se:.{d}f}" if se is not None and np.isfinite(se) else "")


def _grp(s: dict) -> str:
    c = s["components"]
    return ", ".join(f"{g} {100 * c[g]:.2f}" for g in s["groupings"])


def summary_table(fits: list[dict], form: str) -> pd.DataFrame:
    out = []
    for s in fits:
        if s["form"] != form:
            continue
        lo, lr = s["lowest"], s["lowest_raw"]
        b0 = _p(s["b0"], s["b0_se"])
        if "b0_mean" in s:
            b0 = (
                f"log {s['b0']:.4f} ± {s['b0_se']:.4f} → median {_p(s['b0_median'])}, mean {_p(s['b0_mean'])}"
            )
        out.append(
            {
                "variant": f"{s['variant']} {s['label']}",
                "rows / trials": f"{s['rows']} / {s['trials']}",
                "b0 (%)": b0,
                "b0 CR2 SE state / year": f"{100 * s['cr2']['state']['se']:.2f} ({s['cr2']['state']['df']:.0f} df) / "
                f"{100 * s['cr2']['year']['se']:.2f} ({s['cr2']['year']['df']:.1f} df)",
                "slope": f"{s['slope']:.3f} ± {s['slope_se']:.3f}" if s["slope"] is not None else "",
                "groupings (SD, %)": _grp(s),
                "year SD (%)": _p(s["year_sd"]) if s["year_sd"] is not None else "not in",
                "field SD mean / 0 (%)": f"{_p(s['field_sd'])} / {_p(s['field_sd_zero'])}",
                "lowest class: trials, obs, pred, gap ± SE": f"{lo['environments']:.0f}, {_p(lo['observed'])}, "
                f"{_p(lo['predicted'])}, {_p(lo['gap'], lo['se'])}" + (" FAILS" if lo["fails"] else ""),
                "calibration": f"{'pass' if s['calibration']['passed'] else 'FAIL'} (p {s['calibration']['p']:.3f})",
                "lowest raw: trial mean / GLS (%)": f"{_p(lr['trial_weighted'], lr.get('trial_weighted_se'))} / "
                f"{_p(lr.get('gls'), lr.get('gls_se'))}",
            }
        )
    return pd.DataFrame(out)


def cal_table(s: dict) -> pd.DataFrame:
    c = s["calibration"]["classes"][
        ["class", "environments", "rows", "observed", "predicted", "gap", "se", "fails"]
    ].copy()
    for col in ("observed", "predicted", "gap", "se"):
        c[col] = (100 * c[col]).round(2)
    return c


def markdown(res: dict) -> str:
    fits = res["fits"]
    get = {(s["variant"], s["form"]): s for s in fits}
    base = get[("1", "linear")]
    L = [
        "# Soybean foliar: what drives the intercept? (exploratory)",
        "",
        f"Generated {res['generated']} by `pipeline/fit/explore/soybean_foliar_intercept.py` (method in its "
        f"docstring), {res['seconds']:.0f} s. Benefits in % of the check's yield. Rows: {res['rows']} from "
        f"{res['trials']} trials; rows by year {res['years']}. Nothing here is published.",
        "",
        "## Raw benefit by pressure class (each trial once; sanity check for the fits)",
        "",
        md_table(
            res["raw_classes"].assign(
                mean_benefit=lambda d: (100 * d["mean_benefit"]).round(2),
                median_benefit=lambda d: (100 * d["median_benefit"]).round(2),
            )
        ),
        "",
        f"The lowest class's trials by main disease: {res['lowest_sources']}.",
        "",
        "## Trial sets left out",
        "",
    ]
    for k, v in res["sets"].items():
        L.append(f"- **{k}** ({len(v)}): {', '.join(v) if v else 'none'}")
    L += [
        "",
        "## Linear form: b0 + b1 · (1 − θ) · S / 100",
        "",
        md_table(summary_table(fits, "linear")),
        "",
        "## Pressure-free form: b0",
        "",
        md_table(summary_table(fits, "pressure-free")),
        "",
        "Groupings: the random intercepts that entered (REML SD in points of benefit; at the boundary ≈ 0). "
        "CR2: b0's cluster-robust SE with Satterthwaite df. Lowest class: < 1% main-disease severity on the "
        "check; gap = observed − predicted, D19's rule.",
        "",
        "## Year",
        "",
        f"Baseline linear fit: groupings {_grp(base)}; year BLUPs (points): "
        + (
            ", ".join(f"{k} {100 * v:+.3f}" for k, v in base["year_blups"].items())
            if base["year_blups"]
            else "n/a"
        )
        + f"; boundary: {base['boundary']}.",
        "",
    ]
    for form in ("linear", "pressure-free"):
        s = get[("3c", form)]
        L += [
            f"**Year as fixed effects, {form}** (effects-coded: b0 the unweighted mean over years "
            f"{_p(s['b0'], s['b0_se'])}; each year's deviation, the last year minus the sum of the others): "
            + ", ".join(f"{k} {_p(*v)}" for k, v in s["fixed_other"].items())
            + f", {s['years'][-1]} {_p(-sum(v[0] for v in s['fixed_other'].values()))}.",
            "",
        ]
    L += [
        "Raw trial means by year (baseline rows):",
        "",
        md_table(pd.DataFrame(get[("1", "linear")]["raw_by_year"]).round(2)),
        "",
    ]
    L += ["## Concave disease term against linear (same rows, same groupings)", ""]
    for a, b in (("1", "9-1"), ("6a", "9-6a")):
        sa, sb = get[(a, "linear")], get[(b, "linear")]
        d = (pd.Series(sb["loto_per_trial"]) - pd.Series(sa["loto_per_trial"])).dropna()
        L += [
            f"- {b} against {a}: ML ΔAIC {sb['ml_aic'] - sa['ml_aic']:+.1f}; leave-trial-out log score "
            f"{d.sum():+.1f} ± {np.sqrt(len(d)) * d.std(ddof=1):.1f} ({len(d)} trials); b0 {_p(sa['b0'], sa['b0_se'])} → "
            f"{_p(sb['b0'], sb['b0_se'])}."
        ]
    L += ["", "## Calibration by class", ""]
    for key in (
        "1",
        "2b",
        "4a",
        "5a",
        "6a",
        "7-1",
        "7-6a",
        "8-1",
        "8-5b",
        "8-6",
        "8-plan",
        "8-plan-T",
        "9-1",
        "9-6a",
    ):
        for form in ("linear", "pressure-free"):
            s = get.get((key, form))
            if s is None:
                continue
            L += [
                f"**{key} {s['label']}, {form}** (p {s['calibration']['p']:.3f})",
                "",
                md_table(cal_table(s)),
                "",
            ]
    L += ["## Lowest class: raw means", ""]
    lr = []
    for s in fits:
        r = s["lowest_raw"]
        lr.append(
            {
                "variant": f"{s['variant']} {s['label']}",
                "form": s["form"],
                "trials / rows": f"{r['trials']} / {r['rows']}",
                "trial-weighted mean (%)": _p(r["trial_weighted"], r.get("trial_weighted_se")),
                "trial median (%)": _p(r["trial_median"]),
                "GLS mean (%)": _p(r.get("gls"), r.get("gls_se")),
                "GLS groupings": ", ".join(
                    f"{k} {100 * v:.2f}" for k, v in r.get("gls_groupings", {}).items()
                ),
            }
        )
    lr = pd.DataFrame(lr).drop_duplicates(subset=["variant"]).drop(columns="form")
    L += [md_table(lr), ""]
    L += ["## Leave-one-year-out", ""]
    for s in fits:
        if "loyo" not in s:
            continue
        lo = s["loyo"]
        bc = lo["by_class"].copy()
        for c in ("bias", "se"):
            bc[c] = (100 * bc[c]).round(2)
        by = lo["by_year"].copy()
        for c in ("mean_gap", "se", "train_b0"):
            by[c] = (100 * by[c]).round(2)
        L += [
            f"**{s['variant']} {s['label']}, {s['form']}**: {lo['rows']} held-out rows; coverage 95% "
            f"{lo['cover95']:.3f}, 80% {lo['cover80']:.3f} (targets 0.90–0.98, 0.72–0.88); mean z² {lo['z2']:.2f}; "
            f"year means χ² {lo['year_chi2']:.2f} on {len(by)} df, p {lo['year_p']:.3f} (empirical trial SEs).",
            "",
            md_table(bc),
            "",
            md_table(by),
            "",
        ]
    return "\n".join(L)


def _strip(o):
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, list):
        return [_strip(v) for v in o]
    return o


def main() -> None:
    res = run()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "intercept.md").write_text(markdown(res))
    (OUT / "intercept.json").write_text(json.dumps(_jsonable(_strip(res)), indent=1, default=str))
    print(f"{res['seconds']:.0f} s", OUT / "intercept.md")


if __name__ == "__main__":
    main()
