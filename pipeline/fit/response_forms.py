"""The response forms (D16 step 2): their design builders, the fit of a form in the meta-analytic model
(`meta`), and a fitted form evaluated as the API evaluates it (`Api`, `fit_curve`) for the realism checks.

A form gives the design columns the fixed effects and the program deviations act on, built from each row's
non-treated severity S (percent, or DIX for soybean) and its disease difference (check − treated severity).
The forms:

- `linear`: b0 + b1 · disease_diff, the legacy form (D14);
- `origin`: b1 · disease_diff, no benefit without disease control;
- `step`: one level per pressure class of S (no intercept), the program deviation an intercept shift;
  `monotone_step` merges adjacent classes until the levels never fall as the class rises (the pool-adjacent
  rule, so the constrained fit is the unconstrained fit of the merged classes);
- `hinge`: b0 + b1 · min(disease_diff, k), a linear rise that levels off at k (k chosen by ML profile,
  counted as a parameter).

`response` scores, selects and tests them (`RULE`, `ADMISSIBILITY`). Other code keeps reading these names as
`response.X`; this module must not import `response`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from pipeline.fit import pool
from pipeline.fit.meta import MetaFit, SamplingCov, fit_meta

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


def indicators(labels: np.ndarray | pd.Series, reference: str, prefix: str) -> dict[str, np.ndarray]:
    """Treatment-coded indicator columns of `labels` against `reference` (levels in sorted order)."""
    lab = np.asarray(labels).astype(str)
    return {f"{prefix}{lv}": (lab == lv).astype(float) for lv in sorted(set(lab)) if lv != reference}


# ── a fit as the API evaluates it ──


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
