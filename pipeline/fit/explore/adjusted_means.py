"""Exploratory (2026-12-14), not on the pipeline's path: block-adjusted means against ingest's arithmetic means.

    uv run python -m pipeline.fit.explore.adjusted_means [CROP ...] [--refit]

Ingest (`pipeline/ingest.py`) gives each trial × unit × treatment arithmetic treated and check means. Where a
unit is unbalanced (a treatment with more or fewer plots in some reps than others: excluded plots, a missing
rating, an extra plot) those means carry rep effects into the treatment comparison. The adjusted means here
come from the additive model ingest already fits for the MSE, value ~ treatment + rep, per unit and measure,
with the unit's checks pooled as one level (as ingest pools them for the check mean): each level's
least-squares mean, its effect plus the rep effects averaged with equal weight over the unit's reps (emmeans'
default). A level with the same number of plots in every rep gets exactly its arithmetic mean, so a row whose
treated and check plots are both balanced across reps is unchanged whatever the rest of the unit does; a unit
without reps (or with a rep missing on some plot) is left as it is, as ingest's MSE model drops rep there.

Per crop and measure (alfalfa also per cut): units and rows, unbalanced ones, and for those the change in the
response the fit uses (yield: benefit T / C − 1; severity: the disease difference (C − T) / 100), in points
and relative to the row's sampling SD (yield: `prepare.benefit_sampling_var`, the row's own MSE by the delta
method; severity: √(MSE (1 / n_T + 1 / n_C)) / 100); all rows of trials.csv and the fit's rows
(`<crop>.fit_rows()`). With `--refit` (or when more than `REFIT_SHARE` of the fit rows move by more than
`REFIT_Z` sampling SDs) the published model is refitted on the adjusted means and compared with the fit on
the arithmetic ones: fixed coefficients, field SD and the class predictions. Writes
pipeline/build/<crop>/adjusted_means.md and .json.
"""

from __future__ import annotations

import json
import sys
from typing import Any

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit import prepare
from pipeline.fit.report import md_table

UNIT = ingest.UNIT
KEY = [*UNIT, "trt"]
CHECK = "__check__"
REFIT_Z = 0.5  # sampling SDs
REFIT_SHARE = 0.02  # of the fit rows
TOL = 1e-8


# ── plot values per measure, as ingest builds them ──


def plot_values(crop: ingest.Crop) -> dict[str, pd.DataFrame]:
    """Per measure (yield, severity), one row per kept plot with its unit, trt, rep, program and check flags:
    `ingest.ingest`'s own steps (excluded plots dropped, alfalfa's insecticide pooling applied)."""
    tables, _ = ingest.read_export(crop.system)
    plots, _, _ = ingest.prepared_plots(crop, tables, ingest.Report())
    h = tables["harvests"][["trial_id", "plot", "harvest", crop.yield_column]]
    h = h.rename(columns={crop.yield_column: "value"})
    out = {"yield": ingest._plot_values(plots, h.assign(value=ingest.num(h["value"])))}
    sev = ingest.SEVERITY[crop.crop](tables["ratings"], plots)
    out["severity"] = ingest._plot_values(plots, sev.drop(columns="source"))
    return out


# ── the adjusted means of one unit ──


def unit_means(g: pd.DataFrame, check_index: pd.Index) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Per level (each treatment, and `CHECK` for the pooled checks): arithmetic and adjusted mean, plots,
    whether its plots are spread evenly over the reps; and the unit's flags."""
    level = np.where(g.index.isin(check_index), CHECK, g["trt"].astype(str).to_numpy())
    y = g["value"].to_numpy(float)
    reps = g["rep"]
    has_reps = not reps.isna().any() and reps.nunique() > 1
    levels = list(pd.unique(level))
    arith = {lv: float(y[level == lv].mean()) for lv in levels}
    n = {lv: int((level == lv).sum()) for lv in levels}
    if not has_reps:
        return (
            {lv: {"arith": arith[lv], "adj": arith[lv], "n": n[lv], "even": True} for lv in levels},
            {"reps": False, "balanced": True, "estimable": True},
        )
    rl = list(pd.unique(reps.astype(str)))
    r = reps.astype(str).to_numpy()
    counts = pd.crosstab(pd.Series(level, name="level"), pd.Series(r, name="rep")).reindex(
        columns=rl, fill_value=0
    )
    even = {lv: bool(counts.loc[lv].nunique() == 1) for lv in levels}
    # cell-means coding for the levels, reps as deviations from the first rep
    X = np.column_stack(
        [(level == lv).astype(float) for lv in levels] + [(r == rv).astype(float) for rv in rl[1:]]
    )
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    rank = np.linalg.matrix_rank(X)
    adj, estimable = {}, True
    for i, lv in enumerate(levels):
        L = np.zeros(X.shape[1])
        L[i] = 1.0
        L[len(levels) :] = 1.0 / len(rl)
        ok = np.linalg.matrix_rank(np.vstack([X, L])) == rank
        estimable &= bool(ok)
        adj[lv] = float(L @ beta) if ok else np.nan
    return (
        {lv: {"arith": arith[lv], "adj": adj[lv], "n": n[lv], "even": even[lv]} for lv in levels},
        {"reps": True, "balanced": all(even.values()), "estimable": estimable},
    )


def compare(values: pd.DataFrame, measure: str) -> pd.DataFrame:
    """One row per unit × treatment (ingest's `summarise` rows): arithmetic and adjusted treated and check
    means, plot counts, the unit's MSE (ingest's model) and the flags."""
    out = []
    for unit, g in values.groupby(UNIT, dropna=False):
        checks, _ = ingest.unit_check(g)
        if checks.empty:
            continue
        mse, df = ingest.anova_mse(g["value"].to_numpy(float), g["trt"].to_numpy(), g["rep"].to_numpy())
        means, flags = unit_means(g, checks.index)
        c = means[CHECK]
        for trt in g.loc[~g.index.isin(checks.index), "trt"].unique():
            m = means[str(trt)]
            out.append(
                dict(zip(UNIT, unit, strict=True))
                | {
                    "trt": str(trt),
                    "measure": measure,
                    "treated": m["arith"],
                    "treated_adj": m["adj"],
                    "treated_n": m["n"],
                    "check": c["arith"],
                    "check_adj": c["adj"],
                    "check_n": c["n"],
                    "mse": mse,
                    "df": df,
                    "unit_reps": flags["reps"],
                    "unit_balanced": flags["balanced"],
                    "estimable": flags["estimable"],
                    "row_balanced": m["even"] and c["even"],
                }
            )
    return pd.DataFrame(out)


# ── keys ──


def _norm(v: Any) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NA:
        return ""
    try:
        return f"{float(v):g}"
    except (TypeError, ValueError):
        return str(v)


def key_of(df: pd.DataFrame) -> pd.Series:
    d = df.assign(harvest=df["harvest"].where(df["harvest"].notna(), "1"))
    return d[KEY].apply(lambda r: "|".join(_norm(x) for x in r), axis=1)


# ── the crop ──


def fit_rows(crop: str) -> pd.DataFrame:
    if crop == "corn":
        from pipeline.fit import corn

        return corn.fit_rows()
    if crop == "soybean":
        from pipeline.fit import soybean

        return soybean.fit_rows()
    from pipeline.fit import alfalfa

    return alfalfa.fit_rows()[0]


def responses(cmp: pd.DataFrame) -> pd.DataFrame:
    """The fit's response from both sets of means, the change, and the row's sampling SD."""
    y = cmp["measure"] == "yield"
    t, c, ta, ca = cmp["treated"], cmp["check"], cmp["treated_adj"], cmp["check_adj"]
    arith = np.where(y, t / c - 1, (c - t) / 100)
    adj = np.where(y, ta / ca - 1, (ca - ta) / 100)
    sv = prepare.benefit_sampling_var(
        pd.DataFrame(
            {
                "yield_treated": t,
                "yield_check": c,
                "yield_mse": cmp["mse"],
                "yield_treated_n": cmp["treated_n"],
                "yield_check_n": cmp["check_n"],
            }
        )
    )
    sev_sd = np.sqrt(cmp["mse"] * (1 / cmp["treated_n"] + 1 / cmp["check_n"])) / 100
    sd = np.where(y, np.sqrt(sv), sev_sd)
    return cmp.assign(
        response=arith,
        response_adj=adj,
        change=adj - arith,
        sd=sd,
        z=np.divide(adj - arith, sd, out=np.full(len(cmp), np.nan), where=sd > 0),
    )


def summary(d: pd.DataFrame) -> dict[str, Any]:
    """Counts and the size of the changes in `d` (one crop × measure (× cut), all rows or the fit's)."""
    units = d.drop_duplicates(UNIT)
    unb = d[~d["row_balanced"]]
    a, z = unb["change"].abs() * 100, unb["z"].abs()
    q = lambda s, p: float(s.quantile(p)) if len(s) else np.nan  # noqa: E731
    return {
        "units": len(units),
        "units_without_reps": int((~units["unit_reps"]).sum()),
        "units_unbalanced": int((~units["unit_balanced"]).sum()),
        "units_not_estimable": int((~units["estimable"]).sum()),
        "rows": len(d),
        "rows_unbalanced": len(unb),
        "rows_unbalanced_share": len(unb) / len(d) if len(d) else np.nan,
        "change_points_median": q(a, 0.5),
        "change_points_p90": q(a, 0.9),
        "change_points_max": float(a.max()) if len(a) else np.nan,
        "z_median": q(z, 0.5),
        "z_p90": q(z, 0.9),
        "z_max": float(z.max()) if len(z) else np.nan,
        "rows_z_over_0.5": int((z > 0.5).sum()),
        "rows_z_over_1": int((z > 1).sum()),
        "share_z_over_0.5": float((z > 0.5).sum() / len(d)) if len(d) else np.nan,
        "mean_change_points": float(unb["change"].mean() * 100) if len(unb) else np.nan,
    }


def analyse(name: str) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, Any]]:
    crop = ingest.CROPS[name]
    pv = plot_values(crop)
    cmp = pd.concat([compare(v, m) for m, v in pv.items()], ignore_index=True)
    cmp["harvest"] = cmp["harvest"].fillna("1")
    cmp = responses(cmp)
    cmp["key"] = key_of(cmp)

    # sanity: the arithmetic means are trials.csv's; balanced rows are unchanged
    trials = ingest.load(name)
    trials["key"] = key_of(trials)
    checks: dict[str, Any] = {}
    for m in ("yield", "severity"):
        c = cmp[cmp["measure"] == m].merge(
            trials[["key", f"{m}_treated", f"{m}_check"]], on="key", how="left", validate="one_to_one"
        )
        dt = (c["treated"] - c[f"{m}_treated"]).abs() / c["treated"].abs().clip(lower=1)
        dc = (c["check"] - c[f"{m}_check"]).abs() / c["check"].abs().clip(lower=1)
        checks[f"{m}: rows not in trials.csv"] = int(c[f"{m}_treated"].isna().sum())
        checks[f"{m}: max relative gap to trials.csv's means"] = float(np.nanmax([dt.max(), dc.max()]))
    bal = cmp[cmp["row_balanced"]]
    gap = float(
        np.nanmax(
            [(bal["treated_adj"] - bal["treated"]).abs().max(), (bal["check_adj"] - bal["check"]).abs().max()]
        )
    )
    checks["balanced rows: max |adjusted − arithmetic|"] = gap
    if gap > TOL * max(1.0, float(bal["treated"].abs().max())):
        raise AssertionError(f"{name}: balanced rows' adjusted means differ from the arithmetic ({gap})")

    fr = fit_rows(name)
    in_fit = set(key_of(fr))
    cmp["in_fit"] = cmp["key"].isin(in_fit)
    checks["fit rows found"] = f"{int(cmp[cmp['measure'] == 'yield']['in_fit'].sum())} of {len(fr)}"

    groups = ["measure", "harvest"] if name == "alfalfa" else ["measure"]
    table = []
    for scope, d in (("all rows", cmp), ("fit rows", cmp[cmp["in_fit"]])):
        for g, dd in d.groupby(groups):
            g = g if isinstance(g, tuple) else (g,)
            label = g[0] + (f", cut {g[1]}" if len(g) > 1 else "")
            table.append({"crop": name, "scope": scope, "measure": label} | summary(dd))
    return cmp, table, checks


# ── step 2: the sensitivity fit ──


def adjusted_rows(rows: pd.DataFrame, cmp: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """`rows` (the fit's) with yield and severity means replaced by the adjusted ones, the responses rebuilt."""
    r = rows.copy()
    k = key_of(r)
    changed = 0
    for m in ("yield", "severity"):
        c = cmp[cmp["measure"] == m].set_index("key")
        hit = k.isin(c.index) & k.map(c["treated_adj"]).notna()
        for col, src in ((f"{m}_treated", "treated_adj"), (f"{m}_check", "check_adj")):
            new = k.map(c[src])
            changed += int((hit & (new - r[col]).abs().gt(1e-12)).sum())
            r.loc[hit, col] = new[hit]
    r = prepare.responses(r)
    return r, changed


def refit(name: str, cmp: pd.DataFrame) -> dict[str, Any]:
    from pipeline.fit import published as pm

    if name == "corn":
        from pipeline.fit import corn as mod

        rows = mod.fit_rows()
        runs = {"arithmetic": rows, "adjusted": adjusted_rows(rows, cmp)[0]}
        pubs = {k: mod.published_model(rows=v, gradients=False) for k, v in runs.items()}
    elif name == "soybean":
        from pipeline.fit import soybean as mod

        rows = mod.fit_rows()
        runs = {"arithmetic": rows, "adjusted": adjusted_rows(rows, cmp)[0]}
        pubs = {k: mod.published_model(rows=v, gradients=False) for k, v in runs.items()}
    else:
        from pipeline.fit import alfalfa as mod

        rows, th = mod.fit_rows()
        pubs = {
            "arithmetic": mod.published_model(rows=rows, theta_rows=th, gradients=False),
            "adjusted": mod.published_model(
                rows=adjusted_rows(rows, cmp)[0], theta_rows=adjusted_rows(th, cmp)[0], gradients=False
            ),
        }
    a, b = pubs["arithmetic"], pubs["adjusted"]
    coef = []
    for p in a.programs:
        se = np.sqrt(np.diag(a.fit.coefficient_cov[p].to_numpy()))
        for i, term in enumerate(a.fit.fixed):
            x, y = float(a.fit.coefficients.loc[p, term]), float(b.fit.coefficients.loc[p, term])
            coef.append(
                {
                    "program": p,
                    "term": term,
                    "arithmetic": x,
                    "adjusted": y,
                    "change / SE": (y - x) / se[i] if se[i] > 0 else np.nan,
                }
            )
    ca, cb = pm.class_predictions(a), pm.class_predictions(b)
    cls = ca[["program", "class", "benefit", "se"]].merge(
        cb[["program", "class", "benefit", "se"]], on=["program", "class"], suffixes=("", "_adj")
    )
    cls["change (points)"] = (cls["benefit_adj"] - cls["benefit"]) * 100
    cls["change / SE"] = (cls["benefit_adj"] - cls["benefit"]) / cls["se"]
    theta = {
        k: {p: [float(a.theta[k][p]), float(b.theta[k].get(p, np.nan))] for p in a.theta[k].index}
        for k in a.theta
    }
    return {
        "rows": [len(a.rows), len(b.rows)],
        "field_sd": [float(a.fit.field_sd), float(b.fit.field_sd)],
        "field_sd_at_0": [float(a.fit.field_sd_zero), float(b.fit.field_sd_zero)],
        "theta": theta,
        "components": {
            k: p.fit.components[["component", "sd", "boundary"]].to_dict("records") for k, p in pubs.items()
        },
        "reml": [float(a.fit.reml), float(b.fit.reml)],
        "coefficients": coef,
        "classes": cls.to_dict("records"),
    }


# ── the report ──

COLS = {
    "measure": "measure",
    "units": "units",
    "units_unbalanced": "unbalanced units",
    "units_without_reps": "units without reps",
    "rows": "rows",
    "rows_unbalanced": "unbalanced rows",
    "change_points_median": "|Δ| median (pts)",
    "change_points_p90": "|Δ| p90 (pts)",
    "change_points_max": "|Δ| max (pts)",
    "z_median": "|Δ|/SD median",
    "z_p90": "|Δ|/SD p90",
    "z_max": "|Δ|/SD max",
    "rows_z_over_0.5": "rows |Δ|/SD > 0.5",
    "share_z_over_0.5": "share of rows > 0.5",
    "rows_z_over_1": "rows > 1",
}


def report(name: str, cmp: pd.DataFrame, table: list[dict], checks: dict, step2: dict | None) -> str:
    t = pd.DataFrame(table)
    lines = [
        f"# {name}: block-adjusted means against arithmetic means (exploratory)\n",
        "Generated by `python -m pipeline.fit.explore.adjusted_means` (module docstring: the method). Δ is the "
        "change in the fit's response from the arithmetic to the adjusted means, in points (yield: benefit × 100, "
        "%; severity: the disease difference in severity points) and relative to the row's sampling SD. The "
        "change statistics are over the unbalanced rows; the shares over all rows of the scope.\n",
        "## Sanity checks\n",
        *(f"- {k}: {v:.3g}" if isinstance(v, float) else f"- {k}: {v}" for k, v in checks.items()),
        "",
    ]
    for scope in ("fit rows", "all rows"):
        d = t[t["scope"] == scope][list(COLS)].rename(columns=COLS)
        lines += [f"## {scope.capitalize()}\n", md_table(d, digits=3), ""]
    fit = cmp[cmp["in_fit"] & ~cmp["row_balanced"]].copy()
    fit["|z|"] = fit["z"].abs()
    top = fit.sort_values("|z|", ascending=False).head(15)
    show = ["trial_id", "experiment", "hybrid_variety", "harvest", "trt", "measure", "treated", "treated_adj"]
    show += ["treated_n", "check", "check_adj", "check_n", "change", "z"]
    lines += [
        "## The fit's unbalanced rows that move most\n",
        md_table(top[show].assign(change=top["change"] * 100), digits=4),
        "",
    ]
    if step2:
        lines += [
            "## Sensitivity fit (the published model on adjusted means, no θ gradients)\n",
            f"- rows: {step2['rows'][0]} → {step2['rows'][1]}",
            f"- field SD: {step2['field_sd'][0]:.5f} → {step2['field_sd'][1]:.5f}; "
            f"at zero severity {step2['field_sd_at_0'][0]:.5f} → {step2['field_sd_at_0'][1]:.5f}",
        ]
        for k, v in step2["theta"].items():
            mx = max(abs(b - a) for a, b in v.values())
            lines.append(f"- θ ({k}): largest change {mx:.4f}")
        comp = pd.DataFrame(step2["components"]["arithmetic"])[["component", "sd"]].merge(
            pd.DataFrame(step2["components"]["adjusted"])[["component", "sd"]],
            on="component",
            suffixes=(" (arithmetic)", " (adjusted)"),
        )
        lines += [
            f"- REML criterion: {step2['reml'][0]:.3f} → {step2['reml'][1]:.3f}; variance components (SD):\n",
            md_table(comp, digits=4),
            "",
        ]
        coef = pd.DataFrame(step2["coefficients"])
        cls = pd.DataFrame(step2["classes"])
        lines += [
            f"- coefficients: largest |change| / SE {coef['change / SE'].abs().max():.3f}",
            f"- class predictions: largest |change| {cls['change (points)'].abs().max():.3f} points, "
            f"{cls['change / SE'].abs().max():.3f} SE\n",
            md_table(coef, digits=4),
            "",
            md_table(cls, digits=4),
            "",
        ]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    force = "--refit" in argv
    crops = [a for a in argv if not a.startswith("--")] or list(ingest.CROPS)
    for name in crops:
        cmp, table, checks = analyse(name)
        fit_t = [r for r in table if r["scope"] == "fit rows"]
        big = max((r["share_z_over_0.5"] for r in fit_t), default=0.0)
        step2 = refit(name, cmp) if force or big > REFIT_SHARE else None
        out = ingest.BUILD / name
        info = {"crop": name, "checks": checks, "table": table, "refit_rule": [REFIT_Z, REFIT_SHARE]}
        if step2:
            info["sensitivity_fit"] = step2
        (out / "adjusted_means.json").write_text(json.dumps(info, indent=1, default=float) + "\n")
        (out / "adjusted_means.md").write_text(report(name, cmp, table, checks, step2))
        print(
            f"{name}: → {out}/adjusted_means.md; largest share of fit rows moving > {REFIT_Z} SD: {big:.3%}"
        )
        print(pd.DataFrame(table)[["scope", *COLS]].to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
