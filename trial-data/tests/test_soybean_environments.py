"""The soybean environment adapter's helpers. No data files needed."""

from __future__ import annotations

from curation.adapters.common import CleanTrial
from curation.adapters.soybean_environments import application_rows, stage_of


def test_stages() -> None:
    assert stage_of("R3") == ("R3", None)
    assert stage_of("V4/V5") == ("V4/V5", None)
    assert stage_of("At Plant") == ("planting", None)
    assert stage_of("Sporecaster") == (None, "timed by Sporecaster (white mold risk advisory)")
    assert stage_of("SC or R3") == (None, "timing as written: SC or R3")


def rows(product, rate, stage="R3", kind="Standard Above"):
    return application_rows(
        CleanTrial("soybean-white-mold", {}), 4, "label", 1, product, rate, stage, kind, set()
    )


def test_adjuvant_with_percent() -> None:
    out = rows("Stratego YLD + NIS", "4 + 0.125%")
    assert [(r["product"], r["rate"], r["rate_unit"], r["method"]) for r in out] == [
        ("Stratego YLD", 4.0, "fl oz/A", "ground"),
        ("nonionic surfactant", 0.125, "% v/v", "ground"),
    ]


def test_unnamed_adjuvant_goes_to_notes() -> None:
    out = rows("Topguard EQ", "5 + 0.25%")
    assert [(r["product"], r["rate"]) for r in out] == [("Topguard EQ", 5.0)]
    assert out[0]["notes"] == "plus an adjuvant not named: 0.25% v/v"


def test_ampersand_and_dry_product() -> None:
    out = rows("Endura + Miravis Neo", "6&13.7")
    assert [(r["product"], r["rate"], r["rate_unit"]) for r in out] == [
        ("Endura", 6.0, "oz/A"),  # a dry (WG) product: ounces by weight
        ("Miravis Neo", 13.7, "fl oz/A"),
    ]


def test_methods() -> None:
    assert rows("Endura", "8", kind="360 Under Cover")[0]["method"] == "360 Undercover"
    assert rows("Heads Up", None, stage="Planting", kind="SeedTrt")[0]["method"] == "seed treatment"


def test_program_codes_are_read_within_their_year() -> None:
    from pathlib import Path

    from curation.adapters.soybean_mi_2020 import definitions

    def env(loc, year, rep, y, label):
        return {"Location": loc, "Year": year, "Replication": rep, "Yield (bu/ac)": y, "Program 1": label}

    environments = [
        (
            Path("e.xlsx"),
            [
                env("A", 2020, 1, 50.0, "Cobra V4/V5"),
                env("B", 2020, 1, 60.0, "Cobra V4/V5"),
                env("C", 2020, 1, 61.0, "Endura R3"),  # a stray match on a shared yield
                env("A", 2021, 1, 70.0, "Cobra R1"),  # the same code meant something else in 2021
            ],
        )
    ]
    master = [
        {"Location": loc, "Year": str(yr), "Rep": "1", "Ybu": str(y), "Treat": "4"}
        for loc, yr, y in (("A", 2020, 50.0), ("B", 2020, 60.0), ("C", 2020, 61.0), ("A", 2021, 70.0))
    ]
    assert definitions(master, environments, 2020)[4]["Program 1"] == "Cobra V4/V5"
    assert definitions(master, environments, 2021)[4]["Program 1"] == "Cobra R1"
