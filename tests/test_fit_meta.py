"""The meta-analytic mixed model (pipeline/fit/meta.py) against metafor's rma.mv on a synthetic data set
with plot-level sampling error (`tests/fixtures/fit/meta_data.csv`, `metafor.json`), and against the dense
textbook formulas; the sampling covariance V₀ (prepare.benefit_sampling_cov)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.fit import prepare
from pipeline.fit.meta import SamplingCov, fit_meta

FIX = Path(__file__).parent / "fixtures" / "fit"
DATA = pd.read_csv(FIX / "meta_data.csv")
METAFOR = json.loads((FIX / "metafor.json").read_text())
V0 = prepare.benefit_sampling_cov(DATA, scale="row")  # as the metafor fixture builds it
UNIT = DATA["trial_id"] + "|" + DATA["experiment"]

# case → (fixed columns besides the intercept, program random terms, G, extra groupings, residual)
CASES = {
    "diagonal": (["x", "d40"], ["intercept", "x"], "diagonal", {}, True),
    "unstructured": (["x"], ["intercept", "x"], "unstructured", {}, True),
    "intercepts": (["x"], ["intercept"], "diagonal", {}, False),
    "boundary": (["x"], ["intercept"], "diagonal", {"unit": UNIT}, True),
}


def fit(case: str):
    cols, random, cov, extra, residual = CASES[case]
    X = pd.DataFrame({"intercept": 1.0, **{c: DATA[c] for c in cols}})
    groups = {"trial": DATA["trial_id"], **extra}
    return fit_meta(X, DATA["y"], DATA["program"], random, V0, groups, cov=cov, residual=residual)


def test_v0_matches_the_oracle_and_the_row_variances():
    # metafor's V is built in R from the same formula; its sums pin the two together
    assert V0.var.sum() == pytest.approx(METAFOR["V_check"]["diag_sum"], rel=1e-12)
    assert V0.dense().sum() == pytest.approx(METAFOR["V_check"]["total_sum"], rel=1e-12)
    np.testing.assert_allclose(V0.var, prepare.benefit_sampling_var(DATA).to_numpy(), rtol=1e-12)
    assert len(V0.blocks) == UNIT.nunique() and not V0.imputed.any()


@pytest.mark.parametrize("case", list(CASES))
def test_matches_metafor(case):
    f, r = fit(case), METAFOR[case]
    assert f.converged
    # metafor's REML log-likelihood keeps the constant ½ log|XᵀX|; ours (as lme4's) leaves it out. Never
    # worse than the oracle's optimum (at a boundary ours can be a hair better)
    ref = -2 * r["reml_ll"] + r["logdet_XtX"]
    assert f.reml <= ref + 1e-7 and f.reml == pytest.approx(ref, abs=1e-5)
    np.testing.assert_allclose(f.beta.to_numpy(), list(r["beta"].values()), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(f.cov_beta.to_numpy(), np.array(r["vb"]), rtol=1e-4, atol=1e-10)
    s2 = r["sigma2"] if isinstance(r["sigma2"], dict) else {}
    tau2 = np.atleast_1d(r["tau2"]) if r["tau2"] is not None else None
    random = CASES[case][1]
    if "program" in s2:  # a program random intercept as an rma.mv '~ 1 | program'
        assert f.program_cov.loc["intercept", "intercept"] == pytest.approx(s2["program"], rel=1e-4)
    else:  # struct GEN: tau2 per inner term, rho their correlation
        G = f.program_cov.to_numpy()
        np.testing.assert_allclose(np.diag(G), tau2, rtol=1e-4, atol=1e-9)
        if CASES[case][2] == "unstructured":
            rho = r["rho"]
            assert G[0, 1] / np.sqrt(G[0, 0] * G[1, 1]) == pytest.approx(rho, abs=1e-4)
        assert random == ["intercept", "x"]
    assert f.group_var["trial"] == pytest.approx(s2["trial_id"], rel=1e-4)
    if "unit" in s2:
        assert f.group_var["unit"] == pytest.approx(s2["unit"], abs=1e-9)
    assert f.sigma2 == pytest.approx(s2.get("id", 0.0), rel=1e-4, abs=1e-10)


def test_boundary_is_reported():
    f = fit("boundary")
    c = f.components.set_index("component")
    assert bool(c.loc["unit", "boundary"]) and not c.loc[["trial", "residual"], "boundary"].any()
    assert f.boundary == ["unit variance at 0"]
    assert fit("intercepts").sigma2 == 0.0 and "residual" not in set(fit("intercepts").components.component)


def test_field_sd_leaves_out_the_sampling_error():
    f = fit("diagonal")
    assert f.field_sd == pytest.approx(np.sqrt(f.sigma2 + f.group_var["trial"]))
    assert f.sampling_sd == pytest.approx(np.sqrt(np.median(V0.var)))
    assert 0 < f.heterogeneity_share < 1


def test_against_the_dense_textbook_formulas():
    """GLS β, the REML criterion, BLUPs u = G Zᵀ V⁻¹ (y − Xβ) and the coefficients' prediction-error
    covariance from Henderson's equations, all with V written out."""
    f = fit("unstructured")
    n = len(DATA)
    X = np.column_stack([np.ones(n), DATA["x"]])
    y = DATA["y"].to_numpy()
    progs, trials = f.programs, sorted(DATA["trial_id"].unique())
    Zp = np.zeros((n, 2 * len(progs)))
    for i, (p, x) in enumerate(zip(DATA["program"], DATA["x"], strict=True)):
        k = progs.index(p)
        Zp[i, 2 * k], Zp[i, 2 * k + 1] = 1.0, x
    Zt = (DATA["trial_id"].to_numpy()[:, None] == np.array(trials)[None, :]).astype(float)
    G = f.program_cov.to_numpy()
    Gfull = np.kron(np.eye(len(progs)), G)
    R = V0.dense() + f.sigma2 * np.eye(n)
    V = R + Zp @ Gfull @ Zp.T + f.group_var["trial"] * Zt @ Zt.T
    Vi = np.linalg.inv(V)
    XtViX = X.T @ Vi @ X
    beta = np.linalg.solve(XtViX, X.T @ Vi @ y)
    np.testing.assert_allclose(f.beta.to_numpy(), beta, rtol=1e-8)
    np.testing.assert_allclose(f.cov_beta.to_numpy(), np.linalg.inv(XtViX), rtol=1e-6)
    r = y - X @ beta
    crit = np.linalg.slogdet(V)[1] + np.linalg.slogdet(XtViX)[1] + r @ Vi @ r + (n - 2) * np.log(2 * np.pi)
    assert f.reml == pytest.approx(crit, abs=1e-6)
    u = Gfull @ Zp.T @ Vi @ r
    np.testing.assert_allclose(f.deviations.to_numpy().ravel(), u, atol=1e-9)
    v = f.group_var["trial"] * Zt.T @ Vi @ r
    np.testing.assert_allclose(f.group_effects["trial"].loc[trials].to_numpy(), v, atol=1e-9)
    # Henderson: C = [[XᵀR⁻¹X, XᵀR⁻¹Z], [ZᵀR⁻¹X, ZᵀR⁻¹Z + D⁻¹]], PEV = C⁻¹
    Z = np.hstack([Zp, Zt])
    D = np.zeros((Z.shape[1], Z.shape[1]))
    D[: Gfull.shape[0], : Gfull.shape[0]] = Gfull
    D[Gfull.shape[0] :, Gfull.shape[0] :] = f.group_var["trial"] * np.eye(len(trials))
    Ri = np.linalg.inv(R)
    C = np.block([[X.T @ Ri @ X, X.T @ Ri @ Z], [Z.T @ Ri @ X, Z.T @ Ri @ Z + np.linalg.inv(D)]])
    Cinv = np.linalg.inv(C)
    for p in (progs[0], progs[5]):
        k = progs.index(p)
        L = np.zeros((2, 2 + Z.shape[1]))
        L[:, :2] = np.eye(2)
        L[0, 2 + 2 * k], L[1, 2 + 2 * k + 1] = 1.0, 1.0
        np.testing.assert_allclose(f.coefficient_cov[p].to_numpy(), L @ Cinv @ L.T, rtol=1e-6)
        np.testing.assert_allclose(f.coefficients.loc[p].to_numpy(), beta + u[2 * k : 2 * k + 2], atol=1e-9)


def test_sampling_cov_shares_the_check_and_imputes():
    d = pd.DataFrame(
        {
            "trial_id": ["a", "a", "a", "b"],
            "experiment": [np.nan, np.nan, "2", np.nan],
            "yield_treated": [110.0, 120.0, 100.0, 50.0],
            "yield_check": [100.0, 100.0, 90.0, 40.0],
            "yield_mse": [100.0, 100.0, 81.0, np.nan],
            "yield_treated_n": [4, 4, 4, 4],
            "yield_check_n": [4, 4, 4, 4],
            "yield_df": [12.0, 12.0, 6.0, np.nan],
        }
    )
    s = prepare.benefit_sampling_cov(d, scale="row")
    V = s.dense()
    # the first two rows share a check (a NaN experiment is one unit), the third has its own
    assert V[0, 1] == pytest.approx(100 / 4 * 110 * 120 / 100**4)
    assert V[0, 2] == 0 and V[2, 3] == 0
    assert V[0, 0] == pytest.approx(prepare.benefit_sampling_var(d.iloc[:1]).item())
    # the last row has no MSE: the pooled CV² (df-weighted: (12·0.01 + 6·0.01) / 18) and flagged
    assert list(s.imputed) == [False, False, False, True]
    assert V[3, 3] == pytest.approx(0.01 * 40**2 / 40**2 * (1 / 4 + 50**2 / (40**2 * 4)))
    assert s.notes
    sub = s.subset(np.array([True, False, True, True]))
    np.testing.assert_allclose(sub.dense(), V[np.ix_([0, 2, 3], [0, 2, 3])])
    bad = d.assign(yield_check=[100.0, 101.0, 90.0, 40.0])
    with pytest.raises(ValueError, match="different checks"):
        prepare.benefit_sampling_cov(bad, scale="row")
    # at the unit's mean yield (published): every row of a unit gets s² (1/n_T + 1/n_C), s² = MSE / mean²,
    # and the rows share s² / n_C, whatever their own treated mean
    u = prepare.benefit_sampling_cov(d)
    m = (110 + 120 + 100) / 3
    U = u.dense()
    assert U[0, 0] == pytest.approx(100 / m**2 * (1 / 4 + 1 / 4))
    assert U[1, 1] == pytest.approx(U[0, 0]) and U[0, 1] == pytest.approx(100 / m**2 / 4)
    assert U[2, 2] == pytest.approx(81 / 95**2 * (1 / 2))


def test_refuses_bad_input():
    X = pd.DataFrame({"intercept": 1.0, "x": DATA["x"]})
    with pytest.raises(ValueError):
        fit_meta(X, DATA["y"], DATA["program"], ["slope"], V0)
    with pytest.raises(ValueError):
        fit_meta(X.iloc[:10], DATA["y"].iloc[:10], DATA["program"].iloc[:10], ["intercept"], V0)


def test_heterogeneity_function_matches_metafor_location_scale():
    """D21: the heterogeneity as a function of severity, log τ² = α₀ + α₁ z, against metafor's `rma(scale =
    ~ z)` on seeded synthetic rows (`pipeline/fit/oracle/metafor_scale_fixture.R`)."""
    d = pd.read_csv(FIX / "meta_scale_data.csv")
    ref = json.loads((FIX / "metafor_scale.json").read_text())
    n = len(d)
    S = SamplingCov(
        [np.array([i]) for i in range(n)], [np.array([[v]]) for v in d["vi"]], np.zeros(n, bool),
        het_z=d["z"].to_numpy(),
    )  # fmt: skip
    X = pd.DataFrame({"intercept": 1.0, "x": d["x"]})
    for method, key in (("REML", "reml"), ("ML", "ml")):
        f = fit_meta(X, d["y"], np.zeros(n), [], S, {}, method=method)
        r = ref[key]
        assert np.allclose(f.beta.to_numpy(), r["beta"], atol=1e-6)
        assert np.allclose(f.cov_beta.to_numpy(), r["vb"], rtol=1e-3)
        assert 2 * f.het_b == pytest.approx(r["alpha"][1], abs=1e-3)
        assert 2 * np.log(f.field_sd_zero) == pytest.approx(r["alpha"][0], abs=1e-3)
        if method == "ML":
            assert f.reml == pytest.approx(r["m2ll"], abs=1e-4)
    # without the covariate the same rows give one SD (and a worse likelihood)
    f0 = fit_meta(X, d["y"], np.zeros(n), [], S.constant(), {}, method="ML")
    assert f0.het_b is None and f0.reml > ref["ml"]["m2ll"]


def test_random_slope_on_a_grouping_matches_metafor():
    """`slopes`: a trial random slope on x beside the trial intercept, independent of it (metafor's second
    GEN term with phi = 0); the program's intercept and slope as in the diagonal case."""
    r = METAFOR["trial_slope"]
    X = pd.DataFrame({"intercept": 1.0, "x": DATA["x"]})
    f = fit_meta(
        X, DATA["y"], DATA["program"], ["intercept", "x"], V0, {"trial": DATA["trial_id"]},
        cov="diagonal", slopes={"trial_x": (DATA["trial_id"], "x")},
    )  # fmt: skip
    assert f.converged
    ref = -2 * r["reml_ll"] + r["logdet_XtX"]
    assert f.reml <= ref + 1e-7 and f.reml == pytest.approx(ref, abs=1e-5)
    np.testing.assert_allclose(f.beta.to_numpy(), list(r["beta"].values()), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(f.cov_beta.to_numpy(), np.array(r["vb"]), rtol=1e-4, atol=1e-10)
    np.testing.assert_allclose(np.diag(f.program_cov.to_numpy()), r["tau2"], rtol=1e-4, atol=1e-9)
    assert f.group_var == pytest.approx({"trial": r["gamma2"][0]}, rel=1e-4)
    assert f.slope_var == pytest.approx({"trial_x": r["gamma2"][1]}, rel=1e-4)
    assert f.sigma2 == pytest.approx(r["sigma2"]["id"], rel=1e-4)
    # the field SD is the intercepts' and the residual's; the slope is reported apart
    assert f.field_sd == pytest.approx(np.sqrt(f.sigma2 + f.group_var["trial"]))
    assert "trial_x (slope on x)" in set(f.components.component)
    # the marginal covariance carries the slope: V = … + σ² x xᵀ within a trial
    same = (DATA["trial_id"].to_numpy()[:, None] == DATA["trial_id"].to_numpy()[None, :]).astype(float)
    x = DATA["x"].to_numpy()
    Zp = np.zeros((len(DATA), 2 * len(f.programs)))
    for i, (p, xi) in enumerate(zip(DATA["program"], x, strict=True)):
        k = f.programs.index(p)
        Zp[i, 2 * k], Zp[i, 2 * k + 1] = 1.0, xi
    G = np.kron(np.eye(len(f.programs)), f.program_cov.to_numpy())
    V = (
        V0.dense() + f.sigma2 * np.eye(len(DATA)) + Zp @ G @ Zp.T
        + (f.group_var["trial"] + f.slope_var["trial_x"] * np.outer(x, x)) * same
    )  # fmt: skip
    np.testing.assert_allclose(f.marginal_cov(), V, rtol=1e-10, atol=1e-14)
    # GLS at that V reproduces β, and coefficients_at on the fit's own design reproduces the coefficients
    Vi = np.linalg.inv(V)
    Xn = X.to_numpy()
    np.testing.assert_allclose(
        f.beta.to_numpy(), np.linalg.solve(Xn.T @ Vi @ Xn, Xn.T @ Vi @ DATA["y"]), rtol=1e-8
    )
    np.testing.assert_allclose(f.coefficients_at(Xn).to_numpy(), f.coefficients.to_numpy(), atol=1e-9)


def _dense(f, X, y, programs):
    """V, β and each program's coefficients with every part written out, at `f`'s variances on design `X`:
    severity-scaled groupings and residual, unscaled random slopes, program deviations, V₀."""
    n, q = len(y), len(f.random)
    ri = [f.fixed.index(c) for c in f.random]
    Z = np.zeros((n, q * len(f.programs)))
    for i, p in enumerate(programs):
        k = f.programs.index(p)
        Z[i, q * k : q * k + q] = X[i, ri]
    G = np.kron(np.eye(len(f.programs)), f.program_cov.to_numpy())
    s = np.exp(f.het_b * (np.log1p(f.severity / f.het_k) - f.het_zc))
    V = f.V0.dense() + np.diag(f.sigma2 * s**2) + Z @ G @ Z.T
    for g, lab in f.group_labels.items():
        V += f.group_var[g] * np.outer(s, s) * (lab[:, None] == lab[None, :])
    for g, (lab, col) in f.slope_labels.items():
        x = X[:, f.fixed.index(col)]
        V += f.slope_var[g] * np.outer(x, x) * (lab[:, None] == lab[None, :])
    Vi = np.linalg.inv(V)
    XtViX = X.T @ Vi @ X
    beta = np.linalg.solve(XtViX, X.T @ Vi @ y)
    r = y - X @ beta
    u = (G @ Z.T @ Vi @ r).reshape(len(f.programs), q)
    coef = np.tile(beta, (len(f.programs), 1))
    coef[:, ri] += u
    crit = np.linalg.slogdet(V)[1] + np.linalg.slogdet(XtViX)[1] + r @ Vi @ r
    return V, beta, XtViX, coef, crit + (n - X.shape[1]) * np.log(2 * np.pi)


def test_the_published_structure_against_the_dense_formulas():
    """What corn publishes, all at once: severity scaling, two groupings, program deviations and random
    slopes by two groupings; and the coefficients refitted on a changed design (θ's gradients rest on it)."""
    year = DATA["trial_id"].str[1:].astype(int) % 7
    severity = 200 * DATA.groupby(["trial_id", "experiment"])["x"].transform("max")
    d = DATA.assign(severity_check=severity)
    S = prepare.benefit_sampling_cov(d, variance="moderated")
    X = pd.DataFrame({"intercept": 1.0, "x": d["x"]})
    f = fit_meta(
        X, d["y"], d["program"], ["intercept", "x"], S, {"trial": d["trial_id"], "year": year}, cov="diagonal",
        slopes={"trial × x": (d["trial_id"], "x"), "year × x": (year, "x")},
    )  # fmt: skip
    assert f.het_b is not None and set(f.slope_var) == {"trial × x", "year × x"}
    f.severity = severity.to_numpy(float)
    y, progs = d["y"].to_numpy(), d["program"].tolist()
    V, beta, XtViX, coef, crit = _dense(f, X.to_numpy(), y, progs)
    np.testing.assert_allclose(f.marginal_cov(), V, rtol=1e-9, atol=1e-13)
    assert f.reml == pytest.approx(crit, abs=1e-6)
    np.testing.assert_allclose(f.beta.to_numpy(), beta, rtol=1e-7)
    np.testing.assert_allclose(f.cov_beta.to_numpy(), np.linalg.inv(XtViX), rtol=1e-6)
    np.testing.assert_allclose(f.coefficients.to_numpy(), coef, atol=1e-8)
    # one program's covariate moved, as a step in its θ does
    X2 = X.to_numpy().copy()
    X2[np.array(progs) == f.programs[0], 1] *= 1.1
    changed = _dense(f, X2, y, progs)[3]
    np.testing.assert_allclose(f.coefficients_at(X2).to_numpy(), changed, atol=1e-9)
    assert not np.allclose(changed, coef, atol=1e-5)


def test_non_finite_input_is_named():
    X = pd.DataFrame({"intercept": 1.0, "x": DATA["x"].where(DATA.index != 3)})
    with pytest.raises(ValueError, match="x on 1 rows"):
        fit_meta(X, DATA["y"], DATA["program"], ["intercept"], V0, {"trial": DATA["trial_id"]})
