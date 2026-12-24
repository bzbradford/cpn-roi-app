"""The ingest: small exports written to a temporary folder → the per-trial table."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.ingest import (
    CROPS,
    NO_DISEASE,
    anova_mse,
    corn_severity,
    ingest,
    ingest_diseases,
    load,
    load_diseases,
    white_mold_index,
    write,
)

PRODUCTS = pd.DataFrame(
    {
        "product": ["Nontreated", "Veltyma", "Headline AMP", "Warrior II", "Headline"],
        "type": ["", "fungicide", "fungicide", "insecticide", "fungicide"],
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


def test_a_unit_without_a_check_is_named(tmp_path: Path) -> None:
    plots = [(f"A-{r}{t}", r, t, "A", None) for r in (1, 2) for t in (1, 2)]
    plots += [(f"B-{r}{t}", r, t, "B", None) for r in (1, 2) for t in (2, 3)]  # B: no non-treated plots
    rows, meta, report = ingest(CROPS["corn"], corn_export(tmp_path, plots, [100, 110, 101, 112, 1, 2, 3, 4]))
    assert set(rows["experiment"]) == {"A"}
    assert report.dropped["units without a check (unit × measure)"] == len(report.without_check) == 1
    name = report.without_check[0]
    assert name.startswith("2025_IA_Boone · B") and name.endswith(": yield")
    out = write(CROPS["corn"], rows, meta, report, build=tmp_path / "build")
    assert json.loads((out / "ingest.json").read_text())["without_check"] == [name]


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


def test_corn_table_by_disease(tmp_path: Path) -> None:
    plots = [(f"{r}0{t}", r, t, None, None) for r in (1, 2) for t in (1, 2, 4)]
    sev = {"1": (20, 4), "2": (5, 1), "4": (22, 6)}  # trt → (tar spot, gray leaf spot); 1 and 4 are checks
    ratings = pd.DataFrame(
        [
            ("2025_IA_Boone", f"{r}0{t}", "Foliar disease", "2025-08-20", dis, None, "whole_plot", v + r)
            for r in (1, 2)
            for t in ("1", "2", "4")
            for dis, v in (("tar spot", sev[t][0]), ("gray leaf spot", sev[t][1]))
        ]
        + [("2025_IA_Boone", "101", "Foliar disease", None, "total foliar", None, "whole_plot", 30)],
        columns=["trial_id", "plot", "rating", "date", "disease", "subsample", "measure", "value"],
    )
    root = corn_export(tmp_path, plots, [1.0] * 6, ratings)
    d = ingest_diseases(CROPS["corn"], root)
    by = d.set_index("disease")
    assert set(d["disease"]) == {"tar spot", "gray leaf spot"}  # total foliar only on a check: no comparison
    ts = by.loc["tar spot"]
    assert ts["trt"] == "2" and ts["severity_treated"] == pytest.approx(6.5)
    assert ts["severity_check"] == pytest.approx(22.5)  # trt 1 and 4 pooled: (21 + 22 + 23 + 24) / 4
    assert ts["severity_check_n"] == 4
    assert ts["severity_mean"] == pytest.approx((21 + 22 + 6 + 7 + 23 + 24) / 6)
    rows, meta, report = ingest(CROPS["corn"], root)
    write(CROPS["corn"], rows, meta, report, tmp_path / "build", diseases=d)
    assert len(load_diseases("corn", tmp_path / "build")) == len(d)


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


def alfalfa_export(root: Path, trts: list[tuple], yields: dict[str, list[float]]) -> Path:
    """trts: treatment rows (trial_id, trt, application, product, rate, notes); yields: trt → per rep."""
    t = pd.DataFrame(trts, columns=["trial_id", "trt", "application", "product", "rate", "notes"]).assign(
        rate_unit="fl oz/A", growth_stage=None, method=None
    )
    plots = pd.DataFrame(
        [
            {"trial_id": tid, "plot": f"R{r + 1}-T{trt}", "rep": r + 1, "trt": trt, "alfalfa_class": "Conv"}
            for tid, trt in t[["trial_id", "trt"]].drop_duplicates().itertuples(index=False)
            for r in range(len(yields[f"{tid}/{trt}"]))
        ]
    )
    v = [
        yields[f"{a}/{b}"][r - 1]
        for a, b, r in zip(plots["trial_id"], plots["trt"], plots["rep"], strict=True)
    ]
    harvests = plots[["trial_id", "plot"]].assign(harvest=1, dm_yield_t_a=v, rfq=150)
    ratings = plots[["trial_id", "plot"]].assign(
        rating="Foliar disease", harvest=1, disease="total foliar", measure="defoliation_pct", value=10
    )
    trials = pd.DataFrame([trial(tid) for tid in plots["trial_id"].unique()])
    return export(
        root,
        "alfalfa-foliar",
        {"trials": trials, "treatments": t, "plots": plots, "harvests": harvests, "ratings": ratings},
    )


def test_alfalfa_ignores_insecticides(tmp_path: Path) -> None:
    cut = "before cut 1; legacy timing: Early"
    trts = [
        ("A", 1, None, "Nontreated", None, None),
        ("A", 2, 1, "Headline", 6, cut),
        ("A", 3, 1, "Headline", 6, cut),
        ("A", 3, 1, "Warrior II", 1.92, cut),
        ("A", 4, 1, "Warrior II", 1.92, cut),
        ("A", 5, 1, "Headline", 6, cut),  # a repeat that never had an insecticide: stays apart (DI18)
        ("B", 1, 1, "Headline", 6, cut),  # insecticide-only check, no non-treated plots
        ("B", 1, 1, "Warrior II", 1.92, cut),
        ("B", 2, 1, "Warrior II", 1.92, cut),
    ]
    yields = {"A/1": [1.0, 1.2], "A/2": [1.4, 1.6], "A/3": [1.5, 1.9], "A/4": [1.1, 1.3], "A/5": [2.0, 2.0]}
    yields |= {"B/1": [3.0, 3.2], "B/2": [2.0, 2.4]}
    rows, _, report = ingest(CROPS["alfalfa"], alfalfa_export(tmp_path, trts, yields))
    by = rows.set_index(["trial_id", "trt"])
    assert sorted(by.index) == [("A", "2+3"), ("A", "5"), ("B", "1")]
    pooled = by.loc[("A", "2+3")]
    assert pooled["program"] == "Headline 6 fl oz/A @ before cut 1"
    assert pooled["timing"] == "before cut 1"
    assert pooled["yield_treated_n"] == 4 and pooled["yield_treated"] == pytest.approx(1.6)
    # non-treated and insecticide-only plots: one check
    assert pooled["yield_check_n"] == 4 and pooled["yield_check"] == pytest.approx(1.15)
    assert (rows["check_program"] == "Nontreated").all()
    assert by.loc[("B", "1"), "yield_check"] == pytest.approx(2.2)
    # MSE of value ~ treatment + rep over the pooled treatments (1+4, 2+3, 5)
    y = np.array([1.0, 1.2, 1.4, 1.6, 1.5, 1.9, 1.1, 1.3, 2.0, 2.0])
    g = np.array(["c", "c", "h", "h", "h", "h", "c", "c", "r", "r"])
    rep = np.array([1, 2, 1, 2, 1, 2, 1, 2, 1, 2])
    assert pooled["yield_mse"] == pytest.approx(anova_mse(y, g, rep)[0])
    assert report.dropped["treatments without their insecticide: checks (kept)"] == 2
    assert report.dropped["treatments without their insecticide: fungicide programs (kept)"] == 2


def test_changed_tables_are_refused(tmp_path: Path) -> None:
    root = corn_export(tmp_path, [("101", 1, 1, None, None), ("102", 1, 2, None, None)], [1, 2])
    (root / "corn-foliar" / "plots.csv").write_text("trial_id,plot\n")
    with pytest.raises(ValueError, match="bin/import-trial-data"):
        ingest(CROPS["corn"], root)


def rated(rows: list[tuple]) -> pd.DataFrame:
    """Ratings as (plot, date, disease, value), whole plot."""
    return pd.DataFrame(
        [("T", p, "Foliar disease", d, dis, None, "whole_plot", v) for p, d, dis, v in rows],
        columns=["trial_id", "plot", "rating", "date", "disease", "subsample", "measure", "value"],
    )


def test_the_main_disease_is_the_worst_on_the_checks() -> None:
    """Without a "total foliar" rating a trial's pressure is its main disease's: the highest mean on the non-treated
    plots, not over every plot and not the least severe. Here gray leaf spot is worst on the checks, southern
    rust over all plots (a program that fails on it), tar spot nowhere."""
    plots = pd.DataFrame({"trial_id": "T", "plot": ["1", "2"], "check": [True, False]})
    r = rated(
        [
            (p, "2025-08-20", dis, v)
            for dis, check, treated in (
                ("gray leaf spot", 12, 1),
                ("southern rust", 8, 30),
                ("tar spot", 3, 2),
            )
            for p, v in (("1", check), ("2", treated))
        ]
    )
    out = corn_severity(r, plots).set_index("plot")
    assert set(out["source"]) == {"gray leaf spot"}
    assert out["value"].to_dict() == {"1": 12, "2": 1}


def test_a_trial_with_no_disease_names_none() -> None:
    plots = pd.DataFrame({"trial_id": "T", "plot": ["1", "2"], "check": [True, False]})
    r = rated([(p, None, "tar spot", 0) for p in ("1", "2")])
    assert set(corn_severity(r, plots)["source"]) == {NO_DISEASE}


def test_white_mold_index_last_rating_and_its_fallbacks() -> None:
    """DIX (0–100): as recorded; else from the class counts, 100 · Σ class × plants / (3 × plants rated); else
    incidence × severity (0–3) / 3. Each plot's last rating."""

    def row(plot: str, date: str, **measures: float) -> list[tuple]:
        return [("T", plot, "White mold", date, None, None, k, v) for k, v in measures.items()]

    r = pd.DataFrame(
        row("1", "2024-08-01", index_0_100=5)
        + row("1", "2024-09-01", index_0_100=40, incidence_pct=99, severity_0_3=3)
        + row("2", "2024-09-01", class_1=2, class_2=3, class_3=4, plants_rated=10)
        + row("3", "2024-09-01", incidence_pct=60, severity_0_3=1.5),
        columns=["trial_id", "plot", "rating", "date", "disease", "subsample", "measure", "value"],
    )
    got = white_mold_index(r, pd.DataFrame()).set_index("plot")["value"]
    assert got["1"] == 40
    assert got["2"] == pytest.approx(100 * (2 + 6 + 12) / 30)
    assert got["3"] == pytest.approx(30)
