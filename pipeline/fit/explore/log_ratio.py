"""The log response ratio ln(T/C) against the proportional benefit T/C − 1 (exploratory; the trial
coordinator's statistics plan, `tmp/~reference/statistical-methods/plan-soybean-foliar.md`, §7.1, §12.1).

    uv run python -m pipeline.fit.explore.log_ratio [crop ...]      # corn soybean alfalfa soybean-foliar

We model y = T/C − 1, linear in the form's terms, with V₀ by the delta method at the unit's mean yield m
(`prepare.benefit_sampling_cov`, scale "unit", moderated). The plan models lnR = ln(T/C), linear on the log
scale, back-transformed G = e^B − 1. Its sampling variance by the delta method at the trial mean,
s̃²/m² · (1/n_T + 1/n_C), rows of a unit covarying by s̃²/m²/n_C, is *exactly* our V₀ at scale "unit"
(the same weights, not just to first order), so the only change is the response's scale. Each crop's
published model (form, θ, groupings, heterogeneity function, program deviations, corn's site slope; REML,
`simex.published`) is refitted on lnR and compared with the published fit on y:

(a) **leave-trial-out log predictive density** (`response.loto`, variance components held, exact for the
    Gaussian model), made comparable by the Jacobian: the density of y = e^lnR − 1 is the density of lnR divided
    by 1 + y, so a trial's log score on the proportion scale is its log-scale score minus Σ lnR over its rows.
    Paired by trial (√n · SD of the differences as the SE), D17's 2-SE bar.
(b) **calibration by pressure class on the proportion scale** (`response.CALIBRATION_RULE`'s bins, each
    environment once, observed − predicted): the log fit's program line back-transformed as the median,
    e^η − 1, and as the mean over fields, e^{η + F²/2} − 1 (F² the field variance at the row's severity and
    design) — the published fit's x·b is a mean over fields, so the second is the like-for-like one.
(c) **class predictions and field SD**, as the API evaluates a class (a mixture over its environments'
    severities): each program's expected benefit on both scales, the field SD on the proportion scale (log:
    the lognormal's, √((e^{F²} − 1) e^{2η + F²})), and the chance a new field's benefit clears 2, 4 and 6% of
    the revenue for the typical program (log: P(B > ln(1 + c))). θ's uncertainty is left out on both scales
    (the comparison is of the response's scale).
(d) **residual shape**: skewness (bias-corrected, with its normal-theory SE) of the standardised
    leave-trial-out trial-mean residuals and of the rows' standardised residuals, each fit on its own scale;
    the share of trials above their predicted line (corn: D25's right skew, 41% above).
(e) **median vs mean**: e^{E[B]} − 1 is the median, not the mean, of the gain when B is uncertain. For the
    typical program per class: e^η − 1, e^{η + xᵀCx/2} − 1 (the mean over the coefficients' uncertainty: the
    "expected benefit" the API serves) and e^{η + (xᵀCx + F²)/2} − 1 (also over fields), in points and $/acre.

Not on the pipeline's path. Writes pipeline/build/<crop>/log_ratio.md and .json.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy import stats

from pipeline import ingest
from pipeline.fit import prepare, response
from pipeline.fit import published as pm
from pipeline.fit.explore import simex
from pipeline.fit.explore.corn_slopes import _jsonable
from pipeline.fit.meta import MetaFit, fit_meta
from pipeline.fit.report import md_table

THRESHOLDS = (0.02, 0.04, 0.06)


def refit_on(pub: pm.Published, y: np.ndarray) -> MetaFit:
    rows = pub.rows
    X = pd.DataFrame(pub.fit.X, columns=pub.fit.fixed)
    labels = prepare.random_groups(rows, drop=False)
    slopes = {pm.slope_name(g, c): (labels[g], c) for g, c in pub.spec.slopes}
    return fit_meta(
        X, y, rows["published"], list(pub.spec.random), simex.sampling(pub), prepare.random_groups(rows),
        cov="diagonal", slopes=slopes,
    )  # fmt: skip


def skew(x: np.ndarray) -> dict:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    se = float(np.sqrt(6 * n * (n - 1) / ((n - 2) * (n + 1) * (n + 3)))) if n > 3 else float("nan")
    return {
        "n": n,
        "skewness": float(stats.skew(x, bias=False)),
        "se": se,
        "share_positive": float((x > 0).mean()),
        "shapiro_p": float(stats.shapiro(x).pvalue) if 3 <= n <= 5000 else float("nan"),
    }


def calibration(pub: pm.Published, pred: np.ndarray) -> dict:
    """D19's calibration bins on the proportion scale for given row predictions."""
    from scipy.stats import chi2 as chi2_dist

    rows, spec = pub.rows, pub.spec
    d = rows.assign(
        _pred=pred,
        _gap=rows["yield_benefit"].to_numpy(float) - pred,
        _obs_u=(rows["yield_treated"] - rows["yield_check"]).to_numpy(float),
        _pred_u=pred * rows["yield_check"].to_numpy(float),
    )
    d["_gap_u"] = d["_obs_u"] - d["_pred_u"]
    env = d.groupby(list(spec.by), dropna=False).agg(
        sev=("severity_check", "mean"), obs=("yield_benefit", "mean"), pred=("_pred", "mean"), gap=("_gap", "mean"),
        obs_units=("_obs_u", "mean"), pred_units=("_pred_u", "mean"), gap_units=("_gap_u", "mean"),
        check=("yield_check", "mean"), rows=("yield_benefit", "size"),
    )  # fmt: skip
    classes = response._bins(
        env, response.class_codes(env["sev"].to_numpy(), spec.cuts), spec.labels, response.THIN_CLASS
    )
    g = classes[classes["gated"] & classes["z"].notna()]
    chi2 = float((g["z"] ** 2).sum())
    p = float(chi2_dist.sf(chi2, len(g))) if len(g) else float("nan")
    passed = not classes["fails"].any() and not (len(g) and p < response.CALIBRATION_P)
    return {
        "classes": classes[["class", "environments", "observed", "predicted", "gap", "se", "gated", "fails"]],
        "chi2": chi2,
        "p": p,
        "passed": bool(passed),
    }


def nodes(pub: pm.Published, program: str) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """Per class: (label, its environments' severities, the program's design at each)."""
    out = []
    for lab, sev in zip(pub.classes.labels, pub.classes.severities, strict=True):
        sev = np.asarray(sev, float)
        if not len(sev):
            continue
        frame = pd.DataFrame(
            {**{k: np.full(len(sev), v) for k, v in pub.spec.defaults.items()}, pub.spec.severity_input: sev}
        )
        out.append((lab, sev, pub.design_at(program, frame)))
    return out


def class_table(
    pub: pm.Published, f_log: MetaFit, revenue: float, typical: str
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(per program × class predictions on both scales; the typical program's chances and median/mean gaps)."""
    f = pub.fit
    out, extra = [], []
    for p in pub.programs:
        bp, Cp = f.coefficients.loc[p].to_numpy(), f.coefficient_cov[p].to_numpy()
        bl, Cl = f_log.coefficients.loc[p].to_numpy(), f_log.coefficient_cov[p].to_numpy()
        for lab, sev, X in nodes(pub, p):
            m_p = X @ bp
            v_p = np.einsum("ij,jk,ik->i", X, Cp, X)
            F_p = f.field_sd_x(sev, X)
            eta = X @ bl
            v_l = np.einsum("ij,jk,ik->i", X, Cl, X)
            F_l = f_log.field_sd_x(sev, X)
            mean_fields = np.exp(eta + F_l**2 / 2) - 1
            sd_prop_log = np.sqrt((np.exp(F_l**2) - 1) * np.exp(2 * eta + F_l**2))
            r = {
                "program": p,
                "class": lab,
                "proportion": float(m_p.mean()),
                "log: median": float((np.exp(eta) - 1).mean()),
                "log: mean over coefficients": float((np.exp(eta + v_l / 2) - 1).mean()),
                "log: mean over fields": float(mean_fields.mean()),
                "field SD (proportion)": float(np.sqrt(np.mean(F_p**2))),
                "field SD (log fit, on the proportion scale)": float(np.sqrt(np.mean(sd_prop_log**2))),
                "field SD (log scale)": float(np.sqrt(np.mean(F_l**2))),
            }
            out.append(r)
            if p == typical:
                e = {"class": lab, "median severity": float(np.median(sev))}
                for c in THRESHOLDS:
                    e[f"chance > {100 * c:g}% (proportion)"] = float(
                        stats.norm.sf(c, m_p, np.sqrt(v_p + F_p**2)).mean()
                    )
                    e[f"chance > {100 * c:g}% (log)"] = float(
                        stats.norm.sf(np.log1p(c), eta, np.sqrt(v_l + F_l**2)).mean()
                    )
                med = (np.exp(eta) - 1).mean()
                e |= {
                    "median e^η − 1": float(med),
                    "mean over coefficients": float((np.exp(eta + v_l / 2) - 1).mean()),
                    "mean over coefficients and fields": float((np.exp(eta + (v_l + F_l**2) / 2) - 1).mean()),
                }
                e["gap coefficients ($/acre)"] = revenue * (e["mean over coefficients"] - med)
                e["gap coefficients and fields ($/acre)"] = revenue * (
                    e["mean over coefficients and fields"] - med
                )
                extra.append(e)
    return pd.DataFrame(out), pd.DataFrame(extra)


def run_crop(crop: str) -> dict:
    t0 = time.time()
    pub = simex.published(crop)
    f = pub.fit
    rows = pub.rows
    y = rows["yield_benefit"].to_numpy(float)
    ell = np.log1p(y)
    f_log = refit_on(pub, ell)
    lo_p = response.loto(f)
    lo_l = response.loto(f_log)
    trial = f.group_labels["trial"]
    jac = pd.Series(ell).groupby(np.asarray(trial).astype(str)).sum()
    a = lo_l.per_trial.set_index("trial")["log_score"] - jac.reindex(lo_l.per_trial["trial"]).to_numpy()
    b = lo_p.per_trial.set_index("trial")["log_score"]
    d = (a - b).dropna()
    loto = {
        "proportion": float(b.sum()),
        "log, Jacobian applied": float(a.sum()),
        "log, own scale": float(lo_l.log_score),
        "diff": float(d.sum()),
        "se": float(np.sqrt(len(d)) * d.std(ddof=1)),
        "trials": len(d),
        "z2_proportion": float(lo_p.z2_mean),
        "z2_log": float(lo_l.z2_mean),
        "without the largest |trial|": float(d.drop(d.abs().idxmax()).sum()),
        "se without the largest": float(np.sqrt(len(d) - 1) * d.drop(d.abs().idxmax()).std(ddof=1)),
        "largest trial": str(d.abs().idxmax()),
        "share of trials favouring log": float((d > 0).mean()),
        "largest trial differences": {
            str(k): float(v) for k, v in d.sort_values().iloc[[0, 1, 2, -3, -2, -1]].round(2).items()
        },
    }
    # (b) calibration
    Xdf = pd.DataFrame(f.X, columns=f.fixed)
    progs = rows["published"].to_numpy()
    pred_p = response.predict_rows(f, Xdf, progs)
    eta = response.predict_rows(f_log, Xdf, progs)
    sev_u = prepare.unit_severity(rows)
    F2 = f_log.field_sd_x(sev_u, f.X) ** 2
    cal = {
        "proportion (published)": calibration(pub, pred_p),
        "log: median e^η − 1": calibration(pub, np.expm1(eta)),
        "log: mean over fields e^{η + F²/2} − 1": calibration(pub, np.exp(eta + F2 / 2) - 1),
    }
    # (c), (e)
    typical = simex.typical_program(pub, simex.THETA_KEY[crop])
    classes, extra = class_table(pub, f_log, simex.REVENUE[crop], typical)
    # (d) residual shape, each fit on its own scale
    shape = {}
    for name, lo in (("proportion", lo_p), ("log", lo_l)):
        pt = lo.per_trial.dropna(subset=["mean_error"])
        pr = lo.per_row
        shape[name] = {
            "trial means (LOTO, standardised)": skew(pt["mean_error"] / pt["mean_se"]),
            "rows (LOTO, standardised)": skew((pr["y"] - pr["pred"]) / pr["sd"]),
        }
    out = {
        "crop": crop,
        "rows": int(f.n),
        "trials": int(rows["trial_id"].nunique()),
        "typical": typical,
        "revenue": simex.REVENUE[crop],
        "benefit_range": [float(y.min()), float(np.median(y)), float(y.max())],
        "coefficients": {
            "proportion": {t: [float(f.beta[t]), float(np.sqrt(f.cov_beta.loc[t, t]))] for t in f.fixed},
            "log": {t: [float(f_log.beta[t]), float(np.sqrt(f_log.cov_beta.loc[t, t]))] for t in f.fixed},
        },
        "het_b": {"proportion": f.het_b, "log": f_log.het_b},
        "field_sd": {"proportion": float(f.field_sd), "log": float(f_log.field_sd)},
        "components": {
            "proportion": {r.component: float(r.sd) for r in f.components.itertuples()},
            "log": {r.component: float(r.sd) for r in f_log.components.itertuples()},
        },
        "reml": {"proportion": float(f.reml), "log": float(f_log.reml)},
        "loto": loto,
        "calibration": cal,
        "classes": classes,
        "typical_program": extra,
        "shape": shape,
        "seconds": time.time() - t0,
    }
    return out


def markdown(r: dict) -> str:
    lo = r["loto"]
    L = [
        f"# {r['crop']}: log response ratio vs proportional benefit (exploratory)",
        "",
        "Module docstring: `pipeline/fit/explore/log_ratio.py`. The published model's structure refitted on "
        "lnR = ln(T/C) with the same V₀ (identical at scale 'unit'). Benefits in points (%).",
        "",
        f"{r['rows']} rows, {r['trials']} trials; benefit min / median / max "
        + " / ".join(f"{100 * v:.1f}" for v in r["benefit_range"])
        + f". Run time {r['seconds']:.0f} s.",
        "",
        "## Coefficients and components",
        "",
    ]
    co = pd.DataFrame(
        {
            s: {t: f"{v[0]:.4f} ± {v[1]:.4f}" for t, v in r["coefficients"][s].items()}
            for s in ("proportion", "log")
        }
    )
    L += [md_table(co.reset_index().rename(columns={"index": "term"})), ""]
    comp = pd.DataFrame(r["components"]).map(lambda v: f"{v:.4f}")
    L += [
        md_table(comp.reset_index().rename(columns={"index": "component (SD)"})),
        f"Severity slope of the heterogeneity b: proportion {r['het_b']['proportion']:.3f}, log "
        f"{r['het_b']['log']:.3f}. Field SD at the mean z: {r['field_sd']['proportion']:.4f} / "
        f"{r['field_sd']['log']:.4f} (log scale ≈ proportion for small benefits).",
        "",
        "## (a) Leave-trial-out log predictive density, on the proportion scale",
        "",
        f"Published (proportion): {lo['proportion']:.1f}; log fit with the Jacobian: "
        f"{lo['log, Jacobian applied']:.1f} (on its own scale {lo['log, own scale']:.1f}). "
        f"**Log − proportion: {lo['diff']:+.1f} ± {lo['se']:.1f}** (paired over {lo['trials']} trials; "
        f"{lo['diff'] / lo['se']:+.2f} SE). LOTO z² mean: {lo['z2_proportion']:.3f} / {lo['z2_log']:.3f}. "
        f"Without the trial that differs most ({lo['largest trial']}): {lo['without the largest |trial|']:+.1f} ± "
        f"{lo['se without the largest']:.1f}. Share of trials scoring better on the log scale: "
        f"{lo['share of trials favouring log']:.2f}. Largest per-trial differences: {lo['largest trial differences']}.",
        "",
        "## (b) Calibration by pressure class on the proportion scale (observed − predicted, points)",
        "",
    ]
    for name, c in r["calibration"].items():
        t = pd.DataFrame(c["classes"]).copy()
        for col in ("observed", "predicted", "gap", "se"):
            t[col] = (100 * t[col]).round(2)
        L += [
            f"**{name}**: {'passes' if c['passed'] else 'FAILS'} (joint p {c['p']:.3f})",
            "",
            md_table(t),
            "",
        ]
    cl = pd.DataFrame(r["classes"])
    L += ["## (c) Class predictions (mixture over the class's environments) and field SD", ""]
    summ = []
    for lab, g in cl.groupby("class", sort=False):
        dlt = g["log: mean over coefficients"] - g["proportion"]
        summ.append(
            {
                "class": lab,
                "programs": len(g),
                "proportion, mean over programs": round(100 * g["proportion"].mean(), 2),
                "log (mean over coef.), mean over programs": round(
                    100 * g["log: mean over coefficients"].mean(), 2
                ),
                "log − proportion: mean": round(100 * dlt.mean(), 2),
                "largest |Δ|": round(100 * dlt.abs().max(), 2),
                "field SD proportion": round(100 * g["field SD (proportion)"].mean(), 2),
                "field SD log fit (proportion scale)": round(
                    100 * g["field SD (log fit, on the proportion scale)"].mean(), 2
                ),
            }
        )
    L += [md_table(pd.DataFrame(summ)), ""]
    tp = pd.DataFrame(r["typical_program"])
    L += [
        f"Typical program **{r['typical']}**: chance a new field's benefit clears c (coefficients and field "
        "variance; θ's uncertainty left out on both scales):",
        "",
        md_table(
            tp[["class", "median severity", *[c for c in tp.columns if c.startswith("chance")]]].round(3)
        ),
        "",
        "## (d) Residual shape (each fit on its own scale; skewness ± SE, Shapiro–Wilk p, share above the line)",
        "",
    ]
    rows = []
    for scale, s in r["shape"].items():
        for what, v in s.items():
            rows.append(
                {
                    "scale": scale,
                    "residuals": what,
                    "n": v["n"],
                    "skewness": f"{v['skewness']:+.3f} ± {v['se']:.3f}",
                    "Shapiro p": f"{v['shapiro_p']:.2g}",
                    "share above": f"{v['share_positive']:.3f}",
                }
            )
    L += [md_table(pd.DataFrame(rows)), ""]
    L += [
        "## (e) e^{E[B]} − 1 is the median gain: the gap to the mean (typical program, points; $ at the default "
        f"revenue ${r['revenue']:.0f}/acre)",
        "",
    ]
    cols = [
        "class",
        "median e^η − 1",
        "mean over coefficients",
        "mean over coefficients and fields",
        "gap coefficients ($/acre)",
        "gap coefficients and fields ($/acre)",
    ]
    t = tp[cols].copy()
    for c in cols[1:4]:
        t[c] = (100 * t[c]).round(3)
    L += [md_table(t.round(3)), ""]
    return "\n".join(L)


def main(argv: list[str]) -> None:
    crops = argv or list(simex.CROPS)
    with ProcessPoolExecutor(max_workers=min(4, len(crops))) as ex:
        results = list(ex.map(run_crop, crops))
    for r in results:
        out = ingest.BUILD / r["crop"]
        (out / "log_ratio.json").write_text(json.dumps(_jsonable(r), indent=1, default=str))
        (out / "log_ratio.md").write_text(markdown(r))
        print(r["crop"], f"{r['seconds']:.0f} s", out / "log_ratio.md")


if __name__ == "__main__":
    main(sys.argv[1:])
