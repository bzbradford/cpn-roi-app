"""Write pipeline/legacy/params/<crop>.json from the legacy app's snapshot (pipeline/legacy/snapshot/).

    uv run python -m pipeline.import_legacy

The legacy app's parameters, checked here and annotated with the legacy-audit findings
(docs/legacy-audit.md) that apply to them, in the legacy app's own form (b0, b1 and their SEs per program
for corn and soybean; four coefficients, their covariance and a residual SD per program for alfalfa).
They were the API's parameters until the refit (D12, D16) published its own (`pipeline/publish.py`); they
stay for the parity tests against the legacy app's outputs (tests/test_legacy_parity.py), the fits'
comparisons with the legacy parameters, and the publish step's default costs, input ranges, labels and
citations. Input ranges and presets are the legacy app's UI settings.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from cpn_roi.params import is_positive_semidefinite

SNAPSHOT = Path(__file__).resolve().parent / "legacy" / "snapshot"
LEGACY_PARAMS = Path(__file__).resolve().parent / "legacy" / "params"
ALFALFA_TERMS = ("intercept", "duration_40", "defoliation", "rfq")
LEGACY_REPO = "github.com/bzbradford/cpn-roi-tools"

APPLICATION_COST = {
    "label": "Application cost",
    "unit": "$/acre",
    "default": 10,
    "min": 0,
    "max": 50,
    "step": 0.5,
    "description": "Sprayer application cost, added to the product cost for each application in a program.",
}


def legacy_commit() -> str:
    for line in (SNAPSHOT / "SOURCE.txt").read_text().splitlines():
        if line.startswith("app:"):
            return line.rsplit("@", 1)[1].strip()
    raise ValueError("SOURCE.txt has no app commit")


def read_programs(name: str) -> list[dict[str, str]]:
    with open(SNAPSHOT / f"{name}-programs.csv", newline="") as f:
        return [r for r in csv.DictReader(f) if r["enabled"].upper() == "TRUE"]


def base_program(r: dict[str, str]) -> dict:
    return {
        "id": int(r["program_id"]),
        "name": r["program_name"],
        "rate": r["application_rate"],
        "applications": int(r["n_appl"]),
        "default_cost": float(r["default_cost"]),
    }


def severity_program(r: dict[str, str], notes: list[str]) -> dict:
    return {
        **base_program(r),
        "theta": float(r["theta"]),
        "b0": float(r["b0"]),
        "b1": float(r["b1"]),
        "b0_se": float(r["b0_se"]),
        "b1_se": float(r["b1_se"]),
        "b0_b1_cov": None,
        "notes": notes,
    }


def corn(commit: str) -> dict:
    programs = []
    for r in read_programs("corn"):
        notes = []
        if float(r["b1"]) < 0:
            notes.append("Negative disease slope: the modelled benefit falls as severity rises (L9).")
        if r["n_appl"] == "0":
            notes.append(
                "No sprayer pass charged; presumably applied in-furrow at planting (L10, unconfirmed)."
            )
        programs.append(severity_program(r, notes))
    return {
        "crop": "corn",
        "model": "severity_linear",
        "name": "Corn",
        "version": f"legacy-{commit[:7]}",
        "provenance": {
            "source": f"{LEGACY_REPO} @ {commit}, data/corn-programs.csv",
            "data_years": "2019–2022 (per the legacy docs; unconfirmed, L11)",
            "cost_source": "Legacy app defaults, described as U.S. median prices (survey year unconfirmed, L11)",
            "citation": "Crop Protection Network. 2024. Corn Fungicide Return on Investment Calculator. "
            "Corn Disease Working Group.",
            "doi": "10.31274/cpn-20240724-0",
            "notes": [
                "b0–b1 covariance not published; taken as 0 (L1).",
                "No field-level residual SD; the breakeven probability covers coefficient uncertainty only (L3).",
                "The legacy tau column is unused and not carried over (L11).",
                "Severity range offered goes beyond the observed trial severities, which are not yet known (L12).",
            ],
        },
        "residual_sd": None,
        "inputs": {
            "yield": {
                "label": "Yield",
                "unit": "bu/acre",
                "default": 180,
                "min": 1,
                "max": 400,
                "step": 1,
                "description": "Typical yield, absent any disease pressure.",
            },
            "price": {
                "label": "Sale price",
                "unit": "$/bu",
                "default": 5,
                "min": 0.01,
                "max": 10,
                "step": 0.01,
                "description": "Expected sale price of harvested grain.",
            },
            "severity": {
                "label": "Disease severity",
                "unit": "%",
                "default": 1,
                "min": 0,
                "max": 50,
                "step": 1,
                "description": "Expected end-of-season disease severity on the ear leaf in a non-treated field (percent of leaf area "
                "diseased).",
                "presets": {"Low": 1, "High": 5},
            },
            "application_cost": APPLICATION_COST,
        },
        "programs": programs,
    }


def soybean(commit: str) -> dict:
    rows = read_programs("soybean")
    shared = {(r["b0"], r["b1"], r["b0_se"], r["b1_se"]) for r in rows}
    if len(shared) != 1:
        raise ValueError("soybean programs no longer share one yield model; revisit the L5 note")
    return {
        "crop": "soybean",
        "model": "severity_linear",
        "name": "Soybean (white mold)",
        "version": f"legacy-{commit[:7]}",
        "provenance": {
            "source": f"{LEGACY_REPO} @ {commit}, data/soybean-programs.csv",
            "data_years": None,
            "cost_source": "Legacy app defaults, described as U.S. median prices (check against the "
            "soybean program cost workbook, L8)",
            "citation": "Crop Protection Network. 2025. Soybean White Mold Return on Investment Calculator. "
            "North Central Regional Committee on Soybean Diseases (NCERA-137).",
            "doi": "10.31274/cpn-20250918-0",
            "notes": [
                "All programs share one yield model (b0, b1 and SEs); programs differ only by theta. "
                "The intercept gives every program a 7.3% benefit at zero disease (L5, unconfirmed).",
                "theta read as disease with the program as a proportion of non-treated disease (L6, unconfirmed).",
                "b0–b1 covariance not published; taken as 0 (L1).",
                "No field-level residual SD; the breakeven probability covers coefficient uncertainty only (L3).",
                "Severity scale and presets disagree with the legacy docs' disease index bands (L7).",
            ],
        },
        "residual_sd": None,
        "inputs": {
            "yield": {
                "label": "Yield",
                "unit": "bu/acre",
                "default": 40,
                "min": 1,
                "max": 80,
                "step": 1,
                "description": "Typical yield, absent any disease pressure.",
            },
            "price": {
                "label": "Sale price",
                "unit": "$/bu",
                "default": 12,
                "min": 0.01,
                "max": 18,
                "step": 0.01,
                "description": "Expected sale price of harvested grain.",
            },
            "severity": {
                "label": "White mold severity",
                "unit": "DIX",  # a disease severity index, not a percentage (L7)
                "default": 15,
                "min": 0,
                "max": 50,
                "step": 1,
                "description": "Expected end-of-season white mold disease severity index (DIX, on a 0–100 "
                "scale) in a non-treated field.",
                "presets": {"Low": 15, "High": 30},
            },
            "application_cost": APPLICATION_COST,
        },
        "programs": [severity_program(r, []) for r in rows],
    }


def alfalfa(commit: str) -> dict:
    cov = json.loads((SNAPSHOT / "alfalfa-covariance.json").read_text())
    if cov["order"] != ["intercept", "duration_effect", "defol_effect", "rfq_effect"]:
        raise ValueError(f"unexpected covariance order {cov['order']}")
    programs = []
    for r in read_programs("alfalfa"):
        name = r["program_name"]
        app_cov, analysis_cov = cov["app"][name], cov["analysis"][name]
        if app_cov != analysis_cov:
            raise ValueError(f"{name}: app covariance differs from the original analysis (L17)")
        programs.append(
            {
                **base_program(r),
                "coefficients": dict(
                    zip(
                        ALFALFA_TERMS,
                        (float(r[k]) for k in ("intercept", "duration_effect", "defol_effect", "rfq_effect")),
                        strict=True,
                    )
                ),
                "covariance": app_cov,
                "defoliation_theta": float(r["defol_theta"]),
                "rfq_theta": float(r["rfq_theta"]),
                "residual_mean": float(r["residuals_mean"]),
                "residual_sd": float(r["residuals_sd"]),
            }
        )
    return {
        "crop": "alfalfa",
        "model": "alfalfa_meta",
        "name": "Alfalfa",
        "version": f"legacy-{commit[:7]}",
        "provenance": {
            "source": f"{LEGACY_REPO} @ {commit}, data/alfalfa-programs.csv and data/alfalfa_cov_matrix.R "
            "(covariance identical to the original alfalfa meta-analysis app)",
            "data_years": None,
            "cost_source": "Legacy app defaults (2025 alfalfa fungicide cost survey, unconfirmed)",
            "citation": "Crop Protection Network. 2025. Alfalfa Fungicide Return on Investment Calculator. "
            "Alfalfa Pest Management Working Group.",
            "doi": "10.31274/cpn-20250804-0",
            "notes": [
                "Yield is dry tons per acre for the next cutting; whether the price is per dry or as-fed "
                "ton is unconfirmed (L13).",
                "Defoliation (percent) and RFQ (index) are passed to the model on these scales; "
                "fitting scales unconfirmed (L14).",
            ],
        },
        "inputs": {
            "yield": {
                "label": "Hay yield",
                "unit": "dry ton/acre",
                "default": 1,
                "min": 0.1,
                "max": 2,
                "step": 0.1,
                "description": "Expected alfalfa dry yield on the next cutting.",
            },
            "price": {
                "label": "Hay price",
                "unit": "$/ton",
                "default": 150,
                "min": 100,
                "max": 300,
                "step": 1,
                "description": "Expected sale price of hay.",
            },
            "rfq": {
                "label": "Relative forage quality",
                "unit": "RFQ",
                "default": 150,
                "min": 100,
                "max": 250,
                "step": 1,
                "description": "Expected relative forage quality at harvest; 150 or more is typically 'Prime'.",
            },
            "defoliation": {
                "label": "Defoliation",
                "unit": "%",
                "default": 5,
                "min": 0,
                "max": 50,
                "step": 1,
                "description": "Expected defoliation on the day of cutting in a non-treated field.",
            },
            "cutting_interval": {
                "label": "Cutting interval",
                "unit": "days",
                "default": 30,
                "min": 30,
                "max": 40,
                "step": 10,
                "description": "Number of days between cuttings; for the first cut, leave the default.",
                "presets": {"30 days": 30, "40 days": 40},
            },
            "application_cost": APPLICATION_COST,
        },
        "programs": programs,
    }


def check(data: dict) -> None:
    """The checks the old parameter schema made on load: ranges, unique ids, alfalfa's covariance."""
    for name, spec in data["inputs"].items():
        values = [spec["default"], *spec.get("presets", {}).values()]
        if not all(spec["min"] <= v <= spec["max"] for v in values):
            raise ValueError(f"{data['crop']}: {name} default or preset outside its range")
    ids = [p["id"] for p in data["programs"]]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{data['crop']}: duplicate program ids")
    for p in data["programs"]:
        cov = p.get("covariance")
        if cov is not None and not (
            all(abs(cov[i][j] - cov[j][i]) <= 1e-12 for i in range(4) for j in range(4))
            and is_positive_semidefinite(cov)
        ):
            raise ValueError(f"{data['crop']}: {p['name']} covariance not symmetric PSD")


def load(crop: str) -> dict:
    """A crop's legacy parameters (as written by `main`)."""
    return json.loads((LEGACY_PARAMS / f"{crop}.json").read_text())


def main() -> None:
    commit = legacy_commit()
    LEGACY_PARAMS.mkdir(exist_ok=True)
    for build in (corn, soybean, alfalfa):
        data = build(commit)
        check(data)
        path = LEGACY_PARAMS / f"{data['crop']}.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {path} ({len(data['programs'])} programs)")


if __name__ == "__main__":
    main()
