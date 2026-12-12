"""Compare the ROI core with the legacy R app's own outputs (tests/fixtures/legacy, from extract_legacy.R).

Parity is information, not a requirement (CLAUDE.md): where we differ on purpose, the test pins down what the
legacy app did, so the difference stays documented (docs/legacy-audit.md).

These run the core's closed form (`cpn_roi.roi`) on the legacy app's own parameters
(pipeline/legacy/params/, from `pipeline.import_legacy`), never on the published ones: the refit's
parameters (params/) differ from the legacy app's by design (D12, D16), and the fits' reports compare them.

The legacy breakeven probabilities are Monte Carlo estimates from 400,000 draws (raised from the app's
10,000 for these fixtures), so their standard error is at most 0.0008; they are compared within 0.004.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from cpn_roi.roi import economics, linear_benefit

FIXTURES = Path(__file__).parent / "fixtures" / "legacy"
LEGACY_PARAMS = Path(__file__).parents[1] / "pipeline" / "legacy" / "params"
MC_TOL = 0.004
REL = 1e-6  # the fixtures are written with 7 significant digits


def rows(crop: str) -> list[dict[str, float]]:
    path = FIXTURES / f"{crop}.csv"
    if not path.exists():
        pytest.fail(f"{path} missing: run pipeline/legacy/extract_legacy.R")
    with open(path, newline="") as f:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]


def legacy(crop: str) -> dict:
    return json.loads((LEGACY_PARAMS / f"{crop}.json").read_text())


def close(a: float, b: float) -> bool:
    return a == pytest.approx(b, rel=REL, abs=1e-6)


@pytest.mark.parametrize("crop", ["corn", "soybean"])
def test_severity_crops(crop: str) -> None:
    params = legacy(crop)
    programs = {p["id"]: p for p in params["programs"]}
    fixture = rows(crop)
    assert len(fixture) > 0
    for r in fixture:
        p = programs[int(r["program_id"])]
        assert close(r["total_cost"], p["default_cost"] + r["appl_cost"] * p["applications"])
        # the legacy form: b0 + b1 · (1 − θ) · severity (a proportion), b0–b1 covariance unpublished (0, L1)
        x = [1.0, (1 - p["theta"]) * r["disease_severity"]]
        b = linear_benefit([p["b0"], p["b1"]], [[p["b0_se"] ** 2, 0.0], [0.0, p["b1_se"] ** 2]], x)
        e = economics(b, field_sd=None, crop_yield=r["yield"], price=r["price"], total_cost=r["total_cost"])

        # Point estimates: same model, same numbers.
        assert close(e.yield_benefit, r["yield_benefit"])
        assert close(e.net_benefit, r["net_benefit"])
        assert close(e.breakeven_cost, r["breakeven_cost"])

        # Breakeven probability: same definition (coefficient uncertainty only, b0–b1 covariance 0), exact
        # here vs simulated there (L2).
        assert e.probability_basis == "mean_response"
        assert e.breakeven_probability == pytest.approx(r["breakeven_prob"], abs=MC_TOL)

        # Interval: deliberately different (L1). The legacy "95% CI" moved both coefficients one SE together.
        legacy_low = r["yield"] * ((p["b0"] - p["b0_se"]) + (p["b1"] - p["b1_se"]) * x[1])
        legacy_high = r["yield"] * ((p["b0"] + p["b0_se"]) + (p["b1"] + p["b1_se"]) * x[1])
        assert close(r["yield_benefit_low"], legacy_low)
        assert close(r["yield_benefit_high"], legacy_high)


def test_alfalfa() -> None:
    params = legacy("alfalfa")
    programs = {p["id"]: p for p in params["programs"]}
    fixture = rows("alfalfa")
    assert len(fixture) > 0
    for r in fixture:
        p = programs[int(r["program_id"])]
        assert close(r["total_cost"], p["default_cost"] + r["appl_cost"] * p["applications"])
        assert p["residual_mean"] == 0
        x = [
            1.0,
            1.0 if r["duration_40"] else 0.0,
            (1 - p["defoliation_theta"]) * r["defoliation"],
            (p["rfq_theta"] - 1) * r["rfq"],
        ]
        b = linear_benefit(list(p["coefficients"].values()), p["covariance"], x)
        e = economics(
            b,
            field_sd=p["residual_sd"],
            crop_yield=r["hay_yield"],
            price=r["hay_price"],
            total_cost=r["total_cost"],
        )

        # Same model and the same delta-method 95% interval.
        for k in ("yield_benefit", "yield_benefit_low", "yield_benefit_high", "net_benefit",
                  "net_benefit_low", "net_benefit_high", "breakeven_cost"):  # fmt: skip
            assert close(getattr(e, k), r[k]), k

        # Same definition (coefficients + a per-program residual SD), exact vs simulated.
        assert e.probability_basis == "field"
        assert e.breakeven_probability == pytest.approx(r["breakeven_prob"], abs=MC_TOL)
