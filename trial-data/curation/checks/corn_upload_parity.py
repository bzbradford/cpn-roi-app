"""Clean corn trials vs the legacy upload tool's per-treatment summaries (reference/upload-tool-db/*.parquet).

    uv run python -m curation.checks.corn_upload_parity

For each legacy summary row (trial × product × rate × timing: plot count and mean yield), look for a
treatment in the clean trial with the same plot count and mean yield (within 0.05 bu/A: the legacy tool
stored yields at lower precision). Mismatches are reported by kind; on 2026-12-11 all 17 were treatments
the legacy tool pooled (rates or placements the source keeps apart, DI16).
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

DATA = Path(__file__).resolve().parent.parent.parent / "data" / "corn-foliar"


def _sheet(wb, name: str) -> pd.DataFrame:
    rows = list(wb[name].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=[str(c).removesuffix(" *") for c in rows[0]])


def main() -> None:
    totals: Counter[str] = Counter()
    differs = []
    for path in sorted((DATA / "clean").glob("*.xlsx")):
        wb = load_workbook(path, read_only=True)
        trial = {
            r[0].removesuffix(" *"): r[1] for r in wb["Trial"].iter_rows(min_row=2, values_only=True) if r[0]
        }
        legacy = trial.get("Legacy trial ID")
        refs = list((DATA / "reference/upload-tool-db").glob(f"*/{legacy}.parquet"))
        if not refs:
            totals["no legacy summary"] += 1
            continue
        ref = pd.read_parquet(refs[0])
        if "n_imperial_yield" not in ref:
            totals["legacy summary without yield"] += 1
            continue
        plots = _sheet(wb, "Plots")
        harvests = _sheet(wb, "Harvests").merge(plots[["Plot", "Trt"]], on="Plot")
        ours = harvests.groupby("Trt")["Yield (bu/A)"].agg(["mean", "count"])
        for r in ref.itertuples():
            totals["legacy rows"] += 1
            same_n = ours[ours["count"] == r.n_imperial_yield]
            if np.isclose(same_n["mean"], r.treatment_imperial_yield, atol=0.05).any():
                totals["matched"] += 1
            else:
                kind = "plot count differs" if same_n.empty else "mean differs"
                totals[kind] += 1
                differs.append(
                    (
                        kind,
                        path.stem,
                        legacy,
                        r.fungicide,
                        r.fungicide_rate,
                        r.fungicide_timing,
                        r.n_imperial_yield,
                    )
                )
    print(dict(totals))
    for d in differs:
        print("  ", *d)


if __name__ == "__main__":
    main()
