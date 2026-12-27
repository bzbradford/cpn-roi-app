from __future__ import annotations

import inspect
import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from cpn_roi.api.app import app
from cpn_roi.params import CROPS, load_params
from cpn_roi.products import application_cost, default_prices, load_products, program_cost
from cpn_roi.service import calculate


def dc(p) -> float | None:
    return program_cost(p.parts, default_prices(load_products()))


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


def test_list_crops(client: TestClient) -> None:
    r = client.get("/v1/crops")
    assert r.status_code == 200
    assert [c["crop"] for c in r.json()] == list(CROPS)


def test_get_crop(client: TestClient) -> None:
    body = client.get("/v1/crops/alfalfa").json()
    assert body["inputs"]["cutting_interval"]["choice_only"] is True
    assert body["inputs"]["yield"]["choice_only"] is False
    assert body["yield_units"] == "dry ton/acre"
    assert len(body["programs"]) == len(load_params("alfalfa").programs)
    assert "theta" not in str(body["programs"])  # coefficients only through /parameters
    assert body["severity_input"] == "defoliation"
    assert body["field_sd"]["at_zero"] > 0 and body["probability_basis"] == "field"
    assert body["provenance"]["checks"] and body["provenance"]["data_export"]
    first = body["programs"][0]
    assert {"trials", "thin", "observed_ranges", "parts", "default_cost"} <= set(first)
    assert body["severity_scale"] == "% defoliation"
    assert body["thin_below"] == 10 and body["class_thin_below"] == 5
    assert body["provenance"]["trials"] > 0 and body["provenance"]["rows"] > body["provenance"]["trials"]
    assert "rfq" not in body["inputs"]  # no RFQ term since D24
    # the scale the coefficients and field SDs are on (D37), in the spec and with every result
    assert body["response_scale"] == load_params("alfalfa").form.scale == "proportion"
    assert client.post("/v1/roi/alfalfa", json={}).json()["response_scale"] == "proportion"
    # the crop-level caution (one site holds nearly all the trials), in the spec and with every result
    assert "one research station" in body["provenance"]["caution"]
    assert (
        client.post("/v1/roi/alfalfa", json={}).json()["source"]["caution"] == body["provenance"]["caution"]
    )
    assert client.get("/v1/crops/corn").json()["provenance"]["caution"] is None
    assert client.post("/v1/roi/alfalfa", json={"inputs": {"rfq": 150}}).status_code == 422


def test_programs_say_their_parts_and_planting(client: TestClient) -> None:
    spec = client.get("/v1/crops/soybean").json()
    programs = {p["name"]: p for p in spec["programs"]}
    assert programs["Cobra @ V4/V5"]["default_cost"] == 2.67
    endura = programs["Endura @ R1 fb R3"]
    assert endura["rate"] == "8 oz ea." and endura["default_cost"] == 2 * 35.72
    assert [(x["product"], x["rate"], x["uses"], x["default_application_cost"]) for x in endura["parts"]] == [
        ("endura", 8, 2, 35.72)
    ]
    assert not programs["Cobra @ V4/V5"]["at_planting"]
    assert "Cobra @ R1" not in programs  # under 5 trials at DIX 20 or more (D21): not published
    assert not any("Heads Up" in name for name in programs)  # no control of white mold in its trials (D43)
    corn = {p["name"]: p for p in client.get("/v1/crops/corn").json()["programs"]}
    planting = corn["Xyway LFR (at planting)"]
    assert planting["at_planting"] and planting["applications"] == 0
    foliar = {p["name"]: p for p in client.get("/v1/crops/soybean-foliar").json()["programs"]}
    oxidate = foliar["OxiDate 2.0 @ R3"]
    assert oxidate["default_cost"] is None and oxidate["parts"][0]["unit"] == "application"


def test_pressure_classes_have_a_name_and_range(client: TestClient) -> None:
    classes = client.get("/v1/crops/corn").json()["pressure_classes"]
    assert [(c["name"], c["range"]) for c in classes] == [
        ("None or trace", "under 1%"),
        ("Low", "1–5%"),
        ("Moderate", "5–20%"),
        ("High", "20% or more"),
    ]
    assert all(c["label"] == f"{c['name']} ({c['range']})" for c in classes)


def test_the_severity_presets_are_the_pressure_classes(client: TestClient) -> None:
    body = client.get("/v1/crops/corn").json()
    classes = body["pressure_classes"]
    assert classes and body["default_pressure_class"] in [c["id"] for c in classes]
    presets = body["inputs"]["severity"]["presets"]
    assert presets == {c["label"]: c["representative_severity"] for c in classes}
    default = next(c for c in classes if c["id"] == body["default_pressure_class"])
    assert body["inputs"]["severity"]["default"] == default["representative_severity"]


def test_unknown_crop_is_404(client: TestClient) -> None:
    assert client.get("/v1/crops/wheat").status_code == 404
    assert client.get("/v1/crops/wheat/parameters").status_code == 404
    assert client.post("/v1/roi/wheat", json={}).status_code == 404


def test_parameters(client: TestClient) -> None:
    body = client.get("/v1/crops/corn/parameters").json()
    names = [t["name"] for t in body["form"]["terms"]]
    assert names[0] == "intercept" and names[-1] == "disease_diff"
    assert len(body["programs"][0]["covariance"]) == len(names)
    assert body["programs"][0]["theta_se"]["severity"] > 0


def test_roi_with_defaults(client: TestClient) -> None:
    r = client.post("/v1/roi/corn", json={})
    assert r.status_code == 200
    body = r.json()
    assert body["defaults_applied"] == ["yield", "price", "severity", "application_cost"]
    assert body["probability_basis"] == "field"
    assert "field-to-field" in body["probability_note"]
    assert body["severity_given_as"] == "default"
    assert body["pressure_class"]["id"] == load_params("corn").default_pressure_class
    assert 0 < body["field_sd"] < 0.2
    assert body["source"]["doi"]
    first = body["results"][0]
    assert first["net_benefit"] == pytest.approx(first["breakeven_cost"] - first["total_cost"], abs=0.011)
    assert first["net_benefit_low"] <= first["net_benefit"] <= first["net_benefit_high"]
    by_class = {c["pressure_class"]: c for c in body["by_pressure_class"]}
    assert list(by_class) == [c.id for c in load_params("corn").pressure_classes]
    here = by_class[body["pressure_class"]["id"]]  # the class the results are at agrees with them
    assert here["severity"] == body["inputs"]["severity"]
    assert here["programs"] == len(body["results"])
    paying = [r["program_id"] for r in body["results"] if r["pay_group"] == "expected_to_pay"]
    assert here["pay_groups"]["expected_to_pay"] == paying
    assert here["pay_group_counts"] == body["pay_group_counts"]
    assert body["pay_group_counts"]["expected_to_pay"] == len(paying)
    band = body["breakeven_band"]
    for r in body["results"]:  # the groups agree with the numbers served
        assert (r["pay_group"] == "expected_to_pay") == (r["net_benefit"] > band)
        assert (r["pay_group"] == "not_expected_to_pay") == (r["net_benefit"] < -band)


def test_the_programs_expected_to_pay_only(client: TestClient) -> None:
    every = client.post("/v1/roi/corn", json={}).json()
    paying = client.post("/v1/roi/corn", json={"pay_groups": ["expected_to_pay"]}).json()
    assert paying["results"] == [r for r in every["results"] if r["pay_group"] == "expected_to_pay"]
    assert paying["pay_groups"] == ["expected_to_pay"] and every["pay_groups"] is None
    same = ("pay_group_counts", "by_pressure_class", "left_out", "field_sd", "breakeven_band")
    assert all(paying[k] == every[k] for k in same)
    none = client.post("/v1/roi/corn", json={"pressure_class": "low", "pay_groups": ["expected_to_pay"]})
    assert none.status_code == 200 and none.json()["results"] == []
    assert none.json()["pay_group_counts"]["not_expected_to_pay"] == len(every["results"])


def test_no_field_singles_out_a_program(client: TestClient) -> None:
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    assert not [f"{n}.{k}" for n, s in schemas.items() for k in s.get("properties", {}) if "best" in k]


def test_roi_with_a_pressure_class(client: TestClient) -> None:
    c = load_params("soybean").pressure_classes[-1]
    body = client.post("/v1/roi/soybean", json={"pressure_class": c.id}).json()
    assert body["severity_given_as"] == "pressure_class"
    assert body["pressure_class"]["id"] == c.id
    assert body["inputs"]["severity"] == c.representative_severity
    same = client.post("/v1/roi/soybean", json={"inputs": {"severity": c.representative_severity}}).json()
    assert same["pressure_class"] is None
    # a class averages over its trials' severities (D21), so it differs from its median severity alone
    assert same["results"] != body["results"]
    assert body["pressure_class"]["severities"] == c.severities
    for r in body["results"]:
        assert isinstance(r["flags"], list) and "thin" in r and "trials" in r
    bad = client.post("/v1/roi/soybean", json={"pressure_class": "extreme"})
    assert bad.status_code == 422
    both = client.post("/v1/roi/soybean", json={"pressure_class": c.id, "inputs": {"severity": 3}})
    assert both.status_code == 422
    assert ["body", "pressure_class"] in [d["loc"] for d in both.json()["detail"]]


def test_left_out_programs_say_why(client: TestClient) -> None:
    params = load_params("soybean")
    priced = [p.id for p in params.programs if dc(p) is not None]
    unpriced = [p.id for p in params.programs if dc(p) is None]
    body = client.post("/v1/roi/soybean", json={"costs": {str(priced[0]): None}}).json()
    reasons = {x["program_id"]: x["reason"] for x in body["left_out"]}
    assert reasons == {priced[0]: "cost_null"} | dict.fromkeys(unpriced, "no_default_cost")


def test_roi_with_choices(client: TestClient) -> None:
    ids = [p.id for p in load_params("soybean").programs if dc(p) is not None][:3]
    r = client.post(
        "/v1/roi/soybean",
        json={
            "inputs": {"severity": 30},
            "costs": {str(ids[0]): 30, str(ids[1]): None},
            "programs": ids,
            "level": 0.9,
        },
    )
    body = r.json()
    assert r.status_code == 200
    assert [x["program_id"] for x in body["left_out"]] == [ids[1]]
    assert {x["program_id"] for x in body["results"]} == {ids[0], ids[2]}
    assert next(x for x in body["results"] if x["program_id"] == ids[0])["cost_source"] == "user"
    assert body["level"] == 0.9


@pytest.mark.parametrize(
    ("body", "loc"),
    [
        ({"inputs": {"severity": 60}}, ["body", "inputs", "severity"]),
        ({"inputs": {"moisture": 1}}, ["body", "inputs", "moisture"]),
        ({"costs": {"999": 1}}, ["body", "costs", "999"]),
        ({"programs": [999]}, ["body", "programs", "999"]),
        ({"level": 1}, ["body", "level"]),
        ({"product_prices": {"no-such": 1}}, ["body", "product_prices", "no-such"]),
        ({"product_prices": {"adastrio": -1}}, ["body", "product_prices", "adastrio"]),
        ({"default_price_change": 26}, ["body", "default_price_change"]),
        ({"pay_groups": ["best"]}, ["body", "pay_groups", 0]),
        ({"pay_groups": []}, ["body", "pay_groups"]),
    ],
)
def test_roi_rejects_bad_requests(client: TestClient, body: dict, loc: list[str]) -> None:
    r = client.post("/v1/roi/corn", json=body)
    assert r.status_code == 422
    assert loc in [d["loc"] for d in r.json()["detail"]]


def test_sweep_matches_single_calculations(client: TestClient) -> None:
    body = {"inputs": {"price": 4.5, "severity": 20}, "vary": "severity", "values": [0, 10, 25]}
    r = client.post("/v1/roi/corn/sweep", json=body)
    assert r.status_code == 200, r.text
    sw = r.json()
    assert sw["values"] == [0, 10, 25]
    assert "severity" not in sw["inputs"] and "severity" not in sw["defaults_applied"]
    priced = [p for p in load_params("corn").programs if dc(p) is not None]
    assert [s["program_id"] for s in sw["series"]] == [p.id for p in priced]
    first = next(s for s in sw["series"] if s["program_id"] == priced[0].id)
    assert first["observed_max"] == priced[0].observed_ranges["severity"].max
    assert [c["id"] for c in sw["pressure_classes"]] == [c.id for c in load_params("corn").pressure_classes]
    for i, severity in enumerate(sw["values"]):
        single = client.post("/v1/roi/corn", json={"inputs": {"price": 4.5, "severity": severity}}).json()
        for x in single["results"]:
            s = next(s for s in sw["series"] if s["program_id"] == x["program_id"])
            assert s["net_benefit"][i] == x["net_benefit"]
            assert s["breakeven_probability"][i] == x["breakeven_probability"]


def test_sweep_groups(client: TestClient) -> None:
    body = {"vary": "price", "values": [3, 5, 7]}
    every = client.post("/v1/roi/corn/sweep", json=body).json()
    paying = client.post("/v1/roi/corn/sweep", json=body | {"pay_groups": ["expected_to_pay"]}).json()
    assert paying["series"] == [s for s in every["series"] if "expected_to_pay" in s["pay_group"]]
    assert 0 < len(paying["series"]) < len(every["series"])
    assert paying["pay_group_counts"] == every["pay_group_counts"]
    for i, counts in enumerate(every["pay_group_counts"]):
        assert counts["expected_to_pay"] == [s["pay_group"][i] for s in every["series"]].count(
            "expected_to_pay"
        )
    # none ever: an empty answer
    low = client.post(
        "/v1/roi/corn/sweep",
        json=body | {"pressure_class": "none-or-trace", "pay_groups": ["expected_to_pay"]},
    )
    assert low.status_code == 200 and low.json()["series"] == []


def test_sweep_defaults_and_errors(client: TestClient) -> None:
    sw = client.post("/v1/roi/alfalfa/sweep", json={"vary": "cutting_interval"}).json()
    assert sw["values"] == [30, 40]
    assert client.post("/v1/roi/corn/sweep", json={"vary": "rfq"}).status_code == 422
    bad = client.post("/v1/roi/corn/sweep", json={"vary": "severity", "values": [5, 70]})
    assert bad.status_code == 422
    assert bad.json()["detail"][0]["loc"] == ["body", "values", "1"]


def test_openapi_carries_the_published_ranges(client: TestClient) -> None:
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    severity = schemas["CornInputs"]["properties"]["severity"]["anyOf"][0]
    assert (severity["minimum"], severity["maximum"]) == (0, 50)
    soy = schemas["SoybeanInputs"]["properties"]["severity"]["anyOf"][0]
    assert soy["maximum"] == 40
    classes = schemas["CornRoiRequest"]["properties"]["pressure_class"]["anyOf"][0]
    assert classes["enum"] == [c.id for c in load_params("corn").pressure_classes]
    interval = schemas["AlfalfaInputs"]["properties"]["cutting_interval"]["anyOf"][0]
    assert interval["enum"] == [30, 40]
    foliar = schemas["SoybeanFoliarInputs"]["properties"]["yield"]["anyOf"][0]
    assert foliar["maximum"] == 100
    assert "SoybeanFoliarSweepRequest" in schemas


MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def mcp(client: TestClient, method: str, params: dict | None = None, version: str | None = None) -> dict:
    headers = MCP_HEADERS | ({"MCP-Protocol-Version": version} if version else {})
    r = client.post(
        "/mcp/", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    )
    assert r.status_code == 200, r.text
    return r.json()["result"]


def test_mcp_tools(client: TestClient) -> None:
    init = mcp(
        client,
        "initialize",
        {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
    )
    v = init["protocolVersion"]
    tools = mcp(client, "tools/list", version=v)["tools"]
    assert [t["name"] for t in tools] == [
        "list_crops",
        "get_crop",
        "calculate_roi",
        "sweep_roi",
        "get_products",
        "get_efficacy",
    ]
    assert "by_pressure_class" in tools[2]["description"]
    assert "product_prices" in tools[2]["description"] and "default_price_change" in tools[2]["description"]

    priced = {"crop": "corn", "product_prices": {"trivapro": 1.5, "tilt": None}, "default_price_change": -5}
    result = mcp(client, "tools/call", {"name": "calculate_roi", "arguments": priced}, version=v)
    assert not result.get("isError")
    rest = client.post("/v1/roi/corn", json={k: v for k, v in priced.items() if k != "crop"}).json()
    assert result["structuredContent"] == rest
    catalog = mcp(client, "tools/call", {"name": "get_products", "arguments": {}}, version=v)
    assert catalog["structuredContent"]["version"] == load_products().version

    result = mcp(
        client,
        "tools/call",
        {"name": "calculate_roi", "arguments": {"crop": "soybean", "inputs": {"severity": 30}}},
        version=v,
    )
    assert not result.get("isError")
    rest = client.post("/v1/roi/soybean", json={"inputs": {"severity": 30}}).json()
    assert result["structuredContent"] == rest  # same service, same numbers

    error = mcp(
        client,
        "tools/call",
        {"name": "calculate_roi", "arguments": {"crop": "corn", "inputs": {"severity": 80}}},
        version=v,
    )
    assert error["isError"]
    assert "between 0 and 50" in error["content"][0]["text"]

    # an argument the tool doesn't have is refused, as REST refuses an unknown field: not answered at the defaults
    for args in ({"crop": "corn", "severity": 30}, {"crop": "corn", "product_price": {"quadris": 1.0}}):
        error = mcp(client, "tools/call", {"name": "calculate_roi", "arguments": args}, version=v)
        name = next(k for k in args if k != "crop")
        assert error["isError"] and name in error["content"][0]["text"]
        assert client.post("/v1/roi/corn", json={name: args[name]}).status_code == 422
    assert all(t["inputSchema"]["additionalProperties"] is False for t in tools)

    by_class = mcp(
        client,
        "tools/call",
        {"name": "calculate_roi", "arguments": {"crop": "corn", "pressure_class": "high"}},
        version=v,
    )
    assert (
        by_class["structuredContent"] == client.post("/v1/roi/corn", json={"pressure_class": "high"}).json()
    )


def test_mcp_pay_groups(client: TestClient) -> None:
    """The filter over MCP: the REST answer, and the same refusals."""
    asked = {"pay_groups": ["expected_to_pay"]}
    varied = asked | {"vary": "price", "values": [3, 7]}
    for tool, path, args in (("calculate_roi", "corn", asked), ("sweep_roi", "corn/sweep", varied)):
        result = mcp(client, "tools/call", {"name": tool, "arguments": {"crop": "corn", **args}})
        assert result["structuredContent"] == client.post(f"/v1/roi/{path}", json=args).json()
        for bad in (["best"], []):
            refused = {"crop": "corn", **args, "pay_groups": bad}
            error = mcp(client, "tools/call", {"name": tool, "arguments": refused})
            assert error["isError"] and "expected_to_pay" in error["content"][0]["text"]


def test_efficacy(client: TestClient) -> None:
    listed = client.get("/v1/efficacy").json()
    assert [e["crop"] for e in listed] == ["corn"]
    assert {"tar-spot", "gray-leaf-spot"} <= {d["id"] for d in listed[0]["diseases"]}
    full = client.get("/v1/efficacy/corn").json()
    assert full["programs"] and full["provenance"]["measure"]
    one = client.get("/v1/efficacy/corn", params={"disease": "Tar spot"}).json()
    assert [d["id"] for d in one["diseases"]] == ["tar-spot"]
    assert {e["disease"] for p in one["programs"] for e in p["estimates"]} == {"tar-spot"}
    est = one["programs"][0]["estimates"][0]
    assert est["control_pi"][0] <= est["control_ci"][0] <= est["control"] <= est["control_ci"][1]
    by_id = client.get(
        "/v1/efficacy/corn", params={"program": str(one["programs"][0]["roi_program_id"])}
    ).json()
    assert [p["name"] for p in by_id["programs"]] == [one["programs"][0]["name"]]
    bad = client.get("/v1/efficacy/corn", params={"disease": "rootworm"})
    assert bad.status_code == 422 and "tar-spot" in bad.json()["detail"][0]["allowed"]
    assert client.get("/v1/efficacy/soybean").status_code == 404


def test_mcp_efficacy_matches_rest(client: TestClient) -> None:
    init = mcp(
        client,
        "initialize",
        {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
    )
    v = init["protocolVersion"]
    args = {"crop": "corn", "disease": "southern-rust"}
    result = mcp(client, "tools/call", {"name": "get_efficacy", "arguments": args}, version=v)
    assert not result.get("isError")
    rest = client.get("/v1/efficacy/corn", params={"disease": "southern-rust"}).json()
    assert result["structuredContent"] == rest


def test_served_under_a_prefix(client: TestClient) -> None:
    """The deployed Worker forwards /api/... unchanged and the container runs with CPN_ROI_ROOT_PATH=/api:
    REST, MCP (a mounted app) and the docs page all work under the prefix. (Not entered as a context: the
    MCP session manager runs once per process, in `client`'s lifespan.)"""
    c = TestClient(app, root_path="/api")
    assert c.get("/api/v1/crops").status_code == 200
    assert "/api/openapi.json" in c.get("/api/docs").text
    r = c.post(
        "/api/mcp/",
        headers=MCP_HEADERS,
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert r.status_code == 200, r.text
    assert r.json()["result"]["tools"]


def test_served_under_the_tools_sites_prefix(client: TestClient) -> None:
    """The tools site's router strips /fungicide-roi and names it in X-Forwarded-Prefix: the same routes answer, and the docs
    page and the schema's server point under /fungicide-roi/api. Anything but one plain segment is ignored."""
    c = TestClient(app, root_path="/api")
    roi = {"X-Forwarded-Prefix": "/fungicide-roi"}
    assert c.get("/api/v1/crops", headers=roi).status_code == 200
    assert "'/fungicide-roi/api/openapi.json'" in c.get("/api/docs", headers=roi).text
    assert c.get("/api/openapi.json", headers=roi).json()["servers"][0] == {"url": "/fungicide-roi/api"}
    r = c.post(
        "/api/mcp/",
        headers={**MCP_HEADERS, **roi},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert r.status_code == 200, r.text
    for bad in ("//evil.example", "/a/b", "/<script>", "roi"):
        assert "'/api/openapi.json'" in c.get("/api/docs", headers={"X-Forwarded-Prefix": bad}).text


def test_soybean_foliar_routes_and_operation_ids(client: TestClient) -> None:
    """The crop id keeps its hyphen in the routes; operation ids are identifiers (`roi_soybean_foliar`)."""
    paths = client.get("/openapi.json").json()["paths"]
    assert paths["/v1/roi/soybean-foliar"]["post"]["operationId"] == "roi_soybean_foliar"
    assert paths["/v1/roi/soybean-foliar/sweep"]["post"]["operationId"] == "sweep_soybean_foliar"
    spec = client.get("/v1/crops/soybean-foliar").json()
    assert spec["response_scale"] == "log" and spec["default_pressure_class"] == "moderate"
    programs = {p["name"]: p for p in spec["programs"]}
    assert programs["Adastrio @ R3"]["default_cost"] == 20.0
    assert programs["OxiDate 2.0 @ R3"]["default_cost"] is None
    body = client.post("/v1/roi/soybean-foliar", json={}).json()
    assert body["crop"] == "soybean-foliar" and body["response_scale"] == "log"
    assert body["pressure_class"]["id"] == "moderate"
    assert {x["reason"] for x in body["left_out"]} == {"no_default_cost"}
    sw = client.post("/v1/roi/soybean-foliar/sweep", json={"vary": "severity", "values": [0, 10]}).json()
    assert sw["values"] == [0, 10]
    assert client.get("/v1/crops/soybean-foliar/parameters").json()["version"] == spec["parameters_version"]


def test_mcp_soybean_foliar_matches_rest(client: TestClient) -> None:
    init = mcp(
        client,
        "initialize",
        {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
    )
    v = init["protocolVersion"]
    args = {"crop": "soybean-foliar", "pressure_class": "high"}
    result = mcp(client, "tools/call", {"name": "calculate_roi", "arguments": args}, version=v)
    assert not result.get("isError")
    rest = client.post("/v1/roi/soybean-foliar", json={"pressure_class": "high"}).json()
    assert result["structuredContent"] == rest
    crops = mcp(client, "tools/call", {"name": "list_crops", "arguments": {}}, version=v)
    assert "soybean-foliar" in str(crops["structuredContent"])


def test_the_crop_spec_lists_its_products(client: TestClient) -> None:
    catalog = load_products()
    for crop in CROPS:
        spec = client.get(f"/v1/crops/{crop}").json()
        assert spec["products_version"] == catalog.version and spec["default_price_change_limit"] == 25
        products = spec["products"]
        used = {x["product"] for p in spec["programs"] for x in p["parts"]}
        assert {x["id"] for x in products} == used
        names = [(x["generic"] is not None, x["name"].casefold()) for x in products]
        assert names == sorted(names)  # branded A–Z, then generics A–Z
        for x in products:
            assert x["default_price"] == catalog.by_id[x["id"]].default_price
            assert x["programs"] == [
                p["id"] for p in spec["programs"] if x["id"] in {y["product"] for y in p["parts"]}
            ]
        for p in spec["programs"]:
            q = next(q for q in load_params(crop).programs if q.id == p["id"])
            assert p["default_cost"] == dc(q)
    corn = {x["id"]: x for x in client.get("/v1/crops/corn").json()["products"]}
    assert corn["quilt-xcel"]["default_application_cost"] == 14.27 and corn["quilt-xcel"]["rate"] == 10.5
    soy = {x["id"]: x for x in client.get("/v1/crops/soybean").json()["products"]}
    assert (
        soy["miravis-neo"]["rate"] == 16
        and soy["miravis-neo"]["other_rates"] == [13.7]
        and "heads-up" not in soy
    )
    endura, domark = soy["endura"], soy["domark"]
    assert endura["default_price_source"] == "2024–25 U.S. fungicide cost summary"
    assert "Endura 8 oz/A" in endura["default_price_detail"] and endura["default_price_quotes"]["count"] == 4
    assert domark["default_price_basis"] == "retailer" and domark["default_price_quotes"]["count"] == 2


def test_product_prices_through_the_api(client: TestClient) -> None:
    body = {
        "product_prices": {"miravis-neo": 2.0, "domark": 2.0, "cobra": None},
        "default_price_change": 5,
    }
    r = client.post("/v1/roi/soybean", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["default_price_change"] == 5 and out["products_version"] == load_products().version
    prices = {x["product"]: x for x in out["prices"]}
    assert prices["miravis-neo"]["source"] == "user" and prices["miravis-neo"]["application_cost"] == 32.0
    assert prices["endura"]["price"] == pytest.approx(prices["endura"]["default_price"] * 1.05)
    results = {x["program"]: x for x in out["results"]}
    assert results["Miravis Neo @ R3"]["product_cost"] == 32.0
    twice = results["fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3"]  # a default moved, and the user's
    fluazinam = prices["fluazinam"]["default_price"] * 1.05
    assert twice["product_cost"] == pytest.approx(application_cost(fluazinam, 12) + 27.4)
    assert [x["product"] for x in twice["parts"]] == ["fluazinam", "miravis-neo"]
    left = {x["program"]: x for x in out["left_out"]}
    assert {x["reason"] for x in left.values()} == {"price_null"}
    assert set(left) == {"Cobra @ V4/V5", "Cobra @ V4/V5 fb Domark @ R3"}
    assert all(x["products"] == ["cobra"] for x in left.values())
    assert all(
        x["products_cleared"] == ["cobra"] and x["products_without_default"] == [] for x in left.values()
    )
    # the per-crop products field takes any catalog id, used by the crop or not (prices are shared)
    assert client.post("/v1/roi/corn", json={"product_prices": {"endura": 4.0}}).status_code == 200
    sw = client.post("/v1/roi/soybean/sweep", json={**body, "vary": "price", "values": [10, 12]}).json()
    assert sw["prices"] == out["prices"] and sw["default_price_change"] == 5


def test_the_product_catalog_route(client: TestClient) -> None:
    body = client.get("/v1/products").json()
    assert body["version"] == load_products().version
    assert len(body["products"]) == len(load_products().products)
    schema = client.get("/openapi.json").json()["components"]["schemas"]["ProductPrices"]
    assert set(schema["properties"]) == {p.id for p in load_products().products}


@pytest.mark.parametrize(
    "body",
    [
        '{"costs": {"1": NaN}}',
        '{"costs": {"1": Infinity}}',
        '{"costs": {"1": 1e9}}',
        '{"inputs": {"price": NaN}}',
        '{"inputs": {"severity": Infinity}}',
        '{"level": NaN}',
        '{"level": 0.9999999999}',
        '{"default_price_change": NaN}',
        '{"product_prices": {"quadris": NaN}}',
        '{"product_prices": {"quadris": 1e306}}',
    ],
)
def test_numbers_no_result_can_come_from_are_refused(client: TestClient, body: str) -> None:
    """NaN, infinite and absurd numbers: a 422 naming the field, not a 500 or a program ranked first at a 100%
    chance (JSON has no NaN, but Python's reader takes it)."""
    r = client.post("/v1/roi/corn", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 422
    assert set(json.loads(body)) & set(map(str, r.json()["detail"][0]["loc"]))


def test_a_class_result_is_described_as_an_average(client: TestClient) -> None:
    """A class averages over its trials' severities (D21): the echoed median severity gives another answer, and
    nothing says otherwise."""
    by_default = client.post("/v1/roi/soybean", json={}).json()
    klass = by_default["pressure_class"]["id"]
    assert (
        client.post("/v1/roi/soybean", json={"pressure_class": klass}).json()["results"]
        == by_default["results"]
    )
    assert "average" in by_default["interval_note"] and "label" in by_default["label_note"]
    schema = json.dumps(client.get("/openapi.json").json())
    assert "at the class's representative severity" not in schema
    assert "representative severity" not in inspect.getdoc(calculate).split("inputs:")[0]


def test_a_sweeps_thin_flags_are_per_value(client: TestClient) -> None:
    """Few trials in the class a severity falls in: true for some values only, never the first one's for all."""
    sw = client.post("/v1/roi/soybean/sweep", json={"vary": "severity"}).json()
    s = next(x for x in sw["series"] if x["program"] == "Endura @ R3")
    assert s["thin"] is False  # 21 trials in all
    assert len(s["thin_at"]) == len(sw["values"]) and 0 < sum(s["thin_at"]) < len(sw["values"])
    for v, thin in zip(sw["values"], s["thin_at"], strict=True):
        one = client.post("/v1/roi/soybean", json={"inputs": {"severity": v}}).json()
        assert next(r for r in one["results"] if r["program"] == "Endura @ R3")["thin"] is thin


def test_an_error_does_not_grow_with_the_request(client: TestClient) -> None:
    for body in (
        {"programs": list(range(1000, 200_000))},
        {"programs": list(range(1000, 1099))},
        {"product_prices": {f"unknown-{i}": 1.0 for i in range(20_000)}},
        {"costs": {str(i): 1.0 for i in range(5000)}},
    ):
        r = client.post("/v1/roi/corn", json=body)
        assert r.status_code == 422 and len(r.content) < 6000, len(r.content)
    r = client.post("/v1/roi/corn", json={"programs": list(range(1000, 1099))}).json()
    assert len(r["detail"]) == 21 and r["detail"][-1]["msg"] == "and 79 more problems"


def test_the_thin_flag_and_the_classes_carry_their_counts(client: TestClient) -> None:
    body = client.post("/v1/roi/soybean", json={"pressure_class": "low"}).json()
    cobra = next(r for r in body["results"] if r["program"] == "Cobra @ V4/V5")
    flag = next(f for f in cobra["flags"] if f["kind"] == "thin_data")
    assert flag["program_trials"] is None and flag["class_trials"] < 5 and flag["pressure_class"] == "low"
    spec = client.get("/v1/crops/alfalfa").json()
    assert spec["class_unit"] == "harvest"
    assert all(c["from_trials"] < c["trials"] for c in spec["pressure_classes"])
    corn = client.get("/v1/crops/corn").json()
    assert corn["class_unit"] == "trial" and corn["pressure_classes"][0]["from_trials"] is None
    xyway = next(p for p in corn["products"] if p["id"] == "xyway-lfr")
    assert (xyway["rate"], xyway["other_rates"]) == (15.2, [8.35, 10.5])
