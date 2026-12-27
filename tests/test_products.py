"""The product catalog (D40, D41): its rules (`pipeline/products.py`) on a small survey built here, the
published file against every crop's parts, and the move from per-program defaults."""

from __future__ import annotations

import datetime as dt
import json

import pytest

from cpn_roi.params import CROPS, PARAMS_DIR, Part, load_params
from cpn_roi.products import (
    APPLICATION,
    Product,
    ProductCatalog,
    application_cost,
    default_prices,
    load_products,
    ordered,
    part_problems,
    program_cost,
)
from pipeline import costs, ingest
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
    assert len(catalog.products) == 32
    for p in catalog.products:
        assert (p.default_price is None) == (p.default_price_basis is None)
        assert p.default_price is not None or p.notes[0].startswith("No default price:")


def test_the_file_is_the_rules_output() -> None:
    """Without the cost workbooks (gitignored) only the parts the rules decide without them."""
    catalog = load_products()
    defs = {d.id: d for d in cat.PRODUCTS}
    assert [p.id for p in catalog.products] == list(defs)
    for p in catalog.products:
        d = defs[p.id]
        assert (p.name, p.unit, p.generic) == (d.name, d.unit, d.generic)
        want = "survey" if d.survey else "legacy" if d.legacy else "retailer" if d.retailer else None
        assert p.default_price_basis == want
    if costs.SURVEY.exists() and costs.RETAILER.exists():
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
    assert moved[("soybean", "Endura @ R1 fb R3")] == (82.64, 71.44)
    assert moved[("alfalfa", "Quadris")] == (14.77, 7.2)  # the pricing sheet's 6 fl oz, not 9
    assert moved[("soybean", "Miravis Neo @ R3")] == (27.92, 27.69)  # its trials' 16 fl oz (D48)
    assert moved[("soybean", "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3")][1] == 67.77  # 12 + 13.7
    assert moved[("soybean", "Cobra @ V4/V5 fb Domark @ R3")] == (None, 12.20)
    assert moved[("corn", "Xyway LFR (at planting) fb Topguard EQ (foliar)")][1] == 27.86  # 10.5, not 15.2
    assert len(moved) == 15


def fit_rows(crop: str):
    from pipeline.fit import alfalfa, corn, soybean, soybean_foliar

    module = {"corn": corn, "soybean": soybean, "soybean-foliar": soybean_foliar, "alfalfa": alfalfa}[crop]
    rows = module.fit_rows()
    return rows[0] if isinstance(rows, tuple) else rows


@pytest.mark.parametrize("crop", CROPS)
def test_programs_are_priced_at_the_rate_most_of_their_trials_applied(crop: str) -> None:
    """D48: the benefit is what the trials' rate gave, so the cost is that rate's."""
    if not (ingest.BUILD / crop / "trials.csv").is_file():
        pytest.skip(f"no {crop} trials ingested")
    rows = fit_rows(crop)
    checked = 0
    for p in programs(crop):
        usual = cat.usual_rates(rows.loc[rows["published"] == p["name"], "rates"], len(p["parts"]))
        if usual is None:  # a rate not per acre
            assert p["name"] == "OxiDate 2.0 @ R3"
            continue
        assert [x["rate"] for x in p["parts"]] == usual, p["name"]
        checked += 1
    assert checked >= 4


def test_usual_rates_count_the_rows_by_product() -> None:
    fb = ["10.5 fl oz/A fb 5 fl oz/A"] * 3 + ["15.2 fl oz/A fb 5 fl oz/A"] * 2 + ["1 L/ha fb 5 fl oz/A"]
    assert cat.usual_rates(fb, 2) == [10.5, 5.0]
    assert cat.usual_rates(["6 fl oz/A fb 6 fl oz/A", "12 fl oz/A", "6 fl oz/A"], 1) == [6.0]
    assert cat.usual_rates(["1.5 pt/A"], 1) == [24.0]
    assert cat.usual_rates(["128 fl oz/100 gal"], 1) is None


def test_a_listed_move_that_does_not_happen_is_a_problem(monkeypatch) -> None:
    catalog = load_products()
    monkeypatch.setitem(cat.MOVES, "corn", {**cat.MOVES["corn"], "Tilt (foliar)": cat.Move(3.5, "test")})
    _, bad = cat.cost_moves("corn", programs("corn"), catalog)
    assert bad == ["corn: Tilt (foliar): listed to move 3.23 → 3.5, but costs 3.23"]
    monkeypatch.setitem(cat.MOVES, "corn", {})
    _, bad = cat.cost_moves("corn", programs("corn"), catalog)
    assert "corn: Quilt Xcel (foliar): its default moves 10.5 → 14.27, not listed in MOVES" in bad
    assert len(bad) == 3  # and the two Xyway programs' (D48)


def test_one_price_per_product_across_crops() -> None:
    """A product in several crops has one price per unit: its programs' costs are that price × each crop's
    rate (Miravis Neo at 13.7 fl oz in corn and soybean foliar, 16 in white mold: D48)."""
    catalog = load_products()
    price = catalog.by_id["miravis-neo"].default_price
    for crop, rate in (("corn", 13.7), ("soybean-foliar", 13.7), ("soybean", 16)):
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
    assert p.source == costs.SURVEY_TITLE  # for a user: no column, no arithmetic
    assert "(2 quotes, $8.79–$15.94) ÷ 15" in p.detail and "column 'Affiance 15 fl oz'" in p.detail
    assert p.quotes == {"count": 2, "low": pytest.approx(8.79 / 15), "high": pytest.approx(15.94 / 15)}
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
    assert p.price == pytest.approx(2.70 / 8) and p.basis == "legacy" and "Cobra @ V4/V5" in p.detail
    assert p.source == "The earlier calculator's default (retailer quotes, soybean program costs, 2025)"
    assert p.quotes is None  # no quotes named
    with pytest.raises(cat.CatalogError, match="legacy rate"):
        cat.price(
            cat.Def("cobra", "Cobra", "fl oz", None, legacy=cat.LegacyPrice("soybean", "Cobra @ V4/V5", 6)),
            None,
        )
    none = cat.price(cat.Def("viatude", "Viatude", "fl oz", None, no_price="no price on file"), None)
    assert (none.price, none.basis, none.source, none.detail, none.quotes, none.notes) == (
        None,
        None,
        None,
        None,
        None,
        ["No default price: no price on file."],
    )
    with pytest.raises(cat.CatalogError, match="exactly one"):
        cat.price(
            cat.Def("x", "X", "fl oz", None, no_price="a", legacy=cat.LegacyPrice("corn", "Tilt", 4)), None
        )


@pytest.mark.skipif(not cat.INGREDIENTS.exists(), reason="the ingredient list is in cpn-trial-data")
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
        assert sum(x is not None for x in (d.survey, d.legacy, d.retailer, d.no_price)) == 1, d.id
        assert d.unit in ("fl oz", "oz", APPLICATION)
    no_proxy = {d.id: d for d in cat.PRODUCTS}
    for pid in (
        "topsin-4-5-fl",
        "folicur",
        "chlorothalonil-720",
        "viatude",
        "badge-sc",
        "oxidate-2-0",
    ):
        assert no_proxy[pid].no_price, pid  # D39: no stand-ins
    assert (
        no_proxy["headline"].legacy is not None
    )  # the summary priced Headline SC, not the EC the trials used
    assert no_proxy["endura"].unit == "oz" and no_proxy["badge-sc"].unit == "fl oz"
    assert no_proxy["domark"].retailer  # the maintainer, 2026-12-20


def test_the_files_sources_and_quotes() -> None:
    """Every default price has a short source for a user and a detail for the record; the quotes where known."""
    by = load_products().by_id
    for p in by.values():
        if p.default_price is None:
            continue
        assert p.default_price_source and p.default_price_detail
        assert "column" not in p.default_price_source and "÷" not in p.default_price_source
        assert ".xlsx" not in p.default_price_source
        q = p.default_price_quotes
        if q is not None:
            assert q.low <= p.default_price <= q.high
    assert by["endura"].default_price_quotes.count == 4
    assert by["endura"].default_price_source == "2024–25 U.S. fungicide cost summary"
    domark = by["domark"]
    assert domark.default_price_basis == "retailer"
    assert domark.default_price_source == "Retailer quotes (soybean program costs, 2025)"
    assert application_cost(domark.default_price, 5) == 9.53 and domark.default_price_quotes.count == 2
    cobra = by["cobra"]  # the $153.70 per gal quote set aside (D48)
    assert cobra.default_price_quotes.count == 2 and cobra.default_price_quotes.high < 0.34
    assert application_cost(cobra.default_price, 8) == 2.67 and "$153.70" in cobra.default_price_detail
    assert by["headline"].default_price_quotes is None  # the alfalfa survey's quotes: not read


def test_the_schema_ties_source_and_quotes_to_the_price() -> None:
    base = {"id": "x", "name": "X", "unit": "fl oz"}
    priced = {
        **base,
        "default_price": 1.0,
        "default_price_basis": "retailer",
        "default_price_source": "Quotes",
    }
    Product.model_validate(priced | {"default_price_quotes": {"count": 2, "low": 0.5, "high": 1.5}})
    for bad in (
        {**priced, "default_price_source": None},
        {**base, "default_price": None, "default_price_basis": None, "default_price_detail": "d"},
        priced | {"default_price_quotes": {"count": 2, "low": 2.0, "high": 1.5}},
        priced | {"default_price_quotes": {"count": 0, "low": 1.0, "high": 1.0}},
    ):
        with pytest.raises(ValueError):
            Product.model_validate(bad)


def retailer_workbook(path, rows):
    """A workbook in the retailer workbook's layout ('Product Price Points'): rows of (product, rate, unit,
    [(price, per), …] up to three, the median $/acre)."""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = costs.RETAILER_SHEET
    ws.append(["Product", "Applied Rate", None, "Retailer #1 Rate Raw", *[None] * 17, "Median", "Range"])
    for product, rate, unit, quotes, median in rows:
        row: list = [product, rate, unit] + ["."] * 20
        for (j, k), (v, per) in zip(costs.QUOTE_COLUMNS, quotes, strict=False):
            row[j], row[k] = v, per
        row[costs.MEDIAN_COLUMN] = median
        ws.append(row)
    wb.properties.created = dt.datetime(2025, 4, 25)
    wb.save(path)
    return path


@pytest.fixture(scope="module")
def retailer(tmp_path_factory):
    rows = [
        ("Domark", 5, "floz", [(243.75, "per gal"), (244, "per gal")], 9.53),
        ("Heads Up", 0.5, "oz", [(2400, "per 200 oz")], 6),
        ("Cobra", 8, "floz", [(42.4, "per gal"), (43.14, "per gal"), (153.7, "per gal")], 2.7),
        ("Off", 5, "floz", [(128, "per gal")], 6),
    ]
    return costs.read_retailer(retailer_workbook(tmp_path_factory.mktemp("retail") / "r.xlsx", rows))


def test_a_retailer_price_is_the_quotes_median(retailer) -> None:
    d = cat.Def("domark", "Domark", "fl oz", None, retailer=cat.RetailerPrice("Domark", 5))
    p = cat.price(d, None, retailer=retailer)
    assert p.price == pytest.approx((243.75 + 244) / 2 / 128) and p.basis == "retailer"
    assert p.source == "Retailer quotes (soybean program costs, 2025)" and "row 'Domark'" in p.detail
    assert p.quotes == {"count": 2, "low": 243.75 / 128, "high": 244 / 128}
    up = cat.price(
        cat.Def("heads-up", "Heads Up", APPLICATION, None, retailer=cat.RetailerPrice("Heads Up", 0.5)),
        None,
        retailer=retailer,
    )
    assert up.price == 6.0 and up.quotes == {"count": 1, "low": 6.0, "high": 6.0}  # per application
    with pytest.raises(cat.CatalogError, match="not 4"):
        cat.price(
            cat.Def("domark", "Domark", "fl oz", None, retailer=cat.RetailerPrice("Domark", 4)),
            None,
            retailer=retailer,
        )
    with pytest.raises(cat.CatalogError, match="is in fl oz"):
        cat.price(
            cat.Def("domark", "Domark", "oz", None, retailer=cat.RetailerPrice("Domark", 5)),
            None,
            retailer=retailer,
        )
    with pytest.raises(cat.CatalogError, match="not the workbook's"):  # a misread quote can't pass
        cat.price(
            cat.Def("off", "Off", "fl oz", None, retailer=cat.RetailerPrice("Off", 5)),
            None,
            retailer=retailer,
        )
    with pytest.raises(cat.CatalogError, match="not read"):
        cat.price(d, None)


def test_a_quote_set_aside_is_out_of_the_median_and_the_range(retailer) -> None:
    def price(*aside):
        rp = cat.RetailerPrice("Cobra", 8, set_aside=tuple((q / 128, "a typo") for q in aside))
        return cat.price(cat.Def("cobra", "Cobra", "fl oz", None, retailer=rp), None, retailer=retailer)

    assert price().price == pytest.approx(43.14 / 128)
    p = price(153.7)
    assert p.price == pytest.approx((42.4 + 43.14) / 2 / 128)
    assert p.quotes == {"count": 2, "low": 42.4 / 128, "high": 43.14 / 128}
    assert "set aside: a typo" in p.detail
    with pytest.raises(cat.CatalogError, match="to set aside"):  # the workbook's quote changed
        price(99.0)


def test_a_legacy_price_with_its_quotes(retailer) -> None:
    d = cat.Def(
        "cobra",
        "Cobra",
        "fl oz",
        None,
        legacy=cat.LegacyPrice("soybean", "Cobra @ V4/V5", 8, ("retailer", "Cobra")),
    )
    p = cat.price(d, None, retailer=retailer)
    assert p.price == pytest.approx(2.70 / 8) and p.quotes["count"] == 3
    assert p.quotes["low"] == pytest.approx(42.4 / 128) and p.quotes["high"] == pytest.approx(153.7 / 128)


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
    per_application = [Part(product="oxidate-2-0", rate=1, uses=1), Part(product="domark", rate=5, uses=1)]
    assert cat.rate_problems("H", "128 fl oz/100 gal of spray fb 5 fl oz", per_application, catalog) == []


def test_passes_from_the_parts() -> None:
    assert cat.passes("Delaro Complete @ R3 fb R5", [Part(product="delaro-complete", rate=8, uses=2)]) == 2
    mix = "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3"
    assert cat.tank_mix(mix) and not cat.tank_mix("Generic (azoxystrobin + propiconazole) @ R3")
    assert cat.passes(mix, [Part(product=x, rate=1, uses=1) for x in ("chlorothalonil-720", "folicur")]) == 1
    xyway = [Part(product="xyway-lfr", rate=15.2, uses=1), Part(product="topguard-eq", rate=5, uses=1)]
    assert cat.passes("Xyway LFR (at planting) fb Topguard EQ (foliar)", xyway) == 1  # in furrow: no pass
    assert cat.passes("Xyway LFR (at planting)", xyway[:1]) == 0
    assert cat.uses_problems("X", 2, xyway) == ["X: its parts make 1 sprayer passes, the program 2"]


def test_program_cost_prices_each_application_to_the_cent() -> None:
    parts = [Part(product="a", rate=8, uses=2), Part(product="b", rate=5.7, uses=1)]
    # half a cent rounds up, whatever its binary representation (the summary's Endura and Proline medians)
    assert program_cost(parts, {"a": 33.425 / 8, "b": 26.385 / 5.7}) == round(2 * 33.43 + 26.39, 2)
    assert application_cost(26.384999999999998 / 5.7, 5.7) == 26.39 and application_cost(0.125, 1) == 0.13
    assert application_cost(2.5, 8) == 20.0 and application_cost(1.0, 0.004) == 0.0
    assert program_cost(parts, {"a": 1.0}) is None and program_cost(parts, {"a": 1.0, "b": None}) is None
