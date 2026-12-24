"""The publish step's pieces (pipeline/publish.py) on small inputs: no sampler, no build directory."""

from __future__ import annotations

import json

import numpy as np
import pytest

from cpn_roi.params import PARAMS_DIR, parse_params
from cpn_roi.products import load_products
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
    assert [c["representative_severity"] for c in publish.pressure_classes(classes(), 0.1, "%", 50)] == [
        0.4,
        2.7,
        12.0,
    ]
    assert [c["representative_severity"] for c in publish.pressure_classes(classes(), 1, "DIX", 40)] == [
        0,
        3,
        12,
    ]
    c = publish.pressure_classes(classes(), 0.1, "%", 50)
    assert c[1]["severities"] == [1.347, 2.694, 4.041]  # the class's trials (D21): the API averages over them
    assert c[0]["thin"] and "thin" in c[0]["description"] and not c[1]["thin"]
    assert "5% or more" in c[2]["description"]


def test_a_class_never_averages_over_a_severity_the_calculator_refuses() -> None:
    """D44: trials above the severity input's maximum count at it, in the severities, the median and the text."""
    c = publish.pressure_classes(classes(), 0.1, "%", 15)[2]  # its trials: 6, 12 and 18
    assert c["severities"] == [6.0, 12.0, 15] and c["representative_severity"] == 12.0 and c["trials"] == 6
    assert (
        "median 12%, mean 11%; the 1 above 15%, the highest severity the calculator takes, counts as 15"
        in (c["description"])
    )
    c = publish.pressure_classes(classes(), 0.1, "%", 10)[2]
    assert (
        c["severities"] == [6.0, 10, 10]
        and c["representative_severity"] == 10
        and "the 2 above" in c["description"]
    )
    assert "above" not in publish.pressure_classes(classes(), 0.1, "%", 18)[2]["description"]


def test_a_file_whose_class_passes_the_inputs_maximum_does_not_load() -> None:
    data = json.loads((PARAMS_DIR / "corn.json").read_text())
    assert max(data["pressure_classes"][-1]["severities"]) == data["inputs"]["severity"]["max"] == 50
    data["pressure_classes"][-1]["severities"][0] = 87.9
    with pytest.raises(ValueError, match="above the input's maximum"):
        parse_params(data)


def test_the_default_class_is_the_configured_one_and_not_thin(monkeypatch) -> None:
    cs = publish.pressure_classes(classes(), 0.1, "%", 50)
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


def test_fit_notes_name_the_scale_and_corns_inoculation_term() -> None:
    fj = {"model": {"form": {"scale": "log", "nuisance": ["inoculated"]}}}
    assert publish.fit_notes("corn", fj) == [publish.SCALE_NOTE, publish.INOCULATION_NOTE]
    assert publish.fit_notes("alfalfa", fj) == [publish.SCALE_NOTE]
    assert publish.fit_notes("alfalfa", {"model": {"form": {}}}) == []
    assert "did not pass" in publish.fit_notes("corn", {"model": {"form": {}}})[0]


def test_white_molds_notes_count_and_name_the_programs_from_the_fit() -> None:
    fj = {
        "model": {"form": {}, "program_rule": {"too_few": ["C"], "not_published": {"D": "no control"}}},
        "programs": [{"name": n, "data": {"publish": n in "AB"}} for n in "ABCD"],
    }
    slope, few, named = publish.fit_notes("soybean", fj)
    assert "(4 programs fitted, 2 published)" in slope
    assert "C stay in the fit" in few and "D stays in the fit but is not published: no control." in named


def test_program_specs_legacy_new_and_from_parts() -> None:
    catalog = load_products()
    corn = import_legacy.load("corn")
    c = publish.program_spec("corn", "Trivapro (foliar)", corn, catalog)
    assert (c.rate, c.applications, c.parts) == (
        "13.7 fl oz",
        1,
        [{"product": "trivapro", "rate": 13.7, "uses": 1}],
    )
    c = publish.program_spec("corn", "Xyway LFR (at planting) fb Lucento (foliar)", corn, catalog)
    assert [x["product"] for x in c.parts] == ["xyway-lfr", "lucento"] and c.applications == 1 and c.notes
    soy = import_legacy.load("soybean")
    c = publish.program_spec("soybean", "Endura @ R1 fb R3", soy, catalog)
    assert (c.rate, c.parts) == ("8 oz ea.", [{"product": "endura", "rate": 8.0, "uses": 2}])  # RATE_FIX
    c = publish.program_spec("soybean", "Cobra @ V4/V5 fb Domark @ R3", soy, catalog)
    assert (c.rate, c.applications) == ("8 + 5 fl oz", 2) and [x["product"] for x in c.parts] == [
        "cobra",
        "domark",
    ]
    with pytest.raises(publish.PublishError, match="neither"):  # not published (D43)
        publish.program_spec("soybean", "Heads Up @ planting (seed treatment)", soy, catalog)
    base = publish.crop_base("soybean-foliar")
    c = publish.program_spec("soybean-foliar", "Delaro Complete @ R3 fb R5", base, catalog)
    assert (c.rate, c.applications) == ("8 fl oz ea.", 2)
    c = publish.program_spec(
        "soybean-foliar", "chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3", base, catalog
    )
    assert (c.rate, c.applications) == ("36 + 4 + 20 fl oz", 1)  # a tank mix: one pass
    with pytest.raises(publish.PublishError, match="neither"):
        publish.program_spec("corn", "Something new (foliar)", corn, catalog)


def test_the_cost_check_stops_on_a_problem() -> None:
    catalog = load_products()
    data = json.loads((PARAMS_DIR / "soybean.json").read_text())
    check = publish.cost_check("soybean", data["programs"], catalog)
    assert check["result"] == "info" and "Endura @ R3 41.32 → 35.72" in check["detail"]
    bad = json.loads(json.dumps(data["programs"]))
    next(p for p in bad if p["name"] == "Endura @ R3")["rate"] = "8 fl oz"  # the legacy spelling
    with pytest.raises(publish.PublishError, match="Endura's unit, oz"):
        publish.cost_check("soybean", bad, catalog)
    bad = json.loads(json.dumps(data["programs"]))
    next(p for p in bad if p["name"] == "Miravis Neo @ R3")["parts"][0]["rate"] = 9  # not its rate text's
    with pytest.raises(publish.PublishError, match="doesn't give Miravis Neo's 9 fl oz"):
        publish.cost_check("soybean", bad, catalog)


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
    c = publish.pressure_classes(classes(), 0.1, "%", 50)[1]
    assert (c["name"], c["range"], c["label"]) == ("Class 1", "1–5%", "Class 1 (1–5%)")


def test_new_ids_follow_the_legacy_ones() -> None:
    for crop in publish.CROPS:
        if crop in publish.BASES:  # no legacy app: its own ids (`SURVEY_IDS`)
            continue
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
    hidden = {"program": "Q", "against_common": True}  # fitted, not published: not the users' concern
    fj = {
        "programs": [{"name": "P", "data": {"publish": True}}, {"name": "Q", "data": {"publish": False}}],
        "checks": {
            "signs": [{"program": "P", "against_common": True}, hidden],
            "losses": [hidden],
            "ranks": [],
        },
    }
    out = {c["name"].split(" ")[0]: c for c in publish.behaviour_checks(fj)}
    assert out["signs"]["result"] == "flagged" and out["signs"]["detail"] == "1 flagged: P"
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
    assert check["detail"].endswith(f"(default prices of catalog {load_products().version})")


def test_pays_check_and_served_price_from_the_catalog_given() -> None:
    """The crop file's checks use the catalog `build` checks the parts against, not params/products.json."""
    params = _soybean()
    catalog = load_products()
    free = catalog.model_copy(
        update={
            "version": "test-free",
            "products": [p.model_copy(update={"default_price": 0.0}) for p in catalog.products],
        }
    )
    assert publish.pays_check(params, free)["detail"].endswith("(default prices of catalog test-free)")
    base = {r["program"]: r["net"] for r in publish.served(params)}
    given = {r["program"]: r["net"] for r in publish.served(params, free)}
    assert set(given) >= set(base) and all(given[k] > base[k] for k in base)  # no product cost: more net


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


def _soybean():
    return parse_params(json.loads((PARAMS_DIR / "soybean.json").read_text()))


def test_field_sd_beside_reml_is_a_diagnostic() -> None:
    """Review C, R2, then D28: the published field SD beside REML's at each class's representative severity,
    reported against a line, never refusing publication."""
    params = _soybean()
    published = params.field_sd.at

    check, rows = publish.field_sd_check(params, lambda s: published(s) / 1.1)
    assert check["result"] == "info" and "diagnostic" in check["name"]
    assert [r["class"] for r in rows] == [c.id for c in params.pressure_classes]
    assert all(r["ratio"] == pytest.approx(1.1) and not r["over"] for r in rows)

    for f in (1 / 1.6, 1.6):  # beyond the line either way: listed, not refused
        check, rows = publish.field_sd_check(params, lambda s, f=f: published(s) * f)
        assert (
            check["result"] == "info"
            and "beyond the line" in check["detail"]
            and any(r["over"] for r in rows)
        )

    # near zero severity the ratio is ill-conditioned: the absolute floor (half a point) sets the line
    top = max(published(float(c.representative_severity)) for c in params.pressure_classes)
    small = 0.004 / top  # scales the published SDs to at most 0.4 points
    monkey = params.model_copy(
        update={
            "field_sd": params.field_sd.model_copy(
                update={
                    "log_variance": [
                        params.field_sd.log_variance[0] + 2 * np.log(small),
                        *params.field_sd.log_variance[1:],
                    ]
                }
            )
        }
    )
    check, rows = publish.field_sd_check(monkey, lambda s: monkey.field_sd.at(s) / 3)
    assert not any(r["over"] for r in rows) and all(r["limit"] == publish.FIELD_SD_ABS for r in rows)


def test_served_is_the_services_default_answer() -> None:
    from cpn_roi import service

    params = _soybean()
    rows = publish.served(params)
    calc = service.calculate("soybean")
    assert [r["program"] for r in rows] == [r.program for r in calc.results]
    assert [r["rank"] for r in rows] == list(range(1, len(rows) + 1))
    assert rows[0]["net"] == pytest.approx(calc.results[0].economics.net_benefit)
    assert rows[0]["chance"] == pytest.approx(calc.results[0].economics.breakeven_probability)


def test_sensitivity_summary_and_check() -> None:
    base = [
        {"program": "A", "rank": 1, "net": 10.0, "chance": 0.6},
        {"program": "B", "rank": 2, "net": 5.0, "chance": 0.55},
        {"program": "C", "rank": 3, "net": -4.0, "chance": 0.4},
    ]
    swapped = [
        {"program": "B", "rank": 1, "net": 9.0, "chance": 0.58},
        {"program": "A", "rank": 2, "net": 8.5, "chance": 0.57},
        {"program": "C", "rank": 3, "net": 1.0, "chance": 0.5},
    ]
    alts = dict.fromkeys(publish.SENSITIVITY, base) | {"program-SD priors × 2": swapped}
    s = publish.sensitivity_summary(base, alts)
    assert s["heterogeneity priors × 0.5"] == {
        "programs": 3, "max_abs_dchance": 0.0, "max_abs_dnet": 0.0, "rank_changes": [], "pays": 2, "top": "A",
    }  # fmt: skip
    moved = s["program-SD priors × 2"]
    assert moved["rank_changes"] == ["A", "B"] and moved["top"] == "B" and moved["pays"] == 3
    assert moved["max_abs_dnet"] == pytest.approx(5.0) and moved["max_abs_dchance"] == pytest.approx(0.1)
    field = {"published": 0.12, **dict.fromkeys(publish.SENSITIVITY, 0.125)}
    check = publish.sensitivity_check(_soybean(), base, s, field)
    assert check["result"] == "info" and "0.1250 / 0.1200 / 0.1250" in check["detail"]
    assert "2 of 3 programs change rank" in check["detail"]


def test_a_stale_comparison_report_is_named(tmp_path, monkeypatch, capsys) -> None:
    """Review C, R2: publish says when bayes.md describes another fit, model version or priors."""
    from pipeline.fit import bayes

    monkeypatch.setattr(publish, "BUILD", tmp_path)
    monkeypatch.setattr(bayes, "BUILD", tmp_path)
    (tmp_path / "corn").mkdir()
    (tmp_path / "corn" / "fit.json").write_text(json.dumps({"fitted": "2026-12-13"}))
    priors = {"groups_total_sd_halfnormal": 0.1}
    assert "No comparison report" in publish.comparison_report("corn", priors)
    stamp = bayes.fit_stamp("corn")
    assert stamp["fitted"] == "2026-12-13" and stamp["version"] == bayes.VERSION

    def report(**changes) -> str:
        current = {
            "fitted": "2026-12-13",
            "fit": stamp,
            "version": bayes.VERSION,
            "model": {"priors": priors},
        }
        (tmp_path / "corn" / "bayes.json").write_text(json.dumps(current | changes))
        return publish.comparison_report("corn", priors)

    capsys.readouterr()
    assert "describes this model" in report() and capsys.readouterr().err == ""
    assert "stale" in report(version="pipeline.fit.bayes 1") and "warning" in capsys.readouterr().err
    assert "another fit.json" in report(fit={"sha256": "0" * 64})
    assert "priors differ" in report(model={"priors": {"group_sd_halfnormal": {"trial": 0.1}}})


def test_inputs_are_the_legacy_ones_adjusted() -> None:
    """The yield is described as the yield without a fungicide (Q8f), soybean's default is 55 (Q8b), and
    alfalfa has no RFQ input (D24)."""
    classes = [
        {"id": publish.DEFAULT_CLASS[c], "thin": False, "representative_severity": 7} for c in publish.CROPS
    ]
    for crop, cls in zip(publish.CROPS, classes, strict=True):
        legacy = publish.crop_base(crop)
        ins, default = publish.inputs(crop, legacy, [cls])
        assert default == cls["id"]
        assert "without a fungicide" in ins["yield"]["description"]
        assert "rfq" not in ins
        if crop not in publish.BASES:  # the legacy file is untouched
            assert legacy["inputs"]["yield"]["description"] != ins["yield"]["description"]
    assert publish.inputs("soybean", import_legacy.load("soybean"), [classes[1]])[0]["yield"]["default"] == 55
    assert "rfq" in import_legacy.load("alfalfa")["inputs"]


def test_both_soybean_crops_share_the_yield_and_price_inputs() -> None:
    """White mold and foliar diseases: one yield and price input (the maintainer, 2026-12-19), 55 bu/acre up
    to 100 (the legacy white mold app stopped at 80)."""
    got = []
    for crop in publish.SOYBEAN_CROPS:
        cls = {"id": publish.DEFAULT_CLASS[crop], "thin": False, "representative_severity": 7}
        ins = publish.inputs(crop, publish.crop_base(crop), [cls])[0]
        got.append({k: ins[k] for k in ("yield", "price")})
    assert got[0] == got[1]
    assert (got[0]["yield"]["default"], got[0]["yield"]["max"], got[0]["price"]["default"]) == (55, 100, 12)
    assert import_legacy.load("soybean")["inputs"]["yield"]["max"] == 80  # the legacy file is untouched


def test_only_corn_has_its_own_application_cost() -> None:
    """D49: corn's default is $12/acre (sprayed over a tall crop), sourced in its notes; the others stay at $10."""
    got = {}
    for crop in publish.CROPS:
        base = publish.crop_base(crop)
        cls = {"id": publish.DEFAULT_CLASS[crop], "thin": False, "representative_severity": 7}
        cost = publish.inputs(crop, base, [cls])[0]["application_cost"]
        got[crop] = cost["default"]
        assert base["inputs"]["application_cost"]["default"] == 10  # the base is untouched
        assert {**cost, "default": 10} == base["inputs"]["application_cost"]  # nothing else moves
    assert got == {"corn": 12, "soybean": 10, "soybean-foliar": 10, "alfalfa": 10}
    assert any("application cost, $12 per acre" in n and "A3-10" in n for n in publish.NOTES["corn"])


def test_caution_when_one_site_holds_nearly_all_the_trials() -> None:
    sites = [
        {"site": "WI_Arlington", "trials": 11, "rows": 251},
        {"site": "WI_North-Waupaca", "trials": 2, "rows": 4},
    ]
    text = publish.caution({"sites": sites})
    assert text is not None and "11 of the 13 trials" in text and "251 of the 255 comparisons" in text
    assert "Arlington, WI" in text
    spread = [{"site": f"IA_{i}", "trials": 3, "rows": 30} for i in range(5)]
    assert publish.caution({"sites": spread}) is None  # no site near ONE_SITE_SHARE
    assert publish.caution({}) is None  # a fit that does not record its sites


def test_a_crop_without_a_legacy_app_has_its_own_base_and_ids() -> None:
    ids = publish.SURVEY_IDS["soybean-foliar"]
    assert sorted(ids.values()) == list(range(1, len(ids) + 1))
    base = publish.crop_base("soybean-foliar")
    assert base["programs"] == [] and base["provenance"]["citation"] is None
    assert base["inputs"]["yield"]["default"] == 55 and base["inputs"]["yield"]["max"] == 100
    assert publish.NAMES["soybean"] == "Soybean: white mold"
