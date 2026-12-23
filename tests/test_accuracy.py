"""The held-out figures the About page quotes (`web/src/lib/accuracy/`, written by `pipeline.validate`) are of
the published parameters: after a publish, rerun the crop's validation."""

import json
from pathlib import Path

import pytest

from pipeline import validate as v
from pipeline.publish import CROPS

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize("crop", CROPS)
def test_the_quoted_accuracy_is_of_the_published_parameters(crop: str) -> None:
    quoted = json.loads((v.ACCURACY / f"{crop}.json").read_text())
    published = json.loads((ROOT / "params" / f"{crop}.json").read_text())
    assert quoted["parameters_version"] == published["version"], f"run: python -m pipeline.validate {crop}"


def test_write_accuracy_takes_the_whole_runs_figures(tmp_path: Path) -> None:
    res = {
        "crop": "x",
        "parameters_version": "v1",
        "held_out_years": [2020, 2019, 2021],
        "spread_all": [{"cover95": 0.94210526}],
        "point_all": [{"trials": 12}],
        "high_chances": {"from": 0.7, "trials": 5, "paid": 0.48201438},
        "judgement": {"failed": ["C3"], "judged_classes": ["Low"]},
    }
    out = json.loads(v.write_accuracy(res, tmp_path).read_text())
    assert out["years"] == [2019, 2021] and out["trials"] == 12 and out["cover95"] == 0.9421
    assert out["high_chances"]["paid"] == 0.482 and out["failed"] == ["C3"]
