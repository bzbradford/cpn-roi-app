"""Product names shared by the fits: generic products grouped by their active ingredients.

The product list (trial-data's `products.csv`) records a generic product whose brand the trial didn't name
(or whose brands differ between trials) by its active ingredients: `azoxystrobin (generic)`,
`azoxystrobin & propiconazole (generic)`. The maintainer, 2026-12-18: generics under different brand names
are one program per set of active ingredients, published as `Generic (azoxystrobin + propiconazole)`, and
kept apart from the branded product they copy (generic azoxystrobin + propiconazole is not Quilt Xcel).
A generic whose name gives no ingredients stays out (`generic_name` returns None); a generic the product list
doesn't have at all is left out by each fit's own rule for unlisted products.

Used by `corn` and `soybean_foliar` (`GENERICS_RULE` in both reports).
"""

from __future__ import annotations

import re

GENERIC = "(generic)"  # the product list's marker for a generic product
GENERICS_RULE = (
    "generic products are grouped by their active ingredients: every generic of the same ingredients, "
    "whatever its brand, is one product, named 'Generic (<ingredient> + <ingredient>)' from the product "
    "list's '<ingredient> & <ingredient> (generic)', and kept apart from the branded product it copies; a "
    "generic whose ingredients the product list doesn't give stays out (the maintainer, 2026-12-18)"
)
_GENERIC = re.compile(r"(?P<ingredients>.*?)\s*\(generic\)", re.IGNORECASE)
_INGREDIENT = re.compile(r"[a-z][a-z0-9 ,'-]*[a-z0-9]", re.IGNORECASE)


def is_generic(product: str) -> bool:
    """Whether the product list's name marks a generic product."""
    return GENERIC in product.lower()


def generic_name(product: str) -> str | None:
    """'azoxystrobin & propiconazole (generic)' → 'Generic (azoxystrobin + propiconazole)'; None for a
    product that is not a generic, or a generic whose name gives no ingredients ('(generic)', '& (generic)')."""
    m = _GENERIC.fullmatch(product.strip())
    if m is None:
        return None
    ingredients = [s.strip() for s in m.group("ingredients").split("&")]
    if not all(_INGREDIENT.fullmatch(s) for s in ingredients):
        return None
    return f"Generic ({' + '.join(ingredients)})"


def published_name(product: str) -> str:
    """A product's name in a published program: a generic's group name, any other product as it is (a
    generic without ingredients is left out by the fit before it is named)."""
    return generic_name(product) or product
