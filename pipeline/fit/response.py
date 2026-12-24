"""The response's shape, its selection, and disease-pressure classes (D16 step 2).

A crop's yield benefit is modelled in the meta-analytic model (`meta`) with a response *form*: the design
columns the fixed effects and the program deviations act on, built from each row's non-treated severity S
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

**Pressure classes** (`PressureClasses`): cut points on non-treated severity, a label per class and a
representative severity (the mean of the class's trials' non-treated severity, each trial once: for a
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
from scipy.stats import norm

from pipeline.fit import pool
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
    # per row (the fit's order): its benefit predicted from the other trials and the predictive SD (the
    # field SD at its severity, its sampling error and the coefficients' uncertainty); NaN where unscored
    per_row: pd.DataFrame | None = None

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
        if "trial" not in fit.group_labels:  # `prepare.random_groups` drops it when each trial is one row
            raise ValueError(
                "the fit has no trial grouping (one row per trial?): give the rows' trial labels"
            )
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
    row_pred = np.full(len(y), np.nan)
    row_sd = np.full(len(y), np.nan)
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
        row_pred[idx] = y[idx] - e
        row_sd[idx] = np.sqrt(np.diag(C))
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
    for c in ("mean_error", "mean_se", "z2"):  # every fold unscored (e.g. a fixed term per fold's level)
        if c not in pt:
            pt[c] = np.nan
    return Loto(
        log_score=float(pt["log_score"].sum()),  # over the trials scored
        per_trial=pt,
        rmse_trial_mean=float(np.sqrt((pt["mean_error"] ** 2).mean())),
        z2_mean=float(pt["z2"].mean()),
        per_row=pd.DataFrame({"trial": trial, "pred": row_pred, "sd": row_sd, "y": y}),
    )


def z2_by_class(lo: Loto, rows: pd.DataFrame, cuts: Sequence[float], labels: Sequence[str]) -> pd.DataFrame:
    """Review A's diagnostic: per pressure class (a trial's class by its mean non-treated severity), the mean
    of the trials' leave-trial-out z² (each trial's mean benefit against its prediction from the others,
    standardised by its predictive SD): ≈ 1 in every class when the predictive's spread is right."""
    sev = rows.groupby("trial_id")["severity_check"].mean()
    pt = lo.per_trial.dropna(subset=["z2"]).copy()
    pt["class"] = class_codes(sev.reindex(pt["trial"].astype(str)).to_numpy(), cuts)
    out = []
    for j, lab in enumerate(labels):
        g = pt[pt["class"] == j]
        out.append({"class": lab, "trials": len(g), "z2_mean": float(g["z2"].mean()) if len(g) else np.nan,
                    "z2_median": float(g["z2"].median()) if len(g) else np.nan})  # fmt: skip
    return pd.DataFrame(out)


BREAKEVEN_BINS = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)


def breakeven_calibration(
    lo: Loto,
    rows: pd.DataFrame,
    costs: dict[str, float],
    revenue: float,
    cuts: Sequence[float],
    labels: Sequence[str],
    scale: str = "proportion",
) -> dict[str, pd.DataFrame]:
    """Does the chance to break even match the trials? For each row of a priced program: the predicted
    chance that its *observed* benefit clears the program's break-even (cost / revenue at the default
    inputs), from its leave-trial-out predictive (mean, and SD with the field SD at its severity, its own
    sampling error and the coefficients' uncertainty: the observed result carries plot noise, so it is
    compared with the predictive of the observed result, not the API's chance for a field's true benefit);
    against the share of rows that did. By predicted bin and by pressure class (a row's class by its trial's
    mean severity); SEs clustered by trial. On the log `scale` the break-even is ln(1 + cost / revenue), the
    same event."""
    from scipy.stats import norm

    pr = lo.per_row.reset_index(drop=True)
    d = rows.reset_index(drop=True).assign(pred=pr["pred"], sd=pr["sd"])
    d = d[d["published"].isin(costs) & d["pred"].notna()].copy()
    d["threshold"] = on_scale(d["published"].map(costs).to_numpy(float) / revenue, scale)
    d["p"] = norm.sf(d["threshold"], d["pred"], d["sd"])
    d["paid"] = (d["yield_benefit"] > d["threshold"]).astype(float)
    sev = rows.groupby("trial_id")["severity_check"].transform("mean").reset_index(drop=True)
    d["class"] = class_codes(sev.loc[d.index].to_numpy(), cuts)

    def summary(g: pd.DataFrame, label: str) -> dict:
        diff = (g["paid"] - g["p"]).groupby(g["trial_id"]).sum()
        k = len(diff)
        se = float(np.sqrt(k / (k - 1) * (diff**2).sum()) / len(g)) if k > 1 else np.nan
        gap = float((g["paid"] - g["p"]).mean())
        return {"group": label, "rows": len(g), "trials": int(g["trial_id"].nunique()),
                "predicted": float(g["p"].mean()), "observed": float(g["paid"].mean()), "gap": gap, "se": se,
                "z": gap / se if se and se > 0 else np.nan}  # fmt: skip

    bins = pd.cut(d["p"], list(BREAKEVEN_BINS), include_lowest=True)
    by_bin = pd.DataFrame([summary(g, str(b)) for b, g in d.groupby(bins, observed=True)])
    by_class = pd.DataFrame(
        [summary(d[d["class"] == j], lab) for j, lab in enumerate(labels) if (d["class"] == j).any()]
    )
    return {"by_bin": by_bin, "by_class": by_class, "all": pd.DataFrame([summary(d, "all")])}


# ── forms ──


@dataclass(frozen=True)
class Form:
    """A response form: `columns(rows)` builds the design, `random` the columns programs deviate on."""

    name: str
    kind: str  # linear | origin | step | hinge | level | saturating | averted
    columns: Callable[[pd.DataFrame], pd.DataFrame]
    random: tuple[str, ...]
    params: dict = field(default_factory=dict)  # e.g. cut points, the hinge's knot
    inadmissible: str = ""  # why the form is not plausible a priori (`ADMISSIBILITY`); "" when it is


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
        "a hinge: the slope drops to 0 at the knot (a corner)",
    )


SHAPES = ("exp", "hyperbolic", "log")  # the smooth transforms of severity (`cpn_roi.params.Transform`)


def transform(x: np.ndarray, shape: str, k: float) -> np.ndarray:
    """A severity transform g(x) with constant k, as the API evaluates it (`cpn_roi.roi.transform`):
    `min`, min(x, k) / k (a cap: not smooth, the form published until 2026-12-12); `exp`, 1 − exp(−x / k);
    `hyperbolic`, x / (x + k); `log`, k · log(1 + x / k)."""
    x = np.asarray(x, float)
    if shape == "min":
        return np.minimum(x, k) / k
    if shape == "exp":
        return -np.expm1(-x / k)
    if shape == "hyperbolic":
        return x / (x + k)
    if shape == "log":
        return k * np.log1p(x / k)
    raise ValueError(f"unknown shape {shape!r}")


def level_form(
    knot: float,
    severity: str = "severity_check",
    dd: str = "disease_diff",
    term: str = "disease_diff",
    saturation: float | None = None,
    shape: str = "min",
) -> Form:
    """b0 + b_s · g(S) + b1 · `dd` (or its `saturating` transform): a benefit beside the disease
    difference that rises with the non-treated severity S, g a transform with constant `knot` (`transform`:
    `min` levels off at the knot with a corner and is not admissible; `exp` and `hyperbolic` level off
    smoothly, `log` keeps rising ever more slowly). The constant is profiled and held fixed in the fit and
    the API: its uncertainty is not in the coefficients' covariance. Programs deviate on the intercept and
    the disease term; the severity level is common."""

    def cols(r: pd.DataFrame) -> pd.DataFrame:
        x = r[dd].to_numpy(float)
        if saturation is not None:
            x = saturate(x, saturation)
        return pd.DataFrame(
            {
                "intercept": 1.0,
                "severity_level": transform(r[severity].to_numpy(float), shape, knot),
                term: x,
            },
            index=r.index,
        )

    sat = f", saturating at {saturation:g}" if saturation is not None else ""
    g = {"min": f"min(S, {knot:g})", "exp": f"1 − exp(−S/{knot:g})", "hyperbolic": f"S/(S + {knot:g})",
         "log": f"log(1 + S/{knot:g})"}[shape]  # fmt: skip
    return Form(
        f"{term}{sat} + severity level {g}",
        "level",
        cols,
        ("intercept", term),
        {"knot": knot, "saturation": saturation, "severity": severity, "shape": shape},
        "the severity level levels off at the knot with a corner" if shape == "min" else "",
    )


def averted_form(
    k: float,
    shape: str = "log",
    severity: str = "severity_check",
    treated: str = "severity_treated",
    term: str = "disease_diff",
    unit: float = 0.01,
) -> Form:
    """b0 + b1 · [g(S_check) − g(S_treated)] · `unit`: the disease the program averts measured on a concave
    damage scale g (`transform`, `log`: k · log(1 + S / k)). Each point of severity costs less yield the
    more disease there already is, so the benefit rises with the non-treated severity, ever more slowly, and
    is bounded for a program with θ < 1 (the API's g(S) − g(θ · S) tends to k · log(1 / θ)); for small S it
    is the linear form's (1 − θ) · S. k profiled and held fixed (large k: the linear form)."""
    return Form(
        f"{term} on a damage scale {shape}, k = {k:g}",
        "averted",
        lambda r: pd.DataFrame(
            {
                "intercept": 1.0,
                term: (
                    transform(r[severity].to_numpy(float), shape, k)
                    - transform(r[treated].to_numpy(float), shape, k)
                )
                * unit,
            },
            index=r.index,
        ),
        ("intercept", term),
        {"k": k, "shape": shape},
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
    p = {k: v for k, v in form.params.items() if k in ("knot", "saturation", "cuts", "plus", "shape", "k")}
    return {"kind": form.kind, **p}


def form_from_spec(spec: dict, dd: str = "disease_diff", term: str = "disease_diff") -> Form:
    """The form `form_spec` describes (linear, origin, level, saturating, averted; corn's and soybean's
    terms)."""
    kind = spec["kind"]
    if kind == "linear":
        return linear_form(dd, term)
    if kind == "origin":
        return origin_form(dd, term)
    if kind == "level":
        return level_form(
            spec["knot"], dd=dd, term=term, saturation=spec.get("saturation"), shape=spec.get("shape", "min")
        )
    if kind == "saturating":
        return saturating_form(spec["saturation"], dd, term)
    if kind == "averted":
        return averted_form(spec["k"], spec.get("shape", "log"), term=term)
    raise ValueError(f"no rebuild for form kind {kind!r}")


def class_codes(severity: np.ndarray | pd.Series, cuts: Sequence[float]) -> np.ndarray:
    """Class index of each non-treated severity: class j holds cuts[j−1] ≤ S < cuts[j] (left-closed)."""
    return np.searchsorted(np.asarray(cuts, float), np.asarray(severity, float), side="right")


def step_form(
    cuts: Sequence[float],
    severity: str = "severity_check",
    labels: Sequence[str] | None = None,
    plus: str | None = None,
) -> Form:
    """One level per class of non-treated severity (cut points `cuts`); the program deviation is one shift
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
        f"step in non-treated severity at {', '.join(f'{c:g}' for c in cuts)}"
        + (f" + {plus}" if plus else ""),
        "step",
        cols,
        tuple(names),
        {"cuts": cuts, "labels": list(labels) if labels else None, "severity": severity, "plus": plus},
        "a step: the benefit jumps at each cut point",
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
    slopes: dict[str, tuple[np.ndarray | pd.Series, str]] | None = None,
) -> MetaFit:
    """`form` in the meta-analytic model on `rows` (with V₀ `sampling`), plus `extra` fixed columns and
    `slopes`, random slopes on groupings (`meta.fit_meta`; a step form takes those on a column it has).

    A step form's program deviation is one shift for every class: fitted as a program random intercept
    on a reparametrised design (class 0's level, then each class's difference from it), so every class
    keeps the same shift; the coefficients are mapped back to class levels."""
    X = form.columns(rows)
    if extra:
        X = X.assign(**extra)
    if groups is None:
        from pipeline.fit import prepare

        groups = prepare.random_groups(rows, program)
    rnd = list(random) if random is not None else list(form.random)
    if form.kind == "step":
        names = list(form.random)
        present = [n for n in names if X[n].sum() > 0]
        X = X.drop(columns=[n for n in names if n not in present])
        base = present[0]
        Xr = X.copy()
        Xr[base] = 1.0  # the base column becomes the intercept: level_0 + shift_j
        sl = {k: v for k, v in (slopes or {}).items() if v[1] in Xr}
        f = fit_meta(Xr, rows[response], rows[program], [base] if random is None else rnd, sampling,
                     groups, cov=cov, method=method, slopes=sl or None)  # fmt: skip
        return _step_levels(f, base, present)
    return fit_meta(
        X, rows[response], rows[program], rnd, sampling, groups, cov=cov, method=method, slopes=slopes
    )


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


def profile_smooth(
    rows: pd.DataFrame,
    sampling: SamplingCov,
    families: dict[str, list[tuple[float, Form]]],
    screen: Callable[[MetaFit, Form], list[str]] | None = None,
    **kw,
) -> dict[str, tuple[Form | None, str, Form]]:
    """Each family {name: [(constant, form), …]} (one form, its constant on a grid stated in advance)
    profiled by ML (−2 log L): the best constant among those whose ML fit `screen` passes (the realism
    check: a constant that makes the curve kink or fall is not a plausible one), with a note giving every
    value's −2 log L and violations, and saying when the best is at the grid's edge; and the ML best
    whatever its realism (a term's constant for combining with other terms)."""

    def one(form: Form) -> tuple[float, list[str]]:
        ml = fit_form(rows, form, sampling, method="ML", **kw)
        return ml.reml, screen(ml, form) if screen else []

    fitted = iter(pool.each(one, [form for grid in families.values() for _, form in grid]))
    out = {}
    for name, grid in families.items():
        res = [(c, form, *next(fitted)) for c, form in grid]
        ok = [r for r in res if not r[3]]
        best = min(ok, key=lambda r: r[2]) if ok else None
        ml_best = min(res, key=lambda r: r[2])
        txt = ", ".join(
            f"{c:g} ({v:.1f}{'' if not b else ', not realistic: ' + str(len(b))})" for c, _, v, b in res
        )
        if best is None:
            note = f"{name}: no constant on the grid gives a realistic curve ({txt})"
        else:
            edge = ""
            if best[0] == max(r[0] for r in res):
                edge = " (the largest tried: the curve is effectively the limit at large constants)"
            elif best[0] == min(r[0] for r in res):
                edge = " (the smallest tried)"
            note = f"{name}: by ML profile (−2 log L) over {txt}: {best[0]:g}{edge}"
        out[name] = (best[1] if best else None, note, ml_best[1])
    return out


TIE_SE = 2.0  # a leave-trial-out difference under this many paired SEs is a tie
AIC_MARGIN = 4.0  # among tied forms, ML AIC within this of the best is a tie too
CHI2_MARGIN = 2.0  # among those, a calibration χ² more than this above the best drops out


def smooth_forms(
    rows: pd.DataFrame,
    S: SamplingCov,
    spec: RealismSpec,
    api: Api,
    classes: dict[str, float],
    saturations: Sequence[float],
    level_ks: Sequence[float],
    damage_ks: Sequence[float],
    unit: str = "%",
    **kw,
) -> tuple[dict[str, tuple[Form, int]], list[str]]:
    """The admissible smooth candidates, each constant profiled by ML over its grid among the values whose
    fit passes the realism check: a saturating disease difference; a disease difference on a log damage
    scale; and a smooth severity level (1 − exp(−S/k), S/(S + k), k · log(1 + S/k)) beside the disease
    difference, linear or saturating (at the saturating form's ML constant, whatever that form's own
    realism). `kw`: `fit_form`'s (the published structure's `slopes` and `extra` columns). Corn and soybean."""

    def screen(fit, form):
        return spec.check(fit, form, api, classes).gated

    fam = {
        "disease_diff saturating": [(c, saturating_form(c)) for c in saturations],
        "disease_diff on a log damage scale": [(k, averted_form(k)) for k in damage_ks],
    }
    prof = profile_smooth(rows, S, fam, screen, **kw)
    c = prof["disease_diff saturating"][2].params[
        "saturation"
    ]  # the ML best: a constant for the combinations
    fam2 = {}
    for shape, lab in (("exp", "1 − exp(−S/k)"), ("hyperbolic", "S/(S + k)"), ("log", "k · log(1 + S/k)")):
        fam2[f"severity level {lab} + disease_diff"] = [(k, level_form(k, shape=shape)) for k in level_ks]
        if c is not None:
            fam2[f"severity level {lab} + disease_diff saturating at {c:g}"] = [
                (k, level_form(k, shape=shape, saturation=c)) for k in level_ks
            ]
    prof |= profile_smooth(rows, S, fam2, screen, **kw)
    forms, notes = {}, []
    for form, note, _ in prof.values():
        notes.append(note)
        if form is None:
            continue
        k = 1 + int(form.params.get("saturation") is not None and form.kind == "level")
        if form.kind == "saturating":
            label = f"disease_diff saturating at {form.params['saturation']:g}"
        elif form.kind == "averted":
            label = f"disease_diff on a log damage scale, k = {form.params['k']:g}{unit}"
        else:
            label = form.name
        forms[label] = (form, k)
    return forms, notes


ADMISSIBILITY = (
    "These are biological and economic systems: the yield response the calculator uses must be realistic "
    "and smooth across every input's whole domain. A form is admissible only if it is plausible a priori: "
    "smooth (continuous first derivative: no hinge, cap, knot or step), able to rise monotonically with "
    "the non-treated severity for a program that controls the disease, bounded or at most linear (no curvature accelerating beyond the data), and "
    "sensible at the inputs' range limits; its constants come from grids stated in advance, and its fitted "
    "curves must pass the realism check (`checks.REALISM_RULE`) for every program. Metrics then choose among "
    "admissible forms, never the other way round (the maintainer, 2026-12-12). A benefit near 0 without "
    "disease is reported, not required (D28: fungicides are credited with small yield effects without "
    "disease); until 2026-12-18 it was required here too, aligned before the soybean foliar fit."
)
RULE = (
    "0. admissibility (`ADMISSIBILITY`): hinges, caps and steps are out a priori, and a form whose fit "
    "fails the realism check (`checks.REALISM_RULE` (1), (2), (5): smooth, monotone in severity, no "
    "collapsed interval) is out; (3), 0 at 0 within its interval, and (4), no benefit above the largest "
    "observed, are reported, not counted against a form (D28; (3) counted until 2026-12-18); 1. calibration "
    "(`CALIBRATION_RULE`): a form whose predictions miss the trials' observed mean benefit in a pressure "
    "class is out; a form that fixes a term at 0 (through the origin) is eligible only if it beats the form "
    "with that term by 2 paired SE in leave-trial-out log score, since fixing a term removes its uncertainty "
    "from every interval; 2. the best leave-trial-out log score among the eligible forms; forms within 2 "
    "paired SE of it are tied with it, and among those any more than 4 ML AIC units above the lowest drop "
    "out, then any whose calibration χ² is more than 2 above the lowest; 3. of the rest, the fewest fixed "
    "parameters (counting a profiled constant), then the lower AIC. Steps 1 and the χ² tie-break were added "
    "on 2026-12-12 after the published corn model was found to under-predict the moderate class by half; "
    "step 0 later that day, after the form it chose (a severity level capped at 2.5%) drew a dogleg in the "
    "app's what-if chart."
)


def compare(
    fits: dict[str, tuple[MetaFit, MetaFit, int]],
    ref: str,
    trial: Sequence[str] | None = None,
    calibrations: dict[str, Calibration] | None = None,
    kinds: dict[str, str] | None = None,
    realism: dict | None = None,
    inadmissible: dict[str, str] | None = None,
) -> pd.DataFrame:
    """A table of forms: {name: (REML fit, ML fit, extra parameters not in the design)}: ML AIC and its
    difference from `ref`, the leave-trial-out log score, its difference from `ref` and from the best
    eligible form with the paired SEs, the RMSE of trial means, the mean z², the field SD, the calibration
    (`calibrations`: passed, χ², p, the worst class's gap and z), eligibility and `chosen` by `RULE`
    (`choose`). `kinds` names each form's kind (an `origin` form must beat `ref` clearly). `trial` labels
    the rows (else each fit's trial grouping). `inadmissible`: why a form is out a priori; `realism`: each
    form's `checks.Realism` (a form that fails it is not admissible)."""
    scores = {k: loto(f, trial) for k, (f, _, _) in fits.items()}
    calibrations = calibrations or {}
    kinds = kinds or {}
    realism = realism or {}
    inadmissible = inadmissible or {}
    out = []
    for k, (f, ml, extra) in fits.items():
        s = scores[k]
        d_ref, se_ref, _ = s.diff(scores[ref]) if k != ref else (0.0, 0.0, 0)
        cal = calibrations.get(k)
        calibrated = True if cal is None else cal.passed
        clear = kinds.get(k) != "origin" or (k != ref and d_ref >= TIE_SE * se_ref)
        worst = cal.worst() if cal is not None else {}
        rl = realism.get(k)
        why = inadmissible.get(k, "")
        if not why and rl is not None and rl.gated:
            why = f"not realistic: {len(rl.gated)} violations, e.g. {rl.gated[0]}"
        out.append(
            {
                "form": k,
                "admissible": not why,
                "why_not": why,
                "realism_violations": np.nan if rl is None else len(rl.gated),
                "zero_at_zero": np.nan if rl is None else len(rl.zero_violations),
                "beyond_data": np.nan if rl is None else len(rl.beyond_data),
                "max_kink": np.nan if rl is None or rl.table.empty else float(rl.table["kink"].max()),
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
                "eligible": bool(not why and calibrated and clear),
                "reml": f.reml,
            }
        )
    t = pd.DataFrame(out)
    pool = t[t["eligible"]] if t["eligible"].any() else (t[t["admissible"]] if t["admissible"].any() else t)
    best = str(pool.loc[pool["loto_log_score"].idxmax(), "form"])
    vs = [scores[k].diff(scores[best]) if k != best else (0.0, 0.0, 0) for k in t["form"]]
    t["loto_vs_best"] = [v[0] for v in vs]
    t["loto_vs_best_se"] = [v[1] for v in vs]
    t["d_aic"] = t["aic_ml"] - t.loc[t["form"] == ref, "aic_ml"].iloc[0]
    t["chosen"] = t["form"] == choose(t)
    return t


def choose(t: pd.DataFrame) -> str:
    """The form `RULE` picks from a `compare` table (if no form is eligible, every admissible form is: the
    crop's report says so and publishing refuses an uncalibrated form; an inadmissible form is never
    chosen while an admissible one exists)."""
    pool = t[t["eligible"]] if "eligible" in t and t["eligible"].any() else t
    if "admissible" in pool and not t["eligible"].any() and t["admissible"].any():
        pool = t[t["admissible"]]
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


# ── the tiered adoption rule (D35: R1 kinds, R2 the arbiter by level, R4 materiality, R6 AICc, R7 power) ──

TIERED_SET = (
    "2026-12-17, before any analysis it decides was run (D35; docs/plans/6-adoption-rules.md, package 1)"
)
KINDS = ("form", "adjustment", "moderator", "reported")
# the level a term acts on → the grouping its held-out folds leave out (`arbiter_labels`)
ARBITER = {"trial": "trial", "site": "site", "state": "site", "region": "site", "year": "year"}
ADJUSTMENT_Z = 2.0  # an adjustment's estimate: |z| > 2 (one term), or the Wald test at the same p
ADJUSTMENT_P = float(2 * norm.sf(ADJUSTMENT_Z))  # 0.0455
POWER = 0.80
POWER_Z = float(TIE_SE + norm.ppf(POWER))  # 2.84: an effect this many SE is detected 80% of the time at 2 SE
MATERIAL_MIN = 2.0  # $/acre: the materiality threshold is at least this …
MATERIAL_COST_SHARE = 0.10  # … and at least this share of the median default program cost
MATERIAL_FLIP_SHARE = 0.10  # or "pays or not" flips in this share of the grid's cells
MATERIAL_GRID = (0.8, 1.0, 1.2)  # yield and price, each × these factors of its default
DEGENERATE_SE = 1e-4  # a paired SE below this: the term changed nothing (a pooled SD at 0)
TIERED_RULE = {
    "form": (
        "a form, a response scale or a covariate definition (θ's model, the disease measure): `RULE` "
        "(admissible, calibrated, the best leave-trial-out score, ties within 2 paired SE broken by ML AIC "
        "and then the fewest parameters). AIC stays the row-level ML AIC there, a tie-break only (R6's "
        "second option): moving it to AICc would re-decide published forms by a rule set after their results."
    ),
    "adjustment": (
        "a term the calculator serves at a reference level that defines what it answers (inoculated trials "
        "at natural infection; alfalfa's unlabelled cutting interval at a labelled one): adopted when its "
        "estimate is clear, |z| > 2 for one term or the Wald χ² over its terms at the same p (0.0455). "
        "Materiality is reported, not required: an adjustment adds no input and removes a known bias in the "
        "served answer. No predictive bar. Of the variants of one adjustment (`Test.family`) that pass, the "
        "smallest, unless a larger one's added terms are clear on their own (their Wald test in the larger "
        "fit at the same p). Amended 2026-12-17 (Q19, the maintainer) after corn's inoculation result: the "
        "first version also required materiality and took the smallest passing variant."
    ),
    "moderator": (
        "a term a grower supplies (disease, region, timing, yield level): adopted when the user can supply "
        "it, it is not year, its log-score gain at its level's arbiter (`ARBITER`: leave-trial-, leave-site- "
        "or leave-year-out, paired by fold) is at least 2 paired SE, Bonferroni-raised when several variants "
        "of one moderator are tried (`moderator_bar`: 2.28 SE for two, 2.53 for four), and it is material. A "
        "categorical moderator is fitted with partial pooling (a random intercept by its levels, a random "
        "slope for its slope variant), so a weak one shrinks to the pooled answer; the API would serve a "
        "level's BLUP, and the pooled answer when the level is not given. AICc with n = trials (R6) is "
        "reported beside it, not required. Of the variants that pass, the larger gain."
    ),
    "reported": (
        "a term nobody could supply and with no reference level the answer stands for (year, trial type, data "
        "level): estimated and reported, never adopted."
    ),
}
MATERIAL_RULE = (
    "a change is material when, at the default inputs and costs, over each pressure class's environments "
    "(each trial once, at its own severity and, for a moderator, its own level), the median over the priced "
    "programs of the mean |Δ expected net| is at least the crop's threshold in some class "
    "(`materiality_threshold`: the larger of $2/acre and 10% of the median default program cost, product "
    "plus passes × application cost), or 'pays or not' flips in at least 10% of the program × environment × "
    "yield × price cells (yield and price each at 0.8, 1 and 1.2 × the default). The change in each chance to "
    "break even and the share of cells whose top-ranked program changes are reported beside it."
)


def moderator_bar(variants: int) -> float:
    """The paired-SE bar for one of `variants` tries of a moderator: 2 SE, Bonferroni-raised (one-sided)."""
    return float(norm.isf(norm.sf(TIE_SE) / max(int(variants), 1)))


def detectable(se: float, bar: float = TIE_SE) -> float:
    """The smallest effect (in the units of `se`) a test with that SE detects 80% of the time at `bar` SE
    (R7): (bar + z₀.₈) · SE; with the default bar 2.84 SE."""
    return float((bar + norm.ppf(POWER)) * se)


def aicc(fit: MetaFit, n: int) -> float:
    """AICc of an ML fit with `n` the number of independent units (trials, R6): −2 log L + 2k +
    2k(k + 1)/(n − k − 1), NaN when n ≤ k + 1."""
    k = fit.n_params
    if n - k - 1 <= 0:
        return float("nan")
    return float(fit.reml + 2 * k + 2 * k * (k + 1) / (n - k - 1))


def wald(fit: MetaFit, terms: Sequence[str]) -> tuple[float, int, float]:
    """(χ², df, p) of the fixed `terms` jointly 0, from their REML covariance."""
    from scipy.stats import chi2 as chi2_dist

    t = list(terms)
    if not t:
        return float("nan"), 0, float("nan")
    b = fit.beta[t].to_numpy(float)
    C = fit.cov_beta.loc[t, t].to_numpy(float)
    x2 = float(b @ np.linalg.solve(C, b))
    return x2, len(t), float(chi2_dist.sf(x2, len(t)))


def arbiter_labels(rows: pd.DataFrame, level: str) -> np.ndarray:
    """Each row's fold for the arbiter of a term acting at `level` (`ARBITER`): its trial, its site
    (`prepare.site`) or its year. Leaving a site out still borrows the year effects its trials share with
    other sites, and leaving a year out still borrows the site effects (the variance components are held at
    the full-data fit's, as in `loto`); for a full refit per fold, `pipeline.validate.run_crop` is the model."""
    from pipeline.fit import prepare

    by = ARBITER[level]
    if by == "trial":
        return rows["trial_id"].astype(str).to_numpy()
    if by == "site":
        return prepare.site(rows.reset_index(drop=True)).astype(str).to_numpy()
    return rows["year"].astype(int).astype(str).to_numpy()


def score_at_level(fit: MetaFit, base: MetaFit, rows: pd.DataFrame, level: str) -> dict:
    """`fit` against `base` (the incumbent, on the same rows) by the arbiter of `level`: the summed
    log-score gain, its SE paired over folds, the folds scored, those unscored, and the effect the test
    could detect (`detectable`)."""
    lab = arbiter_labels(rows, level)
    a, b = loto(fit, lab), loto(base, lab)
    gain, se, unscored = a.diff(b)
    return {
        "arbiter": f"leave-{ARBITER[level]}-out",
        "gain": gain,
        "gain_se": se,
        "folds": int(a.per_trial["log_score"].notna().sum()) - unscored,
        "folds_unscored": unscored,
        "detectable": detectable(se),
    }


# ── materiality (R4) ──


@dataclass(frozen=True)
class Econ:
    """The default economics a crop's answers are priced at: each priced program's total cost ($/acre:
    product plus passes × application cost), the default revenue (yield × price) and the materiality
    threshold ($/acre)."""

    costs: dict[str, float]
    revenue: float
    threshold: float
    scale: str = "proportion"  # the response scale the predictions it prices are on (`prepare.SCALES`)

    @classmethod
    def from_params(cls, params: dict, scale: str | None = None) -> Econ:
        """From a published parameter file (`params/<crop>.json`); the predictions it prices on `scale`
        (default the file's `form.scale`)."""
        inp = params["inputs"]
        appl = float(inp["application_cost"]["default"])
        from cpn_roi.products import default_costs

        product = default_costs(params["programs"])  # the catalog's default prices (D41)
        costs = {
            str(p["name"]): product[str(p["name"])] + appl * int(p["applications"])  # type: ignore[operator]
            for p in params["programs"]
            if product[str(p["name"])] is not None
        }
        revenue = float(inp["yield"]["default"]) * float(inp["price"]["default"])
        scale = scale or (params.get("form") or {}).get("scale", "proportion")
        return cls(costs, revenue, materiality_threshold(costs), scale)

    @classmethod
    def from_defaults(
        cls,
        yield_: float,
        price: float,
        application_cost: float,
        programs: dict[str, tuple[float | None, int]],
        scale: str = "proportion",
    ) -> Econ:
        """For a crop not yet published: its intended defaults, with {program: (product cost or None,
        applications)}. A program without a cost is not priced (missing is null, never 0); with no costs at
        all the threshold is `MATERIAL_MIN`."""
        costs = {k: float(c) + application_cost * int(n) for k, (c, n) in programs.items() if c is not None}
        return cls(costs, float(yield_) * float(price), materiality_threshold(costs), scale)


def published_econ(crop: str, scale: str | None = None, unpublished: Econ | None = None) -> Econ | None:
    """`Econ.from_params` of the crop's published parameter file (`params/<crop>.json`); without one,
    `unpublished` (a new crop's intended defaults, `Econ.from_defaults`), else None. The fits price their
    tests' materiality at the defaults the calculator serves now; the costs are inputs, not estimates, so
    this reads nothing the fit estimates. `scale`: the scale of the predictions it will price (a refit's
    own, `<crop>.SCALE`; default the published file's)."""
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "params" / f"{crop}.json"
    if path.exists():
        return Econ.from_params(json.loads(path.read_text()), scale)
    return unpublished


# ── the response scale (D35, D37): a prediction on the model's scale, priced as `cpn_roi.roi` prices it ──


def on_scale(c, scale: str):
    """A proportional benefit (a break-even, cost / revenue) on the model's `scale`: ln(1 + c) on the log
    scale (−inf for c ≤ −1: a cost of the whole crop is never repaid), else c."""
    c = np.asarray(c, float)
    if scale != "log":
        return c
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(c > -1, np.log1p(np.maximum(c, -1 + 1e-300)), -np.inf)


def expected(mean, var, scale: str):
    """The expected proportional benefit of a prediction N(`mean`, `var`) on the model's `scale`: the
    mean itself, or on the log scale the lognormal mean e^{mean + var/2} − 1 (`cpn_roi.roi.expected_benefit`;
    `var` the coefficients' and the field's variance for a new field's expected benefit)."""
    mean, var = np.asarray(mean, float), np.asarray(var, float)
    return np.expm1(mean + var / 2) if scale == "log" else mean


def materiality_threshold(costs: dict[str, float] | Sequence[float]) -> float:
    """The crop's materiality threshold in $/acre: the larger of `MATERIAL_MIN` and `MATERIAL_COST_SHARE` of
    the median default program cost (R4, set with D35's package 1)."""
    v = np.asarray(list(costs.values()) if isinstance(costs, dict) else list(costs), float)
    v = v[np.isfinite(v)]
    return float(max(MATERIAL_MIN, MATERIAL_COST_SHARE * float(np.median(v)))) if len(v) else MATERIAL_MIN


@dataclass
class Materiality:
    """`materiality`'s result: per class, the median over programs of the mean |Δ net| over the class's
    environments ($/acre), the largest program's, and the mean |Δ chance|; the flip shares; the verdict."""

    classes: pd.DataFrame
    worst_class: str | None
    median_dnet: float  # the largest class's median over programs of mean |Δ net| ($/acre)
    flip_share: float  # share of program × environment × yield × price cells whose "pays or not" flips
    top_flip_share: float  # share of environment × yield × price cells whose top-ranked program changes
    max_dchance: float  # the largest class × program mean |Δ chance to break even|
    threshold: float
    material: bool

    def as_dict(self) -> dict:
        return {
            "rule": MATERIAL_RULE,
            "threshold": self.threshold,
            "worst_class": self.worst_class,
            "median_dnet": self.median_dnet,
            "flip_share": self.flip_share,
            "top_flip_share": self.top_flip_share,
            "max_dchance": self.max_dchance,
            "material": self.material,
            "classes": self.classes,
        }


def materiality(incumbent: pd.DataFrame, challenger: pd.DataFrame, econ: Econ) -> Materiality:
    """R4 (`MATERIAL_RULE`) from two prediction tables on the same cells (`env_predictions`: program,
    class, env, benefit, sd), priced by `econ` (programs without a cost are left out)."""
    key = ["program", "class", "env"]
    d = incumbent[[*key, "benefit", "sd"]].merge(
        challenger[[*key, "benefit", "sd"]], on=key, suffixes=("_a", "_b"), validate="one_to_one"
    )
    d = d[d["program"].isin(econ.costs)].copy()
    if d.empty:
        return Materiality(pd.DataFrame(), None, 0.0, 0.0, 0.0, 0.0, econ.threshold, False)
    cost = d["program"].map(econ.costs).to_numpy(float)
    rev = econ.revenue
    # on the log scale (Econ.scale) each cell's expected proportional benefit is its lognormal mean over the
    # predictive (coefficients and field), and its chance is taken at ln(1 + cost / revenue), as the API's
    for k in ("a", "b"):
        d[f"eta_{k}"] = d[f"benefit_{k}"]
        d[f"benefit_{k}"] = expected(d[f"eta_{k}"], d[f"sd_{k}"] ** 2, econ.scale)
    thr = on_scale(cost / rev, econ.scale)
    d["dnet"] = (rev * (d["benefit_b"] - d["benefit_a"])).abs()
    pa = norm.sf(thr, d["eta_a"], d["sd_a"])
    pb = norm.sf(thr, d["eta_b"], d["sd_b"])
    d["dchance"] = np.abs(pb - pa)
    per_prog = d.groupby(["class", "program"], sort=False).agg(
        dnet=("dnet", "mean"), dchance=("dchance", "mean")
    )
    by_class = per_prog.groupby(level="class", sort=False).agg(
        median_dnet=("dnet", "median"), max_dnet=("dnet", "max"), mean_dchance=("dchance", "mean"),
        max_dchance=("dchance", "max"), programs=("dnet", "size"),
    )  # fmt: skip
    flips, cells, tops, top_cells = 0, 0, 0, 0
    for fy in MATERIAL_GRID:
        for fp in MATERIAL_GRID:
            r = rev * fy * fp
            na = r * d["benefit_a"].to_numpy() - cost
            nb = r * d["benefit_b"].to_numpy() - cost
            flips += int(((na > 0) != (nb > 0)).sum())
            cells += len(d)
            t = d.assign(na=na, nb=nb).groupby(["class", "env"], sort=False)
            ta = t["na"].idxmax()
            tb = t["nb"].idxmax()
            tops += int(
                (
                    d.loc[ta.to_numpy(), "program"].to_numpy() != d.loc[tb.to_numpy(), "program"].to_numpy()
                ).sum()
            )
            top_cells += len(ta)
    worst = str(by_class["median_dnet"].idxmax())
    med = float(by_class["median_dnet"].max())
    share = flips / cells if cells else 0.0
    return Materiality(
        by_class.reset_index(), worst, med, share, tops / top_cells if top_cells else 0.0,
        float(per_prog["dchance"].max()), econ.threshold,
        bool(med >= econ.threshold or share >= MATERIAL_FLIP_SHARE),
    )  # fmt: skip


def environments(rows: pd.DataFrame, by: Sequence[str], cuts: Sequence[float], labels: Sequence[str],
                 carry: Sequence[str] = ()) -> pd.DataFrame:  # fmt: skip
    """One row per environment (`by`): its mean non-treated severity (`severity_check`), its pressure class,
    and the first value of each `carry` column (a moderator's level)."""
    g = rows.groupby(list(by), dropna=False, sort=False)
    e = g["severity_check"].mean().rename("severity").to_frame()
    for c in carry:
        e[c] = g[c].first()
    e["class"] = np.asarray(labels)[class_codes(e["severity"].to_numpy(float), cuts)]
    e["env"] = ["|".join(map(str, k if isinstance(k, tuple) else (k,))) for k in e.index]
    return e.reset_index(drop=True)


def env_predictions(
    fit: MetaFit,
    form: Form,
    api: Api,
    envs: pd.DataFrame,
    programs: Sequence[str],
    inputs: dict[str, float],
    severity_input: str = "severity",
    build: Callable[[pd.DataFrame], dict[str, np.ndarray]] | None = None,
    pooled: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Each program's predicted benefit and predictive SD (coefficients and field) at each environment, as
    the API evaluates it (`Api.frame`, `Api.rows`, `Api.extra`) with the other inputs at `inputs`. `build`
    adds a test's fixed columns from the API rows (the environment's `envs` columns carried onto them); a
    fixed term the design lacks is 0 (an adjustment at its reference level). `pooled`: the groupings and
    random slopes of `fit` (a moderator's partially pooled levels) whose BLUP for the environment's level
    is added (the intercept scaled by the heterogeneity function, as the fit's): {fit grouping or slope
    name: the `envs` column holding the environment's level}."""
    fixed = list(fit.fixed)
    n = len(envs)
    out = []
    sev = envs["severity"].to_numpy(float)
    scale = fit.field_sd_at(sev) / fit.field_sd if fit.field_sd > 0 else np.ones(n)
    for p in programs:
        if p not in fit.coefficients.index:
            continue
        inp = pd.DataFrame({k: np.full(n, float(v)) for k, v in inputs.items()})
        inp[severity_input] = sev
        a = api.rows(api.frame(p, inp).assign(**{c: envs[c].to_numpy() for c in envs.columns if c not in
                                                  ("severity", "class", "env")}))  # fmt: skip
        X = form.columns(a)
        if api.extra:
            X = X.assign(**api.extra(a))
        if build is not None:
            X = X.assign(**build(a))
        Xa = X.reindex(columns=fixed).fillna(0.0).to_numpy(float)
        m, se = fit.predict(p, Xa)
        m = m.copy()
        for g, col in (pooled or {}).items():
            eff = fit.group_effects.get(g)
            if eff is None:
                continue
            u = envs[col].astype(str).map(eff).fillna(0.0).to_numpy(float)
            if g in fit.slope_labels:
                m += u * Xa[:, fixed.index(fit.slope_labels[g][1])]
            else:
                m += u * scale
        sd = np.sqrt(se**2 + fit.field_sd_x(sev, Xa) ** 2)
        out.append(pd.DataFrame({"program": p, "class": envs["class"].to_numpy(), "env": envs["env"].to_numpy(),
                                 "benefit": m, "sd": sd}))  # fmt: skip
    return (
        pd.concat(out, ignore_index=True)
        if out
        else pd.DataFrame(columns=["program", "class", "env", "benefit", "sd"])
    )


# ── the tests ──


@dataclass(frozen=True)
class Test:
    """A term tested under the tiered rule (`TIERED_RULE`). `terms`: fixed columns over the rows; `build`
    computes them from API rows, for materiality (without it a moderator with fixed terms cannot be shown
    material, so it cannot be adopted; an adjustment needs none: it is served at its reference level, 0).
    `groups` and `slopes` (a name → (labels, column)): partially pooled levels, a moderator's random
    intercept and slope. `level`: what the term acts on (`ARBITER`). `family`: the variants of one term
    share it (the moderator's Bonferroni bar, the choice among variants). `carry`: row columns an
    environment keeps for `build` and the pooled levels; `values`, per-row arrays carried the same way."""

    terms: dict[str, np.ndarray] = field(default_factory=dict)
    kind: str = "moderator"
    level: str = "trial"
    askable: bool = True
    groups: dict[str, np.ndarray] = field(default_factory=dict)
    slopes: dict[str, tuple[np.ndarray, str]] = field(default_factory=dict)
    build: Callable[[pd.DataFrame], dict[str, np.ndarray]] | None = None
    family: str | None = None
    carry: tuple[str, ...] = ()
    values: dict[str, np.ndarray] = field(default_factory=dict)  # more per-row values to carry, by name

    def __post_init__(self):
        if self.kind not in KINDS or self.kind == "form":
            raise ValueError(f"a Test's kind is adjustment, moderator or reported, not {self.kind!r}")
        if self.level not in ARBITER:
            raise ValueError(f"unknown level {self.level!r}")


def as_test(name: str, t: Test | tuple) -> Test:
    """A `Test` from the older (terms, askable) pair: a moderator if askable, else reported."""
    if isinstance(t, Test):
        return t
    terms, askable = t
    return Test(
        dict(terms), kind="moderator" if askable and "year" not in name else "reported", askable=askable
    )


def categorical(
    rows: pd.DataFrame, column: str, reference: str, prefix: str, slope: str | None = None, **kw
) -> Test:
    """A categorical term as treatment-coded fixed columns (`indicators`, and × `slope` for its slope
    variant), with the builder that recomputes them on API rows (which must carry `column`)."""

    def build(r: pd.DataFrame) -> dict[str, np.ndarray]:
        ind = indicators_on(r[column], levels, prefix)
        if slope is not None:
            ind |= {f"{k} × {slope}": v * r[slope].to_numpy(float) for k, v in list(ind.items())}
        return ind

    levels = sorted(set(np.asarray(rows[column]).astype(str)) - {reference})
    return Test(build(rows), build=build, carry=(column,), **kw)


def pooled(rows: pd.DataFrame, column: str, slope: str | None = None, **kw) -> Test:
    """A categorical moderator with partial pooling (R1b): a random intercept by `column`'s levels, and with
    `slope` a random slope on that fixed column by the same levels."""
    lab = rows[column].astype(str).to_numpy()
    sl = {f"{column} × {slope}": (lab, slope)} if slope is not None else {}
    return Test(groups={column: lab}, slopes=sl, values={column: lab}, **kw)


def indicators_on(
    labels: np.ndarray | pd.Series, levels: Sequence[str], prefix: str
) -> dict[str, np.ndarray]:
    """Indicator columns of `labels` for the given `levels` (the reference is the level not listed)."""
    lab = np.asarray(labels).astype(str)
    return {f"{prefix}{lv}": (lab == lv).astype(float) for lv in levels}


@dataclass
class Baseline:
    """The incumbent on a crop's rows, fitted once for every test: its ML and REML fits, and its arbiter
    scores by level (filled as tests need them)."""

    ml: MetaFit
    reml: MetaFit
    scores: dict[str, Loto] = field(default_factory=dict)

    def loto_at(self, rows: pd.DataFrame, level: str) -> Loto:
        by = ARBITER[level]
        if by not in self.scores:
            self.scores[by] = loto(self.reml, arbiter_labels(rows, level))
        return self.scores[by]


@dataclass(frozen=True)
class Context:
    """What materiality needs from a crop's study: how the API evaluates rows, the classes' environments,
    the default inputs and the economics."""

    api: Api
    by: tuple[str, ...]
    cuts: tuple[float, ...]
    labels: tuple[str, ...]
    inputs: dict[str, float]
    severity_input: str
    econ: Econ


def term_test(
    rows: pd.DataFrame,
    form: Form,
    sampling: SamplingCov,
    test: Test,
    base: Baseline | None = None,
    context: Context | None = None,
    variants: int = 1,
    **kw,
) -> dict:
    """One term against the incumbent (`form` on `rows`, with `kw`'s `extra` columns): ML likelihood
    ratio (for pooled terms the boundary makes its p conservative), ΔAIC and ΔAICc (n = trials), the
    arbiter's gain at the term's level with its paired SE and the effect it could detect (R7; at the bar one
    of `variants` tries of the term faces, `moderator_bar`), the Wald
    test of its fixed terms with each estimate, the pooled SDs, and materiality (R4) with `context`: an
    adjustment served at its reference level (its columns 0), a moderator at each environment's own level."""
    from scipy.stats import chi2 as chi2_dist

    from pipeline.fit import prepare

    extra = kw.pop("extra", None) or {}
    groups = kw.pop("groups", None)
    base_slopes = dict(kw.pop("slopes", None) or {})  # the incumbent's own random slopes (corn's site slope)
    if base is None:
        kw["slopes"] = base_slopes or None
        base = Baseline(fit_form(rows, form, sampling, extra=extra, groups=groups, method="ML", **kw),
                        fit_form(rows, form, sampling, extra=extra, groups=groups, **kw))  # fmt: skip
        kw.pop("slopes")
    g = dict(groups if groups is not None else prepare.random_groups(rows, kw.get("program", "published")))
    g |= test.groups
    sl = base_slopes | dict(test.slopes)
    ml = fit_form(
        rows, form, sampling, extra=extra | test.terms, groups=g, method="ML", slopes=sl or None, **kw
    )
    reml = fit_form(rows, form, sampling, extra=extra | test.terms, groups=g, slopes=sl or None, **kw)
    lab = arbiter_labels(rows, test.level)
    sc = loto(reml, lab)
    gain, gain_se, unscored = sc.diff(base.loto_at(rows, test.level))
    lr = base.ml.reml - ml.reml
    df = len(test.terms) + len(test.groups) + len(test.slopes)
    n_trials = int(rows["trial_id"].nunique())
    het0, het1 = base.reml.field_sd**2, reml.field_sd**2
    x2, wdf, wp = wald(reml, list(test.terms))
    est = {t: (float(reml.beta[t]), float(np.sqrt(reml.cov_beta.loc[t, t]))) for t in test.terms}
    est |= {f"{k} SD": (float(np.sqrt(reml.group_var.get(k, reml.slope_var.get(k, np.nan)))), float("nan"))
            for k in [*test.groups, *test.slopes]}  # fmt: skip
    out = {
        "kind": test.kind,
        "level": test.level,
        "arbiter": f"leave-{ARBITER[test.level]}-out",
        "terms": df,
        "lr": lr,
        "p": float(chi2_dist.sf(max(lr, 0.0), df)) if df else float("nan"),
        "d_aic": ml.aic - base.ml.aic,
        "d_aicc": aicc(ml, n_trials) - aicc(base.ml, n_trials),
        "loto_gain": gain,
        "loto_gain_se": gain_se,
        "loto_trials_unscored": unscored,
        "detectable_gain": detectable(gain_se, moderator_bar(variants)),
        "wald_chi2": x2,
        "wald_df": wdf,
        "wald_p": wp,
        "max_abs_z": max((abs(a / b) for a, b in est.values() if b and np.isfinite(b)), default=float("nan")),
        "field_sd": reml.field_sd,
        "heterogeneity_explained": 1 - het1 / het0 if het0 > 0 else np.nan,
        "estimates": est,
        "blups": {
            k: reml.group_effects[k].to_dict()
            for k in [*test.groups, *test.slopes]
            if k in reml.group_effects
        },
        "fit": reml,
        "materiality": None,
    }
    if context is not None and test.kind != "reported":
        out["materiality"] = term_materiality(rows, form, base.reml, reml, test, context)
    return out


def term_materiality(
    rows: pd.DataFrame, form: Form, base: MetaFit, fit: MetaFit, test: Test, context: Context
) -> Materiality | None:
    """`materiality` of `fit` (the incumbent plus `test`'s terms) against `base` over the classes'
    environments: an adjustment at its reference level (its columns absent: 0), a moderator at each
    environment's level (its `build`, or its pooled BLUPs). None for a moderator with fixed terms and no
    builder (its answer at a level cannot be evaluated)."""
    if test.kind == "moderator" and test.terms and test.build is None:
        return None
    envs = environments(rows.assign(**test.values), context.by, context.cuts, context.labels,
                        (*test.carry, *test.values))  # fmt: skip
    progs = [p for p in base.coefficients.index if p in context.econ.costs]
    a = env_predictions(base, form, context.api, envs, progs, context.inputs, context.severity_input)
    if test.kind == "adjustment":
        b = env_predictions(fit, form, context.api, envs, progs, context.inputs, context.severity_input)
    else:
        cols = {**{g: g for g in test.groups}}
        for name, (lab, _) in test.slopes.items():  # the env column carrying the slope's levels
            cols[name] = next(
                k for k, v in test.values.items() if np.array_equal(np.asarray(v), np.asarray(lab))
            )
        b = env_predictions(fit, form, context.api, envs, progs, context.inputs, context.severity_input,
                            build=test.build, pooled=cols)  # fmt: skip
    return materiality(a, b, context.econ)


def verdict(name: str, test: Test, r: dict, variants: int = 1) -> tuple[bool, str]:
    """(adopted, why) for `term_test`'s result `r` under `TIERED_RULE`."""
    mat = r.get("materiality")
    mat_s = "materiality not computed" if mat is None else (
        f"{'material' if mat.material else 'not material'} (median |Δ net| ${mat.median_dnet:.2f}/acre in "
        f"{mat.worst_class}, threshold ${mat.threshold:.2f}; flips {mat.flip_share:.0%})"
    )  # fmt: skip
    if test.kind == "reported":
        return False, "reported only"
    if test.kind == "adjustment":
        clear = bool(np.isfinite(r["wald_p"]) and r["wald_p"] < ADJUSTMENT_P)
        est = f"Wald p {r['wald_p']:.3g} ({'clear' if clear else 'not clear'} at {ADJUSTMENT_P:.4f})"
        return clear, f"{est}; {mat_s} (reported)"
    bar = moderator_bar(variants)
    if r["loto_gain_se"] <= DEGENERATE_SE:
        return False, "its pooled SD is at 0: the fit is the incumbent's (no gain, no power to report)"
    gain_ok = bool(r["loto_gain"] >= bar * r["loto_gain_se"])
    ok = bool(test.askable and "year" not in name and gain_ok and mat is not None and mat.material)
    why = (
        f"{r['arbiter']} gain {r['loto_gain']:+.1f} ± {r['loto_gain_se']:.1f} (bar {bar:.2f} SE: "
        f"{'met' if gain_ok else 'not met'}; detectable {r['detectable_gain']:.1f}); {mat_s}"
    )
    if not test.askable:
        why = "not askable; " + why
    return ok, why


MODERATOR_RULE = (
    "the tiered rule (D35, set "
    + TIERED_SET
    + "): "
    + "; ".join(f"{k}: {v}" for k, v in TIERED_RULE.items())
    + "; materiality: "
    + MATERIAL_RULE
)


def moderator_test(
    rows: pd.DataFrame,
    form: Form,
    sampling: SamplingCov,
    terms: dict[str, np.ndarray] | Test,
    base_ml: MetaFit | None = None,
    base_reml: MetaFit | None = None,
    base_loto: Loto | None = None,
    **kw,
) -> dict:
    """`term_test` with fixed columns `terms` (a moderator at the trial level unless a `Test` is given), for
    the exploratory scripts; the incumbent's fits and leave-trial-out score may be passed in."""
    test = terms if isinstance(terms, Test) else Test(dict(terms))
    base = None
    if base_ml is not None and base_reml is not None:
        base = Baseline(base_ml, base_reml, {"trial": base_loto} if base_loto is not None else {})
    return term_test(rows, form, sampling, test, base, **kw)


def moderators(
    rows: pd.DataFrame,
    form: Form,
    sampling: SamplingCov,
    tests: dict[str, Test | tuple[dict[str, np.ndarray], bool]],
    context: Context | None = None,
    **kw,
) -> tuple[pd.DataFrame, dict[str, dict]]:
    """`term_test` for each {name: Test} (or the older (terms, askable) pairs, `as_test`): a table with
    each verdict under the tiered rule (`verdict`; at most one variant of a family adopted), and each
    test's result by name."""
    base = Baseline(fit_form(rows, form, sampling, method="ML", **kw), fit_form(rows, form, sampling, **kw))
    tests = {k: as_test(k, v) for k, v in tests.items()}
    fam = pd.Series({k: t.family or k for k, t in tests.items()})
    sizes = fam.value_counts()
    out, detail = [], {}
    tests = {k: t for k, t in tests.items() if t.terms or t.groups or t.slopes}
    for t in tests.values():  # the incumbent's scores once, before the tests run side by side
        base.loto_at(rows, t.level)
    results = pool.each(
        lambda k: term_test(rows, form, sampling, tests[k], base, context, int(sizes[fam[k]]), **kw), tests
    )
    for (name, t), r in zip(tests.items(), results, strict=True):
        ok, why = verdict(name, t, r, int(sizes[fam[name]]))
        m = r["materiality"]
        out.append({
            "moderator": name, "kind": t.kind, "level": t.level, "family": fam[name], "askable": t.askable,
            **{k: r[k] for k in ("arbiter", "terms", "lr", "p", "d_aic", "d_aicc", "loto_gain", "loto_gain_se",
                                 "detectable_gain", "loto_trials_unscored", "wald_p", "max_abs_z", "field_sd",
                                 "heterogeneity_explained")},
            "median_dnet": np.nan if m is None else m.median_dnet,
            "flip_share": np.nan if m is None else m.flip_share,
            "material": None if m is None else m.material,
            "passes": ok, "why": why,
        })  # fmt: skip
        detail[name] = r
    t = pd.DataFrame(out)
    t["adopted"] = False
    if not t.empty:
        for _, g in t[t["passes"]].groupby("family"):
            if set(g["kind"]) == {"adjustment"}:
                pick = nested_pick(g.sort_values("terms")["moderator"].tolist(), tests, detail)
                t.loc[t["moderator"] == pick, "adopted"] = True
            else:
                t.loc[g["loto_gain"].idxmax(), "adopted"] = True
    t.attrs["base_field_sd"] = base.reml.field_sd
    return t, detail


def nested_pick(names: Sequence[str], tests: dict[str, Test], detail: dict[str, dict]) -> str:
    """Of an adjustment's passing variants (smallest first): the smallest, replaced by a larger one that
    contains it when the larger one's added terms are clear on their own (`wald` in the larger fit, p <
    `ADJUSTMENT_P`; `TIERED_RULE`)."""
    pick = names[0]
    for n in names[1:]:
        added = [k for k in tests[n].terms if k not in tests[pick].terms]
        if set(tests[pick].terms) <= set(tests[n].terms) and added:
            _, _, p = wald(detail[n]["fit"], added)
            if np.isfinite(p) and p < ADJUSTMENT_P:
                pick = n
    return pick


def indicators(labels: np.ndarray | pd.Series, reference: str, prefix: str) -> dict[str, np.ndarray]:
    """Treatment-coded indicator columns of `labels` against `reference` (levels in sorted order)."""
    lab = np.asarray(labels).astype(str)
    return {f"{prefix}{lv}": (lab == lv).astype(float) for lv in sorted(set(lab)) if lv != reference}


# ── pressure classes ──


@dataclass(frozen=True)
class PressureClasses:
    """Disease-pressure classes on non-treated severity: class j is cuts[j−1] ≤ S < cuts[j]."""

    labels: list[str]
    cuts: list[float]
    representative: list[float]  # the severity each class's prediction uses
    trials: list[int]  # environments (trials, or alfalfa trial × cut) in the class
    severity_range: list[tuple[float, float]]  # observed min, max of the class's trials
    basis: str  # how `representative` was chosen
    medians: list[float] = field(default_factory=list)  # the class's median environment severity
    # each environment's mean non-treated severity, per class: the nodes a class's prediction averages over
    # (D21: a class stands for its trials, not one severity; `published.class_predictions`)
    severities: list[list[float]] = field(default_factory=list)
    distinct_trials: list[int] = field(default_factory=list)  # the trials those environments come from

    def code(self, severity: float | np.ndarray) -> np.ndarray:
        return class_codes(np.atleast_1d(severity), self.cuts)

    def as_dict(self) -> dict:
        lows = [0.0, *self.cuts]
        highs = [*self.cuts, None]
        return {
            "basis": self.basis,
            "rule": "class j holds non-treated severity from its lower bound (included) to its upper bound "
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
                    "median_severity": med,
                    "severities": sev,
                }
                for lab, lo, hi, rep, n, rng, med, sev in zip(
                    self.labels,
                    lows,
                    highs,
                    self.representative,
                    self.trials,
                    self.severity_range,
                    self.medians or [float("nan")] * len(self.labels),
                    self.severities or [[] for _ in self.labels],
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
    """Classes from cut points, each with the mean non-treated severity of its environments as `representative`
    (the fit's reports and realism contexts) and their median (`medians`), with every environment's severity
    (`severities`): an environment is a trial (`by`; alfalfa: trial × cut × cutting interval, each cut its
    own pressure), counted once, its severity the mean over its rows. The parameter files publish the median
    as the representative severity (D21, `publish.pressure_classes`), and a class's prediction averages over
    its environments' severities."""
    t = rows.groupby(list(by), dropna=False)[severity].mean()
    codes = class_codes(t.to_numpy(), cuts)
    tid = t.index.get_level_values("trial_id").to_numpy() if "trial_id" in by else t.index.to_numpy()
    reps, ns, rng, meds, sevs, trials = [], [], [], [], [], []
    for j in range(len(cuts) + 1):
        s = t.to_numpy()[codes == j]
        sevs.append(sorted(float(x) for x in s))
        reps.append(float(s.mean()) if len(s) else float("nan"))
        meds.append(float(np.median(s)) if len(s) else float("nan"))
        ns.append(len(s))
        trials.append(int(pd.unique(tid[codes == j]).size))
        rng.append((float(s.min()), float(s.max())) if len(s) else (float("nan"), float("nan")))
    unit = "trial" if list(by) == ["trial_id"] else " × ".join(by)
    return PressureClasses(
        list(labels), [float(c) for c in cuts], reps, ns, rng,
        f"the mean non-treated severity of the class's environments (each {unit} once, the mean of its rows)",
        meds, sevs, trials,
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
    to break even (random slopes' part included, `MetaFit.field_sd_x`)."""
    out = []
    for p in programs or fit.programs:
        for lab, rep in zip(classes.labels, classes.representative, strict=True):
            X = design(p, {**(inputs or {}), severity_input: rep})
            m, se = fit.predict(p, X)
            out.append(
                {
                    "program": p,
                    "class": lab,
                    "severity": rep,
                    "benefit": float(m[0]),
                    "se": float(se[0]),
                    "field_sd": float(fit.field_sd_x(rep, X)[0])
                    if hasattr(fit, "field_sd_x")
                    else fit.field_sd,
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


def class_economics(
    preds: pd.DataFrame, costs: dict[str, float], revenue: float, scale: str = "proportion"
) -> pd.DataFrame:
    """`class_predictions` priced as the API prices one severity (`cpn_roi.roi.economics`, D8, D9): the
    expected proportional benefit `expected`, net = revenue · expected − cost ($/A), its 95% interval, and
    the chance to break even in a field like the user's, P(benefit > cost / revenue) with the benefit on the
    model's `scale` ~ N(mean, SE² + field SD²). On the log scale `benefit` stays the log response ratio and
    `expected` is its lognormal mean. Programs without a cost are left out."""
    from pipeline.fit.yield_model import priced

    p = preds[preds["program"].isin(costs)].copy()
    p["total_cost"] = p["program"].map(costs)
    e = pd.DataFrame(
        [
            priced(m, s, f, c, revenue, scale)
            for m, s, f, c in zip(p["benefit"], p["se"], p["field_sd"], p["total_cost"], strict=True)
        ],
        index=p.index,
    )
    p["expected"] = e["expected"]
    p["net"], p["net_lo95"], p["net_hi95"] = e["net"], e["net_lo95"], e["net_hi95"]
    p["p_breakeven"] = e["p_breakeven"]
    return p


# ── calibration: the model's class predictions against the trials ──

CALIBRATION_LEVEL = 0.05  # family-wise over the gated classes (D47; until 2026-12-23 each class at 2 SE)
CALIBRATION_MIN = 0.01  # the floor without a crop's economics: 1 percentage point of benefit
# Q20 (the maintainer, 2026-12-17; D35's R5): a crop's floor is its materiality threshold in $/acre at the
# default revenue (`calibration_floor`), set before the next refit of any crop.


def calibration_floor(econ: Econ | None) -> float:
    """A class's calibration gap below this is immaterial (Q20): the crop's materiality threshold over its
    default revenue (corn $3.00 / $900 = 0.33 points), or `CALIBRATION_MIN` without economics."""
    return CALIBRATION_MIN if econ is None else econ.threshold / econ.revenue


def crop_calibration_floor(crop: str, unpublished: Econ | None = None) -> float:
    """`calibration_floor` of the crop's published defaults (`published_econ`), or of `unpublished` for a
    crop not yet published (its intended defaults)."""
    return calibration_floor(published_econ(crop, unpublished=unpublished))


def calibration_limit(environments: int, gated: int) -> float:
    """How many of its own SEs a class's gap may be off: two-sided t at `CALIBRATION_LEVEL` over the
    `gated` classes (Bonferroni), on the environments' df (their gaps' SD is the SE's; D47)."""
    from scipy.stats import t

    return float(t.isf(CALIBRATION_LEVEL / (2 * max(gated, 1)), environments - 1))


CALIBRATION_P = 0.05
CALIBRATION_SCALE = (
    "On the log scale (D37) a class's gap is on the model's scale, the mean of ln(1 + benefit) observed "
    "against predicted: there the two have the same expectation, while the proportional benefit's mean "
    "carries each row's variance (field and plot noise, e^{η + v/2}) and the served prediction does not "
    "carry the plot noise. The floor is applied unchanged (ln(1 + x) ≈ x for the benefits in question)."
)
CALIBRATION_RULE = (
    "per pressure class, each environment (trial; alfalfa trial × cut × interval) counted once: the gap is "
    "the mean over the class's environments of (observed − predicted) mean benefit, the prediction being "
    "what the API would give for each row (its program's coefficients at the row's own non-treated severity "
    "and the program's θ, other terms at the row's values), and its SE the SD of the environments' gaps "
    "over √(environments) (clustered by environment: it includes the sampling noise). A class fails when "
    "|gap| > t SE, t the two-sided 5% limit shared over the gated classes (Bonferroni) on environments − 1 df "
    "(`calibration_limit`, D47: until 2026-12-23 2 SE for each class, which failed a correct corn model about 1 "
    "time in 7), and |gap| > the crop's floor (Q20: its materiality threshold in $/acre over the default "
    "revenue, `calibration_floor`; 1 percentage point without economics); the form fails when any class with at least 5 environments "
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


def _bins(
    env: pd.DataFrame, codes: np.ndarray, labels: Sequence[str], min_env: int, floor: float = CALIBRATION_MIN
) -> pd.DataFrame:
    out = []
    n_gated = sum(int((codes == j).sum()) >= min_env for j in range(len(labels)))
    for j, lab in enumerate(labels):
        e = env[codes == j]
        k = len(e)
        se = float(e["gap"].std(ddof=1) / np.sqrt(k)) if k > 1 else np.nan
        se_u = float(e["gap_units"].std(ddof=1) / np.sqrt(k)) if k > 1 else np.nan
        gap = float(e["gap"].mean()) if k else np.nan
        z = gap / se if k > 1 and se > 0 else np.nan
        gated = k >= min_env
        limit = calibration_limit(k, n_gated) if gated and k > 1 else np.nan
        fails = bool(gated and abs(gap) > limit * se and abs(gap) > floor)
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
                "limit": limit,
                "observed_units": float(e["obs_units"].mean()) if k else np.nan,
                "predicted_units": float(e["pred_units"].mean()) if k else np.nan,
                "gap_units": float(e["gap_units"].mean()) if k else np.nan,
                "se_units": se_u,
                "check_yield": float(e["check"].mean()) if k else np.nan,
                "gated": gated,
                "fails": fails,
            }
            # the proportional benefit's mean (the same as `observed` on the proportion scale), where known
            | ({"observed_proportion": float(e["obs_p"].mean()) if k else np.nan} if "obs_p" in env else {})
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
    floor: float = CALIBRATION_MIN,
    scale: str = "proportion",
) -> Calibration:
    """`fit`'s predictions for `rows` (`X_api`: each row's design as the API evaluates it) against the
    observed benefit, by pressure class of the environments' mean non-treated severity (`cuts`, `labels`,
    environments `by`, as `pressure_classes`) and by `fine_cuts`; `CALIBRATION_RULE`. On the log `scale`
    the gap is on the model's scale (`CALIBRATION_SCALE`) and the crop-unit columns convert each row's
    prediction at its median, check × (e^η − 1)."""
    from scipy.stats import chi2 as chi2_dist

    min_env = THIN_CLASS if min_env is None else min_env
    pred = predict_rows(fit, X_api, rows[program].to_numpy())
    ok = np.isfinite(pred)  # rows of a program without a θ (not published) have no API prediction
    rows, pred = rows[ok], pred[ok]
    pred_p = np.expm1(pred) if scale == "log" else pred
    d = rows.assign(
        _pred=pred,
        _gap=rows[response].to_numpy(float) - pred,
        _obs_u=(rows["yield_treated"] - rows["yield_check"]).to_numpy(float),
        _pred_u=pred_p * rows["yield_check"].to_numpy(float),
        _obs_p=rows["benefit_proportion" if "benefit_proportion" in rows else response].to_numpy(float),
    )
    d["_gap_u"] = d["_obs_u"] - d["_pred_u"]
    env = d.groupby(list(by), dropna=False).agg(
        sev=(severity, "mean"), obs=(response, "mean"), obs_p=("_obs_p", "mean"), pred=("_pred", "mean"),
        gap=("_gap", "mean"),
        obs_units=("_obs_u", "mean"), pred_units=("_pred_u", "mean"), gap_units=("_gap_u", "mean"),
        check=("yield_check", "mean"), rows=(response, "size"),
    )  # fmt: skip
    sev = env["sev"].to_numpy()
    classes = _bins(env, class_codes(sev, cuts), labels, min_env, floor)
    if fine_cuts:
        fl = [f"under {fine_cuts[0]:g}"] + [f"{a:g}–{b:g}" for a, b in pairwise(fine_cuts)]
        fl += [f"{fine_cuts[-1]:g} or more"]
        fine = _bins(env, class_codes(sev, fine_cuts), fl, min_env).assign(
            gated=False, fails=False, limit=np.nan
        )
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
    own yields and scaled to the default yield). Both proportional on either scale: the expected benefit
    (the lognormal mean on the log scale) against the mean of the trials' proportional benefits."""
    out = []
    for c, e in econ.groupby("class", sort=False):
        b = e["expected"] if "expected" in e else e["benefit"]  # proportional (the lognormal mean on log)
        k = cal.classes.set_index("class").reindex([c]).iloc[0]
        obs = k["observed_proportion"] if np.isfinite(k.get("observed_proportion", np.nan)) else k["observed"]
        out.append(
            {
                "class": c,
                "programs": len(e),
                "pay": int((e["net"] > 0).sum()),
                "predicted_median": float(b.median()),
                "predicted_min": float(b.min()),
                "predicted_max": float(b.max()),
                f"predicted_{unit}": float(b.median() * crop_yield),
                "observed": obs,
                f"observed_{unit}_at_default_yield": obs * crop_yield,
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
    realism: dict = field(default_factory=dict)  # per form: checks.Realism of its fit
    precision: dict = field(default_factory=dict)  # `precision`
    leverage: pd.DataFrame | None = None  # `leverage` of the high-severity trials (corn, soybean)
    spec: RealismSpec | None = None  # what the realism checks used
    context: Context | None = None  # what the tests' materiality used (`econ` given)

    @property
    def calibration(self) -> Calibration:
        """The chosen form's calibration."""
        return self.calibrations[self.chosen]


@dataclass(frozen=True)
class Api:
    """How the API evaluates a crop's rows: `rows(r)` replaces each row's observed disease contrast with
    the program's θ applied to its non-treated severity (what the API computes); `extra(r)` the extra fixed
    columns at the API's values (e.g. a nuisance term at 0). Calibration predicts from these. `frame(p, I)`
    turns the API's inputs (a frame, one column per input) into rows of program `p` in the data's columns,
    for sweeping a fit as the API would (`fit_curve`)."""

    rows: Callable[[pd.DataFrame], pd.DataFrame]
    extra: Callable[[pd.DataFrame], dict[str, np.ndarray]] | None = None
    frame: Callable[[str, pd.DataFrame], pd.DataFrame] | None = None

    def design(self, form: Form, r: pd.DataFrame) -> pd.DataFrame:
        a = self.rows(r)
        X = form.columns(a)
        return X.assign(**self.extra(a)) if self.extra else X


def fit_curve(fit: MetaFit, form: Form, api: Api):
    """A `checks.Curve` of `fit` in `form`: each program's benefit and SE over one input's values, the
    others at the given inputs, as the API evaluates them (`Api.frame`; a fixed term the frame lacks, e.g.
    a nuisance term, at 0)."""
    if api.frame is None:
        raise ValueError("the Api has no frame builder")
    fixed = list(fit.fixed)

    def curve(program, inp, values, base):
        n = len(values)
        frame_in = pd.DataFrame({k: np.full(n, float(v)) for k, v in base.items()})
        frame_in[inp] = np.asarray(values, float)
        X = api.design(form, api.frame(program, frame_in)).reindex(columns=fixed).fillna(0.0).to_numpy(float)
        return fit.predict(program, X)

    return curve


@dataclass(frozen=True)
class RealismSpec:
    """What `checks.realism` needs for a crop's fits (`study`): the published range of each continuous
    input the forms use, every input's default, the severity input, discrete inputs' values, the programs
    checked, θ < 1 per program, each program's largest observed benefit and observed input ranges. The
    pressure classes' representative severities come from the study."""

    ranges: dict[str, tuple[float, float]]
    defaults: dict[str, float]
    severity: str
    programs: list[str]
    controls: dict[str, bool]
    max_observed: dict[str, float]
    observed: dict[str, dict[str, tuple[float, float]]]
    discrete: dict[str, list[float]] = field(default_factory=dict)
    max_crop: float | None = None

    def as_dict(self) -> dict:
        """fit.json's `model.realism_spec`: what the publish step's realism check needs from the fit."""
        return {"max_observed": self.max_observed, "max_crop": self.max_crop, "ranges": self.ranges}

    def check(self, fit: MetaFit, form: Form, api: Api, classes: dict[str, float] | None = None):
        from pipeline.fit import checks

        return checks.realism(
            fit_curve(fit, form, api), [p for p in self.programs if p in fit.programs], self.ranges,
            self.defaults, self.severity, classes, self.discrete, self.controls, self.max_observed,
            self.observed, self.max_crop,
        )  # fmt: skip


def realism_spec(
    rows: pd.DataFrame,
    theta: pd.Series,
    ranges: dict[str, tuple[float, float]],
    defaults: dict[str, float],
    severity: str = "severity",
    programs: Sequence[str] | None = None,
    discrete: dict[str, list[float]] | None = None,
    columns: dict[str, str] | None = None,
) -> RealismSpec:
    """A `RealismSpec` from the fit's rows: the largest observed benefit and the observed range of each
    input (`columns`: input → data column; default the severity input's `severity_check`) per program, and
    the crop's largest observed benefit."""
    columns = columns or {severity: "severity_check"}
    progs = list(programs) if programs is not None else sorted(rows["published"].unique())
    g = rows[rows["published"].isin(progs)].groupby("published")
    return RealismSpec(
        ranges, defaults, severity, progs,
        {p: bool(theta.get(p, 0.5) < 1) for p in progs},
        g["yield_benefit"].max().astype(float).to_dict(),
        {p: {i: (float(d[c].min()), float(d[c].max())) for i, c in columns.items()} for p, d in g},
        discrete or {},
        float(rows["yield_benefit"].max()),
    )  # fmt: skip


WEIGHTS = (  # (label, variance, scale, trend): the published one last
    ("own", "own", "unit", False),
    ("pooled", "pooled", "unit", False),
    ("moderated, at each row's means", "moderated", "row", False),
    ("moderated toward one CV", "moderated", "unit", False),
    ("moderated toward a CV trend in severity", "moderated", "unit", True),
    ("moderated (published: the trend when significant)", "moderated", "unit", None),
)


def weights_table(
    rows: pd.DataFrame,
    form: Form,
    extra=None,
    api: Api | None = None,
    classes: tuple[Sequence[float], Sequence[str], Sequence[str]] | None = None,
    floor: float = CALIBRATION_MIN,
    **kw,
) -> pd.DataFrame:
    """The `form` with V₀ from each unit's own MSE, the pooled CV, and the moderated MSE (at each row's own
    means, the D16 step 2 choice, and at the unit's mean yield, `prepare.SCALE`): β, field SD, ML AIC, the
    leave-trial-out log score with its paired SE against `own`, and with `api` and `classes` (cuts,
    labels, environments) the calibration (`calibration`: passed, χ² p, each class's gap)."""
    from pipeline.fit import prepare

    def one(w):
        label, v, scale, trend = w
        S = prepare.benefit_sampling_cov(rows, variance=v, scale=scale, trend=trend)
        f = fit_form(rows, form, S, extra=extra, **kw)
        ml = fit_form(rows, form, S, extra=extra, method="ML", **kw)
        lo = loto(f)
        se = np.sqrt(np.diag(f.cov_beta.to_numpy()))
        r = {
            "variance": label,
            **{t: f.beta[t] for t in form.random},
            **{f"{t}_se": se[f.fixed.index(t)] for t in form.random},
            "field_sd": f.field_sd,
            "sampling_sd": f.sampling_sd,
            "aic_ml": ml.aic,
            "loto_log_score": lo.log_score,
        }
        if api is not None and classes is not None:
            X = api.design(form, rows)
            c = calibration(f, rows, X, classes[0], classes[1], by=classes[2], floor=floor)
            r["calibrated"] = c.passed
            r["calibration_p"] = c.p
            r["class_gaps"] = "; ".join(
                f"{g:+.3f} ± {e:.3f}" for g, e in zip(c.classes["gap"], c.classes["se"], strict=True)
            )
        return r, lo

    res = pool.each(one, WEIGHTS)
    scores = {r["variance"]: lo for r, lo in res}
    t = pd.DataFrame([r for r, _ in res])
    t["loto_vs_own"] = t["loto_log_score"] - scores["own"].log_score
    t["loto_vs_own_se"] = [scores[v].se_diff(scores["own"]) if v != "own" else 0.0 for v in t["variance"]]
    return t


PRECISION_GRID = (0.0, 1.0, 2.5, 5.0, 10.0, 20.0, 40.0)


def precision(
    rows: pd.DataFrame,
    cuts: Sequence[float],
    labels: Sequence[str],
    by: Sequence[str],
    fit: MetaFit,
    api: Api,
    form: Form,
    extra: dict[str, np.ndarray] | None = None,
    floor: float = CALIBRATION_MIN,
    **kw,
) -> dict:
    """Does the trials' precision vary with disease pressure, and does the weighting bias the response?
    Per pressure class (environments `by`): trial units, their plot CV (MSE / the unit's mean yield², each
    unit's own: median, and pooled by error df), the moderation's mean log change of the units' CV² (does
    shrinking toward one prior move a class's weights?), and the class's share of the environments against
    its share of the weight (GLS weights of a common mean, Σ (V⁻¹1)_i / 1ᵀV⁻¹1 over its rows, with V `fit`'s
    marginal covariance, and with V₀ alone). The CV's smooth trend in non-treated severity (`prepare.Trend`,
    fitted whether or not it is adopted) at `PRECISION_GRID` with its SE, the F test, and the correlation
    of the units' log CV with log(1 + S). And `form` fitted with V₀ moderated toward one CV and toward the
    trend: the class predictions and calibration gaps under each."""
    from scipy import linalg

    from pipeline.fit import prepare

    mod = prepare.moderation(rows)
    flat = prepare.moderation(rows, trend=False)
    tr = prepare.moderation(rows, trend=True)
    u = flat.units.copy()
    keys = [k for k in prepare.UNIT if k in rows.columns]
    env_sev = rows.groupby(list(by), dropna=False)["severity_check"].transform("mean")
    unit_env = rows.assign(_e=env_sev.to_numpy()).groupby(keys, dropna=False, sort=False)["_e"].first()
    u["env_severity"] = unit_env.to_numpy()
    u["class"] = class_codes(u["env_severity"], cuts)
    u["cv"] = np.sqrt(u["s2"])
    ok = u[~u["df_imputed"] & u["s2"].notna() & (u["df"] > 0)]
    V = fit.marginal_cov()
    one = np.ones(len(rows))
    w = linalg.solve(V, one, assume_a="pos")
    S0 = prepare.benefit_sampling_cov(rows, variance="moderated")
    w0 = linalg.solve(S0.dense(), one, assume_a="pos")
    w, w0 = w / w.sum(), w0 / w0.sum()
    env = rows[list(by)].astype(str).apply(lambda r: "|".join(map(str, r)), axis=1).to_numpy()
    row_cls = class_codes(env_sev.to_numpy(), cuts)
    n_env = len(set(env))
    cls = []
    for j, lab in enumerate(labels):
        a, b, sel = u[u["class"] == j], ok[ok["class"] == j], row_cls == j
        cls.append(
            {
                "class": lab,
                "environments": len(set(env[sel])),
                "units": len(a),
                "cv_median": float(a["cv"].median()) if len(a) else np.nan,
                "cv_pooled": float(np.sqrt((b["df"] * b["s2"]).sum() / b["df"].sum())) if len(b) else np.nan,
                "moderation_log_change": float(np.log(a["s2_moderated"] / a["s2"]).mean())
                if len(a)
                else np.nan,
                "share_environments": len(set(env[sel])) / n_env,
                "share_weight": float(w[sel].sum()),
                "share_weight_sampling_only": float(w0[sel].sum()),
            }
        )
    cv, se = tr.trend.cv(PRECISION_GRID) if tr.trend is not None else (np.full(7, np.nan),) * 2
    effect = {}
    for label, trend in (("one prior CV", False), ("prior CV trend in severity", True)):
        Sx = prepare.benefit_sampling_cov(rows, variance="moderated", trend=trend)
        f = fit_form(rows, form, Sx, extra=extra, **kw)
        c = calibration(f, rows, api.design(form, rows), cuts, labels, by=by, floor=floor)
        effect[label] = {
            "calibration_p": c.p,
            "passed": c.passed,
            "classes": c.classes[["class", "observed", "predicted", "gap", "se"]].to_dict("records"),
            "beta": f.beta.to_dict(),
            "field_sd": f.field_sd,
        }
    return {
        "classes": pd.DataFrame(cls),
        "trend": pd.DataFrame({"severity": PRECISION_GRID, "cv": cv, "cv_se": se}),
        "trend_p": np.nan if tr.trend is None else tr.trend.p,
        "trend_adopted": mod.trend is not None,
        "prior_cv": flat.cv,
        "prior_df": flat.d0,
        "prior_df_trend": tr.d0,
        "corr_log_cv_log_severity": float(np.corrcoef(np.log(ok["cv"]), np.log1p(ok["env_severity"]))[0, 1]),
        "units_in_prior": len(ok),
        "effect": effect,
        "rule": f"the prior CV follows a smooth trend in log(1 + non-treated severity) (natural spline, "
        f"{prepare.TREND_DF} columns, limma-trend) when its F test against one constant CV has p < "
        f"{prepare.TREND_P}, else one CV for every pressure",
    }


def leverage(
    rows: pd.DataFrame,
    form: Form,
    fit: MetaFit,
    subsets: dict[str, np.ndarray],
    points: dict[str, float],
    extra: dict[str, np.ndarray] | None = None,
    severity: str = "severity_check",
    slopes: dict[str, tuple[np.ndarray, str]] | None = None,
    **kw,
) -> pd.DataFrame:
    """How much groups of trials drive `fit` (`form` on `rows`): per subset {label: row mask}, its rows'
    share of the rows and of the fixed effects' leverage (the trace of H = X (XᵀV⁻¹X)⁻¹ XᵀV⁻¹ over its rows,
    V the marginal covariance), and the common curve at `points` ({label: non-treated severity}, the disease
    difference at the rows' median θ) refitted without it, beside the full fit's."""
    from scipy import linalg

    from pipeline.fit import prepare

    X = fit.X
    V = fit.marginal_cov()
    ViX = linalg.solve(V, X, assume_a="pos")
    h = np.einsum("ij,ij->i", X, linalg.solve(X.T @ ViX, ViX.T).T)
    th = float(
        np.nanmedian((rows[severity] - rows["disease_diff"] * 100) / rows[severity].where(rows[severity] > 0))
    )

    def curve(f: MetaFit) -> dict[str, float]:
        sev = np.array(list(points.values()), float)
        r = pd.DataFrame({severity: sev, "severity_treated": th * sev, "disease_diff": (1 - th) * sev / 100})
        Xp = form.columns(r).reindex(columns=list(f.fixed)).fillna(0.0).to_numpy(float)
        return dict(zip(points, Xp @ f.beta.to_numpy(), strict=True))

    full = curve(fit)
    out = [{"subset": "all trials", "rows": len(rows), "trials": rows["trial_id"].nunique(), "share_rows": 1.0,
            "share_leverage": 1.0, **{f"at {k}": v for k, v in full.items()}}]  # fmt: skip
    for label, mask in subsets.items():
        mask = np.asarray(mask, bool)
        keep = rows[~mask].reset_index(drop=True)
        ex = {k: np.asarray(v)[~mask] for k, v in extra.items()} if extra else None
        sl = {k: (np.asarray(lab)[~mask], col) for k, (lab, col) in slopes.items()} if slopes else None
        f = fit_form(
            keep, form, prepare.benefit_sampling_cov(keep, variance="moderated"), extra=ex, slopes=sl, **kw
        )
        c = curve(f)
        out.append(
            {
                "subset": f"without {label}",
                "rows": int(mask.sum()),
                "trials": rows.loc[mask, "trial_id"].nunique(),
                "share_rows": float(mask.mean()),
                "share_leverage": float(h[mask].sum() / h.sum()),
                **{f"at {k}": v for k, v in c.items()},
            }
        )
    return pd.DataFrame(out)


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
    spec: RealismSpec | None = None,
    choice: tuple[str, str] | None = None,
    econ: Econ | None = None,
    scale: str = "proportion",
    **kw,
) -> Study:
    """Weights, forms (`forms`: {name: (form, parameters outside the design)}, `ref` the current one) with
    each form's calibration (`api`: how the API evaluates the rows), moderators on the chosen form, and
    pressure classes (`cuts`, `labels`, environments `by`), all with the published V₀ (moderated at the
    unit's mean yield) and the extra fixed columns `extra` (e.g. alfalfa's terms). With `spec`, every form's
    fit is checked for realism (`checks.realism`, the admissibility gate) and the precision of the trials is
    set against disease pressure (`precision`). `choice`: (form name, why) a maintainer's choice that
    overrides `RULE`, recorded in the notes and the table (`chosen`, `rule_choice`). `econ`: the published
    defaults' economics, for the tests' materiality (`MATERIAL_RULE`; needs `spec` and `api.frame`), priced
    on the rows' response `scale` (`prepare.on_scale`: the predictions' scale overrides `econ`'s)."""
    from dataclasses import replace

    from pipeline.fit import prepare

    if econ is not None:
        econ = replace(econ, scale=scale)
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    classes = pressure_classes(rows, cuts, labels, by=by)
    reps = dict(zip(classes.labels, classes.representative, strict=True))
    floor = calibration_floor(econ)
    weights = weights_table(
        rows, forms[ref][0], extra, api=api, classes=(cuts, labels, by), floor=floor, **kw
    )

    def one(name: str):
        form, _ = forms[name]
        f = fit_form(rows, form, S, extra=extra, **kw)
        ml = fit_form(rows, form, S, extra=extra, method="ML", **kw)
        cal = calibration(f, rows, api.design(form, rows), cuts, labels, by=by, fine_cuts=fine_cuts,
                          floor=floor, scale=scale)  # fmt: skip
        checked = spec is not None and api.frame is not None
        return f, ml, cal, spec.check(f, form, api, reps) if checked else None

    fits, cals, real = {}, {}, {}
    for (name, (_, k)), (f, ml, cal, rl) in zip(forms.items(), pool.each(one, forms), strict=True):
        fits[name], cals[name] = (f, ml, k), cal
        if rl is not None:
            real[name] = rl
    table = compare(
        fits, ref, calibrations=cals, kinds={k: v[0].kind for k, v in forms.items()}, realism=real,
        inadmissible={k: v[0].inadmissible for k, v in forms.items() if v[0].inadmissible},
    )  # fmt: skip
    chosen = str(table.loc[table["chosen"], "form"].iloc[0])
    notes = []
    if choice is not None:
        name, why = choice
        if name not in forms:
            raise ValueError(f"the chosen form {name!r} is not among the forms compared")
        table["rule_choice"] = table["chosen"]
        table["chosen"] = table["form"] == name
        by_rule = "the rule picks it too" if chosen == name else f"the rule picks {chosen}"
        notes.append(f"Chosen by the maintainer ({by_rule}): {name}. {why}")
        chosen = name
    if not table["eligible"].any():
        notes.append(
            "No admissible form passes calibration: the rule chose among the admissible forms, and publishing "
            "refuses without an override."
        )
    ctx = None
    if econ is not None and spec is not None and api.frame is not None:
        ctx = Context(api, tuple(by), tuple(cuts), tuple(labels), dict(spec.defaults), spec.severity, econ)
    mod_t, detail = (
        moderators(rows, forms[chosen][0], S, tests, ctx, extra=extra, **kw)
        if tests
        else (pd.DataFrame(), {})
    )
    prec = precision(
        rows, cuts, labels, by, fits[chosen][0], api, forms[chosen][0], extra=extra, floor=floor, **kw
    )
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
        realism=real,
        precision=prec,
        spec=spec,
        context=ctx,
    )


def power_table(st: Study) -> pd.DataFrame:
    """R7: the smallest effect each of the crop's tests would detect 80% of the time at its bar
    (`detectable`): the paired log-score gain of the moderator and adjustment tests and of the forms against
    the chosen one (median SE over them), each pressure class's calibration gap (points of benefit, and
    $/acre at the default revenue when the study has the economics), and each fixed term of the chosen fit
    (on its own scale)."""
    out = []
    m = st.moderators
    if not m.empty and "loto_gain_se" in m:
        live = m[m["loto_gain_se"] > DEGENERATE_SE]  # a pooled term at SD 0 is the incumbent: no power
        for arb, g in live.groupby("arbiter" if "arbiter" in live else lambda _: "leave-trial-out"):
            se = float(g["loto_gain_se"].median())
            out.append({"test": f"a term's log-score gain, {arb} (median SE over {len(g)} tests)", "se": se,
                        "detectable": float(g["detectable_gain"].median()), "unit": "log score"})  # fmt: skip
    f = st.forms
    if "loto_vs_best_se" in f:
        se = float(f.loc[f["loto_vs_best_se"] > 0, "loto_vs_best_se"].median())
        if np.isfinite(se):
            out.append({"test": "a form's log-score gain over the chosen, leave-trial-out (median SE)", "se": se,
                        "detectable": detectable(se), "unit": "log score"})  # fmt: skip
    rev = st.context.econ.revenue if st.context is not None else None
    for _, r in st.calibration.classes.iterrows():
        if np.isfinite(r["se"]):
            d = detectable(r["se"], r["limit"] if np.isfinite(r["limit"]) else TIE_SE)  # its own limit (D47)
            out.append({"test": f"calibration gap, {r['class']} ({int(r['environments'])} environments)",
                        "se": float(r["se"]), "detectable": d, "unit": "benefit",
                        "detectable_dollars": d * rev if rev else np.nan})  # fmt: skip
    fit = st.form_fits[st.chosen]
    for t in fit.fixed:
        se = float(np.sqrt(fit.cov_beta.loc[t, t]))
        out.append({"test": f"fixed term {t}", "se": se, "detectable": detectable(se), "unit": "coefficient"})
    return pd.DataFrame(out)


THIN_CLASS = 5  # a class with fewer environments than this is flagged thin
