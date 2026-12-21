"""Alfalfa's random structure and response form, exploratory: which groupings and which form should its
yield model have, judged by what the app shows (the class predictions, their intervals, the field SD) and
not by REML alone?

    uv run python -m pipeline.fit.explore.alfalfa_structure [--no-loyo] [--bayes]

Two findings made the published structure (trial + site-year + year + program × year, D22) look fragile:
adjusting two rows to block-adjusted means flipped REML's variance split from site-year + year to trial,
moving every program's class prediction 1.3–3.2 points (`build/alfalfa/adjusted_means.md`); and only the
program intercept SD has a profile that excludes 0 (`build/alfalfa/profiles.md`).

The published model (`alfalfa.published_model`: θ, the API's covariate, the four fixed columns, program
deviations on the intercept and defoliation) is refitted by REML under each structure in `STRUCTURES`, with
and without the heterogeneity's severity slope (`het`). **Forms (2026-12-16, Q9):** the linear form under
every structure; the smooth severity level beside it (`CURVE`: b_s · (1 − exp(−S/k)) added, S the non-treated
defoliation, k fixed, common to every program) under `CURVE_STRUCTURES`, by patching `alfalfa.spec` (its
`design` gains the column; `alfalfa.published_model` and `validate.setup` read the patched spec). The groupings are swapped in-process by patching
`prepare.random_groups` (with `drop=False` it still labels every candidate, as `published._fit` and
`validate.predict_heldout` need) and `published.fit_meta` (for `het=False`); no module is edited. For each:

- REML criterion (the fixed part is the same, so comparable; with the variance parameters counted, an AIC
  on the REML criterion), the components, β ± SE, the field SD by pressure class (RMS over the class's
  environments' severities, as fit.json's `field_sd_rms`);
- per published program and class: the expected benefit ± SE (θ gradients included) and the chance to break
  even at the app's defaults (`published.class_economics`, REML's normal tail);
- the leave-trial-out log score (`response.loto`, labelled by trial whatever the groupings), paired against
  the published structure;
- **stability**: (a) the two block-adjusted rows swapped in (`explore.adjusted_means`), and (b) a jackknife,
  each trial left out in turn (its θ rows too). Both are evaluated at the full fit's class severities, so
  only the model moves. Reported as the change in the class predictions (points of benefit, and in SE) and
  in the field SD by class;
- (c) the strip studies (`STRIP_STUDIES`: one plot per program per variety, so no MSE; V₀ gives them the
  pooled CV) left out together, the change reported as in (a), with the calibration without them;
- the leave-one-year-out validation (`validate.run_crop`, every rule frozen as published), unless `--no-loyo`;
- with `--bayes` (needs `uv run --group bayes`): the Bayesian model (`bayes.sample`, the published priors)
  on the published structure and on each of `BAYES_ALT`, each on the arithmetic and the adjusted rows: does the
  posterior inherit REML's fragility?

Writes pipeline/build/alfalfa/structure.md and .json. Not on the pipeline's path: nothing is published.
"""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit import alfalfa, prepare, response
from pipeline.fit import meta as meta_mod
from pipeline.fit import published as pm
from pipeline.fit.report import md_table

OUT = ingest.BUILD / "alfalfa"
PUBLISHED = ("trial", "site_year", "year", "program_year")  # D22's: "published" here means until D32
STRUCTURES: dict[str, tuple[str, ...]] = {
    "published": PUBLISHED,
    "trial + year + program_year": ("trial", "year", "program_year"),
    "trial + year": ("trial", "year"),
    "site_year": ("site_year",),
    "trial": ("trial",),
    "trial + trial_cut": ("trial", "trial_cut"),
    "year + trial + trial_cut": ("year", "trial", "trial_cut"),
    "published + trial_cut": (*PUBLISHED, "trial_cut"),
    "trial + trial_cut_interval": ("trial", "trial_cut_interval"),
    # the harvest event (a trial's 30- and 40-day cuttings are different harvests; the classes' environment):
    # added 2026-12-16 after the results above
    "published + trial_cut_interval": (*PUBLISHED, "trial_cut_interval"),
}
D32 = "published + trial_cut_interval"  # the structure published since D32 (its `harvest` grouping)
# the alternatives the Bayesian check samples beside the published structure, chosen after the REML results
# (trial × cut on 2026-12-14, the harvest event on 2026-12-16)
BAYES_ALT = ("published + trial_cut", "published + trial_cut_interval")
# Q9's admissible curve: a severity level 1 − exp(−S/k) beside the defoliation term. k = 10: the ML profile's
# best realistic constant on `alfalfa.LEVEL_KS` under the trial × cut structures on the 2026-12-16 data (it
# was 20, the grid's edge, on the earlier data; under the published structure no k on the grid is realistic
# now). Chosen after seeing the form study's results.
CURVE = ("exp", 10.0)
FORMS = ("linear", f"curve 1 − exp(−S/{CURVE[1]:g})")
CURVE_STRUCTURES = (
    "published",
    "published + trial_cut",
    "year + trial + trial_cut",
    "trial + trial_cut",
    "published + trial_cut_interval",
)
# one plot per program per variety: no MSE (V₀ gives them the pooled CV)
STRIP_STUDIES = alfalfa.STRIP_STUDIES
_ORIG_GROUPS = prepare.random_groups


def _labels_all(df: pd.DataFrame, program: str = "published") -> dict[str, np.ndarray]:
    out = _ORIG_GROUPS(df, program, drop=False)
    d = df.reset_index(drop=True)
    out["trial_cut"] = (d["trial_id"].astype(str) + "|" + d["harvest"].astype(str)).to_numpy()
    # the pressure classes' environment (`alfalfa.ENVIRONMENT`): a 30- and a 40-day cutting are separate harvests
    # (a missing interval is a label of its own: NaN.astype(str) is missing under pandas 3, and each missing
    # label became a level of its own in the fits before 2026-12-16's correction)
    interval = d["cutting_interval_days"].map(lambda x: "unlabelled" if pd.isna(x) else f"{float(x):g}")
    out["trial_cut_interval"] = (out["trial_cut"] + "|" + interval).to_numpy()
    return out


@contextlib.contextmanager
def structure(groupings: tuple[str, ...], het: bool = True):
    """`prepare.random_groups` gives `groupings` (and every candidate with `drop=False`); `published`'s
    fits take `het`."""
    orig_fm = pm.fit_meta

    def random_groups(df, program="published", drop=True):
        lab = _labels_all(df, program)
        return lab if not drop else {g: lab[g] for g in groupings}

    prepare.random_groups = random_groups
    pm.fit_meta = functools.partial(meta_mod.fit_meta, het=het)
    try:
        yield
    finally:
        prepare.random_groups = _ORIG_GROUPS
        pm.fit_meta = orig_fm


@contextlib.contextmanager
def form(name: str):
    """`alfalfa.spec` with the form `name` (`FORMS`): the curve adds `severity_level` to the design and the
    published terms (common to every program: programs deviate on the intercept and defoliation)."""
    if name == FORMS[0]:
        yield
        return
    shape, k = CURVE
    orig = alfalfa.spec

    def design(r: pd.DataFrame) -> pd.DataFrame:
        X = alfalfa.design_matrix(r)
        X.insert(3, "severity_level", response.transform(r["severity_check"].to_numpy(float), shape, k))
        return X

    def spec() -> pm.Spec:
        s = orig()
        return dataclasses.replace(s, design=design, terms=[*s.terms, "severity_level"])

    alfalfa.spec = spec
    try:
        yield
    finally:
        alfalfa.spec = orig


def app_economics() -> tuple[dict[str, float], float, list[str]]:
    p = json.loads((ingest.BUILD.parents[1] / "params" / "alfalfa.json").read_text())
    inp = p["inputs"]
    appl = float(inp["application_cost"]["default"])
    from cpn_roi.products import default_costs

    product = default_costs(p["programs"])  # the catalog's default prices (D41)
    costs = {
        q["name"]: product[q["name"]] + appl * int(q["applications"])  # type: ignore[operator]
        for q in p["programs"]
        if product[q["name"]] is not None
    }
    return (
        costs,
        float(inp["yield"]["default"]) * float(inp["price"]["default"]),
        [q["name"] for q in p["programs"]],
    )


# ── one structure ──


def _summary(pub: pm.Published, costs: dict[str, float], revenue: float, programs: list[str]) -> dict:
    f = pub.fit
    pr = pm.class_predictions(pub, [p for p in programs if p in f.programs])
    ec = pm.class_economics(pr, costs, revenue)
    fsd = pr.groupby("class", sort=False)["field_sd"].first()
    cal = response.calibration(
        f,
        pub.rows,
        pub.spec.design(pub.rows),
        alfalfa.CLASS_CUTS,
        alfalfa.CLASS_LABELS,
        by=alfalfa.ENVIRONMENT,
    )
    return {
        "reml": float(f.reml),
        "calibration": {
            "p": cal.p,
            "passed": cal.passed,
            "gaps": cal.classes[["class", "environments", "gap", "se"]].to_dict("records"),
        },
        "k_var": len(f.components) + (f.het_b is not None),
        "components": {r.component: float(r.sd) for r in f.components.itertuples()},
        "het_b": f.het_b,
        "beta": {t: float(f.beta[t]) for t in f.fixed},
        "se": {t: float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed},
        "field_sd": {c: float(v) for c, v in fsd.items()},
        "field_sd_zero": float(f.field_sd_zero),
        "classes": pr[["program", "class", "benefit", "se"]]
        .merge(ec[["program", "class", "net", "p_breakeven"]], on=["program", "class"], how="left")
        .to_dict("records"),
    }


def _moves(base: pd.DataFrame, other: pd.DataFrame) -> pd.DataFrame:
    m = base.merge(other, on=["program", "class"], suffixes=("", "_2"))
    m["change"] = (m["benefit_2"] - m["benefit"]) * 100
    m["change_se"] = (m["benefit_2"] - m["benefit"]) / m["se"]
    return m


def run_structure(args: tuple) -> dict:
    fname, name, het, rows, th, rows_adj, th_adj, loyo = args
    t0 = time.time()
    costs, revenue, programs = app_economics()
    with structure(STRUCTURES[name], het), form(fname):
        pub = alfalfa.published_model(rows, th, gradients=True)
        out = {"form": fname, "structure": name, "groupings": list(STRUCTURES[name]), "het": het}
        out |= _summary(pub, costs, revenue, programs)
        lo = response.loto(pub.fit, trial=pub.rows["trial_id"].to_numpy())
        out["loto"] = {"log_score": lo.log_score, "z2_mean": lo.z2_mean}
        out["_loto_trials"] = lo.per_trial[["trial", "log_score"]].to_dict("list")
        base = pd.DataFrame(out["classes"])[["program", "class", "benefit", "se"]]

        # (a) the two adjusted rows
        adj = alfalfa.published_model(rows_adj, th_adj, gradients=True)
        adj.classes = pub.classes  # the full fit's class severities: only the model moves
        sa = _summary(adj, costs, revenue, programs)
        mv = _moves(base, pd.DataFrame(sa["classes"])[["program", "class", "benefit", "se"]])
        out["adjusted"] = {
            "reml": sa["reml"],
            "components": sa["components"],
            "beta": sa["beta"],
            "field_sd": sa["field_sd"],
            "max_abs_change": float(mv["change"].abs().max()),
            "mean_change": float(mv["change"].mean()),
            "max_abs_change_se": float(mv["change_se"].abs().max()),
            "field_sd_change": {c: sa["field_sd"][c] - out["field_sd"][c] for c in out["field_sd"]},
            "moves": mv[["program", "class", "change", "change_se"]].to_dict("records"),
        }

        # (c) the strip studies left out
        keep = ~rows["trial_id"].isin(STRIP_STUDIES)
        ss = alfalfa.published_model(
            rows[keep].reset_index(drop=True),
            th[~th["trial_id"].isin(STRIP_STUDIES)].reset_index(drop=True),
            gradients=True,
        )
        cal_ss = _summary(ss, costs, revenue, programs)["calibration"]
        ss.classes = pub.classes
        sss = _summary(ss, costs, revenue, programs)
        mv = _moves(base, pd.DataFrame(sss["classes"])[["program", "class", "benefit", "se"]])
        out["strip"] = {
            "rows": int(keep.sum()),
            "beta": sss["beta"],
            "calibration": cal_ss,
            "max_abs_change": float(mv["change"].abs().max()),
            "mean_change": float(mv["change"].mean()),
            "max_abs_change_se": float(mv["change_se"].abs().max()),
            "field_sd_change": {c: sss["field_sd"][c] - out["field_sd"][c] for c in out["field_sd"]},
            "moves": mv[["program", "class", "change", "change_se"]].to_dict("records"),
        }

        # (b) jackknife by trial
        jk = []
        for t in sorted(rows["trial_id"].unique()):
            pj = alfalfa.published_model(
                rows[rows["trial_id"] != t].reset_index(drop=True),
                th[th["trial_id"] != t].reset_index(drop=True),
                gradients=False,
            )
            pj.classes = pub.classes
            progs = [p for p in programs if p in pj.fit.programs]
            pr = pm.class_predictions(pj, progs)[["program", "class", "benefit", "se", "field_sd"]]
            mv = _moves(base, pr[["program", "class", "benefit", "se"]])
            fsd = pr.groupby("class", sort=False)["field_sd"].first()
            jk.append(
                {
                    "trial": t,
                    "max_abs_change": float(mv["change"].abs().max()),
                    "mean_change": float(mv["change"].mean()),
                    "max_abs_change_se": float(mv["change_se"].abs().max()),
                    "max_abs_change_by_class": mv.groupby("class", sort=False)["change"]
                    .apply(lambda x: float(x.abs().max()))
                    .to_dict(),
                    "field_sd_change": {c: float(fsd[c] - out["field_sd"][c]) for c in out["field_sd"]},
                    "components": {r.component: float(r.sd) for r in pj.fit.components.itertuples()},
                }
            )
        out["jackknife"] = jk

        if loyo:
            from pipeline import validate

            res = validate.run_crop("alfalfa")
            j = res["judgement"]
            ch = pd.DataFrame(res["chance_by_class"])
            out["loyo"] = {
                "verdict": j["verdict"],
                "failed": j["failed"],
                "criteria": {k: v for k, v in j.items() if k.startswith("C")},
                "spread_all": res["spread_all"][0],
                "brier_all": res["brier_all"][0],
                "chance_by_class": ch.to_dict("records"),
                "year_test": res["year_test"],
            }
    out["seconds"] = time.time() - t0
    return out


# ── the Bayesian check ──


def run_bayes(args: tuple) -> dict:
    """The published priors on structure `name`, arithmetic or adjusted rows: posterior class predictions
    (posterior mean coefficients at the class's average design, the full fit's class severities) and the
    posterior field SD by class (RMS over the draws and the class's severities)."""
    from pipeline.fit import bayes

    name, which, rows, th, classes = args
    programs = app_economics()[2]
    with structure(STRUCTURES[name], True):
        pub = alfalfa.published_model(rows, th, gradients=False)
        m = pub.rows
        prob = bayes.Problem(
            design=pub.spec.design(m)[list(pub.fit.fixed)],
            y=m["yield_benefit"].to_numpy(float),
            programs=m["published"].to_numpy(),
            random=list(pub.spec.random),
            groups=prepare.random_groups(m),
            sampling=prepare.benefit_sampling_cov(m, variance="moderated"),
        )
        post = bayes.sample(prob, bayes.default_priors(prob))
    out = {"structure": name, "rows": which, "divergences": post.divergences}
    named = {"beta": post.beta, "sd_groups": post.sd_groups, "sd_resid": post.sd_resid}
    diag = bayes.diagnostics(named)
    out["max_rhat"] = float(diag["rhat"].max())
    out["components"] = {
        g: float(np.sqrt((post.flat(post.sd_groups[..., j]) ** 2).mean())) for j, g in enumerate(prob.groups)
    } | {"residual": float(np.sqrt((post.flat(post.sd_resid) ** 2).mean()))}
    cls = []
    for p in [p for p in programs if p in pub.fit.programs]:
        draws = post.flat(bayes.coefficients(post, prob, p))
        bmean = draws.mean(0)
        for lab, sev in zip(classes.labels, classes.severities, strict=True):
            sev = np.asarray(sev, float)
            frame = pd.DataFrame({"cutting_interval": np.full(len(sev), 30.0), "defoliation": sev})
            Xbar = pub.design_at(p, frame).mean(0)
            cls.append(
                {
                    "program": p,
                    "class": lab,
                    "benefit": float(Xbar @ bmean),
                    "sd": float((draws @ Xbar).std()),
                }
            )
    out["classes"] = cls
    out["field_sd"] = {
        lab: float(np.sqrt(np.mean([bayes.rms_field_sd(post, s) ** 2 for s in sev])))
        for lab, sev in zip(classes.labels, classes.severities, strict=True)
    }
    return out


# ── the design ──


def design_facts(rows: pd.DataFrame) -> dict:
    lab = _labels_all(rows)
    d = pd.DataFrame({k: lab[k] for k in ("trial", "site_year", "year", "trial_cut")})
    d["unit"] = (
        rows[[c for c in ingest.UNIT if c in rows.columns]]
        .apply(lambda r: "|".join(map(str, r)), axis=1)
        .to_numpy()
    )
    per_sy = d.drop_duplicates(["site_year", "trial"]).groupby("site_year")["trial"].apply(list)
    per_year = d.drop_duplicates(["year", "site_year"]).groupby("year")["site_year"].apply(list)
    per_trial = d.groupby("trial").agg(
        cuts=("trial_cut", "nunique"), units=("unit", "nunique"), rows=("unit", "size")
    )
    return {
        "levels": {k: int(d[k].nunique()) for k in d.columns},
        "candidate_groups_kept_by_published_rule": list(_ORIG_GROUPS(rows)),
        "sites": sorted(set(prepare.site(rows))),
        "site_years_with_several_trials": {k: v for k, v in per_sy.items() if len(v) > 1},
        "years_with_several_site_years": {k: v for k, v in per_year.items() if len(v) > 1},
        "per_trial": per_trial.reset_index().to_dict("records"),
        "rows_per_trial_cut": d.groupby("trial_cut").size().describe().to_dict(),
    }


# ── the report ──


def _f(x, n=4):
    return "" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{n}g}"


def markdown(facts: dict, results: list[dict], bayes_res: list[dict], checks: dict) -> str:
    base = next(r for r in results if r["structure"] == "published" and r["het"] and r["form"] == FORMS[0])
    bt = pd.DataFrame(base["_loto_trials"]).set_index("trial")["log_score"]
    pub_programs = sorted({c["program"] for c in base["classes"]})
    labels = list(base["field_sd"])
    L = [
        "# Alfalfa: which random structure and form? (exploratory)",
        "",
        "Generated by `python -m pipeline.fit.explore.alfalfa_structure` (module docstring: the method). REML",
        "fits of the published model under each structure; benefits in points (% of the non-treated yield) unless",
        f"stated. Programs: the published ones ({', '.join(pub_programs)}); app defaults for the chance to",
        "break even (REML's closed form, not the posterior).",
        "",
        "## Sanity checks",
        "",
        *[f"- {k}: {v}" for k, v in checks.items()],
        "",
        "## 1. The design",
        "",
        f"- Levels: {facts['levels']}; sites {facts['sites']} (under 5: never a grouping).",
        f"- `prepare.random_groups` keeps: {facts['candidate_groups_kept_by_published_rule']}.",
        f"- Site-years holding more than one trial: {facts['site_years_with_several_trials']}. Every other "
        "site-year is one trial, so **trial and site-year differ only by these** (all Arlington).",
        f"- Years holding more than one site-year: {facts['years_with_several_site_years']}. So **site-year "
        "and year differ only by 2014's two Waupaca trials (2 rows each)**.",
        "- Per trial: cuts (trial × cut levels), units (trial × interval × variety × cut: one check each) and "
        "rows:",
        "",
        md_table(pd.DataFrame(facts["per_trial"])),
        "",
        "## 2. Fits",
        "",
    ]
    rows = []
    for r in results:
        k = r["k_var"]
        lt = pd.DataFrame(r["_loto_trials"]).set_index("trial")["log_score"]
        both = pd.concat([lt, bt], axis=1, keys=["v", "b"]).dropna()
        diff = both["v"] - both["b"]
        comps = ", ".join(
            f"{c.replace('program: ', 'prog ')} {100 * v:.2f}" for c, v in r["components"].items()
        )
        rows.append(
            {
                "form": r["form"],
                "structure": r["structure"],
                "het": "yes" if r["het"] else "no",
                "−2 log RL": f"{r['reml']:.2f}",
                "+2k": f"{r['reml'] + 2 * k:.2f}",
                "b": _f(r["het_b"], 3),
                "SDs (points)": comps,
                "LOTO": f"{r['loto']['log_score']:.1f}",
                "LOTO vs published": ""
                if r is base
                else f"{diff.sum():+.1f} ± {np.sqrt(len(diff)) * diff.std(ddof=1):.1f}",
                "LOTO z²": f"{r['loto']['z2_mean']:.2f}",
                "calibration p": f"{r['calibration']['p']:.3f}",
                "gap by class (points)": ", ".join(
                    f"{100 * g['gap']:+.1f}±{100 * g['se']:.1f}" for g in r["calibration"]["gaps"]
                ),
            }
        )
    L += [md_table(pd.DataFrame(rows)), ""]
    L += ["β ± SE (points; `defoliation` per point of defoliation averted):", ""]
    rows = []
    for r in results:
        rows.append(
            {"form": r["form"], "structure": r["structure"], "het": "yes" if r["het"] else "no"}
            | {t: f"{100 * r['beta'][t]:.2f} ± {100 * r['se'][t]:.2f}" for t in r["beta"]}
        )
    L += [md_table(pd.DataFrame(rows)), ""]
    L += ["Field SD by class (points; RMS over the class's environments) and at no disease:", ""]
    rows = []
    for r in results:
        rows.append(
            {
                "form": r["form"],
                "structure": r["structure"],
                "het": "yes" if r["het"] else "no",
                "S = 0": f"{100 * r['field_sd_zero']:.2f}",
            }
            | {c.split(" (")[0]: f"{100 * v:.2f}" for c, v in r["field_sd"].items()}
        )
    L += [md_table(pd.DataFrame(rows)), ""]
    L += ["Class predictions: benefit ± SE (points), chance to break even at the defaults:", ""]
    rows = []
    for r in results:
        c = pd.DataFrame(r["classes"])
        row = {"form": r["form"], "structure": r["structure"], "het": "yes" if r["het"] else "no"}
        for p in pub_programs:
            for lab in labels:
                x = c[(c["program"] == p) & (c["class"] == lab)].iloc[0]
                row[f"{p} {lab.split(' (')[0][:3]}"] = (
                    f"{100 * x['benefit']:.1f} ± {100 * x['se']:.1f} ({x['p_breakeven']:.2f})"
                )
        rows.append(row)
    L += [md_table(pd.DataFrame(rows)), ""]

    L += ["## 3. Stability", ""]
    L += [
        "(a) The two block-adjusted rows swapped in; (b) each trial left out in turn (`worst trial`: the one "
        "whose removal moves a class prediction most). Changes in points over the published programs × classes, "
        "at the full fit's class severities; `/SE` against the full fit's SE.",
        "",
    ]
    rows = []
    for r in results:
        a = r["adjusted"]
        jk = pd.DataFrame(r["jackknife"])
        w = jk.loc[jk["max_abs_change"].idxmax()]
        sd_jk = np.array([list(d.values()) for d in jk["field_sd_change"]]) * 100
        comps_a = ", ".join(
            f"{c} {100 * v:.2f}" for c, v in a["components"].items() if not c.startswith("program:")
        )
        rows.append(
            {
                "form": r["form"],
                "structure": r["structure"],
                "het": "yes" if r["het"] else "no",
                "adj: mean Δ": f"{a['mean_change']:+.2f}",
                "adj: max |Δ|": f"{a['max_abs_change']:.2f}",
                "adj: max |Δ|/SE": f"{a['max_abs_change_se']:.2f}",
                "adj: Δ field SD by class": ", ".join(
                    f"{100 * v:+.2f}" for v in a["field_sd_change"].values()
                ),
                "adj: groupings' SDs": comps_a,
                "jk: median of max |Δ|": f"{jk['max_abs_change'].median():.2f}",
                "jk: worst trial (max |Δ|, /SE)": f"{w['trial']} ({w['max_abs_change']:.2f}, {w['max_abs_change_se']:.2f})",
                "jk: max |Δ field SD|": f"{np.abs(sd_jk).max():.2f}",
                "jk: max |Δ| by class": ", ".join(
                    f"{max(d[c] for d in jk['max_abs_change_by_class']):.2f}" for c in labels
                ),
                "jk: median max |Δ| by class": ", ".join(
                    f"{np.median([d[c] for d in jk['max_abs_change_by_class']]):.2f}" for c in labels
                ),
            }
        )
    L += [md_table(pd.DataFrame(rows)), ""]
    L += [
        f"(c) The strip studies ({', '.join(STRIP_STUDIES)}: one plot per program per variety, no MSE, "
        "V₀ at the pooled CV) left out together: the change in the class predictions as in (a), and the "
        "calibration without them (gap by class, points).",
        "",
    ]
    rows = []
    for r in results:
        c = r["strip"]
        rows.append(
            {
                "form": r["form"],
                "structure": r["structure"],
                "het": "yes" if r["het"] else "no",
                "rows": c["rows"],
                "mean Δ": f"{c['mean_change']:+.2f}",
                "max |Δ|": f"{c['max_abs_change']:.2f}",
                "max |Δ|/SE": f"{c['max_abs_change_se']:.2f}",
                "Δ field SD by class": ", ".join(f"{100 * v:+.2f}" for v in c["field_sd_change"].values()),
                "calibration p": f"{c['calibration']['p']:.3f}",
                "gap by class": ", ".join(
                    f"{100 * g['gap']:+.1f}±{100 * g['se']:.1f}" for g in c["calibration"]["gaps"]
                ),
            }
        )
    L += [md_table(pd.DataFrame(rows)), ""]

    if all("loyo" in r for r in results):
        L += ["## 4. Leave-one-year-out validation (every rule frozen as published; REML per fold)", ""]
        rows = []
        for r in results:
            lo = r["loyo"]
            ch = pd.DataFrame(lo["chance_by_class"])
            ch = ch[ch["class"] != "all"] if "class" in ch else ch
            rows.append(
                {
                    "form": r["form"],
                    "structure": r["structure"],
                    "het": "yes" if r["het"] else "no",
                    "verdict": lo["verdict"] + (f" ({', '.join(lo['failed'])})" if lo["failed"] else ""),
                    "cover 95 / 80": f"{lo['spread_all']['cover95']:.3f} / {lo['spread_all']['cover80']:.3f}",
                    "Brier skill": f"{lo['brier_all']['skill']:.3f}",
                    "C3 bins missed": ", ".join(lo["criteria"]["C3"]["bins_missing"]) or "none",
                    "chance gap by class": ", ".join(f"{g:+.2f}" for g in ch["gap"]) if "gap" in ch else "",
                    "year test p": f"{lo['year_test']['p']:.3f}",
                }
            )
        L += [md_table(pd.DataFrame(rows)), ""]

    if bayes_res:
        L += [
            "## 5. The Bayesian model (published priors) on the arithmetic and adjusted rows",
            "",
            "Posterior mean class predictions (points), at the full fit's class severities; the groupings' "
            "posterior RMS SDs; the posterior field SD by class (RMS).",
            "",
        ]
        rows = []
        for name in dict.fromkeys(b["structure"] for b in bayes_res):
            a = next(b for b in bayes_res if b["structure"] == name and b["rows"] == "arithmetic")
            d = next(b for b in bayes_res if b["structure"] == name and b["rows"] == "adjusted")
            ca, cd = pd.DataFrame(a["classes"]), pd.DataFrame(d["classes"])
            m = ca.merge(cd, on=["program", "class"], suffixes=("", "_adj"))
            ch = (m["benefit_adj"] - m["benefit"]) * 100
            for which, b in (("arithmetic", a), ("adjusted", d)):
                rows.append(
                    {
                        "structure": name,
                        "rows": which,
                        "R-hat max": f"{b['max_rhat']:.3f}",
                        "divergences": b["divergences"],
                        "SDs (points)": ", ".join(f"{g} {100 * v:.2f}" for g, v in b["components"].items()),
                        "field SD by class": ", ".join(f"{100 * v:.2f}" for v in b["field_sd"].values()),
                        "Headline by class": ", ".join(
                            f"{100 * x:.2f}"
                            for x in pd.DataFrame(b["classes"]).query("program == 'Headline'")["benefit"]
                        ),
                        "Δ adj: mean / max |Δ|": ""
                        if which == "arithmetic"
                        else f"{ch.mean():+.2f} / {ch.abs().max():.2f}",
                    }
                )
        L += [md_table(pd.DataFrame(rows)), ""]
    L += [
        "## Caveats",
        "",
        "- REML except section 5; the published numbers are the posterior's. The chance to break even in "
        "section 2 is REML's closed form.",
        "- `trial_cut` (trial × cut) is the alfalfa-specific grouping `prepare.RANDOM_GROUPS` lacks: a trial's "
        "cuts are the same plots harvested under different weather and disease. `trial_cut_interval` splits "
        "a trial's 30- and 40-day cuttings (the pressure classes' environment).",
        "- The high class (4 environments, two trials, 40-day cuttings) is thin and not judged by calibration "
        "or the validation; its numbers move most with the structure and with any trial left out.",
        "- The leave-trial-out score conditions a held-out trial on its site- and year-mates; the "
        "leave-one-year-out validation is the out-of-sample test. Its pass/fail lines sit on knife edges "
        "here (C2 at a coverage of 0.980, C5 at p 0.03–0.07): read the numbers, not only the verdicts.",
        "- The structures were listed before the fits except `published + trial_cut` and "
        "`trial + trial_cut_interval`, added after the first results (2026-12-14), and "
        "`published + trial_cut_interval`, added after these results on the 2026-12-16 data. The curve (`CURVE`) and its "
        "k were chosen after seeing the form study's results on the 2026-12-16 data.",
        "",
    ]
    return "\n".join(L)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, list | tuple):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


def main(argv: list[str]) -> int:
    from pipeline.fit.explore import adjusted_means as am

    loyo = "--no-loyo" not in argv
    t0 = time.time()
    rows, th = alfalfa.fit_rows()
    cmp, _, _ = am.analyse("alfalfa")
    rows_adj, _ = am.adjusted_rows(rows, cmp)
    n_adj = int(((rows_adj["yield_benefit"] - rows["yield_benefit"]).abs() > 1e-4).sum())
    th_adj, _ = am.adjusted_rows(th, cmp)
    jobs = [(FORMS[0], n, het, rows, th, rows_adj, th_adj, loyo) for het in (True, False) for n in STRUCTURES]
    jobs += [(FORMS[1], n, True, rows, th, rows_adj, th_adj, loyo) for n in CURVE_STRUCTURES]
    with ProcessPoolExecutor(max_workers=min(len(jobs), 12)) as ex:
        results = list(ex.map(run_structure, jobs))

    # sanity: D32's structure (published + the harvest event) reproduces fit.json's REML fit, and
    # adjusted_means.json's
    fj = json.loads((OUT / "fit.json").read_text())["model"]
    base = next(r for r in results if r["structure"] == D32 and r["het"] and r["form"] == FORMS[0])
    gap_b = max(abs(base["beta"][t] - fj["beta"][t]) for t in fj["beta"])
    checks = {
        "D32's structure vs fit.json: |Δ REML|": f"{abs(base['reml'] - fj['reml']):.2e}",
        "D32's structure vs fit.json: max |Δβ|": f"{gap_b:.2e}",
        "fit rows whose benefit the adjusted means move by > 0.01 points": n_adj,
    }
    if abs(base["reml"] - fj["reml"]) > 1e-4 or gap_b > 1e-6:
        raise AssertionError(f"D32's structure does not reproduce fit.json: {checks}")
    amj = OUT / "adjusted_means.json"
    if amj.exists():
        sf = json.loads(amj.read_text()).get("sensitivity_fit")
        if sf:
            checks["adjusted rows vs adjusted_means.json: |Δ REML|"] = (
                f"{abs(base['adjusted']['reml'] - sf['reml'][1]):.2e}"
            )

    facts = design_facts(alfalfa.published_model(rows, th, gradients=False).rows)
    bayes_res: list[dict] = []
    if "--bayes" in argv:
        pub0 = alfalfa.published_model(rows, th, gradients=False)
        bjobs = [
            (n, which, r, t, pub0.classes)
            for n in ("published", *BAYES_ALT)
            for which, r, t in (("arithmetic", rows, th), ("adjusted", rows_adj, th_adj))
        ]
        with ProcessPoolExecutor(max_workers=len(bjobs)) as ex:
            bayes_res = list(ex.map(run_bayes, bjobs))
    checks["run time"] = f"{time.time() - t0:.0f} s"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "structure.json").write_text(
        json.dumps(
            _jsonable({"design": facts, "checks": checks, "fits": results, "bayes": bayes_res}),
            indent=1,
            default=str,
        )
        + "\n"
    )
    (OUT / "structure.md").write_text(markdown(facts, results, bayes_res, checks))
    print(OUT / "structure.md", checks)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
