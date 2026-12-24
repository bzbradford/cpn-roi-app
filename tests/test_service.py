from __future__ import annotations

import json
import math
from dataclasses import replace
from itertools import pairwise

import pytest

from cpn_roi import service
from cpn_roi.params import CROPS, PARAMS_DIR, load_params, parse_params
from cpn_roi.products import application_cost, default_prices, load_products, program_cost
from cpn_roi.roi import benefit, economics, expected_benefit
from cpn_roi.service import InputError, calculate, pay_group, sweep, sweep_values


@pytest.fixture
def edited(monkeypatch: pytest.MonkeyPatch):
    """Serve an edited copy of a crop's parameter file to the service: `edited(crop, change)`."""

    def use(crop: str, change) -> None:
        data = json.loads((PARAMS_DIR / f"{crop}.json").read_text())
        change(data)
        params = parse_params(data)
        monkeypatch.setattr(service, "load_params", lambda c: params if c == crop else load_params(c))

    return use


def dc(p) -> float | None:
    """A program's default product cost at the catalog's default prices (D41)."""
    return program_cost(p.parts, default_prices(load_products()))


def test_defaults_are_applied_and_listed() -> None:
    calc = calculate("corn")
    params = load_params("corn")
    assert calc.inputs == {name: spec.default for name, spec in params.inputs.items()}
    assert calc.defaults_applied == list(params.inputs)
    assert calc.probability_basis == "field"
    klass = params.pressure_class(params.default_pressure_class)
    for r in calc.results:  # each program's: the root mean square over the class's severities (D30)
        p = next(x for x in params.programs if x.id == r.program_id)
        nodes = [
            benefit(params.form, p, {**calc.inputs, "severity": s}, params.field_sd) for s in klass.severities
        ]
        assert r.field_sd == pytest.approx((sum(n.field_sd**2 for n in nodes) / len(nodes)) ** 0.5)
    assert calc.field_sd == pytest.approx(
        (sum(r.field_sd**2 for r in calc.results) / len(calc.results)) ** 0.5
    )
    assert calc.severity_given_as == "default"
    assert calc.pressure_class is not None and calc.pressure_class.id == params.default_pressure_class
    assert {r.program_id for r in calc.results} | {x.program_id for x in calc.left_out} == {
        p.id for p in params.programs
    }


def test_results_are_the_core_on_the_published_parameters() -> None:
    inputs = {"severity": 5, "yield": 200, "price": 4.5, "application_cost": 12}
    calc = calculate("corn", inputs=inputs)
    assert calc.defaults_applied == [] and calc.severity_given_as == "value" and calc.pressure_class is None
    params = load_params("corn")
    p = next(p for p in params.programs if dc(p) is not None)
    r = next(r for r in calc.results if r.program_id == p.id)
    assert dc(p) is not None
    expected = economics(
        benefit(params.form, p, inputs, params.field_sd),
        crop_yield=200,
        price=4.5,
        total_cost=dc(p) + 12 * p.applications,
    )
    assert r.economics == expected


def test_a_pressure_class_averages_over_its_trials() -> None:
    """D21: a class stands for its trials: the mean of the predictions at their severities, the chance the
    mean of their chances; the inputs echo its representative (median) severity."""
    from statistics import NormalDist

    from cpn_roi.roi import terms

    params = load_params("corn")
    c = params.pressure_classes[-1]
    by_class = calculate("corn", pressure_class=c.id)
    assert by_class.inputs["severity"] == c.representative_severity
    assert by_class.severity_given_as == "pressure_class" and by_class.pressure_class == c
    assert "severity" not in by_class.defaults_applied
    r = by_class.results[0]
    p = next(x for x in params.programs if x.id == r.program_id)
    base = dict(by_class.inputs)
    nodes = [benefit(params.form, p, {**base, "severity": s}, params.field_sd) for s in c.severities]
    # the expected benefit per node: its mean, or on the log scale its lognormal mean (D37)
    mean = sum(expected_benefit(n) for n in nodes) / len(nodes)
    assert r.economics.yield_benefit == pytest.approx(base["yield"] * mean)
    threshold = r.total_cost / (base["yield"] * base["price"])
    if params.form.scale == "log":  # the same event on the log scale
        threshold = math.log1p(threshold)
    chance = sum(
        1 - NormalDist(n.mean, (n.se**2 + n.field_sd**2) ** 0.5).cdf(threshold) for n in nodes
    ) / len(nodes)
    assert r.economics.breakeven_probability == pytest.approx(chance, abs=1e-9)
    # the mean design gives the class's mean benefit (linear in the coefficients)
    xs = [terms(params.form, p.theta, {**base, "severity": s}) for s in c.severities]
    xbar = [sum(col) / len(xs) for col in zip(*xs, strict=True)]
    assert sum(b * v for b, v in zip(p.coefficients.values(), xbar, strict=True)) == pytest.approx(
        sum(n.mean for n in nodes) / len(nodes)
    )


def test_thin_flag_counts_the_programs_trials_in_the_class() -> None:
    """D21 (review B I8): a program with few trials in the class used is flagged, whatever its total."""
    params = load_params("corn")
    for c in params.pressure_classes:
        calc = calculate("corn", pressure_class=c.id)
        for r in calc.results:
            p = next(x for x in params.programs if x.id == r.program_id)
            few = p.data.class_trials.get(c.id, 99) < (params.class_thin_below or 0)
            assert r.thin == (p.data.thin or few)
            assert any(f.kind == "thin_data" for f in r.flags) == r.thin


def test_class_and_severity_together_are_refused() -> None:
    with pytest.raises(InputError) as e:
        calculate("corn", inputs={"severity": 3}, pressure_class="low")
    assert "not both" in e.value.problems["pressure_class"]
    with pytest.raises(InputError) as e:
        calculate("corn", pressure_class="extreme")
    assert "unknown class" in e.value.problems["pressure_class"]


def test_alfalfa_classes_set_defoliation() -> None:
    params = load_params("alfalfa")
    c = params.pressure_classes[0]
    calc = calculate("alfalfa", pressure_class=c.id)
    assert calc.severity_input == "defoliation"
    assert calc.inputs["defoliation"] == c.representative_severity


def test_results_are_ranked_by_net_benefit() -> None:
    nets = [r.economics.net_benefit for r in calculate("soybean", inputs={"severity": 30}).results]
    assert nets == sorted(nets, reverse=True)


def test_inputs_outside_a_programs_trials_are_flagged(edited) -> None:
    def narrow(d: dict) -> None:
        d["programs"][0]["observed_ranges"]["severity"] = {"min": 2.0, "max": 10.0}
        d["programs"][0]["observed_ranges"]["yield"] = {"min": 150.0, "max": 250.0}

    edited("corn", narrow)
    pid = load_params("corn").programs[0].id
    calc = service.calculate("corn", inputs={"severity": 20, "yield": 200}, programs=[pid])
    flags = calc.results[0].flags
    out = [f for f in flags if f.kind == "outside_observed_range"]
    assert [(f.input, f.value, f.observed_min, f.observed_max) for f in out] == [("severity", 20, 2.0, 10.0)]
    assert "outside this program's trials" in out[0].message
    inside = service.calculate("corn", inputs={"severity": 5, "yield": 200}, programs=[pid])
    assert not [f for f in inside.results[0].flags if f.kind == "outside_observed_range"]


def test_thin_programs_are_flagged(edited) -> None:
    def thin(d: dict) -> None:
        d["programs"][0]["data"]["trials"] = 6
        d["programs"][0]["data"]["thin"] = True

    edited("corn", thin)
    r = service.calculate("corn", programs=[load_params("corn").programs[0].id]).results[0]
    assert r.thin and r.trials == 6
    assert [f.kind for f in r.flags if f.kind == "thin_data"] == ["thin_data"]


def test_a_program_without_a_default_price_needs_one() -> None:
    by = {p.name: p for p in load_params("soybean-foliar").programs}
    p = by["Viatude @ R3"]
    calc = service.calculate("soybean-foliar", programs=[p.id])
    assert calc.results == []
    (lo,) = calc.left_out
    assert (lo.program_id, lo.reason, lo.products) == (p.id, "no_default_cost", ["viatude"])
    assert "Viatude" in lo.message
    given = service.calculate("soybean-foliar", programs=[p.id], product_prices={"viatude": 1.25})
    (r,) = given.results
    assert r.product_cost == 20.0 and r.cost_source == "user" and r.product_cost_from == "parts"
    assert given.left_out == []
    by_cost = service.calculate("soybean-foliar", programs=[p.id], costs={p.id: 12.5})
    assert by_cost.results[0].product_cost == 12.5 and by_cost.results[0].product_cost_from == "override"


def test_cost_overrides_and_left_out_programs() -> None:
    params = load_params("soybean")
    priced = [p for p in params.programs if dc(p) is not None]
    a, b = priced[0], priced[1]
    calc = calculate("soybean", costs={a.id: 5.0, b.id: None})
    assert (b.id, "cost_null") in {(x.program_id, x.reason) for x in calc.left_out}
    assert b.id not in {r.program_id for r in calc.results}
    ra = next(r for r in calc.results if r.program_id == a.id)
    assert ra.cost_source == "user"
    assert ra.total_cost == pytest.approx(5.0 + 10 * a.applications)


def test_by_pressure_class_is_the_calculation_at_each_class() -> None:
    params = load_params("corn")
    ids = [p.id for p in params.programs if dc(p) is not None][:5]
    costs = {ids[0]: 1.0, ids[1]: None}
    calc = calculate("corn", inputs={"yield": 220, "severity": 3.3}, costs=costs, programs=ids)
    assert [c.pressure_class.id for c in calc.by_pressure_class] == [k.id for k in params.pressure_classes]
    for c in calc.by_pressure_class:
        at = calculate(
            "corn", inputs={"yield": 220}, costs=costs, programs=ids, pressure_class=c.pressure_class.id
        )
        assert c.severity == c.pressure_class.representative_severity == at.inputs["severity"]
        assert c.programs == len(at.results) == len(ids) - 1  # the one with a null cost left out
        assert {g: len(ids) for g, ids in c.pay_groups.items()} == at.pay_group_counts
        # each result is in its own group, in the results' order
        assert [i for ids in c.pay_groups.values() for i in ids] == [r.program_id for r in at.results]
        assert at.by_pressure_class == calc.by_pressure_class  # the same wherever the severity is set


def test_by_pressure_class_without_programs_and_in_sweeps() -> None:
    unpriced = [p.id for p in load_params("soybean").programs if dc(p) is None]
    calc = calculate("soybean", programs=unpriced)
    assert calc.by_pressure_class and all(
        c.programs == 0 and not any(c.pay_groups.values()) for c in calc.by_pressure_class
    )
    assert all(c.by_pressure_class == [] for c in sweep("corn", "price", [4, 5]).calculations)


@pytest.mark.parametrize(
    ("net", "group"),
    [
        (3.01, "expected_to_pay"),
        (3.0051, "expected_to_pay"),  # served as 3.01
        (3.0049, "about_breakeven"),  # served as 3.00
        (3.0, "about_breakeven"),
        (0.0, "about_breakeven"),
        (-3.0, "about_breakeven"),
        (-3.0049, "about_breakeven"),
        (-3.0051, "not_expected_to_pay"),
        (-3.01, "not_expected_to_pay"),
    ],
)
def test_the_group_is_decided_on_the_net_benefit_served(net: float, group: str) -> None:
    assert service.BREAKEVEN_BAND == 3.0
    assert pay_group(net) == group == pay_group(round(net, 2))


def test_pay_groups_return_only_their_programs_and_count_every_one() -> None:
    every = calculate("corn")
    assert every.pay_groups is None and sum(every.pay_group_counts.values()) == len(every.results)
    assert all(every.pay_group_counts.values())  # the defaults have all three
    paying = calculate("corn", pay_groups=["expected_to_pay"])
    assert paying.results == [r for r in every.results if r.pay_group == "expected_to_pay"]
    same = replace(paying, results=every.results, pay_groups=None)
    assert same == every  # the counts, the classes, the field SD and the programs left out are the same
    asked = ["not_expected_to_pay", "expected_to_pay", "expected_to_pay"]
    two = calculate("corn", pay_groups=asked)
    assert two.pay_groups == ["expected_to_pay", "not_expected_to_pay"]
    assert [r for r in every.results if r.pay_group != "about_breakeven"] == two.results


def test_pay_groups_narrow_a_selection_and_may_leave_nothing() -> None:
    losing = [r.program_id for r in calculate("corn").results if r.pay_group == "not_expected_to_pay"][:3]
    calc = calculate("corn", programs=losing, pay_groups=["expected_to_pay"])
    assert calc.results == [] and calc.pay_groups == ["expected_to_pay"]
    assert calc.pay_group_counts == {"expected_to_pay": 0, "about_breakeven": 0, "not_expected_to_pay": 3}


@pytest.mark.parametrize("asked", [["best"], ["expected_to_pay", "best"], []])
def test_unknown_or_no_pay_groups_are_refused(asked: list[str]) -> None:
    for run in (
        lambda: calculate("corn", pay_groups=asked),
        lambda: sweep("corn", "price", pay_groups=asked),
    ):
        with pytest.raises(InputError) as e:
            run()
        assert "expected_to_pay, about_breakeven" in e.value.problems["pay_groups"]


def test_a_sweep_keeps_the_programs_in_the_groups_at_any_value() -> None:
    values = [3.0, 5.0, 7.0]
    every = sweep("corn", "price", values)
    paying = sweep("corn", "price", values, pay_groups=["expected_to_pay"])
    ever = {r.program_id for c in every.calculations for r in c.results if r.pay_group == "expected_to_pay"}
    assert 0 < len(ever) < len(every.calculations[0].results)
    for a, b in zip(every.calculations, paying.calculations, strict=True):
        assert b.results == [r for r in a.results if r.program_id in ever]
        assert b.pay_group_counts == a.pay_group_counts


def test_program_subset_keeps_each_once() -> None:
    ids = [p.id for p in load_params("corn").programs if dc(p) is not None][:3]
    calc = calculate("corn", programs=[ids[0], ids[1], ids[0]])
    assert sorted(r.program_id for r in calc.results) == sorted(ids[:2])


def test_alfalfa_cutting_interval_selects_the_40_day_term() -> None:
    params = load_params("alfalfa")
    p = params.programs[0]
    assert dc(p) is not None
    inputs = {"cutting_interval": 40, "defoliation": 20}
    calc = calculate("alfalfa", inputs=inputs, programs=[p.id])
    expected = economics(
        benefit(
            params.form, p, {**{k: v.default for k, v in params.inputs.items()}, **inputs}, params.field_sd
        ),
        crop_yield=1,
        price=150,
        total_cost=dc(p) + 10 * p.applications,
    )
    assert calc.results[0].economics == expected
    at30 = calculate("alfalfa", inputs={**inputs, "cutting_interval": 30}, programs=[p.id])
    d40 = p.coefficients["duration_40"]
    assert calc.results[0].economics.net_benefit - at30.results[0].economics.net_benefit == pytest.approx(
        150 * d40
    )


@pytest.mark.parametrize(
    ("kwargs", "key"),
    [
        ({"inputs": {"severity": 51}}, "inputs.severity"),
        ({"inputs": {"moisture": 1}}, "inputs.moisture"),
        ({"costs": {999: 1.0}}, "costs.999"),
        ({"costs": {1: -1.0}}, "costs.1"),
        ({"programs": [999]}, "programs.999"),
        ({"level": 0.3}, "level"),
        ({"product_prices": {"no-such-product": 1.0}}, "product_prices.no-such-product"),
        ({"product_prices": {"adastrio": -1.0}}, "product_prices.adastrio"),
        ({"default_price_change": 25.5}, "default_price_change"),
        ({"default_price_change": -26}, "default_price_change"),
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
    assert sweep_values(corn["severity"]) == [0, 2.5, 5, 7.5, 10, 12.5, 15, 17.5, 20, 22.5, 25, 27.5, 30, 32.5,
                                              35, 37.5, 40, 42.5, 45, 47.5, 50]  # fmt: skip
    price = sweep_values(corn["price"])
    assert price[0] == corn["price"].min and price[-1] == corn["price"].max and price[1:3] == [0.5, 1]
    assert sweep_values(load_params("alfalfa").inputs["cutting_interval"]) == [30, 40]


def test_sweep_repeats_calculate_with_one_input_varied() -> None:
    sw = sweep("soybean", "price", [12, 8, 12], inputs={"price": 1, "severity": 30})
    assert sw.values == [8, 12]  # sorted, duplicates dropped
    assert [c.inputs["price"] for c in sw.calculations] == [8, 12]
    assert sw.calculations[1] == calculate("soybean", {"price": 12, "severity": 30}, by_class=False)


def test_sweep_keeps_a_class_unless_it_varies_severity() -> None:
    c = load_params("corn").pressure_classes[-1]
    by_price = sweep("corn", "price", [4, 5], pressure_class=c.id)
    assert all(x.inputs["severity"] == c.representative_severity for x in by_price.calculations)
    by_severity = sweep("corn", "severity", [1, 2], pressure_class=c.id)
    assert [x.inputs["severity"] for x in by_severity.calculations] == [1, 2]
    assert all(x.pressure_class is None for x in by_severity.calculations)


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


def with_diseases(data: dict) -> None:
    """A corn file with two hand-made diseases (D27): θ for each, and few trials of the second for one."""
    data["diseases"] = [
        {"id": "rust", "name": "Rust", "theta_key": "severity:rust"},
        {"id": "spot", "name": "Spot", "theta_key": "severity:spot"},
    ]
    data["disease_theta"] = "severity"
    data["disease_thin_below"] = 5
    for i, p in enumerate(data["programs"]):
        th, se = p["theta"]["severity"], p["theta_se"]["severity"]
        p["theta"] |= {"severity:rust": th / 2, "severity:spot": min(0.99, th * 1.4)}
        p["theta_se"] |= {"severity:rust": se, "severity:spot": se * 2}
        zero = [0.0] * len(p["theta_gradient"]["severity"])
        p["theta_gradient"] |= {"severity:rust": zero, "severity:spot": zero}
        p["data"]["disease_trials"] = {"rust": 12, "spot": 2 if i == 0 else 8}


def test_a_named_disease_uses_its_theta(edited) -> None:
    edited("corn", with_diseases)
    base = calculate("corn", inputs={"severity": 20})
    rust = calculate("corn", inputs={"severity": 20}, disease="Rust")
    spot = calculate("corn", inputs={"severity": 20}, disease="spot")
    assert base.disease is None and rust.disease.id == "rust"
    by = {r.program_id: r for r in base.results}
    for r in rust.results:  # better control of rust → more yield preserved, worse of spot → less
        assert r.economics.yield_benefit > by[r.program_id].economics.yield_benefit
    for r in spot.results:
        assert r.economics.yield_benefit < by[r.program_id].economics.yield_benefit
    first = load_params("corn").programs[0].id
    assert [f.kind for f in next(r for r in spot.results if r.program_id == first).flags].count(
        "thin_disease_data"
    ) == 1
    assert not any(f.kind == "thin_disease_data" for r in rust.results for f in r.flags)
    assert calculate("corn", inputs={"severity": 20}, disease="unknown").results == base.results


def test_for_disease_swaps_theta_and_its_uncertainty(edited) -> None:
    edited("corn", with_diseases)
    params = service.load_params("corn")
    p = params.programs[0]
    q = service.for_disease(params, p, params.diseases[1])
    assert q.theta["severity"] == p.theta["severity:spot"] and q.theta["severity:spot"] == p.theta["severity"]
    assert q.theta_se["severity"] == p.theta_se["severity:spot"]
    assert q.theta_gradient["severity:spot"] == p.theta_gradient["severity"]
    assert service.for_disease(params, p, None) is p


def test_unknown_disease_is_an_input_error(edited) -> None:
    with pytest.raises(InputError) as e:
        calculate("soybean", disease="rust")
    assert e.value.problems == {"disease": "this crop has no disease choice"}
    edited("corn", with_diseases)
    with pytest.raises(InputError) as e:
        calculate("corn", disease="rootworm")
    assert "unknown, rust, spot" in e.value.problems["disease"]
    sw = sweep("corn", "severity", values=[5, 20], disease="rust")
    assert all(c.disease is not None and c.disease.id == "rust" for c in sw.calculations)


# Random slopes by site (D30)


def with_slope(data: dict, v: float | None = 0.5) -> None:
    """Corn with a random slope over sites on its disease term (v None: without one)."""
    for t in data["form"]["terms"]:
        t.pop("field_variance", None)
        if t["name"] == "disease_diff" and v is not None:
            t["field_variance"] = v


def without_slope(data: dict) -> None:
    with_slope(data, None)


def test_files_without_field_variance_load_and_evaluate_as_before() -> None:
    for crop in ("soybean", "soybean-foliar", "alfalfa"):
        params = load_params(crop)
        assert all(t.field_variance is None for t in params.form.terms)
        calc = calculate(crop)
        sd = params.field_sd
        sev = calc.inputs[sd.input]
        klass = calc.pressure_class
        severities = klass.severities if klass is not None and klass.severities else [sev]
        want = (sum(sd.at(s) ** 2 for s in severities) / len(severities)) ** 0.5
        assert calc.field_sd == pytest.approx(want, rel=1e-12)
        assert all(r.field_sd == pytest.approx(want, rel=1e-12) for r in calc.results)


def test_a_random_slope_widens_each_programs_field_sd(edited) -> None:
    from statistics import NormalDist

    from cpn_roi.roi import terms

    inputs = {"severity": 20, "yield": 200, "price": 4.5, "application_cost": 12}
    edited("corn", without_slope)
    plain = calculate("corn", inputs=inputs)
    edited("corn", with_slope)
    params = service.load_params("corn")
    sloped = calculate("corn", inputs=inputs)
    by = {r.program_id: r for r in plain.results}
    sigma = params.field_sd.at(20)
    i = params.form.names.index("disease_diff")
    for r in sloped.results:
        p = next(x for x in params.programs if x.id == r.program_id)
        x = terms(params.form, p.theta, inputs)[i]
        assert r.field_sd == pytest.approx((sigma**2 + 0.5 * x**2) ** 0.5)
        b = benefit(params.form, p, inputs, params.field_sd)
        sd = (b.se**2 + r.field_sd**2) ** 0.5
        thr = r.total_cost / (200 * 4.5)
        log = params.form.scale == "log"
        chance = 1 - NormalDist(b.mean, sd).cdf(math.log1p(thr) if log else thr)
        assert r.economics.breakeven_probability == pytest.approx(chance, abs=1e-12)
        # the expected benefit: unchanged by the slope on the proportion scale; on the log scale the lognormal
        # mean carries the wider field variance (D37)
        want = expected_benefit(replace(b, field_sd=r.field_sd)) * 200
        assert r.economics.yield_benefit == pytest.approx(want, rel=1e-12)
        if not log:
            assert r.economics.yield_benefit == by[r.program_id].economics.yield_benefit
        assert by[r.program_id].field_sd == pytest.approx(sigma)
    assert sloped.field_sd == pytest.approx(
        (sum(r.field_sd**2 for r in sloped.results) / len(sloped.results)) ** 0.5
    )
    assert sloped.field_sd > plain.field_sd


def test_the_crop_spec_field_sd_includes_the_slopes() -> None:
    from cpn_roi.api.models import field_sd_out

    data = json.loads((PARAMS_DIR / "corn.json").read_text())
    without_slope(data)
    params = parse_params(data)
    with_slope(data)
    sloped = parse_params(data)
    a, b = field_sd_out(params), field_sd_out(sloped)
    assert a is not None and b is not None
    assert b.at_zero == pytest.approx(a.at_zero)  # no disease: the disease term is 0
    top = params.pressure_classes[-1].id
    assert b.by_class[top] > a.by_class[top]
    assert "disease_diff" in b.expression and "disease_diff" not in a.expression


@pytest.mark.parametrize("crop", ["corn", "soybean-foliar"])
def test_log_scale_results_are_the_core_on_the_published_parameters(crop: str) -> None:
    """The closed form (D8, D9, D37) on each log-scale crop's published file: every priced program's result
    is `roi.economics` of its `roi.benefit` at the inputs, and the lognormal mean exceeds e^η − 1."""
    params = load_params(crop)
    assert params.form.scale == "log"
    inputs = {k: v.default for k, v in params.inputs.items()} | {params.severity_input: 12.0}
    calc = calculate(crop, inputs=inputs)
    assert calc.results and calc.pressure_class is None
    for r in calc.results:
        p = next(x for x in params.programs if x.id == r.program_id)
        assert dc(p) is not None
        b = benefit(params.form, p, inputs, params.field_sd)
        assert r.economics == economics(
            b,
            crop_yield=inputs["yield"],
            price=inputs["price"],
            total_cost=dc(p) + inputs["application_cost"] * p.applications,
        )
        assert expected_benefit(b) > math.expm1(b.mean)


def test_soybean_foliar_defaults_and_costs() -> None:
    """D39: 55 bu/acre, $12/bu, $10 per application, the moderate class; survey costs or null, never 0."""
    params = load_params("soybean-foliar")
    assert params.name == "Soybean: foliar diseases"
    assert {k: params.inputs[k].default for k in ("yield", "price", "application_cost")} == {
        "yield": 55,
        "price": 12,
        "application_cost": 10,
    }
    assert params.inputs["yield"].max == 100 and params.default_pressure_class == "moderate"
    assert [c.id for c in params.pressure_classes] == ["none-or-trace", "low", "moderate", "high"]
    by = {p.name: p for p in params.programs}
    assert sorted(p.id for p in params.programs) == list(range(1, len(params.programs) + 1))
    for p in params.programs:
        assert dc(p) is None or dc(p) > 0
    unpriced = {n for n, p in by.items() if dc(p) is None}
    assert unpriced == {
        "Viatude @ R3",
        "Badge SC @ R3",
        "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3",
        "Topsin 4.5 FL @ R3",
        "OxiDate 2.0 @ R3",
    }
    assert by["OxiDate 2.0 @ R3"].data.thin and "100 gal" in by["OxiDate 2.0 @ R3"].rate
    assert by["Delaro Complete @ R3 fb R5"].applications == 2
    calc = calculate("soybean-foliar")
    assert {x.program_id for x in calc.left_out} == {by[n].id for n in unpriced}


# ── product prices (D40, D41) ──


def test_at_the_defaults_each_program_is_priced_from_its_parts() -> None:
    catalog = load_products()
    for crop in CROPS:
        calc = calculate(crop)
        params = load_params(crop)
        by = {p.id: p for p in params.programs}
        assert calc.products_version == catalog.version and calc.default_price_change == 0
        for r in calc.results:
            p = by[r.program_id]
            assert r.product_cost == dc(p) and r.cost_source == "default" and r.product_cost_from == "parts"
            assert [(x.product, x.rate, x.uses) for x in r.parts] == [
                (x.product, x.rate, x.uses) for x in p.parts
            ]
            for x in r.parts:
                assert x.application_cost == application_cost(catalog.by_id[x.product].default_price, x.rate)
            assert r.product_cost == pytest.approx(sum(x.uses * x.application_cost for x in r.parts))
        for lo in calc.left_out:
            assert lo.reason == "no_default_cost" and lo.products
            assert all(catalog.by_id[x].default_price is None for x in lo.products)
        # the echo: the crop's products, branded A–Z then generics, at their default prices
        assert [x.product for x in calc.prices] == [
            x.id for x in sorted(
                (catalog.by_id[i] for i in {pt.product for p in params.programs for pt in p.parts}),
                key=lambda x: (x.generic is not None, x.name.casefold()),
            )
        ]  # fmt: skip
        assert all(x.source == "default" and x.price == x.default_price for x in calc.prices)


def test_a_price_reaches_every_program_that_uses_it_in_every_crop() -> None:
    """Miravis Neo is in corn and soybean foliar at 13.7 fl oz, and in white mold at 16 alone and 13.7 after
    fluazinam (D48): one price, each program at its own rate."""
    prices = {"miravis-neo": 2.0}
    want = {"corn": {"Miravis Neo (foliar)": 27.40}, "soybean-foliar": {"Miravis Neo @ R3": 27.40},
            "soybean": {"Miravis Neo @ R3": 32.0,
                        "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3": 44.06 + 27.40}}  # fmt: skip
    for crop, programs in want.items():
        calc = calculate(crop, product_prices=prices)
        got = {r.program: r for r in calc.results}
        for name, cost in programs.items():
            assert got[name].product_cost == pytest.approx(cost) and got[name].cost_source == "user"
        others = [r for r in calc.results if r.program not in programs]
        assert others and all(r.cost_source == "default" for r in others)
        (mn,) = [x for x in calc.prices if x.product == "miravis-neo"]
        assert mn.price == 2.0 and mn.source == "user"
        assert mn.application_cost == (32.0 if crop == "soybean" else 27.4)


def test_a_null_price_leaves_out_every_program_that_uses_it() -> None:
    for crop, names in {
        "corn": {"Xyway LFR (at planting)", "Xyway LFR (at planting) fb Topguard EQ (foliar)",
                 "Xyway LFR (at planting) fb Lucento (foliar)", "Xyway LFR (at planting) fb Trivapro (foliar)"},
    }.items():  # fmt: skip
        calc = calculate(crop, product_prices={"xyway-lfr": None})
        out = {x.program: x for x in calc.left_out}
        assert set(out) == names
        assert all(x.reason == "price_null" and x.products == ["xyway-lfr"] for x in out.values())
        assert all("Xyway LFR" in x.message for x in out.values())
        assert not names & {r.program for r in calc.results}
    # a product with no default named with a null price of another: the null is the reason, both named
    sf = calculate("soybean-foliar", product_prices={"folicur": None})
    (mix,) = [x for x in sf.left_out if "Folicur" in x.program]
    assert mix.reason == "price_null" and mix.products == ["folicur", "chlorothalonil-720", "topsin-4-5-fl"]
    assert mix.products_cleared == ["folicur"]
    assert mix.products_without_default == ["chlorothalonil-720", "topsin-4-5-fl"]
    assert mix.message.startswith(
        "The price of Folicur was cleared; chlorothalonil 720 (Echo/Equus) and Topsin 4.5 FL have no default "
        "prices: give their prices"
    )
    # two cleared: one sentence, plural
    two = calculate(
        "soybean-foliar", product_prices={"folicur": None, "chlorothalonil-720": None, "topsin-4-5-fl": 1}
    )
    (mix,) = [x for x in two.left_out if "Folicur" in x.program]
    assert set(mix.products_cleared) == {"folicur", "chlorothalonil-720"}
    assert mix.products_without_default == []
    assert " and " in mix.message and "were cleared:" in mix.message and "their prices" in mix.message


def test_the_adjustment_moves_the_defaults_not_the_prices_given() -> None:
    base = {r.program: r for r in calculate("corn").results}
    up = calculate("corn", default_price_change=10, product_prices={"trivapro": 1.0})
    got = {r.program: r for r in up.results}
    assert up.default_price_change == 10
    catalog = load_products().by_id
    for name, r in got.items():
        if name in ("Trivapro (foliar)", "Xyway LFR (at planting) fb Trivapro (foliar)"):
            continue
        assert r.product_cost == pytest.approx(
            sum(x.uses * application_cost(catalog[x.product].default_price * 1.1, x.rate) for x in r.parts)
        )
        assert r.product_cost == pytest.approx(base[name].product_cost * 1.1, abs=0.02)
        assert r.cost_source == "default"
    assert got["Trivapro (foliar)"].product_cost == 13.70  # given: not moved
    assert got["Xyway LFR (at planting) fb Trivapro (foliar)"].product_cost == pytest.approx(
        application_cost(catalog["xyway-lfr"].default_price * 1.1, 15.2) + 13.70
    )
    tri = next(x for x in up.prices if x.product == "trivapro")
    assert (tri.price, tri.source) == (1.0, "user")
    lu = next(x for x in up.prices if x.product == "lucento")
    assert lu.price == pytest.approx(lu.default_price * 1.1) and lu.source == "default"
    down = calculate("corn", default_price_change=-10)
    assert {r.program: r.product_cost for r in down.results}["Adastrio (foliar)"] == 18.0
    edge = calculate("corn", default_price_change=-25)  # the limit, ±25% (D41, 2026-12-20)
    assert {r.program: r.product_cost for r in edge.results}["Adastrio (foliar)"] == 15.0


def test_the_program_override_wins_and_is_noted() -> None:
    by = {p.name: p for p in load_params("corn").programs}
    p = by["Xyway LFR (at planting) fb Lucento (foliar)"]
    calc = calculate("corn", costs={p.id: 30.0}, product_prices={"lucento": 5.0})
    r = next(r for r in calc.results if r.program_id == p.id)
    assert r.product_cost == 30.0 and r.product_cost_from == "override" and r.cost_source == "user"
    assert len(calc.notes) == 1 and "lucento" in calc.notes[0] and str(p.id) in calc.notes[0]
    alone = next(r for r in calc.results if r.program == "Lucento (foliar)")
    assert alone.product_cost == 25.0  # the price still reaches the programs without an override
    assert calculate("corn", costs={p.id: 30.0}).notes == []


@pytest.mark.parametrize("crop", CROPS)
def test_a_severity_on_a_cut_point_is_in_the_class_above(crop: str) -> None:
    params = load_params(crop)
    classes = params.pressure_classes
    for lower, upper in pairwise(classes):
        assert service.class_of(params, lower.upper) == upper
        assert service.class_of(params, lower.upper - 1e-9) == lower
        assert service.class_of(params, lower.lower) == lower
    assert service.class_of(params, 1e6) == classes[-1]


def test_a_benefit_is_calculated_once_and_never_shared_between_files(edited, monkeypatch) -> None:
    """The cache: prices, yields and costs don't recalculate it, another severity, disease or file does."""
    calls = []
    real = service.program_benefit
    monkeypatch.setattr(service, "BENEFITS", service._BenefitCache(1000))
    monkeypatch.setattr(service, "program_benefit", lambda *a: calls.append(1) or real(*a))
    first = calculate("corn")
    n = len(calls)
    assert n == 19 * 4  # each program over each class, the default one shared with the answer
    again = calculate(
        "corn", {"price": 4.0, "yield": 210, "application_cost": 12}, product_prices={"quadris": 2.0}
    )
    assert len(calls) == n
    assert again.results != first.results
    assert calculate("corn") == first
    calculate("corn", by_class=False, disease="tar-spot")
    assert len(calls) == n + 19
    calculate("corn", {"severity": 12.0}, by_class=False)
    assert len(calls) == n + 38

    def double(data):
        for p in data["programs"]:
            p["coefficients"]["disease_diff"] *= 2

    edited("corn", double)
    assert calculate("corn").results[0].economics.net_benefit > first.results[0].economics.net_benefit + 5


def test_the_benefit_cache_is_bounded() -> None:
    cache = service._BenefitCache(5)
    params = load_params("corn")
    values = {k: v.default for k, v in params.inputs.items()}
    for s in range(20):
        cache.get(params, params.programs[0], {**values, "severity": float(s)}, None, None)
    assert len(cache._entries) == 5


def test_long_request_lists_are_refused_before_they_are_read() -> None:
    for kwargs in ({"programs": [1] * 101}, {"costs": dict.fromkeys(range(101), 1.0)}):
        with pytest.raises(InputError) as e:
            calculate("corn", **kwargs)
        assert e.value.problems == {next(iter(kwargs)): "at most 100 entries"}


def test_the_few_trials_flag_says_which_count_is_low(edited) -> None:
    """Few in the class only: the class's count, not the program's 13 (which isn't few)."""
    at = {r.program: r for r in calculate("soybean", pressure_class="low").results}
    f = next(f for f in at["Cobra @ V4/V5"].flags if f.kind == "thin_data")
    counts = load_params("soybean").programs
    p = next(p for p in counts if p.name == "Cobra @ V4/V5")
    assert (f.program_trials, f.class_trials, f.pressure_class) == (None, p.data.class_trials["low"], "low")
    corn = {r.program: r for r in calculate("corn", pressure_class="high").results}
    f = next(f for f in corn["Xyway LFR (at planting) fb Trivapro (foliar)"].flags if f.kind == "thin_data")
    assert f.program_trials == 5 and f.class_trials == 1 and f.pressure_class == "high"


def test_a_product_can_have_several_rates_in_a_crop() -> None:
    """D48: each program is priced at its own trials' rate; the reference rate is the product's alone."""
    from cpn_roi.products import crop_rates, product_rates

    corn = load_params("corn")
    assert product_rates(corn.programs)["xyway-lfr"] == [15.2, 8.35, 10.5]
    assert crop_rates(corn.programs)["xyway-lfr"] == 15.2
    at = {r.program: r for r in calculate("corn", product_prices={"xyway-lfr": 2.0}).results}
    cost = {k: at[k].parts[0].application_cost for k in at if k.startswith("Xyway")}
    assert cost == {
        "Xyway LFR (at planting)": 30.4,
        "Xyway LFR (at planting) fb Topguard EQ (foliar)": 21.0,
        "Xyway LFR (at planting) fb Lucento (foliar)": 16.7,
        "Xyway LFR (at planting) fb Trivapro (foliar)": 30.4,
    }
