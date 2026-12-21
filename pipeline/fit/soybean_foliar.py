"""Soybean foliar diseases fit: published programs, the yield model, θ, the form, the tests, sensitivity, economics.

    uv run python -m pipeline.fit.soybean_foliar

Phase 1 of `docs/plans/20261218-soybean-foliar-crop.md`. Reads the ingested table
(`pipeline.ingest.load("soybean-foliar")`) and, for what the table does not carry, the export it came from
(pipeline/data/soybean-foliar/: product types, label rates, the trials' irrigation and inoculation). Writes
pipeline/build/soybean-foliar/fit.json, report.md and fit_rows.csv. Modelled on `soybean.py` (white mold: one
severity measure, pooled θ), with corn's candidate forms, its D30 site-slope test and its inoculation adjustment.

**Decided (D39, the maintainer, 2026-12-19; answers Q17; the plan's section 3, every recommendation
accepted).** Each is marked *D39* where it is set below: the crop id `soybean-foliar` (its own crop, "Soybean:
foliar diseases"); the pressure input, the main foliar disease's non-treated severity (%;
`ingest.soybean_foliar_severity`, corn's rule); the class cuts (`CLASS_CUTS`, corn's); the programs (D14's
minimum after phase 0's product names; phase 0 item 2 applied: 2025's Badge is Badge SC, the generics grouped,
`GENERICS_RULE`); no hand exclusions beyond the export's; the defaults (yield 55 bu/A, as white mold's, in
place of the plan's 60; $12/bu; $10/acre per application); the default class (moderate, set by the publish
step). The decisions came after the first fit and its refit on D38 had been seen (`RULES_SET`). Product costs
(D39 (6): interim survey medians, null where a product has no reliable price) enter at publish, not here: the
fit has none.

**Rules set before the run (D35's pre-registration).** Every rule and constant below was committed before
the module first ran on the real rows (`RULES_SET`). A rule changed after seeing a result is marked so in
the report.

Programs (D14): products × growth stage per application, rates within the label pooled.

- **Stages.** As recorded (R3, R4, R5); the at-planting application (`planting`, with its band in the
  timing's brackets) is `at planting` with the method in the name, as white mold's in-furrow programs. An
  application without a stage ('?') is left out.
- **Rates.** Each product's rate is checked against its soybean label range (label-rates.csv; oz ↔ lb and
  fl oz ↔ pt converted) with 1% tolerance, as white mold's: a treatment with any rate outside the range is
  left out. Rates not recorded, without a unit, or of products with no soybean label range are kept and
  counted (`rate_status`).
- **Products.** Adjuvants are dropped from the name (they pool with the product alone). Generics are
  grouped by their active ingredients (`pipeline.fit.products`, shared with corn; `GENERICS_RULE`): the
  generic azoxystrobin + propiconazole (the protocol's 'generic Quilt', 2025–26: Tigris Azoxyprop, AzoxyProp,
  Trevo P or unnamed) is one product, `Generic (azoxystrobin + propiconazole)`: the maintainer, 2026-12-18,
  after the first run (a rule change after seeing a result): Tigris Azoxyprop is a generic of Quilt Xcel, and
  every generic is grouped together; branded Quilt Xcel and the old Quilt (discontinued, a different
  formulation with half Quilt Xcel's azoxystrobin) stay apart. Until then every generic was left out, as
  corn's. It is the only generic in these trials; a generic whose name gives no ingredients would stay out,
  and one the product list doesn't have is left out as unidentified (below). Left out too: experimental
  codes and products the product list doesn't identify (`products.csv` type `experimental` or no entry: on
  the 2026-12-18 export with phase 0 item 2 applied, Revylok, Fortuna 75 WDG and SYG-1001; DI43, F5), and
  treatments whose products were not recorded (F9).
- **Equivalent generics** (`EQUIVALENTS`, `EQUIVALENTS_RULE`): products of the same active ingredient,
  concentration and formulation pool under one name, rates still checked per product. One pair today: Echo
  720 and Equus 720 SST, each a chlorothalonil 720 SC by the 2022–23 cooperators' workbooks (DI54), named
  `chlorothalonil 720 (Echo/Equus)`. Effect on the 2026-12-18 export: the Echo + Folicur + Topsin mix takes
  that name; 2024 NC's 'Equus 36 @ R3', exported as chlorothalonil alone (no Folicur or Topsin), is a
  program of its own (2 trials, under D14's minimum).
- **Rows.** Rows without a yield or a foliar severity (in the treatment or its check) are left out. The
  negative-control screen (`prepare.NEGATIVE_RULE`, D21) leaves a flagged trial out whole. Plot outlier flags
  (`pipeline/outliers.py`, D34) are reported, never removed. No hand exclusions beyond the export's (D39
  (4)): DI46's 2024 MS Stoneville (13–21 bu/A) stays in, with a sensitivity fit without it.
- **Publishing:** D14's minimum (5 trials, 2 years; thin under 10), as `prepare.describe` sets it.

θ: the pooled ratio of sums on the main disease's severity, per program (`theta.fit_theta`), constant in
severity, as white mold's. The plan's θ-pressure specification (D35 package 6, analysis 6,
`build/soybean-foliar/theta_pressure_plan.md`) was inconclusive on both measures, so θ stays constant. A
disease-aware θ (corn's D26/D27) is the plan's phase 6.

Model (D16, D19–D22, D37): the meta-analytic model (`pipeline.fit.meta`, published by `published.fit`
through `spec`): each row's known sampling covariance from its unit's moderated MSE at the unit's mean
yield; program random intercept and disease slope (diagonal G; the unstructured fit reported beside it, as
`soybean._choose`); the design's random intercepts (`prepare.random_groups`, D22); residual heterogeneity, all
scaled by a function of the non-treated severity (D21). The disease term is the API's covariate, (1 − θ_p) ·
S / 100 (D21 fix 1).

- **Scale** (`SCALE`): the log response ratio ln(T / C), the incumbent by house practice since D37; the
  proportional benefit is the challenger, decided in phase 2 by `validate --compare-scales`
  (`validate.SYMMETRIC_RULE`) on the leave-one-year-out folds.
- **Forms** (`study`): the candidate set white mold's `study` uses: linear in the disease term (the
  baseline), through the origin, `response.smooth_forms` over corn's and white mold's grids (saturating at
  `SATURATIONS`; smooth severity levels at `LEVEL_KS`; the disease averted on a log damage scale with k over
  `DAMAGE_KS` = 2.5, 5, 10, 20, 50, 100), and the inadmissible references (the hinge at the ML knot, the
  monotone step at the class cuts, the step plus the disease term). Chosen by `response.RULE` (admissible:
  realism (1), (2), (5); zero at zero (3) reported only since 2026-12-18; calibrated; the best
  leave-trial-out score with ties broken by ML AIC and the calibration χ²; then the fewest parameters). The
  realism sweep's severity range is `RANGES`.
- **Random structure, the site slope** (`SITE_SLOPE_RULE`): a random slope on the disease term by site
  (D30's structure) is a pre-registered challenger on the chosen form.
- **Tests under the tiered rule** (`tests`, `response.TIERED_RULE`, D35), on the published structure (the
  chosen form, with the site slope if adopted): state (a partially pooled intercept, leave-site-out); region
  (corn's North/South split and the plan's South/Mid/North, intercept and intercept-and-slope, partially
  pooled, leave-site-out: analysis 4's soybean foliar test; one family, so the bar is 2.53 SE); irrigation
  (a grower knows it; partially pooled, scored leave-site-out because it is a property of the site at 33 of
  38 sites); yield level (log of the unit's mean yield / 60 bu/A, `YIELD_CENTRE`: a centring constant, not the
  default yield; intercept and intercept-and-slope); the
  main disease (a pooled intercept, *reported*: no disease input in the first release); year (reported);
  inoculated trials (an *adjustment*, `INOCULATION_RULE`, as corn's: served at natural infection). A
  moderator that passes is reported to the maintainer; it enters the published model only with its input
  (a later phase), so this phase publishes none.
- **Materiality without prices** (`MATERIAL_PRICING`): no product has a price yet, so the |Δ net| clause,
  which needs no cost, decides materiality, at the $2/acre floor; the flip clause is reported, not counted.
- **Sensitivity fits** (`SENSITIVITY`, the published model's structure refitted, θ re-estimated): without
  the trials on inferred severity scales (`ingest.class_scale_trials`, DI51); without the 'none found'
  trials; with the plan's FLS + SBS measure in place of the main disease (`ld_severity`); without DI46's
  2024 MS Stoneville; naturally infected trials only.

Economics (D39's defaults, `DEFAULTS_ECON`): no product costs in the fit, so no net or chance to break even;
the expected benefit by class in bu/A and $/A at 55 bu/A and $12/bu, and the product cost at which the
expected net is 0 (expected benefit − applications × $10).
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2

from pipeline import ingest
from pipeline.fit import checks, prepare, report, response, robust, yield_model
from pipeline.fit import published as pm
from pipeline.fit.prepare import Skip
from pipeline.fit.products import GENERICS_RULE as SHARED_GENERICS_RULE
from pipeline.fit.products import generic_name, is_generic, published_name
from pipeline.fit.report import md_table
from pipeline.fit.theta import ThetaFit, fit_theta

CROP = "soybean-foliar"  # D39 (1): a crop of its own
SYSTEM = "soybean-foliar"
ROOT = Path(__file__).resolve().parents[2]
OUT = ingest.BUILD / CROP
# The commit that set the rules below, before the module first ran on the real rows (D35). Filled in by the
# commit after it (a record, not a rule). The plan's section 3 choices were decided after that run (D39).
RULES_SET = (
    "commit e97721b (2026-12-18), before the module first ran on the real rows; the plan's section 3 choices "
    "were decided after the first fit and its refit on D38 had been seen (D39, the maintainer, 2026-12-19: "
    "every choice as run, and the default yield 55 bu/A in place of the plan's 60)"
)
# The data this fit was run on (a record for the report; the import is `pipeline/data/soybean-foliar/export.json`).
DATA = (
    "the 2026-12-19 export (the 2026-12-18 data with OxiDate's brand spelling; nothing else changed) with phase "
    "0 item 2 applied (2025's Badge is Badge SC, the generic Quilt's 2025 unit, "
    "OxiDate 2.0) and the treatment codes' rule (DI55: 2025 NC's Quilt Xcel at the generic's codes is the generic; "
    "2026 MS's 'Quilt' the generic; 2025 KY's OxiDate 5.0 its own product), imported after 5705454"
)

# D37: the log response ratio, the house practice; the proportional benefit is phase 2's challenger.
SCALE = "log"
RESPONSE = (
    "yield_benefit = ln(treated / check yield), the log response ratio (D37, the incumbent; the proportional "
    "benefit is the challenger, decided by validate --compare-scales); benefit_proportion = "
    "(treated − check) / check beside it"
)
# Pressure classes on the main foliar disease's non-treated severity (%): corn's cuts and labels (D39 (2); the
# class names still Q6's). On the 2026-12-18 export the classes hold 35, 24, 24 and 16 trials.
CLASS_CUTS = [1.0, 5.0, 20.0]
CLASS_LABELS = ["None or trace (under 1%)", "Low (1–5%)", "Moderate (5–20%)", "High (20% or more)"]
PLAIN_METHODS = {"", "foliar", "ground", "aerial", "chemigation"}  # broadcast sprays: not in the name
STAGE_ALIASES = {"planting": "at planting"}
UNIT_TO_LABEL = {
    ("oz/A", "lb/A"): 1 / 16,
    ("lb/A", "oz/A"): 16.0,
    ("fl oz/A", "pt/A"): 1 / 16,
    ("pt/A", "fl oz/A"): 16.0,
    ("fl oz/A", "qt/A"): 1 / 32,
}
RATE_TOL = 0.01  # white mold's: a rate within 1% of a bound is on the label
# Generics grouped by their active ingredients (`pipeline.fit.products`, shared with corn): the maintainer,
# 2026-12-18, after the first run had left every generic out (a rule change after a result).
GENERICS_RULE = (
    f"{SHARED_GENERICS_RULE}. Here: every generic azoxystrobin + propiconazole (the protocol's 'generic "
    "Quilt': Tigris Azoxyprop, a generic of Quilt Xcel, AzoxyProp, Trevo P or unnamed) is 'Generic "
    "(azoxystrobin + propiconazole)'; branded Quilt Xcel and the old Quilt (discontinued; half Quilt Xcel's "
    "azoxystrobin) stay apart. Set after the first run had left every generic out (a rule change after a "
    "result)."
)
LEFT_OUT_TYPES = frozenset({"experimental"})  # and products the list does not have
CHLOROTHALONIL_720 = "chlorothalonil 720 (Echo/Equus)"
EQUIVALENTS = {"Echo 720": CHLOROTHALONIL_720, "Equus 720 SST": CHLOROTHALONIL_720}
EQUIVALENTS_RULE = (
    "products of the same active ingredient, concentration and formulation (equivalent generics, as the "
    "curation identifies them) pool under one name; each product's rate is still checked against its own "
    "label. Echo 720 and Equus 720 SST are each a chlorothalonil 720 SC by the 2022–23 cooperators' workbooks "
    "(DI54), so both are `chlorothalonil 720 (Echo/Equus)`. Set 2026-12-18 before the first fit."
)
NOT_RECORDED = "not recorded"
NONE_FOUND = ingest.NO_DISEASE  # the main disease of a trial with every foliar severity 0
ODD_TRIAL = "2024_MS_Stoneville"  # DI46: +42% at 13–21 bu/A; kept (D39 (4)), a sensitivity fit without it
LD_DISEASES = ("frogeye leaf spot", "Septoria brown spot")  # the plan authors' measure (FLS + SBS)
# Regions: corn's North/South split (`corn.SOUTH`) and the statistics plan's three (`explore/state_region.py`)
SOUTH = frozenset({"AL", "AR", "LA", "MS", "TN", "TX", "NC", "VA", "KY"})
PLAN_SOUTH = frozenset({"AL", "AR", "LA", "MS", "TX"})
PLAN_MID = frozenset({"DE", "KS", "KY", "MO", "NC", "OK", "TN", "VA"})

# The defaults (D39 (5)): yield 55 bu/A, as white mold's (Q8b; the plan's 60 changed: a grower's yield doesn't
# depend on the disease; the non-treated trial mean is about 57), white mold's price ($12/bu, until Q11) and
# application cost ($10/acre, params/soybean.json). No product costs in the fit: they enter at publish (D39
# (6)), so every program's product cost is null here.
DEFAULTS_ECON = {"yield": 55.0, "price": 12.0, "application_cost": 10.0}
# The yield-level moderator's centring (log of the unit's mean yield / this), white mold's: a reference level for
# the moderator's coefficient, not the default yield, so it stays at the value the rules were set with (D39's
# 55 bu/A is the economic default only). Moving it shifts the log by a constant: the intercept variant absorbs
# that exactly; the slope variant's product with the raw disease difference is not the form's (log damage)
# disease term, so it would move that variant's fit slightly.
YIELD_CENTRE = 60.0
ECON = response.Econ.from_defaults(
    DEFAULTS_ECON["yield"], DEFAULTS_ECON["price"], DEFAULTS_ECON["application_cost"], {}, SCALE
)  # threshold: response.MATERIAL_MIN ($2/acre); the calibration floor $2 / $660 = 0.30 points
MATERIAL_PRICING = (
    "No product has a price yet. Materiality (`response.MATERIAL_RULE`) has two clauses: the median |Δ "
    "expected net| reaches the threshold, or 'pays or not' flips in 10% of cells. The first needs no cost "
    "(Δ net = revenue × Δ expected benefit), so every fitted program enters at its applications × the $10 "
    "application cost (its product cost unknown), the threshold is the $2/acre floor (`response."
    "MATERIAL_MIN`, as `Econ.from_defaults` gives without costs), and the first clause decides. The flip "
    "clause depends on the cost, so at application-only costs it is reported, not counted, until prices "
    "arrive (`rejudge`). Set 2026-12-18 before the first fit."
)

# Constant grids, stated before the fits (corn's and white mold's, 2026-12-12)
SATURATIONS = (0.1, 0.2, 0.3, 0.5, 1.0, 2.0)  # disease difference (proportion) where tanh levels off
LEVEL_KS = (1.0, 2.5, 5.0, 10.0, 20.0, 40.0)  # non-treated severity (%) of a smooth severity level's bend
DAMAGE_KS = (2.5, 5.0, 10.0, 20.0, 50.0, 100.0)  # severity (%) of the log damage scale's bend
# The realism sweep's severity range: % leaf area as corn's, so corn's published range (0–50%). On the
# 2026-12-18 export the trials' non-treated severity has a 95th percentile of 42% and two trials above 50%
# (62.5%, 82.5%): the range stops where the data thin out, as corn's and white mold's (D15).
RANGES = {"severity": (0.0, 50.0)}
# The other inputs' values in the realism sweeps (only severity enters the benefit, so these do not change
# the checks); not the published defaults, which the publish step sets.
DEFAULTS = {"severity": 10.0, **DEFAULTS_ECON}

# D30's structure, the pre-registered challenger: a random slope on the disease term by site.
SLOPES: tuple[tuple[str, str], ...] = (("site", "disease_diff"),)
SITE_SLOPE_P = 0.05
SITE_SLOPE_RULE = (
    "a random slope on the disease term by site (D30's structure, `SLOPES`) against the structure without "
    "it, on the chosen form, both by REML. D30's order: first the diagnostic, CR2 / model SE of the fixed "
    "terms clustered by trial, year and site on each structure's own V (`robust.cr2`; a ratio well above 1 "
    "flags missing structure); then adopted when both the REML criterion improves with the boundary LRT p < "
    "0.05 (a 50:50 mixture of χ²₀ and χ²₁) and the leave-site-out log score (the arbiter for a site-level "
    "term, D35 R2) gains at least 2 paired SE. Leave-trial-out (D30's arbiter for corn) is reported beside it; "
    "the leave-one-year-out reliability waits on phase 2. Set 2026-12-18 before the first fit."
)

INOCULATION_RULE = (
    "inoculated trials (the export's `inoculated` = Yes: 13 of 100, IA Ames, KY Princeton, MI Lansing and "
    "2026 NY Geneva) as an adjustment term of the chosen form (D35's tiered rule, `response.TIERED_RULE"
    "['adjustment']`, as amended by Q19), fitted on the published structure: an intercept shift, or an "
    "intercept and disease-slope shift. A grower's field is naturally infected, so the term is served at 0. "
    "Adopted when its estimate is clear (Wald p < 0.0455), its materiality reported; the intercept variant "
    "unless the slope shift is clear on its own. The fit on the naturally infected trials only is a "
    "sensitivity. Corn's rule (`corn.INOCULATION_RULE`), set for this crop 2026-12-18 before the first fit."
)
NUISANCE = {  # nuisance columns from the rows (the API evaluates them at 0)
    "inoculated": lambda r: r["inoculated"].to_numpy(float),
    "inoculated × disease_diff": lambda r: (r["inoculated"] * r["disease_diff"]).to_numpy(float),
}
INOCULATION_TESTS = {
    "inoculated (intercept)": ["inoculated"],
    "inoculated (intercept and slope)": ["inoculated", "inoculated × disease_diff"],
}
SENSITIVITY = {
    "without the trials on inferred severity scales (DI51)": "class_scale",
    "without the 'none found' trials": "none_found",
    "FLS + SBS in place of the main disease (the plan's measure)": "ld",
    "without 2024 MS Stoneville (DI46)": "odd",
    "naturally infected trials only": "natural",
}
SENSITIVITY_POINTS = (0.0, 2.5, 10.0, 30.0)  # non-treated severity (%) for the sensitivity fits' benefits
LEGACY_APP: dict[str, str] = {}  # no legacy app for this crop
Z95 = checks.Z95


# ── annotation from the export ──


def _rate_status(product: str, rate: str, unit: str, labels: pd.DataFrame) -> tuple[str, str]:
    """('on', '') | ('off', why) | ('unknown', why) | ('unchecked', why) for one product's rate."""
    if product not in labels.index:
        return "unchecked", f"{product}: no soybean label range"
    lab = labels.loc[product]
    try:
        r = float(rate)
    except ValueError:
        return "unknown", f"{product}: rate not recorded"
    lo, hi, lunit = lab["rate_min"], lab["rate_max"], lab["rate_unit"]
    factor = 1.0 if unit == lunit else UNIT_TO_LABEL.get((unit, lunit))
    try:
        lo, hi = float(lo), float(hi)
    except ValueError:
        factor = None
    if factor is None:
        return "unchecked", f"{product}: {rate} {unit or '(no unit)'} vs label {lo}–{hi} {lunit}"
    v = r * factor
    if v < lo * (1 - RATE_TOL) or v > hi * (1 + RATE_TOL):
        return "off", f"{product} {rate} {unit} (label {lo:g}–{hi:g} {lunit})"
    return "on", ""


ORDER = {"off": 3, "unknown": 2, "unchecked": 1, "on": 0}


def annotate(df: pd.DataFrame, export: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Adds to the ingested rows what the classification needs from the export: `rate_status` (worst over
    the products: off > unknown > unchecked > on), `rate_note`, `adjuvants` (the product list's, ';'-joined)
    and `unidentified` (the treatment's products that are experimental or not in the product list,
    ';'-joined)."""
    tr = export["treatments"].fillna("").astype(str)
    labels = export["label-rates"]
    labels = labels[labels["crop"] == "soybean"].set_index("product")
    types = dict(zip(export["products"]["product"], export["products"]["type"], strict=True))
    adjuvants = {p for p, t in types.items() if t == "adjuvant"}
    out = {}
    for (trial, trt), g in tr.groupby(["trial_id", "trt"], sort=False):
        g = g[g["product"] != "Nontreated"]
        statuses = [
            _rate_status(p, r, u, labels)
            for p, r, u in zip(g["product"], g["rate"], g["rate_unit"], strict=True)
            if p not in adjuvants
        ]
        worst = max(statuses, key=lambda s: ORDER[s[0]], default=("on", ""))
        odd = sorted(
            {p for p in g["product"] if p and p != NOT_RECORDED and types.get(p) in (None, *LEFT_OUT_TYPES)}
        )
        out[(trial, trt)] = {
            "rate_status": worst[0],
            "rate_note": "; ".join(s[1] for s in statuses if s[0] == worst[0] and s[1]),
            "unidentified": ";".join(odd),
        }
    ann = pd.DataFrame.from_dict(out, orient="index")
    ann.index = pd.MultiIndex.from_tuples(ann.index, names=["trial_id", "trt"])
    keys = pd.MultiIndex.from_frame(df[["trial_id", "trt"]].astype(str))
    a = ann.reindex(keys)
    return df.assign(
        rate_status=a["rate_status"].fillna("on").to_numpy(),
        rate_note=a["rate_note"].fillna("").to_numpy(),
        unidentified=a["unidentified"].fillna("").to_numpy(),
        adjuvants=";".join(sorted(adjuvants)),
    )


# ── classification ──


def _split_stage(timing: str) -> tuple[str, str]:
    """'planting [2x0]' → ('planting', '2x0')."""
    m = re.fullmatch(r"\s*(.*?)\s*(?:\[(.*)\])?\s*", timing)
    return (m.group(1), m.group(2) or "") if m else (timing.strip(), "")


def _products(app: str, adjuvants: set[str]) -> str:
    """One application's products as published: adjuvants dropped, generics grouped by their ingredients,
    equivalent generics pooled."""
    parts = [p.strip() for p in app.split(" + ")]
    return " + ".join(published_name(EQUIVALENTS.get(p, p)) for p in parts if p not in adjuvants)


def classify(row: pd.Series) -> str | Skip:
    """The published program a row belongs to, or why it is left out (module docstring; D14)."""
    if pd.isna(row["yield_treated"]) or pd.isna(row["yield_check"]):
        return Skip("no yield")
    if pd.isna(row["severity_treated"]) or pd.isna(row["severity_check"]):
        return Skip("no foliar severity in the trial (or for this treatment)")
    products = str(row["products"]).split(" fb ")
    listed = [p.strip() for app in products for p in app.split(" + ")]
    if NOT_RECORDED in listed:
        return Skip("products not recorded (F9)")
    if any(is_generic(p) and generic_name(p) is None for p in listed):
        return Skip("generic product without its active ingredients (GENERICS_RULE)")
    if str(row.get("unidentified", "") or ""):
        return Skip(
            f"product experimental or not identified in the product list (DI43, F5): {row['unidentified']}"
        )
    timings = str(row["timing"]).split(" fb ")
    methods = str(row["methods"] if pd.notna(row["methods"]) else "").split(" fb ")
    if len(products) != len(timings):
        return Skip("products and timings do not line up")
    methods += [""] * (len(timings) - len(methods))
    stages, kinds = [], []
    for t, m in zip(timings, methods, strict=True):
        stage, bracket = _split_stage(t)
        if stage in ("?", ""):
            return Skip("growth stage not recorded")
        method = (bracket or m).strip()
        stages.append(STAGE_ALIASES.get(stage, stage))
        kinds.append("" if method in PLAIN_METHODS else method)
    if row.get("rate_status") == "off":
        return Skip("rate outside the soybean label range")
    adjuvants = set(filter(None, str(row.get("adjuvants", "") or "").split(";")))
    names = [_products(p, adjuvants) for p in products]
    if not all(names):
        return Skip("adjuvant only")
    apps = [s + (f" ({k})" if k else "") for s, k in zip(stages, kinds, strict=True)]
    if len(set(names)) == 1:
        return f"{names[0]} @ {' fb '.join(apps)}"
    return " fb ".join(f"{n} @ {a}" for n, a in zip(names, apps, strict=True))


# ── rows ──


NEGATIVE_REASON = (
    "negative-control screen: the trial's additive or nutrient treatments differ from its check by more "
    "than 3 SE (prepare.NEGATIVE_RULE, DI38)"
)


def negative_controls(df: pd.DataFrame | None = None, export: dict | None = None) -> pd.DataFrame:
    """The negative-control screen (`prepare.NEGATIVE_RULE`, D21) over every ingested treatment."""
    df = ingest.load(CROP) if df is None else df
    export = ingest.read_export(SYSTEM)[0] if export is None else export
    types = dict(zip(export["products"]["product"], export["products"]["type"], strict=True))
    return prepare.negative_controls(df, types)


def load_rows(df: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(kept rows with `published`, left-out counts by reason) from the ingested table (or `df`, the same
    table with another severity measure); a trial the negative-control screen flags is left out whole."""
    df = ingest.load(CROP) if df is None else df
    export, _ = ingest.read_export(SYSTEM)
    nc = negative_controls(df, export)
    flagged = set(nc.loc[nc["flagged"], "trial_id"])

    def classify_screened(row: pd.Series) -> str | Skip:
        return Skip(NEGATIVE_REASON) if row["trial_id"] in flagged else classify(row)

    return prepare.assign(annotate(df, export), classify_screened)


def region3(state: pd.Series) -> np.ndarray:
    """The statistics plan's South / Mid / North."""
    return np.where(state.isin(PLAN_SOUTH), "South", np.where(state.isin(PLAN_MID), "Mid", "North"))


def add_moderators(rows: pd.DataFrame, export: dict[str, pd.DataFrame] | None = None) -> pd.DataFrame:
    """Adds `region` (corn's split: South, `SOUTH`; else North), `region3` (the plan's three), `irrigated`
    (Yes / No / unknown), `inoculated` (1.0 / 0.0) and `disease` (the trial's main foliar disease, ingest's
    `severity_source`)."""
    export = ingest.read_export(SYSTEM)[0] if export is None else export
    t = export["trials"].set_index("trial_id")
    inoc = t["inoculated"].astype(str).str.lower().eq("yes")
    return rows.assign(
        region=np.where(rows["state"].isin(SOUTH), "South", "North"),
        region3=region3(rows["state"]),
        irrigated=rows["trial_id"].map(t["irrigated"]).fillna("unknown").astype(str),
        inoculated=rows["trial_id"].map(inoc).fillna(False).astype(float),
        disease=rows["severity_source"].fillna("unknown").astype(str),
    )


def fit_rows(
    scale: str = SCALE, df: pd.DataFrame | None = None, published: list[str] | None = None
) -> pd.DataFrame:
    """The fit's rows: D14's published programs (or `published`), the screen applied, moderators added, the
    response on `scale` (`prepare.on_scale`); observed severities as recorded (`pm.fit` replaces them)."""
    kept, _ = load_rows(df)
    kept = prepare.responses(kept)
    if published is None:
        data = prepare.describe(
            kept, inputs=("severity_check", "yield_check", "disease_diff", "yield_benefit")
        )
        published = list(data.index[data["publish"]])
    rows = kept[kept["published"].isin(published)].reset_index(drop=True)
    return prepare.on_scale(add_moderators(rows), scale)


# ── the published model on given rows (D21: callable on any subset, for validation) ──


def spec(
    form: response.Form,
    nuisance: list[str] | tuple[str, ...] = (),
    scale: str = SCALE,
    slopes: tuple[tuple[str, str], ...] = (),
) -> pm.Spec:
    """The crop's frozen rules for `pm.fit`: θ from the rows (pooled ratio of sums), the API's covariate,
    `form` with the `nuisance` columns (evaluated at 0 by the API), program deviations on the form's random
    terms (diagonal G), the random `slopes` (D30's site slope if adopted), the pressure classes, the rows'
    response `scale`."""
    nuisance = list(nuisance)

    def design(r: pd.DataFrame) -> pd.DataFrame:
        X = form.columns(r)
        for c in nuisance:
            X[c] = NUISANCE[c](r) if "inoculated" in r else 0.0
        return X

    def frame(program: str, inputs: pd.DataFrame) -> pd.DataFrame:
        return yield_model.api_frame(program, inputs).assign(inoculated=0.0)

    fb = yield_model.form_block(form, "%", "")
    names = set(fb["terms"])
    return pm.Spec(
        CROP, lambda r: {"severity": fit_theta(r, program="published")}, yield_model.api_covariates, design,
        frame, list(form.random), fb["terms"], CLASS_CUTS, CLASS_LABELS, nuisance=nuisance,
        zero=fb["fixed_at_zero"], form=form, form_spec=response.form_spec(form),
        slopes=tuple((g, c) for g, c in slopes if c in names), scale=scale,
    )  # fmt: skip


def _fit_json() -> dict:
    return json.loads((OUT / "fit.json").read_text())


def published_model(
    rows: pd.DataFrame | None = None,
    form_spec: dict | None = None,
    nuisance: list[str] | None = None,
    gradients: bool = True,
    scale: str = SCALE,
    slopes: tuple[tuple[str, str], ...] | None = None,
) -> pm.Published:
    """The published model on `rows` (default every fit row, `fit_rows`, on `scale`), with the form, nuisance
    terms and random slopes of fit.json (the rules as frozen by the last full run) unless given."""
    if form_spec is None or nuisance is None or slopes is None:
        form = _fit_json()["model"]["form"]
        form_spec = form_spec or form["spec"]
        nuisance = form.get("nuisance", []) if nuisance is None else nuisance
        slopes = tuple(tuple(s) for s in form.get("slopes", [])) if slopes is None else slopes
    rows = fit_rows(scale) if rows is None else rows
    return pm.fit(
        spec(response.form_from_spec(form_spec), nuisance, scale, slopes), rows, gradients=gradients
    )


# ── the form (D16 step 2, `response.RULE`) ──


def study(rows: pd.DataFrame, theta: pd.Series, econ: response.Econ) -> response.Study:
    """Weights, the response forms with their realism and calibration, pressure classes (`response.study`,
    `response.RULE`); the tests run after, on the published structure (`tests`)."""
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    api = yield_model.api(theta)
    rspec = response.realism_spec(rows, theta, RANGES, DEFAULTS)
    cl = response.pressure_classes(rows, CLASS_CUTS, CLASS_LABELS)
    reps = dict(zip(cl.labels, cl.representative, strict=True))
    notes = []
    _, cls, merged = response.monotone_step(rows, CLASS_CUTS, S)
    notes += [f"monotone step from {CLASS_CUTS}: {n}" for n in merged]
    pos = rows.loc[rows["disease_diff"] > 0, "disease_diff"]
    knots = np.round(np.quantile(pos, [0.5, 0.75, 0.9, 0.95, 0.99]), 3)
    prof = response.profile_knot(rows, knots, S)
    knot = float(prof.loc[prof["ml"].idxmin(), "knot"])
    notes.append(
        "hinge knot (inadmissible, a reference) by ML profile over "
        + ", ".join(f"{k:g} ({m:.1f})" for k, m in zip(prof["knot"], prof["ml"], strict=True))
        + f": {knot:g}" + (" (the largest tried: no levelling off)" if knot == knots.max() else "")
    )  # fmt: skip
    smooth, snotes = response.smooth_forms(rows, S, rspec, api, reps, SATURATIONS, LEVEL_KS, DAMAGE_KS, "%")
    notes += snotes
    forms = {
        "linear in disease_diff": (response.linear_form(), 0),
        "through the origin": (response.origin_form(), 0),
        **smooth,
        f"hinge: levels off at disease_diff {knot:g}": (response.hinge_form(knot), 1),
        f"step at {', '.join(f'{c:g}' for c in cls)}% (monotone)": (response.step_form(cls), 0),
        f"step at {', '.join(f'{c:g}' for c in cls)}% + disease_diff": (
            response.step_form(cls, plus="disease_diff"), 0),
    }  # fmt: skip
    st = response.study(
        rows, forms, "linear in disease_diff", {}, CLASS_CUTS, CLASS_LABELS, api, spec=rspec, econ=econ,
        scale=SCALE,
    )  # fmt: skip
    trial_sev = rows.groupby("trial_id")["severity_check"].transform("mean")
    st.leverage = response.leverage(
        rows, st.forms_by_name[st.chosen], st.form_fits[st.chosen],
        {"trials over 50%": (trial_sev > 50).to_numpy(), "trials over 20%": (trial_sev > 20).to_numpy()},
        {f"{s:g}%": s for s in (0, 1, 2.5, 10, 30, 50)},
    )  # fmt: skip
    st.notes = notes + st.notes
    return st


def material_econ(rows: pd.DataFrame) -> response.Econ:
    """`MATERIAL_PRICING`: every fitted program at its applications × the application cost, the $2/acre
    threshold, the default revenue."""
    apps = rows.groupby("published")["applications"].max().astype(int)
    costs = {p: DEFAULTS_ECON["application_cost"] * int(n) for p, n in apps.items()}
    return response.Econ(costs, ECON.revenue, ECON.threshold, SCALE)


# ── the site slope (D30's structure, `SITE_SLOPE_RULE`) ──


def mixture_p(delta: float, k: int = 1) -> float:
    """Boundary LRT p for k added variances, each a 50:50 χ²₀:χ²₁."""
    if delta <= 0:
        return 1.0
    from scipy.stats import binom

    w = binom.pmf(np.arange(k + 1), k, 0.5)
    return float(sum(w[j] * chi2.sf(delta, j) for j in range(1, k + 1)))


def cr2_ratios(f, rows: pd.DataFrame) -> pd.DataFrame:
    """Per fixed term and clustering (trial, year, site): CR2 / model SE and the CR2 Satterthwaite df, on the
    fit's own marginal covariance (`robust.cr2`)."""
    V = f.marginal_cov()
    out = []
    for cl, lab in robust.clusters(rows).items():
        rb = robust.cr2(f.X, f.y, V, lab)
        for i, t in enumerate(f.fixed):
            e = np.eye(len(f.fixed))[i]
            out.append({"clustering": cl, "term": t, "clusters": rb.clusters,
                        "cr2_over_model": float(np.sqrt(rb.cov_cr2[i, i] / rb.cov_model[i, i])),
                        "df": rb.df(e)})  # fmt: skip
    return pd.DataFrame(out)


def site_slope(rows: pd.DataFrame, form: response.Form, S, extra: dict | None = None) -> dict:
    """`SITE_SLOPE_RULE` on `form`: both structures by REML, the boundary LRT, leave-site-out and
    leave-trial-out against the structure without the slope, CR2 ratios on each, the slope's SD, the verdict."""
    labels = prepare.random_groups(rows, drop=False)
    sl = {pm.slope_name(g, c): (labels[g], c) for g, c in SLOPES}
    base = response.fit_form(rows, form, S, extra=extra)
    chal = response.fit_form(rows, form, S, extra=extra, slopes=sl)
    delta = float(base.reml - chal.reml)
    p = mixture_p(delta, len(SLOPES))
    site_lab = response.arbiter_labels(rows, "site")
    ls = response.loto(chal, site_lab).diff(response.loto(base, site_lab))
    lt = response.loto(chal).diff(response.loto(base))
    adopted = bool(p < SITE_SLOPE_P and ls[0] >= response.TIE_SE * ls[1])
    se = lambda f, t: float(np.sqrt(f.cov_beta.loc[t, t]))  # noqa: E731
    return {
        "rule": SITE_SLOPE_RULE,
        "reml_without": float(base.reml),
        "reml_with": float(chal.reml),
        "delta_reml": delta,
        "p_boundary": p,
        "slope_sd": {k: float(np.sqrt(v)) for k, v in chal.slope_var.items()},
        "leave_site_out": {"gain": ls[0], "se": ls[1], "unscored": ls[2]},
        "leave_trial_out": {"gain": lt[0], "se": lt[1], "unscored": lt[2]},
        "beta_without": {t: (float(base.beta[t]), se(base, t)) for t in base.fixed},
        "beta_with": {t: (float(chal.beta[t]), se(chal, t)) for t in chal.fixed},
        "field_sd_without": float(base.field_sd),
        "field_sd_with": float(chal.field_sd),
        "cr2_without": cr2_ratios(base, rows),
        "cr2_with": cr2_ratios(chal, rows),
        "adopted": adopted,
        "why": (
            f"REML Δ {delta:+.2f} (boundary p {p:.3g}, {'met' if p < SITE_SLOPE_P else 'not met'} at "
            f"{SITE_SLOPE_P}); leave-site-out {ls[0]:+.2f} ± {ls[1]:.2f} ("
            f"{'met' if ls[0] >= response.TIE_SE * ls[1] else 'not met'} at 2 SE); leave-trial-out "
            f"{lt[0]:+.2f} ± {lt[1]:.2f} (reported)"
        ),
    }


# ── the tests (D35's tiered rule) ──


def tests(rows: pd.DataFrame) -> dict[str, response.Test]:
    """{name: Test} under `response.TIERED_RULE` (module docstring): moderators a grower could supply
    (state, region, irrigation, yield level; categorical ones partially pooled), the main disease and year
    (reported), the inoculation adjustment (`INOCULATION_RULE`)."""
    dd = "disease_diff"
    ly = np.log(prepare.unit_mean_yield(rows) / YIELD_CENTRE)
    rt = response.Test

    def yield_level(slope: bool):
        def build(r: pd.DataFrame) -> dict[str, np.ndarray]:
            x = r["log_yield_level"].to_numpy(float)
            return {"log_yield": x} | ({"log_yield × dd": x * r[dd].to_numpy(float)} if slope else {})

        return rt(build(rows.assign(log_yield_level=ly)), build=build, family="yield level",
                  values={"log_yield_level": ly})  # fmt: skip

    out = {
        "state (intercept)": response.pooled(rows, "state", level="state", family="state"),
        "region, North/South (intercept)": response.pooled(rows, "region", level="region", family="region"),
        "region, North/South (intercept and slope)": response.pooled(
            rows, "region", dd, level="region", family="region"),
        "region, South/Mid/North (intercept)": response.pooled(rows, "region3", level="region", family="region"),
        "region, South/Mid/North (intercept and slope)": response.pooled(
            rows, "region3", dd, level="region", family="region"),
        "irrigation (intercept)": response.pooled(rows, "irrigated", level="site", family="irrigation"),
        "irrigation (intercept and slope)": response.pooled(
            rows, "irrigated", dd, level="site", family="irrigation"),
        "yield level (log of the unit's mean yield / 60 bu/A)": yield_level(False),
        "yield level, intercept and slope": yield_level(True),
        "main disease (intercept, reported)": response.pooled(
            rows, "disease", kind="reported", askable=False, family="disease"),
        "year (intercept, reported only)": rt(
            response.indicators(rows["year"].astype(int).astype(str), "2022", "year: "), kind="reported",
            askable=False),
    }  # fmt: skip
    for name, cols in INOCULATION_TESTS.items():
        out[name] = rt({c: NUISANCE[c](rows) for c in cols}, kind="adjustment", family="inoculated")
    return out


def rejudge(t: pd.DataFrame, detail: dict[str, dict], tests_: dict[str, response.Test]) -> pd.DataFrame:
    """`MATERIAL_PRICING`: each moderator's verdict again with materiality on the |Δ net| clause alone (the
    flip share at application-only costs reported, not counted), and the adoptions redone as
    `response.moderators` does them (adjustments: unchanged, materiality is reported for them)."""
    t = t.copy()
    if t.empty:
        return t
    fam = pd.Series({k: v.family or k for k, v in tests_.items()})
    sizes = fam.value_counts()
    for i, r in t.iterrows():
        name = r["moderator"]
        d = detail[name]
        m = d.get("materiality")
        if m is not None:
            m = replace(m, material=bool(m.median_dnet >= m.threshold))
            d = {**d, "materiality": m}
            detail[name]["materiality"] = m
        ok, why = response.verdict(name, tests_[name], d, int(sizes[fam[name]]))
        t.loc[i, "material"] = None if m is None else m.material
        t.loc[i, "passes"] = ok
        t.loc[i, "why"] = why + ("; flip share at application-only costs reported, not counted" if m else "")
    t["adopted"] = False
    for _, g in t[t["passes"].astype(bool)].groupby("family"):
        if set(g["kind"]) == {"adjustment"}:
            pick = response.nested_pick(g.sort_values("terms")["moderator"].tolist(), tests_, detail)
            t.loc[t["moderator"] == pick, "adopted"] = True
        else:
            t.loc[g["loto_gain"].idxmax(), "adopted"] = True
    return t


# ── the sensitivity fits ──


def ld_severity(ratings: pd.DataFrame, plots: pd.DataFrame) -> pd.DataFrame:
    """The statistics plan's leaf disease per plot (%): frogeye leaf spot + Septoria brown spot severity,
    each read as `ingest.corn_ratings` reads a disease (as `explore/theta_pressure.ld_severity`)."""
    r = ratings[(ratings["rating"] == "Foliar disease") & (ratings["measure"] == "severity_pct")].copy()
    r = r[r["disease"].isin(LD_DISEASES)]
    r["measure"] = "whole_plot"
    per = ingest.corn_ratings(r)
    out = per.groupby(["trial_id", "plot"], as_index=False)["value"].sum()
    return out.assign(harvest="1", source="FLS + SBS")[["trial_id", "plot", "harvest", "value", "source"]]


@contextmanager
def _severity(fn) -> Iterator[None]:
    old = ingest.SEVERITY[CROP]
    ingest.SEVERITY[CROP] = fn
    try:
        yield
    finally:
        ingest.SEVERITY[CROP] = old


def ld_table() -> pd.DataFrame:
    """The ingested table with FLS + SBS as the severity (ingest's rules otherwise), in memory only."""
    with _severity(ld_severity):
        rows, _, _ = ingest.ingest(ingest.CROPS[CROP])
    return rows


def benefits_at(pub: pm.Published, points=SENSITIVITY_POINTS) -> dict[str, float]:
    """Median over programs of the expected proportional benefit the API would serve (the lognormal mean
    over the coefficients', θ's and the field's variance on the log scale) at each non-treated severity."""
    out = {}
    for s in points:
        v = []
        for p in pub.programs:
            pr = pub.predict(p, pd.DataFrame({"severity": [float(s)]})).iloc[0]
            var = pr["se"] ** 2 + pr["field_sd"] ** 2
            v.append(float(np.expm1(pr["benefit"] + var / 2)) if SCALE == "log" else float(pr["benefit"]))
        out[f"{s:g}%"] = float(np.median(v))
    return out


def sensitivity(
    rows: pd.DataFrame,
    form: response.Form,
    nuisance: list[str],
    slopes: tuple[tuple[str, str], ...],
    published: list[str],
    main: pm.Published,
) -> pd.DataFrame:
    """`SENSITIVITY`: the published structure refitted on each variant's rows (θ re-estimated; the naturally
    infected trials without the inoculation terms)."""

    def summary(name: str, pub: pm.Published, r: pd.DataFrame) -> dict:
        f = pub.fit
        return {
            "fit": name, "rows": f.n, "trials": int(r["trial_id"].nunique()), "programs": len(f.programs),
            **{t: float(f.beta[t]) for t in f.fixed if t in ("intercept", "disease_diff", "severity_level")},
            **{f"{t}_se": float(np.sqrt(f.cov_beta.loc[t, t])) for t in f.fixed
               if t in ("intercept", "disease_diff", "severity_level")},
            "field_sd": float(f.field_sd), "het_b": f.het_b,
            **{f"benefit at {k}": v for k, v in benefits_at(pub).items()},
        }  # fmt: skip

    out = [summary("published structure, all rows", main, rows)]
    scale_trials = set(ingest.class_scale_trials(CROP))
    for name, key in SENSITIVITY.items():
        if key == "ld":
            r = fit_rows(SCALE, ld_table(), published)
        elif key == "class_scale":
            r = rows[~rows["trial_id"].isin(scale_trials)]
        elif key == "none_found":
            r = rows[rows["severity_source"] != NONE_FOUND]
        elif key == "odd":
            r = rows[rows["trial_id"] != ODD_TRIAL]
        else:
            r = rows[rows["inoculated"] == 0]
        r = r.reset_index(drop=True)
        s = spec(form, nuisance if key != "natural" else [], SCALE, slopes)
        out.append(summary(name, pm.fit(s, r, gradients=False), r))
    return pd.DataFrame(out)


# ── economics and the sanity checks ──


def class_benefits(preds: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """Per program × class at the defaults (`DEFAULTS_ECON`, D39): the expected proportional benefit
    (`pm.class_expected`), in bu/A and $/A, and the product cost at which the expected net is 0."""
    y, rev = DEFAULTS_ECON["yield"], DEFAULTS_ECON["yield"] * DEFAULTS_ECON["price"]
    apps = rows.groupby("published")["applications"].max().astype(int)
    e = pm.class_expected(preds, SCALE).to_numpy(float)
    out = preds[["program", "class", "severity", "field_sd"]].assign(
        expected=e, bu_a=e * y, dollars_a=e * rev, applications=preds["program"].map(apps).to_numpy()
    )
    out["breakeven_product_cost"] = out["dollars_a"] - out["applications"] * DEFAULTS_ECON["application_cost"]
    return out


def raw_classes(rows: pd.DataFrame, preds_exp: pd.DataFrame) -> pd.DataFrame:
    """The sanity check: per class, the trials' raw mean proportional benefit (each trial's rows averaged,
    then the trials; and the median trial) beside the fit's median expected benefit over programs."""
    t = rows.groupby("trial_id").agg(sev=("severity_check", "mean"), b=("benefit_proportion", "mean"))
    t["class"] = np.asarray(CLASS_LABELS)[response.class_codes(t["sev"].to_numpy(), CLASS_CUTS)]
    g = t.groupby("class", sort=False)["b"]
    raw = pd.DataFrame({"trials": g.size(), "raw_mean": g.mean(), "raw_se": g.std(ddof=1) / np.sqrt(g.size()),
                        "raw_median": g.median()})  # fmt: skip
    fit = preds_exp.groupby("class", sort=False)["expected"].median().rename("fit_median_over_programs")
    return raw.join(fit).reindex(CLASS_LABELS).reset_index(names="class")


def outlier_flags(rows: pd.DataFrame) -> pd.DataFrame:
    """`build/soybean-foliar/outliers.csv` (`pipeline.outliers`), its plots flagged at |t| > 4 in the fit's
    trials, by measure (reported, never removed: D34)."""
    path = OUT / "outliers.csv"
    if not path.exists():
        return pd.DataFrame()
    o = pd.read_csv(path)
    o = o[(o["flag"].astype(str) == ">4") & o["trial_id"].isin(set(rows["trial_id"]))]
    return o[["trial_id", "plot", "trt", "program", "measure", "value", "fitted", "studentized", "unit_mse",
              "mse_without"]].sort_values(["measure", "trial_id"])  # fmt: skip


def program_table(fit, theta: ThetaFit, data: pd.DataFrame) -> pd.DataFrame:
    out = []
    for p in fit.programs:
        c = fit.coefficient_cov[p]
        b = fit.coefficients.loc[p]
        th = theta.table.loc[p]
        row = {"program": p, "trials": int(data.loc[p, "trials"]), "thin": bool(data.loc[p, "thin"])}
        for t in fit.fixed:
            row[f"{t} [95%]"] = yield_model.ci(b[t], np.sqrt(c.loc[t, t]))
        row["theta [95%]"] = (
            f"{th['theta']:.3f} [{np.exp(th['log_theta'] - Z95 * th['log_se']):.3f}, "
            f"{np.exp(th['log_theta'] + Z95 * th['log_se']):.3f}]"
        )
        row["theta_raw"] = th["theta_raw"]
        out.append(row)
    return pd.DataFrame(out)


# ── the run ──


def run() -> Path:
    t0 = time.time()
    notes: list[str] = []
    export, _ = ingest.read_export(SYSTEM)
    kept, left = load_rows()
    kept = prepare.responses(kept)
    inputs = ("severity_check", "yield_check", "disease_diff", "yield_benefit")
    data = prepare.describe(kept, inputs=inputs)
    published = list(data.index[data["publish"]])
    rows = kept[kept["published"].isin(published)].reset_index(drop=True)
    rows = prepare.on_scale(add_moderators(rows, export), SCALE)
    members = {p: sorted(g["program"].unique()) for p, g in kept.groupby("published")}

    th = fit_theta(rows, program="published")
    theta = th.table["theta"]
    nc = negative_controls()
    rows = yield_model.api_covariates(rows, theta)  # D21 fix 1 (observed kept as *_obs)
    econ_m = material_econ(rows)

    # the form (`response.RULE`), then D30's site slope on it, then the tests on the published structure
    st = study(rows, theta, econ_m)
    form = st.forms_by_name[st.chosen]
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    ss = site_slope(rows, form, S)
    slopes = SLOPES if ss["adopted"] else ()
    labels = prepare.random_groups(rows, drop=False)
    sl_kw = {pm.slope_name(g, c): (labels[g], c) for g, c in slopes} or None
    tst = tests(rows)
    mod_t, detail = response.moderators(rows, form, S, tst, st.context, slopes=sl_kw)
    mod_t = rejudge(mod_t, detail, tst)
    st.moderators, st.moderator_detail = mod_t, detail
    adj = mod_t[(mod_t["kind"] == "adjustment") & mod_t["adopted"]]
    nuisance = [] if adj.empty else INOCULATION_TESTS[str(adj["moderator"].iloc[0])]
    form_d = yield_model.form_block(
        form, "% leaf area, the main foliar disease (non-treated)", response.RULE, SCALE
    )
    form_d["nuisance"] = nuisance
    form_d["slopes"] = [list(s) for s in slopes]

    # the published model (`pm.fit`: diagonal G, heterogeneity a function of severity, θ's uncertainty)
    sp = spec(form, nuisance, SCALE, slopes)
    pub = pm.fit(sp, rows)
    fit, cov = pub.fit, "diagonal"
    if yield_model.boundary(fit):
        notes.append(f"Published fit at a boundary: {'; '.join(yield_model.boundary(fit))}.")
    un = response.fit_form(rows, form, S, cov="unstructured")
    if yield_model.boundary(un) or not un.converged:
        notes.append(
            "Unstructured program covariance at the boundary or not converged "
            f"({'; '.join(yield_model.boundary(un)) or 'did not converge'}): the diagonal G stands (both reported)."
        )
    else:
        notes.append(
            "The unstructured program covariance is identified (reported); the published G is diagonal."
        )
    lin = response.fit_form(rows, response.linear_form(), S)
    structures = pm.random_structures(pub)
    low_by_year, low_summary = pm.lowest_class_by_year(pub)
    api_cal = response.Api(yield_model.api_rows(theta), extra=lambda r: {c: NUISANCE[c](r) for c in nuisance})
    cal = response.calibration(
        fit, rows, api_cal.design(form, rows), CLASS_CUTS, CLASS_LABELS,
        floor=response.crop_calibration_floor(CROP, ECON), scale=SCALE,
    )  # fmt: skip
    preds_full = pm.class_predictions(pub)
    cb = class_benefits(preds_full, rows)
    preds = preds_full.drop(columns=["node_benefit", "node_sd"])
    diag = pm.diagnostics(pub, {}, ECON.revenue)  # no prices: the break-even calibration is empty
    reps = dict(zip(st.classes.labels, st.classes.representative, strict=True))
    real = st.spec.check(fit, form, yield_model.api(theta), reps)
    econ_inputs = {**DEFAULTS_ECON, "costs": "none yet (the price request is out): expected benefit only"}
    study_model, study_top = report.study_blocks(st, form_d, preds, None, econ_inputs, cal, None, real)

    # checks
    design = yield_model.make_design(theta, form, fit.fixed)
    sev_max = float(rows["severity_check"].max())
    grid = {"severity": np.unique(np.round(np.r_[np.linspace(0, sev_max, 19), 1, 5, 50], 2))}
    sw = checks.sweep(fit, design, grid, {"severity": DEFAULTS["severity"]})
    sg = checks.signs(fit, {"disease_diff": 1})
    flagged = sg[sg["against_common"] | sg["against_expected"]]
    lo = checks.losses(sw)
    rk = checks.ranks(sw)

    # sensitivity and the sanity checks
    sens = sensitivity(rows, form, nuisance, slopes, published, pub)
    raw = raw_classes(rows, cb)
    fsd = (
        cb.groupby("class", sort=False)["field_sd"].median().reindex(CLASS_LABELS).rename("field_sd_median")
        .to_frame()
        .assign(severity_median=pd.Series(dict(zip(pub.classes.labels, pub.classes.medians, strict=True))),
                field_sd_groupings=lambda d: fit.field_sd_at(d["severity_median"].to_numpy(float)))
        .reset_index(names="class")
    )  # fmt: skip
    outl = outlier_flags(rows)

    # outputs
    alternatives = {"meta, unstructured G (chosen form)": un, "meta, linear form, diagonal G": lin}
    checks_out = {"signs_flagged": flagged, "signs": sg, "losses": lo, "ranks": rk, "sweep": sw}
    sensitivity_out = {"fits": sens, "raw_classes": raw}
    ranges = response.observed_ranges(rows, {"severity": "severity_check", "yield": "yield_check"})
    program_extra = {
        p: {"observed_ranges": ranges.get(p), "applications": int(rows.loc[rows["published"] == p, "applications"].max())}
        for p in fit.programs
    }  # fmt: skip
    fj = report.payload(
        CROP, RESPONSE, fit, cov, th, data, members, left.reset_index(), checks_out, sensitivity_out, None,
        notes, model_extra={
            "covariance_choice": cov, "site_slope": ss,
            "random_structures": {"fits": structures, "lowest_class": low_summary,
                                  "lowest_class_by_year": low_by_year},
            "material_pricing": MATERIAL_PRICING, **study_model,
        },
        program_extra=program_extra,
        extra={"choices": CHOICES, "rules_set": RULES_SET, "data": DATA, "class_benefits": cb,
               "field_sd_by_class": fsd, "outlier_flags": outl, **study_top},
        alternatives=alternatives,
    )  # fmt: skip
    pm.add_to_fit_json(
        fj, pub, diag, nc,
        {"rule": INOCULATION_RULE, "tests": mod_t[mod_t["kind"] == "adjustment"], "adopted": nuisance},
    )  # fmt: skip
    fj["model"]["site_slope"] = report._clean(fj["model"]["site_slope"])
    sections = _sections(locals())
    sections = report.insert_after(
        sections, "The model",
        report.study_sections(st, _study_note(st, ss, mod_t), None, unit="%", cal=cal, real=real),
    )  # fmt: skip
    sections = {
        "Decisions (D39) and the rules": _decisions_text(),
        "What D21 changed": pm.d21_section(pub, diag, nc, mod_t[mod_t["kind"] == "adjustment"], nuisance,
                                           INOCULATION_RULE),
        "The intercept and the random structure": pm.structures_section(structures, low_by_year, low_summary),
        **sections,
    }  # fmt: skip
    out = report.write(CROP, fj, sections)
    kept.assign(in_fit=kept["published"].isin(published)).to_csv(out / "fit_rows.csv", index=False)
    print(f"{CROP}: {time.time() - t0:.0f} s")
    return out


CHOICES = {
    "status": (
        "decided: D39 (the maintainer, 2026-12-19; answers Q17; docs/plans/20261218-soybean-foliar-crop.md §3, "
        "every recommendation accepted, the default yield 55 bu/A), after the first fit had been seen"
    ),
    "crop_id": CROP,
    "pressure_input": "the main foliar disease's non-treated severity (%), corn's rule (ingest.soybean_foliar_severity)",
    "class_cuts": CLASS_CUTS,
    "programs": "D14's minimum after phase 0's product names (item 2 applied: Badge is Badge SC; the generics grouped)",
    "odd_trials": "no hand exclusions beyond the export's (D39 (4))",
    "defaults": DEFAULTS_ECON,
    "costs": "none in the fit (every product cost null): D39 (6)'s interim survey costs enter at publish",
}  # fmt: skip


def _decisions_text() -> str:
    d = DEFAULTS_ECON
    return (
        f"**Data:** {DATA}.\n\n"
        "**Decided (D39, the maintainer, 2026-12-19; answers Q17; `docs/plans/20261218-soybean-foliar-crop.md` "
        f"§3, every recommendation accepted), after the first fit had been seen:** the crop id `{CROP}`; the "
        "pressure input, the main foliar disease's non-treated severity (%); the classes "
        f"(corn's cuts {CLASS_CUTS}); the programs (D14's minimum after phase 0's names, item 2 applied: Badge is "
        "Badge SC, the generics grouped (`GENERICS_RULE`), after the first run); no hand exclusions beyond the "
        f"export's; the defaults ({d['yield']:g} bu/A in place of the plan's 60, ${d['price']:g}/bu, "
        f"${d['application_cost']:g}/acre per application); no product costs in the fit (D39's interim survey "
        "costs enter at publish).\n\n"
        f"**Rules set before the run** (D35's pre-registration): {RULES_SET}. The module docstring has every "
        "rule: the candidate forms and `response.RULE`; the scale (log, the incumbent; the proportional "
        "benefit is phase 2's challenger); the site slope (`SITE_SLOPE_RULE`); the tests under the tiered "
        "rule; the inoculation adjustment (`INOCULATION_RULE`); materiality without prices "
        "(`MATERIAL_PRICING`); the sensitivity fits. Changes after seeing results: none unless listed here.\n\n"
        f"- Equivalent generics: {EQUIVALENTS_RULE}\n- Generics grouped: {GENERICS_RULE}\n- Site slope: {SITE_SLOPE_RULE}\n- Inoculation: "
        f"{INOCULATION_RULE}\n- Materiality: {MATERIAL_PRICING}\n"
    )


def _study_note(st: response.Study, ss: dict, mod_t: pd.DataFrame) -> str:
    return (
        f"**Soybean foliar.** The form chosen by `response.RULE`: **{st.chosen}**. The tests below ran on the "
        f"published structure (the chosen form{', with the site slope' if ss['adopted'] else ''}), after the "
        f"form was chosen. Materiality: {MATERIAL_PRICING}\n"
    )


def _sections(v: dict) -> dict:
    kept, left, rows, data, fit = v["kept"], v["left"], v["rows"], v["data"], v["fit"]
    n_all = len(kept) + int(left["rows"].sum())
    rate = kept["rate_status"].value_counts()
    rs = kept[kept["rate_status"].isin(["unknown", "unchecked"])]
    cols = ["published", "rows", "trials", "years", "first_year", "last_year", "states", "severity_check_p50",
            "severity_check_max", "yield_check_p50", "publish", "thin"]  # fmt: skip
    tbl = data.reset_index()[cols]
    s = {}
    s["Data and exclusions"] = (
        f"{n_all} rows (trial × treatment, non-treated checks excluded); {len(kept)} rows from "
        f"{kept['trial_id'].nunique()} trials assigned to a program, {int(left['rows'].sum())} left out. The fit "
        f"uses the {len(rows)} rows of the {rows['published'].nunique()} programs that meet D14's minimum (≥5 "
        f"trials, ≥2 years), from {rows['trial_id'].nunique()} trials, {int(rows['year'].min())}–"
        f"{int(rows['year'].max())}, {rows['state'].nunique()} states.\n\n"
        f"Rates of the kept rows against the label: {rate.get('on', 0)} within, {rate.get('unknown', 0)} not "
        f"recorded, {rate.get('unchecked', 0)} not checkable (no soybean label range, or units the label can't "
        "be compared with: "
        f"{', '.join(sorted({n.split(':')[0] for x in rs['rate_note'] for n in x.split('; ') if n}))}). Kept, "
        "as nothing says they are off the label.\n\nLeft out:\n\n" + md_table(left.reset_index())
    )
    s["Programs"] = (
        "Published (≥5 trials and ≥2 years; `thin` under 10 trials):\n\n" + md_table(tbl[tbl["publish"]])
        + "\nNot published (below D14's minimum):\n\n" + md_table(tbl[~tbl["publish"]])
        + "\nThe ingest programs pooled into each (rates, labels) are `members` in fit.json; the rows are in "
        "fit_rows.csv.\n"
    )  # fmt: skip
    se = {t: float(np.sqrt(fit.cov_beta.loc[t, t])) for t in fit.fixed}
    s["The model"] = (
        f"ln(T / C) in the chosen form, **{v['form_d']['expression']}**, program random deviations on "
        f"{', '.join(fit.random)}, {prepare.RANDOM_WORDS}, residual heterogeneity scaled by severity (D21)"
        + (", and a random slope on the disease term by site (D30's structure, adopted by `SITE_SLOPE_RULE`)"
           if v["slopes"] else "")
        + (f"; adjustment terms served at 0: {', '.join(v['nuisance'])}" if v["nuisance"] else "")
        + ".\n\n" + "".join(f"- {n}\n" for n in v["notes"])
        + "- β: " + ", ".join(f"{t} {yield_model.ci(fit.beta[t], se[t])}" for t in fit.fixed)
        + "; program SDs " + ", ".join(f"{t} {np.sqrt(fit.program_cov.loc[t, t]):.4f}" for t in fit.random)
        + f"; field SD {fit.field_sd:.4f} at the mean severity, {fit.field_sd_zero:.4f} at 0; severity slope b "
        f"{fit.het_b:.3f}.\n" + report.model_text(fit, None) + f"- n {fit.n}, REML criterion {fit.reml:.2f}.\n"
    )  # fmt: skip
    ss = v["ss"]
    s["The site slope (D30's structure, pre-registered challenger)"] = (
        f"Rule (`SITE_SLOPE_RULE`): {SITE_SLOPE_RULE}\n\n**{'Adopted' if ss['adopted'] else 'Not adopted'}**: "
        f"{ss['why']}. Slope SD {', '.join(f'{k} {x:.3f}' for k, x in ss['slope_sd'].items())}; field SD "
        f"{ss['field_sd_without']:.4f} without, {ss['field_sd_with']:.4f} with.\n\n"
        "β without and with (estimate, SE):\n\n"
        + md_table(pd.DataFrame({"without": ss["beta_without"], "with": ss["beta_with"]}).reset_index(names="term"))
        + "\nCR2 / model SE (Satterthwaite df), without the slope:\n\n" + md_table(ss["cr2_without"], 3)
        + "\nWith the slope:\n\n" + md_table(ss["cr2_with"], 3)
    )  # fmt: skip
    s["Per-program coefficients and θ"] = (
        f"θ: Σ treated / Σ check severity over rows with check > 0, trial-clustered SE, pooled on the log scale "
        f"(μ = {v['th'].mu:.3f} ± {v['th'].mu_se:.3f}, τ = {v['th'].tau:.3f}). " + " ".join(v["th"].notes)
        + "\n\n" + md_table(program_table(fit, v["th"], data))
    )  # fmt: skip
    fsd = v["fsd"]
    s["Field SD by class"] = (
        "Per class: the median severity of its trials, the field SD of the groupings and residual at it "
        "(`field_sd_at`), and the median over programs of the predictive field SD the API would use "
        "(the class's severities, with the site slope's part if adopted), on the log scale:\n\n"
        + md_table(fsd, 3)
    )
    cb = v["cb"]
    pv = cb.pivot(index="program", columns="class", values="dollars_a")[CLASS_LABELS].reset_index()
    pvb = cb.pivot(index="program", columns="class", values="bu_a")[CLASS_LABELS].reset_index()
    pve = cb.pivot(index="program", columns="class", values="breakeven_product_cost")[
        CLASS_LABELS
    ].reset_index()
    d = DEFAULTS_ECON
    s["Expected benefit by class at the defaults (D39)"] = (
        "No product costs in the fit, so no net or chance to break even. The expected benefit (the lognormal mean "
        f"the API serves, over each class's trial severities) at {d['yield']:g} bu/A and ${d['price']:g}/bu, "
        "D39's defaults.\n\n"
        "bu/A:\n\n" + md_table(pvb, 3) + "\n$/A:\n\n" + md_table(pv, 3)
        + "\nThe product cost ($/A) at which the expected net is 0 (expected $/A − applications × $10):\n\n"
        + md_table(pve, 3)
    )  # fmt: skip
    s["Sanity: the trials' raw class means against the fit"] = (
        "Each trial's rows averaged (proportional benefit), then the trials of each class (by the trial's mean "
        "non-treated severity), beside the fit's median over programs of the expected benefit:\n\n"
        + md_table(v["raw"], 3)
    )
    s["Sensitivity"] = (
        "The published structure refitted on each variant's rows (θ re-estimated; `SENSITIVITY`). β on the log "
        "scale; benefits: the median over programs of the expected proportional benefit at each non-treated "
        "severity:\n\n" + md_table(v["sens"], 3)
    )
    o = v["outl"]
    s["Plot outlier flags (reported, never removed: D34)"] = (
        "Plots in the fit's trials with |t| > 4 in `build/soybean-foliar/outliers.csv` (`pipeline.outliers`):\n\n"
        + md_table(o, 3)
    )
    s["Checks"] = (
        "Signs against the common fit or the expected positive disease slope:\n\n" + md_table(v["flagged"])
        + "\nPredicted yield loss somewhere on the grid:\n\n" + md_table(v["lo"])
        + "\nRank changes of 3 or more places between 0 and the maximum severity:\n\n" + md_table(v["rk"])
    )  # fmt: skip
    return s


if __name__ == "__main__":
    print(run())
