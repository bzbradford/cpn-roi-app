"""Cluster-robust CR2 variances and Satterthwaite df (pipeline/fit/explore/robust.py) against clubSandwich on
metafor fits of the synthetic meta data (`tests/fixtures/fit/clubsandwich.json`, from
`pipeline/fit/oracle/clubsandwich_fixture.R`), and the estimator's properties on a V that is not block-diagonal
by cluster (which clubSandwich refuses)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.fit import prepare
from pipeline.fit.explore.robust import containment_df, cr2

FIX = Path(__file__).parent / "fixtures" / "fit"
DATA = pd.read_csv(FIX / "meta_data.csv")
CS = json.loads((FIX / "clubsandwich.json").read_text())
V0 = prepare.benefit_sampling_cov(DATA, scale="row").dense()  # as the oracle builds it
X = np.column_stack([np.ones(len(DATA)), DATA["x"], DATA["d40"]])
SITE = np.asarray(CS["sites"])


def marginal(case: str) -> np.ndarray:
    """V from the oracle's variance components: V₀ plus each grouping's intercept variance."""
    s2 = CS[case]["sigma2"]
    labels = {"trial_id": DATA["trial_id"].to_numpy(), "site": SITE, "id": np.arange(len(DATA))}
    V = V0.copy()
    for g, v in s2.items():
        lab = labels[g]
        V += v * (lab[:, None] == lab[None, :])
    return V


@pytest.mark.parametrize("case,cluster", [("trial", "trial_id"), ("site", "site")])
def test_matches_clubsandwich(case, cluster):
    r = CS[case]
    cl = DATA["trial_id"].to_numpy() if cluster == "trial_id" else SITE
    rb = cr2(X, DATA["y"].to_numpy(), marginal(case), cl)
    assert rb.clusters == r["clusters"]
    np.testing.assert_allclose(rb.beta, list(r["beta"].values()), rtol=1e-9, atol=1e-12)
    np.testing.assert_allclose(rb.cov_model, np.array(r["vb"]), rtol=1e-9)
    for t, cov in (("CR0", rb.cov_cr0), ("CR1", rb.cov_cr1), ("CR2", rb.cov_cr2)):
        np.testing.assert_allclose(cov, np.array(r[t]), rtol=1e-8, atol=1e-14)
    np.testing.assert_allclose(np.sqrt(np.diag(rb.cov_cr2)), r["CR2_se"], rtol=1e-8)
    np.testing.assert_allclose(rb.dfs(), r["CR2_df"], rtol=1e-8)
    a = np.asarray(r["contrast"])
    assert np.sqrt(a @ rb.cov_cr2 @ a) == pytest.approx(r["contrast_se"], rel=1e-8)
    assert rb.df(a) == pytest.approx(r["contrast_df"], rel=1e-8)


def _crossed(seed: int = 3):
    """Synthetic rows in 6 years × 5 sites with site intercepts crossing the years, clustered by year."""
    rng = np.random.default_rng(seed)
    year = np.repeat(np.arange(6), 20)
    site = np.tile(np.repeat(np.arange(5), 4), 6)
    n = len(year)
    Xs = np.column_stack([np.ones(n), rng.normal(size=n), rng.uniform(size=n)])
    same = lambda g: (g[:, None] == g[None, :]).astype(float)  # noqa: E731
    V = 0.3 * same(year) + 0.2 * same(site) + np.diag(rng.uniform(0.5, 1.5, n))
    y = Xs @ [1.0, 0.5, -0.2] + np.linalg.cholesky(V) @ rng.normal(size=n)
    return Xs, y, V, year, site


def test_cr2_is_unbiased_for_the_clusters_independent_variance():
    # A_c (V − X M Xᵀ)_cc A_c = V_cc, so under the working model E[Var_CR2] = M Σ_c (WX)_cᵀ V_cc (WX)_c M:
    # the expectation over e ~ N(0, (I − H) V (I − H)ᵀ), exact, by the trace of each cluster's term
    Xs, _, V, year, _ = _crossed()
    n = len(year)
    rb = cr2(Xs, np.zeros(n), V, year)
    W = np.linalg.inv(V)
    M = np.linalg.inv(Xs.T @ W @ Xs)
    IH = np.eye(n) - Xs @ M @ Xs.T @ W
    E_e = IH @ V @ IH.T
    expect = np.zeros((3, 3))
    for c in np.unique(year):
        idx = np.flatnonzero(year == c)
        Vcc = V[np.ix_(idx, idx)]
        D = np.linalg.cholesky(Vcc).T
        w, U = np.linalg.eigh(D @ E_e[np.ix_(idx, idx)] @ D.T)
        A = D.T @ (U / np.sqrt(w)) @ U.T @ D
        Ec = (W @ Xs @ M)[idx]
        expect += Ec.T @ A @ E_e[np.ix_(idx, idx)] @ A @ Ec
    np.testing.assert_allclose(expect, rb.cov_indep, rtol=1e-9)
    # with V block-diagonal by cluster the clusters-independent variance is the model's
    Vb = V * (year[:, None] == year[None, :])
    rbb = cr2(Xs, np.zeros(n), Vb, year)
    np.testing.assert_allclose(rbb.cov_indep, rbb.cov_model, rtol=1e-9)


def test_satterthwaite_df_by_simulation_moments():
    # the df's mean and variance of the CR2 variance (working model V) against the dense formula: with
    # P = Var_CR2 as Σ_c (q_cᵀ y)², E = Σ q_cᵀVq_c and Var = 2 Σ (q_cᵀVq_c')²; built here from the n × n
    # (I − H) and each cluster's A_c directly
    Xs, y, V, year, _ = _crossed(7)
    n = len(year)
    rb = cr2(Xs, y, V, year)
    W = np.linalg.inv(V)
    M = np.linalg.inv(Xs.T @ W @ Xs)
    IH = np.eye(n) - Xs @ M @ Xs.T @ W
    a = np.array([1.0, 0.3, 0.5])
    qs = []
    for c in np.unique(year):
        idx = np.flatnonzero(year == c)
        Vcc = V[np.ix_(idx, idx)]
        D = np.linalg.cholesky(Vcc).T
        B = (IH @ V @ IH.T)[np.ix_(idx, idx)]
        w, U = np.linalg.eigh(D @ B @ D.T)
        A = D.T @ (U / np.sqrt(w)) @ U.T @ D
        qs.append(IH[idx].T @ A @ (W @ Xs @ M)[idx] @ a)
        assert (qs[-1] @ y) ** 2 >= 0
    Q = np.column_stack(qs)
    P = Q.T @ V @ Q
    assert np.sum((Q.T @ y) ** 2) == pytest.approx(a @ rb.cov_cr2 @ a, rel=1e-9)
    assert rb.df(a) == pytest.approx(np.trace(P) ** 2 / np.sum(P**2), rel=1e-9)


def test_containment_df():
    # a trial-level column is contained in the trial (and the year); the coarsest grouping wins
    trial = np.repeat(np.arange(12), 3)
    year = trial // 4
    x_row = np.arange(36.0) % 5
    x_trial = (trial % 2).astype(float)
    Xs = np.column_stack([np.ones(36), x_row, x_trial])
    df = containment_df(Xs, {"trial": trial, "year": year}, random_cols=[])
    # intercept: year (3 levels) − 1 contained column; x_trial: trial (12) − 2; x_row: n − p
    np.testing.assert_array_equal(df, [2, 33, 10])
