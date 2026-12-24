"""Corn (foliar disease) fit: published programs, the yield mixed model, θ, checks, sensitivity, parity.

    uv run python -m pipeline.fit.corn

Reads the ingested table (`pipeline.ingest.load("corn")`) and, for what the table does not carry, the
export it came from (pipeline/data/corn-foliar/: each product's rate and unit, the product list, label
rates, the 2025 trials' kinds). Writes pipeline/build/corn/fit.json, report.md and fit_rows.csv.

Programs (docs/decisions.md D14): products × placement, label rates pooled.

- **Placement.** An application at planting (in-furrow, 2x2, 2x0) is `at planting`, whatever the band
  (C4 asks which trials used which); any other is `foliar`. Foliar applications from V10 to R3 (V10–V15,
  VT, VT/R1, R1, R2, R3) are pooled; earlier (V5, V6) or later (R4) ones, or none recorded, are left out.
  The timing is kept per row (`timing_group`: V10–V15, VT–R1, R2–R3) and checked as a covariate.
- **Names.** Each application is its products and placement, applications joined by ' fb ':
  `Trivapro (foliar)`, `Xyway LFR (at planting)`, `Xyway LFR (at planting) fb Topguard EQ (foliar)`,
  `Trivapro (foliar) fb Trivapro (foliar)`. A tank mix of two products is its own program
  (`Headline AMP + Proline (foliar)`). Adjuvants are dropped from the name.
- **Generics** (`GENERICS_RULE`, `pipeline.fit.products`, shared with soybean foliar): grouped by their
  active ingredients and named like a branded product, kept apart from the product they copy:
  `azoxystrobin & propiconazole (generic)` alone is `Generic (azoxystrobin + propiconazole) (foliar)`, not
  Quilt Xcel. A generic tank-mixed with a fungicide is a tank mix like any other, its own program
  (`Lucento + Generic (azoxystrobin) (foliar)`, `Priaxor + Generic (propiconazole) (foliar)`), and so is a
  tank mix of two generics (`Generic (azoxystrobin) + Generic (propiconazole) (foliar)`, not the premix
  generic). Generics have no corn label range: their rates are kept and counted as unchecked, a partner's
  rate is still checked. A generic tank-mixed with an additive stays out under the additive rule. A generic
  whose name gives no ingredients would stay out. **Changed 2026-12-18** (the maintainer), after corn's last
  published fit (`2026-12-17-0626648`), which left every generic out (D14's 'generic-product trials'); set
  before the 2026 corn export was opened (`pipeline/data/corn-foliar/` and `trial-data/exports/corn-foliar/`
  held 235 trials of 2019–2025, none of 2026), so it is one of the rules D36's tests freeze. Every corn
  generic is from 2025, so on the 2019–2025 trials none meets D14's two-year minimum and the published
  programs do not change.
- **Rates.** Each product's rate is checked against its corn label range (label-rates.csv), volumes
  converted (fl oz, pt, qt, gal per acre; L/ha at 13.684 fl oz/A per L/ha): a treatment with any rate
  outside the range is left out. Rates within 3% of a bound count as on the label (rates written rounded:
  Trivapro and Miravis Neo '14' for 13.7, Propulse 14 for 13.6) and are counted. Rates not recorded, or
  without a corn label range, are kept and counted.
- **Products left out.** Additives (Impact SIX, Monty's Liquid Carbon, alone or with a generic): the 2025
  additive trials' treatments (D14, L20); the branded products alone in those trials are programs like any
  other. Experimental or unidentified products (VJR90, C10; 'Revysol', C5). Code names pool with a product
  only once a trial team confirms it (none have). (Until 2026-12-18 the generics were left out too: above.)
- **Rows.** Rows without a foliar severity in the trial (or for the treatment) are left out: the model
  needs the disease difference. The ingest's pooled double checks stay. Since the 2026-12-14 export every
  corn trial comes from plot data (DI1, DI39); the code still takes means-only trials (`data_level` =
  means) as they are, should an export carry any.

θ by disease (D27): each row's θ is its trial unit's disease mix, Σ_d w_d θ_p,d + w_other θ_p,mix, with θ_p,d
from the efficacy fit (`pipeline.fit.efficacy`, D26; run it first), each capped at `THETA_MAX` = 1 (D29: a
fungicide does not add disease), and w_d each named disease's share of the unit's non-treated named-disease
severity; θ_p,mix, the program's θ over the trials' mix on the efficacy fit's scale, for diseases not
fitted, rows without ratings by disease and the API without a disease. The pooled ratio of sums
(`theta.fit_theta`) is still reported but does not enter the model. One yield response for every disease:
the disease-specific slope failed D17's rule (pipeline/fit/explore/corn_disease_mix.py).

Model (D16, D21, D22, D30): the form is the maintainer's choice (`FORM_CHOICE`, Q14), the disease averted on
a log damage scale, b0 + b1 · k · [log(1 + S/k) − log(1 + θS/k)] / 100 with k = 10 (profiled by ML over
`DAMAGE_KS` and held fixed); `study` (`response.study`, `response.RULE`: calibration by pressure class
first) still compares it with the other candidates and reports what the rule would choose. The model is
the meta-analytic one (`pipeline.fit.meta`, published by `published.fit` through `spec`): each row's known
sampling covariance from its trial unit's MSE and plot counts, at the unit's mean yield, rows compared with
one check sharing its error; program random intercept and disease slope (diagonal G; the unstructured fit is
reported beside it), the design's random intercepts (trial, site-year, year, site, program × year:
`prepare.random_groups`, D22), residual heterogeneity, all scaled by a function of the non-treated severity
(D21), and random slopes on the disease term by site and by year (`SLOPES`, D30, D46), by REML. V₀'s MSEs are moderated
toward the crop's CV by their error df (`prepare.moderation`); means-only trials, if any, would enter with
the coordinator's MSE and plot counts, their df imputed. `study` also covers the weights (each unit's own
MSE, the pooled CV, moderated at each row's own means or at the unit's mean yield), the candidate forms
(linear, through the origin, a hinge, monotone steps in non-treated severity, a step plus disease_diff, the
smooth saturating, severity-level and log-damage families) with their realism, calibration by pressure
class, leave-trial-out log score and ML AIC; moderators (main disease, region, foliar timing, yield level,
trial type, data level, year; `response.MODERATOR_RULE`; none adopted); inoculated trials as a moderator
(`INOCULATION_RULE`, not adopted); pressure classes (`CLASS_CUTS`, provisional, Q6); observed input ranges
per program (L12). The sensitivity fits use the linear form; D14's mixed model on unweighted rows is kept as
an alternative (fit.json `model.alternatives`). Severity is percent of leaf area (0–100); params/corn.json's
form evaluates the disease term from the non-treated severity and θ.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit import checks, pool, prepare, report, response, yield_model
from pipeline.fit import published as pm
from pipeline.fit.lmm import LmmFit
from pipeline.fit.prepare import Skip
from pipeline.fit.products import GENERICS_RULE as SHARED_GENERICS_RULE
from pipeline.fit.products import generic_name, is_generic, published_name
from pipeline.fit.report import md_table
from pipeline.fit.theta import ThetaFit, fit_theta, mean_of_ratios

CROP = "corn"
SYSTEM = "corn-foliar"
ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "pipeline" / "legacy" / "params" / "corn.json"  # the legacy app's (pipeline.import_legacy)
# The legacy fit input 2019–2024 (gitignored reference, read-only); parity only, skipped when absent.
LEGACY_CSV = ROOT / "trial-data/data/corn-foliar/reference/corn_2019-2024_fit-input.csv"

AT_PLANTING = {"in-furrow", "2x2", "2x0"}
PLAIN_METHODS = {"", "foliar", "ground", "aerial", "chemigation"}
TIMING_GROUPS = {
    **{f"V{n}": "V10–V15" for n in range(10, 19)},
    "VT": "VT–R1",
    "VT/R1": "VT–R1",
    "R1": "VT–R1",
    "R2": "R2–R3",
    "R3": "R2–R3",
}
UNIDENTIFIED = {"Revysol": "C5"}  # products named in the data that are no registered product
GENERICS_RULE = (
    f"{SHARED_GENERICS_RULE}. In corn (2025 only): a generic alone is its own program, a generic "
    "tank-mixed with a fungicide (Lucento, Priaxor) or with another generic is a tank mix, its own program; "
    "a generic with an additive (Impact SIX, Monty's Liquid Carbon) stays out under the additive rule. "
    "Changed on 2026-12-18 after corn's last published fit (2026-12-17-0626648, every generic out), before "
    "the 2026 corn export was opened."
)
FL_OZ = {"fl oz/A": 1.0, "pt/A": 16.0, "qt/A": 32.0, "gal/A": 128.0, "L/ha": 33.814 / 2.47105}
RATE_TOL = 0.03
# D37 (2026-12-17): the log response ratio, adopted under D35's rules (`validate.py --compare-scales`):
# every fit row's `yield_benefit` is ln(treated / check), the proportional benefit kept as
# `benefit_proportion` (`prepare.on_scale`, after the negative-control screen); the parameter file's
# `form.scale`, served as the lognormal mean (`cpn_roi.roi`).
SCALE = "log"
RESPONSE = (
    "yield_benefit = ln(treated / check yield), the log response ratio (D37); benefit_proportion = "
    "(treated − check) / check beside it"
)
Z95 = checks.Z95
TRIAL_KINDS = ("tank mix", "additive", "mycotoxin")
# D16 step 2
MAIN_DISEASES = ("gray leaf spot", "northern corn leaf blight", "southern rust", "tar spot")
SOUTH = {"AL", "AR", "LA", "MS", "TN", "TX", "NC", "VA", "KY"}  # the southern states in the data
CLASS_CUTS = [1.0, 5.0, 20.0]  # pressure classes on non-treated severity (%), Q6 provisional
CLASS_LABELS = ["None or trace (under 1%)", "Low (1–5%)", "Moderate (5–20%)", "High (20% or more)"]
FINE_CUTS = [1.0, 5.0, 10.0, 20.0, 50.0]  # the exploratory classes (L30), for the monotone step


# ── annotation from the export ──


def rate_status(product: str, rate: str, unit: str, labels: pd.DataFrame) -> tuple[str, str]:
    """('on' | 'rounded' | 'off' | 'unknown' | 'unchecked', why) for one product's rate against its corn
    label range. 'rounded': within RATE_TOL of a bound, not inside it."""
    if product not in labels.index:
        return "unchecked", f"{product}: no corn label range"
    lab = labels.loc[product]
    try:
        r = float(rate)
    except (TypeError, ValueError):
        return "unknown", f"{product}: rate not recorded"
    lunit = lab["rate_unit"]
    try:
        lo, hi = float(lab["rate_min"]), float(lab["rate_max"])
    except (TypeError, ValueError):
        return "unchecked", f"{product}: label range not numeric"
    if unit == lunit:
        v = r
    elif unit in FL_OZ and lunit in FL_OZ:
        v = r * FL_OZ[unit] / FL_OZ[lunit]
    else:
        return "unchecked", f"{product}: {rate} {unit or '(no unit)'} vs label {lo:g}–{hi:g} {lunit}"
    if lo <= v <= hi:
        return "on", ""
    if lo * (1 - RATE_TOL) <= v <= hi * (1 + RATE_TOL):
        return "rounded", f"{product} {rate} {unit} (label {lo:g}–{hi:g} {lunit})"
    return "off", f"{product} {rate} {unit} (label {lo:g}–{hi:g} {lunit})"


ORDER = {"off": 4, "unknown": 3, "unchecked": 2, "rounded": 1, "on": 0}


def annotate(df: pd.DataFrame, export: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Adds what the classification needs from the export: `rate_status` (worst over the products:
    off > unknown > unchecked > rounded > on), `rate_note`, `product_types` (each product's type,
    ';'-joined: fungicide, adjuvant, experimental, other…), and `trial_kind` (the 2025 trials' kind from
    their legacy ID: tank mix, additive, mycotoxin; else blank)."""
    tr = export["treatments"].fillna("").astype(str)
    labels = export["label-rates"]
    labels = labels[labels["crop"] == "corn"].set_index("product")
    types = export["products"].set_index("product")["type"].to_dict()
    adjuvants = {p for p, t in types.items() if t == "adjuvant"}

    out = {}
    for (trial, trt), g in tr.groupby(["trial_id", "trt"], sort=False):
        g = g[g["product"] != "Nontreated"]
        statuses = [
            rate_status(p, r, u, labels)
            for p, r, u in zip(g["product"], g["rate"], g["rate_unit"], strict=True)
            if p not in adjuvants
        ]
        worst = max(statuses, key=lambda s: ORDER[s[0]], default=("on", ""))
        out[(trial, trt)] = {
            "rate_status": worst[0],
            "rate_note": "; ".join(s[1] for s in statuses if s[0] == worst[0] and s[1]),
        }
    ann = pd.DataFrame.from_dict(out, orient="index")
    ann.index = pd.MultiIndex.from_tuples(ann.index, names=["trial_id", "trt"])
    keys = pd.MultiIndex.from_frame(df[["trial_id", "trt"]].astype(str))
    a = ann.reindex(keys)

    legacy = export["trials"].set_index("trial_id")["legacy_id"].fillna("")
    kind = df["trial_id"].map(legacy).fillna("").map(trial_kind)
    ptypes = df["products"].map(
        lambda s: ";".join(
            sorted({types.get(p.strip(), "unknown") for a in str(s).split(" fb ") for p in a.split(" + ")})
        )
    )
    return df.assign(
        rate_status=a["rate_status"].fillna("on").to_numpy(),
        rate_note=a["rate_note"].fillna("").to_numpy(),
        trial_kind=kind.to_numpy(),
        adjuvants=";".join(sorted(adjuvants)),
        experimental=";".join(sorted(p for p, t in types.items() if t == "experimental")),
        additives=";".join(sorted(p for p, t in types.items() if t == "other")),
        product_types=ptypes.to_numpy(),
    )


def trial_kind(legacy_id: str) -> str:
    """'tank mix', 'additive', 'mycotoxin' from a 2025 trial's legacy ID ('2025_AR tank mix'), else ''."""
    s = legacy_id.lower()
    return next((k for k in TRIAL_KINDS if k in s), "")


def dominant_disease(export: dict[str, pd.DataFrame]) -> pd.Series:
    """Per trial, its main disease: the one with the highest mean rating on the non-treated plots (whole
    plot, foliar, 'total foliar' aside), as one of `MAIN_DISEASES` or 'other'. Trials without by-disease
    ratings (the means-only ones) are absent: 'unknown' downstream."""
    r = export["ratings"]
    r = r[
        (r["rating"] == "Foliar disease") & (r["measure"] == "whole_plot") & (r["disease"] != "total foliar")
    ]
    r = r.assign(value=pd.to_numeric(r["value"], errors="coerce"), plot=r["plot"].astype(str))
    tr = export["treatments"]
    checks_ = tr.loc[tr["product"] == "Nontreated", ["trial_id", "trt"]].drop_duplicates().astype(str)
    plots = export["plots"].astype({"plot": str, "trt": str}).merge(checks_, on=["trial_id", "trt"])
    r = r.merge(plots[["trial_id", "plot"]], on=["trial_id", "plot"])
    m = r.groupby(["trial_id", "disease"])["value"].mean().unstack()
    dom = m.idxmax(axis=1).dropna()
    return dom.map(lambda d: d if d in MAIN_DISEASES else "other")


# ── classification ──


def split_timing(timing: str) -> tuple[str, str]:
    """'planting [in-furrow]' → ('planting', 'in-furrow'); 'VT/R1' → ('VT/R1', '')."""
    m = re.fullmatch(r"\s*(.*?)\s*(?:\[(.*)\])?\s*", timing)
    return (m.group(1), m.group(2) or "") if m else (timing.strip(), "")


def applications(row: pd.Series) -> list[tuple[str, str, str]] | Skip:
    """Each application as (products, placement, timing group), or why the row is left out."""
    timings = str(row["timing"]).split(" fb ")
    products = str(row["products"]).split(" fb ")
    methods = str(row["methods"] if pd.notna(row.get("methods")) else "").split(" fb ")
    if len(products) != len(timings):
        return Skip("products and timings do not line up")
    if len(methods) > len(timings):
        return Skip("methods and timings do not line up")
    methods += [""] * (len(timings) - len(methods))
    out = []
    for p, t, m in zip(products, timings, methods, strict=True):
        stage, bracket = split_timing(t)
        method = (bracket or m).strip()
        if method in AT_PLANTING or stage == "planting":
            out.append((p.strip(), "at planting", "at planting"))
            continue
        if method not in PLAIN_METHODS:
            return Skip(f"application method not foliar or at planting ({method})")
        if stage in ("", "?"):
            return Skip("foliar timing not recorded")
        if stage not in TIMING_GROUPS:
            return Skip("foliar timing outside V10–R3 (V5, V6, R4)")
        out.append((p.strip(), "foliar", TIMING_GROUPS[stage]))
    return out


def _split(s: str) -> set[str]:
    return set(filter(None, str(s or "").split(";")))


def classify(row: pd.Series) -> str | Skip:
    """The published program a row belongs to, or why it is left out (module docstring; D14)."""
    if pd.isna(row["yield_treated"]) or pd.isna(row["yield_check"]):
        return Skip("no yield")
    if pd.isna(row["severity_treated"]) or pd.isna(row["severity_check"]):
        return Skip("no foliar severity in the trial (or for this treatment)")
    names = [p.strip() for a in str(row["products"]).split(" fb ") for p in a.split(" + ")]
    if any(p in _split(row.get("additives")) for p in names):
        return Skip("additive (Impact SIX, Monty's Liquid Carbon: 2025 additive trials, D14)")
    if any(is_generic(p) and generic_name(p) is None for p in names):
        return Skip("generic product without its active ingredients (GENERICS_RULE)")
    if any(p in _split(row.get("experimental")) or p in UNIDENTIFIED for p in names):
        return Skip("experimental or unidentified product (VJR90 C10, Revysol C5)")
    apps = applications(row)
    if isinstance(apps, Skip):
        return apps
    if row.get("rate_status") == "off":
        return Skip("rate outside the corn label range")
    adjuvants = _split(row.get("adjuvants"))
    parts = []
    for products, placement, _ in apps:
        named = " + ".join(
            published_name(p.strip()) for p in products.split(" + ") if p.strip() not in adjuvants
        )
        if not named:
            return Skip("adjuvant only")
        parts.append(f"{named} ({placement})")
    return " fb ".join(parts)


def timing_group(row: pd.Series) -> str:
    """The row's foliar timing for the covariate check: the group of its one foliar application, 'two
    foliar' for two, 'at planting' for none."""
    apps = applications(row)
    if isinstance(apps, Skip):
        return ""
    foliar = [g for _, pl, g in apps if pl == "foliar"]
    return "at planting" if not foliar else foliar[0] if len(foliar) == 1 else "two foliar"


NEGATIVE_REASON = (
    "negative-control screen: the trial's additive treatments differ from its check by more than 3 SE "
    "(prepare.NEGATIVE_RULE, DI38)"
)


def negative_controls(df: pd.DataFrame | None = None, export: dict | None = None) -> pd.DataFrame:
    """The negative-control screen (`prepare.NEGATIVE_RULE`, D21) over every ingested treatment."""
    df = ingest.load(CROP) if df is None else df
    export = ingest.read_export(SYSTEM)[0] if export is None else export
    types = dict(zip(export["products"]["product"], export["products"]["type"], strict=True))
    return prepare.negative_controls(df, types)


def load_rows() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(kept rows with `published` and `timing_group`, left-out counts by reason, every row annotated
    with its reason). Trials the negative-control screen flags are left out whole (D21, DI38)."""
    df = ingest.load(CROP)
    export, _ = ingest.read_export(SYSTEM)
    nc = negative_controls(df, export)
    flagged = set(nc.loc[nc["flagged"], "trial_id"])
    df = annotate(df, export)

    def classify_screened(row: pd.Series) -> str | Skip:
        return Skip(NEGATIVE_REASON) if row["trial_id"] in flagged else classify(row)

    kept, left = prepare.assign(df, classify_screened)
    kept = kept.assign(timing_group=kept.apply(timing_group, axis=1))
    out = df.apply(classify_screened, axis=1)
    every = df.assign(
        outcome=out.map(lambda o: f"left out: {o.reason}" if isinstance(o, Skip) else f"kept: {o}")
    )
    return kept, left, every


# ── the model's design ──


design_frame = yield_model.design_frame
make_design = yield_model.make_design
beta_row = yield_model.beta_row
program_coefs = yield_model.program_coefs
per_program_ols = yield_model.per_program_ols
within_trial_slopes = yield_model.within_trial_slopes
ols = yield_model.ols
_ci = yield_model.ci
_f = yield_model.fmt


def fit(
    rows: pd.DataFrame,
    cov: str = "unstructured",
    trial: bool = True,
    extra: dict | None = None,
    groups: dict | None = None,
    model: yield_model.Model = "meta",
    sampling=None,
    design: pd.DataFrame | None = None,
) -> LmmFit:
    """The yield model on `rows`: the linear form (`design_frame`) unless `design` is given, plus `extra`
    columns; program random intercept and slope; the design's groupings (`prepare.random_groups`, D22;
    `trial` False: none) and any other `groups`."""
    X = design_frame(rows) if design is None else design
    if extra is not None:
        X = X.assign(**extra)
    g = prepare.random_groups(rows) if trial else {}
    g.update(groups or {})
    return yield_model.fit(rows, X, ["intercept", "disease_diff"], g or None, cov, model, sampling)


def choose(
    rows: pd.DataFrame,
    model: yield_model.Model = "meta",
    notes: list[str] | None = None,
    design: pd.DataFrame | None = None,
):
    """(chosen fit, its G, unstructured fit, diagonal fit): unstructured G unless it is at the boundary or
    did not converge. `design`: the form's columns (default the linear form)."""
    un = fit(rows, "unstructured", model=model, design=design)
    diag = fit(rows, "diagonal", model=model, design=design)
    why = [w for w in yield_model.boundary(un) if w.startswith("program")]
    if why or not un.converged:
        if notes is not None:
            notes.append(
                f"Unstructured program covariance at the boundary ({'; '.join(why) or 'did not converge'}): "
                "published with a diagonal G (both reported)."
            )
        return diag, "diagonal", un, diag
    return un, "unstructured", un, diag


# ── timing ──

TIMING_LEVELS = ("V10–V15", "VT–R1", "R2–R3")


def timing_terms(rows: pd.DataFrame, slope: bool = False) -> dict[str, np.ndarray]:
    """Fixed-effect columns for the foliar timing (reference VT–R1): an intercept shift per group, and
    with `slope` a shift in the disease slope too."""
    out = {}
    for g, name in (("V10–V15", "t_V10_V15"), ("R2–R3", "t_R2_R3")):
        d = (rows["timing_group"] == g).to_numpy(float)
        out[name] = d
        if slope:
            out[name + ":disease_diff"] = d * rows["disease_diff"].to_numpy()
    return out


def paired_timing(rows: pd.DataFrame) -> pd.DataFrame:
    """Within trials: a program's yield benefit at V10–V15 or R2–R3 minus its benefit at VT–R1 in the same
    trial (row means per trial × program × timing group), per program and over all."""
    one = rows[rows["timing_group"].isin(TIMING_LEVELS)]
    m = one.groupby(["published", "trial_id", "timing_group"])["yield_benefit"].mean().unstack()
    out = []
    for other in ("V10–V15", "R2–R3"):
        if other not in m or "VT–R1" not in m:
            continue
        d = (m[other] - m["VT–R1"]).dropna()
        for p, g in [*list(d.groupby(level=0)), ("all programs", d)]:
            k = len(g)
            out.append(
                {
                    "program": p,
                    "vs VT–R1": other,
                    "trials": k,
                    "mean_diff": g.mean(),
                    "se": g.std(ddof=1) / np.sqrt(k) if k > 1 else np.nan,
                }
            )
    return pd.DataFrame(out)


# ── D16 step 2: weights, form, moderators, pressure classes ──


# ── θ by disease (D27): each row's θ from its trial unit's disease mix, from the efficacy fit (D26) ──

EFFICACY = ROOT / "pipeline" / "build" / CROP / "efficacy.json"
MIX = "severity"  # the θ key of the program's θ over the trials' disease mix: the API's default (unknown)
# θ is capped at 1 (D29): a fungicide does not add disease, so a program × disease estimate above 1 (more
# disease on treated plots than on the check, within its interval of 1) means no control: the disease term
# is 0 and the benefit the program's intercept. The efficacy table still reports the estimate as fitted.
THETA_MAX = 1.0


def theta_key(disease_id: str) -> str:
    return f"severity:{disease_id}"


def efficacy_json(path: Path = EFFICACY) -> dict:
    if not path.is_file():
        raise FileNotFoundError(
            f"{path}: run python -m pipeline.fit.corn --rows, then python -m pipeline.fit.efficacy (D27)"
        )
    return json.loads(path.read_text())


def fitted_diseases(ej: dict | None = None) -> dict[str, str]:
    """The efficacy fit's diseases, id → name, in its order."""
    ej = ej or efficacy_json()
    return {d["id"]: d["name"] for d in ej["diseases"]}


def disease_weights(rows: pd.DataFrame, ej: dict | None = None) -> pd.DataFrame:
    """Adds `w:<id>` per fitted disease and `w:other`: each named disease's share of its trial unit's non-treated
    named-disease severity (the ingest's table by disease); diseases not fitted go to `w:other`, and a row
    without ratings by disease (means-only trials, total foliar alone) is all `w:other` (D27 (1))."""
    names = fitted_diseases(ej)
    by_name = {v: k for k, v in names.items()}
    dz = ingest.load_diseases(CROP)
    dz = dz[dz["disease"] != "total foliar"]
    keys = ["trial_id", *ingest.UNIT[1:]]
    dz["unit"] = dz[keys].apply(_unit_text).agg("|".join, axis=1)
    chk = dz.groupby(["unit", "disease"])["severity_check"].first().unstack(fill_value=0.0).clip(lower=0)
    total = chk.sum(axis=1)
    cols = [f"w:{i}" for i in names] + ["w:other"]
    w = pd.DataFrame(0.0, index=chk.index, columns=cols)
    for name in chk.columns:
        w[f"w:{by_name[name]}" if name in by_name else "w:other"] += chk[name]
    w = w.div(total.where(total > 0), axis=0)
    out = rows.copy()
    unit = out[keys].apply(_unit_text).agg("|".join, axis=1)
    for c in cols:
        out[c] = unit.map(w[c]).to_numpy(float)
    none = ~np.isfinite(out[cols].to_numpy(float)).all(axis=1) | (out[cols].fillna(0).sum(axis=1) <= 0)
    out.loc[none, cols] = 0.0
    out.loc[none, "w:other"] = 1.0
    return out


def _unit_text(s: pd.Series) -> pd.Series:
    def one(v) -> str:
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return ""
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v)

    return s.map(one)


def efficacy_thetas(rows: pd.DataFrame, ej: dict | None = None) -> dict[str, ThetaFit]:
    """θ per program from the efficacy fit: `severity:<id>` per fitted disease (its partially pooled estimate,
    every program × disease) and `severity`, the program's θ over the rows' disease mix on the same scale,
    exp(Σ_d s_d log θ_p,d) with s_d the rows' mean share of each fitted disease (renormalised), its SE by the
    delta method with the efficacy fit's covariance between the program's estimates, sᵀ C s (until 2026-12-23
    they were taken as independent, which left the SE too small). `severity` is what a
    row without ratings by disease, and the API without a disease, uses (D27 (1), amended: on the efficacy
    fit's scale, not the pooled ratio of sums). Each estimate is capped at `THETA_MAX` before both (D29); its
    SE is the delta method's at the capped value."""
    ej = ej or efficacy_json()
    names = fitted_diseases(ej)
    cells = pd.DataFrame(ej["cells"])
    capped = cells[cells["log_theta"] > np.log(THETA_MAX)]
    cells = cells.assign(
        log_theta=np.minimum(cells["log_theta"], np.log(THETA_MAX)),
        theta=np.minimum(cells["theta"], THETA_MAX),
    )
    shares = {i: float(rows[f"w:{i}"].mean()) for i in names}
    tot = sum(shares.values())
    s = pd.Series({i: shares[i] / tot for i in names})
    lv = pd.Series(
        {p: float(s @ pd.DataFrame(c).loc[s.index, s.index] @ s) for p, c in ej["covariance"].items()}
    )
    out, lm = {}, 0.0
    for i in names:
        c = cells[cells["disease_id"] == i].set_index("program")
        table = pd.DataFrame(
            {"theta": c["theta"], "se": c["theta"] * c["log_se"], "rows": c["rows"], "trials": c["trials"]}
        )
        out[theta_key(i)] = ThetaFit(table, float("nan"), float("nan"), float("nan"), [])
        lm = lm + s[i] * c["log_theta"]
    mix = pd.DataFrame({"theta": np.exp(lm), "se": np.exp(lm) * np.sqrt(lv.reindex(lm.index))})
    note = "θ over the trials' disease mix: " + ", ".join(f"{names[i]} {shares[i] / tot:.3f}" for i in names)
    notes = [note] + [
        f"θ capped at {THETA_MAX:g} (D29): {r.program}, {r.disease} (estimated {r.theta:.3f}, 95% CI "
        f"{r.ci_lo:.2f}–{r.ci_hi:.2f})"
        for r in capped.itertuples()
    ]
    out = {MIX: ThetaFit(mix, float("nan"), float("nan"), float("nan"), notes), **out}
    return out


def mix_covariates(rows: pd.DataFrame, theta: dict[str, pd.Series]) -> pd.DataFrame:
    """The rows at the covariates the API evaluates (D21) with each row's θ from its disease mix (D27):
    θ_row = Σ_d w_d θ_p,d + w_other θ_p,mix, then θ_row · S and (1 − θ_row) · S / 100 as `api_covariates`.
    Rows without the weight columns (the API's frames) are the disease unknown: θ_p,mix."""
    out = rows.copy()
    for c in ("severity_treated", "disease_diff"):
        if f"{c}_obs" not in out and c in out:
            out[f"{c}_obs"] = out[c]
    mix = out["published"].map(theta[MIX]).to_numpy(float)
    if "w:other" in out:
        t = out["w:other"].to_numpy(float) * mix
        for k, v in theta.items():
            if k == MIX:
                continue
            col = f"w:{k.split(':', 1)[1]}"
            th = out["published"].map(v).to_numpy(float)
            t = t + out[col].to_numpy(float) * np.where(np.isfinite(th), th, mix)
    else:
        t = mix
    s = out["severity_check"].to_numpy(float)
    out["theta_row"] = t
    out["severity_treated"] = t * s
    out["disease_diff"] = (1.0 - t) * s / 100
    return out


def diseases_block(rows: pd.DataFrame, ej: dict | None = None) -> dict:
    """fit.json's `diseases` (D27): the fitted diseases, their shares in the rows, the efficacy fit it came
    from, and each program's trials of each disease."""
    ej = ej or efficacy_json()
    names = fitted_diseases(ej)
    cells = pd.DataFrame(ej["cells"])
    return {
        "rule": "D27: each row's θ from its trial unit's disease mix (efficacy fit, D26); one yield response for "
        "every disease (the disease-specific slope failed D17's rule: pipeline/fit/explore/corn_disease_mix.py)",
        "diseases": [{"id": i, "name": n, "share": float(rows[f"w:{i}"].mean())} for i, n in names.items()],
        "other_share": float(rows["w:other"].mean()),
        "rows_without_ratings_by_disease": int((rows["w:other"] == 1).sum()),
        "efficacy": {"fitted": ej["fitted"], "version": ej["version"], "rules": ej["rules"],
                     "sha256": hashlib.sha256(EFFICACY.read_bytes()).hexdigest() if EFFICACY.is_file() else None,
                     "thin_below": ej["rules"]["thin_below"]},
        "trials": {
            p: {r["disease_id"]: int(r["trials"]) for _, r in g.iterrows()} for p, g in cells.groupby("program")
        },
    }  # fmt: skip


def add_moderators(rows: pd.DataFrame, export: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Adds `disease` (the trial's main disease, `dominant_disease`; 'unknown' without by-disease ratings)
    and `region` (South: `SOUTH`; else North)."""
    dom = dominant_disease(export)
    inoc = export["trials"].set_index("trial_id")["inoculated"].astype(str).str.lower().eq("yes")
    return rows.assign(
        disease=rows["trial_id"].map(dom).fillna("unknown"),
        region=np.where(rows["state"].isin(SOUTH), "South", "North"),
        inoculated=rows["trial_id"].map(inoc).fillna(False).astype(float),
    )


# ── inoculation: a trial-design term, evaluated at natural infection (D21 fix 4b, review B I3) ──

INOCULATION_RULE = (
    "inoculated trials (the export's `inoculated` = Yes) as an adjustment term of the chosen form (D35's "
    "tiered rule, `response.TIERED_RULE['adjustment']`), fitted on the published structure (with the site "
    "slope): an intercept shift, or an intercept and disease-slope shift. A grower's field is naturally "
    "infected, so the term is served at 0 (natural infection), like alfalfa's unlabelled-interval term. "
    "Adopted when its estimate is clear (Wald p < 0.0455, |z| > 2 for one term), its materiality reported; "
    "the intercept variant unless the slope shift is clear on its own. The fit without the inoculated "
    "trials is reported as a sensitivity. First set on 2026-12-12 (D21) as a moderator test; made an "
    "adjustment by D35 on 2026-12-17; amended the same day by Q19 (the maintainer: the intercept term, no "
    "materiality bar), after seeing the result."
)
NUISANCE = {  # nuisance columns from the rows (the API evaluates them at 0)
    "inoculated": lambda r: r["inoculated"].to_numpy(float),
    "inoculated × disease_diff": lambda r: (r["inoculated"] * r["disease_diff"]).to_numpy(float),
}
INOCULATION_TESTS = {
    "inoculated (intercept)": ["inoculated"],
    "inoculated (intercept and slope)": ["inoculated", "inoculated × disease_diff"],
}


def slope_labels(rows: pd.DataFrame) -> dict[str, tuple[np.ndarray, str]]:
    """The published random slopes on `rows`, as `response.fit_form` takes them (`SLOPES`): every
    comparison in the report runs on the published structure."""
    labels = prepare.random_groups(rows, drop=False)
    return {pm.slope_name(g, c): (labels[g], c) for g, c in SLOPES}


def nuisance_columns(nuisance: list[str], rows: pd.DataFrame) -> dict[str, np.ndarray]:
    """The nuisance terms' columns on `rows`: each row's own, or 0 on the API's frames (natural infection)."""
    return {c: NUISANCE[c](rows) if "inoculated" in rows else np.zeros(len(rows)) for c in nuisance}


def inoculation(
    rows: pd.DataFrame, form: response.Form, context: response.Context | None = None
) -> tuple[pd.DataFrame, list[str]]:
    """`INOCULATION_RULE`: the tests on the chosen form (`response.moderators`, as adjustments, with
    `context` for materiality), and the nuisance columns adopted (none if none passes)."""
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    tests = {
        name: response.Test({c: NUISANCE[c](rows) for c in cols}, kind="adjustment", family="inoculated")
        for name, cols in INOCULATION_TESTS.items()
    }
    m, detail = response.moderators(rows, form, S, tests, context, slopes=slope_labels(rows))
    t = pd.DataFrame({
        "test": m["moderator"],
        "terms": [", ".join(INOCULATION_TESTS[k]) for k in m["moderator"]],
        **{k: m[k] for k in ("lr", "p", "d_aic", "d_aicc", "loto_gain", "loto_gain_se", "wald_p", "max_abs_z",
                             "median_dnet", "flip_share", "material", "field_sd")},
        "estimates": ["; ".join(f"{k} {v[0]:+.4f} (SE {v[1]:.4f})" for k, v in detail[n]["estimates"].items())
                      for n in m["moderator"]],
        "passes": m["passes"],
        "adopted": m["adopted"],
        "why": m["why"],
    })  # fmt: skip
    adopted = [] if not t["adopted"].any() else INOCULATION_TESTS[str(t.loc[t["adopted"], "test"].iloc[0])]
    return t, adopted


# ── the published model on given rows (D21: callable on any subset, for validation) ──


def spec(form: response.Form, nuisance: list[str] | tuple[str, ...] = (), scale: str = SCALE) -> pm.Spec:
    """Corn's frozen rules for `pm.fit`: θ per program and disease from the efficacy fit, capped at 1
    (`efficacy_thetas`, D27, D29), each row's covariates the API's at its disease mix (`mix_covariates`),
    `form` with the `nuisance` columns (evaluated at 0 by the API), program deviations on the form's random
    terms (diagonal G), the site and year slopes on the disease term (`SLOPES`, D30, D46), the pressure classes, the rows'
    response `scale` (`SCALE`)."""
    nuisance = list(nuisance)

    def design(r: pd.DataFrame) -> pd.DataFrame:
        X = form.columns(r)
        for c in nuisance:
            X[c] = NUISANCE[c](r) if c in r or "inoculated" in r else 0.0
        return X

    def frame(program: str, inputs: pd.DataFrame) -> pd.DataFrame:
        return yield_model.api_frame(program, inputs).assign(inoculated=0.0)

    terms = yield_model.form_block(form, "%", "")["terms"]
    zero = yield_model.form_block(form, "%", "")["fixed_at_zero"]
    names = set(terms)
    return pm.Spec(
        CROP, efficacy_thetas, mix_covariates, design,
        frame, list(form.random), terms, CLASS_CUTS, CLASS_LABELS, nuisance=nuisance, zero=zero, form=form,
        form_spec=response.form_spec(form), slopes=tuple((g, c) for g, c in SLOPES if c in names),
        scale=scale,
    )  # fmt: skip


# D30 (2026-12-14): a random slope on the disease term by site. The response per point of disease varies by
# location as much as its mean (the CR2 check, docs/plans/2-statistics-ideas.md; explore/corn_slopes.py):
# REML 36 better, leave-trial-out +18 ± 9, the slope's SE 1.5× the program-only model's, and the
# leave-one-year-out reliability (C3) passes with it. A new field's variance gains σ² · x² (the API's
# `Term.field_variance`).
# D46 (2026-12-23): and by year. The response per point of disease also differs between years, and the trials
# are a sample of years, as they are of sites: a random effect, never an input (a grower can't say what the
# next year will be). REML 9 better, the slope's SE 1.5× the site-only model's; predictions tie. A new field
# is a new site in a new year, so its variance gains the two slopes' sum.
SLOPES: tuple[tuple[str, str], ...] = (("site", "disease_diff"), ("year", "disease_diff"))


def fit_rows(scale: str = SCALE) -> pd.DataFrame:
    """The fit's rows: published programs (D14's minimum), the screen applied, moderators added, the
    response on `scale` (`prepare.on_scale`); the observed severities and disease difference as recorded
    (`pm.fit` replaces them)."""
    kept, _, _ = load_rows()
    kept = prepare.responses(kept)
    data = prepare.describe(kept, inputs=("severity_check", "yield_check", "disease_diff", "yield_benefit"))
    rows = kept[kept["published"].isin(list(data.index[data["publish"]]))].reset_index(drop=True)
    return prepare.on_scale(disease_weights(add_moderators(rows, ingest.read_export(SYSTEM)[0])), scale)


def published_model(
    rows: pd.DataFrame | None = None,
    form_spec: dict | None = None,
    nuisance: list[str] | None = None,
    gradients: bool = True,
    scale: str = SCALE,
) -> pm.Published:
    """The published model on `rows` (default every fit row, `fit_rows`, on `scale`), with the form and
    nuisance terms of fit.json (the rules as frozen by the last full run) unless given. `scale`: the
    response scale `rows` are on."""
    if form_spec is None or nuisance is None:
        fj = json.loads((ROOT / "pipeline" / "build" / CROP / "fit.json").read_text())
        form_spec = form_spec or fj["model"]["form"]["spec"]
        nuisance = fj["model"]["form"].get("nuisance", []) if nuisance is None else nuisance
    rows = fit_rows(scale) if rows is None else rows
    return pm.fit(spec(response.form_from_spec(form_spec), nuisance, scale), rows, gradients=gradients)


def moderator_tests(rows: pd.DataFrame) -> dict[str, response.Test]:
    """{name: Test} under the tiered rule (`response.TIERED_RULE`, D35): what a grower could tell the app
    (disease, region, timing: partially pooled; yield level: a fixed column), each at its level's arbiter,
    and what nobody could (trial type, data level, year: reported). Inoculation is an adjustment
    (`inoculation`)."""
    dd = "disease_diff"
    ly = np.log(prepare.unit_mean_yield(rows) / 200.0)
    rt = response.Test
    timing = rows["timing_group"].replace("", "other")

    def yield_level(slope: bool):
        def build(r: pd.DataFrame) -> dict[str, np.ndarray]:
            x = r["log_yield_level"].to_numpy(float)
            return {"log_yield": x} | ({"log_yield × dd": x * r[dd].to_numpy(float)} if slope else {})

        return rt(build(rows.assign(log_yield_level=ly)), build=build, family="yield level",
                  values={"log_yield_level": ly})  # fmt: skip

    return {
        "disease (intercept)": response.pooled(rows, "disease", family="disease"),
        "disease (intercept and slope)": response.pooled(rows, "disease", dd, family="disease"),
        "region (intercept)": response.pooled(rows, "region", level="region", family="region"),
        "region (intercept and slope)": response.pooled(rows, "region", dd, level="region", family="region"),
        "foliar timing (intercept)": response.pooled(
            rows.assign(timing_group=timing), "timing_group", family="timing"
        ),
        "foliar timing (intercept and slope)": response.pooled(
            rows.assign(timing_group=timing), "timing_group", dd, family="timing"
        ),
        "yield level (log of the unit's mean yield / 200 bu/A)": yield_level(False),
        "yield level, intercept and slope": yield_level(True),
        "trial type (intercept)": rt(
            response.indicators(rows["trial_type"].fillna("means-only"), "uniform", "type: "),
            kind="reported",
            askable=False,
        ),
        "data level (intercept)": rt(
            response.indicators(rows["data_level"], "plots", "level: "), kind="reported", askable=False
        ),
        "year (intercept, reported only)": rt(
            response.indicators(rows["year"].astype(int).astype(str), "2019", "year: "),
            kind="reported",
            askable=False,
        ),
    }


# Constant grids, stated before the fits (2026-12-12, the admissibility rule): a value is used only if the
# fitted curves pass the realism check (`checks.REALISM_RULE`).
SATURATIONS = (0.1, 0.2, 0.3, 0.5, 1.0, 2.0)  # disease difference (proportion) where tanh levels off
LEVEL_KS = (1.0, 2.5, 5.0, 10.0, 20.0, 40.0)  # non-treated severity (%) of a smooth severity level's bend
DAMAGE_KS = (2.5, 5.0, 10.0, 20.0, 50.0, 100.0)  # severity (%) of the log damage scale's bend
LEVEL_KNOTS = (
    2.5,
)  # the capped severity level published until 2026-12-12: kept as an inadmissible reference
RANGES = {"severity": (0.0, 50.0)}  # the published input range (params/corn.json)
# The other inputs' values in the fit's realism sweeps (`response.realism_spec`, `checks.realism`'s
# "defaults" context). Only severity enters corn's benefit, and it is the swept input, so these values do
# not change the checks. Not the published defaults: `pipeline.publish` sets those (the severity is the
# default pressure class's median, `publish.DEFAULT_CLASS`).
DEFAULTS = {"severity": 2.7, "yield": 180.0, "price": 5.0, "application_cost": 10.0}


# The maintainer's choice (2026-12-13, Q14, docs/questions.md): with the design's random effects
# (D22) no smooth form passes the realism check and the rule falls back to the linear form (17 programs above
# 0 at zero disease at the time); the log damage form published since D21 failed it on Miravis Neo alone
# (z 3.3 against 3.01). Kept. Since D28 zero at zero is a diagnostic at publishing, not a gate; which
# programs fail it in the current fit is in fit.json (`model.form.comparison`) and report.md.
FORM_CHOICE = (
    "disease_diff on a log damage scale, k = 10 (the maintainer's choice, Q14)",
    "The form published since D21; with the D22 random effects it fails zero-at-zero on a few programs "
    "(Miravis Neo alone when chosen, z 3.3 against the family-wise 3.01), which the maintainer judged "
    "tolerable (Q14); zero at zero is a diagnostic at publishing since D28.",
)

CHOSEN_FORM = response.averted_form(10.0)  # `FORM_CHOICE`'s


def chosen_name(forms: dict[str, tuple[response.Form, int]]) -> str:
    """The maintainer's form (`FORM_CHOICE`) under the name the comparison has for the same form, if it has it:
    one form, fitted and listed once, so the report says when the rule picks it too."""
    spec_ = response.form_spec(CHOSEN_FORM)
    return next((k for k, (f, _) in forms.items() if response.form_spec(f) == spec_), FORM_CHOICE[0])


def study_context(
    rows: pd.DataFrame, theta: pd.Series, nuisance: list[str] | tuple[str, ...] = ()
) -> response.Context:
    """How the tests' materiality evaluates corn (`response.Context`): the API with the `nuisance` terms, the
    pressure classes, the default inputs, the published economics on the rows' scale."""
    api = replace(yield_model.api(theta), extra=lambda r: nuisance_columns(list(nuisance), r))
    econ = replace(response.published_econ(CROP), scale=SCALE)
    return response.Context(
        api, ("trial_id",), tuple(CLASS_CUTS), tuple(CLASS_LABELS), dict(DEFAULTS), "severity", econ
    )


def study(rows: pd.DataFrame, theta: pd.Series, nuisance: list[str] | tuple[str, ...] = ()) -> response.Study:
    """Weights, the response form, its realism and calibration, moderators and pressure classes (D16 step 2,
    revisited twice on 2026-12-12; `response.study`, `response.RULE`), every fit on the published structure:
    the random slopes (`SLOPES`, D30, D46) and the `nuisance` terms (inoculation, Q19). Until 2026-12-23 they ran
    without both, so a comparison could rest on variation the published model already carries."""
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    kw = {"slopes": slope_labels(rows), "extra": nuisance_columns(list(nuisance), rows)}
    api = study_context(rows, theta, nuisance).api
    spec = response.realism_spec(rows, theta, RANGES, DEFAULTS)
    cl = response.pressure_classes(rows, CLASS_CUTS, CLASS_LABELS)
    reps = dict(zip(cl.labels, cl.representative, strict=True))
    notes = []
    _, fine, merged = response.monotone_step(rows, FINE_CUTS, S, **kw)
    _, cls, merged2 = response.monotone_step(rows, CLASS_CUTS, S, **kw)
    notes += [f"monotone step from {FINE_CUTS}: {n}" for n in merged]
    notes += [f"monotone step from {CLASS_CUTS}: {n}" for n in merged2]
    pos = rows.loc[rows["disease_diff"] > 0, "disease_diff"]
    knots = np.round(np.quantile(pos, [0.5, 0.75, 0.9, 0.95, 0.99]), 3)
    prof = response.profile_knot(rows, knots, S, **kw)
    knot = float(prof.loc[prof["ml"].idxmin(), "knot"])
    notes.append(
        "hinge knot (inadmissible, a reference) by ML profile over "
        + ", ".join(f"{k:g} ({m:.1f})" for k, m in zip(prof["knot"], prof["ml"], strict=True))
        + f": {knot:g}" + (" (the largest tried: no levelling off)" if knot == knots.max() else "")
    )  # fmt: skip
    smooth, snotes = response.smooth_forms(
        rows, S, spec, api, reps, SATURATIONS, LEVEL_KS, DAMAGE_KS, "%", **kw
    )
    notes += snotes
    forms = {
        "linear in disease_diff": (response.linear_form(), 0),
        "through the origin": (response.origin_form(), 0),
        **smooth,
        f"hinge: levels off at disease_diff {knot:g}": (response.hinge_form(knot), 1),
        f"step at {', '.join(f'{c:g}' for c in cls)}% (monotone)": (response.step_form(cls), 0),
        f"step at {', '.join(f'{c:g}' for c in fine)}% (monotone, from {len(FINE_CUTS)} cuts)": (
            response.step_form(fine), 0),
        f"step at {', '.join(f'{c:g}' for c in cls)}% + disease_diff": (
            response.step_form(cls, plus="disease_diff"), 0),
        "severity level capped at 2.5% + disease_diff saturating at 0.5 (published until 2026-12-12)": (
            response.level_form(2.5, saturation=0.5), 2),
    }  # fmt: skip
    name = chosen_name(forms)
    forms.setdefault(name, (CHOSEN_FORM, 1))
    st = response.study(
        rows, forms, "linear in disease_diff", moderator_tests(rows), CLASS_CUTS, CLASS_LABELS, api,
        fine_cuts=FINE_CUTS, spec=spec, choice=(name, FORM_CHOICE[1]), econ=response.published_econ(CROP), scale=SCALE, **kw,
    )  # fmt: skip
    trial_sev = rows.groupby("trial_id")["severity_check"].transform("mean")
    st.leverage = response.leverage(
        rows, st.forms_by_name[st.chosen], st.form_fits[st.chosen],
        {"trials over 50%": (trial_sev > 50).to_numpy(), "trials over 20%": (trial_sev > 20).to_numpy()},
        {f"{s:g}%": s for s in (1, 2.7, 10.7, 41.5, 50)}, **kw,
    )  # fmt: skip
    st.notes = notes + st.notes
    return st


# ── parity helpers ──

LEGACY_APP = {  # the legacy parameters' name → published name here
    "Adastrio": "Adastrio (foliar)",
    "Aproach Prima": "Aproach Prima (foliar)",
    "Delaro": "Delaro (foliar)",
    "Delaro Complete": "Delaro Complete (foliar)",
    "Headline AMP": "Headline AMP (foliar)",
    "Lucento": "Lucento (foliar)",
    "Miravis Neo": "Miravis Neo (foliar)",
    "Proline": "Proline (foliar)",
    "Quadris": "Quadris (foliar)",
    "Quilt Xcel": "Quilt Xcel (foliar)",
    "Revytek": "Revytek (foliar)",
    "Tilt": "Tilt (foliar)",
    "Topguard EQ": "Topguard EQ (foliar)",
    "Trivapro": "Trivapro (foliar)",
    "Veltyma": "Veltyma (foliar)",
    "Xyway LFR": "Xyway LFR (at planting)",
    "Xyway LFR + Topguard EQ": "Xyway LFR (at planting) fb Topguard EQ (foliar)",
}
LEGACY_FILE_NAMES = {  # the legacy fit input's fungicide_standardized → the legacy parameters' name
    "Headline_AMP": "Headline AMP",
    "Delaro_Complete": "Delaro Complete",
    "MiravisNeo": "Miravis Neo",
    "XywayLFR": "Xyway LFR",
    "QuiltXcel": "Quilt Xcel",
    "XywayLFR_TopguardEQ": "Xyway LFR + Topguard EQ",
    "Topguard_EQ": "Topguard EQ",
    "Aproach_Prima": "Aproach Prima",
    "AproachPrima": "Aproach Prima",
}


def legacy_file_ols(path: Path = LEGACY_CSV) -> pd.DataFrame | None:
    """Per-program OLS on the legacy fit input 2019–2024 (the 2025 rows are parquet files, not read here),
    as the legacy script fitted it (None without the file)."""
    if not path.is_file():
        return None
    d = pd.read_csv(path, na_values=["MISSING_VALUE"])
    d = d.assign(
        program=d["fungicide_standardized"].map(lambda s: LEGACY_FILE_NAMES.get(s, s)),
        yield_benefit=d["treatment_imperial_yield"] / d["control_imperial_yield"] - 1,
        disease_diff=(d["control_disease_severity"] - d["treatment_disease_severity"]) / 100,
    ).dropna(subset=["yield_benefit", "disease_diff"])
    d = d[d["program"].isin(LEGACY_APP)]
    out = per_program_ols(d, by="program")
    out["trials"] = d.groupby("program")["trial"].nunique()
    return out


def legacy_grouping(products: str) -> str:
    """A row's legacy program: its products, whatever the placement, timing or rate."""
    return {"Xyway LFR fb Topguard EQ": "Xyway LFR + Topguard EQ"}.get(products, products)


# ── economics at the app's defaults (L26) ──


def economics(
    f: LmmFit, theta: pd.Series, params: dict, severities=(0, 1, 5, 10, 20, 50), form=None, scale=SCALE
) -> pd.DataFrame:
    """Net benefit ($/acre) at the app's default yield, price and application cost, with each legacy
    program's default product cost and sprayer passes (roi.py: revenue · expected benefit − (cost + passes
    · application cost), `yield_model.priced` on the fit's response `scale`); the chance to break even with
    field_sd (D8) and with coefficient uncertainty only. Programs without a legacy cost are left out."""
    inp = params["inputs"]
    revenue = inp["yield"]["default"] * inp["price"]["default"]
    app_cost = inp["application_cost"]["default"]
    legacy = {p["name"]: p for p in params["programs"]}
    design = make_design(theta, form, f.fixed)

    out = []
    for lname, mine in LEGACY_APP.items():
        if mine not in f.programs:
            continue
        lp = legacy[lname]
        cost = lp["default_cost"] + lp["applications"] * app_cost
        for s in severities:
            X = design(mine, {"severity": s})
            m, se = f.predict(mine, X)
            mean, se = float(m[0]), float(se[0])
            fsd = float(f.field_sd_x(s, X)[0]) if hasattr(f, "field_sd_x") else f.field_sd  # slopes included
            e = yield_model.priced(mean, se, fsd, cost, revenue, scale)
            out.append(
                {
                    "program": mine,
                    "severity": s,
                    "total_cost": cost,
                    "benefit_bu": inp["yield"]["default"] * e["expected"],
                    "net": e["net"],
                    "net_lo95": e["net_lo95"],
                    "net_hi95": e["net_hi95"],
                    "p_breakeven_field": e["p_breakeven"],
                    "p_breakeven_mean": e["p_breakeven_mean"],
                }
            )
    return pd.DataFrame(out)


def legacy_economics(params: dict, severities=(0, 1, 5, 10, 20, 50)) -> pd.DataFrame:
    inp = params["inputs"]
    revenue = inp["yield"]["default"] * inp["price"]["default"]
    app_cost = inp["application_cost"]["default"]
    out = []
    for lp in params["programs"]:
        cost = lp["default_cost"] + lp["applications"] * app_cost
        for s in severities:
            b = lp["b0"] + lp["b1"] * (1 - lp["theta"]) * s / 100
            out.append({"program": LEGACY_APP[lp["name"]], "severity": s, "legacy_net": revenue * b - cost})
    return pd.DataFrame(out)


def subset_benefits(rows: pd.DataFrame, form: response.Form, nuisance: list[str]) -> pd.Series:
    """The published model refitted on some of the rows: each class's expected benefit, median over programs."""
    pub = pm.fit(spec(form, nuisance, SCALE), rows.reset_index(drop=True), gradients=False)
    preds = pm.class_predictions(pub)
    return pm.class_expected(preds, SCALE).groupby(preds["class"], sort=False).median()


# ── the fit ──


def _ci(est: float, se: float, d: int = 3) -> str:
    return f"{est:.{d}f} [{est - Z95 * se:.{d}f}, {est + Z95 * se:.{d}f}]"


def _f(x, d: int = 3) -> str:
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def program_table(f: LmmFit, th: ThetaFit, mor: pd.DataFrame, data: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for p in f.programs:
        b, c = f.coefficients.loc[p], f.coefficient_cov[p]
        se0, se1 = np.sqrt(c.loc["intercept", "intercept"]), np.sqrt(c.loc["disease_diff", "disease_diff"])
        t = th.table.loc[p]
        rows.append(
            {
                "program": p,
                "rows": int(data.loc[p, "rows"]),
                "trials": int(data.loc[p, "trials"]),
                "years": f"{int(data.loc[p, 'first_year'])}–{int(data.loc[p, 'last_year'])} "
                f"({int(data.loc[p, 'years'])})",
                "thin": bool(data.loc[p, "thin"]),
                "b0 [95%]": _ci(b["intercept"], se0),
                "b1 [95%]": _ci(b["disease_diff"], se1),
                "corr(b0,b1)": c.loc["intercept", "disease_diff"] / (se0 * se1),
                "theta [95%]": (
                    f"{t['theta']:.3f} [{np.exp(t['log_theta'] - Z95 * t['log_se']):.3f}, "
                    f"{np.exp(t['log_theta'] + Z95 * t['log_se']):.3f}]"
                ),
                "theta_raw": t["theta_raw"],
                "theta_mor": mor.loc[p, "theta_mor"] if p in mor.index else np.nan,
            }
        )
    return pd.DataFrame(rows)


def benefit_at(f: LmmFit, theta: pd.Series, severities=(1, 5, 20), form=None) -> pd.DataFrame:
    design = make_design(theta, form, f.fixed)
    out = []
    for p in f.programs:
        r = {"program": p}
        for s in severities:
            m, se = f.predict(p, design(p, {"severity": s}))
            r[f"{s}%"] = _ci(m[0], se[0])
        b0 = f.coefficients.loc[p, "intercept"]
        for s in (1, 5):
            m, _ = f.predict(p, design(p, {"severity": s}))
            r[f"intercept share at {s}%"] = b0 / m[0] if m[0] > 0 else np.nan
        out.append(r)
    return pd.DataFrame(out)


def theta_by_severity(rows: pd.DataFrame, cut: float = 10.0) -> pd.DataFrame:
    """Σ treated / Σ check per program in rows with check severity ≤ `cut` and above it: where the ratio
    of sums and the mean of ratios part, this shows which rows carry the ratio of sums."""
    r = rows[rows["severity_check"] > 0]
    if "severity_treated_obs" in r:  # rows at the API's covariates carry the observed ones as *_obs
        r = r.assign(severity_treated=r["severity_treated_obs"])
    out = {}
    for p, g in r.groupby("published"):
        lo, hi = g[g["severity_check"] <= cut], g[g["severity_check"] > cut]
        out[p] = {
            f"rows ≤{cut:g}%": len(lo),
            f"theta ≤{cut:g}%": lo["severity_treated"].sum() / lo["severity_check"].sum()
            if len(lo)
            else np.nan,
            f"rows >{cut:g}%": len(hi),
            f"theta >{cut:g}%": hi["severity_treated"].sum() / hi["severity_check"].sum()
            if len(hi)
            else np.nan,
            "share of Σ check from >cut": hi["severity_check"].sum() / g["severity_check"].sum(),
        }
    return pd.DataFrame(out).T


def severity_bins(rows: pd.DataFrame, edges=(0, 1, 5, 10, 20, 50, 101)) -> pd.DataFrame:
    """Trials grouped by their check severity: mean yield benefit and disease difference (trial means
    averaged, so each trial counts once). The between-trial shape of the response."""
    t = rows.groupby("trial_id").agg(
        check=("severity_check", "mean"), benefit=("yield_benefit", "mean"), dd=("disease_diff", "mean")
    )
    t["bin"] = pd.cut(t["check"], list(edges), right=False)
    out = t.groupby("bin", observed=True).agg(
        trials=("benefit", "size"),
        mean_check_severity=("check", "mean"),
        mean_disease_diff=("dd", "mean"),
        mean_benefit=("benefit", "mean"),
        se_benefit=("benefit", lambda s: s.std(ddof=1) / np.sqrt(len(s)) if len(s) > 1 else np.nan),
    )
    out.index = out.index.astype(str)
    return out.reset_index(names="check severity (%)")


def wald(f: LmmFit, terms: list[str]) -> pd.DataFrame:
    se = np.sqrt(np.diag(f.cov_beta.to_numpy()))
    out = []
    for t in terms:
        i = f.fixed.index(t)
        out.append({"term": t, "estimate": f.beta[t], "se": se[i], "z": f.beta[t] / se[i]})
    return pd.DataFrame(out)


def write_rows() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str], pd.DataFrame]:
    """The fit's rows → `build/corn/fit_rows.csv` (`in_fit`: of a published program). They don't depend on θ, so
    they are written before anything asks for it: the efficacy fit reads them, and this fit reads its θ."""
    kept, left, every = load_rows()
    kept = prepare.responses(kept)
    data = prepare.describe(kept, inputs=("severity_check", "yield_check", "disease_diff", "yield_benefit"))
    published = list(data.index[data["publish"]])
    out = ingest.BUILD / CROP
    kept.assign(in_fit=kept["published"].isin(published)).to_csv(out / "fit_rows.csv", index=False)
    return kept, left, data, published, every


def run() -> Path:
    notes: list[str] = []
    kept, left, data, published, every = write_rows()
    # the response on the crop's scale (D37), the proportional benefit kept as `benefit_proportion`
    rows = prepare.on_scale(kept[kept["published"].isin(published)].reset_index(drop=True), SCALE)
    members = {p: sorted(g["program"].unique()) for p, g in kept.groupby("published")}
    params = json.loads(PARAMS.read_text())

    th = fit_theta(rows, program="published")
    mor = mean_of_ratios(rows, program="published")
    theta = th.table["theta"]
    nc = negative_controls()

    # D21 fix 1: every row at the covariate the API evaluates, (1 − θ) · S (observed kept as *_obs); D27: each
    # row's θ from its disease mix, from the efficacy fit; `theta` from here on is the program's θ over the
    # trials' mix (the API's default, disease unknown). The pooled ratio of sums `th` stays for the report.
    rows = disease_weights(add_moderators(rows, ingest.read_export(SYSTEM)[0]))
    eff = efficacy_thetas(rows)
    theta = eff[MIX].table["theta"]
    rows = mix_covariates(rows, {k: v.table["theta"] for k, v in eff.items()})
    diseases = diseases_block(rows)

    # the inoculation adjustment on the maintainer's form (`FORM_CHOICE`), then D16 step 2 (revisited) on the
    # published structure with it: weights, the response form with its calibration, moderators, classes
    inoc, nuisance = inoculation(rows, CHOSEN_FORM, study_context(rows, theta))
    st = study(rows, theta, nuisance)
    form = st.forms_by_name[st.chosen]
    form_d = yield_model.form_block(form, "% leaf area (non-treated)", response.RULE, SCALE)
    form_d["nuisance"] = nuisance

    # the published model (D21, `pm.fit`): the chosen form (+ any nuisance term at 0), diagonal G,
    # heterogeneity a function of severity, θ's uncertainty carried; the unstructured and diagonal fits of
    # the form, the linear form and D14's unweighted fit beside it
    pub = pm.fit(spec(form, nuisance, SCALE), rows)
    main, cov = pub.fit, "diagonal"
    # review C, R5: the fixed part under nested random structures, and the lowest class by year
    structures = pm.random_structures(pub)
    low_by_year, low_summary = pm.lowest_class_by_year(pub)
    _, _, fit_un, fit_diag = choose(rows, "meta", None, design=form.columns(rows))
    if yield_model.boundary(main):
        notes.append(f"Published fit at a boundary: {'; '.join(yield_model.boundary(main))}.")
    linear = fit(rows, cov)
    d14, cov14, d14_un, d14_diag = choose(rows, "lmm")
    design = make_design(theta, form, main.fixed)
    api_cal = response.Api(yield_model.api_rows(theta), extra=lambda r: {c: NUISANCE[c](r) for c in nuisance})
    cal = response.calibration(
        main,
        rows,
        api_cal.design(form, rows),
        CLASS_CUTS,
        CLASS_LABELS,
        fine_cuts=FINE_CUTS,
        floor=response.crop_calibration_floor(CROP),
        scale=SCALE,
    )
    inp = params["inputs"]
    revenue = inp["yield"]["default"] * inp["price"]["default"]
    legacy_p = {p["name"]: p for p in params["programs"]}
    costs = {
        mine: legacy_p[ln]["default_cost"] + legacy_p[ln]["applications"] * inp["application_cost"]["default"]
        for ln, mine in LEGACY_APP.items()
        if mine in main.programs
    }
    preds_full = pm.class_predictions(pub)
    class_econ = pm.class_economics(preds_full, costs, revenue, SCALE)
    preds = preds_full.drop(columns=["node_benefit", "node_sd"])
    diag = pm.diagnostics(pub, costs, revenue)
    # INOCULATION_RULE: the published model (its adjustment served at natural infection, if adopted) beside
    # the fit without the inoculated trials, as a sensitivity (no inoculation columns there: they would be 0)
    # and without the trials no disease was found in, among them those never rated, whose severity is 0 by
    # trial-data's DI50 (a blank rating means not found)
    natural = rows["inoculated"] == 0
    found = rows["severity_source"] != ingest.NO_DISEASE
    pn, pf = pool.each(lambda a: subset_benefits(rows[a[0]], form, a[1]), [(natural, []), (found, nuisance)])
    pa = pm.class_expected(preds_full, SCALE).groupby(preds_full["class"], sort=False).median()
    found_sens = pd.DataFrame(
        {
            "class": pa.index,
            "median expected benefit, published": pa.to_numpy(),
            "median expected benefit, trials with a disease found": pf.reindex(pa.index).to_numpy(),
        }
    )
    inoc_sens = pd.DataFrame(
        {
            "class": pa.index,
            "median expected benefit, published (all trials"
            + (", served at natural infection)" if nuisance else ")"): pa.to_numpy(),
            "median expected benefit, naturally infected trials only": pn.reindex(pa.index).to_numpy(),
        }
    )  # fmt: skip
    plaus = response.plausibility(cal, class_econ, inp["yield"]["default"], revenue)
    econ_inputs = {
        "yield": inp["yield"]["default"], "price": inp["price"]["default"],
        "application_cost": inp["application_cost"]["default"],
        "costs": "the legacy default product cost + passes × application cost (programs without one left out)",
    }  # fmt: skip
    ranges = response.observed_ranges(rows, {"severity": "severity_check", "yield": "yield_check"})
    reps = dict(zip(st.classes.labels, st.classes.representative, strict=True))
    real = st.spec.check(main, form, yield_model.api(theta), reps)
    study_model, study_top = report.study_blocks(st, form_d, preds, class_econ, econ_inputs, cal, plaus, real)

    # timing (foliar programs with one foliar application, D14)
    one = rows[rows["timing_group"].isin(TIMING_LEVELS)].reset_index(drop=True)
    fit_one = fit(one, cov)
    fit_t = fit(one, cov, extra=timing_terms(one))
    fit_ts = fit(one, cov, extra=timing_terms(one, slope=True))
    timing = {
        "rows_by_group": rows["timing_group"].value_counts(),
        "fixed_shift": wald(fit_t, list(timing_terms(one))),
        "fixed_shift_and_slope": wald(fit_ts, list(timing_terms(one, slope=True))),
        "b1_without_with": {
            "without": fit_one.beta["disease_diff"],
            "with shifts": fit_t.beta["disease_diff"],
            "with shifts and slopes (VT–R1)": fit_ts.beta["disease_diff"],
        },
        "paired": paired_timing(rows),
        "by_program": rows[rows["timing_group"].isin(TIMING_LEVELS)]
        .groupby(["published", "timing_group"])
        .agg(rows=("trial_id", "size"), trials=("trial_id", "nunique"), mean_benefit=("yield_benefit", "mean"),
             mean_disease_diff=("disease_diff", "mean"))
        .reset_index(),
    }  # fmt: skip

    # within vs between trials (Mundlak), severity subsets, per-trial slopes
    rows_m = rows.assign(trial_mean_dd=rows.groupby("trial_id")["disease_diff"].transform("mean"))
    fit_m = fit(rows_m, cov, extra={"trial_mean_dd": rows_m["trial_mean_dd"].to_numpy()})
    mse = np.sqrt(np.diag(fit_m.cov_beta.to_numpy()))
    cvec = np.array([0, 1, 1])
    mundlak = {
        "within_slope": fit_m.beta["disease_diff"],
        "within_se": mse[1],
        "between_slope": fit_m.beta["disease_diff"] + fit_m.beta["trial_mean_dd"],
        "between_se": float(np.sqrt(cvec @ fit_m.cov_beta.to_numpy() @ cvec)),
        "difference": fit_m.beta["trial_mean_dd"],
        "difference_se": mse[2],
    }
    trial_sev = rows.groupby("trial_id")["severity_check"].mean()
    p90 = float(trial_sev.quantile(0.9))
    fit_nohigh = fit(rows[rows["trial_id"].map(trial_sev) <= p90].reset_index(drop=True), cov)
    fit_le50 = fit(rows[rows["trial_id"].map(trial_sev) <= 50].reset_index(drop=True), cov)
    fit_diseased = fit(rows[rows["trial_id"].map(trial_sev) > 5].reset_index(drop=True), cov)
    fit_le20 = fit(rows[rows["trial_id"].map(trial_sev) <= 20].reset_index(drop=True), cov)
    fit_low = fit(rows[rows["trial_id"].map(trial_sev) < 1].reset_index(drop=True), cov)
    fit_sq = fit(rows, cov, extra={"disease_diff_sq": rows["disease_diff"].to_numpy() ** 2})
    bins = severity_bins(rows)
    slopes = within_trial_slopes(rows)
    trial_tbl = (
        rows.groupby("trial_id")
        .agg(year=("year", "first"), data_level=("data_level", "first"), check_severity=("severity_check", "mean"),
             rows=("trt", "size"), mean_disease_diff=("disease_diff", "mean"), mean_benefit=("yield_benefit", "mean"))
        .assign(trial_effect=lambda d: main.group_effects["trial"].reindex(d.index).to_numpy(),
                within_slope=lambda d: slopes.reindex(d.index).to_numpy())
        .sort_values("check_severity")
        .reset_index()
    )  # fmt: skip

    # checks
    defaults = {"severity": float(params["inputs"]["severity"]["default"])}
    sev_max = float(rows["severity_check"].max())
    grid = {"severity": np.unique(np.round(np.r_[np.linspace(0, sev_max, 19), 1, 5, 50], 2))}
    sw = checks.sweep(main, design, grid, defaults)
    sg = checks.signs(main, {"disease_diff": 1})
    flagged = sg[sg["against_common"] | sg["against_expected"]]
    lo = checks.losses(sw)
    rk = checks.ranks(sw)
    sw50 = sw[sw["value"] <= 50]
    rk50 = checks.ranks(sw50, min_change=2)
    econ = economics(main, theta, params, form=form)
    econ = econ.merge(legacy_economics(params), on=["program", "severity"], how="left")
    e14 = economics(d14, theta, params)[["program", "severity", "net", "p_breakeven_field"]]
    econ = econ.merge(
        e14.rename(columns={"net": "net_d14", "p_breakeven_field": "p_breakeven_field_d14"}),
        on=["program", "severity"],
        how="left",
    )
    pays = (
        econ.groupby("program")
        .agg(pays_at=("net", lambda s: int((s > 0).sum())), of=("net", "size"),
             best_net=("net", "max"), worst_net=("net", "min"),
             legacy_pays_at=("legacy_net", lambda s: int((s > 0).sum())))
        .reset_index()
    )  # fmt: skip

    # sensitivity
    fit_ivw = fit(rows, cov14, model="lmm_ivw")
    fit_pooled = fit(rows, cov, sampling=prepare.benefit_sampling_cov(rows, pooled=True))
    plots = rows[rows["data_level"] == "plots"].reset_index(drop=True)
    fit_plots = fit(plots, cov)
    fit_notrial = fit(rows, cov, trial=False)
    early = rows[rows["year"] <= 2024].reset_index(drop=True)
    fit_early = fit(early, cov)
    fit_tp = fit(rows, cov, groups={"trial_program": rows["trial_id"] + "|" + rows["published"]})
    std = rows[~rows["trial_kind"].isin(["tank mix", "additive"])].reset_index(drop=True)
    fit_std = fit(std, cov)
    alt = {
        f"main (D16 meta-analytic, {cov} G)": main,
        "unstructured G": fit_un,
        "diagonal G": fit_diag,
        f"D14: rows unweighted, {cov14} G": d14,
        "D14 with inverse-variance weights": fit_ivw,
        "sampling variance from the pooled CV": fit_pooled,
        "plots only (no means-only trials)": fit_plots,
        "no trial intercept": fit_notrial,
        "2019–2024 only": fit_early,
        "+ trial × program intercept": fit_tp,
        "without the 2025 tank-mix and additive trials": fit_std,
        f"trials with check severity ≤ p90 ({p90:.1f}%)": fit_nohigh,
        "trials with check severity ≤ 50%": fit_le50,
        "trials with check severity ≤ 20%": fit_le20,
        "trials with check severity > 5%": fit_diseased,
        "trials with check severity < 1% only": fit_low,
        "+ disease_diff² (fixed)": fit_sq,
        "one foliar application only": fit_one,
        "+ trial mean of disease_diff (Mundlak)": fit_m,
    }
    sens = pd.DataFrame([beta_row(k, v) for k, v in alt.items()])
    ols_tbl = per_program_ols(rows)
    b1_wide = pd.DataFrame(
        {
            "main": program_coefs(main)["b1"],
            "D14": program_coefs(d14)["b1"],
            "D14 IVW": program_coefs(fit_ivw)["b1"],
            "plots only": program_coefs(fit_plots)["b1"],
            "2019–2024": program_coefs(fit_early)["b1"],
            "no trial int.": program_coefs(fit_notrial)["b1"],
            "OLS per program": ols_tbl["b1"],
        }
    )
    b0_wide = pd.DataFrame(
        {
            "main": program_coefs(main)["b0"],
            "D14": program_coefs(d14)["b0"],
            "D14 IVW": program_coefs(fit_ivw)["b0"],
            "plots only": program_coefs(fit_plots)["b0"],
            "2019–2024": program_coefs(fit_early)["b0"],
            "no trial int.": program_coefs(fit_notrial)["b0"],
            "OLS per program": ols_tbl["b0"],
        }
    )

    # parity
    legacy = {p["name"]: p for p in params["programs"]}
    leg_file = legacy_file_ols()
    every_r = prepare.responses(every.dropna(subset=["severity_treated", "severity_check"]))
    every_r = every_r.assign(legacy_program=every_r["products"].map(legacy_grouping))
    ols_leg_group = per_program_ols(every_r[every_r["legacy_program"].isin(legacy)], by="legacy_program")
    main_c = program_coefs(main)
    notrial_c = program_coefs(fit_notrial)
    par = []
    for lname, mine in LEGACY_APP.items():
        lp = legacy[lname]
        r = {
            "legacy": lname,
            "published": mine,
            "legacy b0": lp["b0"],
            "legacy b1": lp["b1"],
            "legacy theta": lp["theta"],
        }
        if leg_file is not None and lname in leg_file.index:
            r.update({"file19–24 b0": leg_file.loc[lname, "b0"], "file19–24 b1": leg_file.loc[lname, "b1"]})
        if lname in ols_leg_group.index:
            r.update(
                {"n (legacy grouping)": ols_leg_group.loc[lname, "n"],
                 "OLS legacy grouping b0": ols_leg_group.loc[lname, "b0"],
                 "OLS legacy grouping b1": ols_leg_group.loc[lname, "b1"]}
            )  # fmt: skip
        if mine in main.programs:
            r.update(
                {"n (D14)": ols_tbl.loc[mine, "n"],
                 "OLS D14 b0": ols_tbl.loc[mine, "b0"], "OLS D14 b1": ols_tbl.loc[mine, "b1"],
                 "LMM no trial b0": notrial_c.loc[mine, "b0"], "LMM no trial b1": notrial_c.loc[mine, "b1"],
                 "b0": main_c.loc[mine, "b0"], "b0_se": main_c.loc[mine, "b0_se"],
                 "b1": main_c.loc[mine, "b1"], "b1_se": main_c.loc[mine, "b1_se"],
                 "theta": theta[mine], "theta_raw": th.table.loc[mine, "theta_raw"],
                 "theta_mor": mor.loc[mine, "theta_mor"]}
            )  # fmt: skip
        par.append(r)
    parity_df = pd.DataFrame(par)
    se_cmp = pd.DataFrame(
        [
            {
                "program": mine,
                "legacy b0_se": legacy[lname]["b0_se"],
                "OLS D14 b0_se": ols_tbl.loc[mine, "b0_se"],
                "b0_se": main_c.loc[mine, "b0_se"],
                "legacy b1_se": legacy[lname]["b1_se"],
                "OLS D14 b1_se": ols_tbl.loc[mine, "b1_se"],
                "b1_se": main_c.loc[mine, "b1_se"],
                "corr(b0,b1)": main_c.loc[mine, "corr"],
            }
            for lname, mine in LEGACY_APP.items()
            if mine in main.programs
        ]
    )
    benefit_cmp = []
    for lname, mine in LEGACY_APP.items():
        lp = legacy[lname]
        for s in (1, 5, 20):
            r = {"program": mine, "severity": s, "legacy": lp["b0"] + lp["b1"] * (1 - lp["theta"]) * s / 100}
            if mine in main.programs:
                m, se = main.predict(mine, design(mine, {"severity": s}))
                b_lo, b_hi = m[0] - Z95 * se[0], m[0] + Z95 * se[0]
                if SCALE == "log":  # the median benefit e^η − 1 and its interval (a monotone transform)
                    m, b_lo, b_hi = np.expm1(m), np.expm1(b_lo), np.expm1(b_hi)
                r.update({"refit": m[0], "refit_lo95": b_lo, "refit_hi95": b_hi})
            benefit_cmp.append(r)
    benefit_cmp = pd.DataFrame(benefit_cmp)
    l9 = l9_table(main, ols_tbl, legacy, theta, form)

    # the 2025 additive and generic treatments, described with their outcome (D14; generics since 2026-12-18)
    generic = every_r["products"].astype(str).str.contains("(generic)", regex=False)
    out25 = every_r[(every_r["year"] == 2025) & (every_r["outcome"].str.contains("additive") | generic)]
    out25 = (
        out25.groupby(["trial_kind", "products", "outcome"])
        .agg(rows=("trt", "size"), trials=("trial_id", "nunique"), mean_benefit=("yield_benefit", "mean"),
             mean_disease_diff=("disease_diff", "mean"), mean_check_severity=("severity_check", "mean"))
        .reset_index()
    )  # fmt: skip
    kinds = (
        rows[rows["trial_kind"] != ""]
        .groupby(["trial_kind", "published"])
        .agg(rows=("trt", "size"), trials=("trial_id", "nunique"))
        .reset_index()
    )

    # outputs
    sensitivity = {
        "fits": sens,
        "b1_by_program": b1_wide.reset_index(names="program"),
        "b0_by_program": b0_wide.reset_index(names="program"),
        "per_program_ols": ols_tbl.reset_index(names="program"),
        "within_between": mundlak,
        "severity_bins": bins,
        "quadratic": wald(fit_sq, ["intercept", "disease_diff", "disease_diff_sq"]),
        "theta_by_severity": theta_by_severity(rows).reset_index(names="program"),
        "trial_table": trial_tbl,
        "ivw_weights": {"rows": len(rows), "means_rows": int((rows["data_level"] == "means").sum())},
    }
    parity = {
        "legacy_params": parity_df,
        "standard_errors": se_cmp,
        "benefit": benefit_cmp,
        "legacy_file_ols_2019_2024": None if leg_file is None else leg_file.reset_index(names="program"),
        "economics_at_defaults": econ,
        "pays": pays,
    }
    checks_out = {
        "signs_flagged": flagged,
        "signs": sg,
        "losses": lo,
        "ranks": rk,
        "ranks_to_50": rk50,
        "l9": l9,
        "sweep": sw,
    }
    program_extra = {
        p: {
            "theta_mean_of_ratios": mor["theta_mor"].get(p),
            "placement": "at planting" if "(foliar)" not in p else
            ("at planting fb foliar" if "(at planting)" in p else "foliar"),
            "sprayer_passes": p.count("(foliar)"),
            "timing_groups": rows.loc[rows["published"] == p, "timing_group"].value_counts().to_dict(),
            "legacy_name": next((k for k, v in LEGACY_APP.items() if v == p), None),
            "observed_ranges": ranges.get(p),
        }
        for p in main.programs
    }  # fmt: skip
    fj = report.payload(
        CROP, RESPONSE, main, cov, th, data, members, left.reset_index(), checks_out, sensitivity, parity,
        notes,
        alternatives={
            "meta, unstructured G": fit_un, "meta, diagonal G": fit_diag, "meta, linear form": linear,
            f"D14: rows unweighted, {cov14} G": d14, "D14 with inverse-variance weights": fit_ivw,
            "meta, sampling variance from the pooled CV": fit_pooled, "meta, plots only": fit_plots,
        },
        model_extra={
            "covariance_choice": cov,
            "within_between": mundlak,
            "timing": timing,
            "random_structures": {
                "fits": structures,
                "lowest_class": low_summary,
                "lowest_class_by_year": low_by_year,
            },
            **study_model,
        },
        program_extra=program_extra,
        extra={"left_out_2025": out25, "trial_kinds_2025_in_fit": kinds, "diseases": diseases, **study_top},
    )  # fmt: skip
    pm.add_to_fit_json(
        fj,
        pub,
        diag,
        nc,
        {
            "rule": INOCULATION_RULE,
            "tests": inoc,
            "adopted": nuisance,
            "without_inoculated_trials": inoc_sens,
        },
    )
    fj["model"]["none_found"] = {
        "trials": int(rows.loc[~found, "trial_id"].nunique()),
        "rule": "a trial no disease was recorded in enters at severity 0 (trial-data DI50: a blank means not found)",
        "without_them": found_sens,
    }
    sections = _sections(locals())
    sections = report.insert_after(
        sections,
        "The model",
        report.study_sections(
            st, _study_note(st, rows), report.class_table(class_econ), cal=cal, plaus=plaus, real=real
        ),
    )
    sections = {
        "What D21 changed": pm.d21_section(pub, diag, nc, inoc, nuisance, INOCULATION_RULE)
        + f"\nThe published model without the {rows.loc[rows['inoculated'] == 1, 'trial_id'].nunique()} "
        "inoculated trials (median over programs, each class's mixture):\n\n"
        + md_table(inoc_sens, 4)
        + f"\nAnd without the {rows.loc[~found, 'trial_id'].nunique()} trials no disease was found in, which "
        "enter at severity 0 (never rated, or every rating 0; trial-data DI50):\n\n"
        + md_table(found_sens, 4),
        "The intercept and the random structure": pm.structures_section(structures, low_by_year, low_summary),
        **sections,
    }
    out = report.write(CROP, fj, sections)
    return out


def high_trials(st: response.Study, rows: pd.DataFrame, above: float = 50.0) -> pd.DataFrame:
    """The trials with non-treated severity above `above`: disease, region, data level, mean benefit and
    disease difference, and the linear form's leave-trial-out error of the trial's mean benefit."""
    lo = response.loto(st.form_fits["linear in disease_diff"]).per_trial.set_index("trial")
    t = rows.groupby("trial_id").agg(
        severity=("severity_check", "mean"), disease=("disease", "first"), state=("state", "first"),
        data_level=("data_level", "first"), rows=("trt", "size"), mean_disease_diff=("disease_diff", "mean"),
        mean_benefit=("yield_benefit", "mean"),
    )  # fmt: skip
    t = t.join(lo[["mean_error", "mean_se", "z2"]])
    return t[t["severity"] >= above].sort_values("severity").reset_index()


def _study_note(st: response.Study, rows: pd.DataFrame) -> str:
    """Corn's findings on the over-50% trials and the moderators, for the report."""
    hi = high_trials(st, rows)
    lo = response.loto(st.form_fits["linear in disease_diff"]).per_trial.set_index("trial")
    sev = rows.groupby("trial_id")["severity_check"].mean()
    cls = pd.cut(sev, [0, 1, 5, 20, 50, 101], right=False)
    by = lo.join(cls.rename("class")).groupby("class", observed=True).agg(
        trials=("mean_error", "size"), mean_error=("mean_error", "mean"), z2=("z2", "mean"))  # fmt: skip
    by.index = by.index.astype(str)
    m = st.moderator_detail.get("region (intercept and slope)")
    reg = ""
    if m is not None:  # since D35 a partially pooled moderator: its SDs and BLUPs, not fixed shifts
        r = st.moderators.set_index("moderator").loc["region (intercept and slope)"]
        sds = "; ".join(f"{k} {v[0]:.4f}" for k, v in m["estimates"].items() if k.endswith(" SD"))
        blups = "; ".join(
            f"{g}: " + ", ".join(f"{lv} {x:+.4f}" for lv, x in sorted(b.items()))
            for g, b in m["blups"].items()
        )
        reg = (
            "**Region (North, South), the moderator the project lead asked about (Q7).** Partially pooled under "
            f"D35's tiered rule (South: {', '.join(sorted(SOUTH))}): SDs {sds or 'none'}; BLUPs {blups or 'none'}. "
            f"Leave-site-out gain {r['loto_gain']:.1f} ± {r['loto_gain_se']:.1f}; {r['why']}. A measurement "
            "reading (southern trials rated later in the season) is as likely as a biological one; for the "
            "project lead and the southern trial teams before any adoption.\n\n"
        )
    return (
        "**Corn: the over-50% trials.** Each trial's mean benefit predicted by the linear form from the other "
        "trials (`mean_error` = observed − predicted; `z2` its squared standardised value, about 1 when the "
        "model's uncertainty is right). By severity class:\n\n"
        + md_table(by.reset_index(), 3)
        + "\nThe errors average to about 0 when each trial is weighted as the model weighs it, but unweighted "
        "the trials at 5–50% beat their predictions by about 3 points: there the noisier trials show larger "
        "benefits than the precise ones, and the fit follows the precise ones. If precision is tied to the "
        "benefit (better-run or lower-yielding trials), the moderate and high classes' predictions are on the "
        "low side.\n\nThe trials at 50% or more:\n\n"
        + md_table(hi, 3)
        + "\nThey are not one thing: northern corn leaf blight in Ontario, southern rust in Mississippi and "
        "Kentucky, gray leaf spot in Michigan, five means-only trials without by-disease ratings. The model "
        "predicts their mean benefit with no bias on average but with errors two to four times its own "
        "uncertainty in a few trials (2021 ON Chatham-Kent, means-only, +24 points; 2019 DE Sussex −13; 2020 "
        "MS Washington −12; 2025 KY Caldwell 3 −9): heterogeneity a normal field SD does not carry, in the "
        "trials where it matters most. No sign of data errors that a rule could catch (the means-only trials "
        "are among the worst, but data level as a moderator explains nothing). The step forms' falling level "
        "above 50% (the monotone fit merges it) is these few trials. The linear form keeps the >50% trials in "
        "the high class.\n\n"
        + reg
        + "**Timing** (VT–R1 the reference): the other timings and at-planting programs about 0.5–1.5 points "
        "lower (ΔAIC −6) but no leave-trial-out gain; the programs' coefficients already carry their timing "
        "mix. **Disease** as an intercept explains nothing; tar spot and southern rust trials a little above "
        "the rest. **Trial type** (means-only trials +2.5 points) and **year** (2024–25 above 2019) are "
        "data-collection effects, not inputs.\n"
    )


def l9_table(f: LmmFit, ols_tbl: pd.DataFrame, legacy: dict, theta: pd.Series, form=None) -> pd.DataFrame:
    """L9 revisited: each legacy program's slope (legacy, OLS on these rows, pooled) and how much of its
    benefit at the presets (1% and 5%) is the intercept."""
    design = make_design(theta, form, f.fixed)
    out = []
    for lname, mine in LEGACY_APP.items():
        if mine not in f.programs:
            continue
        lp = legacy[lname]
        b = f.coefficients.loc[mine]
        se1 = np.sqrt(f.coefficient_cov[mine].loc["disease_diff", "disease_diff"])
        r = {
            "program": mine,
            "legacy b1": lp["b1"],
            "OLS b1 (these rows)": ols_tbl.loc[mine, "b1"],
            "OLS b1 se": ols_tbl.loc[mine, "b1_se"],
            "pooled b1 [95%]": _ci(b["disease_diff"], se1),
            "pooled b0": b["intercept"],
        }
        for s in (1, 5):
            m, _ = f.predict(mine, design(mine, {"severity": s}))
            lb = lp["b0"] + lp["b1"] * (1 - lp["theta"]) * s / 100
            r[f"legacy b0 share {s}%"] = lp["b0"] / lb
            r[f"b0 share {s}%"] = b["intercept"] / m[0]
        out.append(r)
    return pd.DataFrame(out)


def _economics_text(econ: pd.DataFrame, pays: pd.DataFrame, main: LmmFit, d14: LmmFit) -> str:
    pre = econ[econ["severity"].isin([1, 5])]
    every = pays[pays["pays_at"] == pays["of"]]["program"].tolist()
    none = pays[pays["pays_at"] == 0]["program"].tolist()
    pays_pre = sorted(pre.loc[pre["net"] > 0, "program"].unique())
    return (
        f"At the presets (1% and 5%) {len(pays_pre)} of {pre['program'].nunique()} programs are expected to "
        f"pay{': ' + ', '.join(pays_pre) if pays_pre else ''}. Over 0–50%, "
        + (f"{', '.join(every)} pay everywhere; " if every else "none pays everywhere; ")
        + (f"{', '.join(none)} pay nowhere" if none else "every program pays somewhere")
        + " (legacy: Delaro, Lucento, Quilt Xcel and Xyway LFR paid nowhere; D14 had the cheap programs, "
        "Quadris, Quilt Xcel, Tilt and Topguard EQ, paying everywhere on the intercept alone). The chance to "
        f"break even at the presets is {pre['p_breakeven_field'].min():.2f}–{pre['p_breakeven_field'].max():.2f} "
        f"with the meta-analytic field SD ({main.field_sd:.3f}, ≈ ${900 * main.field_sd:.0f}/A at the "
        f"defaults), against {pre['p_breakeven_field_d14'].min():.2f}–{pre['p_breakeven_field_d14'].max():.2f} "
        f"with D14's ({d14.field_sd:.3f}, ≈ ${900 * d14.field_sd:.0f}/A), which was mostly plot noise and pulled "
        "every probability toward one half. At the presets the expected benefit is "
        f"${(pre['net'] + pre['total_cost']).min():.0f}–{(pre['net'] + pre['total_cost']).max():.0f}/A, below "
        "most programs' costs: most programs are not expected to pay there, with a real but minority chance "
        "that they do.\n"
    )


def _sensitivity_text(sens: pd.DataFrame, main: LmmFit) -> str:
    def b(name: str) -> str:
        r = sens.loc[name]
        return f"b0 {r['b0']:.3f}, b1 {r['b1']:.3f}, field SD {r['field_sd']:.3f}"

    d14 = next(k for k in sens.index if k.startswith("D14: rows unweighted"))
    return (
        f"\n- **D14, rows unweighted** ({b(d14)}): the previous model; its residual and trial variances "
        "include the trials' sampling error, so its field SD is not a field-to-field SD. Its REML criterion is "
        f"{sens.loc[d14, 'reml'] - main.reml:.0f} above the meta-analytic fit's on the same rows and terms.\n"
        f"- **D14 with inverse-variance weights** ({b('D14 with inverse-variance weights')}): weights "
        "1 / `benefit_sampling_var` without the shared-check covariance; its variance components are on "
        "the weighted scale (not comparable).\n"
        f"- **Sampling variance from the pooled CV** ({b('sampling variance from the pooled CV')}): every "
        "unit's MSE replaced by the crop's df-weighted pooled CV², so no trial is weighted up or down by a "
        "lucky or unlucky MSE estimate.\n"
        "- **Plots only** (without the means-only 2021–22 trials, whose MSE and plot counts come from the "
        f"coordinator, df unknown): {b('plots only (no means-only trials)')}.\n"
        f"- **No trial intercept** ({b('no trial intercept')}): nothing absorbs the trial differences (L24).\n"
        f"- **2019–2024 only** ({b('2019–2024 only')}); without the 2025 tank-mix and additive trials "
        f"({b('without the 2025 tank-mix and additive trials')}).\n"
        "- **Severity subsets, the squared term, Mundlak:** above.\n\n"
    )


def _sections(v: dict) -> dict:
    md = report.md_table
    kept, left, rows, data, main, cov = v["kept"], v["left"], v["rows"], v["data"], v["main"], v["cov"]
    th, mor, sens = v["th"], v["mor"], v["sens"].set_index("model")
    n_all = len(kept) + int(left["rows"].sum())
    rate = kept["rate_status"].value_counts()
    odd = kept[kept["rate_status"].isin(["rounded", "unknown", "unchecked"])]
    odd = odd.groupby(["rate_status", "rate_note"]).agg(rows=("trt", "size")).reset_index()
    tbl = data.reset_index()[
        ["published", "rows", "trials", "years", "first_year", "last_year", "states", "means_rows",
         "severity_check_p50", "severity_check_p95", "severity_check_max", "yield_check_p50", "publish", "thin"]
    ]  # fmt: skip
    pub, unpub = tbl[tbl["publish"]], tbl[~tbl["publish"]]
    means_trials = rows.loc[rows["data_level"] == "means", "trial_id"].nunique()
    s = {}
    s["Data and exclusions"] = (
        f"{n_all} rows (trial × unit × treatment, non-treated checks pooled into each row's check): "
        f"{len(kept)} kept, from {kept['trial_id'].nunique()} trials, and {int(left['rows'].sum())} "
        f"left out. The fit uses the {len(rows)} rows of the {rows['published'].nunique()} programs that meet "
        f"D14 (≥5 trials, ≥2 years): {rows['trial_id'].nunique()} trials ({means_trials} of them means-only, "
        f"{int((rows['data_level'] == 'means').sum())} rows), {int(rows['year'].min())}–"
        f"{int(rows['year'].max())}, {rows['state'].nunique()} states.\n\n"
        "Rules (module docstring): products × placement; at planting = in-furrow, 2x2 and 2x0 together; foliar "
        "V10–R3 pooled, timing kept per row; label rates pooled, off-label rates out; additives and "
        "experimental or unidentified products out; tank mixes of two products their own program; no code "
        f"names pooled. Generics: {GENERICS_RULE}\n\n"
        f"Rates of the kept rows against the corn label: {rate.get('on', 0)} within, {rate.get('rounded', 0)} "
        f"within 3% (rates written rounded), {rate.get('unknown', 0)} not recorded, {rate.get('unchecked', 0)} "
        "without a corn label range (kept: nothing says they're off-label):\n\n"
        + md(odd)
        + "\nLeft out, by reason:\n\n"
        + md(left.reset_index())
        + "\nThe 12 trials without foliar severity (2020–21 ND Cass, 2021 NE Clay, 2021 SD Brookings, 2022 IA "
        "Hancock and O'Brien, 2022 VA Suffolk (its only rating is 'Phomopsis', C15), 2023 KS Labette, 2023 ND "
        "Cass, 2024 OK Payne, 2025 ND Cass 1–2) can't enter a model on the disease difference.\n\n"
        "**The 2025 trials (D14, L20).** The legacy IDs name three kinds: tank mix (Adastrio, Revytek, "
        "Trivapro, Veltyma alone, and generic azoxystrobin/propiconazole alone or tank-mixed with Lucento or "
        "Priaxor), additive (Impact SIX, Monty's Liquid Carbon, alone or with a generic) and mycotoxin "
        "(Headline AMP, Proline, Miravis Neo, Delaro Complete, Headline AMP + Proline). D14 leaves the "
        "tank-mix, additive and generic treatments out; I read that as the treatments, not the trials, so "
        "the branded products applied alone in those trials (and the mycotoxin trials, which D14 doesn't "
        "name) enter like any other trial. Since 2026-12-18 (the maintainer) the generic treatments are "
        "programs like any other (grouped by ingredients; a tank mix is its own program); all are from "
        "2025, so none meets D14's two-year minimum and none enters the fit yet. Rows the 2025 trial kinds add to the fit:\n\n"
        + md(v["kinds"])
        + "\nLeaving the whole tank-mix and additive trials out instead is a sensitivity fit below (b1 "
        f"{sens.loc['without the 2025 tank-mix and additive trials', 'b1']:.3f}, b0 "
        f"{sens.loc['without the 2025 tank-mix and additive trials', 'b0']:.3f}). The 2025 additive and "
        "generic treatments, described with their outcome (row means; disease_diff and benefit as in the "
        "model):\n\n"
        + md(v["out25"])
        + "\nThe additives alone (Impact SIX, Monty's) control no disease (disease_diff ≈ 0). Their mean benefit "
        "is about zero in the trials the negative-control screen keeps; the large benefits are 2025 AL "
        "Escambia's, the trial it leaves out (DI38). Pooled, as this table showed until 2026-12-18, they "
        "averaged 4–8%.\n"
    )
    s["Programs"] = (
        "Published (≥5 trials and ≥2 years; `thin` under 10 trials; `means_rows`: rows from means-only "
        "trials):\n\n"
        + md(pub)
        + "\nNot published (in the data, below the thresholds):\n\n"
        + md(unpub)
        + "\nNames: each application's products and placement, joined by ' fb ' (the legacy 'Xyway LFR + "
        "Topguard EQ' is `Xyway LFR (at planting) fb Topguard EQ (foliar)`; a '+' means one tank-mixed "
        "application). fit.json gives each program its `sprayer_passes` (foliar applications: 0 for Xyway "
        "LFR at planting, as the legacy n_appl = 0, L10), its `timing_groups` and the ingest programs pooled "
        "into it (`members`); the rows are in fit_rows.csv. Delaro and Quilt Xcel rest on 2019–2020 only, "
        "Proline on 2023–2025 (L20): the thresholds are met, but their comparisons with the rest still mix "
        "seasons. `Xyway LFR (at planting) fb Trivapro (foliar)` (5 trials) is thin.\n"
    )
    G = main.program_cov
    se = np.sqrt(np.diag(main.cov_beta.to_numpy()))
    un, dg = v["fit_un"], v["fit_diag"]
    d14 = v["d14"]
    tp = sens.loc["+ trial × program intercept"]
    bse = dict(zip(main.fixed, se, strict=True))
    s["The model"] = (
        (
            "the log response ratio ln(treated / check) = ln(1 + benefit) (D37) "
            if SCALE == "log"
            else "yield_benefit = (treated − check) / check "
        )
        + f"in the chosen form, **{v['form_d']['expression']}** "
        "(disease_diff = (check − treated severity) / 100 in the fit), "
        "program random intercept and disease slope, "
        + prepare.RANDOM_WORDS
        + ", residual heterogeneity, each row "
        "with its known sampling covariance (moderated MSEs at the unit's mean yield): the meta-analytic "
        "model (D16, `pipeline.fit.meta`). The form is the one the revisited D16 step 2 comparison chooses "
        "(Response form and Calibration, below).\n\n"
        + "".join(f"- {n}\n" for n in v["notes"])
        + f"- Covariance published: **{cov}** G. Unstructured: program SD of the intercept "
        f"{np.sqrt(un.program_cov.iloc[0, 0]):.4f}, of the slope {np.sqrt(un.program_cov.iloc[1, 1]):.4f}, "
        f"REML {un.reml:.2f}; diagonal: {np.sqrt(dg.program_cov.iloc[0, 0]):.4f}, "
        f"{np.sqrt(dg.program_cov.iloc[1, 1]):.4f}, REML {dg.reml:.2f}. Either way the programs differ "
        f"little: program SDs of about {np.sqrt(G.iloc[0, 0]):.3f} in the intercept and "
        f"{np.sqrt(G.iloc[1, 1]):.3f} in the slope.\n"
        + "- β: "
        + ", ".join(f"{t} {_ci(main.beta[t], bse[t])}" for t in main.fixed)
        + f"; corr(intercept, disease_diff) "
        f"{main.cov_beta.loc['intercept', 'disease_diff'] / (bse['intercept'] * bse['disease_diff']):+.2f}.\n"
        + report.model_text(main, d14)
        + "- The legacy per-program residual SDs were 0.047–0.111 (L3), plot noise included. A trial × "
        "program random intercept (repeated timings and rates of a program in one trial, L20) gets SD "
        f"{np.sqrt(v['fit_tp'].group_var.get('trial_program', 0.0)):.4f} and leaves the field SD at "
        f"{tp['field_sd']:.4f}.\n"
        f"- n {main.n}, {len(main.programs)} programs, {rows['trial_id'].nunique()} trials "
        f"({int((rows['data_level'] == 'means').sum())} rows from means-only trials, entered with the "
        "coordinator's MSE and plot counts; leaving them out is a sensitivity fit).\n\n"
        f"**What changed from D14.** The intercept falls from {d14.beta['intercept']:.3f} to "
        f"{main.beta['intercept']:.3f}, the slope moves from {d14.beta['disease_diff']:.3f} to "
        f"{main.beta['disease_diff']:.3f}, and the field SD from {d14.field_sd:.3f} to {main.field_sd:.3f}. "
        "Weighting each row by its known sampling error moves weight to the precise trials, which are "
        "mostly low-disease, low-noise ones with small benefits; the shared-check covariance takes out the "
        "part of a trial's common deviation that is its check's error, which D14 read as trial variance. "
        "(The exploratory `explore/corn_meta.py` built its unit label by string concatenation, which gave "
        "NaN for rows without an experiment label, so most rows lost their shared-check covariance; its "
        "field SD of 0.047–0.049 and zero residual were too high and too low.)\n"
    )
    s["Per-program coefficients and θ"] = (
        "b0, b1: β + the program's predicted deviation, 95% intervals from their prediction-error covariance. "
        "θ: Σ treated / Σ check severity over rows with check severity > 0, trial-clustered SE, pooled on the "
        f"log scale (μ = {th.mu:.3f} ± {th.mu_se:.3f}, i.e. θ ≈ {np.exp(th.mu):.2f}; τ = {th.tau:.3f}); "
        "interval on the log scale. `theta_mor`: mean of per-trial ratios (every trial counts once).\n\n"
        + md(program_table(main, th, mor, data))
        + "\nPredicted yield benefit (proportion) at non-treated severity 1%, 5% and 20%, 95% interval of the "
        "mean (θ taken as known), and the share of it that is the intercept:\n\n"
        + md(benefit_at(main, th.table["theta"], form=v["form"]))
        + "\n**θ: ratio of sums vs mean of ratios.** They agree within 0.05 for most programs. The ratio of "
        "sums weights each row by its check severity, so high-severity trials dominate it; the table below "
        "splits each program's rows at check severity 10%. Where the two part: Quilt Xcel (0.47 vs 0.64) "
        "controls disease well in its high-severity 2019–20 trials and less so in its low ones; Tilt (0.84 vs "
        "0.73) the reverse. For Delaro Complete (0.64 vs 0.53) and Headline AMP (0.67 vs 0.60) the split at 10% is even: the gap comes from low-severity trials with low ratios within each half. In "
        "low-severity trials a ratio of two small numbers is noisy (and a treated mean above a check of 1% "
        "gives a ratio of 2 or more), so the mean of ratios is the noisier of the two; the ratio of sums is "
        "the efficacy where efficacy matters for yield. `Xyway LFR (at planting) fb Lucento` (raw 0.24 "
        "from 12 rows) is pulled to 0.48 by the pooling.\n\n"
        + md(v["sensitivity"]["theta_by_severity"] if "sensitivity" in v else theta_by_severity(rows))
        + "\nθ details:\n\n"
        + md(th.table.reset_index())
    )
    tm = v["timing"]
    fs, fss = tm["fixed_shift"].set_index("term"), tm["fixed_shift_and_slope"].set_index("term")
    pr = tm["paired"]
    allp = pr[pr["program"] == "all programs"].set_index("vs VT–R1")
    s["Foliar timing"] = (
        "D14 pools foliar timings V10–R3 and checks timing as a covariate. Rows by timing group:\n\n"
        + md(tm["rows_by_group"].rename_axis("timing_group").reset_index())
        + "\n(1) **Fixed timing terms** on the rows with one foliar application (reference VT–R1): intercept "
        f"shift V10–V15 {_ci(fs.loc['t_V10_V15', 'estimate'], fs.loc['t_V10_V15', 'se'], 4)}, R2–R3 "
        f"{_ci(fs.loc['t_R2_R3', 'estimate'], fs.loc['t_R2_R3', 'se'], 4)}. With slope shifts too, the slope "
        f"shifts are {fss.loc['t_V10_V15:disease_diff', 'estimate']:+.3f} (SE "
        f"{fss.loc['t_V10_V15:disease_diff', 'se']:.3f}) and {fss.loc['t_R2_R3:disease_diff', 'estimate']:+.3f} "
        f"(SE {fss.loc['t_R2_R3:disease_diff', 'se']:.3f}): nothing. The common slope moves from "
        f"{tm['b1_without_with']['without']:.3f} to {tm['b1_without_with']['with shifts']:.3f}.\n\n"
        "(2) **Within trials**, a program's benefit at another timing minus its benefit at VT–R1 in the same "
        f"trial: V10–V15 {_ci(allp.loc['V10–V15', 'mean_diff'], allp.loc['V10–V15', 'se'], 4)} "
        f"({int(allp.loc['V10–V15', 'trials'])} program × trial pairs), R2–R3 "
        f"{_ci(allp.loc['R2–R3', 'mean_diff'], allp.loc['R2–R3', 'se'], 4)} ({int(allp.loc['R2–R3', 'trials'])}"
        " pairs; the SEs treat pairs from one trial as independent, so they are a little narrow). Per "
        "program:\n\n"
        + md(pr)
        + "\n**Reading.** VT–R1 is the best-supported timing and on average the best, by about one point of "
        "yield (≈ 2 bu/A at 180 bu/A) over R2–R3 and less over V10–V15; the evidence is marginal (≈ 2 SE) "
        "and no program's difference is clear on its own. Timing does not change the disease slope. The "
        "published model stays D14's: a program's coefficients describe the timing mix of its trials, which "
        "is mostly VT–R1 (fit.json `timing_groups`). Delaro, Quilt Xcel, Revytek and Veltyma carry the most "
        "R2–R3 rows (the 2019–20 protocol's second timing), so their intercepts are a little below what a "
        "VT–R1 spray would get; if the app ever names a timing, the timing term is the way to do it.\n\n"
        "Rows by program and timing group:\n\n" + md(tm["by_program"])
    )
    m = v["mundlak"]
    sl = v["slopes"]
    bins = severity_bins(rows)
    q = wald(v["fit_sq"], ["intercept", "disease_diff", "disease_diff_sq"]).set_index("term")
    s["Within- and between-trial slopes, and the shape of the response"] = (
        "With the trial mean of disease_diff as an extra fixed term (as for soybean): within-trial slope "
        f"{_ci(m['within_slope'], m['within_se'])}, between-trial {_ci(m['between_slope'], m['between_se'])}, "
        f"difference {_ci(m['difference'], m['difference_se'])}. "
        + (
            "Unlike soybean, corn shows no clear difference: the trial intercept's assumption holds as far "
            "as a linear term can tell.\n\n"
            if abs(m["difference"]) < Z95 * m["difference_se"]
            else "The two differ: the trial intercept's assumption (trial effects unrelated to "
            "disease_diff) fails, as for soybean.\n\n"
        )
        + "**Without the highest-severity trials** (check severity above the trials' 90th percentile, "
        f"{v['p90']:.1f}%): b1 {sens.loc[next(k for k in sens.index if 'p90' in k), 'b1']:.3f} (SE "
        f"{sens.loc[next(k for k in sens.index if 'p90' in k), 'b1_se']:.3f}); trials ≤ 50%: "
        f"{sens.loc['trials with check severity ≤ 50%', 'b1']:.3f}; trials ≤ 20%: "
        f"{sens.loc['trials with check severity ≤ 20%', 'b1']:.3f} (SE "
        f"{sens.loc['trials with check severity ≤ 20%', 'b1_se']:.3f}; b0 {sens.loc['trials with check severity ≤ 20%', 'b0']:.3f}), all with the main fit's "
        f"{main.beta['disease_diff']:.3f}. The slope is steeper where the presets are, and the high-severity "
        "trials flatten it.\n\n"
        "**Per-trial slopes** (OLS across a trial's rows, trials with ≥4 rows and some spread): "
        f"{len(sl)} trials, median {sl.median():.2f}, 10–90% {sl.quantile(0.1):.2f} to {sl.quantile(0.9):.2f}, "
        f"range {sl.min():.2f} to {sl.max():.2f}. Within one trial the programs' disease differences span a "
        "few points of severity, so a trial's own slope is mostly noise; their spread says nothing against "
        "a common slope.\n\n"
        "**The shape between trials.** Each trial once, grouped by its check severity:\n\n"
        + md(bins)
        + "\nThe benefit climbs from under 1% in trials with almost no disease and 2% at 1–5% check severity "
        "to 4–6% from 5% on, and stays there while the disease difference keeps rising. "
        "A straight line through all of it has to pass above the low-severity trials: its intercept "
        f"({main.beta['intercept']:.3f}) against a mean benefit of {bins['mean_benefit'].iloc[0]:.3f} in the "
        "trials with check severity under 1% (the model on those trials alone: b0 "
        f"{sens.loc['trials with check severity < 1% only', 'b0']:.3f}, SE "
        f"{sens.loc['trials with check severity < 1% only', 'b0_se']:.3f}). With a squared term "
        f"(fixed): intercept {_ci(q.loc['intercept', 'estimate'], q.loc['intercept', 'se'])}, disease_diff "
        f"{_ci(q.loc['disease_diff', 'estimate'], q.loc['disease_diff', 'se'])}, disease_diff² "
        f"{_ci(q.loc['disease_diff_sq', 'estimate'], q.loc['disease_diff_sq', 'se'])}. So the "
        "intercept-driven benefit of L9 is mostly a linear model fitted to a concave response, not a gain "
        f"without disease. What remains (≈ {100 * main.beta['intercept']:.0f}% at no disease) may be real "
        "(physiological effects, or disease "
        "the severity didn't capture: the severity is total foliar where recorded, else the main disease) "
        "or the 2025 trials' noise. This is the main open question for the corn model (below).\n\n"
        "Trial means, effects and within-trial slopes:\n\n" + md(v["trial_tbl"])
    )
    lo, rk, l9, econ, pays = v["lo"], v["rk50"], v["l9"], v["econ"], v["pays"]
    l9b1 = main.coefficients.loc[
        ["Delaro (foliar)", "Quilt Xcel (foliar)", "Revytek (foliar)"], "disease_diff"
    ]
    pv = econ[econ["severity"].isin([1, 5])].pivot(
        index="program", columns="severity",
        values=["net", "legacy_net", "net_d14", "p_breakeven_field", "p_breakeven_field_d14"],
    )  # fmt: skip
    pv.columns = [f"{a} {b}%" for a, b in pv.columns]
    s["Checks"] = (
        f"Sweep of non-treated severity over 0–{v['grid']['severity'].max():g}% (the fit rows' maximum; the "
        f"app's default {v['defaults']['severity']:g}%, presets 1 and 5, custom range 0–50; no other input "
        "enters the yield benefit).\n\n"
        + (
            "- **Signs:** every program's slope is positive, with an interval above 0, and none runs against "
            f"the common fit ({len(v['flagged'])} flagged).\n"
            if v["flagged"].empty
            else "- **Signs** against the common fit or the expected positive slope:\n\n" + md(v["flagged"])
        )
        + f"- **Losses:** {'none predicted anywhere on the grid' if lo.empty else md(lo)}.\n"
        "- **Ranks** (changes of 2 or more places between 0% and 50%; at 0% the ranks follow intercepts "
        f"between {main.coefficients['intercept'].min():.3f} and {main.coefficients['intercept'].max():.3f}, "
        "so they mean little):\n\n"
        + md(rk)
        + "\n**L9 revisited.** Delaro, Quilt Xcel and Revytek had negative legacy slopes. On these rows their "
        "own OLS slopes are still near 0 (Delaro +0.02, Quilt Xcel −0.01, Revytek +0.02, each with SE ≈ 0.1), "
        f"but pooled they are {l9b1.min():.2f}–{l9b1.max():.2f} like the rest: their data can't tell their "
        "slope from the common one, so the model gives them the common slope. Revytek's large legacy "
        f"intercept (0.051) is now {main.coefficients.loc['Revytek (foliar)', 'intercept']:.3f}. The "
        f"intercept still carries {l9['b0 share 5%'].min():.0%}–{l9['b0 share 5%'].max():.0%} of every "
        f"program's benefit at 5% severity and {l9['b0 share 1%'].min():.0%}–{l9['b0 share 1%'].max():.0%} at "
        "1% (legacy: 67–103%), but the benefit itself is small: an intercept of about "
        f"{100 * main.beta['intercept']:.0f}%, not D14's 3%:\n\n"
        + md(l9)
        + "\n**Economics at the app's defaults** (180 bu/A, $5/bu, $10 per sprayer pass, the legacy default "
        "costs; roi.py: revenue · benefit − (cost + passes · application cost); breakeven probability with "
        f"the field SD {main.field_sd:.3f}, D8). Net $/A and the chance to break even at the presets:\n\n"
        + md(pv.reset_index(), 3)
        + "\nOver the severities 0, 1, 5, 10, 20 and 50%:\n\n"
        + md(pays)
        + "\n"
        + _economics_text(econ, pays, main, d14)
    )
    s["Sensitivity"] = (
        "β, its SEs and the variance components under alternatives (prog_sd: program SD of intercept and "
        "slope; field_sd = √(trial + residual heterogeneity) for the meta-analytic fits, √(trial + residual "
        "variance) for D14's; sampling_sd: a row's median sampling SD):\n\n"
        + md(v["sens"])
        + _sensitivity_text(sens, main)
        + "b1 per program across fits (the per-program OLS is the legacy method on these rows):\n\n"
        + md(v["b1_wide"].reset_index(names="program"))
        + "\nb0 per program:\n\n"
        + md(v["b0_wide"].reset_index(names="program"))
    )
    leg = v["leg_file"]
    pc = v["parity_df"].dropna(subset=["b1"])
    s["Parity"] = (
        "Against the legacy parameters (pipeline/legacy/params/corn.json; legacy: per-program OLS on the legacy 2019–2025 rows, ≈1,560 rows). The "
        "steps separate data changes from model changes: `file19–24` is the legacy OLS reproduced on the "
        "legacy 2019–2024 fit input (the 2025 rows are parquet files not read here); `OLS legacy grouping` "
        "is the same OLS on the new rows grouped by products only (every placement, timing and rate; "
        "the data change: the 2019–20 plot data replacing 44 means-only trials, pooled double checks, the "
        "2022 corrections DI21, new trials); `OLS D14` adds the D14 programs (placement, V10–R3, label "
        "rates); `LMM no trial` adds the pooling across programs; the last columns are the published fit "
        "(+ trial intercept and the known sampling covariance, D16).\n\n"
        + md(v["parity_df"])
        + "\n**What changed and why.**\n\n"
        "1. *Data.* Legacy → OLS on the new rows: the slopes move most for programs with 2019–20 data "
        "(Delaro −0.04 → +0.06, Miravis Neo 0.02 → 0.06, Revytek −0.04 → +0.01: the plot data and the "
        "experiments read apart, DI28–DI30) and Tilt (0.19 → −0.08: the 2022 MS Tilt rows and the ON rates); "
        "intercepts move by up to 0.01 (Revytek 0.051 → 0.045, Miravis Neo 0.044 → 0.038).\n"
        "2. *Grouping* (D14 programs): small: a few rows out by timing or rate (Delaro 78 → 73, Revytek "
        "71 → 67).\n"
        f"3. *Pooling across programs* (no trial intercept): the slopes collapse toward a common value "
        f"({pc['LMM no trial b1'].min():.2f}–{pc['LMM no trial b1'].max():.2f}); the negative slopes go (L9).\n"
        "4. *Trial intercept* and *the known sampling covariance* (D16): the published fit, slopes "
        f"{pc['b1'].min():.3f}–{pc['b1'].max():.3f}, intercepts {pc['b0'].min():.3f}–{pc['b0'].max():.3f}.\n\n"
        f"Standard errors (L1, L24): the pooled b1 SEs ({v['se_cmp']['b1_se'].min():.3f}–"
        f"{v['se_cmp']['b1_se'].max():.3f}) are a fraction of the legacy ones (0.04–0.28), because the programs "
        "share a slope; b0 SEs shrink less. The b0–b1 correlation, which the legacy file lacks (L1), is "
        f"{v['se_cmp']['corr(b0,b1)'].min():.2f} to {v['se_cmp']['corr(b0,b1)'].max():.2f}.\n\n"
        + md(v["se_cmp"])
        + "\nPredicted yield benefit (proportion), legacy vs refit:\n\n"
        + md(v["benefit_cmp"])
        + "\nAt 1% and 5% both are mostly intercept, and the refit's intercepts (about 1%) are below most "
        "legacy ones; at 20% the refit is higher for the legacy flat-slope programs and lower for Quadris, "
        "Proline and Adastrio, whose steep legacy slopes rested on 33–53 rows of 2023–25 data.\n\n"
        "Legacy OLS reproduced on the 2019–2024 legacy fit input:\n\n"
        + (md(leg.reset_index(names="program")) if leg is not None else "_the legacy file is absent_\n")
    )
    pre = econ[econ["severity"].isin([1, 5])]
    s["Open questions"] = (
        "For the maintainer:\n\n"
        f"1. **The intercept (Q6a, L9).** The linear model's {100 * main.beta['intercept']:.1f}% intercept "
        f"(D14: {100 * d14.beta['intercept']:.1f}%) is partly the line fitted through a concave response; "
        f"trials with no disease show ≈ {100 * bins['mean_benefit'].iloc[0]:.1f}%. Options: (a) publish as is "
        "and say in the UI that most of the benefit at 1–5% is not tied to disease; (b) fit on trials with "
        "check severity ≤ 20% (where the presets are: b0 "
        f"{sens.loc['trials with check severity ≤ 20%', 'b0']:.3f}, b1 "
        f"{sens.loc['trials with check severity ≤ 20%', 'b1']:.3f}, vs {main.beta['intercept']:.3f} and "
        f"{main.beta['disease_diff']:.3f}) and cap the custom range. D16 step 2 compared classes, monotone "
        "steps and a hinge with the linear form: the linear form predicts held-out trials as well or better "
        "(Response form), so it stays, intercept included.\n"
        "2. **The 2025 trials:** I kept the branded products applied alone in the tank-mix and additive "
        "trials, and the mycotoxin trials. Agree, or leave those trials out whole (sensitivity above)?\n"
        f"3. **{cov.capitalize()} G**"
        + (
            " (the unstructured fit is at the boundary: program intercept and slope correlated ±1)"
            if cov == "diagonal"
            else ""
        )
        + ". Agree?\n"
        "4. **Timing:** pooled as D14 says; VT–R1 is about one yield point better than R2–R3. Keep pooled?\n"
        "5. **Rates written rounded** (Trivapro and Miravis Neo 14, Propulse 14) counted as on-label (3% "
        "tolerance). And the Ontario L/ha rates were checked against the US label (Proline 0.315 L/ha and "
        "Miravis Neo 1.75 L/ha out; C2 asks the units).\n"
        "6. **Presets:** at 1% and 5% the chance to break even is "
        f"{pre['p_breakeven_field'].min():.2f}–{pre['p_breakeven_field'].max():.2f} (D14: "
        f"{pre['p_breakeven_field_d14'].min():.2f}–{pre['p_breakeven_field_d14'].max():.2f}). Median check "
        "severity in the fit is "
        f"{rows['severity_check'].median():.1f}%.\n"
        "7. **The weights.** Each unit's MSE is now moderated toward the crop's CV by its error df (Weights); "
        "with every MSE replaced by the pooled CV the slope is "
        f"{sens.loc['sampling variance from the pooled CV', 'b1']:.3f} and the field SD "
        f"{sens.loc['sampling variance from the pooled CV', 'field_sd']:.3f}, and the fit is far worse. Agree?\n"
        "8. **New programs without a legacy cost:** `Xyway LFR (at planting) fb Lucento (foliar)` and "
        "`... fb Trivapro (foliar)` (thin) need default costs.\n"
        "9. **Region × slope** (What the selection found): not adopted by the rule; worth the project lead's "
        "and the southern trial teams' view before the classes are published.\n\n"
        "For the original analyst:\n\n"
        "1. Was a non-linear response (yield benefit levelling off with severity) considered for corn, and "
        "how was the intercept read in the paper?\n"
        "2. The legacy 2025 merge (the tank-mix, additive and mycotoxin trials pooled with the rest, L20): "
        "intended?\n"
        "3. Which severity the legacy rows used where a trial rated several diseases (primary + secondary, "
        "L27), and whether total foliar is the right input for the app's 'ear leaf severity'.\n"
    )
    return s


if __name__ == "__main__":
    if sys.argv[1:] == ["--rows"]:
        write_rows()
        print(ingest.BUILD / CROP / "fit_rows.csv")
    else:
        print(run())
