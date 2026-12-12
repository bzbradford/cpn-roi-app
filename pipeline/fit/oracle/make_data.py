"""Synthetic data for the lme4 oracle fixture (seeded): programs crossed with trials, unbalanced.

uv run python -m pipeline.fit.oracle.make_data   # → tests/fixtures/fit/lmm_data.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fit" / "lmm_data.csv"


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


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    make().to_csv(OUT, index=False)
    print(OUT, len(make()))
