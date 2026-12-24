"""Response forms, their selection and pressure classes (pipeline/fit/response.py); moderated sampling
variances (prepare.moderation) and the meta model's ML criterion. Synthetic data, seeded."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import linalg, stats

from pipeline.fit import prepare, published, response
from pipeline.fit.meta import SamplingCov, fit_meta


def synthetic(seed: int = 1, trials: int = 30, levels=(0.0, 0.02, 0.05), slope: float = 0.0) -> pd.DataFrame:
    """Trials with a non-treated severity, three programs each, benefits around a class level (+ slope ·
    disease_diff), a trial effect and known sampling variances."""
    rng = np.random.default_rng(seed)
    rows = []
    for t in range(trials):
        sev = float(rng.choice([0.5, 3.0, 12.0, 30.0]))
        level = levels[int(np.searchsorted([1.0, 10.0], sev, side="right"))]
        u = rng.normal(0, 0.01)
        for p in ("A", "B", "C"):
            dd = sev * rng.uniform(0.3, 0.7) / 100
            v = rng.uniform(0.0002, 0.0008)
            rows.append(
                {
                    "trial_id": f"t{t}",
                    "published": p,
                    "severity_check": sev,
                    "disease_diff": dd,
                    "v": v,
                    "yield_benefit": level + slope * dd + u + rng.normal(0, np.sqrt(v)),
                }
            )
    return pd.DataFrame(rows)


def diag_v0(d: pd.DataFrame) -> SamplingCov:
    n = len(d)
    return SamplingCov(
        [np.array([i]) for i in range(n)], [np.array([[v]]) for v in d["v"]], np.zeros(n, bool)
    )


# ── moderated variances ──


def test_moderation_recovers_the_prior():
    rng = np.random.default_rng(3)
    s02, d0, n = 0.004, 6.0, 4000
    sigma2 = s02 * d0 / rng.chisquare(d0, n)
    d = rng.integers(4, 40, n).astype(float)
    s2 = sigma2 * rng.chisquare(d) / d
    e_s02, e_d0 = prepare.moderate(s2, d)
    assert e_s02 == pytest.approx(s02, rel=0.08)
    assert e_d0 == pytest.approx(d0, rel=0.25)


def test_moderation_without_spread_is_the_pooled_value():
    rng = np.random.default_rng(4)
    d = np.full(500, 20.0)
    s2 = 0.01 * rng.chisquare(d) / d  # one true variance: the spread is the χ² alone
    e_s02, e_d0 = prepare.moderate(s2, d)
    assert e_s02 == pytest.approx(0.01, rel=0.05)
    assert e_d0 > 100  # a very large prior df (∞ when the sample spread falls below the χ²'s)


def test_moderation_shrinks_by_df_and_imputes_df_for_means_only_units():
    rng = np.random.default_rng(5)
    units = []
    for i in range(40):
        c = 100.0
        df = float(rng.choice([3, 30]))
        mse = c**2 * 0.005 * rng.uniform(0.3, 3.0)
        units.append({"trial_id": f"u{i}", "yield_check": c, "yield_mse": mse, "yield_df": df,
                      "yield_check_n": 4, "yield_treated": 105.0, "yield_treated_n": 4})  # fmt: skip
    units.append({"trial_id": "means", "yield_check": 100.0, "yield_mse": 200.0, "yield_df": np.nan,
                  "yield_check_n": 4, "yield_treated": 103.0, "yield_treated_n": 4})  # fmt: skip
    d = pd.DataFrame(units)
    m = prepare.moderation(d, scale="row")
    u = m.units.set_index("trial_id")
    assert u.loc["means", "df_imputed"] and u.loc["means", "df"] == 3  # (4 − 1) × 1 row
    s02 = m.s02
    for _, r in u.iterrows():  # between its own value and the prior, closer to its own with more df
        lo, hi = sorted([r["s2"], s02])
        assert lo - 1e-12 <= r["s2_moderated"] <= hi + 1e-12
        w_own = r["df"] / (r["df"] + m.d0)
        assert r["s2_moderated"] == pytest.approx(w_own * r["s2"] + (1 - w_own) * s02)
    v = prepare.benefit_sampling_cov(d, variance="moderated", scale="row")
    assert v.var[-1] == pytest.approx(
        u.loc["means", "s2_moderated"] * (1 / 4 + 103.0**2 / (100.0**2 * 4)), rel=1e-9
    )


# ── the ML criterion and the leave-trial-out predictive ──


def test_ml_criterion_matches_the_dense_likelihood():
    d = synthetic(slope=0.2)
    X = pd.DataFrame({"intercept": 1.0, "dd": d["disease_diff"]})
    f = fit_meta(X, d["yield_benefit"], d["published"], ["intercept"], diag_v0(d), {"trial": d["trial_id"]},
                 method="ML")  # fmt: skip
    V = f.marginal_cov()
    Xv, y = X.to_numpy(), d["yield_benefit"].to_numpy()
    Vi = np.linalg.inv(V)
    b = np.linalg.solve(Xv.T @ Vi @ Xv, Xv.T @ Vi @ y)
    r = y - Xv @ b
    dense = np.linalg.slogdet(V)[1] + r @ Vi @ r + len(y) * np.log(2 * np.pi)
    assert f.reml == pytest.approx(dense, abs=1e-6)
    np.testing.assert_allclose(f.beta.to_numpy(), b, atol=1e-8)
    assert f.n_params == 2 + 3  # β, program intercept SD, trial SD, residual SD
    reml = fit_meta(X, y, d["published"], ["intercept"], diag_v0(d), {"trial": d["trial_id"]})
    assert reml.field_sd >= f.field_sd * 0.9  # ML shrinks variances; REML does not, much


def test_loto_matches_brute_force_conditioning():
    d = synthetic(trials=12, slope=0.3)
    X = pd.DataFrame({"intercept": 1.0, "dd": d["disease_diff"]})
    f = fit_meta(X, d["yield_benefit"], d["published"], ["intercept"], diag_v0(d), {"trial": d["trial_id"]})
    lo = response.loto(f).per_trial.set_index("trial")
    V, Xv, y = f.marginal_cov(), X.to_numpy(), d["yield_benefit"].to_numpy()
    for t in ["t0", "t5"]:
        k = (d["trial_id"] == t).to_numpy()
        o = ~k
        Vo_inv = np.linalg.inv(V[np.ix_(o, o)])
        A = Xv[o].T @ Vo_inv @ Xv[o]
        b = np.linalg.solve(A, Xv[o].T @ Vo_inv @ y[o])
        Vko = V[np.ix_(k, o)]
        mean = Xv[k] @ b + Vko @ Vo_inv @ (y[o] - Xv[o] @ b)
        H = Xv[k] - Vko @ Vo_inv @ Xv[o]
        C = V[np.ix_(k, k)] - Vko @ Vo_inv @ Vko.T + H @ np.linalg.solve(A, H.T)
        ls = stats.multivariate_normal(mean, C).logpdf(y[k])
        assert lo.loc[t, "log_score"] == pytest.approx(ls, abs=1e-7)
        assert lo.loc[t, "mean_error"] == pytest.approx((y[k] - mean).mean(), abs=1e-9)


def test_loto_leaves_out_a_trial_holding_a_level_alone():
    d = synthetic(trials=8)
    d["only"] = (d["trial_id"] == "t3").astype(float)
    X = pd.DataFrame({"intercept": 1.0, "only": d["only"]})
    f = fit_meta(X, d["yield_benefit"], d["published"], ["intercept"], diag_v0(d), {"trial": d["trial_id"]})
    pt = response.loto(f).per_trial.set_index("trial")
    assert np.isnan(pt.loc["t3", "log_score"]) and pt["log_score"].notna().sum() == 7


# ── forms ──


def test_step_form_levels_and_a_common_program_shift():
    d = synthetic(trials=40, levels=(0.0, 0.02, 0.06))
    f = response.fit_form(d, response.step_form([1.0, 10.0]), diag_v0(d))
    assert list(f.fixed) == ["class_0", "class_1", "class_2"]
    assert f.beta["class_0"] < f.beta["class_1"] < f.beta["class_2"]
    assert f.beta["class_2"] == pytest.approx(0.06, abs=0.01)
    shift = f.coefficients.sub(f.beta, axis=1)
    np.testing.assert_allclose(shift.to_numpy() - shift.to_numpy()[:, :1], 0, atol=1e-12)
    x = np.array([[0.0, 1.0, 0.0]])  # class 1
    m, se = f.predict("A", x)
    assert m[0] == pytest.approx(f.coefficients.loc["A", "class_1"])
    assert se[0] == pytest.approx(np.sqrt(f.coefficient_cov["A"].loc["class_1", "class_1"]))


def test_monotone_step_merges_a_falling_class():
    d = synthetic(trials=60, levels=(0.0, 0.05, 0.02), seed=2)
    f, cuts, notes = response.monotone_step(d, [1.0, 10.0], diag_v0(d))
    assert cuts == [1.0] and len(notes) == 1
    lv = [f.beta[c] for c in f.fixed]
    assert lv == sorted(lv)


def test_zero_terms_reads_as_the_linear_form():
    d = synthetic(slope=0.4)
    f = response.fit_form(d, response.origin_form(), diag_v0(d))
    z = response.zero_terms(f, ["intercept"])
    assert z.fixed == ["intercept", "disease_diff"]
    assert z.beta["intercept"] == 0 and z.beta["disease_diff"] == f.beta["disease_diff"]
    c = z.coefficient_cov["A"].to_numpy()
    assert c[0, 0] == 0 and c[0, 1] == 0
    m, se = z.predict("A", np.array([[1.0, 0.1]]))
    m0, se0 = f.predict("A", np.array([[0.1]]))
    assert m[0] == pytest.approx(m0[0]) and se[0] == pytest.approx(se0[0])


def test_choose_rule():
    t = pd.DataFrame(
        {
            "form": ["linear", "origin", "hinge", "step"],
            "fixed": [2, 1, 3, 4],
            "aic_ml": [-100.0, -86.0, -101.0, -60.0],
            "loto_vs_best": [-1.0, -11.0, 0.0, -40.0],
            "loto_vs_best_se": [2.0, 6.0, 0.0, 30.0],
        }
    )
    # origin and step are tied on the score but more than 4 AIC above; linear is the simpler of the rest
    assert response.choose(t) == "linear"
    t.loc[1, "aic_ml"] = -99.0
    assert response.choose(t) == "origin"
    t.loc[1, "loto_vs_best"] = -13.0  # now out on the score
    assert response.choose(t) == "linear"


# ── classes ──


def test_classes_are_left_closed_with_trial_means_as_representatives():
    np.testing.assert_array_equal(response.class_codes([0, 0.99, 1, 4.9, 5, 80], [1, 5]), [0, 0, 1, 1, 2, 2])
    d = pd.DataFrame({"trial_id": ["a", "a", "b", "c", "d"], "severity_check": [0.2, 0.4, 3.0, 4.0, 30.0]})
    pc = response.pressure_classes(d, [1, 5], ["None (under 1%)", "Low (1–5%)", "High (5% or more)"])
    assert pc.representative == pytest.approx([0.3, 3.5, 30.0])
    assert pc.trials == [1, 2, 1]
    c = pc.as_dict()["classes"]
    assert [x["id"] for x in c] == ["none", "low", "high"]
    assert c[0]["lower"] == 0 and c[-1]["upper"] is None


def one_severity(preds: pd.DataFrame) -> pd.DataFrame:
    """Class predictions whose class holds one severity: a single node, its SD the SE and field SD together."""
    sd = np.hypot(preds["se"], preds["field_sd"])
    return preds.assign(node_benefit=[np.array([b]) for b in preds["benefit"]],
                        node_sd=[np.array([s]) for s in sd])  # fmt: skip


def test_class_economics_is_the_normal_tail():
    preds = pd.DataFrame({"program": ["A", "B"], "class": ["x", "x"], "severity": [5.0, 5.0],
                          "benefit": [0.03, 0.01], "se": [0.01, 0.005], "field_sd": [0.03, 0.03]})  # fmt: skip
    e = published.class_economics(one_severity(preds), {"A": 20.0}, 900.0)
    assert list(e["program"]) == ["A"]  # a program without a cost is left out
    r = e.iloc[0]
    assert r["net"] == pytest.approx(900 * 0.03 - 20)
    assert r["p_breakeven"] == pytest.approx(stats.norm.sf(20 / 900, 0.03, np.hypot(0.01, 0.03)))
    assert r["net_hi95"] - r["net"] == pytest.approx(1.959963984540054 * 9.0)


def test_class_economics_on_the_log_scale_is_the_lognormal_mean():
    preds = pd.DataFrame({"program": ["A"], "class": ["x"], "severity": [5.0], "benefit": [0.03],
                          "se": [0.01], "field_sd": [0.03]})  # fmt: skip
    r = published.class_economics(one_severity(preds), {"A": 20.0}, 900.0, "log").iloc[0]
    v = 0.01**2 + 0.03**2
    assert r["benefit"] == 0.03  # the model's scale, kept
    assert r["expected"] == pytest.approx(np.expm1(0.03 + v / 2))
    assert r["net"] == pytest.approx(900 * np.expm1(0.03 + v / 2) - 20)
    assert r["p_breakeven"] == pytest.approx(stats.norm.sf(np.log1p(20 / 900), 0.03, np.sqrt(v)))
    # the interval: the field-averaged benefit as η ranges over its own (cpn_roi.roi.economics)
    mean = np.expm1(0.03 + v / 2)
    hi = (1 + mean) * np.exp(1.959963984540054 * 0.01 - 0.01**2 / 2) - 1
    assert r["net_hi95"] == pytest.approx(900 * hi - 20)


def test_on_scale_keeps_the_proportional_benefit_and_undoes_itself():
    d = pd.DataFrame({"yield_benefit": [0.1, -0.05, 0.0]})
    lg = prepare.on_scale(d, "log")
    np.testing.assert_allclose(lg["yield_benefit"], np.log1p([0.1, -0.05, 0.0]))
    np.testing.assert_allclose(lg["benefit_proportion"], [0.1, -0.05, 0.0])
    pd.testing.assert_frame_equal(prepare.on_scale(lg, "log"), lg)  # idempotent
    np.testing.assert_allclose(prepare.on_scale(lg, "proportion")["yield_benefit"], [0.1, -0.05, 0.0])
    with pytest.raises(ValueError):
        prepare.on_scale(d, "logit")


def test_a_break_even_on_the_log_scale():
    assert response.on_scale(0.02, "proportion") == 0.02
    assert response.on_scale(0.02, "log") == pytest.approx(np.log1p(0.02))
    assert response.on_scale(-1.0, "log") == -np.inf  # a cost of the whole crop or more is never repaid
    assert response.expected(0.03, 0.01, "log") == pytest.approx(np.expm1(0.035))
    assert response.expected(0.03, 0.01, "proportion") == 0.03


def test_observed_ranges_per_program():
    d = pd.DataFrame({"published": ["A"] * 5 + ["B"], "trial_id": [*"abcde", "a"],
                      "severity_check": [0, 1, 2, 3, 40, 7.0]})  # fmt: skip
    r = response.observed_ranges(d, {"severity": "severity_check"})
    assert r["A"]["severity"]["min"] == 0 and r["A"]["severity"]["max"] == 40 and r["A"]["trials"] == 5
    assert r["B"]["severity"]["median"] == 7


def test_loto_sums_to_the_joint_predictive_for_one_trial_each():
    # with one row per trial and V diagonal the leave-trial-out density is the usual LOO
    d = synthetic(trials=20).groupby("trial_id").head(1).reset_index(drop=True)
    X = pd.DataFrame({"intercept": 1.0}, index=d.index)
    f = fit_meta(
        X, d["yield_benefit"], d["published"], [], diag_v0(d), {"trial": d["trial_id"]}, residual=False
    )
    V = f.marginal_cov()
    y = d["yield_benefit"].to_numpy()
    total = 0.0
    for i in range(len(y)):
        o = np.arange(len(y)) != i
        w = 1 / np.diag(V)[o]
        mu = (w * y[o]).sum() / w.sum()
        var = V[i, i] + 1 / w.sum()
        total += stats.norm.logpdf(y[i], mu, np.sqrt(var))
    assert response.loto(f, d["trial_id"]).log_score == pytest.approx(total, abs=1e-8)
    assert linalg.norm(V - np.diag(np.diag(V))) == 0


# ── calibration and the selection rule (D16 step 2 revisited) ──


def _cal_rows(levels: list[float], seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    out = []
    for c, (sev, lev) in enumerate(zip([0.5, 3.0, 12.0], levels, strict=True)):
        for t in range(12):
            for _k in range(2):
                out.append({"trial_id": f"c{c}t{t}", "published": "p", "severity_check": sev,
                            "yield_benefit": lev + rng.normal(0, 0.01), "yield_check": 200.0,
                            "yield_treated": 200.0 * (1 + lev)})  # fmt: skip
    return pd.DataFrame(out)


def test_calibration_flags_a_class_the_model_misses():
    from types import SimpleNamespace

    rows = _cal_rows([0.01, 0.01, 0.05])
    X = pd.DataFrame({"intercept": np.ones(len(rows))})
    flat = SimpleNamespace(fixed=["intercept"], coefficients=pd.DataFrame({"intercept": [0.01]}, index=["p"]))
    c = response.calibration(flat, rows, X, [1, 5], ["none", "low", "high"])
    assert list(c.classes["fails"]) == [False, False, True] and not c.passed
    assert c.classes.loc[2, "gap"] == pytest.approx(0.04, abs=0.005)
    assert c.classes.loc[2, "observed_units"] == pytest.approx(10.0, abs=1.5)  # 0.05 × 200 bu/A
    right = SimpleNamespace(fixed=["sev"], coefficients=pd.DataFrame({"sev": [1.0]}, index=["p"]))
    Xs = pd.DataFrame({"sev": np.where(rows["severity_check"] > 5, 0.05, 0.01)})
    ok = response.calibration(right, rows, Xs, [1, 5], ["none", "low", "high"])
    assert ok.passed and ok.p > 0.05


def test_the_calibration_limit_allows_for_the_classes_and_their_trials():
    """D47: two-sided 5% shared over the gated classes, t on the environments' df."""
    assert response.calibration_limit(10_000, 1) == pytest.approx(1.96, abs=0.001)
    assert response.calibration_limit(10_000, 4) == pytest.approx(2.498, abs=0.001)
    assert response.calibration_limit(10, 2) == pytest.approx(2.685, abs=0.001)


def test_a_gap_of_a_little_over_2_se_no_longer_fails_a_class():
    def table(z):
        e = np.array([-1.0, 1.0] * 15)
        e = e / (e.std(ddof=1) / np.sqrt(30))  # an SE of 1
        env = [pd.DataFrame({"gap": e + g}) for g in (z, 0.0, 0.0, 0.0)]
        env = pd.concat(env, ignore_index=True)
        for c in ("obs", "pred", "obs_units", "pred_units", "gap_units", "check"):
            env[c] = 0.0
        env["rows"] = 1
        return response._bins(env, np.repeat([0, 1, 2, 3], 30), list("abcd"), 5)

    assert not table(2.3)["fails"].any()
    assert table(2.8)["fails"].tolist() == [True, False, False, False]


def test_choose_requires_calibration_then_breaks_ties():
    t = pd.DataFrame(
        {
            "form": ["simple", "best uncalibrated", "complex", "origin"],
            "fixed": [2, 2, 4, 1],
            "aic_ml": [-100.0, -120.0, -101.0, -99.0],
            "loto_vs_best": [-1.0, 5.0, 0.0, -0.5],
            "loto_vs_best_se": [2.0, 2.0, 0.0, 2.0],
            "calibration_chi2": [8.0, 1.0, 3.0, 2.0],
            "eligible": [True, False, True, False],
        }
    )
    assert response.choose(t) == "complex"  # tied on fit, much better calibrated
    t.loc[0, "calibration_chi2"] = 4.0
    assert response.choose(t) == "simple"  # within the χ² margin: the simpler form


# ── the admissibility rule (2026-12-12): smooth forms, realism, a CV trend in severity ──


def test_smooth_transforms_match_the_api():
    import math
    from typing import get_args

    from cpn_roi.params import Transform
    from cpn_roi.roi import transform

    x = np.array([0.0, 0.5, 3.0, 40.0])
    for shape in get_args(Transform.model_fields["kind"].annotation):
        got = response.transform(x, shape, 5.0)
        want = [transform(Transform(kind=shape, k=5.0), float(v)) for v in x]
        assert got == pytest.approx(want)
        assert got[0] == 0.0 and np.all(np.diff(got) > 0)  # 0 at 0, rising
    assert response.transform(np.array([1e-6]), "log", 5.0)[0] == pytest.approx(1e-6)  # slope 1 at 0
    assert response.transform(np.array([100.0]), "exp", 5.0)[0] == pytest.approx(1 - math.exp(-20))


def test_averted_form_is_the_linear_one_for_small_severity_and_bounded():
    f = response.averted_form(20.0)
    r = pd.DataFrame({"severity_check": [0.01, 10.0, 1e5], "severity_treated": [0.005, 5.0, 5e4]})
    x = f.columns(r)["disease_diff"].to_numpy()
    assert x[0] == pytest.approx(0.005 / 100, rel=1e-3)
    assert x[2] < 20 * np.log(2) / 100  # θ = 0.5: bounded by k log(1/θ)
    assert response.form_from_spec(response.form_spec(f)).params == f.params


def test_inadmissible_forms_are_marked():
    assert response.hinge_form(0.3).inadmissible
    assert response.step_form([1.0]).inadmissible
    assert response.level_form(2.5).inadmissible  # min(S, k): a corner
    assert not response.level_form(5.0, shape="exp").inadmissible
    assert not response.saturating_form(0.3).inadmissible
    assert not response.linear_form().inadmissible


def test_kink_index_separates_a_corner_from_a_curve():
    from pipeline.fit import checks

    x = np.linspace(0, 50, checks.GRID)
    assert checks.kink_index(x, 0.01 + 0.001 * x) == pytest.approx(0.0, abs=1e-9)
    assert checks.kink_index(x, 1 - np.exp(-x / 10)) < checks.KINK_MAX  # a gentle bend
    assert checks.kink_index(x, np.minimum(x, 2.5) / 2.5) > checks.KINK_MAX  # the cap: a dogleg
    assert checks.kink_index(x, (x > 20).astype(float)) > 10 * checks.KINK_MAX  # a step
    assert checks.kink_index(x, np.zeros_like(x)) == 0.0  # flat


def test_realism_flags_each_rule():
    from pipeline.fit import checks

    def curve_of(f, se=0.01):
        return lambda p, inp, xs, base: (f(xs), np.full(len(xs), se))

    ok = checks.realism(curve_of(lambda x: 0.001 * x), ["A"], {"severity": (0, 50)}, {"severity": 5}, "severity",
                        max_observed={"A": 0.2}, max_crop=0.3)  # fmt: skip
    assert ok.passed
    falls = checks.realism(curve_of(lambda x: 0.05 - 0.001 * x), ["A"], {"severity": (0, 50)}, {}, "severity")
    assert any("falls" in v for v in falls.violations) and any("not 0" in v for v in falls.violations)
    nocontrol = checks.realism(curve_of(lambda x: -0.001 * x), ["A"], {"severity": (0, 50)}, {}, "severity",
                               controls={"A": False})  # fmt: skip
    assert not any("falls" in v for v in nocontrol.violations)  # θ ≥ 1: no control, no monotone rule
    corner = checks.realism(
        curve_of(lambda x: np.minimum(x, 2.5) / 100), ["A"], {"severity": (0, 50)}, {}, "severity"
    )
    assert any("not smooth" in v for v in corner.violations)
    collapsed = checks.realism(
        curve_of(lambda x: 0.001 * x, se=0.0), ["A"], {"severity": (0, 50)}, {}, "severity"
    )
    assert any("collapses" in v for v in collapsed.violations)
    # the bound: the program's own maximum inside its observed range, the crop's beyond it
    high = checks.realism(curve_of(lambda x: 0.004 * x), ["A"], {"severity": (0, 50)}, {}, "severity",
                          max_observed={"A": 0.05}, observed={"A": {"severity": (0, 10)}}, max_crop=0.3)  # fmt: skip
    assert high.passed  # 0.04 at 10 inside, 0.2 at 50 under the crop's 0.3
    high = checks.realism(curve_of(lambda x: 0.004 * x), ["A"], {"severity": (0, 50)}, {}, "severity",
                          max_observed={"A": 0.03}, observed={"A": {"severity": (0, 10)}}, max_crop=0.3)  # fmt: skip
    assert high.beyond_data and not high.shape_violations
    # each violation carries its rule's number, and (1), (2) and (5) gate whatever the words say
    assert [r for r, _ in falls.found] == [checks.MONOTONE, checks.ZERO_AT_ZERO]
    assert [r for r, _ in corner.found] == [checks.SMOOTH]
    assert (checks.HONEST_INTERVALS, collapsed.gated[-1]) in collapsed.found
    assert [r for r, _ in high.found] == [checks.BOUNDED]
    every = checks.Realism(pd.DataFrame(), [(n, f"rule {n}") for n in (5, 4, 3, 2, 1)])
    assert every.gated == ["rule 5", "rule 2", "rule 1"]
    assert every.zero_violations == ["rule 3"] and every.beyond_data == ["rule 4"]
    assert every.shape_violations == ["rule 5", "rule 3", "rule 2", "rule 1"]


def test_zero_at_zero_does_not_make_a_form_inadmissible():
    """D28 carried into form selection (2026-12-18): a curve with a clear benefit at no disease fails (3),
    which is reported; only (1), (2) and (5) put a form out."""
    from pipeline.fit import checks

    curve = lambda p, inp, xs, base: (0.02 + 0.001 * xs, np.full(len(xs), 0.002))  # noqa: E731
    r = checks.realism(curve, ["A"], {"severity": (0, 50)}, {"severity": 5}, "severity")
    assert r.zero_violations and not r.gated

    d = synthetic(slope=0.2)
    X = pd.DataFrame({"intercept": 1.0, "dd": d["disease_diff"]})
    reml = fit_meta(
        X, d["yield_benefit"], d["published"], ["intercept"], diag_v0(d), {"trial": d["trial_id"]}
    )
    ml = fit_meta(X, d["yield_benefit"], d["published"], ["intercept"], diag_v0(d), {"trial": d["trial_id"]},
                  method="ML")  # fmt: skip
    t = response.compare({"linear": (reml, ml, 0)}, "linear", realism={"linear": r}).set_index("form")
    assert t.loc["linear", "admissible"] and t.loc["linear", "zero_at_zero"] == 1
    assert t.loc["linear", "realism_violations"] == 0


def test_published_files_pass_realism_through_the_api():
    from cpn_roi.params import CROPS, load_params
    from pipeline.fit import checks

    for crop in CROPS:
        r = checks.params_realism(load_params(crop))  # without the fit's maxima: the shape rules
        assert not r.gated, (crop, r.violations[:3])  # zero at zero is a diagnostic since D28


def test_moderation_follows_a_trend_in_severity():
    rng = np.random.default_rng(3)
    n = 300
    sev = rng.uniform(0, 60, n)
    true = (0.05 + 0.002 * sev) ** 2  # CV rising with severity
    d = rng.integers(4, 30, n).astype(float)
    s2 = true * rng.chisquare(d) / d
    _, _, tr = prepare.moderate(s2, d, sev)
    assert tr.p < 0.001
    cv, se = tr.cv(np.array([5.0, 50.0]))
    assert cv[0] == pytest.approx(0.06, rel=0.15) and cv[1] == pytest.approx(0.15, rel=0.15)
    assert np.all(se > 0)
    # no trend: the F test does not reject, and the trend is about flat
    s2n = 0.0064 * rng.chisquare(d) / d
    _, _, trn = prepare.moderate(s2n, d, sev)
    cvn, _ = trn.cv(np.array([5.0, 50.0]))
    assert trn.p > 0.01 and cvn[1] / cvn[0] == pytest.approx(1, abs=0.2)


def test_ns_basis_is_linear_beyond_the_boundary_knots():
    knots = np.array([0.0, 1.0, 2.0, 3.0])
    x = np.array([3.0, 4.0, 5.0, 6.0])
    B = prepare.ns_basis(x, knots)
    assert B.shape == (4, 4)
    assert np.allclose(np.diff(B, 2, axis=0), 0, atol=1e-9)  # second differences vanish: linear


# ── the tiered adoption rule (D35) ──


def test_tiered_rule_constants_are_pinned():
    # set 2026-12-17 before any analysis they decide (D35, work plan package 1): change only by a decision
    assert response.KINDS == ("form", "adjustment", "moderator", "reported")
    assert response.ARBITER == {
        "trial": "trial",
        "site": "site",
        "state": "site",
        "region": "site",
        "year": "year",
    }
    assert response.ADJUSTMENT_Z == 2.0
    assert pytest.approx(0.0455, abs=1e-4) == response.ADJUSTMENT_P
    assert response.POWER == 0.8
    assert (response.MATERIAL_MIN, response.MATERIAL_COST_SHARE, response.MATERIAL_FLIP_SHARE) == (
        2.0,
        0.10,
        0.10,
    )
    assert response.MATERIAL_GRID == (0.8, 1.0, 1.2)
    assert response.TIE_SE == 2.0 and response.AIC_MARGIN == 4.0  # the form rule's, unchanged


def test_moderator_bar_and_power():
    assert response.moderator_bar(1) == pytest.approx(2.0)
    assert response.moderator_bar(2) == pytest.approx(2.28, abs=0.01)
    assert response.moderator_bar(4) == pytest.approx(2.53, abs=0.01)
    assert response.detectable(1.0) == pytest.approx(2.0 + stats.norm.ppf(0.8))
    # an effect of `detectable(se)` clears the 2-SE bar 80% of the time
    se = 3.0
    assert stats.norm.sf(2.0 - response.detectable(se) / se) == pytest.approx(0.8)


def test_materiality_threshold():
    assert response.materiality_threshold([10.0, 20.0, 30.0]) == 2.0  # 10% of 20 is under $2
    assert response.materiality_threshold({"a": 30.0, "b": 40.0, "c": 50.0}) == pytest.approx(4.0)
    assert response.materiality_threshold([]) == 2.0


def test_econ_from_params():
    params = {
        "inputs": {"application_cost": {"default": 10}, "yield": {"default": 180}, "price": {"default": 5}},
        "programs": [  # priced from the product catalog's default prices (D41): Adastrio $20.00 at 8 fl oz
            {"name": "A", "parts": [{"product": "adastrio", "rate": 8, "uses": 1}], "applications": 1},
            {"name": "B", "parts": [{"product": "adastrio", "rate": 8, "uses": 2}], "applications": 2},
            {"name": "C", "parts": [{"product": "viatude", "rate": 16, "uses": 1}], "applications": 1},
        ],
    }
    e = response.Econ.from_params(params)
    assert e.costs == {"A": 30.0, "B": 60.0}  # C has no default price: left out
    assert e.revenue == 900.0
    assert e.threshold == pytest.approx(4.5)


def test_econ_for_a_crop_not_yet_published():
    e = response.Econ.from_defaults(180, 5, 10, {"A": (20.0, 1), "B": (30.0, 2), "C": (None, 1)}, "log")
    assert e.costs == {"A": 30.0, "B": 50.0} and e.revenue == 900.0 and e.scale == "log"
    assert e.threshold == pytest.approx(4.0)
    none = response.Econ.from_defaults(60, 12, 10, {"A": (None, 1)})
    assert none.costs == {} and none.threshold == response.MATERIAL_MIN  # no costs yet: the $2 floor
    assert response.published_econ("no-such-crop") is None
    assert response.published_econ("no-such-crop", unpublished=e) is e
    assert response.crop_calibration_floor("no-such-crop", e) == pytest.approx(4.0 / 900)
    assert response.crop_calibration_floor("no-such-crop") == response.CALIBRATION_MIN


def _preds(shift: float = 0.0, programs=("A", "B"), envs=("e1", "e2", "e3")) -> pd.DataFrame:
    rows = []
    for p, b in zip(programs, (0.03, 0.05), strict=False):
        for e in envs:
            rows.append({"program": p, "class": "low", "env": e, "benefit": b + shift, "sd": 0.04})
    return pd.DataFrame(rows)


def test_materiality_none_and_shift():
    econ = response.Econ({"A": 30.0, "B": 40.0}, 900.0, 3.0)
    same = response.materiality(_preds(), _preds(), econ)
    assert same.median_dnet == 0 and same.flip_share == 0 and not same.material
    small = response.materiality(_preds(), _preds(0.002), econ)  # $1.80/acre, no net crosses 0
    assert small.median_dnet == pytest.approx(1.8)
    assert not small.material
    big = response.materiality(_preds(), _preds(0.004), econ)  # $3.60/acre
    assert big.median_dnet == pytest.approx(3.6)
    assert big.material
    assert big.max_dchance > 0


def test_materiality_on_the_log_scale_prices_the_lognormal_mean():
    econ = response.Econ({"A": 30.0, "B": 40.0}, 900.0, 3.0, "log")
    m = response.materiality(_preds(), _preds(0.004), econ)
    # each cell's expected benefit e^{η + sd²/2} − 1 moves by e^{sd²/2} (e^{η + 0.004} − e^η)
    dn = [900 * np.exp(0.04**2 / 2) * (np.exp(b + 0.004) - np.exp(b)) for b in (0.03, 0.05)]
    assert m.median_dnet == pytest.approx(float(np.median(dn)))
    assert response.materiality(_preds(), _preds(), econ).median_dnet == 0


def test_econ_reads_the_files_scale():
    params = {
        "inputs": {"application_cost": {"default": 10}, "yield": {"default": 180}, "price": {"default": 5}},
        "programs": [
            {"name": "A", "parts": [{"product": "adastrio", "rate": 8, "uses": 1}], "applications": 1}
        ],
        "form": {"scale": "log"},
    }
    assert response.Econ.from_params(params).scale == "log"
    assert response.Econ.from_params(params, "proportion").scale == "proportion"


def test_materiality_flips_alone():
    # A's net at the default is +$0.10; a shift of −$0.20 flips it at default and lower revenue cells
    econ = response.Econ({"A": 26.9, "B": 40.0}, 900.0, 3.0)
    a = _preds()
    b = a.copy()
    b.loc[b["program"] == "A", "benefit"] -= 0.0004
    m = response.materiality(a, b, econ)
    assert m.median_dnet < econ.threshold
    assert m.flip_share > 0


def test_aicc_and_wald():
    d = synthetic(seed=4, slope=0.4)
    S = diag_v0(d)
    ml = response.fit_form(d, response.linear_form(), S, method="ML", random=["intercept"])
    n = d["trial_id"].nunique()
    k = ml.n_params
    assert response.aicc(ml, n) == pytest.approx(ml.aic + 2 * k * (k + 1) / (n - k - 1))
    assert np.isnan(response.aicc(ml, k + 1))
    f = response.fit_form(d, response.linear_form(), S, random=["intercept"])
    x2, df, p = response.wald(f, ["disease_diff"])
    z = f.beta["disease_diff"] / np.sqrt(f.cov_beta.loc["disease_diff", "disease_diff"])
    assert df == 1 and x2 == pytest.approx(z**2) and p == pytest.approx(2 * stats.norm.sf(abs(z)))


def test_arbiter_labels():
    rows = pd.DataFrame(
        {"trial_id": ["2020_WI_Arlington", "2021_WI_Arlington", "2021_IA_Ames_2"], "year": [2020, 2021, 2021]}
    )
    assert list(response.arbiter_labels(rows, "trial")) == list(rows["trial_id"])
    assert list(response.arbiter_labels(rows, "region")) == ["WI_Arlington", "WI_Arlington", "IA_Ames"]
    assert list(response.arbiter_labels(rows, "year")) == ["2020", "2021", "2021"]


def _with_nuisance(seed: int, effect: float) -> pd.DataFrame:
    d = synthetic(seed=seed, trials=40)
    rng = np.random.default_rng(seed + 100)
    flag = {t: float(rng.random() < 0.4) for t in d["trial_id"].unique()}
    d["inoc"] = d["trial_id"].map(flag)
    d["yield_benefit"] += effect * d["inoc"]
    return d


def test_adjustment_verdict_needs_a_clear_estimate_only():
    d = _with_nuisance(5, 0.03)
    S = diag_v0(d)
    form = response.linear_form()
    test = response.Test({"inoc": d["inoc"].to_numpy()}, kind="adjustment")
    r = response.term_test(d, form, S, test, random=["intercept"])
    assert r["wald_p"] < response.ADJUSTMENT_P
    assert r["estimates"]["inoc"][0] == pytest.approx(0.03, abs=0.012)
    ok, why = response.verdict("inoc", test, r)  # materiality reported, not required (Q19)
    assert ok and "materiality not computed" in why
    ok, _ = response.verdict("inoc", test, r | {"wald_p": 0.2})
    assert not ok


def test_nested_adjustment_takes_the_larger_variant_only_if_its_added_terms_are_clear():
    d = _with_nuisance(12, 0.03)
    S = diag_v0(d)
    inoc = d["inoc"].to_numpy()
    small = response.Test({"inoc": inoc}, kind="adjustment", family="i")
    big = response.Test({"inoc": inoc, "inoc × dd": inoc * d["disease_diff"].to_numpy()}, kind="adjustment",
                        family="i")  # fmt: skip
    t, detail = response.moderators(
        d, response.linear_form(), S, {"i": small, "i+s": big}, random=["intercept"]
    )
    assert t["passes"].all()
    _, _, p = response.wald(detail["i+s"]["fit"], ["inoc × dd"])
    expect = "i+s" if p < response.ADJUSTMENT_P else "i"
    assert t.loc[t["adopted"], "moderator"].tolist() == [expect]
    assert expect == "i"  # no slope shift was simulated
    # with a real slope shift the larger variant wins
    d2 = d.assign(yield_benefit=d["yield_benefit"] + 3.0 * inoc * d["disease_diff"])
    t2, _ = response.moderators(d2, response.linear_form(), S, {"i": small, "i+s": big}, random=["intercept"])
    assert t2.loc[t2["adopted"], "moderator"].tolist() == ["i+s"]


def test_moderator_verdict_uses_the_bar_and_askability():
    test = response.Test({"x": np.zeros(3)})

    class M:
        material = True
        median_dnet, worst_class, threshold, flip_share = 5.0, "low", 3.0, 0.0

    r = {"loto_gain": 5.0, "loto_gain_se": 2.4, "arbiter": "leave-trial-out", "detectable_gain": 6.8,
         "materiality": M()}  # fmt: skip
    assert response.verdict("x", test, r)[0]  # 2.08 SE ≥ 2
    assert not response.verdict("x", test, r, variants=2)[0]  # < 2.28
    assert not response.verdict("year (intercept)", test, r)[0]
    assert not response.verdict("x", response.Test({"x": np.zeros(3)}, askable=False), r)[0]
    assert not response.verdict("x", response.Test({"x": np.zeros(3)}, kind="reported"), r)[0]


def test_pooled_moderator_runs_with_site_arbiter():
    d = _with_nuisance(6, 0.0)
    d["region"] = np.where(d["trial_id"].str[1:].astype(int) % 2 == 0, "N", "S")
    S = diag_v0(d)
    test = response.pooled(d, "region", level="region")
    r = response.term_test(d, response.linear_form(), S, test, random=["intercept"])
    assert r["arbiter"] == "leave-site-out"
    assert "region SD" in r["estimates"]
    assert np.isfinite(r["loto_gain"])


def test_as_test_and_moderators_table():
    d = _with_nuisance(7, 0.03)
    S = diag_v0(d)
    tests = {
        "inoculated": response.Test({"inoc": d["inoc"].to_numpy()}, kind="adjustment", family="inoc"),
        "year (intercept, reported only)": (
            {"y": (d["trial_id"].str[1:].astype(int) % 3 == 0).astype(float).to_numpy()},
            False,
        ),
    }
    t, detail = response.moderators(d, response.linear_form(), S, tests, random=["intercept"])
    assert list(t["kind"]) == ["adjustment", "reported"]
    assert t["adopted"].tolist() == [True, False]  # a clear adjustment; the year is reported only
    assert set(detail) == set(tests)


def _context(costs) -> response.Context:
    def rows(r):
        return r.assign(disease_diff=0.5 * r["severity_check"].to_numpy(float) / 100)

    def frame(p, inp):
        return pd.DataFrame({"published": p, "severity_check": inp["severity"].to_numpy(float)})

    api = response.Api(rows, frame=frame)
    return response.Context(api, ("trial_id",), (1.0, 10.0), ("none", "low", "high"), {}, "severity",
                            response.Econ(costs, 900.0, response.materiality_threshold(costs)))  # fmt: skip


def test_adjustment_materiality_with_context():
    d = _with_nuisance(8, 0.03)
    S = diag_v0(d)
    test = response.Test({"inoc": d["inoc"].to_numpy()}, kind="adjustment")
    r = response.term_test(d, response.linear_form(), S, test, context=_context({"A": 30.0, "B": 30.0, "C": 30.0}),
                           random=["intercept"])  # fmt: skip
    m = r["materiality"]
    # serving the adjusted fit at 0 removes the inoculated trials' lift from the pooled answer: ≈ 0.4 × 0.03
    assert m.median_dnet == pytest.approx(0.4 * 0.03 * 900, rel=0.6)
    assert m.material
    assert response.verdict("inoc", test, r)[0]


def test_pooled_moderator_materiality_uses_blups():
    d = _with_nuisance(9, 0.0)
    d["region"] = np.where(d["trial_id"].str[1:].astype(int) % 2 == 0, "N", "S")
    d["yield_benefit"] += np.where(d["region"] == "S", 0.04, 0.0)
    S = diag_v0(d)
    test = response.pooled(d, "region", level="region")
    r = response.term_test(d, response.linear_form(), S, test, context=_context({"A": 30.0, "B": 30.0, "C": 30.0}),
                           random=["intercept"])  # fmt: skip
    assert r["blups"]["region"]["S"] > r["blups"]["region"]["N"]
    assert r["materiality"].material


def test_score_at_level_pairs_by_the_arbiters_folds():
    d = _with_nuisance(10, 0.03)
    d["trial_id"] = [f"{2018 + int(t[1:]) % 4}_WI_S{int(t[1:]) % 13}" for t in d["trial_id"]]
    d["year"] = d["trial_id"].str[:4].astype(int)
    S = diag_v0(d)
    form = response.linear_form()
    base = response.fit_form(d, form, S, random=["intercept"])
    alt = response.fit_form(d, form, S, extra={"inoc": d["inoc"].to_numpy()}, random=["intercept"])
    site = response.score_at_level(alt, base, d, "region")
    year = response.score_at_level(alt, base, d, "year")
    assert site["arbiter"] == "leave-site-out" and site["folds"] == 13
    assert year["arbiter"] == "leave-year-out" and year["folds"] == 4
    assert site["detectable"] == pytest.approx(response.detectable(site["gain_se"]))


def test_pooled_slope_materiality_finds_its_levels():
    d = _with_nuisance(11, 0.0)
    d["region"] = np.where(d["trial_id"].str[1:].astype(int) % 2 == 0, "N", "S")
    d["yield_benefit"] += np.where(d["region"] == "S", 0.5 * d["disease_diff"], 0.0)
    S = diag_v0(d)
    test = response.pooled(d, "region", "disease_diff", level="region")
    r = response.term_test(d, response.linear_form(), S, test, context=_context({"A": 30.0, "B": 30.0, "C": 30.0}),
                           random=["intercept"])  # fmt: skip
    assert "region × disease_diff" in r["blups"]
    assert r["materiality"] is not None


def test_interval_check_compares_with_the_crops_programs():
    """`REALISM_RULE` (5), D46: a program tried only under disease may have a wide interval there and an
    ordinary one without disease; an interval much narrower than any program's own trials support fails."""
    from pipeline.fit import checks

    ses = {"seen at 0": lambda s: 0.005 + 0.0002 * s, "seen from 10": lambda s: 0.005 + 0.0009 * s}

    def run(ses):
        def curve(p, inp, x, base):
            return 0.001 * x, ses[p](x)

        observed = {"seen at 0": {"severity": (0.0, 40.0)}, "seen from 10": {"severity": (10.0, 40.0)}}
        return checks.realism(
            curve, list(ses), {"severity": (0.0, 50.0)}, {"severity": 5.0}, "severity", observed=observed
        )

    assert not [v for v in run(ses).violations if "collapses" in v]
    narrow = run(ses | {"seen from 10": lambda s: 0.001 + 0.0009 * s})  # 0.001 at 0, under half of 0.005
    assert [v for v in narrow.violations if "collapses" in v] == [
        "seen from 10, severity (defaults): interval collapses (SE 0.001)"
    ]


def test_the_detectable_gain_uses_the_bar_the_variants_face():
    """Two variants of a term face 2.28 SE, not 2: the gain found 80% of the time is larger too."""
    d = _with_nuisance(5, 0.03)
    test = response.Test({"inoc": d["inoc"].to_numpy()})
    args = (d, response.linear_form(), diag_v0(d), test)
    one = response.term_test(*args, random=["intercept"])
    two = response.term_test(*args, variants=2, random=["intercept"])
    assert one["detectable_gain"] == pytest.approx((2.0 + 0.8416) * one["loto_gain_se"], rel=1e-3)
    assert two["detectable_gain"] == pytest.approx((2.278 + 0.8416) * one["loto_gain_se"], rel=1e-3)
    # and the table of a crop's moderators counts each family's variants itself
    pair = {
        "a": response.Test(dict(test.terms), family="f"),
        "b": response.Test(dict(test.terms), family="f"),
    }
    t, _ = response.moderators(*args[:3], pair, random=["intercept"])
    assert t["detectable_gain"].tolist() == pytest.approx([two["detectable_gain"]] * 2)


def test_a_random_slope_is_in_the_reported_field_sd():
    """The per-severity tables leave nothing out of a new field's SD that the API counts."""
    from pipeline.fit import yield_model

    d = synthetic(seed=3, trials=40)
    site = d["trial_id"].str[-1].to_numpy()
    f = response.fit_form(d, response.linear_form(), diag_v0(d), slopes={"site × disease_diff": (site, "disease_diff")},
                          random=["intercept"])  # fmt: skip
    f.slope_var["site × disease_diff"] = 0.25
    X = np.array([[1.0, 0.2]])
    p = str(f.programs[0])
    out = yield_model.economics(f, lambda p, i: X, {p: 20.0}, 900.0, {"at 30%": {"severity": 30.0}})
    m, se = f.predict(p, X)
    want = yield_model.priced(float(m[0]), float(se[0]), float(np.hypot(f.field_sd_at(30.0), 0.5 * 0.2)), 20.0, 900.0,
                              "proportion")  # fmt: skip
    assert out["p_breakeven_field"].iloc[0] == pytest.approx(want["p_breakeven"])
