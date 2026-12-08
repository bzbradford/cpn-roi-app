from __future__ import annotations

import random
from statistics import NormalDist

import pytest

from cpn_roi.params import SeverityProgram
from cpn_roi.roi import Benefit, economics, severity_benefit


def program(**kw) -> SeverityProgram:
    base = {"id": 1, "name": "Test", "rate": "1 fl oz", "applications": 1, "default_cost": 20.0,
            "theta": 0.6, "b0": 0.03, "b1": 0.3, "b0_se": 0.01, "b1_se": 0.08}  # fmt: skip
    return SeverityProgram(**(base | kw))


def test_severity_benefit_mean_and_se() -> None:
    b = severity_benefit(program(), 0.05, residual_sd=None)
    x = 0.4 * 0.05
    assert b.mean == pytest.approx(0.03 + 0.3 * x)
    assert b.se == pytest.approx((0.01**2 + x**2 * 0.08**2) ** 0.5)


def test_covariance_enters_the_se() -> None:
    x = 0.4 * 0.05
    b = severity_benefit(program(b0_b1_cov=-0.0005), 0.05, residual_sd=None)
    assert b.se == pytest.approx((0.01**2 + x**2 * 0.08**2 - 2 * x * 0.0005) ** 0.5)


def test_interval_is_the_stated_level() -> None:
    b = Benefit(mean=0.05, se=0.01)
    e = economics(b, crop_yield=200, price=5, total_cost=20, level=0.95)
    z = NormalDist().inv_cdf(0.975)
    assert e.yield_benefit_low == pytest.approx(200 * (0.05 - z * 0.01))
    assert e.net_benefit_high == pytest.approx(1000 * (0.05 + z * 0.01) - 20)
    narrow = economics(b, crop_yield=200, price=5, total_cost=20, level=0.5)
    assert narrow.yield_benefit_low > e.yield_benefit_low


def test_breakeven_probability_matches_simulation() -> None:
    """The closed form against a seeded simulation of the same quantity."""
    b = Benefit(mean=0.03, se=0.012, residual_mean=0.0, residual_sd=0.05)
    e = economics(b, crop_yield=1.2, price=180, total_cost=8)
    rng = random.Random(1)
    n = 200_000
    hits = sum(1.2 * 180 * (rng.gauss(0.03, 0.012) + rng.gauss(0, 0.05)) > 8 for _ in range(n))
    assert e.breakeven_probability == pytest.approx(hits / n, abs=0.005)
    assert e.probability_basis == "field"


def test_probability_at_breakeven_cost_is_one_half() -> None:
    b = Benefit(mean=0.04, se=0.01)
    e = economics(b, crop_yield=180, price=5, total_cost=0)
    at = economics(b, crop_yield=180, price=5, total_cost=e.breakeven_cost)
    assert at.net_benefit == pytest.approx(0)
    assert at.breakeven_probability == pytest.approx(0.5)
    assert at.probability_basis == "mean_response"


def test_no_uncertainty_gives_certain_answer() -> None:
    b = Benefit(mean=0.04, se=0.0)
    assert economics(b, crop_yield=100, price=5, total_cost=19).breakeven_probability == 1.0
    assert economics(b, crop_yield=100, price=5, total_cost=21).breakeven_probability == 0.0


@pytest.mark.parametrize(("crop_yield", "price"), [(0, 5), (100, 0), (-1, 5)])
def test_rejects_nonpositive_revenue(crop_yield: float, price: float) -> None:
    with pytest.raises(ValueError, match="positive"):
        economics(Benefit(mean=0.04, se=0.01), crop_yield=crop_yield, price=price, total_cost=10)
