"""Random slopes on the disease term by trial, site or year for soybean white mold, exploratory: does the
yield response per point of disease the program prevents vary by environment (as corn's does, D30)?

    uv run python -m pipeline.fit.explore.soybean_slopes [variant ...]

The CR2 check (`explore/robust.py`, `build/soybean/robust.md`) leaned the same way as corn's: the
disease slope's SE 1.3× too small clustered by trial, 1.6× by year (df 4–11), the intercept fine; but every
soybean grouping's profile is flat (`build/soybean/profiles.md`: 25 trials, 10 sites, 8 years). Here the
published model (`soybean.published_model`: linear in the disease difference with its intercept, as fit.json
says; REML, `gradients=False`) is refitted with an independent random slope on the disease term per level of
a grouping (`soybean.spec` patched in-process to carry `slopes`), and each variant is scored as
`explore/corn_slopes.py` scores corn's:

- REML criterion against the published structure (same fixed effects), the boundary LRT p;
- the slope SD with its 95% profile interval (the other parameters re-optimised; 0 inside when Δ(0) ≤ 2.71);
- β ± SE; CR2 / model SE by trial, year and site on the variant's own V;
- the leave-trial-out log score against the published structure (paired SE; D17's moderator bar is a gain
  of ≥ 2 SE);
- each pressure class's field SD with the slope's part (mean over the class's rows of σ² x²);
- the leave-one-year-out validation (`validate.run_crop`, every rule frozen as published; soybean is judged
  in its none-or-trace class only).

Not on the pipeline's path. Writes pipeline/build/soybean/slopes.md and .json.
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
from pipeline.fit import meta, response, soybean
from pipeline.fit.explore import profiles, robust
from pipeline.fit.explore.corn_slopes import _jsonable, mixture_p
from pipeline.fit.report import md_table

OUT = ingest.BUILD / "soybean"
TERM = "disease_diff"
VARIANTS: dict[str, tuple[tuple[str, str], ...]] = {
    "published": (),
    "trial slope": (("trial", TERM),),
    "site slope": (("site", TERM),),
    "year slope": (("year", TERM),),
}
PROFILE_POINTS = 13


def _patch(slopes: tuple[tuple[str, str], ...]) -> None:
    """soybean.published_model (and so the validation, which calls it and `soybean.spec`) with `slopes`."""
    orig = getattr(soybean.spec, "__wrapped__", soybean.spec)

    def spec(*a, **k):
        return dataclasses.replace(orig(*a, **k), slopes=slopes)

    spec.__wrapped__ = orig
    soybean.spec = spec


def _problem(f: meta.MetaFit) -> meta._Problem:
    """The fit's REML problem with its slopes (as `profiles.problem`, which leaves slopes out)."""
    slopes = {g: (lab, f.X[:, f.fixed.index(col)]) for g, (lab, col) in f.slope_labels.items()}
    return meta._Problem(
        f.X, f.y, f.program_labels, [f.fixed.index(c) for c in f.random], f.group_labels, f.V0, "diagonal",
        True, f.method, het=f.het_b is not None, slopes=slopes,
    )  # fmt: skip


def slope_profile(f: meta.MetaFit) -> dict | None:
    """The profile REML criterion of the (one) slope SD on a grid, its 95% profile interval."""
    if not f.slope_var:
        return None
    (name,) = f.slope_var
    prob = _problem(f)
    theta_hat = np.asarray(f.theta, float)
    crit_hat = prob.reml(theta_hat)
    if abs(crit_hat - f.reml) > 1e-6:
        raise RuntimeError(f"rebuilt criterion {crit_hat} differs from the fit's {f.reml}")
    i = prob.k_T + list(prob.group_levels).index(name)
    est_sd = float(np.sqrt(f.slope_var[name]))
    hi = max(3 * est_sd, 0.6)  # in the response's units per unit of disease term
    grid = sorted(set(np.linspace(0.0, hi, PROFILE_POINTS).tolist()) | {est_sd})
    profiles._PROB = prob
    r = profiles._profile_one((i, [v / prob.scale for v in grid], theta_hat, crit_hat, 3, True))
    iv = profiles.profile_interval(np.array(r["value"]), np.array(r["delta"]), est_sd, True)
    return {
        "slope": name,
        "estimate": est_sd,
        "interval": [iv["lo"], iv["hi"]],
        "delta_at_0": iv["delta_at_0"],
        "zero_inside": iv["zero_inside"],
        "value": r["value"],
        "delta": r["delta"],
    }


def run_variant(name: str, loyo: bool = True) -> dict:
    t0 = time.time()
    from pipeline import validate

    _patch(VARIANTS[name])
    pub = soybean.published_model(gradients=False)
    f = pub.fit
    V = f.marginal_cov()
    cr2 = {}
    for cl, lab in robust._clusters(pub.rows).items():
        rb = robust.cr2(f.X, f.y, V, lab)
        cr2[cl] = {
            t: float(np.sqrt(rb.cov_cr2[i, i] / rb.cov_model[i, i])) for i, t in enumerate(f.fixed)
        } | {f"{t}_df": float(rb.df(np.eye(len(f.fixed))[i])) for i, t in enumerate(f.fixed)}
    lo = response.loto(f)
    rows = pub.rows
    sev_env = rows.groupby(list(pub.spec.by))["severity_check"].transform("mean").to_numpy(float)
    code = pub.classes.code(sev_env)
    x = f.X[:, f.fixed.index(TERM)]
    slope_part = sum(f.slope_var.values()) * x**2 if f.slope_var else np.zeros(len(x))
    classes = []
    for j, lab in enumerate(pub.classes.labels):
        sel = code == j
        sev = np.asarray(pub.classes.severities[j], float)
        base = float(np.sqrt(np.mean(f.field_sd_at(sev) ** 2))) if len(sev) else np.nan
        classes.append(
            {
                "class": lab,
                "rows": int(sel.sum()),
                "trials": int(rows.loc[sel, "trial_id"].nunique()),
                "field_sd": base,
                "slope_sd": float(np.sqrt(slope_part[sel].mean())) if sel.any() else np.nan,
                "total_sd": float(np.sqrt(base**2 + slope_part[sel].mean())) if sel.any() else np.nan,
            }
        )
    out = {
        "variant": name,
        "slopes": [list(s) for s in VARIANTS[name]],
        "n": int(f.n),
        "trials": int(rows["trial_id"].nunique()),
        "reml": float(f.reml),
        "beta": {t: float(f.beta[t]) for t in f.fixed},
        "se": {t: float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed},
        "components": [
            {"component": r.component, "sd": float(r.sd), "boundary": bool(r.boundary)}
            for r in f.components.itertuples()
        ],
        "het_b": f.het_b,
        "profile": slope_profile(f),
        "cr2": cr2,
        "classes": classes,
        "loto": {"log_score": lo.log_score, "z2_mean": lo.z2_mean},
        "_loto_trials": lo.per_trial[["trial", "log_score"]].to_dict("list"),
    }
    if loyo:
        res = validate.run_crop("soybean")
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


def check_published(base: dict) -> dict:
    """The published structure's REML fit against fit.json's (coefficients and criterion)."""
    fj = json.loads((OUT / "fit.json").read_text())["model"]
    d_beta = max(abs(base["beta"][t] - fj["beta"][t]) for t in fj["beta"])
    return {"fit_json_reml": fj["reml"], "reml": base["reml"], "max_abs_beta_diff": d_beta}


def markdown(results: list[dict], check: dict) -> str:
    base = next(r for r in results if r["variant"] == "published")
    bt = pd.DataFrame(base["_loto_trials"]).set_index("trial")["log_score"]
    lines = [
        "# Soybean white mold: random slopes on the disease term by environment (exploratory)",
        "",
        "REML fits of the published form (`soybean.published_model`: benefit = b0 + b1 · (1 − θ) · DIX / 100, "
        "intercept kept, `gradients=False`) with an independent random slope on the disease term per level of "
        "a grouping. Module docstring: `pipeline/fit/explore/soybean_slopes.py`.",
        "",
        f"Rows {base['n']}, trials {base['trials']}. Check: the published structure's REML criterion "
        f"{check['reml']:.4f} (fit.json {check['fit_json_reml']:.4f}), max |Δβ| against fit.json "
        f"{check['max_abs_beta_diff']:.1e}.",
        "",
        "## Fit",
        "",
        "Δ: −2 log RL change (negative is better). LOTO: summed leave-trial-out log score minus the "
        "published structure's, ± its paired SE (√n · SD of the per-trial differences). D17's moderator bar: "
        "a gain ≥ 2 SE.",
        "",
    ]
    rows = []
    for r in results:
        k = len(r["slopes"])
        d = base["reml"] - r["reml"]
        lt = pd.DataFrame(r["_loto_trials"]).set_index("trial")["log_score"]
        both = pd.concat([lt, bt], axis=1, keys=["v", "b"]).dropna()
        diff = both["v"] - both["b"]
        pr = r["profile"]
        rows.append(
            {
                "variant": r["variant"],
                "−2 log RL": f"{r['reml']:.2f}",
                "Δ": f"{-d:+.2f}" if k else "",
                "p (boundary LRT)": f"{mixture_p(d, k):.2g}" if k else "",
                "slope SD [95% profile]": (
                    f"{pr['estimate']:.3f} [{pr['interval'][0]:.3f}, "
                    + (f"{pr['interval'][1]:.3f}]" if pr["interval"][1] is not None else "open]")
                    if pr
                    else ""
                ),
                "Δ at SD 0": f"{pr['delta_at_0']:.2f}" if pr else "",
                "intercept": f"{r['beta']['intercept']:.4f} ± {r['se']['intercept']:.4f}",
                "disease slope": f"{r['beta'][TERM]:.3f} ± {r['se'][TERM]:.3f}",
                "LOTO vs published": f"{diff.sum():+.2f} ± {np.sqrt(len(diff)) * diff.std(ddof=1):.2f}"
                if k
                else "",
                "LOTO z² mean": f"{r['loto']['z2_mean']:.2f}",
            }
        )
    lines += [md_table(pd.DataFrame(rows)), ""]
    lines += ["Variance components (SD; * at the boundary):", ""]
    comp = pd.DataFrame(
        {
            r["variant"]: {
                c["component"]: f"{c['sd']:.4f}" + ("*" if c["boundary"] else "") for c in r["components"]
            }
            for r in results
        }
    ).fillna("")
    lines += [md_table(comp.reset_index().rename(columns={"index": "component"})), ""]
    lines += ["## CR2 / model SE (Satterthwaite df), on each variant's own V", ""]
    rows = []
    for r in results:
        for t in r["beta"]:
            rows.append(
                {
                    "variant": r["variant"],
                    "term": t,
                    **{cl: f"{r['cr2'][cl][t]:.2f} ({r['cr2'][cl][f'{t}_df']:.1f})" for cl in r["cr2"]},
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
                    "rows / trials": f"{c['rows']} / {c['trials']}",
                    "groupings + residual": f"{100 * c['field_sd']:.2f}",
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
                }
            )
        lines += [md_table(pd.DataFrame(rows)), ""]
    lines += [
        "Caveats: REML only (the published numbers are the posterior's); one slope at a time, independent of "
        "the intercepts and not scaled by the heterogeneity's severity function; the profile re-optimises "
        "the other parameters from the neighbouring grid point (no polish), so a point may sit slightly "
        "above the true profile; leave-trial-out scores condition on a held-out trial's year- and site-mates.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    names = argv or list(VARIANTS)
    if "published" not in names:
        names = ["published", *names]
    with ProcessPoolExecutor(max_workers=len(names)) as ex:
        results = list(ex.map(run_variant, names))
    results.sort(key=lambda r: list(VARIANTS).index(r["variant"]))
    check = check_published(next(r for r in results if r["variant"] == "published"))
    if check["max_abs_beta_diff"] > 1e-6:
        print("WARNING: the published structure does not reproduce fit.json's coefficients", check)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "slopes.json").write_text(
        json.dumps(_jsonable({"check": check, "variants": results}), indent=1, default=str)
    )
    (OUT / "slopes.md").write_text(markdown(results, check))
    for r in results:
        print(r["variant"], f"{r['seconds']:.0f} s", r.get("loyo", {}).get("verdict"))
    print(OUT / "slopes.md")


if __name__ == "__main__":
    main(sys.argv[1:])
