"""A crop's fit as `pipeline/build/<crop>/fit.json` (the contract with the publishing step) and
`report.md` (for people: the maintainer, the original analyst).

fit.json:
- `crop`, `fitted` (date), `source` (the ingest's sha256 and the trial-data export's date and checksums);
- `model`: response, fixed and random terms, the program covariance structure, groupings, n, REML
  criterion, σ², group variances, `field_sd`, β with its covariance, G, convergence notes;
- `theta`: μ, its SE and τ of the log-scale pooling, notes;
- `programs`: per published program, its coefficients (β + u_p) and their covariance, θ and its SE
  (pooled and raw), the data behind it and observed input ranges, `publish` and `thin` (D14), and the
  ingest programs pooled into it;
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

from pipeline.fit.lmm import LmmFit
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
) -> dict:
    """`data` is `prepare.describe` output (index: published program). `model_extra`,
    `program_extra` (per program) and `extra` add crop-specific fields to `model`, each program and the
    top level (e.g. alternative fits, a second θ, the terms the app publishes)."""
    programs = []
    for p in fit.programs:
        th = theta.table.loc[p] if p in theta.table.index else None
        programs.append(
            {
                "name": p,
                "coefficients": fit.coefficients.loc[p].to_dict(),
                "covariance": fit.coefficient_cov[p].to_numpy(),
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
            "decisions": "PLAN.md D14",
            "notes": notes or [],
            "model": {
                "response": response,
                "fixed": fit.fixed,
                "random": fit.random,
                "program_covariance": cov,
                "groups": list(fit.group_var),
                "n": fit.n,
                "reml": fit.reml,
                "sigma2": fit.sigma2,
                "group_var": fit.group_var,
                "field_sd": fit.field_sd,
                "beta": fit.beta.to_dict(),
                "cov_beta": fit.cov_beta.to_numpy(),
                "G": fit.program_cov.to_numpy(),
                "converged": fit.converged,
                "notes": fit.notes,
                **(model_extra or {}),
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
