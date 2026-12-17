"""State in the design's groupings (D35's R10; work plan package 6.2), exploratory until decided.

    uv run python -m pipeline.fit.explore.state_design

D22 put the design's levels in the model by one rule (trial, site-year, year, site, program × year, harvest
event), and D30 gave corn's disease term a random slope by site. State is a level above site that the rule
left out. The statistics plan review (§4.2) found corn's intercept SE 1.58× too small by CR2 clustered by
state, and corn's leave-one-year-out validation fails C4 in the low class, where the intercept drives the
chance. Here corn's published model is refitted with state in its groupings, three ways:

- **A, a state intercept**: `state` added to `prepare.RANDOM_GROUPS` after site (scaled by the heterogeneity
  function like the others; dropped where it has under 5 levels or repeats an earlier partition);
- **B, A plus a state slope** on the disease term beside D30's site slope;
- **C, A with the state slope in place of the site slope.**

**The rule** (`STATE_RULE`, set 2026-12-17 before this script was first run): each variant is compared with
the published structure by `validate.compare_runs` (every fold refitted, the same held-out trials, C1–C5
for both). A variant passes if it *fixes* C3 or C4 (passes where the published model fails, failing nothing
it passes), or gains at least `response.moderator_bar(3)` (2.43) paired SE of held-out log density. Of
those that pass, A before B and C (fewer new components), then the larger gain. If one passes, state joins
`prepare.RANDOM_GROUPS` for every crop (D22's one rule; it drops out structurally where it has under 5
levels: alfalfa), and every published crop is refitted and republished. Reported beside it: the REML
criterion, state's SD, CR2 / model SE by state for each fixed term, and the leave-site-out score of the full
fit (`response.score_at_level`) against the published structure.

Not on the pipeline's path. Writes pipeline/build/corn/state_design.md and .json.
"""

from __future__ import annotations

import dataclasses
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit import corn, prepare, response
from pipeline.fit.report import md_table

OUT = ingest.BUILD / "corn"
TERM = "disease_diff"
STATE_RULE = (
    "a variant passes if, against the published structure on the same leave-one-year-out folds "
    "(`validate.compare_runs`), it fixes C3 or C4 without failing a criterion the published model passes, or "
    "gains at least 2.43 paired SE (`response.moderator_bar(3)`) of held-out log density; of those that pass, "
    "A before B and C, then the larger gain. A pass puts state in `prepare.RANDOM_GROUPS` for every crop. Set "
    "2026-12-17, before the script was first run (D35, R10)."
)
VARIANTS: dict[str, dict] = {
    "published": {"state": False, "slopes": (("site", TERM),)},
    "A: state intercept": {"state": True, "slopes": (("site", TERM),)},
    "B: state intercept, state and site slopes": {"state": True, "slopes": (("site", TERM), ("state", TERM))},
    "C: state intercept, state slope in place of site's": {"state": True, "slopes": (("state", TERM),)},
}


def _patch(v: dict) -> None:
    """This process's corn model with variant `v`: state in the groupings, the slopes in corn's Spec."""
    if v["state"]:
        g = list(prepare.RANDOM_GROUPS)
        g.insert(g.index("site") + 1, "state")
        prepare.RANDOM_GROUPS = tuple(g)
    orig = corn.spec

    def spec(*a, **k):
        return dataclasses.replace(orig(*a, **k), slopes=v["slopes"])

    corn.spec = spec


def run_variant(name: str) -> dict:
    from pipeline import validate
    from pipeline.fit.explore import robust

    t0 = time.time()
    _patch(VARIANTS[name])
    pub = corn.published_model(gradients=False)
    f = pub.fit
    V = f.marginal_cov()
    lab = pub.rows["state"].astype(str).to_numpy()
    rb = robust.cr2(f.X, f.y, V, lab)
    cr2 = {t: float(np.sqrt(rb.cov_cr2[i, i] / rb.cov_model[i, i])) for i, t in enumerate(f.fixed)}
    res = validate.run_crop("corn")
    return {
        "variant": name,
        "seconds": time.time() - t0,
        "reml": float(f.reml),
        "groups": list(f.group_var),
        "components": [
            {"component": r.component, "sd": float(r.sd), "boundary": bool(r.boundary)}
            for r in f.components.itertuples()
        ],
        "beta": {t: [float(f.beta[t]), float(np.sqrt(f.cov_beta.loc[t, t]))] for t in f.fixed},
        "cr2_by_state": cr2,
        "_fit": f,
        "_rows": pub.rows,
        "_res": res,
    }


def main(argv: list[str]) -> None:
    from pipeline import validate

    names = argv or list(VARIANTS)
    with ProcessPoolExecutor(max_workers=len(names)) as ex:
        runs = dict(zip(names, ex.map(run_variant, names), strict=True))
    base = runs["published"]
    out, rows = [], []
    for name, r in runs.items():
        row = {"variant": name, "reml": r["reml"], "d_reml": r["reml"] - base["reml"],
               "verdict": r["_res"]["judgement"]["verdict"], "failed": ", ".join(r["_res"]["judgement"]["failed"]),
               **{f"cr2/model {t}": v for t, v in r["cr2_by_state"].items()}}  # fmt: skip
        state_sd = [c["sd"] for c in r["components"] if c["component"].startswith("state")]
        row["state SDs"] = ", ".join(f"{s:.4f}" for s in state_sd) or "–"
        if name != "published":
            cmp = validate.compare_runs(base["_res"], r["_res"])
            lso = response.score_at_level(r["_fit"], base["_fit"], base["_rows"], "state")
            bar = response.moderator_bar(3)
            fixes = [c for c in cmp["fixes"] if c in ("C3", "C4")] and not cmp["adds"]
            passes = bool(fixes or (np.isfinite(cmp["gain_se"]) and cmp["gain"] >= bar * cmp["gain_se"]))
            row |= {"loyo_gain": cmp["gain"], "loyo_gain_se": cmp["gain_se"], "fixes": ", ".join(cmp["fixes"]),
                    "adds": ", ".join(cmp["adds"]), "leave_site_out_gain": lso["gain"],
                    "leave_site_out_se": lso["gain_se"], "passes": passes}  # fmt: skip
        rows.append(row)
        out.append(
            {k: v for k, v in r.items() if not k.startswith("_")} | {"judgement": r["_res"]["judgement"]}
        )
    t = pd.DataFrame(rows)
    passing = t[t.get("passes", pd.Series(False, index=t.index)).fillna(False).astype(bool)]
    chosen = None
    if not passing.empty:
        order = passing.assign(_a=~passing["variant"].str.startswith("A")).sort_values(["_a", "loyo_gain"],
                                                                                       ascending=[True, False])  # fmt: skip
        chosen = str(order["variant"].iloc[0])
    md = [
        "# Corn: state in the design's groupings (D35, R10)\n",
        "Generated by `pipeline/fit/explore/state_design.py` (its docstring). Rule: " + STATE_RULE + "\n",
        md_table(t, 3),
        f"\n**Verdict:** {'state joins the groupings: ' + chosen if chosen else 'no variant passes; state stays out'}.\n",
        "\nComponents (SD) per variant:\n",
    ]
    for r in out:
        md.append(
            f"- **{r['variant']}**: " + "; ".join(f"{c['component']} {c['sd']:.4f}" for c in r["components"])
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "state_design.md").write_text("\n".join(md) + "\n")
    (OUT / "state_design.json").write_text(json.dumps({"rule": STATE_RULE, "table": rows, "variants": out,
                                                       "chosen": chosen}, indent=1, default=str) + "\n")  # fmt: skip
    print("\n".join(md[:4]))


if __name__ == "__main__":
    main(sys.argv[1:])
