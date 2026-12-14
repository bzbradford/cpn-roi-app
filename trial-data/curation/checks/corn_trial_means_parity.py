"""Corn trial means vs the legacy fit input, and the ANOVA workbook vs the plots where both exist.

    uv run python -m curation.checks.corn_trial_means_parity

1. Trials known only from their means (a 'Trial means' sheet): each legacy fit row (treatment mean,
   plot count, check mean, MSE) should be one of the trial's means.
2. Trials in the ANOVA workbook that also have plot data: each workbook mean should be the mean of a
   treatment's plots, with the workbook's rep count as its plot count. Differences are errors in the
   workbook (or in the plot files), and the legacy fit inherited them. The 2019–2020 uniform trials and
   the 2021 uniform and 2021–22 Xyway trials are left to checks/corn_uniform_2019_2020_parity.py and
   corn_uniform_2021_2022_parity.py, which refit the coordinator's model (their workbook means are LS-means
   where plots are missing). Upload-tool trials also in the workbook under
   another ID (corn_upload.ANOVA_IDS, DI35) are checked under their workbook ID.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from curation.adapters.common import DATA
from curation.adapters.corn_trial_means import legacy_id, read
from curation.adapters.corn_uniform_2019_2020 import TRIALS
from curation.adapters.corn_uniform_2021_2022 import TRIALS as TRIALS_2021_2022
from curation.adapters.corn_upload import ANOVA_IDS

CORN = DATA / "corn-foliar"
REFITTED = {t.legacy_id for t in (*TRIALS, *TRIALS_2021_2022)}  # checked by their own parity checks
TOL = 0.011  # the legacy files round to 0.01


def _sheet(wb, name: str) -> pd.DataFrame:
    rows = list(wb[name].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=[str(c).removesuffix(" *") for c in rows[0]])


def main() -> None:
    fit = pd.read_csv(CORN / "reference/corn_2019-2024_fit-input.csv")
    workbook: dict[str, list[dict]] = {}
    for r in read():
        workbook.setdefault(legacy_id(r)[0], []).append(r)
    totals: Counter[str] = Counter()
    differs = []
    for path in sorted((CORN / "clean").glob("*.xlsx")):
        wb = load_workbook(path, read_only=True)
        trial = {str(r[0]).removesuffix(" *"): r[1] for r in wb["Trial"].iter_rows(values_only=True) if r[0]}
        lid = trial.get("Legacy trial ID")
        lid = ANOVA_IDS.get(lid, lid)  # an upload-tool trial also in the ANOVA workbook (DI35)
        if "Trial means" in wb.sheetnames:
            m = _sheet(wb, "Trial means")
            y = m[m["Measure"] == "yield_bu_a"]
            ref = fit[fit["trial"] == lid]
            if ref.empty:
                totals["means trial not in the legacy fit"] += 1
                continue
            check = y[y["Trt"] == 1]["Mean"].iloc[0]
            for r in ref.itertuples():
                totals["legacy rows"] += 1
                if np.isnan(r.treatment_imperial_yield):
                    totals["legacy rows without a mean (blank in the workbook too)"] += 1
                    continue
                hit = y[(y["Trt"] > 1) & np.isclose(y["Mean"], r.treatment_imperial_yield, atol=TOL)]
                ok_check = np.isclose(check, r.control_imperial_yield, atol=TOL)
                ok_mse = np.isclose(y["MSE"].iloc[0], r.imperial_yield_mse, rtol=1e-3)
                if hit.empty or not ok_check or not ok_mse:
                    totals["legacy rows differ"] += 1
                    differs.append(("means", path.stem, lid, r.fungicide, r.treatment_imperial_yield))
                elif (hit["Plots"] != r.n_imperial_yield).all():
                    totals["legacy rows matched, plot count differs"] += 1
                    differs.append(("n", path.stem, lid, r.fungicide, r.n_imperial_yield, list(hit["Plots"])))
                else:
                    totals["legacy rows matched"] += 1
        elif lid in workbook and "Harvests" in wb.sheetnames and lid not in REFITTED:
            plots = _sheet(wb, "Plots")
            h = _sheet(wb, "Harvests").merge(plots[["Plot", "Trt"]], on="Plot")
            means = h.groupby("Trt")["Yield (bu/A)"].agg(["mean", "count"])
            for r in workbook[lid]:
                totals["workbook rows of trials with plots"] += 1
                hit = means[np.isclose(means["mean"], float(r["yield"]), atol=TOL)]
                if hit.empty:
                    totals["workbook mean not in the plots"] += 1
                    differs.append(("plots", path.stem, lid, r["fungicide"], r["timing"], r["yield"]))
                elif (hit["count"] != r["rep"]).all():
                    totals["workbook mean matches, rep count differs"] += 1
                    differs.append(("rep", path.stem, lid, r["fungicide"], r["rep"], list(hit["count"])))
                else:
                    totals["workbook mean matches the plots"] += 1
    print(dict(totals))
    for d in differs:
        print("  ", *d)


if __name__ == "__main__":
    main()
