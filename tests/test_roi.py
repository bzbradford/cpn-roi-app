from __future__ import annotations

import random
from statistics import NormalDist

import pytest

from cpn_roi.params import Form, Program, Term
from cpn_roi.roi import Benefit, benefit, economics, linear_benefit, term_value, terms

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


def test_capped_and_saturating_terms() -> None:
    level = Term(name="severity_level", description="min(S, 5) / 5", input="severity", cap=5, scale=0.2)
    sat = Term(
        name="disease_diff",
        description="0.3 · tanh((1 − θ) S / 100 / 0.3)",
        input="severity",
        scale=0.01,
        control={"theta": "severity", "sign": "reduction"},
        saturation=0.3,
    )
    theta = {"severity": 0.5}
    assert term_value(level, theta, {"severity": 2.5}) == pytest.approx(0.5)
    assert term_value(level, theta, {"severity": 40}) == pytest.approx(1.0)
    import math

    assert term_value(sat, theta, {"severity": 40}) == pytest.approx(0.3 * math.tanh(0.2 / 0.3))
    assert term_value(sat, theta, {"severity": 0.1}) == pytest.approx(0.0005, rel=1e-6)  # linear near 0
    with pytest.raises(ValueError, match="cap"):
        Term(name="x", description="x", cap=5)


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
        default_cost=None,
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
