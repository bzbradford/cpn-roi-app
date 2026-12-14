"""Clean 2021 uniform and 2021–2022 Xyway corn trials vs the coordinator's compiled sheets, ANOVA workbook
and the legacy fit.

    uv run python -m curation.checks.corn_uniform_2021_2022_parity [TRIAL_ID ...]

1. The compiled sheet ('21_combined', 'Xyway_21_comp', 'Xyway-2022_Comp', the coordinator's restacking of
   the state sheets the adapter converts): each trial's yields by treatment code, compared with the clean
   plots' (to 0.01 bu/A).
2. The ANOVA workbook and the legacy fit, as checks/corn_uniform_2019_2020_parity.py does (its docstring
   describes the matching): each workbook row matched to the plots' means or the refitted LS-means, the
   MSE compared (the mixed model's or the rep-fixed ANOVA's: the workbook has either), the legacy fit rows
   likewise. The 2021 uniform analyses used one untreated check: the second (trt 7) is left out of the
   model, as DROP lists.
Every disagreement has its explanation in EXPLAINED (and in problems.md).
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict

from openpyxl import load_workbook

from curation.adapters.common import DATA, clean_value
from curation.adapters.corn_uniform_2019_2020 import text
from curation.adapters.corn_uniform_2021_2022 import SOURCES, TRIALS
from curation.adapters.corn_upload import num
from curation.checks.corn_uniform_2019_2020_parity import _sheet, run

CLEAN = DATA / "corn-foliar/clean"
COMPILED = {"u21": "21_combined", "x21": "Xyway_21_comp", "x22": "Xyway-2022_Comp"}

# Treatments the workbook's analysis left out: the 2021 uniform protocol's second untreated check (trt 7;
# with it the MSE is not the workbook's, without it it is, DI39), and Alabama's third (trt 14).
DROP = {
    s.legacy_id: frozenset({7}) for s in TRIALS if s.source == "u21" and not s.legacy_id.startswith("21_MO")
}
DROP["21_AL_1"] = frozenset({7, 14})

# Why a trial's workbook means differ from its plots (the problems.md entry gives the detail).
EXPLAINED = {
    "21_AR_1": "the workbook's Headline AMP V15 (122.17) and Delaro Complete VT/R1 (144.15) means and its "
    "MSE (292.5) need yields for plots 412 (about 61.4; the plot the cooperator flagged as flooded, 'consider "
    "discarding') and 411 (about 140.6), blank in the state and compiled sheets: with them the MSE is 283 "
    "(DI39, C28)",
    "22_AL_1-Xy": "trts 4 and 5 (Xyway LFR fb Topguard EQ, Topguard EQ) have no plot data in the sheet; the "
    "workbook has no means for them either (DI39)",
}


def compiled() -> dict[tuple[str, str], dict[int | None, list[float]]]:
    """(source, the compiled sheet's trial label) → treatment code (None where it has none) → yields."""
    out: dict[tuple[str, str], dict[int | None, list[float]]] = defaultdict(lambda: defaultdict(list))
    for source, sheet in COMPILED.items():
        wb = load_workbook(SOURCES[source], read_only=True, data_only=True)
        rows = list(wb[sheet].iter_rows(values_only=True))
        wb.close()
        header = [text(h) or "" for h in rows[0]]
        col = {
            k: next(i for i, h in enumerate(header) if h.startswith(k)) for k in ("Treatment code", "Yield")
        }
        for r in rows[1:]:
            r = (*r, *[None] * len(header))  # read-only rows stop at their last value
            y = num(r[col["Yield"]])
            if y is None or text(r[1]) is None:
                continue
            code = num(r[col["Treatment code"]])
            out[source, text(r[1])][int(code) if code is not None else None].append(round(y, 2))
    return out


def compare_compiled(argv: list[str], clean=CLEAN) -> int:
    """Each trial's yields by treatment vs the compiled sheet's trial that shares the most of them."""
    comp = compiled()
    bad = 0
    for spec in TRIALS:
        if argv and spec.trial_id not in argv:
            continue
        wb = load_workbook(clean / f"{spec.trial_id}.xlsx", read_only=True)
        plots = _sheet(wb, "Plots").merge(_sheet(wb, "Harvests"), on="Plot")
        wb.close()
        mine: dict[int, list[float]] = defaultdict(list)
        for trt, y in zip(plots["Trt"], plots["Yield (bu/A)"], strict=True):
            if clean_value(y) is not None:
                mine[int(trt)].append(round(float(y), 2))
        everything = Counter(y for v in mine.values() for y in v)
        label = max(
            (k for k in comp if k[0] == spec.source),
            key=lambda k: sum((everything & Counter(y for v in comp[k].values() for y in v)).values()),
        )
        theirs = comp[label]
        diffs = [
            f"trt {t}: clean {sorted(mine.get(t, []))}, compiled {sorted(theirs.get(t, []))}"
            for t in sorted(set(mine) | {t for t in theirs if t is not None})
            if sorted(mine.get(t, [])) != sorted(theirs.get(t, []))
            and not (t not in theirs and None in theirs)
        ]
        pooled = sorted(y for t, v in mine.items() if t not in theirs for y in v)
        if None in theirs and pooled != sorted(theirs[None]):
            diffs.append(f"plots without a code: clean {pooled}, compiled {sorted(theirs[None])}")
        n = sum(everything.values())
        print(
            f"{spec.trial_id} ('{label[1]}'): {n} yields, "
            + ("as the compiled sheet" if not diffs else f"{len(diffs)} treatments differ")
        )
        for d in diffs:
            print(f"    {d}")
        bad += bool(diffs)
    print(f"compiled sheets: {bad} trials differ")
    return bad


def main(argv: list[str]) -> int:
    compare_compiled(argv)
    return run(TRIALS, EXPLAINED, argv, drop=DROP)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
