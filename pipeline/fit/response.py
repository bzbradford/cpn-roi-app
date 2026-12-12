"""The response's shape, its selection, and disease-pressure classes (D16 step 2).

A crop's yield benefit is modelled in the meta-analytic model (`meta`) with a response *form*: the design
columns the fixed effects and the program deviations act on, built from each row's untreated severity S
(percent, or DIX for soybean) and its disease difference (check − treated severity). The forms:

- `linear`: b0 + b1 · disease_diff, the legacy form (D14);
- `origin`: b1 · disease_diff, no benefit without disease control;
- `step`: one level per pressure class of S (no intercept), the program deviation an intercept shift;
  `monotone_step` merges adjacent classes until the levels never fall as the class rises (the pool-adjacent
  rule, so the constrained fit is the unconstrained fit of the merged classes);
- `hinge`: b0 + b1 · min(disease_diff, k), a linear rise that levels off at k (k chosen by ML profile,
  counted as a parameter).

**Selection** (criteria fixed before looking: the maintainer's brief for D16 step 2):
1. leave-trial-out cross-validated log predictive density of each trial's benefits (`loto`), given its V₀,
   the primary criterion; its SE over trials says how far apart two forms must be to matter (a difference
   under 2 SE is a tie);
2. ML AIC (`meta.fit_meta(method="ML")`) on the same rows, as a check;
3. on a tie the simpler form and the one the app can evaluate from its inputs.

The leave-trial-out predictive is exact for a Gaussian model with the variance components fixed at the
full-data estimates and a flat prior on β (as REML has): with V the rows' marginal covariance and
P = V⁻¹ − V⁻¹X(XᵀV⁻¹X)⁻¹XᵀV⁻¹, trial k's benefits given the other trials are normal with covariance P_kk⁻¹
and residual P_kk⁻¹ (P y)_k (the cluster-deletion identity). Refitting the variance components per fold
would cost 200 fits per form; holding them fixed favours no form over another.

**Pressure classes** (`PressureClasses`): cut points on untreated severity, a label per class and a
representative severity (the mean of the class's trials' untreated severity, each trial once: for a
form linear in S the class prediction is then exactly the average of the predictions over the class's
trials). `class_predictions` evaluates every program's benefit and SE per class in closed form from its
coefficients and their covariance; the API needs nothing more (D9).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

import numpy as np
import pandas as pd
from scipy import linalg

from pipeline.fit.meta import MetaFit, SamplingCov, fit_meta

LOG2PI = float(np.log(2 * np.pi))


# ── leave-trial-out prediction ──


@dataclass
class Loto:
    """Leave-trial-out predictive scores of a fit (module docstring)."""

    log_score: float  # Σ over trials of log p(y_k | y_−k)
    per_trial: pd.DataFrame  # trial, rows, log_score, mean_error, mean_se, z2
    rmse_trial_mean: float  # RMSE of each trial's mean benefit predicted from the others
    z2_mean: float  # mean squared standardised error of the trial means (≈ 1 when calibrated)

    def diff(self, other: Loto) -> tuple[float, float, int]:
        """(summed log score minus `other`'s, its paired SE, trials left out) over the trials both score
        (a trial whose removal leaves a fixed effect inestimable has no score)."""
        a = self.per_trial.set_index("trial")["log_score"]
        b = other.per_trial.set_index("trial")["log_score"].reindex(a.index)
        d = (a - b).dropna().to_numpy()
        return float(d.sum()), float(np.sqrt(len(d)) * d.std(ddof=1)), int(len(a) - len(d))

    def se_diff(self, other: Loto) -> float:
        """SE of the difference in summed log score against `other` (paired over trials)."""
        return self.diff(other)[1]


def loto(fit: MetaFit, trial: Sequence[str] | np.ndarray | None = None) -> Loto:
    """Leave-trial-out predictive log density of `fit`'s rows (variance components fixed; module
    docstring). `trial` labels the rows (default: the fit's `trial` grouping)."""
    if trial is None:
        trial = fit.group_labels["trial"]
    trial = np.asarray(trial).astype(str)
    X, y = fit.X, fit.y
    V = fit.marginal_cov()
    cf = linalg.cho_factor(V, lower=True, check_finite=False)
    ViX = linalg.cho_solve(cf, X, check_finite=False)
    Viy = linalg.cho_solve(cf, y, check_finite=False)
    XtViX = X.T @ ViX
    K = linalg.solve(XtViX, ViX.T, assume_a="pos")  # (XᵀV⁻¹X)⁻¹ XᵀV⁻¹
    Py = Viy - ViX @ (K @ y)
    XtX = X.T @ X
    p = X.shape[1]
    out = []
    for t in pd.unique(trial):
        idx = np.flatnonzero(trial == t)
        Xk = X[idx]
        if np.linalg.matrix_rank(XtX - Xk.T @ Xk, tol=1e-8 * np.abs(XtX).max()) < p:
            out.append({"trial": t, "rows": len(idx), "log_score": np.nan})  # a level only this trial has
            continue
        Vi_kk = linalg.cho_solve(cf, np.eye(len(y))[:, idx], check_finite=False)[idx]
        P_kk = Vi_kk - ViX[idx] @ K[:, idx]
        P_kk = (P_kk + P_kk.T) / 2
        try:
            Lp = linalg.cholesky(P_kk, lower=True)
        except linalg.LinAlgError:
            out.append({"trial": t, "rows": len(idx), "log_score": np.nan})
            continue
        r = Py[idx]
        C = linalg.cho_solve((Lp, True), np.eye(len(idx)))  # predictive covariance P_kk⁻¹
        e = C @ r  # observed − predicted
        ls = float(np.log(np.diag(Lp)).sum() - 0.5 * len(idx) * LOG2PI - 0.5 * r @ e)
        w = np.full(len(idx), 1 / len(idx))
        m_se = float(np.sqrt(w @ C @ w))
        out.append(
            {
                "trial": t,
                "rows": len(idx),
                "log_score": ls,
                "mean_error": float(e.mean()),
                "mean_se": m_se,
                "z2": float((e.mean() / m_se) ** 2),
            }
        )
    pt = pd.DataFrame(out)
    return Loto(
        log_score=float(pt["log_score"].sum()),  # over the trials scored
        per_trial=pt,
        rmse_trial_mean=float(np.sqrt((pt["mean_error"] ** 2).mean())),
        z2_mean=float(pt["z2"].mean()),
    )


# ── forms ──


@dataclass(frozen=True)
class Form:
    """A response form: `columns(rows)` builds the design, `random` the columns programs deviate on."""

    name: str
    kind: str  # linear | origin | step | hinge
    columns: Callable[[pd.DataFrame], pd.DataFrame]
    random: tuple[str, ...]
    params: dict = field(default_factory=dict)  # e.g. cut points, the hinge's knot


def linear_form(dd: str = "disease_diff", term: str = "disease_diff") -> Form:
    """b0 + b1 · `dd` (the column), its coefficient named `term`; programs deviate on both."""
    return Form(
        f"linear in {term}",
        "linear",
        lambda r: pd.DataFrame({"intercept": 1.0, term: r[dd].to_numpy()}, index=r.index),
        ("intercept", term),
    )


def origin_form(dd: str = "disease_diff", term: str = "disease_diff") -> Form:
    """b1 · `dd`: no benefit without disease control; programs deviate on the slope."""
    return Form(
        f"through the origin in {term}",
        "origin",
        lambda r: pd.DataFrame({term: r[dd].to_numpy()}, index=r.index),
        (term,),
    )


def hinge_form(knot: float, dd: str = "disease_diff", term: str = "disease_diff") -> Form:
    """b0 + b1 · min(`dd`, knot): a linear rise that levels off at the knot."""
    return Form(
        f"linear in {term}, level beyond {knot:g}",
        "hinge",
        lambda r: pd.DataFrame({"intercept": 1.0, term: np.minimum(r[dd].to_numpy(), knot)}, index=r.index),
        ("intercept", term),
        {"knot": knot},
    )


def level_form(
    knot: float,
    severity: str = "severity_check",
    dd: str = "disease_diff",
    term: str = "disease_diff",
    saturation: float | None = None,
) -> Form:
    """b0 + b_s · min(S, knot) / knot + b1 · `dd` (or its `saturating` transform): a benefit beside the
    disease difference that rises with the untreated severity S and levels off at the knot (the trials'
    benefit at moderate pressure beyond what the disease difference carries; a profiled knot, held fixed
    in the fit and in the API: its uncertainty is not in the coefficients' covariance). Programs deviate on
    the intercept and the disease term; the severity level is common."""

    def cols(r: pd.DataFrame) -> pd.DataFrame:
        x = r[dd].to_numpy(float)
        if saturation is not None:
            x = saturate(x, saturation)
        return pd.DataFrame(
            {
                "intercept": 1.0,
                "severity_level": np.minimum(r[severity].to_numpy(float), knot) / knot,
                term: x,
            },
            index=r.index,
        )

    sat = f", saturating at {saturation:g}" if saturation is not None else ""
    return Form(
        f"{term}{sat} + severity level off at {knot:g}",
        "level",
        cols,
        ("intercept", term),
        {"knot": knot, "saturation": saturation, "severity": severity},
    )


def saturate(x: np.ndarray, k: float) -> np.ndarray:
    """k · tanh(x / k): x near 0, levelling off at ±k (the API's `Term.saturation`)."""
    return k * np.tanh(np.asarray(x, float) / k)


def saturating_form(k: float, dd: str = "disease_diff", term: str = "disease_diff") -> Form:
    """b0 + b1 · k · tanh(`dd` / k): linear in a small disease difference, levelling off at k (k
    profiled and held fixed, as `level_form`'s knot)."""
    return Form(
        f"{term} saturating at {k:g}",
        "saturating",
        lambda r: pd.DataFrame({"intercept": 1.0, term: saturate(r[dd].to_numpy(float), k)}, index=r.index),
        ("intercept", term),
        {"saturation": k},
    )


def form_spec(form: Form) -> dict:
    """What fit.json records to rebuild `form` (`form_from_spec`): kind and constants."""
    p = {k: v for k, v in form.params.items() if k in ("knot", "saturation", "cuts", "plus")}
    return {"kind": form.kind, **p}


def form_from_spec(spec: dict, dd: str = "disease_diff", term: str = "disease_diff") -> Form:
    """The form `form_spec` describes (linear, origin, level, saturating; corn's and soybean's terms)."""
    kind = spec["kind"]
    if kind == "linear":
        return linear_form(dd, term)
    if kind == "origin":
        return origin_form(dd, term)
    if kind == "level":
        return level_form(spec["knot"], dd=dd, term=term, saturation=spec.get("saturation"))
    if kind == "saturating":
        return saturating_form(spec["saturation"], dd, term)
    raise ValueError(f"no rebuild for form kind {kind!r}")


def class_codes(severity: np.ndarray | pd.Series, cuts: Sequence[float]) -> np.ndarray:
    """Class index of each untreated severity: class j holds cuts[j−1] ≤ S < cuts[j] (left-closed)."""
    return np.searchsorted(np.asarray(cuts, float), np.asarray(severity, float), side="right")


def step_form(
    cuts: Sequence[float],
    severity: str = "severity_check",
    labels: Sequence[str] | None = None,
    plus: str | None = None,
) -> Form:
    """One level per class of untreated severity (cut points `cuts`); the program deviation is one shift
    for every class (`fit_form`). `plus` adds a column (e.g. disease_diff) with a common slope."""
    cuts = list(cuts)
    names = [f"class_{j}" for j in range(len(cuts) + 1)]

    def cols(r: pd.DataFrame) -> pd.DataFrame:
        c = class_codes(r[severity], cuts)
        out = pd.DataFrame({n: (c == j).astype(float) for j, n in enumerate(names)}, index=r.index)
        if plus:
            out[plus] = r[plus].to_numpy()
        return out

    return Form(
        f"step in untreated severity at {', '.join(f'{c:g}' for c in cuts)}" + (f" + {plus}" if plus else ""),
        "step",
        cols,
        tuple(names),
        {"cuts": cuts, "labels": list(labels) if labels else None, "severity": severity, "plus": plus},
    )


# ── fitting a form ──


def fit_form(
    rows: pd.DataFrame,
    form: Form,
    sampling: SamplingCov,
    groups: dict[str, np.ndarray | pd.Series] | None = None,
    extra: dict[str, np.ndarray] | None = None,
    cov: str = "diagonal",
    method: str = "REML",
    program: str = "published",
    response: str = "yield_benefit",
    random: Sequence[str] | None = None,
) -> MetaFit:
    """`form` in the meta-analytic model on `rows` (with V₀ `sampling`), plus `extra` fixed columns.

    A step form's program deviation is one shift for every class: fitted as a program random intercept
    on a reparametrised design (class 0's level, then each class's difference from it), so every class
    keeps the same shift; the coefficients are mapped back to class levels."""
    X = form.columns(rows)
    if extra:
        X = X.assign(**extra)
    groups = groups if groups is not None else {"trial": rows["trial_id"].to_numpy()}
    rnd = list(random) if random is not None else list(form.random)
    if form.kind == "step":
        names = list(form.random)
        present = [n for n in names if X[n].sum() > 0]
        X = X.drop(columns=[n for n in names if n not in present])
        base = present[0]
        Xr = X.copy()
        Xr[base] = 1.0  # the base column becomes the intercept: level_0 + shift_j
        f = fit_meta(Xr, rows[response], rows[program], [base] if random is None else rnd, sampling,
                     groups, cov=cov, method=method)  # fmt: skip
        return _step_levels(f, base, present)
    return fit_meta(X, rows[response], rows[program], rnd, sampling, groups, cov=cov, method=method)


def _step_levels(f: MetaFit, base: str, present: list[str]) -> MetaFit:
    """Map a step fit's (base level, differences) to class levels: level_j = base + diff_j."""
    names = list(f.fixed)
    p = len(names)
    T = np.eye(p)
    for n in present[1:]:
        T[names.index(n), names.index(base)] = 1.0
    f.beta = pd.Series(T @ f.beta.to_numpy(), index=names)
    f.cov_beta = pd.DataFrame(T @ f.cov_beta.to_numpy() @ T.T, index=names, columns=names)
    coefs = f.coefficients.to_numpy() @ T.T
    f.coefficients = pd.DataFrame(coefs, index=f.coefficients.index, columns=names)
    f.coefficient_cov = {
        k: pd.DataFrame(T @ v.to_numpy() @ T.T, index=names, columns=names)
        for k, v in f.coefficient_cov.items()
    }
    f.X = f.X @ np.linalg.inv(T)  # the design in class indicators again
    return f


def monotone_step(
    rows: pd.DataFrame,
    cuts: Sequence[float],
    sampling: SamplingCov,
    severity: str = "severity_check",
    method: str = "REML",
    **kw,
) -> tuple[MetaFit, list[float], list[str]]:
    """The step form with levels that never fall as the class rises: fit, and while a level is below the
    one before it, remove the cut between them (pool-adjacent) and refit. Returns the fit, the cut points
    left and a note per merge."""
    cuts = list(cuts)
    notes = []
    while True:
        f = fit_form(rows, step_form(cuts, severity), sampling, method=method, **kw)
        lv = [f.beta[c] for c in f.fixed if c.startswith("class_")]
        drops = [j for j in range(1, len(lv)) if lv[j] < lv[j - 1]]
        if not drops:
            return f, cuts, notes
        j = min(drops, key=lambda j: lv[j] - lv[j - 1])  # the largest violation first
        notes.append(
            f"class at {cuts[j - 1]:g} below the one before it ({lv[j]:.4f} < {lv[j - 1]:.4f}): merged"
        )
        cuts.pop(j - 1)


def profile_knot(
    rows: pd.DataFrame,
    knots: Sequence[float],
    sampling: SamplingCov,
    dd: str = "disease_diff",
    term: str = "disease_diff",
    **kw,
) -> pd.DataFrame:
    """ML criterion of the hinge form over a grid of knots (in `dd`'s units)."""
    out = []
    for k in knots:
        f = fit_form(rows, hinge_form(k, dd, term), sampling, method="ML", **kw)
        out.append({"knot": k, "ml": f.reml, "aic": f.aic + 2})  # + the knot
    return pd.DataFrame(out)


def profile_constants(
    rows: pd.DataFrame,
    sampling: SamplingCov,
    knots: Sequence[float],
    saturations: Sequence[float],
    severity: str = "severity_check",
    dd: str = "disease_diff",
    term: str = "disease_diff",
    **kw,
) -> tuple[tuple[float, str], tuple[float, str], tuple[tuple[float, float], str]]:
    """ML profiles of `level_form`'s knot, `saturating_form`'s constant and the pair (the knot and
    saturation of the form with both): each the best (lowest −2 log likelihood) on its grid, with a note."""

    def ml(form: Form) -> float:
        return fit_form(rows, form, sampling, method="ML", **kw).reml

    lv = {k: ml(level_form(k, severity, dd, term)) for k in knots}
    st = {c: ml(saturating_form(c, dd, term)) for c in saturations}
    bt = {(k, c): ml(level_form(k, severity, dd, term, saturation=c)) for k in knots for c in saturations}
    k = min(lv, key=lv.get)
    c = min(st, key=st.get)
    kc = min(bt, key=bt.get)

    def txt(d: dict, best) -> str:
        return ", ".join(f"{a} ({v:.1f})" for a, v in d.items()) + f": {best}"

    return (
        (k, f"severity-level knot by ML profile (−2 log L) over {txt(lv, k)}"),
        (c, f"saturation constant by ML profile over {txt(st, c)}"),
        (kc, f"(knot, saturation) of the form with both by ML profile: best {kc} ({bt[kc]:.1f})"),
    )


TIE_SE = 2.0  # a leave-trial-out difference under this many paired SEs is a tie
AIC_MARGIN = 4.0  # among tied forms, ML AIC within this of the best is a tie too
CHI2_MARGIN = 2.0  # among those, a calibration χ² more than this above the best drops out
RULE = (
    "1. calibration (`CALIBRATION_RULE`): a form whose predictions miss the trials' observed mean benefit "
    "in a pressure class is out; a form that fixes a term at 0 (through the origin) is eligible only if it "
    "beats the form with that term by 2 paired SE in leave-trial-out log score, since fixing a term removes "
    "its uncertainty from every interval; 2. the best leave-trial-out log score among the eligible forms; "
    "forms within 2 paired SE of it are tied with it, and among those any more than 4 ML AIC units above the "
    "lowest drop out, then any whose calibration χ² is more than 2 above the lowest; 3. of the rest, the "
    "fewest fixed parameters (counting a profiled constant), then the lower AIC. Steps 1 and the χ² "
    "tie-break were added on 2026-12-12 after the published corn model (selected by steps 2–3 alone) was "
    "found to under-predict the moderate class by half; the forms were then re-run under them."
)


def compare(
    fits: dict[str, tuple[MetaFit, MetaFit, int]],
    ref: str,
    trial: Sequence[str] | None = None,
    calibrations: dict[str, Calibration] | None = None,
    kinds: dict[str, str] | None = None,
) -> pd.DataFrame:
    """A table of forms: {name: (REML fit, ML fit, extra parameters not in the design)}: ML AIC and its
    difference from `ref`, the leave-trial-out log score, its difference from `ref` and from the best
    eligible form with the paired SEs, the RMSE of trial means, the mean z², the field SD, the calibration
    (`calibrations`: passed, χ², p, the worst class's gap and z), eligibility and `chosen` by `RULE`
    (`choose`). `kinds` names each form's kind (an `origin` form must beat `ref` clearly). `trial` labels
    the rows (else each fit's trial grouping)."""
    scores = {k: loto(f, trial) for k, (f, _, _) in fits.items()}
    calibrations = calibrations or {}
    kinds = kinds or {}
    out = []
    for k, (f, ml, extra) in fits.items():
        s = scores[k]
        d_ref, se_ref, _ = s.diff(scores[ref]) if k != ref else (0.0, 0.0, 0)
        cal = calibrations.get(k)
        calibrated = True if cal is None else cal.passed
        clear = kinds.get(k) != "origin" or (k != ref and d_ref >= TIE_SE * se_ref)
        worst = cal.worst() if cal is not None else {}
        out.append(
            {
                "form": k,
                "fixed": len(f.fixed) + extra,
                "aic_ml": ml.aic + 2 * extra,
                "loto_log_score": s.log_score,
                "loto_trials_unscored": int(s.per_trial["log_score"].isna().sum()),
                "loto_diff": d_ref,
                "loto_diff_se": se_ref,
                "rmse_trial_mean": s.rmse_trial_mean,
                "z2_mean": s.z2_mean,
                "field_sd": f.field_sd,
                "calibrated": calibrated,
                "calibration_chi2": np.nan if cal is None else cal.chi2,
                "calibration_p": np.nan if cal is None else cal.p,
                "worst_class": worst.get("class"),
                "worst_gap": worst.get("gap", np.nan),
                "worst_z": worst.get("z", np.nan),
                "eligible": bool(calibrated and clear),
                "reml": f.reml,
            }
        )
    t = pd.DataFrame(out)
    pool = t[t["eligible"]] if t["eligible"].any() else t
    best = str(pool.loc[pool["loto_log_score"].idxmax(), "form"])
    vs = [scores[k].diff(scores[best]) if k != best else (0.0, 0.0, 0) for k in t["form"]]
    t["loto_vs_best"] = [v[0] for v in vs]
    t["loto_vs_best_se"] = [v[1] for v in vs]
    t["d_aic"] = t["aic_ml"] - t.loc[t["form"] == ref, "aic_ml"].iloc[0]
    t["chosen"] = t["form"] == choose(t)
    return t


def choose(t: pd.DataFrame) -> str:
    """The form `RULE` picks from a `compare` table (if no form is eligible, every form is: the crop's
    report says so and publishing refuses an uncalibrated form)."""
    pool = t[t["eligible"]] if "eligible" in t and t["eligible"].any() else t
    tied = pool[(pool["loto_vs_best"] >= -TIE_SE * pool["loto_vs_best_se"]) | (pool["loto_vs_best"] == 0)]
    tied = tied[tied["aic_ml"] <= tied["aic_ml"].min() + AIC_MARGIN]
    if "calibration_chi2" in tied and tied["calibration_chi2"].notna().all():
        tied = tied[tied["calibration_chi2"] <= tied["calibration_chi2"].min() + CHI2_MARGIN]
    return str(tied.sort_values(["fixed", "aic_ml"]).iloc[0]["form"])


def zero_terms(fit: MetaFit, names: Sequence[str], position: int = 0) -> MetaFit:
    """A copy of `fit` with fixed terms `names` added at `position` as exactly 0 (no variance): a form
    through the origin in the linear form's columns, so the linear form's consumers read it unchanged.
    Not for `loto` (its design gains zero columns)."""
    import copy

    f = copy.copy(fit)
    fixed = list(fit.fixed)
    for i, n in enumerate(names):
        fixed.insert(position + i, n)

    def pad_s(s: pd.Series) -> pd.Series:
        return s.reindex(fixed).fillna(0.0)

    def pad_m(m: pd.DataFrame) -> pd.DataFrame:
        return m.reindex(index=fixed, columns=fixed).fillna(0.0)

    f.zero_fixed = list(names)  # report.model_text: REML criteria not comparable with the full form's
    f.fixed = fixed
    f.beta = pad_s(fit.beta)
    f.cov_beta = pad_m(fit.cov_beta)
    f.coefficients = fit.coefficients.reindex(columns=fixed).fillna(0.0)
    f.coefficient_cov = {k: pad_m(v) for k, v in fit.coefficient_cov.items()}
    if fit.X is not None:
        X = pd.DataFrame(fit.X, columns=fit.fixed).reindex(columns=fixed).fillna(0.0)
        f.X = X.to_numpy()
    return f


# ── moderators ──


MODERATOR_RULE = (
    "adopted only if the user can supply it (the app or API could ask), the leave-trial-out log score "
    "improves by at least 2 paired SE and ML AIC by at least 4; never year. A moderator adds an input and "
    "changes every answer, so the bar is higher than for choosing among forms, one of which must be used."
)


def moderator_test(
    rows: pd.DataFrame,
    form: Form,
    sampling: SamplingCov,
    terms: dict[str, np.ndarray],
    base_ml: MetaFit | None = None,
    base_reml: MetaFit | None = None,
    base_loto: Loto | None = None,
    **kw,
) -> dict:
    """A moderator's fixed columns added to `form`: likelihood-ratio test (ML), ΔAIC, the leave-trial-out
    gain with its paired SE, and the share of the heterogeneity (trial + residual variance, REML) it
    explains (negative when the estimate rises: noise)."""
    from scipy.stats import chi2

    extra = kw.pop("extra", None) or {}
    base_ml = base_ml or fit_form(rows, form, sampling, extra=extra, method="ML", **kw)
    base_reml = base_reml or fit_form(rows, form, sampling, extra=extra, **kw)
    base_loto = base_loto or loto(base_reml)
    ml = fit_form(rows, form, sampling, extra=extra | terms, method="ML", **kw)
    reml = fit_form(rows, form, sampling, extra=extra | terms, **kw)
    sc = loto(reml)
    gain, gain_se, unscored = sc.diff(base_loto)
    lr = base_ml.reml - ml.reml
    df = len(terms)
    het0 = base_reml.field_sd**2
    het1 = reml.field_sd**2
    return {
        "terms": df,
        "lr": lr,
        "p": float(chi2.sf(max(lr, 0.0), df)),
        "d_aic": ml.aic - base_ml.aic,
        "loto_gain": gain,
        "loto_gain_se": gain_se,
        "loto_trials_unscored": unscored,
        "field_sd": reml.field_sd,
        "heterogeneity_explained": 1 - het1 / het0 if het0 > 0 else np.nan,
        "estimates": {t: (float(reml.beta[t]), float(np.sqrt(reml.cov_beta.loc[t, t]))) for t in terms},
        "fit": reml,
    }


def moderators(
    rows: pd.DataFrame,
    form: Form,
    sampling: SamplingCov,
    tests: dict[str, tuple[dict[str, np.ndarray], bool]],
    **kw,
) -> tuple[pd.DataFrame, dict[str, dict]]:
    """`moderator_test` for each {name: (terms, askable)}: a table with `adopted` by `MODERATOR_RULE`,
    and each test's estimates and REML fit by name."""
    base_ml = fit_form(rows, form, sampling, method="ML", **kw)
    base_reml = fit_form(rows, form, sampling, **kw)
    base_loto = loto(base_reml)
    out, detail = [], {}
    for name, (terms, askable) in tests.items():
        if not terms:
            continue
        r = moderator_test(rows, form, sampling, terms, base_ml, base_reml, base_loto, **kw)
        adopted = bool(
            askable
            and "year" not in name
            and r["loto_gain"] >= TIE_SE * r["loto_gain_se"]
            and r["d_aic"] <= -AIC_MARGIN
        )
        out.append(
            {
                "moderator": name,
                "askable": askable,
                **{
                    k: r[k]
                    for k in (
                        "terms",
                        "lr",
                        "p",
                        "d_aic",
                        "loto_gain",
                        "loto_gain_se",
                        "loto_trials_unscored",
                        "field_sd",
                        "heterogeneity_explained",
                    )
                },
                "adopted": adopted,
            }
        )
        detail[name] = r
    t = pd.DataFrame(out)
    t.attrs["base_field_sd"] = base_reml.field_sd
    return t, detail


def indicators(labels: np.ndarray | pd.Series, reference: str, prefix: str) -> dict[str, np.ndarray]:
    """Treatment-coded indicator columns of `labels` against `reference` (levels in sorted order)."""
    lab = np.asarray(labels).astype(str)
    return {f"{prefix}{lv}": (lab == lv).astype(float) for lv in sorted(set(lab)) if lv != reference}


# ── pressure classes ──


@dataclass(frozen=True)
class PressureClasses:
    """Disease-pressure classes on untreated severity: class j is cuts[j−1] ≤ S < cuts[j]."""

    labels: list[str]
    cuts: list[float]
    representative: list[float]  # the severity each class's prediction uses
    trials: list[int]  # environments (trials, or alfalfa trial × cut) in the class
    severity_range: list[tuple[float, float]]  # observed min, max of the class's trials
    basis: str  # how `representative` was chosen
    medians: list[float] = field(default_factory=list)  # the class's median environment severity

    def code(self, severity: float | np.ndarray) -> np.ndarray:
        return class_codes(np.atleast_1d(severity), self.cuts)

    def as_dict(self) -> dict:
        lows = [0.0, *self.cuts]
        highs = [*self.cuts, None]
        return {
            "basis": self.basis,
            "rule": "class j holds untreated severity from its lower bound (included) to its upper bound "
            "(excluded); the last class has no upper bound",
            "classes": [
                {
                    "id": _slug(lab),
                    "label": lab,
                    "lower": lo,
                    "upper": hi,
                    "representative_severity": rep,
                    "trials": n,
                    "observed_min": rng[0],
                    "observed_max": rng[1],
                }
                for lab, lo, hi, rep, n, rng in zip(
                    self.labels,
                    lows,
                    highs,
                    self.representative,
                    self.trials,
                    self.severity_range,
                    strict=True,
                )
            ],
        }


def _slug(label: str) -> str:
    """'Moderate or high (DIX 20 or more)' → 'moderate-or-high'."""
    import re

    return re.sub(r"[^a-z0-9]+", "-", label.split(" (")[0].lower()).strip("-")


def pressure_classes(
    rows: pd.DataFrame,
    cuts: Sequence[float],
    labels: Sequence[str],
    severity: str = "severity_check",
    by: Sequence[str] = ("trial_id",),
) -> PressureClasses:
    """Classes from cut points, each with the mean untreated severity of its environments as the
    representative severity: an environment is a trial (`by`; alfalfa: trial × cut × cutting interval,
    each cut its own pressure), counted once, its severity the mean over its rows."""
    t = rows.groupby(list(by), dropna=False)[severity].mean()
    codes = class_codes(t.to_numpy(), cuts)
    reps, ns, rng, meds = [], [], [], []
    for j in range(len(cuts) + 1):
        s = t.to_numpy()[codes == j]
        reps.append(float(s.mean()) if len(s) else float("nan"))
        meds.append(float(np.median(s)) if len(s) else float("nan"))
        ns.append(len(s))
        rng.append((float(s.min()), float(s.max())) if len(s) else (float("nan"), float("nan")))
    unit = "trial" if list(by) == ["trial_id"] else " × ".join(by)
    return PressureClasses(
        list(labels), [float(c) for c in cuts], reps, ns, rng,
        f"the mean untreated severity of the class's environments (each {unit} once, the mean of its rows)",
        meds,
    )  # fmt: skip


def class_predictions(
    fit: MetaFit,
    design: Callable[[str, dict[str, float]], np.ndarray],
    classes: PressureClasses,
    programs: Sequence[str] | None = None,
    inputs: dict[str, float] | None = None,
    severity_input: str = "severity",
) -> pd.DataFrame:
    """Per program × class: the predicted benefit at the class's representative severity (other inputs at
    `inputs`), its SE (the program's coefficient covariance, θ as known) and the field SD for the chance
    to break even."""
    out = []
    for p in programs or fit.programs:
        for lab, rep in zip(classes.labels, classes.representative, strict=True):
            m, se = fit.predict(p, design(p, {**(inputs or {}), severity_input: rep}))
            out.append(
                {
                    "program": p,
                    "class": lab,
                    "severity": rep,
                    "benefit": float(m[0]),
                    "se": float(se[0]),
                    "field_sd": fit.field_sd,
                }
            )
    return pd.DataFrame(out)


def observed_ranges(rows: pd.DataFrame, columns: dict[str, str], by: str = "published") -> dict[str, dict]:
    """Per program, the observed range of each input over its rows ({input name: column}): min, 5%,
    median, 95%, max, and the trials behind it (L12: flag inputs outside it)."""
    out: dict[str, dict] = {}
    for p, g in rows.groupby(by):
        r = {}
        for name, col in columns.items():
            v = g[col].dropna()
            if not len(v):
                continue
            q = v.quantile([0, 0.05, 0.5, 0.95, 1.0]).to_numpy()
            r[name] = dict(zip(("min", "p05", "median", "p95", "max"), map(float, q), strict=True))
        r["trials"] = int(g["trial_id"].nunique())
        out[str(p)] = r
    return out


def class_economics(preds: pd.DataFrame, costs: dict[str, float], revenue: float) -> pd.DataFrame:
    """`class_predictions` priced: net = revenue · benefit − cost ($/A), its 95% interval, and the chance to
    break even in a field like the user's, P(benefit > cost / revenue) with the benefit ~ N(mean, SE² +
    field SD²) (D8, D9). Programs without a cost are left out."""
    from scipy.stats import norm

    z = 1.959963984540054
    p = preds[preds["program"].isin(costs)].copy()
    p["total_cost"] = p["program"].map(costs)
    p["net"] = revenue * p["benefit"] - p["total_cost"]
    p["net_lo95"] = p["net"] - z * revenue * p["se"]
    p["net_hi95"] = p["net"] + z * revenue * p["se"]
    sd = np.sqrt(p["se"] ** 2 + p["field_sd"] ** 2)
    p["p_breakeven"] = norm.sf(p["total_cost"] / revenue, p["benefit"], sd)
    return p


# ── calibration: the model's class predictions against the trials ──

CALIBRATION_SE = 2.0
CALIBRATION_MIN = 0.01  # a gap under 1 percentage point of benefit is immaterial
CALIBRATION_P = 0.05
CALIBRATION_RULE = (
    "per pressure class, each environment (trial; alfalfa trial × cut × interval) counted once: the gap is "
    "the mean over the class's environments of (observed − predicted) mean benefit, the prediction being "
    "what the API would give for each row (its program's coefficients at the row's own untreated severity "
    "and the program's θ, other terms at the row's values), and its SE the SD of the environments' gaps "
    "over √(environments) (clustered by environment: it includes the sampling noise). A class fails when "
    "|gap| > 2 SE and |gap| > 1 percentage point; the form fails when any class with at least 5 environments "
    "fails, or the joint χ² of the classes' z (each class's environments are separate) has p < 0.05. Classes "
    "under 5 environments are reported, not gated. Finer severity bins are reported, not gated."
)


@dataclass
class Calibration:
    """`calibration`'s result: per class and per finer bin, observed vs predicted mean benefit (and in
    crop units per acre, the predictions times each row's check yield), the gap and its SE."""

    classes: pd.DataFrame
    fine: pd.DataFrame
    chi2: float
    df: int
    p: float
    passed: bool
    failures: list[str]

    def worst(self) -> dict:
        g = self.classes[self.classes["gated"]]
        if g.empty:
            return {}
        r = g.loc[g["z"].abs().idxmax()]
        return {"class": r["class"], "gap": float(r["gap"]), "z": float(r["z"])}

    def as_dict(self) -> dict:
        return {
            "rule": CALIBRATION_RULE,
            "passed": self.passed,
            "failures": self.failures,
            "chi2": self.chi2,
            "df": self.df,
            "p": self.p,
            "classes": self.classes,
            "fine": self.fine,
        }


def predict_rows(fit: MetaFit, X: pd.DataFrame, programs: Sequence[str]) -> np.ndarray:
    """Each row's predicted benefit: its design row (`X`, columns by name; a fixed term `X` lacks is 0,
    e.g. a nuisance term) times its program's coefficients."""
    Xa = X.reindex(columns=list(fit.fixed)).fillna(0.0).to_numpy(float)
    coef = fit.coefficients.loc[list(programs)].to_numpy(float)
    return (Xa * coef).sum(1)


def _bins(env: pd.DataFrame, codes: np.ndarray, labels: Sequence[str], min_env: int) -> pd.DataFrame:
    out = []
    for j, lab in enumerate(labels):
        e = env[codes == j]
        k = len(e)
        se = float(e["gap"].std(ddof=1) / np.sqrt(k)) if k > 1 else np.nan
        se_u = float(e["gap_units"].std(ddof=1) / np.sqrt(k)) if k > 1 else np.nan
        gap = float(e["gap"].mean()) if k else np.nan
        z = gap / se if k > 1 and se > 0 else np.nan
        gated = k >= min_env
        fails = bool(gated and abs(gap) > CALIBRATION_SE * se and abs(gap) > CALIBRATION_MIN)
        out.append(
            {
                "class": lab,
                "environments": k,
                "rows": int(e["rows"].sum()) if k else 0,
                "observed": float(e["obs"].mean()) if k else np.nan,
                "observed_median": float(e["obs"].median()) if k else np.nan,
                "predicted": float(e["pred"].mean()) if k else np.nan,
                "gap": gap,
                "se": se,
                "z": z,
                "observed_units": float(e["obs_units"].mean()) if k else np.nan,
                "predicted_units": float(e["pred_units"].mean()) if k else np.nan,
                "gap_units": float(e["gap_units"].mean()) if k else np.nan,
                "se_units": se_u,
                "check_yield": float(e["check"].mean()) if k else np.nan,
                "gated": gated,
                "fails": fails,
            }
        )
    return pd.DataFrame(out)


def calibration(
    fit: MetaFit,
    rows: pd.DataFrame,
    X_api: pd.DataFrame,
    cuts: Sequence[float],
    labels: Sequence[str],
    by: Sequence[str] = ("trial_id",),
    fine_cuts: Sequence[float] | None = None,
    severity: str = "severity_check",
    min_env: int | None = None,
    response: str = "yield_benefit",
    program: str = "published",
) -> Calibration:
    """`fit`'s predictions for `rows` (`X_api`: each row's design as the API evaluates it) against the
    observed benefit, by pressure class of the environments' mean untreated severity (`cuts`, `labels`,
    environments `by`, as `pressure_classes`) and by `fine_cuts`; `CALIBRATION_RULE`."""
    from scipy.stats import chi2 as chi2_dist

    min_env = THIN_CLASS if min_env is None else min_env
    pred = predict_rows(fit, X_api, rows[program].to_numpy())
    ok = np.isfinite(pred)  # rows of a program without a θ (not published) have no API prediction
    rows, pred = rows[ok], pred[ok]
    d = rows.assign(
        _pred=pred,
        _gap=rows[response].to_numpy(float) - pred,
        _obs_u=(rows["yield_treated"] - rows["yield_check"]).to_numpy(float),
        _pred_u=pred * rows["yield_check"].to_numpy(float),
    )
    d["_gap_u"] = d["_obs_u"] - d["_pred_u"]
    env = d.groupby(list(by), dropna=False).agg(
        sev=(severity, "mean"), obs=(response, "mean"), pred=("_pred", "mean"), gap=("_gap", "mean"),
        obs_units=("_obs_u", "mean"), pred_units=("_pred_u", "mean"), gap_units=("_gap_u", "mean"),
        check=("yield_check", "mean"), rows=(response, "size"),
    )  # fmt: skip
    sev = env["sev"].to_numpy()
    classes = _bins(env, class_codes(sev, cuts), labels, min_env)
    if fine_cuts:
        fl = [f"under {fine_cuts[0]:g}"] + [f"{a:g}–{b:g}" for a, b in pairwise(fine_cuts)]
        fl += [f"{fine_cuts[-1]:g} or more"]
        fine = _bins(env, class_codes(sev, fine_cuts), fl, min_env).assign(gated=False, fails=False)
    else:
        fine = pd.DataFrame()
    g = classes[classes["gated"] & classes["z"].notna()]
    chi2 = float((g["z"] ** 2).sum())
    df = len(g)
    p = float(chi2_dist.sf(chi2, df)) if df else np.nan
    failures = [
        f"{r['class']}: gap {r['gap']:+.4f} (SE {r['se']:.4f})"
        for _, r in classes[classes["fails"]].iterrows()
    ]
    if df and p < CALIBRATION_P:
        failures.append(f"joint χ² {chi2:.2f} on {df} df, p = {p:.3f}")
    return Calibration(classes, fine, chi2, df, p, not failures, failures)


def plausibility(
    cal: Calibration, econ: pd.DataFrame, crop_yield: float, revenue: float, unit: str = "bu/A"
) -> pd.DataFrame:
    """Per class at the default inputs (`econ`: `class_economics`): programs priced and expected to pay,
    the predicted benefit (median over programs, and its range) in proportion and in `unit` at the default
    yield, beside the trials' observed mean benefit in the class (proportion, and in `unit` at the trials'
    own yields and scaled to the default yield)."""
    out = []
    for c, e in econ.groupby("class", sort=False):
        k = cal.classes.set_index("class").reindex([c]).iloc[0]
        out.append(
            {
                "class": c,
                "programs": len(e),
                "pay": int((e["net"] > 0).sum()),
                "predicted_median": float(e["benefit"].median()),
                "predicted_min": float(e["benefit"].min()),
                "predicted_max": float(e["benefit"].max()),
                f"predicted_{unit}": float(e["benefit"].median() * crop_yield),
                "observed": k["observed"],
                "observed_median": k["observed_median"],
                f"observed_{unit}_at_default_yield": k["observed"] * crop_yield,
                f"observed_{unit}_in_trials": k["observed_units"],
                "trials_check_yield": k["check_yield"],
                "median_cost": float(e["total_cost"].median()),
                "breakeven_benefit_median": float(e["total_cost"].median() / revenue),
            }
        )
    return pd.DataFrame(out)


# ── a crop's study: weights, forms, moderators, classes ──


@dataclass
class Study:
    """What `study` found for one crop (the report and fit.json carry it)."""

    moderation: object  # prepare.Moderation
    weights: (
        pd.DataFrame
    )  # per V₀ choice (own, pooled, moderated at row or unit scale): β, field SD, AIC, LOTO
    forms: pd.DataFrame  # `compare`
    chosen: str
    form_fits: dict[str, MetaFit]
    moderators: pd.DataFrame
    moderator_detail: dict[str, dict]
    classes: PressureClasses
    calibrations: dict[str, Calibration] = field(default_factory=dict)  # per form
    forms_by_name: dict[str, Form] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def calibration(self) -> Calibration:
        """The chosen form's calibration."""
        return self.calibrations[self.chosen]


@dataclass(frozen=True)
class Api:
    """How the API evaluates a crop's rows: `rows(r)` replaces each row's observed disease contrast with
    the program's θ applied to its untreated severity (what the API computes); `extra(r)` the extra fixed
    columns at the API's values (e.g. a nuisance term at 0). Calibration predicts from these."""

    rows: Callable[[pd.DataFrame], pd.DataFrame]
    extra: Callable[[pd.DataFrame], dict[str, np.ndarray]] | None = None

    def design(self, form: Form, r: pd.DataFrame) -> pd.DataFrame:
        a = self.rows(r)
        X = form.columns(a)
        return X.assign(**self.extra(a)) if self.extra else X


WEIGHTS = (  # (label, variance, scale): the published one last
    ("own", "own", "unit"),
    ("pooled", "pooled", "unit"),
    ("moderated, at each row's means", "moderated", "row"),
    ("moderated", "moderated", "unit"),
)


def weights_table(
    rows: pd.DataFrame,
    form: Form,
    extra=None,
    api: Api | None = None,
    classes: tuple[Sequence[float], Sequence[str], Sequence[str]] | None = None,
    **kw,
) -> pd.DataFrame:
    """The `form` with V₀ from each unit's own MSE, the pooled CV, and the moderated MSE (at each row's own
    means, the D16 step 2 choice, and at the unit's mean yield, `prepare.SCALE`): β, field SD, ML AIC, the
    leave-trial-out log score with its paired SE against `own`, and with `api` and `classes` (cuts,
    labels, environments) the calibration (`calibration`: passed, χ² p, each class's gap)."""
    from pipeline.fit import prepare

    out, scores = [], {}
    for label, v, scale in WEIGHTS:
        S = prepare.benefit_sampling_cov(rows, variance=v, scale=scale)
        f = fit_form(rows, form, S, extra=extra, **kw)
        ml = fit_form(rows, form, S, extra=extra, method="ML", **kw)
        scores[label] = loto(f)
        se = np.sqrt(np.diag(f.cov_beta.to_numpy()))
        r = {
            "variance": label,
            **{t: f.beta[t] for t in form.random},
            **{f"{t}_se": se[f.fixed.index(t)] for t in form.random},
            "field_sd": f.field_sd,
            "sampling_sd": f.sampling_sd,
            "aic_ml": ml.aic,
            "loto_log_score": scores[label].log_score,
        }
        if api is not None and classes is not None:
            X = api.design(form, rows)
            c = calibration(f, rows, X, classes[0], classes[1], by=classes[2])
            r["calibrated"] = c.passed
            r["calibration_p"] = c.p
            r["class_gaps"] = "; ".join(
                f"{g:+.3f} ± {e:.3f}" for g, e in zip(c.classes["gap"], c.classes["se"], strict=True)
            )
        out.append(r)
    t = pd.DataFrame(out)
    t["loto_vs_own"] = t["loto_log_score"] - scores["own"].log_score
    t["loto_vs_own_se"] = [scores[v].se_diff(scores["own"]) if v != "own" else 0.0 for v in t["variance"]]
    return t


def study(
    rows: pd.DataFrame,
    forms: dict[str, tuple[Form, int]],
    ref: str,
    tests: dict[str, tuple[dict[str, np.ndarray], bool]],
    cuts: Sequence[float],
    labels: Sequence[str],
    api: Api,
    extra: dict[str, np.ndarray] | None = None,
    by: Sequence[str] = ("trial_id",),
    fine_cuts: Sequence[float] | None = None,
    **kw,
) -> Study:
    """Weights, forms (`forms`: {name: (form, parameters outside the design)}, `ref` the current one) with
    each form's calibration (`api`: how the API evaluates the rows), moderators on the chosen form, and
    pressure classes (`cuts`, `labels`, environments `by`), all with the published V₀ (moderated at the
    unit's mean yield) and the extra fixed columns `extra` (e.g. alfalfa's terms)."""
    from pipeline.fit import prepare

    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    weights = weights_table(rows, forms[ref][0], extra, api=api, classes=(cuts, labels, by), **kw)
    fits, cals = {}, {}
    for name, (form, k) in forms.items():
        f = fit_form(rows, form, S, extra=extra, **kw)
        ml = fit_form(rows, form, S, extra=extra, method="ML", **kw)
        fits[name] = (f, ml, k)
        cals[name] = calibration(f, rows, api.design(form, rows), cuts, labels, by=by, fine_cuts=fine_cuts)
    table = compare(fits, ref, calibrations=cals, kinds={k: v[0].kind for k, v in forms.items()})
    chosen = str(table.loc[table["chosen"], "form"].iloc[0])
    notes = []
    if not table["eligible"].any():
        notes.append("No form passes calibration: the rule chose among all forms, and publishing refuses.")
    mod_t, detail = (
        moderators(rows, forms[chosen][0], S, tests, extra=extra, **kw) if tests else (pd.DataFrame(), {})
    )
    classes = pressure_classes(rows, cuts, labels, by=by)
    return Study(
        moderation=prepare.moderation(rows),
        weights=weights,
        forms=table,
        chosen=chosen,
        form_fits={k: v[0] for k, v in fits.items()},
        moderators=mod_t,
        moderator_detail=detail,
        classes=classes,
        calibrations=cals,
        forms_by_name={k: v[0] for k, v in forms.items()},
        notes=notes,
    )


THIN_CLASS = 5  # a class with fewer environments than this is flagged thin
