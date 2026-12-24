"""Corn: programs side by side in the same trials, against the difference the model gives (plan 12, item 17).

`uv run python -m pipeline.fit.explore.head_to_head` prints the table and writes `build/corn/head_to_head.md`.

Two programs in one trial unit share its check, its field and its season, so the difference between them,
ln(T_A / T_B), needs none of the model: averaged over a unit's rows, then over a trial's units, then over the
trials that have both. The model's difference is each program's coefficients (fit.json, the REML fit) at the
same rows' severity and disease mix. `z` is (observed − model) / the SE over trials: a pair the model shrinks
too far together, or orders wrongly, stands out. With this many pairs a few pass 2 by chance: `limit` is the
two-sided 5% bar shared over them (t on the trials − 1).

Exploratory: it decides nothing, and no pipeline module imports it.
"""

from __future__ import annotations

import json
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import t as t_dist

from cpn_roi.products import default_costs
from pipeline import ingest
from pipeline.fit import corn, response
from pipeline.fit.prepare import UNIT
from pipeline.fit.report import md_table

MIN_TRIALS = 20  # a pair is compared with at least this many trials in common
REVENUE = 180 * 5.0  # corn's defaults: $/acre per unit of proportional benefit


def predicted(rows: pd.DataFrame, fj: dict) -> np.ndarray:
    """Each row's predicted ln(1 + benefit): its program's coefficients at its severity and disease mix."""
    form = fj["model"]["form"]
    spec = corn.spec(response.form_from_spec(form["spec"]), form.get("nuisance") or [])
    theta = {k: t.table["theta"].dropna() for k, t in spec.thetas(rows).items()}
    X = spec.design(spec.covariates(rows, theta))
    coef = pd.DataFrame({p["name"]: p["coefficients"] for p in fj["programs"]}).T
    return (X.to_numpy() * coef.loc[rows["published"], X.columns].to_numpy(float)).sum(1)


def trial_differences(
    rows: pd.DataFrame, pred: np.ndarray, min_trials: int = MIN_TRIALS
) -> dict[tuple[str, str], pd.DataFrame]:
    """Per pair of programs with `min_trials` trials in common (A before B by name): A − B per trial,
    `observed` and `model`."""
    keys = [k for k in UNIT if k in rows]
    d = rows.assign(observed=rows["yield_benefit"], model=pred)
    wide = d.groupby([*keys, "published"], dropna=False)[["observed", "model"]].mean().unstack("published")
    trial = wide.index.get_level_values("trial_id")
    out = {}
    for a, b in combinations(sorted(d["published"].unique()), 2):
        diff = pd.DataFrame({c: wide[(c, a)] - wide[(c, b)] for c in ("observed", "model")})
        ok = diff.notna().all(axis=1).to_numpy()
        g = diff[ok].groupby(trial[ok]).mean()
        if len(g) >= min_trials:
            out[(a, b)] = g
    return out


def table(diffs: dict[tuple[str, str], pd.DataFrame]) -> pd.DataFrame:
    out = []
    for (a, b), g in diffs.items():
        gap = g["observed"] - g["model"]
        se = float(gap.std(ddof=1) / np.sqrt(len(g)))
        out.append({"A": a, "B": b, "trials": len(g), "observed": g["observed"].mean(), "model": g["model"].mean(),
                    "se": se, "z": gap.mean() / se})  # fmt: skip
    t = pd.DataFrame(out)
    t["limit"] = t_dist.isf(0.025 / max(len(t), 1), t["trials"] - 1)
    return t.reindex(t["z"].abs().sort_values(ascending=False).index).reset_index(drop=True)


def slope(
    diffs: dict[tuple[str, str], pd.DataFrame], reps: int = 1000, seed: int = 1
) -> tuple[float, float, float]:
    """The observed differences on the model's, through 0 (which of a pair is A is arbitrary), each pair weighed by
    its trials, with a 95% interval over a bootstrap of trials (the pairs share them): 1 if the model spreads the
    programs as the trials do."""
    trials = sorted(set().union(*(g.index for g in diffs.values())))
    at = {t: i for i, t in enumerate(trials)}
    parts = [(np.array([at[t] for t in g.index]), g["observed"].to_numpy(), g["model"].to_numpy())
             for g in diffs.values()]  # fmt: skip

    def fit(w: np.ndarray) -> float:
        num = den = 0.0
        for i, y, x in parts:
            n = w[i].sum()
            if n > 0:
                my, mx = (w[i] * y).sum() / n, (w[i] * x).sum() / n
                num += n * mx * my
                den += n * mx * mx
        return num / den

    rng = np.random.default_rng(seed)
    draws = [fit(np.bincount(rng.integers(0, len(trials), len(trials)), minlength=len(trials)).astype(float))
             for _ in range(reps)]  # fmt: skip
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return fit(np.ones(len(trials))), float(lo), float(hi)


def main() -> None:
    fj = json.loads((ingest.BUILD / "corn" / "fit.json").read_text())
    rows = corn.fit_rows()
    rows = rows[rows["published"].isin([p["name"] for p in fj["programs"]])].reset_index(drop=True)
    diffs = trial_differences(rows, predicted(rows, fj))
    t = table(diffs)
    costs = default_costs(json.loads((ingest.ROOT.parent / "params" / "corn.json").read_text())["programs"])
    t["cost_gap"] = [(costs[a] or np.nan) - (costs[b] or np.nan) for a, b in zip(t["A"], t["B"], strict=True)]
    t["observed_net_gap"] = REVENUE * t["observed"] - t["cost_gap"]
    t["model_net_gap"] = REVENUE * t["model"] - t["cost_gap"]
    beyond = int((t["z"].abs() > t["limit"]).sum())
    b, lo, hi = slope(diffs)
    text = (
        "# Corn: programs side by side in the same trials\n\n"
        f"{len(t)} pairs with {MIN_TRIALS} or more trials in common; {int((t['z'].abs() > 2).sum())} beyond 2 SE, "
        f"{beyond} beyond the limit shared over them. χ²-like mean z² {float((t['z'] ** 2).mean()):.2f} (1 if the "
        f"model's differences are right; the pairs overlap). The observed differences are {b:.2f} times the model's "
        f"(95% {lo:.2f} to {hi:.2f}, a bootstrap of trials).\n\n" + md_table(t, 3)
    )
    (ingest.BUILD / "corn" / "head_to_head.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
