"""A crop's published model on given rows, in one call (D21): the rules frozen, the fit repeatable.

`fit(spec, rows)` takes a crop's fit rows (published programs, the crop's exclusions applied) and returns
everything the parameter file needs from the REML fit: disease control θ per program, the yield model fitted
on the covariate the API evaluates, the field SD as a function of severity, θ's uncertainty carried into the
coefficients (its gradient and the covariance it adds), the pressure classes with the severities of their
trials, and each program's trials per class. Each crop builds its `Spec` (`corn.spec`, `soybean.spec`,
`alfalfa.spec`); `corn.published_model(rows)` etc. are the entry points. The leave-one-year-out validation
calls them on the rows of the years kept and predicts the year left out.

**The covariate the API evaluates (D21 fix 1, review A I1).** The API predicts a program's benefit from the
non-treated severity S and the program's θ: the disease it averts is (1 − θ_p) · S. The fit used to take each
row's observed check − treated difference, which carries rating error shared with the yield through the same
check plots. Now every row's covariate is computed as the API computes it, (1 − θ_p) · S_row with θ_p the
program's pooled estimate (`Spec.covariates`), so the coefficients mean what the API uses them for (corn
since D27: its form's transformed term with each row's disease-mix θ from the efficacy fit, `corn.spec`). θ
is estimated from the severity ratings first and plugged in (not jointly).

**θ's uncertainty (D21 fix 3).** A program's prediction is x(θ_p) · b_p(θ), and b depends on every θ through
the covariates. By the delta method, Var = xᵀ C x + Σ_q (∂(x · b_p)/∂θ_q)² Var(θ_q): θ independent across
programs and of the yield data given θ (stated; θ comes from the severity ratings, the yield model from the
yields). The gradient of b with respect to each θ_q is computed by refitting the GLS and BLUPs with the
covariates at θ_q ± h, the variance components held (`MetaFit.coefficients_at`): so a program whose own
yield data pull its slope back toward what it shows gets the smaller θ effect it should. For the parameter
file: each program's own-θ gradient of its coefficients (the API adds (∂x/∂θ_p · b_p + x · ∂b_p/∂θ_p)² ·
Var(θ_p)), and the other programs' θ terms folded into its covariance, Σ_{q≠p} (∂b_p/∂θ_q)(∂b_p/∂θ_q)ᵀ
Var(θ_q) (a quadratic form in x, so exact in the covariance).

**Classes as mixtures (D21 fix 5).** A pressure class stands for the trials in it, not one severity: its
expected benefit is the average of the predictions over its environments' non-treated severities (each
environment once), b · x̄; and its chance to break even the average over those severities of each one's
normal tail (exact: given the severity, the benefit is normal). `PressureClasses.severities` holds them.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from pipeline.fit import prepare, response
from pipeline.fit.meta import MetaFit, fit_meta
from pipeline.fit.theta import ThetaFit

THETA_STEP = 1e-4  # the central difference's half-step in θ


@dataclass(frozen=True)
class Spec:
    """A crop's frozen rules for the published model (module docstring)."""

    crop: str
    thetas: Callable[[pd.DataFrame], dict[str, ThetaFit]]  # θ per measure from the θ rows
    covariates: Callable[[pd.DataFrame, dict[str, pd.Series]], pd.DataFrame]  # rows at the API's covariates
    design: Callable[[pd.DataFrame], pd.DataFrame]  # rows (API covariates) → every fixed column
    frame: Callable[[str, pd.DataFrame], pd.DataFrame]  # program, inputs (one column each) → rows
    random: list[str]
    terms: list[str]  # the published terms, in order (a term in `zero` included, as 0)
    cuts: list[float]
    labels: list[str]
    by: tuple[str, ...] = ("trial_id",)
    nuisance: list[str] = field(default_factory=list)  # fixed columns the API evaluates at 0
    zero: list[str] = field(default_factory=list)  # published terms fixed at 0 (a form through the origin)
    severity_input: str = "severity"
    form: response.Form | None = None
    form_spec: dict | None = None
    defaults: dict[str, float] = field(default_factory=dict)  # the API's other inputs at their defaults
    # random slopes on groupings, (grouping, fixed column) pairs (`meta.fit_meta`'s `slopes`; corn's disease
    # term by site, D30, published as the term's `field_variance`): fitted as "<grouping> × <column>"
    slopes: tuple[tuple[str, str], ...] = ()
    # the response scale of the rows' `yield_benefit` (`prepare.on_scale`; D37): the reports price on it
    scale: str = "proportion"


@dataclass
class Published:
    spec: Spec
    rows: pd.DataFrame  # the fit's rows at the API's covariates (observed ones kept as *_obs)
    fit: MetaFit  # the REML fit (published terms, nuisance terms; zero terms not in it)
    thetas: dict[str, ThetaFit]
    theta: dict[str, pd.Series]  # per measure, θ by program
    theta_se: dict[str, pd.Series]
    gradients: dict[str, dict[str, np.ndarray]]  # program → measure → ∂ coefficients / ∂ own θ (fit.fixed)
    theta_cov: dict[str, np.ndarray]  # program → Σ_{q≠p} J Jᵀ Var(θ_q) (fit.fixed × fit.fixed)
    classes: response.PressureClasses
    class_trials: dict[str, list[int]]  # program → environments of its rows per class
    without_theta: dict[str, int] = field(default_factory=dict)  # program → its rows left out: no θ

    @property
    def programs(self) -> list[str]:
        return list(self.fit.programs)

    def theta_of(self, program: str) -> dict[str, float]:
        return {k: float(v[program]) for k, v in self.theta.items()}

    def design_at(
        self, program: str, inputs: pd.DataFrame, theta: dict[str, float] | None = None
    ) -> np.ndarray:
        """Design rows (fit.fixed's order, nuisance columns at 0) for `program` at the API's inputs."""
        th = {k: pd.Series({program: v}) for k, v in (theta or self.theta_of(program)).items()}
        r = self.spec.covariates(self.spec.frame(program, inputs), th)
        X = self.spec.design(r)
        for c in self.spec.nuisance:
            if c in X:
                X[c] = 0.0
        return X.reindex(columns=list(self.fit.fixed)).fillna(0.0).to_numpy(float)

    def predict(self, program: str, inputs: pd.DataFrame) -> pd.DataFrame:
        """Per row of `inputs`: the mean benefit, its SE from the coefficients only, with θ's uncertainty
        too (the API's interval), and the field SD at the row's severity."""
        X = self.design_at(program, inputs)
        b = self.fit.coefficients.loc[program].to_numpy()
        C = self.fit.coefficient_cov[program].to_numpy() + self.theta_cov[program]
        mean = X @ b
        var_c = np.einsum("ij,jk,ik->i", X, self.fit.coefficient_cov[program].to_numpy(), X)
        var = np.einsum("ij,jk,ik->i", X, C, X)
        for k, se in self.theta_se.items():
            th = self.theta_of(program)
            h = THETA_STEP
            up = self.design_at(program, inputs, {**th, k: th[k] + h})
            dn = self.design_at(program, inputs, {**th, k: th[k] - h})
            dx = (up - dn) / (2 * h)
            d = dx @ b + X @ self.gradients[program][k]
            var = var + d**2 * float(se[program]) ** 2
        sev = inputs[self.spec.severity_input].to_numpy(float)
        return pd.DataFrame(
            {
                "benefit": mean,
                "se_coefficients": np.sqrt(np.clip(var_c, 0, None)),
                "se": np.sqrt(np.clip(var, 0, None)),
                "field_sd": self.fit.field_sd_x(sev, X),
            }
        )


def class_trials(
    rows: pd.DataFrame, classes: response.PressureClasses, by: Sequence[str]
) -> dict[str, list[int]]:
    """Per program, its environments in each class (an environment's class by its mean non-treated severity
    over all its rows, as `response.pressure_classes`)."""
    env = rows.groupby(list(by), dropna=False)["severity_check"].transform("mean").to_numpy()
    code = classes.code(env)
    key = rows[list(by)].apply(lambda r: "|".join(map(str, r)), axis=1)
    out = {}
    for p in sorted(rows["published"].unique()):
        sel = (rows["published"] == p).to_numpy()
        out[p] = [int(key[sel & (code == j)].nunique()) for j in range(len(classes.labels))]
    return out


def _fit(spec: Spec, rows: pd.DataFrame) -> MetaFit:
    X = spec.design(rows)
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    labels = prepare.random_groups(rows, drop=False)
    slopes = {slope_name(g, c): (labels[g], c) for g, c in spec.slopes}
    return fit_meta(
        X, rows["yield_benefit"], rows["published"], list(spec.random), S, prepare.random_groups(rows),
        cov="diagonal", slopes=slopes,
    )  # fmt: skip


def slope_variance(f: MetaFit) -> dict[str, float]:
    """Per fixed column, the variance of a new field's coefficient on it: its random slopes' variances
    summed (independent, a new field being a new level of each grouping)."""
    out: dict[str, float] = {}
    for g, (_, col) in f.slope_labels.items():
        out[col] = out.get(col, 0.0) + float(f.slope_var[g])
    return out


def slope_name(grouping: str, column: str) -> str:
    """A random slope's name in the fit (`Spec.slopes`)."""
    return f"{grouping} × {column}"


def fit(
    spec: Spec, rows: pd.DataFrame, theta_rows: pd.DataFrame | None = None, gradients: bool = True
) -> Published:
    """The published model of `spec` on `rows` (module docstring); θ from `theta_rows` (default `rows`)."""
    rows = rows.reset_index(drop=True)
    # θ from the observed severities (rows already at the API's covariates carry them as *_obs)
    thetas = spec.thetas(observed_rows(rows if theta_rows is None else theta_rows))
    theta = {k: t.table["theta"].dropna() for k, t in thetas.items()}
    theta_se = {k: t.table["se"].dropna() for k, t in thetas.items()}
    keep = np.ones(len(rows), bool)
    for v in theta.values():
        keep &= rows["published"].isin(v.index).to_numpy()
    # θ is null with under 2 trials with disease, or with no disease left on any treated plot
    dropped = {str(k): int(n) for k, n in rows.loc[~keep, "published"].value_counts().items()}
    if not keep.any():
        raise ValueError(f"no program has an estimate of its disease control θ: {sorted(dropped)}")
    rows = rows[keep].reset_index(drop=True)
    api_rows = spec.covariates(rows, theta)
    f = _fit(spec, api_rows)
    progs = list(f.programs)
    grads = {p: {k: np.zeros(len(f.fixed)) for k in theta} for p in progs}
    tcov = {p: np.zeros((len(f.fixed), len(f.fixed))) for p in progs}
    if gradients:
        for k in theta:
            for q in progs:
                if q not in theta[k].index:
                    continue
                h = THETA_STEP
                X = []
                for sgn in (1, -1):
                    th = {kk: vv.copy() for kk, vv in theta.items()}
                    th[k][q] = th[k][q] + sgn * h
                    X.append(spec.design(spec.covariates(rows, th)).reindex(columns=f.fixed).to_numpy(float))
                J = (f.coefficients_at(X[0]) - f.coefficients_at(X[1])) / (2 * h)
                var_q = float(theta_se[k][q]) ** 2
                for p in progs:
                    j = J.loc[p].to_numpy()
                    if p == q:
                        grads[p][k] = j
                    else:
                        tcov[p] = tcov[p] + np.outer(j, j) * var_q
    classes = response.pressure_classes(api_rows, spec.cuts, spec.labels, by=spec.by)
    return Published(
        spec,
        api_rows,
        f,
        thetas,
        theta,
        theta_se,
        grads,
        tcov,
        classes,
        class_trials(api_rows, classes, spec.by),
        dropped,
    )


# ── the fixed part under nested random structures (review C, R5) ──


def random_structures(pub: Published) -> pd.DataFrame:
    """The published model refitted under nested random structures: the trial grouping alone (the model
    before D22), the trial and the year, and every grouping of the design (the published fit, reused). Per
    structure its REML criterion, field SD at the mean severity and each fixed coefficient with its SE. A
    year effect moves the fixed part from an average over trials toward an average over years, so the
    intercept (the benefit without disease) depends on the structure; the table makes that visible."""
    rows, spec, f = pub.rows, pub.spec, pub.fit
    groups = prepare.random_groups(rows)
    X = spec.design(rows)
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    labels = prepare.random_groups(rows, drop=False)
    slopes = {slope_name(g, c): (labels[g], c) for g, c in spec.slopes}  # kept under every structure
    out, seen = [], set()
    for keep in (("trial",), ("trial", "year"), tuple(groups)):
        sub = {g: groups[g] for g in keep if g in groups}
        if not sub or tuple(sub) in seen:
            continue
        seen.add(tuple(sub))
        fit_s = (
            f
            if tuple(sub) == tuple(groups)
            else fit_meta(
                X,
                rows["yield_benefit"],
                rows["published"],
                list(spec.random),
                S,
                sub,
                cov="diagonal",
                slopes=slopes,
            )
        )
        row = {"groupings": " + ".join(sub), "reml": float(fit_s.reml), "field_sd": float(fit_s.field_sd)}
        for t in fit_s.fixed:
            row[t] = float(fit_s.beta[t])
            row[f"{t}_se"] = float(np.sqrt(fit_s.cov_beta.loc[t, t]))
        out.append(row)
    return pd.DataFrame(out)


def lowest_class_by_year(pub: Published) -> tuple[pd.DataFrame, dict]:
    """The lowest pressure class's trials by year: per year its trials and the mean of their mean observed
    benefits; and over the class the mean over trials, the mean of the year means, and the model's mean
    prediction at those trials (the fit's coefficients at each row, a trial's rows averaged first). Where
    the two means differ, a year effect moves the intercept (`random_structures`)."""
    rows, f = pub.rows, pub.fit
    sev = rows.groupby("trial_id")["severity_check"].transform("mean").to_numpy(float)
    low = response.class_codes(sev, pub.spec.cuts) == 0
    X = pub.spec.design(rows).reindex(columns=list(f.fixed)).to_numpy(float)
    coef = f.coefficients.loc[rows["published"].astype(str)].to_numpy()
    d = rows.assign(_pred=(X * coef).sum(1))[low]
    trial = d.groupby(["year", "trial_id"])[["yield_benefit", "_pred"]].mean().reset_index()
    by_year = (
        trial.groupby("year")
        .agg(trials=("trial_id", "size"), mean_benefit=("yield_benefit", "mean"))
        .reset_index()
    )
    summary = {
        "class": pub.spec.labels[0],
        "trials": len(trial),
        "years": len(by_year),
        "mean_over_trials": float(trial["yield_benefit"].mean()) if len(trial) else float("nan"),
        "mean_of_year_means": float(by_year["mean_benefit"].mean()) if len(by_year) else float("nan"),
        "predicted_at_those_trials": float(trial["_pred"].mean()) if len(trial) else float("nan"),
    }
    return by_year, summary


def structures_section(structures: pd.DataFrame, by_year: pd.DataFrame, summary: dict) -> str:
    """The report's section on `random_structures` and `lowest_class_by_year`."""
    from pipeline.fit.report import md_table

    return (
        "The published model under nested random structures: the trial alone (the model before D22), the trial "
        "and the year, and every grouping of the design (the published fit). `reml` is −2 log restricted "
        "likelihood (lower is better; comparable, the fixed part being the same).\n\n"
        + md_table(structures.assign(reml=structures["reml"].map("{:.2f}".format)), 4)
        + "\nThe benefit without disease depends on the structure: a year random effect moves the fixed part "
        "from an average over trials toward an average over years (review C, R5; the open part of Q14). In the "
        f"lowest class ({summary['class']}; {summary['trials']} trials in {summary['years']} years) the mean "
        f"observed benefit over trials is {summary['mean_over_trials']:.4f} and the mean of the year means "
        f"{summary['mean_of_year_means']:.4f}; the model predicts {summary['predicted_at_those_trials']:.4f} at "
        "those trials. By year:\n\n" + md_table(by_year, 4)
    )


# ── what the parameter file needs, in fit.json ──


def fit_json_block(pub: Published) -> dict:
    """fit.json's `published`: the heterogeneity function, per program θ's SE, its gradient and the
    covariance the other programs' θ add (in the published terms), its trials per class; per class its
    environments' severities (the mixture's nodes) and median."""
    f, spec = pub.fit, pub.spec
    terms = spec.terms

    def pad(v: np.ndarray) -> list[float]:
        s = pd.Series(v, index=f.fixed)
        return [float(s.get(t, 0.0)) for t in terms]

    def pad2(m: np.ndarray) -> list[list[float]]:
        d = pd.DataFrame(m, index=f.fixed, columns=f.fixed).reindex(index=terms, columns=terms).fillna(0.0)
        return d.to_numpy().tolist()

    progs = {}
    for p in pub.programs:
        progs[p] = {
            "theta": pub.theta_of(p),
            "theta_se": {k: float(v[p]) for k, v in pub.theta_se.items()},
            "theta_gradient": {k: pad(g) for k, g in pub.gradients[p].items()},
            "theta_covariance": pad2(pub.theta_cov[p]),
            "class_trials": dict(
                zip([response._slug(lab) for lab in pub.classes.labels], pub.class_trials[p], strict=True)
            ),
        }
    return {
        "terms": terms,
        "heterogeneity": {
            "function": "field SD(S) = field_sd · exp(b · (log(1 + S / k) − z_c))",
            "b": f.het_b,
            "k": f.het_k,
            "z_c": f.het_zc,
            "field_sd": f.field_sd,
            "field_sd_at_0": f.field_sd_zero,
            # random slopes on groupings (D30): term → variance of a new field's coefficient on it
            "slope_variance": slope_variance(f),
        },
        "programs": progs,
        "without_theta": pub.without_theta,  # rows left out because their program has no θ
        "classes": [
            {
                "id": response._slug(lab),
                "severities": [float(x) for x in sev],
                "median": float(med),
                "mean": float(rep),
                "field_sd_rms": float(np.sqrt(np.mean(f.field_sd_at(np.asarray(sev)) ** 2)))
                if len(sev)
                else None,
                # the trials behind a class whose environments aren't trials (alfalfa's harvests)
                **({} if tuple(spec.by) == ("trial_id",) else {"from_trials": n}),
            }
            for lab, sev, med, rep, n in zip(
                pub.classes.labels,
                pub.classes.severities,
                pub.classes.medians,
                pub.classes.representative,
                pub.classes.distinct_trials,
                strict=True,
            )
        ],
    }


# ── class predictions as mixtures (the API's evaluation, for the reports) ──


def class_predictions(
    pub: Published, programs: Sequence[str] | None = None, inputs: dict[str, float] | None = None
) -> pd.DataFrame:
    """Per program × class: the class's expected benefit (the mean over its environments' severities), its SE
    (coefficients and θ, the class's average design), and the nodes for the chance to break even."""
    out = []
    sev_in = pub.spec.severity_input
    inputs = {**pub.spec.defaults, **(inputs or {})}
    for p in programs or pub.programs:
        for lab, sev in zip(pub.classes.labels, pub.classes.severities, strict=True):
            sev = np.asarray(sev, float)
            frame = pd.DataFrame(
                {**{k: np.full(len(sev), v) for k, v in (inputs or {}).items()}, sev_in: sev}
            )
            pr = pub.predict(p, frame)
            # the class's expected benefit and its SE: the average design (linear in the coefficients)
            Xbar = pub.design_at(p, frame).mean(0, keepdims=True)
            b = pub.fit.coefficients.loc[p].to_numpy()
            C = pub.fit.coefficient_cov[p].to_numpy() + pub.theta_cov[p]
            var = float((Xbar @ C @ Xbar.T).item())
            for k, se in pub.theta_se.items():
                th = pub.theta_of(p)
                h = THETA_STEP
                up = pub.design_at(p, frame, {**th, k: th[k] + h}).mean(0)
                dn = pub.design_at(p, frame, {**th, k: th[k] - h}).mean(0)
                d = (up - dn) / (2 * h) @ b + Xbar[0] @ pub.gradients[p][k]
                var += d**2 * float(se[p]) ** 2
            out.append(
                {
                    "program": p,
                    "class": lab,
                    "severity": float(np.median(sev)),
                    "benefit": float(Xbar[0] @ b),
                    "se": float(np.sqrt(max(var, 0.0))),
                    "node_benefit": pr["benefit"].to_numpy(),
                    "node_sd": np.sqrt(pr["se"].to_numpy() ** 2 + pr["field_sd"].to_numpy() ** 2),
                    "field_sd": float(np.sqrt(np.mean(pr["field_sd"].to_numpy() ** 2))),
                }
            )
    return pd.DataFrame(out)


def class_expected(preds: pd.DataFrame, scale: str = "proportion") -> pd.Series:
    """Per row of `class_predictions` (program × class), the class's expected proportional benefit: its
    `benefit`, or on the log `scale` the mean over the class's severities of each one's lognormal mean,
    e^{η + sd²/2} − 1 with sd the node's predictive SD (as `cpn_roi.roi.expected_benefit`)."""
    if scale != "log":
        return preds["benefit"].astype(float)
    v = [
        float(np.mean(np.exp(np.asarray(m) + np.asarray(s) ** 2 / 2)) - 1)
        for m, s in zip(preds["node_benefit"], preds["node_sd"], strict=True)
    ]
    return pd.Series(v, index=preds.index, name="expected")


def class_economics(
    preds: pd.DataFrame, costs: dict[str, float], revenue: float, scale: str = "proportion"
) -> pd.DataFrame:
    """`class_predictions` priced as the API prices a class (`cpn_roi.roi.economics` through
    `yield_model.priced`): the expected proportional benefit (`expected`; on the log `scale` the mean over
    the class's severities of each one's lognormal mean), net, its 95% interval, and the chance to break
    even as the mixture over the class's severities (each node's normal tail on the model's scale,
    averaged; at ln(1 + cost / revenue) on the log scale). `benefit` stays on the model's scale."""
    from pipeline.fit.yield_model import priced

    p = preds[preds["program"].isin(costs)].copy()
    p["total_cost"] = p["program"].map(costs)
    e = pd.DataFrame(
        [
            priced(m, s, 0.0, c, revenue, scale, nodes=list(zip(nm, ns, strict=True)))
            for m, s, c, nm, ns in zip(
                p["benefit"], p["se"], p["total_cost"], p["node_benefit"], p["node_sd"], strict=True
            )
        ],
        index=p.index,
    )
    for k in ("expected", "net", "net_lo95", "net_hi95", "p_breakeven"):
        p[k] = e[k]
    return p.drop(columns=["node_benefit", "node_sd"])


# ── what D21 changed, on the same rows (the reports' evidence) ──


def observed_rows(rows: pd.DataFrame) -> pd.DataFrame:
    """The rows with their observed covariates back (every `<column>_obs` restored)."""
    out = rows.copy()
    for c in [c for c in rows.columns if c.endswith("_obs")]:
        out[c.removesuffix("_obs")] = rows[c]
    return out


def diagnostics(pub: Published, costs: dict[str, float], revenue: float) -> dict:
    """The published model against the model before D21 on the same rows: the observed check − treated
    covariate with one field SD (before), the API's covariate with one field SD, and the published (the
    API's covariate, the field SD a function of severity). For each: β, the field SD at each class's median
    severity, leave-trial-out z² by class (review A's diagnostic, ≈ 1 when the predictive's spread is right)
    and the calibration of the chance to break even against the trials (`response.breakeven_calibration`).
    Every fit has the published random slopes (D30, D46), so the steps differ only in what they name.
    And the benefit without disease: each program's prediction at the none-or-trace class (mixture) against
    the class's observed mean."""
    spec = pub.spec
    rows = pub.rows
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    obs = observed_rows(rows)
    So = prepare.benefit_sampling_cov(obs, variance="moderated")

    def fit_on(r, s):
        lab = prepare.random_groups(r, drop=False)
        slopes = {slope_name(g, c): (lab[g], c) for g, c in spec.slopes}
        return fit_meta(spec.design(r), r["yield_benefit"], r["published"], list(spec.random), s,
                        prepare.random_groups(r), cov="diagonal", slopes=slopes)  # fmt: skip

    fits = {
        "before D21: observed covariate, one field SD": (fit_on(obs, So.constant()), obs),
        "the API's covariate, one field SD": (fit_on(rows, S.constant()), rows),
        "published: the API's covariate, field SD a function of severity": (pub.fit, rows),
    }
    meds = dict(zip(pub.classes.labels, pub.classes.medians, strict=True))
    coef, z2, be = [], {}, {}
    for name, (f, r) in fits.items():
        lo = response.loto(f)
        se = np.sqrt(np.diag(f.cov_beta.to_numpy()))
        coef.append(
            {
                "fit": name,
                **{t: float(f.beta[t]) for t in f.fixed},
                **{f"{t}_se": float(s) for t, s in zip(f.fixed, se, strict=True)},
                "heterogeneity_b": f.het_b,
                **{f"field_sd at {lab}": float(f.field_sd_at(m)) for lab, m in meds.items()},
                "reml": f.reml,
                "loto_log_score": lo.log_score,
            }
        )
        z2[name] = response.z2_by_class(lo, r, spec.cuts, spec.labels)
        be[name] = response.breakeven_calibration(lo, r, costs, revenue, spec.cuts, spec.labels, spec.scale)
    preds = class_predictions(pub)
    first = pub.classes.labels[0]
    zero = preds[preds["class"] == first][["program", "benefit", "se"]].assign(
        observed_class_mean=float(
            rows[rows.groupby(list(spec.by))["severity_check"].transform("mean") < spec.cuts[0]]
            .groupby(list(spec.by))["yield_benefit"]
            .mean()
            .mean()
        )
    )
    return {"coefficients": pd.DataFrame(coef), "z2_by_class": z2, "breakeven_calibration": be, "zero": zero}


def add_to_fit_json(
    fj: dict,
    pub: Published,
    diag: dict,
    negative: pd.DataFrame | None = None,
    inoculation: dict | None = None,
) -> None:
    """fit.json's `published` (`fit_json_block`), `model.d21` (the diagnostics), `negative_controls` and
    `model.inoculation`."""
    fj["published"] = fit_json_block(pub)
    fj["model"]["d21"] = {
        "coefficients": diag["coefficients"],
        "z2_by_class": diag["z2_by_class"],
        "breakeven_calibration": diag["breakeven_calibration"],
        "zero": diag["zero"],
    }
    if negative is not None:
        fj["negative_controls"] = {"rule": prepare.NEGATIVE_RULE, "trials": negative}
    if inoculation is not None:
        fj["model"]["inoculation"] = inoculation
    from pipeline.fit.report import _clean

    for k in ("published", "negative_controls"):
        if k in fj:
            fj[k] = _clean(fj[k])
    for k in ("d21", "inoculation"):
        if k in fj["model"]:
            fj["model"][k] = _clean(fj["model"][k])


def d21_section(
    pub: Published,
    diag: dict,
    negative: pd.DataFrame | None = None,
    inoculation: pd.DataFrame | None = None,
    nuisance: list[str] | None = None,
    inoculation_rule: str = "",
) -> str:
    """The report's first section: what D21 changed and the evidence."""
    from pipeline.fit.report import md_table

    f = pub.fit
    parts = [
        "The fixes the two statistical reviews agreed (docs/decisions.md D21), in order. Every number below is from this run.\n",
        "**1. The covariate the API evaluates.** Every row's disease term is now (1 − θ_p) · S, its program's "
        "pooled θ applied to its non-treated severity, as the API computes it (the observed check − treated "
        "difference is kept as `disease_diff_obs` for the comparison). **2. Heterogeneity that grows with "
        f"disease.** Every heterogeneity component scales with exp(b · (log(1 + S/{f.het_k:g}) − z̄)), b "
        f"estimated by REML: b = {f.het_b:.3f}, so the field SD is {f.field_sd_zero:.4f} without disease and "
        + ", ".join(f"{float(f.field_sd_at(m)):.4f} at {m:.3g}" for m in pub.classes.medians)
        + " (the classes' median severities). The coefficients and fit under each step, on the same rows:\n",
        md_table(diag["coefficients"], 4),
        "**Leave-trial-out z² by class** (each trial's mean benefit against its prediction from the other trials, "
        "standardised by the predictive SD; ≈ 1 in every class when the predictive's spread is right):\n",
    ]
    z = None
    for name, t in diag["z2_by_class"].items():
        col = t.set_index("class")["z2_mean"].rename(name)
        z = col.to_frame() if z is None else z.join(col)
    parts.append(md_table(z.reset_index(), 3))
    parts.append(
        "**The chance to break even against the trials** (each row of a priced program at the default yield, "
        "price and cost: its leave-trial-out predicted chance that the *observed* benefit clears break-even, "
        "the plot noise included, against the share of rows that did; SE clustered by trial):\n"
    )
    for name, b in diag["breakeven_calibration"].items():
        parts.append(f"*{name}*, by class:\n")
        parts.append(md_table(b["by_class"], 3))
        parts.append("By predicted chance:\n")
        parts.append(md_table(b["by_bin"], 3))
    parts.append(
        "**3. θ's uncertainty in the intervals.** θ's SE (trial-clustered, widened for few trials by "
        "t_{0.975, k−1}/z_{0.975}, pooled on the log scale) enters by the delta method, through the API's "
        "covariate and through the coefficients refitted at θ ± h (their gradient; the other programs' θ "
        "terms folded into the covariance). θ is taken as independent of the yield data given it.\n"
    )
    if negative is not None and len(negative):
        parts.append("**4a. The negative-control screen** (`prepare.NEGATIVE_RULE`):\n")
        parts.append(md_table(negative, 3))
    if inoculation is not None:
        parts.append(f"**4b. Inoculated trials.** {inoculation_rule}\n")
        parts.append(md_table(inoculation, 3))
        parts.append(
            f"Adopted as a nuisance term at 0: {', '.join(nuisance)}.\n" if nuisance else "Not adopted.\n"
        )
    parts.append(
        "**5. Classes as mixtures.** A class's expected benefit is the mean of its trials' predictions, its "
        "chance to break even the mean of their normal tails (the API does the same from each class's "
        "severities). **7. Zero at zero:** at the lowest class, the prediction (mixture) against the class's "
        "observed mean benefit:\n"
    )
    parts.append(md_table(diag["zero"], 4))
    return "\n".join(parts)
