"""The Bayesian comparison model (pipeline/fit/bayes.py): the predictive helpers always; the sampler against
the REML meta-analytic fit on synthetic data only when the `bayes` dependency group is installed
(`uv sync --group bayes`), since NumPyro is not in the default environment."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm, t

from pipeline.fit import bayes, prepare
from pipeline.fit.oracle.make_data import make_meta


def test_mixture_of_one_is_the_normal():
    assert bayes.mixture_quantile(0.975, np.array([0.1]), np.array([0.2])) == pytest.approx(
        0.1 + 0.2 * norm.ppf(0.975), abs=1e-9
    )


def test_predictive_with_fixed_parameters_is_the_closed_form():
    means, sds = np.full(50, 0.03), np.full(50, 0.05)
    out = bayes.predictive(means, sds, threshold=0.02)
    assert out["p"] == pytest.approx(norm.sf(0.02, 0.03, 0.05))
    assert out["p_normal"] == pytest.approx(out["p"])
    assert out["lo95"] == pytest.approx(0.03 - bayes.Z95 * 0.05, abs=1e-9)
    assert out["sd"] == pytest.approx(0.05)


def _posterior(sd_group, sd_resid, nu=None) -> bayes.Posterior:
    shape = (1, len(sd_group))
    return bayes.Posterior(
        beta=np.zeros((*shape, 1)),
        sd_program=np.zeros((*shape, 0)),
        u_program=np.zeros((*shape, 1, 0)),
        sd_groups=np.asarray(sd_group, float).reshape(*shape, 1),
        sd_resid=np.asarray(sd_resid, float).reshape(shape),
        group_effects=[],
        divergences=0,
        seconds=0.0,
        nu=None if nu is None else np.asarray(nu, float).reshape(*shape, 1),
    )


def test_student_t_field_mixture():
    # a t trial effect with no residual: the mixture's tail is the t's
    post = _posterior([0.05], [1e-9], nu=[4.0])
    sds = post.field_sds()
    assert sds.shape == (1, bayes.T_GRID)
    p = bayes.predictive(np.zeros(1), sds, threshold=0.1)["p"]
    assert p == pytest.approx(t.sf(2.0, 4), rel=2e-3)
    # very large nu: back to the normal
    big = _posterior([0.05], [0.02], nu=[1e6]).field_sds()
    assert np.allclose(big, np.hypot(0.05, 0.02), rtol=3e-3)
    assert _posterior([0.05], [0.02]).field_sds().shape == (1, 1)


def test_range_of():
    assert bayes.range_of(np.ones(5)) == 1.0
    assert bayes.range_of(np.array([0.0, 1.0, 1.0])) == 1.0
    assert bayes.range_of(np.linspace(-1, 1, 101)) == pytest.approx(0.96)


def test_sampler_agrees_with_reml_on_synthetic_data():
    pytest.importorskip("numpyro")
    d = make_meta()
    prob = bayes.Problem(
        design=pd.DataFrame({"intercept": 1.0, "x": d["x"], "d40": d["d40"]}),
        y=d["y"].to_numpy(float),
        programs=d["program"].to_numpy(),
        random=["intercept", "x"],
        groups={"trial": d["trial_id"].to_numpy()},
        sampling=prepare.benefit_sampling_cov(d),
    )
    fit = bayes.reml(prob)
    t0 = time.perf_counter()
    post = bayes.sample(prob, bayes.default_priors(prob), seed=1, chains=2, warmup=400, draws=400)
    assert time.perf_counter() - t0 < 60
    beta = post.flat(post.beta)
    # the data are informative and the priors weak: the posterior centres on the REML estimates
    for j, term in enumerate(prob.fixed):
        assert abs(beta[:, j].mean() - fit.beta[term]) < 0.5 * beta[:, j].std(), term
        assert beta[:, j].std() == pytest.approx(np.sqrt(fit.cov_beta.loc[term, term]), rel=0.3), term
    # the true trial SD is 0.03; REML's estimate sits inside the posterior's 95% interval, near its median
    trial = post.flat(post.sd_groups)[:, 0]
    lo, med, hi = np.quantile(trial, [0.025, 0.5, 0.975])
    assert lo < np.sqrt(fit.group_var["trial"]) < hi
    assert lo < 0.03 < hi
    assert med == pytest.approx(np.sqrt(fit.group_var["trial"]), rel=0.25)
    diag = bayes.diagnostics({"beta": post.beta, "sd_groups": post.sd_groups, "sd_resid": post.sd_resid})
    assert diag["rhat"].max() < 1.05
    assert post.divergences <= 5
