"""fit.json's record of how the published form was chosen."""

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd

from pipeline.fit import report
from pipeline.fit.report import chosen_by


def test_chosen_by_the_rule():
    assert chosen_by(SimpleNamespace(notes=["something else"]), "the rule") == "the rule"


def test_chosen_by_the_maintainer_names_the_rule_it_overrides():
    note = "Chosen by the maintainer (the rule picks linear): averted_10. Judged tolerable."
    got = chosen_by(SimpleNamespace(notes=[note]), "the rule")
    assert got.startswith(note)
    assert got.endswith("The rule it overrides: the rule")


def test_write_takes_tables_and_missing_numbers_anywhere_in_the_fit(tmp_path, monkeypatch):
    """A fit ends here after up to an hour: a table left in fit.json must not lose it."""
    monkeypatch.setattr(report, "BUILD", tmp_path)
    fj = {
        "fitted": "2026-12-23",
        "model": {"none_found": {"trials": np.int64(15), "without_them": pd.DataFrame({"a": [1.0, np.nan]})}},
    }
    out = report.write("corn", fj, {"T": pd.DataFrame({"x": [1]})})
    got = json.loads((out / "fit.json").read_text())
    assert got["model"]["none_found"] == {"trials": 15, "without_them": [{"a": 1.0}, {"a": None}]}
