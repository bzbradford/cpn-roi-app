"""Clean 2022 uniform corn trials vs the compiled sheet and the legacy analysis.

    uv run python -m curation.checks.corn_uniform_2022_parity

1. The coordinator's '22_Compiled' sheet restacks the state sheets the adapter reads: each trial's
   plot yields (by rep) should be the same multiset.
2. The legacy fit input (reference/corn_2019-2024_fit-input.csv) holds per-treatment plot counts and
   mean yields, and the check mean, for the same trials under IDs 22_XX_n: each legacy row should match
   a clean treatment with the same plot count and mean (within 0.011 bu/A: it rounds to 0.01). The legacy analysis relabelled
   the timings V10 and R1, so treatments are matched on numbers, not labels.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from curation.adapters.common import DATA
from curation.adapters.corn_uniform_2022 import SOURCE, TRIALS

CORN = DATA / "corn-foliar"


def _sheet(wb, name: str) -> pd.DataFrame:
    rows = list(wb[name].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=[str(c).removesuffix(" *") for c in rows[0]])


def main() -> None:
    wb = load_workbook(SOURCE, data_only=True, read_only=True)
    rows = list(wb["22_Compiled"].iter_rows(values_only=True))
    compiled = pd.DataFrame(
        [(*r, *[None] * len(rows[0]))[: len(rows[0])] for r in rows[3:]], columns=rows[0]
    ).dropna(subset=["Trials"])
    compiled["y"] = pd.to_numeric(compiled["Yield (bu/a)"], errors="coerce")
    legacy = pd.read_csv(CORN / "reference/corn_2019-2024_fit-input.csv")
    totals: Counter[str] = Counter()
    differs = []
    for _, county, trial_id, legacy_id, _fix in TRIALS:
        cwb = load_workbook(CORN / f"clean/{trial_id}.xlsx", read_only=True)
        plots = _sheet(cwb, "Plots")
        h = _sheet(cwb, "Harvests").merge(plots[["Plot", "Rep", "Trt"]], on="Plot")

        # 1. the compiled sheet
        name = f"22-{trial_id.split('_')[1]}-{county}"
        c = compiled[compiled["Trials"] == name]
        ours = Counter(zip(h["Rep"].astype(int), h["Yield (bu/A)"].round(3), strict=True))
        theirs = Counter(zip(c["Rep"].astype(int), c["y"].round(3), strict=True))
        if ours == theirs:
            totals["compiled: trial matches"] += 1
        else:
            totals["compiled: trial differs"] += 1
            differs.append(
                (
                    "compiled",
                    trial_id,
                    sorted((ours - theirs).items())[:3],
                    sorted((theirs - ours).items())[:3],
                )
            )

        # 2. the legacy analysis
        means = h.groupby("Trt")["Yield (bu/A)"].agg(["mean", "count"])
        ref = legacy[legacy["trial"] == legacy_id]
        if ref.empty:
            totals["legacy: trial not in the fit input"] += 1
            continue
        if np.isclose(means["mean"], ref["control_imperial_yield"].iloc[0], atol=0.011).any():
            totals["legacy: check mean matches a treatment"] += 1
        else:
            differs.append(("legacy check", trial_id, legacy_id, ref["control_imperial_yield"].iloc[0]))
        trts = _sheet(cwb, "Treatments")
        product = trts.groupby("Trt")["Product"].first()
        for r in ref.itertuples():
            totals["legacy rows"] += 1
            # Its treatment by label: the legacy timings V10 and R1 are the protocol's first and second.
            first = r.fungicide_timing == "V10"
            label = [
                t
                for t, p in product.items()
                if p.replace(" ", "").lower() == r.fungicide.lower() and (t <= 6 if first else t > 6)
            ]
            hit = means[np.isclose(means["mean"], r.treatment_imperial_yield, atol=0.011)]
            if hit.empty:
                totals["legacy rows differ"] += 1
                differs.append(
                    ("legacy", trial_id, r.fungicide, r.fungicide_timing, r.treatment_imperial_yield)
                )
                continue
            t = next((t for t in hit.index if t in label), hit.index[0])
            kind = "legacy rows matched"
            if hit["count"].iloc[0] != r.n_imperial_yield:
                kind += f", n {int(hit['count'].iloc[0])} not {int(r.n_imperial_yield)}"
            if t not in label:
                kind += ", under another treatment's label"
                differs.append(
                    ("label", trial_id, r.fungicide, r.fungicide_timing, f"is trt {t} {product[t]}")
                )
            totals[kind] += 1
    print(dict(totals))
    for d in differs:
        print("  ", *d)


if __name__ == "__main__":
    main()
