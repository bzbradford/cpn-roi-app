"""The ROI calculation: expected yield benefit, net benefit, its interval and the chance to break even.

Every crop's model predicts a proportional yield benefit (treated vs untreated) that is linear in its
coefficients: benefit = x · β, with x the form's terms at the inputs (`terms`; a term may be a smooth
transform of an input or level off, with its constants fixed in the fit) and β the program's coefficients with their full
covariance C. With normally distributed coefficients the benefit is normal
too, and every quantity has a closed form: no simulation (D9; legacy audit L2).

- The interval is for the expected benefit: coefficient uncertainty only, √(xᵀ C x) by the delta method
  (exact here, the model being linear), at `level` (L1).
- The chance to break even is the chance the yield benefit pays for the program in a field like the
  user's (D8, L3): N(x · β, xᵀ C x + field_sd²) above cost / revenue, the exact normal tail. Published
  parameters take β and C from the posterior of the hierarchical model and field_sd as the posterior root
  mean square of the field-level SD, so that variance is the posterior predictive variance (D16). Without
  a field SD (null) it covers coefficient uncertainty only, and `probability_basis` says so.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import NormalDist
from typing import Literal

from .params import Form, Program, Term, Transform

STANDARD_NORMAL = NormalDist()

ProbabilityBasis = Literal["field", "mean_response"]


@dataclass(frozen=True)
class Benefit:
    """A program's proportional yield benefit as a normal distribution."""

    mean: float
    se: float  # coefficient uncertainty only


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


def transform(t: Transform | None, v: float) -> float:
    """The term's transform g(v) (`params.Transform`), or v without one."""
    if t is None:
        return v
    if t.kind == "exp":
        return -math.expm1(-v / t.k)
    if t.kind == "hyperbolic":
        return v / (v + t.k)
    return t.k * math.log1p(v / t.k)


def term_value(term: Term, theta: Mapping[str, float], inputs: Mapping[str, float]) -> float:
    """One term of the form for a program (its θ) at the inputs (in the parameter files' units)."""
    if term.input is None:
        v = 1.0
    elif term.equals is not None:
        v = 1.0 if inputs[term.input] == term.equals else 0.0
    else:
        v = float(inputs[term.input])
    if term.control is not None:
        th = theta[term.control.theta]
        if term.transform is None:  # (1 − θ) · v, or (θ − 1) · v
            v *= (1 - th) if term.control.sign == "reduction" else (th - 1)
        else:
            averted = transform(term.transform, v) - transform(term.transform, th * v)
            v = averted if term.control.sign == "reduction" else -averted
    elif term.input is not None and term.equals is None:
        v = transform(term.transform, v)
    v *= term.scale
    if term.saturation is not None:
        v = term.saturation * math.tanh(v / term.saturation)
    return v


def terms(form: Form, theta: Mapping[str, float], inputs: Mapping[str, float]) -> list[float]:
    """x: the form's terms, in order."""
    return [term_value(t, theta, inputs) for t in form.terms]


def linear_benefit(
    coefficients: Sequence[float], covariance: Sequence[Sequence[float]], x: Sequence[float]
) -> Benefit:
    """x · β and its SE √(xᵀ C x)."""
    n = len(x)
    mean = sum(b * v for b, v in zip(coefficients, x, strict=True))
    var = sum(x[i] * covariance[i][j] * x[j] for i in range(n) for j in range(n))
    return Benefit(mean=mean, se=math.sqrt(max(var, 0.0)))


def benefit(form: Form, program: Program, inputs: Mapping[str, float]) -> Benefit:
    """A program's benefit at the inputs (parameter-file names and units)."""
    x = terms(form, program.theta, inputs)
    return linear_benefit(list(program.coefficients.values()), program.covariance, x)


def economics(
    b: Benefit,
    *,
    field_sd: float | None,
    crop_yield: float,
    price: float,
    total_cost: float,
    level: float = 0.95,
) -> Economics:
    """Dollars from a proportional benefit. `crop_yield` and `price` must be positive. `field_sd`: a new
    field's SD around the program's mean (None: not available, coefficient uncertainty only)."""
    if crop_yield <= 0 or price <= 0:
        raise ValueError("yield and price must be positive")
    if not 0 < level < 1:
        raise ValueError("level must be between 0 and 1")
    revenue = crop_yield * price  # $/acre of the untreated crop
    z = STANDARD_NORMAL.inv_cdf(0.5 + level / 2)
    low, high = b.mean - z * b.se, b.mean + z * b.se

    # P(revenue · (benefit + field deviation) > cost)
    sd = math.sqrt(b.se**2 + (field_sd or 0.0) ** 2)
    threshold = total_cost / revenue
    if sd > 0:
        # the upper tail by erfc, accurate when small (1 − Φ and Φ by erf both lose it below ~1e-8)
        prob = 0.5 * math.erfc((threshold - b.mean) / (sd * math.sqrt(2)))
    else:
        prob = 1.0 if b.mean > threshold else 0.0

    return Economics(
        yield_benefit=crop_yield * b.mean,
        yield_benefit_low=crop_yield * low,
        yield_benefit_high=crop_yield * high,
        net_benefit=revenue * b.mean - total_cost,
        net_benefit_low=revenue * low - total_cost,
        net_benefit_high=revenue * high - total_cost,
        breakeven_cost=revenue * b.mean,
        breakeven_probability=prob,
        probability_basis="mean_response" if field_sd is None else "field",
    )
