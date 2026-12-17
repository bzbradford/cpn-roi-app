"""The 2009–2016 white mold adapter's readings of the source (DI53). No data files needed."""

from __future__ import annotations

import pytest

from curation.adapters.soybean_wm_2009_2016 import RATINGS, TRIALS, product_of, rate_of, rating, stage_of


def values(conv: str, i: float | None, s: float | None, d: float | None) -> tuple:
    v, extras, flag = rating(conv, i, s, d)
    return (v["incidence_pct"], v["severity_0_3"], v["index_0_100"]), extras, flag


def test_every_trial_has_a_reading() -> None:
    assert {t.ratings for t in TRIALS.values()} <= set(RATINGS)
    assert len({t.trial_id for t in TRIALS.values()}) == len(TRIALS)


def test_whole_plot_severity_and_miscomputed_index() -> None:
    # 2011 IL: 60% incidence, every diseased plant class 1, so a whole-plot mean of 0.6; the source's index
    # 60 × 0.6 / 3 = 12 counts incidence twice.
    assert values("whole-plot", 60, 0.6, 12) == ((60, 1.0, 20.0), [], "")
    assert values("whole-plot", 0, 0, 0) == ((0, 0.0, 0.0), [], "")
    # 2009 IL plot 101: 2.55 is more than 80% incidence allows (≤ 2.4); the index still follows from it.
    (inc, sev, idx), _, flag = values("whole-plot", 80, 2.55, 68)
    assert (inc, sev, idx) == (80, None, 85.0)
    assert "more than incidence" in flag


def test_swapped_fraction_and_shifted_scale() -> None:
    assert values("swapped", 2.87, 28.75, 27.5)[0] == (28.75, 2.87, 27.5)
    assert values("fraction", 0.5, 1.67, 15.33)[0] == (50.0, 1.67, 15.33)
    assert values("scale-1-4", 16.666667, 2.6, 8.888889)[0] == (16.666667, 1.6, 8.888889)


def test_columns_kept_out_of_the_ratings() -> None:
    assert values("count", 3.108003, None, 8)[0:2] == ((3.108003, None, None), [("DSI (0-100)", 8)])
    assert values("plot-incidence", 4.651163, 0.3, 10)[0:2] == (
        (4.651163, None, 10),
        [("Severity (0-3)", 0.3)],
    )
    (v, extras, _) = values("withheld", 2.67, 6.67, 6.67)
    assert v == (None, None, None) and [c for c, _ in extras] == [
        "Incidence (%)",
        "Severity (0-3)",
        "DSI (0-100)",
    ]


@pytest.mark.parametrize(
    ("product", "rate", "unit", "expected"),
    [
        ("Proline", 42.573, "g ai/a", (3.0, "fl oz/A")),
        ("Endura", 8, "fl oz/A", (8.0, "oz/A")),  # a dry product's ounces
        ("Cobra", 6, "oz/A", (6.0, "fl oz/A")),  # a liquid one's
        ("crop oil concentrate", 1, "GAL/100 GAL", (1.0, "% v/v")),
        ("Omega 500F", 1, "pint/A", (1.0, "pt/A")),
        ("Heads Up", 0.27, "g ai/cwt", (None, None)),
    ],
)
def test_rates(product: str, rate: float, unit: str, expected: tuple) -> None:
    assert rate_of(product, rate, unit)[:2] == expected


def test_products_by_unit_and_rate() -> None:
    assert product_of("Topsin", "fl oz/A", 20)[0] == "Topsin 4.5 FL"
    assert product_of("Topsin", "lb/A", 1)[0] == "Topsin M"
    assert product_of("Stratego", "fl oz/A", 4.65)[0] == "Stratego YLD"
    assert product_of("Stratego (original - not Stratego YLD)", "fl oz/A", 10)[0] == "Stratego"
    assert product_of("Aproach 2.08 SC", "fl oz/A", 9)[0] == "Aproach"
    assert product_of("NIS", "% v/v", 0.25)[0] == "nonionic surfactant"


def test_stages() -> None:
    assert stage_of("V4 or V5") == ("V4/V5", None, None)
    assert stage_of("SETRLI") == ("planting", "seed treatment", None)
    assert stage_of("R3") == ("R3", None, None)
    assert stage_of(".") == (None, None, None)
    assert stage_of("V5/6")[2] == "timing as written: V5/6"
