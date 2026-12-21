"""State as a random intercept, and region as a moderator, exploratory: what the soybean-foliar statistics
plan (a trial coordinator's, `tmp/~reference/statistical-methods/plan-soybean-foliar.md` §4.6, §8.2, §11.4,
Appendix A) proposes, tested on every crop by our rules.

    uv run python -m pipeline.fit.explore.state_region [crop ...] [--no-loyo]   # corn soybean soybean-foliar alfalfa
    uv run python -m pipeline.fit.explore.state_region --render [crop ...]     # the .md again from the .json

The plan's random structure is state / site / trial / effect size; it found the site variance at 0 once
state is in (trials in one state as alike as one site's across years), and a three-level region (South: AL,
AR, LA, MS; Mid: DE, KS, KY, MO, NC, OK, TN, VA; North: the rest) as a fixed intercept shift, North about 3
points lower (p 0.10–0.15). Our groupings (D22, `prepare.random_groups`) are trial, site-year, year, site,
program × year (alfalfa also the harvest event), corn with D30's site slope; no state.

**Models.** Each crop's published model on its published rows, refitted by REML (`meta.fit_meta`, the
published V₀, diagonal G, every grouping scaled by the severity function, D21): corn
(`corn.published_model`), soybean white mold (`soybean.published_model`, 2017+), soybean foliar (the
exploratory rows of `explore/soybean_foliar.py`, 2022–2026: (i) pressure-free on every row with yields,
one field SD; (ii) linear in the disease prevented on the rated rows, field SD by severity). Alfalfa: every
trial is in Wisconsin, so state and region are not identifiable; nothing is fitted.

**1. State as a random intercept.** `prepare.random_groups` is monkeypatched (in this process only) to offer a
`state` grouping (the trial's state; `prepare.RANDOM_MIN_LEVELS` and the other drop rules apply), with the
variants: *published*; *+ state* (after site); *state for site* (the plan's: site out, state in); corn also
*state for site, slope too* (D30's slope by state instead of site). The fixed part is the same, so the REML
criteria compare; the boundary LRT p is `corn_slopes.mixture_p` (one added variance; the swap variants have
the same number of variances and are compared by REML difference only). Per variant: the components (does
site go to 0?), the leave-trial-out log score against *published* (paired SE), calibration by pressure class
(`response.calibration`, D19; each row at its own covariates), each class's field SD (RMS over the class's
environments, plus a slope's part), CR2 / model SE ratios clustered by trial, year, site and state
(`explore/robust.cr2` on the variant's own V), and for corn and soybean the leave-one-year-out validation
(`validate.run_crop` with the patch in force, every other rule frozen; a held-out state is a new level only
where the held-out year's rows share it, as for sites).

**2. Region as a moderator** (`response.MODERATOR_RULE`, D17: askable, leave-trial-out gain ≥ 2 paired SE and
ML ΔAIC ≤ −4; the same test as `response.moderator_test`, on the published fit). Region definitions: (a) the
plan's three levels (TX, absent from the plan's soybean data, is put in the South; Ontario in the North);
(b) corn's North/South split (`corn.SOUTH`). Terms: region intercept shifts; and intercept + region × the
disease term (where the form has one). Each without and with the state grouping: without a state (or site)
effect a region shift is confounded with state-level heterogeneity, so the test with state is the honest one.
Raw check first: per region × pressure class, the trials, states and mean observed benefit (each trial's
mean once). Soybean white mold's trials are all north-central: region is not definable there.

**3. What a grower would see.** For every region fit, the class predictions (mean over programs of each
program's class mixture, D21) by region against the pooled fit's; the parameter-file and API sketch for an
adopted term is in the report.

Not on the pipeline's path; nothing is published. Writes pipeline/build/<crop>/state_region.md and .json.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "3")  # five workers share the machine with other jobs

import dataclasses  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from functools import cache  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pipeline import ingest  # noqa: E402
from pipeline.fit import prepare, response  # noqa: E402
from pipeline.fit.explore import robust  # noqa: E402
from pipeline.fit.explore.corn_slopes import _jsonable, mixture_p  # noqa: E402
from pipeline.fit.meta import fit_meta  # noqa: E402
from pipeline.fit.report import md_table  # noqa: E402

CROPS = ("corn", "soybean", "soybean-foliar", "alfalfa")
WORKERS = 5
TERM = "disease_diff"

# ── the state grouping ──

_ORIGINAL_RANDOM_GROUPS = prepare.random_groups
ORDERS = {
    "add": ("trial", "site_year", "year", "site", "state", "program_year", "harvest"),
    "replace": ("trial", "site_year", "year", "state", "program_year", "harvest"),
}
VARIANTS: dict[str, dict[str, dict]] = {
    # name: (state mode, slopes override or None for the crop's own)
    "corn": {
        "published": {"mode": None},
        "+ state": {"mode": "add"},
        "state for site": {"mode": "replace"},
        "state for site, slope too": {"mode": "replace", "slopes": (("state", TERM),)},
    },
    "soybean": {
        "published": {"mode": None},
        "+ state": {"mode": "add"},
        "state for site": {"mode": "replace"},
    },
    "soybean-foliar": {
        "published": {"mode": None},
        "+ state": {"mode": "add"},
        "state for site": {"mode": "replace"},
    },
}


def state_of(d: pd.DataFrame) -> pd.Series:
    """The trial's state: the `state` column, else the site's prefix (`<state>_<site>`)."""
    if "state" in d.columns:
        return d["state"].astype(str).reset_index(drop=True)
    return prepare.site(d).str.split("_").str[0].reset_index(drop=True)


def _random_groups(order: tuple[str, ...]):
    """`prepare.random_groups` with a `state` candidate and the groupings in `order` (the same drop rules);
    with `drop` False every candidate (to label new rows, and for slopes on a grouping not in `order`)."""

    def random_groups(
        df: pd.DataFrame, program: str = "published", drop: bool = True
    ) -> dict[str, np.ndarray]:
        d = df.reset_index(drop=True)
        s = prepare.site(d)
        p = d[program].astype(str)
        cand = {"trial": d["trial_id"].astype(str), "site": s, "state": state_of(d)}
        if "year" in d.columns:
            y = d["year"].astype(int).astype(str)
            cand |= {"site_year": y + "_" + s, "year": y, "program_year": p + "|" + y}
        if {"harvest", "cutting_interval_days"} <= set(d.columns):
            interval = d["cutting_interval_days"].map(
                lambda x: "unlabelled" if pd.isna(x) else f"{float(x):g}"
            )
            cand["harvest"] = d["trial_id"].astype(str) + "|" + d["harvest"].astype(str) + "|" + interval
        if not drop:
            return {k: v.to_numpy() for k, v in cand.items()}
        out: dict[str, np.ndarray] = {}
        seen: list[np.ndarray] = []
        for name in (n for n in order if n in cand):
            codes = pd.factorize(cand[name])[0]
            k = int(codes.max()) + 1 if len(codes) else 0
            main = {"program_year": "year"}.get(name)
            few = main is not None and cand[main].nunique() < prepare.RANDOM_MIN_LEVELS
            if (
                few
                or k < prepare.RANDOM_MIN_LEVELS
                or k == len(codes)
                or any(np.array_equal(codes, c) for c in seen)
            ):
                continue
            seen.append(codes)
            out[name] = cand[name].to_numpy()
        return out

    return random_groups


def set_mode(mode: str | None) -> None:
    """Patch `prepare.random_groups` (every caller looks it up on the module) for a state mode."""
    prepare.random_groups = _ORIGINAL_RANDOM_GROUPS if mode is None else _random_groups(ORDERS[mode])


def set_corn_slopes(slopes: tuple[tuple[str, str], ...] | None) -> None:
    """`corn.spec` with `slopes` in its Spec (None: the published D30 slope), for the validation."""
    from pipeline.fit import corn

    orig = getattr(corn.spec, "__wrapped__", corn.spec)
    if slopes is None:
        corn.spec = orig
        return

    def spec(*a, **k):
        return dataclasses.replace(orig(*a, **k), slopes=slopes)

    spec.__wrapped__ = orig
    corn.spec = spec


# ── regions ──

PLAN_SOUTH = {"AL", "AR", "LA", "MS", "TX"}  # the plan's South (TX added: southern, absent from its data)
PLAN_MID = {"DE", "KS", "KY", "MO", "NC", "OK", "TN", "VA"}


def plan_region(state: pd.Series) -> np.ndarray:
    return np.where(state.isin(PLAN_SOUTH), "South", np.where(state.isin(PLAN_MID), "Mid", "North"))


def corn_region(state: pd.Series) -> np.ndarray:
    from pipeline.fit import corn

    return np.where(state.isin(corn.SOUTH), "South", "North")


REGIONS = {"plan (South / Mid / North)": plan_region, "corn split (South / North)": corn_region}


# ── a crop's model, ready to refit ──


@dataclasses.dataclass
class Ctx:
    crop: str
    form: str  # which form (soybean foliar has two)
    rows: pd.DataFrame
    X: pd.DataFrame
    S: object  # SamplingCov
    random: list[str]
    slopes: tuple[tuple[str, str], ...]
    het: bool
    cuts: list[float]
    labels: list[str]
    by: tuple[str, ...]
    class_design: dict[str, list[np.ndarray]]  # program → per class, the mean design over its environments
    published_reml: float | None = None


def _class_severities(rows: pd.DataFrame, by, cuts) -> list[np.ndarray]:
    env = rows.groupby(list(by), dropna=False)["severity_check"].mean().to_numpy(float)
    code = response.class_codes(env, cuts)
    return [env[code == j] for j in range(len(cuts) + 1)]


@cache
def context(crop: str, form: str = "published") -> Ctx:
    set_mode(None)
    set_corn_slopes(None)
    if crop in ("corn", "soybean"):
        from pipeline.fit import corn, soybean

        mod = corn if crop == "corn" else soybean
        pub = mod.published_model(gradients=False)
        rows = pub.rows
        X = pub.spec.design(rows).reindex(columns=list(pub.fit.fixed))
        S = prepare.benefit_sampling_cov(rows, variance="moderated")
        cd = {}
        for p in pub.programs:
            cd[p] = []
            for sev in pub.classes.severities:
                sev = np.asarray(sev, float)
                frame = pd.DataFrame(
                    {
                        **{k: np.full(len(sev), v) for k, v in pub.spec.defaults.items()},
                        pub.spec.severity_input: sev,
                    }
                )
                cd[p].append(pub.design_at(p, frame).mean(0) if len(sev) else np.full(X.shape[1], np.nan))
        return Ctx(crop, form, rows, X, S, list(pub.spec.random), tuple(pub.spec.slopes), True,
                   list(pub.spec.cuts), list(pub.spec.labels), tuple(pub.spec.by), cd, float(pub.fit.reml))  # fmt: skip
    if crop == "soybean-foliar":
        from pipeline.fit import yield_model
        from pipeline.fit.explore import soybean_foliar as sf
        from pipeline.fit.theta import fit_theta

        all_rows, _, nc = sf.build_rows()
        flagged = set(nc.loc[nc["flagged"], "trial_id"]) if len(nc) else set()
        rows = all_rows[~all_rows["trial_id"].isin(flagged)]
        d = prepare.describe(rows)
        rows = rows[rows["published"].isin(list(d.index[d["publish"]]))].reset_index(drop=True)
        if form.endswith(ODD_OUT):  # DI46's two odd southern trials out (a sensitivity)
            rows = rows[~rows["trial_id"].isin(sf.ODD)].reset_index(drop=True)
        if form.startswith("pressure-free"):
            rows = rows.reset_index(drop=True)
            X = sf.design(rows, "i")
            het, random = False, ["intercept"]
            theta = None
        else:
            rated = rows[rows["severity_check"].notna()].reset_index(drop=True)
            theta = fit_theta(rated, program="published").table["theta"].dropna()
            rated = rated[rated["published"].isin(theta.index)].reset_index(drop=True)
            rows = yield_model.api_covariates(rated, theta)
            X = sf.design(rows, "linear")
            het, random = True, ["intercept", TERM]
        S = prepare.benefit_sampling_cov(rows, variance="moderated", heterogeneity=het)
        cuts, labels = list(sf.CUTS), list(sf.LABELS)
        sevs = _class_severities(rows.dropna(subset=["severity_check"]), ("trial_id",), cuts)
        cd = {}
        for p in sorted(rows["published"].unique()):
            cd[p] = []
            for sev in sevs:
                if not len(sev):
                    cd[p].append(np.full(X.shape[1], np.nan))
                elif theta is None:
                    cd[p].append(np.array([1.0]))
                else:
                    cd[p].append(np.array([1.0, float(np.mean((1 - theta[p]) * sev / 100))]))
        return Ctx(crop, form, rows, X, S, random, (), het, cuts, labels, ("trial_id",), cd)
    raise ValueError(crop)


def fit(ctx: Ctx, extra: dict[str, np.ndarray] | None = None, method: str = "REML", slopes=None):
    """The ctx's model under the current state mode, with `extra` fixed columns."""
    X = ctx.X.copy()
    for k, v in (extra or {}).items():
        X[k] = v
    groups = prepare.random_groups(ctx.rows)
    labels = prepare.random_groups(ctx.rows, drop=False)
    sl = {f"{g} × {c}": (labels[g], c) for g, c in (ctx.slopes if slopes is None else slopes)}
    return fit_meta(X, ctx.rows["yield_benefit"], ctx.rows["published"], ctx.random, ctx.S, groups,
                    cov="diagonal", het=ctx.het, slopes=sl, method=method)  # fmt: skip


def _components(f) -> list[dict]:
    return [
        {"component": r.component, "sd": float(r.sd), "boundary": bool(r.boundary)}
        for r in f.components.itertuples()
    ]


def _class_field_sd(ctx: Ctx, f) -> list[dict]:
    sev_rows = (
        ctx.rows.groupby(list(ctx.by), dropna=False)["severity_check"].transform("mean").to_numpy(float)
    )
    code = response.class_codes(sev_rows, ctx.cuts)
    slope = np.zeros(len(ctx.rows))
    for g, (_, col) in f.slope_labels.items():
        slope = slope + f.slope_var[g] * f.X[:, f.fixed.index(col)] ** 2
    out = []
    for j, (lab, sev) in enumerate(
        zip(
            ctx.labels,
            _class_severities(ctx.rows.dropna(subset=["severity_check"]), ctx.by, ctx.cuts),
            strict=True,
        )
    ):
        sel = code == j
        base = float(np.sqrt(np.mean(f.field_sd_at(sev) ** 2))) if len(sev) else np.nan
        sp = float(slope[sel].mean()) if sel.any() else np.nan
        out.append(
            {
                "class": lab,
                "environments": len(sev),
                "field_sd": base,
                "total_sd": float(np.sqrt(base**2 + sp)),
            }
        )
    return out


def _calibration(ctx: Ctx, f, extra=None) -> dict:
    X = ctx.X.copy()
    for k, v in (extra or {}).items():
        X[k] = v
    rated = ctx.rows["severity_check"].notna().to_numpy()
    cal = response.calibration(f, ctx.rows[rated], X[rated], ctx.cuts, ctx.labels, by=ctx.by)
    return {
        "passed": cal.passed,
        "p": cal.p,
        "failures": cal.failures,
        "classes": cal.classes[["class", "environments", "observed", "predicted", "gap", "se"]].to_dict(
            "records"
        ),
    }


def _cr2(ctx: Ctx, f) -> dict:
    V = f.marginal_cov()
    cl = robust._clusters(ctx.rows) | {"state": state_of(ctx.rows).to_numpy()}
    out = {}
    for name, lab in cl.items():
        rb = robust.cr2(f.X, f.y, V, lab)
        out[name] = {
            t: {
                "ratio": float(np.sqrt(rb.cov_cr2[i, i] / rb.cov_model[i, i])),
                "df": float(rb.df(np.eye(len(f.fixed))[i])),
            }
            for i, t in enumerate(f.fixed)
        } | {"clusters": int(pd.Series(lab).nunique())}
    return out


# ── jobs ──


def job_structure(crop: str, form: str, variant: str) -> dict:
    t0 = time.time()
    ctx = context(crop, form)
    v = VARIANTS[crop][variant]
    set_mode(v["mode"])
    f = fit(ctx, slopes=v.get("slopes"))
    lo = response.loto(f)
    groups = {k: int(pd.Series(x).nunique()) for k, x in prepare.random_groups(ctx.rows).items()}
    out = {
        "kind": "structure",
        "crop": crop,
        "form": form,
        "variant": variant,
        "groupings": groups,
        "slopes": [list(s) for s in (ctx.slopes if v.get("slopes") is None else v["slopes"])],
        "reml": float(f.reml),
        "published_reml": ctx.published_reml,
        "beta": {t: float(f.beta[t]) for t in f.fixed},
        "se": {t: float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed},
        "components": _components(f),
        "het_b": f.het_b,
        "field_sd": float(f.field_sd),
        "loto": {"log_score": lo.log_score, "z2_mean": lo.z2_mean},
        "_loto_trials": lo.per_trial[["trial", "log_score"]].to_dict("list"),
        "calibration": _calibration(ctx, f),
        "class_field_sd": _class_field_sd(ctx, f),
        "cr2": _cr2(ctx, f),
    }
    set_mode(None)
    out["seconds"] = time.time() - t0
    return out


def region_tests(ctx: Ctx) -> dict[str, dict[str, np.ndarray]]:
    st = state_of(ctx.rows)
    out = {}
    for rname, fn in REGIONS.items():
        reg = pd.Series(fn(st))
        if reg.nunique() < 2:
            continue
        ind = response.indicators(reg, "North", "region: ")
        out[f"{rname}: intercept"] = ind
        if TERM in ctx.X.columns:
            dd = ctx.X[TERM].to_numpy(float)
            out[f"{rname}: intercept + slope"] = ind | {f"{k} × {TERM}": v * dd for k, v in ind.items()}
    return out


def _class_preds(ctx: Ctx, f, terms: dict[str, np.ndarray] | None, region_rows: dict | None) -> dict:
    """Per class: the mean over programs of the class mixture's prediction, per region (or pooled)."""
    out = {}
    progs = [p for p in f.programs if p in ctx.class_design]
    base_cols = list(ctx.X.columns)
    regions = {"pooled": {}} if not terms else region_rows
    for rname, ind in regions.items():
        per = []
        for j in range(len(ctx.labels)):
            vals = []
            for p in progs:
                xb = ctx.class_design[p][j]
                if not np.isfinite(xb).all():
                    continue
                b = f.coefficients.loc[p]
                v = float(xb @ b[base_cols].to_numpy())
                for k, on in ind.items():  # region columns
                    v += on * float(b[k])
                    if f"{k} × {TERM}" in b.index:
                        v += on * float(b[f"{k} × {TERM}"]) * float(xb[base_cols.index(TERM)])
                vals.append(v)
            per.append(float(np.mean(vals)) if vals else np.nan)
        out[rname] = per
    return out


def job_moderators(crop: str, form: str, mode: str | None) -> dict:
    t0 = time.time()
    ctx = context(crop, form)
    set_mode(mode)
    tests = region_tests(ctx)
    base_ml = fit(ctx, method="ML")
    base = fit(ctx)
    base_lo = response.loto(base)
    res = {"kind": "moderators", "crop": crop, "form": form, "mode": mode, "tests": [],
           "base": {"reml": float(base.reml), "ml_aic": float(base_ml.aic), "field_sd": float(base.field_sd),
                    "components": _components(base), "class_preds": _class_preds(ctx, base, None, None)}}  # fmt: skip
    for name, terms in tests.items():
        ml = fit(ctx, terms, method="ML")
        f = fit(ctx, terms)
        lo = response.loto(f)
        gain, se, unscored = lo.diff(base_lo)
        d_aic = float(ml.aic - base_ml.aic)
        adopted = bool(gain >= response.TIE_SE * se and d_aic <= -response.AIC_MARGIN)
        levels = sorted({k.split("region: ")[1] for k in terms if "×" not in k})
        region_rows = {"North": {}} | {lv: {f"region: {lv}": 1.0} for lv in levels}
        res["tests"].append(
            {
                "test": name,
                "terms": len(terms),
                "d_aic": d_aic,
                "lr": float(base_ml.reml - ml.reml),
                "loto_gain": gain,
                "loto_gain_se": se,
                "loto_unscored": unscored,
                "adopted": adopted,
                "estimates": {t: (float(f.beta[t]), float(np.sqrt(f.cov_beta.loc[t, t]))) for t in terms},
                "field_sd": float(f.field_sd),
                "heterogeneity_explained": float(1 - f.field_sd**2 / base.field_sd**2),
                "components": _components(f),
                "calibration": _calibration(ctx, f, terms),
                "class_preds": _class_preds(ctx, f, terms, region_rows),
            }
        )
    set_mode(None)
    res["seconds"] = time.time() - t0
    return res


def job_validation(crop: str, variant: str) -> dict:
    t0 = time.time()
    from pipeline import validate

    v = VARIANTS[crop][variant]
    set_mode(v["mode"])
    set_corn_slopes(v.get("slopes") if crop == "corn" else None)
    res = validate.run_crop(crop)
    set_mode(None)
    set_corn_slopes(None)
    j = res["judgement"]
    return {
        "kind": "validation",
        "crop": crop,
        "variant": variant,
        "verdict": j["verdict"],
        "failed": j["failed"],
        "spread_all": res["spread_all"][0],
        "brier_all": res["brier_all"][0],
        "chance_by_class": res["chance_by_class"],
        "reliability": res["reliability"],
        "year_test": res["year_test"],
        "seconds": time.time() - t0,
    }


def raw_table(crop: str, form: str) -> dict:
    """The raw check: per region × class, trials, states and the mean of trial-mean benefits; per state."""
    ctx = context(crop, form)
    r = ctx.rows.assign(_state=state_of(ctx.rows).to_numpy())
    t = r.groupby("trial_id").agg(
        state=("_state", "first"), b=("yield_benefit", "mean"), sev=("severity_check", "mean")
    )
    t["class"] = [
        ctx.labels[c] if np.isfinite(s) else "not rated"
        for c, s in zip(response.class_codes(t["sev"].fillna(-1).to_numpy(), ctx.cuts), t["sev"], strict=True)
    ]
    out = {
        "states": t.groupby("state")
        .agg(trials=("b", "size"), mean_benefit=("b", "mean"))
        .reset_index()
        .to_dict("records")
    }
    for rname, fn in REGIONS.items():
        t["region"] = fn(t["state"])
        g = t.groupby(["region", "class"]).agg(
            trials=("b", "size"), states=("state", "nunique"), mean_benefit=("b", "mean"), se=("b", "sem")
        )
        tot = t.groupby("region").agg(
            trials=("b", "size"), states=("state", "nunique"), mean_benefit=("b", "mean"), se=("b", "sem")
        )
        tot["class"] = "all"
        out[rname] = pd.concat([g.reset_index(), tot.reset_index()]).to_dict("records")
        out[rname + " states"] = {k: sorted(v) for k, v in t.groupby("region")["state"].unique().items()}
    return out


def _run(job):
    kind, args = job
    return {"structure": job_structure, "moderators": job_moderators, "validation": job_validation}[kind](
        *args
    )


ODD_OUT = ", DI46 out"
FORMS = {
    "corn": ["published"],
    "soybean": ["published"],
    "soybean-foliar": ["pressure-free", "linear", "pressure-free" + ODD_OUT, "linear" + ODD_OUT],
}


def jobs_for(crop: str, loyo: bool = True) -> list:
    out = []
    if crop == "alfalfa":
        return out
    for form in FORMS[crop]:
        if form.endswith(ODD_OUT):  # the sensitivity: the region test with state only
            out.append(("moderators", (crop, form, "add")))
            continue
        for v in VARIANTS[crop]:
            out.append(("structure", (crop, form, v)))
        if crop != "soybean":  # white mold: region is not definable (one region)
            out += [("moderators", (crop, form, None)), ("moderators", (crop, form, "add"))]
    if loyo and crop in ("corn", "soybean"):
        out += [("validation", (crop, v)) for v in VARIANTS[crop]]
    return out


# ── output ──


def _pct(x, se=None, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return ""
    return f"{100 * x:.{d}f}" + (f" ± {100 * se:.{d}f}" if se is not None else "")


def alfalfa_note() -> str:
    d = pd.read_csv(ingest.BUILD / "alfalfa" / "trials.csv", usecols=["trial_id", "state"])
    st = d.groupby("state")["trial_id"].nunique().to_dict()
    sites = prepare.site(d.drop_duplicates("trial_id")).value_counts().to_dict()
    return "\n".join(
        [
            "# Alfalfa: state and region (exploratory)",
            "",
            "Module docstring: `pipeline/fit/explore/state_region.py`.",
            "",
            f"Trials by state in the ingested table: {st}; by site: {sites}.",
            "",
            "Every alfalfa trial is in Wisconsin (13 of the 15 fitted at Arlington, D24), so a state grouping has one "
            "level (under `prepare.RANDOM_MIN_LEVELS` = 5; it would drop out) and every region definition puts every "
            "trial in the North. Neither is identifiable; nothing is fitted. The one-site caution already in the "
            "parameter file is the relevant limit.",
            "",
        ]
    )


def markdown(crop: str, res: list[dict], raw: dict, generated: str) -> str:
    L = [
        f"# {crop}: state as a random intercept, region as a moderator (exploratory)",
        "",
        f"Generated {generated} by `pipeline/fit/explore/state_region.py` (module docstring: method). Benefits in "
        "points (% of the non-treated yield). REML only; nothing here is published.",
        "",
    ]
    # raw
    L += [
        "## Raw check: trials by state",
        "",
        md_table(
            pd.DataFrame(raw[next(iter(raw))]).assign(
                mean_benefit=lambda d: (100 * d["mean_benefit"]).round(2)
            )
        ),
        "",
    ]
    for rname in REGIONS:
        if rname not in raw:
            continue
        t = pd.DataFrame(raw[rname])
        t["mean_benefit"] = (100 * t["mean_benefit"]).round(2)
        t["se"] = (100 * t["se"]).round(2)
        L += [
            f"**{rname}**: states {raw[rname + ' states']}",
            "",
            "Mean of trial-mean benefits (points), each trial once:",
            "",
            md_table(t),
            "",
        ]
    for form in FORMS.get(crop, []):
        S = [r for r in res if r["kind"] == "structure" and r["form"] == form]
        if not S:
            continue
        base = next(r for r in S if r["variant"] == "published")
        bt = pd.DataFrame(base["_loto_trials"]).set_index("trial")["log_score"]
        L += [f"## State as a random intercept ({form} form)", ""]
        if base["published_reml"] is not None:
            L += [
                f"Published structure REML here {base['reml']:.3f}; the published model's own fit {base['published_reml']:.3f} (must agree).",
                "",
            ]
        rows = []
        for r in S:
            lt = pd.DataFrame(r["_loto_trials"]).set_index("trial")["log_score"]
            diff = (lt - bt.reindex(lt.index)).dropna()
            d = base["reml"] - r["reml"]
            k = 1 if r["variant"] == "+ state" else 0
            comps = {c["component"]: c for c in r["components"]}

            def sd(name, comps=comps):
                c = next(
                    (v for kk, v in comps.items() if kk.split(" (")[0] == name or kk.startswith(name)), None
                )
                return f"{100 * c['sd']:.2f}" + ("*" if c["boundary"] else "") if c else "—"

            terms = list(r["beta"])
            rows.append(
                {
                    "variant": r["variant"],
                    "groupings": ", ".join(f"{g} {n}" for g, n in r["groupings"].items()),
                    "Δ REML": f"{-d:+.2f}" if r["variant"] != "published" else "",
                    "p (boundary LRT)": f"{mixture_p(d, k):.3g}" if k else "",
                    "state SD": sd("state"),
                    "site SD": sd("site"),
                    "site-year SD": sd("site_year"),
                    "trial SD": sd("trial"),
                    "year SD": sd("year"),
                    **{t: f"{r['beta'][t]:.4f} ± {r['se'][t]:.4f}" for t in terms},
                    "LOTO vs published": f"{diff.sum():+.1f} ± {np.sqrt(len(diff)) * diff.std(ddof=1):.1f}"
                    if r["variant"] != "published"
                    else "",
                    "calibration": ("pass" if r["calibration"]["passed"] else "FAIL")
                    + f" (p {r['calibration']['p']:.2f})",
                }
            )
        L += [
            md_table(pd.DataFrame(rows)),
            "",
            "SDs in points at the mean severity; * at REML's boundary. Every component:",
            "",
        ]
        comp = pd.DataFrame(
            {
                r["variant"]: {
                    c["component"]: f"{c['sd']:.4f}" + ("*" if c["boundary"] else "") for c in r["components"]
                }
                for r in S
            }
        ).fillna("")
        L += [md_table(comp.reset_index().rename(columns={"index": "component"})), ""]
        L += [
            "Calibration gaps by class (observed − predicted, points, SE) and field SD (points, with any slope's part):",
            "",
        ]
        rows = []
        for r in S:
            for c, fs in zip(r["calibration"]["classes"], r["class_field_sd"], strict=True):
                rows.append({"variant": r["variant"], "class": c["class"], "environments": c["environments"],
                             "gap": f"{100 * c['gap']:+.2f} ({100 * c['se']:.2f})" if c["environments"] > 1 else "",
                             "field SD": f"{100 * fs['total_sd']:.2f}" if np.isfinite(fs["total_sd"]) else ""})  # fmt: skip
        L += [md_table(pd.DataFrame(rows)), ""]
        L += ["CR2 / model SE (Satterthwaite df; clusters), on each variant's own V:", ""]
        rows = []
        for r in S:
            for t in r["beta"]:
                rows.append(
                    {
                        "variant": r["variant"],
                        "term": t,
                        **{
                            cl: f"{v[t]['ratio']:.2f} ({v[t]['df']:.0f}; {v['clusters']})"
                            for cl, v in r["cr2"].items()
                        },
                    }
                )
        L += [md_table(pd.DataFrame(rows)), ""]
    Vd = [r for r in res if r["kind"] == "validation"]
    if Vd:
        L += ["## Leave-one-year-out validation (rules frozen as published; the structure patched)", ""]
        rows = []
        for r in Vd:
            ch = pd.DataFrame(r["chance_by_class"])
            ch = ch[ch["class"] != "all"]
            rel = pd.DataFrame(r["reliability"])
            rel = rel[rel["judged"]] if len(rel) else rel
            rows.append(
                {
                    "variant": r["variant"],
                    "verdict": r["verdict"] + (f" ({', '.join(r['failed'])})" if r["failed"] else ""),
                    "cover 95 / 80": f"{r['spread_all']['cover95']:.3f} / {r['spread_all']['cover80']:.3f}",
                    "Brier skill": f"{r['brier_all']['skill']:.4f}",
                    "chance gap by class": ", ".join(f"{g:+.2f}" for g in ch["gap"]),
                    "year test p": f"{r['year_test']['p']:.2f}",
                    "bins missed": ", ".join(rel.loc[rel["misses"], "bin"]) if len(rel) else "",
                }
            )
        L += [md_table(pd.DataFrame(rows)), ""]
    M = [r for r in res if r["kind"] == "moderators"]
    if not M:
        L += ["## Region as a moderator", "", "Not tested: every trial in these rows is in one region under both "
              "definitions (the states are listed above), so a region term is not definable.", ""]  # fmt: skip
    if M:
        L += ["## Region as a moderator (MODERATOR_RULE: LOTO gain ≥ 2 paired SE and ML ΔAIC ≤ −4)", ""]
        rows = []
        for r in M:
            for t in r["tests"]:
                rows.append(
                    {
                        "form": r["form"],
                        "structure": "published + state" if r["mode"] == "add" else "published",
                        "test": t["test"],
                        "ΔAIC": f"{t['d_aic']:+.1f}",
                        "LOTO gain": f"{t['loto_gain']:+.1f} ± {t['loto_gain_se']:.1f}",
                        "adopted": "yes" if t["adopted"] else "no",
                        "estimates (points; slope terms per unit of the term)": "; ".join(
                            f"{k.replace('region: ', '')} {100 * e:+.2f} ± {100 * s:.2f}"
                            if "×" not in k
                            else f"{k.replace('region: ', '')} {e:+.3f} ± {s:.3f}"
                            for k, (e, s) in t["estimates"].items()
                        ),
                        "het. explained": f"{t['heterogeneity_explained']:+.2f}",
                        "calibration p": f"{t['calibration']['p']:.2f}",
                    }
                )
        L += [md_table(pd.DataFrame(rows)), ""]
        L += [
            "Class predictions (mean over programs of each class mixture, points): pooled fit vs each region's:",
            "",
        ]
        rows = []
        for r in M:
            struct = "published + state" if r["mode"] == "add" else "published"
            rows.append(
                {
                    "form": r["form"],
                    "structure": struct,
                    "fit": "pooled",
                    "region": "all",
                    **{
                        lab: _pct(v)
                        for lab, v in zip(
                            context_labels(crop), r["base"]["class_preds"]["pooled"], strict=False
                        )
                    },
                }
            )
            for t in r["tests"]:
                for reg, vals in t["class_preds"].items():
                    rows.append(
                        {
                            "form": r["form"],
                            "structure": struct,
                            "fit": t["test"],
                            "region": reg,
                            **{lab: _pct(v) for lab, v in zip(context_labels(crop), vals, strict=False)},
                        }
                    )
        L += [md_table(pd.DataFrame(rows)), ""]
    return "\n".join(L)


LABELS_CACHE: dict[str, list[str]] = {}


def context_labels(crop: str) -> list[str]:
    return LABELS_CACHE.get(crop, [])


def render(crops: list[str]) -> None:
    """Rewrite each crop's state_region.md from its state_region.json (no refits)."""
    from pipeline.fit import corn, soybean
    from pipeline.fit.explore import soybean_foliar as sf

    for c in crops:
        if c == "alfalfa":
            (ingest.BUILD / c / "state_region.md").write_text(alfalfa_note())
            continue
        LABELS_CACHE[c] = {"corn": corn.CLASS_LABELS, "soybean": soybean.CLASS_LABELS}.get(c, sf.LABELS)
        d = json.loads((ingest.BUILD / c / "state_region.json").read_text())
        (ingest.BUILD / c / "state_region.md").write_text(
            _document(c, d["results"], d["raw"], d["generated"])
        )
        print(ingest.BUILD / c / "state_region.md")


def _document(c: str, res: list[dict], raw: dict, generated: str) -> str:
    md = [markdown(c, res, raw[FORMS[c][0]], generated)]
    if c == "soybean-foliar":  # the linear form's rated rows' raw table too
        md.append("## Raw check on the rated rows (the linear form's)\n")
        for rname in REGIONS:
            t = pd.DataFrame(raw["linear"][rname])
            t["mean_benefit"] = (100 * t["mean_benefit"]).round(2)
            t["se"] = (100 * t["se"]).round(2)
            md += [f"**{rname}**", "", md_table(t), ""]
    return "\n".join(md)


def main(argv: list[str]) -> None:
    if "--render" in argv:
        render([a for a in argv if not a.startswith("--")] or list(CROPS))
        return
    loyo = "--no-loyo" not in argv
    crops = [a for a in argv if not a.startswith("--")] or list(CROPS)
    generated = time.strftime("%Y-%m-%d %H:%M")
    jobs = [j for c in crops for j in jobs_for(c, loyo)]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(_run, j): j for j in jobs}
        raws = {}
        for c in crops:
            if c == "alfalfa":
                continue
            raws[c] = {f: ex.submit(raw_table, c, f) for f in FORMS[c]}
        results = []
        for fu, j in futs.items():
            r = fu.result()
            print(f"{time.time() - t0:5.0f} s  {j[0]} {j[1]}  ({r['seconds']:.0f} s)", flush=True)
            results.append(r)
        raws = {c: {f: fu.result() for f, fu in d.items()} for c, d in raws.items()}
    for c in crops:
        out = ingest.BUILD / c
        out.mkdir(parents=True, exist_ok=True)
        if c == "alfalfa":
            (out / "state_region.md").write_text(alfalfa_note())
            (out / "state_region.json").write_text(json.dumps({"crop": c, "identifiable": False}, indent=1))
            continue
        from pipeline.fit import corn, soybean
        from pipeline.fit.explore import soybean_foliar as sf

        LABELS_CACHE[c] = {"corn": corn.CLASS_LABELS, "soybean": soybean.CLASS_LABELS}.get(c, sf.LABELS)
        res = [r for r in results if r["crop"] == c]
        (out / "state_region.md").write_text(_document(c, res, raws[c], generated))
        (out / "state_region.json").write_text(
            json.dumps(
                _jsonable({"generated": generated, "raw": raws[c], "results": res}), indent=1, default=str
            )
        )
        print(out / "state_region.md")
    print(f"total {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
