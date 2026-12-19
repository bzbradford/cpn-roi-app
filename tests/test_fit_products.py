"""The fits' shared product naming (`pipeline/fit/products.py`): generics grouped by active ingredients."""

from __future__ import annotations

import pytest

from pipeline.fit import products


@pytest.mark.parametrize(
    ("product", "expected"),
    [
        ("azoxystrobin & propiconazole (generic)", "Generic (azoxystrobin + propiconazole)"),
        ("azoxystrobin (generic)", "Generic (azoxystrobin)"),
        ("propiconazole (generic)", "Generic (propiconazole)"),
        ("  azoxystrobin  &  propiconazole  (generic) ", "Generic (azoxystrobin + propiconazole)"),
        (
            "azoxystrobin & propiconazole & benzovindiflupyr (generic)",
            "Generic (azoxystrobin + propiconazole + benzovindiflupyr)",
        ),
        ("(generic)", None),
        ("& (generic)", None),
        ("azoxystrobin & (generic)", None),
        ("Quilt Xcel", None),
        ("Quilt", None),
    ],
)
def test_generic_name(product, expected):
    assert products.generic_name(product) == expected


def test_published_name_keeps_brands_apart():
    assert products.published_name("azoxystrobin & propiconazole (generic)") != products.published_name(
        "Quilt Xcel"
    )
    assert products.published_name("Quilt Xcel") == "Quilt Xcel"


def test_is_generic():
    assert products.is_generic("azoxystrobin (generic)")
    assert products.is_generic("(generic)")
    assert not products.is_generic("Quilt Xcel")
