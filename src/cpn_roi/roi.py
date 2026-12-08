"""The ROI calculation: expected yield benefit, net benefit, its interval and breakeven probability.

Every model here predicts a proportional yield benefit (treated vs untreated) that is linear in its
coefficients, so with normally distributed coefficient estimates the benefit is normal too, and every
quantity has a closed form: no simulation (legacy audit L2).

- The interval is a confidence interval for the expected benefit: coefficient uncertainty only, by the
  delta method (exact here, the model being linear), at `level` (L1).
- The breakeven probability is the chance the yield benefit pays for the program in a field like the
  user's: coefficient uncertainty plus the field-level residual variance where the parameters have one
  (L3; current interpretation, 2026-12-08). Without a residual SD it covers coefficient uncertainty only, and
  `probability_basis` says so.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist
from typing import Literal

from .params import AlfalfaProgram, SeverityProgram

STANDARD_NORMAL = NormalDist()

ProbabilityBasis = Literal["field", "mean_response"]


@dataclass(frozen=True)
class Benefit:
    """A program's proportional yield benefit as a normal distribution."""

    mean: float
    se: float  # coefficient uncertainty only
    residual_mean: float = 0.0
    residual_sd: float | None = None  # field-to-field variation; None when unknown


@dataclass(frozen=True)
class Economics:
    yield_benefit: float  # crop units per acre
    yield_benefit_low: float
    yield_benefit_high: float
    net_benefit: float  # $/acre
    net_benefit_low: float
    net_benefit_high: float
    breakeven_cost: float  # the total cost at which the expected net benefit is zero
    breakeven_probability: float
    probability_basis: ProbabilityBasis


def severity_benefit(p: SeverityProgram, severity: float, residual_sd: float | None) -> Benefit:
    """Corn and soybean. `severity` is a proportion (0.05 = 5%)."""
    x = (1 - p.theta) * severity
    cov = p.b0_b1_cov or 0.0  # unpublished covariance taken as 0 (L1); the parameter file notes it
    var = p.b0_se**2 + x**2 * p.b1_se**2 + 2 * x * cov
    return Benefit(mean=p.b0 + p.b1 * x, se=math.sqrt(max(var, 0.0)), residual_sd=residual_sd)


def alfalfa_gradient(p: AlfalfaProgram, *, rfq: float, defoliation: float, duration_40: bool) -> list[float]:
    """The model's terms for these inputs, in ALFALFA_TERMS order. Defoliation in percent, RFQ as the index."""
    return [
        1.0,
        1.0 if duration_40 else 0.0,
        (1 - p.defoliation_theta) * defoliation,
        (p.rfq_theta - 1) * rfq,
    ]


def alfalfa_benefit(p: AlfalfaProgram, *, rfq: float, defoliation: float, duration_40: bool) -> Benefit:
    g = alfalfa_gradient(p, rfq=rfq, defoliation=defoliation, duration_40=duration_40)
    c = p.coefficients
    beta = [c["intercept"], c["duration_40"], c["defoliation"], c["rfq"]]
    mean = sum(b * x for b, x in zip(beta, g, strict=True))
    var = sum(g[i] * p.covariance[i][j] * g[j] for i in range(4) for j in range(4))
    return Benefit(
        mean=mean,
        se=math.sqrt(max(var, 0.0)),
        residual_mean=p.residual_mean,
        residual_sd=p.residual_sd,
    )


def economics(
    b: Benefit, *, crop_yield: float, price: float, total_cost: float, level: float = 0.95
) -> Economics:
    """Dollars from a proportional benefit. `crop_yield` and `price` must be positive."""
    if crop_yield <= 0 or price <= 0:
        raise ValueError("yield and price must be positive")
    if not 0 < level < 1:
        raise ValueError("level must be between 0 and 1")
    revenue = crop_yield * price  # $/acre of the untreated crop
    z = STANDARD_NORMAL.inv_cdf(0.5 + level / 2)
    low, high = b.mean - z * b.se, b.mean + z * b.se

    # P(revenue · (benefit + residual) > cost)
    mean = b.mean + b.residual_mean
    sd = math.sqrt(b.se**2 + (b.residual_sd or 0.0) ** 2)
    threshold = total_cost / revenue
    if sd > 0:
        prob = 1 - STANDARD_NORMAL.cdf((threshold - mean) / sd)
    else:
        prob = 1.0 if mean > threshold else 0.0

    return Economics(
        yield_benefit=crop_yield * b.mean,
        yield_benefit_low=crop_yield * low,
        yield_benefit_high=crop_yield * high,
        net_benefit=revenue * b.mean - total_cost,
        net_benefit_low=revenue * low - total_cost,
        net_benefit_high=revenue * high - total_cost,
        breakeven_cost=revenue * b.mean,
        breakeven_probability=prob,
        probability_basis="mean_response" if b.residual_sd is None else "field",
    )
