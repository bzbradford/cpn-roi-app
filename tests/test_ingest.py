"""The ingest: small exports written to a temporary folder → the per-trial table."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.ingest import CROPS, anova_mse, ingest, load, write

PRODUCTS = pd.DataFrame(
    {
        "product": ["Nontreated", "Veltyma", "Headline AMP", "Warrior II"],
        "type": ["", "fungicide", "fungicide", "insecticide"],
    }
)


def export(root: Path, system: str, tables: dict[str, pd.DataFrame]) -> Path:
    folder = root / system
    folder.mkdir(parents=True)
    meta = {"system": system, "exported": "2026-12-11", "tables": {}}
    for name, df in {**tables, "products": PRODUCTS}.items():
        path = folder / f"{name}.csv"
        df.to_csv(path, index=False)
        meta["tables"][f"{name}.csv"] = {
            "rows": len(df),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    (folder / "export.json").write_text(json.dumps(meta))
    return root


def trial(tid: str = "2025_IA_Boone", level: str = "plots") -> dict:
    return {"trial_id": tid, "year": 2025, "state": "IA", "trial_type": "uniform", "data_level": level}


def treatments(rows: list[tuple]) -> pd.DataFrame:
    cols = ["trial_id", "trt", "application", "product", "rate", "rate_unit", "growth_stage", "method"]
    return pd.DataFrame(rows, columns=cols)


def corn_export(
    root: Path, plots: list[tuple], yields: list[float], ratings: pd.DataFrame | None = None
) -> Path:
    """plots: (plot, rep, trt, experiment, excluded)."""
    p = pd.DataFrame(plots, columns=["plot", "rep", "trt", "experiment", "excluded"]).assign(
        trial_id="2025_IA_Boone"
    )
    h = pd.DataFrame({"trial_id": "2025_IA_Boone", "plot": p["plot"], "harvest": 1, "yield_bu_a": yields})
    t = treatments(
        [
            ("2025_IA_Boone", 1, None, "Nontreated", None, None, None, None),
            ("2025_IA_Boone", 2, 1, "Veltyma", 7, "fl oz/A", "VT", None),
            ("2025_IA_Boone", 3, 1, "Headline AMP", 10, "fl oz/A", "VT", "drop nozzle"),
            ("2025_IA_Boone", 4, None, "Nontreated", None, None, None, None),
        ]
    )
    r = (
        ratings
        if ratings is not None
        else pd.DataFrame(
            columns=["trial_id", "plot", "rating", "date", "disease", "subsample", "measure", "value"]
        )
    )
    return export(
        root,
        "corn-foliar",
        {"trials": pd.DataFrame([trial()]), "treatments": t, "plots": p, "harvests": h, "ratings": r},
    )


def test_anova_mse_matches_the_rcbd_formula() -> None:
    y = np.array([10.0, 12, 11, 14, 15, 16])
    trt = np.array(["a", "a", "a", "b", "b", "b"])
    rep = np.array([1, 2, 3, 1, 2, 3])
    mse, df = anova_mse(y, trt, rep)
    # SSE = Σ (y − trt mean − rep mean + grand mean)²
    t_mean = {"a": 11, "b": 15}
    r_mean = {1: 12, 2: 13.5, 3: 13.5}
    sse = sum((v - t_mean[t] - r_mean[r] + 13) ** 2 for v, t, r in zip(y, trt, rep, strict=True))
    assert df == 2
    assert mse == pytest.approx(sse / 2)


def test_checks_pooled_programs_and_excluded_plots(tmp_path: Path) -> None:
    plots = [
        (f"{r}0{t}", r, t, None, "Yes" if (r, t) == (3, 3) else None) for r in (1, 2, 3) for t in (1, 2, 3, 4)
    ]
    yields = [200 + t + r for r in (1, 2, 3) for t in (1, 2, 3, 4)]
    rows, _, report = ingest(CROPS["corn"], corn_export(tmp_path, plots, yields))
    assert report.dropped["excluded plots"] == 1
    assert list(rows["trt"]) == ["2", "3"]
    velt, head = rows.iloc[0], rows.iloc[1]
    assert velt["program"] == "Veltyma 7 fl oz/A @ VT"
    assert head["program"] == "Headline AMP 10 fl oz/A @ VT [drop nozzle]"
    assert velt["check_program"] == "Nontreated"
    # checks: trt 1 and 4 pooled, 6 plots
    assert velt["yield_check_n"] == 6
    assert velt["yield_check"] == pytest.approx(np.mean([202, 205, 203, 206, 204, 207]))
    assert head["yield_treated_n"] == 2


def test_experiments_have_their_own_checks(tmp_path: Path) -> None:
    plots = [
        (f"{e}-{r}{t}", r, t, e, None)
        for e, ts in (("V12", (1, 2)), ("VT", (4, 3)))
        for r in (1, 2)
        for t in ts
    ]
    yields = [100, 110, 100, 112, 200, 230, 200, 232]
    rows, _, _ = ingest(CROPS["corn"], corn_export(tmp_path, plots, yields))
    by = rows.set_index("trt")
    assert by.loc["2", "yield_check"] == 100
    assert by.loc["3", "yield_check"] == 200
    assert by.loc["2", "experiment"] == "V12"


def test_corn_severity_prefers_total_foliar(tmp_path: Path) -> None:
    plots = [(f"{r}0{t}", r, t, None, None) for r in (1, 2) for t in (1, 2)]
    ratings = pd.DataFrame(
        [
            ("2025_IA_Boone", p, "Foliar disease", d, dis, None, "whole_plot", v)
            for p, base in (("101", 20), ("102", 5), ("201", 22), ("202", 6))
            for d, dis, v in (
                ("2025-08-01", "tar spot", base / 2),
                ("2025-08-20", "tar spot", base),
                (None, "total foliar", base + 1),
            )
        ],
        columns=["trial_id", "plot", "rating", "date", "disease", "subsample", "measure", "value"],
    )
    rows, _, _ = ingest(CROPS["corn"], corn_export(tmp_path, plots, [1, 2, 3, 4], ratings))
    r = rows.iloc[0]
    assert r["severity_source"] == "total foliar"
    assert r["severity_check"] == pytest.approx(22.0)  # (21 + 23) / 2
    without_total = ratings[ratings["disease"] != "total foliar"]
    rows, _, _ = ingest(CROPS["corn"], corn_export(tmp_path / "b", plots, [1, 2, 3, 4], without_total))
    assert rows.iloc[0]["severity_source"] == "tar spot"
    assert rows.iloc[0]["severity_check"] == pytest.approx(21.0)  # the last rating


def test_no_fungicide_check_and_trial_means(tmp_path: Path) -> None:
    t = treatments(
        [
            ("T1", 1, 1, "Warrior II", 1.92, "fl oz/A", None, None),
            ("T1", 2, 1, "Veltyma", 7, "fl oz/A", None, None),
            ("T1", 2, 1, "Warrior II", 1.92, "fl oz/A", None, None),
            ("M1", 1, None, "Nontreated", None, None, None, None),
            ("M1", 2, 1, "Veltyma", 7, "fl oz/A", "VT", None),
        ]
    )
    plots = pd.DataFrame(
        {"trial_id": "T1", "plot": ["a", "b", "c", "d"], "rep": [1, 2, 1, 2], "trt": [1, 1, 2, 2]}
    )
    harvests = pd.DataFrame(
        {"trial_id": "T1", "plot": plots["plot"], "harvest": 1, "yield_bu_a": [50, 52, 60, 64]}
    )
    means = pd.DataFrame(
        {
            "trial_id": "M1",
            "trt": [1, 2],
            "measure": "yield_bu_a",
            "n": 4,
            "mean": [180, 190],
            "mse": 50,
            "p_value": 0.1,
        }
    )
    trials = pd.DataFrame([trial("T1"), trial("M1", "means")])
    ratings = pd.DataFrame(
        columns=["trial_id", "plot", "rating", "date", "disease", "subsample", "measure", "value"]
    )
    root = export(
        tmp_path,
        "corn-foliar",
        {
            "trials": trials,
            "treatments": t,
            "plots": plots,
            "harvests": harvests,
            "ratings": ratings,
            "trial_means": means,
        },
    )
    rows, meta, report = ingest(CROPS["corn"], root)
    by = rows.set_index("trial_id")
    assert by.loc["T1", "check_program"] == "Warrior II 1.92 fl oz/A @ ?"
    assert by.loc["T1", "yield_treated"] == 62 and by.loc["T1", "yield_check"] == 51
    assert by.loc["M1", "yield_treated"] == 190 and by.loc["M1", "yield_mse"] == 50
    assert by.loc["M1", "check_program"] == "Nontreated"
    write(CROPS["corn"], rows, meta, report, tmp_path / "build")
    assert len(load("corn", tmp_path / "build")) == 2


def test_changed_tables_are_refused(tmp_path: Path) -> None:
    root = corn_export(tmp_path, [("101", 1, 1, None, None), ("102", 1, 2, None, None)], [1, 2])
    (root / "corn-foliar" / "plots.csv").write_text("trial_id,plot\n")
    with pytest.raises(ValueError, match="bin/import-trial-data"):
        ingest(CROPS["corn"], root)
