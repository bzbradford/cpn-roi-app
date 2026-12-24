"""The leave-one-year-out validation's pure parts (pipeline/validate.py), on small synthetic data."""

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from pipeline import validate as v
from pipeline.fit import prepare


def test_year_folds_hold_out_each_year_once():
    years = np.array([2021, 2019, 2021, 2020, 2019])
    folds = v.year_folds(years)
    assert [f[0] for f in folds] == [2019, 2020, 2021]
    for year, train, test in folds:
        assert (test == (years == year)).all()
        assert (train == ~test).all()
    assert sum(f[2].sum() for f in folds) == len(years)


def test_clustered_mean_singletons_give_the_usual_se():
    x = np.array([1.0, 2.0, 4.0, 7.0])
    m, se, k = v.clustered_mean(x, np.arange(4))
    assert m == pytest.approx(3.5)
    assert se == pytest.approx(x.std(ddof=1) / 2)
    assert k == 4


def test_clustered_mean_one_cluster_has_no_se_and_nan_is_dropped():
    m, se, k = v.clustered_mean(np.array([1.0, np.nan, 3.0]), np.array(["a", "a", "a"]))
    assert m == 2.0 and k == 1 and np.isnan(se)


def test_clustered_mean_counts_a_cluster_once():
    # two clusters with opposite sums: the SE reflects 2 clusters, not 4 rows
    m, se, k = v.clustered_mean(np.array([1.0, 1.0, -1.0, -1.0]), np.array([0, 0, 1, 1]))
    assert m == 0 and k == 2
    assert se == pytest.approx(np.sqrt(2 * (2**2 + 2**2)) / 4)


def test_predictive_z_adds_the_three_variances():
    z = v.predictive_z(0.05, 0.02, 0.0001, 0.0004, 0.0004)
    assert z == pytest.approx(0.03 / 0.03)


def test_coverage_of_central_intervals():
    z = np.array([0.0, 1.0, 2.0, 3.0, np.nan])
    c = v.coverage(z, (0.5, 0.8, 0.95))
    assert c[0.5] == 0.25  # |z| ≤ 0.674
    assert c[0.8] == 0.5  # ≤ 1.28
    assert c[0.95] == 0.5  # ≤ 1.96


def test_brier_and_skill():
    y = np.array([1.0, 0.0, 1.0, 0.0])
    assert v.brier(y, y) == 0
    assert v.brier_skill(y, y, np.full(4, 0.5)) == 1.0
    assert v.brier_skill(np.full(4, 0.5), y, np.full(4, 0.5)) == 0.0
    assert v.brier_skill(1 - y, y, np.full(4, 0.5)) < 0


def test_climatology_uses_the_class_and_falls_back_to_all():
    tb = np.array([0.01, 0.03, 0.05, 0.10])
    tc = np.array([0, 0, 1, 1])
    out = v.climatology(tb, tc, np.array([0.02, 0.06, 0.04]), np.array([0, 1, 2]))
    assert out.tolist() == [
        0.5,
        0.5,
        0.5,
    ]  # class 0 above 0.02; class 1 above 0.06; class 2 none: all above 0.04


def test_reliability_bins_and_the_miss_rule():
    rng = np.random.default_rng(0)
    n = 400
    p = np.r_[np.full(n, 0.75), np.full(n, 0.25)]
    trials = np.r_[np.arange(n) % 40, 100 + np.arange(n) % 40]
    y = np.r_[(rng.random(n) < 0.45), (rng.random(n) < 0.25)].astype(float)  # top bin overstated by 0.3
    t = v.reliability(p, y, trials).set_index("bin")
    assert t.loc["0.7–0.8", "rows"] == n and t.loc["0.7–0.8", "trials"] == 40
    assert t.loc["0.7–0.8", "misses"]
    assert not t.loc["0.2–0.3", "misses"]
    # too few rows: reported, not judged
    t2 = v.reliability(p[:10], y[:10], trials[:10])
    assert not t2["judged"].any() and not t2["misses"].any()


def test_reliability_puts_one_in_the_last_bin():
    t = v.reliability(np.array([1.0, 0.0]), np.array([1.0, 0.0]), np.array([0, 1]))
    assert t["bin"].tolist() == ["0.0–0.1", "0.9–1.0"]


def test_reliability_year_clustered_se_is_beside_the_trial_clustered_one():
    """Review C, R3: trials of a year share its deviation, so the SE over years is the larger; the miss
    rule keeps the trial-clustered SE (the criteria were set before the results)."""
    rng = np.random.default_rng(1)
    years = np.repeat(np.arange(6), 100)
    trials = np.repeat(np.arange(60), 10)
    shift = np.array([-0.3, -0.3, 0.0, 0.0, 0.1, 0.1])[years]  # two bad years
    p = np.full(600, 0.75)
    y = (rng.random(600) < 0.75 + shift).astype(float)
    plain = v.reliability(p, y, trials)
    assert "se_year" not in plain.columns
    t = v.reliability(p, y, trials, year=years).iloc[0]
    assert t["years"] == 6 and t["se_year"] > 1.5 * t["se"]
    assert t["se"] == plain.iloc[0]["se"] and t["misses"] == plain.iloc[0]["misses"]
    by = v.chance_by_year(p, y, years, trials)
    assert by["year"].tolist() == list(range(6)) and by["trials"].tolist() == [10] * 6
    assert by["gap"].to_numpy() == pytest.approx(by["paid"].to_numpy() - 0.75)
    g = v.year_gap(by["gap"].to_numpy())
    assert g["years"] == 6 and g["mean_gap"] == pytest.approx(y.mean() - 0.75)
    assert g["se"] == pytest.approx(by["gap"].std(ddof=1) / np.sqrt(6)) and g["z"] == g["mean_gap"] / g["se"]
    assert np.isnan(v.year_gap(np.array([0.1]))["se"])
    thr = pd.DataFrame({"p_obs": p, "paid": y, "year": years, "trial_id": trials})
    b = v.bins_by_year(thr, ["0.7–0.8"])
    assert len(b) == 6 and b["paid"].to_numpy() == pytest.approx(by["paid"].to_numpy())
    assert v.bins_by_year(thr, []).empty


def test_published_field_var_is_the_parameter_files_closed_form():
    from cpn_roi.params import FieldSd

    spec = {"input": "severity", "k": 1.0, "log_variance": [-9.0, 1.2, 0.05]}
    var = v.published_field_var({"field_sd": spec})
    f = FieldSd(**spec)
    s = np.array([0.0, 0.4, 5.0, 37.2])
    assert var(s) == pytest.approx([f.at(float(x)) ** 2 for x in s])


def test_deconvolve_recovers_bias_and_spread_through_plot_noise():
    rng = np.random.default_rng(1)
    n = 200_000
    tau = np.full(n, 0.03)
    v0 = rng.uniform(0.0005, 0.003, n)
    true = rng.normal(0.01, 1.5 * tau)  # true residual: bias 0.01, SD 1.5 τ
    resid = true + rng.normal(0, np.sqrt(v0))
    b, k = v.deconvolve(resid, v0, tau**2)
    assert b == pytest.approx(0.01, abs=5e-4)
    assert k == pytest.approx(1.5, abs=0.02)


def test_deconvolve_noise_only_gives_zero_spread():
    rng = np.random.default_rng(2)
    v0 = np.full(5000, 0.002)
    _b, k = v.deconvolve(rng.normal(0, np.sqrt(v0) * 0.9), v0, np.full(5000, 0.001))
    assert k == 0.0


def test_implied_chance_is_the_published_chance_without_bias_and_kappa_one():
    pred, c, tau = np.array([0.02, 0.05]), np.array([0.03, 0.03]), np.array([0.02, 0.04])
    assert v.implied_chance(pred, c, tau, 0.0, 1.0) == pytest.approx(norm.sf(c, pred, tau))
    assert v.implied_chance(pred, c, tau, 0.0, 0.0).tolist() == [0.0, 1.0]  # a step without spread


def test_posterior_chance_averages_to_the_prior_chance_under_the_model():
    rng = np.random.default_rng(3)
    n = 200_000
    pred, tau2, v0, c = 0.03, 0.02**2, 0.04**2, 0.04
    obs = rng.normal(pred, np.sqrt(tau2), n) + rng.normal(0, np.sqrt(v0), n)
    post = v.posterior_chance(obs, np.full(n, pred), np.full(n, tau2), np.full(n, v0), np.full(n, c))
    assert post.mean() == pytest.approx(norm.sf(c, pred, np.sqrt(tau2)), abs=0.003)
    # without plot noise it is the indicator
    assert v.posterior_chance(
        np.array([0.05, 0.03]), np.zeros(2), np.full(2, tau2), np.full(2, 1e-14), 0.04
    ).round(6).tolist() == [1.0, 0.0]


def test_year_test():
    r = v.year_test(np.array([0.02, -0.02, 0.0]), np.array([0.01, 0.01, 0.01]))
    assert r["z"] == pytest.approx([2.0, -2.0, 0.0])
    assert r["chi2"] == pytest.approx(8.0) and r["df"] == 3
    assert r["p"] == pytest.approx(0.0460, abs=1e-3)
    assert r["extra_year_sd"] == pytest.approx(np.sqrt((0.0004 * 2 + 0 - 3 * 0.0001) / 3))
    assert v.year_test(np.array([0.001]), np.array([0.01]))["extra_year_sd"] == 0.0


def test_bootstrap_trials_is_seeded_and_brackets_the_mean():
    x = np.repeat(np.arange(10.0), 3)
    trials = np.repeat(np.arange(10), 3)

    def stat(w):
        return float((w * x).sum() / w.sum())

    lo, hi = v.bootstrap_trials(stat, trials, reps=300)
    assert lo < 4.5 < hi
    assert (lo, hi) == v.bootstrap_trials(stat, trials, reps=300)


def test_frozen_trend_patches_and_restores():
    orig = prepare.benefit_sampling_cov
    seen = {}

    def spy(df, *a, trend=None, **k):
        seen["trend"] = trend

    prepare.benefit_sampling_cov = spy
    try:
        with v.frozen_trend(True):
            prepare.benefit_sampling_cov(pd.DataFrame())
            assert seen["trend"] is True
            prepare.benefit_sampling_cov(pd.DataFrame(), trend=False)  # an explicit choice wins
            assert seen["trend"] is False
        assert prepare.benefit_sampling_cov is spy
    finally:
        prepare.benefit_sampling_cov = orig


def test_criteria_constants_match_the_recorded_criteria():
    # the criteria were set before the first run; these constants must not drift from the write-up
    assert (v.MIN_JUDGED, v.BIAS_POINTS, v.BIAS_SE) == (10, 0.01, 2.0)
    assert (v.COVER_95, v.COVER_80, v.Z2_RANGE) == ((0.90, 0.98), (0.72, 0.88), (0.5, 2.0))
    assert (v.BSS_MIN, v.BIN_MIN_ROWS, v.BIN_MIN_TRIALS, v.BIN_TOL, v.BIN_SE) == (0.0, 30, 10, 0.15, 2.0)
    assert (v.CHANCE_TOL, v.CHANCE_P, v.YEAR_P, v.YEAR_Z_2026) == (0.10, 0.05, 0.05, 2.0)
    assert v.SERVED_AT == {"inoculated": 0.0}  # D47
    assert v.THRESHOLD_GRID == (0.02, 0.04, 0.06, 0.08)


# ── C4 against its distribution under the model, on the rows predicted as served (D47) ──


def _chance_rows(n=120, per_trial=4, seed=5, bias=0.0):
    """Held-out rows of one class whose plot noise is three times the field SD, as corn's low class."""
    rng = np.random.default_rng(seed)
    tau, v0 = np.full(n, 0.017), np.full(n, 0.057**2)
    trial = np.repeat(np.arange(n // per_trial), per_trial)
    Sigma = np.diag(v0) + 0.017**2 * (trial[:, None] == trial[None, :])
    draws = v.simulate_residuals(Sigma, 2020)
    pred, c = rng.uniform(0.0, 0.03, n), np.full(n, 0.03)
    resid = v.simulate_residuals(Sigma, 1999, draws=1)[:, 0] + bias
    return pd.DataFrame(
        {"threshold": "program cost", "row": np.arange(n), "served": True, "env": trial, "class": 0, "c": c,
         "trial_id": trial, "pred": pred, "tau": tau, "var_sampling": v0, "resid": resid,
         "p_pub": norm.sf(c, pred, tau), "p_post": 0.3, "paid": 0.0}
    ), draws  # fmt: skip


def _st():
    return v.Setup("x", pd.DataFrame(), None, None, [], {}, 900.0, ("trial_id",), [5.0], ["low", "high"], False,
                   "", lambda s: s, "v")  # fmt: skip


def test_simulated_residuals_have_the_covariance_and_do_not_depend_on_the_order():
    Sigma = np.array([[4.0, 1.0], [1.0, 2.0]])
    a = v.simulate_residuals(Sigma, 2021, draws=40000)
    assert np.cov(a) == pytest.approx(Sigma, abs=0.1)
    assert (a == v.simulate_residuals(Sigma, 2021, draws=40000)).all()
    assert (a != v.simulate_residuals(Sigma, 2022, draws=40000)).any()


def test_null_gaps_are_the_gap_of_each_simulated_year():
    t, draws = _chance_rows()
    null = v.null_gaps(t["pred"], t["c"], t["tau"], t["var_sampling"], t["p_pub"], draws[:, :3])
    for k in range(3):
        b, kap = v.deconvolve(draws[:, k].astype(float), t["var_sampling"], t["tau"] ** 2)
        gap = t["p_pub"].mean() - v.implied_chance(t["pred"], t["c"], t["tau"], b, kap).mean()
        assert null[k] == pytest.approx(gap, abs=1e-6)


def test_a_correct_models_gap_often_passes_the_old_limit_but_rarely_the_new_one():
    t, draws = _chance_rows()
    null = v.null_gaps(t["pred"], t["c"], t["tau"], t["var_sampling"], t["p_pub"], draws)
    assert (np.abs(null) > v.CHANCE_TOL).mean() > 0.4
    assert np.mean([v.null_p(g, null) < 0.05 for g in null[:1000]]) < 0.07


def test_null_p_is_two_sided_and_never_zero():
    null = np.linspace(-1, 1, 999)
    assert v.null_p(5.0, null) == pytest.approx(2 / 1000)
    assert v.null_p(-5.0, null) == pytest.approx(2 / 1000)
    assert v.null_p(0.0, null) == pytest.approx(1.0, abs=0.01)


def test_the_chance_table_leaves_out_rows_not_predicted_as_served():
    t, draws = _chance_rows()
    odd = t["trial_id"] % 2 == 1
    out = v.chance_table(t.assign(served=~odd, p_pub=np.where(odd, 1.0, t["p_pub"])), _st(), draws)
    low = out.set_index("class").loc["low"]
    assert low["rows"] == 60 and low["environments"] == 15
    assert low["published"] == pytest.approx(t.loc[~odd, "p_pub"].mean())


def test_c3_scores_the_2026_trials_as_served_and_the_earlier_years_whole():
    assert v.C3_SERVED_FROM == 2026  # registered before the 2026 corn export was opened (D47)
    t = pd.DataFrame({"year": [2025, 2025, 2026, 2026], "served": [True, False, True, False]})
    assert v.c3_rows(t).index.tolist() == [0, 1, 2]


def test_as_served_is_natural_infection():
    assert v.as_served(pd.DataFrame({"x:inoculated": [0.0, 1.0]})).tolist() == [True, False]
    assert v.as_served(pd.DataFrame({"x:interval_unlabelled": [0.0, 1.0]})).tolist() == [True, True]


@pytest.mark.parametrize(
    ("gap", "p", "environments", "passes"),
    [(0.2, 0.2, 30, True), (0.2, 0.01, 30, False), (0.05, 0.001, 30, True), (0.2, 0.01, 9, True)],
)
def test_c4_fails_a_gap_beyond_the_limit_and_beyond_a_correct_model(gap, p, environments, passes):
    pc = [{"group": c, "environments": 30, "bias": 0.0, "bias_se": 0.01} for c in ("low", "high")]
    ch = [
        {"class": "low", "gap": gap, "null_p": p, "environments": environments},
        {"class": "high", "gap": 0.0, "null_p": 1.0, "environments": 30},
    ]
    res = {
        "point_by_class": pc,
        "spread_by_class": [{"group": c, "environments": 30, "z2": 1.0} for c in ("low", "high")],
        "spread_all": [{"cover95": 0.95, "cover80": 0.8}],
        "brier_all": [{"skill": 0.05}],
        "reliability": [{"bin": "0.1–0.2", "misses": False}],
        "chance_by_class": ch,
        "year_test": {"p": 0.5, "z": [0.1]},
    }
    j = v.judge(_st(), res)
    assert j["C4"]["pass"] is passes
    assert j["verdict"] == ("pass" if passes else "fail")


# ── D35: challenger against incumbent (R3) and held-out calibration (R5) ──


def test_trial_log_density_is_the_joint_normal_by_trial():
    from scipy.stats import multivariate_normal

    d = pd.DataFrame({"trial_id": ["a", "a", "b"], "resid": [0.01, -0.02, 0.03]})
    Sigma = np.array([[0.001, 0.0004, 0.0003], [0.0004, 0.002, 0.0], [0.0003, 0.0, 0.0015]])
    t = v.trial_log_density(d, Sigma).set_index("trial_id")
    assert t.loc["a", "log_density"] == pytest.approx(
        multivariate_normal(np.zeros(2), Sigma[:2, :2]).logpdf([0.01, -0.02])
    )
    assert t.loc["b", "log_density"] == pytest.approx(norm.logpdf(0.03, 0, np.sqrt(0.0015)))
    assert list(t["rows"]) == [2, 1]


def _run(crop, scores, passes):
    j = {c: {"pass": p} for c, p in zip(("C1", "C2", "C3", "C4", "C5"), passes, strict=True)}
    return {
        "crop": crop,
        "judgement": j,
        "trial_scores": [{"year": y, "trial_id": t, "log_density": s} for (y, t), s in scores.items()],
    }


def test_compare_runs_pairs_by_trial_and_credits_a_fix():
    keys = [(2020, f"t{i}") for i in range(10)]
    inc = _run("corn", dict(zip(keys, np.zeros(10), strict=True)), [True, True, False, False, True])
    gains = np.linspace(0.1, 1.9, 10)
    ch = _run("corn", dict(zip(keys, gains, strict=True)), [True, True, True, False, True])
    c = v.compare_runs(inc, ch)
    assert c["trials"] == 10
    assert c["gain"] == pytest.approx(gains.sum())
    assert c["gain_se"] == pytest.approx(np.sqrt(10) * gains.std(ddof=1))
    assert c["fixes"] == ["C3"] and c["adds"] == [] and c["fixes_failure"]
    assert c["incumbent_exceptions"] == v.INCUMBENT_EXCEPTIONS["corn"]
    assert v.form_verdict(c) == "challenger"  # 2 SE or more


def test_form_verdict_ties_and_the_fix_tie_break():
    base = {"gain": 1.0, "gain_se": 2.0, "fixes": [], "adds": [], "fixes_failure": False}
    assert v.form_verdict(base) == "tie"
    assert v.form_verdict(base | {"fixes": ["C4"], "fixes_failure": True}) == "challenger"
    assert v.form_verdict(base | {"adds": ["C2"]}) == "incumbent"
    # a fix never outweighs a clear loss
    assert v.form_verdict(base | {"gain": -5.0, "fixes": ["C4"], "fixes_failure": True}) == "incumbent"


def test_heldout_calibration_counts_each_environment_once():
    st = v.Setup("x", pd.DataFrame(), None, None, [], {}, 900.0, ("trial_id",), [5.0], ["low", "high"], False,
                 "", lambda s: s, "v")  # fmt: skip
    rows = []
    for k in range(12):
        for _ in range(3):
            obs = 0.03 + 0.001 * k
            rows.append({"fold": 2020 + k % 3, "env": f"e{k}", "class": k % 2, "yield_benefit": obs,
                         "pred": 0.02, "yield_check": 200.0, "yield_treated": 200.0 * (1 + obs)})  # fmt: skip
    t = v.heldout_calibration(pd.DataFrame(rows), st).set_index("class")
    assert t.loc["low", "environments"] == 6
    assert t.loc["low", "gap"] == pytest.approx(np.mean([0.01 + 0.001 * k for k in range(0, 12, 2)]))
    assert t.loc["low", "gap_dollars"] == pytest.approx(t.loc["low", "gap"] * 900)


def test_heldout_calibration_on_the_log_scale_includes_the_plot_noise():
    """e^y − 1 averages to e^{η + (τ² + v)/2} − 1 over plots, not the field's lognormal mean alone."""
    st = v.Setup("x", pd.DataFrame(), None, None, [], {}, 900.0, ("trial_id",), [5.0], ["low", "high"], False,
                 "", lambda s: s, "v")  # fmt: skip
    rng = np.random.default_rng(0)
    eta, tau2, var = 0.03, 0.0004, 0.0025
    y = eta + rng.normal(0, np.sqrt(tau2 + var), 40000)
    d = pd.DataFrame({"fold": 2020, "env": "e0", "class": 0, "yield_benefit": y, "obs_p": np.expm1(y),
                      "pred": eta, "pred_p": np.expm1(eta + tau2 / 2),
                      "pred_p_plots": np.expm1(eta + (tau2 + var) / 2),
                      "yield_check": 200.0, "yield_treated": 200.0 * np.exp(y)})  # fmt: skip
    t = v.heldout_calibration(d, st).set_index("class")
    assert abs(t.loc["low", "gap"]) < 0.0003  # without the plot noise's term the gap would be +0.0013
    assert np.expm1(eta + (tau2 + var) / 2) - np.expm1(eta + tau2 / 2) > 0.0012
