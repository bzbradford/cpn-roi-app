"""The corn fit's program rules, label-rate checks and design (synthetic rows; a smoke test on the build
when present)."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from pipeline.fit import corn, response
from pipeline.fit.prepare import Skip, responses


def row(**kw) -> pd.Series:
    base = {
        "trial_id": "t1",
        "trt": "2",
        "year": 2021,
        "program": "Trivapro 13.7 fl oz/A @ R1",
        "products": "Trivapro",
        "timing": "R1",
        "methods": "foliar",
        "yield_treated": 210.0,
        "yield_check": 200.0,
        "severity_treated": 5.0,
        "severity_check": 10.0,
        "rate_status": "on",
        "adjuvants": "Induce",
        "experimental": "USF0115;VJR90",
        "additives": "Impact SIX;Monty's Liquid Carbon",
    }
    return pd.Series({**base, **kw})


@pytest.mark.parametrize(
    ("kw", "expected"),
    [
        ({}, "Trivapro (foliar)"),
        ({"timing": "VT/R1"}, "Trivapro (foliar)"),
        ({"timing": "V12"}, "Trivapro (foliar)"),
        ({"timing": "R3"}, "Trivapro (foliar)"),
        ({"products": "Xyway LFR", "timing": "planting [in-furrow]", "methods": "in-furrow"}, "Xyway LFR (at planting)"),
        ({"products": "Xyway LFR", "timing": "planting [2x2]", "methods": "2x2"}, "Xyway LFR (at planting)"),
        ({"products": "Xyway LFR", "timing": "planting [2x0]", "methods": "2x0"}, "Xyway LFR (at planting)"),
        (
            {"products": "Xyway LFR fb Topguard EQ", "timing": "planting [in-furrow] fb VT/R1",
             "methods": "in-furrow fb foliar"},
            "Xyway LFR (at planting) fb Topguard EQ (foliar)",
        ),
        (
            {"products": "Trivapro fb Trivapro", "timing": "V10 fb R1", "methods": "foliar fb foliar"},
            "Trivapro (foliar) fb Trivapro (foliar)",
        ),
        ({"products": "Headline AMP + Proline", "timing": "R1"}, "Headline AMP + Proline (foliar)"),
        ({"products": "Trivapro + Induce"}, "Trivapro (foliar)"),
        ({"rate_status": "rounded"}, "Trivapro (foliar)"),
        ({"rate_status": "unknown"}, "Trivapro (foliar)"),
        ({"rate_status": "unchecked"}, "Trivapro (foliar)"),
    ],
)  # fmt: skip
def test_classify_programs(kw, expected):
    assert corn.classify(row(**kw)) == expected


@pytest.mark.parametrize(
    ("kw", "reason"),
    [
        ({"yield_treated": np.nan}, "no yield"),
        ({"severity_check": np.nan}, "no foliar severity"),
        ({"severity_treated": np.nan}, "no foliar severity"),
        ({"products": "(generic)"}, "without its active ingredients"),
        ({"products": "Impact SIX + azoxystrobin & propiconazole (generic)"}, "additive"),
        ({"products": "Monty's Liquid Carbon + azoxystrobin & propiconazole (generic)"}, "additive"),
        ({"products": "Monty's Liquid Carbon"}, "additive"),
        ({"products": "VJR90"}, "experimental"),
        ({"products": "Xyway LFR fb VJR90", "timing": "planting [2x2] fb R1"}, "experimental"),
        ({"products": "Revysol"}, "unidentified"),
        ({"timing": "V5"}, "outside V10–R3"),
        ({"timing": "R4"}, "outside V10–R3"),
        ({"products": "Stratego YLD fb Headline AMP", "timing": "V5 fb VT"}, "outside V10–R3"),
        ({"timing": "?"}, "not recorded"),
        ({"rate_status": "off"}, "label range"),
        ({"products": "Trivapro fb Trivapro", "timing": "R1"}, "do not line up"),
    ],
)
def test_classify_skips(kw, reason):
    out = corn.classify(row(**kw))
    assert isinstance(out, Skip) and reason in out.reason


@pytest.mark.parametrize(
    ("products", "expected"),
    [
        ("azoxystrobin & propiconazole (generic)", "Generic (azoxystrobin + propiconazole) (foliar)"),
        ("azoxystrobin (generic)", "Generic (azoxystrobin) (foliar)"),
        ("Lucento + azoxystrobin (generic)", "Lucento + Generic (azoxystrobin) (foliar)"),
        ("Priaxor + propiconazole (generic)", "Priaxor + Generic (propiconazole) (foliar)"),
        ("azoxystrobin (generic) + propiconazole (generic)", "Generic (azoxystrobin) + Generic (propiconazole) (foliar)"),
        ("azoxystrobin & propiconazole (generic) + Induce", "Generic (azoxystrobin + propiconazole) (foliar)"),
        ("Quilt Xcel", "Quilt Xcel (foliar)"),
    ],
)  # fmt: skip
def test_classify_generics(products, expected):
    """The maintainer, 2026-12-18: generics grouped by their ingredients (`pipeline.fit.products`, as soybean
    foliar's), apart from the branded product; a tank mix with a brand is its own program; with an additive,
    out (`test_classify_skips`)."""
    assert corn.classify(row(products=products, timing="VT/R1", rate_status="unchecked")) == expected


def test_timing_group():
    assert corn.timing_group(row(timing="V12")) == "V10–V15"
    assert corn.timing_group(row(timing="VT")) == "VT–R1"
    assert corn.timing_group(row(timing="R2")) == "R2–R3"
    assert (
        corn.timing_group(row(products="Xyway LFR fb Topguard EQ", timing="planting [in-furrow] fb R3"))
        == "R2–R3"
    )
    assert corn.timing_group(row(products="Xyway LFR", timing="planting [in-furrow]")) == "at planting"
    assert corn.timing_group(row(products="Trivapro fb Trivapro", timing="V10 fb R1")) == "two foliar"


LABELS = pd.DataFrame(
    {
        "rate_min": ["13.7", "8", "0.53", "5.7", "x"],
        "rate_max": ["13.7", "14.4", "0.8", "5.7", "y"],
        "rate_unit": ["fl oz/A", "fl oz/A", "L/ha", "fl oz/A", "fl oz/A"],
    },
    index=["Trivapro", "Headline AMP", "Acapela", "Proline", "Odd"],
)


@pytest.mark.parametrize(
    ("product", "rate", "unit", "status"),
    [
        ("Trivapro", "13.7", "fl oz/A", "on"),
        ("Trivapro", "14", "fl oz/A", "rounded"),  # written rounded, within 3%
        ("Trivapro", "10", "fl oz/A", "off"),
        ("Headline AMP", "1", "L/ha", "on"),  # 13.7 fl oz/A
        ("Headline AMP", "1", "pt/A", "off"),  # 16 fl oz/A > 14.4 · 1.03
        ("Acapela", "10.9", "fl oz/A", "on"),  # 0.797 L/ha
        ("Proline", "0.315", "L/ha", "off"),  # 4.3 fl oz/A
        ("Trivapro", "", "", "unknown"),
        ("Aproach", "6.8", "fl oz/A", "unchecked"),
        ("Odd", "5", "fl oz/A", "unchecked"),
        ("Trivapro", "2", "% v/v", "unchecked"),
    ],
)
def test_rate_status(product, rate, unit, status):
    assert corn.rate_status(product, rate, unit, LABELS)[0] == status


def test_trial_kind():
    assert corn.trial_kind("2025_AR tank mix") == "tank mix"
    assert corn.trial_kind("2025_NDCass1_tank mix") == "tank mix"
    assert corn.trial_kind("2025 IN Knox_mycotoxin") == "mycotoxin"
    assert corn.trial_kind("2025_WI additive") == "additive"
    assert corn.trial_kind("19_IA_1") == ""


def test_design_follows_the_app_formula():
    theta = pd.Series({"A": 0.6})
    x = corn.make_design(theta)("A", {"severity": 5.0})
    np.testing.assert_allclose(x, [1.0, 0.4 * 0.05])


def test_responses_scale():
    r = responses(pd.DataFrame([row()]))
    assert r["yield_benefit"].iloc[0] == pytest.approx(0.05)
    assert r["disease_diff"].iloc[0] == pytest.approx(0.05)


def test_paired_timing_within_trials():
    rows = pd.DataFrame(
        {
            "published": ["A"] * 4 + ["B"] * 2,
            "trial_id": ["t1", "t1", "t2", "t2", "t1", "t1"],
            "timing_group": ["VT–R1", "R2–R3", "VT–R1", "R2–R3", "VT–R1", "V10–V15"],
            "yield_benefit": [0.05, 0.03, 0.04, 0.04, 0.02, 0.03],
        }
    )
    p = corn.paired_timing(rows).set_index(["program", "vs VT–R1"])
    assert p.loc[("A", "R2–R3"), "trials"] == 2
    assert p.loc[("A", "R2–R3"), "mean_diff"] == pytest.approx(-0.01)
    assert p.loc[("B", "V10–V15"), "mean_diff"] == pytest.approx(0.01)
    assert p.loc[("all programs", "R2–R3"), "trials"] == 2


def test_legacy_names_cover_the_parameter_file():
    params = json.loads(corn.PARAMS.read_text())
    assert {p["name"] for p in params["programs"]} == set(corn.LEGACY_APP)


def test_fit_recovers_a_common_slope():
    """Trials with plot error on the treated and check means: the meta-analytic fit (the default) and
    D14's both find the slope; only the meta-analytic field SD leaves the plot error out."""
    rng = np.random.default_rng(1)
    n_trials, progs = 60, ["A (foliar)", "B (foliar)", "C (foliar)"]
    recs = []
    for t in range(n_trials):
        sev = rng.uniform(0, 40)
        te = rng.normal(0, 0.02)
        mse, n = (0.06 * 200) ** 2, 4
        check = 200 + rng.normal(0, np.sqrt(mse / n))
        for p in progs:
            dd = sev * rng.uniform(0.3, 0.7) / 100
            true = 0.02 + 0.3 * dd + te + rng.normal(0, 0.01)
            treated = 200 * (1 + true) + rng.normal(0, np.sqrt(mse / n))
            recs.append(
                {"trial_id": f"t{t}", "published": p, "disease_diff": dd, "yield_treated": treated,
                 "yield_check": check, "yield_mse": mse, "yield_treated_n": n, "yield_check_n": n,
                 "yield_benefit": treated / check - 1}
            )  # fmt: skip
    rows = pd.DataFrame(recs)
    f = corn.fit(rows, "diagonal")
    d14 = corn.fit(rows, "diagonal", model="lmm")
    for g in (f, d14):
        assert g.beta["disease_diff"] == pytest.approx(0.3, abs=0.1)
        assert g.beta["intercept"] == pytest.approx(0.02, abs=0.015)
    # true field SD √(0.02² + 0.01²) ≈ 0.022; a row's sampling SD here ≈ 0.06 · √(2 / 4) ≈ 0.042
    assert f.field_sd == pytest.approx(np.hypot(0.02, 0.01), abs=0.01)
    assert d14.field_sd > f.field_sd + 0.01


def test_smoke_on_build():
    fj = corn.report.BUILD / "corn" / "fit.json"
    if not fj.is_file():
        pytest.skip("no corn fit built")
    out = json.loads(fj.read_text())
    assert out["crop"] == "corn"
    form = out["model"]["form"]
    assert out["model"]["fixed"] == form["terms"] + form.get("nuisance", [])  # inoculated (D37), served at 0
    assert {"intercept", "disease_diff"} <= set(out["model"]["fixed"])
    assert out["model"]["calibration"]["passed"]
    m = out["model"]
    assert m["kind"] == "meta" and "sampling" in m and m["field_sd"] < m["sampling"]["sd_rms"] * 2
    assert {c["component"] for c in m["components"]} >= {"trial", "residual"}
    assert any(k.startswith("D14") for k in m["alternatives"])
    for p in out["programs"]:
        assert p["data"]["trials"] >= 5 and p["data"]["years"] >= 2
        assert 0 < p["theta"] < 1.5
        cov = np.array(p["covariance"])
        k = len(out["model"]["fixed"])
        assert cov.shape == (k, k) and cov[0, -1] != 0 and np.linalg.eigvalsh(cov).min() > 0


def efficacy_of_two_diseases(rho: float) -> dict:
    """An efficacy.json with one program, two diseases at log θ SEs 0.2 and 0.3 correlated `rho`."""
    ses = {"rust": 0.2, "spot": 0.3}
    return {
        "diseases": [{"id": i, "name": i.title()} for i in ses],
        "cells": [
            {"program": "P", "disease": i.title(), "disease_id": i, "trials": 4, "rows": 8,
             "log_theta": np.log(t), "theta": t, "log_se": ses[i], "ci_lo": 0.1, "ci_hi": 1.0}
            for i, t in (("rust", 0.4), ("spot", 0.6))
        ],
        "covariance": {
            "P": {a: {b: ses[a] * ses[b] * (1 if a == b else rho) for b in ses} for a in ses}
        },
    }  # fmt: skip


def test_mix_theta_se_uses_the_diseases_covariance():
    """The program's θ over the mix, 3:1 rust to spot: its log SE is √(sᵀ C s), not the diseases' SEs taken as
    independent (plan 12, item 20)."""
    rows = pd.DataFrame({"w:rust": [0.6, 0.6], "w:spot": [0.2, 0.2], "w:other": [0.2, 0.2]})
    got = {r: corn.efficacy_thetas(rows, efficacy_of_two_diseases(r))[corn.MIX].table for r in (0.0, 0.8)}
    theta = np.exp(0.75 * np.log(0.4) + 0.25 * np.log(0.6))
    for rho, t in got.items():
        var = (0.75 * 0.2) ** 2 + (0.25 * 0.3) ** 2 + 2 * rho * 0.75 * 0.25 * 0.2 * 0.3
        assert t.loc["P", "theta"] == pytest.approx(theta)
        assert t.loc["P", "se"] == pytest.approx(theta * np.sqrt(var))


def test_study_runs_on_the_published_structure(monkeypatch):
    """The form and moderator comparisons get the published random slopes and the inoculation term, as `spec`
    fits them (plan 12, item 15)."""
    rng = np.random.default_rng(3)
    n = 24
    rows = pd.DataFrame(
        {
            "trial_id": [f"20{19 + i % 6}_IA_S{i % 8}" for i in range(n)],
            "severity_check": rng.uniform(0, 40, n),
            "severity_treated": rng.uniform(0, 10, n),
            "disease_diff": rng.uniform(0, 0.3, n),
            "inoculated": (np.arange(n) % 5 == 0).astype(float),
        }
    )
    seen = {}

    class Stop(Exception):
        pass

    def step(rows, cuts, sampling, **kw):
        seen.update(kw)
        raise Stop

    labels = {
        "site": np.array([f"s{i % 8}" for i in range(n)]),
        "year": np.array([str(2019 + i % 6) for i in range(n)]),
    }
    monkeypatch.setattr(corn.prepare, "random_groups", lambda r, drop=True: labels)
    monkeypatch.setattr(corn.prepare, "benefit_sampling_cov", lambda r, variance: None)
    monkeypatch.setattr(corn.response, "realism_spec", lambda *a: None)
    monkeypatch.setattr(corn.response, "monotone_step", step)
    theta = pd.Series({"P": 0.4})
    with pytest.raises(Stop):
        corn.study(rows.assign(published="P"), theta, ["inoculated"])
    assert set(seen["slopes"]) == {"site × disease_diff", "year × disease_diff"}  # D30, D46
    assert {column for _, column in seen["slopes"].values()} == {"disease_diff"}
    assert seen["extra"]["inoculated"].tolist() == rows["inoculated"].tolist()
    # the API's frames have no inoculated column: natural infection
    assert corn.nuisance_columns(["inoculated"], rows.drop(columns="inoculated"))["inoculated"].sum() == 0


def test_the_maintainers_form_goes_by_the_comparisons_name_for_it():
    """Listed twice, under two names, the report said the rule had picked another form."""
    smooth = {f"k = {k}": (response.averted_form(float(k)), 1) for k in (5, 10, 20)}
    linear = {"linear": (response.linear_form(), 0)}
    assert corn.chosen_name(linear | smooth) == "k = 10"
    assert corn.chosen_name(linear) == corn.FORM_CHOICE[0]
