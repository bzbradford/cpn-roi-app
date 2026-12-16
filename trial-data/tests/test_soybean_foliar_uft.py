"""The soybean foliar adapter: helpers and one synthetic trial. No data files needed."""

from __future__ import annotations

from datetime import datetime

from curation.adapters.common import SCOUTED
from curation.adapters.soybean_foliar_uft import (
    application,
    convert,
    location_of,
    products_in,
    reps_from_plots,
)


def test_locations() -> None:
    assert location_of(2023, "MS", "Stoneville_3", "Washington") == ("Stoneville", "Washington", False)
    assert location_of(2024, "IN", "West_Lafayette", "Tippecanoe") == ("West Lafayette", "Tippecanoe", False)
    assert location_of(2025, "PA", "Centre", "Rock Springs") == ("Rock Springs", "Centre", True)


def test_tank_mix_splits_and_resolves() -> None:
    names, notes = products_in("Echo+Folicur+Topsin")
    assert names == ["Echo", "Folicur", "Topsin M"]
    assert "'Topsin' → 'Topsin M'" in notes


def test_application_units() -> None:
    rows, _ = application(8, "label", 1, "Echo+Folicur+Topsin", "36+4+20", "R3")
    assert [(r["product"], r["rate"], r["rate_unit"]) for r in rows] == [
        ("Echo", 36.0, None),  # 720 (liquid) or 90DF (dry): unknown
        ("Folicur", 4.0, "fl oz/A"),
        ("Topsin M", 20.0, "oz/A"),
    ]
    rows, _ = application(15, "label", 1, "Badge", "1.5 pts", "R3")
    assert (rows[0]["rate"], rows[0]["rate_unit"]) == (1.5, "pt/A")
    rows, notes = application(2, "label", 1, "Topguard", 5, "R3")
    assert rows[0]["rate_unit"] == "fl oz/A" and any("Topguard EQ are both liquids" in n for n in notes)


def test_at_planting_timing() -> None:
    rows, _ = application(35, "label", 1, "Xyway", 15.2, "2x0")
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


def test_convert() -> None:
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
