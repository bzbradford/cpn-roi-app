from __future__ import annotations

import pytest

from cpn_roi.params import load_params
from cpn_roi.roi import alfalfa_benefit, economics, severity_benefit
from cpn_roi.service import InputError, calculate, sweep, sweep_values


def test_defaults_are_applied_and_listed() -> None:
    calc = calculate("corn")
    params = load_params("corn")
    assert calc.inputs == {name: spec.default for name, spec in params.inputs.items()}
    assert calc.defaults_applied == list(params.inputs)
    assert len(calc.results) == len(params.programs)
    assert calc.probability_basis == "mean_response"


def test_severity_is_a_percentage() -> None:
    calc = calculate("corn", inputs={"severity": 5, "yield": 200, "price": 4.5, "application_cost": 12})
    assert calc.defaults_applied == []
    params = load_params("corn")
    p = params.programs[0]
    r = next(r for r in calc.results if r.program_id == p.id)
    expected = economics(
        severity_benefit(p, 0.05, None),
        crop_yield=200,
        price=4.5,
        total_cost=p.default_cost + 12 * p.applications,
    )
    assert r.economics == expected


def test_results_are_ranked_by_net_benefit() -> None:
    nets = [r.economics.net_benefit for r in calculate("soybean", inputs={"severity": 30}).results]
    assert nets == sorted(nets, reverse=True)


def test_cost_overrides_and_left_out_programs() -> None:
    params = load_params("soybean")
    a, b = params.programs[0].id, params.programs[1].id
    calc = calculate("soybean", costs={a: 5.0, b: None})
    assert b in calc.left_out
    assert b not in {r.program_id for r in calc.results}
    ra = next(r for r in calc.results if r.program_id == a)
    assert ra.cost_source == "user"
    assert ra.total_cost == pytest.approx(5.0 + 10 * params.programs[0].applications)


def test_program_subset_keeps_each_once() -> None:
    ids = [p.id for p in load_params("corn").programs[:3]]
    calc = calculate("corn", programs=[ids[0], ids[1], ids[0]])
    assert sorted(r.program_id for r in calc.results) == sorted(ids[:2])


def test_alfalfa_cutting_interval_selects_the_40_day_term() -> None:
    params = load_params("alfalfa")
    p = params.programs[0]
    calc = calculate(
        "alfalfa", inputs={"cutting_interval": 40, "rfq": 175, "defoliation": 20}, programs=[p.id]
    )
    expected = economics(
        alfalfa_benefit(p, rfq=175, defoliation=20, duration_40=True),
        crop_yield=1,
        price=150,
        total_cost=p.default_cost + 10 * p.applications,
    )
    assert calc.results[0].economics == expected
    assert calc.probability_basis == "field"


@pytest.mark.parametrize(
    ("kwargs", "key"),
    [
        ({"inputs": {"severity": 51}}, "inputs.severity"),
        ({"inputs": {"moisture": 1}}, "inputs.moisture"),
        ({"costs": {999: 1.0}}, "costs.999"),
        ({"costs": {1: -1.0}}, "costs.1"),
        ({"programs": [999]}, "programs.999"),
        ({"level": 0.3}, "level"),
    ],
)
def test_invalid_requests_name_the_problem(kwargs: dict, key: str) -> None:
    with pytest.raises(InputError) as e:
        calculate("corn", **kwargs)
    assert key in e.value.problems


def test_choice_only_input_rejects_other_values() -> None:
    with pytest.raises(InputError) as e:
        calculate("alfalfa", inputs={"cutting_interval": 35})
    assert "one of 30, 40" in e.value.problems["inputs.cutting_interval"]


def test_unknown_crop() -> None:
    with pytest.raises(InputError):
        calculate("wheat")


def test_sweep_values_are_round_and_span_the_range() -> None:
    corn = load_params("corn").inputs
    assert sweep_values(corn["severity"]) == [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50]
    price = sweep_values(corn["price"])
    assert price[0] == corn["price"].min and price[-1] == corn["price"].max and price[1:3] == [0.5, 1]
    assert sweep_values(load_params("alfalfa").inputs["cutting_interval"]) == [30, 40]


def test_sweep_repeats_calculate_with_one_input_varied() -> None:
    sw = sweep("soybean", "price", [12, 8, 12], inputs={"price": 1, "severity": 30})
    assert sw.values == [8, 12]  # sorted, duplicates dropped
    assert [c.inputs["price"] for c in sw.calculations] == [8, 12]
    assert sw.calculations[1] == calculate("soybean", {"price": 12, "severity": 30})


@pytest.mark.parametrize(
    ("args", "key"),
    [
        (("corn", "rfq"), "vary"),
        (("corn", "severity", []), "values"),
        (("corn", "severity", [51]), "values.0"),
    ],
)
def test_sweep_rejects_bad_requests(args: tuple, key: str) -> None:
    with pytest.raises(InputError) as e:
        sweep(*args)
    assert key in e.value.problems
