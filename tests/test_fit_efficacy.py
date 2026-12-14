"""The efficacy fit's pieces (pipeline/fit/efficacy.py) and its publish step, on small hand-made rows."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from pipeline.fit import efficacy as E
from pipeline.publish_efficacy import control_interval


def test_slug() -> None:
    assert E.slug("northern corn leaf blight") == "northern-corn-leaf-blight"
    assert E.slug("Goss's wilt") == "goss-s-wilt"


def block_rows() -> pd.DataFrame:
    # two units × one disease: unit a has an MSE (df 8), unit b none (imputed from the disease's median)
    return pd.DataFrame(
        {
            "block": ["a", "a", "b"],
            "disease": "tar spot",
            "severity_mean": [10.0, 10.0, 4.0],
            "severity_mse": [4.0, 4.0, np.nan],
            "severity_df": [8, 8, np.nan],
            "severity_treated_n": [4, 4, 3],
            "severity_check_n": [4, 4, 3],
        }
    )


def test_sampling_covariance_at_the_units_mean() -> None:
    d = block_rows()
    v0 = E.sampling(d, offset=0.1)
    cv2 = 4.0 / 100  # unit a's MSE / mean²; the disease's median is the same (one unit with an MSE)
    cv2m = (8 * cv2 + E.DF_PRIOR * cv2) / (8 + E.DF_PRIOR)
    f = cv2m * (10 / 10.1) ** 2
    a = v0.covs[0]
    assert a[0, 0] == pytest.approx(f * (1 / 4 + 1 / 4))
    assert a[0, 1] == pytest.approx(f / 4)  # rows sharing the check covary by its part
    fb = cv2 * (4 / 4.1) ** 2  # no MSE: the disease's median CV²
    assert v0.covs[1][0, 0] == pytest.approx(fb * (1 / 3 + 1 / 3))
    assert list(v0.imputed) == [False, False, True]


def test_control_interval_flips_theta() -> None:
    assert control_interval(0.2, 0.5) == pytest.approx([50.0, 80.0])
    assert E.control(0.25) == pytest.approx(75.0)
