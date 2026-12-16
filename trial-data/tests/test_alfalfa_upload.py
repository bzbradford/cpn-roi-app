"""The alfalfa upload-tool adapter's helpers. No data files needed."""

from __future__ import annotations

from pathlib import Path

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


def test_canonical_names() -> None:
    from curation.adapters.alfalfa_upload import canonical

    assert canonical("16213_Arl", "Serenade") == "Serenade ASO"  # its protocol (RENAMES)
    assert canonical("17218_ArlBayer", "QST713 HICFU 150FS") == "QST 713 HICFU 150FS"  # schema/aliases.csv
    assert canonical("11_Arl", "Headline") == "Headline"
    assert canonical("11_Arl", None) is None


def test_match_plots_by_cut_rep_and_yield() -> None:
    import pytest

    from curation.adapters.alfalfa_upload import match_plots

    # the original: cut 2, rep 2's plots 204 and 205 share a yield; 205's defoliation and severity differ
    harvests = {2: {201: (1.1, 0, 2.5), 204: (1.275, 0, 5.0), 205: (1.275, 0, 2.5), 301: (1.1, 0, 2.5)}}
    path = Path("x_cut2.xlsx")
    rows = [
        {"_file": path, "cut": 2, "rep": 2, "yield": 1.275, "defoliation": 0, "severity1": 2.5},
        {"_file": path, "cut": 2, "rep": 2, "yield": 1.1, "defoliation": 0, "severity1": 2.5},
        {"_file": path, "cut": 2, "rep": 2, "yield": 1.275, "defoliation": 0, "severity1": 5.0},
        {"_file": path, "cut": 2, "rep": 3, "yield": 1.1, "defoliation": 0, "severity1": 2.5},
    ]
    match_plots(rows, harvests)
    assert [r["_plotno"] for r in rows] == [205, 201, 204, 301]  # rep from the plot's hundreds
    with pytest.raises(ValueError, match="match no single plot"):
        match_plots([{"_file": path, "cut": 2, "rep": 2, "yield": 9.9}], harvests)
