"""Label status by disease (D45): the table, and what it does to a ranking with a disease named."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from cpn_roi import labels
from cpn_roi.api import models
from cpn_roi.params import CROPS, load_params
from cpn_roi.service import calculate, is_not_labeled, sweep
from pipeline import labels as build

QUADRIS, TILT, PROLINE = "Quadris (foliar)", "Tilt (foliar)", "Proline (foliar)"


def test_the_published_table_is_the_transcription_and_covers_the_crop() -> None:
    table = labels.load_labels("corn")
    assert table is not None and json.loads((labels.LABELS_DIR / "corn.json").read_text()) == build.content()
    corn = load_params("corn")
    used = {x.product for p in corn.programs for x in p.parts}
    assert labels.problems(table, [d.id for d in corn.diseases], used) == []
    assert labels.problems(table, [d.id for d in corn.diseases], used | {"new"}) == ["no label row for new"]
    # every crop with a disease choice has a table; the others need none
    assert [c for c in CROPS if labels.load_labels(c)] == [c for c in CROPS if load_params(c).diseases]


def test_what_cpns_table_says() -> None:
    """CPN-2011-W, 02/2026, read cell by cell."""
    table = labels.load_labels("corn")
    no = {(p.product, d) for p in table.products for d, s in p.diseases.items() if s == "not_labeled"}
    assert no == {
        ("quadris", "tar-spot"),
        ("tilt", "tar-spot"),
        ("proline", "tar-spot"),
        ("xyway-lfr", "southern-rust"),
    }
    assert {p.product for p in table.products if p.two_ee} == {
        "xyway-lfr",
        "topguard-eq",
        "headline-amp",
        "adastrio",
    }
    assert table.of("veltyma").harvest_restriction == "21 days"


def test_a_two_ee_disease_is_a_labeled_one() -> None:
    row = {
        "product": "x",
        "listed_as": "X",
        "diseases": {"d": "not_labeled"},
        "harvest_restriction": "7 days",
    }
    with pytest.raises(ValidationError, match="2\\(ee\\)"):
        labels.ProductLabel.model_validate({**row, "two_ee": ["d"]})


@pytest.mark.parametrize("klass", ["moderate", "high"])
def test_programs_not_labeled_for_the_disease_come_last_with_the_same_numbers(
    klass: str, monkeypatch
) -> None:
    c = calculate("corn", disease="tar-spot", pressure_class=klass)
    last = [r.program for r in c.results if is_not_labeled(r)]
    assert set(last) == {QUADRIS, TILT, PROLINE}
    assert [r.program for r in c.results[-3:]] == last
    for group in (c.results[:-3], c.results[-3:]):
        nets = [r.economics.net_benefit for r in group]
        assert nets == sorted(nets, reverse=True)
    assert c.results[-3].economics.net_benefit > c.results[0].economics.net_benefit  # why it matters
    monkeypatch.setattr("cpn_roi.service.load_labels", lambda crop: None)
    plain = calculate("corn", disease="tar-spot", pressure_class=klass)
    assert {r.program: r.economics for r in plain.results} == {r.program: r.economics for r in c.results}


def test_a_class_summary_counts_labeled_programs_only() -> None:
    c = calculate("corn", disease="tar-spot")
    by = {s.pressure_class.id: s for s in c.by_pressure_class}
    out = {r.program_id for r in c.results if is_not_labeled(r)}
    for s in by.values():
        assert s.programs == len(c.results) - len(out)
        assert not out & {i for ids in s.pay_groups.values() for i in ids}
    assert sum(c.pay_group_counts.values()) == len(c.results) - len(out)
    only = calculate("corn", disease="tar-spot", programs=sorted(out))
    assert len(only.results) == 3 and only.by_pressure_class[0].programs == 0


def test_pay_groups_never_return_a_program_not_labeled_for_the_disease() -> None:
    every = calculate("corn", disease="tar-spot", pressure_class="high")
    out = [r for r in every.results if is_not_labeled(r)]
    assert any(r.pay_group == "expected_to_pay" for r in out)  # by its dollars alone it would be
    asked = calculate("corn", disease="tar-spot", pressure_class="high", pay_groups=["expected_to_pay"])
    assert asked.results and not any(is_not_labeled(r) for r in asked.results)
    assert len(asked.results) == asked.pay_group_counts["expected_to_pay"]
    sw = sweep("corn", "price", [4.0, 9.0], disease="tar-spot", pay_groups=["expected_to_pay"])
    assert not {r.program_id for c in sw.calculations for r in c.results} & {r.program_id for r in out}


def test_a_program_with_one_labeled_product_keeps_its_place() -> None:
    c = calculate("corn", disease="southern-rust")
    kinds = {r.program: {f.kind for f in r.flags} for r in c.results}
    assert (
        c.results[-1].program == "Xyway LFR (at planting)" and "not_labeled" in kinds[c.results[-1].program]
    )
    both = [p for p, k in kinds.items() if "part_not_labeled" in k]
    assert len(both) == 3 and all(p.startswith("Xyway LFR (at planting) fb") for p in both)


def test_without_a_covered_disease_nothing_changes() -> None:
    for disease in (None, "curvularia-leaf-spot", "gray-leaf-spot"):
        c = calculate("corn", disease=disease)
        nets = [r.economics.net_benefit for r in c.results]
        assert nets == sorted(nets, reverse=True)
        assert not any("label" in f.kind for r in c.results for f in r.flags)


def test_the_note_says_what_was_checked() -> None:
    def note(disease: str | None) -> str:
        return models.roi_response(calculate("corn", disease=disease)).label_note

    assert note(None) == models.LABEL_NOTE
    assert "listed last (CPN-2011-W, 02/2026)" in note("tar-spot")
    assert "does not cover it" in note("curvularia-leaf-spot")
    assert all(models.READ_LABEL in note(d) for d in (None, "tar-spot", "curvularia-leaf-spot"))


def test_the_spec_and_the_sweep_carry_label_status() -> None:
    spec = models.crop_spec("corn")
    by = {p.id: p for p in spec.products}
    assert by["quadris"].not_labeled_for == ["tar-spot"] and by["revytek"].not_labeled_for == []
    assert by["tilt"].harvest_restriction == "30 days" and spec.label_source.publication == "CPN-2011-W"
    foliar = models.crop_spec("soybean-foliar")
    assert foliar.label_source is None and all(p.not_labeled_for is None for p in foliar.products)
    sw = models.sweep_response(sweep("corn", "price", [4.0, 5.0], disease="tar-spot"))
    assert {s.program for s in sw.series if s.not_labeled} == {QUADRIS, TILT, PROLINE}
