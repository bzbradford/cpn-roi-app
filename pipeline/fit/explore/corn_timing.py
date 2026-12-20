"""A single-timing sensitivity fit, exploratory: corn's published model with foliar rows at VT–R1 only.

    uv run python -m pipeline.fit.explore.corn_timing

Corn's programs pool foliar applications from V10 to R3 (`corn.timing_group`: V10–V15, VT–R1, R2–R3; the
at-planting program alone is 'at planting'; a program at planting followed by a foliar spray carries its
foliar spray's group). The check (docs/plans/20261214-statistics-ideas.md, idea 5): restrict the foliar rows
to VT–R1, the commonest group, refit, and see whether the program ranking and the response hold, i.e.
whether program differences are timing differences.

The subset keeps every 'at planting' row (Xyway LFR alone: no foliar timing to restrict) and every row whose
foliar application is at VT–R1 (the at-planting-then-foliar programs included). Both fits use
`corn.published_model(gradients=False)`: the form and nuisance terms of fit.json, θ from the efficacy fit
by disease (all timings: that fit is not rerun here) mixed over the rows' disease shares, so on the subset
only θ's mix weights change. The pooled ratio-of-sums θ (`theta.fit_theta`) on each row set shows how
control itself moves with timing. Both fits are evaluated at the full fit's pressure classes (the same
severities), so differences are the coefficients'. SEs without the θ-gradient terms (gradients=False).

Writes pipeline/build/corn/timing.md and timing.json. Not on the pipeline's path; publishes nothing.
"""

from __future__ import annotations

import dataclasses
import json
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from pipeline import ingest
from pipeline.fit import corn, prepare
from pipeline.fit import published as pm
from pipeline.fit.report import md_table
from pipeline.fit.theta import fit_theta

OUT = ingest.BUILD / "corn"
PARAMS = corn.ROOT / "params" / "corn.json"
KEEP = ("VT–R1", "at planting")
MODERATE, HIGH = corn.CLASS_LABELS[2], corn.CLASS_LABELS[3]


def params_json() -> dict:
    return json.loads(PARAMS.read_text())


def by_timing(rows: pd.DataFrame) -> pd.DataFrame:
    """Rows and trials per program × timing group, as 'rows / trials'."""
    g = rows.groupby(["published", "timing_group"])
    n = g.size().unstack(fill_value=0)
    t = g["trial_id"].nunique().unstack(fill_value=0)
    cols = [c for c in ("V10–V15", "VT–R1", "R2–R3", "at planting") if c in n]
    out = pd.DataFrame(index=n.index)
    for c in cols:
        out[c] = n[c].astype(str) + " / " + t[c].astype(str)
    out["all"] = (
        rows.groupby("published").size().astype(str)
        + " / "
        + rows.groupby("published")["trial_id"].nunique().astype(str)
    )
    out["VT–R1 share"] = (n.get("VT–R1", 0) / n.sum(axis=1)).round(2)
    return out.reset_index().rename(columns={"published": "program"})


def preds(pub: pm.Published) -> pd.DataFrame:
    p = pm.class_predictions(pub)
    return p.drop(columns=["node_benefit", "node_sd"])


def ranks(p: pd.DataFrame, cls: str, programs: list[str]) -> pd.Series:
    s = p[(p["class"] == cls) & p["program"].isin(programs)].set_index("program")["benefit"]
    return s.rank(ascending=False, method="min").astype(int)


def main(argv: list[str]) -> int:
    rows = corn.fit_rows()
    labels = sorted(rows["timing_group"].unique())
    assert "VT–R1" in labels, labels
    tab = by_timing(rows)
    sub_rows = rows[rows["timing_group"].isin(KEEP)].reset_index(drop=True)

    print("full fit …", file=sys.stderr)
    full = corn.published_model(gradients=False)
    print("VT–R1 fit …", file=sys.stderr)
    sub = corn.published_model(rows=sub_rows, gradients=False)
    own_classes = sub.classes
    sub = dataclasses.replace(sub, classes=full.classes)

    # publishing minimum on the subset
    d_full = prepare.describe(rows)
    d_sub = prepare.describe(sub_rows)
    minimum = pd.DataFrame(
        {
            "trials (all)": d_full["trials"],
            "years (all)": d_full["years"],
            "trials (VT–R1)": d_sub["trials"].reindex(d_full.index),
            "years (VT–R1)": d_sub["years"].reindex(d_full.index),
            "publishable (VT–R1)": d_sub["publish"].reindex(d_full.index).fillna(False),
            "thin (VT–R1, < 10 trials)": d_sub["thin"].reindex(d_full.index).fillna(True),
        }
    )
    minimum = minimum.rename_axis("program").reset_index()

    # class predictions, both fits at the full fit's classes
    pf, ps = preds(full), preds(sub)
    common = [p for p in full.programs if p in sub.programs]
    cmp = pf.merge(ps, on=["program", "class"], suffixes=("_all", "_vtr1"))
    cmp = cmp[cmp["program"].isin(common)]
    cmp["delta"] = cmp["benefit_vtr1"] - cmp["benefit_all"]
    cmp["|delta| / se_all"] = cmp["delta"].abs() / cmp["se_all"]
    cmp["moved > SE"] = cmp["|delta| / se_all"] > 1
    thin_sub = set(minimum.loc[minimum["thin (VT–R1, < 10 trials)"], "program"])
    unpub_sub = set(minimum.loc[~minimum["publishable (VT–R1)"].astype(bool), "program"])
    cmp["VT–R1 trials"] = cmp["program"].map(d_sub["trials"]).astype("Int64")

    # ranks at moderate and high, Spearman
    rk = {}
    rho = {}
    for cls in (MODERATE, HIGH, *[c for c in full.classes.labels if c not in (MODERATE, HIGH)]):
        a, b = ranks(pf, cls, common), ranks(ps, cls, common)
        r = spearmanr(a.reindex(common), b.reindex(common))
        pubs = [p for p in common if p not in unpub_sub]
        r2 = spearmanr(a.reindex(pubs), b.reindex(pubs))
        rho[cls] = {
            "all common": {"n": len(common), "rho": float(r.statistic), "p": float(r.pvalue)},
            "publishable on VT–R1": {"n": len(pubs), "rho": float(r2.statistic), "p": float(r2.pvalue)},
        }
        if cls in (MODERATE, HIGH):
            rk[cls] = pd.DataFrame({"rank_all": a, "rank_vtr1": b})

    # fixed coefficients, field SD, θ
    coef = pd.DataFrame(
        {
            "all": full.fit.beta,
            "se all": np.sqrt(np.diag(full.fit.cov_beta)),
            "VT–R1": sub.fit.beta.reindex(full.fit.beta.index),
            "se VT–R1": pd.Series(np.sqrt(np.diag(sub.fit.cov_beta)), index=sub.fit.beta.index).reindex(
                full.fit.beta.index
            ),
        }
    ).rename_axis("term")
    sev_mid = [float(np.median(s)) for s in full.classes.severities]
    fsd = pd.DataFrame(
        {
            "class": full.classes.labels,
            "median severity": sev_mid,
            "field SD all": full.fit.field_sd_at(sev_mid),
            "field SD VT–R1": sub.fit.field_sd_at(sev_mid),
        }
    )
    comps = {
        "all": full.fit.components.to_dict("records") if full.fit.components is not None else None,
        "VT–R1": sub.fit.components.to_dict("records") if sub.fit.components is not None else None,
    }
    obs_all = pm.observed_rows(full.rows)
    obs_sub = pm.observed_rows(sub.rows)
    th_ratio_all = fit_theta(obs_all, program="published").table["theta"]
    th_ratio_sub = fit_theta(obs_sub, program="published").table["theta"]
    theta = pd.DataFrame(
        {
            "θ mix (all)": full.theta[corn.MIX],
            "θ mix (VT–R1)": sub.theta[corn.MIX].reindex(full.theta[corn.MIX].index),
            "θ ratio of sums (all)": th_ratio_all,
            "θ ratio of sums (VT–R1)": th_ratio_sub.reindex(th_ratio_all.index),
        }
    ).rename_axis("program")
    shares = {
        k: {c: float(r[c].mean()) for c in r.columns if c.startswith("w:")}
        for k, r in (("all", rows), ("VT–R1", sub_rows))
    }

    # expected net at the defaults (params/corn.json), by hand: benefit × yield × price − cost
    pj = params_json()
    inp = pj["inputs"]
    yld, price, appl = (inp[k]["default"] for k in ("yield", "price", "application_cost"))
    revenue = yld * price
    from cpn_roi.products import default_costs

    product = default_costs(pj["programs"])  # the catalog's default prices (D41)
    costs = {
        p["name"]: product[p["name"]] + appl * p["applications"]  # type: ignore[operator]
        for p in pj["programs"]
        if product[p["name"]] is not None
    }
    default_cls = next(
        c["label"] for c in pj["pressure_classes"] if c["id"] == pj.get("default_pressure_class", "moderate")
    )
    econ = []
    for cls in (default_cls, HIGH):
        for tag, p in (("all", pf), ("VT–R1", ps)):
            e = pm.class_economics(p.assign(node_benefit=0, node_sd=1), costs, revenue)
            e = e[(e["class"] == cls) & e["program"].isin(common)].set_index("program")
            econ.append(e["net"].rename(f"net {tag}, {cls.split(' (')[0]}"))
    econ = pd.concat(econ, axis=1).rename_axis("program")

    # the main comparison table (moderate and high), in percent points
    show = []
    for cls in (MODERATE, HIGH):
        c = cmp[cmp["class"] == cls].set_index("program")
        short = cls.split(" (")[0].lower()
        show.append(
            pd.DataFrame(
                {
                    f"{short}: all %": 100 * c["benefit_all"],
                    f"{short}: VT–R1 %": 100 * c["benefit_vtr1"],
                    f"{short}: Δ/SE": c["delta"] / c["se_all"],
                    f"{short}: rank all": rk[cls]["rank_all"],
                    f"{short}: rank VT–R1": rk[cls]["rank_vtr1"],
                }
            )
        )
    table = pd.concat(show, axis=1)
    table.insert(0, "VT–R1 trials", d_sub["trials"].reindex(table.index).astype("Int64"))
    table.insert(0, "all trials", d_full["trials"].reindex(table.index).astype("Int64"))
    table = table.sort_values(f"{MODERATE.split(' (')[0].lower()}: rank all").rename_axis("program")

    moved = cmp[cmp["moved > SE"]][
        ["program", "class", "benefit_all", "benefit_vtr1", "se_all", "VT–R1 trials"]
    ]
    moved = moved.assign(thin=moved["program"].isin(thin_sub), below_minimum=moved["program"].isin(unpub_sub))

    out = {
        "keep": list(KEEP),
        "rows": {"all": len(rows), "VT–R1": len(sub_rows)},
        "trials": {"all": int(rows["trial_id"].nunique()), "VT–R1": int(sub_rows["trial_id"].nunique())},
        "fit_rows": {"all": len(full.rows), "VT–R1": len(sub.rows)},
        "by_timing": tab.to_dict("records"),
        "publishing_minimum": minimum.to_dict("records"),
        "class_predictions": cmp.to_dict("records"),
        "spearman": rho,
        "coefficients": coef.reset_index().to_dict("records"),
        "field_sd": fsd.to_dict("records"),
        "field_sd_constant": {"all": float(full.fit.field_sd), "VT–R1": float(sub.fit.field_sd)},
        "het_b": {"all": full.fit.het_b, "VT–R1": sub.fit.het_b},
        "components": comps,
        "theta": theta.reset_index().to_dict("records"),
        "disease_shares": shares,
        "subset_own_classes": {
            lab: {"trials": len(s), "median": float(np.median(s))}
            for lab, s in zip(own_classes.labels, own_classes.severities, strict=True)
        },
        "economics": {
            "yield": yld,
            "price": price,
            "application_cost": appl,
            "net": econ.reset_index().to_dict("records"),
        },
        "moved_more_than_se": moved.to_dict("records"),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "timing.json").write_text(json.dumps(out, indent=1, default=float) + "\n")

    def r(x: dict) -> str:
        return f"rho = {x['rho']:.2f} (n = {x['n']}, p = {x['p']:.2g})"

    lines = [
        "# Corn: a single-timing sensitivity fit (foliar at VT–R1 only)",
        "",
        "Exploratory (pipeline/fit/explore/corn_timing.py; docs/plans/20261214-statistics-ideas.md idea 5). "
        "Not on the pipeline's path; publishes nothing.",
        "",
        f"Subset: foliar rows whose application is at VT–R1, plus the 'at planting' rows (Xyway LFR alone, kept "
        f"as they are). At-planting-then-foliar programs are restricted by their foliar spray's timing. "
        f"{len(sub_rows)} of {len(rows)} rows, {out['trials']['VT–R1']} of {out['trials']['all']} trials "
        f"(fitted: {len(sub.rows)} and {len(full.rows)}). Both fits evaluated at the full fit's pressure classes. "
        "SEs without the θ-gradient terms.",
        "",
        "## Rows / trials by program and timing",
        "",
        md_table(tab),
        "## Publishing minimum on the subset (≥ 5 trials, ≥ 2 years)",
        "",
        md_table(minimum),
        "## Predicted benefit (% of yield) at the moderate and high classes",
        "",
        "Δ/SE: (VT–R1 − all) / the full fit's SE. Ranks among the programs in both fits.",
        "",
        md_table(table.reset_index(), digits=3),
        "## Spearman correlation of the rankings",
        "",
        *[
            f"- {cls}: all common {r(v['all common'])}; publishable on VT–R1 {r(v['publishable on VT–R1'])}"
            for cls, v in rho.items()
        ],
        "",
        "## Programs moving by more than their SE (any class)",
        "",
        md_table(moved, digits=3),
        "## Fixed coefficients",
        "",
        md_table(coef.reset_index()),
        "## Field SD",
        "",
        md_table(fsd),
        "## θ",
        "",
        "θ mix: the efficacy fit's θ by disease (all timings) over the rows' disease shares, the model's θ. "
        "Ratio of sums: the pooled treated / check severity on each row set (how control moves with timing).",
        "",
        md_table(theta.reset_index(), digits=3),
        f"Disease shares: all {json.dumps({k: round(v, 3) for k, v in shares['all'].items()})}; "
        f"VT–R1 {json.dumps({k: round(v, 3) for k, v in shares['VT–R1'].items()})}",
        "",
        f"## Expected net at the defaults ($/A; {yld:g} bu/A × ${price:g}/bu, product cost from params/corn.json "
        f"+ ${appl:g} per application)",
        "",
        md_table(econ.reset_index(), digits=3),
    ]
    (OUT / "timing.md").write_text("\n".join(lines) + "\n")
    print(OUT / "timing.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
