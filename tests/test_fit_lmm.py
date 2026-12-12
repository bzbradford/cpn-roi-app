"""The REML mixed model against lme4 on a synthetic, unbalanced data set (`tests/fixtures/fit/`)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.fit.lmm import fit_lmm

FIX = Path(__file__).parent / "fixtures" / "fit"
DATA = pd.read_csv(FIX / "lmm_data.csv")
LME4 = json.loads((FIX / "lme4.json").read_text())

CASES = {
    "unstructured": (["x"], "unstructured", None),
    "diagonal": (["x", "d40"], "diagonal", "none"),
    "weighted": (["x"], "unstructured", "w"),
}


def fit(case: str):
    cols, cov, w = CASES[case]
    X = pd.DataFrame({"intercept": 1.0, **{c: DATA[c] for c in cols}})
    weights = DATA["w"] if w == "w" else None
    return fit_lmm(X, DATA["y"], DATA["program"], ["intercept", "x"], {"trial": DATA["trial"]}, weights, cov)


@pytest.mark.parametrize("case", list(CASES))
def test_matches_lme4(case):
    f, r = fit(case), LME4[case]
    assert f.converged
    assert f.reml == pytest.approx(r["reml"], abs=1e-6)
    assert f.sigma2 == pytest.approx(r["sigma2"], rel=1e-6)
    np.testing.assert_allclose(f.beta.to_numpy(), list(r["fixef"].values()), rtol=1e-6, atol=1e-9)
    np.testing.assert_allclose(f.cov_beta.to_numpy(), np.array(r["vcov"]), rtol=1e-4, atol=1e-9)
    vc = pd.DataFrame(r["varcorr"])
    assert f.group_var["trial"] == pytest.approx(vc.loc[vc.grp == "trial", "vcov"].item(), rel=1e-5)
    prog = vc[vc.grp.str.startswith("program")]
    for _, row in prog.iterrows():
        a = "intercept" if row.var1 == "(Intercept)" else row.var1
        b = a if pd.isna(row.get("var2")) else ("intercept" if row.var2 == "(Intercept)" else row.var2)
        assert f.program_cov.loc[a, b] == pytest.approx(row.vcov, rel=1e-5)
    re = pd.DataFrame(r["ranef"])
    for _, row in re[re.grpvar.str.startswith("program")].iterrows():
        term = "intercept" if row.term == "(Intercept)" else row.term
        assert f.deviations.loc[row.grp, term] == pytest.approx(row.condval, abs=1e-6)
        assert np.sqrt(f.deviation_cond_var[row.grp].loc[term, term]) == pytest.approx(row.condsd, abs=1e-6)
    tr = re[re.grpvar == "trial"].set_index("grp").condval
    np.testing.assert_allclose(f.group_effects["trial"].loc[tr.index].to_numpy(), tr.to_numpy(), atol=1e-6)


def test_program_coefficients_and_their_covariance():
    f = fit("unstructured")
    p = f.programs[0]
    np.testing.assert_allclose(
        f.coefficients.loc[p].to_numpy(), f.beta.to_numpy() + f.deviations.loc[p].to_numpy(), atol=1e-12
    )
    cov = f.coefficient_cov[p].to_numpy()
    assert np.allclose(cov, cov.T) and np.linalg.eigvalsh(cov).min() > 0
    # wider than the fixed effects' alone, narrower than adding G to them (shrinkage uses the data)
    assert cov[1, 1] > f.cov_beta.to_numpy()[1, 1]
    assert cov[1, 1] < f.cov_beta.to_numpy()[1, 1] + f.program_cov.to_numpy()[1, 1]
    mean, se = f.predict(p, [[1.0, 0.2]])
    assert mean[0] == pytest.approx(f.coefficients.loc[p, "intercept"] + 0.2 * f.coefficients.loc[p, "x"])
    assert se[0] > 0
    assert f.field_sd == pytest.approx(np.sqrt(f.sigma2 + f.group_var["trial"]))


def test_refuses_bad_input():
    X = pd.DataFrame({"intercept": 1.0, "x": DATA["x"]})
    with pytest.raises(ValueError):
        fit_lmm(X, DATA["y"], DATA["program"], ["slope"])
    y = DATA["y"].copy()
    y.iloc[0] = np.nan
    with pytest.raises(ValueError):
        fit_lmm(X, y, DATA["program"], ["x"])


def test_mirror_image_is_canonicalised_not_clipped():
    """A negated column of T (or group θ) gives the same criterion; the fit must keep the model."""
    from pipeline.fit.lmm import _Problem

    X = pd.DataFrame({"intercept": 1.0, "x": DATA["x"]}).to_numpy()
    prob = _Problem(
        X,
        DATA["y"].to_numpy(),
        DATA["program"].to_numpy(),
        [0, 1],
        {"trial": DATA["trial"].to_numpy()},
        np.ones(len(DATA)),
        "unstructured",
    )
    theta = np.array([0.6, 0.3, 1.2, 0.5])  # T = [[0.6, 0], [0.3, 1.2]], trial 0.5
    mirror = np.array([-0.6, -0.3, 1.2, -0.5])  # first column and the trial θ negated
    assert prob.reml(mirror) == pytest.approx(prob.reml(theta))
    np.testing.assert_allclose(prob.canonical(mirror), theta)


def test_coefficient_covariance_matches_the_mixed_model_equations():
    """σ² C M⁻¹ Cᵀ against the textbook MME inverse with G and R written out (diagonal G here)."""
    f = fit("diagonal")
    X = np.column_stack([np.ones(len(DATA)), DATA["x"], DATA["d40"]])
    progs, trials = sorted(DATA["program"].unique()), sorted(DATA["trial"].unique())
    Zp = np.zeros((len(DATA), 2 * len(progs)))
    for i, (p, x) in enumerate(zip(DATA["program"], DATA["x"], strict=True)):
        k = progs.index(p)
        Zp[i, 2 * k], Zp[i, 2 * k + 1] = 1.0, x
    Zt = (DATA["trial"].to_numpy()[:, None] == np.array(trials)[None, :]).astype(float)
    Z = np.hstack([Zp, Zt])
    g = np.concatenate(
        [np.tile(np.diag(f.program_cov.to_numpy()), len(progs)), np.full(len(trials), f.group_var["trial"])]
    )
    C = np.block([[X.T @ X, X.T @ Z], [Z.T @ X, Z.T @ Z + f.sigma2 * np.diag(1 / g)]])
    Cinv = f.sigma2 * np.linalg.inv(C)
    p = progs[3]
    k = progs.index(p)
    L = np.zeros((3, 3 + Z.shape[1]))
    L[:, :3] = np.eye(3)
    L[0, 3 + 2 * k] = 1.0
    L[1, 3 + 2 * k + 1] = 1.0
    np.testing.assert_allclose(f.coefficient_cov[p].to_numpy(), L @ Cinv @ L.T, rtol=1e-6, atol=1e-12)
