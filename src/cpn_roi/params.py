"""Parameter files: the published, versioned model parameters for each crop (`params/<crop>.json`).

The pipeline writes them; the API reads them. Each file carries its provenance, so every number the API
returns can be traced to a source and version.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# The repo's params/ in development; CPN_ROI_PARAMS_DIR where the package is installed (the API image)
PARAMS_DIR = Path(os.environ.get("CPN_ROI_PARAMS_DIR") or Path(__file__).resolve().parents[2] / "params")
CROPS = ("corn", "soybean", "alfalfa")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Provenance(Strict):
    source: str = Field(description="Where these parameters came from (repository, file, commit or survey).")
    data_years: str | None = Field(None, description="Trial years behind the model, when known.")
    cost_source: str | None = Field(None, description="Where the default product costs came from.")
    citation: str | None = None
    doi: str | None = None
    notes: list[str] = Field(default_factory=list, description="Caveats, with legacy-audit IDs (L#).")


class NumberInput(Strict):
    label: str
    unit: str
    default: float
    min: float
    max: float
    step: float
    description: str
    presets: dict[str, float] = Field(default_factory=dict, description="Named values offered in the UI.")

    @model_validator(mode="after")
    def _in_range(self) -> NumberInput:
        if not self.min <= self.default <= self.max:
            raise ValueError(f"default {self.default} outside [{self.min}, {self.max}]")
        for name, v in self.presets.items():
            if not self.min <= v <= self.max:
                raise ValueError(f"preset {name}={v} outside [{self.min}, {self.max}]")
        return self


class ProgramBase(Strict):
    id: int
    name: str
    rate: str = Field(description="Product rate per application, as labelled in the trials.")
    applications: int = Field(ge=0, description="Sprayer passes charged the per-application cost.")
    default_cost: float = Field(ge=0, description="Product cost, $/acre, for the whole program.")
    notes: list[str] = Field(default_factory=list)


class SeverityProgram(ProgramBase):
    """Proportional yield benefit = b0 + b1 · (1 − θ) · severity."""

    theta: float = Field(gt=0, description="Disease with this program as a proportion of disease untreated.")
    b0: float
    b1: float
    b0_se: float = Field(ge=0)
    b1_se: float = Field(ge=0)
    b0_b1_cov: float | None = Field(None, description="Covariance of b0 and b1; null when not published.")


class SeverityCrop(Strict):
    """Corn and soybean: benefit grows linearly with end-of-season disease severity."""

    crop: Literal["corn", "soybean"]
    model: Literal["severity_linear"]
    name: str
    version: str
    provenance: Provenance
    residual_sd: float | None = Field(
        None, description="Field-level residual SD of the proportional benefit; null when not available."
    )
    inputs: dict[Literal["yield", "price", "severity", "application_cost"], NumberInput]
    programs: list[SeverityProgram]


ALFALFA_TERMS = ("intercept", "duration_40", "defoliation", "rfq")


class AlfalfaProgram(ProgramBase):
    """Proportional yield benefit = β · [1, d40, (1 − θ_defol) · defoliation, (θ_rfq − 1) · RFQ] + residual."""

    coefficients: dict[Literal["intercept", "duration_40", "defoliation", "rfq"], float]
    covariance: list[list[float]] = Field(
        description="Coefficient covariance, rows/columns in ALFALFA_TERMS order."
    )
    defoliation_theta: float = Field(gt=0)
    rfq_theta: float = Field(gt=0)
    residual_mean: float
    residual_sd: float = Field(ge=0)

    @model_validator(mode="after")
    def _check_covariance(self) -> AlfalfaProgram:
        if set(self.coefficients) != set(ALFALFA_TERMS):
            raise ValueError(f"coefficients must be exactly {ALFALFA_TERMS}")
        cov = self.covariance
        n = len(ALFALFA_TERMS)
        if len(cov) != n or any(len(r) != n for r in cov):
            raise ValueError(f"covariance must be {n}x{n}")
        for i in range(n):
            for j in range(i):
                if abs(cov[i][j] - cov[j][i]) > 1e-12 * max(1.0, abs(cov[i][j])):
                    raise ValueError(f"covariance not symmetric at ({i}, {j})")
        if not _is_positive_semidefinite(cov):
            raise ValueError("covariance is not positive semi-definite")
        return self


class AlfalfaCrop(Strict):
    crop: Literal["alfalfa"]
    model: Literal["alfalfa_meta"]
    name: str
    version: str
    provenance: Provenance
    terms: tuple[str, ...] = ALFALFA_TERMS
    inputs: dict[
        Literal["yield", "price", "rfq", "defoliation", "cutting_interval", "application_cost"], NumberInput
    ]
    programs: list[AlfalfaProgram]


CropParams = Annotated[SeverityCrop | AlfalfaCrop, Field(discriminator="model")]


class _Wrapper(BaseModel):
    params: CropParams


def parse_params(data: dict) -> SeverityCrop | AlfalfaCrop:
    return _Wrapper(params=data).params


@cache
def load_params(crop: str, params_dir: Path = PARAMS_DIR) -> SeverityCrop | AlfalfaCrop:
    if crop not in CROPS:
        raise KeyError(f"unknown crop {crop!r}; expected one of {CROPS}")
    params = _Wrapper.model_validate_json(f'{{"params": {(params_dir / f"{crop}.json").read_text()}}}').params
    if params.crop != crop:
        raise ValueError(f"{crop}.json declares crop {params.crop!r}")
    ids = [p.id for p in params.programs]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{crop}.json has duplicate program ids")
    return params


def _is_positive_semidefinite(m: list[list[float]], tol: float = 1e-12) -> bool:
    """Cholesky with a tolerance: True when every pivot is ≥ −tol (scaled to the diagonal)."""
    n = len(m)
    scale = max(abs(m[i][i]) for i in range(n)) or 1.0
    low = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = m[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            if i == j:
                if s < -tol * scale:
                    return False
                low[i][i] = max(s, 0.0) ** 0.5
            else:
                low[i][j] = s / low[j][j] if low[j][j] > 0 else 0.0
    return True
