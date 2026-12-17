"""Plot outlier flags: externally studentized residuals of value ~ treatment + rep, against direct refits."""

from __future__ import annotations

import numpy as np
import pandas as pd

from pipeline.ingest import UNIT, anova_design, anova_mse
from pipeline.outliers import FLAG, flag_level, studentized, unit_residuals


def synthetic(outlier: float = 12.0) -> pd.DataFrame:
    """One unit, 4 treatments × 4 reps, additive effects plus small noise; plot 7 shifted by `outlier`."""
    rng = np.random.default_rng(7)
    trts = np.repeat(["1", "2", "3", "4"], 4)
    reps = np.tile(["1", "2", "3", "4"], 4)
    effect = {"1": 0.0, "2": 5.0, "3": 8.0, "4": 6.0}
    block = {"1": 0.0, "2": 2.0, "3": -1.0, "4": 1.0}
    value = 180 + np.array([effect[t] + block[r] for t, r in zip(trts, reps, strict=True)])
    value = value + rng.normal(0, 1.5, len(value))
    value[7] += outlier
    return pd.DataFrame(
        {
            "trial_id": "2025_IA_Test",
            "experiment": np.nan,
            "hybrid_variety": np.nan,
            "cutting_interval_days": np.nan,
            "alfalfa_class": np.nan,
            "harvest": "1",
            "plot": [str(101 + i) for i in range(16)],
            "trt": trts,
            "rep": reps,
            "program": np.where(trts == "1", "Nontreated", "Fungicide @ VT"),
            "check": trts == "1",
            "fungicide": trts != "1",
            "value": value,
        }
    )


def loo_refit(y: np.ndarray, trts: np.ndarray, reps: np.ndarray, i: int) -> tuple[float, float, float]:
    """Directly: refit without plot i; its prediction error scaled by the refit's variance of it."""
    keep = np.arange(len(y)) != i
    x = anova_design(len(y), trts, reps)
    beta, *_ = np.linalg.lstsq(x[keep], y[keep], rcond=None)
    mse, df = anova_mse(y[keep], trts[keep], reps[keep])
    assert mse is not None
    xtx_inv = np.linalg.pinv(x[keep].T @ x[keep])
    pred_var = mse * (1 + x[i] @ xtx_inv @ x[i])
    return (y[i] - x[i] @ beta) / np.sqrt(pred_var), mse, df


def test_studentized_matches_leave_one_out_refits() -> None:
    d = synthetic()
    y, trts, reps = d["value"].to_numpy(), d["trt"].to_numpy(), d["rep"].to_numpy()
    res = studentized(y, trts, reps)
    assert res is not None
    r, mse, df = res
    ref_mse, ref_df = anova_mse(y, trts, reps)
    assert ref_mse is not None and np.isclose(mse, ref_mse, rtol=1e-10) and df == ref_df
    for i in range(len(y)):
        t, mse_i, df_i = loo_refit(y, trts, reps, i)
        assert np.isclose(r["studentized"][i], t, rtol=1e-9)
        assert np.isclose(r["mse_without"][i], mse_i, rtol=1e-9)
        assert r["df_without"][i] == df_i
    assert np.isclose(r["leverage"].sum(), 16 - df)  # trace of the hat matrix: the design's rank


def test_the_planted_outlier_alone_is_flagged() -> None:
    r, counts = unit_residuals(synthetic(), "yield")
    flags = flag_level(r["studentized"])
    assert list(r.loc[flags == f">{FLAG:g}", "plot"]) == ["108"]
    assert counts["units scored"] == 1
    assert set(UNIT) <= set(r.columns)
    clean, _ = unit_residuals(synthetic(outlier=0.0), "yield")
    assert (clean["studentized"].abs() < FLAG).all()


def test_small_units_and_units_without_a_check_are_skipped() -> None:
    d = synthetic()
    tiny = d[d["trt"].isin(["1", "2"]) & d["rep"].isin(["1", "2"])]  # 4 plots, rank 3: df 1
    _, counts = unit_residuals(tiny, "yield")
    assert counts == {"units scored": 0, "units without a check": 0, "units with df < 2": 1}
    _, counts = unit_residuals(d[~d["check"]], "yield")
    assert counts["units without a check"] == 1


def test_no_reps_and_an_exact_fit() -> None:
    d = synthetic().assign(rep=np.nan)  # rep missing: treatment alone, as the ingest's MSE
    r, mse, df = studentized(d["value"].to_numpy(), d["trt"].to_numpy(), d["rep"].to_numpy())  # type: ignore[misc]
    ref_mse, ref_df = anova_mse(d["value"].to_numpy(), d["trt"].to_numpy(), d["rep"].to_numpy())
    assert ref_mse is not None and np.isclose(mse, ref_mse, rtol=1e-10) and df == ref_df
    zeros = np.zeros(8)
    zeros[3] = 5.0  # one plot rated, the rest 0: the rest fit exactly
    r, _, _ = studentized(zeros, np.repeat(["1", "2"], 4), None)  # type: ignore[misc]
    assert np.isinf(r["studentized"][3]) and r["mse_without"][3] == 0
    assert np.isfinite(r["studentized"].drop(3)).all()
