"""Random slopes on the disease term by trial, site or year, exploratory: does corn's response per point of
disease vary by environment beyond what the program slopes allow?

    uv run python -m pipeline.fit.explore.corn_slopes [variant ...]

The CR2 check (`explore/robust.py`, docs/plans/2-statistics-ideas.md) found corn's disease-slope SE
about 1.6× too small clustered by trial (2× by year and site), while the intercepts held. The model lets the
slope vary only by program (its variance at 0 by REML). Here the published model (`corn.published_model`,
REML, `gradients=False`) is refitted with an independent random slope on the disease term per level of a
grouping (`meta.fit_meta`'s `slopes`, `published.Spec.slopes`), and each variant is scored:

- REML criterion against the published structure (same fixed effects, so comparable), with the boundary
  likelihood-ratio p (a 50:50 mixture of χ²₀ and χ²₁ per added variance; approximate for two);
- β and its SE, the components;
- CR2 / model SE by trial, year and site on the variant's own V (does the gap close?);
- the leave-trial-out log score against the published structure (paired SE);
- each pressure class's field SD with the slope's part, mean over the class's rows of σ²_slope · x²;
- the leave-one-year-out validation (`validate.run_crop`, every rule frozen as published), C1–C5.

Not on the pipeline's path: nothing is published from it. Writes pipeline/build/corn/slopes.md and .json.
"""

from __future__ import annotations

import dataclasses
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy import stats

from pipeline import ingest
from pipeline.fit import corn, response
from pipeline.fit.explore import robust
from pipeline.fit.report import md_table

OUT = ingest.BUILD / "corn"
TERM = "disease_diff"
VARIANTS: dict[str, tuple[tuple[str, str], ...]] = {
    "published": (),  # the structure before D30 (the site slope is published since)
    "trial slope": (("trial", TERM),),
    "site slope": (("site", TERM),),
    "year slope": (("year", TERM),),
    "trial + site slopes": (("trial", TERM), ("site", TERM)),
    "site + year slopes": (("site", TERM), ("year", TERM)),  # plan 12, item 12 (2026-12-23)
}


def _patch(slopes: tuple[tuple[str, str], ...]) -> None:
    """corn.published_model (and so the validation) with `slopes` in its Spec."""
    orig = corn.spec.__wrapped__ if hasattr(corn.spec, "__wrapped__") else corn.spec

    def spec(*a, **k):
        return dataclasses.replace(orig(*a, **k), slopes=slopes)

    spec.__wrapped__ = orig
    corn.spec = spec


def mixture_p(delta: float, k: int) -> float:
    """Boundary LRT p for k added variances, each a 50:50 χ²₀:χ²₁ (k = 2: ¼ χ²₀ + ½ χ²₁ + ¼ χ²₂)."""
    if delta <= 0:
        return 1.0
    w = stats.binom.pmf(np.arange(k + 1), k, 0.5)
    return float(sum(w[j] * stats.chi2.sf(delta, j) for j in range(1, k + 1)))


def run_variant(name: str, loyo: bool = True) -> dict:
    t0 = time.time()
    from pipeline import validate  # after the patch is set up in this process

    _patch(VARIANTS[name])
    pub = corn.published_model(gradients=False)
    f = pub.fit
    V = f.marginal_cov()
    clusters = robust._clusters(pub.rows)
    cr2 = {}
    for cl, lab in clusters.items():
        rb = robust.cr2(f.X, f.y, V, lab)
        cr2[cl] = {
            t: float(np.sqrt(rb.cov_cr2[i, i] / rb.cov_model[i, i])) for i, t in enumerate(f.fixed)
        } | {f"{t}_df": float(rb.df(np.eye(len(f.fixed))[i])) for i, t in enumerate(f.fixed)}
    lo = response.loto(f)
    # field SD by class with the slope's part
    rows = pub.rows
    sev_env = rows.groupby(list(pub.spec.by))["severity_check"].transform("mean").to_numpy(float)
    code = pub.classes.code(sev_env)
    x = f.X[:, f.fixed.index(TERM)]
    slope_part = sum(f.slope_var.values()) * x**2 if f.slope_var else np.zeros(len(x))
    classes = []
    for j, lab in enumerate(pub.classes.labels):
        sel = code == j
        sev = np.asarray(pub.classes.severities[j], float)  # the class's environments (RMS over them)
        base = float(np.sqrt(np.mean(f.field_sd_at(sev) ** 2))) if len(sev) else np.nan
        classes.append(
            {
                "class": lab,
                "rows": int(sel.sum()),
                "field_sd": base,
                "slope_sd": float(np.sqrt(slope_part[sel].mean())) if sel.any() else np.nan,
                "total_sd": float(np.sqrt(base**2 + slope_part[sel].mean())) if sel.any() else np.nan,
            }
        )
    out = {
        "variant": name,
        "slopes": [list(s) for s in VARIANTS[name]],
        "reml": float(f.reml),
        "beta": {t: float(f.beta[t]) for t in f.fixed},
        "se": {t: float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed},
        "components": [
            {"component": r.component, "sd": float(r.sd), "boundary": bool(r.boundary)}
            for r in f.components.itertuples()
        ],
        "het_b": f.het_b,
        "cr2": cr2,
        "classes": classes,
        "loto": {"log_score": lo.log_score, "z2_mean": lo.z2_mean},
        "_loto_trials": lo.per_trial[["trial", "log_score"]].to_dict("list"),
    }
    if loyo:
        res = validate.run_crop("corn")
        j = res["judgement"]
        out["loyo"] = {
            "verdict": j["verdict"],
            "failed": j["failed"],
            "criteria": {k: v for k, v in j.items() if k.startswith("C")},
            "spread_all": res["spread_all"][0],
            "brier_all": res["brier_all"][0],
            "chance_by_class": res["chance_by_class"],
            "reliability": res["reliability"],
            "year_test": res["year_test"],
        }
    out["seconds"] = time.time() - t0
    return out


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, list | tuple):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, pd.DataFrame):
        return _jsonable(o.to_dict("records"))
    return o


def markdown(results: list[dict]) -> str:
    base = next(r for r in results if r["variant"] == "published")
    bt = pd.DataFrame(base["_loto_trials"]).set_index("trial")["log_score"]
    lines = [
        "# Corn: random slopes on the disease term by environment (exploratory)",
        "",
        "REML fits of the published form (`corn.published_model`, `gradients=False`) with an independent random",
        "slope on the disease term per level of a grouping. Module docstring: `pipeline/fit/explore/corn_slopes.py`.",
        "",
        "## Fit",
        "",
    ]
    rows = []
    for r in results:
        k = len(r["slopes"])
        d = base["reml"] - r["reml"]
        lt = pd.DataFrame(r["_loto_trials"]).set_index("trial")["log_score"]
        both = pd.concat([lt, bt], axis=1, keys=["v", "b"]).dropna()
        diff = both["v"] - both["b"]
        slope_sds = ", ".join(
            f"{c['component'].split(' (')[0]} {c['sd']:.3f}"
            for c in r["components"]
            if "slope on" in c["component"]
        )
        rows.append(
            {
                "variant": r["variant"],
                "−2 log RL": f"{r['reml']:.1f}",
                "Δ vs published": f"{-d:+.1f}" if k else "",
                "p (boundary LRT)": f"{mixture_p(d, k):.2g}" if k else "",
                "slope SD": slope_sds,
                "intercept": f"{r['beta']['intercept']:.4f} ± {r['se']['intercept']:.4f}",
                "disease slope": f"{r['beta'][TERM]:.3f} ± {r['se'][TERM]:.3f}",
                "LOTO vs published": f"{diff.sum():+.1f} ± {np.sqrt(len(diff)) * diff.std(ddof=1):.1f}"
                if k
                else "",
                "LOTO z² mean": f"{r['loto']['z2_mean']:.2f}",
            }
        )
    lines += [md_table(pd.DataFrame(rows)), ""]
    lines += ["## CR2 / model SE (Satterthwaite df), on each variant's own V", ""]
    rows = []
    for r in results:
        for t in r["beta"]:
            rows.append(
                {
                    "variant": r["variant"],
                    "term": t,
                    **{cl: f"{r['cr2'][cl][t]:.2f} ({r['cr2'][cl][f'{t}_df']:.0f})" for cl in r["cr2"]},
                }
            )
    lines += [md_table(pd.DataFrame(rows)), ""]
    lines += ["## Field SD by pressure class (points of benefit; the slope's part over the class's rows)", ""]
    rows = []
    for r in results:
        for c in r["classes"]:
            rows.append(
                {
                    "variant": r["variant"],
                    "class": c["class"],
                    "intercepts + residual": f"{100 * c['field_sd']:.2f}",
                    "slope": f"{100 * c['slope_sd']:.2f}",
                    "total": f"{100 * c['total_sd']:.2f}",
                }
            )
    lines += [md_table(pd.DataFrame(rows)), ""]
    if all("loyo" in r for r in results):
        lines += ["## Leave-one-year-out validation (every rule frozen as published)", ""]
        rows = []
        for r in results:
            lo = r["loyo"]
            ch = pd.DataFrame(lo["chance_by_class"])
            ch = ch[ch["class"] != "all"]
            rel = pd.DataFrame(lo["reliability"])
            rel = rel[rel["judged"]]
            rows.append(
                {
                    "variant": r["variant"],
                    "verdict": lo["verdict"] + (f" ({', '.join(lo['failed'])})" if lo["failed"] else ""),
                    "cover 95 / 80": f"{lo['spread_all']['cover95']:.3f} / {lo['spread_all']['cover80']:.3f}",
                    "Brier skill": f"{lo['brier_all']['skill']:.4f}",
                    "chance gap by class": ", ".join(f"{g:+.2f}" for g in ch["gap"]),
                    "year test p": f"{lo['year_test']['p']:.2f}",
                    "bins missed": ", ".join(rel.loc[rel["misses"], "bin"]) or "none",
                    "largest bin gap": f"{rel.loc[rel['gap'].abs().idxmax(), 'gap']:+.2f}"
                    if len(rel)
                    else "",
                }
            )
        lines += [md_table(pd.DataFrame(rows)), ""]
        lines += ["Reliability bins (predicted chance vs share paid), per variant:", ""]
        for r in results:
            rel = pd.DataFrame(r["loyo"]["reliability"])[
                ["bin", "rows", "trials", "predicted", "observed", "gap", "se", "misses"]
            ]
            lines += [f"**{r['variant']}**", "", md_table(rel.round(3)), ""]
    lines += [
        "Caveats: REML only (the published numbers are the posterior's); the slopes are independent of the",
        "intercepts and not scaled by the heterogeneity's severity function; the API cannot yet carry a slope's",
        "variance (σ² · x² depends on the program's θ), so nothing here is publishable as it stands.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    names = argv or list(VARIANTS)
    with ProcessPoolExecutor(max_workers=len(names)) as ex:
        results = list(ex.map(run_variant, names))
    results.sort(key=lambda r: list(VARIANTS).index(r["variant"]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "slopes.json").write_text(json.dumps(_jsonable(results), indent=1, default=str))
    (OUT / "slopes.md").write_text(markdown(results))
    for r in results:
        print(r["variant"], f"{r['seconds']:.0f} s", r.get("loyo", {}).get("verdict"))
    print(OUT / "slopes.md")


if __name__ == "__main__":
    main(sys.argv[1:])
