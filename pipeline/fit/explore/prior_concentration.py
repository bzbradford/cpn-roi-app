"""The prior's Dirichlet concentration, judged leave-one-year-out (work plan `docs/plans/20261217-adoption-rules.md`,
package 6, analysis 7; D23; `docs/plans/20261217-statistics-plan-review.md` §5.4 and §11's "the prior adds no
variance"). Exploratory: nothing is published.

    uv run --group bayes python -m pipeline.fit.explore.prior_concentration [crop ...] [--workers N]
    uv run --group bayes python -m pipeline.fit.explore.prior_concentration --render   # the .md from the .json
    → pipeline/build/<crop>/prior_concentration.{json,md}, pipeline/build/prior_concentration.md

**The question.** The Bayesian model (`pipeline/fit/bayes.py`, D23) puts one half-normal prior on the design
groupings' total SD and splits its variance among them by shares ~ Dirichlet(0.5, …, 0.5)
(`bayes.SHARE_CONCENTRATION`). A concentration under 1 favours a few groupings carrying most of the variance; 1
is uniform on the simplex; 2 spreads the total more evenly, so a grouping the data cannot estimate takes a
larger share. Where REML puts a grouping at its boundary, the prior still widens the spread (white mold's
field SD 1.97× REML's at no disease). Does a concentration of 1 or 2, or a posterior without the groupings
REML puts at zero, predict held-out years better?

**The rule** (`RULE`, verbatim below) was written and committed before any variant was run on real data; the
report names that commit (`rule_record`: the commit that added this file, and whether `RULE` is unchanged
since).

**Design.** The folds, held-out rows, classes and environments of `validate.run_crop` (the published model's
setup, `validate.setup`, on the published scale; the moderation trend frozen as validate freezes it). Per
held-out year: the published model refitted by REML on the other years (`Setup.model`: θ on the training
years, D22's groupings by its rule on the training rows, V₀), then the Bayesian problem built from that fit
(`fold_problem`: the fit's rows, fixed and random columns, groupings, V₀ with the severity covariate, random
slopes; its REML refit is checked against the fold's fit) and sampled once per variant with the published
seed and sampler (`publish.SEED`, `publish.SAMPLER`, 4 chains, target acceptance 0.99). On all the rows the
crop's published Bayesian problem (`bayes.load`, as `publish` builds it) is sampled per variant, and its
posterior summarised and served through `publish.build` and `publish.served` (the service's own numbers).

**A held-out trial's prediction** is the posterior predictive for a new field, a mixture over the draws of
N(m_s, Σ_s) over the trial's rows: m_s the row's design (its own covariates, θ the fold's; a program absent
from training gets the pooled θ, as validate) times the program's β + u_p (absent: β, with a new deviation
~ N(0, σ_p²) shared by its rows); Σ_s the groupings' variances (every level new, as validate and the API take a
field), each scaled by the heterogeneity function at the row's unit severity, the residual heterogeneity, the
random slopes' σ_s² x x', the new program's deviation; plus, common to every variant, θ's delta-method
covariance from the fold's REML fit (`theta_covariance`, the same computation as `validate.predict_heldout`,
checked against its diagonal) and the rows' V₀. Scores (`score_trials`): the trial's log density (log mean over
draws, exact given the draws) on the proportion scale (minus Σ ln(1 + y) on the log scale, as validate);
per row the PIT, mean over draws of Φ((y − m_s)/√Σ_s,ii), so a row is inside the central 80% (95%) interval of
the mixture when its PIT is in [0.10, 0.90] ([0.025, 0.975]); and z = (y − E)/√Var with the mixture's moments,
on the model's scale. The fold's REML predictions (`validate.predict_heldout`, the published validation's
own) are scored beside them as a reference; their summed log density equals `validation.json`'s.
"""

from __future__ import annotations

import pipeline.fit  # noqa: F401  (caps BLAS threads before numpy loads)

# isort: split
import argparse
import dataclasses
import json
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logsumexp, ndtr

from pipeline.fit import prepare
from pipeline.fit import published as pm

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / "pipeline" / "build"
HERE = Path(__file__).resolve().relative_to(ROOT)
CROPS = ("alfalfa", "soybean", "corn")  # the order to run in: corn, the slowest, last

# ── the rule, set before the results ──

INCUMBENT = "incumbent (0.5)"
DROP = "no unidentified levels"
VARIANTS = {INCUMBENT: 0.5, "concentration 1": 1.0, "concentration 2": 2.0, DROP: 0.5}
CHALLENGERS = ("concentration 1", "concentration 2")  # the variants the rule can adopt
GAIN_SE = 2.0  # a challenger gains (loses) when its summed log-density gain is ≥ 2 paired SE (≤ −2)
COVER_95_OK = (0.90, 0.99)  # a class's 95% coverage outside this is reported (not a reason to adopt)
COVER_MIN_ENVS = 5  # ... in a class with at least this many held-out environments
PIT_80 = (0.10, 0.90)
PIT_95 = (0.025, 0.975)

RULE = (
    "Variants: the incumbent, Dirichlet concentration 0.5 on the groupings' shares of their total variance "
    "(D23); the challengers, concentration 1 and 2; and 'no unidentified levels': per fold, the groupings whose "
    "REML variance on the fold's training rows is at the boundary (`MetaFit.components`' boundary flag) dropped "
    "from the Bayesian model, concentration 0.5 for the rest. The last is reported only: D22 and D23 rejected "
    "choosing the structure on the data, so it cannot be adopted by this analysis. "
    "Crops: the three published ones, corn, soybean (white mold) and alfalfa, on their current exports, "
    "published structures and published scales (D37). "
    "Design: leave-one-year-out with validate.run_crop's folds and held-out rows; for each held-out year the "
    "published model refitted by REML on the other years, then the Bayesian model for each variant on those "
    "rows, the published seed and sampler (publish.SEED, publish.SAMPLER: 4 chains, 2000 warm-up, 2000 draws, "
    "target acceptance 0.99). Each held-out row is predicted from the posterior predictive for a new field "
    "(the program's coefficients, the groupings' and residual heterogeneity at the row's severity, random "
    "slopes, θ's delta-method covariance from the fold's REML fit, and the row's sampling variance V₀), a "
    "trial's rows jointly. "
    "Metrics: per held-out trial the log predictive density of its rows on the proportion scale (with the "
    "Jacobian on the log scale); each variant's difference from the incumbent summed over trials, with the "
    "paired SE over trials (√n · SD of the per-trial differences); 80% and 95% interval coverage and mean z² "
    "by pressure class (the crop's classes), with binomial SEs; and the full-data posterior's field SD at each "
    "class and the served numbers at the defaults (expected net and chance to break even per program, "
    "publish.served) under each variant, for materiality. "
    "Convergence: publish.CONVERGENCE (max split R-hat ≤ 1.01, min ESS ≥ 400, no divergences) over the "
    "published quantities; a fold that fails is reported and kept in the scores, and the comparison is also "
    "shown without its trials. "
    "Decision: the incumbent (0.5) stays unless a challenger (1 or 2) gains ≥ 2 paired SE in held-out log "
    "density in at least one crop and loses by less than 2 paired SE in each other crop. If both challengers "
    "qualify, both are reported and the maintainer chooses. A class with ≥ 5 held-out environments where the "
    "incumbent's 95% coverage is below 0.90 (or above 0.99) and the challenger's is within [0.90, 0.99] is "
    "reported as such for the maintainer, but is not by itself a reason to adopt. Whatever the result, the "
    "outcome is a recommendation; any change becomes a decision recorded by the maintainer, then a republish "
    "of every crop. "
    "Set 2026-12-18, before any variant was run on real data."
)


def rule_record() -> dict:
    """The commit that added this file (the rule's), and whether `RULE` reads the same in it."""
    try:
        first = subprocess.run(
            ["git", "log", "--diff-filter=A", "--format=%h %cI", "--", str(HERE)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.split()  # fmt: skip
        if not first:
            return {"commit": None, "note": "not committed"}
        h, when = first[-2], first[-1]
        src = subprocess.run(
            ["git", "show", f"{h}:{HERE}"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout
        ns: dict = {}
        start = src.index("RULE = (")
        exec(src[start : src.index("\n)\n", start) + 3], ns)  # the constant only
        return {"commit": h, "committed": when, "unchanged": ns["RULE"] == RULE}
    except (subprocess.CalledProcessError, ValueError, KeyError) as e:
        return {"commit": None, "note": f"could not read the rule's commit: {e}"}


# ── the pieces ──


def fold_problem(pub: pm.Published):
    """The Bayesian problem of a REML fit of the published model (`bayes._linear_crop` / `_alfalfa`'s, built
    from the fit itself): its rows, fixed and random columns, groupings by D22's rule on those rows, V₀ and
    random slopes."""
    from pipeline.fit import bayes

    rows = pub.rows.reset_index(drop=True)
    fixed = list(pub.fit.fixed)
    return bayes.Problem(
        design=pub.spec.design(rows).reset_index(drop=True)[fixed],
        y=rows["yield_benefit"].to_numpy(float),
        programs=rows["published"].to_numpy(),
        random=list(pub.fit.random),
        groups=prepare.random_groups(rows),
        sampling=pub.fit.V0,
        slopes=dict(pub.fit.slope_labels),
    )


def boundary_groups(fit) -> list[str]:
    """The groupings REML puts at the boundary (`MetaFit.components`)."""
    comp = fit.components.set_index("component")
    return [g for g in fit.group_var if g in comp.index and bool(comp.loc[g, "boundary"])]


def variant_problem(prob, fit, variant: str):
    """(the problem, the groupings dropped) for a variant: `DROP` leaves out the groupings at REML's boundary."""
    if variant != DROP:
        return prob, []
    at0 = [g for g in boundary_groups(fit) if g in prob.groups]
    return dataclasses.replace(prob, groups={g: v for g, v in prob.groups.items() if g not in at0}), at0


def variant_priors(prob, variant: str):
    from pipeline.fit import bayes

    return dataclasses.replace(bayes.default_priors(prob), concentration=VARIANTS[variant])


def convergence(post, prob, programs: list[str]) -> dict:
    """`bayes.posterior_summary`'s diagnostics (the published quantities) against `publish.CONVERGENCE`."""
    from pipeline import publish
    from pipeline.fit import bayes

    named = {"beta": post.beta, "sd_resid": post.sd_resid, "field_sd": post.field_sd}
    if prob.random:
        named["sd_program"] = post.sd_program
    if prob.groups:
        named["sd_groups"] = post.sd_groups
    levels = set(np.asarray(prob.programs).astype(str))
    for p in programs:
        if p in levels:
            named[f"coef: {p}"] = bayes.coefficients(post, prob, p)
    if post.het_b is not None:
        named["het_b"] = post.het_b
    if post.sd_slopes is not None:
        named["sd_slopes"] = post.sd_slopes
    d = bayes.diagnostics(named)
    out = {
        "max_rhat": float(d["rhat"].max()),
        "min_ess": float(d["ess"].min()),
        "divergences": int(post.divergences),
        "seconds": float(post.seconds),
    }
    c = publish.CONVERGENCE
    out["converged"] = bool(
        out["max_rhat"] <= c["max_rhat"]
        and out["min_ess"] >= c["min_ess"]
        and out["divergences"] <= c["divergences"]
    )
    return out


def theta_covariance(pub: pm.Published, test: pd.DataFrame) -> np.ndarray:
    """θ's delta-method covariance over the held-out rows, as `validate.predict_heldout` computes it (its
    `cov_theta`: through every program's θ, the row's own design and the refitted coefficients), from the
    fold's REML fit. Common to every variant."""
    from pipeline import validate

    f, spec = pub.fit, pub.spec
    fixed = list(f.fixed)
    progs_fit = set(map(str, f.programs))
    test = test.reset_index(drop=True)
    tprogs = test["published"].astype(str).to_numpy()
    theta, theta_var = {}, {}
    for k, tf in pub.thetas.items():
        th = pub.theta[k].copy()
        var = (pub.theta_se[k] ** 2).copy()
        pooled = float(np.exp(tf.mu))
        pooled_var = pooled**2 * (tf.tau**2 + tf.mu_se**2)
        for p in set(tprogs) - set(map(str, th.index)):
            th[p] = pooled
            var[p] = pooled_var
        theta[k], theta_var[k] = th, var

    def design(rows: pd.DataFrame, th: dict[str, pd.Series]) -> np.ndarray:
        return spec.design(spec.covariates(rows, th)).reindex(columns=fixed).fillna(0.0).to_numpy(float)

    Xt = design(test, theta)
    infit = np.array([p in progs_fit for p in tprogs])
    beta = f.beta.to_numpy()
    h = validate.THETA_H
    D, dvar = [], []
    for kk in theta:
        for q in sorted(set(map(str, theta[kk].index)) & (progs_fit | set(tprogs))):
            dv = float(theta_var[kk][q])
            if not np.isfinite(dv) or dv <= 0:
                continue
            up = {m: s.copy() for m, s in theta.items()}
            dn = {m: s.copy() for m, s in theta.items()}
            up[kk][q] += h
            dn[kk][q] -= h
            d = np.zeros(len(test))
            own = tprogs == q
            if own.any():
                dXt = (design(test[own], up) - design(test[own], dn)) / (2 * h)
                b_own = f.coefficients.loc[q].to_numpy() if q in progs_fit else beta
                d[own] += dXt @ b_own
            if q in progs_fit:
                J = (f.coefficients_at(design(pub.rows, up)) - f.coefficients_at(design(pub.rows, dn))) / (
                    2 * h
                )
                for p in set(tprogs[infit]):
                    s = tprogs == p
                    d[s] += Xt[s] @ J.loc[p].to_numpy()
            D.append(d)
            dvar.append(dv)
    D = np.array(D).T if D else np.zeros((len(test), 0))
    return (D * np.asarray(dvar)) @ D.T


def _same(labels: np.ndarray) -> np.ndarray:
    labels = np.asarray(labels).astype(str)
    return (labels[:, None] == labels[None, :]).astype(float)


def score_trials(
    post,
    prob,
    test: pd.DataFrame,
    Xt: np.ndarray,
    C: np.ndarray,
    slope_groups: dict[str, str],
    scale: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(per row: mixture mean, variance, PIT, z; per trial: log density on the proportion scale) of the
    held-out rows `test` (design `Xt`, the problem's fixed order) under the posterior predictive for a new
    field (module docstring). `C`: the covariance common to the variants (θ's and V₀) over the rows;
    `slope_groups`: random slope name → the grouping it is on."""
    y = test["yield_benefit"].to_numpy(float)
    n = len(y)
    beta = post.flat(post.beta)  # S × p
    S = beta.shape[0]
    levels = list(np.unique(np.asarray(prob.programs).astype(str)))
    ri = [prob.fixed.index(c) for c in prob.random]
    u = post.flat(post.u_program)  # S × P × q
    sdp2 = post.flat(post.sd_program) ** 2  # S × q
    sg2 = post.flat(post.sd_groups) ** 2  # S × G
    sr2 = post.flat(post.sd_resid) ** 2  # S
    b = post.flat(post.het_b) if post.het_b is not None else np.zeros(S)
    z = np.log1p(prepare.unit_severity(test) / post.het_k) - post.het_zc
    sc = np.exp(b[:, None] * z[None, :]) if post.het_b is not None else np.ones((S, n))  # S × n
    progs = test["published"].astype(str).to_numpy()
    infit = np.array([p in levels for p in progs])
    mean = beta @ Xt.T  # S × n
    for i in np.flatnonzero(infit):
        mean[:, i] += u[:, levels.index(progs[i]), :] @ Xt[i, ri]
    labels = prepare.random_groups(test, drop=False)
    slopes = list(prob.slopes.items())
    sl2 = post.flat(post.sd_slopes) ** 2 if post.sd_slopes is not None else np.zeros((S, 0))
    rows_out, trials_out = [], []
    for t, idx in test.groupby("trial_id", sort=False).indices.items():
        idx = np.asarray(idx)
        m = len(idx)
        s = sc[:, idx]
        ss = s[:, :, None] * s[:, None, :]
        Sig = np.broadcast_to(C[np.ix_(idx, idx)], (S, m, m)).copy()
        for g, name in enumerate(prob.groups):
            Sig += sg2[:, g, None, None] * ss * _same(labels[name][idx])[None]
        Sig += sr2[:, None, None] * (s[:, :, None] ** 2 * np.eye(m)[None])
        for j, (sname, (_, col)) in enumerate(slopes):
            x = Xt[idx, prob.fixed.index(col)]
            Sig += sl2[:, j, None, None] * (np.outer(x, x) * _same(labels[slope_groups[sname]][idx]))[None]
        new = ~infit[idx]
        if new.any():
            E = _same(progs[idx]) * np.outer(new, new)
            for k, j in enumerate(ri):
                x = Xt[idx, j]
                Sig += sdp2[:, k, None, None] * (np.outer(x, x) * E)[None]
        r = y[idx][None, :] - mean[:, idx]  # S × m
        L = np.linalg.cholesky(Sig)
        w = np.linalg.solve(L, r[:, :, None])[:, :, 0]
        ld = (
            -np.log(np.diagonal(L, axis1=1, axis2=2)).sum(1)
            - 0.5 * m * np.log(2 * np.pi)
            - 0.5 * (w**2).sum(1)
        )
        lds = float(logsumexp(ld) - np.log(S))
        if scale == "log":  # the density of the proportional benefit: the Jacobian of y = e^x − 1
            lds -= float(y[idx].sum())
        trials_out.append({"trial_id": t, "rows": m, "log_density": lds})
        v = np.diagonal(Sig, axis1=1, axis2=2)  # S × m
        mu = mean[:, idx].mean(0)
        var = mean[:, idx].var(0) + v.mean(0)
        pit = ndtr(r / np.sqrt(v)).mean(0)
        for k, i in enumerate(idx):
            rows_out.append(
                {"row": int(i), "mean": float(mu[k]), "var": float(var[k]), "pit": float(pit[k]),
                 "z": float((y[i] - mu[k]) / np.sqrt(var[k]))}
            )  # fmt: skip
    return pd.DataFrame(rows_out).sort_values("row").reset_index(drop=True), pd.DataFrame(trials_out)


# ── the tasks (one per worker) ──

_SETUPS: dict = {}


def _setup(crop: str):
    from pipeline import validate

    if crop not in _SETUPS:
        _SETUPS[crop] = validate.setup(crop)
    return _SETUPS[crop]


def _init_worker() -> None:
    import numpyro

    numpyro.set_host_device_count(4)  # 4 chains in parallel, as `publish` and `bayes` run them


def sampler_settings(draws: int | None = None, warmup: int | None = None) -> dict:
    from pipeline import publish

    return {"warmup": warmup or publish.SAMPLER["warmup"], "draws": draws or publish.SAMPLER["draws"]}


def fold_task(crop: str, year: int, variants: list[str], sampler: dict) -> dict:
    """One held-out year: the REML reference and every variant's scores, convergence and run time."""
    from pipeline import publish, validate
    from pipeline.fit import bayes

    t0 = time.perf_counter()
    st = _setup(crop)
    rows = st.rows
    S_all = prepare.benefit_sampling_cov(rows, variance="moderated", trend=st.trend)
    cls_all = validate.env_class(rows, st.by, st.cuts)
    years = rows["year"].to_numpy()
    tr = years != year
    te = (years == year) & rows["published"].isin(st.published).to_numpy()
    th_rows = None if st.theta_rows is None else st.theta_rows[st.theta_rows["year"] != year]
    with validate.frozen_trend(st.trend):
        pub = st.model(rows[tr].reset_index(drop=True), th_rows)
    test = rows[te].reset_index(drop=True)
    V0 = S_all.subset(te).dense()
    pr, Sigma = validate.predict_heldout(pub, test, V0)
    Ct = theta_covariance(pub, test)
    theta_check = float(np.max(np.abs(np.diag(Ct) - pr["var_theta"].to_numpy()), initial=0.0))
    Xt = pr[[f"x:{c}" for c in pub.fit.fixed]].to_numpy(float)
    ok = np.isfinite(test["yield_benefit"].to_numpy(float))
    test, Xt, pr = test[ok].reset_index(drop=True), Xt[ok], pr[ok].reset_index(drop=True)
    Sigma, C = Sigma[np.ix_(ok, ok)], (Ct + V0)[np.ix_(ok, ok)]
    base = pd.DataFrame(
        {
            "year": year,
            "trial_id": test["trial_id"].to_numpy(),
            "published": test["published"].to_numpy(),
            "class": cls_all[te][ok],
            "env": validate.env_key(test, st.by),
            "y": test["yield_benefit"].to_numpy(float),
        }
    )
    # the published validation's REML predictions, as a reference
    d = test.assign(resid=test["yield_benefit"].to_numpy(float) - pr["pred"].to_numpy())
    ts = validate.trial_log_density(d, Sigma)
    if st.scale == "log":
        jac = d.groupby("trial_id", sort=False)["yield_benefit"].sum()
        ts["log_density"] = ts["log_density"] - ts["trial_id"].map(jac).to_numpy()
    sd = np.sqrt(np.diag(Sigma))
    out = {
        "year": year,
        "rows": base.to_dict("records"),
        "reml": {
            "trials": ts.to_dict("records"),
            "pit": ndtr(d["resid"].to_numpy() / sd).tolist(),
            "z": (d["resid"].to_numpy() / sd).tolist(),
        },
        "theta_check": theta_check,
        "variants": {},
    }
    prob = fold_problem(pub)
    refit = bayes.reml(prob)
    se = np.sqrt(np.array([np.diag(refit.coefficient_cov[p].to_numpy()) for p in refit.programs]))
    out["reml_reproduced_se"] = float(
        np.max(
            np.abs(refit.coefficients.to_numpy() - pub.fit.coefficients.loc[refit.programs].to_numpy()) / se
        )
    )
    out["groups"] = list(prob.groups)
    out["boundary"] = boundary_groups(pub.fit)
    slope_groups = {pm.slope_name(g, c): g for g, c in pub.spec.slopes}
    for v in variants:
        pv, dropped = variant_problem(prob, pub.fit, v)
        post = bayes.sample(pv, variant_priors(pv, v), seed=publish.SEED, **sampler)
        conv = convergence(post, pv, st.published)
        rs, tsv = score_trials(post, pv, test, Xt, C, slope_groups, st.scale)
        out["variants"][v] = {
            "dropped": dropped,
            "convergence": conv,
            "trials": tsv.to_dict("records"),
            "pit": rs["pit"].tolist(),
            "z": rs["z"].tolist(),
            "field_sd_mean_severity": float(np.sqrt((post.flat(post.field_sd) ** 2).mean())),
        }
    out["seconds"] = time.perf_counter() - t0
    return out


def full_task(crop: str, variants: list[str], sampler: dict) -> dict:
    """All the rows: per variant the posterior's field SD at each class, its components, and what the
    service would serve at the defaults (through `publish.build`, as the prior-sensitivity refits)."""
    from cpn_roi.params import load_params, parse_params
    from pipeline import import_legacy, publish, validate
    from pipeline.fit import bayes

    t0 = time.perf_counter()
    cm = bayes.load(crop)
    fit = bayes.reml(cm.prob)
    fj = bayes.fit_json(crop)
    legacy = import_legacy.load(crop)
    published = [p["name"] for p in fj["programs"] if (p.get("data") or {}).get("publish")]
    fitted = {"trials": len(set(cm.prob.groups["trial"])), "rows": len(cm.prob.y)}
    classes = {c["label"]: float(c["representative_severity"]) for c in fj["pressure_classes"]["classes"]}
    # the fold problems are built as the published one: check on all the rows
    st = _setup(crop)
    with validate.frozen_trend(st.trend):
        full_pub = st.model(st.rows, st.theta_rows)
    fp = fold_problem(full_pub)
    same = {
        "design": float(np.max(np.abs(fp.design.to_numpy() - cm.prob.design.to_numpy())))
        if list(fp.design.columns) == list(cm.prob.design.columns) and fp.design.shape == cm.prob.design.shape
        else float("inf"),
        "y": float(np.max(np.abs(fp.y - cm.prob.y))) if len(fp.y) == len(cm.prob.y) else float("inf"),
        "groups": list(fp.groups) == list(cm.prob.groups),
        "sampling": float(np.max(np.abs(fp.sampling.dense() - cm.prob.sampling.dense())))
        if len(fp.y) == len(cm.prob.y)
        else float("inf"),
    }
    pub_params = load_params(crop)
    served_published = publish.served(pub_params)
    out = {
        "crop": crop,
        "groups": list(cm.prob.groups),
        "boundary": boundary_groups(fit),
        "fold_problem_matches_published": same,
        "classes": classes,
        "default_class": pub_params.default_pressure_class,
        "reml_field_sd": {k: float(fit.field_sd_at(s)) for k, s in classes.items()},
        "served_published_file": served_published,
        "variants": {},
    }
    for v in variants:
        pv, dropped = variant_problem(cm.prob, fit, v)
        pri = variant_priors(pv, v)
        post = bayes.sample(pv, pri, seed=publish.SEED, **sampler)
        cv = dataclasses.replace(cm, prob=pv)
        summ = bayes.posterior_summary(cv, post, published)
        rec = {"chains": 4, **sampler, "target_accept": post.settings["target_accept"]}
        params = parse_params(
            publish.versioned(publish.build(crop, fj, summ, [], rec, legacy, fitted, pri.to_dict(pv)))
        )
        comps = bayes.field_components(pv, fit, post)
        out["variants"][v] = {
            "dropped": dropped,
            "convergence": convergence(post, pv, published),
            "field_sd": {k: bayes.rms_field_sd(post, s) for k, s in classes.items()},
            "field_sd_closed_form": {k: float(params.field_sd.at(s)) for k, s in classes.items()},  # type: ignore[union-attr]
            "slope_variance": summ["slope_variance"],
            "components": comps.to_dict("records"),
            "served": publish.served(params),
        }
    out["seconds"] = time.perf_counter() - t0
    return out


# ── the summaries ──


def binom_se(p: float, n: int) -> float:
    return float(np.sqrt(p * (1 - p) / n)) if n else float("nan")


def paired(a: pd.Series, b: pd.Series) -> dict:
    """b − a over the trials both have: sum, paired SE (√n · SD), n, share better."""
    d = (b - a.reindex(b.index)).dropna()
    n = len(d)
    gain = float(d.sum())
    se = float(np.sqrt(n) * d.std(ddof=1)) if n > 1 else float("nan")
    return {
        "gain": gain,
        "se": se,
        "z": gain / se if se and np.isfinite(se) else float("nan"),
        "trials": n,
        "share_better": float((d > 0).mean()) if n else float("nan"),
    }


def coverage_table(rows: pd.DataFrame, pit: np.ndarray, z: np.ndarray, labels: list[str]) -> list[dict]:
    """Per class (and all): rows, environments, 80% and 95% coverage with binomial SEs, mean z²."""
    d = rows.assign(pit=pit, z=z)
    out = []
    groups = [(labels[int(c)], g) for c, g in d.groupby("class")] + [("all", d)]
    for name, g in groups:
        n = len(g)
        c80 = float(((g["pit"] >= PIT_80[0]) & (g["pit"] <= PIT_80[1])).mean())
        c95 = float(((g["pit"] >= PIT_95[0]) & (g["pit"] <= PIT_95[1])).mean())
        out.append(
            {
                "class": name,
                "rows": n,
                "environments": int(g[["year", "env"]].drop_duplicates().shape[0]),
                "cover80": c80,
                "cover80_se": binom_se(c80, n),
                "cover95": c95,
                "cover95_se": binom_se(c95, n),
                "mean_z2": float((g["z"] ** 2).mean()),
            }
        )
    return out


def summarise_crop(crop: str, folds: list[dict], full: dict | None, sampler: dict) -> dict:
    st = _setup(crop)
    folds = sorted(folds, key=lambda f: f["year"])
    rows = pd.concat([pd.DataFrame(f["rows"]) for f in folds], ignore_index=True)
    variants = list(folds[0]["variants"])

    def trial_series(key: str) -> pd.Series:
        recs = []
        for f in folds:
            src = f["reml"]["trials"] if key == "REML" else f["variants"][key]["trials"]
            recs += [{"year": f["year"], **r} for r in src]
        return pd.DataFrame(recs).set_index(["year", "trial_id"])["log_density"]

    def cat(key: str, what: str) -> np.ndarray:
        return np.concatenate([f["reml"][what] if key == "REML" else f["variants"][key][what] for f in folds])

    unconverged = sorted(
        {(f["year"], v) for f in folds for v, r in f["variants"].items() if not r["convergence"]["converged"]}
    )
    bad_years = sorted({y for y, _ in unconverged})
    inc = trial_series(INCUMBENT)
    scores = {}
    for v in ["REML", *variants]:
        s = trial_series(v)
        scores[v] = {"total": float(s.sum()), "trials": int(s.notna().sum())}
        if v != INCUMBENT:
            scores[v]["vs_incumbent"] = paired(inc, s)
            if bad_years:
                keep = ~s.index.get_level_values("year").isin(bad_years)
                scores[v]["vs_incumbent_converged_folds"] = paired(inc[keep], s[keep])
    coverage = {v: coverage_table(rows, cat(v, "pit"), cat(v, "z"), st.labels) for v in ["REML", *variants]}
    # the rule, per challenger in this crop
    flags = []
    for v in CHALLENGERS:
        if v not in coverage:
            continue
        for a, b in zip(coverage[INCUMBENT], coverage[v], strict=True):
            if a["class"] == "all" or a["environments"] < COVER_MIN_ENVS:
                continue
            out_inc = not (COVER_95_OK[0] <= a["cover95"] <= COVER_95_OK[1])
            in_ch = COVER_95_OK[0] <= b["cover95"] <= COVER_95_OK[1]
            if out_inc and in_ch:
                flags.append(
                    f"{v}: class {a['class']} ({a['environments']} environments): incumbent 95% coverage "
                    f"{a['cover95']:.3f}, challenger {b['cover95']:.3f}"
                )
    conv = [
        {"year": f["year"], "variant": v, "dropped": ", ".join(r["dropped"]), **r["convergence"]}
        for f in folds
        for v, r in f["variants"].items()
    ]
    res = {
        "crop": crop,
        "scale": st.scale,
        "labels": st.labels,
        "sampler": sampler,
        "years": [f["year"] for f in folds],
        "fold_checks": [
            {
                "year": f["year"],
                "trials": len(f["reml"]["trials"]),
                "rows": len(f["rows"]),
                "groups": ", ".join(f["groups"]),
                "reml_boundary": ", ".join(f["boundary"]),
                "reml_reproduced_se": f["reml_reproduced_se"],
                "theta_check": f["theta_check"],
                "seconds": f["seconds"],
            }
            for f in folds
        ],
        "scores": scores,
        "coverage": coverage,
        "coverage_flags": flags,
        "convergence": conv,
        "unconverged": [list(x) for x in unconverged],
        "full": full,
    }
    if full is not None:
        base = full["variants"][INCUMBENT]["served"]
        alts = {v: full["variants"][v]["served"] for v in full["variants"] if v != INCUMBENT}
        from pipeline import publish

        res["served_changes"] = publish.sensitivity_summary(base, alts)
        pf = {r["program"]: r for r in full["served_published_file"]}
        res["incumbent_reproduces_published"] = {
            "max_abs_dnet": max(abs(r["net"] - pf[r["program"]]["net"]) for r in base if r["program"] in pf),
            "max_abs_dchance": max(
                abs(r["chance"] - pf[r["program"]]["chance"]) for r in base if r["program"] in pf
            ),
        }
    return res


def crop_verdict(res: dict) -> dict:
    """Per challenger in one crop: 'gains' (≥ 2 paired SE), 'loses' (≤ −2), or 'tie'."""
    out = {}
    for v in CHALLENGERS:
        s = res["scores"].get(v, {}).get("vs_incumbent")
        if s is None:
            continue
        g, se = s["gain"], s["se"]
        out[v] = "gains" if g >= GAIN_SE * se else "loses" if -g >= GAIN_SE * se else "tie"
    return out


def overall_verdict(results: dict[str, dict]) -> dict:
    """The rule over the crops: a challenger qualifies if it gains in one crop and loses in none."""
    per = {c: crop_verdict(r) for c, r in results.items()}
    qualify = [
        v
        for v in CHALLENGERS
        if all(v in p for p in per.values())
        and any(p[v] == "gains" for p in per.values())
        and not any(p[v] == "loses" for p in per.values())
    ]
    complete = set(results) == set(CROPS)
    if not complete:
        text = f"incomplete: only {', '.join(sorted(results))} run; the rule needs all three crops"
    elif not qualify:
        text = "the incumbent (concentration 0.5) stays: no challenger gains ≥ 2 paired SE in a crop without losing ≥ 2 in another"
    elif len(qualify) == 1:
        text = f"{qualify[0]} qualifies under the rule: recommend it to the maintainer (a decision, then a republish of every crop)"
    else:
        text = "both challengers qualify: reported to the maintainer, who chooses"
    return {"per_crop": per, "qualify": qualify, "complete": complete, "text": text}


# ── the reports ──


def _fmt(x, d=3) -> str:
    if x is None:
        return "–"
    if isinstance(x, float):
        return "–" if not np.isfinite(x) else f"{x:.{d}f}"
    return str(x)


def _table(recs: list[dict], cols: list[str], digits: dict | None = None) -> str:
    digits = digits or {}
    lines = ["| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
    for r in recs:
        lines.append("| " + " | ".join(_fmt(r.get(c), digits.get(c, 3)) for c in cols) + " |")
    return "\n".join(lines)


def crop_markdown(res: dict, rule: dict) -> str:
    crop = res["crop"]
    name = {"soybean": "soybean (white mold)"}.get(crop, crop)
    L = [f"# The prior's Dirichlet concentration, leave-one-year-out: {name}", ""]
    L += [f"Written by `{HERE}` ({date_now()}). Exploratory; nothing is published.", ""]
    L += ["## The rule (set before the results)", "", f"> {RULE}", ""]
    L += [rule_line(rule), ""]
    v = crop_verdict(res)
    L += ["## Verdict in this crop", ""]
    for k, s in v.items():
        sc = res["scores"][k]["vs_incumbent"]
        L.append(
            f"- **{k}:** {s} ({sc['gain']:+.2f} ± {sc['se']:.2f} paired SE over {sc['trials']} trials, z {sc['z']:+.2f})"
        )
    L.append("- The rule decides over all three crops: `pipeline/build/prior_concentration.md`.")
    if res["coverage_flags"]:
        L.append(
            "- Coverage reported for the maintainer (not a reason to adopt): "
            + "; ".join(res["coverage_flags"])
        )
    else:
        L.append(
            "- No class with ≥ 5 environments where the incumbent's 95% coverage is outside [0.90, 0.99] and a challenger's inside."
        )
    L.append("")
    L += ["## Held-out log density (proportion scale)", ""]
    recs = []
    for k, s in res["scores"].items():
        r = {"model": k, "total": s["total"], "trials": s["trials"]}
        if "vs_incumbent" in s:
            p = s["vs_incumbent"]
            r |= {
                "gain vs incumbent": p["gain"],
                "paired SE": p["se"],
                "z": p["z"],
                "share of trials better": p["share_better"],
            }
        recs.append(r)
    L.append(
        _table(
            recs,
            ["model", "trials", "total", "gain vs incumbent", "paired SE", "z", "share of trials better"],
            {"total": 2, "gain vs incumbent": 2, "paired SE": 2, "z": 2, "share of trials better": 2},
        )
    )
    L += [
        "",
        "REML: the published validation's predictions (`validate.predict_heldout`), for reference (not a variant of the prior).",
    ]
    if res["unconverged"]:
        L += ["", "Without the folds where a variant did not converge:", ""]
        recs = [
            {"model": k, **s["vs_incumbent_converged_folds"]}
            for k, s in res["scores"].items()
            if "vs_incumbent_converged_folds" in s
        ]
        L.append(_table(recs, ["model", "trials", "gain", "se", "z"], {"gain": 2, "se": 2, "z": 2}))
    L += ["", "## Coverage and z² by pressure class", "",
          "Central intervals of each row's predictive mixture (PIT); z² with the mixture's moments on the model's "
          f"scale ({res['scale']}). SEs binomial over rows (rows of a trial are not independent: read them as a lower bound).", ""]  # fmt: skip
    recs = []
    for k, tab in res["coverage"].items():
        for r in tab:
            recs.append(
                {
                    "model": k,
                    **r,
                    "80%": f"{r['cover80']:.3f} ± {r['cover80_se']:.3f}",
                    "95%": f"{r['cover95']:.3f} ± {r['cover95_se']:.3f}",
                }
            )
    L.append(
        _table(recs, ["class", "model", "rows", "environments", "80%", "95%", "mean_z2"], {"mean_z2": 2})
    )
    full = res.get("full")
    if full:
        L += ["", "## All the rows: field SD and what is served", ""]
        L.append(
            "Field SD (groupings and residual heterogeneity; corn's site slope apart) at each class's representative severity, root mean square over the posterior:"
        )
        L.append("")
        recs = []
        for c, s in full["classes"].items():
            r = {"class": c, "severity": s, "REML": full["reml_field_sd"][c]}
            for k, vv in full["variants"].items():
                r[k] = vv["field_sd"][c]
            recs.append(r)
        L.append(_table(recs, ["class", "severity", "REML", *full["variants"]], {"severity": 3}))
        L += ["", f"REML puts at its boundary on all the rows: {', '.join(full['boundary']) or 'none'}.", ""]
        L.append(
            "Posterior SD of each component (root mean square) and its share of the field variance at the mean severity:"
        )
        L.append("")
        recs = []
        for k, vv in full["variants"].items():
            for c in vv["components"]:
                recs.append({"model": k, **c})
        L.append(
            _table(
                recs,
                [
                    "model",
                    "component",
                    "levels",
                    "reml_sd",
                    "posterior_rms",
                    "q2.5",
                    "q97.5",
                    "reml_share",
                    "posterior_share",
                ],
                {
                    "levels": 0,
                    "reml_sd": 4,
                    "posterior_rms": 4,
                    "q2.5": 4,
                    "q97.5": 4,
                    "reml_share": 2,
                    "posterior_share": 2,
                },
            )
        )
        L += [
            "",
            f"Served at the defaults (class {full['default_class']}, default yield, price and costs; `publish.served`):",
            "",
        ]
        recs = []
        progs = [r["program"] for r in full["variants"][INCUMBENT]["served"]]
        for p in progs:
            r = {"program": p}
            for k, vv in full["variants"].items():
                s = next(x for x in vv["served"] if x["program"] == p)
                r[f"net: {k}"] = s["net"]
                r[f"chance: {k}"] = s["chance"]
            recs.append(r)
        cols = (
            ["program"] + [f"net: {k}" for k in full["variants"]] + [f"chance: {k}" for k in full["variants"]]
        )
        L.append(_table(recs, cols, {c: (2 if c.startswith("net") else 3) for c in cols}))
        L += ["", "Changes against the incumbent:", ""]
        recs = [
            {"variant": k, **s, "rank_changes": ", ".join(s["rank_changes"]) or "none"}
            for k, s in res["served_changes"].items()
        ]
        L.append(
            _table(
                recs,
                ["variant", "programs", "max_abs_dnet", "max_abs_dchance", "rank_changes", "pays"],
                {"max_abs_dnet": 2, "max_abs_dchance": 3},
            )
        )
        rp = res["incumbent_reproduces_published"]
        L += ["", f"The incumbent's refit against the published file's served numbers: |Δnet| ≤ ${rp['max_abs_dnet']:.3f}, |Δchance| ≤ {rp['max_abs_dchance']:.4f}. "
              f"Fold problem built as the published one on all the rows: {full['fold_problem_matches_published']}."]  # fmt: skip
    L += [
        "",
        "## Convergence and run times",
        "",
        f"Sampler: 4 chains, {res['sampler']['warmup']} warm-up, {res['sampler']['draws']} draws, seed {seed()}.",
        "",
    ]
    L.append(
        _table(
            res["convergence"],
            ["year", "variant", "dropped", "max_rhat", "min_ess", "divergences", "converged", "seconds"],
            {"max_rhat": 4, "min_ess": 0, "seconds": 1},
        )
    )
    if full:
        recs = [
            {"variant": k, "dropped": ", ".join(vv["dropped"]), **vv["convergence"]}
            for k, vv in full["variants"].items()
        ]
        L += [
            "",
            "All the rows:",
            "",
            _table(
                recs,
                ["variant", "dropped", "max_rhat", "min_ess", "divergences", "converged", "seconds"],
                {"max_rhat": 4, "min_ess": 0, "seconds": 1},
            ),
        ]
    L += [
        "",
        "Folds (the REML refit of each fold's Bayesian problem against the fold's fit, in its SEs; θ's covariance against validate's diagonal):",
        "",
    ]
    L.append(
        _table(
            res["fold_checks"],
            [
                "year",
                "trials",
                "rows",
                "groups",
                "reml_boundary",
                "reml_reproduced_se",
                "theta_check",
                "seconds",
            ],
            {"reml_reproduced_se": 2, "theta_check": 2, "seconds": 1},
        )
    )
    L.append("")
    return "\n".join(L)


def seed() -> int:
    from pipeline import publish

    return publish.SEED


def date_now() -> str:
    from datetime import datetime

    return datetime.now().astimezone().isoformat(timespec="minutes")


def rule_line(rule: dict) -> str:
    if rule.get("commit"):
        return (
            f"Rule committed in `{rule['commit']}` ({rule['committed']}), before any variant was run on real data; "
            f"`RULE` unchanged since: {rule['unchanged']}."
        )
    return f"Rule commit: {rule.get('note')}."


def combined_markdown(results: dict[str, dict], rule: dict) -> str:
    v = overall_verdict(results)
    L = ["# The prior's Dirichlet concentration, leave-one-year-out (package 6, analysis 7)", ""]
    L += [
        f"Written by `{HERE}` ({date_now()}). Exploratory; nothing is published. Per crop: `pipeline/build/<crop>/prior_concentration.md`.",
        "",
    ]
    L += ["## The rule (set before the results)", "", f"> {RULE}", "", rule_line(rule), ""]
    L += ["## Verdict", "", f"**{v['text']}.**", ""]
    recs = []
    for crop in CROPS:
        if crop not in results:
            continue
        r = results[crop]
        for k, s in r["scores"].items():
            if "vs_incumbent" not in s:
                continue
            p = s["vs_incumbent"]
            recs.append({"crop": crop, "variant": k, "trials": p["trials"], "gain": p["gain"], "paired SE": p["se"], "z": p["z"],
                         "verdict": v["per_crop"].get(crop, {}).get(k, "reported only" if k in (DROP, "REML") else "–")})  # fmt: skip
    L.append(
        _table(
            recs,
            ["crop", "variant", "trials", "gain", "paired SE", "z", "verdict"],
            {"gain": 2, "paired SE": 2, "z": 2},
        )
    )
    L += [
        "",
        "Gain: the variant's held-out log density minus the incumbent's, summed over trials (proportion scale). REML: the published validation's predictions, for reference.",
        "",
    ]
    L += ["## 95% coverage by class", ""]
    recs = []
    for crop in CROPS:
        if crop not in results:
            continue
        cov = results[crop]["coverage"]
        for i, row in enumerate(cov[INCUMBENT]):
            r = {"crop": crop, "class": row["class"], "envs": row["environments"], "rows": row["rows"]}
            for k in cov:
                r[k] = f"{cov[k][i]['cover95']:.3f} ± {cov[k][i]['cover95_se']:.3f}"
            recs.append(r)
    keys = list(next(iter(results.values()))["coverage"])
    L.append(_table(recs, ["crop", "class", "envs", "rows", *keys]))
    flags = [f"{c}: {f}" for c in results for f in results[c]["coverage_flags"]]
    L += [
        "",
        "Reported for the maintainer: "
        + (
            "; ".join(flags)
            if flags
            else "none (no class with ≥ 5 environments where the incumbent is outside [0.90, 0.99] and a challenger inside)."
        ),
        "",
    ]
    L += ["## Materiality: all the rows", ""]
    recs = []
    for crop in CROPS:
        r = results.get(crop)
        if not r or not r.get("full"):
            continue
        full = r["full"]
        for k, vv in full["variants"].items():
            sc = r["served_changes"].get(k, {})
            fs = " / ".join(f"{vv['field_sd'][c]:.4f}" for c in full["classes"])
            recs.append({"crop": crop, "variant": k, "field SD by class": fs,
                         "max |Δ net| $": sc.get("max_abs_dnet"), "max |Δ chance|": sc.get("max_abs_dchance"),
                         "rank changes": ", ".join(sc.get("rank_changes", [])) or ("–" if k == INCUMBENT else "none")})  # fmt: skip
        recs.append(
            {
                "crop": crop,
                "variant": "REML",
                "field SD by class": " / ".join(f"{full['reml_field_sd'][c]:.4f}" for c in full["classes"]),
            }
        )
    L.append(
        _table(
            recs,
            ["crop", "variant", "field SD by class", "max |Δ net| $", "max |Δ chance|", "rank changes"],
            {"max |Δ net| $": 2},
        )
    )
    L += ["", "## Convergence and run times", ""]
    for crop in CROPS:
        r = results.get(crop)
        if not r:
            continue
        bad = r["unconverged"]
        secs = sum(f["seconds"] for f in r["fold_checks"]) + (r["full"]["seconds"] if r.get("full") else 0)
        mx = max(c["max_rhat"] for c in r["convergence"])
        mn = min(c["min_ess"] for c in r["convergence"])
        dv = sum(c["divergences"] for c in r["convergence"])
        L.append(f"- **{crop}:** {len(r['years'])} folds × {len(r['coverage']) - 1} variants; max R-hat {mx:.4f}, min ESS {mn:.0f}, "
                 f"divergences {dv}; not converged: {', '.join(f'{y} {v}' for y, v in bad) or 'none'}; {secs / 60:.1f} worker-minutes.")  # fmt: skip
    L.append("")
    return "\n".join(L)


def write_crop(res: dict, rule: dict) -> None:
    d = BUILD / res["crop"]
    (d / "prior_concentration.json").write_text(
        json.dumps({"rule": RULE, "rule_record": rule, **res}, indent=1, default=float)
    )
    (d / "prior_concentration.md").write_text(crop_markdown(res, rule))


def load_results() -> dict[str, dict]:
    out = {}
    for crop in CROPS:
        p = BUILD / crop / "prior_concentration.json"
        if p.exists():
            out[crop] = json.loads(p.read_text())
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("crops", nargs="*", default=list(CROPS))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--draws", type=int, default=None, help="draws per chain (default: as published)")
    ap.add_argument("--warmup", type=int, default=None)
    ap.add_argument(
        "--skip-drop",
        action="append",
        default=[],
        metavar="CROP",
        help="leave out 'no unidentified levels' for a crop",
    )
    ap.add_argument("--render", action="store_true", help="the .md again from the .json")
    a = ap.parse_args(argv)
    rule = rule_record()
    if a.render:
        res = load_results()
        for r in res.values():
            (BUILD / r["crop"] / "prior_concentration.md").write_text(crop_markdown(r, rule))
        (BUILD / "prior_concentration.md").write_text(combined_markdown(res, rule))
        return 0
    if not rule.get("commit") or not rule.get("unchanged"):
        print(f"the rule is not committed as it stands ({rule}): commit it before running", file=sys.stderr)
        return 2
    import numpyro

    numpyro.set_host_device_count(4)
    sampler = sampler_settings(a.draws, a.warmup)
    crops = [c for c in CROPS if c in a.crops]
    tasks = []
    for crop in crops:
        variants = [v for v in VARIANTS if not (v == DROP and crop in a.skip_drop)]
        st = _setup(crop)
        yrs = sorted(int(y) for y in st.rows.loc[st.rows["published"].isin(st.published), "year"].unique())
        tasks += [("fold", crop, y, variants) for y in yrs] + [("full", crop, None, variants)]
    t0 = time.perf_counter()
    got: dict[str, dict] = {c: {"folds": [], "full": None, "n": 0} for c in crops}
    need = {c: sum(t[1] == c for t in tasks) for c in crops}
    with ProcessPoolExecutor(a.workers, mp_context=get_context("spawn"), initializer=_init_worker) as ex:
        futs = {}
        for kind, crop, y, variants in tasks:
            f = (
                ex.submit(fold_task, crop, y, variants, sampler)
                if kind == "fold"
                else ex.submit(full_task, crop, variants, sampler)
            )
            futs[f] = (kind, crop, y)
        for f in as_completed(futs):
            kind, crop, y = futs[f]
            r = f.result()
            g = got[crop]
            if kind == "fold":
                g["folds"].append(r)
            else:
                g["full"] = r
            g["n"] += 1
            print(
                f"[{time.perf_counter() - t0:7.0f} s] {crop} {kind} {y or ''} done ({r['seconds']:.0f} s)",
                flush=True,
            )
            if g["n"] == need[crop]:
                res = summarise_crop(crop, g["folds"], g["full"], sampler)
                write_crop(res, rule)
                print(f"  → {BUILD / crop / 'prior_concentration.md'}: {crop_verdict(res)}", flush=True)
    res = load_results()
    (BUILD / "prior_concentration.md").write_text(combined_markdown(res, rule))
    print(overall_verdict(res)["text"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
