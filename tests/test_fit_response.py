"""Response forms, their selection and pressure classes (pipeline/fit/response.py); moderated sampling
variances (prepare.moderation) and the meta model's ML criterion. Synthetic data, seeded."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import linalg, stats

from pipeline.fit import prepare, response
from pipeline.fit.meta import SamplingCov, fit_meta


def synthetic(seed: int = 1, trials: int = 30, levels=(0.0, 0.02, 0.05), slope: float = 0.0) -> pd.DataFrame:
    """Trials with an untreated severity, three programs each, benefits around a class level (+ slope ·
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


def test_class_economics_is_the_normal_tail():
    preds = pd.DataFrame({"program": ["A", "B"], "class": ["x", "x"], "severity": [5.0, 5.0],
                          "benefit": [0.03, 0.01], "se": [0.01, 0.005], "field_sd": [0.03, 0.03]})  # fmt: skip
    e = response.class_economics(preds, {"A": 20.0}, 900.0)
    assert list(e["program"]) == ["A"]
    r = e.iloc[0]
    assert r["net"] == pytest.approx(900 * 0.03 - 20)
    assert r["p_breakeven"] == pytest.approx(stats.norm.sf(20 / 900, 0.03, np.hypot(0.01, 0.03)))
    assert r["net_hi95"] - r["net"] == pytest.approx(1.959963984540054 * 9.0)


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
