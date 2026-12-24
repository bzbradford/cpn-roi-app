"""The product catalog (`params/products.json`): every fungicide product the crops' programs use, priced once per
unit (D40, D41), and the one rule that turns prices into a program's product cost.

The pipeline writes the catalog (`pipeline/products.py`); the API reads it. A product has one price per unit
across every crop: each crop's programs name their parts (`params.Part`: a product, the rate it was applied at
in that crop's trials, and how many times), so a product applied at 13.7 fl oz in one crop and 16 in another
is one product, one price. A product whose cost per acre can't come from a rate (a seed treatment, a rate per
100 gal of spray) is priced per application (`unit` "application", its parts at rate 1).

A program's product cost is Σ uses × one application's cost over its parts, each application priced to the
cent, half-up (`application_cost`, L18), as the cost surveys price one application. Null when any part has no price (missing is null,
never 0). Every client gets it from `program_cost`, so the web app's arithmetic, the API's and the pipeline's
checks are the same.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from .params import PARAMS_DIR, Part, Strict

PRODUCTS_FILE = PARAMS_DIR / "products.json"

PriceBasis = Literal["survey", "legacy", "retailer", "supplier"]
APPLICATION = "application"  # the unit of a product priced per application ($/acre)
PRICE_CHANGE_LIMIT = 25.0  # the default-price adjustment, ± this many percent (D41)

BASIS_DESCRIPTION = (
    "survey: a cost survey's U.S. median per unit; legacy: the legacy calculator's default per application "
    "divided by its rate; retailer: the median of retailer quotes (the soybean program cost workbook); "
    "supplier: a supplier's price; null: no default price."
)


class Quotes(Strict):
    """The price quotes behind a default price."""

    count: int = Field(ge=1, description="How many quotes.")
    low: float = Field(ge=0, description="The lowest, $ per the product's unit.")
    high: float = Field(ge=0, description="The highest, $ per the product's unit.")


class Product(Strict):
    id: str = Field(description="Stable id, a slug of the name (generics: of the active ingredients).")
    name: str = Field(
        description="As the programs name it: 'Delaro Complete', 'Generic (azoxystrobin + propiconazole)'."
    )
    generic: str | None = Field(
        None,
        description="A generic's active ingredients (D38: generics are grouped by active ingredients, apart "
        "from the brand they copy); null for a branded product. Lists put generics after the branded "
        "products.",
    )
    active_ingredients: str | None = Field(None, description="Active ingredients, when known.")
    unit: str = Field(
        description="The unit its price is per and its parts' rates are in ('fl oz', 'oz'); 'application': "
        "priced per acre per application (no per-acre rate: a seed treatment, a rate per 100 gal of spray)."
    )
    default_price: float | None = Field(
        ge=0, description="Default price, $ per unit (full precision; costs are rounded per application)."
    )
    default_price_basis: PriceBasis | None = Field(description=BASIS_DESCRIPTION)
    default_price_source: str | None = Field(
        None,
        description="Where the default price comes from, for a user: the source by name and date ('2024–25 "
        "U.S. fungicide cost summary'); null: no default price.",
    )
    default_price_detail: str | None = Field(
        None,
        description="The default price's full provenance, for the record: the file, column or row, the quotes "
        "and the arithmetic; null: no default price.",
    )
    default_price_quotes: Quotes | None = Field(
        None,
        description="The quotes behind the default price: how many and their range, $ per the product's unit "
        "(a per-acre quote divided by the rate it was quoted at); null where they aren't known.",
    )
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _basis(self) -> Product:
        none = self.default_price is None
        if none != (self.default_price_basis is None) or none != (self.default_price_source is None):
            raise ValueError(
                f"{self.id}: default_price_basis and default_price_source must be null exactly when "
                "default_price is"
            )
        if none and (self.default_price_detail is not None or self.default_price_quotes is not None):
            raise ValueError(f"{self.id}: no default price, so no detail or quotes")
        q = self.default_price_quotes
        if q is not None and q.low > q.high:
            raise ValueError(f"{self.id}: default_price_quotes: low above high")
        return self


class CatalogProvenance(Strict):
    sources: list[str] = Field(description="The price sources behind the defaults (surveys, legacy files).")
    published: str = Field(description="Date of the publish step.")
    pipeline_commit: str = Field(description="The pipeline's git commit; '-dirty' when it had changes.")
    notes: list[str] = Field(default_factory=list)


class ProductCatalog(Strict):
    version: str
    provenance: CatalogProvenance
    products: list[Product]

    @model_validator(mode="after")
    def _unique(self) -> ProductCatalog:
        ids = [p.id for p in self.products]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"duplicate product ids: {dupes}")
        return self

    @property
    def by_id(self) -> dict[str, Product]:
        return {p.id: p for p in self.products}


@cache
def load_products(path: Path = PRODUCTS_FILE) -> ProductCatalog:
    return ProductCatalog.model_validate_json(Path(path).read_text())


def ordered(products: Iterable[Product]) -> list[Product]:
    """Branded products A–Z, then generics A–Z (D40)."""
    return sorted(products, key=lambda p: (p.generic is not None, p.name.casefold()))


def application_cost(price: float, rate: float) -> float:
    """One application's cost, $/acre, to the cent (L18), half-up: floor(price × rate × 100 + 0.5 + 1e-6) / 100,
    evaluated in that order. Not Python's `round`: a survey median of a half cent ($26.385, stored as
    26.38499…) would round down, and `round` breaks exact ties to even, where JavaScript's `Math.round` goes up;
    the nudge (a millionth of a cent) absorbs the binary representation error, so every client that evaluates
    the same expression on the same doubles gets the same cents."""
    return math.floor(price * rate * 100 + 0.5 + 1e-6) / 100


def program_cost(parts: Iterable[Part], prices: Mapping[str, float | None]) -> float | None:
    """A program's product cost, $/acre: Σ uses × one application's cost; None when any part's product has
    no price (missing from `prices` or null)."""
    total = 0.0
    for part in parts:
        price = prices.get(part.product)
        if price is None:
            return None
        total += part.uses * application_cost(price, part.rate)
    return round(total, 2)


def default_costs(
    programs: Iterable[Mapping], catalog: ProductCatalog | None = None
) -> dict[str, float | None]:
    """Each program's default product cost by name, from a parameter file's program records (dicts with
    `name` and `parts`), at the catalog's default prices: for the pipeline's reports, which read the files
    as JSON."""
    prices = default_prices(catalog or load_products())
    return {str(p["name"]): program_cost([Part(**x) for x in p["parts"]], prices) for p in programs}


def default_prices(catalog: ProductCatalog, change: float = 0.0) -> dict[str, float | None]:
    """Each product's default price, moved by `change` percent (the default-price adjustment, D41)."""
    k = 1 + change / 100
    return {p.id: None if p.default_price is None else p.default_price * k for p in catalog.products}


def product_rates(programs: Iterable) -> dict[str, list[float]]:
    """Each product a crop's programs use → the rates they apply it at, in first use's order: first the
    crop's reference rate, that of the program of the product alone (else the rate most programs use, the
    higher of two as common), then the others, ascending. A program is priced at its own part's rate (D48);
    the reference rate is what a price per application means where no program is named."""
    alone: dict[str, float] = {}
    used: dict[str, list[float]] = {}
    for prog in programs:
        for part in prog.parts:
            used.setdefault(part.product, []).append(part.rate)
            if len(prog.parts) == 1:
                alone.setdefault(part.product, part.rate)
    out = {}
    for pid, rates in used.items():
        first = alone.get(pid, max(rates, key=lambda r, rates=rates: (rates.count(r), r)))
        out[pid] = [first, *sorted(set(rates) - {first})]
    return out


def crop_rates(programs: Iterable) -> dict[str, float]:
    """Each product a crop's programs use → its reference rate there (`product_rates`)."""
    return {pid: rates[0] for pid, rates in product_rates(programs).items()}


def part_problems(programs: Iterable, catalog: ProductCatalog, where: str = "") -> list[str]:
    """A crop's programs against the catalog: every part a known product; 'application' products at rate 1."""
    known = catalog.by_id
    out: list[str] = []
    for prog in programs:
        for part in prog.parts:
            p = known.get(part.product)
            if p is None:
                out.append(f"{where}{prog.name}: unknown product {part.product!r}")
                continue
            if p.unit == APPLICATION and part.rate != 1:
                out.append(f"{where}{prog.name}: {p.id} is priced per application, so its rate must be 1")
    return out
