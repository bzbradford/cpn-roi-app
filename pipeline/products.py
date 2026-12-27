"""The product catalog (D40, D41): every product the published programs use, one default price per unit,
and each crop's program parts → `params/products.json` (schema `cpn_roi.products.ProductCatalog`).

    uv run python -m pipeline.products            # print the catalog and the cost moves; write nothing
    uv run python -m pipeline.products --write    # write params/products.json (from a clean commit)

**Products (`PRODUCTS`).** One row per product, hand-written: the id (a slug of the name; a product grouped
by its active ingredients, D38, takes them as its id: `azoxystrobin-propiconazole`, `fluazinam`,
`chlorothalonil-720`), the name as the programs write it, `generic` (the active ingredients, for those
products: they are listed after the branded ones), the active ingredients from the product list
(`cpn-trial-data/curation/schema/ingredients.csv`, by the product named in `curation`), and the unit its price
is per. Liquids are in fl oz, Endura (a water-dispersible granule) in oz. Badge SC's label rate is 1.5 pt;
it is priced per fl oz like every other liquid (1.5 pt = 24 fl oz), so the per-unit view needs no pints.
A product with no per-acre rate is priced per application (unit `application`): OxiDate 2.0 (its rate is
128 fl oz per 100 gal of spray).

**The default price, one per product (D41), by this rule:**
1. the 2024–25 U.S. fungicide cost summary's U.S. median ÷ its column's rate, where the summary prices the
   same product (at any rate) or, for a product grouped by its active ingredients, a product of the same
   ones (`SurveyPrice`; read by `pipeline.costs.read_survey`; the column's unit must be the product's,
   `costs.UNIT_READ` reading a heading that is wrong);
2. else the legacy calculator's default ÷ its rate, where a legacy program is that product alone
   (`LegacyPrice`, from `pipeline/legacy/params/`);
3. else the median of the retailer quotes in the soybean program cost workbook (white mold's legacy source,
   `RetailerPrice`; read by `pipeline.costs.read_retailer`): Domark (the maintainer, 2026-12-20);
4. else null, with the reason (`no_price`): the user gives the price, or the programs that use the product
   are left out (missing is null, never 0).
No proxies (D39): a branded product is not priced from a generic of its ingredients (Folicur: the summary's
'Generic teb'), nor from another formulation (Headline EC: the summary prices Headline SC; Topsin 4.5 FL:
its 'Topsin M' column, 3 quotes from $1.94 to $19.90, is unreliable). Delaro's column gives no rate, so it
takes the legacy price (the legacy default is that median read at 8 fl oz). Unused quotes in the retailer
workbook (Topsin's, OxiDate's) are in the products' notes, not used.

**Where the price comes from, for people and for the record.** `default_price_source` names the source for a
user, by name and date ('2024–25 U.S. fungicide cost summary'); `default_price_detail` is the full provenance
(file, column or row, the quotes, the arithmetic); `default_price_quotes` the number of quotes and their range
in $ per the product's unit (a per-acre quote ÷ the rate it was quoted at), where the quotes are known: the
summary's and the retailer workbook's, and a legacy default that is a known median of quotes (`LegacyPrice.quotes`:
Delaro's summary column). A retailer quote that can't be right is set aside by name (`RetailerPrice.set_aside`: Cobra's).

**Parts (`PARTS`).** Each published program, per crop, as its products: (product, rate per application in
the product's unit, uses). `uses` counts applications of the product (R3 fb R5: 2; a seed treatment or an
in-furrow application: 1, with no sprayer pass); a tank mix is one part per product, sprayed in one pass. **The rate
is the one most of the program's own trials applied** (D48, the maintainer, 2026-12-23: at another rate it
would control disease differently, so the cost has to be of what was tested; `usual_rates`, which
`tests/test_products.py` holds `PARTS` to where the fits' rows are built). A product can so have several
rates in a crop: Xyway LFR alone at 15.2 fl oz, before Topguard EQ at 10.5. The programs' default costs
change only where the one-price rule, a new price or these rates change them (`MOVES`). The publish step
writes them into the crop files and checks them (`problems`): every part a catalog product, `application`
products at rate 1 (`cpn_roi.products.part_problems`); the program's
rate text names every part's rate and unit, and nothing else but the extras a product allows
(`Def.rate_text`: Badge SC's 1.5 pt, OxiDate's 128 fl oz per 100 gal); the parts' sprayer passes (`passes`:
the uses of the parts not applied at planting, summed, or in a tank mix the most of any one) are the
program's.

**The move from per-program defaults (`PREVIOUS`, `MOVES`).** `PREVIOUS` is every published program's
default cost as the crop files had it before D41 (2026-12-20); at the catalog's default prices each program
costs the same, except the moves the one-price rule causes, each listed with its cause in `MOVES`
(`cost_moves`). The publish step records them, and an unlisted move, as a diagnostic; `tests/test_products.py`
holds the D41 transition to `MOVES` (retire that test when the catalog's prices next change).

**The file.** `params/products.json`: the products in this order (`cpn_roi.products.ordered` sorts them
for display), their default prices at full precision, basis (`survey`, `legacy`, `retailer` or null), source,
detail and quotes, and
provenance (the summary's and the retailer workbook's files and SHA-256, the legacy files, the publish date
and commit). Its version is
`<publish date>-<hash of the content>`; republishing the same content keeps the version.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import re
import statistics
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from cpn_roi.params import PARAMS_DIR, Part
from cpn_roi.products import APPLICATION, ProductCatalog, part_problems, program_cost
from pipeline import costs as cost_survey
from pipeline.trial_data import TRIAL_DATA

ROOT = Path(__file__).resolve().parents[1]
INGREDIENTS = TRIAL_DATA / "curation/schema/ingredients.csv"
LEGACY_PARAMS = ROOT / "pipeline/legacy/params"
CATALOG_FILE = PARAMS_DIR / "products.json"
FL_OZ, OZ = "fl oz", "oz"


class CatalogError(ValueError):
    """A product without a price rule that holds, or parts that don't agree with their program."""


@dataclass(frozen=True)
class SurveyPrice:
    """Priced from one column of the cost summary: its heading as written; `match`, how the column matches
    where it isn't the product's own name."""

    column: str
    match: str | None = None


@dataclass(frozen=True)
class LegacyPrice:
    """Priced from a legacy program that is this product alone: its crop, name and rate (in the product's
    unit; checked against the legacy rate text). `quotes`: where the legacy default is the median of known
    quotes, their source: ('retailer', the workbook's row) or ('survey', the summary's column), checked to give
    the legacy default at the legacy rate."""

    crop: str
    program: str
    rate: float
    quotes: tuple[str, str] | None = None


@dataclass(frozen=True)
class RetailerPrice:
    """Priced from the retailer workbook's quotes (`pipeline.costs.read_retailer`): its row's name and the
    rate the row was priced at (checked; for a product priced per application, the rate one application
    takes)."""

    row: str
    rate: float
    set_aside: tuple[tuple[float, str], ...] = ()  # quotes not used: $ per the row's unit, and why


@dataclass(frozen=True)
class Def:
    id: str
    name: str
    unit: str
    curation: str | None  # the product list's name, for the active ingredients
    generic: str | None = None
    survey: SurveyPrice | None = None
    legacy: LegacyPrice | None = None
    retailer: RetailerPrice | None = None
    no_price: str | None = None  # why there is no default price
    notes: tuple[str, ...] = ()
    planting: bool = False  # applied at planting (in furrow, on the seed): no sprayer pass
    rate_text: tuple[float, ...] = ()  # other numbers a program's rate text may give for it


SUMMARY = cost_survey.SURVEY_TITLE
NOT_IN_SUMMARY = f"not in the {SUMMARY}, and no legacy program prices it alone"
RETAILER_SOURCE = "Retailer quotes (soybean program costs, {year})"  # the user-facing source
# The legacy defaults' sources by crop, for the user-facing source: 'The earlier calculator's default (…)'
LEGACY_SOURCES = {
    "corn": f"the {SUMMARY}",
    "soybean": "retailer quotes, soybean program costs, 2025",
    "alfalfa": "its 2025 alfalfa cost survey",
}

PRODUCTS: tuple[Def, ...] = (
    Def("adastrio", "Adastrio", FL_OZ, "Adastrio", survey=SurveyPrice("Adastrio 8 fl oz")),
    Def("affiance", "Affiance", FL_OZ, "Affiance", survey=SurveyPrice("Affiance 15 fl oz")),
    Def("aproach", "Aproach", FL_OZ, "Aproach", survey=SurveyPrice("Aproach 8 fl oz")),
    Def(
        "aproach-prima",
        "Aproach Prima",
        FL_OZ,
        "Aproach Prima",
        survey=SurveyPrice("Aproach Prima 6.8 fl oz"),
    ),
    Def(
        "badge-sc",
        "Badge SC",
        FL_OZ,
        "Badge SC",
        no_price=NOT_IN_SUMMARY,
        notes=("Priced per fl oz: its label rate, 1.5 pt/acre, is 24 fl oz.",),
        rate_text=(1.5,),
    ),
    Def(
        "cobra",
        "Cobra",
        FL_OZ,
        "Cobra",
        retailer=RetailerPrice(
            "Cobra",
            8,
            set_aside=(
                (
                    153.7 / 128,
                    "$153.70 per gal beside $42.40 and $43.14: probably $53.70 mistyped (the maintainer, "
                    "2026-12-23)",
                ),
            ),
        ),
    ),
    Def(
        "delaro",
        "Delaro",
        FL_OZ,
        "Delaro",
        legacy=LegacyPrice("corn", "Delaro", 8, ("survey", "Delaro")),
        notes=(
            f"The {SUMMARY}'s 'Delaro' column gives no rate (U.S. median $18.905/acre): the legacy default, "
            "$18.91 at 8 fl oz, is that median read at 8 fl oz.",
        ),
    ),
    Def(
        "delaro-complete",
        "Delaro Complete",
        FL_OZ,
        "Delaro Complete",
        survey=SurveyPrice("Delaro Complete 8 fl oz"),
    ),
    Def(
        "domark",
        "Domark",
        FL_OZ,
        "Domark",
        retailer=RetailerPrice("Domark", 5),
        notes=("Which Domark (230 ME, 210 ME, Neo) the trials used is not recorded.",),
    ),
    Def(
        "endura",
        "Endura",
        OZ,
        "Endura",
        survey=SurveyPrice("Endura 8 oz/A"),
        notes=(
            "A water-dispersible granule: rates and price in oz of dry product.",
            f"One of the {SUMMARY}'s 4 quotes, MW10's $4.48, is a price per oz: read as $35.84/acre at 8 oz "
            "(pipeline/costs.py, QUOTE_FIX), so the median is $35.72, not the summary's $33.425.",
        ),
    ),
    Def(
        "folicur",
        "Folicur",
        FL_OZ,
        "Folicur",
        no_price=f"not in the {SUMMARY} (its 'Generic teb' column is a generic tebuconazole, a proxy: D39)",
    ),
    Def(
        "headline",
        "Headline",
        FL_OZ,
        "Headline",
        legacy=LegacyPrice("alfalfa", "Headline", 6),
        notes=(
            f"The alfalfa trials used Headline (EC); the {SUMMARY} prices Headline SC ($8.22/acre at 6 fl oz), "
            "another formulation, so the legacy price stays.",
        ),
    ),
    Def("headline-amp", "Headline AMP", FL_OZ, "Headline AMP", survey=SurveyPrice("Headline AMP 10 fl oz")),
    Def("lucento", "Lucento", FL_OZ, "Lucento", survey=SurveyPrice("Lucento, 5 fl oz")),
    Def("miravis-neo", "Miravis Neo", FL_OZ, "Miravis Neo", survey=SurveyPrice("Miravis Neo 13.7 fl oz")),
    Def("miravis-top", "Miravis Top", FL_OZ, "Miravis Top", survey=SurveyPrice("Miravis Top 13.7 fl oz")),
    Def(
        "oxidate-2-0",
        "OxiDate 2.0",
        APPLICATION,
        "OxiDate 2.0",
        no_price=f"its rate is per 100 gal of spray (128 fl oz/100 gal), not per acre, so it is priced per "
        f"acre per application; {NOT_IN_SUMMARY}",
        notes=(
            "The soybean program cost workbook priced it at $27/gal, assuming 20 gal of spray per acre: not used.",
        ),
        rate_text=(128, 100),
    ),
    Def("priaxor", "Priaxor", FL_OZ, "Priaxor", survey=SurveyPrice("Priaxor 5 fl oz")),
    Def("proline", "Proline", FL_OZ, "Proline", survey=SurveyPrice("Proline 5.7 fl oz")),
    Def("quadris", "Quadris", FL_OZ, "Quadris", survey=SurveyPrice("Quadris 6 fl oz")),
    Def("quilt-xcel", "Quilt Xcel", FL_OZ, "Quilt Xcel", survey=SurveyPrice("Quilt Xcel 10.5 fl oz")),
    Def("revytek", "Revytek", FL_OZ, "Revytek", survey=SurveyPrice("Revytek 8 fl oz")),
    Def("tilt", "Tilt", FL_OZ, "Tilt", survey=SurveyPrice("Tilt 4 fl oz")),
    Def("topguard-eq", "Topguard EQ", FL_OZ, "Topguard EQ", survey=SurveyPrice("Topguard EQ 5 fl oz")),
    Def(
        "topsin-4-5-fl",
        "Topsin 4.5 FL",
        FL_OZ,
        "Topsin 4.5 FL",
        no_price=f"the {SUMMARY}'s only thiophanate-methyl column is headed 'Topsin M 20 fl oz' (Topsin M is a "
        "wettable powder), with 3 quotes from $1.94 to $19.90 per acre: too few and too spread to use",
        notes=("The soybean program cost workbook has Topsin at $9.45/acre at 20 fl oz: not used.",),
    ),
    Def("trivapro", "Trivapro", FL_OZ, "Trivapro", survey=SurveyPrice("Trivapro 13.7 oz")),
    Def("veltyma", "Veltyma", FL_OZ, "Veltyma", survey=SurveyPrice("Velytma, 7 fl oz")),
    Def("viatude", "Viatude", FL_OZ, "Viatude", no_price=NOT_IN_SUMMARY),
    Def(
        "xyway-lfr",
        "Xyway LFR",
        FL_OZ,
        "Xyway LFR",
        survey=SurveyPrice("Xyway LFR 15.2 fl oz"),
        planting=True,
    ),
    Def(
        "azoxystrobin-propiconazole",
        "Generic (azoxystrobin + propiconazole)",
        FL_OZ,
        None,
        generic="azoxystrobin + propiconazole",
        survey=SurveyPrice("Generic azox+propi 10.5 fl oz", "a generic of the same active ingredients"),
        notes=(
            "Every generic azoxystrobin + propiconazole, a generic of Quilt Xcel (Tigris Azoxyprop, "
            "AzoxyProp, Trevo P), apart from the branded Quilt Xcel (D38).",
        ),
    ),
    Def(
        "chlorothalonil-720",
        "chlorothalonil 720 (Echo/Equus)",
        FL_OZ,
        "Echo 720",
        generic="chlorothalonil",
        no_price=f"no chlorothalonil column in the {SUMMARY}, and no legacy program prices it",
        notes=("A chlorothalonil 720 SC (Echo 720, Equus 720 SST): any of them.",),
    ),
    Def(
        "fluazinam",
        "fluazinam (Omega/Lektivar)",
        FL_OZ,
        "Omega 500F",
        generic="fluazinam",
        survey=SurveyPrice("Omega 500F 16 fl oz", "Omega 500F, one of the products grouped"),
        notes=("Omega 500F and Lektivar: the same active ingredient and concentration.",),
    ),
)

# ── parts ──

P = tuple[str, float, int]  # (product id, rate per application in its unit, uses)

PARTS: dict[str, dict[str, tuple[P, ...]]] = {
    "corn": {
        "Adastrio (foliar)": (("adastrio", 8, 1),),
        "Aproach Prima (foliar)": (("aproach-prima", 6.8, 1),),
        "Delaro (foliar)": (("delaro", 8, 1),),
        "Delaro Complete (foliar)": (("delaro-complete", 8, 1),),
        "Headline AMP (foliar)": (("headline-amp", 10, 1),),
        "Lucento (foliar)": (("lucento", 5, 1),),
        "Miravis Neo (foliar)": (("miravis-neo", 13.7, 1),),
        "Proline (foliar)": (("proline", 5.7, 1),),
        "Quadris (foliar)": (("quadris", 6, 1),),
        "Quilt Xcel (foliar)": (("quilt-xcel", 10.5, 1),),
        "Revytek (foliar)": (("revytek", 8, 1),),
        "Tilt (foliar)": (("tilt", 4, 1),),
        "Topguard EQ (foliar)": (("topguard-eq", 5, 1),),
        "Trivapro (foliar)": (("trivapro", 13.7, 1),),
        "Veltyma (foliar)": (("veltyma", 7, 1),),
        "Xyway LFR (at planting)": (("xyway-lfr", 15.2, 1),),
        "Xyway LFR (at planting) fb Topguard EQ (foliar)": (("xyway-lfr", 10.5, 1), ("topguard-eq", 5, 1)),
        "Xyway LFR (at planting) fb Lucento (foliar)": (("xyway-lfr", 8.35, 1), ("lucento", 5, 1)),
        "Xyway LFR (at planting) fb Trivapro (foliar)": (("xyway-lfr", 15.2, 1), ("trivapro", 13.7, 1)),
    },
    "soybean": {
        "Cobra @ V4/V5": (("cobra", 8, 1),),
        "Cobra @ V4/V5 fb Domark @ R3": (("cobra", 8, 1), ("domark", 5, 1)),
        "Delaro Complete @ R3": (("delaro-complete", 8, 1),),
        "Endura @ R1": (("endura", 8, 1),),
        "Endura @ R2": (("endura", 8, 1),),
        "Endura @ R3": (("endura", 8, 1),),
        "Endura @ R1 fb R3": (("endura", 8, 2),),
        "Endura @ Sporecaster": (("endura", 8, 1),),
        "Miravis Neo @ R3": (("miravis-neo", 16, 1),),
        "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3": (
            ("fluazinam", 12, 1),
            ("miravis-neo", 13.7, 1),
        ),
        "fluazinam (Omega/Lektivar) @ R1 fb R3": (("fluazinam", 16, 2),),
        "fluazinam (Omega/Lektivar) @ R3": (("fluazinam", 16, 1),),
    },
    "soybean-foliar": {
        "Adastrio @ R3": (("adastrio", 8, 1),),
        "Affiance @ R3": (("affiance", 14, 1),),
        "Aproach Prima @ R3": (("aproach-prima", 6.8, 1),),
        "Badge SC @ R3": (("badge-sc", 24, 1),),
        "Delaro Complete @ R3": (("delaro-complete", 8, 1),),
        "Delaro Complete @ R3 fb R5": (("delaro-complete", 8, 2),),
        "Delaro Complete @ R5": (("delaro-complete", 8, 1),),
        "Generic (azoxystrobin + propiconazole) @ R3": (("azoxystrobin-propiconazole", 12, 1),),
        "Generic (azoxystrobin + propiconazole) @ R5": (("azoxystrobin-propiconazole", 12, 1),),
        "Lucento @ R3": (("lucento", 5, 1),),
        "Miravis Neo @ R3": (("miravis-neo", 13.7, 1),),
        "Miravis Top @ R3": (("miravis-top", 13.7, 1),),
        "Miravis Top @ R3 fb R5": (("miravis-top", 13.7, 2),),
        "Miravis Top @ R5": (("miravis-top", 13.7, 1),),
        "OxiDate 2.0 @ R3": (("oxidate-2-0", 1, 1),),
        "Quadris @ R3": (("quadris", 6, 1),),
        "Revytek @ R3": (("revytek", 8, 1),),
        "Topguard EQ @ R3": (("topguard-eq", 5, 1),),
        "Topsin 4.5 FL @ R3": (("topsin-4-5-fl", 20, 1),),
        "Trivapro @ R3": (("trivapro", 13.7, 1),),
        "Veltyma @ R3": (("veltyma", 7, 1),),
        "Viatude @ R3": (("viatude", 16, 1),),
        "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3": (
            ("chlorothalonil-720", 36, 1),
            ("folicur", 4, 1),
            ("topsin-4-5-fl", 20, 1),
        ),
    },
    "alfalfa": {
        "Aproach": (("aproach", 6, 1),),
        "Headline": (("headline", 6, 1),),
        "Priaxor": (("priaxor", 4, 1),),
        "Quadris": (("quadris", 6, 1),),
    },
}

# Rate texts for the crop without a legacy app (soybean foliar) where the parts' own wording isn't enough
RATE_TEXT = {
    "soybean-foliar": {
        "Badge SC @ R3": "1.5 pt (24 fl oz)",
        "OxiDate 2.0 @ R3": "128 fl oz/100 gal of spray",
    }
}

# ── the move from per-program defaults ──

# Each published program's default cost ($/acre) in the crop files before D41: corn 2026-12-17-0626648, white
# mold 2026-12-19-10f1dfd, soybean foliar 2026-12-19-f4af054, alfalfa 2026-12-16-52195fb. Null: none.
PREVIOUS: dict[str, dict[str, float | None]] = {
    "corn": {
        "Adastrio (foliar)": 20.0, "Aproach Prima (foliar)": 15.4, "Delaro (foliar)": 18.91,
        "Delaro Complete (foliar)": 23.44, "Headline AMP (foliar)": 14.52, "Lucento (foliar)": 18.55,
        "Miravis Neo (foliar)": 23.71, "Proline (foliar)": 26.39, "Quadris (foliar)": 7.2,
        "Quilt Xcel (foliar)": 10.5, "Revytek (foliar)": 23.4, "Tilt (foliar)": 3.23, "Topguard EQ (foliar)": 11.99,
        "Trivapro (foliar)": 20.23, "Veltyma (foliar)": 22.7, "Xyway LFR (at planting)": 22.98,
        "Xyway LFR (at planting) fb Topguard EQ (foliar)": 34.97,
        "Xyway LFR (at planting) fb Lucento (foliar)": 41.53,
        "Xyway LFR (at planting) fb Trivapro (foliar)": 43.21,
    },
    "soybean": {
        "Cobra @ V4/V5": 2.7, "Delaro Complete @ R3": 27.03, "Endura @ R1 fb R3": 82.64, "Endura @ R3": 41.32,
        "Miravis Neo @ R3": 27.92, "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3": 86.96,
        "fluazinam (Omega/Lektivar) @ R3": 59.04, "Cobra @ V4/V5 fb Domark @ R3": None,
        "Endura @ Sporecaster": 41.32,
    },
    "soybean-foliar": {
        "Adastrio @ R3": 20.0, "Affiance @ R3": 11.54, "Aproach Prima @ R3": 15.4, "Badge SC @ R3": None,
        "Delaro Complete @ R3": 23.44, "Delaro Complete @ R3 fb R5": 46.88, "Delaro Complete @ R5": 23.44,
        "Generic (azoxystrobin + propiconazole) @ R3": 8.77, "Generic (azoxystrobin + propiconazole) @ R5": 8.77,
        "Lucento @ R3": 18.55, "Miravis Neo @ R3": 23.71, "Miravis Top @ R3": 20.0, "Miravis Top @ R3 fb R5": 40.0,
        "Miravis Top @ R5": 20.0, "OxiDate 2.0 @ R3": None, "Quadris @ R3": 7.2, "Revytek @ R3": 23.4,
        "Topguard EQ @ R3": 11.99, "Topsin 4.5 FL @ R3": None, "Trivapro @ R3": 20.23, "Veltyma @ R3": 22.7,
        "Viatude @ R3": None, "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3": None,
    },
    "alfalfa": {"Aproach": 13.59, "Headline": 9.61, "Priaxor": 17.81, "Quadris": 14.77},
}  # fmt: skip

WHITE_MOLD = "white mold's legacy default (the soybean program cost workbook's retailer quotes, L8)"
ALFALFA = "alfalfa's legacy default (the 2025 alfalfa cost survey, unconfirmed)"
SUMMARY_PRICE = f"the {SUMMARY}'s U.S. median per unit"
RETAILER_QUOTES = "the soybean program cost workbook's retailer quotes, their median"


@dataclass(frozen=True)
class Move:
    new: float | None
    why: str


# The defaults that move (crop → program → the new default and why): by the one-price rule, the retailer
# price given to Domark (2026-12-20), and the rates and Cobra's quote of D48 (2026-12-23)
MOVES: dict[str, dict[str, Move]] = {
    "corn": {
        "Quilt Xcel (foliar)": Move(
            14.27,
            f"L34: the legacy $10.50 is the rate (10.5 fl oz), not a price; {SUMMARY_PRICE}, $14.27 at 10.5",
        ),
        "Xyway LFR (at planting) fb Topguard EQ (foliar)": Move(
            27.86, "Xyway LFR at its trials' 10.5 fl oz, $15.87 (was 15.2, $22.98; D48) + Topguard EQ $11.99"
        ),
        "Xyway LFR (at planting) fb Lucento (foliar)": Move(
            31.17, "Xyway LFR at its trials' 8.35 fl oz, $12.62 (was 15.2, $22.98; D48) + Lucento $18.55"
        ),
    },
    "soybean": {
        "Delaro Complete @ R3": Move(
            23.44, f"{WHITE_MOLD} $27.03 → {SUMMARY_PRICE} (corn's and soybean foliar's)"
        ),
        "Endura @ R3": Move(
            35.72,
            f"{WHITE_MOLD} $41.32 → {SUMMARY_PRICE}, $35.72 at 8 oz with MW10's per-oz quote read per acre",
        ),
        "Endura @ R1 fb R3": Move(71.44, f"2 × Endura's: {WHITE_MOLD} 2 × $41.32 → {SUMMARY_PRICE}"),
        "Endura @ Sporecaster": Move(35.72, "priced as Endura @ R3"),
        "Miravis Neo @ R3": Move(27.69, f"{WHITE_MOLD} $27.92 → {SUMMARY_PRICE}, at 16 fl oz"),
        "fluazinam (Omega/Lektivar) @ R3": Move(
            58.75, f"{WHITE_MOLD} $59.04 → {SUMMARY_PRICE} (Omega 500F, $58.75 at 16 fl oz)"
        ),
        "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3": Move(
            67.77,
            "its parts at the summary's prices and its trials' rates (D48): fluazinam $44.06 (12 fl oz, was 16) + "
            "Miravis Neo $23.71 (13.7 fl oz)",
        ),
        "Cobra @ V4/V5": Move(2.67, "the retailer quotes' median, without the one of $153.70 per gal"),
        "Cobra @ V4/V5 fb Domark @ R3": Move(12.20, f"none → Cobra $2.67 + Domark $9.53 ({RETAILER_QUOTES})"),
    },
    "alfalfa": {
        "Aproach": Move(10.23, f"{ALFALFA} $13.59 at 6 fl oz → {SUMMARY_PRICE} ($13.64 at 8 fl oz) at 6"),
        "Priaxor": Move(15.28, f"{ALFALFA} $17.81 at 4 fl oz → {SUMMARY_PRICE} ($19.10 at 5 fl oz) at 4"),
        "Quadris": Move(7.20, f"{ALFALFA} $14.77 at 9 fl oz → {SUMMARY_PRICE} at its trials' 6 fl oz"),
    },
    "soybean-foliar": {},
}


# ── building the catalog ──


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")


def ingredients(path: Path = INGREDIENTS) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    if not path.exists():
        raise CatalogError(
            f"{path}: the ingredient list is not here (it is in the trial-data project, trial_data.py)"
        )
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["product"], []).append(r["active_ingredient"])
    return out


def _money(x: float) -> str:
    return f"${x:.2f}" if abs(round(x, 2) - x) < 1e-9 else f"${x:.3f}"


def _quotes(per_unit: Iterable[float]) -> dict | None:
    qs = list(per_unit)
    return {"count": len(qs), "low": min(qs), "high": max(qs)} if qs else None


def _range(q: dict, unit: str) -> str:
    n = q["count"]
    return f"{n} quote{'' if n == 1 else 's'}, ${q['low']:.4f}–${q['high']:.4f}/{unit}"


@dataclass(frozen=True)
class Price:
    price: float | None
    basis: str | None
    source: str | None  # for a user: the source by name and date
    detail: str | None = None  # for the record: file, column or row, quotes, arithmetic
    quotes: dict | None = None  # {count, low, high}, $ per the product's unit
    notes: list[str] = field(default_factory=list)


def survey_price(d: Def, survey: cost_survey.Survey) -> Price:
    assert d.survey is not None
    col = survey.column(d.survey.column)
    unit = cost_survey.UNIT_READ.get(col.heading, col.unit)
    if col.median is None or col.rate is None or unit is None:
        raise CatalogError(f"{d.id}: column {col.heading!r} has no median or no rate")
    if unit != d.unit:
        raise CatalogError(f"{d.id}: column {col.heading!r} is in {unit}, the product in {d.unit}")
    created = f", created {survey.created:%Y-%m-%d}" if survey.created else ""
    quotes = f"{col.n_quotes} quote{'' if col.n_quotes == 1 else 's'}, {_money(col.min)}–{_money(col.max)}"
    detail = (
        f"{survey.title} ({survey.path.name}{created}), column '{col.heading}': U.S. median "
        f"{_money(col.median)}/acre at {col.rate:g} {unit} ({quotes}) ÷ {col.rate:g} = "
        f"${col.median / col.rate:.4f}/{unit}"
    )
    if col.fixes:
        detail = detail.replace("U.S. median", "median of the quotes as corrected", 1)
        detail += "; " + "; ".join(col.fixes)
    if d.survey.match:
        detail += f"; {d.survey.match}"
    rate = col.rate
    return Price(col.median / rate, "survey", survey.title, detail, _quotes(q / rate for q in col.quotes))


def retailer_price(d: Def, retailer: cost_survey.Retailer) -> Price:
    """The median of the retailer workbook's quotes, $ per unit; for a product priced per application, per
    unit × the row's rate."""
    assert d.retailer is not None
    rp = d.retailer
    try:
        row = retailer.row(rp.row)
    except cost_survey.CostError as e:
        raise CatalogError(f"{d.id}: {e}") from e
    if row.rate != rp.rate:
        raise CatalogError(
            f"{d.id}: the workbook prices {rp.row!r} at {row.rate:g} {row.unit}, not {rp.rate:g}"
        )
    per_app = d.unit == APPLICATION
    if not per_app and row.unit != d.unit:
        raise CatalogError(f"{d.id}: the workbook's {rp.row!r} is in {row.unit}, the product in {d.unit}")
    k = row.rate if per_app else 1.0
    assert row.per_unit is not None  # row() checks it has quotes
    used = list(row.quotes)
    for q, why in rp.set_aside:
        hit = next((x for x in used if math.isclose(x, q, rel_tol=1e-9)), None)
        if hit is None or len(used) == 1:
            raise CatalogError(f"{d.id}: no quote of ${q:.4f}/{row.unit} to set aside ({why})")
        used.remove(hit)
    price_ = statistics.median(used) * k
    quotes = _quotes(q * k for q in used)
    assert quotes is not None
    created = f", created {retailer.created:%Y-%m-%d}" if retailer.created else ""
    each = ", ".join(f"${q:.4f}" for q in row.quotes)
    detail = (
        f"the {retailer.title} ({retailer.path.name}{created}), sheet '{cost_survey.RETAILER_SHEET}', row "
        f"'{row.product}': {len(row.quotes)} retailer quote{'' if len(row.quotes) == 1 else 's'} ({each} per "
        f"{row.unit}), median ${row.per_unit:.4f}/{row.unit} (the workbook's median ${row.median_acre:.2f}/acre "
        f"at {row.rate:g} {row.unit})"
    )
    for q, why in rp.set_aside:
        detail += f"; ${q:.4f} set aside: {why}"
    if rp.set_aside:
        detail += f"; the median of the other {len(used)}: ${price_ / k:.4f}/{row.unit}"
    if per_app:
        detail += f"; priced per application at {row.rate:g} {row.unit}/acre: ${price_:.2f}"
    year = retailer.created.year if retailer.created else "date not stated"
    return Price(price_, "retailer", RETAILER_SOURCE.format(year=year), detail, quotes)


def legacy_price(
    d: Def,
    legacy_dir: Path = LEGACY_PARAMS,
    survey: cost_survey.Survey | None = None,
    retailer: cost_survey.Retailer | None = None,
) -> Price:
    assert d.legacy is not None
    lg = d.legacy
    data = json.loads((legacy_dir / f"{lg.crop}.json").read_text())
    prog = next((p for p in data["programs"] if p["name"] == lg.program), None)
    if prog is None or prog.get("default_cost") is None:
        raise CatalogError(f"{d.id}: no legacy {lg.crop} program {lg.program!r} with a default cost")
    if f"{lg.rate:g}" not in re.findall(r"\d+(?:\.\d+)?", prog["rate"]):
        raise CatalogError(f"{d.id}: the legacy rate {prog['rate']!r} is not {lg.rate:g}")
    if prog["applications"] != 1:
        raise CatalogError(f"{d.id}: the legacy {lg.program!r} is not one application")
    cost = float(prog["default_cost"])
    detail = (
        f"the legacy calculator's {lg.crop} default for {lg.program} ({_money(cost)}/acre at {prog['rate']}; "
        f"{data['provenance']['cost_source']}) ÷ {lg.rate:g} = ${cost / lg.rate:.4f}/{d.unit}"
    )
    quotes = None
    if lg.quotes is not None:
        acre = legacy_quotes(d, lg, survey, retailer)
        if round(statistics.median(acre) + 1e-9, 2) != cost:
            raise CatalogError(f"{d.id}: the median of its quotes, {statistics.median(acre)}, is not {cost}")
        quotes = _quotes(q / lg.rate for q in acre)
        assert quotes is not None
        detail += f"; the median of {_range(quotes, d.unit)} ({lg.quotes[0]}: {lg.quotes[1]!r})"
    source = f"The earlier calculator's default ({LEGACY_SOURCES[lg.crop]})"
    return Price(cost / lg.rate, "legacy", source, detail, quotes)


def legacy_quotes(
    d: Def, lg: LegacyPrice, survey: cost_survey.Survey | None, retailer: cost_survey.Retailer | None
) -> list[float]:
    """The quotes behind a legacy default, $/acre at the legacy rate."""
    assert lg.quotes is not None
    kind, name = lg.quotes
    if kind == "survey":
        if survey is None:
            raise CatalogError(f"{d.id}: its quotes are in the cost summary, which was not read")
        return list(survey.column(name).quotes)
    if kind == "retailer":
        if retailer is None:
            raise CatalogError(f"{d.id}: its quotes are in the retailer workbook, which was not read")
        row = retailer.row(name)
        if row.rate != lg.rate:
            raise CatalogError(
                f"{d.id}: the workbook's {name!r} is at {row.rate:g}, the legacy rate {lg.rate:g}"
            )
        return [q * row.rate for q in row.quotes]
    raise CatalogError(f"{d.id}: quotes from {kind!r}?")


def price(
    d: Def,
    survey: cost_survey.Survey | None,
    legacy_dir: Path = LEGACY_PARAMS,
    retailer: cost_survey.Retailer | None = None,
) -> Price:
    """The product's default price by the module's rule (the summary, else the legacy default, else the
    retailer quotes, else none)."""
    if sum(x is not None for x in (d.survey, d.legacy, d.retailer, d.no_price)) != 1:
        raise CatalogError(
            f"{d.id}: give exactly one of a survey column, a legacy program, a retailer row or no_price"
        )
    if d.survey is not None:
        if survey is None:
            raise CatalogError(f"{d.id}: priced from the cost summary, which was not read")
        return survey_price(d, survey)
    if d.legacy is not None:
        return legacy_price(d, legacy_dir, survey, retailer)
    if d.retailer is not None:
        if retailer is None:
            raise CatalogError(f"{d.id}: priced from the retailer workbook, which was not read")
        return retailer_price(d, retailer)
    return Price(None, None, None, notes=[f"No default price: {d.no_price}."])


def defs_problems(defs: Iterable[Def] = PRODUCTS) -> list[str]:
    out = []
    defs = list(defs)
    ids = [d.id for d in defs]
    if len(set(ids)) != len(ids):
        out.append(f"duplicate product ids: {sorted({i for i in ids if ids.count(i) > 1})}")
    for d in defs:
        if d.generic is None and d.id != slug(d.name):
            out.append(f"{d.name}: id {d.id!r}, expected {slug(d.name)!r} (a slug of the name)")
        if d.generic is not None and not d.id.startswith(slug(d.generic)):
            out.append(
                f"{d.name}: id {d.id!r} should start with {slug(d.generic)!r} (its active ingredients)"
            )
    return out


def catalog_content(
    survey: cost_survey.Survey | None = None,
    defs: Iterable[Def] = PRODUCTS,
    legacy_dir: Path = LEGACY_PARAMS,
    ingredients_path: Path = INGREDIENTS,
    retailer: cost_survey.Retailer | None = None,
) -> dict:
    """The catalog's content without its version and publish date (`version_of` adds them)."""
    defs = list(defs)
    if problems := defs_problems(defs):
        raise CatalogError("; ".join(problems))
    if survey is None and any(d.survey or (d.legacy and d.legacy.quotes) for d in defs):
        survey = cost_survey.read_survey()
    if retailer is None and any(d.retailer or (d.legacy and d.legacy.quotes) for d in defs):
        retailer = cost_survey.read_retailer()
    ai = ingredients(ingredients_path)
    products = []
    for d in defs:
        p = price(d, survey, legacy_dir, retailer)
        known = ai.get(d.curation) if d.curation else None
        products.append(
            {
                "id": d.id,
                "name": d.name,
                "generic": d.generic,
                "active_ingredients": " + ".join(known) if known else d.generic,
                "unit": d.unit,
                "default_price": p.price,
                "default_price_basis": p.basis,
                "default_price_source": p.source,
                "default_price_detail": p.detail,
                "default_price_quotes": p.quotes,
                "notes": [*p.notes, *d.notes],
            }
        )
    sources = []
    if survey is not None:
        sv = survey.provenance()
        sources.append(
            f"{sv['title']} ({sv['file']}, created {sv['created']}, sha256 {sv['sha256']}): {sv['value']}"
        )
    if retailer is not None:
        rv = retailer.provenance()
        sources.append(
            f"{rv['title']} ({rv['file']}, created {rv['created']}, sha256 {rv['sha256']}): the retailer quotes "
            f"on its '{cost_survey.RETAILER_SHEET}' sheet, where neither the summary nor a legacy program "
            "prices the product"
        )
    sources.append(
        "the legacy calculator's default costs (pipeline/legacy/params/, from its snapshot), where a legacy "
        "program is the product alone and the summary does not price it"
    )
    return {
        "version": "",
        "provenance": {
            "sources": sources,
            "published": "",
            "pipeline_commit": "",
            "notes": [
                "One default price per product, per unit, for every crop (D41): the cost summary's U.S. median ÷ "
                "its column's rate where it prices the product, else the legacy default ÷ its rate where a legacy "
                "program is the product alone, else the median of the retailer workbook's quotes, else null (the "
                "user gives the price). No proxies (D39).",
                "A program's default product cost is Σ uses × the cost per application, to the cent over its parts "
                "(cpn_roi.products.program_cost), at the rates in each crop's parameter file.",
            ],
        },
        "products": products,
    }


def content_hash(data: dict) -> str:
    core = json.loads(json.dumps(data))
    core.pop("version", None)
    for k in ("published", "pipeline_commit"):
        core["provenance"].pop(k, None)
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:7]


def versioned(data: dict, commit: str, today: dt.date | None = None, previous: dict | None = None) -> dict:
    """The version `<publish date>-<content hash>`; the previous file's version, date and commit when its
    content is the same and it came from a clean commit (republishing the same prices keeps the version)."""
    h = content_hash(data)
    clean = previous is not None and not str(previous["provenance"]["pipeline_commit"]).endswith("-dirty")
    if previous is not None and clean and content_hash(previous) == h:
        return {**data, "version": previous["version"], "provenance": previous["provenance"]}
    day = (today or dt.date.today()).isoformat()
    prov = {**data["provenance"], "published": day, "pipeline_commit": commit}
    return {**data, "version": f"{day}-{h}", "provenance": prov}


# ── parts and their checks ──


def parts(crop: str, name: str) -> list[dict]:
    """A program's parts as the crop file writes them."""
    try:
        got = PARTS[crop][name]
    except KeyError:
        raise CatalogError(f"{crop}: {name} has no parts (pipeline/products.py, PARTS)") from None
    return [{"product": p, "rate": float(r), "uses": int(u)} for p, r, u in got]


FL_OZ_PER = {"fl oz": 1.0, "pt": 16.0, "qt": 32.0, "gal": 128.0, "oz": 1.0}


def usual_rates(rates: Iterable[str], products: int) -> list[float] | None:
    """The rate most of a program's trial rows applied each of its products at, from the rows' rate texts
    ('10.5 fl oz/A fb 5 fl oz/A', 'a + b' in a tank mix), in fl oz or oz: by position for a program of several
    products, over every application for one. None where a rate isn't per acre (OxiDate's per 100 gal)."""
    seen: list[Counter[float]] = [Counter() for _ in range(products)]
    for text in rates:
        found = [
            re.fullmatch(r"([\d.]+) (fl oz|oz|pt|qt|gal)/A", x.strip())
            for x in re.split(r" fb | \+ ", str(text))
        ]
        if any(m is None for m in found):
            continue  # not recorded, or in another unit system (Ontario's L/ha): a few rows
        got = [round(float(m[1]) * FL_OZ_PER[m[2]], 4) for m in found if m]
        if products == 1:
            seen[0].update(set(got))
        elif len(got) == products:
            for c, x in zip(seen, got, strict=True):
                c[x] += 1
    if not all(seen):
        return None
    return [max(c, key=lambda r, c=c: (c[r], r)) for c in seen]


def as_parts(x: Iterable) -> list[Part]:
    return [p if isinstance(p, Part) else Part(**p) for p in x]


def _fmt(x: float) -> str:
    return f"{x:g}"


def rate_text(crop: str, name: str, catalog: ProductCatalog) -> str:
    """A program's rate text from its parts, for a crop without legacy rate texts: '8 fl oz', '8 fl oz ea.'
    (one product, two uses), '36 + 4 + 20 fl oz' (a tank mix in one unit); `RATE_TEXT` otherwise."""
    if name in RATE_TEXT.get(crop, {}):
        return RATE_TEXT[crop][name]
    ps = as_parts(parts(crop, name))
    units = {catalog.by_id[p.product].unit for p in ps}
    if APPLICATION in units or len(units) != 1:
        raise CatalogError(f"{crop}: {name}: give its rate text in RATE_TEXT")
    (unit,) = units
    text = " + ".join(_fmt(p.rate) for p in ps) + f" {unit}"
    return text + (" ea." if len(ps) == 1 and ps[0].uses > 1 else "")


UNIT_WORDS = re.compile(r"fl oz|oz|pt|qt|gal|lb")
NUMBER = re.compile(r"\d+(?:\.\d+)?")


def rate_problems(name: str, text: str, ps: Iterable, catalog: ProductCatalog) -> list[str]:
    """Whether a program's rate text agrees with its parts: every part's rate and unit in it (a product
    priced per application has no rate to name), and no other number but a product's `rate_text` extras."""
    by = catalog.by_id
    defs = {d.id: d for d in PRODUCTS}
    ps = as_parts(ps)
    numbers = {float(x) for x in NUMBER.findall(text)}
    units = set(UNIT_WORDS.findall(text))
    out = []
    allowed: set[float] = set()
    for p in ps:
        prod = by.get(p.product)
        if prod is None:
            continue  # part_problems names it
        allowed |= set(defs[p.product].rate_text) if p.product in defs else set()
        if prod.unit == APPLICATION:
            continue
        allowed.add(p.rate)
        if p.rate not in numbers:
            out.append(
                f"{name}: its rate text {text!r} doesn't give {prod.name}'s {_fmt(p.rate)} {prod.unit}"
            )
        if prod.unit not in units:
            out.append(f"{name}: its rate text {text!r} isn't in {prod.name}'s unit, {prod.unit}")
    if extra := numbers - allowed:
        out.append(f"{name}: its rate text {text!r} has {sorted(extra)}, which no part gives")
    return out


def tank_mix(name: str) -> bool:
    """A program whose products go on together: its name joins them with ' + ' (outside parentheses:
    'Generic (azoxystrobin + propiconazole)' is one product)."""
    return " + " in re.sub(r"\([^)]*\)", "", name)


def passes(name: str, ps: Iterable) -> int:
    """The sprayer passes the parts make: the uses of the parts not applied at planting, summed (one product
    after another), or the most of any one part's in a tank mix (sprayed together)."""
    defs = {d.id: d for d in PRODUCTS}
    sprayed = [p.uses for p in as_parts(ps) if not (p.product in defs and defs[p.product].planting)]
    if not sprayed:
        return 0
    return max(sprayed) if tank_mix(name) else sum(sprayed)


def uses_problems(name: str, applications: int, ps: Iterable) -> list[str]:
    """The parts' sprayer passes (`passes`) are the program's."""
    n = passes(name, ps)
    if n != applications:
        return [f"{name}: its parts make {n} sprayer passes, the program {applications}"]
    return []


def problems(crop: str, programs: Iterable[Mapping], catalog: ProductCatalog) -> list[str]:
    """A crop's programs (dicts with `name`, `rate`, `applications`, `parts`) against the catalog."""
    progs = list(programs)

    @dataclass
    class _P:
        name: str
        parts: list[Part]

    out = part_problems([_P(p["name"], as_parts(p["parts"])) for p in progs], catalog, f"{crop}: ")
    for p in progs:
        out += [f"{crop}: {x}" for x in rate_problems(p["name"], p["rate"], p["parts"], catalog)]
        out += [f"{crop}: {x}" for x in uses_problems(p["name"], p["applications"], p["parts"])]
    return out


def default_prices(catalog: ProductCatalog) -> dict[str, float | None]:
    return {p.id: p.default_price for p in catalog.products}


def cost_moves(
    crop: str, programs: Iterable[Mapping], catalog: ProductCatalog
) -> tuple[list[dict], list[str]]:
    """Each program's default cost at the catalog's prices against `PREVIOUS`: the moves (old, new, why) and
    the problems (an unlisted move, a listed move that doesn't happen, a program not in `PREVIOUS`)."""
    prices = default_prices(catalog)
    moves, out = [], []
    listed = MOVES.get(crop, {})
    for p in programs:
        name = p["name"]
        new = program_cost(as_parts(p["parts"]), prices)
        if name not in PREVIOUS.get(crop, {}):
            continue  # a program new since D41: nothing to compare
        old = PREVIOUS[crop][name]
        if name in listed:
            want = listed[name].new
            if new != want:
                out.append(f"{crop}: {name}: listed to move {old} → {want}, but costs {new}")
            moves.append({"crop": crop, "program": name, "old": old, "new": new, "why": listed[name].why})
        elif new != old:
            out.append(f"{crop}: {name}: its default moves {old} → {new}, not listed in MOVES")
    return moves, out


def used_products(crop_programs: Mapping[str, Iterable[str]]) -> set[str]:
    """The products the given programs use (crop → published program names)."""
    return {p for crop, names in crop_programs.items() for n in names for p, _, _ in PARTS[crop][n]}


def catalog_problems(catalog: ProductCatalog, crop_programs: Mapping[str, Iterable[str]]) -> list[str]:
    """Every catalog product used by some published program, every part a catalog product."""
    used = used_products(crop_programs)
    ids = set(catalog.by_id)
    out = []
    if unused := sorted(ids - used):
        out.append(f"products no published program uses: {unused}")
    if unknown := sorted(used - ids):
        out.append(f"parts naming no catalog product: {unknown}")
    return out


def published_programs(build: Path = ROOT / "pipeline/build") -> dict[str, list[str]]:
    """Each crop's published programs: its fit.json's (`data.publish`), else the crop file's."""
    out = {}
    for crop in PARTS:
        fj = build / crop / "fit.json"
        if fj.exists():
            data = json.loads(fj.read_text())
            out[crop] = [p["name"] for p in data["programs"] if (p.get("data") or {}).get("publish")]
        else:
            data = json.loads((PARAMS_DIR / f"{crop}.json").read_text())
            out[crop] = [p["name"] for p in data["programs"]]
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.products", description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="write params/products.json")
    ap.add_argument("--allow-dirty", action="store_true", help="write from a commit with changes")
    args = ap.parse_args(argv)
    from pipeline.publish import git_commit

    content = catalog_content()
    catalog = ProductCatalog.model_validate({**content, "version": "unversioned"})
    progs = published_programs()
    if found := catalog_problems(catalog, progs):
        print("\n".join(found), file=sys.stderr)
        return 1
    for p in catalog.products:
        price_ = "null" if p.default_price is None else f"${p.default_price:.4f}/{p.unit}"
        print(
            f"{p.id:<28} {price_:>18}  {p.default_price_basis or '-':<7} {p.default_price_source or p.notes[0]}"
        )
    for crop, names in progs.items():
        rows = [{"name": n, "parts": parts(crop, n)} for n in names]
        moves, bad = cost_moves(crop, rows, catalog)
        for m in moves:
            print(f"{crop}: {m['program']}: {m['old']} → {m['new']} ({m['why']})")
        for b in bad:  # a diagnostic: a new price is not a wrong number
            print(f"note: {b}", file=sys.stderr)
    if not args.write:
        return 0
    commit = git_commit()
    if commit.endswith("-dirty") and not args.allow_dirty:
        print("the pipeline has uncommitted changes: commit first (or --allow-dirty)", file=sys.stderr)
        return 1
    previous = json.loads(CATALOG_FILE.read_text()) if CATALOG_FILE.exists() else None
    data = versioned(content, commit, previous=previous)
    ProductCatalog.model_validate(data)
    CATALOG_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {CATALOG_FILE} ({data['version']})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
