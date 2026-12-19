"""θ by year per program, exploratory (PLAN "to watch", trial-data F6; soybean foliar plan, phase 2).

    uv run python -m pipeline.fit.explore.theta_by_year [crop]   # default soybean-foliar

Per program in two years or more: θ per year as the published θ is computed (`theta.ratio_estimate`: Σ
treated / Σ check over the rows with check severity above 0, the SE clustered by trial; not pooled across
programs), and the latest year against the program's other years together, on the log scale
(z = (log θ_latest − log θ_rest) / √(SE² + SE²), each log SE by the delta method). Pooled over programs
(program-years of at least `MIN_TRIALS` trials), each year's mean of log θ_py − log θ_p (θ_p the program's θ over all its years), inverse-variance
weighted. A diagnostic (D28): nothing here enters a fit. `explore/time_drift.py` section 2 has the
linear trend on the rows; this is the year-by-year view of the fitted quantity.

Writes pipeline/build/<crop>/theta_by_year.md and .json.
"""

from __future__ import annotations

import pipeline.fit  # noqa: F401  (caps BLAS threads before numpy loads)

# isort: split
import json
import sys

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit.report import md_table
from pipeline.fit.theta import ratio_estimate

MIN_TRIALS = 5  # a program-year enters the pooled shift with at least this many trials (a clustered SE from fewer is unreliable)


def rows_for(crop: str) -> pd.DataFrame:
    if crop != "soybean-foliar":
        raise ValueError(f"{crop}: only soybean-foliar so far")
    from pipeline.fit import soybean_foliar

    r = soybean_foliar.fit_rows()
    r = r.dropna(subset=["severity_treated", "severity_check"])
    return r[r["severity_check"] > 0]


def _log_est(g: pd.DataFrame) -> tuple[float, float, float, int]:
    th, se, k = ratio_estimate(g["severity_treated"], g["severity_check"], g["trial_id"])
    lse = se / th if th > 0 and np.isfinite(se) else np.nan
    return th, se, lse, k


def by_year(rows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Per program × year θ ± SE; per program the latest year against the rest; the pooled year shifts."""
    latest = int(rows["year"].max())
    cells, vs, shifts = [], [], []
    for p, g in rows.groupby("published"):
        if g["year"].nunique() < 2:
            continue
        th_all, _, _, _ = _log_est(g)
        for y, gy in g.groupby("year"):
            th, se, lse, k = _log_est(gy)
            cells.append({"program": p, "year": int(y), "trials": k, "theta": th, "se": se})
            if k >= MIN_TRIALS and th > 0 and th_all > 0 and np.isfinite(lse) and lse > 0:
                shifts.append({"year": int(y), "d": np.log(th / th_all), "w": 1 / lse**2})
        if latest in set(g["year"].astype(int)):
            a, b = g[g["year"] == latest], g[g["year"] != latest]
            th1, _, l1, k1 = _log_est(a)
            th0, _, l0, k0 = _log_est(b)
            z = np.log(th1 / th0) / np.hypot(l1, l0) if th1 > 0 and th0 > 0 else np.nan
            vs.append(
                {"program": p, "rest": f"{int(b['year'].min())}–{int(b['year'].max())}", "trials_rest": k0,
                 "theta_rest": th0, "trials_latest": k1, f"theta_{latest}": th1, "ratio": th1 / th0, "z": z}
            )  # fmt: skip
    cells = pd.DataFrame(cells)
    s = pd.DataFrame(shifts)
    pooled = (
        s.groupby("year")
        .apply(
            lambda d: pd.Series(
                {
                    "programs": len(d),
                    "shift": (d["w"] * d["d"]).sum() / d["w"].sum(),
                    "se": d["w"].sum() ** -0.5,
                }
            ),
            include_groups=False,
        )
        .reset_index()
    )
    pooled["ratio"] = np.exp(pooled["shift"])
    return cells, pd.DataFrame(vs), pooled


def markdown(crop: str, cells: pd.DataFrame, vs: pd.DataFrame, pooled: pd.DataFrame) -> str:
    wide = cells.assign(
        cell=[
            f"{t:.2f} ± {s:.2f} ({k})"
            for t, s, k in zip(cells["theta"], cells["se"], cells["trials"], strict=True)
        ]
    )
    wide = wide.pivot(index="program", columns="year", values="cell").fillna("")
    wide.columns = [str(c) for c in wide.columns]
    return "\n".join(
        [
            f"# {crop}: θ by year per program (exploratory)",
            "",
            "Module docstring: `pipeline/fit/explore/theta_by_year.py`. θ = Σ treated / Σ check (rows with check "
            "severity > 0), trial-clustered SE, unpooled; trials in brackets.",
            "",
            md_table(wide.reset_index()),
            "",
            "## The latest year against the program's other years (log scale)",
            "",
            md_table(vs.round(3)),
            "",
            f"## Pooled over programs: each year's θ relative to the program's all-years θ (inverse-variance weighted; program-years of ≥ {MIN_TRIALS} trials)",
            "",
            md_table(pooled.round(3)),
            "",
        ]
    )


def main(argv: list[str]) -> None:
    crop = argv[0] if argv else "soybean-foliar"
    cells, vs, pooled = by_year(rows_for(crop))
    out = ingest.BUILD / crop
    out.mkdir(parents=True, exist_ok=True)
    (out / "theta_by_year.json").write_text(
        json.dumps(
            {k: v.to_dict("records") for k, v in {"cells": cells, "latest": vs, "pooled": pooled}.items()},
            indent=1,
            default=float,
        )
    )
    (out / "theta_by_year.md").write_text(markdown(crop, cells, vs, pooled))
    print(out / "theta_by_year.md")


if __name__ == "__main__":
    main(sys.argv[1:])
