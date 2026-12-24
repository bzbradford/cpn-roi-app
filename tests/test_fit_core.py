"""The fitting core's θ, preparation and checks (synthetic data; the mixed model is in test_fit_lmm)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from pipeline.fit import checks, prepare, published
from pipeline.fit.lmm import fit_lmm
from pipeline.fit.theta import fit_theta, ratio_estimate


def test_ratio_estimate_and_clustered_se():
    r, se, k = ratio_estimate([1, 2, 3, 4], [2, 4, 6, 8], ["a", "a", "b", "c"])
    assert (r, se, k) == (0.5, 0.0, 3)
    r, se, k = ratio_estimate([1, 3], [2, 4], ["a", "b"])
    assert r == pytest.approx(4 / 6)
    d = np.array([1 - r * 2, 3 - r * 4])
    assert se == pytest.approx(np.sqrt(2 * (d**2).sum() / 36))
    assert np.isnan(ratio_estimate([1], [2], ["a"])[1])


def test_theta_keeps_zeros_drops_zero_checks_and_pools():
    rng = np.random.default_rng(1)
    rows = []
    for p, th in {"A": 0.3, "B": 0.5, "C": 0.7, "D": 0.5}.items():
        for t in range(8 if p != "D" else 2):
            c = rng.uniform(5, 40)
            rows.append(
                {
                    "program": p,
                    "trial_id": f"{p}{t}",
                    "severity_check": c,
                    "severity_treated": max(0.0, th * c + rng.normal(0, 2)),
                }
            )
    rows += [
        {"program": "A", "trial_id": "z", "severity_check": 0.0, "severity_treated": 1.0},
        {"program": "A", "trial_id": "y", "severity_check": 10.0, "severity_treated": 0.0},
    ]
    f = fit_theta(pd.DataFrame(rows))
    t = f.table
    assert t.loc["A", "dropped_check_zero"] == 1 and t.loc["A", "treated_zero"] >= 1
    assert t.loc["A", "theta"] == pytest.approx(0.3, abs=0.08)

    # D (2 trials) is pulled toward μ in a larger share than A (8 trials plus two rows)
    def pulled(p):
        raw = np.log(t.loc[p, "theta_raw"])
        return (raw - t.loc[p, "log_theta"]) / (raw - f.mu)

    assert f.tau > 0
    assert 0 < pulled("A") < pulled("D") < 1
    assert (t["se"] > 0).all()


def test_assign_counts_left_out_rows():
    df = pd.DataFrame({"trial_id": ["a", "a", "b"], "program": ["x", "y", "z"], "timing": ["R3", "?", "R3"]})
    kept, left = prepare.assign(df, lambda r: prepare.Skip("unknown stage") if r.timing == "?" else r.program)
    assert list(kept["published"]) == ["x", "z"]
    assert left.loc["unknown stage", "rows"] == 1


def test_describe_flags_publishing_and_thin():
    df = pd.DataFrame(
        {
            "published": ["A"] * 6 + ["B"] * 4,
            "trial_id": [f"t{i}" for i in range(10)],
            "year": [2020, 2021] * 3 + [2020] * 4,
            "state": "IA",
            "data_level": "plots",
            "severity_check": np.arange(10.0),
        }
    )
    d = prepare.describe(df, inputs=("severity_check",))
    assert bool(d.loc["A", "publish"]) and bool(d.loc["A", "thin"]) and not bool(d.loc["B", "publish"])
    assert d.loc["A", "severity_check_max"] == 5.0


def test_checks_find_a_negative_slope():
    rng = np.random.default_rng(3)
    rows = []
    for p, slope in {"A": 0.5, "B": 0.6, "C": 0.4, "N": -1.5}.items():
        for t in range(30):
            x = rng.uniform(0, 0.4)
            rows.append(
                {
                    "program": p,
                    "trial": f"t{t}",
                    "x": x,
                    "y": (0.2 if p == "N" else 0.02) + slope * x + rng.normal(0, 0.01),
                }
            )
    d = pd.DataFrame(rows)
    f = fit_lmm(
        pd.DataFrame({"intercept": 1.0, "x": d.x}), d.y, d.program, ["intercept", "x"], {"trial": d.trial}
    )
    s = checks.signs(f, {"x": 1})
    flagged = s[s.against_expected]
    assert list(flagged.program) == ["N"] and bool(flagged.excludes_zero.item())
    sw = checks.sweep(f, lambda p, i: np.array([1.0, i["x"]]), {"x": np.linspace(0, 0.4, 5)}, {"x": 0.1})
    loss = checks.losses(sw)
    assert set(loss.program) == {"N"} and loss["from"].item() > 0.1  # only at high x
    r = checks.ranks(sw, min_change=3).set_index("program")
    assert (r.loc["N", "rank_low"], r.loc["N", "rank_high"]) == (1, 4)


def test_mean_of_ratios_counts_each_trial_once():
    from pipeline.fit.theta import mean_of_ratios

    df = pd.DataFrame(
        {
            "program": "A",
            "trial_id": ["a", "b", "c"],
            "severity_check": [80.0, 5.0, 0.0],
            "severity_treated": [80.0, 1.0, 1.0],
        }
    )
    m = mean_of_ratios(df).loc["A"]
    assert m.trials == 2 and m.theta_mor == pytest.approx(0.6)  # (1.0 + 0.2) / 2; the zero check dropped


def test_site_is_the_trial_id_without_year_and_trial_number():
    d = pd.DataFrame(
        {"trial_id": ["2019_AL_Baldwin", "2019_AL_Baldwin_2", "2014_WI_North-Waupaca", "2023_IA_SERF_10"]}
    )
    assert prepare.site(d).tolist() == ["AL_Baldwin", "AL_Baldwin", "WI_North-Waupaca", "IA_SERF"]
    assert prepare.site(pd.DataFrame({"trial_id": ["t1"]})).tolist() == [
        "t1"
    ]  # not in the form: its own site


def test_random_groups_cross_year_and_site_and_drop_what_cannot_be_told_apart():
    # five sites × two years, a second trial at site 0 in 2019; programs p and q
    rows = []
    for year in (2019, 2020):
        for k in range(5):
            for n in [1, 2] if (year, k) == (2019, 0) else [1]:
                tid = f"{year}_IA_S{k}" + ("_2" if n == 2 else "")
                rows += [(tid, year, "p"), (tid, year, "q")]
    d = pd.DataFrame(rows, columns=["trial_id", "year", "published"])
    g = prepare.random_groups(d)
    # year has 2 levels (< 5): it and program × year left out; site_year differs from trial only through
    # 2019_IA_S0_2
    assert list(g) == ["trial", "site_year", "site"]
    assert g["site_year"][:4].tolist() == ["2019_IA_S0"] * 4
    one = d[d["trial_id"] != "2019_IA_S0_2"]  # one trial per site-year: the site-years are the trials
    assert "site_year" not in prepare.random_groups(one)
    every = prepare.random_groups(d[d["year"] == 2020], drop=False)  # to label held-out rows
    assert list(every) == ["trial", "site_year", "year", "site", "program_year"]  # no harvest columns
    assert every["program_year"][:2].tolist() == ["p|2020", "q|2020"]


def test_random_groups_harvest_event_splits_cuts_and_intervals_only():
    """D32: the harvest event (trial × harvest × cutting interval) is a grouping where a trial has several
    cuts or intervals; with one harvest per trial (corn, soybean) it is the trial again and is left out."""
    rows = []
    for k in range(6):
        for cut in (1, 2):
            for interval in (30.0, 40.0) if k == 0 else (float("nan"),):
                rows += [(f"{2015 + k}_WI_S{k}", 2015 + k, prog, cut, interval) for prog in "pq"]
    d = pd.DataFrame(rows, columns=["trial_id", "year", "published", "harvest", "cutting_interval_days"])
    g = prepare.random_groups(d)
    assert "harvest" in g
    # a trial's 30- and 40-day cuttings with the same cut number are different harvests
    assert len(set(g["harvest"][:8])) == 4
    one = d[d["harvest"] == 1].assign(cutting_interval_days=float("nan"))
    one = one.drop_duplicates(["trial_id", "published"])
    assert "trial" in prepare.random_groups(one) and "harvest" not in prepare.random_groups(one)


def test_random_structures_refits_the_nested_groupings():
    """Review C, R5: the published model's fixed part under the trial alone, the trial and the year, and
    every grouping (the published fit itself, not refitted)."""
    from types import SimpleNamespace

    from pipeline.fit import published as pm
    from pipeline.fit.meta import fit_meta
    from pipeline.fit.oracle.make_data import make_meta

    d = make_meta().rename(columns={"program": "published", "y": "yield_benefit"})
    t = d["trial_id"].str[1:].astype(int)
    d["trial_id"] = (
        (2015 + t % 6).astype(str) + "_WI_S" + (t % 9).astype(str) + "_" + (t // 18 + 1).astype(str)
    )
    d["year"] = 2015 + t % 6
    d["severity_check"] = 100 * d.groupby("trial_id")["x"].transform("max")

    def design(r):
        return pd.DataFrame({"intercept": 1.0, "x": r["x"].to_numpy()})

    spec = SimpleNamespace(
        design=design, random=["intercept"], cuts=[10.0, 25.0], labels=["low", "mid", "high"], slopes=()
    )
    groups = prepare.random_groups(d)
    assert list(groups)[:1] == ["trial"] and "year" in groups and len(groups) > 2
    S = prepare.benefit_sampling_cov(d, variance="moderated")
    full = fit_meta(design(d), d["yield_benefit"], d["published"], ["intercept"], S, groups, cov="diagonal")
    pub = SimpleNamespace(rows=d, spec=spec, fit=full)
    out = pm.random_structures(pub)
    assert out["groupings"].tolist() == ["trial", "trial + year", " + ".join(groups)]
    assert out["reml"].iloc[-1] == full.reml and out["intercept"].iloc[-1] == full.beta["intercept"]
    assert (out["reml"].diff().dropna() <= 1e-6).all()  # nested: a grouping never worsens the criterion
    assert {"intercept_se", "x", "x_se", "field_sd"} <= set(out.columns)

    by_year, summary = pm.lowest_class_by_year(pub)
    low = d[d["severity_check"] < 10.0]
    trial_means = low.groupby(["year", "trial_id"])["yield_benefit"].mean()
    assert summary["class"] == "low" and summary["trials"] == len(trial_means)
    assert summary["mean_over_trials"] == pytest.approx(trial_means.mean())
    assert summary["mean_of_year_means"] == pytest.approx(trial_means.groupby("year").mean().mean())
    assert by_year["trials"].sum() == len(trial_means)
    text = pm.structures_section(out, by_year, summary)
    assert "trial + year" in text and "review C, R5" in text


def test_slope_variances_on_one_term_add_up():
    """A new field is a new site in a new year: its coefficient's variance is the slopes' sum, not the last."""
    f = SimpleNamespace(
        slope_labels={"site × x": (None, "x"), "year × x": (None, "x"), "site × z": (None, "z")},
        slope_var={"site × x": 0.2, "year × x": 0.15, "site × z": 0.01},
    )
    assert published.slope_variance(f) == pytest.approx({"x": 0.35, "z": 0.01})


def test_field_sd_x_gives_one_value_per_row_without_random_slopes():
    """`MetaFit.field_sd_x` returns an array (one per design row) whether or not the fit has random slopes
    (alfalfa has none: its Bayesian comparison indexed a scalar)."""
    from pipeline.fit.meta import fit_meta
    from pipeline.fit.oracle.make_data import make_meta

    d = make_meta().rename(columns={"program": "published", "y": "yield_benefit"})
    X = pd.DataFrame({"intercept": 1.0, "x": d["x"].to_numpy()})
    S = prepare.benefit_sampling_cov(d, variance="moderated")
    f = fit_meta(X, d["yield_benefit"], d["published"], ["intercept"], S, prepare.random_groups(d))
    one = f.field_sd_x(5.0, X.to_numpy()[:1])
    assert one.shape == (1,) and np.isclose(one[0], f.field_sd_at(5.0))
    assert f.field_sd_x(np.array([0.0, 5.0]), X.to_numpy()[:2]).shape == (2,)


def test_class_economics_prices_a_class_as_the_api_does():
    """A class is a mixture over its severities (D21): on the proportion scale the nodes' normal tails,
    averaged; on the log scale (D37) the mean of each node's lognormal mean and the tails at ln(1 + c)."""
    from scipy.stats import norm

    from pipeline.fit import published as pm

    nodes_m, nodes_sd = np.array([0.01, 0.03, 0.06]), np.array([0.03, 0.04, 0.05])
    preds = pd.DataFrame({"program": ["A"], "class": ["x"], "severity": [5.0], "benefit": [nodes_m.mean()],
                          "se": [0.01], "node_benefit": [nodes_m], "node_sd": [nodes_sd],
                          "field_sd": [0.04]})  # fmt: skip
    p = pm.class_economics(preds, {"A": 18.0}, 900.0).iloc[0]
    assert p["net"] == pytest.approx(900 * nodes_m.mean() - 18)
    assert p["p_breakeven"] == pytest.approx(norm.sf(0.02, nodes_m, nodes_sd).mean())
    assert p["net_lo95"] == pytest.approx(900 * (nodes_m.mean() - 1.959963984540054 * 0.01) - 18)
    lg = pm.class_economics(preds, {"A": 18.0}, 900.0, "log").iloc[0]
    mean = float(np.mean(np.exp(nodes_m + nodes_sd**2 / 2)) - 1)
    assert lg["expected"] == pytest.approx(mean)
    assert lg["net"] == pytest.approx(900 * mean - 18)
    assert lg["p_breakeven"] == pytest.approx(norm.sf(np.log1p(0.02), nodes_m, nodes_sd).mean())
    assert pm.class_expected(preds, "log").iloc[0] == pytest.approx(mean)
    assert pm.class_expected(preds).iloc[0] == pytest.approx(nodes_m.mean())


def test_form_block_names_the_log_scale():
    from pipeline.fit import response, yield_model

    fb = yield_model.form_block(response.linear_form(), "%", "", "log")
    assert fb["scale"] == "log"
    assert fb["expression"].startswith("ln(1 + benefit) = b0 + b1")
    assert yield_model.form_block(response.linear_form(), "%", "")["scale"] == "proportion"


def test_theta_leaves_out_zero_checks_and_widens_for_few_trials(monkeypatch):
    from scipy.stats import norm, t

    from pipeline.fit import theta as theta_module

    rng = np.random.default_rng(4)
    rows = [
        {"program": p, "trial_id": f"{p}{k}", "severity_check": 20.0, "severity_treated": 20 * th + rng.normal(0, 2)}
        for p, th, n in (("A", 0.3, 4), ("B", 0.5, 12), ("C", 0.7, 12))
        for k in range(n)
    ]  # fmt: skip
    clean = pd.DataFrame(rows)
    zero = pd.DataFrame([{"program": "A", "trial_id": "z", "severity_check": 0.0, "severity_treated": 5.0}])
    f = fit_theta(clean).table
    g = fit_theta(pd.concat([clean, zero], ignore_index=True)).table
    a = clean[clean["program"] == "A"]
    assert f.loc["A", "theta_raw"] == pytest.approx(a["severity_treated"].sum() / a["severity_check"].sum())
    assert g.loc["A", ["theta", "se"]].tolist() == f.loc["A", ["theta", "se"]].tolist()
    assert g.loc["A", "dropped_check_zero"] == 1 and g.loc["A", "trials"] == 4
    # t over z on trials − 1 df: 1.62 at 4 trials, 1.12 at 12
    assert f.loc["A", "se_inflation"] == pytest.approx(t.ppf(0.975, 3) / norm.ppf(0.975))
    assert f.loc["B", "se_inflation"] == pytest.approx(t.ppf(0.975, 11) / norm.ppf(0.975))
    monkeypatch.setattr(theta_module, "SMALL_SAMPLE", False)
    plain = fit_theta(clean).table
    assert f.loc["A", "se"] > 1.2 * plain.loc["A", "se"]


def test_ten_trials_are_not_thin():
    def trials(n):
        return pd.DataFrame(
            {"published": "A", "trial_id": [f"t{i}" for i in range(n)], "year": [2020 + i % 2 for i in range(n)],
             "state": "IA", "data_level": "plots", "severity_check": 1.0}
        )  # fmt: skip

    assert bool(prepare.describe(trials(9), inputs=("severity_check",)).loc["A", "thin"])
    assert not bool(prepare.describe(trials(10), inputs=("severity_check",)).loc["A", "thin"])


def test_negative_controls_are_screened_on_both_sides():
    """An additive that yields far below the check says as much about the trial's plots as one far above."""

    def row(trial, treated):
        return {"trial_id": trial, "products": "Additive", "yield_treated": treated, "yield_check": 200.0,
                "yield_mse": 100.0, "yield_df": 12, "yield_treated_n": 4, "yield_check_n": 4}  # fmt: skip

    d = pd.DataFrame([row("high", 260.0), row("low", 140.0), row("fine", 204.0)])
    out = prepare.negative_controls(d, {"Additive": "other"}).set_index("trial_id")
    assert out["flagged"].to_dict() == {"high": True, "low": True, "fine": False}
    assert out.loc["low", "z"] < -3


def test_moderation_solves_the_published_equations():
    """Smyth (2004), section 6.2, as limma's `fitFDist`: trigamma(d₀/2) is the variance of the bias-corrected
    log variances less their sampling part, s₀² their mean; solved here by a bracketing root-finder."""
    from scipy.optimize import brentq
    from scipy.special import digamma, polygamma

    rng = np.random.default_rng(8)
    d = rng.integers(3, 25, 80).astype(float)
    sigma2 = 0.004 * 5.0 / rng.chisquare(5.0, 80)  # a scaled inverse χ² prior: d₀ = 5
    s2 = sigma2 * rng.chisquare(d) / d
    z = np.log(s2) - digamma(d / 2) + np.log(d / 2)
    want = z.var(ddof=1) - polygamma(1, d / 2).mean()
    d0 = brentq(lambda v: polygamma(1, v / 2) - want, 1e-3, 1e4, xtol=1e-12)
    s02 = np.exp(z.mean() + digamma(d0 / 2) - np.log(d0 / 2))
    assert prepare.moderate(s2, d) == pytest.approx((s02, d0), rel=1e-6)


def test_a_zero_yield_names_its_trial_on_the_log_scale():
    d = pd.DataFrame(
        {"trial_id": ["2024_WI_A", "2024_WI_B"], "published": ["P", "Q"], "yield_benefit": [0.1, -1.0]}
    )
    with pytest.raises(ValueError, match="2024_WI_B"):
        prepare.on_scale(d, "log")
    assert prepare.on_scale(d, "proportion")["yield_benefit"].tolist() == [0.1, -1.0]
