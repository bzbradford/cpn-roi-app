"""The product catalog (D40, D41): its rules (`pipeline/products.py`) on a small survey built here, the
published file against every crop's parts, and the move from per-program defaults."""

from __future__ import annotations

import json

import pytest

from cpn_roi.params import CROPS, PARAMS_DIR, Part, load_params
from cpn_roi.products import (
    APPLICATION,
    ProductCatalog,
    application_cost,
    default_prices,
    load_products,
    ordered,
    part_problems,
    program_cost,
)
from pipeline import costs
from pipeline import products as cat
from pipeline.costs import read_survey
from tests.test_costs import workbook


def programs(crop: str) -> list[dict]:
    return json.loads((PARAMS_DIR / f"{crop}.json").read_text())["programs"]


# ── the published file ──


def test_the_catalog_file_validates_and_every_crop_checks_out() -> None:
    catalog = load_products()
    assert (
        catalog.version
        and catalog.provenance.pipeline_commit
        and not catalog.provenance.pipeline_commit.endswith("-dirty")
    )
    for crop in CROPS:
        assert part_problems(load_params(crop).programs, catalog, crop) == []
        assert cat.problems(crop, programs(crop), catalog) == []
    names = {crop: [p["name"] for p in programs(crop)] for crop in CROPS}
    assert cat.catalog_problems(catalog, names) == []  # every product used, every part a product
    assert len(catalog.products) == 33
    for p in catalog.products:
        assert (p.default_price is None) == (p.default_price_basis is None)
        assert p.default_price is not None or p.notes[0].startswith("No default price:")


def test_the_file_is_the_rules_output() -> None:
    """Without the survey (gitignored) only the parts the rules decide without it."""
    catalog = load_products()
    defs = {d.id: d for d in cat.PRODUCTS}
    assert [p.id for p in catalog.products] == list(defs)
    for p in catalog.products:
        d = defs[p.id]
        assert (p.name, p.unit, p.generic) == (d.name, d.unit, d.generic)
        assert p.default_price_basis == ("survey" if d.survey else "legacy" if d.legacy else None)
    if costs.SURVEY.exists():
        content = cat.catalog_content()
        assert cat.content_hash(content) == cat.content_hash(json.loads(cat.CATALOG_FILE.read_text()))


def test_defaults_equal_the_old_ones_but_the_listed_moves() -> None:
    catalog = load_products()
    moved = {}
    for crop in CROPS:
        moves, bad = cat.cost_moves(crop, programs(crop), catalog)
        assert bad == []
        moved |= {(crop, m["program"]): (m["old"], m["new"]) for m in moves}
        assert {m["program"] for m in moves} == set(cat.MOVES[crop])
        assert set(cat.PREVIOUS[crop]) == {p["name"] for p in programs(crop)}
    assert moved[("corn", "Quilt Xcel (foliar)")] == (10.5, 14.27)  # L34
    assert moved[("soybean", "Endura @ R1 fb R3")] == (82.64, 66.86)
    assert moved[("alfalfa", "Quadris")] == (14.77, 10.8)
    assert len(moved) == 11


def test_a_listed_move_that_does_not_happen_is_a_problem(monkeypatch) -> None:
    catalog = load_products()
    monkeypatch.setitem(cat.MOVES, "corn", {**cat.MOVES["corn"], "Tilt (foliar)": cat.Move(3.5, "test")})
    _, bad = cat.cost_moves("corn", programs("corn"), catalog)
    assert bad == ["corn: Tilt (foliar): listed to move 3.23 → 3.5, but costs 3.23"]
    monkeypatch.setitem(cat.MOVES, "corn", {})
    _, bad = cat.cost_moves("corn", programs("corn"), catalog)
    assert bad == ["corn: Quilt Xcel (foliar): its default moves 10.5 → 14.27, not listed in MOVES"]


def test_one_price_per_product_across_crops() -> None:
    """A product in several crops at several rates has one price per unit: its programs' costs are that price
    × each crop's rate (Miravis Neo 13.7 fl oz in corn and soybean foliar, 16 in white mold)."""
    catalog = load_products()
    price = catalog.by_id["miravis-neo"].default_price
    for crop, rate in (("corn", 13.7), ("soybean-foliar", 13.7), ("soybean", 16.0)):
        (p,) = [p for p in load_params(crop).programs if [x.product for x in p.parts] == ["miravis-neo"]]
        assert p.parts[0].rate == rate
        assert program_cost(p.parts, default_prices(catalog)) == application_cost(price, rate)


# ── the rules ──


QUOTES = {
    "Affiance 15 fl oz": [8.79, 15.94],
    "Trivapro 13.7 oz": [20.23],
    "Endura 8 oz/A": [33.0, 34.0],
    "Delaro": [18.9],
    "Generic azox+propi 10.5 fl oz": [7.67],
}


@pytest.fixture(scope="module")
def survey(tmp_path_factory):
    return read_survey(workbook(tmp_path_factory.mktemp("catalog") / "s.xlsx", quotes=QUOTES))


def test_a_survey_price_is_the_median_per_unit(survey) -> None:
    d = cat.Def("affiance", "Affiance", "fl oz", None, survey=cat.SurveyPrice("Affiance 15 fl oz"))
    p = cat.price(d, survey)
    assert p.price == pytest.approx(12.365 / 15) and p.basis == "survey"
    assert "(2 quotes, $8.79–$15.94) ÷ 15" in p.source
    # priced per unit, so the trials' 14 fl oz costs the scaled median, as before D41 ($11.54)
    assert application_cost(p.price, 14) == 11.54
    tri = cat.price(
        cat.Def("trivapro", "Trivapro", "fl oz", None, survey=cat.SurveyPrice("Trivapro 13.7 oz")), survey
    )
    assert tri.price == pytest.approx(20.23 / 13.7)  # its heading's 'oz' read as fl oz (UNIT_READ)


def test_a_survey_column_in_another_unit_or_without_a_rate_is_refused(survey) -> None:
    with pytest.raises(cat.CatalogError, match="is in oz"):
        cat.price(cat.Def("endura", "Endura", "fl oz", None, survey=cat.SurveyPrice("Endura 8 oz/A")), survey)
    with pytest.raises(cat.CatalogError, match="no median or no rate"):
        cat.price(cat.Def("delaro", "Delaro", "fl oz", None, survey=cat.SurveyPrice("Delaro")), survey)


def test_legacy_price_and_none() -> None:
    p = cat.price(
        cat.Def("cobra", "Cobra", "fl oz", None, legacy=cat.LegacyPrice("soybean", "Cobra @ V4/V5", 8)), None
    )
    assert p.price == pytest.approx(2.70 / 8) and p.basis == "legacy" and "Cobra @ V4/V5" in p.source
    with pytest.raises(cat.CatalogError, match="legacy rate"):
        cat.price(
            cat.Def("cobra", "Cobra", "fl oz", None, legacy=cat.LegacyPrice("soybean", "Cobra @ V4/V5", 6)),
            None,
        )
    none = cat.price(cat.Def("viatude", "Viatude", "fl oz", None, no_price="no price on file"), None)
    assert (none.price, none.basis, none.notes) == (None, None, ["No default price: no price on file."])
    with pytest.raises(cat.CatalogError, match="exactly one"):
        cat.price(
            cat.Def("x", "X", "fl oz", None, no_price="a", legacy=cat.LegacyPrice("corn", "Tilt", 4)), None
        )


def test_the_catalog_from_the_rules(survey, tmp_path) -> None:
    defs = [
        cat.Def("affiance", "Affiance", "fl oz", "Affiance", survey=cat.SurveyPrice("Affiance 15 fl oz")),
        cat.Def("viatude", "Viatude", "fl oz", "Viatude", no_price="none"),
        cat.Def(
            "azoxystrobin-propiconazole",
            "Generic (azoxystrobin + propiconazole)",
            "fl oz",
            None,
            generic="azoxystrobin + propiconazole",
            survey=cat.SurveyPrice(
                "Generic azox+propi 10.5 fl oz", "a generic of the same active ingredients"
            ),
        ),
    ]
    content = cat.catalog_content(survey, defs)
    data = cat.versioned(content, "abc123")
    catalog = ProductCatalog.model_validate(data)
    assert (
        data["version"].endswith(cat.content_hash(content))
        and data["provenance"]["pipeline_commit"] == "abc123"
    )
    by = catalog.by_id
    assert by["affiance"].active_ingredients == "azoxystrobin + tetraconazole"  # from the product list
    assert by["azoxystrobin-propiconazole"].active_ingredients == "azoxystrobin + propiconazole"
    assert [p.id for p in ordered(catalog.products)] == ["affiance", "viatude", "azoxystrobin-propiconazole"]
    # republishing the same content from a clean commit keeps the version, date and commit
    again = cat.versioned(content, "def456", previous=data)
    assert again["version"] == data["version"] and again["provenance"]["pipeline_commit"] == "abc123"
    dirty = cat.versioned(
        content,
        "def456",
        previous={**data, "provenance": {**data["provenance"], "pipeline_commit": "x-dirty"}},
    )
    assert dirty["provenance"]["pipeline_commit"] == "def456"
    with pytest.raises(cat.CatalogError, match="slug"):
        cat.catalog_content(survey, [cat.Def("Affiance", "Affiance", "fl oz", None, no_price="x")])


def test_every_product_has_one_rule_and_a_slug_id() -> None:
    assert cat.defs_problems() == []
    for d in cat.PRODUCTS:
        assert sum(x is not None for x in (d.survey, d.legacy, d.no_price)) == 1, d.id
        assert d.unit in ("fl oz", "oz", APPLICATION)
    no_proxy = {d.id: d for d in cat.PRODUCTS}
    for pid in (
        "topsin-4-5-fl",
        "folicur",
        "chlorothalonil-720",
        "viatude",
        "badge-sc",
        "domark",
        "heads-up",
        "oxidate-2-0",
    ):
        assert no_proxy[pid].no_price, pid  # D39: no stand-ins
    assert (
        no_proxy["headline"].legacy is not None
    )  # the summary priced Headline SC, not the EC the trials used
    assert no_proxy["endura"].unit == "oz" and no_proxy["badge-sc"].unit == "fl oz"


# ── parts ──


def test_rate_texts_must_agree_with_the_parts() -> None:
    catalog = load_products()
    endura = [Part(product="endura", rate=8, uses=1)]
    assert cat.rate_problems("E", "8 oz", endura, catalog) == []
    assert cat.rate_problems("E", "8 fl oz", endura, catalog) == [
        "E: its rate text '8 fl oz' isn't in Endura's unit, oz"
    ]
    badge = [Part(product="badge-sc", rate=24, uses=1)]
    assert cat.rate_problems("B", "1.5 pt (24 fl oz)", badge, catalog) == []
    assert "doesn't give Badge SC's 24 fl oz" in cat.rate_problems("B", "1.5 pt", badge, catalog)[0]
    mix = [Part(product="chlorothalonil-720", rate=36, uses=1), Part(product="folicur", rate=4, uses=1)]
    assert cat.rate_problems("M", "36 + 4 fl oz", mix, catalog) == []
    assert cat.rate_problems("M", "36 + 4 + 20 fl oz", mix, catalog) == [
        "M: its rate text '36 + 4 + 20 fl oz' has [20.0], which no part gives"
    ]
    seed = [Part(product="heads-up", rate=1, uses=1), Part(product="domark", rate=5, uses=1)]
    assert cat.rate_problems("H", "seed treatment fb 5 fl oz", seed, catalog) == []


def test_passes_from_the_parts() -> None:
    assert cat.passes("Delaro Complete @ R3 fb R5", [Part(product="delaro-complete", rate=8, uses=2)]) == 2
    mix = "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3"
    assert cat.tank_mix(mix) and not cat.tank_mix("Generic (azoxystrobin + propiconazole) @ R3")
    assert cat.passes(mix, [Part(product=x, rate=1, uses=1) for x in ("chlorothalonil-720", "folicur")]) == 1
    xyway = [Part(product="xyway-lfr", rate=15.2, uses=1), Part(product="topguard-eq", rate=5, uses=1)]
    assert cat.passes("Xyway LFR (at planting) fb Topguard EQ (foliar)", xyway) == 1  # in furrow: no pass
    assert cat.passes("Heads Up @ planting (seed treatment)", [Part(product="heads-up", rate=1, uses=1)]) == 0
    assert cat.uses_problems("X", 2, xyway) == ["X: its parts make 1 sprayer passes, the program 2"]


def test_program_cost_prices_each_application_to_the_cent() -> None:
    parts = [Part(product="a", rate=8, uses=2), Part(product="b", rate=5.7, uses=1)]
    # half a cent rounds up, whatever its binary representation (the summary's Endura and Proline medians)
    assert program_cost(parts, {"a": 33.425 / 8, "b": 26.385 / 5.7}) == round(2 * 33.43 + 26.39, 2)
    assert application_cost(26.384999999999998 / 5.7, 5.7) == 26.39 and application_cost(0.125, 1) == 0.13
    assert application_cost(2.5, 8) == 20.0 and application_cost(1.0, 0.004) == 0.0
    assert program_cost(parts, {"a": 1.0}) is None and program_cost(parts, {"a": 1.0, "b": None}) is None
