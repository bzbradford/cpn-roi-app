"""The ROI calculation: expected yield benefit, net benefit, its interval and the chance to break even.

Every crop's model predicts a proportional yield benefit (treated vs non-treated) that is linear in its
coefficients: benefit = x · β, with x the form's terms at the inputs (`terms`; a term may be a smooth
transform of an input or level off, with its constants fixed in the fit) and β the program's coefficients with their full
covariance C. With normally distributed coefficients the benefit is normal
too, and every quantity has a closed form: no simulation (D9; legacy audit L2).

- The interval is for the expected benefit, at `level` (L1), with an inner one at `inner_level` (80%, the
  darker band of the app's two): its SE is √(xᵀ C x + Σ_k d_k² Var(θ_k)) by the
  delta method, where d_k = (∂x/∂θ_k) · β + x · g_k is the change of the benefit with the program's own
  disease control θ_k (through the covariate, (1 − θ) · S or with a transform g(S) − g(θS), and through
  the coefficients' gradient g_k, which
  the fit publishes) and C already carries the other programs' θ (D21). θ is taken as independent of the
  yield data given it.
- The chance to break even is the chance the yield benefit pays for the program in a field like the
  user's (D8, L3): N(mean, SE² + F²) above cost / revenue, the exact normal tail, with F² the field
  variance: σ(S)², the field SD at the non-treated severity (`params.FieldSd`: it grows with disease, D21),
  plus Σ_t v_t x_t² over the terms with random slopes over sites and years (`Term.field_variance` v_t, D30, D46: a new
  field's coefficient on the term departs from the program's by N(0, v_t), x_t the term at the inputs for
  that program, so for corn's disease term it depends on the program's θ and the severity; `field_sd_at`).
  Published parameters take β and C from the posterior of the hierarchical model and the variances as
  posterior means, so the total is the posterior predictive variance (D16). Without a field SD (null) it
  covers the estimate's uncertainty only, and `probability_basis` says so.
- A pressure class stands for its trials' severities (D21): its expected benefit is the mean of the
  predictions over them (x̄ · β, with x̄ the mean design), and its chance to break even the mean of their
  normal tails (exact: given the severity, the benefit is normal). `class_benefit`.
- **On the log scale** (`Form.scale` "log", D35): x · β is the log response ratio η = ln(1 + benefit), with
  the same SE s and field SD F on that scale. The expected benefit is the lognormal mean,
  e^{η + (s² + F²)/2} − 1, over the coefficients' uncertainty and a new field (for a class, the mean over its
  nodes); its interval is that of the field-averaged benefit e^{η + F²/2} − 1 as η ranges over its interval,
  i.e. the point times e^{±z s − s²/2}; the chance to break even is P(η + e > ln(1 + c)), e ~ N(0, s² + F²),
  exact. `Benefit.mean` and `.se` stay on the model's scale; `economics` converts.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import NormalDist
from typing import Literal

from .params import FieldSd, Form, Program, Term, Transform

STANDARD_NORMAL = NormalDist()

ProbabilityBasis = Literal["field", "mean_response"]


@dataclass(frozen=True)
class Benefit:
    """A program's proportional yield benefit: its expected value with the SE of that estimate
    (coefficients and θ), and a new field's SD around it; for a class, the same per severity (`nodes`), the
    chance to break even averaging over them."""

    mean: float
    se: float  # the expected benefit's uncertainty: coefficients and θ
    field_sd: float | None = None  # a new field's SD around the mean (None: not available)
    nodes: tuple[Benefit, ...] = ()  # a pressure class: one per trial severity in it
    scale: str = "proportion"  # `Form.scale`: mean, se and field_sd are on this scale


@dataclass(frozen=True)
class Economics:
    yield_benefit: float  # crop units per acre
    yield_benefit_low: float
    yield_benefit_high: float
    net_benefit: float  # $/acre
    net_benefit_low: float
    net_benefit_high: float
    # the same interval at `inner_level` (80% by default): the darker band inside the outer one
    net_benefit_inner_low: float
    net_benefit_inner_high: float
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


def transform_slope(t: Transform | None, v: float) -> float:
    """g'(v), the derivative of the term's transform (1 without one)."""
    if t is None:
        return 1.0
    if t.kind == "exp":
        return math.exp(-v / t.k) / t.k
    if t.kind == "hyperbolic":
        return t.k / (v + t.k) ** 2
    return 1.0 / (1.0 + v / t.k)


def term_derivative(term: Term, theta: Mapping[str, float], inputs: Mapping[str, float], key: str) -> float:
    """∂ term / ∂ θ_key: 0 unless the term's control is that θ."""
    if term.control is None or term.control.theta != key or term.input is None or term.equals is not None:
        return 0.0
    v = float(inputs[term.input])
    th = theta[term.control.theta]
    # reduction: g(v) − g(θv), its derivative −v g'(θv); increase: the negative
    d = -v * transform_slope(term.transform, th * v)
    if term.control.sign == "increase":
        d = -d
    d *= term.scale
    if term.saturation is not None:
        u = term_value(term.model_copy(update={"saturation": None}), theta, inputs)
        d *= 1.0 / math.cosh(u / term.saturation) ** 2
    return d


def terms(form: Form, theta: Mapping[str, float], inputs: Mapping[str, float]) -> list[float]:
    """x: the form's terms, in order."""
    return [term_value(t, theta, inputs) for t in form.terms]


def theta_slopes(
    form: Form, program: Program, inputs: Mapping[str, float], beta: Sequence[float], x: Sequence[float]
) -> dict[str, float]:
    """Per measure k with an SE, d_k = (∂x/∂θ_k) · β + x · g_k: how the expected benefit moves with the
    program's own θ_k."""
    out = {}
    for k in program.theta_se:
        dx = [term_derivative(t, program.theta, inputs, k) for t in form.terms]
        g = program.theta_gradient.get(k, [0.0] * len(x))
        out[k] = sum(a * b for a, b in zip(dx, beta, strict=True)) + sum(
            a * b for a, b in zip(x, g, strict=True)
        )
    return out


def linear_benefit(
    coefficients: Sequence[float], covariance: Sequence[Sequence[float]], x: Sequence[float]
) -> Benefit:
    """x · β and its SE √(xᵀ C x)."""
    n = len(x)
    mean = sum(b * v for b, v in zip(coefficients, x, strict=True))
    var = sum(x[i] * covariance[i][j] * x[j] for i in range(n) for j in range(n))
    return Benefit(mean=mean, se=math.sqrt(max(var, 0.0)))


def field_sd_at(
    form: Form,
    program: Program,
    inputs: Mapping[str, float],
    sd: FieldSd | None,
    x: Sequence[float] | None = None,
) -> float | None:
    """A new field's SD around the program's mean at the inputs: √(σ(S)² + Σ_t v_t x_t²), the crop's field
    SD at the severity and each random slope's variance v_t times its term's square (x: the terms, if
    already computed). None without a field SD (the random slopes alone are not a field basis)."""
    if sd is None:
        return None
    if x is None:
        x = terms(form, program.theta, inputs)
    var = sd.at(float(inputs[sd.input])) ** 2 + sum(
        (t.field_variance or 0.0) * v * v for t, v in zip(form.terms, x, strict=True)
    )
    return math.sqrt(var)


def benefit(
    form: Form, program: Program, inputs: Mapping[str, float], field_sd: FieldSd | None = None
) -> Benefit:
    """A program's benefit at the inputs (parameter-file names and units): its mean, the SE with θ's
    uncertainty, and (`field_sd` given) a new field's SD at the inputs (`field_sd_at`: the crop's at the
    severity with the program's random slopes)."""
    beta = list(program.coefficients.values())
    x = terms(form, program.theta, inputs)
    b = linear_benefit(beta, program.covariance, x)
    d = theta_slopes(form, program, inputs, beta, x)
    var = b.se**2 + sum(d[k] ** 2 * program.theta_se[k] ** 2 for k in d)
    fsd = field_sd_at(form, program, inputs, field_sd, x)
    return Benefit(mean=b.mean, se=math.sqrt(max(var, 0.0)), field_sd=fsd, scale=form.scale)


def class_benefit(
    form: Form,
    program: Program,
    inputs: Mapping[str, float],
    severity_input: str,
    severities: Sequence[float],
    field_sd: FieldSd | None = None,
) -> Benefit:
    """A program's benefit over a pressure class: the mean over the class's trial severities (each once) of
    the predictions, its SE from the mean design (coefficients and θ), and each severity's prediction as a
    node for the chance to break even; its field SD is the root mean square of the nodes'."""
    if not severities:
        raise ValueError("a class needs its severities")
    beta = list(program.coefficients.values())
    n = len(beta)
    nodes, xbar, dbar = [], [0.0] * n, dict.fromkeys(program.theta_se, 0.0)
    for s in severities:
        at = {**inputs, severity_input: float(s)}
        x = terms(form, program.theta, at)
        nodes.append(benefit(form, program, at, field_sd))
        xbar = [a + b / len(severities) for a, b in zip(xbar, x, strict=True)]
        for k, v in theta_slopes(form, program, at, beta, x).items():
            dbar[k] += v / len(severities)
    b = linear_benefit(beta, program.covariance, xbar)
    var = b.se**2 + sum(dbar[k] ** 2 * program.theta_se[k] ** 2 for k in dbar)
    fsd = (
        math.sqrt(sum(nd.field_sd**2 for nd in nodes) / len(nodes))  # type: ignore[operator]
        if field_sd is not None
        else None
    )
    return Benefit(
        mean=b.mean, se=math.sqrt(max(var, 0.0)), field_sd=fsd, nodes=tuple(nodes), scale=form.scale
    )


def _tail(threshold: float, mean: float, sd: float) -> float:
    if sd > 0:
        # the upper tail by erfc, accurate when small (1 − Φ and Φ by erf both lose it below ~1e-8)
        return 0.5 * math.erfc((threshold - mean) / (sd * math.sqrt(2)))
    return 1.0 if mean > threshold else 0.0


def expected_benefit(b: Benefit, field_sd: float | None = None) -> float:
    """The expected proportional benefit: `b.mean` on the proportion scale; on the log scale the lognormal
    mean over the coefficients and a new field, e^{η + (s² + F²)/2} − 1 (a class: the mean over its nodes;
    F from each node, else `field_sd`, else 0)."""
    if b.scale != "log":
        return b.mean
    nodes = b.nodes or (b,)
    tot = 0.0
    for nd in nodes:
        f = nd.field_sd if nd.field_sd is not None else (field_sd or 0.0)
        tot += math.exp(nd.mean + (nd.se**2 + f**2) / 2)
    return tot / len(nodes) - 1.0


def economics(
    b: Benefit,
    *,
    crop_yield: float,
    price: float,
    total_cost: float,
    level: float = 0.95,
    field_sd: float | None = None,
    inner_level: float = 0.80,
) -> Economics:
    """Dollars from a proportional benefit. `crop_yield` and `price` must be positive. A new field's SD
    around the mean is the benefit's own (`Benefit.field_sd`, per node for a class), else `field_sd` (None:
    not available, the estimate's uncertainty only)."""
    if crop_yield <= 0 or price <= 0:
        raise ValueError("yield and price must be positive")
    if not 0 < level < 1 or not 0 < inner_level < 1:
        raise ValueError("level and inner_level must be between 0 and 1")
    revenue = crop_yield * price  # $/acre of the non-treated crop
    z = STANDARD_NORMAL.inv_cdf(0.5 + level / 2)
    zi = STANDARD_NORMAL.inv_cdf(0.5 + inner_level / 2)
    mean = expected_benefit(b, field_sd)
    if b.scale == "log":  # the field-averaged benefit's interval as η ranges over its own

        def bound(zz: float) -> float:
            return (1.0 + mean) * math.exp(zz * b.se - b.se**2 / 2) - 1.0

    else:

        def bound(zz: float) -> float:
            return b.mean + zz * b.se

    low, high = bound(-z), bound(z)

    # P(revenue · (benefit + field deviation) > cost); for a class, averaged over its severities
    threshold = total_cost / revenue
    nodes = b.nodes or (b,)
    fields = [nd.field_sd if nd.field_sd is not None else field_sd for nd in nodes]
    if b.scale == "log":  # P(ln(1 + B) > ln(1 + c)); a cost of the whole crop or more is never repaid
        thr = math.log1p(threshold) if threshold > -1 else -math.inf
    else:
        thr = threshold
    prob = sum(
        _tail(thr, nd.mean, math.sqrt(nd.se**2 + (f or 0.0) ** 2))
        for nd, f in zip(nodes, fields, strict=True)
    ) / len(nodes)

    return Economics(
        yield_benefit=crop_yield * mean,
        yield_benefit_low=crop_yield * low,
        yield_benefit_high=crop_yield * high,
        net_benefit=revenue * mean - total_cost,
        net_benefit_low=revenue * low - total_cost,
        net_benefit_high=revenue * high - total_cost,
        net_benefit_inner_low=revenue * bound(-zi) - total_cost,
        net_benefit_inner_high=revenue * bound(zi) - total_cost,
        breakeven_cost=revenue * mean,
        breakeven_probability=prob,
        probability_basis="mean_response" if any(f is None for f in fields) else "field",
    )
