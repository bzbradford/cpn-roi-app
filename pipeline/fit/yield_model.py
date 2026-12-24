"""The yield-response fit every crop shares (D16), its summaries, and helpers for the legacy linear form.

`fit` runs a crop's yield model on its rows from a design matrix the crop builds (so the response form is
the crop's to choose): by default the meta-analytic model (`meta`: each row's known sampling covariance
plus estimated heterogeneity, D16), or D14's mixed model on unweighted rows (`lmm`), or that with
inverse-variance weights (`lmm_ivw`), kept as alternatives. `summary` is one row per fit for the reports'
sensitivity tables and fit.json's `model.alternatives`.

Helpers for the linear form, benefit = b0 + b1 · disease_diff (the legacy form; soybean's published form;
corn's sensitivity fits and comparisons, its published form being the log damage scale): `design_frame`,
`make_design`, `beta_row`, `program_coefs`, OLS and per-trial slopes.
"""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd

from pipeline.fit import checks, prepare
from pipeline.fit.lmm import LmmFit, fit_lmm
from pipeline.fit.meta import MetaFit, SamplingCov, fit_meta

Z95 = checks.Z95
# V₀'s MSEs (D16 step 2): each trial unit's moderated toward the crop's CV by its error df (empirical
# Bayes, `prepare.moderation`); `own` and `pooled` are the sensitivity fits.
SAMPLING: prepare.Variance = "moderated"
Model = Literal["meta", "lmm", "lmm_ivw"]
MODEL_NAMES = {
    "meta": "meta-analytic (known sampling covariance, D16)",
    "lmm": "D14 mixed model, rows unweighted",
    "lmm_ivw": "D14 mixed model, inverse-variance weights",
}


def fit(
    rows: pd.DataFrame,
    design: pd.DataFrame,
    random: list[str],
    groups: dict[str, pd.Series | np.ndarray] | None = None,
    cov: str = "diagonal",
    model: Model = "meta",
    sampling: SamplingCov | None = None,
    response: str = "yield_benefit",
    program: str = "published",
) -> LmmFit:
    """The yield model on `rows` (in the order of `design`'s rows). `sampling` overrides V₀ (meta only;
    default `prepare.benefit_sampling_cov(rows, variance=SAMPLING)`)."""
    if len(design) != len(rows):
        raise ValueError("design and rows differ in length")
    y, progs = rows[response].to_numpy(), rows[program].to_numpy()
    if model == "meta":
        v0 = sampling if sampling is not None else prepare.benefit_sampling_cov(rows, variance=SAMPLING)
        return fit_meta(design, y, progs, random, v0, groups, cov=cov)
    w = None
    if model == "lmm_ivw":
        v = prepare.benefit_sampling_var(rows).to_numpy(float, copy=True)
        bad = ~(np.isfinite(v) & (v > 0))
        if bad.any():  # rows without an MSE (one plot per arm): the crop's pooled CV, as V₀'s `own` does
            r = rows[bad]
            ratio = (r["yield_treated"] / r["yield_check"]).to_numpy(float)
            v[bad] = prepare.pooled_cv2(rows) * (
                1 / r["yield_treated_n"].to_numpy(float) + ratio**2 / r["yield_check_n"].to_numpy(float)
            )
        inv = 1 / v
        w = inv / inv.mean()
    return fit_lmm(design, y, progs, random, groups, w, cov)


def kind(f: LmmFit) -> str:
    return "meta" if isinstance(f, MetaFit) else "lmm"


def boundary(f: LmmFit, tol: float = 1e-4) -> list[str]:
    """Why a fit's variance components are at the boundary (a variance ≈ 0 or a |correlation| ≈ 1)."""
    if isinstance(f, MetaFit):
        return list(f.boundary)
    G = f.program_cov.to_numpy()
    why = []
    sd = np.sqrt(np.clip(np.diag(G), 0, None))
    for name, s, b in zip(f.random, sd, np.abs(f.beta[f.random].to_numpy()), strict=True):
        if s < tol * max(b, 1e-3):
            why.append(f"program SD of {name} ≈ 0 ({s:.2e})")
    for i in range(len(sd)):
        for j in range(i):
            if sd[i] > 0 and sd[j] > 0 and abs(G[i, j] / (sd[i] * sd[j])) > 1 - 1e-3:
                why.append(f"program correlation at {G[i, j] / (sd[i] * sd[j]):+.4f}")
    for g, v in f.group_var.items():
        if v < 1e-10:
            why.append(f"{g} variance ≈ 0")
    return why


def summary(f: LmmFit, name: str = "") -> dict:
    """One row: the model, β and SEs, program SDs, group and residual SDs, field and sampling SDs, REML."""
    se = np.sqrt(np.diag(f.cov_beta.to_numpy()))
    sd = np.sqrt(np.clip(np.diag(f.program_cov.to_numpy()), 0, None))
    out: dict = {"fit": name, "model": kind(f), "n": f.n, "programs": len(f.programs)}
    for t, b, s in zip(f.fixed, f.beta.to_numpy(), se, strict=True):
        out[t] = b
        out[f"{t}_se"] = s
    for t, s in zip(f.random, sd, strict=True):
        out[f"program_sd_{t}"] = s
    for g, v in f.group_var.items():
        out[f"{g}_sd"] = np.sqrt(v)
    out["resid_sd"] = np.sqrt(f.sigma2)
    out["field_sd"] = f.field_sd
    out["sampling_sd"] = f.sampling_sd if isinstance(f, MetaFit) else np.nan
    out["reml"] = f.reml
    out["boundary"] = "; ".join(boundary(f))
    return out


def alternative(f: LmmFit, name: str = "") -> dict:
    """An alternative fit for fit.json: its summary and every program's coefficients and covariance."""
    return {
        **summary(f, name),
        "programs": {
            p: {
                "coefficients": f.coefficients.loc[p].to_dict(),
                "covariance": f.coefficient_cov[p].to_numpy(),
            }
            for p in f.programs
        },
    }


# ── the legacy linear form (corn, soybean): benefit = b0 + b1 · disease_diff ──


def design_frame(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"intercept": 1.0, "disease_diff": df["disease_diff"].to_numpy()}, index=df.index)


def make_design(theta: pd.Series, form=None, fixed: list[str] | None = None):
    """`design(program, inputs)` for checks.sweep: the app's terms at non-treated severity `severity` (0–100:
    percent of leaf area, or DIX). Without `form`, the linear form's [1, (1 − θ) · severity / 100]; with a
    `response.Form`, its columns for a row with that severity and disease difference (in `fixed`'s order,
    a term the form lacks at 0: a form through the origin in the linear form's terms)."""

    def design(program: str, inputs: dict[str, float]) -> np.ndarray:
        th = float(theta[program])
        sev = float(inputs["severity"])
        dd = (1.0 - th) * sev / 100.0
        if form is None:
            return np.array([1.0, dd])
        r = pd.DataFrame({"severity_check": [sev], "severity_treated": [th * sev], "disease_diff": [dd]})
        x = form.columns(r)
        return x.reindex(columns=fixed or list(x.columns)).fillna(0.0).to_numpy(float)[0]

    return design


def api_covariates(rows: pd.DataFrame, theta, scale: float = 0.01) -> pd.DataFrame:
    """The rows at the covariates the API evaluates (D21 fix 1): each row's treated severity θ_p · S and
    disease difference (1 − θ_p) · S · `scale` from its program's θ (`theta`: a Series by program, or
    {"severity": Series}) and its non-treated severity S, the observed ones kept once as `severity_treated_obs`
    and `disease_diff_obs`."""
    th = theta["severity"] if isinstance(theta, dict) else theta
    out = rows.copy()
    for c in ("severity_treated", "disease_diff"):
        if f"{c}_obs" not in out and c in out:
            out[f"{c}_obs"] = out[c]
    t = out["published"].map(th).to_numpy(float)
    s = out["severity_check"].to_numpy(float)
    out["severity_treated"] = t * s
    out["disease_diff"] = (1.0 - t) * s * scale
    return out


def api_frame(program: str, inputs: pd.DataFrame) -> pd.DataFrame:
    """Rows of `program` at the API's inputs (corn and soybean: the non-treated severity)."""
    return pd.DataFrame({"published": program, "severity_check": inputs["severity"].to_numpy(float)})


def api_rows(theta: pd.Series, scale: float = 0.01):
    """`response.Api.rows` for corn and soybean: each row's treated severity and disease difference as the
    API computes them, θ_program · non-treated severity and (1 − θ_program) · non-treated severity · `scale`."""

    def rows(r: pd.DataFrame) -> pd.DataFrame:
        th = r["published"].map(theta).to_numpy(float)
        s = r["severity_check"].to_numpy(float)
        return r.assign(severity_treated=th * s, disease_diff=(1.0 - th) * s * scale)

    return rows


def api(theta: pd.Series):
    """`response.Api` for corn and soybean: rows as the API evaluates them (`api_rows`), and a frame of the
    API's inputs (`severity`) for a program, for the realism sweeps."""
    from pipeline.fit import response

    def frame(program: str, inputs: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({"published": program, "severity_check": inputs["severity"].to_numpy(float)})

    return response.Api(api_rows(theta), frame=frame)


def form_block(form, unit: str, chosen_by: str, scale: str = "proportion") -> dict:
    """fit.json's `model.form` for corn's and soybean's forms (`response.Form`): name, expression, terms
    in order, terms fixed at 0, the severity input and unit, the response `scale` (`prepare.SCALES`; the
    parameter file's `form.scale`), and `spec` (`response.form_spec`: what the publish step and the
    Bayesian fit rebuild the form from)."""
    from pipeline.fit import response

    spec = response.form_spec(form)
    k, sat = spec.get("knot"), spec.get("saturation")
    dd = "(1 − θ) · S / 100"
    dd_t = f"{sat:g} · tanh({dd} / {sat:g})" if sat else dd
    if spec["kind"] == "origin":
        expr, terms, zero = f"benefit = b1 · {dd}", ["intercept", "disease_diff"], ["intercept"]
    elif spec["kind"] in ("linear", "saturating"):
        expr, terms, zero = f"benefit = b0 + b1 · {dd_t}", ["intercept", "disease_diff"], []
    elif spec["kind"] == "level":
        g = {"min": f"min(S, {k:g}) / {k:g}", "exp": f"(1 − exp(−S / {k:g}))", "hyperbolic": f"S / (S + {k:g})",
             "log": f"{k:g} · log(1 + S / {k:g})"}[spec.get("shape", "min")]  # fmt: skip
        expr = f"benefit = b0 + b_s · {g} + b1 · {dd_t}"
        terms, zero = ["intercept", "severity_level", "disease_diff"], []
    elif spec["kind"] == "averted":
        kk = spec["k"]
        expr = (f"benefit = b0 + b1 · {kk:g} · [log(1 + S / {kk:g}) − log(1 + θ · S / {kk:g})] / 100 (the "
                "disease averted on a log damage scale)")  # fmt: skip
        terms, zero = ["intercept", "disease_diff"], []
    else:
        raise ValueError(f"form kind {spec['kind']!r} has no published terms")
    if scale == "log":  # the log response ratio (D37): x · β is ln(1 + benefit)
        expr = "ln(1 + benefit)" + expr.removeprefix("benefit")
    return {
        "name": {"linear": "linear_disease_diff", "origin": "linear_disease_diff"}.get(
            spec["kind"], f"{spec['kind']}_disease_diff"
        ),
        "expression": expr + f", S the non-treated severity ({unit})",
        "terms": terms,
        "fixed_at_zero": zero,
        "severity_input": "severity",
        "severity_unit": unit,
        "scale": scale,
        "spec": spec,
        "chosen_by": chosen_by,
    }


def beta_row(name: str, f: LmmFit) -> dict:
    """`summary` with the linear form's names (b0, b1, prog_sd_b0, prog_sd_b1, prog_corr); a term the fit
    lacks (a form through the origin) reads 0 with SE 0, a program SD it lacks NaN."""
    G = f.program_cov
    sd = {t: float(np.sqrt(max(G.loc[t, t], 0.0))) for t in f.random}
    beta = f.beta.reindex(["intercept", "disease_diff"]).fillna(0.0)
    var = np.diag(f.cov_beta.reindex(index=beta.index, columns=beta.index).fillna(0.0).to_numpy())
    se = np.sqrt(var)
    both = {"intercept", "disease_diff"} <= set(f.random)
    corr = G.loc["intercept", "disease_diff"] / (sd["intercept"] * sd["disease_diff"]) if both and min(
        sd["intercept"], sd["disease_diff"]) > 0 else np.nan  # fmt: skip
    return {
        "model": name,
        "kind": kind(f),
        "n": f.n,
        "programs": len(f.programs),
        "b0": beta["intercept"],
        "b0_se": se[0],
        "b1": beta["disease_diff"],
        "b1_se": se[1],
        "prog_sd_b0": sd.get("intercept", np.nan),
        "prog_sd_b1": sd.get("disease_diff", np.nan),
        "prog_corr": corr,
        "trial_sd": np.sqrt(f.group_var.get("trial", np.nan)),
        "resid_sd": np.sqrt(f.sigma2),
        "field_sd": f.field_sd,
        "sampling_sd": f.sampling_sd if isinstance(f, MetaFit) else np.nan,
        "reml": f.reml,
    }


def program_coefs(f: LmmFit) -> pd.DataFrame:
    """Per program: b0, b1, their SEs and correlation (β + u_p, prediction-error covariance)."""
    out = {}
    for p in f.programs:
        c = f.coefficient_cov[p].reindex(
            index=["intercept", "disease_diff"], columns=["intercept", "disease_diff"]
        )
        c = c.fillna(0.0).to_numpy()
        b = f.coefficients.loc[p]
        out[p] = {
            "b0": b.get("intercept", 0.0),
            "b0_se": np.sqrt(c[0, 0]),
            "b1": b["disease_diff"],
            "b1_se": np.sqrt(c[1, 1]),
            "cov01": c[0, 1],
            "corr": c[0, 1] / np.sqrt(c[0, 0] * c[1, 1]) if c[0, 0] > 0 and c[1, 1] > 0 else np.nan,
        }
    return pd.DataFrame(out).T


def ols(X: np.ndarray | pd.DataFrame, y: np.ndarray | pd.Series) -> dict:
    """Classical OLS: coefficients and their covariance, σ (df n − p), residual SD (ddof 1); with two or
    more columns also b0, b1, their SEs and covariance (`cov01`), as the legacy linear fits report."""
    names = list(X.columns) if isinstance(X, pd.DataFrame) else None
    Xv, yv = np.asarray(X, float), np.asarray(y, float)
    n, p = Xv.shape
    if n <= p or np.linalg.matrix_rank(Xv) < p:
        return {"n": n, "estimable": False}
    XtX_inv = np.linalg.inv(Xv.T @ Xv)
    b = XtX_inv @ Xv.T @ yv
    r = yv - Xv @ b
    s2 = r @ r / (n - p)
    cov = s2 * XtX_inv
    out = {
        "n": n,
        "estimable": True,
        "coef": pd.Series(b, index=names),
        "cov": pd.DataFrame(cov, index=names, columns=names),
        "sigma": float(np.sqrt(s2)),
        "resid_sd": float(np.sqrt(s2)),
        "resid_sd_ddof1": float(r.std(ddof=1)),
    }
    if p >= 2:
        out.update(
            {
                "b0": b[0],
                "b1": b[1],
                "b0_se": np.sqrt(cov[0, 0]),
                "b1_se": np.sqrt(cov[1, 1]),
                "cov01": cov[0, 1],
            }
        )
    return out


def per_program_ols(rows: pd.DataFrame, by: str = "published") -> pd.DataFrame:
    """The legacy fit: OLS yield_benefit ~ disease_diff per program, classical SEs."""
    out = {}
    for p, g in rows.groupby(by):
        if len(g) < 3 or g["disease_diff"].std() == 0:
            continue
        r = ols(design_frame(g).to_numpy(), g["yield_benefit"].to_numpy())
        out[p] = {k: r[k] for k in ("n", "b0", "b0_se", "b1", "b1_se", "cov01", "resid_sd")}
    return pd.DataFrame(out).T


def within_trial_slopes(rows: pd.DataFrame, min_rows: int = 4, min_sd: float = 0.005) -> pd.Series:
    """Per trial, the OLS slope of yield_benefit on disease_diff across its rows (a diagnostic)."""
    out = {}
    for t, g in rows.groupby("trial_id"):
        if len(g) >= min_rows and g["disease_diff"].std() > min_sd:
            out[t] = np.polyfit(g["disease_diff"], g["yield_benefit"], 1)[0]
    return pd.Series(out, dtype=float)


def ci(est: float, se: float, d: int = 3) -> str:
    return f"{est:.{d}f} [{est - Z95 * se:.{d}f}, {est + Z95 * se:.{d}f}]"


def fmt(x, d: int = 3) -> str:
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def priced(
    mean: float,
    se: float,
    field_sd: float,
    cost: float,
    revenue: float,
    scale: str = "proportion",
    nodes: list[tuple[float, float]] | None = None,
) -> dict:
    """A prediction on the model's `scale` (mean, its SE, a new field's SD) priced by the API's own
    `cpn_roi.roi.economics` at `revenue` ($/acre) and a total `cost`: the expected proportional benefit
    (`expected`: on the log scale the lognormal mean), net, its 95% interval, the chance to break even with
    the field SD (D8) and with the coefficients' uncertainty only. `nodes`: a pressure class's (mean, total
    predictive SD) per severity (D21): the expected benefit and the chances average over them."""
    from cpn_roi.roi import Benefit, economics

    if nodes:
        b = Benefit(mean, se, None, tuple(Benefit(m, s, 0.0, scale=scale) for m, s in nodes), scale)
        b0 = Benefit(mean, se, None, tuple(Benefit(m, se, 0.0, scale=scale) for m, _ in nodes), scale)
    else:
        b, b0 = Benefit(mean, se, field_sd, scale=scale), Benefit(mean, se, 0.0, scale=scale)
    e = economics(b, crop_yield=revenue, price=1.0, total_cost=cost)
    e0 = economics(b0, crop_yield=revenue, price=1.0, total_cost=cost)
    return {
        "expected": e.yield_benefit / revenue,
        "net": e.net_benefit,
        "net_lo95": e.net_benefit_low,
        "net_hi95": e.net_benefit_high,
        "p_breakeven": e.breakeven_probability,
        "p_breakeven_mean": e0.breakeven_probability,
    }


def economics(
    f: LmmFit,
    design,
    costs: dict[str, float],
    revenue: float,
    points: dict[str, dict[str, float]],
    scale: str = "proportion",
) -> pd.DataFrame:
    """Net benefit ($/acre) per program at each named input point, as `cpn_roi.roi.economics` computes it
    (revenue · expected benefit − total cost; `priced`, on the fit's response `scale`), with the 95%
    interval and the chance to break even: with the field SD (D8: coefficient uncertainty and a new field's
    deviation) and with coefficient uncertainty only. `benefit` and its interval are on the model's scale.
    `costs` are total costs (product + passes · application) by program; `design(program, inputs)`."""
    out = []
    for p, cost in costs.items():
        if p not in f.programs:
            continue
        for label, inputs in points.items():
            X = design(p, inputs)
            m, se = f.predict(p, X)
            mean, se = float(m[0]), float(se[0])
            fsd = (  # a new field's, random slopes included, as the API's
                float(f.field_sd_x(inputs["severity"], X)[0])
                if hasattr(f, "field_sd_x") and "severity" in inputs
                else f.field_sd
            )
            e = priced(mean, se, fsd, cost, revenue, scale)
            out.append(
                {
                    "program": p,
                    "point": label,
                    **inputs,
                    "total_cost": cost,
                    "benefit": mean,
                    "benefit_lo95": mean - Z95 * se,
                    "benefit_hi95": mean + Z95 * se,
                    "expected": e["expected"],
                    "net": e["net"],
                    "net_lo95": e["net_lo95"],
                    "net_hi95": e["net_hi95"],
                    "p_breakeven_field": e["p_breakeven"],
                    "p_breakeven_mean": e["p_breakeven_mean"],
                }
            )
    return pd.DataFrame(out)
