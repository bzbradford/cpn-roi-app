"""Per-program behaviour checks on a fitted yield response (PLAN Phase 4; L9, L19, L20, L22, L25).

Each crop supplies `design(program, inputs) -> design row` (it turns the user's inputs, e.g. untreated
severity, into the model's terms with the program's θ) and a grid per input within the observed range.
Every input is swept with the others at their defaults. The checks report, per program:

(a) terms whose sign runs against the common fit or the agronomic expectation, with 95% intervals;
(b) predicted yield loss anywhere on the grid (and whether the whole interval is below zero);
(c) rank changes across each input (the signs table shows the intercept and terms behind them);
(e) data behind each program, against the D14 thresholds (in `prepare.describe`).

(d), programs that pay nowhere or everywhere, needs prices and costs: it runs on the published parameter
files through `cpn_roi.service.sweep`, not here.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from pipeline.fit.lmm import LmmFit

Z95 = 1.959963984540054


def signs(fit: LmmFit, expected: dict[str, int]) -> pd.DataFrame:
    rows = []
    for p in fit.programs:
        b, cov = fit.coefficients.loc[p], fit.coefficient_cov[p]
        for term in fit.fixed:
            se = float(np.sqrt(cov.loc[term, term]))
            lo, hi = b[term] - Z95 * se, b[term] + Z95 * se
            common = fit.beta[term]
            exp = expected.get(term, 0)
            rows.append(
                {
                    "program": p,
                    "term": term,
                    "coef": b[term],
                    "lo95": lo,
                    "hi95": hi,
                    "common": common,
                    "against_common": bool(np.sign(b[term]) != np.sign(common) and common != 0),
                    "against_expected": bool(exp and np.sign(b[term]) == -exp),
                    "excludes_zero": bool(lo > 0 or hi < 0),
                }
            )
    return pd.DataFrame(rows)


def sweep(
    fit: LmmFit,
    design: Callable[[str, dict[str, float]], np.ndarray],
    grid: dict[str, np.ndarray],
    defaults: dict[str, float],
    programs: list[str] | None = None,
) -> pd.DataFrame:
    """Predicted benefit (and 95% interval of the mean) per program × input × grid value."""
    rows = []
    for p in programs or fit.programs:
        for name, values in grid.items():
            for v in values:
                x = design(p, {**defaults, name: float(v)})
                mean, se = fit.predict(p, x)
                rows.append(
                    {
                        "program": p,
                        "input": name,
                        "value": float(v),
                        "benefit": mean[0],
                        "lo95": mean[0] - Z95 * se[0],
                        "hi95": mean[0] + Z95 * se[0],
                    }
                )
    return pd.DataFrame(rows)


def losses(sw: pd.DataFrame) -> pd.DataFrame:
    """Programs predicted to lose yield somewhere on the grid: where, how much, and how sure."""
    neg = sw[sw["benefit"] < 0]
    if neg.empty:
        return pd.DataFrame(columns=["program", "input", "from", "to", "worst", "confident"])
    return (
        neg.groupby(["program", "input"])
        .agg(
            **{"from": ("value", "min"), "to": ("value", "max")},
            worst=("benefit", "min"),
            confident=("hi95", lambda s: bool((s < 0).any())),
        )
        .reset_index()
    )


def ranks(sw: pd.DataFrame, min_change: int = 3) -> pd.DataFrame:
    """Rank by predicted benefit at the low and high end of each input; programs moving `min_change`
    places or more."""
    sw = sw.assign(rank=sw.groupby(["input", "value"])["benefit"].rank(ascending=False, method="min"))
    out = []
    for name, g in sw.groupby("input"):
        lo, hi = g["value"].min(), g["value"].max()
        a = g[g["value"] == lo].set_index("program")["rank"]
        b = g[g["value"] == hi].set_index("program")["rank"]
        for p in a.index:
            if abs(a[p] - b[p]) >= min_change:
                out.append({"input": name, "program": p, "rank_low": int(a[p]), "rank_high": int(b[p])})
    return pd.DataFrame(out, columns=["input", "program", "rank_low", "rank_high"])
