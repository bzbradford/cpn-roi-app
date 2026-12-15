"""The trial summaries' site placement (no network: small gazetteers built here)."""

import numpy as np
import pandas as pd
import pytest

from pipeline.summaries import geo


def test_norm_drops_suffixes_and_punctuation():
    assert geo.norm("St. Clair County") == "st clair"
    assert geo.norm("Bowling Green city") == "bowling green"
    assert geo.norm("Lewiston-Woodville") == "lewiston woodville"
    assert geo.norm(None) == ""


def _locator() -> geo.Locator:
    counties = pd.DataFrame(
        {
            "state": ["IN", "ND", "KS", "WI"],
            "name": ["Tippecanoe", "Cass", "Shawnee", "Waupaca"],
            "lat": [40.39, 46.93, 39.04, 44.48],
            "lon": [-86.89, -97.25, -95.76, -88.97],
        }
    )
    places = pd.DataFrame(
        {
            "state": ["IN", "TN", "WI"],
            "name": ["Tippecanoe", "Milan", "Arlington"],
            "lat": [41.21, 35.91, 43.34],
            "lon": [-86.11, -88.75, -89.37],
        }
    )
    return geo.Locator(
        counties.assign(key=counties["name"].map(geo.norm)), places.assign(key=places["name"].map(geo.norm))
    )


@pytest.mark.parametrize(
    ("state", "county", "location", "where", "how"),
    [
        ("WI", None, "Arlington", (43.34, -89.37), "place"),
        ("ND", "Cass2", None, (46.93, -97.25), "county"),  # a trailing digit dropped
        ("KS", "Shwanee", None, (39.04, -95.76), "county"),  # a close spelling
        ("TN", "Milan", None, (35.91, -88.75), "county column as a place"),
        (
            "IN",
            None,
            "Tippecanoe",
            (40.39, -86.89),
            "location column as a county",
        ),  # the county, not the town
        ("WI", None, "North Arlington", (43.34, -89.37), "place, without its compass word"),
        ("ON", "Chatham-Kent", "Ridgetown", geo.CANADA[("ON", "ridgetown")], "place"),
    ],
)
def test_locate_order(state, county, location, where, how):
    lat, lon, got = _locator().locate(pd.Series({"state": state, "county": county, "location": location}))
    assert (lat, lon) == where
    assert got == how


def test_locate_leaves_unknown_trials_off():
    t = pd.DataFrame({"trial_id": ["x"], "state": ["MI"], "county": [None], "location": [None]})
    r = geo.locate(t, _locator())
    assert r["lat"].isna().all() and r["how"].isna().all()


def test_albers_origin_and_orientation():
    x, y = geo.albers(np.array([-96.0, -90.0]), np.array([23.0, 23.0]))
    assert x[0] == pytest.approx(0.0) and y[0] == pytest.approx(0.0)
    assert x[1] > 0  # east is right


def test_committed_reference_files_load():
    shapes = geo.outlines()
    assert {"WI", "ON"} <= {s["code"] for s in shapes}
    assert len(geo.gazetteer("counties")) > 3000
