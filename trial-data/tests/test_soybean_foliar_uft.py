"""The soybean foliar adapter: helpers and one synthetic trial. No data files needed."""

from __future__ import annotations

from datetime import datetime

import pytest

from curation.adapters import soybean_foliar_uft as uft
from curation.adapters.common import SCOUTED, treatment
from curation.adapters.soybean_foliar_uft import (
    application,
    convert,
    identity,
    location_of,
    products_in,
    reps_from_plots,
)


def test_locations() -> None:
    assert location_of(2023, "MS", "Stoneville_3", "Washington") == ("Stoneville", "Washington", False)
    assert location_of(2024, "IN", "West_Lafayette", "Tippecanoe") == ("West Lafayette", "Tippecanoe", False)
    assert location_of(2025, "PA", "Centre", "Rock Springs") == ("Rock Springs", "Centre", True)


def test_tank_mix_splits_and_resolves() -> None:
    names, notes = products_in("Echo+Folicur+Topsin", 2022)
    assert names == ["Echo 720", "Folicur", "Topsin 4.5 FL"]
    assert any(n.startswith("'Topsin' → 'Topsin 4.5 FL'") for n in notes)
    assert not any("inferred" in n for n in notes)  # 2022–23: the workbooks settle it


def test_identities_from_the_2022_23_workbooks() -> None:
    """DI54, F5: Topguard EQ, a chlorothalonil 720 SC (brand as written), Topsin 4.5 FL, every year."""
    rows, _ = application(8, "label", 1, "Echo+Folicur+Topsin", "36+4+20", "R3", 2023)
    assert [(r["product"], r["rate"], r["rate_unit"]) for r in rows] == [
        ("Echo 720", 36.0, "fl oz/A"),
        ("Folicur", 4.0, "fl oz/A"),
        ("Topsin 4.5 FL", 20.0, "fl oz/A"),  # not Topsin M (dry, oz/A) as the global alias has it
    ]
    # 2023 IN Vincennes trt 8, as corrected (DI54): Topsin at 4.5 fl oz/A
    rows, _ = application(8, "label", 1, "Echo+Folicur+Topsin", "36+4+4.5", "R3", 2023)
    assert (rows[2]["product"], rows[2]["rate"], rows[2]["rate_unit"]) == ("Topsin 4.5 FL", 4.5, "fl oz/A")
    rows, notes = application(8, "label", 1, "Equus+Folicur+Topsin", "36+4+20", "R3", 2024)
    assert (rows[0]["product"], rows[0]["rate_unit"]) == ("Equus 720 SST", "fl oz/A")  # not merged into Echo
    assert all("pending F5" in n for n in notes if "→" in n)  # 2024–26: inferred from 2022–23
    rows, notes = application(2, "label", 1, "Topguard", 5, "R3", 2025)
    assert (rows[0]["product"], rows[0]["rate_unit"]) == ("Topguard EQ", "fl oz/A")
    assert any("inferred from the 2022–23 workbooks" in n for n in notes)
    assert identity("Topguard", 2022) is not None and identity("Topguard", 2022)[2].endswith("(DI54, F5)")
    assert identity("Badge", 2025)[0] == "Badge SC"  # the 2025 protocol's Badge (the maintainer, 2026-12-18)


def test_the_2025_protocol_settles_names_and_units() -> None:
    """One protocol within a year: 2025's Badge is Badge SC, its OxiDate is 2.0, its generic Quilt in fl oz/A."""
    rows, notes = application(4, "label", 1, "Badge", "1.5 pts", "R3", 2025)
    assert (rows[0]["product"], rows[0]["rate"], rows[0]["rate_unit"]) == ("Badge SC", 1.5, "pt/A")
    assert any("maintainer" in n for n in notes)
    rows, _ = application(6, "label", 1, "Generic Quilt", 12, "R3", 2025)
    assert (rows[0]["product"], rows[0]["rate_unit"]) == ("azoxystrobin & propiconazole (generic)", "fl oz/A")


def test_identities_stay_soybean_foliar() -> None:
    """The global names are unchanged: the white mold trials' 'Topguard' is flutriafol alone."""
    assert treatment("Topguard") == ([["Topguard"]], None)
    assert treatment("Topsin")[0] == [["Topsin M"]]
    assert treatment("Echo")[0] == [["Echo"]]


def test_oxidate_is_a_concentration() -> None:
    """2025's 'Oxidate' 128 is fl oz per 100 gal of water (F10), as 2026 records it: no rate per acre."""
    rows, notes = application(14, "label", 1, "Oxidate", 128, "R3", 2025)
    assert (rows[0]["product"], rows[0]["rate"], rows[0]["rate_unit"]) == (
        "OxiDate 2.0",
        128.0,
        "fl oz/100 gal",
    )
    assert "not a rate per acre" in rows[0]["notes"]
    assert any("fl oz/100 gal" in n and "F10" in n for n in notes)


def test_application_units() -> None:
    rows, _ = application(15, "label", 1, "Badge", "1.5 pts", "R3", 2025)
    assert (rows[0]["product"], rows[0]["rate"], rows[0]["rate_unit"]) == ("Badge SC", 1.5, "pt/A")
    rows, _ = application(16, "label", 1, "Fortuna 75 WDG", 1.33, "R5", 2025)
    assert rows[0]["rate_unit"] == "oz/A"
    rows, notes = application(17, "label", 1, "SYG-1001", 13.7, "R3", 2025)
    assert rows[0]["rate_unit"] is None and any("liquid or dry unknown" in n for n in notes)


def test_at_planting_timing() -> None:
    rows, _ = application(35, "label", 1, "Xyway", 15.2, "2x0", 2025)
    assert (rows[0]["product"], rows[0]["growth_stage"], rows[0]["method"]) == (
        "Xyway LFR",
        "planting",
        "2x0",
    )


def row(n: int, plot: object, rep: int, trt: int, product: str | None, y: float | None = 50.0) -> dict:
    return {
        "_row": n + 2,
        "Year": 2025,
        "State": "ND",
        "Location": "Oakes_2",
        "County": "Dickey",
        "Location ID": "2025-ND-Oakes_2 NA",
        "Plot": plot,
        "Replication": rep,
        "Trt - Environement Specific": trt,
        "Application 1 - Product": product or "Non-Treated",
        "Application 1 - rate (oz/ac)": 8 if product else None,
        "Application 1 - growth stage": "R3" if product else None,
        "Yield (bu/ac)": y,
        "FLS Severity": 2.0,
        "SDS Index": None,
        "Seed Variety": "P29A19E",
        "PlantingDate": datetime(2025, 5, 20),
        "HarvestDate": datetime(2025, 10, 6),
        "Irrigated": "No",
        "Inoculated": "No",
        "Row Width (in)": 30,
        "SeedingRate (seeds/ac)": 140000,
    }


def test_reps_from_plot_numbers() -> None:
    # The Replication column puts trt 1 twice in rep 1; the plot numbers balance the layout.
    rows = [
        row(0, 101, 1, 1, None),
        row(1, 102, 1, 9, "Delaro Complete"),
        row(2, 201, 1, 1, None),
        row(3, 202, 2, 9, "Delaro Complete"),
    ]
    assert reps_from_plots(rows) == [1, 1, 2, 2]
    rows[2]["Replication"] = 2
    assert reps_from_plots(rows) is None  # balanced: nothing to fix


def test_convert(monkeypatch: pytest.MonkeyPatch) -> None:
    # the 2025 template is gitignored: no codes, so every product stays as written (the code rule: test_protocol)
    monkeypatch.setattr(uft, "by_protocol", lambda key, rows: ([], [], None))
    rows = [
        row(0, 101, 1, 1, None),
        row(1, 102, 1, 17, "Generic Quilt"),
        row(2, 103, 1, 17, "Delaro Complete"),  # the same number for a second program
        row(3, 201.0, 2, 1, None),
        row(4, 201.0, 2, 17, "Generic Quilt"),  # a repeated plot number
        row(5, 203, 2, 17, "Delaro Complete", y=None),
    ]
    ct = convert(67, rows)
    assert ct.trial["location"] == "Oakes" and ct.trial["legacy_id"] == "Environment 67 (2025-ND-Oakes_2)"
    assert {(t["trt"], t["product"]) for t in ct.treatments} == {
        (1, "Nontreated"),
        (17, "azoxystrobin & propiconazole (generic)"),
        (18, "Delaro Complete"),
    }
    assert [p["plot"] for p in ct.plots] == ["101", "102", "103", "R2-T1", "R2-T17", "203"]
    assert {e["value"] for e in ct.extras if e["column"] == "Plot"} == {"201"}
    assert ct.harvests[5]["yield_bu_a"] is None
    foliar = ct.ratings["Foliar disease"]
    assert {r["disease"] for r in foliar} == set(
        SCOUTED["soybean-foliar"]
    )  # the unrecorded diseases as 0 (DI50)
    assert all(
        r.get(m) == 0
        for r in foliar
        if r["disease"] != "frogeye leaf spot"
        for m in ("severity_pct", "index_0_100")
        if m in r
    )
    assert any("trt 17 is two programs" in p["description"] for p in ct.provenance)
