"""The alfalfa upload-tool adapter's helpers. No data files needed."""

from __future__ import annotations

from curation.adapters.alfalfa_upload import num, product_of, unit_from_label


def test_unit_from_label_range() -> None:
    assert unit_from_label("Headline", 6) == "fl oz/A"  # alfalfa label: 6–9 fl oz/A
    assert unit_from_label("Aproach", 6) == "fl oz/A"  # alfalfa label: 6–12 fl oz/A
    assert (
        unit_from_label("Fontelis", 1.5) is None
    )  # outside 14–24 fl oz/A: likely pints, left to question A2
    assert unit_from_label("Kocide", 0.75) == "lb/A"
    assert unit_from_label("Not A Product", 3) is None


def test_values() -> None:
    assert num("30 days") == 30
    assert num("NA") is None
    assert num(1.92) == 1.92
    assert product_of("None") is None
    assert product_of("Warrior II") == "Warrior II"
