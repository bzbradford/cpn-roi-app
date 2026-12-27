"""Plot-level outlier flags: plots for the curation team to check against the raw data. Flagged, never removed.

    uv run python -m pipeline.outliers [CROP ...]

Reads what the ingest reads (pipeline/data/<system>/, through `ingest.read_export`, `prepared_plots` and
`measure_values`, so the units, measures, excluded plots and alfalfa's fungicide-only pooling are the
ingest's own) and writes pipeline/build/<crop>/outliers.csv and outliers.md.

The rule (the soybean foliar statistics plan's §5.3, adopted for every crop system):
- **Model.** Per unit and measure (yield, alfalfa RFQ, the severity the ingest uses), the ingest's own
  additive model, value ~ treatment + rep, by OLS with fixed effects (rep dropped where the ingest drops
  it: missing on a plot, or one level). Units without a check are skipped, as `ingest.summarise` skips
  them; so is a unit × measure with residual df < 2 (no leave-one-out variance).
- **Residual.** Each plot's externally studentized residual, t_i = e_i / √(s²₍ᵢ₎ (1 − h_ii)), with h_ii
  the plot's leverage and s²₍ᵢ₎ = (SSE − e_i² / (1 − h_ii)) / (df − 1) the error variance with the plot
  left out (exactly the MSE of the refit without it). A plot with h_ii = 1 (its treatment's only plot)
  has no residual and is not scored. Where the rest of the unit fits exactly (s²₍ᵢ₎ = 0, e.g. a severity
  of 0 on every other plot) and the plot does not, |t| is infinite.
- **Flags.** |t| > 4 is flagged for checking (`FLAG`); |t| > 3 (`WATCH`) is counted and listed in the CSV
  only. At 3 the list is mostly ordinary field variation (about 47 of 3,900 soybean foliar yield plots in
  the plan's run; under normal errors about 0.3% of plots exceed 3 by chance), at 4 short enough to check
  by hand.
- **Chance.** Under normal errors t_i follows Student's t with df − 1 degrees of freedom, so how often
  |t| > 4 happens by chance depends on the unit's size: 0.07% of plots at df − 1 = 20, 1.6% at 4, 16% at
  1. `tail_p` is that two-sided probability per plot; the report gives the number expected by chance
  (Σ P(|T_{df−1}| > 4) over the scored plots) beside the number flagged, and counts the flags from units
  with leave-one-out df under `SMALL_DF` apart (mostly chance: small alfalfa units of 2 treatments × 3
  reps, df 2). The flag itself stays the plan's |t| > 4.
- **What it would change.** For each flagged plot, the unit's MSE and df with and without it, the error
  variance every weight in the fits depends on.

Nothing here changes the ingest or the fits: removing plots automatically trims real field variability
and shrinks the error variances. An error found is fixed at its source, in cpn-trial-data, and comes back
through the next export.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from pipeline.ingest import (
    BUILD,
    CROPS,
    DATA,
    UNIT,
    Crop,
    Report,
    anova_design,
    measure_values,
    prepared_plots,
    read_export,
    unit_check,
)

FLAG = 4.0  # |t| above this: flagged for the curation team
WATCH = 3.0  # |t| above this: counted and listed in the CSV
MIN_DF = 2  # residual df needed for a leave-one-out variance
SMALL_DF = 5  # leave-one-out df under this: |t| > 4 is not rare by chance (t with 1 df: 16%)
TOL = 1e-10  # relative: leverage of 1, an exact fit

COLUMNS = [
    "crop",
    "trial_id",
    *UNIT[1:],
    "plot",
    "rep",
    "trt",
    "program",
    "measure",
    "value",
    "fitted",
    "residual",
    "leverage",
    "studentized",
    "tail_p",
    "flag",
    "unit_plots",
    "unit_mse",
    "unit_df",
    "mse_without",
    "df_without",
]


def studentized(
    values: np.ndarray, trts: np.ndarray | None, reps: np.ndarray | None
) -> tuple[pd.DataFrame, float, int] | None:
    """Per plot: fitted value, residual, leverage, the externally studentized residual and the MSE without
    the plot, from OLS value ~ treatment + rep (`ingest.anova_design`); with the unit's MSE and df. None
    when the residual df is under `MIN_DF`."""
    y = np.asarray(values, float)
    x = anova_design(len(y), trts, reps)
    rank = np.linalg.matrix_rank(x)
    df = len(y) - rank
    if df < MIN_DF:
        return None
    pinv = np.linalg.pinv(x)
    fitted = x @ (pinv @ y)
    e = y - fitted
    h = np.einsum("ij,ji->i", x, pinv)  # diag of the hat matrix X X⁺
    sse = float(e @ e)
    scale = max(float(y @ y), 1.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        free = 1 - h > TOL
        sse_without = np.where(free, sse - e**2 / np.where(free, 1 - h, 1), np.nan)
        sse_without = np.where(sse_without < TOL * scale, 0.0, sse_without)  # an exact fit, not rounding
        s2 = sse_without / (df - 1)
        t = np.where(free, e / np.sqrt(s2 * (1 - h)), np.nan)
        zero = free & (np.abs(e) <= np.sqrt(TOL * scale))
        t = np.where(zero, 0.0, t)  # 0 / 0 where the plot and the rest both fit exactly
    out = pd.DataFrame(
        {
            "fitted": fitted,
            "residual": e,
            "leverage": h,
            "studentized": t,
            "tail_p": np.where(free, 2 * stats.t.sf(np.abs(t), df - 1), np.nan),
            "mse_without": np.where(free, s2, np.nan),
            "df_without": np.where(free, df - 1, np.nan),
        }
    )
    return out, sse / df, int(df)


def unit_residuals(values: pd.DataFrame, measure: str) -> tuple[pd.DataFrame, dict[str, int]]:
    """values: one measure's plot values (`ingest.measure_values`) → one row per scored plot, and counts of
    the units scored and skipped."""
    rows, counts = [], {"units scored": 0, "units without a check": 0, "units with df < 2": 0}
    for unit, g in values.groupby(UNIT, dropna=False):
        checks, _ = unit_check(g)
        if checks.empty:
            counts["units without a check"] += 1
            continue
        res = studentized(g["value"].to_numpy(float), g["trt"].to_numpy(), g["rep"].to_numpy())
        if res is None:
            counts["units with df < 2"] += 1
            continue
        r, mse, df = res
        counts["units scored"] += 1
        keep = g[["plot", "rep", "trt", "program", "value"]].reset_index(drop=True)
        rows.append(
            pd.concat([keep, r], axis=1).assign(
                **dict(zip(UNIT, unit, strict=True)),
                measure=measure,
                unit_plots=len(g),
                unit_mse=mse,
                unit_df=df,
            )
        )
    if not rows:
        return pd.DataFrame(columns=[c for c in COLUMNS if c not in ("crop", "flag")]), counts
    return pd.concat(rows, ignore_index=True), counts


def flag_level(t: pd.Series) -> pd.Series:
    a = t.abs()
    return pd.Series(np.where(a > FLAG, f">{FLAG:g}", np.where(a > WATCH, f">{WATCH:g}", "")), index=t.index)


def outliers(crop: Crop, data: Path = DATA) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Every scored plot with its studentized residual and flag, and the counts per measure."""
    tables, _ = read_export(crop.system, data)
    plots, _, _ = prepared_plots(crop, tables, Report())
    measures, _ = measure_values(crop, tables, plots)
    scored, summary = [], []
    for name, values in measures.items():
        r, counts = unit_residuals(values, name)
        r["flag"] = flag_level(r["studentized"])
        scored.append(r)
        t = r["studentized"].abs()
        dfw = r["df_without"].dropna()
        small = r["df_without"] < SMALL_DF
        summary.append(
            {
                "measure": name,
                **counts,
                "plots scored": int(t.notna().sum()),
                "plots without a residual (leverage 1)": int(t.isna().sum()),
                f"|t| > {WATCH:g}": int((t > WATCH).sum()),
                f"|t| > {FLAG:g}": int((t > FLAG).sum()),
                f"of which df < {SMALL_DF}": int(((t > FLAG) & small).sum()),
                f"expected > {WATCH:g} by chance": float((2 * stats.t.sf(WATCH, dfw)).sum()),
                f"expected > {FLAG:g} by chance": float((2 * stats.t.sf(FLAG, dfw)).sum()),
            }
        )
    rows = pd.concat(scored, ignore_index=True).assign(crop=crop.crop)
    return rows[COLUMNS], pd.DataFrame(summary)


def _fmt(x: object, digits: int = 3) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return ""
    if isinstance(x, float):
        return "∞" if np.isinf(x) else f"{x:.{digits}g}"
    return str(x)


def report(crop: Crop, rows: pd.DataFrame, summary: pd.DataFrame) -> str:
    flagged = rows[rows["flag"] == f">{FLAG:g}"].copy()
    flagged["mse_change"] = flagged["mse_without"] / flagged["unit_mse"] - 1
    flagged = flagged.sort_values(["measure", "mse_change"])
    unit_cols = [c for c in UNIT[1:] if rows[c].notna().any()]
    lines = [
        f"# Plot outlier flags: {crop.crop} ({crop.system})",
        "",
        "Externally studentized residuals of value ~ treatment + rep (OLS), per unit and measure, on the plots "
        "the ingest keeps (`pipeline/outliers.py`). **Nothing is removed**: the fits use every plot. A flagged "
        "plot is for the curation team to check against the raw data; an error is fixed at its source in "
        "`cpn-trial-data` and comes back through the next export.",
        "",
        f"Flag: |t| > {FLAG:g}. Counted only: |t| > {WATCH:g} (listed in outliers.csv). Expected by chance: under "
        "normal errors each plot's t follows Student's t on the unit's residual df − 1, summed over the plots "
        f"scored (a large unit's plot exceeds {FLAG:g} with probability under 0.1%, a unit with df 2 one in six). "
        f"Flags from units with leave-one-out df under {SMALL_DF} are counted apart and marked † below: most "
        "are chance.",
        "",
        "## Counts",
        "",
        "| " + " | ".join(summary.columns) + " |",
        "| " + " | ".join("---" for _ in summary.columns) + " |",
        *("| " + " | ".join(_fmt(v) for v in r) + " |" for r in summary.itertuples(index=False)),
        "",
        f"## Plots at |t| > {FLAG:g}",
        "",
        "MSE without: the unit's error variance refitted without the plot (its change is what the plot does "
        "to the weights). ∞: the rest of the unit fits exactly (e.g. every other plot rated 0).",
        "",
    ]
    if flagged.empty:
        lines.append("None.")
    else:
        cols = ["measure", "trial_id", *unit_cols, "plot", "rep", "trt", "program", "value", "fitted"]
        head = [*cols, "t", "MSE (df)", "MSE without (df)", "change"]
        flagged = flagged.assign(_small=flagged["df_without"] < SMALL_DF).sort_values(
            ["measure", "_small", "mse_change"]
        )
        lines += ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
        for _, r in flagged.iterrows():
            program = str(r["program"])
            program = program if len(program) <= 60 else program[:57] + "…"
            cells = [_fmt(r[c]) if c != "program" else program for c in cols]
            cells += [
                _fmt(float(r["studentized"])) + (" †" if r["_small"] else ""),
                f"{_fmt(float(r['unit_mse']))} ({int(r['unit_df'])})",
                f"{_fmt(float(r['mse_without']))} ({int(r['df_without'])})",
                f"{r['mse_change']:+.0%}" if np.isfinite(r["mse_change"]) else "",
            ]
            lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def write(crop: Crop, rows: pd.DataFrame, summary: pd.DataFrame, build: Path = BUILD) -> Path:
    out = build / crop.crop
    out.mkdir(parents=True, exist_ok=True)
    listed = rows[rows["flag"] != ""].sort_values(["measure", "trial_id", "plot"])
    listed.to_csv(out / "outliers.csv", index=False, float_format="%.6g", lineterminator="\n")
    (out / "outliers.md").write_text(report(crop, rows, summary))
    return out


def main(argv: list[str]) -> int:
    for name in argv or list(CROPS):
        crop = CROPS[name]
        if not (DATA / crop.system / "export.json").is_file():
            print(f"{name}: no export in pipeline/data/{crop.system}/ (run bin/import-trial-data)")
            continue
        rows, summary = outliers(crop)
        out = write(crop, rows, summary)
        counts = ", ".join(
            f"{r['measure']} {r[f'|t| > {WATCH:g}']}/{r[f'|t| > {FLAG:g}']} of {r['plots scored']}"
            for _, r in summary.iterrows()
        )
        print(f"{name}: |t| > {WATCH:g} / > {FLAG:g}: {counts} → {out.relative_to(BUILD.parent.parent)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
