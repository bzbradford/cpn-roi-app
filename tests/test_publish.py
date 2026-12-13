"""The publish step's pieces (pipeline/publish.py) on small inputs: no sampler, no build directory."""

from __future__ import annotations

import json

import numpy as np
import pytest

from cpn_roi.params import PARAMS_DIR, parse_params
from pipeline import import_legacy, publish


def classes(cuts=(0.0, 1.0, 5.0), reps=(0.41, 2.694, 12.0)) -> dict:
    out = []
    bounds = [*cuts, None]
    for i, rep in enumerate(reps):
        out.append(
            {
                "id": f"c{i}",
                "label": f"Class {i}",
                "lower": bounds[i],
                "upper": bounds[i + 1],
                "representative_severity": rep,
                "trials": 4 + i,
                "thin": 4 + i < 5,
            }
        )
    published = {
        "classes": [
            {"id": f"c{i}", "median": rep, "mean": rep + 0.1, "severities": [rep * 0.5, rep, rep * 1.5]}
            for i, rep in enumerate(reps)
        ]
    }
    return {"pressure_classes": {"classes": out, "thin_below": 5}, "published": published}


def test_class_severities_round_to_the_inputs_step() -> None:
    assert [c["representative_severity"] for c in publish.pressure_classes(classes(), 0.1, "%")] == [
        0.4,
        2.7,
        12.0,
    ]
    assert [c["representative_severity"] for c in publish.pressure_classes(classes(), 1, "DIX")] == [0, 3, 12]
    c = publish.pressure_classes(classes(), 0.1, "%")
    assert c[1]["severities"] == [1.347, 2.694, 4.041]  # the class's trials (D21): the API averages over them
    assert c[0]["thin"] and "thin" in c[0]["description"] and not c[1]["thin"]
    assert "5% or more" in c[2]["description"]


def test_the_default_class_is_the_configured_one_and_not_thin(monkeypatch) -> None:
    cs = publish.pressure_classes(classes(), 0.1, "%")
    monkeypatch.setitem(publish.DEFAULT_CLASS, "corn", "c1")
    assert publish.default_class(cs, "corn")["id"] == "c1"
    monkeypatch.setitem(publish.DEFAULT_CLASS, "corn", "c0")  # thin
    with pytest.raises(publish.PublishError, match="thin"):
        publish.default_class(cs, "corn")
    monkeypatch.setitem(publish.DEFAULT_CLASS, "corn", "nope")
    with pytest.raises(publish.PublishError, match="no pressure class"):
        publish.default_class(cs, "corn")


def test_form_terms_from_the_spec() -> None:
    form = {
        "name": "level_disease_diff",
        "spec": {"kind": "level", "knot": 5, "shape": "exp", "saturation": 0.3},
    }
    t = publish.form_terms(form)
    assert [x["name"] for x in t] == ["intercept", "severity_level", "disease_diff"]
    assert t[1]["transform"] == {"kind": "exp", "k": 5} and t[2]["saturation"] == 0.3
    averted = publish.form_terms({"name": "averted_disease_diff", "spec": {"kind": "averted", "k": 20}})
    assert averted[1]["transform"] == {"kind": "log", "k": 20} and "saturation" not in averted[1]
    with pytest.raises(publish.PublishError, match="not admissible"):  # a cap is not smooth
        publish.form_terms({"name": "x", "spec": {"kind": "level", "knot": 2.5, "saturation": 0.5}})
    assert [x["name"] for x in publish.form_terms({"name": "linear_disease_diff"})] == [
        "intercept",
        "disease_diff",
    ]
    assert "saturation" not in publish.TERMS["linear_disease_diff"][1]  # the template is not changed


def test_costs_legacy_derived_and_missing() -> None:
    corn = import_legacy.load("corn")
    c = publish.cost("corn", "Trivapro (foliar)", corn)
    assert (c.default, c.rate, c.applications, c.basis) == (20.23, "13.7 fl oz", 1, "legacy")
    assert c.source.startswith("legacy default")
    c = publish.cost("corn", "Xyway LFR (at planting) fb Lucento (foliar)", corn)
    assert c.default == pytest.approx(22.98 + 18.55) and c.basis == "derived" and c.notes
    soy = import_legacy.load("soybean")
    c = publish.cost("soybean", "fluazinam (Omega/Lektivar) @ R1 fb R3", soy)
    assert c.default == pytest.approx(2 * 59.04) and "2 × Omega @ R3" in c.source and c.applications == 2
    c = publish.cost("soybean", "Heads Up @ planting (seed treatment)", soy)
    assert (c.default, c.basis, c.source, c.applications) == (None, None, None, 0)  # missing is null, never 0
    with pytest.raises(publish.PublishError, match="neither"):
        publish.cost("corn", "Something new (foliar)", corn)


def test_at_planting_from_the_name() -> None:
    assert publish.at_planting("Xyway LFR (at planting)", 0)
    assert publish.at_planting("Heads Up @ planting (seed treatment) fb Domark @ R3", 1)
    assert not publish.at_planting("Trivapro (foliar)", 1)
    with pytest.raises(publish.PublishError, match="no sprayer pass"):
        publish.at_planting("Trivapro (foliar)", 0)


def test_class_names_and_ranges() -> None:
    assert publish.class_name("None or trace (under 1%)") == "None or trace"
    assert publish.class_name("Class 0") == "Class 0"
    assert publish.class_range(0, 1, "%") == "under 1%"
    assert publish.class_range(1, 5, "%") == "1–5%"
    assert publish.class_range(20, None, "%") == "20% or more"
    assert publish.class_range(5, 20, "DIX") == "5–20 DIX"
    assert publish.class_range(20, None, "DIX") == "20 DIX or more"
    c = publish.pressure_classes(classes(), 0.1, "%")[1]
    assert (c["name"], c["range"], c["label"]) == ("Class 1", "1–5%", "Class 1 (1–5%)")


def test_new_ids_follow_the_legacy_ones() -> None:
    for crop in publish.CROPS:
        legacy = {p["id"] for p in import_legacy.load(crop)["programs"]}
        new = [n.id for n in publish.NEW[crop].values()]
        assert len(set(new)) == len(new) and not set(new) & legacy
        assert all(i > max(legacy) for i in new)


def test_agreement_in_reml_standard_errors() -> None:
    fj = {
        "model": {"fixed": ["intercept", "disease_diff"]},
        "programs": [
            {
                "name": "A",
                "coefficients": {"intercept": 0.0, "disease_diff": 1.0},
                "covariance": [[0, 0], [0, 0.04]],
            }
        ],
    }
    summary = {
        "terms": ["intercept", "disease_diff"],
        "programs": {"A": {"mean": np.array([0.0, 0.9]), "covariance": np.diag([0.0, 0.05])}},
    }
    (row,) = publish.agreement(fj, summary, ["A"])  # the intercept (SE 0, fixed at 0) is skipped
    assert row["term"] == "disease_diff" and row["z"] == pytest.approx(-0.5)


def test_behaviour_checks_summarise_fit_json() -> None:
    fj = {"checks": {"signs": [{"program": "P", "against_common": True}], "losses": [], "ranks": []}}
    out = {c["name"].split(" ")[0]: c for c in publish.behaviour_checks(fj)}
    assert out["signs"]["result"] == "flagged" and "P" in out["signs"]["detail"]
    assert out["losses"]["result"] == "passed"


def test_the_version_hashes_the_content_not_the_commit() -> None:
    data = json.loads((PARAMS_DIR / "corn.json").read_text())
    v = publish.versioned(data)["version"]
    assert v == data["version"]  # the published file is its own content's version
    other = json.loads(json.dumps(data))
    other["provenance"]["fit"]["pipeline_commit"] = "something else"
    other["provenance"]["fit"]["published"] = "2030-01-01"
    assert publish.versioned(other)["version"] == v
    other["programs"][0]["coefficients"]["intercept"] += 1e-9
    assert publish.versioned(other)["version"] != v


def test_pays_check_reads_the_published_parameters() -> None:
    params = parse_params(json.loads((PARAMS_DIR / "alfalfa.json").read_text()))
    check = publish.pays_check(params)
    assert check["result"] == "info" and check["detail"].startswith("nowhere:")


def test_published_terms_evaluate_as_the_fit_built_them() -> None:
    """The API's terms (cpn_roi.roi) for each smooth form equal the fit's design columns."""
    import pandas as pd

    from cpn_roi.params import Form
    from cpn_roi.roi import terms
    from pipeline.fit import response

    for spec in (
        {"kind": "level", "knot": 5, "shape": "exp", "saturation": 0.3},
        {"kind": "level", "knot": 5, "shape": "hyperbolic"},
        {"kind": "averted", "k": 20, "shape": "log"},
        {"kind": "saturating", "saturation": 0.3},
    ):
        form = Form(name="x", expression="…", terms=publish.form_terms({"name": "x", "spec": spec}))
        fit_form = response.form_from_spec(spec)
        for sev in (0.0, 1.0, 2.5, 10.0, 60.0):
            theta = 0.4
            api = terms(form, {"severity": theta}, {"severity": sev})
            r = pd.DataFrame(
                {
                    "severity_check": [sev],
                    "severity_treated": [theta * sev],
                    "disease_diff": [(1 - theta) * sev / 100],
                }
            )
            assert api == pytest.approx(fit_form.columns(r).to_numpy()[0].tolist(), abs=1e-12)
