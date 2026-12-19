"""Analysis 6 of D35's package 6: the soybean foliar statistics plan's exact θ-pressure specification on the
curated rows. Exploratory: nothing is published.

    uv run python -m pipeline.fit.explore.theta_pressure_plan [--quick]

Writes pipeline/build/soybean-foliar/theta_pressure_plan.md and .json.

`explore/theta_pressure.py` (D34, review §4.1) tested the plan's claim that control improves with disease
pressure (the log ratio of treated to check severity falls with log check severity, plan slope −0.20, about
−0.15 after its null artifact) with our own specification: trial and site groupings, CR2 clustered by trial,
check ≥ 2%. The review left one item open: the plan's *exact* specification on the curated rows. This script
runs it, reusing theta_pressure's rows, response, sampling covariance and null simulation (shared modules not
edited; its `groups_for` is patched in this process to add state).

**The specification (the plan's, as the review records it).**
- Rows: soybean foliar, the plan's disease measure LD = frogeye leaf spot + Septoria brown spot severity (%),
  check ≥ 1%; the programs and screen of `explore/soybean_foliar.py` (D14's minimum, the negative-control
  screen). The main disease's severity (the fit's measure) is run beside it, same specification.
- Model: y = log((T + 0.1) / (C + 0.1)) on z = log C − z₀ (z₀ the median log check over units at the
  threshold); program random intercepts; random intercepts for state, site and trial (each where it has ≥ 5
  levels and partitions the rows differently from the trial); the unit where it differs from the trial; REML.
- Inference: CR2 clustered by **state** with Satterthwaite df (the plan's), beside CR2 by trial and the model SE.
- The artifact: theta_pressure's null simulation (θ constant per program, the real design, the same
  groupings) by GLS with the constant fit's components held, `N_NULL` replicates; the slope net of the null
  mean.

**The rule (set 2026-12-18 before this script was run on the 2026-12-18 soybean foliar export, `RULE`).**
Report an interval and an equivalence statement, not "survives / doesn't" (D35 package 6, item 6):
- the slope net of its null mean, with its 95% interval on the CR2-by-state SE and Satterthwaite df;
- **detected** if that 95% interval excludes 0;
- **equivalent to no slope within the plan's effect** if the 90% interval (two one-sided tests at 5%) lies
  inside ±`MARGIN` (0.15, the plan's own null-corrected slope): a slope the size the plan reports is ruled out;
- otherwise **inconclusive**: neither detected nor ruled out, with the smallest effect the test detects 80% of
  the time (2.8 × the CR2 SE).

What follows (also set before the run): only a *detected* slope on the measure the fit uses enters the soybean
foliar fit's form candidates, as a smooth θ(S) challenger under `response.RULE` (never the hard cap, review
§4.1). Otherwise θ stays constant per program, and the verdict and its interval go in the fit's report.
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd
from scipy import stats

from pipeline import ingest
from pipeline.fit import prepare
from pipeline.fit.explore import robust
from pipeline.fit.explore import theta_pressure as tp

THRESHOLD = 1.0  # % check severity (the plan's)
MARGIN = 0.15  # the plan's null-corrected slope: the effect an equivalence statement rules out
N_NULL = 400
SEED = 20261218
MEASURES = {"main disease": "soybean-foliar", "LD (FLS + SBS)": "soybean-foliar-ld"}
RULE = (
    "the slope net of its null mean, 95% interval on CR2 by state (Satterthwaite df): detected if it excludes "
    f"0; equivalent to no slope within ±{MARGIN} (the plan's effect) if the 90% interval lies inside it; else "
    "inconclusive, with the effect detectable 80% of the time (2.8 × the CR2 SE). Only a detected slope on the "
    "fit's measure enters the soybean foliar fit as a smooth θ(S) challenger. Set 2026-12-18 before the run."
)
OUT = ingest.BUILD / "soybean-foliar"


def groups_with_state(d: pd.DataFrame, crop: str) -> dict[str, np.ndarray]:
    """The plan's groupings: state, site and trial (each with ≥ 5 levels and a partition of its own), the unit."""
    trial = d["trial_id"].to_numpy(str)
    g = {"trial": trial}
    for name, lab in (
        ("unit", d["unit"].to_numpy(str)),
        ("site", prepare.site(d).to_numpy(str)),
        ("state", d["state"].astype(str).to_numpy(str)),
    ):
        if pd.Series(lab).nunique() >= 5 and not tp._same_partition(lab, trial):
            g[name] = lab
    return g


def cr2(f, d: pd.DataFrame, clusters: np.ndarray, col: str = "z") -> tuple[float, float]:
    j = list(f.fixed).index(col)
    rb = robust.cr2(f.X, f.y, f.marginal_cov(), clusters)
    return float(np.sqrt(rb.cov_cr2[j, j])), float(rb.df(np.eye(len(f.fixed))[j]))


def verdict(net: float, se: float, df: float) -> dict:
    t95, t90 = stats.t.isf(0.025, df), stats.t.isf(0.05, df)
    ci95, ci90 = (net - t95 * se, net + t95 * se), (net - t90 * se, net + t90 * se)
    if ci95[0] > 0 or ci95[1] < 0:
        v = "detected"
    elif ci90[0] > -MARGIN and ci90[1] < MARGIN:
        v = f"equivalent to no slope within ±{MARGIN}"
    else:
        v = "inconclusive"
    return {"ci95": ci95, "ci90": ci90, "verdict": v, "detectable_80": float(2.8 * se)}


def run_measure(label: str, crop: str, quick: bool) -> dict:
    if crop == "soybean-foliar-ld":
        tp.use_ld()
    tp.groups_for = groups_with_state  # this process only: the plan's groupings for fits and the null
    d_all, _ = tp.pool(crop)
    prim = d_all[d_all["C"] >= THRESHOLD].reset_index(drop=True)
    z0 = float(np.median(np.log(prim.drop_duplicates("block")["C"])))
    f0 = tp.fit_eff(prim, crop, None, z0)
    d_all = d_all[d_all["program"].isin(f0.coefficients.index)].reset_index(drop=True)
    f1 = tp.fit_eff(prim, crop, "common", z0)
    m0, m1 = tp.fit_eff(prim, crop, None, z0, "ML"), tp.fit_eff(prim, crop, "common", z0, "ML")
    b = float(f1.beta["z"])
    se_model = float(np.sqrt(f1.cov_beta.loc["z", "z"]))
    se_state, df_state = cr2(f1, prim, prim["state"].astype(str).to_numpy(str))
    se_trial, df_trial = cr2(f1, prim, prim["trial_id"].to_numpy(str))
    nul = tp.null_gls(d_all, crop, f0, THRESHOLD, z0, 60 if quick else N_NULL, SEED + len(label), cr2=False)
    nul.pop("_kept", None)
    net = b - nul["mean"]
    return {
        "measure": label,
        "rows": len(prim),
        "trials": int(prim["trial_id"].nunique()),
        "states": int(prim["state"].nunique()),
        "programs": int(prim["program"].nunique()),
        "groups": {k: int(pd.Series(v).nunique()) for k, v in groups_with_state(prim, crop).items()},
        "components": tp.components(f1),
        "z0_check": float(np.exp(z0)),
        "slope": b,
        "se_model": se_model,
        "se_cr2_state": se_state,
        "df_cr2_state": df_state,
        "se_cr2_trial": se_trial,
        "df_cr2_trial": df_trial,
        "d_aic": float(m1.aic - m0.aic),
        "lrt_p": float(stats.chi2.sf(m0.reml - m1.reml, 1)),
        "null": nul,
        "net": net,
        **verdict(net, se_state, df_state),
        "raw_by_class": tp.raw_by_class(prim).to_dict("records"),
    }


def markdown(res: dict) -> str:
    out = [
        "# Soybean foliar: the plan's θ-pressure specification (D35 package 6, analysis 6)\n",
        f"Generated {res['generated']}; export {res['export']}. Exploratory (`explore/theta_pressure_plan.py`).\n",
        f"Rule (set before the run): {RULE}\n",
        "| Measure | Rows / trials / states | Slope (model SE) | CR2 by state (df) | CR2 by trial (df) | "
        "Null mean (SD) | Net slope | 95% interval | 90% interval | ΔAIC | Verdict | Detectable (80%) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for m in res["measures"]:
        out.append(
            f"| {m['measure']} | {m['rows']} / {m['trials']} / {m['states']} | {m['slope']:+.3f} ({m['se_model']:.3f}) "
            f"| {m['se_cr2_state']:.3f} ({m['df_cr2_state']:.1f}) | {m['se_cr2_trial']:.3f} ({m['df_cr2_trial']:.1f}) "
            f"| {m['null']['mean']:+.3f} ({m['null']['sd']:.3f}) | {m['net']:+.3f} "
            f"| {m['ci95'][0]:+.3f} to {m['ci95'][1]:+.3f} | {m['ci90'][0]:+.3f} to {m['ci90'][1]:+.3f} "
            f"| {m['d_aic']:+.1f} | **{m['verdict']}** | {m['detectable_80']:.3f} |"
        )
    out.append("")
    for m in res["measures"]:
        comp = ", ".join(f"{k} {v:.3f}" for k, v in m["components"].items())
        out.append(
            f"- *{m['measure']}:* groupings {m['groups']}; components {comp}; median check {m['z0_check']:.1f}%."
        )
    out.append("\nRaw θ by check class, all programs: ratio of sums / geometric mean (trials):\n")
    for m in res["measures"]:
        r = next((r for r in m["raw_by_class"] if r.get("program") == "all programs"), {})
        out.append(f"- {m['measure']}: " + "; ".join(f"{k} {v}" for k, v in r.items() if k != "program"))
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> None:
    quick = "--quick" in argv
    t0 = time.time()
    export = json.loads((ingest.DATA / "soybean-foliar" / "export.json").read_text())
    res = {
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "export": f"{export.get('exported', '?')}, ratings.csv {export['tables'].get('ratings.csv', {}).get('sha256', '?')[:12]}",
        "rule": RULE,
        "measures": [],
    }
    for label, crop in MEASURES.items():  # main disease first: the LD variant patches ingest.SEVERITY
        res["measures"].append(run_measure(label, crop, quick))
        print(label, res["measures"][-1]["verdict"], flush=True)
    res["seconds"] = time.time() - t0
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "theta_pressure_plan.json").write_text(json.dumps(tp._clean(res), indent=1, default=str))
    (OUT / "theta_pressure_plan.md").write_text(markdown(res))
    print(OUT / "theta_pressure_plan.md")


if __name__ == "__main__":
    main(sys.argv[1:])
