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
  - crop-specific fields (`model_extra`).
- `theta`: μ, its SE and τ of the log-scale pooling, notes;
- `programs`: per published program, its `coefficients` (β + u_p, named by `fixed`) and their full
  prediction-error `covariance` (rows and columns in `fixed` order: it carries the b0–b1 covariance),
  `coefficient_se`, θ and its SE (pooled and raw), the data behind it and observed input ranges,
  `publish` and `thin` (D14), and the ingest programs pooled into it (`members`);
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
            "decisions": "PLAN.md D14, D15, D16",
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
    if d14 is not None:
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
    (out / "fit.json").write_text(json.dumps(fit_json, indent=1, allow_nan=False) + "\n")
    parts = [f"# {crop.capitalize()} fit, {fit_json['fitted']}\n"]
    for title, body in sections.items():
        parts.append(f"## {title}\n")
        parts.append(md_table(body) if isinstance(body, pd.DataFrame) else body.rstrip() + "\n")
    (out / "report.md").write_text("\n".join(parts))
    return out
