"""Per-program behaviour checks on a fitted yield response (L9, L19, L20, L22, L25).

Each crop supplies `design(program, inputs) -> design row` (it turns the user's inputs, e.g. non-treated
severity, into the model's terms with the program's θ) and a grid per input within the observed range.
Every input is swept with the others at their defaults. The checks report, per program:

(a) terms whose sign runs against the common fit or the agronomic expectation, with 95% intervals;
(b) predicted yield loss anywhere on the grid (and whether the whole interval is below zero);
(c) rank changes across each input (the signs table shows the intercept and terms behind them);
(e) data behind each program, against the D14 thresholds (in `prepare.describe`).

(d), programs that pay nowhere or everywhere, needs prices and costs: it runs on the published parameter
files through `cpn_roi.service.sweep`, not here.

`realism` (`REALISM_RULE`) checks a response's shape: smooth, monotone in severity, zero at zero disease,
bounded by the data, with intervals that never collapse. Checks (1), (2) and (5) decide a candidate form's
admissibility (`response`) and gate publishing (`params_realism`, through the API's own evaluation); (3)
and (4) are diagnostics in both (D28; form selection aligned 2026-12-18).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from pipeline.fit.lmm import LmmFit

Z95 = 1.959963984540054


def signs(fit: LmmFit, expected: dict[str, int]) -> pd.DataFrame:
    rows = []
    for p in fit.programs:
        b, cov = fit.coefficients.loc[p], fit.coefficient_cov[p]
        for term in fit.fixed:
            se = float(np.sqrt(cov.loc[term, term]))
            lo, hi = b[term] - Z95 * se, b[term] + Z95 * se
            common = fit.beta[term]
            exp = expected.get(term, 0)
            rows.append(
                {
                    "program": p,
                    "term": term,
                    "coef": b[term],
                    "lo95": lo,
                    "hi95": hi,
                    "common": common,
                    "against_common": bool(np.sign(b[term]) != np.sign(common) and common != 0),
                    "against_expected": bool(exp and np.sign(b[term]) == -exp),
                    "excludes_zero": bool(lo > 0 or hi < 0),
                }
            )
    return pd.DataFrame(rows)


def sweep(
    fit: LmmFit,
    design: Callable[[str, dict[str, float]], np.ndarray],
    grid: dict[str, np.ndarray],
    defaults: dict[str, float],
    programs: list[str] | None = None,
) -> pd.DataFrame:
    """Predicted benefit (and 95% interval of the mean) per program × input × grid value."""
    rows = []
    for p in programs or fit.programs:
        for name, values in grid.items():
            for v in values:
                x = design(p, {**defaults, name: float(v)})
                mean, se = fit.predict(p, x)
                rows.append(
                    {
                        "program": p,
                        "input": name,
                        "value": float(v),
                        "benefit": mean[0],
                        "lo95": mean[0] - Z95 * se[0],
                        "hi95": mean[0] + Z95 * se[0],
                    }
                )
    return pd.DataFrame(rows)


def losses(sw: pd.DataFrame) -> pd.DataFrame:
    """Programs predicted to lose yield somewhere on the grid: where, how much, and how sure."""
    neg = sw[sw["benefit"] < 0]
    if neg.empty:
        return pd.DataFrame(columns=["program", "input", "from", "to", "worst", "confident"])
    return (
        neg.groupby(["program", "input"])
        .agg(
            **{"from": ("value", "min"), "to": ("value", "max")},
            worst=("benefit", "min"),
            confident=("hi95", lambda s: bool((s < 0).any())),
        )
        .reset_index()
    )


def ranks(sw: pd.DataFrame, min_change: int = 3) -> pd.DataFrame:
    """Rank by predicted benefit at the low and high end of each input; programs moving `min_change`
    places or more."""
    sw = sw.assign(rank=sw.groupby(["input", "value"])["benefit"].rank(ascending=False, method="min"))
    out = []
    for name, g in sw.groupby("input"):
        lo, hi = g["value"].min(), g["value"].max()
        a = g[g["value"] == lo].set_index("program")["rank"]
        b = g[g["value"] == hi].set_index("program")["rank"]
        for p in a.index:
            if abs(a[p] - b[p]) >= min_change:
                out.append({"input": name, "program": p, "rank_low": int(a[p]), "rank_high": int(b[p])})
    return pd.DataFrame(out, columns=["input", "program", "rank_low", "rank_high"])


# ── realism (the maintainer's admissibility rule, 2026-12-12) ──
#
# The yield response the calculator uses must be realistic and smooth across every input's whole published
# range. Each program's curve is swept over every input that enters its benefit, as the API evaluates it
# (the published parameters through `cpn_roi.roi`, or a fit through the same terms), and checked:

GRID = 401  # points over an input's published range
KINK_WINDOW = 0.05  # share of the range over which a change of slope is measured
KINK_MAX = 2.0  # largest change of slope over a window, in units of the curve's mean slope over the range
FLAT = (
    0.005  # a curve rising less than this (half a point of benefit) over the range counts as rising this much
)
SE_FLOOR = 1e-4  # an interval narrower than ± 0.02 points of benefit has collapsed
SE_OUTSIDE = 0.5  # outside a program's observed range: its least SE, as a share of the crop's least inside
SMOOTH, MONOTONE, ZERO_AT_ZERO, BOUNDED, HONEST_INTERVALS = 1, 2, 3, 4, 5  # `REALISM_RULE`'s numbers
REALISM_RULE = (
    "each program's predicted benefit, swept over every input that enters it across the input's whole "
    "published range (401 points; other inputs at their defaults, and at each pressure class's severity and "
    "each value of a discrete input), as the API evaluates it: (1) smooth: over any window of 5% of the "
    "range the slope changes by at most 2 × the curve's mean slope over the range (a rise under half a point "
    "counts as half a point), so no jump, hinge or corner shows at the chart's scale; (2) monotone: for a "
    "program that controls the disease (θ < 1) the benefit never falls as the non-treated severity rises; (3) "
    "zero at zero: at the lowest severity, other inputs at their defaults, the benefit's interval includes 0, "
    "at a family-wise 95% over the crop's programs (Bonferroni: z ≤ Φ⁻¹(1 − 0.025 / programs), 3.01 for 19 "
    "programs; set after seeing corn's per-program z of 2.2–2.6 under the 95% level of each); (4) bounded by the "
    "data: within the input range of a program's own trials its predicted benefit never exceeds the largest "
    "benefit observed in them, and beyond that range never the largest observed in the crop's trials (a "
    "program tested only under low disease is not held to its low-disease maximum where it extrapolates; the "
    "extrapolation is flagged to the user, L12; a violation of this one is about a program's data, not the "
    "form's shape, so it does not make a form inadmissible); (5) honest intervals: the SE never falls below "
    "0.0001 anywhere, nor outside a program's observed range below half the smallest SE any of the crop's "
    "programs has inside its own (until D46, 2026-12-23, half the program's own: a program tried only under "
    "disease failed when its SE there grew, though the one without disease was as wide as before). A form "
    "whose fit violates (1), (2) or (5) is not admissible, whatever its metrics, and the same three gate "
    "publishing; (3) and (4) are reported as diagnostics in both (D28: zero at zero is an ideal the data "
    "need not meet; until 2026-12-18 (3) still made a form inadmissible, aligned before the soybean foliar "
    "fit)."
)

# curve(program, input name, values, inputs) → (mean benefit, SE), vectorised over `values`
Curve = Callable[[str, str, np.ndarray, dict[str, float]], tuple[np.ndarray, np.ndarray]]


def kink_index(x: np.ndarray, y: np.ndarray, window: float = KINK_WINDOW, flat: float = FLAT) -> float:
    """The largest change of slope over a window of `window` × the range of `x`, in units of the curve's
    mean slope over the range (max(rise, `flat`) / range): 0 for a line, about 1 for a gentle curve, large
    for a corner or a jump."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    L = x[-1] - x[0]
    if L <= 0 or len(x) < 5:
        return 0.0
    slope = np.gradient(y, x)
    h = max(1, round(window * (len(x) - 1) / 2))
    idx = np.arange(len(x))
    hi, lo = np.minimum(idx + h, len(x) - 1), np.maximum(idx - h, 0)
    change = np.abs(slope[hi] - slope[lo])
    mean_slope = max(float(np.ptp(y)), flat) / L
    return float(change.max() / mean_slope)


@dataclass
class Realism:
    """`realism`'s result: one row per program × input × context, and what was found: each violation's
    rule, by its number in `REALISM_RULE`, and its words."""

    table: pd.DataFrame
    found: list[tuple[int, str]]

    def of(self, *rules: int) -> list[str]:
        """The violations of these rules, in words, in the order found."""
        return [text for rule, text in self.found if rule in rules]

    @property
    def violations(self) -> list[str]:
        return [text for _, text in self.found]

    @property
    def passed(self) -> bool:
        return not self.violations

    @property
    def shape_violations(self) -> list[str]:
        """Violations of (1)–(3) and (5): the curves' shape including zero at zero. (4) is about the
        program's data: no form fixes it, so it never counts against a form."""
        return self.of(SMOOTH, MONOTONE, ZERO_AT_ZERO, HONEST_INTERVALS)

    @property
    def beyond_data(self) -> list[str]:
        """Violations of (4), bounded by the data."""
        return self.of(BOUNDED)

    @property
    def zero_violations(self) -> list[str]:
        """Violations of (3), zero at zero."""
        return self.of(ZERO_AT_ZERO)

    @property
    def gated(self) -> list[str]:
        """Violations of (1), (2) and (5), the curves' shape: what makes a candidate form inadmissible and
        gates publishing (D28). Zero at zero (3) and bounded by the data (4) are diagnostics."""
        return self.of(SMOOTH, MONOTONE, HONEST_INTERVALS)

    def as_dict(self) -> dict:
        return {
            "rule": REALISM_RULE,
            "passed": self.passed,
            "violations": self.violations,
            "table": self.table,
        }

    def summary(self, limit: int = 8) -> str:
        if self.passed:
            return f"passed ({len(self.table)} sweeps)"
        more = f"; … {len(self.violations) - limit} more" if len(self.violations) > limit else ""
        return f"{len(self.violations)} violations: " + "; ".join(self.violations[:limit]) + more


def realism(
    curve: Curve,
    programs: list[str],
    ranges: dict[str, tuple[float, float]],
    defaults: dict[str, float],
    severity: str,
    classes: dict[str, float] | None = None,
    discrete: dict[str, list[float]] | None = None,
    controls: dict[str, bool] | None = None,
    max_observed: dict[str, float] | None = None,
    observed: dict[str, dict[str, tuple[float, float]]] | None = None,
    max_crop: float | None = None,
) -> Realism:
    """`REALISM_RULE` for `programs`: `ranges` the published range of each input that enters the benefit
    (continuous inputs), `defaults` every input's default, `severity` the severity input, `classes` the
    pressure classes' representative severities (contexts for the other inputs), `discrete` the values of
    discrete inputs (contexts for every sweep), `controls` whether each program controls the disease
    (θ < 1; default True), `max_observed` each program's largest observed benefit, `observed` each program's
    observed range per input (for the interval check)."""
    from scipy.stats import norm

    z_zero = float(norm.isf(0.025 / max(len(programs), 1)))
    contexts: list[tuple[str, dict[str, float]]] = [("defaults", dict(defaults))]
    for name, values in (discrete or {}).items():
        contexts += [(f"{name} {v:g}", {**defaults, name: v}) for v in values if v != defaults.get(name)]
    out: list[dict] = []
    bad: list[tuple[int, str]] = []
    widths = []  # per sweep: its row, its name, (input, context), the least SE inside and outside the range
    for p in programs:
        for inp, (lo, hi) in ranges.items():
            ctx = list(contexts)
            if inp != severity:
                ctx += [(f"class {c}", {**defaults, severity: s}) for c, s in (classes or {}).items()]
            xs = np.linspace(lo, hi, GRID)
            for label, base in ctx:
                m, se = curve(p, inp, xs, base)
                m, se = np.asarray(m, float), np.asarray(se, float)
                k = kink_index(xs, m)
                r = {"program": p, "input": inp, "context": label, "kink": k, "min": float(m.min()),
                     "max": float(m.max()), "se_min": float(se.min()), "smooth": k <= KINK_MAX}  # fmt: skip
                where = f"{p}, {inp} ({label})"
                if not r["smooth"]:
                    bad.append((SMOOTH, f"{where}: not smooth (kink index {k:.1f} > {KINK_MAX:g})"))
                if inp == severity:
                    drop = float(np.min(np.diff(m)))
                    r["monotone"] = drop >= -1e-9 or not (controls or {}).get(p, True)
                    if not r["monotone"]:
                        bad.append(
                            (MONOTONE, f"{where}: benefit falls as severity rises (by {-drop:.2g} per step)")
                        )
                    if label == "defaults":
                        z = abs(m[0]) / se[0] if se[0] > 0 else np.inf
                        r["zero_z"] = float(z)
                        r["zero_ok"] = bool(z <= z_zero)
                        if not r["zero_ok"]:
                            text = f"benefit at {inp} {lo:g} is {m[0]:+.4f} (z {z:.1f} > {z_zero:.2f}), not 0"
                            bad.append((ZERO_AT_ZERO, f"{where}: {text}"))
                if max_observed is not None and p in max_observed:
                    rng = (observed or {}).get(p, {}).get(inp)
                    own = np.ones_like(xs, bool) if rng is None else (xs >= rng[0]) & (xs <= rng[1])
                    cap = np.where(own, max_observed[p], max_crop if max_crop is not None else np.inf)
                    over = m > cap
                    r["max_observed"] = max_observed[p]
                    r["bounded"] = not bool(over.any())
                    if over.any():
                        j = int(np.argmax(m - cap))
                        text = (
                            f"{where}: predicts {m[j]:.3f} at {inp} {xs[j]:g}, above the largest observed "
                            f"{'in its trials' if own[j] else 'in the crop'} ({cap[j]:.3f})"
                        )
                        bad.append((BOUNDED, text))
                inside = None
                if observed and p in observed and inp in observed[p]:
                    a, b = observed[p][inp]
                    sel = (xs >= a) & (xs <= b)
                    inside = float(se[sel].min()) if sel.any() else None
                outside = (
                    se if inside is None else se[(xs < observed[p][inp][0]) | (xs > observed[p][inp][1])]
                )
                least = None if inside is None or not len(outside) else float(outside.min())
                widths.append((r, where, (inp, label), inside, least))
                out.append(r)
    # (5) needs every program's sweep: the crop's least SE inside a program's own range, per input and context
    crop_inside: dict[tuple[str, str], float] = {}
    for _, _, key, inside, _ in widths:
        if inside is not None:
            crop_inside[key] = min(inside, crop_inside.get(key, np.inf))
    for r, where, key, _, least in widths:
        r["se_ok"] = bool(
            r["se_min"] >= SE_FLOOR and (least is None or least >= SE_OUTSIDE * crop_inside[key])
        )
        if not r["se_ok"]:
            bad.append((HONEST_INTERVALS, f"{where}: interval collapses (SE {r['se_min']:.2g})"))
    return Realism(pd.DataFrame(out), bad)


def params_curve(params) -> Curve:
    """`Curve` from a published parameter file (`cpn_roi.params.CropParams`), through the API's own
    evaluation (`cpn_roi.roi.benefit`)."""
    from cpn_roi.roi import benefit

    progs = {p.name: p for p in params.programs}

    def curve(program, inp, values, base):
        b = [benefit(params.form, progs[program], {**base, inp: float(v)}) for v in values]
        return np.array([x.mean for x in b]), np.array([x.se for x in b])

    return curve


def params_realism(
    params, max_observed: dict[str, float] | None = None, max_crop: float | None = None
) -> Realism:
    """`realism` of a published parameter file: every input the form uses over its published range (a
    discrete input, three values or fewer, as contexts), the defaults, the pressure classes, θ < 1 as
    controlling the disease, each program's observed ranges, and `max_observed` and `max_crop` (from the
    fit) if given."""
    used = {t.input for t in params.form.terms if t.input is not None}
    ranges, discrete = {}, {}
    for name in used:
        spec = params.inputs[name]
        if (spec.max - spec.min) / spec.step <= 2:
            discrete[name] = list(np.arange(spec.min, spec.max + spec.step / 2, spec.step))
        else:
            ranges[name] = (spec.min, spec.max)
    defaults = {k: v.default for k, v in params.inputs.items()}
    sev = params.severity_input
    th = {p.name: p.theta.get(sev, p.theta.get("severity", 0.5)) for p in params.programs}
    return realism(
        params_curve(params),
        [p.name for p in params.programs],
        ranges,
        defaults,
        sev,
        classes={c.id: c.representative_severity for c in params.pressure_classes},
        discrete=discrete,
        controls={p: t < 1 for p, t in th.items()},
        max_observed=max_observed,
        observed={p.name: {k: (v.min, v.max) for k, v in p.observed_ranges.items()} for p in params.programs},
        max_crop=max_crop,
    )
