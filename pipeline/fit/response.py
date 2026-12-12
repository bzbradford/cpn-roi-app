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


TIE_SE = 2.0  # a leave-trial-out difference under this many paired SEs is a tie
AIC_MARGIN = 4.0  # among tied forms, ML AIC within this of the best is a tie too
RULE = (
    "the best leave-trial-out log score; forms within 2 paired SE of it are tied with it, and among those "
    "any more than 4 ML AIC units above the lowest drop out; of the rest, the fewest fixed parameters "
    "(then the lower AIC). Fixed before the final comparison; the AIC step was added after corn's origin "
    "form came within 2 SE on the noisy trial-level score while 14 AIC units worse."
)


def compare(
    fits: dict[str, tuple[MetaFit, MetaFit, int]], ref: str, trial: Sequence[str] | None = None
) -> pd.DataFrame:
    """A table of forms: {name: (REML fit, ML fit, extra parameters not in the design)}: ML AIC and its
    difference from `ref`, the leave-trial-out log score, its difference from `ref` and from the best with
    the paired SEs, the RMSE of trial means, the calibration (mean z²), the field SD, and `chosen` by
    `RULE` (`choose`). `trial` labels the rows (else each fit's trial grouping)."""
    scores = {k: loto(f, trial) for k, (f, _, _) in fits.items()}
    best = max(scores, key=lambda k: scores[k].log_score)
    out = []
    for k, (f, ml, extra) in fits.items():
        s = scores[k]
        d_ref, se_ref, _ = s.diff(scores[ref]) if k != ref else (0.0, 0.0, 0)
        d_best, se_best, _ = s.diff(scores[best]) if k != best else (0.0, 0.0, 0)
        out.append(
            {
                "form": k,
                "fixed": len(f.fixed) + extra,
                "aic_ml": ml.aic + 2 * extra,
                "loto_log_score": s.log_score,
                "loto_trials_unscored": int(s.per_trial["log_score"].isna().sum()),
                "loto_diff": d_ref,
                "loto_diff_se": se_ref,
                "loto_vs_best": d_best,
                "loto_vs_best_se": se_best,
                "rmse_trial_mean": s.rmse_trial_mean,
                "z2_mean": s.z2_mean,
                "field_sd": f.field_sd,
                "reml": f.reml,
            }
        )
    t = pd.DataFrame(out)
    t["d_aic"] = t["aic_ml"] - t.loc[t["form"] == ref, "aic_ml"].iloc[0]
    t["chosen"] = t["form"] == choose(t)
    return t


def choose(t: pd.DataFrame) -> str:
    """The form `RULE` picks from a `compare` table."""
    tied = t[(t["loto_vs_best"] >= -TIE_SE * t["loto_vs_best_se"]) | (t["loto_vs_best"] == 0)]
    tied = tied[tied["aic_ml"] <= tied["aic_ml"].min() + AIC_MARGIN]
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


# ── a crop's study: weights, forms, moderators, classes ──


@dataclass
class Study:
    """What `study` found for one crop (the report and fit.json carry it)."""

    moderation: object  # prepare.Moderation
    weights: pd.DataFrame  # per V₀ choice (own, pooled, moderated): β, field SD, ML AIC, LOTO
    forms: pd.DataFrame  # `compare`
    chosen: str
    form_fits: dict[str, MetaFit]
    moderators: pd.DataFrame
    moderator_detail: dict[str, dict]
    classes: PressureClasses
    notes: list[str] = field(default_factory=list)


def weights_table(rows: pd.DataFrame, form: Form, extra=None, **kw) -> pd.DataFrame:
    """The `form` with V₀ from each unit's own MSE, the pooled CV, and the moderated MSE: β, field SD, ML
    AIC (comparable: the same rows and fixed effects; V₀ is data, not a parameter) and the leave-trial-out
    log score with its paired SE against `own`."""
    from pipeline.fit import prepare

    out, scores = [], {}
    for v in ("own", "pooled", "moderated"):
        S = prepare.benefit_sampling_cov(rows, variance=v)
        f = fit_form(rows, form, S, extra=extra, **kw)
        ml = fit_form(rows, form, S, extra=extra, method="ML", **kw)
        scores[v] = loto(f)
        se = np.sqrt(np.diag(f.cov_beta.to_numpy()))
        out.append(
            {
                "variance": v,
                **{t: f.beta[t] for t in form.random},
                **{f"{t}_se": se[f.fixed.index(t)] for t in form.random},
                "field_sd": f.field_sd,
                "sampling_sd": f.sampling_sd,
                "aic_ml": ml.aic,
                "loto_log_score": scores[v].log_score,
            }
        )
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
    extra: dict[str, np.ndarray] | None = None,
    by: Sequence[str] = ("trial_id",),
    **kw,
) -> Study:
    """Weights, forms (`forms`: {name: (form, parameters outside the design)}, `ref` the current one),
    moderators on the chosen form, and pressure classes (`cuts`, `labels`, environments `by`), all with
    the moderated V₀ (yield_model.SAMPLING) and the extra fixed columns `extra` (e.g. alfalfa's terms)."""
    from pipeline.fit import prepare

    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    weights = weights_table(rows, forms[ref][0], extra, **kw)
    fits = {}
    for name, (form, k) in forms.items():
        f = fit_form(rows, form, S, extra=extra, **kw)
        ml = fit_form(rows, form, S, extra=extra, method="ML", **kw)
        fits[name] = (f, ml, k)
    table = compare(fits, ref)
    chosen = str(table.loc[table["chosen"], "form"].iloc[0])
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
    )


THIN_CLASS = 5  # a class with fewer environments than this is flagged thin
