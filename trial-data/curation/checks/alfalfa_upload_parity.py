"""Clean alfalfa trials vs the legacy pipeline's per-trial summaries (reference/alfalfa_250109_pipeline.csv).

    uv run python -m curation.checks.alfalfa_upload_parity

The legacy dataset has one row per source file (trial × cut × cutting interval × variety) × fungicide,
pooling insecticide treatments with the fungicide they were applied with. For each row, take the clean
plots of that cut, interval and variety whose fungicides (insecticides and adjuvants aside) are the
legacy fungicide's, and compare the plot count and mean dry matter yield (within 0.005 T/A).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from curation.schema import aliases, products, split_treatment

DATA = Path(__file__).resolve().parent.parent.parent / "data" / "alfalfa-foliar"


def _sheet(wb, name: str) -> pd.DataFrame:
    rows = list(wb[name].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=[str(c).removesuffix(" *") for c in rows[0]])


def fungicides(names) -> frozenset[str]:
    return frozenset(
        n
        for n in names
        if n and products().get(n, {}).get("type") not in ("insecticide", "adjuvant", "check")
    )


def main() -> None:
    ref = pd.read_csv(DATA / "reference/alfalfa_250109_pipeline.csv", na_values=["MISSING_VALUE"])
    clean = {}
    for path in sorted((DATA / "clean").glob("*.xlsx")):
        wb = load_workbook(path, read_only=True)
        trial = {
            r[0].removesuffix(" *"): r[1] for r in wb["Trial"].iter_rows(min_row=2, values_only=True) if r[0]
        }
        t = _sheet(wb, "Treatments")
        f_of = t.groupby("Trt")["Product"].apply(fungicides)
        p = _sheet(wb, "Plots")
        h = _sheet(wb, "Harvests").merge(p, on="Plot")
        h["fungicides"] = h["Trt"].map(f_of)
        if "Hybrid or variety" not in h or h["Hybrid or variety"].isna().all():
            h["Hybrid or variety"] = trial.get("Hybrid or variety")
        clean[trial["Legacy trial ID"]] = h
    totals: Counter[str] = Counter()
    differs = []
    for r in ref.itertuples():
        m = re.match(r"(.+?)_cut(\d)(?: Duration (\d+))?(?: (.+))?$", r.trial)
        legacy, cut, interval, variety = m[1], int(m[2]), m[3], m[4]
        h = clean[legacy]
        sel = h[h["Harvest"] == cut]
        if interval:
            sel = sel[sel["Cutting interval (days)"] == int(interval)]
        if variety in ("Conventional", "Low Lignin"):  # 17220's files are named by class, not variety
            sel = sel[sel["Alfalfa class"] == variety]
        elif variety and sel["Hybrid or variety"].nunique() > 1:
            sel = sel[sel["Hybrid or variety"].astype(str) == variety]
        expr = aliases().get(r.fungicide, r.fungicide)
        want = fungicides(split_treatment(expr))
        sel = sel[sel["fungicides"] == want]
        totals["legacy rows"] += 1
        same_mean = bool(
            np.isclose(sel["Dry matter yield (T/A)"].mean(), r.imperial_yield_treatment, atol=0.005)
        )
        if same_mean and len(sel) == r.imperial_yield_n:
            totals["matched"] += 1
        elif same_mean:
            totals["mean matches, legacy n differs"] += 1
            differs.append(("n only", r.trial, r.fungicide, r.imperial_yield_n, len(sel)))
        else:
            totals["differs"] += 1
            differs.append(
                (
                    r.trial,
                    r.fungicide,
                    r.fungicide_rate,
                    r.imperial_yield_n,
                    len(sel),
                    r.imperial_yield_treatment,
                    round(sel["Dry matter yield (T/A)"].mean(), 3),
                )
            )
    print(dict(totals))
    for d in differs:
        print("  ", *d)


if __name__ == "__main__":
    main()
