"""The published efficacy files (params/efficacy/) and the one query on them."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from cpn_roi.efficacy import EFFICACY_DIR, EfficacyParams, QueryError, load_efficacy, query
from cpn_roi.params import load_params


def test_corn_file_is_consistent_with_the_roi_parameters() -> None:
    e = load_efficacy("corn")
    roi = {p.name: p.id for p in load_params("corn").programs}
    for p in e.programs:
        assert p.roi_program_id == roi.get(p.name)
        for x in p.estimates:
            assert x.trials >= e.report_min
            assert x.control == pytest.approx(100 * (1 - x.theta))
            assert x.control_pi[0] <= x.control_ci[0] <= x.control <= x.control_ci[1] <= x.control_pi[1]
    assert {d.id for d in e.diseases} >= {
        "gray-leaf-spot",
        "southern-rust",
        "tar-spot",
        "northern-corn-leaf-blight",
    }


def test_query_by_disease_and_program() -> None:
    e = load_efficacy("corn")
    tar = query(e, disease="tar-spot")
    assert [d.id for d in tar.diseases] == ["tar-spot"]
    assert all(len(p.estimates) == 1 and p.estimates[0].disease == "tar-spot" for p in tar.programs)
    assert query(e, disease="Tar Spot").diseases == tar.diseases  # by name, any case
    first = e.programs[0]
    assert [p.name for p in query(e, program=first.name.upper()).programs] == [first.name]
    assert [p.name for p in query(e, program=str(first.roi_program_id)).programs] == [first.name]
    with pytest.raises(QueryError) as err:
        query(e, disease="rootworm")
    assert "tar-spot" in err.value.allowed
    with pytest.raises(QueryError):
        query(e, program="Not a product")


def test_a_program_without_the_disease_is_empty_not_an_error() -> None:
    e = load_efficacy("corn")
    by_disease = {d.id: {p.name for p in query(e, disease=d.id).programs} for d in e.diseases}
    name, missing = next((p.name, d) for p in e.programs for d in by_disease if p.name not in by_disease[d])
    assert query(e, disease=missing, program=name).programs == []


def test_validation_rejects_inconsistent_files() -> None:
    data = json.loads((EFFICACY_DIR / "corn.json").read_text())
    data["programs"][0]["estimates"][0]["thin"] = not data["programs"][0]["estimates"][0]["thin"]
    with pytest.raises(ValidationError, match="thin"):
        EfficacyParams.model_validate(data)
    data = json.loads((EFFICACY_DIR / "corn.json").read_text())
    data["programs"][0]["estimates"][0]["disease"] = "rootworm"
    with pytest.raises(ValidationError, match="unknown disease"):
        EfficacyParams.model_validate(data)


def test_the_calculators_control_is_the_efficacy_tables() -> None:
    """Corn's θ by disease comes from the efficacy fit (D27), capped at 1 (D29): the two published files agree."""
    roi = {p.id: p for p in load_params("corn").programs}
    seen = 0
    for p in load_efficacy("corn").programs:
        for e in p.estimates:
            assert p.roi_program_id is not None
            assert roi[p.roi_program_id].theta[f"severity:{e.disease}"] == pytest.approx(min(e.theta, 1.0))
            seen += 1
    assert seen > 50
