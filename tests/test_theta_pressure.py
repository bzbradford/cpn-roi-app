"""The exploratory θ(pressure) script's pure pieces (pipeline/fit/explore/theta_pressure.py): θ_p(S) forms and the
sampling covariance. No data, no network."""

import numpy as np
import pandas as pd

from pipeline.fit.explore import theta_pressure as tp


def _ts(kind: str, b: float = -0.2) -> tp.ThetaS:
    return tp.ThetaS({"A": np.log(0.5)}, b, np.log(10.0), np.log(2.0), np.log(60.0), kind)


def test_hard_theta_is_the_plans_conversion_and_bounded():
    ts = _ts("hard")
    S = np.array([10.0])
    e = 0.5  # at the centre η = level
    assert np.allclose(ts.theta(np.log(0.5), S), (e * (10 + tp.OFFSET) - tp.OFFSET) / 10)
    th = ts.theta(np.full(200, np.log(0.5)), np.linspace(0, 100, 200))
    assert (th >= 0).all() and (th <= 1).all()
    # held at the data's edges: beyond them only the offset's conversion moves θ
    hi = ts.theta(np.log(0.5), np.array([60.0, 100.0]))
    e60 = np.exp(np.log(0.5) - 0.2 * (np.log(60) - np.log(10)))
    assert np.allclose(
        hi, (e60 * (np.array([60.0, 100.0]) + tp.OFFSET) - tp.OFFSET) / np.array([60.0, 100.0])
    )


def test_smooth_theta_has_no_corner_and_stays_below_one():
    for b in (-0.3, 0.3):
        ts = _ts("smooth", b)
        S = np.linspace(0, 100, 4001)
        th = ts.theta(np.full(len(S), np.log(0.8)), S)
        assert (th > 0).all() and (th < 1).all()
        d1 = np.gradient(th, S)
        d2 = np.gradient(d1, S)
        assert np.abs(d2).max() < 0.01  # no jump in the slope anywhere
        assert np.all(np.sign(np.diff(th)) * np.sign(b) >= -1e-12)  # monotone in the slope's direction


def test_constant_theta_ignores_severity():
    ts = _ts("constant", 0.0)
    assert np.allclose(ts.theta(np.full(3, np.log(0.4)), np.array([0.0, 5.0, 50.0])), 0.4)


def test_sampling_covariance_shares_the_check():
    d = pd.DataFrame(
        {
            "block": ["u", "u", "v"],
            "s2": [4.0, 4.0, 1.0],
            "M": [9.9, 9.9, 4.9],
            "nT": [4, 2, 4],
            "nC": [4, 4, 2],
        }
    )
    V = tp.v0_dense(d)
    f = 4.0 / (9.9 + tp.OFFSET) ** 2
    assert np.isclose(V[0, 0], f * (1 / 4 + 1 / 4))
    assert np.isclose(V[1, 1], f * (1 / 2 + 1 / 4))
    assert np.isclose(V[0, 1], f / 4)
    assert V[0, 2] == 0 and np.isclose(V[2, 2], 1.0 / 25 * (1 / 4 + 1 / 2))
