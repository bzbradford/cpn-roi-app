"""The state grouping of `pipeline/fit/explore/state_region.py` (exploratory): its patch of `prepare.random_groups`
keeps the published rules and restores the original."""

import numpy as np
import pandas as pd

from pipeline.fit import prepare
from pipeline.fit.explore import state_region as sr


def _rows(states: list[str]) -> pd.DataFrame:
    out = []
    for i, st in enumerate(states):
        for year in (2020, 2021, 2022, 2023, 2024):
            for prog in ("A", "B"):
                out.append({"trial_id": f"{year}_{st}_Site{i}", "state": st, "year": year, "published": prog})
    return pd.DataFrame(out)


def test_add_and_replace_state():
    rows = _rows(["IA", "IL", "IN", "MI", "WI", "MN"])
    try:
        sr.set_mode("add")
        g = prepare.random_groups(rows)
        assert "state" not in g  # one site per state: the same partition as site, dropped
        rows2 = _rows(["IA", "IA", "IL", "IL", "IN", "MI", "WI", "MN"])
        g = prepare.random_groups(rows2)
        assert list(g) == ["trial", "year", "site", "state", "program_year"]
        sr.set_mode("replace")
        g = prepare.random_groups(rows2)
        assert "site" not in g and "state" in g
        assert "site" in prepare.random_groups(rows2, drop=False)  # labels for slopes and new rows
    finally:
        sr.set_mode(None)
    assert prepare.random_groups is sr._ORIGINAL_RANDOM_GROUPS
    assert "state" not in prepare.random_groups(rows)


def test_few_states_drop():
    rows = _rows(["WI", "WI", "WI", "WI", "WI", "MN"])
    sr.set_mode("add")
    try:
        assert "state" not in prepare.random_groups(rows)  # 2 states < RANDOM_MIN_LEVELS
    finally:
        sr.set_mode(None)


def test_regions():
    st = pd.Series(["AL", "TX", "KY", "IA", "ON", "TN"])
    assert list(sr.plan_region(st)) == ["South", "South", "Mid", "North", "North", "Mid"]
    assert list(sr.corn_region(st)) == ["South", "South", "South", "North", "North", "South"]
    assert np.all(sr.state_of(pd.DataFrame({"trial_id": ["2020_IA_Ames"]})) == "IA")
