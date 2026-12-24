"""A crop's fit as `pipeline/build/<crop>/fit.json` (the contract with the publishing step) and
`report.md` (for people: the maintainer, the original analyst).

fit.json:
- `crop`, `fitted` (date), `source` (the ingest's sha256 and the trial-data export's date and checksums),
  `decisions`, `notes`;
- `model`, the published yield model (D16: `pipeline.fit.meta` unless a crop says otherwise):
  - `name`, `version`, `kind` (`meta` or `lmm`), `response`, `fixed` and `random` terms, the program
    covariance structure (`program_covariance`), `groups`, `n`, `reml` (−2 log restricted likelihood
    without the constant log|XᵀX|, as lme4; comparable across `kind`s on the same rows and fixed terms);
  - `components`: per variance component (`program: <term>`, each grouping, `residual`) its variance, SD
    and whether it is at the `boundary` (0); `boundary`: those, and program correlations at ±1, in words;
  - `sigma2` (the residual heterogeneity σ_r² for `meta`; the residual variance for `lmm`), `group_var`;
  - `field_sd` = √(Σ group variances + σ_r²), the SD of a new field's benefit around its program's line
    for the chance to break even (D8), and `field_sd_basis` saying what it includes: for `meta` the
    heterogeneity only, not the sampling error (D16);
  - `sampling` (`meta` only): the trial unit whose rows share a check, the number of blocks, rows with an
    imputed sampling variance, the typical sampling SD of a row's benefit (`sd_median`, `sd_rms`) and the
    `heterogeneity_share` (field variance / (field variance + mean sampling variance));
  - β (`beta`) with its covariance (`cov_beta`), G (`G`), `converged`, `notes`;
  - `alternatives`: other fits of the same rows (e.g. D14's unweighted mixed model), each a `summary`
    (`yield_model.summary`: β and SEs, program, group, residual, field and sampling SDs, REML, boundary)
    with every program's coefficients and covariance;
  - `form` (D16 step 2, revisited 2026-12-12), the response form the API evaluates:
    - `name`: corn's and soybean's `linear_disease_diff`: x = [1, (1 − θ) · S / 100] with S the non-treated
      severity in the crop's unit; `level_disease_diff`: x = [1, min(S, k) / k, d] with d = (1 − θ) · S /
      100, or c · tanh(d / c) with a `saturation` c; `saturating_disease_diff`: x = [1, c · tanh(d / c)];
      `spec` (`response.form_spec`: kind, knot, saturation) is what the publish step and the Bayesian fit
      rebuild it from (`response.form_from_spec`, `publish.form_terms`); or `alfalfa_linear`: x = [1,
      [interval = 40], (1 − θ) · defoliation, 0 for each `nuisance` term];
    - `expression` (in words), `terms` (the coefficients' order, as `fixed`), `fixed_at_zero` (terms that
      are exactly 0 with zero variance: soybean's form through the origin keeps the linear form's terms),
      `nuisance` (alfalfa: evaluate at 0), `severity_input` and `severity_unit`;
    - `chosen_by` (the rule, `response.RULE`, or the maintainer's choice over it), `comparison` (every form tried: fixed parameters, ML AIC,
      the leave-trial-out log score, its differences from the current form and from the best eligible form
      with paired SEs, the trial-mean RMSE, the calibration (passed, χ², p, worst class), eligibility, field
      SD, `chosen`), `calibrations` (each form's, as `calibration`), `notes` (monotone merges, the knot and
      saturation profiles);
  - `calibration`: the published fit's (`response.calibration`, `response.CALIBRATION_RULE`): `passed`,
    `failures`, the joint `chi2`, `df`, `p`, and per pressure class (`classes`) and finer bin (`fine`) the
    environments, observed and predicted mean benefit (environments counted once; predictions as the API
    evaluates each row), the gap, its SE and z, the same in crop units per acre, `gated`, `fails`; the
    publish step refuses a fit that fails it unless overridden;
    For every form a program's benefit is x · coefficients, its SE √(xᵀ C x) with C the program's
    `covariance`, and the chance to break even P(N(benefit, SE² + field_sd²) > cost / revenue) (D8, D9);
  - `weights`: the V₀ used (`variance`: moderated, `scale`: unit), the method, the prior CV and df
    (`prior_df` null when infinite), units and means-only units with imputed df, and `comparison` (own,
    pooled, moderated at each row's means, moderated at the unit's mean yield: β, field SD, ML AIC,
    leave-trial-out log score, calibration);
  - `moderators`: `rule`, `tests` (per moderator: askable, terms, LR, p, ΔAIC, leave-trial-out gain and SE,
    trials unscored, field SD with it, heterogeneity explained, `adopted`), `adopted` (names), `estimates`
    (per moderator, per term: coefficient and SE);
  - crop-specific fields (`model_extra`).
- `pressure_classes` (D16 step 2, Q6 provisional): `basis` (how the representative severity is chosen),
  `rule`, `classes` (per class: `id`, `label`, `lower` (included), `upper` (excluded; null for the last),
  `representative_severity` (the S the class's prediction uses: the API evaluates `form` there),
  `median_severity`, `trials` (environments: trials, or alfalfa trial × cut × interval), observed min and
  max, `thin` (fewer than `thin_below`)), `predictions` (per program × class: severity, benefit, se,
  field_sd; alfalfa at the default cutting interval, `economics_inputs`), `economics` (net $/A, its
  95% interval and the chance to break even at `economics_inputs`), `predictions_note`, `plausibility`
  (per class at the default inputs: programs that pay, predicted vs the trials' observed benefit,
  `response.plausibility`);
- `theta`: μ, its SE and τ of the log-scale pooling, notes;
- `programs`: per published program, its `coefficients` (β + u_p, named by `fixed`) and their full
  prediction-error `covariance` (rows and columns in `fixed` order: it carries the b0–b1 covariance),
  `coefficient_se`, θ and its SE (pooled and raw), the data behind it and observed input ranges,
  `publish` and `thin` (D14), the ingest programs pooled into it (`members`), and `observed_ranges` (per
  input the app takes, over the program's rows: min, p05, median, p95, max, and its trials; L12: flag an
  input outside min–max);
- `excluded`: rows left out, by reason;
- `checks`: flagged signs, predicted losses, rank changes;
- `sensitivity`, `parity`: free-form, per crop.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from pipeline.fit import yield_model
from pipeline.fit.lmm import LmmFit
from pipeline.fit.meta import MetaFit
from pipeline.fit.theta import ThetaFit

BUILD = Path(__file__).resolve().parents[1] / "build"


def _clean(o: Any) -> Any:
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return _clean(o.reset_index().to_dict("records") if o.index.name else o.to_dict("records"))
    if isinstance(o, pd.Series):
        return _clean(o.to_dict())
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def source(crop: str) -> dict:
    ingest = json.loads((BUILD / crop / "ingest.json").read_text())
    return {
        "ingest_sha256": ingest["sha256"],
        "export": ingest["export"],
        "rows": ingest["rows"],
        "trials": ingest["trials"],
    }


def payload(
    crop: str,
    response: str,
    fit: LmmFit,
    cov: str,
    theta: ThetaFit,
    data: pd.DataFrame,
    members: dict[str, list[str]],
    excluded: pd.DataFrame,
    checks: dict[str, pd.DataFrame],
    sensitivity: dict | None = None,
    parity: dict | None = None,
    notes: list[str] | None = None,
    model_extra: dict | None = None,
    program_extra: dict[str, dict] | None = None,
    extra: dict | None = None,
    alternatives: dict[str, LmmFit] | None = None,
) -> dict:
    """`data` is `prepare.describe` output (index: published program). `alternatives` are other fits of
    the same rows, by name. `model_extra`, `program_extra` (per program) and `extra` add crop-specific
    fields to `model`, each program and the top level (e.g. a second θ, the terms the app publishes)."""
    programs = []
    for p in fit.programs:
        th = theta.table.loc[p] if p in theta.table.index else None
        programs.append(
            {
                "name": p,
                "coefficients": fit.coefficients.loc[p].to_dict(),
                "covariance": fit.coefficient_cov[p].to_numpy(),
                "coefficient_se": dict(
                    zip(fit.fixed, np.sqrt(np.diag(fit.coefficient_cov[p].to_numpy())), strict=True)
                ),
                "theta": None if th is None else th["theta"],
                "theta_se": None if th is None else th["se"],
                "theta_raw": None if th is None else th["theta_raw"],
                "theta_rows": None if th is None else th["rows"],
                "data": data.loc[p].to_dict() if p in data.index else None,
                "members": sorted(members.get(p, [])),
                **(program_extra or {}).get(p, {}),
            }
        )
    return _clean(
        {
            "crop": crop,
            "fitted": dt.date.today().isoformat(),
            "source": source(crop),
            "decisions": "docs/decisions.md D14, D15, D16",
            "notes": notes or [],
            "model": {**model_block(fit, response, cov), **(model_extra or {})}
            | {
                "alternatives": {k: yield_model.alternative(f, k) for k, f in (alternatives or {}).items()},
            },
            "theta": {"mu": theta.mu, "mu_se": theta.mu_se, "tau": theta.tau, "notes": theta.notes},
            "programs": programs,
            "excluded": excluded,
            "checks": checks,
            "sensitivity": sensitivity or {},
            "parity": parity or {},
            **(extra or {}),
        }
    )


def model_block(fit: LmmFit, response: str, cov: str) -> dict:
    """fit.json's `model` for one fit (the module docstring), without `alternatives`."""
    meta = isinstance(fit, MetaFit)
    comps = fit.components if meta else _lmm_components(fit)
    out = {
        "name": fit.model if meta else "D14 linear mixed model (rows as data, REML)",
        "version": fit.version if meta else "pipeline.fit.lmm",
        "kind": yield_model.kind(fit),
        "response": response,
        "fixed": fit.fixed,
        "random": fit.random,
        "program_covariance": cov,
        "groups": list(fit.group_var),
        "n": fit.n,
        "reml": fit.reml,
        "components": comps,
        "boundary": yield_model.boundary(fit),
        "sigma2": fit.sigma2,
        "group_var": fit.group_var,
        # random slopes on groupings (D30): name → variance; not in field_sd (a field's variance gains σ² · x²)
        "slope_var": getattr(fit, "slope_var", {}),
        "field_sd": fit.field_sd,
        "field_sd_basis": (
            "sqrt(group variances + residual heterogeneity): the sampling error of the trials' means "
            "(V0) is left out (D16)"
            if meta
            else "sqrt(group variances + residual variance): includes the trials' sampling error (D14)"
        ),
        "beta": fit.beta.to_dict(),
        "cov_beta": fit.cov_beta.to_numpy(),
        "G": fit.program_cov.to_numpy(),
        "converged": fit.converged,
        "notes": fit.notes,
    }
    if meta:
        out["sampling"] = {
            "unit": "trial × experiment × hybrid/variety × cutting interval × class × cut (ingest.UNIT): "
            "rows of a unit share its check's error",
            "blocks": fit.sampling_blocks,
            "imputed_rows": fit.sampling_imputed,
            "sd_median": fit.sampling_sd,
            "sd_rms": fit.sampling_sd_rms,
            "heterogeneity_share": fit.heterogeneity_share,
        }
    return out


def _lmm_components(fit: LmmFit) -> pd.DataFrame:
    rows = [(f"program: {c}", fit.program_cov.loc[c, c]) for c in fit.random]
    rows += [*fit.group_var.items(), ("residual", fit.sigma2)]
    out = pd.DataFrame(rows, columns=["component", "variance"])
    out["sd"] = np.sqrt(np.clip(out["variance"], 0, None))
    out["boundary"] = out["sd"] < 1e-4 * np.sqrt(fit.sigma2)
    return out


def model_text(fit: LmmFit, d14: LmmFit | None = None) -> str:
    """Markdown bullets on a meta-analytic fit's variance: the known sampling part, the estimated
    components (boundary marked), the field SD for the chance to break even, and D14's beside it."""
    if not isinstance(fit, MetaFit):
        return f"- Field SD (groups + residual): **{fit.field_sd:.4f}**.\n"
    c = fit.components.assign(
        boundary=fit.components["boundary"].map({True: "at 0", False: ""}),
    )
    out = (
        f"- **Known sampling covariance V₀** from each trial unit's error mean square and plot counts "
        f"({fit.sampling_blocks} units; rows of a unit share the check's error): a row's sampling SD is "
        f"{fit.sampling_sd:.4f} at the median (RMS {fit.sampling_sd_rms:.4f})"
        + (f"; {fit.sampling_imputed} rows imputed from the pooled CV" if fit.sampling_imputed else "")
        + ".\n- **Heterogeneity estimated on top** (REML; SDs in proportional yield benefit):\n\n"
        + md_table(c[["component", "variance", "sd", "boundary"]])
        + f"\n- **Field SD** = √(trial + residual heterogeneity) = **{fit.field_sd:.4f}**: a new field's true "
        "benefit around its program's line, the plot noise left out (D16). The heterogeneity is "
        f"{fit.heterogeneity_share:.0%} of a typical row's variance around the line; the rest is sampling error.\n"
    )
    if d14 is not None and getattr(fit, "zero_fixed", None):
        out += (
            f"- **D14** (rows unweighted, with {', '.join(fit.zero_fixed)} estimated): field SD {d14.field_sd:.4f} "
            f"(trial SD {np.sqrt(d14.group_var.get('trial', np.nan)):.4f}, residual {np.sqrt(d14.sigma2):.4f}), "
            "sampling error included; its REML criterion is not comparable (other fixed terms).\n"
        )
    elif d14 is not None:
        out += (
            f"- **D14** (rows unweighted, the same rows and fixed terms): field SD {d14.field_sd:.4f} (trial SD "
            f"{np.sqrt(d14.group_var.get('trial', np.nan)):.4f}, residual {np.sqrt(d14.sigma2):.4f}), sampling "
            f"error included. REML criterion {d14.reml:.1f} against {fit.reml:.1f} here (comparable: the same "
            f"response and fixed terms; lower is better, by {d14.reml - fit.reml:.1f}).\n"
        )
    return out


def md_table(df: pd.DataFrame, digits: int = 4) -> str:
    if df is None or len(df) == 0:
        return "_none_\n"
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_float_dtype(df[c]):
            df[c] = df[c].map(lambda v: "" if pd.isna(v) else f"{v:.{digits}g}")
    head = "| " + " | ".join(map(str, df.columns)) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join(map(str, r)) + " |" for r in df.astype(str).itertuples(index=False)]
    return "\n".join([head, sep, *body]) + "\n"


_md_table = md_table  # former name


def write(crop: str, fit_json: dict, sections: dict[str, str | pd.DataFrame]) -> Path:
    """Write fit.json and report.md; `sections` are the report's sections in order (markdown or tables)."""
    out = BUILD / crop
    out.mkdir(parents=True, exist_ok=True)
    (out / "fit.json").write_text(json.dumps(_clean(fit_json), indent=1, allow_nan=False) + "\n")
    parts = [f"# {crop.capitalize()} fit, {fit_json['fitted']}\n"]
    for title, body in sections.items():
        parts.append(f"## {title}\n")
        parts.append(md_table(body) if isinstance(body, pd.DataFrame) else body.rstrip() + "\n")
    (out / "report.md").write_text("\n".join(parts))
    return out


# ── D16 step 2: weights, form, moderators, pressure classes ──


def chosen_by(st, rule: str) -> str:
    """How the published form was chosen: the rule, or the maintainer's choice over it (`response.study`'s
    `choice`, recorded in its notes; corn's `FORM_CHOICE`, Q14), with the rule it overrides."""
    choice = next((n for n in st.notes if n.startswith("Chosen by the maintainer")), None)
    return rule if choice is None else f"{choice} The rule it overrides: {rule}"


def study_blocks(
    st,
    form: dict,
    predictions: pd.DataFrame,
    economics: pd.DataFrame | None = None,
    economics_inputs: dict | None = None,
    calibration=None,
    plausibility: pd.DataFrame | None = None,
    realism=None,
) -> tuple[dict, dict]:
    """(fields for fit.json's `model`, fields for its top level) from a `response.Study`; `form` is the
    published form's description (module docstring: `model.form`); `calibration` the published fit's
    (`response.calibration`), `plausibility` its economics by class (`response.plausibility`), `realism` its
    realism check (`checks.realism`)."""
    from pipeline.fit import response

    mod = st.moderation
    model = {
        "form": {
            **form,
            "chosen_by": chosen_by(st, response.RULE),
            "comparison": st.forms,
            "calibrations": {k: c.as_dict() for k, c in st.calibrations.items()},
            "realism": {
                k: {
                    "passed": r.passed,
                    "violations": r.violations,
                    "beyond_data": r.beyond_data,
                    "max_kink": float(r.table["kink"].max()) if len(r.table) else None,
                }
                for k, r in st.realism.items()
            },
            "admissibility": response.ADMISSIBILITY,
            "notes": st.notes,
        },
        "calibration": None if calibration is None else calibration.as_dict(),
        "realism": None if realism is None else realism.as_dict(),
        "realism_spec": None if st.spec is None else st.spec.as_dict(),
        "precision": st.precision,
        "leverage": st.leverage,
        "weights": {
            "variance": "moderated",
            "scale": "unit",
            "method": "each trial unit's MSE / (the unit's mean yield)² moderated toward the crop's by its "
            "error df (empirical Bayes, Smyth 2004: s̃² = (d₀ s₀² + d s²) / (d₀ + d)); means-only units' df "
            "imputed as (n_check − 1) × rows in the unit (prepare.moderation); the delta method evaluated at "
            "the unit's mean yield, so a row's weight does not depend on its own treated and check means "
            "(prepare.benefit_sampling_cov, `scale='unit'`); "
            + (
                "the prior CV a smooth trend in the unit's non-treated severity (limma-trend: plot CV varies "
                "with disease pressure here, F test p = "
                f"{mod.trend.p:.3f})"
                if mod.trend is not None
                else "one prior CV for every disease pressure (no trend in the units' CV with severity)"
            ),
            "prior_cv": mod.cv,
            "prior_trend": mod.trend is not None,
            "prior_df": mod.d0 if np.isfinite(mod.d0) else None,
            "units": len(mod.units),
            "units_df_imputed": int(mod.units["df_imputed"].sum()),
            "comparison": st.weights,
        },
        "moderators": {
            "rule": response.MODERATOR_RULE,
            "tests": st.moderators,
            "adopted": []
            if st.moderators.empty
            else st.moderators.loc[st.moderators["adopted"], "moderator"].tolist(),
            "estimates": {k: v["estimates"] for k, v in st.moderator_detail.items()},
        },
    }
    classes = st.classes.as_dict()
    thin = response.THIN_CLASS
    for c in classes["classes"]:
        c["thin"] = c["trials"] < thin
    top = {
        "pressure_classes": {
            **classes,
            "thin_below": thin,
            "predictions": predictions,
            "predictions_note": "benefit (proportion) and its SE per program at the class's representative "
            "severity, from the published coefficients (θ as known); the chance to break even uses "
            "N(benefit, se² + field_sd²) (D8, D9). The API computes the same from the coefficients.",
            "economics": economics,
            "economics_inputs": economics_inputs or {},
            "plausibility": plausibility,
        }
    }
    return model, top


def calibration_text(cal, unit: str = "bu/A") -> str:
    """A `response.Calibration` as markdown: the rule, the class table, the finer bins, the verdict."""
    from pipeline.fit import response

    cols = ["class", "environments", "observed", "observed_median", "predicted", "gap", "se", "z", "limit",
            "observed_units", "predicted_units", "gap_units", "se_units", "check_yield", "gated", "fails"]  # fmt: skip
    c = cal.classes[cols].rename(
        columns={
            "observed_units": f"observed {unit}",
            "predicted_units": f"predicted {unit}",
            "gap_units": f"gap {unit}",
            "se_units": f"se {unit}",
        }
    )
    out = (
        f"Rule (`response.CALIBRATION_RULE`): {response.CALIBRATION_RULE}\n\n"
        + md_table(c, 3)
        + f"\nJoint χ² {cal.chi2:.2f} on {cal.df} df (p = {cal.p:.3f}). "
        + ("**Passed.**\n" if cal.passed else f"**Failed:** {'; '.join(cal.failures)}.\n")
    )
    if len(cal.fine):
        out += "\nFiner bins (reported, not gated):\n\n" + md_table(cal.fine[cols[:8]], 3)
    return out


def study_sections(
    st,
    crop_note: str = "",
    economics: pd.DataFrame | None = None,
    unit: str = "%",
    cal=None,
    plaus: pd.DataFrame | None = None,
    yield_unit: str = "bu/A",
    real=None,
) -> dict:
    """Report sections for a `response.Study`: weights, precision against disease pressure, the response
    form with its admissibility, its calibration and realism, leverage of the high-severity trials,
    moderators, pressure classes and the plausibility of the economics by class."""
    from pipeline.fit import checks, response

    mod = st.moderation
    w = st.weights
    s = {}
    s["Weights: moderated sampling variances"] = (
        "Each trial unit's error MSE (as a squared CV, MSE / the unit's mean yield²) is moderated toward the crop's by its "
        "error df (empirical Bayes, as limma: s̃² = (d₀ s₀² + d s²) / (d₀ + d); `prepare.moderation`). "
        f"Here s₀ = CV {mod.cv:.3f} and d₀ = "
        + (f"{mod.d0:.1f}" if np.isfinite(mod.d0) else "∞")
        + f" error df over {len(mod.units)} units ({int(mod.units['df_imputed'].sum())} means-only units, "
        "df imputed as (n_check − 1) × rows: a lower bound). A small d₀ says the units' true variances differ "
        "a lot, so each unit keeps most of its own MSE; it guards against a lucky small MSE on few df.\n\n"
        "The same (linear) form with V₀ from each unit's own MSE, the pooled CV for every unit, and the "
        "moderated MSE, the delta method evaluated at the unit's mean yield (published) or at each row's own "
        "treated and check means (the D16 step 2 choice); ML AIC and the leave-trial-out log score against "
        "`own`, and the calibration by pressure class (gap = observed − predicted mean benefit, each class's "
        "environments counted once; `response.CALIBRATION_RULE`):\n\n"
        + md_table(w)
        + "\n**Chosen: moderated, at the unit's mean yield.** At each row's own means the weight is a function "
        "of the estimate it weights: a check lowered by disease (or by chance) raises both the row's benefit "
        "and its variance (through C² and T / C), so the trials with the largest losses get the least weight, "
        "and the fit falls below the trials' benefits wherever disease is moderate or high (the calibration "
        "column). The likelihood (AIC, log score) prefers those weights precisely because they explain the "
        "large benefits as noise, so it cannot judge this choice; calibration can. Evaluated at the unit's "
        "mean yield, the weight is the same for every row of a unit and barely moved by any one treatment. "
        "The pooled CV (every trial the same CV) misdescribes the trials' real differences in noise and "
        "inflates the field SD.\n"
    )
    pr = st.precision
    if pr:
        eff = pd.DataFrame(
            [
                {"prior": k, "calibration p": v["calibration_p"], "field SD": v["field_sd"],
                 **{c["class"]: f"{100 * c['predicted']:.2f} ({100 * c['gap']:+.2f})" for c in v["classes"]}}
                for k, v in pr["effect"].items()
            ]
        )  # fmt: skip
        s["Precision and disease pressure"] = (
            "Does plot precision vary with disease pressure, and does the weighting tilt the response? Per "
            "pressure class: the units' own plot CV (√(MSE) / the unit's mean yield; median, and pooled by "
            "error df), the moderation's mean change of log CV² (positive: the prior raises the class's "
            "variances, lowering its weight), and the class's share of the environments against its share of "
            "the weight (GLS weights of a common mean with the chosen fit's marginal covariance, and with the "
            "sampling covariance alone).\n\n"
            + md_table(pr["classes"], 3)
            + f"\nThe units' CV against non-treated severity, a smooth trend (natural spline in log(1 + S), "
            f"`prepare.Trend`; F test against one CV p = {pr['trend_p']:.3f}; correlation of log CV with "
            f"log(1 + S) {pr['corr_log_cv_log_severity']:+.2f} over {pr['units_in_prior']} units):\n\n"
            + md_table(pr["trend"], 4)
            + f"\nRule: {pr['rule']}. **{'Adopted' if pr['trend_adopted'] else 'Not adopted'}** here. The "
            "chosen form fitted with each prior (class cells: predicted mean benefit, % (observed − predicted)):"
            "\n\n" + md_table(eff, 3)
        )
    if st.leverage is not None:
        s["Leverage of the high-severity trials"] = (
            "How much the trials with the most disease drive the chosen fit: their share of the rows and of "
            "the fixed effects' leverage (trace of the hat matrix over their rows), and the common curve "
            "(median θ, program deviations at 0) refitted without them. Severity's skew is not itself a "
            "problem for the regression; what matters is whether a few extreme trials set the curve.\n\n"
            + md_table(st.leverage, 4)
        )
    f = st.forms
    s["Response form"] = (
        "Forms compared on the same rows and V₀ (the meta-analytic model, program deviations on the form's "
        "terms, the design's random intercepts (D22), residual heterogeneity). `loto`: leave-trial-out log predictive density of "
        "each trial's benefits given the other trials (variance components fixed at the full fit; exact "
        "for the Gaussian model, `response.loto`); `_se`: paired SE over trials; `aic_ml`: ML AIC (+2 per "
        "parameter outside the design, the hinge's knot); `z2_mean`: mean squared standardised error of the "
        "trials' mean benefit (≈ 1 when calibrated).\n\n"
        + md_table(f.drop(columns=["reml"]), 4)
        + f"\nAdmissibility (`response.ADMISSIBILITY`): {response.ADMISSIBILITY}\n\nRealism "
        f"(`checks.REALISM_RULE`): {checks.REALISM_RULE}\n"
        + f"\nRule ({'response.RULE'}): {response.RULE}\n\n**Chosen: {st.chosen}.**\n"
        + "\nEach form's calibration by class (gap ± SE, percentage points of benefit):\n\n"
        + md_table(
            pd.DataFrame(
                [
                    {
                        "form": k,
                        **{
                            r["class"]: f"{100 * r['gap']:+.1f} ± {100 * r['se']:.1f}"
                            for _, r in c.classes.iterrows()
                        },
                        "p": c.p,
                        "passed": c.passed,
                    }
                    for k, c in st.calibrations.items()
                ]
            ),
            3,
        )
        + "".join(f"- {n}\n" for n in st.notes)
    )
    if cal is not None:
        s["Calibration of the published form"] = calibration_text(cal, yield_unit)
    if real is not None:
        t = real.table.groupby(["input", "context"]).agg(
            programs=("program", "size"), max_kink=("kink", "max"), min_benefit=("min", "min"),
            max_benefit=("max", "max"), min_se=("se_min", "min"),
        ).reset_index()  # fmt: skip
        s["Realism of the published form"] = (
            f"Rule (`checks.REALISM_RULE`): {checks.REALISM_RULE}\n\n"
            + md_table(t, 4)
            + (
                "\n**Passed.**\n"
                if real.passed
                else "\n**Violations:**\n\n" + "".join(f"- {v}\n" for v in real.violations)
            )
        )
    if plaus is not None:
        s["Plausibility at the default inputs"] = (
            "Per pressure class, at the default yield, price and costs: programs priced and expected to pay "
            "(net > 0), the predicted benefit (median over programs; min, max), in proportion and in "
            f"{yield_unit} at the default yield, the break-even benefit (median cost / revenue), against the "
            f"trials' observed mean benefit in the class (proportion; {yield_unit} at the default yield and in "
            "the trials at their own yields).\n\n" + md_table(plaus, 3)
        )
    m = st.moderators
    if not m.empty:
        s["Moderators and adjustments"] = (
            "Each term added to the chosen form, judged by its kind under the tiered rule (D35): an adjustment "
            "(served at its reference level) on its estimate (Wald p) and materiality; a moderator (partially "
            "pooled when categorical: an SD and BLUPs, not fixed shifts) on its gain at its level's arbiter "
            "(leave-trial-, site- or year-out, paired SE; `detectable_gain`: the gain the test finds 80% of "
            "the time) and materiality (`median_dnet`: the largest class's median over programs of mean "
            "|Δ net| in $/acre at the defaults; `flip_share`: cells where 'pays or not' flips); reported "
            "terms never adopted. Beside them: likelihood ratio, ΔAIC (rows) and ΔAICc (n = trials) by ML, "
            f"the field SD with it (without: {m.attrs.get('base_field_sd', float('nan')):.4f}) and the share "
            "of the heterogeneity it explains (negative: the estimate rose, noise). Rule: "
            + response.MODERATOR_RULE
            + "\n\n"
            + md_table(m, 3)
            + "\nEstimates (coefficient, SE):\n\n"
            + "".join(
                f"- **{k}**: "
                + "; ".join(f"{t} {a:+.4f} ({b:.4f})" for t, (a, b) in v["estimates"].items())
                + "\n"
                for k, v in st.moderator_detail.items()
            )
        )
    pw = response.power_table(st)
    if not pw.empty:
        s["Power: what the tests could detect"] = (
            "R7 (D35): beside every 'not adopted', the smallest effect each test would find 80% of the time at "
            "its 2-SE bar, (2 + 0.84) × SE (a moderator tried in several variants has a higher bar, so a "
            "larger detectable effect). An effect smaller than these is not ruled out by a test that did not "
            "pass: 'not adopted' means 'not detected', not 'absent'.\n\n" + md_table(pw, 4)
        )
    if crop_note:
        s["What the selection found"] = crop_note
    c = st.classes.as_dict()
    tbl = pd.DataFrame(c["classes"])
    s["Pressure classes"] = (
        "Proposed (Q6, provisional until the maintainer and the project lead settle names and cut points). "
        f"Representative severity: {c['basis']}. Under a form linear in severity the class prediction is the "
        "average of the predictions over the class's environments. The API's continuous severity uses the "
        f"same coefficients; a class is that severity at its representative value ({unit}).\n\n"
        + md_table(tbl, 3)
        + (
            "\nNet return ($/A) and the chance to break even per class at the inputs below (`economics` in "
            "fit.json):\n\n" + md_table(economics, 3)
            if economics is not None
            else ""
        )
    )
    return s


def class_table(econ: pd.DataFrame) -> pd.DataFrame:
    """Program × class: net $/A with the chance to break even in brackets, for the report."""
    e = econ.assign(cell=econ.apply(lambda r: f"{r['net']:+.2f} ({r['p_breakeven']:.2f})", axis=1))
    order = list(dict.fromkeys(econ["class"]))
    return e.pivot(index="program", columns="class", values="cell")[order].reset_index()


def insert_after(sections: dict, key: str, new: dict) -> dict:
    """`sections` with `new` inserted after `key` (at the end if absent)."""
    out = {}
    for k, v in sections.items():
        out[k] = v
        if k == key:
            out.update(new)
    for k, v in new.items():
        out.setdefault(k, v)
    return out
