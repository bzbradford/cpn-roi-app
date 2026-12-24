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


def _problem(d: pd.DataFrame, design_groups: bool = False) -> bayes.Problem:
    """The synthetic trials as a problem: the trial grouping (the only one in the data's truth), and with
    `design_groups` a year, a site and a program × year grouping that the truth does not have."""
    groups = {"trial": d["trial_id"].to_numpy()}
    if design_groups:
        t = d["trial_id"].str[1:].astype(int)
        groups["year"] = ("Y" + (t % 5).astype(str)).to_numpy()
        groups["site"] = ("S" + (t % 7).astype(str)).to_numpy()
        groups["program_year"] = (d["program"] + "|" + groups["year"]).to_numpy()
    return bayes.Problem(
        design=pd.DataFrame({"intercept": 1.0, "x": d["x"], "d40": d["d40"]}),
        y=d["y"].to_numpy(float),
        programs=d["program"].to_numpy(),
        random=["intercept", "x"],
        groups=groups,
        sampling=prepare.benefit_sampling_cov(d),
    )


def test_default_priors_scales():
    prob = _problem(make_meta(), design_groups=True)
    pri = bayes.default_priors(prob)
    assert (pri.total, pri.resid, pri.concentration, pri.groups) == (0.1, 0.1, 0.5, None)
    assert bayes.default_priors(prob, 2.0).total == 0.2  # every SD prior's scale
    assert np.allclose(bayes.default_priors(prob, 2.0).program, 2 * pri.program)
    het = bayes.default_priors(prob, het_scale=0.5)  # the heterogeneity's alone
    assert (het.total, het.resid) == (0.05, 0.05) and np.allclose(het.program, pri.program)
    prog = bayes.default_priors(prob, program_scale=2.0)  # the program SDs' alone
    assert prog.total == 0.1 and np.allclose(prog.program, 2 * pri.program)
    recorded = pri.to_dict(prob)
    assert recorded["groups_total_sd_halfnormal"] == 0.1 and recorded["groups_share_dirichlet"] == 0.5
    assert recorded["groups"] == ["trial", "year", "site", "program_year"]
    assert "after seeing" in recorded["groups_prior_chosen"]  # a post hoc choice, recorded as such
    old = bayes.default_priors(prob, per_component=True)
    assert old.groups.tolist() == [0.1] * 4 and "group_sd_halfnormal" in old.to_dict(prob)


@pytest.mark.slow
def test_groupings_split_one_total_in_the_prior():
    """Review C, R1: the groupings divide one total SD, so however many there are, their prior variance
    together is the total's; with a prior per grouping (the earlier model) every grouping added its own."""
    pytest.importorskip("numpyro")
    import jax
    from numpyro.infer import Predictive

    def group_variance(prob, pri):
        draws = Predictive(bayes._model, num_samples=4000)(jax.random.PRNGKey(0), bayes.arrays(prob), pri)
        sds = np.stack([np.asarray(draws[f"sd_group_{g}"]) for g in range(len(prob.groups))], -1)
        return draws, (sds**2).sum(-1)

    d = make_meta()
    one, four = _problem(d), _problem(d, design_groups=True)
    draws, var = group_variance(four, bayes.default_priors(four))
    assert np.allclose(var, np.asarray(draws["sd_total"]) ** 2)  # the SDs' squares sum to the total's
    assert np.allclose(np.asarray(draws["shares"]).sum(-1), 1.0)
    assert var.mean() == pytest.approx(0.1**2, rel=0.1)  # a half-normal(0.1)'s mean square
    draws, var = group_variance(one, bayes.default_priors(one))  # one grouping: it is the total
    assert np.allclose(var, np.asarray(draws["sd_total"]) ** 2) and "shares" not in draws
    assert var.mean() == pytest.approx(0.1**2, rel=0.1)
    _, var = group_variance(four, bayes.default_priors(four, per_component=True))
    assert var.mean() == pytest.approx(4 * 0.1**2, rel=0.1)


@pytest.mark.slow
def test_groupings_the_data_cannot_estimate_add_little_variance():
    """Review C, R1, on few trials (18): adding three groupings that are not in the data's truth leaves the
    field SD near the trial-only model's under the prior on the total, and inflates it under a prior per
    grouping (the published field SD of soybean and alfalfa before the change)."""
    pytest.importorskip("numpyro")
    d = make_meta()
    d = d[d["trial_id"].str[1:].astype(int) < 18].reset_index(drop=True)

    def rms(prob, **kw):
        post = bayes.sample(prob, bayes.default_priors(prob, **kw), seed=1, chains=2, warmup=400, draws=400)
        assert post.divergences <= 5
        return float(np.sqrt((post.field_sd**2).mean()))

    trial_only = rms(_problem(d))
    total = rms(_problem(d, design_groups=True))
    per_grouping = rms(_problem(d, design_groups=True), per_component=True)
    assert total < 1.2 * trial_only
    assert per_grouping > 1.3 * trial_only


@pytest.mark.slow
def test_sampler_agrees_with_reml_on_synthetic_data():
    pytest.importorskip("numpyro")
    d = make_meta()
    prob = _problem(d)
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


@pytest.mark.slow
def test_random_slope_priors_and_sampler():
    """D30: a random slope on x by trial. Its prior scales with the heterogeneity's (0.1 / r_x), is recorded,
    and the sampler's posterior covers REML's estimate; the slopes' variance per draw at a covariate is
    σ_s² · x²."""
    d = make_meta()
    prob = _problem(d)
    prob.slopes = {"trial × x": (d["trial_id"].to_numpy(), "x")}
    pri = bayes.default_priors(prob)
    r = bayes.range_of(d["x"].to_numpy())
    assert pri.slopes.tolist() == pytest.approx([0.1 / r])
    assert bayes.default_priors(prob, het_scale=2.0).slopes.tolist() == pytest.approx([0.2 / r])
    assert pri.to_dict(prob)["slope_sd_halfnormal"] == {"trial × x": pytest.approx(0.1 / r)}
    fit = bayes.reml(prob)
    assert set(fit.slope_var) == {"trial × x"}
    pytest.importorskip("numpyro")
    post = bayes.sample(prob, pri, seed=1, chains=2, warmup=400, draws=400)
    assert post.divergences <= 5 and post.sd_slopes.shape == (2, 400, 1)
    lo, hi = np.quantile(post.flat(post.sd_slopes)[:, 0], [0.025, 0.975])
    assert lo < np.sqrt(fit.slope_var["trial × x"]) < hi
    v = post.slope_var_at([0.2])
    assert np.allclose(v, post.flat(post.sd_slopes)[:, 0] ** 2 * 0.04)
