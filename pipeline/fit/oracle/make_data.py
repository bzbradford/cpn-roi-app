"""Synthetic data for the oracle fixtures (seeded): programs crossed with trials, unbalanced.

uv run python -m pipeline.fit.oracle.make_data   # → tests/fixtures/fit/lmm_data.csv, meta_data.csv

`make` is for lme4 (pipeline/fit/lmm.py); `make_meta` for metafor (pipeline/fit/meta.py): plot-level
yields per trial unit, so each row's benefit carries a known sampling covariance shared with the rows
compared with the same check.
"""

from pathlib import Path

import numpy as np
import pandas as pd

FIX = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fit"
OUT = FIX / "lmm_data.csv"
OUT_META = FIX / "meta_data.csv"


def make(seed: int = 20261211) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n_prog, n_trial = 15, 70
    u0 = rng.normal(0, 0.03, n_prog)
    u1 = 2.5 * u0 + rng.normal(0, 0.1, n_prog)  # slopes correlated with intercepts
    v = rng.normal(0, 0.03, n_trial)
    rows = []
    for t in range(n_trial):
        k = rng.integers(2, 7)
        for p in rng.choice(
            n_prog, size=k, replace=False, p=np.linspace(2, 0.3, n_prog) / np.linspace(2, 0.3, n_prog).sum()
        ):
            for _ in range(rng.integers(1, 3)):
                x = rng.uniform(0, 0.4)
                d40 = float(rng.random() < 0.4)
                y = 0.03 + u0[p] + (0.4 + u1[p]) * x + 0.01 * d40 + v[t] + rng.normal(0, 0.05)
                rows.append(
                    {
                        "program": f"P{p:02d}",
                        "trial": f"T{t:02d}",
                        "x": round(x, 6),
                        "d40": d40,
                        "y": round(y, 8),
                        "w": round(float(rng.uniform(0.5, 2.0)), 4),
                    }
                )
    return pd.DataFrame(rows)


def make_meta(seed: int = 20261212) -> pd.DataFrame:
    """Trials with one or two units (experiments), each a check and 2–6 programs. True benefit:
    0.01 + u0_p + (0.25 + u1_p) x + 0.01 d40 + trial effect + row heterogeneity; observed treated and
    check means carry plot error from the unit's MSE (CV 2–7%) and plot counts (3–6)."""
    rng = np.random.default_rng(seed)
    n_prog, n_trial = 12, 60
    u0 = rng.normal(0, 0.025, n_prog)
    u1 = -1.5 * u0 + rng.normal(0, 0.1, n_prog)
    v = rng.normal(0, 0.03, n_trial)
    rows = []
    for t in range(n_trial):
        sev = rng.uniform(0, 0.4)
        for e in range(rng.integers(1, 3)):
            mu_c = rng.uniform(120, 250)
            cv = rng.uniform(0.02, 0.07)
            mse = (cv * mu_c) ** 2
            n_c = int(rng.integers(3, 7))
            check = mu_c + rng.normal(0, np.sqrt(mse / n_c))
            for p in rng.choice(n_prog, size=rng.integers(2, 7), replace=False):
                x = sev * rng.uniform(0.3, 0.8)
                d40 = float(rng.random() < 0.4)
                b = 0.01 + u0[p] + (0.25 + u1[p]) * x + 0.01 * d40 + v[t] + rng.normal(0, 0.015)
                n_t = int(rng.integers(3, 7))
                treated = mu_c * (1 + b) + rng.normal(0, np.sqrt(mse / n_t))
                rows.append(
                    {
                        "program": f"P{p:02d}",
                        "trial_id": f"T{t:02d}",
                        "experiment": f"E{e}",
                        "x": round(x, 6),
                        "d40": d40,
                        "yield_treated": round(treated, 6),
                        "yield_check": round(check, 6),
                        "yield_mse": round(mse, 6),
                        "yield_treated_n": n_t,
                        "yield_check_n": n_c,
                    }
                )
    d = pd.DataFrame(rows)
    d["y"] = d["yield_treated"] / d["yield_check"] - 1
    return d


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    make().to_csv(OUT, index=False)
    make_meta().to_csv(OUT_META, index=False)
    print(OUT, len(make()), OUT_META, len(make_meta()))
