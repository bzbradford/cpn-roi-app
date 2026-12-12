"""The ingest's per-trial table vs the legacy per-trial datasets (a development check, not a pipeline step).

    uv run python -m pipeline.legacy.compare_ingest

Reads pipeline/build/<crop>/trials.csv and the legacy datasets kept with the trial data
(trial-data/data/<system>/reference/, gitignored; skipped when absent): corn's fit input, soybean's
pipeline output, alfalfa's pipeline output. For each legacy row it looks for the ingested row of the same
trial with the same treated mean, then compares the check mean, plot count and MSE. Legacy rows that pool
treatments the ingest keeps apart (rates, methods, timings: trial-data problems DI10, DI15, DI16) find no
match; MSEs differ where the legacy grouped treatments differently or fitted rep as a random effect (L27).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.ingest import BUILD, DATA

REFERENCE = Path(__file__).resolve().parents[2] / "trial-data" / "data"

LEGACY = {
    # crop: (system, file, trial column, treated, check, n, mse, tolerance on means)
    "corn": (
        "corn-foliar",
        "reference/corn_2019-2024_fit-input.csv",
        "trial",
        "treatment_imperial_yield",
        "control_imperial_yield",
        "n_imperial_yield",
        "imperial_yield_mse",
        0.05,  # the legacy upload tool stored yields at lower precision
    ),
    "soybean": (
        "soybean-white-mold",
        "reference/soybean_250401_pipeline_original.xlsx",
        "environment",
        "yield_bu_ac_treatment",
        "yield_bu_ac_control",
        "yield_bu_ac_n",
        "yield_bu_ac_mse",
        0.005,
    ),
    "alfalfa": (
        "alfalfa-foliar",
        "reference/alfalfa_250109_pipeline.csv",
        "trial",
        "imperial_yield_treatment",
        "imperial_yield_control",
        "imperial_yield_n",
        "imperial_yield_mse",
        0.001,
    ),
}


# Legacy corn trials that are another legacy trial again (trial-data DI35): curated once, under the other ID.
LEGACY_DUPLICATES = {"21_MI_1-Xy": "2021_MI_Foliar728"}


def legacy_key(crop: str, value: object) -> tuple[str, int | None]:
    """A legacy row's trial → (the clean trial's legacy ID, alfalfa cut)."""
    if crop == "soybean":
        return f"Environment {int(value)}", None
    if crop == "alfalfa":
        m = re.match(r"(.+)_cut(\d)", str(value))
        return (m[1], int(m[2])) if m else (str(value), None)
    return str(value), None


def compare(crop: str) -> Counter[str] | None:
    system, file, trial, treated, check, n, mse, tol = LEGACY[crop]
    path = REFERENCE / system / file
    if not path.is_file():
        return None
    ref = pd.read_excel(path) if path.suffix == ".xlsx" else pd.read_csv(path, na_values=["MISSING_VALUE"])
    rows = pd.read_csv(BUILD / crop / "trials.csv", dtype={"trial_id": str})
    legacy_ids = pd.read_csv(DATA / system / "trials.csv", dtype=str).set_index("trial_id")["legacy_id"]
    rows["legacy"] = rows["trial_id"].map(legacy_ids).str.replace(r" \(trial .*\)$", "", regex=True)
    out: Counter[str] = Counter()
    ratios = []
    for r in ref.to_dict("records"):
        if pd.isna(r[treated]):
            out["legacy row without a mean"] += 1
            continue
        lid, cut = legacy_key(crop, r[trial])
        if crop == "corn" and lid in LEGACY_DUPLICATES:
            out[f"legacy duplicate of another legacy trial ({LEGACY_DUPLICATES[lid]})"] += 1
            continue
        ours = rows[rows["legacy"] == lid]
        if cut is not None:
            ours = ours[ours["harvest"] == cut]
        if ours.empty:
            out["trial not ingested"] += 1
            continue
        hit = ours[np.isclose(ours["yield_treated"], r[treated], atol=tol)]
        if hit.empty:
            out["no ingested treatment with this mean (legacy pooling)"] += 1
            continue
        h = hit.iloc[0]
        out["matched"] += 1
        out["check mean " + ("same" if np.isclose(h["yield_check"], r[check], atol=tol) else "differs")] += 1
        out["plot count " + ("same" if h["yield_treated_n"] == r[n] else "differs")] += 1
        if pd.notna(h["yield_mse"]) and pd.notna(r[mse]) and r[mse] > 0:
            same = np.isclose(h["yield_mse"], r[mse], rtol=1e-3)
            out["MSE " + ("same" if same else "differs")] += 1
            ratios.append(h["yield_mse"] / r[mse])
    if ratios:
        q = np.quantile(ratios, [0.1, 0.5, 0.9])
        out[f"MSE ratio ingest/legacy: 10%, 50%, 90% = {q[0]:.2f}, {q[1]:.2f}, {q[2]:.2f}"] = len(ratios)
    return out


def main() -> None:
    for crop in LEGACY:
        result = compare(crop)
        print(f"{crop}: " + ("legacy dataset not found" if result is None else str(dict(result))))


if __name__ == "__main__":
    main()
