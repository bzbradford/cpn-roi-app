"""What `publish` writes and what it refuses: the parameter file from a small made-up fit and posterior, field by
field and as the API then evaluates it, and each gate (no sampler, no build directory)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from cpn_roi import roi
from cpn_roi.params import PARAMS_DIR, parse_params
from cpn_roi.products import load_products
from pipeline import publish
from pipeline.fit import efficacy
from pipeline.publish import PublishError

TERMS = ["intercept", "disease_diff"]
NAMES = ("Endura @ R3", "Cobra @ V4/V5")
MEAN = {"Endura @ R3": [0.011, 1.31], "Cobra @ V4/V5": [0.007, 1.17]}
COV = {"Endura @ R3": [[1e-4, -2e-4], [-2e-4, 0.05]], "Cobra @ V4/V5": [[2e-4, 1e-4], [1e-4, 0.07]]}
THETA = {"Endura @ R3": 0.62, "Cobra @ V4/V5": 0.81}
THETA_SE = {"Endura @ R3": 0.05, "Cobra @ V4/V5": 0.09}
GRADIENT = {"Endura @ R3": [0.004, -0.3], "Cobra @ V4/V5": [-0.002, 0.2]}
THETA_COV = [[3e-5, 4e-5], [4e-5, 0.011]]
SLOPE_VARIANCE = 0.21
LOG_VARIANCE = [-9.0, 1.1, 0.03]
CLASSES = (
    ("none-or-trace", 0.0, 20.0, [0.0, 1.0, 2.0]),
    ("moderate-or-high", 20.0, None, [22.0, 30.0, 78.0]),  # one trial above the calculator's DIX 40
)


def fit_json() -> dict:
    """White mold's fit.json with what `build` reads, every number different from REML's (the coefficients in
    `programs` are REML's: they must not be the ones published)."""
    programs = []
    for i, n in enumerate(NAMES):
        programs.append(
            {
                "name": n,
                "coefficients": {"intercept": 0.5 + i, "disease_diff": 9.0 + i},
                "covariance": np.eye(2).tolist(),
                "theta": THETA[n],
                "data": {"publish": True, "trials": 12 + i, "rows": 14 + i, "years": 4, "states": 3,
                         "first_year": 2019 + i, "last_year": 2023 + i},
                "members": [f"{n} member"],
                "observed_ranges": {"severity": {"min": 0.0, "max": 33.0 + i}, "trials": 12},
            }
        )  # fmt: skip
    return {
        "crop": "soybean",
        "fitted": "2026-01-02",
        "source": {
            "export": {
                "system": "soybean-white-mold",
                "exported": "2026-01-01",
                "tables": {"plots.csv": "ab"},
            },
            "ingest_sha256": "cd",
            "rows": 40,
            "trials": 9,
        },
        "model": {
            "name": "m",
            "version": "v",
            "fixed": TERMS,
            "weights": {"method": "w"},
            "program_rule": {"too_few": ["Endura @ R1"], "not_published": {}},
            "form": {
                "name": "linear_disease_diff",
                "expression": "e",
                "terms": TERMS,
                "chosen_by": "c",
                "scale": "log",
                "spec": {"kind": "linear"},
            },
        },
        "programs": programs,
        "pressure_classes": {
            "thin_below": 5,
            "classes": [
                {"id": i, "label": f"{i} (x)", "lower": lo, "upper": hi, "trials": 6 + k, "thin": False}
                for k, (i, lo, hi, _) in enumerate(CLASSES)
            ],
        },
        "published": {
            "terms": TERMS,
            "heterogeneity": {"b": 0.9},
            "classes": [
                {"id": i, "median": float(np.median(s)), "mean": float(np.mean(s)), "severities": s}
                for i, _, _, s in CLASSES
            ],
            "programs": {
                n: {
                    "theta": {"severity": THETA[n]},
                    "theta_se": {"severity": THETA_SE[n]},
                    "theta_gradient": {"severity": GRADIENT[n]},
                    "theta_covariance": THETA_COV,
                    "class_trials": {"none-or-trace": 7, "moderate-or-high": 5},
                }
                for n in NAMES
            },
        },
    }


def posterior() -> dict:
    return {
        "terms": TERMS,
        "slope_variance": {"disease_diff": SLOPE_VARIANCE},
        "programs": {n: {"mean": np.array(MEAN[n]), "covariance": np.array(COV[n])} for n in NAMES},
        "field_variance": {
            "k": 1.0,
            "log_variance": LOG_VARIANCE,
            "max_relative_error": 0.001,
            "severity_max": 80.0,
            "sd_at": {"0": 0.01},
        },
    }


FITTED = {"trials": 9, "rows": 40, "first_year": 2017, "last_year": 2024}


@pytest.fixture(scope="module")
def built() -> dict:
    data = publish.build("soybean", fit_json(), posterior(), [], {}, publish.crop_base("soybean"), FITTED)
    parse_params(publish.versioned(data))  # the file the API would load
    return data


def test_build_writes_the_posterior_not_reml(built: dict) -> None:
    by = {p["name"]: p for p in built["programs"]}
    assert set(by) == set(NAMES)
    for n in NAMES:
        p = by[n]
        assert list(p["coefficients"].values()) == pytest.approx(MEAN[n])
        # the posterior's covariance and what the other programs' θ add to it
        assert np.array(p["covariance"]) == pytest.approx(np.array(COV[n]) + np.array(THETA_COV))
        assert p["theta"] == {"severity": THETA[n]} and p["theta_se"] == {"severity": THETA_SE[n]}
        assert p["theta_gradient"] == {"severity": GRADIENT[n]}
        assert p["treatments"] == [f"{n} member"]
        assert p["data"]["class_trials"] == {"none-or-trace": 7, "moderate-or-high": 5}


def test_build_writes_the_scale_the_spread_and_the_classes(built: dict) -> None:
    assert built["form"]["scale"] == "log"
    terms = {t["name"]: t for t in built["form"]["terms"]}
    assert terms["disease_diff"]["field_variance"] == SLOPE_VARIANCE
    assert "field_variance" not in terms["intercept"]
    assert built["field_sd"] == {"input": "severity", "k": 1.0, "log_variance": LOG_VARIANCE}
    assert [(c["id"], c["severities"], c["representative_severity"]) for c in built["pressure_classes"]] == [
        ("none-or-trace", [0.0, 1.0, 2.0], 1),
        ("moderate-or-high", [22.0, 30.0, 40.0], 30),
    ]
    assert built["default_pressure_class"] == "moderate-or-high"
    assert built["provenance"]["trials"] == 9 and built["provenance"]["rows"] == 40
    # the fit's years, not the published programs' (2019–2024 here)
    assert built["provenance"]["data_years"] == "2017–2024"


def test_the_fits_trials_and_years_count_unpublished_programs() -> None:
    fj = {
        "programs": [
            {"name": "A", "data": {"publish": True, "first_year": 2019.0, "last_year": 2023.0}},
            {"name": "B", "data": {"publish": False, "first_year": 2017.0, "last_year": 2020.0}},
            {
                "name": "C",
                "data": {"publish": False, "first_year": 2010.0, "last_year": 2011.0},
            },  # not in the fit
        ]
    }
    prob = SimpleNamespace(
        programs=np.array(["A", "A", "B"]), y=np.zeros(3), groups={"trial": np.array([0, 1, 1])}
    )
    assert publish.fitted_data(fj, prob) == {"trials": 2, "rows": 3, "first_year": 2017, "last_year": 2023}


def test_the_api_serves_the_posterior_built(built: dict) -> None:
    """The whole chain in one number each: the published file through the API's evaluation against the closed form
    written out here from the posterior's own numbers (docs/methods.md, section 8)."""
    params = parse_params(publish.versioned(built))
    S = 30.0
    for p in params.programs:
        n = p.name
        got = roi.benefit(params.form, p, {"severity": S}, params.field_sd)
        x = np.array([1.0, (1 - THETA[n]) * S / 100])
        d = -S / 100 * MEAN[n][1] + x @ np.array(
            GRADIENT[n]
        )  # how the benefit moves with the program's own θ
        s2 = x @ (np.array(COV[n]) + np.array(THETA_COV)) @ x + d**2 * THETA_SE[n] ** 2
        z = np.log1p(S)
        f2 = np.exp(np.dot(LOG_VARIANCE, [1, z, z * z])) + SLOPE_VARIANCE * x[1] ** 2
        assert got.mean == pytest.approx(x @ np.array(MEAN[n]))
        assert got.se == pytest.approx(np.sqrt(s2))
        assert got.field_sd == pytest.approx(np.sqrt(f2))
        assert got.scale == "log"


# ── what is refused ──

SHA = "a" * 40


def test_params_takes_only_full_publishes_from_a_clean_commit(tmp_path: Path) -> None:
    publish.gate_keep(SHA, True, PARAMS_DIR)
    for commit in (SHA + "-dirty", "unknown", ""):
        with pytest.raises(PublishError, match="clean commit"):
            publish.gate_keep(commit, True, PARAMS_DIR)
    with pytest.raises(PublishError, match="no-sensitivity"):
        publish.gate_keep(SHA, False, PARAMS_DIR)
    publish.gate_keep(SHA + "-dirty", False, tmp_path)  # a trial, elsewhere


def calibration(passed: object) -> dict:
    c = {
        "class": "Low",
        "observed": 0.01,
        "predicted": 0.03,
        "gap": -0.02,
        "se": 0.005,
        "environments": 9,
        "gated": True,
    }
    return {"passed": passed, "failures": ["Low: gap"], "p": 0.01, "classes": [c]}


def test_calibration_refuses_unless_overridden() -> None:
    assert "FAILED" not in publish.gate_calibration("corn", calibration(True), False)
    for bad in (False, None, float("nan")):
        with pytest.raises(PublishError, match="fails calibration"):
            publish.gate_calibration("corn", calibration(bad), False)
    assert "published by override" in publish.gate_calibration("corn", calibration(False), True)
    with pytest.raises(PublishError, match="no calibration"):
        publish.gate_calibration("corn", None, True)


def reml(shift: float = 0.0, se: float = 0.1) -> SimpleNamespace:
    programs = fit_json()["programs"]
    return SimpleNamespace(
        coefficients=pd.DataFrame({p["name"]: p["coefficients"] for p in programs}).T + shift,
        coefficient_cov={p["name"]: pd.DataFrame(np.eye(2) * se**2, TERMS, TERMS) for p in programs},
    )


def test_the_bayesian_problem_must_be_the_published_model() -> None:
    fj = fit_json()
    assert "to 0 SE" in publish.gate_reml("soybean", fj, reml(), TERMS)
    publish.gate_reml("soybean", fj, reml(shift=5e-5), TERMS)  # 0.0005 SE
    for bad in (reml(shift=0.01), reml(shift=float("nan")), reml(se=float("nan"))):
        with pytest.raises(PublishError, match="differs from fit"):
            publish.gate_reml("soybean", fj, bad, TERMS)


@pytest.mark.parametrize(
    "bad",
    [
        {"max_rhat": 1.02},
        {"min_ess": 399},
        {"divergences": 1},
        {"max_rhat": float("nan")},
        {"min_ess": float("nan")},
    ],
)
def test_an_unconverged_sampler_is_refused(bad: dict) -> None:
    good = {"max_rhat": 1.002, "min_ess": 900.0, "divergences": 0}
    assert "1.0020" in publish.gate_convergence("corn", good)
    with pytest.raises(PublishError, match="did not converge"):
        publish.gate_convergence("corn", good | bad)


def test_an_unrealistic_curve_is_refused() -> None:
    """A program whose benefit falls as disease rises (a negative response) fails the shape rules (D28)."""
    data = json.loads((PARAMS_DIR / "soybean.json").read_text())
    fj = {"model": {}}
    assert publish.realism_check(parse_params(data), fj, allow=False)[0]["result"] == "passed"
    data["programs"][0]["coefficients"]["disease_diff"] = -1.0
    params = parse_params(data)
    with pytest.raises(PublishError, match="realism"):
        publish.realism_check(params, fj, allow=False)
    assert publish.realism_check(params, fj, allow=True)[0]["result"] == "flagged"


def test_corn_and_the_efficacy_fit_must_belong_together(tmp_path: Path) -> None:
    d = tmp_path / "corn"
    d.mkdir()
    (d / "fit_rows.csv").write_text("rows")
    (d / "diseases.csv").write_text("diseases")
    src = {
        "fit_rows_sha256": efficacy.file_sha(d / "fit_rows.csv"),
        "diseases_sha256": efficacy.file_sha(d / "diseases.csv"),
    }
    assert "run" in efficacy.mismatches(tmp_path)[0]  # no efficacy fit at all
    (d / "efficacy.json").write_text(json.dumps({"source": src}))
    assert efficacy.mismatches(tmp_path) == []
    fj = {"diseases": {"efficacy": {"sha256": efficacy.file_sha(d / "efficacy.json")}}}
    publish.gate_efficacy("corn", fj, tmp_path)
    publish.gate_efficacy("soybean", {}, tmp_path)  # a crop without θ by disease
    with pytest.raises(PublishError, match="another efficacy fit"):
        publish.gate_efficacy("corn", {"diseases": {"efficacy": {}}}, tmp_path)
    (d / "fit_rows.csv").write_text("new rows")
    assert "fit_rows.csv" in efficacy.mismatches(tmp_path)[0]
    with pytest.raises(PublishError, match=r"fit_rows\.csv"):
        publish.gate_efficacy("corn", fj, tmp_path)


def test_a_trial_directory_is_not_params(tmp_path: Path) -> None:
    assert load_products().version  # the catalog build() prices from by default
    with pytest.raises(PublishError):
        publish.gate_keep(
            "unknown", True, PARAMS_DIR / ".." / "params"
        )  # the same directory, spelled otherwise


def test_the_file_records_the_commit_the_gate_passed() -> None:
    data = publish.build(
        "soybean", fit_json(), posterior(), [], {}, publish.crop_base("soybean"), FITTED, commit="c" * 40
    )
    assert data["provenance"]["fit"]["pipeline_commit"] == "c" * 40
