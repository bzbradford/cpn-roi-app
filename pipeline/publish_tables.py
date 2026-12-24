"""The publish step's tables and wording (`pipeline/publish.py`), per crop: each program's id, rate text and
passes, the display names, the model terms, the notes and references a parameter file carries, and the
published inputs' names, defaults and limits. No logic: the rules are in `publish.py`'s docstring.

Code outside the publish step keeps reading these as `publish.X`.
"""

from __future__ import annotations

from dataclasses import dataclass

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
        "The default application cost, $12 per acre, is near Iowa State University's 2026 averages for tall corn: "
        "$11.15 by ground rig, $12.00 by air and $12.50 by drone (2026 Iowa Farm Custom Rate Survey, Ag Decision "
        "Maker A3-10, FM 1698, March 2026).",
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

# The default application cost, $/acre per sprayer pass, where it isn't the base's $10 (D49, the maintainer,
# 2026-12-24). Corn: most of its programs are sprayed around tasseling, over a tall crop, which costs more. Iowa
# State University Extension, 2026 Iowa Farm Custom Rate Survey (Ag Decision Maker A3-10, FM 1698, revised March
# 2026; extension.iastate.edu/agdm/crops/pdf/a3-10.pdf), averages for spraying, materials not included: ground,
# self-propelled, tall crop $11.15 (65 responses), aerial $12.00 (54), drone $12.50 (47). `NOTES` cites it.
APPLICATION_COST = {"corn": 12}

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


# The severity input's maximum where it isn't the base's: white mold's DIX (D15, L28)
SEVERITY_MAX = {"soybean": 40}


# The pressure class the app opens on, per crop: the maintainer's choice (2026-12-12), moderate pressure,
# so the first answer a grower sees is at disease levels where programs can pay and the choice matters.
DEFAULT_CLASS = {
    "corn": "moderate",
    "soybean": "moderate-or-high",
    "soybean-foliar": "moderate",  # D39 (8)
    "alfalfa": "moderate",
}


DISEASE_NOTE = (
    "Naming the main disease uses each program's control of that disease (from the efficacy fit, D26) in place "
    "of its control over the trials' mix of diseases; the yield lost per point of disease is the same for "
    "every disease (D27). The severity is then that disease's: percent of leaf area with it."
)
