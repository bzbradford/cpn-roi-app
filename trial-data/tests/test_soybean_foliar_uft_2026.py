"""The 2026 soybean foliar adapter: headings, names, applications and treatment numbers. No data files needed."""

from __future__ import annotations

from datetime import date

from curation.adapters.common import CleanTrial
from curation.adapters.soybean_foliar_uft_2026 import (
    GENERIC_QUILT,
    NOT_RECORDED,
    App,
    Plot,
    applications,
    as_number,
    label,
    number_treatments,
    product_of,
    protocol_programs,
    rate_of,
    rating_of,
    sheet_key,
    yes_no,
)

PROTOCOL_ROWS = [
    ["2026 UFT Soybean Trial", None, None, None],
    [None, None, None, None],
    ["Trt #", "Product", "Application Rate (fl oz)", "Growth Stage"],
    [1, "Non-Treated", "NA", "NA"],
    [9, "Delaro Complete", 8, "R3"],
    [15, "Badge", "1.5 pts", "R3"],
    [18, "Delaro Complete", 8, "R5"],
    [19, "Delaro Complete", 8, "R3 + R5"],
    [22, "Viatude", 16, "R3"],
    [38, "Maxentis", 13.2, "R3"],
]
PROTOCOL = protocol_programs(PROTOCOL_ROWS)
DC = "Delaro Complete"


def test_protocol() -> None:
    assert PROTOCOL[1] == ()
    assert PROTOCOL[15] == (App("Badge SC", 1.5, "pt/A", "R3"),)
    assert PROTOCOL[19] == (App(DC, 8, "fl oz/A", "R3"), App(DC, 8, "fl oz/A", "R5"))


def test_sheet_key_drops_names() -> None:
    assert sheet_key("MS-1-Someone") == "MS-1"
    assert sheet_key("IN-2") == "IN-2"
    assert sheet_key("NY") == "NY"


def test_rating_headings() -> None:
    r = rating_of("FLS severity 9/4")
    assert (r.sheet, r.disease, r.measure, r.date) == (
        "Foliar disease",
        "frogeye leaf spot",
        "severity_pct",
        date(2026, 9, 4),
    )
    assert rating_of("FLS Severity (Sept 17)").date == date(2026, 9, 17)
    assert rating_of("SBS Severity (avg.% leaf surface area)").qualifier == "(avg.% leaf surface area)"
    assert rating_of("SDS Index (plotwide SIU rating)").measure == "index_0_100"
    assert rating_of("DM_INC", date(2026, 9, 3)) == rating_of("DM_INC", date(2026, 9, 3))
    assert (rating_of("DM_INC").disease, rating_of("DM_INC").measure) == ("downy mildew", "incidence_pct")
    wm = rating_of("WHITE MOLD SEVERITY R6.5")
    assert (wm.sheet, wm.measure, wm.stage) == ("White mold", "index_0_100", "R6.5")
    assert rating_of("WHITE MOLD INCIDENCE R5").measure == "incidence_pct"
    assert rating_of("Yield (bu/ac)") is None
    assert rating_of("Lodging") is None


def test_product_names() -> None:
    assert product_of("Generic Quilt  (Tigris Azoxyprop)")[0] == GENERIC_QUILT
    assert product_of("Generic quilt(Tigris Azoxyprop)")[0] == GENERIC_QUILT
    assert "Trevo P" in product_of("Generic Quilt (Trevo P)")[1]
    assert product_of("Azoxyprop")[0] == GENERIC_QUILT
    assert product_of("Badge")[0] == product_of("Badge SC")[0] == "Badge SC"
    assert product_of("Adastrio ")[0] == "Adastrio"
    assert product_of("Quilt Xcel")[0] == "Quilt Xcel"
    # the 2022–23 workbooks' identities (DI54), 2026 inferred from them pending F5
    assert product_of("Topguard")[0] == "Topguard EQ" and "pending F5" in product_of("Topguard")[1]
    assert product_of("Topsin ")[0] == "Topsin 4.5 FL"
    assert product_of("echo")[0] == "Echo 720"


def test_rates() -> None:
    assert rate_of(" (29.1% ai) 128 fl oz/100 gal of water")[:2] == (128.0, "fl oz/100 gal")
    assert rate_of("1.5 Pts")[:2] == (1.5, "pt/A")
    assert rate_of("8oz")[:2] == (8.0, "fl oz/A")
    assert rate_of("NA") == (None, None, None)
    assert as_number("30 inch")[0] == 30
    assert as_number("140,00 seeds/A")[0] == 140000
    assert as_number("140k")[0] == 140000
    assert yes_no("None") == ("No", "'None' read as No")
    assert yes_no("Y")[0] == "Yes" and yes_no("NO")[0] == "No"


def apps(**cells: object) -> tuple[tuple[App, ...], bool]:
    notes: set[str] = set()
    return applications(dict(cells), PROTOCOL, notes)


def test_checks() -> None:
    assert apps(p1="Non-Treated Control") == ((), True)
    assert apps(p1="control (untrt)") == ((), True)
    assert apps(p1=None, s1="check") == ((), True)
    assert apps(p1="Check", s1="Check") == ((), True)


def test_applications_as_cooperators_wrote_them() -> None:
    # AL: the timing one column to the right; 'R#' is R3; OxiDate's rate a concentration.
    prog, _ = apps(p1="Oxidate 2.0", r1=" (29.1% ai) 128 fl oz/100 gal of water", s1=None, p2="R#")
    assert prog == (App("OxiDate 2.0", 128.0, "fl oz/100 gal", "R3"),)
    # OH: the rate in the product's name.
    prog, _ = apps(p1="Oxidate 2.0 (29.1% ai) 128 fl oz/100 gal of water", r1=None, s1="R3")
    assert prog == (App("OxiDate 2.0", 128.0, "fl oz/100 gal", "R3"),)
    # NE: the timing in the name over a fill-down in the timing column.
    prog, _ = apps(p1="Delaro Complete R5", r1="8oz", s1="R7")
    assert prog == (App(DC, 8.0, "fl oz/A", "R5"),)
    prog, _ = apps(p1="Delaro Complete (R3)", r1="8oz", s1="R3", p2="Delaro Complete (R5)", r2="8oz", s2="R5")
    assert [a.stage for a in prog] == ["R3", "R5"]
    # SD: a product name alone beside the plot's application.
    prog, _ = apps(p1="Delaro Complete ", p2="Delaro Complete", r2=8, s2="R5")
    assert prog == (App(DC, 8.0, "fl oz/A", "R5"),)
    # MI: two applications in one cell; a bare 1.5 for Badge is the protocol's pints.
    prog, _ = apps(p1=DC, s1="R3 + R5", r1="8 + 8")
    assert prog == PROTOCOL[19]
    prog, _ = apps(p1="Badge", s1="R3", r1=1.5)
    assert prog == PROTOCOL[15]
    # AL: no product at all.
    assert apps(p1=None)[0] == (App(NOT_RECORDED, None, None, None),)


def plot(n: int, trt: int | None, program: tuple[App, ...], deviation: str | None = None) -> Plot:
    return Plot(n, str(100 + n), 1 + n % 4, trt, program, deviation, deviation, {})


def test_numbers_resolve_fill_downs_and_deviations() -> None:
    ct = CleanTrial("soybean-foliar", {})
    r3, r5 = App(DC, 8.0, "fl oz/A", "R3"), App(DC, 8.0, "fl oz/A", "R5")
    plots = [
        plot(0, 18, (r5,)),
        *(plot(i, 18, (r3,)) for i in (1, 2, 3)),  # NY: a fill-down of R3 over the protocol's R5
        *(plot(i, 9, (r3,)) for i in (4, 5, 6, 7)),
        plot(8, None, (App("Stratego YLD", 4.0, "fl oz/A", "R3"),)),  # no number
    ]
    programs = number_treatments("NY", plots, PROTOCOL, ct)
    assert programs[18] == (r5,) and {p.trt for p in plots[:4]} == {18}
    assert programs[39] == (App("Stratego YLD", 4.0, "fl oz/A", "R3"),) and plots[8].trt == 39

    ct = CleanTrial("soybean-foliar", {})
    mt = App("Miravis Top", 13.7, "fl oz/A", "R3")
    note = "Got put out at R3 instead of R5"
    plots = [
        *(plot(i, 41, (mt,)) for i in range(4)),
        *(plot(i, 41, (mt,), note) for i in range(4, 8)),
        *(plot(i, 41, (mt, App("Miravis Top", 13.7, "fl oz/A", "R5"))) for i in range(8, 12)),
    ]
    programs = number_treatments("AR", plots, PROTOCOL, ct)
    assert sorted(programs) == [41, 42, 43]
    assert len({p.trt for p in plots[4:8]}) == 1 and plots[4].trt != plots[0].trt
    assert label(programs[41]) == "Miravis Top 13.7 fl oz/A @ R3"


def test_missing_values_filled_from_plots_then_protocol() -> None:
    ct = CleanTrial("soybean-foliar", {})
    plots = [plot(0, 12, (App("Viatude", 16.0, "fl oz/A", None),))] + [
        plot(i, 12, (App("Viatude", None, None, None),)) for i in (1, 2, 3)
    ]
    programs = number_treatments("SD", plots, PROTOCOL, ct)
    assert programs[12] == (App("Viatude", 16.0, "fl oz/A", "R3"),)


def test_quilt_in_the_generic_quilts_places_is_the_generic() -> None:
    """MS writes 'Quilt' where the protocol has the generic Quilt (codes 17 and 20), as in 2025 (the maintainer,
    2026-12-18); a site that writes Quilt Xcel keeps it."""
    product, note = product_of("Quilt")
    assert product == GENERIC_QUILT and "17 and 20" in note
    assert product_of("Quilt Xcel")[0] == "Quilt Xcel"
