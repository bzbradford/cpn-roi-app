"""Programs as components for the trial summaries: FRAC groups, growth stages, methods (docs/plans/
20261216-program-components.md).

A program (the ingest's `products`, `timing` and `methods`, applications separated by ' fb ', products in an
application by ' + ') is coded into indicator components: each FRAC group of its products' ingredients, a
fungicide without known ingredients, each non-fungicide product type (adjuvants ignored), each growth-stage
class an application falls in, application methods that change what reaches the canopy, and more than one
spray timing. The observed benefit (% of the non-treated check) is fitted on them by REML (`pipeline.fit.lmm`),
with random intercepts for the non-treated check (comparisons against it share its noise and its trial's
response, so components compare mostly within trials) and the program (what the components don't explain):

    benefit = β0 + Σ β_k x_k + u_program + v_check + ε

β_k is the added benefit of a program having component k, the others held equal; its interval is a Wald 95%
interval (t on trials − columns degrees of freedom) from REML's covariance of β. Descriptive: the trials are
not factorial experiments, so components that are aliased in the design are named and not estimated, and each
effect is an average over the trials the component appears in.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

from pipeline.fit.lmm import fit_lmm

MIN_TRIALS = 5  # a component in fewer trials is left out of the model (its rows stay)

FRAC_NAMES = {
    "1": "MBC (thiophanate-methyl)",
    "3": "DMI (triazole)",
    "7": "SDHI",
    "11": "QoI (strobilurin)",
    "29": "fluazinam",
    "M01": "copper",
    "M05": "chlorothalonil",
    "BM02": "biological (FRAC BM02)",
    "P07": "phosphonate",
    "22A": "FRAC 22A",
}
TYPE_NAMES = {
    "herbicide": "herbicide (lactofen and others)",
    "insecticide": "insecticide",
    "nutrient": "nutrient product",
    "other": "other product (not a fungicide)",
    "biological": "biological product",
}
UNKNOWN_FUNGICIDE = "experimental or unidentified fungicide"
NO_GROUP = "fungicide with no FRAC group (extract, peroxide)"
TWO_TIMINGS = "sprays at 2 or more timings"


def soybean_stage(stage: str) -> str:
    s = stage.strip()
    if s.startswith("planting"):
        return "at planting"
    if s.startswith("V"):
        return "at a vegetative stage"
    m = re.match(r"R(\d)", s)
    if m:
        n = int(m.group(1))
        return f"at R{n}" if n <= 3 else "at R4 or later"
    return "timing not recorded"


@dataclass(frozen=True)
class Coding:
    """A crop's component coding: its growth-stage classes and the methods that count as components.

    `names`: products the product list doesn't hold (names kept as written in the source, DI43) → their FRAC
    groups, where the curation's evidence says what they are; other unlisted names count as an unidentified
    fungicide. `applications`: which of a row's applications (by index) count for it (default all; alfalfa,
    say, those before the row's cut)."""

    stage: Callable[[str], str | None]
    methods: dict[str, str] = field(default_factory=dict)  # method as the ingest writes it → component
    stage_order: tuple[str, ...] = ()
    names: dict[str, list[str]] = field(default_factory=dict)
    applications: Callable[[pd.Series, list[str]], list[int]] | None = None
    pattern_label: Callable[[tuple[str, ...]], str] | None = None  # default `stage_label`


CODINGS: dict[str, Coding] = {
    "soybean": Coding(
        soybean_stage,
        {"drop nozzle": "drop nozzles", "360 Undercover": "360 Undercover nozzles"},
        (
            "at planting",
            "at a vegetative stage",
            "at R1",
            "at R2",
            "at R3",
            "at R4 or later",
            "timing not recorded",
        ),
    ),
}


def frac_label(g: str) -> str:
    """A FRAC group's component ('none': a fungicide the FRAC list gives no group)."""
    return NO_GROUP if g == "none" else f"FRAC {g}: {FRAC_NAMES.get(g, g)}"


def product_parts(tables: dict[str, pd.DataFrame]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """(product → type, product → its FRAC groups) from the export's product list."""
    types = dict(zip(tables["products"]["product"], tables["products"]["type"], strict=True))
    ing = tables["ingredients"]
    frac = ing[ing["moa_scheme"] == "FRAC"]
    groups = (
        frac.assign(moa_group=frac["moa_group"].fillna("none").astype(str))
        .groupby("product")["moa_group"]
        .agg(lambda g: sorted(set(g)))
        .to_dict()
    )
    return types, groups


def components(
    row: pd.Series, coding: Coding, types: dict[str, str], groups: dict[str, list[str]]
) -> set[str]:
    """The components of one comparison's program (empty for a row without products)."""
    if not isinstance(row["products"], str):
        return set()
    apps = row["products"].split(" fb ")
    timings = str(row["timing"]).split(" fb ")
    methods = str(row["methods"] if isinstance(row["methods"], str) else "").split(" fb ")
    out: set[str] = set()
    stages: set[str] = set()
    chosen = set(coding.applications(row, timings) if coding.applications else range(len(apps)))
    for i, app in enumerate(apps):
        if i not in chosen:
            continue
        products = [p.strip() for p in app.split(" + ")]
        active = False
        for p in products:
            t = types.get(p)
            if t in ("adjuvant", "check") or (t is None and not p):
                continue
            active = True
            if t is None:
                if p in coding.names:
                    out.update(frac_label(g) for g in coding.names[p])
                else:
                    out.add(UNKNOWN_FUNGICIDE)
            elif p in groups:
                out.update(frac_label(g) for g in groups[p])
            elif t in ("fungicide", "experimental"):
                out.add(UNKNOWN_FUNGICIDE)
            else:
                out.add(TYPE_NAMES.get(t, f"{t} product"))
        if not active:
            continue
        timing = timings[i] if i < len(timings) else "?"
        stage = coding.stage(re.sub(r"\s*\[.*\]$", "", timing))
        if stage:
            stages.add(stage)
            out.add(stage)
        method = methods[i].strip() if i < len(methods) else ""
        bracket = re.search(r"\[(.*)\]", timing)
        for m in (method, bracket.group(1) if bracket else ""):
            if m in coding.methods:
                out.add(coding.methods[m])
    if len(stages - {"timing not recorded"}) >= 2:
        out.add(TWO_TIMINGS)
    return out


def design(d: pd.DataFrame, crop: str, tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One indicator column per component (all found), aligned to `d`."""
    coding = CODINGS[crop]
    types, groups = product_parts(tables)
    sets = [components(r, coding, types, groups) for _, r in d.iterrows()]
    names = sorted(set().union(*sets), key=lambda c: sort_key(c, coding))
    return pd.DataFrame({c: [float(c in s) for s in sets] for c in names}, index=d.index)


def sort_key(c: str, coding: Coding) -> tuple[int, int, str]:
    if c.startswith("FRAC"):
        g = c.split(":")[0].removeprefix("FRAC ")
        return (0, int(g) if g.isdigit() else 100, c)
    if c == NO_GROUP:
        return (0, 200, c)
    if c in coding.stage_order:
        return (2, coding.stage_order.index(c), c)
    if c == TWO_TIMINGS:
        return (3, 0, c)
    if c in coding.methods.values():
        return (4, 0, c)
    return (1, 0, c)


def kind(c: str, coding: Coding) -> str:
    return {0: "chemistry", 1: "other products", 2: "timing", 3: "timing", 4: "method"}[
        sort_key(c, coding)[0]
    ]


@dataclass
class ComponentFit:
    table: pd.DataFrame  # component, kind, trials, comparisons, estimate, lo, hi (estimated ones)
    patterns: pd.DataFrame  # timing pattern, trials, comparisons, estimate, lo, hi: against `reference`
    reference: str  # the timing class the others are compared with (the most common)
    left_out: dict[str, str]  # component → why not estimated
    rows: int
    trials: int
    program_sd: float  # between-program SD with the components
    program_sd_null: float  # without them
    dropped: int = 0  # rows left out: timed only in classes with too few trials


def stage_label(stages: tuple[str, ...]) -> str:
    """'one spray at R3', 'sprays at R1 and R3'."""
    named = [s.removeprefix("at ") for s in stages if s != "timing not recorded"]
    unknown = "timing not recorded" in stages
    if not named:
        return "sprays, timing not recorded"
    text = ("one spray at " if len(named) == 1 else "sprays at ") + " and ".join(named)
    return text + (" (and one not recorded)" if unknown else "")


def fit(
    d: pd.DataFrame, crop: str, tables: dict[str, pd.DataFrame], min_trials: int = MIN_TRIALS
) -> ComponentFit:
    """The component model on the rows of `d` with a benefit (`d` as `data.rows` gives it).

    Every program has a timing, so the timing classes are coded against the most common one (`reference`,
    left out of the design); their effects are reported as timing patterns (the classes a program sprays at)
    compared with one spray at the reference: the sum of its classes' coefficients and, for two or more
    timings, `TWO_TIMINGS`'s."""
    coding = CODINGS[crop]
    b = d.dropna(subset=["benefit_pct"])
    b = b[b["products"].notna()]
    x = design(b, crop, tables)
    b, x = b[x.sum(axis=1) > 0], x[x.sum(axis=1) > 0]  # programs of adjuvants alone: no component
    trials_with = {c: b.loc[x[c] > 0, "trial_id"].nunique() for c in x}
    stages = [c for c in x if c in coding.stage_order]
    reference = max(stages, key=lambda c: (trials_with[c], int(x[c].sum())))
    left: dict[str, str] = {}
    keep = []
    for c in x:
        if c == reference:
            continue
        if trials_with[c] < min_trials:
            left[c] = f"in {trials_with[c]} trial{'s' if trials_with[c] != 1 else ''}"
        else:
            keep.append(c)
    # rows timed only in classes left out would otherwise count as the reference: dropped
    gone = [c for c in stages if c in left]
    dropped = 0
    if gone:
        kept_stages = [c for c in stages if c not in left]
        ok = (x[kept_stages].sum(axis=1) > 0) | ~(x[gone].sum(axis=1) > 0)
        dropped = int((~ok).sum())
        b, x = b[ok], x[ok]
    # aliased columns (a rank-deficient design): dropped in order
    cols: list[str] = []
    one = np.ones((len(b), 1))
    for c in keep:
        trial = np.column_stack([one, x[[*cols, c]].to_numpy()])
        if np.linalg.matrix_rank(trial) == trial.shape[1]:
            cols.append(c)
        else:
            left[c] = "not separable from the other components in these trials (aliased in the design)"
    X = pd.concat([pd.Series(1.0, index=b.index, name="intercept"), x[cols]], axis=1)
    groups = {"check": b["unit"].astype(str)}
    y = b["benefit_pct"].astype(float)
    full = fit_lmm(X, y, b["group"], ["intercept"], groups=groups)
    null = fit_lmm(X[["intercept"]], y, b["group"], ["intercept"], groups=groups)
    n_trials = b["trial_id"].nunique()
    q = stats.t.ppf(0.975, max(n_trials - len(X.columns), 1))
    beta, cov = full.beta, full.cov_beta

    def contrast(names: list[str]) -> tuple[float, float, float]:
        v = pd.Series(0.0, index=beta.index)
        v[names] = 1.0
        est = float(v @ beta)
        se = float(np.sqrt(v @ cov @ v))
        return est, est - q * se, est + q * se

    out = []
    for c in cols:
        est, lo, hi = contrast([c])
        out.append(
            {
                "component": c,
                "kind": kind(c, coding),
                "trials": trials_with[c],
                "comparisons": int((x[c] > 0).sum()),
                "estimate": est,
                "lo": lo,
                "hi": hi,
            }
        )
    # timing patterns
    pattern = pd.Series(
        [
            tuple(c for c in coding.stage_order if c in row.index and row[c] > 0)
            for _, row in x[stages].iterrows()
        ],
        index=x.index,
    )
    pats = []
    for p, idx in pattern.groupby(pattern).groups.items():
        t = b.loc[idx, "trial_id"].nunique()
        if t < min_trials or not p or p == (reference,):
            continue
        names = [s for s in p if s != reference]
        named = [s for s in p if s != "timing not recorded"]
        if len(named) >= 2:
            names.append(TWO_TIMINGS)
        if not set(names) <= set(cols):
            continue
        est, lo, hi = contrast(names)
        pats.append(
            {
                "pattern": (coding.pattern_label or stage_label)(p),
                "stages": p,
                "trials": t,
                "comparisons": len(idx),
                "estimate": est,
                "lo": lo,
                "hi": hi,
            }
        )
    order = {s: i for i, s in enumerate(coding.stage_order)}
    patterns = pd.DataFrame(
        pats, columns=["pattern", "stages", "trials", "comparisons", "estimate", "lo", "hi"]
    )
    if len(patterns):
        patterns = patterns.sort_values(
            by="stages", key=lambda col: col.map(lambda p: (len(p), [order[s] for s in p]))
        ).reset_index(drop=True)
    return ComponentFit(
        pd.DataFrame(out),
        patterns,
        reference,
        left,
        len(b),
        n_trials,
        float(np.sqrt(full.program_cov.to_numpy()[0, 0])),
        float(np.sqrt(null.program_cov.to_numpy()[0, 0])),
        dropped,
    )


def chemistry(row: pd.Series, types: dict[str, str], groups: dict[str, list[str]]) -> str:
    """A program's FRAC groups in words ('3 + 11'), for the thin programs' table."""
    if not isinstance(row["products"], str):
        return ""
    found: set[str] = set()
    other = False
    for p in re.split(r" fb | \+ ", row["products"]):
        p = p.strip()
        if p in groups:
            found.update(groups[p])
        elif types.get(p) not in ("adjuvant", "check", None):
            other = True
    order = sorted(found, key=group_key)
    text = " + ".join("no group" if g == "none" else g for g in order)
    return text + (" + other" if other and text else ("other" if other else ""))


def group_key(g: str) -> tuple[int, int, str]:
    return (not g.isdigit(), int(g) if g.isdigit() else 0, g)


def chemistry_key(text: str) -> tuple:
    """Sorts chemistry strings ('3 + 11') by their groups as numbers; '' last."""
    if not text:
        return ((2, 0, ""),)
    return tuple(group_key(g) for g in text.split(" + "))


def _register() -> None:
    """The other crops' codings, each in its own module (they import `Coding` from here)."""
    from pipeline.summaries import coding_alfalfa, coding_corn, coding_soybean_foliar

    CODINGS.update(
        {
            "corn": coding_corn.CODING,
            "soybean-foliar": coding_soybean_foliar.CODING,
            "alfalfa": coding_alfalfa.CODING,
        }
    )


_register()
