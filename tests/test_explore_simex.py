"""The exploratory SIMEX and log-ratio scripts' pure helpers (`pipeline/fit/explore/simex.py`, `log_ratio.py`)."""

import numpy as np

from pipeline.fit.explore import simex


def test_extrapolate_recovers_quadratic_and_rational():
    lam = np.array([0.0, *simex.LAMBDAS])
    quad = 2.0 - 0.3 * lam + 0.02 * lam**2
    ex = simex.extrapolate(lam, quad)
    assert np.isclose(ex["quadratic"], 2.0 + 0.3 + 0.02)
    rat = 1.0 + 2.0 / (3.0 + lam)
    assert np.isclose(simex.extrapolate(lam, rat)["rational"], 1.0 + 2.0 / 2.0, atol=1e-6)


def test_extrapolate_linear_data_gives_the_line():
    lam = np.array([0.0, *simex.LAMBDAS])
    ex = simex.extrapolate(lam, 1.0 - 0.1 * lam)
    assert np.isclose(ex["linear"], 1.1) and np.isclose(ex["quadratic"], 1.1)


def test_keep_in_range():
    s = np.array([-2.0, 0.0, 3.0, 105.0])
    assert np.allclose(simex.keep_in_range(s, "reflect"), [2.0, 0.0, 3.0, 100.0])
    assert np.allclose(simex.keep_in_range(s, "clip"), [0.0, 0.0, 3.0, 100.0])
