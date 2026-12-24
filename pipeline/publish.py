"""Publish a crop's fit as its parameter file (D16 step 5): fit.json + the posterior summaries of the
Bayesian hierarchical model → params/<crop>.json, a new parameter version.

    uv run --group bayes python -m pipeline.publish            # every crop; or: corn soybean soybean-foliar alfalfa

What is published (the orchestrated decision of session 7, docs/decisions.md D16):
- per program, the coefficients are the posterior mean of β + u_p and their covariance the posterior
  covariance (full: the b0–b1 covariance included, L1); the crop's field SD is the posterior root mean
  square of √(Σ σ_g² + σ_resid²) over the design's groupings (year, site, trial…, D22), so that
  x·C·x + field_sd² is the posterior predictive variance of a new field's benefit and the API's normal
  tail (D8, D9) carries the uncertainty in the heterogeneity too (D16 step 3: REML puts soybean's and
  alfalfa's program-slope SDs at 0, the posterior does not). The groupings share one prior on their
  total SD (`bayes.default_priors`, D23), so a grouping the data cannot estimate adds no variance;
- the Bayesian model is `pipeline.fit.bayes`, refitted here on exactly the published model (fit.json's
  rows, form, terms fixed at 0, program deviations, V₀ with moderated weights), seeded (`SEED`); its
  priors go into the parameter file's provenance;
- gates and diagnostics (D28): publishing fails only when the numbers would be wrong or computed wrongly:
  the sampler has not converged (`CONVERGENCE`), the Bayesian problem's REML fit does not reproduce
  fit.json's coefficients, the fit is not calibrated, or a curve's shape is unrealistic (below). The rest
  are diagnostics, recorded as `info` checks in the parameter file and in publish.md, so it is clear how
  the chosen model performs without the comparison deciding it:
- REML beside the posterior: each posterior mean against the REML coefficient in REML SEs (`AGREE_SE`, a
  reporting line, not a limit: where they part it is usually REML's boundary estimate of a variance);
- the published field SD beside REML's (`field_sd_check`): at each pressure class's representative
  severity, against max(`FIELD_SD_REL` × REML, `FIELD_SD_ABS`), also a reporting line (review C, R1, R2);
- prior sensitivity (`SENSITIVITY`; `--no-sensitivity` skips it, for trying things out, and the
  parameter file then says it was not run): the model is refitted with the heterogeneity priors' scale
  (the groupings' total and the residual) halved and doubled, and with the program-SD priors' scale
  halved and doubled; `publish.md` has the field SD by class under each and what the API would serve
  at the default class (each program's rank, expected net benefit and chance to break even, through
  `cpn_roi.service`), and the parameter file records the largest changes (an `info` check). This is the
  direct test that the data, not the prior, set a number (review C, R2, R4);
- the fit must be calibrated (fit.json `model.calibration`, `response.CALIBRATION_RULE`: its predictions
  match the trials' mean benefit in each pressure class): otherwise publishing fails
  (`--allow-miscalibration` overrides it and records the check as flagged);
- the curves' shape must be realistic (`checks.REALISM_RULE` (1), (2) and (5), run on the parameter file
  through the API's own evaluation, without a disease named and with each disease: every program smooth,
  monotone in severity, with intervals that never collapse, over every input's published range):
  otherwise publishing fails (`--allow-unrealistic` overrides it and records the check as flagged).
  Zero at zero (3) and bounded by the data (4) are diagnostics (D28): each program's benefit without
  disease and its z, and any curve above its trials' largest benefit, are listed;
- θ (disease control) from the fit; the pressure classes (Q6, provisional) with their trials' severities, each
  held at the severity input's maximum (D44: a class never averages over a severity the calculator refuses), their
  representative severities rounded to the input's step, a short name and a range worded from the bounds, thin under the
  fit's class threshold (`class_thin_below`); the severity input's scale in words (`SEVERITY_SCALE`); each
  program's observed input ranges (L12) and data summary (thin under 10 trials, D14, `thin_below`);
- programs meeting D14's minimum data and the crop's own rules (fit.json `data.publish`; white mold's
  `soybean.PROGRAM_RULE` and `soybean.NOT_PUBLISHED`); their ids are the legacy app's where the
  program matches one (`LEGACY` maps), new ids after the legacy ones otherwise (`NEW`); their rate text and
  sprayer passes the legacy program's or `NEW`'s (`RATE_FIX` corrects a legacy text: Endura is a dry
  product, oz; others name the rate most of the program's trials applied, D48); `at_planting` marks a program with a part applied at planting (no pass);
- each program's parts (D40, D41): its products, the rate per application and the uses
  (`pipeline/products.py`, `PARTS`). No default cost is stored: the API prices each program from the
  product catalog (`params/products.json`, written by `pipeline.products`, published first). Publishing
  stops when a part names no catalog product, a rate text doesn't
  agree with the parts, the sprayed uses aren't the passes (`products.problems`), or a program's cost at
  the catalog's default prices differs from its pre-D41 default other than by the listed moves
  (`products.cost_moves`; recorded as an `info` check, never a stop);
- a crop without a legacy app (soybean foliar, D39) has its own base (`BASES`: name, inputs, no citation)
  in place of the legacy app's, ids from 1 (`SURVEY_IDS`, fixed so they never move), its rate texts from
  its parts (`products.rate_text`) and its passes from its parts (`products.passes`), checked against
  fit.json's;
- the crop's display name (`NAMES`, D39: the two soybean crops named by disease), else the legacy app's;
- inputs: the legacy app's (labels, units, ranges), the severity input's default the default class's
  representative severity (`DEFAULT_CLASS`: moderate pressure for every crop, the maintainer's choice;
  never a thin class), corn's severity step 0.1 (its lowest class's median is a fraction of a
  percent), soybean's DIX capped at 40 (D15, L28); the yield described as the yield without
  a fungicide (`YIELD_DESCRIPTION`, Q8f), the two soybean crops' shared yield and price (`SOYBEAN_INPUTS`: 55 bu/acre up to 100, Q8b; $12/bu), alfalfa
  without the RFQ input (D24);
- a crop-level caution (`caution`) where nearly all the trials are from one site (alfalfa);
- provenance: the trial-data export's checksums, the years, trials and comparisons in the published
  model's fit (every program in it, published or not), the model, its weights and versions, the
  pipeline's git commit, the seed, the sampler's diagnostics and the checks run (the behaviour checks from
  fit.json, over the published programs, and whether each program pays nowhere or everywhere over the severity range at the defaults);
  citations as the legacy app's; notes with audit IDs.

The version is `<fit date>-<hash>`, the hash over the published content (not the commit or the publish
date), so republishing the same numbers gives the same version. Writes `build/<crop>/publish.json` and
`publish.md` (the agreement table and checks) beside the parameter file.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from cpn_roi.params import PARAMS_DIR, CropParams, parse_params
from cpn_roi.products import ProductCatalog, default_prices, load_products, program_cost
from cpn_roi.roi import benefit, economics
from pipeline import import_legacy
from pipeline import products as catalog_build

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "pipeline" / "build"
CROPS = ("corn", "soybean", "soybean-foliar", "alfalfa")
SEED = 20261212
AGREE_SE = 0.5  # |posterior mean − REML| / REML SE, per program and term
REML_REPRODUCED = 1e-3  # the Bayesian problem's REML vs fit.json, in REML SEs
CONVERGENCE = {"max_rhat": 1.01, "min_ess": 400, "divergences": 0}
# Chain length (per chain, 4 chains): 2000 warmup and 2000 draws since 2026-12-14, when corn on the plot-level
# 2021–22 data missed the R-hat limit at 1000 + 1000 (1.0125); longer chains, not another seed.
SAMPLER = {"warmup": 2000, "draws": 2000}
THIN_BELOW = 10  # D14
FIELD_TOL = 0.02  # the field variance's closed form may differ from the posterior's by this share
# The published field SD against REML's, per pressure class: |published − REML| ≤ max(REL × REML, ABS). The
# absolute floor (half a point of benefit) is there because the ratio is ill-conditioned near zero severity.
# Set 2026-12-13 after seeing the results (review C, R2), not before.
FIELD_SD_REL = 0.3
FIELD_SD_ABS = 0.005
# The prior-sensitivity refits: label → (`bayes.default_priors` arguments, seed offset).
SENSITIVITY = {
    "heterogeneity priors × 0.5": ({"het_scale": 0.5}, 1),
    "heterogeneity priors × 2": ({"het_scale": 2.0}, 2),
    "program-SD priors × 0.5": ({"program_scale": 0.5}, 3),
    "program-SD priors × 2": ({"program_scale": 2.0}, 4),
}

# ── per crop: names, ids, rates ──


@dataclass(frozen=True)
class New:
    """A program new to the published set: its id, rate text, sprayer passes and a note. Its parts are in
    `pipeline/products.py` (`PARTS`)."""

    id: int
    rate: str
    applications: int
    note: str = ""


LEGACY = {  # published name (fit.json) → the legacy program's name
    "corn": {
        "Adastrio (foliar)": "Adastrio",
        "Aproach Prima (foliar)": "Aproach Prima",
        "Delaro (foliar)": "Delaro",
        "Delaro Complete (foliar)": "Delaro Complete",
        "Headline AMP (foliar)": "Headline AMP",
        "Lucento (foliar)": "Lucento",
        "Miravis Neo (foliar)": "Miravis Neo",
        "Proline (foliar)": "Proline",
        "Quadris (foliar)": "Quadris",
        "Quilt Xcel (foliar)": "Quilt Xcel",
        "Revytek (foliar)": "Revytek",
        "Tilt (foliar)": "Tilt",
        "Topguard EQ (foliar)": "Topguard EQ",
        "Trivapro (foliar)": "Trivapro",
        "Veltyma (foliar)": "Veltyma",
        "Xyway LFR (at planting)": "Xyway LFR",
        "Xyway LFR (at planting) fb Topguard EQ (foliar)": "Xyway LFR + Topguard EQ",
    },
    "soybean": {
        "Cobra @ R1": "Cobra @ R1",
        "Cobra @ V4/V5": "Cobra @ V4/V5",
        "Delaro Complete @ R3": "Delaro Complete @ R3",
        "Endura @ R1 fb R3": "Endura @ R1 fb R3",
        "Endura @ R3": "Endura @ R3",
        "Miravis Neo @ R3": "Miravis Neo @ R3",
        "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3": "Omega @ R1 fb Miravis Neo @ R3",
        "fluazinam (Omega/Lektivar) @ R3": "Omega @ R3",
    },
    "alfalfa": {"Aproach": "Aproach", "Headline": "Headline", "Priaxor": "Priaxor", "Quadris": "Quadris"},
    "soybean-foliar": {},  # no legacy app (D39)
}

NEW = {
    "corn": {
        "Xyway LFR (at planting) fb Lucento (foliar)": New(
            20,
            "8.35 + 5 fl oz",
            1,
            "The trials applied Xyway LFR at 8.35 fl oz (12 of 13) or 5.9; it is priced at 8.35.",
        ),
        "Xyway LFR (at planting) fb Trivapro (foliar)": New(
            21, "15.2 + 13.7 fl oz", 1, "The trials applied Xyway LFR at 11.4–15.2 fl oz."
        ),
    },
    "soybean": {
        "Cobra @ V4/V5 fb Domark @ R3": New(9, "8 + 5 fl oz", 2),
        "Endura @ R1": New(10, "8 oz", 1, "The same product and rate as Endura @ R3."),
        "Endura @ R2": New(11, "8 oz", 1, "The same product and rate as Endura @ R3."),
        "Endura @ Sporecaster": New(
            12,
            "8 oz",
            1,
            "Sprayed when the Sporecaster model advised (stage not recorded); priced as Endura @ R3.",
        ),
        # 13 and 14 were the two Heads Up programs (not published since D43): not to be reused
        "fluazinam (Omega/Lektivar) @ R1 fb R3": New(
            15, "16 fl oz ea.", 2, "Two applications of fluazinam @ R3's product and rate."
        ),
    },
    "alfalfa": {},
    "soybean-foliar": {},  # its programs are in `SURVEY_IDS`
}

# Crops without a legacy app (D39): published name → id, from 1 in fit.json's order at the first publish
# (2026-12-19), fixed here so an id never moves; a new program takes the next free id. Rate texts come from
# the parts (`products.rate_text`), passes are the parts' uses.
SURVEY_IDS = {
    "soybean-foliar": {
        "Adastrio @ R3": 1,
        "Affiance @ R3": 2,
        "Aproach Prima @ R3": 3,
        "Badge SC @ R3": 4,
        "Delaro Complete @ R3": 5,
        "Delaro Complete @ R3 fb R5": 6,
        "Delaro Complete @ R5": 7,
        "Generic (azoxystrobin + propiconazole) @ R3": 8,
        "Generic (azoxystrobin + propiconazole) @ R5": 9,
        "Lucento @ R3": 10,
        "Miravis Neo @ R3": 11,
        "Miravis Top @ R3": 12,
        "Miravis Top @ R3 fb R5": 13,
        "Miravis Top @ R5": 14,
        "OxiDate 2.0 @ R3": 15,
        "Quadris @ R3": 16,
        "Revytek @ R3": 17,
        "Topguard EQ @ R3": 18,
        "Topsin 4.5 FL @ R3": 19,
        "Trivapro @ R3": 20,
        "Veltyma @ R3": 21,
        "Viatude @ R3": 22,
        "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3": 23,
    },
}

# Legacy rate texts corrected: Endura is a water-dispersible granule, dosed in oz of dry product (the legacy
# app wrote fl oz; the republish of 2026-12-20). The others are the rates most of the program's trials applied,
# which it is priced at (D48; `pipeline/products.py`, PARTS).
RATE_FIX = {
    "corn": {"Xyway LFR (at planting) fb Topguard EQ (foliar)": "10.5 + 5 fl oz"},
    "soybean": {
        "Endura @ R1 fb R3": "8 oz ea.",
        "Endura @ R3": "8 oz",
        "Miravis Neo @ R3": "16 fl oz",
        "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3": "12 + 13.7 fl oz",
    },
    "alfalfa": {"Quadris": "6 fl oz/a"},
}

# What a pressure class counts, where it isn't the trial: alfalfa's are trial × cut × cutting interval, each cut
# its own pressure (`alfalfa.ENVIRONMENT`), so 50 of them come from 15 trials
CLASS_UNIT = {"alfalfa": "harvest"}

# The crop's display name where it isn't the legacy app's (D39 (1): the two soybean crops by disease).
# White mold's file keeps 'Soybean (white mold)' until its next publish.
NAMES = {"soybean": "Soybean: white mold", "soybean-foliar": "Soybean: foliar diseases"}

TERMS = {
    "linear_disease_diff": [
        {"name": "intercept", "description": "1: the benefit without disease."},
        {
            "name": "disease_diff",
            "description": "(1 − θ) · severity / 100: the disease the program prevents, as a proportion.",
            "input": "severity",
            "scale": 0.01,
            "control": {"theta": "severity", "sign": "reduction"},
        },
    ],
    "alfalfa_linear": [
        {"name": "intercept", "description": "1: the 30-day cutting's benefit without disease."},
        {
            "name": "duration_40",
            "description": "1 for the 40-day cutting interval, else 0.",
            "input": "cutting_interval",
            "equals": 40,
        },
        {
            "name": "defoliation",
            "description": "(1 − θ) · defoliation: the defoliation the program prevents, in % points.",
            "input": "defoliation",
            "control": {"theta": "defoliation", "sign": "reduction"},
        },
    ],
}


def form_terms(form: dict) -> list[dict]:
    """The parameter file's terms for fit.json's `model.form`: alfalfa's from `TERMS`; corn's and
    soybean's from its `spec` (`response.form_spec`: linear, through the origin, a saturating disease
    difference, the disease averted on a log damage scale, a smooth severity level beside the disease
    difference), constants as fitted (held fixed). A capped severity level (`shape` min) is not smooth and
    has no term (the admissibility rule, `response.ADMISSIBILITY`)."""
    if form["name"] in TERMS:
        return json.loads(json.dumps(TERMS[form["name"]]))
    spec = form["spec"]
    dd = dict(TERMS["linear_disease_diff"][1])
    what = "the disease the program prevents, as a proportion"
    if spec["kind"] == "averted":
        k = spec["k"]
        dd["transform"] = {"kind": spec.get("shape", "log"), "k": k}
        what = (
            f"the disease the program prevents on a log damage scale, {k:g} · [log(1 + S / {k:g}) − log(1 + θ · S "
            f"/ {k:g})] / 100 (each point of severity costing less the more disease there is; k profiled in the "
            "fit and held fixed)"
        )
        dd["description"] = what + "."
    if spec.get("saturation"):
        c = spec["saturation"]
        dd["saturation"] = c
        dd["description"] = (
            f"{c:g} · tanh((1 − θ) · severity / 100 / {c:g}): {what}, levelling off at {c:g} (the constant "
            "profiled in the fit and held fixed)."
        )
    out = [dict(TERMS["linear_disease_diff"][0])]
    if spec["kind"] == "level":
        k, shape = spec["knot"], spec.get("shape", "min")
        if shape == "min":
            raise PublishError("a capped severity level is not admissible (not smooth): refit")
        g = {"exp": f"1 − exp(−severity / {k:g})", "hyperbolic": f"severity / (severity + {k:g})",
             "log": f"{k:g} · log(1 + severity / {k:g})"}[shape]  # fmt: skip
        out.append(
            {
                "name": "severity_level",
                "description": f"{g}: the benefit beside the disease difference that rises smoothly with the "
                f"non-treated severity (the constant {k:g} profiled in the fit and held fixed).",
                "input": "severity",
                "transform": {"kind": shape, "k": k},
            }
        )
    out.append(dd)
    return out


# How each crop's disease covariate was fitted (D21), per crop: each crop's notes put it before the common ones
COVARIATE_NOTE = {
    "corn": "Fitted on the covariate the API evaluates, the disease averted on the log damage scale with each "
    "trial's disease-mix θ (D27, capped at 1, D29), not each trial's observed check − treated difference (D21).",
    "soybean": "Fitted on the covariate the API evaluates, (1 − θ) · severity with each program's pooled θ, "
    "not each trial's observed check − treated difference (D21).",
    "alfalfa": "Fitted on the covariate the API evaluates, (1 − θ) · defoliation with each program's pooled "
    "θ, not each trial's observed check − treated difference (D21).",
    "soybean-foliar": "Fitted on the covariate the API evaluates, the disease averted on the log damage scale "
    "with each program's pooled θ on the main foliar disease, not each trial's observed check − treated "
    "difference (D21).",
}
COMMON_NOTES = [
    "The field-to-field spread grows with disease: the field SD is a function of the non-treated severity, "
    "estimated with the model (D21, `field_sd`).",
    "The chance to break even is for a field in a year to come: it includes how much years, sites and fields "
    "differ (D22). The interval is on the expected benefit over years and fields; it widens with fewer years "
    "of trials.",
    "The field SD is the Bayesian model's, with one prior on the total SD of the year, site and trial terms "
    "(D23): a term the trials cannot estimate adds no spread. Publishing reports it beside the REML "
    "estimate at every pressure class and how far it moves when the priors' scales are halved and doubled "
    "(diagnostics, D28; provenance.fit.checks).",
    "Intervals and the chance to break even include the uncertainty in each program's disease control θ, by "
    "the delta method (θ independent of the yield data given it; D21).",
    "A disease-pressure class stands for its trials: results average over their non-treated severities (D21).",
    "Inputs outside a program's trials are flagged (L12); programs with under 10 trials, or under 5 in the "
    "pressure class used, are flagged thin (L20, L22, D21). Pressure classes are provisional (Q6).",
]
# The framework the calculator refits (About page, *What is the economic model based on?*): every crop.
REFERENCES = [
    "Willbur, J. F., Mitchell, P. D., Fall, M. L., et al. 2019. Meta-analytic and economic approaches for "
    "evaluation of pesticide impact on Sclerotinia stem rot control and soybean yield in the North Central "
    "United States. Phytopathology 109:1157–1170. doi:10.1094/PHYTO-04-18-0124-R",
    "Wise, K. A., Smith, D., Freije, A., et al. 2019. Meta-analysis of yield response of foliar "
    "fungicide-treated hybrid corn in the United States and Ontario, Canada. PLoS ONE 14:e0217510. "
    "doi:10.1371/journal.pone.0217510",
]
NOTES = {
    "corn": [
        "Refit from the trial data (D12, D16): a meta-analytic hierarchical model with each trial's known "
        "sampling error; coefficients and field SD from its posterior, REML as the check.",
        "Full coefficient covariance, b0–b1 included (L1); the chance to break even includes field-to-field "
        "variation (D8, L3).",
        "Disease-aware (D27): each trial's θ is its mix of diseases, with each program's control of each "
        "disease from the efficacy fit (D26, params/efficacy/corn.json's model); one yield response for every "
        "disease (a disease-specific one failed the moderator rule). Without a disease named, θ is the "
        "program's control over the trials' mix; naming one uses its control of that disease.",
        "Programs pooled across label rates and V10–R3 timings, with partial pooling between programs (L9, "
        "D14); the 2025 tank-mix, additive and generic-product treatments left out (L20); 2025 AL Escambia "
        "left out by the negative-control screen (its additive treatments gain +71% over its check; DI38, C26).",
        "The benefit is an intercept plus the disease the program averts on a log damage scale, "
        "10 · [log(1 + S/10) − log(1 + θ · S/10)] / 100: each point of severity costs less yield the more "
        "disease there is, so the benefit rises with severity and levels off (bounded by 10 · log(1/θ) / 100 "
        "times the slope). Chosen among smooth forms only (realism checks, then calibration in every pressure "
        "class and leave-trial-out score; D20, D21). Region × slope (South vs North) is not adopted and open "
        "with the project lead (Q7).",
        "Trials weighted by their plot noise relative to their mean yield, not by their own result (prepare."
        "benefit_sampling_cov, scale 'unit').",
        "The yield per point of disease averted varies by site and by year (random slopes, D30, D46), so the "
        "ranges allow for years unlike the trials' average, and a field's spread grows with the disease its "
        "program prevents (the disease term's `field_variance`).",
        COVARIATE_NOTE["corn"],
        *COMMON_NOTES,
    ],
    "soybean": [
        "Refit from the trial data (D12, D16): a meta-analytic hierarchical model; coefficients and field SD "
        "from its posterior, REML as the check.",
        "Linear in the white mold the program controls, with an intercept and its uncertainty in every "
        "interval; the legacy 7.3% intercept came from leaving out the zero-disease trials (L5). Programs "
        "differ in their slope (their own yield data under white mold) and θ.",
        "Trials weighted by their plot noise relative to their mean yield, not by their own result (heavy "
        "white mold leaves low, noisy yields; prepare.benefit_sampling_cov, scale 'unit').",
        "Severity capped at DIX 40: two Michigan trials above it drive the slope (D15, L28). They stay in the fit; "
        "in the moderate-or-high class they count as DIX 40 (D44). DIX is a 0–100 index, not a percentage (L7).",
        COVARIATE_NOTE["soybean"],
        *COMMON_NOTES,
    ],
    "alfalfa": [
        "Refit from the trial data (D12, D16): a meta-analytic hierarchical model with a program intercept "
        "and defoliation slope (pooling removes the legacy odd signs, L25); coefficients and field SD from "
        "its posterior, REML as the check.",
        "The suspect 2016 Arlington cut-3 check plot's unit is left out (DI32); trials without a labelled "
        "cutting interval have their own term, evaluated at 0 (D15, DI33).",
        "No program pays at the default inputs (L26).",
        "Calibration by pressure class fails narrowly (the low class's environments gain less than predicted, "
        "the moderate class's more; publish.md has the numbers). No smooth form the API can carry fixes it; "
        "published by override, recorded in the checks (Q9). No program pays in any class either way.",
        "Yield is dry tons per acre for the next cutting; whether the price is per dry or as-fed ton is "
        "unconfirmed (L13).",
        "The evidence is nearly all one Wisconsin research station (provenance.caution; review C, R6). With "
        "so few trials the field SD is not pinned down: it still moves by several percent with the priors' "
        "scale (the prior-sensitivity check, provenance.fit.checks).",
        "No relative forage quality (RFQ) term or input since 2026-12-13 (D24): in the trials fungicide "
        "changes RFQ by under 1%, so the legacy term (θ_rfq − 1) · RFQ was a coefficient times almost "
        "nothing; it moved no result and more than doubled the uncertainty of the benefit without disease. "
        "Rows without an RFQ measurement are still left out of the fit (Q16).",
        COVARIATE_NOTE["alfalfa"],
        *COMMON_NOTES,
    ],
    "soybean-foliar": [
        "A crop of its own since 2026-12-19 (D39), with no legacy calculator: refit from the trial data (D12, "
        "D16), a meta-analytic hierarchical model with each trial's known sampling error; coefficients and "
        "field SD from its posterior, REML as the check.",
        "The trials: 2022–2026 from the uniform soybean foliar fungicide trials, run to one network's "
        "protocol (DI41–DI46); each trial's products checked against its protocol and product list (D38). "
        "2025 AL Tallassee is withheld from the export at its cooperator's note (DI46); 2024 MS Stoneville's "
        "large response is kept (D39 (4)).",
        "The severity is the main foliar disease's in the non-treated plots late in the season (% of leaf area): "
        "in these trials Septoria brown spot, frogeye leaf spot, Cercospora leaf blight or target spot, and "
        "about a quarter of the trials had no foliar disease rated. Some trials' rating scales were inferred "
        "from their values (DI51). One yield response for every disease: no disease choice yet (D39 (7)).",
        "The benefit is an intercept plus the disease the program averts on a log damage scale, "
        "10 · [log(1 + S/10) − log(1 + θ · S/10)] / 100, as corn's: the benefit rises with severity and levels "
        "off. Chosen among smooth forms only (realism checks, then calibration in every pressure class and "
        "leave-trial-out score; D20, D21).",
        "Pressure classes are corn's (under 1%, 1–5%, 5–20%, 20% or more), provisional (Q6).",
        "Programs pooled across label rates, with partial pooling between programs (D14); programs under 10 "
        "trials are published thin (Aproach Prima @ R3, Miravis Top @ R3 fb R5, OxiDate 2.0 @ R3; D39 (3)).",
        "OxiDate 2.0's rate is per 100 gal of spray (128 fl oz/100 gal), not per acre: it is priced per "
        "application, with no default price: the user gives it.",
        "Default product costs come from the product catalog (params/products.json, D41): one price per "
        "product and unit for every crop, the 2024–25 U.S. fungicide cost summary's U.S. medians where it "
        "prices the product; none where a product has no reliable price (the user gives it). They are "
        "interim (D39 (6)) until the maintainer's price request is answered, and a catalog publish replaces "
        "them (costs don't enter the fit).",
        "Trials weighted by their plot noise relative to their mean yield, not by their own result (prepare."
        "benefit_sampling_cov, scale 'unit').",
        COVARIATE_NOTE["soybean-foliar"],
        *COMMON_NOTES,
    ],
}

SCALE_NOTE = (
    "Fitted on the log response ratio, ln(treated / non-treated yield) (D37: it predicted the held-out years "
    "better than the proportional benefit). The expected benefit is the mean over the coefficients' "
    "uncertainty and a new field, e^(η + v/2) − 1, not e^η − 1 (the median); the chance to break even is "
    "exact on the log scale. Coefficients, their covariance and the field SD are on the log scale."
)
INOCULATION_NOTE = (
    "Inoculated trials respond more than naturally infected ones: they have their own intercept in the fit, "
    "and every result is for natural infection, a grower's field (D37, Q19)."
)


def fit_notes(crop: str, fj: dict) -> list[str]:
    """The notes that depend on the fit: its response scale (`SCALE_NOTE`), corn's inoculation term, and white
    mold's program counts and the programs fitted but not published."""
    form = fj["model"]["form"]
    out = [SCALE_NOTE] if form.get("scale", "proportion") == "log" else []
    if crop == "corn":
        out.append(
            INOCULATION_NOTE
            if "inoculated" in (form.get("nuisance") or [])
            else "Inoculated trials respond more, but the term did not pass the adjustment rule (a sensitivity)."
        )
    if crop == "soybean":
        rule = fj["model"]["program_rule"]
        out += [
            f"How far a program's slope may sit from the shared one is weakly estimated ({len(fj['programs'])} "
            f"programs fitted, {len(published_names(fj))} published) and follows its prior, so how strongly each "
            "program is pulled toward the others is partly a choice; the prior-sensitivity check "
            "(provenance.fit.checks) says how much the results move with it (review C, R4).",
            "Programs published only with at least 5 trials at DIX 20 or more (D21): "
            f"{', '.join(rule['too_few'])} stay in the fit but are not published.",
            *(
                f"{p} stays in the fit but is not published: {why}."
                for p, why in rule["not_published"].items()
            ),
        ]
    return out


def published_names(fj: dict) -> list[str]:
    """fit.json's published programs, in its order."""
    return [p["name"] for p in fj["programs"] if (p.get("data") or {}).get("publish")]


SEVERITY_INPUT = {
    "corn": "severity",
    "soybean": "severity",
    "soybean-foliar": "severity",
    "alfalfa": "defoliation",
}
SEVERITY_SCALE = {  # what the severity input measures, in words (for the UI and the chat agent)
    "corn": "% of ear-leaf area with disease",
    "soybean": "white mold disease index (DIX, 0–100)",
    "soybean-foliar": "% of leaf area with the main foliar disease",
    "alfalfa": "% defoliation",
}


class PublishError(RuntimeError):
    pass


# ── the pieces ──


def git_commit() -> str:
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
        # The published files themselves don't count: publishing one crop must not mark the next dirty
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--", ".", ":(exclude)params"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return sha + ("-dirty" if dirty else "")


# The yield input in words (Q8f): the benefit is a share of the non-treated yield, so the yield to give is
# the one expected without a fungicide (the legacy "absent any disease pressure" overstated the gain by
# the non-treated loss).
YIELD_DESCRIPTION = {
    "corn": "The yield you expect without a fungicide.",
    "soybean": "The yield you expect without a fungicide.",
    "soybean-foliar": "The yield you expect without a fungicide.",
    "alfalfa": "The dry yield you expect on the next cutting without a fungicide.",
}
# The soybean grower's yield and price, one set for both soybean crops (white mold and foliar diseases: the
# maintainer, 2026-12-19): the field and the market don't depend on the disease. Yield (Q8b, the maintainer,
# 2026-12-13): 55 bu/acre, about Wisconsin's recent average and the middle of the trials' non-treated yields
# (white mold's program medians 50–61; the legacy 40 sat well below them), up to 100 (the foliar trials
# reach 91; the legacy app's 80 cut them off). Price: the legacy app's $12/bu, 0.01–18, until Q11.
SOYBEAN_CROPS = ("soybean", "soybean-foliar")
SOYBEAN_INPUTS = {
    "yield": {"label": "Yield", "unit": "bu/acre", "default": 55, "min": 1, "max": 100, "step": 1},
    "price": {"label": "Sale price", "unit": "$/bu", "default": 12, "min": 0.01, "max": 18, "step": 0.01,
              "description": "Expected sale price of harvested grain."},
}  # fmt: skip
ONE_SITE_SHARE = 0.75  # a crop with this share of its trials at one site gets a caution (`caution`)

# The base of a crop without a legacy app, in the legacy parameters' shape (`import_legacy.load`): its name,
# inputs, cost source and citation (none: no calculator of its own yet). Soybean foliar (D39 (5)): yield and
# price as white mold (`SOYBEAN_INPUTS`); $10/acre per application; the severity as corn's (%, 0–50, step
# 0.1), the main foliar disease's.
BASES = {
    "soybean-foliar": {
        "name": NAMES["soybean-foliar"],
        "inputs": {
            **SOYBEAN_INPUTS,  # replaced again in `inputs`, as white mold's
            "severity": {
                "label": "Disease severity", "unit": "%", "default": 10, "min": 0, "max": 50, "step": 0.1,
                "description": "Expected late-season severity of the main foliar disease in a non-treated field "
                "(percent of leaf area diseased). The trials saw Septoria brown spot, frogeye leaf spot, "
                "Cercospora leaf blight and target spot.",
            },
            "application_cost": {
                "label": "Application cost", "unit": "$/acre", "default": 10, "min": 0, "max": 50, "step": 0.5,
                "description": "Sprayer application cost, added to the product cost for each application in a "
                "program.",
            },
        },
        "provenance": {"citation": None, "doi": None},
        "programs": [],
    },
}  # fmt: skip


def crop_base(crop: str) -> dict:
    """The crop's base: the legacy app's parameters (`import_legacy.load`), or `BASES` for a crop without one."""
    return json.loads(json.dumps(BASES[crop])) if crop in BASES else import_legacy.load(crop)


# The severity input's maximum where it isn't the base's: white mold's DIX (D15, L28)
SEVERITY_MAX = {"soybean": 40}


def severity_max(crop: str, legacy: dict) -> float:
    return float(SEVERITY_MAX.get(crop, legacy["inputs"][SEVERITY_INPUT[crop]]["max"]))


def inputs(crop: str, legacy: dict, classes: list[dict]) -> tuple[dict, str]:
    """The published inputs (the legacy app's, adjusted) and the default pressure class."""
    out = json.loads(json.dumps(legacy["inputs"]))
    if crop == "alfalfa":
        out.pop("rfq")  # the model has no RFQ term (D24)
    if crop in SOYBEAN_CROPS:
        out.update(json.loads(json.dumps(SOYBEAN_INPUTS)))
    out["yield"]["description"] = YIELD_DESCRIPTION[crop]
    sev = out[SEVERITY_INPUT[crop]]
    sev.pop("presets", None)  # the pressure classes replace them (the API offers them as presets)
    if crop == "corn":
        sev["step"] = 0.1
    if crop == "soybean":
        sev["max"] = SEVERITY_MAX[crop]
        sev["description"] += (
            " Capped at DIX 40: the trials above it are too few to extend the line (D15, L28)."
        )
    default = default_class(classes, crop)
    sev["default"] = default["representative_severity"]
    return out, default["id"]


# The pressure class the app opens on, per crop: the maintainer's choice (2026-12-12), moderate pressure,
# so the first answer a grower sees is at disease levels where programs can pay and the choice matters.
DEFAULT_CLASS = {
    "corn": "moderate",
    "soybean": "moderate-or-high",
    "soybean-foliar": "moderate",  # D39 (8)
    "alfalfa": "moderate",
}


def default_class(classes: list[dict], crop: str) -> dict:
    """The crop's default class (`DEFAULT_CLASS`); it must exist and not be thin."""
    want = DEFAULT_CLASS[crop]
    for c in classes:
        if c["id"] == want:
            if c["thin"]:
                raise PublishError(f"{crop}: the default class {want!r} is thin")
            return c
    raise PublishError(f"{crop}: no pressure class {want!r} for the default")


def with_unit(value: float | str, unit: str) -> str:
    """A value on the severity scale: '5%', '5 DIX'."""
    v = f"{value:g}" if isinstance(value, float | int) else value
    return f"{v}%" if unit == "%" else f"{v} {unit}"


def class_range(lower: float, upper: float | None, unit: str) -> str:
    """A class's range: 'under 1%', '1–5%', '20% or more'; 'under 5 DIX', '5–20 DIX'."""
    if upper is None:
        return f"{with_unit(lower, unit)} or more"
    if lower == 0:
        return f"under {with_unit(upper, unit)}"
    return with_unit(f"{lower:g}–{upper:g}", unit)


def class_name(label: str) -> str:
    """The fit's class label without its range: 'Low (1–5%)' → 'Low' (the range is rebuilt from the
    bounds, `class_range`, so every crop words it the same way)."""
    return label.split(" (", 1)[0].strip()


def pressure_classes(fj: dict, step: float, unit: str, maximum: float) -> list[dict]:
    """The classes: each stands for its trials (D21): `severities` their non-treated severities, held at the
    severity input's `maximum` (D44; the API averages over them), `representative_severity` their median
    rounded to the input's step (the class's mark on the scale, kept inside the class)."""
    pc = fj["pressure_classes"]
    nodes = {c["id"]: c for c in fj["published"]["classes"]}
    out = []
    digits = max(0, -int(np.floor(np.log10(step)))) if step < 1 else 0
    for c in pc["classes"]:
        raw = [float(x) for x in nodes[c["id"]]["severities"]]
        held = [min(x, maximum) for x in raw]
        over = sum(x > maximum for x in raw)
        med = float(np.median(held))
        rep = round(round(med / step) * step, digits)
        if rep < c["lower"]:
            rep = round(rep + step, digits)
        if c["upper"] is not None and rep >= c["upper"]:
            rep = round(rep - step, digits)
        rng = class_range(c["lower"], c["upper"], unit)
        name = class_name(c["label"])
        from_trials = nodes[c["id"]].get("from_trials")
        out.append(
            {
                "id": c["id"],
                "name": name,
                "range": rng,
                "label": f"{name} ({rng})",
                "lower": c["lower"],
                "upper": c["upper"],
                "representative_severity": rep,
                "trials": int(c["trials"]),
                **({"from_trials": int(from_trials)} if from_trials is not None else {}),
                "thin": bool(c["thin"]),
                "description": f"Non-treated severity {rng}: {int(c['trials'])} "
                + ("trials" if from_trials is None else f"harvests from {from_trials} trials")
                + (f" (thin: under {pc['thin_below']})" if c["thin"] else "")
                + f". Results average over those {'trials' if from_trials is None else 'harvests'}' severities (median {with_unit(rep, unit)}, mean "
                f"{with_unit(round(float(np.mean(held)), 3), unit)}"
                + (
                    f"; the {over} above {with_unit(maximum, unit)}, the highest severity the calculator takes, "
                    f"count{'s' if over == 1 else ''} as {maximum:g}"
                    if over
                    else ""
                )
                + ").",
                "severities": [round(x, 4) for x in held],
            }
        )
    return out


@dataclass(frozen=True)
class Spec:
    """A published program's rate text, sprayer passes, parts and notes."""

    rate: str
    applications: int
    parts: list[dict]
    notes: list[str]


def program_spec(crop: str, name: str, legacy: dict, catalog: ProductCatalog) -> Spec:
    """The rate text, passes, parts and notes of a published program: the legacy program's (`LEGACY`), a
    new one's (`NEW`), or, for a crop without a legacy app, from its parts."""
    if crop not in SURVEY_IDS and name not in LEGACY[crop] and name not in NEW[crop]:
        raise PublishError(
            f"{crop}: {name} is neither a legacy program nor in NEW: give it an id and its parts"
        )
    try:
        parts = catalog_build.parts(crop, name)
    except catalog_build.CatalogError as e:
        raise PublishError(str(e)) from e
    if crop in SURVEY_IDS:
        applications = catalog_build.passes(name, parts)
        return Spec(catalog_build.rate_text(crop, name, catalog), applications, parts, [])
    lp = {p["name"]: p for p in legacy["programs"]}
    if name in LEGACY[crop]:
        p = lp[LEGACY[crop][name]]
        return Spec(RATE_FIX.get(crop, {}).get(name, p["rate"]), p["applications"], parts, [])
    new = NEW[crop][name]
    return Spec(new.rate, new.applications, parts, [new.note] if new.note else [])


def cost_check(crop: str, programs: list[dict], catalog: ProductCatalog) -> dict:
    """The parts against the catalog and the program texts (`products.problems`), and the default costs at
    the catalog's prices against the pre-D41 ones (`products.cost_moves`): publishing stops on a problem in
    the parts; the moves, listed or not, are a diagnostic (`info`): a new price is not a wrong number."""
    found = catalog_build.problems(crop, programs, catalog)
    moves, unlisted = catalog_build.cost_moves(crop, programs, catalog)
    if found:
        raise PublishError("; ".join(found))
    prices = default_prices(catalog)
    priced = sum(program_cost(catalog_build.as_parts(p["parts"]), prices) is not None for p in programs)
    detail = (
        f"every part a catalog product, rate texts and passes agree with the parts; "
        f"{priced} of {len(programs)} programs priced at the catalog's defaults ({catalog.version})"
    )
    if crop in catalog_build.PREVIOUS:
        detail += "; against the pre-D41 defaults: " + (
            "; ".join(f"{m['program']} {m['old']} → {m['new']} ({m['why']})" for m in moves) or "no moves"
        )
        if unlisted:
            detail += "; not in MOVES: " + "; ".join(unlisted)
    return {"name": "product parts and default costs (D40, D41)", "result": "info", "detail": detail}


def at_planting(name: str, applications: int) -> bool:
    """Whether part of a program goes on at planting (in furrow or a seed treatment): its name says so
    ('Xyway LFR (at planting)', 'Heads Up @ planting'). A program with no sprayer pass must be."""
    planting = "planting" in name.lower()
    if applications == 0 and not planting:
        raise PublishError(f"{name}: no sprayer pass, but its name doesn't say it is applied at planting")
    return planting


def observed_ranges(crop: str, p: dict) -> dict:
    out = {k: v for k, v in p["observed_ranges"].items() if k != "trials"}
    if crop == "alfalfa":
        seen = [d for d, k in ((30.0, "rows_30d"), (40.0, "rows_40d")) if p["data"].get(k, 0) > 0]
        if seen:
            out["cutting_interval"] = {"min": min(seen), "max": max(seen)}
    return out


def data_summary(p: dict) -> dict:
    d = p["data"]
    return {
        "trials": int(d["trials"]),
        "rows": int(d["rows"]),
        "years": int(d["years"]),
        "first_year": int(d["first_year"]),
        "last_year": int(d["last_year"]),
        "states": int(d["states"]),
        "thin": bool(d["trials"] < THIN_BELOW),
    }


def theta_key(crop: str, k: str) -> str:
    """fit.json's θ measure → the parameter file's (`theta`)."""
    return k


def field_sd_basis(fj: dict, summary: dict) -> str:
    fv = summary["field_variance"]
    h = fj["published"]["heterogeneity"]
    sd = ", ".join(f"{v:.4f} at {k}" for k, v in fv["sd_at"].items())
    return (
        "The posterior mean of a new field's variance in a new year at a new site (the year, site, site-year, "
        "trial and program × year variances and the residual heterogeneity, D22) in the "
        "hierarchical meta-analytic model, as a function of the non-treated severity S (D21): every heterogeneity "
        "component scales with exp(b · log(1 + S/k)), b estimated (REML "
        f"{h['b']:.3f}), so the field-to-field spread grows with disease. Published as log E[σ²(S)] = c₀ + "
        f"c₁ z + c₂ z², z = log(1 + S/{fv['k']:g}), fitted to the posterior over S from 0 to "
        f"{fv['severity_max']:g} (largest relative error {fv['max_relative_error']:.2g}), so that xᵀCx + σ(S)² "
        f"is the posterior predictive variance. Field SD {sd}. The trials' plot-level sampling error is left "
        "out (D16). Priors: one half-normal on the groupings' total SD, divided among them by a Dirichlet, and "
        "a half-normal on the residual SD (D23; scales in provenance.fit.priors)."
        + (
            " Besides it, random slopes by site and by year on "
            + ", ".join(f"{t} (variance {v:.4g})" for t, v in summary["slope_variance"].items())
            + " (D30, D46): the response per unit of that term at a new site in a new year departs from its program's, so a field's "
            "variance gains the term's `field_variance` × its value at the inputs², which grows with the "
            "disease the program prevents; not included in the SDs above."
            if summary.get("slope_variance")
            else ""
        )
    )


def theta(crop: str, p: dict) -> dict:
    return {SEVERITY_INPUT[crop]: p["theta"]}


DISEASE_NOTE = (
    "Naming the main disease uses each program's control of that disease (from the efficacy fit, D26) in place "
    "of its control over the trials' mix of diseases; the yield lost per point of disease is the same for "
    "every disease (D27). The severity is then that disease's: percent of leaf area with it."
)


def disease_trials(fj: dict, program: str) -> dict:
    d = fj.get("diseases")
    if not d:
        return {}
    return {
        "disease_trials": {x["id"]: int(d["trials"].get(program, {}).get(x["id"], 0)) for x in d["diseases"]}
    }


def diseases(fj: dict) -> dict:
    """The parameter file's disease choice (D27), from fit.json's `diseases`; empty without one."""
    d = fj.get("diseases")
    if not d:
        return {}
    return {
        "diseases": [
            {"id": x["id"], "name": x["name"][:1].upper() + x["name"][1:], "theta_key": f"severity:{x['id']}"}
            for x in d["diseases"]
        ],
        "disease_theta": "severity",
        "disease_thin_below": int(d["efficacy"]["thin_below"]),
        "disease_note": DISEASE_NOTE,
    }


def caution(fj: dict) -> str | None:
    """The crop-level caution (`provenance.caution`): when `ONE_SITE_SHARE` or more of the fit's trials are
    at one site, say so (review C, R6). From fit.json's `sites` (trials and rows by site, the largest
    first); a fit that does not record them (corn and soybean, whose trials span many sites) has none."""
    sites = fj.get("sites")
    if not sites:
        return None
    top, trials = sites[0], sum(s["trials"] for s in sites)
    if top["trials"] < ONE_SITE_SHARE * trials:
        return None
    state, _, place = top["site"].partition("_")
    return (
        f"Nearly all of these trials are from one research station: {top['trials']} of the {trials} trials "
        f"({top['rows']} of the {sum(s['rows'] for s in sites)} comparisons) were at {place.replace('-', ' ')}, "
        f"{state}. Results elsewhere may differ."
    )


# ── checks ──


def agreement(fj: dict, summary: dict, programs: list[str]) -> list[dict]:
    """Per program and term with a REML SE > 0: posterior mean vs REML coefficient, in REML SEs."""
    terms = summary["terms"]
    rows = []
    by = {p["name"]: p for p in fj["programs"]}
    for name in programs:
        p = by[name]
        cov = np.asarray(p["covariance"])
        fixed = fj["model"]["fixed"]
        s = summary["programs"][name]
        post_sd = np.sqrt(np.diag(s["covariance"]))
        for j, t in enumerate(terms):
            se = float(np.sqrt(cov[fixed.index(t), fixed.index(t)]))
            if se == 0:
                continue
            reml = p["coefficients"][t]
            rows.append(
                {
                    "program": name,
                    "term": t,
                    "reml": reml,
                    "reml_se": se,
                    "posterior_mean": float(s["mean"][j]),
                    "posterior_sd": float(post_sd[j]),
                    "z": (float(s["mean"][j]) - reml) / se,
                }
            )
    return rows


def behaviour_checks(fj: dict) -> list[dict]:
    ch = fj.get("checks", {})
    signs = ch.get("signs_flagged")
    if signs is None:
        signs = [s for s in ch.get("signs", []) if s.get("against_common") or s.get("against_expected")]
    losses = ch.get("losses", [])
    ranks = ch.get("ranks", [])
    # only what users see: a fit also holds programs that are not published
    keep = set(published_names(fj))
    signs, losses, ranks = ([r for r in rows if r["program"] in keep] for rows in (signs, losses, ranks))

    def names(rows, key="program"):
        return ", ".join(sorted({r[key] for r in rows}))

    return [
        {
            "name": "signs (L9, L25): terms against the common fit or the expected sign",
            "result": "flagged" if signs else "passed",
            "detail": f"{len(signs)} flagged" + (f": {names(signs)}" if signs else ""),
        },
        {
            "name": "losses (L19): a loss predicted within the observed input ranges",
            "result": "flagged" if losses else "passed",
            "detail": f"{len(losses)} flagged" + (f": {names(losses)}" if losses else ""),
        },
        {
            "name": "rank changes across each input",
            "result": "info",
            "detail": f"{len(ranks)} programs change rank" + (f": {names(ranks)}" if ranks else ""),
        },
    ]


def pays_check(params: CropParams, catalog: ProductCatalog | None = None) -> dict:
    """(d) of the behaviour checks: programs that pay nowhere, or everywhere, over the severity input's
    range at the default yield, price and costs (expected net benefit; `catalog`'s default prices, the one
    the crop file is built against; default `params/products.json`), from the published parameters."""
    catalog = catalog or load_products()
    prices = default_prices(catalog)
    sev = params.severity_input
    spec = params.inputs[sev]
    base = {k: v.default for k, v in params.inputs.items()}
    grid = np.linspace(spec.min, spec.max, 21)
    nowhere, everywhere = [], []
    for p in params.programs:
        product = program_cost(p.parts, prices)
        if product is None:
            continue
        total = product + base["application_cost"] * p.applications
        nets = [
            economics(
                benefit(params.form, p, {**base, sev: float(s)}, params.field_sd),
                crop_yield=base["yield"],
                price=base["price"],
                total_cost=total,
            ).net_benefit
            for s in grid
        ]
        if max(nets) < 0:
            nowhere.append(p.name)
        elif min(nets) > 0:
            everywhere.append(p.name)
    return {
        "name": f"pays nowhere or everywhere (L26) over {sev} {spec.min:g}–{spec.max:g} {spec.unit} at the defaults",
        "result": "info",
        "detail": f"nowhere: {', '.join(nowhere) or 'none'}; everywhere: {', '.join(everywhere) or 'none'} "
        f"(default prices of catalog {catalog.version})",
    }


def field_sd_check(params: CropParams, reml_at) -> tuple[dict, list[dict]]:
    """The field SD beside REML's (review C, R2; a diagnostic since D28), on the parameter file: at each
    pressure class's representative severity, the published field SD and REML's (`reml_at(severity)`),
    marked beyond the reporting line max(`FIELD_SD_REL` × REML, `FIELD_SD_ABS`). Returns the check and its
    rows."""
    if params.field_sd is None:
        raise PublishError(f"{params.crop}: no field SD to check")
    rows = []
    for c in params.pressure_classes:
        s = float(c.representative_severity)
        pub, reml = params.field_sd.at(s), float(reml_at(s))
        limit = max(FIELD_SD_REL * reml, FIELD_SD_ABS)
        rows.append(
            {
                "class": c.id,
                "severity": s,
                "reml": reml,
                "published": pub,
                "ratio": pub / reml if reml > 0 else None,
                "limit": limit,
                "over": bool(abs(pub - reml) > limit),
            }
        )
    over = [r for r in rows if r["over"]]
    lines = "; ".join(
        f"{r['class']} ({r['severity']:g}): published {r['published']:.4f}, REML {r['reml']:.4f}"
        for r in rows
    )
    check = {
        "name": f"the published field SD beside REML's at each pressure class (a diagnostic, D28; reporting line "
        f"{FIELD_SD_REL:.0%} or {FIELD_SD_ABS:g})",
        "result": "info",
        "detail": lines + (f"; beyond the line: {', '.join(r['class'] for r in over)}" if over else ""),
    }
    return check, rows


def served(params: CropParams, catalog: ProductCatalog | None = None) -> list[dict]:
    """What the API serves at the defaults (the default pressure class, yield, price and costs, the
    default prices of `catalog`, default `params/products.json`): per priced program its rank, expected net benefit with its 95% interval and
    chance to break even, from the service's own results (one implementation)."""
    from cpn_roi import service

    values = {k: v.default for k, v in params.inputs.items()}
    klass = (
        params.pressure_class(params.default_pressure_class)
        if params.default_pressure_class is not None
        else None
    )
    pr = service.pricing(catalog=catalog or load_products())
    results, _ = service._results(params, params.programs, {}, pr, values, service.DEFAULT_LEVEL, klass)
    return [
        {
            "program": r.program,
            "rank": i + 1,
            "net": r.economics.net_benefit,
            "net_lo95": r.economics.net_benefit_low,
            "net_hi95": r.economics.net_benefit_high,
            "chance": r.economics.breakeven_probability,
        }
        for i, r in enumerate(results)
    ]


def sensitivity_summary(base: list[dict], alternatives: dict[str, list[dict]]) -> dict[str, dict]:
    """Per alternative fit, against the published one, over the served programs: the largest change in a
    program's chance to break even and in its expected net benefit, and the programs whose rank changes."""
    b = {r["program"]: r for r in base}
    out = {}
    for label, rows in alternatives.items():
        a = {r["program"]: r for r in rows}
        both = [p for p in b if p in a]
        out[label] = {
            "programs": len(both),
            "max_abs_dchance": max((abs(a[p]["chance"] - b[p]["chance"]) for p in both), default=0.0),
            "max_abs_dnet": max((abs(a[p]["net"] - b[p]["net"]) for p in both), default=0.0),
            "rank_changes": sorted(p for p in both if a[p]["rank"] != b[p]["rank"]),
            "pays": sum(a[p]["net"] > 0 for p in both),
            "top": min(both, key=lambda p: a[p]["rank"]) if both else None,
        }
    return out


def sensitivity_check(
    params: CropParams, base: list[dict], summary: dict[str, dict], field: dict[str, float]
) -> dict:
    """The prior sensitivity as the parameter file records it (`info`): the field SD at the default severity
    under the heterogeneity priors' scales, and the largest changes in what is served under each refit."""
    sev = params.inputs[params.severity_input].default
    het = [k for k in summary if k.startswith("heterogeneity")]
    prog = [k for k in summary if k.startswith("program")]

    def changes(keys):
        return "; ".join(
            f"{k.split(' priors ')[1]}: chance to break even by at most {summary[k]['max_abs_dchance']:.3f}, "
            f"expected net by at most ${summary[k]['max_abs_dnet']:.2f}, {len(summary[k]['rank_changes'])} of "
            f"{summary[k]['programs']} programs change rank, {summary[k]['pays']} expected to pay"
            for k in keys
        )

    return {
        "name": "prior sensitivity: the model refitted with the heterogeneity priors' scale and the program-SD "
        "priors' scale halved and doubled (review C R2, R4)",
        "result": "info",
        "detail": f"field SD at the default severity ({sev:g}): "
        + " / ".join(f"{field[k]:.4f}" for k in (het[0], "published", het[1]))
        + " (heterogeneity priors × 0.5 / × 1 / × 2). At the default class and costs, "
        f"{sum(r['net'] > 0 for r in base)} of {len(base)} programs expected to pay; under the heterogeneity "
        f"priors {changes(het)}; under the program-SD priors {changes(prog)}.",
    }


# ── publishing ──


def build(
    crop: str,
    fj: dict,
    summary: dict,
    checks: list[dict],
    sampler: dict,
    legacy: dict,
    fitted: dict,
    priors: dict | None = None,
    catalog: ProductCatalog | None = None,
    commit: str | None = None,
) -> dict:
    """The parameter file's content. `fitted`: the published model's fit (`fitted_data`); `priors`: the
    Bayesian model's (`bayes.Priors.to_dict`); `catalog`: the product catalog the parts are checked against
    (default `params/products.json`); `commit`: the pipeline's, as the gate read it (default: read now)."""
    catalog = catalog or load_products()
    form = fj["model"]["form"]
    terms = form_terms(form)
    if form["terms"] != [t["name"] for t in terms]:
        raise PublishError(
            f"{crop}: fit.json's form terms {form['terms']} differ from {[t['name'] for t in terms]}"
        )
    for t in terms:
        if t.get("input") == "severity":
            t["input"] = SEVERITY_INPUT[crop]
        # D30: a term with a random slope carries its posterior mean variance (the API adds it × x²)
        if t["name"] in summary.get("slope_variance", {}):
            t["field_variance"] = float(summary["slope_variance"][t["name"]])
    sev = SEVERITY_INPUT[crop]
    unit = legacy["inputs"][sev]["unit"]
    step = 0.1 if crop == "corn" else legacy["inputs"][sev]["step"]
    classes = pressure_classes(fj, step, unit, severity_max(crop, legacy))
    ins, default = inputs(crop, legacy, classes)

    programs = []
    published = [p for p in fj["programs"] if (p.get("data") or {}).get("publish")]
    for p in published:
        c = program_spec(crop, p["name"], legacy, catalog)
        fitted_passes = p.get("applications")
        if crop in SURVEY_IDS and fitted_passes is not None and int(fitted_passes) != c.applications:
            raise PublishError(
                f"{crop}: {p['name']}: {fitted_passes} applications in the fit, {c.applications} in its parts"
            )
        if crop in SURVEY_IDS:
            if p["name"] not in SURVEY_IDS[crop]:
                raise PublishError(f"{crop}: {p['name']} has no id in SURVEY_IDS: give it the next free one")
            pid = SURVEY_IDS[crop][p["name"]]
        elif p["name"] in LEGACY[crop]:
            pid = next(x["id"] for x in legacy["programs"] if x["name"] == LEGACY[crop][p["name"]])
        else:
            pid = NEW[crop][p["name"]].id
        s = summary["programs"][p["name"]]
        extra = fj["published"]["programs"][p["name"]]
        if fj["published"]["terms"] != summary["terms"]:
            raise PublishError(f"{crop}: the published block's terms differ from the posterior's")
        cov = np.asarray(s["covariance"]) + np.asarray(extra["theta_covariance"])
        cov = (cov + cov.T) / 2
        programs.append(
            {
                "id": pid,
                "name": p["name"],
                "rate": c.rate,
                "applications": c.applications,
                "at_planting": at_planting(p["name"], c.applications),
                "parts": c.parts,
                "theta": theta(crop, p) if "diseases" not in fj else dict(extra["theta"]),
                "theta_se": {theta_key(crop, k): float(v) for k, v in extra["theta_se"].items()},
                "theta_gradient": {
                    theta_key(crop, k): [float(v) for v in g] for k, g in extra["theta_gradient"].items()
                },
                "coefficients": dict(zip(summary["terms"], (float(v) for v in s["mean"]), strict=True)),
                "covariance": [[float(v) for v in row] for row in cov],
                "observed_ranges": observed_ranges(crop, p),
                "data": {
                    **data_summary(p),
                    "class_trials": extra["class_trials"],
                    **disease_trials(fj, p["name"]),
                },
                "treatments": p["members"],
                "notes": c.notes,
            }
        )
    programs.sort(key=lambda x: x["id"])
    checks = [*checks, cost_check(crop, programs, catalog)]
    src = fj["source"]
    lprov = legacy["provenance"]
    out = {
        "crop": crop,
        "name": NAMES.get(crop, legacy["name"]),
        "version": "",
        "provenance": {
            "source": f"pipeline/publish.py: pipeline/build/{crop}/fit.json (the REML fit, D16) and the "
            "Bayesian hierarchical model's posterior (pipeline/fit/bayes.py), from the trial-data export below",
            "data_years": f"{fitted['first_year']}–{fitted['last_year']}",
            "citation": lprov["citation"],
            "doi": lprov["doi"],
            "references": REFERENCES,
            "notes": NOTES[crop] + fit_notes(crop, fj),
            "caution": caution(fj),
            "data": {
                "system": src["export"]["system"],
                "exported": src["export"]["exported"],
                "tables": src["export"]["tables"],
                "ingest_sha256": src["ingest_sha256"],
                "rows": int(src["rows"]),
                "trials": int(src["trials"]),
            },
            "trials": int(fitted["trials"]),
            "rows": int(fitted["rows"]),
            "fit": {
                "model": "Bayesian hierarchical meta-analytic model: posterior summaries (pipeline.fit.bayes)",
                "model_version": _bayes().VERSION,
                "reml_model": f"{fj['model']['name']} ({fj['model']['version']})",
                "weights": "moderated sampling variances at the unit's mean yield: "
                + fj["model"]["weights"]["method"],
                "fitted": fj["fitted"],
                "published": dt.date.today().isoformat(),
                "pipeline_commit": commit or git_commit(),
                "seed": SEED,
                "sampler": sampler,
                "priors": priors or {},
                "checks": checks,
            },
        },
        "form": {
            "name": form["name"],
            "expression": form["expression"],
            "terms": terms,
            "fixed_at_zero": form.get("fixed_at_zero", []),
            "chosen_by": form["chosen_by"],
            "scale": form.get("scale", "proportion"),  # D37: the response scale of the fit's rows
        },
        "field_sd": {
            "input": sev,
            "k": summary["field_variance"]["k"],
            "log_variance": summary["field_variance"]["log_variance"],
        },
        "field_sd_basis": field_sd_basis(fj, summary),
        "severity_input": sev,
        "severity_scale": SEVERITY_SCALE[crop],
        "pressure_classes": classes,
        "default_pressure_class": default,
        "thin_below": THIN_BELOW,
        "class_thin_below": int(fj["pressure_classes"]["thin_below"]),
        **({"class_unit": CLASS_UNIT[crop]} if crop in CLASS_UNIT else {}),
        "inputs": ins,
        "programs": programs,
        **diseases(fj),
    }
    return out


def fitted_data(fj: dict, prob) -> dict:
    """What the published model was fitted on: its trials and rows (the Bayesian problem's) and their years, over
    every program in the fit, published or not."""
    fitted = [p["data"] for p in fj["programs"] if p["name"] in set(prob.programs)]
    return {
        "trials": len(set(prob.groups["trial"])),
        "rows": len(prob.y),
        "first_year": int(min(d["first_year"] for d in fitted)),
        "last_year": int(max(d["last_year"] for d in fitted)),
    }


def versioned(data: dict) -> dict:
    """`version` = `<fit date>-<sha256 of the content, without the version, publish date and commit>`."""
    core = json.loads(json.dumps(data))
    core.pop("version")
    for k in ("published", "pipeline_commit"):
        core["provenance"]["fit"].pop(k)
    digest = hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:7]
    return {**data, "version": f"{data['provenance']['fit']['fitted']}-{digest}"}


def _bayes():
    from pipeline.fit import bayes

    return bayes


def realism_check(params: CropParams, fj: dict, allow: bool) -> dict:
    """The realism gate (`checks.REALISM_RULE`) on the parameter file, through the API's own evaluation:
    every program over every input's published range, with the fit's observed maxima. A violation refuses
    publishing unless `allow` (recorded as flagged)."""
    from cpn_roi.service import for_disease
    from pipeline.fit import checks as fit_checks

    spec = fj["model"].get("realism_spec") or {}
    # without a disease, then with each disease the crop offers (D27: the disease is an input too)
    variants = [("", params)] + [
        (
            f" ({d.id})",
            params.model_copy(update={"programs": [for_disease(params, x, d) for x in params.programs]}),
        )
        for d in params.diseases
    ]
    failed, notes, sweeps, kink = [], {}, 0, 0.0
    for label, v in variants:
        r = fit_checks.params_realism(v, spec.get("max_observed"), spec.get("max_crop"))
        sweeps += len(r.table)
        kink = max(kink, float(r.table["kink"].max()))
        where = label.strip() or "no disease named"
        shape = r.gated
        diag = [x for x in r.violations if x not in shape]
        if shape:
            failed.append(f"{where}: {'; '.join(shape[:6])}")
        for x in diag:
            notes.setdefault(x, []).append(where)
    if failed and not allow:
        raise PublishError(f"{params.crop}: the parameters fail the realism check: {'; '.join(failed)}")
    return [
        {
            "name": "realism of shape (checks.REALISM_RULE (1), (2), (5)): smooth, monotone in severity, intervals "
            "that never collapse, over every input's published range"
            + (", without a disease named and with each disease" if params.diseases else ""),
            "result": "flagged" if failed else "passed",
            "detail": f"{sweeps} sweeps, largest kink index {kink:.2f} (limit {fit_checks.KINK_MAX:g})"
            + (f"; FAILED, published by override: {'; '.join(failed)}" if failed else ""),
        },
        {
            "name": "zero at zero and bounded by the data (checks.REALISM_RULE (3), (4); diagnostics, D28)",
            "result": "info",
            "detail": "; ".join(
                f"{x} ({'every case' if len(w) == len(variants) else ', '.join(w)})" for x, w in notes.items()
            )
            if notes
            else "no program off zero at no disease or above its data",
        },
    ]


# ── the gates (D28): each returns its check's text, or refuses. NaN never passes: every test is written as
# what must hold, so a comparison with NaN refuses ──


def gate_keep(commit: str, sensitivity: bool, out_dir: Path) -> None:
    """What goes into `params/` is kept: from a clean commit, with the prior-sensitivity refits run. Anything
    else is a trial run and needs a directory of its own (`--out`)."""
    if Path(out_dir).resolve() != PARAMS_DIR.resolve():
        return
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise PublishError(
            f"the pipeline's commit is {commit!r}: publish to params/ from a clean commit (or --out DIR for a trial)"
        )
    if not sensitivity:
        raise PublishError("--no-sensitivity is for a trial: give --out DIR, params/ keeps full publishes")


def gate_calibration(crop: str, cal: dict | None, allow: bool) -> str:
    if cal is None:
        raise PublishError(f"{crop}: fit.json has no calibration (rerun the fit)")
    if cal["passed"] is not True and not allow:
        raise PublishError(
            f"{crop}: the fit fails calibration by pressure class: {'; '.join(cal['failures'])}"
        )
    return (
        "; ".join(
            f"{c['class']}: observed {c['observed']:.3f}, predicted {c['predicted']:.3f}, gap {c['gap']:+.3f} "
            f"(SE {c['se']:.3f}, {c['environments']} environments{'' if c['gated'] else ', not gated'})"
            for c in cal["classes"]
        )
        + f"; joint χ² p = {cal['p']:.3f}"
        + ("" if cal["passed"] is True else f"; FAILED ({'; '.join(cal['failures'])}), published by override")
    )


def gate_reml(crop: str, fj: dict, reml, terms: list[str]) -> str:
    """The Bayesian problem is the published model: its REML fit gives fit.json's coefficients back."""
    worst, where = 0.0, ""
    for p in fj["programs"]:
        for t in terms:
            se = float(np.sqrt(reml.coefficient_cov[p["name"]].loc[t, t]))
            d = abs(float(reml.coefficients.loc[p["name"], t]) - p["coefficients"][t]) / max(se, 1e-12)
            if not d <= worst:  # larger, or NaN
                worst, where = d, f"{p['name']}, {t}"
            if not d <= REML_REPRODUCED:
                raise PublishError(
                    f"{crop}: the Bayesian problem's REML fit differs from fit.json by {worst:.2g} SE ({where})"
                )
    return f"its REML fit reproduces fit.json's coefficients to {worst:.1g} SE"


def gate_convergence(crop: str, summary: dict) -> str:
    conv = (
        f"max split R-hat {summary['max_rhat']:.4f} (≤ {CONVERGENCE['max_rhat']}), min ESS "
        f"{summary['min_ess']:.0f} (≥ {CONVERGENCE['min_ess']}), divergences {summary['divergences']}"
    )
    if not (
        summary["max_rhat"] <= CONVERGENCE["max_rhat"]
        and summary["min_ess"] >= CONVERGENCE["min_ess"]
        and summary["divergences"] <= CONVERGENCE["divergences"]
    ):
        raise PublishError(f"{crop}: the sampler did not converge: {conv}")
    return conv


def gate_efficacy(crop: str, fj: dict, build: Path = BUILD) -> None:
    """A crop with θ by disease (D27): the efficacy fit describes today's rows, and is the one this fit used."""
    if "diseases" not in fj:
        return
    from pipeline.fit import efficacy

    why = efficacy.mismatches(build)
    if fj["diseases"]["efficacy"].get("sha256") != efficacy.file_sha(build / crop / "efficacy.json"):
        why.append(f"fit.json took θ from another efficacy fit: rerun `python -m pipeline.fit.{crop}`")
    if why:
        raise PublishError(f"{crop}: {'; '.join(why)}")


def publish(
    crop: str,
    out_dir: Path = PARAMS_DIR,
    allow_miscalibration: bool = False,
    allow_unrealistic: bool = False,
    sensitivity: bool = True,
) -> Path:
    commit = git_commit()  # once: a file edited while the sampler runs isn't what is published
    gate_keep(commit, sensitivity, out_dir)
    bayes = _bayes()
    fj = bayes.fit_json(crop)
    ingest = json.loads((BUILD / crop / "ingest.json").read_text())
    if ingest["sha256"] != fj["source"]["ingest_sha256"]:
        raise PublishError(f"{crop}: fit.json is older than the ingest: run `python -m pipeline.fit.{crop}`")
    legacy = crop_base(crop)
    published = published_names(fj)

    gate_efficacy(crop, fj)
    cal = fj["model"].get("calibration")
    cal_detail = gate_calibration(crop, cal, allow_miscalibration)
    crop_model = bayes.load(crop)
    reml = bayes.reml(crop_model.prob)
    reproduced = gate_reml(crop, fj, reml, list(crop_model.prob.fixed))

    priors = bayes.default_priors(crop_model.prob)
    post = bayes.sample(crop_model.prob, priors, seed=SEED, **SAMPLER)
    summary = bayes.posterior_summary(crop_model, post, published)
    agree = agreement(fj, summary, published)
    zmax = max(abs(r["z"]) for r in agree)
    conv = gate_convergence(crop, summary)
    disagree = [r for r in agree if abs(r["z"]) > AGREE_SE]  # a diagnostic since D28, not a gate
    checks = [
        {
            "name": "calibration by pressure class (response.CALIBRATION_RULE)",
            "result": "passed" if cal["passed"] else "flagged",
            "detail": cal_detail,
        },
        {
            "name": "the Bayesian model is the published REML model",
            "result": "passed",
            "detail": reproduced,
        },
        {
            "name": "posterior means beside REML (a diagnostic, D28)",
            "result": "info",
            "detail": f"max |posterior mean − REML| / REML SE = {zmax:.2f} over {len(agree)} program terms; "
            f"{len(disagree)} over {AGREE_SE}"
            + (
                ": " + "; ".join(f"{r['program']} {r['term']} {r['z']:+.2f}" for r in disagree[:8])
                if disagree
                else ""
            ),
        },
        {"name": "sampler convergence", "result": "passed", "detail": conv},
        {
            "name": "the field variance's closed form against the posterior (D21)",
            "result": "passed" if summary["field_variance"]["max_relative_error"] <= FIELD_TOL else "flagged",
            "detail": f"log E[σ²(S)] quadratic in log(1 + S/k): largest relative error "
            f"{summary['field_variance']['max_relative_error']:.2g} over S 0–"
            f"{summary['field_variance']['severity_max']:g} (limit {FIELD_TOL:g})",
        },
        *behaviour_checks(fj),
    ]
    sampler = {
        "chains": post.settings["chains"],
        "warmup": post.settings["warmup"],
        "draws": post.settings["draws"],
        "target_accept": post.settings["target_accept"],
        "max_rhat": round(summary["max_rhat"], 4),
        "min_ess": round(summary["min_ess"]),
        "divergences": summary["divergences"],
    }
    fitted = fitted_data(fj, crop_model.prob)
    prior_record = priors.to_dict(crop_model.prob)
    catalog = load_products()  # one catalog for the parts' check, the behaviour checks and the report
    data = build(crop, fj, summary, checks, sampler, legacy, fitted, prior_record, catalog, commit)
    params = parse_params(versioned(data))  # validate (the checks below need the parsed form)
    field_check, field_rows = field_sd_check(params, reml.field_sd_at)
    data["provenance"]["fit"]["checks"].append(field_check)
    data["provenance"]["fit"]["checks"].extend(realism_check(params, fj, allow_unrealistic))
    data["provenance"]["fit"]["checks"].append(pays_check(params, catalog))

    # prior sensitivity: the same model under other prior scales, through the same build and the service
    base = served(params, catalog)
    sens: dict = {"served": {"published": base}, "run": sensitivity}
    if sensitivity:
        alt_served, alt_sampler = {}, {}
        sev_default = params.inputs[params.severity_input].default
        field_at = {"published": params.field_sd.at(sev_default)}  # type: ignore[union-attr]
        for label, (kw, offset) in SENSITIVITY.items():
            ps = bayes.sample(
                crop_model.prob, bayes.default_priors(crop_model.prob, **kw), seed=SEED + offset, **SAMPLER
            )
            ss = bayes.posterior_summary(crop_model, ps, published)
            alt = parse_params(
                versioned(build(crop, fj, ss, [], sampler, legacy, fitted, prior_record, catalog))
            )
            alt_served[label] = served(alt, catalog)
            alt_sampler[label] = {k: ss[k] for k in ("max_rhat", "min_ess", "divergences")}
            field_at[label] = alt.field_sd.at(sev_default)  # type: ignore[union-attr]
            for r in field_rows:
                r[label] = alt.field_sd.at(r["severity"])  # type: ignore[union-attr]
        sens["served"] |= alt_served
        sens["sampler"] = alt_sampler
        sens["summary"] = sensitivity_summary(base, alt_served)
        data["provenance"]["fit"]["checks"].append(sensitivity_check(params, base, sens["summary"], field_at))
    else:
        data["provenance"]["fit"]["checks"].append(
            {
                "name": "prior sensitivity (review C R2, R4)",
                "result": "info",
                "detail": "not run (--no-sensitivity): not a publish to keep",
            }
        )
    data = versioned(data)
    parse_params(data)

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{crop}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    components = bayes.field_components(crop_model.prob, reml, post)
    report(
        crop,
        data,
        agree,
        summary,
        fj,
        field_rows,
        components,
        sens,
        comparison_report(crop, prior_record),
        catalog,
        # a trial's report goes with it: build/<crop>/publish.md describes the published file
        out=None if out_dir.resolve() == PARAMS_DIR.resolve() else out_dir,
    )
    return path


def comparison_report(crop: str, priors: dict) -> str:
    """Whether `build/<crop>/bayes.md` (the comparison report, `pipeline.fit.bayes`) describes the model
    being published: the same fit.json, model version and priors. A line for `publish.md`; a stale report
    is also printed as a warning (review C, R2: reports from before D22 went on being read)."""
    bayes = _bayes()
    path = BUILD / crop / "bayes.json"
    stamp = bayes.fit_stamp(crop)
    rerun = f"rerun `uv run --group bayes python -m pipeline.fit.bayes {crop}`"
    if not path.exists():
        line = f"**No comparison report** (`bayes.md`): {rerun}."
    else:
        bj = json.loads(path.read_text())
        why = []
        if (bj.get("fit") or {}).get("sha256") != stamp["sha256"]:
            why.append("it describes another fit.json")
        if bj.get("version") != stamp["version"]:
            why.append(f"its model is {bj.get('version')!r}, not {stamp['version']!r}")
        if (bj.get("model") or {}).get("priors") != json.loads(json.dumps(priors)):
            why.append("its priors differ")
        if not why:
            return (
                f"The comparison report `bayes.md` (written {bj['fitted']}) describes this model: the same "
                f"fit.json (sha256 {stamp['sha256'][:12]}), `{stamp['version']}` and priors."
            )
        line = f"**The comparison report `bayes.md` is stale** ({'; '.join(why)}): {rerun}."
    print(f"{crop}: warning: {line.replace('**', '').replace('`', '')}", file=sys.stderr)
    return line


def report(
    crop: str,
    data: dict,
    agree: list[dict],
    summary: dict,
    fj: dict,
    field_rows: list[dict],
    components,
    sens: dict,
    comparison: str,
    catalog: ProductCatalog | None = None,
    out: Path | None = None,
) -> None:
    import pandas as pd

    from pipeline.fit.report import _clean, md_table

    out = out or BUILD / crop
    (out / "publish.json").write_text(
        json.dumps(
            _clean(
                {
                    "version": data["version"],
                    "agreement": agree,
                    "summary": summary,
                    "field_sd": field_rows,
                    "field_components": components,
                    "sensitivity": sens,
                }
            ),
            indent=1,
        )
        + "\n"
    )
    a = pd.DataFrame(agree)
    progs = pd.DataFrame(
        [
            {
                "id": p["id"],
                "program": p["name"],
                "trials": p["data"]["trials"],
                "thin": p["data"]["thin"],
                **{f"{t}": v for t, v in p["coefficients"].items()},
                "default_cost": program_cost(
                    catalog_build.as_parts(p["parts"]), default_prices(catalog or load_products())
                ),
            }
            for p in data["programs"]
        ]
    )
    checks = pd.DataFrame(data["provenance"]["fit"]["checks"])
    text = [
        f"# {crop.capitalize()}: published parameters {data['version']}\n",
        f"`params/{crop}.json` from `pipeline/build/{crop}/fit.json` (fitted {fj['fitted']}) and the Bayesian "
        f"model's posterior (seed {SEED}). {data['field_sd_basis']}\n",
        "## Checks\n",
        md_table(checks),
        "## Posterior vs REML\n",
        f"Per program and term: `z` = (posterior mean − REML) / REML SE (a diagnostic since D28; |z| > {AGREE_SE} "
        "is listed in the checks). Where they part, REML usually holds a variance at its boundary.\n",
        md_table(a, 4),
        "## The field SD: published vs REML\n",
        f"At each pressure class's representative severity, against the reporting line max({FIELD_SD_REL:g} × REML, "
        f"{FIELD_SD_ABS:g}) (`limit`; a diagnostic since D28). REML is not the truth and the target is not a ratio "
        "of 1. The last "
        "columns are the field SD with the priors' scales halved and doubled: if the data set the number, it "
        "does not move with the heterogeneity priors' scale.\n",
        md_table(pd.DataFrame(field_rows), 4),
        "Its parts at the mean severity: REML's SD beside the posterior's (root mean square, the published "
        "summary), and each part's share of the field variance. A grouping REML puts near 0 that holds a large "
        "posterior share is variance from the prior:\n",
        md_table(components, 4),
        "## Prior sensitivity: what the tool would serve\n",
        *sensitivity_report(sens, md_table),
        "## The comparison report\n",
        comparison + "\n",
        "## Programs\n",
        md_table(progs, 4),
    ]
    (out / "publish.md").write_text("\n".join(text))


def sensitivity_report(sens: dict, md_table) -> list[str]:
    """`publish.md`'s section on the prior-sensitivity refits: per program at the defaults, the rank, the
    expected net benefit and the chance to break even under each."""
    import pandas as pd

    base = sens["served"]["published"]
    if not sens["run"]:
        return ["Not run (`--no-sensitivity`).\n"]
    labels = [k for k in sens["served"] if k != "published"]

    def table(keys: list[str], fields: list[str]) -> pd.DataFrame:
        rows = []
        for r in base:
            row: dict = {"program": r["program"]}
            for f in fields:
                for k in [keys[0], "published", keys[1]]:
                    alt = {x["program"]: x for x in sens["served"][k]}.get(r["program"])
                    short = "× 1" if k == "published" else k.split(" priors ")[1]
                    row[f"{f} {short}"] = None if alt is None else alt[f]
            rows.append(row)
        return pd.DataFrame(rows)

    het = [k for k in labels if k.startswith("heterogeneity")]
    prog = [k for k in labels if k.startswith("program")]
    s = sens["summary"]
    lines = [
        "The model refitted with a prior scale halved and doubled, then built and evaluated as the published "
        "file is: per priced program at the default pressure class, yield, price and costs (the API's own "
        "results), in the published order. `× 1` is the published file.\n",
        "**The heterogeneity priors** (the groupings' total SD and the residual SD), which set the field SD "
        "and so the chance to break even:\n",
        md_table(table(het, ["chance", "net"]), 3),
        "**The program-SD priors** (how far a program may sit from the shared curve beyond its θ), which set "
        "how strongly each program is pulled toward the others (review C, R4):\n",
        md_table(table(prog, ["rank", "net", "chance"]), 3),
    ]
    for k in labels:
        v, d = s[k], sens["sampler"][k]
        lines.append(
            f"- {k}: chance to break even changes by at most {v['max_abs_dchance']:.3f}, expected net by at most "
            f"${v['max_abs_dnet']:.2f}; {len(v['rank_changes'])} of {v['programs']} programs change rank"
            + (f" ({', '.join(v['rank_changes'])})" if v["rank_changes"] else "")
            + f"; {v['pays']} expected to pay; first: {v['top']}. Sampler: R-hat ≤ {d['max_rhat']:.4f}, ESS ≥ "
            f"{d['min_ess']:.0f}, divergences {d['divergences']}.\n"
        )
    return lines


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.publish", description=__doc__.splitlines()[0])
    ap.add_argument("crops", nargs="*", help=f"any of {', '.join(CROPS)} (default: all)")
    ap.add_argument(
        "--allow-miscalibration",
        action="store_true",
        help="publish even when the fit fails calibration by pressure class (recorded as flagged)",
    )
    ap.add_argument(
        "--allow-unrealistic",
        action="store_true",
        help="publish even when the parameters fail the realism check (recorded as flagged)",
    )
    ap.add_argument(
        "--no-sensitivity",
        action="store_true",
        help="skip the prior-sensitivity refits (quicker; a trial, so it needs --out)",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=PARAMS_DIR,
        help="write a trial here instead of params/ (allowed from uncommitted changes)",
    )
    args = ap.parse_args(argv)
    if unknown := set(args.crops) - set(CROPS):
        ap.error(f"unknown crop(s) {', '.join(sorted(unknown))}; expected {', '.join(CROPS)}")
    import numpyro

    numpyro.set_host_device_count(4)
    status = 0
    for crop in args.crops or CROPS:
        try:
            path = publish(
                crop,
                args.out,
                allow_miscalibration=args.allow_miscalibration,
                allow_unrealistic=args.allow_unrealistic,
                sensitivity=not args.no_sensitivity,
            )
        except PublishError as e:
            print(f"{crop}: NOT PUBLISHED: {e}", file=sys.stderr)
            status = 1
            continue
        version = json.loads(path.read_text())["version"]
        print(
            f"{crop}: wrote {path} ({version}); report publish.md in "
            f"{f'pipeline/build/{crop}' if args.out == PARAMS_DIR else args.out}"
        )
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
