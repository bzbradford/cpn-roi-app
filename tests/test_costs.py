"""The cost-survey ingest (pipeline/costs.py): the heading parser, the reader on a small workbook built
here (the real survey is gitignored; its own test skips without it) and soybean foliar's default costs."""

from __future__ import annotations

import datetime as dt
import statistics

import pytest

from pipeline import costs
from pipeline.costs import CostError, NoDefault, Priced, parse_heading, program_costs, read_survey

LOCATIONS = [f"MW{i}" for i in range(1, 13)] + ["NE"] + [f"S{i}" for i in range(1, 10)]

# The real survey's quotes (location order) for the columns soybean foliar uses, and Delaro (no rate) and
# Topsin M; the real-survey test checks them against the workbook
QUOTES = {
    "Adastrio 8 fl oz": [20.08, 17.5, 20.31, 20.27, 21.63, 19.06, 20.0, 18.44, 14.27],
    "Affiance 15 fl oz": [8.79, 15.94],
    "Aproach Prima 6.8 fl oz": [16.31, 23.75, 13.86, 15.4, 14.08, 15.96, 15.88, 11.58, 15.94, 12.54, 14.73],
    "Delaro": [17.89, 26.25, 25.69, 15.94, 19.06, 18.75],
    "Delaro Complete 8 fl oz": [
        25.75,
        21.49,
        26.3,
        25.31,
        22.75,
        22.42,
        30.23,
        21.47,
        32.6,
        31.25,
        19.47,
        23.44,
        26.25,
        23.25,
        18.15,
    ],
    "Lucento, 5 fl oz": [
        21.25,
        17.99,
        18.64,
        22.4,
        16.02,
        23.21,
        16.13,
        18.75,
        16.91,
        18.55,
        20.12,
        15.94,
        16.36,
    ],
    "Miravis Neo 13.7 fl oz": [
        27.29,
        28.59,
        24.62,
        21.4,
        26.29,
        20.55,
        27.27,
        20.01,
        22.8,
        26.22,
        18.73,
        21.94,
    ],
    "Miravis Top 13.7 fl oz": [22.9, 19.65, 20.24, 20.55, 23.17, 18.73, 15.52, 18.09, 20.0],
    "Quadris 6 fl oz": [2.7, 7.2, 11.07, 11.02, 4.92],
    "Revytek 8 fl oz": [23.4, 21.26, 27.19, 22.11, 24.69, 29.87, 20.38, 20.63, 22.5, 24.38, 24.06],
    "Topguard EQ 5 fl oz": [19.22, 11.29, 11.99, 15.82, 6.25, 20.23, 8.01],
    "Topsin M 20 fl oz": [19.9, 17.81, 1.94],
    "Trivapro 13.7 oz": [
        25.69,
        21.29,
        20.35,
        15.1,
        19.29,
        25.71,
        18.9,
        23.33,
        19.8,
        20.23,
        19.69,
        21.94,
        19.05,
        20.25,
        20.14,
    ],
    "Velytma, 7 fl oz": [
        27.23,
        21.2,
        20.76,
        26.52,
        21.67,
        20.03,
        26.67,
        23.52,
        28.26,
        27.51,
        18.76,
        21.05,
        24.06,
        20.51,
        27.51,
        22.7,
        19.38,
    ],
    "Generic azox+propi 10.5 fl oz": [7.67, 8.61, 7.79, 7.67, 4.32],
}

EXPECTED = {
    "Adastrio @ R3": 20.00,
    "Affiance @ R3": 11.54,
    "Aproach Prima @ R3": 15.40,
    "Delaro Complete @ R3": 23.44,
    "Delaro Complete @ R5": 23.44,
    "Delaro Complete @ R3 fb R5": 46.88,
    "Generic (azoxystrobin + propiconazole) @ R3": 8.77,
    "Generic (azoxystrobin + propiconazole) @ R5": 8.77,
    "Lucento @ R3": 18.55,
    "Miravis Neo @ R3": 23.71,
    "Miravis Top @ R3": 20.00,
    "Miravis Top @ R5": 20.00,
    "Miravis Top @ R3 fb R5": 40.00,
    "Quadris @ R3": 7.20,
    "Revytek @ R3": 23.40,
    "Topguard EQ @ R3": 11.99,
    "Trivapro @ R3": 20.23,
    "Veltyma @ R3": 22.70,
    "Viatude @ R3": None,
    "Badge SC @ R3": None,
    "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3": None,
    "Topsin 4.5 FL @ R3": None,
    "OxiDate 2.0 @ R3": None,
}

# soybean foliar's published programs as fit.json named them on 2026-12-19 (OxiDate's spelling as the fit
# wrote it then: names match case-insensitively), with their applications
PROGRAMS = [
    {"name": "Oxidate 2.0 @ R3" if n == "OxiDate 2.0 @ R3" else n, "applications": 2 if "fb" in n else 1}
    for n in EXPECTED
]


def workbook(path, quotes=QUOTES, median_row=None, created=dt.datetime(2025, 4, 1, 14, 47)):
    """A workbook in the survey's layout: a 'Location' header, 22 location rows, a blank row, the summary
    rows with the U.S. median as a value (openpyxl writes formulas without their values)."""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    headings = list(quotes)
    ws.append(["Location", *headings])
    for i, loc in enumerate(LOCATIONS):
        ws.append([loc, *[q[i] if i < len(q) else None for q in quotes.values()]])
    ws.append([None])
    nums = [[x for x in q if not isinstance(x, str)] for q in quotes.values()]
    ws.append(["U.S.AVG", *[statistics.mean(q) for q in nums]])
    medians = median_row or [statistics.median(q) for q in nums]
    ws.append(["U.S.Median", *medians])
    ws.append(["S Median", *["#NUM!" for _ in quotes]])
    ws.append(["MW = Midwest location"])
    wb.properties.created = created
    wb.save(path)
    return path


@pytest.fixture(scope="module")
def survey(tmp_path_factory):
    return read_survey(workbook(tmp_path_factory.mktemp("costs") / "survey.xlsx"))


@pytest.mark.parametrize(
    ("heading", "want"),
    [
        ("Adastrio 8 fl oz", ("Adastrio", 8.0, "fl oz")),
        ("Lucento, 5 fl oz", ("Lucento", 5.0, "fl oz")),
        ("Velytma, 7 fl oz", ("Velytma", 7.0, "fl oz")),
        ("Aproach Prima 6.8 fl oz", ("Aproach Prima", 6.8, "fl oz")),
        ("Endura 8 oz/A", ("Endura", 8.0, "oz")),
        ("Trivapro 13.7 oz", ("Trivapro", 13.7, "oz")),
        ("Generic azox+propi 10.5 fl oz", ("Generic azox+propi", 10.5, "fl oz")),
        ("Topsin M 20 fl oz", ("Topsin M", 20.0, "fl oz")),
        ("Delaro", ("Delaro", None, None)),
        ("  Quilt  Xcel 10.5 FL OZ ", ("Quilt Xcel", 10.5, "fl oz")),
    ],
)
def test_parse_heading(heading, want):
    assert parse_heading(heading) == want


def test_read_survey(survey):
    assert survey.created == dt.date(2025, 4, 1)
    c = survey.column("Affiance 15 fl oz")
    assert (c.product, c.rate, c.unit, c.letter) == ("Affiance", 15.0, "fl oz", "C")
    assert c.median == pytest.approx(12.365)
    assert c.per_unit == pytest.approx(12.365 / 15)
    assert (c.n_quotes, c.min, c.max) == (2, 8.79, 15.94)
    d = survey.column("Delaro")
    assert d.rate is None and d.per_unit is None and d.median == pytest.approx(18.905)
    assert survey.provenance()["created"] == "2025-04-01"
    with pytest.raises(CostError, match="no column"):
        survey.column("Viatude 16 fl oz")


def test_read_survey_checks_the_median(tmp_path):
    bad = [statistics.median(q) for q in QUOTES.values()]
    bad[0] += 1
    with pytest.raises(CostError, match="not the median"):
        read_survey(workbook(tmp_path / "bad.xlsx", median_row=bad))


def test_read_survey_rejects_a_text_quote(tmp_path):
    with pytest.raises(CostError, match="not a price"):
        read_survey(workbook(tmp_path / "bad.xlsx", quotes={"Tilt 4 fl oz": [3.23, "n/a"]}))


def test_soybean_foliar_costs(survey):
    got = program_costs("soybean-foliar", PROGRAMS, survey)
    assert set(got) == {p["name"] for p in PROGRAMS}
    for p in PROGRAMS:
        c = got[p["name"]]
        want = EXPECTED["OxiDate 2.0 @ R3" if p["name"] == "Oxidate 2.0 @ R3" else p["name"]]
        assert c.default == want, p["name"]
        assert c.applications == p["applications"]
        if want is None:
            assert c.basis is None and c.source is None
            assert len(c.notes) == 1 and c.notes[0].startswith("No default cost:")
        else:
            assert c.basis == "survey" and c.notes == []
            assert "2024–25 U.S. fungicide cost summary, 2025-04-01" in c.source
    assert sum(c.default is not None for c in got.values()) == 18  # and 5 null
    assert "scaled to 14 fl oz" in got["Affiance @ R3"].source
    assert "(2 quotes, $8.79–$15.94)" in got["Affiance @ R3"].source
    assert "scaled to 12 fl oz" in got["Generic (azoxystrobin + propiconazole) @ R3"].source
    assert "scaled" not in got["Trivapro @ R3"].source  # its '13.7 oz' heading read as fl oz
    assert got["Delaro Complete @ R3 fb R5"].source.startswith("2 × $23.44: ")
    assert got["Delaro Complete @ R3 fb R5"].rate == "8 fl oz ea."
    assert "1.94" in got["Topsin 4.5 FL @ R3"].notes[0]
    assert "100 gal" in got["Oxidate 2.0 @ R3"].rate


def test_every_program_has_a_rule(survey):
    names = [p["name"] for p in PROGRAMS]
    with pytest.raises(CostError, match=r"without a cost rule: \['Zorina @ R3'\]"):
        program_costs("soybean-foliar", [*names, "Zorina @ R3"], survey)
    with pytest.raises(CostError, match="rules without a published program"):
        program_costs("soybean-foliar", names[1:], survey)
    with pytest.raises(CostError, match="applications"):
        program_costs("soybean-foliar", [{**PROGRAMS[0], "applications": 2}, *PROGRAMS[1:]], survey)
    with pytest.raises(CostError, match="no cost rules"):
        program_costs("corn", names, survey)


def test_rules_are_consistent():
    """Every priced rule names a column of the survey with a parsable rate in the rule's unit."""
    for crop, rules in costs.RULES.items():
        for name, r in rules.items():
            assert isinstance(r, Priced | NoDefault), name
            if isinstance(r, Priced):
                assert r.column in QUOTES, (crop, name)
                _, rate, unit = parse_heading(r.column)
                assert rate is not None
                assert costs.UNIT_READ.get(r.column, unit) == r.unit, (crop, name)
                assert r.applications == (2 if " fb " in name else 1)


@pytest.mark.skipif(not costs.SURVEY.exists(), reason="the cost survey is gitignored (trial-data/data/)")
def test_the_real_survey():
    s = read_survey()
    assert s.sha256 == costs.manifest_sha256(costs.SURVEY)
    assert len(s.columns) == 38 and s.created == dt.date(2025, 4, 1)
    for heading, q in QUOTES.items():
        c = s.column(heading)
        assert c.median == pytest.approx(statistics.median(q)), heading
        assert (c.n_quotes, c.min, c.max) == (len(q), min(q), max(q)), heading
    got = program_costs("soybean-foliar", PROGRAMS, s)
    assert {n: c.default for n, c in got.items()} == {
        p["name"]: EXPECTED["OxiDate 2.0 @ R3" if p["name"] == "Oxidate 2.0 @ R3" else p["name"]]
        for p in PROGRAMS
    }
