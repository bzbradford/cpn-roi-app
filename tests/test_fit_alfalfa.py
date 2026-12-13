"""The alfalfa fit: the cut's program, the rows left out, the terms and the app's design (synthetic rows)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cpn_roi.params import load_params
from cpn_roi.roi import terms
from pipeline import ingest
from pipeline.fit import alfalfa as A
from pipeline.fit.prepare import Skip

KINDS = {
    "Headline": "fungicide",
    "Aproach": "fungicide",
    "Fontelis": "fungicide",
    "Serenade": "biological",
    "Warrior": "insecticide",
}
LABELS = pd.DataFrame(
    {"rate_min": [6.0, 6.0, 14.0], "rate_max": [9.0, 12.0, 24.0], "rate_unit": "fl oz/A"},
    index=pd.Index(["Headline", "Aproach", "Fontelis"], name="product"),
)


def row(**kw) -> pd.Series:
    base = {
        "trial_id": "2016_WI_Arlington",
        "harvest": 2,
        "cutting_interval_days": 30.0,
        "hybrid_variety": "V1",
        "program": "Headline …",
        "products": "Headline fb Headline fb Headline",
        "timing": "before cut 1 fb before cut 2 fb before cut 3",
        "rates": "6 fl oz/A fb 6 fl oz/A fb 6 fl oz/A",
        "yield_treated": 1.1,
        "yield_check": 1.0,
        "severity_treated": 2.0,
        "severity_check": 5.0,
        "rfq_treated": 160.0,
        "rfq_check": 150.0,
    }
    return pd.Series(base | kw)


def classify(r: pd.Series) -> str | Skip:
    return A.classify(r, KINDS, LABELS)


def test_the_program_is_the_fungicide_before_the_cut() -> None:
    assert classify(row()) == "Headline"
    seq = {
        "products": "Aproach fb Fontelis",
        "timing": "before cut 1 fb before cut 2",
        "rates": "6 fl oz/A fb 16 fl oz/A",
    }
    assert classify(row(harvest=1, **seq)) == "Aproach"
    assert classify(row(harvest=2, **seq)) == "Fontelis"
    mix = {"products": "Aproach + Fontelis", "timing": "before cut 2", "rates": "6 fl oz/A + 14 fl oz/A"}
    assert classify(row(**mix)) == "Aproach + Fontelis"


def test_rows_left_out_say_why() -> None:
    assert classify(row(harvest=4)) == Skip("no application before this cut")
    assert classify(row(timing="? fb ? fb ?")) == Skip("application timing unknown")
    assert classify(row(products="Serenade", timing="before cut 2", rates="32")) == Skip(
        "biological product (DI22)"
    )
    assert classify(row(products="Mystery", timing="before cut 2", rates="1")) == Skip(
        "product not in the product list"
    )
    off_label = row(products="Headline", timing="before cut 2", rates="12 fl oz/A")
    assert classify(off_label) == Skip("rate outside the label range")
    # a rate without a unit is kept (A2) and counted
    no_unit = row(products="Fontelis", timing="before cut 2", rates="1.5")
    assert classify(no_unit) == "Fontelis" and A.rate_unit_unknown(no_unit)
    # rows without RFQ stay out although the model has no RFQ term (REQUIRE_RFQ, Q16)
    assert classify(row(rfq_treated=np.nan)) == Skip("no RFQ")
    assert A.classify(row(rfq_treated=np.nan), KINDS, LABELS, rfq=False) == "Headline"
    assert classify(row(severity_check=np.nan)) == Skip("no defoliation")
    suspect = row(harvest=3, hybrid_variety="DKA40-51RR")
    assert isinstance(classify(suspect), Skip) and "suspect" in classify(suspect).reason


def test_insecticides_are_ignored_before_the_cut_is_read() -> None:
    """The ingest drops insecticides (a 'Warrior' application leaves nothing): the cut it preceded then has
    no fungicide before it, and the row is left out."""
    products = pd.DataFrame({"product": ["Nontreated", *KINDS], "type": ["check", *KINDS.values()]})
    t = pd.DataFrame(
        [
            ("T", "1", None, "Nontreated", None, None, None),
            ("T", "2", 1, "Warrior", 1.92, "fl oz/A", "before cut 1"),
            ("T", "2", 2, "Headline", 6, "fl oz/A", "before cut 2"),
            ("T", "3", 2, "Headline", 6, "fl oz/A", "before cut 2"),
        ],
        columns=["trial_id", "trt", "application", "product", "rate", "rate_unit", "notes"],
    ).assign(growth_stage=None, method=None)
    out, new, counts = ingest.fungicide_only(t, products)
    progs = ingest.programs(out, products).set_index("trt")
    assert new == {("T", "2"): "2+3", ("T", "3"): "2+3"}
    assert progs.loc["2+3", "timing"] == "before cut 2"
    assert counts["treatments without their insecticide: fungicide programs"] == 1
    p = progs.loc["2+3"]
    r = row(products=p["products"], timing=p["timing"], rates=p["rates"])
    assert classify(r) == "Headline"
    assert classify(row(harvest=1, products=p["products"], timing=p["timing"], rates=p["rates"])) == Skip(
        "no application before this cut"
    )


def test_terms_follow_the_legacy_definitions() -> None:
    m = A.model_frame(
        pd.DataFrame([row(), row(cutting_interval_days=40.0), row(cutting_interval_days=np.nan)])
    )
    assert m["yield_benefit"].iloc[0] == pytest.approx(0.1)
    assert m["defoliation_diff"].iloc[0] == 3.0  # check − treated, percent
    assert m["rfq_diff"].iloc[0] == 10.0  # treated − check, index points: the legacy term, not ours (D24)
    assert list(m["duration_40"]) == [0.0, 1.0, 0.0]
    assert list(m["interval_unlabelled"]) == [0.0, 0.0, 1.0]
    x = A.design_matrix(m)
    assert list(x.columns) == [*A.TERMS, "interval_unlabelled"]
    assert "rfq" not in A.TERMS
    assert list(A.design_matrix(m, rfq=True).columns) == [*A.LEGACY_TERMS, "interval_unlabelled"]


def test_design_is_the_apps_terms() -> None:
    """The fit's design for the app's inputs is the published form's terms (cpn_roi.roi.terms)."""
    params = load_params("alfalfa")
    assert params.form.names == A.TERMS
    for p in params.programs:
        assert set(p.theta) == {"defoliation"}
        th_def = p.theta["defoliation"]
        for d40 in (False, True):
            inputs = {"defoliation": 12.0, "cutting_interval": 40.0 if d40 else 30.0}
            x = A.design(th_def, inputs)
            assert x[0, :3] == pytest.approx(terms(params.form, p.theta, inputs)) and x[0, 3] == 0.0
            assert A.design(th_def, inputs, nuisance=False).shape == (1, 3)


def test_ols_matches_the_normal_equations() -> None:
    rng = np.random.default_rng(0)
    x = pd.DataFrame({"intercept": 1.0, "a": rng.normal(size=20)})
    y = 0.5 + 2 * x["a"] + rng.normal(0, 0.1, 20)
    o = A.ols(x, y)
    assert o["coef"]["a"] == pytest.approx(2, abs=0.1)
    r = y - x.to_numpy() @ o["coef"].to_numpy()
    assert o["resid_sd_ddof1"] == pytest.approx(r.std(ddof=1))
    assert o["sigma"] == pytest.approx(np.sqrt((r**2).sum() / 18))


@pytest.mark.skipif(
    not (ingest.BUILD / "alfalfa" / "trials.csv").is_file()
    or not (ingest.DATA / "alfalfa-foliar" / "export.json").is_file(),
    reason="no ingested alfalfa table (pipeline/build) or export (pipeline/data)",
)
def test_smoke_on_the_ingested_table() -> None:
    from pipeline.fit import prepare

    raw = ingest.load("alfalfa")
    kinds, labels = A.product_tables()
    rows, left = prepare.assign(raw, lambda r: A.classify(r, kinds, labels))
    assert len(rows) + left["rows"].sum() == len(raw)
    f = A.fit(A.model_frame(rows))
    assert np.isfinite(f.beta).all() and f.beta["defoliation"] > 0
