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
    return Loto(
        log_score=float(pt["log_score"].sum()),  # over the trials scored
        per_trial=pt,
        rmse_trial_mean=float(np.sqrt((pt["mean_error"] ** 2).mean())),
        z2_mean=float(pt["z2"].mean()),
        per_row=pd.DataFrame({"trial": trial, "pred": row_pred, "sd": row_sd, "y": y}),
    )


def z2_by_class(lo: Loto, rows: pd.DataFrame, cuts: Sequence[float], labels: Sequence[str]) -> pd.DataFrame:
    """Review A's diagnostic: per pressure class (a trial's class by its mean untreated severity), the mean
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
) -> dict[str, pd.DataFrame]:
    """Does the chance to break even match the trials? For each row of a priced program: the predicted
    chance that its *observed* benefit clears the program's break-even (cost / revenue at the default
    inputs), from its leave-trial-out predictive (mean, and SD with the field SD at its severity, its own
    sampling error and the coefficients' uncertainty: the observed result carries plot noise, so it is
    compared with the predictive of the observed result, not the API's chance for a field's true benefit);
    against the share of rows that did. By predicted bin and by pressure class (a row's class by its trial's
    mean severity); SEs clustered by trial."""
    from scipy.stats import norm

    pr = lo.per_row.reset_index(drop=True)
    d = rows.reset_index(drop=True).assign(pred=pr["pred"], sd=pr["sd"])
    d = d[d["published"].isin(costs) & d["pred"].notna()].copy()
    d["threshold"] = d["published"].map(costs) / revenue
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
    difference that rises with the untreated severity S, g a transform with constant `knot` (`transform`:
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
    more disease there already is, so the benefit rises with the untreated severity, ever more slowly, and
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
) -> MetaFit:
    """`form` in the meta-analytic model on `rows` (with V₀ `sampling`), plus `extra` fixed columns.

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
    out = {}
    for name, grid in families.items():
        res = []
        for c, form in grid:
            ml = fit_form(rows, form, sampling, method="ML", **kw)
            bad = screen(ml, form) if screen else []
            res.append((c, form, ml.reml, bad))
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
) -> tuple[dict[str, tuple[Form, int]], list[str]]:
    """The admissible smooth candidates, each constant profiled by ML over its grid among the values whose
    fit passes the realism check: a saturating disease difference; a disease difference on a log damage
    scale; and a smooth severity level (1 − exp(−S/k), S/(S + k), k · log(1 + S/k)) beside the disease
    difference, linear or saturating (at the saturating form's ML constant, whatever that form's own
    realism). Corn and soybean."""

    def screen(fit, form):
        return spec.check(fit, form, api, classes).shape_violations

    fam = {
        "disease_diff saturating": [(c, saturating_form(c)) for c in saturations],
        "disease_diff on a log damage scale": [(k, averted_form(k)) for k in damage_ks],
    }
    prof = profile_smooth(rows, S, fam, screen)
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
    prof |= profile_smooth(rows, S, fam2, screen)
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
    "the untreated severity for a program that controls the disease, near 0 without disease up to the "
    "intercept's uncertainty, bounded or at most linear (no curvature accelerating beyond the data), and "
    "sensible at the inputs' range limits; its constants come from grids stated in advance, and its fitted "
    "curves must pass the realism check (`checks.REALISM_RULE`) for every program. Metrics then choose among "
    "admissible forms, never the other way round (the maintainer, 2026-12-12)."
)
RULE = (
    "0. admissibility (`ADMISSIBILITY`): hinges, caps and steps are out a priori, and a form whose fit "
    "fails the realism check (`checks.REALISM_RULE` (1)–(3), (5): smooth, monotone in severity, 0 at 0 "
    "within its interval, no collapsed interval; (4), no benefit above the largest observed, is about a "
    "program's data and is reported, not counted against a form) is out; 1. calibration "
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
        if not why and rl is not None and rl.shape_violations:
            why = f"not realistic: {len(rl.shape_violations)} violations, e.g. {rl.shape_violations[0]}"
        out.append(
            {
                "form": k,
                "admissible": not why,
                "why_not": why,
                "realism_violations": np.nan if rl is None else len(rl.shape_violations),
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
    # each environment's mean untreated severity, per class: the nodes a class's prediction averages over
    # (D21: a class stands for its trials, not one severity; `published.class_predictions`)
    severities: list[list[float]] = field(default_factory=list)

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
    """Classes from cut points, each with the mean untreated severity of its environments as `representative`
    (the fit's reports and realism contexts) and their median (`medians`), with every environment's severity
    (`severities`): an environment is a trial (`by`; alfalfa: trial × cut × cutting interval, each cut its
    own pressure), counted once, its severity the mean over its rows. The parameter files publish the median
    as the representative severity (D21, `publish.pressure_classes`), and a class's prediction averages over
    its environments' severities."""
    t = rows.groupby(list(by), dropna=False)[severity].mean()
    codes = class_codes(t.to_numpy(), cuts)
    reps, ns, rng, meds, sevs = [], [], [], [], []
    for j in range(len(cuts) + 1):
        s = t.to_numpy()[codes == j]
        sevs.append(sorted(float(x) for x in s))
        reps.append(float(s.mean()) if len(s) else float("nan"))
        meds.append(float(np.median(s)) if len(s) else float("nan"))
        ns.append(len(s))
        rng.append((float(s.min()), float(s.max())) if len(s) else (float("nan"), float("nan")))
    unit = "trial" if list(by) == ["trial_id"] else " × ".join(by)
    return PressureClasses(
        list(labels), [float(c) for c in cuts], reps, ns, rng,
        f"the mean untreated severity of the class's environments (each {unit} once, the mean of its rows)",
        meds, sevs,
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
                    "field_sd": float(fit.field_sd_at(rep)) if hasattr(fit, "field_sd_at") else fit.field_sd,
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
    realism: dict = field(default_factory=dict)  # per form: checks.Realism of its fit
    precision: dict = field(default_factory=dict)  # `precision`
    leverage: pd.DataFrame | None = None  # `leverage` of the high-severity trials (corn, soybean)
    spec: RealismSpec | None = None  # what the realism checks used

    @property
    def calibration(self) -> Calibration:
        """The chosen form's calibration."""
        return self.calibrations[self.chosen]


@dataclass(frozen=True)
class Api:
    """How the API evaluates a crop's rows: `rows(r)` replaces each row's observed disease contrast with
    the program's θ applied to its untreated severity (what the API computes); `extra(r)` the extra fixed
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
    **kw,
) -> pd.DataFrame:
    """The `form` with V₀ from each unit's own MSE, the pooled CV, and the moderated MSE (at each row's own
    means, the D16 step 2 choice, and at the unit's mean yield, `prepare.SCALE`): β, field SD, ML AIC, the
    leave-trial-out log score with its paired SE against `own`, and with `api` and `classes` (cuts,
    labels, environments) the calibration (`calibration`: passed, χ² p, each class's gap)."""
    from pipeline.fit import prepare

    out, scores = [], {}
    for label, v, scale, trend in WEIGHTS:
        S = prepare.benefit_sampling_cov(rows, variance=v, scale=scale, trend=trend)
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
    **kw,
) -> dict:
    """Does the trials' precision vary with disease pressure, and does the weighting bias the response?
    Per pressure class (environments `by`): trial units, their plot CV (MSE / the unit's mean yield², each
    unit's own: median, and pooled by error df), the moderation's mean log change of the units' CV² (does
    shrinking toward one prior move a class's weights?), and the class's share of the environments against
    its share of the weight (GLS weights of a common mean, Σ (V⁻¹1)_i / 1ᵀV⁻¹1 over its rows, with V `fit`'s
    marginal covariance, and with V₀ alone). The CV's smooth trend in untreated severity (`prepare.Trend`,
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
        c = calibration(f, rows, api.design(form, rows), cuts, labels, by=by)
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
        "rule": f"the prior CV follows a smooth trend in log(1 + untreated severity) (natural spline, "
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
    **kw,
) -> pd.DataFrame:
    """How much groups of trials drive `fit` (`form` on `rows`): per subset {label: row mask}, its rows'
    share of the rows and of the fixed effects' leverage (the trace of H = X (XᵀV⁻¹X)⁻¹ XᵀV⁻¹ over its rows,
    V the marginal covariance), and the common curve at `points` ({label: untreated severity}, the disease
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
        f = fit_form(keep, form, prepare.benefit_sampling_cov(keep, variance="moderated"), extra=ex, **kw)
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
    **kw,
) -> Study:
    """Weights, forms (`forms`: {name: (form, parameters outside the design)}, `ref` the current one) with
    each form's calibration (`api`: how the API evaluates the rows), moderators on the chosen form, and
    pressure classes (`cuts`, `labels`, environments `by`), all with the published V₀ (moderated at the
    unit's mean yield) and the extra fixed columns `extra` (e.g. alfalfa's terms). With `spec`, every form's
    fit is checked for realism (`checks.realism`, the admissibility gate) and the precision of the trials is
    set against disease pressure (`precision`). `choice`: (form name, why) a maintainer's choice that
    overrides `RULE`, recorded in the notes and the table (`chosen`, `rule_choice`)."""
    from pipeline.fit import prepare

    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    classes = pressure_classes(rows, cuts, labels, by=by)
    reps = dict(zip(classes.labels, classes.representative, strict=True))
    weights = weights_table(rows, forms[ref][0], extra, api=api, classes=(cuts, labels, by), **kw)
    fits, cals, real = {}, {}, {}
    for name, (form, k) in forms.items():
        f = fit_form(rows, form, S, extra=extra, **kw)
        ml = fit_form(rows, form, S, extra=extra, method="ML", **kw)
        fits[name] = (f, ml, k)
        cals[name] = calibration(f, rows, api.design(form, rows), cuts, labels, by=by, fine_cuts=fine_cuts)
        if spec is not None and api.frame is not None:
            real[name] = spec.check(f, form, api, reps)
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
    mod_t, detail = (
        moderators(rows, forms[chosen][0], S, tests, extra=extra, **kw) if tests else (pd.DataFrame(), {})
    )
    prec = precision(rows, cuts, labels, by, fits[chosen][0], api, forms[chosen][0], extra=extra, **kw)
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
    )


THIN_CLASS = 5  # a class with fewer environments than this is flagged thin
