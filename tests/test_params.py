from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from cpn_roi.params import CROPS, PARAMS_DIR, AlfalfaCrop, SeverityCrop, load_params, parse_params


@pytest.mark.parametrize("crop", CROPS)
def test_published_params_load(crop: str) -> None:
    p = load_params(crop)
    assert p.crop == crop
    assert p.programs
    assert p.provenance.source
    expected = AlfalfaCrop if crop == "alfalfa" else SeverityCrop
    assert isinstance(p, expected)


def test_alfalfa_rejects_a_covariance_that_is_not_psd() -> None:
    data = json.loads((PARAMS_DIR / "alfalfa.json").read_text())
    cov = data["programs"][0]["covariance"]
    cov[0][1] = cov[1][0] = 10 * (cov[0][0] * cov[1][1]) ** 0.5  # |correlation| > 1
    with pytest.raises(ValidationError, match="positive semi-definite"):
        parse_params(data)


def test_alfalfa_rejects_an_asymmetric_covariance() -> None:
    data = json.loads((PARAMS_DIR / "alfalfa.json").read_text())
    data["programs"][0]["covariance"][0][1] += 1e-3
    with pytest.raises(ValidationError, match="symmetric"):
        parse_params(data)


def test_input_default_must_be_in_range() -> None:
    data = json.loads((PARAMS_DIR / "corn.json").read_text())
    data["inputs"]["yield"]["default"] = 999
    with pytest.raises(ValidationError, match="outside"):
        parse_params(data)


def test_unknown_crop() -> None:
    with pytest.raises(KeyError):
        load_params("wheat")
