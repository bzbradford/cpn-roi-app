"""Severity scales (DI51): the inference rule and the conversions."""

from __future__ import annotations

import pytest

from curation.scales import HORSFALL_BARRATT, LINEAR_0_9, MS_0_9, PERCENT, Decision, decide, rescale

SOY, CORN = "soybean-foliar", "corn-foliar"


def test_conversions() -> None:
    assert [HORSFALL_BARRATT.percent(s) for s in (1, 2, 5, 12)] == [0.0, 1.5, 18.5, 100.0]
    assert HORSFALL_BARRATT.percent(1.5) == 0.75  # a half score: between its classes' midpoints
    assert HORSFALL_BARRATT.percent(0) == 0.0  # a 0 written: no disease
    assert [MS_0_9.percent(s) for s in (0, 1, 2, 9)] == [0.0, 2.5, 10.0, 80.0]
    with pytest.raises(ValueError):
        MS_0_9.percent(10)


def test_rule() -> None:
    assert decide(SOY, "IN", {"frogeye leaf spot": [0, 0.1, 0.5]}).scale is PERCENT  # fractions
    assert decide(SOY, "MS", {"frogeye leaf spot": [0, 15, 20]}).scale is PERCENT  # above 12, even in MS
    assert decide(SOY, "MS", {"frogeye leaf spot": [0, 1, 2]}).scale is MS_0_9  # the state's scale
    assert decide(SOY, "NC", {"frogeye leaf spot": [4, 5, 6, 7]}).scale is MS_0_9
    assert decide(SOY, "LA", {"Cercospora leaf blight": [1, 1.5, 2]}).scale is HORSFALL_BARRATT
    assert decide(CORN, "LA", {"Curvularia leaf spot": [0, 1, 2]}).scale is PERCENT  # not for corn
    assert decide(CORN, "LA", {"Curvularia leaf spot": [0, 5, 10]}).scale is PERCENT  # the 5% grid
    franklin = {"Curvularia leaf spot": [1, 2, 3, 4, 5, 6, 7]}
    assert decide(CORN, "LA", franklin).scale is HORSFALL_BARRATT  # the pattern
    assert decide(CORN, "LA", franklin, "Franklin").scale is PERCENT  # the site's other years
    hb = decide(SOY, "AR", {"frogeye leaf spot": [1, 2, 3, 4, 5]})
    assert hb.scale is HORSFALL_BARRATT and "class-scale pattern" in hb.rule
    assert decide(SOY, "AR", {"frogeye leaf spot": [2, 3, 5, 10]}).scale is PERCENT  # gaps: a % rater
    assert (
        decide(SOY, "KS", {"frogeye leaf spot": [0, 1, 2, 3]}).scale is PERCENT
    )  # a 0: not Horsfall–Barratt
    # one team rates every disease: a disease clearly in % puts the trial in %
    mixed = {"Cercospora leaf blight": [1, 2, 3, 4, 5], "frogeye leaf spot": [0, 0.05]}
    assert decide(SOY, "ND", mixed).scale is PERCENT
    assert (
        decide(CORN, "MS", {"total foliar": [5, 30], "southern rust": [1, 2]}).scale is MS_0_9
    )  # total aside
    ninths = decide(SOY, "MS", {"target spot": [100 / 9 * k for k in (2, 3, 4)]})
    assert ninths.scale is MS_0_9 and ninths.scores_from_ninths
    assert decide(SOY, "TN", {"target spot": [100 / 9, 200 / 9]}).scale is LINEAR_0_9


def test_rescale() -> None:
    rows = [{"disease": "x", "whole_plot": 3.0, "ear": 1.0}, {"disease": "x", "incidence_pct": 10.0}]
    assert rescale(rows, Decision(MS_0_9, "test"), ("whole_plot", "ear")) == 2
    assert rows == [{"disease": "x", "whole_plot": 20.0, "ear": 2.5}, {"disease": "x", "incidence_pct": 10.0}]
    rows = [{"disease": "x", "severity_pct": 100 / 9 * 4}]
    rescale(rows, Decision(MS_0_9, "test", scores_from_ninths=True), ("severity_pct",))
    assert rows[0]["severity_pct"] == 30.0
    with pytest.raises(ValueError):
        rescale([{"disease": "total foliar", "whole_plot": 5.0}], Decision(MS_0_9, "test"), ("whole_plot",))
