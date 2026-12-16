"""Severity scales (DI51): the inference rule and the conversions."""

from __future__ import annotations

import pytest

from curation.scales import LINEAR_0_9, MS_0_9, PERCENT, Decision, decide, rescale

SOY, CORN = "soybean-foliar", "corn-foliar"


def test_conversions() -> None:
    assert [MS_0_9.percent(s) for s in (0, 1, 2, 9)] == [0.0, 2.5, 10.0, 80.0]
    assert MS_0_9.percent(1.5) == 6.25  # a half score: between its neighbours
    assert LINEAR_0_9.percent(9) == 100.0
    with pytest.raises(ValueError):
        MS_0_9.percent(10)


def test_rule() -> None:
    assert decide(SOY, "IN", {"frogeye leaf spot": [0, 0.1, 0.5]}).scale is PERCENT  # fractions
    assert decide(SOY, "MS", {"frogeye leaf spot": [0, 15, 20]}).scale is PERCENT  # above 12, even in MS
    assert decide(SOY, "MS", {"frogeye leaf spot": [0, 1, 2]}).scale is MS_0_9  # the state's scale
    assert decide(SOY, "NC", {"frogeye leaf spot": [0, 3, 4, 5]}, "Rocky Mount").scale is MS_0_9
    lw = decide(SOY, "NC", {"frogeye leaf spot": [4, 5, 6, 7]}, "Lewiston-Woodville")
    assert lw.scale is PERCENT and "site's other years" in lw.rule  # the site's history over the state
    assert (
        decide(SOY, "LA", {"Cercospora leaf blight": [1, 2, 3, 4, 5]}).scale is PERCENT
    )  # no strong evidence
    assert decide(CORN, "LA", {"Curvularia leaf spot": [0, 5, 10]}).scale is PERCENT  # the 5% grid
    # one team rates every disease; 'total foliar' takes no part
    assert decide(CORN, "MS", {"total foliar": [5, 30], "southern rust": [1, 2]}).scale is MS_0_9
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
