"""Clean alfalfa trials vs the legacy pipeline's per-trial summaries (reference/alfalfa_250109_pipeline.csv).

    uv run python -m curation.checks.alfalfa_upload_parity

The legacy dataset has one row per source file (trial × cut × cutting interval × variety) × fungicide,
pooling insecticide treatments with the fungicide they were applied with. For each row, take the clean
plots of that cut, interval and variety whose fungicides applied before that cut (insecticides and
adjuvants aside) are the legacy fungicide's, and compare the plot count and mean dry matter yield.

The legacy pipeline read the copies in `raw/upload-tool/`, whose yields are rounded to 1 or 2 decimals; the
clean trials come from the full-precision files (DI49). So a mean matches within half the rounding step of
the copy the legacy row came from (0.05 T/A for 1 decimal, 0.005 for 2). Trials whose programs the originals
corrected (`PROGRAMS`, `APPLIED_CUTS` in the adapter) are listed apart: their legacy rows pool plots by what
the upload sheets listed, not by what was sprayed. The rows of a file that copies another trial's plots,
not curated (`DUPLICATES`), are counted apart.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from curation.adapters.alfalfa_upload import APPLIED_CUTS, DUPLICATES, PROGRAMS, RENAMES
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


def before_cut(t: pd.DataFrame) -> tuple[dict[tuple[int, int], frozenset[str]], dict[tuple[int, int], set]]:
    """(treatment, cut) → the fungicides applied before that cut, and their rates, from the treatments' notes
    ('before cut N')."""
    out: dict[tuple[int, int], set[str]] = {}
    rates: dict[tuple[int, int], set] = {}
    for r in t.itertuples():
        m = re.match(r"before cut (\d)", str(r.Notes or ""))
        if m:
            out.setdefault((r.Trt, int(m[1])), set()).add(r.Product)
            if r.Product in fungicides([r.Product]):
                rates.setdefault((r.Trt, int(m[1])), set()).add(r.Rate)
    return {k: fungicides(v) for k, v in out.items()}, rates


def rounding(stem: str) -> float:
    """Half the rounding step of the yields in the copy the legacy pipeline read (`raw/upload-tool/`)."""
    path = next((DATA / "raw/upload-tool").glob(f"{stem[:30]}*.xlsx"), None)
    if path is None:
        return 0.005
    wb = load_workbook(path, read_only=True, data_only=True)
    rows = wb["user_input"].iter_rows(values_only=True)
    col = [str(h).strip() for h in next(rows)].index("DMYield (T/A)")
    decimals = max(
        (len(repr(float(r[col])).split(".")[1].rstrip("0")) for r in rows if isinstance(r[col], int | float)),
        default=2,
    )
    return 0.5 * 10 ** -min(decimals, 3) + 1e-9


def main() -> None:
    ref = pd.read_csv(DATA / "reference/alfalfa_250109_pipeline.csv", na_values=["MISSING_VALUE"])
    clean = {}
    for path in sorted((DATA / "clean").glob("*.xlsx")):
        wb = load_workbook(path, read_only=True)
        trial = {
            r[0].removesuffix(" *"): r[1] for r in wb["Trial"].iter_rows(min_row=2, values_only=True) if r[0]
        }
        t = _sheet(wb, "Treatments")
        applied, rates = before_cut(t)
        p = _sheet(wb, "Plots")
        h = _sheet(wb, "Harvests").merge(p, on="Plot")
        h["fungicides"] = [
            applied.get((trt, cut), frozenset()) for trt, cut in zip(h["Trt"], h["Harvest"], strict=True)
        ]
        h["rates"] = [rates.get((trt, cut), set()) for trt, cut in zip(h["Trt"], h["Harvest"], strict=True)]
        if "Hybrid or variety" not in h or h["Hybrid or variety"].isna().all():
            h["Hybrid or variety"] = trial.get("Hybrid or variety")
        clean[trial["Legacy trial ID"]] = h
    totals: Counter[str] = Counter()
    differs, corrected = [], []
    for r in ref.itertuples():
        m = re.match(r"(.+?)_cut(\d)(?: Duration (\d+))?(?: (.+))?$", r.trial)
        legacy, cut, interval, variety = m[1], int(m[2]), m[3], m[4]
        totals["legacy rows"] += 1
        if legacy in DUPLICATES:
            totals["copies of another trial, not curated (DI49)"] += 1
            continue
        h = clean[legacy]
        sel = h[h["Harvest"] == cut]
        if interval:
            sel = sel[sel["Cutting interval (days)"] == int(interval)]
        if variety in ("Conventional", "Low Lignin"):  # 17220's files are named by class, not variety
            sel = sel[sel["Alfalfa class"] == variety]
        elif variety and sel["Hybrid or variety"].nunique() > 1:
            sel = sel[sel["Hybrid or variety"].astype(str) == variety]
        name = RENAMES.get((legacy, r.fungicide), r.fungicide)
        expr = aliases().get(name, name)
        want = fungicides(split_treatment(expr))
        sel = sel[sel["fungicides"] == want]
        same_mean = bool(
            np.isclose(
                sel["Dry matter yield (T/A)"].mean(), r.imperial_yield_treatment, atol=rounding(r.trial)
            )
        )
        if same_mean and len(sel) == r.imperial_yield_n:
            totals["matched"] += 1
        elif legacy in PROGRAMS or legacy in APPLIED_CUTS:
            totals["programs corrected by the originals (DI49)"] += 1
            corrected.append((r.trial, r.fungicide, r.imperial_yield_n, len(sel)))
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
    if corrected:
        print("programs corrected by the originals (legacy trial-cut, fungicide, legacy n, clean n):")
        for d in corrected:
            print("  ", *d)


if __name__ == "__main__":
    main()
