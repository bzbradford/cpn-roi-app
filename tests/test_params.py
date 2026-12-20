from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from cpn_roi.params import CROPS, PARAMS_DIR, CropParams, load_params, parse_params


def data(crop: str) -> dict:
    return json.loads((PARAMS_DIR / f"{crop}.json").read_text())


@pytest.mark.parametrize("crop", CROPS)
def test_published_params_load(crop: str) -> None:
    p = load_params(crop)
    assert isinstance(p, CropParams)
    assert p.crop == crop
    assert p.programs
    assert p.provenance.source
    assert p.field_sd is not None and p.field_sd.at(0) > 0  # every published crop has a field SD (D8, D16)
    assert p.field_sd.at(40) > p.field_sd.at(0)  # it grows with disease (D21)
    assert p.provenance.data is not None and p.provenance.data.tables  # export checksums
    assert p.provenance.fit is not None and p.provenance.fit.seed is not None
    assert p.pressure_classes and p.default_pressure_class


@pytest.mark.parametrize("crop", CROPS)
def test_published_programs_are_complete(crop: str) -> None:
    p = load_params(crop)
    for x in p.programs:
        assert list(x.coefficients) == p.form.names
        assert x.data.trials >= 5 and x.data.years >= 2  # D14's minimum to publish
        assert x.data.thin == (x.data.trials < p.thin_below)
        assert p.severity_input in x.observed_ranges
        assert x.parts  # priced from its products (D40, D41)


def test_soybean_keeps_its_intercept() -> None:
    p = load_params("soybean")
    assert p.form.fixed_at_zero == []  # the intercept's uncertainty stays in every interval
    assert all(row[0] > 0 for x in p.programs for row in x.covariance[:1])
    assert p.inputs["severity"].max == 40  # D15, L28


def test_rejects_a_covariance_that_is_not_psd() -> None:
    d = data("corn")
    cov = d["programs"][0]["covariance"]
    cov[0][1] = cov[1][0] = 10 * (cov[0][0] * cov[1][1]) ** 0.5  # |correlation| > 1
    with pytest.raises(ValidationError, match="positive semi-definite"):
        parse_params(d)


def test_rejects_an_asymmetric_covariance() -> None:
    d = data("alfalfa")
    d["programs"][0]["covariance"][0][1] += 1e-3
    with pytest.raises(ValidationError, match="symmetric"):
        parse_params(d)


def test_rejects_a_value_on_a_term_fixed_at_zero() -> None:
    d = data("soybean")
    d["form"]["fixed_at_zero"] = ["intercept"]
    with pytest.raises(ValidationError, match="fixed at 0"):
        parse_params(d)


def test_rejects_coefficients_out_of_the_form_order() -> None:
    d = data("corn")
    c = d["programs"][0]["coefficients"]
    d["programs"][0]["coefficients"] = dict(reversed(list(c.items())))
    with pytest.raises(ValidationError, match="in order"):
        parse_params(d)


def test_rejects_a_term_without_its_theta() -> None:
    d = data("alfalfa")
    del d["programs"][0]["theta"]["defoliation"]
    with pytest.raises(ValidationError, match="no theta 'defoliation'"):
        parse_params(d)


def test_rejects_a_class_default_mismatch() -> None:
    d = data("corn")
    d["inputs"]["severity"]["default"] = 7
    with pytest.raises(ValidationError, match="default class"):
        parse_params(d)


def test_rejects_gaps_between_classes() -> None:
    d = data("corn")
    d["pressure_classes"][1]["lower"] += 0.5
    with pytest.raises(ValidationError, match="contiguous"):
        parse_params(d)


def test_parts_are_required_and_valid() -> None:
    d = data("corn")
    d["programs"][0]["parts"] = []
    with pytest.raises(ValidationError, match="parts"):
        parse_params(d)
    d["programs"][0]["parts"] = [{"product": "adastrio", "rate": 0, "uses": 1}]
    with pytest.raises(ValidationError, match="rate"):
        parse_params(d)
    d["programs"][0]["parts"] = [{"product": "adastrio", "rate": 8, "uses": 0}]
    with pytest.raises(ValidationError, match="uses"):
        parse_params(d)
    d["programs"][0]["default_cost"] = 20.0  # per-program defaults left the crop files (D41)
    d["programs"][0]["parts"] = [{"product": "adastrio", "rate": 8, "uses": 1}]
    with pytest.raises(ValidationError, match="default_cost"):
        parse_params(d)


def test_a_program_without_a_sprayer_pass_is_applied_at_planting() -> None:
    d = data("corn")
    d["programs"][0]["applications"] = 0
    with pytest.raises(ValidationError, match="at planting"):
        parse_params(d)
    d["programs"][0]["at_planting"] = True
    assert parse_params(d).programs[0].applications == 0


def test_class_thin_follows_the_class_threshold() -> None:
    d = data("soybean")
    d["pressure_classes"][0]["thin"] = not d["pressure_classes"][0]["thin"]
    with pytest.raises(ValidationError, match="thin must mean"):
        parse_params(d)


def test_input_default_must_be_in_range() -> None:
    d = data("corn")
    d["inputs"]["yield"]["default"] = 999
    with pytest.raises(ValidationError, match="outside"):
        parse_params(d)


def test_unknown_crop() -> None:
    with pytest.raises(KeyError):
        load_params("wheat")
