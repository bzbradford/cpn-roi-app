"""The protocol cross-reference (DI55): reading programs, classifying a plot against its code, and the code rule
the soybean foliar adapter applies. Synthetic inputs; the product list from curation/schema only."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from curation.adapters import soybean_foliar_uft as uft
from curation.adapters.soybean_foliar_corrections import CodedPlot
from curation.checks.soybean_foliar_protocol import PlotCheck, choose_numbering
from curation.protocol import (
    NO_CODE,
    NOT_IN_PROTOCOL,
    Finding,
    Item,
    classify,
    code_for,
    compare,
    is_protocol_product,
    program,
    same_rate,
    short_name,
    stages_of,
)

GENERIC = "azoxystrobin & propiconazole (generic)"


def resolve(name: str) -> str | None:
    return uft.product_name(name, 2025)


def prog(name: str, rate: object = None, stage: object = "R3") -> tuple[Item, ...]:
    return program(name, rate, stage, resolve)[0]


PROTOCOL = {
    1: (),
    2: prog("Delaro Complete", 8),
    4: prog("Badge", "1.5 pts"),
    6: prog("Generic Quilt", 12),
    8: prog("Delaro Complete", 8, "R3 fb R5"),
    9: prog("Generic Quite", 12, "R5"),
    10: prog("Oxidate 2.0", "128 floz/100 gal of water"),
}


def test_names() -> None:
    assert resolve("Generic Quilt Xcel") == resolve("Tigris Azoxyprop") == resolve("Generic Quite") == GENERIC
    assert resolve("Quilt") == "Quilt" and resolve("Quilt Xcel") == "Quilt Xcel"  # brands stay themselves
    assert resolve("DELARO COMPLETE") == "Delaro Complete" and resolve("Marivis Top") == "Miravis Top"
    assert resolve("Badge") == "Badge SC" and uft.product_name("Badge", 2024) is None  # the 2025 protocol's
    assert resolve("Fortuna 75 WDG") is None


def test_programs() -> None:
    assert (
        stages_of("R3 fb R5")
        == stages_of("R3+R5")
        == stages_of("R3 and R5")
        == stages_of("R3R5")
        == ["R3", "R5"]
    )
    mix = prog("Echo+Folicur+Topsin", "36+4+20")
    assert [(i.name, i.rate) for i in mix] == [("Echo", 36), ("Folicur", 4), ("Topsin", 20)]
    seq = prog("Tigris Azoxyprop fb Fortuna 75 WDG", "12 fl oz/A + 1.33 lbs/A", "R3 fb R5")
    assert [(i.name, i.rate, i.unit, i.stage) for i in seq] == [
        ("Tigris Azoxyprop", 12, "fl oz/A", "R3"),
        ("Fortuna 75 WDG", 1.33, "lb/A", "R5"),
    ]
    assert [(i.name, i.rate, i.stage) for i in prog("Delaro Complete", 8, "R3 fb R5")] == [
        ("Delaro Complete", 8, "R3"),
        ("Delaro Complete", 8, "R5"),
    ]
    # SD 2025: the rate written into the name, the rate column blank or the same.
    assert prog("Delaro Complete 8") == prog("Delaro Complete 8", 8) == prog("Delaro Complete", 8)
    assert prog("Oxidate 2.0")[0].name == "Oxidate 2.0"  # a number that is part of the name stays
    items, notes = program("Folicur + Topsin 4.5 FL", datetime(2025, 4, 20), "R3", resolve)
    assert all(i.rate is None for i in items) and "a date" in notes[0]  # '4/20' read as a date
    assert program("NA", None, None)[0] == () and program("Control", "NA", "NA")[0] == ()


def test_compare() -> None:
    assert compare("Generic Quilt", "Generic Quilt", resolve) == "match"
    assert compare("DELARO  complete", "Delaro Complete", resolve) == "match"  # case and spacing
    assert compare("Badge SC", "Badge", resolve) == "name variant"
    assert compare("Tigris Azoxyprop", "Generic Quilt", resolve) == "name variant"  # both the generic
    assert compare("Quilt Xcel", "Generic Quilt", resolve) == "same active ingredients"
    assert compare("Quilt", "Generic Quilt", resolve) == "same active ingredients"
    assert compare("Oxidate 5.0", "Oxidate 2.0", resolve) == "same actives, other concentration"
    assert compare("Miravis Top", "Delaro Complete", resolve) == "substitution"
    assert compare("Delaro", "Delaro Complete", resolve) == "substitution"  # a short name of another product
    assert compare("Fortuna 75 WDG", "Miravis Top", resolve) == "unknown"
    assert short_name("Quilt", "Generic Quilt (Tigris Azoxyprop)") and not short_name(
        "Quilt Xcel", "Generic Quilt"
    )
    assert is_protocol_product("Quilt Xcel", "Generic Quilt", resolve)
    assert not is_protocol_product("Oxidate 5.0", "Oxidate 2.0", resolve)


def test_rates() -> None:
    badge = Item("Badge", 1.5, "pt/A", "R3")
    assert same_rate(Item("Badge", 24.0), badge) is True  # 24 fl oz is 1.5 pt
    assert same_rate(Item("Badge", 1.5), badge) is True  # NC writes the protocol's number
    assert same_rate(Item("Badge", 28.8), badge) is False
    assert same_rate(Item("Badge"), badge) is None


def test_classify() -> None:
    f = classify(prog("Quilt Xcel", 12), 6, PROTOCOL, resolve)
    assert f == Finding(
        "same active ingredients", pairs=(("Quilt Xcel", "Generic Quilt", "same active ingredients"),)
    )
    f = classify(prog("Miravis Top", 13.7, "R5"), 2, PROTOCOL, resolve)
    assert (f.kind, f.rate_differs, f.timing_differs) == ("substitution", True, True)
    assert classify(prog("Badge", 28.8), 4, PROTOCOL, resolve).rate_differs
    assert classify((), 1, PROTOCOL, resolve).kind == "match"
    f = classify((), 6, PROTOCOL, resolve)  # LA 2025: checks in the generic Quilt's codes
    assert (f.kind, f.other_code) == ("substitution", 1)
    f = classify(
        prog("Delaro Complete", 8, "R3 fb R5"), 6, PROTOCOL, resolve
    )  # IN Vincennes: 6 and 8 swapped
    assert (f.kind, f.timing_differs, f.other_code) == ("substitution", True, 8)
    assert classify(prog("Generic Quilt", 12), None, PROTOCOL, resolve) == Finding(NO_CODE, other_code=6)
    assert classify(prog("Veltyma", 7), 41, PROTOCOL, resolve).kind == NOT_IN_PROTOCOL
    f = classify(prog("Echo + Folicur", "36+4"), 2, PROTOCOL, resolve)  # a product too many
    assert f.kind == "substitution" and f.pairs[-1][0] == "(products)"


def test_code_for_prefers_the_same_product() -> None:
    master = {17: prog("Generic Quilt", 12), 25: prog("Quilt Xcel", 12), 26: prog("Quilt Xcel", 12, "R5")}
    assert code_for(prog("Generic Quilt", 12), master, resolve) == 17
    assert code_for(prog("Quilt Xcel", 12), master, resolve) == 25
    # The old Quilt has the generic's active ingredients, and Quilt Xcel's at another concentration.
    assert code_for(prog("Quilt", 12), master, resolve) == 17


def test_numbering_by_places_in_the_list() -> None:
    """2026: some trials number their treatments 1–12 by their places in the protocol's list (1, 9, 14 …)."""
    codes = {
        1: (),
        9: prog("Delaro Complete", 8),
        14: prog("Adastrio", 8),
        18: prog("Delaro Complete", 8, "R5"),
    }
    places = {1: (), 2: codes[9], 3: codes[14], 4: codes[18]}
    tables = {"codes": codes, "places": places}
    by_place = [PlotCheck(2026, "t", str(n), n, n, p, Finding(NOT_IN_PROTOCOL)) for n, p in places.items()]
    assert choose_numbering(by_place, tables, resolve) == "places"
    by_code = [PlotCheck(2026, "t", str(n), n, n, p, Finding(NOT_IN_PROTOCOL)) for n, p in codes.items()]
    assert choose_numbering(by_code, tables, resolve) == "codes"


# ── The code rule in the 2022–25 adapter ──


def coded(
    plot: int, code: int | None, fungicide: str, timing: str = "R3", yield_bu_a: float = 50.0
) -> CodedPlot:
    return CodedPlot(
        "North Carolina", plot, 2025, "NC", "Rocky Mount", plot, code, code, fungicide, 12, timing, yield_bu_a
    )


def row(plot: int, trt: int, product: str, stage: str = "R3", yield_bu_a: float = 50.0) -> dict[str, object]:
    return {
        "_row": plot,
        "Plot": float(plot),
        "Trt - Environement Specific": trt,
        "Application 1 - Product": product,
        "Application 1 - rate (oz/ac)": 12,
        "Application 1 - growth stage": stage,
        "Yield (bu/ac)": yield_bu_a,
    }


@pytest.fixture
def codes(monkeypatch: pytest.MonkeyPatch) -> None:
    protocol = {
        6: prog("Generic Quilt", 12),
        2: prog("Delaro Complete", 8),
        9: prog("Generic Quite", 12, "R5"),
    }
    master = {
        17: prog("Generic Quilt", 12),
        20: prog("Generic Quilt", 12, "R5"),
        25: prog("Quilt Xcel", 12),
        26: prog("Quilt Xcel", 12, "R5"),
        9: prog("Delaro Complete", 8),
        12: prog("Miravis Top", 13.7),
    }
    plots = [
        coded(101, 6, "Quilt Xcel", yield_bu_a=50.0),
        coded(102, 6, "Quilt Xcel", yield_bu_a=51.0),
        coded(103, 2, "Miravis Top", yield_bu_a=52.0),
        coded(104, 9, "Quilt Xcel", "R5", yield_bu_a=53.0),
    ]
    monkeypatch.setattr(uft, "_codes", lambda year: (plots, protocol, master))
    monkeypatch.setattr(uft, "TEMPLATES", {2025: Path("2025_template.xlsx")})


@pytest.mark.usefixtures("codes")
def test_the_code_decides() -> None:
    rows = [
        row(101, 25, "Quilt Xcel", yield_bu_a=50.0),
        row(102, 25, "Quilt Xcel", yield_bu_a=51.0),
        row(103, 12, "Miravis Top", yield_bu_a=52.0),
        row(104, 26, "Quilt Xcel", "R5", yield_bu_a=53.0),
    ]
    done, notes, source = uft.by_protocol((2025, "NC", "Edgecomb"), rows)
    assert [(r["Application 1 - Product"], r["Trt - Environement Specific"]) for r in rows] == [
        (GENERIC, 17),
        (GENERIC, 17),
        ("Miravis Top", 12),  # a substitution stays as written
        (GENERIC, 20),
    ]
    assert {(c.column, old) for c, old in done} == {
        ("Application 1 - Product", "Quilt Xcel"),
        ("Trt - Environement Specific", 25),
        ("Trt - Environement Specific", 26),
    }
    assert "code 6" in done[0][0].why and notes == [] and source == Path("2025_template.xlsx")


@pytest.mark.usefixtures("codes")
def test_without_codes_as_written() -> None:
    rows = [row(301, 25, "Quilt Xcel", yield_bu_a=40.0), row(302, 26, "Quilt Xcel", "R5", yield_bu_a=41.0)]
    done, notes, source = uft.by_protocol((2025, "NC", "Elsewhere"), rows)
    assert done == [] and source is None
    assert [r["Application 1 - Product"] for r in rows] == ["Quilt Xcel", "Quilt Xcel"]
    assert "kept as written: 'Quilt Xcel' at R3" in notes[0] and "F22" in notes[0]


def test_another_concentration_is_the_cooperators_product(monkeypatch: pytest.MonkeyPatch) -> None:
    """KY's OxiDate 5.0 at OxiDate 2.0's code: same actives, another concentration, so another product (the
    maintainer, 2026-12-18): the cooperator's, not the protocol's."""
    monkeypatch.setattr(uft, "_codes", lambda year: ([coded(101, 10, "OxiDate 5.0")], {10: prog("Oxidate 2.0", 128)},
                                                     {21: prog("Oxidate", 128)}))  # fmt: skip
    monkeypatch.setattr(uft, "TEMPLATES", {2025: Path("2025_template.xlsx")})
    rows = [row(101, 21, "Oxidate")]
    done, _, _ = uft.by_protocol((2025, "NC", "Rocky Mount"), rows)
    assert rows[0]["Application 1 - Product"] == "Oxidate 5.0"
    assert rows[0]["Trt - Environement Specific"] == 21  # the number stays
    assert "another concentration" in done[0][0].why
