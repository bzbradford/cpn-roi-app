from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from cpn_roi.api.app import app
from cpn_roi.params import CROPS, load_params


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


def test_unknown_crop_is_404(client: TestClient) -> None:
    assert client.get("/v1/crops/wheat").status_code == 404
    assert client.get("/v1/crops/wheat/parameters").status_code == 404
    assert client.post("/v1/roi/wheat", json={}).status_code == 404


def test_parameters(client: TestClient) -> None:
    body = client.get("/v1/crops/corn/parameters").json()
    assert body["model"] == "severity_linear"
    assert "b0" in body["programs"][0]


def test_roi_with_defaults(client: TestClient) -> None:
    r = client.post("/v1/roi/corn", json={})
    assert r.status_code == 200
    body = r.json()
    assert body["defaults_applied"] == ["yield", "price", "severity", "application_cost"]
    assert body["probability_basis"] == "mean_response"
    assert body["probability_note"]
    assert body["source"]["doi"]
    first = body["results"][0]
    assert first["net_benefit"] == pytest.approx(first["breakeven_cost"] - first["total_cost"], abs=0.011)
    assert first["net_benefit_low"] <= first["net_benefit"] <= first["net_benefit_high"]


def test_roi_with_choices(client: TestClient) -> None:
    ids = [p.id for p in load_params("soybean").programs[:3]]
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
    assert body["left_out"] == [ids[1]]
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
    assert [s["program_id"] for s in sw["series"]] == [p.id for p in load_params("corn").programs]
    for i, severity in enumerate(sw["values"]):
        single = client.post("/v1/roi/corn", json={"inputs": {"price": 4.5, "severity": severity}}).json()
        for x in single["results"]:
            s = next(s for s in sw["series"] if s["program_id"] == x["program_id"])
            assert s["net_benefit"][i] == x["net_benefit"]
            assert s["breakeven_probability"][i] == x["breakeven_probability"]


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
    interval = schemas["AlfalfaInputs"]["properties"]["cutting_interval"]["anyOf"][0]
    assert interval["enum"] == [30, 40]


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
    names = [t["name"] for t in mcp(client, "tools/list", version=v)["tools"]]
    assert names == ["list_crops", "get_crop", "calculate_roi", "sweep_roi"]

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
