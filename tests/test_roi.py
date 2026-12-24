from __future__ import annotations

import math
import random
from statistics import NormalDist

import pytest
from pydantic import ValidationError

from cpn_roi.params import FieldSd, Form, Program, Term
from cpn_roi.roi import (
    Benefit,
    benefit,
    class_benefit,
    economics,
    field_sd_at,
    linear_benefit,
    term_value,
    terms,
)

LINEAR = Form(
    name="linear_disease_diff",
    expression="b0 + b1 · (1 − θ) · S / 100",
    terms=[
        Term(name="intercept", description="1"),
        Term(
            name="disease_diff",
            description="(1 − θ) S / 100",
            input="severity",
            scale=0.01,
            control={"theta": "severity", "sign": "reduction"},
        ),
    ],
)
ALFALFA = Form(
    name="alfalfa_linear",
    expression="…",
    terms=[
        Term(name="intercept", description="1"),
        Term(name="duration_40", description="[40 days]", input="cutting_interval", equals=40),
        Term(
            name="defoliation",
            description="(1 − θ) defoliation",
            input="defoliation",
            control={"theta": "defoliation", "sign": "reduction"},
        ),
        Term(
            name="rfq", description="(θ − 1) RFQ", input="rfq", control={"theta": "rfq", "sign": "increase"}
        ),
    ],
)


def test_terms_of_the_linear_form() -> None:
    assert terms(LINEAR, {"severity": 0.6}, {"severity": 5}) == pytest.approx([1.0, 0.4 * 0.05])


def test_terms_of_the_alfalfa_form() -> None:
    theta = {"defoliation": 0.7, "rfq": 1.02}
    x = terms(ALFALFA, theta, {"cutting_interval": 40, "defoliation": 10, "rfq": 150})
    assert x == pytest.approx([1.0, 1.0, 3.0, 3.0])
    assert terms(ALFALFA, theta, {"cutting_interval": 30, "defoliation": 0, "rfq": 150})[1:3] == [0.0, 0.0]


def test_transformed_and_saturating_terms() -> None:
    import math

    level = Term(
        name="severity_level",
        description="1 − exp(−S / 5)",
        input="severity",
        transform={"kind": "exp", "k": 5},
    )
    hyp = Term(
        name="h", description="S / (S + 5)", input="severity", transform={"kind": "hyperbolic", "k": 5}
    )
    sat = Term(
        name="disease_diff",
        description="0.3 · tanh((1 − θ) S / 100 / 0.3)",
        input="severity",
        scale=0.01,
        control={"theta": "severity", "sign": "reduction"},
        saturation=0.3,
    )
    averted = Term(
        name="disease_diff",
        description="k · [log(1 + S / k) − log(1 + θ S / k)] / 100",
        input="severity",
        transform={"kind": "log", "k": 20},
        scale=0.01,
        control={"theta": "severity", "sign": "reduction"},
    )
    theta = {"severity": 0.5}
    assert term_value(level, theta, {"severity": 0}) == 0.0
    assert term_value(level, theta, {"severity": 5}) == pytest.approx(1 - math.exp(-1))
    assert term_value(level, theta, {"severity": 500}) == pytest.approx(1.0)
    assert term_value(hyp, theta, {"severity": 5}) == pytest.approx(0.5)
    assert term_value(sat, theta, {"severity": 40}) == pytest.approx(0.3 * math.tanh(0.2 / 0.3))
    assert term_value(sat, theta, {"severity": 0.1}) == pytest.approx(0.0005, rel=1e-6)  # linear near 0
    # the disease averted on a log scale: (1 − θ) · S near 0, rising ever more slowly, bounded by k log(1/θ)
    assert term_value(averted, theta, {"severity": 0.01}) == pytest.approx(0.5 * 0.01 / 100, rel=1e-3)
    a = [term_value(averted, theta, {"severity": s}) for s in (10, 20, 40, 1e6)]
    assert a == sorted(a) and a[-1] < 20 * math.log(2) / 100
    assert a[1] == pytest.approx(20 * (math.log(2) - math.log(1.5)) / 100)
    with pytest.raises(ValueError, match="transform"):
        Term(name="x", description="x", transform={"kind": "log", "k": 5})
    with pytest.raises(ValueError):
        Term(name="x", description="x", input="severity", transform={"kind": "log", "k": 0})


def test_term_needs_its_theta() -> None:
    with pytest.raises(KeyError):
        term_value(LINEAR.terms[1], {}, {"severity": 5})


def test_linear_benefit_uses_the_full_covariance() -> None:
    x = [1.0, 0.02]
    cov = [[1e-4, -5e-4], [-5e-4, 6.4e-3]]
    b = linear_benefit([0.03, 0.3], cov, x)
    assert b.mean == pytest.approx(0.03 + 0.3 * 0.02)
    assert b.se == pytest.approx((1e-4 + 0.02**2 * 6.4e-3 - 2 * 0.02 * 5e-4) ** 0.5)


def test_benefit_of_a_program() -> None:
    p = Program(
        id=1,
        name="P",
        rate="1 fl oz",
        applications=1,
        parts=[{"product": "adastrio", "rate": 1, "uses": 1}],
        theta={"severity": 0.6},
        coefficients={"intercept": 0.0, "disease_diff": 1.0},
        covariance=[[0.0, 0.0], [0.0, 0.01]],
        data={"trials": 5, "rows": 5, "years": 2, "thin": True},
    )
    b = benefit(LINEAR, p, {"severity": 30})
    assert b.mean == pytest.approx(0.12)
    assert b.se == pytest.approx(0.012)


def test_interval_is_the_stated_level() -> None:
    b = Benefit(mean=0.05, se=0.01)
    e = economics(b, field_sd=0.03, crop_yield=200, price=5, total_cost=20, level=0.95)
    z = NormalDist().inv_cdf(0.975)
    assert e.yield_benefit_low == pytest.approx(200 * (0.05 - z * 0.01))
    assert e.net_benefit_high == pytest.approx(1000 * (0.05 + z * 0.01) - 20)
    narrow = economics(b, field_sd=0.03, crop_yield=200, price=5, total_cost=20, level=0.5)
    assert narrow.yield_benefit_low > e.yield_benefit_low
    # the inner interval (80% by default) sits inside the outer one, at its own level
    zi = NormalDist().inv_cdf(0.9)
    assert e.net_benefit_inner_low == pytest.approx(1000 * (0.05 - zi * 0.01) - 20)
    assert e.net_benefit_inner_high == pytest.approx(1000 * (0.05 + zi * 0.01) - 20)
    assert (
        e.net_benefit_low
        < e.net_benefit_inner_low
        < e.net_benefit
        < e.net_benefit_inner_high
        < e.net_benefit_high
    )
    half = economics(b, field_sd=0.03, crop_yield=200, price=5, total_cost=20, inner_level=0.5)
    assert half.net_benefit_inner_high == pytest.approx(
        1000 * (0.05 + NormalDist().inv_cdf(0.75) * 0.01) - 20
    )


def test_breakeven_probability_matches_simulation() -> None:
    """The closed form against a seeded simulation of the same quantity."""
    b = Benefit(mean=0.03, se=0.012)
    e = economics(b, field_sd=0.05, crop_yield=1.2, price=180, total_cost=8)
    rng = random.Random(1)
    n = 200_000
    hits = sum(1.2 * 180 * (rng.gauss(0.03, 0.012) + rng.gauss(0, 0.05)) > 8 for _ in range(n))
    assert e.breakeven_probability == pytest.approx(hits / n, abs=0.005)
    assert e.probability_basis == "field"


def test_small_chances_keep_their_precision() -> None:
    e = economics(Benefit(mean=0.0, se=0.0), field_sd=0.02, crop_yield=100, price=5, total_cost=50)  # z = 5
    assert e.breakeven_probability == pytest.approx(2.866515718791939e-07, rel=1e-12)
    far = economics(
        Benefit(mean=0.0, se=0.0), field_sd=0.01, crop_yield=100, price=5, total_cost=50
    )  # z = 10
    assert far.breakeven_probability == pytest.approx(7.619853024160527e-24, rel=1e-9)


def test_probability_at_breakeven_cost_is_one_half() -> None:
    b = Benefit(mean=0.04, se=0.01)
    e = economics(b, field_sd=None, crop_yield=180, price=5, total_cost=0)
    at = economics(b, field_sd=None, crop_yield=180, price=5, total_cost=e.breakeven_cost)
    assert at.net_benefit == pytest.approx(0)
    assert at.breakeven_probability == pytest.approx(0.5)
    assert at.probability_basis == "mean_response"


def test_no_uncertainty_gives_certain_answer() -> None:
    b = Benefit(mean=0.04, se=0.0)
    assert economics(b, field_sd=None, crop_yield=100, price=5, total_cost=19).breakeven_probability == 1.0
    assert economics(b, field_sd=None, crop_yield=100, price=5, total_cost=21).breakeven_probability == 0.0


@pytest.mark.parametrize(("crop_yield", "price"), [(0, 5), (100, 0), (-1, 5)])
def test_rejects_nonpositive_revenue(crop_yield: float, price: float) -> None:
    with pytest.raises(ValueError, match="positive"):
        economics(
            Benefit(mean=0.04, se=0.01), field_sd=None, crop_yield=crop_yield, price=price, total_cost=10
        )


def test_theta_uncertainty_enters_by_the_delta_method():
    """D21: the benefit's SE adds (∂x/∂θ · β + x · g)² Var(θ) to xᵀCx; ∂x/∂θ matches a finite difference."""
    from cpn_roi.params import load_params
    from cpn_roi.roi import linear_benefit, term_derivative, term_value, terms

    for crop in ("corn", "soybean", "alfalfa"):
        params = load_params(crop)
        p = params.programs[0]
        inputs = {k: v.default for k, v in params.inputs.items()}
        beta = list(p.coefficients.values())
        x = terms(params.form, p.theta, inputs)
        var = linear_benefit(beta, p.covariance, x).se ** 2
        for k, se in p.theta_se.items():
            h = 1e-6
            for t in params.form.terms:
                up = term_value(t, {**p.theta, k: p.theta[k] + h}, inputs)
                dn = term_value(t, {**p.theta, k: p.theta[k] - h}, inputs)
                assert term_derivative(t, p.theta, inputs, k) == pytest.approx((up - dn) / (2 * h), abs=1e-6)
            dx = [term_derivative(t, p.theta, inputs, k) for t in params.form.terms]
            d = sum(a * b for a, b in zip(dx, beta, strict=True)) + sum(
                a * b for a, b in zip(x, p.theta_gradient[k], strict=True)
            )
            var += d**2 * se**2
        b = benefit(params.form, p, inputs, params.field_sd)
        assert b.se == pytest.approx(var**0.5)
        slopes = sum((t.field_variance or 0) * v * v for t, v in zip(params.form.terms, x, strict=True))
        assert b.field_sd == pytest.approx(
            (params.field_sd.at(inputs[params.field_sd.input]) ** 2 + slopes) ** 0.5
        )


# A random slope over sites on the disease term (D30): a new field's coefficient departs from the program's by
# N(0, v), adding v · x² to the field variance at the term's value x for that program


SD = FieldSd(input="severity", k=1.0, log_variance=[math.log(0.01**2), 0.5, 0.0])  # σ(S)² = 1e-4 (1 + S)^0.5
SLOPED = LINEAR.model_copy(
    update={"terms": [LINEAR.terms[0], LINEAR.terms[1].model_copy(update={"field_variance": 0.04})]}
)
PROGRAM = Program(
    id=1,
    name="P",
    rate="1 fl oz",
    applications=1,
    parts=[{"product": "adastrio", "rate": 1, "uses": 1}],
    theta={"severity": 0.6},
    coefficients={"intercept": 0.01, "disease_diff": 1.0},
    covariance=[[1e-5, 0.0], [0.0, 0.01]],
    data={"trials": 5, "rows": 5, "years": 2, "thin": True},
)


def test_term_field_variance_is_optional_and_nonnegative() -> None:
    assert LINEAR.terms[1].field_variance is None
    with pytest.raises(ValidationError):
        Term(name="t", description="t", input="severity", field_variance=-0.1)


def test_a_random_slope_adds_its_variance_times_the_term_squared() -> None:
    s = 30.0
    x = (1 - 0.6) * s * 0.01  # the disease term for this program: 0.12
    sigma2 = 1e-4 * (1 + s) ** 0.5
    b = benefit(SLOPED, PROGRAM, {"severity": s}, SD)
    assert b.field_sd == pytest.approx(math.sqrt(sigma2 + 0.04 * x**2))
    assert field_sd_at(SLOPED, PROGRAM, {"severity": s}, SD) == b.field_sd
    # the slope leaves the mean and its SE alone
    plain = benefit(LINEAR, PROGRAM, {"severity": s}, SD)
    assert (b.mean, b.se) == (plain.mean, plain.se)
    assert plain.field_sd == pytest.approx(math.sqrt(sigma2))
    # a program that controls more disease leaves less of the term, so less of the slope's variance
    better = PROGRAM.model_copy(update={"theta": {"severity": 0.9}})
    assert benefit(SLOPED, better, {"severity": s}, SD).field_sd == pytest.approx(
        math.sqrt(sigma2 + 0.04 * (0.1 * s * 0.01) ** 2)
    )
    # without disease the term is 0 and only σ(0) is left
    assert benefit(SLOPED, PROGRAM, {"severity": 0.0}, SD).field_sd == pytest.approx(0.01)
    # random slopes alone are not a field basis
    assert benefit(SLOPED, PROGRAM, {"severity": s}).field_sd is None


def test_the_chance_to_break_even_uses_the_slopes_field_sd() -> None:
    s, crop_yield, price, cost = 30.0, 200.0, 5.0, 100.0
    b = benefit(SLOPED, PROGRAM, {"severity": s}, SD)
    x = 0.4 * s * 0.01
    mean = 0.01 + x
    se = math.sqrt(1e-5 + 0.01 * x**2)
    sd = math.sqrt(se**2 + 1e-4 * (1 + s) ** 0.5 + 0.04 * x**2)
    e = economics(b, crop_yield=crop_yield, price=price, total_cost=cost)
    assert e.breakeven_probability == pytest.approx(1 - NormalDist(mean, sd).cdf(cost / (crop_yield * price)))
    assert e.probability_basis == "field"
    plain = economics(
        benefit(LINEAR, PROGRAM, {"severity": s}, SD), crop_yield=crop_yield, price=price, total_cost=cost
    )
    assert plain.breakeven_probability != pytest.approx(e.breakeven_probability)  # mean above the cost here
    assert e.breakeven_probability < plain.breakeven_probability


def test_a_class_with_slopes_averages_its_nodes() -> None:
    sev = [2.0, 10.0, 40.0]
    c = class_benefit(SLOPED, PROGRAM, {"severity": 10.0}, "severity", sev, SD)
    want = [math.sqrt(1e-4 * (1 + s) ** 0.5 + 0.04 * (0.4 * s * 0.01) ** 2) for s in sev]
    assert [n.field_sd for n in c.nodes] == pytest.approx(want)
    assert c.field_sd == pytest.approx(math.sqrt(sum(v * v for v in want) / 3))


# ── the log response ratio (D35) ──


def test_log_scale_economics_is_the_lognormal_mean_and_tail() -> None:
    eta, s, f = 0.05, 0.02, 0.06
    b = Benefit(mean=eta, se=s, field_sd=f, scale="log")
    e = economics(b, crop_yield=60, price=12, total_cost=30)
    revenue = 720.0
    mean = math.exp(eta + (s * s + f * f) / 2) - 1
    assert e.net_benefit == pytest.approx(revenue * mean - 30)
    assert e.breakeven_cost == pytest.approx(revenue * mean)
    # the interval: the field-averaged benefit e^{η + F²/2} − 1 at η ± z s
    z = NormalDist().inv_cdf(0.975)
    assert e.net_benefit_low == pytest.approx(revenue * (math.exp(eta - z * s + f * f / 2) - 1) - 30)
    assert e.net_benefit_high == pytest.approx(revenue * (math.exp(eta + z * s + f * f / 2) - 1) - 30)
    # the chance: P(η + e > ln(1 + c))
    c = 30 / revenue
    p = 1 - NormalDist(eta, math.hypot(s, f)).cdf(math.log1p(c))
    assert e.breakeven_probability == pytest.approx(p)
    assert e.probability_basis == "field"


def test_log_scale_chance_matches_a_seeded_simulation() -> None:
    eta, s, f = 0.03, 0.015, 0.08
    e = economics(Benefit(mean=eta, se=s, field_sd=f, scale="log"), crop_yield=50, price=10, total_cost=20)
    rng = random.Random(20261217)
    n = 200_000
    draws = [math.expm1(rng.gauss(eta, math.hypot(s, f))) for _ in range(n)]
    assert e.breakeven_probability == pytest.approx(sum(d > 20 / 500 for d in draws) / n, abs=0.005)
    assert e.net_benefit + 20 == pytest.approx(500 * sum(draws) / n, rel=0.05)


def test_log_scale_class_averages_its_nodes() -> None:
    nodes = (
        Benefit(mean=0.01, se=0.01, field_sd=0.03, scale="log"),
        Benefit(mean=0.08, se=0.02, field_sd=0.05, scale="log"),
    )
    b = Benefit(mean=0.045, se=0.012, field_sd=0.04, nodes=nodes, scale="log")
    e = economics(b, crop_yield=60, price=12, total_cost=25)
    mean = sum(math.exp(n.mean + (n.se**2 + n.field_sd**2) / 2) for n in nodes) / 2 - 1
    assert e.net_benefit == pytest.approx(720 * mean - 25)
    tails = [1 - NormalDist(n.mean, math.hypot(n.se, n.field_sd)).cdf(math.log1p(25 / 720)) for n in nodes]
    assert e.breakeven_probability == pytest.approx(sum(tails) / 2)


def test_the_form_carries_its_scale() -> None:
    assert LINEAR.scale == "proportion"
    assert LINEAR.model_copy(update={"scale": "log"}).scale == "log"
    with pytest.raises(ValidationError):
        Form.model_validate({**LINEAR.model_dump(), "scale": "logit"})


@pytest.mark.parametrize("crop", ["corn", "soybean", "soybean-foliar", "alfalfa"])
def test_a_class_interval_includes_the_uncertainty_in_disease_control(crop: str) -> None:
    """A class's SE is that of the mean prediction over its trials, θ's share by the delta method: here a
    finite difference in θ, the coefficients moving with it by the published gradient. Without it white mold's
    default intervals would be up to 65% narrower, and nothing else would fail."""
    from cpn_roi.params import load_params

    params = load_params(crop)
    cls = params.pressure_class(params.default_pressure_class)
    inputs = {k: v.default for k, v in params.inputs.items()}
    sev = params.severity_input

    def mean_design(theta: dict[str, float]) -> list[float]:
        rows = [terms(params.form, theta, {**inputs, sev: s}) for s in cls.severities]
        return [sum(r[i] for r in rows) / len(rows) for i in range(len(rows[0]))]

    for p in params.programs:
        beta = list(p.coefficients.values())
        without = linear_benefit(beta, p.covariance, mean_design(p.theta)).se ** 2
        var = without
        for k, se in p.theta_se.items():
            h = 1e-5

            def at(d: float, p=p, k=k, beta=beta) -> float:
                b = [v + d * g for v, g in zip(beta, p.theta_gradient[k], strict=True)]
                return linear_benefit(b, p.covariance, mean_design({**p.theta, k: p.theta[k] + d})).mean

            var += ((at(h) - at(-h)) / (2 * h)) ** 2 * se**2
        got = class_benefit(params.form, p, inputs, sev, cls.severities, params.field_sd).se
        assert got == pytest.approx(math.sqrt(var), rel=1e-5)
        assert got > math.sqrt(without)
