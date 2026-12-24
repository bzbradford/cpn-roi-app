"""How far corn's answer depends on the damage scale's fixed constant k (plan 12, item 14), exploratory.

    CPN_FIT_WORKERS=6 OMP_NUM_THREADS=1 uv run python -m pipeline.fit.explore.corn_damage_k

Corn's disease term is k · [log(1 + S/k) − log(1 + θS/k)] / 100 with k = 10, chosen by an ML profile and then
held fixed, so nothing served says what another k would give. Here the published structure (`corn.spec`: the
program deviations, the design's groupings, the site and year slopes, the inoculation term, the severity
function) is refitted with k = 5, 10, 20, 50 and with the linear form, the limit as k grows, and each fit is
served: its REML coefficients, covariance and field SD put in params/corn.json's place (`as_params`) and run
through `cpn_roi.service`, so programs are priced and counted as the app counts them.

- **ML −2 log L** is comparable between the forms: the same rows, the same number of fixed effects, k the only
  difference. As a profile over k (`GRID`), values within 3.84 of the lowest are k's 95% range.
- **The REML criterion** is not, as printed: it holds log|XᵀV⁻¹X|, which changes with the disease column's
  scale. `reml_scaled` takes log|XᵀX| off, which removes the scale but not the column's shape: a guide only.
- **The leave-trial-out log score** is comparable (paired by trial, against k = 10).
- Calibration by pressure class (`response.calibration`) and the realism rule's shape check on what is served.

The published numbers are a posterior's, these are REML's. The table gives both at k = 10, and `anchored`
moves the published net of each program by its REML difference from k = 10. The coefficients' gradient in θ
and what the other programs' θ adds to the covariance are left out (they reach the net only through SE²/2).

Not on the pipeline's path: nothing is published from it. Writes pipeline/build/corn/damage_k.md and .json.
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from scipy import optimize

from cpn_roi import service
from cpn_roi.params import CropParams, FieldSd, Transform, load_params
from cpn_roi.products import load_products
from pipeline import ingest
from pipeline.fit import checks, corn, pool, prepare, response
from pipeline.fit import published as pm
from pipeline.fit.meta import MetaFit, _Problem
from pipeline.fit.report import md_table

OUT = ingest.BUILD / "corn"
TERM = "disease_diff"
KS: tuple[float, ...] = (5.0, 10.0, 20.0, 50.0, np.inf)  # served; inf: the linear form
GRID: tuple[float, ...] = (2.5, 5.0, 7.0, 10.0, 14.0, 20.0, 30.0, 50.0, 100.0, np.inf)  # the ML profile
PUBLISHED_K = 10.0
CHI2_95 = 3.841
CLASSES = ("moderate", "high")
NEAR = 3.0  # $/acre either side of 0: "about break even" in the review


def form(k: float) -> response.Form:
    return response.averted_form(k) if np.isfinite(k) else response.linear_form()


def label(k: float) -> str:
    return "linear" if not np.isfinite(k) else f"k = {k:g}" + (" (published)" if k == PUBLISHED_K else "")


def fit_rows() -> tuple[pd.DataFrame, list[str]]:
    """The published fit's rows at the API's covariates, and its nuisance terms."""
    fj = json.loads((OUT / "fit.json").read_text())
    nuisance = fj["model"]["form"].get("nuisance", [])
    rows = corn.fit_rows().reset_index(drop=True)
    spec = corn.spec(form(PUBLISHED_K), nuisance)
    theta = {k: t.table["theta"].dropna() for k, t in spec.thetas(rows).items()}
    return spec.covariates(rows, theta), nuisance


def optimise(prob: _Problem, full: bool = True) -> tuple[np.ndarray, float]:
    """`meta.fit_meta`'s search; without `full`, two tighter quasi-Newton starts and no polish
    (for columns scaled to one size; it finds the polished optimum on these data)."""
    best, seen = None, []
    opt = {} if full else {"ftol": 1e-11, "gtol": 1e-6}
    for scale in (1.0, 0.1, 3.0, 0.01) if full else (0.25, 0.1):
        r = optimize.minimize(
            prob.reml, prob.theta0 * scale, method="L-BFGS-B", bounds=prob.bounds, options=opt
        )
        best = r if best is None or r.fun < best.fun - 1e-9 else best
        if any(abs(r.fun - f) < 1e-4 for f in seen):
            break
        seen.append(r.fun)
    if full:
        opts = {"xatol": 1e-6, "fatol": 1e-7, "maxiter": 8000, "maxfev": 8000}
        p = optimize.minimize(prob.reml, best.x, method="Nelder-Mead", bounds=prob.bounds, options=opts)
        best = p if p.fun <= best.fun else best
    th = prob.canonical(best.x)
    return th, float(prob.reml(th))


def ml_criterion(rows: pd.DataFrame, nuisance: list[str], k: float) -> float:
    """−2 log L of the published structure with constant k (inf: the linear form)."""
    spec = corn.spec(form(k), nuisance)
    X = spec.design(rows)
    X[TERM] /= np.sqrt(np.mean(X[TERM] ** 2))  # one size for every SD searched; −2 log L is the same
    labels = prepare.random_groups(rows, drop=False)
    prob = _Problem(
        X.to_numpy(float), rows["yield_benefit"].to_numpy(float), rows["published"].to_numpy(str),
        [list(X.columns).index(c) for c in spec.random], prepare.random_groups(rows),
        prepare.benefit_sampling_cov(rows, variance="moderated"), "diagonal", True, "ML",
        slopes={pm.slope_name(g, c): (labels[g], X[c].to_numpy(float)) for g, c in spec.slopes},
    )  # fmt: skip
    return optimise(prob, full=False)[1]


def as_params(f: MetaFit, k: float, base: CropParams) -> CropParams:
    """`base` (params/corn.json) with the REML fit in its place: the coefficients and their covariance, the
    field SD's function and the slopes' variance; θ and its SE, the classes, parts and inputs as published."""
    terms = [t.name for t in base.form.terms]
    new_terms = []
    for t in base.form.terms:
        if t.name == TERM:
            tr = Transform(kind="log", k=k) if np.isfinite(k) else None
            t = t.model_copy(update={"transform": tr, "field_variance": pm.slope_variance(f)[TERM]})
        new_terms.append(t)
    programs = [
        p.model_copy(
            update={
                "coefficients": {t: float(f.coefficients.loc[p.name, t]) for t in terms},
                "covariance": f.coefficient_cov[p.name].loc[terms, terms].to_numpy().tolist(),
                "theta_gradient": {},
            }
        )
        for p in base.programs
    ]
    sd = FieldSd(
        input=base.field_sd.input,
        k=f.het_k,
        log_variance=[2 * np.log(f.field_sd) - 2 * f.het_b * f.het_zc, 2 * f.het_b, 0.0],
    )
    return base.model_copy(
        update={
            "form": base.form.model_copy(update={"terms": new_terms}),
            "programs": programs,
            "field_sd": sd,
        }
    )


def serve(params: CropParams) -> dict[str, pd.DataFrame]:
    """Per class, every program's result at the default inputs, from the service's own calculation."""
    values = {k: v.default for k, v in params.inputs.items()}
    pr = service.pricing(catalog=load_products())
    out = {}
    for c in CLASSES:
        klass = params.pressure_class(c)
        at = {**values, params.severity_input: klass.representative_severity}
        res, _ = service._results(params, params.programs, {}, pr, at, service.DEFAULT_LEVEL, klass)
        out[c] = pd.DataFrame(
            {
                "program": [r.program for r in res],
                "net": [r.economics.net_benefit for r in res],
                "lo": [r.economics.net_benefit_low for r in res],
                "hi": [r.economics.net_benefit_high for r in res],
                "chance": [r.economics.breakeven_probability for r in res],
                "field_sd": [r.field_sd for r in res],
            }
        )
    return out


def summary(t: pd.DataFrame) -> dict:
    t = t.sort_values("net", ascending=False)
    b = t.iloc[0]
    return {
        "programs": len(t),
        "pay": int((t["net"] > 0).sum()),
        "best": b["program"],
        "best_net": float(b["net"]),
        "best_lo": float(b.get("lo", np.nan)),
        "best_hi": float(b.get("hi", np.nan)),
        "best_chance": float(b.get("chance", np.nan)),
        "median_net": float(t["net"].median()),
        "near": int((t["net"].abs() <= NEAR).sum()),
        "nets": dict(zip(t["program"], t["net"].astype(float), strict=True)),
    }


def _run(rows: pd.DataFrame, nuisance: list[str], job: tuple[float, str]) -> dict:
    k, method = job
    t0 = time.time()
    if method == "ML":
        crit = ml_criterion(rows, nuisance, k)
        return {"k": k, "method": method, "criterion": crit, "seconds": time.time() - t0}
    f = pm._fit(corn.spec(form(k), nuisance), rows)
    out = {"k": k, "method": method, "criterion": float(f.reml)}
    lo = response.loto(f)
    spec = corn.spec(form(k), nuisance)
    api_rows = rows.assign(inoculated=0.0)
    natural = rows["inoculated"].to_numpy(float) == 0
    cal = response.calibration(
        f, rows, spec.design(rows), corn.CLASS_CUTS, corn.CLASS_LABELS, scale=corn.SCALE,
        floor=response.crop_calibration_floor("corn"),
    )  # fmt: skip
    params = as_params(f, k, load_params("corn"))
    real = checks.params_realism(params)
    d = rows[natural].assign(pred=response.predict_rows(f, spec.design(api_rows), rows["published"])[natural])
    trial = d.groupby("trial_id").agg(
        sev=("severity_check", "mean"), obs=("yield_benefit", "mean"), pred=("pred", "mean")
    )
    code = response.class_codes(trial["sev"].to_numpy(), corn.CLASS_CUTS)
    return out | {
        "reml_scaled": float(f.reml - np.linalg.slogdet(f.X.T @ f.X)[1]),
        "beta": {t: float(f.beta[t]) for t in f.fixed},
        "se": {t: float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed},
        "components": dict(zip(f.components["component"], f.components["sd"].astype(float), strict=True)),
        "het_b": f.het_b,
        "loto": lo.per_trial.set_index("trial")["log_score"].to_dict(),
        "calibration": {"p": cal.p, "passed": cal.passed, "gaps": dict(zip(cal.classes["class"], cal.classes["gap"], strict=True))},
        "natural_trials": [
            {"trials": int((code == j).sum()), "observed": float(trial["obs"][code == j].mean()),
             "predicted": float(trial["pred"][code == j].mean())}
            for j in range(len(corn.CLASS_LABELS))
        ],
        "kink": float(real.table["kink"].max()),
        "shape_fails": len(real.gated),
        "served": {c: t.to_dict("records") for c, t in serve(params).items()},
        "seconds": time.time() - t0,
    }  # fmt: skip


def markdown(res: dict) -> str:
    ml, reml, pub = res["ml"], res["reml"], res["published"]
    low = min(m["criterion"] for m in ml)
    base = pd.Series(next(r for r in reml if r["k"] == PUBLISHED_K)["loto"])
    fits, pays, cal = [], [], []
    for r in reml:
        m = next(x for x in ml if x["k"] == r["k"])
        d = (pd.Series(r["loto"]) - base).dropna()
        fits.append(
            {
                "form": label(r["k"]),
                "ML −2 log L, above the lowest": f"{m['criterion'] - low:.1f}",
                "REML, as printed": f"{r['criterion']:.1f}",
                "REML less log|XᵀX|": f"{r['reml_scaled']:.1f}",
                "leave-trial-out vs k = 10": ""
                if r["k"] == PUBLISHED_K
                else f"{d.sum():+.1f} ± {np.sqrt(len(d)) * d.std(ddof=1):.1f}",
                "calibration p": f"{r['calibration']['p']:.2f}",
                "largest kink (limit 2)": f"{r['kink']:.2f}",
                "disease slope": f"{r['beta'][TERM]:.3f} ± {r['se'][TERM]:.3f}",
            }
        )
        row = {"form": label(r["k"])}
        for c in CLASSES:
            s, a = summary(pd.DataFrame(r["served"][c])), summary(anchored(res, r, c))
            row |= {
                f"{c}: pay": f"{s['pay']} ({a['pay']})",
                f"{c}: best": f"{s['best'].replace(' (foliar)', '')} {s['best_net']:+.2f} ({a['best_net']:+.2f})",
                f"{c}: median net": f"{s['median_net']:+.2f} ({a['median_net']:+.2f})",
            }
        row["moderate: within $3 of 0"] = f"{summary(pd.DataFrame(r['served']['moderate']))['near']}"
        pays.append(row)
        cal.append(
            {
                "form": label(r["k"]),
                **{
                    lab.split(" (")[0]: f"{100 * c['observed']:.1f} / {100 * c['predicted']:.1f}"
                    for lab, c in zip(corn.CLASS_LABELS, r["natural_trials"], strict=True)
                },
            }
        )
    pubrow = [
        {"class": c, **{k: v for k, v in summary(pd.DataFrame(pub[c])).items() if k != "nets"}}
        for c in CLASSES
    ]
    k10 = next(r for r in reml if r["k"] == PUBLISHED_K)
    gap = []
    for c in CLASSES:
        d = nets(k10["served"][c]) - nets(pub[c])
        gap.append(
            {"class": c, "mean": f"{d.mean():+.2f}", "from": f"{d.min():+.2f}", "to": f"{d.max():+.2f}"}
        )
    return "\n".join(
        [
            "# Corn: the damage scale's constant k (exploratory)",
            "",
            "Module docstring: `pipeline/fit/explore/corn_damage_k.py`. $/acre at the default inputs.",
            "",
            f"## Served now (params/corn.json {res['version']}, k = 10)",
            "",
            md_table(pd.DataFrame(pubrow)),
            "The REML fit at k = 10 less the published posterior, net per program:",
            "",
            md_table(pd.DataFrame(gap)),
            "## Fit",
            "",
            md_table(pd.DataFrame(fits)),
            "The ML profile (−2 log L above the lowest): "
            + ", ".join(f"{label(m['k'])} {m['criterion'] - low:.1f}" for m in ml)
            + f". Within {CHI2_95} is k's 95% range.",
            "",
            "## Programs expected to pay",
            "",
            "REML fits; in parentheses the published net moved by each program's REML difference from k = 10.",
            "",
            md_table(pd.DataFrame(pays)),
            "## Naturally infected trials: mean observed / predicted ln(1 + benefit), %",
            "",
            md_table(pd.DataFrame(cal)),
        ]
    )  # fmt: skip


def nets(records: list[dict]) -> pd.Series:
    return pd.DataFrame(records).set_index("program")["net"]


def anchored(res: dict, r: dict, c: str) -> pd.DataFrame:
    """The published nets moved by each program's REML difference from k = 10."""
    k10 = next(x for x in res["reml"] if x["k"] == PUBLISHED_K)
    n = nets(res["published"][c]) + nets(r["served"][c]) - nets(k10["served"][c])
    return n.rename("net").reset_index()


def main() -> None:
    t0 = time.time()
    rows, nuisance = fit_rows()
    jobs = [(k, "REML") for k in KS] + [(k, "ML") for k in GRID]
    done = pool.each(lambda j: _run(rows, nuisance, j), jobs)
    base = load_params("corn")
    res = {
        "version": base.version,
        "published": {c: t.to_dict("records") for c, t in serve(base).items()},
        "reml": [d for d in done if d["method"] == "REML"],
        "ml": [d for d in done if d["method"] == "ML"],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "damage_k.json").write_text(json.dumps(res, indent=1, default=float))
    (OUT / "damage_k.md").write_text(markdown(res))
    print(OUT / "damage_k.md", f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
