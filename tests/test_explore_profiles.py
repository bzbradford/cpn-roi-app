"""The exploratory profile / multilevel I² helpers (pipeline/fit/explore/profiles.py)."""

import numpy as np
import pytest

from pipeline.fit.explore.profiles import i2_shares, profile_interval, typical_sampling_var


def _blocks(rng, sizes):
    blocks, covs, start = [], [], 0
    for m in sizes:
        A = rng.normal(size=(m, m)) * 0.1
        covs.append(A @ A.T + np.diag(rng.uniform(0.01, 0.05, m)))
        blocks.append(np.arange(start, start + m))
        start += m
    return blocks, covs, start


def test_typical_sampling_var_matches_dense_formula():
    rng = np.random.default_rng(1)
    blocks, covs, n = _blocks(rng, [1, 3, 2, 4, 1, 2])
    X = np.column_stack([np.ones(n), rng.normal(size=n), rng.uniform(size=n)])
    V = np.zeros((n, n))
    for b, c in zip(blocks, covs, strict=True):
        V[np.ix_(b, b)] = c
    W = np.linalg.inv(V)
    P = W - W @ X @ np.linalg.inv(X.T @ W @ X) @ X.T @ W
    expected = (n - X.shape[1]) / np.trace(P)
    assert typical_sampling_var(X, blocks, covs) == pytest.approx(expected, rel=1e-10)


def test_typical_sampling_var_intercept_only_is_higgins_thompson():
    v = np.array([0.01, 0.02, 0.05, 0.03, 0.04])
    w = 1 / v
    k = len(v)
    expected = (k - 1) * w.sum() / (w.sum() ** 2 - (w**2).sum())
    got = typical_sampling_var(
        np.ones((k, 1)), [np.array([i]) for i in range(k)], [np.array([[x]]) for x in v]
    )
    assert got == pytest.approx(expected, rel=1e-12)


def test_i2_shares():
    sh = i2_shares({"a": 1.0, "b": 3.0}, 4.0)
    assert sh == pytest.approx({"a": 0.125, "b": 0.375, "total": 0.5})


def test_profile_interval_boundary_rules():
    vals = np.array([0.0, 0.5, 1.0, 1.5, 2.0])
    # minimum at 1.0, Δ(0) = 2 ≤ 2.71: 0 inside; upper crossing between 1.5 (Δ 2) and 2.0 (Δ 6)
    iv = profile_interval(vals, np.array([2.0, 0.5, 0.0, 2.0, 6.0]), 1.0, sd=True)
    assert iv["lo"] == 0.0 and iv["zero_inside"]
    assert iv["hi"] == pytest.approx(1.5 + (3.8415 - 2.0) / 4.0 * 0.5, abs=1e-3)
    # Δ(0) = 3 in (2.71, 3.84): every positive SD near 0 inside, 0 itself not
    iv = profile_interval(vals, np.array([3.0, 0.5, 0.0, 2.0, 6.0]), 1.0, sd=True)
    assert iv["lo"] == 0.0 and iv["zero_inside"] is False
    # Δ(0) = 10: the lower end interpolated between 0 and 0.5
    iv = profile_interval(vals, np.array([10.0, 2.0, 0.0, 2.0, 6.0]), 1.0, sd=True)
    assert iv["lo"] == pytest.approx(0.5 - (3.8415 - 2.0) / 8.0 * 0.5, abs=1e-3)
    # an upper side that never reaches 3.84 is open
    assert profile_interval(vals, np.array([5.0, 1.0, 0.0, 1.0, 2.0]), 1.0, sd=True)["hi"] is None
