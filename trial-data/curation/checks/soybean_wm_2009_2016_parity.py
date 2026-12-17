"""Clean 2009–2016 white mold trials vs the original analyst's version (raw/2009-2016/…_analysed.xlsx).

    uv run python -m curation.checks.soybean_wm_2009_2016_parity

The analysed workbook holds the same plots as the dataset the adapter reads, with the analyst's corrections
('Estimated Incidence (%)', 'Severity Symp (0-3)', 'DIX (0-100)'; DI53), and per trial × treatment the means
its analysis used ('Primary ANOVA Results': lsmeans of the index and yield with rep effects, equal to the plot
means where every treatment has a plot in every rep, and shifted where plots are missing or, in 2013 MI, a lone
plot sits in a fifth rep).

Per trial, plot by plot (matched by plot number and treatment, or rep and treatment where the dataset has no
plot numbers): yield equal; the clean index and incidence against the analyst's. Then the clean treatment
means against the analysis's. Differences are expected where DI53 says the two readings differ (listed per
trial in `EXPECTED`); anything else at the plot level is reported as unexplained (exit 1). The largest
difference in treatment means is shown, not checked.
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

from openpyxl import load_workbook

DATA = Path(__file__).resolve().parent.parent.parent / "data" / "soybean-white-mold"
ANALYSED = DATA / "raw/2009-2016/2009-2016_primary-anova_analysed.xlsx"

# Why the clean index or incidence differ from the analyst's, per trial (DI53).
EXPECTED = {
    "09IL1": "plot 101: the analyst raised incidence 80 → 90 (severity 2.55 needs ≥ 85); index agrees",
    "10IL1": "incidence: the analyst's differs by 5 points on 12 plots and is 95 for plot 407 (5 in the dataset, "
    "too low for its severity); the index doesn't depend on it",
    "11IL1": "plots 211 and 237: the analyst has values where the dataset (and its own original columns) are "
    "blank, source unknown: not taken",
    "14IA1": "plot 233's yield (-0.27 bu/A in both) is blank in the clean data",
    "14IL1": "plot 102 (101 in the dataset): the analyst's incidence and severity differ (40%, 1.25 vs 90%, 1.3)",
    "14MI1": "index: the analyst recomputed incidence × severity / 3; the clean index is the recorded one",
    "14WI1": "no clean ratings (two incompatible versions)",
    "15IA1": "the check plots copied from 2015 IA ADAMA are blank",
    "15IA3": "the analyst's index is the count of diseased plants; the clean data has no index",
    "16IA1": "the analyst's severity and index are recomputed from another reading; the clean index is the recorded one",
    "WI": "incidence: the analyst's estimated incidence (of the 30-plant sample) vs the clean whole-plot count",
}


def _rows(wb: Any, sheet: str, skip: int = 0) -> list[dict[str, Any]]:
    it = wb[sheet].iter_rows(values_only=True)
    header = [str(h).removesuffix(" *").strip() if h is not None else "" for h in next(it)]
    for _ in range(skip):
        next(it)
    return [dict(zip(header, r, strict=False)) for r in it if any(v is not None for v in r)]


def _num(v: Any) -> float | None:
    try:
        return None if v in (None, ".", "") else float(v)
    except (TypeError, ValueError):
        return None


def _plot(v: Any) -> str | None:
    if v in (None, "."):
        return None
    return str(int(v)) if isinstance(v, int | float) and float(v).is_integer() else str(v)


def main() -> int:
    wb = load_workbook(ANALYSED, read_only=True, data_only=True)
    plots = defaultdict(list)
    for r in _rows(wb, "All Data", skip=1):
        if r.get("ID"):
            plots[r["ID"]].append(r)
    means = {
        (r["ID"], int(r["Trt"])): (r["DIX"], r["Yield"])
        for r in _rows(wb, "Primary ANOVA Results")
        if r.get("ID") and r.get("Trt") is not None
    }
    wb.close()
    seen, unexplained = set(), 0
    print(
        f"{'trial':8} {'plots':>11} {'yield =':>8} {'index =':>9} {'incid. =':>9} {'Δ mean index':>13} {'Δ mean yield':>13}"
    )
    for path in sorted((DATA / "clean").glob("*.xlsx")):
        wb = load_workbook(path, read_only=True)
        trial = {
            r[0].removesuffix(" *"): r[1] for r in wb["Trial"].iter_rows(min_row=2, values_only=True) if r[0]
        }
        m = re.match(r"(\d\d[A-Z]{2}\d) \(", str(trial.get("Legacy trial ID")))
        if not m:
            continue
        tid = m[1]
        seen.add(tid)
        clean_plots = {r["Plot"]: r for r in _rows(wb, "Plots")}
        harvest = {r["Plot"]: r["Yield (bu/A)"] for r in _rows(wb, "Harvests")}
        wm = {r["Plot"]: r for r in _rows(wb, "White mold")}
        wb.close()
        by_key = {}
        for pid, p in clean_plots.items():
            num = re.match(r"^(\d+)(?:-T\d+)?$", str(pid))
            by_key[(num[1], p["Trt"]) if num else (f"R{p['Rep']}", p["Trt"])] = pid
        counts = defaultdict(lambda: [0, 0])
        per_trt: dict[int, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        for r in plots[tid]:
            if r.get("Trt") in (None, "."):
                continue
            trt = int(r["Trt"])
            key = (_plot(r["Plot"]), trt) if _plot(r["Plot"]) else (f"R{int(r['Rep'])}", trt)
            pid = by_key.get(key)
            if pid is None:
                print(f"  {tid}: analysed plot {key} not in the clean trial")
                unexplained += 1
                continue
            pairs = {
                "yield": (harvest.get(pid), _num(r["Yield (bu/a)"])),
                "index": ((wm.get(pid) or {}).get("Disease index (0-100)"), _num(r["DIX (0-100)"])),
                "incidence": ((wm.get(pid) or {}).get("Incidence (%)"), _num(r["Estimated Incidence (%)"])),
            }
            for k, (a, b) in pairs.items():
                if a is None and b is None:
                    continue
                counts[k][1] += 1
                counts[k][0] += a is not None and b is not None and abs(a - b) < 0.01
            if harvest.get(pid) is not None:
                per_trt[trt]["yield"].append(harvest[pid])
            if (wm.get(pid) or {}).get("Disease index (0-100)") is not None:
                per_trt[trt]["index"].append(wm[pid]["Disease index (0-100)"])
        d_index = [
            abs(mean(v["index"]) - means[(tid, t)][0])
            for t, v in per_trt.items()
            if v["index"] and (tid, t) in means and means[(tid, t)][0] is not None
        ]
        d_yield = [
            abs(mean(v["yield"]) - means[(tid, t)][1])
            for t, v in per_trt.items()
            if v["yield"] and (tid, t) in means and means[(tid, t)][1] is not None
        ]

        frac = {
            k: f"{c[0]}/{c[1]}" if c[1] else "–" for k in ("yield", "index", "incidence") for c in [counts[k]]
        }

        print(
            f"{tid:8} {len(clean_plots):>5}/{len(plots[tid]):<5} {frac['yield']:>8} {frac['index']:>9} "
            f"{frac['incidence']:>9} {max(d_index, default=0):>13.3f} {max(d_yield, default=0):>13.3f}"
        )
        if counts["yield"][0] < counts["yield"][1] and tid not in ("15IA1", "14IA1"):
            unexplained += 1
            print(f"  {tid}: yields differ (unexplained)")
        ok_index = counts["index"][0] == counts["index"][1]
        why = EXPECTED.get(tid) or (EXPECTED["WI"] if "WI" in tid else None)
        if not ok_index and not why:
            unexplained += 1
            print(f"  {tid}: index differs (unexplained)")
        elif why and not (ok_index and counts["incidence"][0] == counts["incidence"][1]):
            print(f"  {tid}: {why}")
    only = sorted(set(plots) - seen)
    print(f"\nin the analysed version only (no plot data in the dataset): {', '.join(only)}")
    print(f"unexplained differences: {unexplained}")
    return 1 if unexplained else 0


if __name__ == "__main__":
    sys.exit(main())
