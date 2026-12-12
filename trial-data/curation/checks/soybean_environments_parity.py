"""Clean soybean trials vs the legacy pipeline's per-environment summaries (reference/soybean_250401_pipeline_original.xlsx).

    uv run python -m curation.checks.soybean_environments_parity

The legacy summaries are per environment × program, a program being each application's product and
growth stage as written ('Cobra-V4/V5-Endura-R1-NA-NA'), ignoring rate and spray method (DI15). For each
clean plot, rebuild that key from its source row (Source extras keep the row), then compare each legacy
row's plot count and mean yield with the clean plots of that key (within 0.005 bu/A).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

DATA = Path(__file__).resolve().parent.parent.parent / "data" / "soybean-white-mold"


def _sheet(wb, name: str) -> pd.DataFrame:
    rows = list(wb[name].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=[str(c).removesuffix(" *") for c in rows[0]])


def _key(row: pd.Series) -> str:
    parts = []
    for k in (1, 2, 3):
        for col in (f"Application {k} - Product", f"Application {k} - growth stage"):
            v = row.get(col)
            parts.append("NA" if pd.isna(v) or str(v).strip() in ("", ".") else str(v).strip())
    return "-".join(parts)


def main() -> None:
    ref = pd.read_excel(DATA / "reference/soybean_250401_pipeline_original.xlsx")
    totals: Counter[str] = Counter()
    differs = []
    relabelled: Counter[tuple[str, str]] = Counter()
    by_env = {}
    for path in sorted((DATA / "clean").glob("*.xlsx")):
        wb = load_workbook(path, read_only=True)
        trial = {
            r[0].removesuffix(" *"): r[1] for r in wb["Trial"].iter_rows(min_row=2, values_only=True) if r[0]
        }
        env = int(re.search(r"Environment (\d+)", trial["Legacy trial ID"])[1])
        src = (
            DATA / "raw/environments" / (f"Environment_{env}.csv" if env == 12 else f"Environment_{env}.xlsx")
        )
        raw = pd.read_csv(src) if src.suffix == ".csv" else pd.read_excel(src)
        extras = _sheet(wb, "Source extras")
        rows = extras[extras["Source column"] == "Program 1"][["Source row", "Plot"]]
        rows["key"] = [_key(raw.iloc[int(r) - 2]) for r in rows["Source row"]]
        h = _sheet(wb, "Harvests").merge(rows, on="Plot")
        by_env[env] = h
    for r in ref.itertuples():
        h = by_env.get(int(r.environment))
        if h is None:
            totals["environment not converted"] += 1
            continue
        sel = h[h["key"] == r.program]
        totals["legacy rows"] += 1
        if len(sel) == r.yield_bu_ac_n and np.isclose(
            sel["Yield (bu/A)"].mean(), r.yield_bu_ac_treatment, atol=0.005
        ):
            totals["matched"] += 1
            continue
        # The legacy pipeline relabelled some timings (V5 → V4/V5, Planting → After Planting or IF):
        # accept a key of this environment with the same plot count and mean.
        g = h.groupby("key")["Yield (bu/A)"].agg(["count", "mean"])
        same = g[(g["count"] == r.yield_bu_ac_n) & np.isclose(g["mean"], r.yield_bu_ac_treatment, atol=0.005)]
        if len(same):
            totals["matched, timing relabelled by the legacy pipeline"] += 1
            relabelled[(r.program, same.index[0])] += 1
        else:
            totals["differs"] += 1
            differs.append(
                (
                    int(r.environment),
                    r.program,
                    r.yield_bu_ac_n,
                    len(sel),
                    round(r.yield_bu_ac_treatment, 2),
                    round(sel["Yield (bu/A)"].mean(), 2) if len(sel) else None,
                )
            )
    print(dict(totals))
    for (legacy, ours), n in relabelled.most_common():
        print(f"   relabelled ×{n}: {legacy}  ←  {ours}")
    for d in differs:
        print("  ", *d)


if __name__ == "__main__":
    main()
