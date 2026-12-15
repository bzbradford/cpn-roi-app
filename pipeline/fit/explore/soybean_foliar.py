"""Soybean foliar diseases (the 2022–25 uniform fungicide trials, `soybean-foliar`), exploratory: per-trial rows
built the way `pipeline.ingest` builds every crop's, then the meta-analytic model for the forms PLAN.md's Q17
names. Not on the pipeline's path: nothing is published and `pipeline.ingest` has no Crop for the system yet.

    uv run python -m pipeline.fit.explore.soybean_foliar

**Rows.** `ingest.ingest` with a `Crop` built here (yield bu/A; severity the main rated foliar disease) and
a severity rule added to `ingest.SEVERITY` in-process: the export's 'Foliar disease' ratings with measure
`severity_pct` (one value per plot, no dates or subsamples, DI41/DI44) read through `ingest.corn_severity`,
which takes a trial's 'total foliar' row where it has one (none here) and else its *main disease*, the one
with the highest mean on the untreated plots (corn's rule). Sudden death syndrome's index is left out: a
root disease foliar fungicides don't target (DI44). Units, pooled repeated checks (DI42), means, plot counts
and the MSE of value ~ treatment + rep are ingest's. A program is its full label (products, rates, timing).
The negative-control screen (D21) runs as for the other crops; odd trials (DI46) are kept, as the rules say,
with a sensitivity fit without them.

**Severity scales (DI44, F6).** Not stated and not one scale: most look like % leaf area, but some trials'
values read as ordinal scores or canopy heights. Those are flagged (`SCALE_SUSPECT`) and a sensitivity fit
leaves them out. Nothing is rescaled.

**Fits** (`meta.fit_meta`, sampling covariance `prepare.benefit_sampling_cov(variance="moderated")`, the
design's groupings `prepare.random_groups`: with four years, year and program × year drop out, so trial and
site), programs with ≥ 5 trials over ≥ 2 years (D14):

- (i) *pressure-free*: an intercept with program random intercepts, one field SD (all rows, and the rated
  rows for comparison);
- (i-h) the same with the field SD a function of the main disease's severity (D21);
- (ii) *linear in the disease the program prevents*: benefit = b0 + b1 · (1 − θ_p) · S / 100, S the main
  disease's untreated severity and θ_p the program's control of it (`theta.fit_theta`, pooled over diseases),
  program deviations on both terms, the D21 field SD (corn's and soybean's published structure);
- (ii-c) (ii) with one field SD;
- (iii) (ii) with an independent random slope on the disease term by site (D30);
- (iv) class steps: (i) with intercept shifts by the main disease's pressure class (`CUTS`);
- moderators of (i) a grower could state: irrigation, and the main disease (as an intercept).

Scored by REML criterion (same fixed effects only), ML AIC, the leave-trial-out log score (`response.loto`,
paired differences with √n · SD as the SE), the calibration by pressure class (`response.calibration`, D19's
rule), the field SD. Writes pipeline/build/soybean-foliar/explore.md and .json.
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from pipeline import ingest
from pipeline.fit import prepare, response, yield_model
from pipeline.fit.explore.corn_slopes import _jsonable, mixture_p
from pipeline.fit.meta import fit_meta
from pipeline.fit.report import md_table
from pipeline.fit.theta import fit_theta

SYSTEM = "soybean-foliar"
OUT = ingest.BUILD / SYSTEM
CROP = ingest.Crop(SYSTEM, SYSTEM, "yield_bu_a", "bu/A", "% (main foliar disease, as recorded)")
FOLIAR_MEASURE = "severity_pct"  # the Foliar disease sheet's severity; SDS is an index (`index_0_100`)
ODD = ("2025_AL_Tallassee", "2024_MS_Stoneville")  # DI46: +134% under rust; +42% at 13–21 bu/A
# DI44: values that are not % leaf area by the look of them (ordinal scores, canopy height, one value
# everywhere); 2025 MS Stoneville_2 is in DI44 too, but 2023 MS Stoneville_2 has no yields and 2025's ratings
# are on 11.1 multiples
SCALE_SUSPECT = (
    "2024_AR_Pulaski",  # frogeye integers 1–5
    "2024_NC_Lewiston-Woodville",  # 4–9
    "2025_MS_Stoneville_2",  # multiples of 11.1 (0–9 × 100/9?)
    "2023_MO_Columbia",  # brown spot 25 / 50 / 75
    "2024_MS_Stoneville",  # frogeye 1 on every plot
)
PROTOCOL_2224 = (  # the 2022–24 protocol's eleven programs, all at R3
    "Delaro Complete 8 fl oz/A @ R3",
    "Lucento 5 fl oz/A @ R3",
    "Trivapro 13.7 fl oz/A @ R3",
    "Revytek 8 fl oz/A @ R3",
    "Quadris 6 fl oz/A @ R3",
    "Veltyma 7 fl oz/A @ R3",
    "Topguard 5 fl oz/A @ R3",
    "Echo 36 + Folicur 4 fl oz/A + Topsin M 20 oz/A @ R3",
    "Topsin M 20 oz/A @ R3",
    "Miravis Top 13.7 fl oz/A @ R3",
    "Miravis Neo 13.7 fl oz/A @ R3",
)
CUTS = [1.0, 5.0, 20.0]  # % severity of the main disease, corn's classes (provisional)
LABELS = ["None or trace (under 1%)", "Low (1–5%)", "Moderate (5–20%)", "High (20% or more)"]


# ── rows ──


def foliar_severity(ratings: pd.DataFrame, plots: pd.DataFrame) -> pd.DataFrame:
    """Per plot: the trial's main foliar disease's severity (`ingest.corn_severity`'s rule) from the
    `severity_pct` ratings (whole plot, one value per plot)."""
    r = ratings[(ratings["rating"] == "Foliar disease") & (ratings["measure"] == FOLIAR_MEASURE)].copy()
    r["measure"] = "whole_plot"
    return ingest.corn_severity(r, plots)


def build_rows() -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """(every ingested row with `yield_benefit` and `disease_diff`, the ingest report, the negative-control
    screen)."""
    ingest.SEVERITY[SYSTEM] = foliar_severity
    rows, _, rep = ingest.ingest(CROP)
    export, _ = ingest.read_export(SYSTEM)
    types = dict(zip(export["products"]["product"], export["products"]["type"], strict=True))
    nc = prepare.negative_controls(rows, types)
    rows = rows[rows["yield_treated"].notna() & rows["yield_check"].notna()].reset_index(drop=True)
    rows = prepare.responses(rows).assign(published=lambda d: d["program"])
    info = export["trials"].set_index("trial_id")
    rows["irrigated"] = rows["trial_id"].map(info["irrigated"]).fillna("unknown")
    report = {"rows": rep.rows, "trials": rep.trials, "dropped": dict(rep.dropped)}
    return rows, report, nc


def disease_table(rows: pd.DataFrame) -> pd.DataFrame:
    """Per rated disease: the trials rating it, the trials where it is the main disease, and its check means
    over the trials where it is the main one."""
    ex, _ = ingest.read_export(SYSTEM)
    r = ex["ratings"]
    r = r[r["rating"] == "Foliar disease"]
    by_dis = r.groupby(["disease", "measure"])["trial_id"].nunique().rename("trials rating it")
    t = rows.groupby("trial_id").agg(source=("severity_source", "first"), sev=("severity_check", "mean"))
    main = t.groupby("source")["sev"].agg(
        main_in="size",
        check_median="median",
        check_max="max",
        at_least_5=lambda s: int((s >= 5).sum()),
        at_least_20=lambda s: int((s >= 20).sum()),
    )
    out = by_dis.reset_index().merge(main, left_on="disease", right_index=True, how="left")
    return out


# ── fits ──


def design(rows: pd.DataFrame, form: str) -> pd.DataFrame:
    d = pd.DataFrame({"intercept": np.ones(len(rows))})
    if form in ("linear",):
        d["disease_diff"] = rows["disease_diff"].to_numpy(float)
    return d


def fit(
    rows: pd.DataFrame,
    X: pd.DataFrame,
    random: list[str],
    het: bool,
    slopes: tuple[tuple[str, str], ...] = (),
    method: str = "REML",
):
    S = prepare.benefit_sampling_cov(rows, variance="moderated", heterogeneity=het)
    labels = prepare.random_groups(rows, drop=False)
    sl = {f"{g} × {c}": (labels[g], c) for g, c in slopes}
    return fit_meta(
        X, rows["yield_benefit"], rows["published"], random, S, prepare.random_groups(rows),
        cov="diagonal", het=het, slopes=sl, method=method,
    )  # fmt: skip


def paired(lo, base) -> tuple[float, float]:
    a = lo.per_trial.set_index("trial")["log_score"]
    b = base.per_trial.set_index("trial")["log_score"]
    d = (a - b).dropna()
    return float(d.sum()), float(np.sqrt(len(d)) * d.std(ddof=1))


def class_field_sd(f, rows: pd.DataFrame) -> list[dict]:
    env = rows.groupby("trial_id")["severity_check"].transform("mean").to_numpy(float)
    code = response.class_codes(env, CUTS)
    slope = np.zeros(len(rows))
    for g, (_, col) in f.slope_labels.items():
        slope = slope + f.slope_var[g] * f.X[:, f.fixed.index(col)] ** 2
    out = []
    t = rows.groupby("trial_id")["severity_check"].mean()
    tc = response.class_codes(t.to_numpy(), CUTS)
    for j, lab in enumerate(LABELS):
        sel = code == j
        sev = t.to_numpy()[tc == j]
        base = float(np.sqrt(np.mean(f.field_sd_at(sev) ** 2))) if len(sev) else np.nan
        sp = float(slope[sel].mean()) if sel.any() else np.nan
        out.append(
            {
                "class": lab,
                "trials": len(sev),
                "field_sd": base,
                "total_sd": float(np.sqrt(base**2 + sp)),
            }
        )
    return out


def score(name: str, rows: pd.DataFrame, X: pd.DataFrame, random: list[str], het: bool, slopes=()) -> dict:
    f = fit(rows, X, random, het, slopes)
    ml = fit(rows, X, random, het, slopes, method="ML")
    lo = response.loto(f)
    out = {
        "form": name,
        "rows": int(f.n),
        "trials": int(rows["trial_id"].nunique()),
        "programs": len(f.programs),
        "fixed": list(f.fixed),
        "reml": float(f.reml),
        "ml_aic": float(ml.aic),
        "n_params": int(f.n_params),
        "beta": {t: float(f.beta[t]) for t in f.fixed},
        "se": {t: float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed},
        "components": [
            {"component": r.component, "sd": float(r.sd), "boundary": bool(r.boundary)}
            for r in f.components.itertuples()
        ],
        "het_b": f.het_b,
        "field_sd": float(f.field_sd),
        "field_sd_zero": float(f.field_sd_zero),
        "loto": lo.log_score,
        "loto_z2": lo.z2_mean,
        "_fit": f,
        "_loto": lo,
    }
    if "severity_check" in rows and rows["severity_check"].notna().all():
        cal = response.calibration(f, rows, X, CUTS, LABELS)
        out["calibration"] = {
            "passed": cal.passed,
            "p": cal.p,
            "failures": cal.failures,
            "classes": cal.classes[["class", "environments", "rows", "observed", "predicted", "gap", "se"]],
        }
        out["class_field_sd"] = class_field_sd(f, rows)
    return out


def program_table(rows: pd.DataFrame, fits: dict[str, dict], theta: pd.Series) -> pd.DataFrame:
    t = rows.groupby(["published", "trial_id"])["yield_benefit"].mean().groupby("published")
    d = prepare.describe(rows)
    out = []
    for p in sorted(rows["published"].unique(), key=lambda p: -int(d.loc[p, "trials"])):
        r = {
            "program": p,
            "2022–24 protocol": p in PROTOCOL_2224,
            "trials": int(d.loc[p, "trials"]),
            "years": f"{int(d.loc[p, 'first_year'])}–{int(d.loc[p, 'last_year'])}",
            "publish (D14)": bool(d.loc[p, "publish"]),
            "raw mean of trial means": float(t.mean()[p]),
            "θ (main disease)": float(theta.get(p, np.nan)),
        }
        for k, s in fits.items():
            f = s["_fit"]
            if p in f.programs:
                b = f.coefficients.loc[p]
                C = f.coefficient_cov[p]
                if list(f.fixed) == ["intercept"]:
                    r[k] = (float(b["intercept"]), float(np.sqrt(C.loc["intercept", "intercept"])))
                else:  # the linear form at a typical moderate severity (10%)
                    x = np.array([1.0, (1 - theta[p]) * 10 / 100])
                    r[k] = (float(x @ b.to_numpy()), float(np.sqrt(x @ C.to_numpy() @ x)))
        out.append(r)
    return pd.DataFrame(out)


def first_look(rows: pd.DataFrame) -> dict:
    """The first look's number: the mean over trials of the trial's mean log(T / C), the odd trials out."""
    d = rows[~rows["trial_id"].isin(ODD)]
    tm = d.assign(lr=np.log(d["yield_treated"] / d["yield_check"])).groupby("trial_id")["lr"].mean()
    return {
        "trials": len(tm),
        "mean_log_ratio": float(tm.mean()),
        "pct": float(100 * (np.exp(tm.mean()) - 1)),
        "share_positive": float((tm > 0).mean()),
    }


def run() -> dict:
    t0 = time.time()
    all_rows, report, nc = build_rows()
    flagged = set(nc.loc[nc["flagged"], "trial_id"]) if len(nc) else set()
    rows = all_rows[~all_rows["trial_id"].isin(flagged)]
    d = prepare.describe(rows)
    pub = list(d.index[d["publish"]])
    rows = rows[rows["published"].isin(pub)].reset_index(drop=True)
    look = first_look(all_rows)
    groupings = {k: int(pd.Series(v).nunique()) for k, v in prepare.random_groups(rows).items()}

    res: dict = {
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "ingest": report,
        "negative_controls": nc,
        "first_look": look,
        "groupings": groupings,
        "published_programs": pub,
        "diseases": disease_table(all_rows),
    }

    # (i) on every row with yields (the unrated trials too)
    A = {}
    A["(i) pressure-free"] = score("(i) pressure-free", rows, design(rows, "i"), ["intercept"], het=False)
    no_odd = rows[~rows["trial_id"].isin(ODD)].reset_index(drop=True)
    A["(i) without DI46's two trials"] = score(
        "(i) without DI46's two trials", no_odd, design(no_odd, "i"), ["intercept"], het=False
    )
    # moderators of (i) a grower could state
    for name, col, ref in (
        ("(i) + irrigated", "irrigated", "No"),
        ("(i) + main disease", "severity_source", "frogeye leaf spot"),
    ):
        X = design(rows, "i")
        lab = rows[col].fillna("not rated").astype(str)
        for k, v in response.indicators(lab, ref, f"{col}: ").items():
            X[k] = v
        A[name] = score(name, rows, X, ["intercept"], het=False)
    res["all_rows"] = A

    # the rated rows: θ, then every form on the same rows
    rated = rows[rows["severity_check"].notna()].reset_index(drop=True)
    th = fit_theta(rated, program="published")
    theta = th.table["theta"].dropna()
    rated = rated[rated["published"].isin(theta.index)].reset_index(drop=True)
    rated = yield_model.api_covariates(rated, theta)
    res["theta"] = th.table.reset_index()[["program", "rows", "trials", "theta", "se"]]
    res["rated"] = {"rows": len(rated), "trials": int(rated["trial_id"].nunique())}

    def forms(r: pd.DataFrame) -> dict[str, dict]:
        B = {}
        Xi, Xl = design(r, "i"), design(r, "linear")
        B["(i) pressure-free"] = score("(i)", r, Xi, ["intercept"], het=False)
        B["(i-h) pressure-free, field SD by severity"] = score("(i-h)", r, Xi, ["intercept"], het=True)
        Xs = Xi.copy()
        for k, v in response.indicators(
            pd.Series(response.class_codes(prepare.unit_severity(r), CUTS)).map(dict(enumerate(LABELS))),
            LABELS[0],
            "class: ",
        ).items():
            Xs[k] = v
        B["(iv) class steps"] = score("(iv)", r, Xs, ["intercept"], het=True)
        B["(ii) linear"] = score("(ii)", r, Xl, ["intercept", "disease_diff"], het=True)
        B["(ii-c) linear, one field SD"] = score("(ii-c)", r, Xl, ["intercept", "disease_diff"], het=False)
        B["(iii) linear + site slope"] = score(
            "(iii)", r, Xl, ["intercept", "disease_diff"], het=True, slopes=(("site", "disease_diff"),)
        )
        return B

    res["forms"] = forms(rated)
    trimmed = rated[~rated["trial_id"].isin((*SCALE_SUSPECT, *ODD))].reset_index(drop=True)
    res["forms_trimmed"] = forms(trimmed)
    res["programs"] = program_table(
        rows,
        {
            "(i) all rows": A["(i) pressure-free"],
            "(i) without DI46": A["(i) without DI46's two trials"],
            "(ii) at 10%": res["forms"]["(ii) linear"],
        },
        theta,
    )
    # Spearman of trial benefit against severity (the first look's 0.14), on the rated rows
    tb = rated.groupby("trial_id").agg(b=("yield_benefit", "mean"), s=("severity_check", "mean"))
    rho = spearmanr(tb["b"], tb["s"])
    res["spearman"] = {"rho": float(rho.statistic), "p": float(rho.pvalue), "trials": len(tb)}
    res["seconds"] = time.time() - t0
    return res


# ── output ──


def _pct(x, se=None, d=2):
    return f"{100 * x:.{d}f}" + (f" ± {100 * se:.{d}f}" if se is not None else "")


def form_table(B: dict[str, dict], base: str) -> pd.DataFrame:
    lob = B[base]["_loto"]
    n0 = B[base]["rows"]
    best_aic = min(s["ml_aic"] for s in B.values() if s["rows"] == n0)
    out = []
    lin = B.get("(ii) linear")
    for k, s in B.items():
        diff, se = paired(s["_loto"], lob)
        comps = {c["component"]: c for c in s["components"]}
        slope = next((c for n, c in comps.items() if "slope on" in n), None)
        r = {
            "form": k,
            "rows / trials": f"{s['rows']} / {s['trials']}",
            "ML AIC − best": f"{s['ml_aic'] - best_aic:.1f}" if s["rows"] == n0 else "other rows",
            "LOTO vs " + base.split(" ")[0]: f"{diff:+.1f} ± {se:.1f}" if k != base else "",
            "z²": f"{s['loto_z2']:.2f}",
            "intercept (%)": _pct(s["beta"]["intercept"], s["se"]["intercept"]),
            "disease slope": f"{s['beta']['disease_diff']:.3f} ± {s['se']['disease_diff']:.3f}"
            if "disease_diff" in s["beta"]
            else "",
            "field SD at 0 (%)": _pct(s["field_sd_zero"]),
            "het b": f"{s['het_b']:.2f}" if s["het_b"] is not None else "",
            "site slope SD": f"{slope['sd']:.3f}" if slope else "",
            "calibration": ("pass" if s["calibration"]["passed"] else "FAIL")
            + f" (p {s['calibration']['p']:.2f})"
            if "calibration" in s
            else "",
        }
        if lin is not None and k == "(iii) linear + site slope":
            dr = lin["reml"] - s["reml"]
            r["form"] += f" [REML Δ {-dr:+.2f}, p {mixture_p(dr, 1):.2f}]"
        out.append(r)
    return pd.DataFrame(out)


def components(B: dict[str, dict]) -> pd.DataFrame:
    c = pd.DataFrame(
        {
            k.split(" ")[0]: {
                x["component"]: f"{x['sd']:.4f}" + ("*" if x["boundary"] else "") for x in s["components"]
            }
            for k, s in B.items()
        }
    ).fillna("")
    return c.reset_index().rename(columns={"index": "component"})


def markdown(res: dict) -> str:
    L = [
        "# Soybean foliar diseases: first fits (exploratory)",
        "",
        f"Generated {res['generated']} by `pipeline/fit/explore/soybean_foliar.py` (module docstring: rows, "
        "forms, scores). Benefits are proportions of the check's yield, shown in percent. Nothing here is "
        "published.",
        "",
        "## Rows",
        "",
        f"Ingest (`ingest.ingest` with a Crop built in the script): {res['ingest']['rows']} rows from "
        f"{res['ingest']['trials']} trials; dropped: {res['ingest']['dropped']} (2025 IL Ewing has no check, "
        "DI42; 2023 MS Stoneville_2 has no yields). Negative-control screen (D21): "
        + (
            md_table(res["negative_controls"].round(3))
            if len(res["negative_controls"])
            else "no negative controls in these trials"
        )
        + ".",
        "",
        f"Published programs (≥ 5 trials over ≥ 2 years, D14): {len(res['published_programs'])}. The "
        f"design's groupings kept by `prepare.random_groups`: {res['groupings']} (four years: year and "
        "program × year drop out; site-year is the trial).",
        "",
        f"**Sanity check against the first look** (mean over trials of the trial's mean log(T/C), DI46's two "
        f"trials out): {res['first_look']['trials']} trials, {res['first_look']['pct']:.2f}% "
        f"(first look: 3.7%, 87 trials), {100 * res['first_look']['share_positive']:.0f}% of trials positive. "
        f"Spearman of trial mean benefit against the main disease's check severity: "
        f"{res['spearman']['rho']:.2f} (p {res['spearman']['p']:.2f}, {res['spearman']['trials']} trials; "
        "the first look had 0.14 against the highest severity on all programs).",
        "",
        "### The main disease and its scale (DI44, F6)",
        "",
        "Trials rating each disease; for the trials where it is the main one (highest untreated mean), the "
        "check's severity:",
        "",
        md_table(res["diseases"].round(2)),
        "",
        f"Severities read as recorded; scale-suspect trials ({', '.join(SCALE_SUSPECT)}) are left out of the "
        "trimmed fits below. Frogeye, brown spot and Cercospora are rated on different parts of the canopy at "
        "unrecorded times, so one severity axis across main diseases mixes scales even where each is a "
        "percentage.",
        "",
        "## Pressure-free model on every row",
        "",
        form_table(res["all_rows"], "(i) pressure-free").pipe(md_table),
        "",
        md_table(components(res["all_rows"])),
        "",
        "Moderators: D17's bar is ML ΔAIC ≤ −4 and a leave-trial-out gain ≥ 2 SE.",
        "",
    ]
    for key, title in (
        ("forms", "Forms on the rated rows"),
        ("forms_trimmed", "Forms on the rated rows, scale-suspect and DI46 trials out"),
    ):
        B = res[key]
        s0 = next(iter(B.values()))
        L += [
            f"## {title} ({s0['rows']} rows, {s0['trials']} trials)",
            "",
            md_table(form_table(B, "(ii) linear")),
            "",
            "Variance components (SD, proportion of yield; * at the boundary; the field SD's groupings and "
            "residual are at the mean severity when the field SD varies with severity):",
            "",
            md_table(components(B)),
            "",
            "Calibration by the main disease's pressure class (observed − predicted mean benefit, each trial "
            "once; D19):",
            "",
        ]
        for k in ("(i) pressure-free", "(ii) linear", "(iii) linear + site slope"):
            c = B[k]["calibration"]["classes"].copy()
            for col in ("observed", "predicted", "gap", "se"):
                c[col] = (100 * c[col]).round(2)
            fs = pd.DataFrame(B[k]["class_field_sd"])
            c["field SD"] = (100 * fs["total_sd"]).round(2).to_numpy()
            L += [f"**{k}**", "", md_table(c), ""]
    th = res["theta"].copy()
    L += [
        "## θ (main disease, treated / untreated) by program",
        "",
        md_table(th.round(3)),
        "",
        "## Programs",
        "",
        "Mean benefit (%) ± SE: (i) the pressure-free model's program intercept (all rows, and without DI46's "
        "two trials); (ii) the linear form at 10% untreated severity of the main disease. Raw: the mean over "
        "the program's trials of its trial mean benefit.",
        "",
    ]
    p = res["programs"].copy()
    for k in ("(i) all rows", "(i) without DI46", "(ii) at 10%"):
        p[k] = p[k].map(lambda v: _pct(*v) if isinstance(v, tuple | list) else "")
    p["raw mean of trial means"] = (100 * p["raw mean of trial means"]).round(2)
    p["θ (main disease)"] = p["θ (main disease)"].round(2)
    L += [md_table(p), ""]
    return "\n".join(L)


def _strip(o):
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, list):
        return [_strip(v) for v in o]
    return o


def main() -> None:
    res = run()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "explore.md").write_text(markdown(res))
    (OUT / "explore.json").write_text(json.dumps(_jsonable(_strip(res)), indent=1, default=str))
    print(f"{res['seconds']:.0f} s", OUT / "explore.md")


if __name__ == "__main__":
    main()
