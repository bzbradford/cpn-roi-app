"""The calculator as MCP tools, served by the API at /mcp (streamable HTTP, stateless).

The tools call the same service and return the same models as the REST endpoints.
"""

from __future__ import annotations

import os
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

from ..params import CROPS, load_params
from ..service import DEFAULT_LEVEL, InputError, calculate, sweep
from . import models

Crop = Literal["corn", "soybean", "alfalfa"]
assert set(Crop.__args__) == set(CROPS)  # type: ignore[attr-defined]


def _inputs_help() -> str:
    lines = []
    for crop in CROPS:
        p = load_params(crop)
        parts = [
            f"{name} ({spec.unit}, {spec.min:g}–{spec.max:g}, default {spec.default:g})"
            for name, spec in p.inputs.items()
        ]
        lines.append(f"- {crop}: " + "; ".join(parts))
    return "\n".join(lines)


INSTRUCTIONS = """Crop Protection Network fungicide return-on-investment calculator (corn, soybean white mold,
alfalfa), from multi-year university fungicide trials. Results are estimates, not predictions: report the
numbers as the tool returns them, with their intervals, the probability note and the source, and say which
inputs were defaults."""

mcp_server = MCPServer("cpn-fungicide-roi", instructions=INSTRUCTIONS)


@mcp_server.tool()
def list_crops() -> list[models.CropSummary]:
    """List the crops the calculator covers, with their parameter versions and input names."""
    return [models.crop_summary(c) for c in CROPS]


@mcp_server.tool()
def get_crop(crop: Crop) -> models.CropSpecOut:
    """A crop's inputs (units, ranges, defaults, presets), fungicide programs (ids, rates, applications,
    default costs) and data sources. Use it to find program ids and sensible inputs before calculate_roi."""
    return models.crop_spec(crop)


@mcp_server.tool(
    description=f"""Rank a crop's fungicide programs by expected net benefit ($/acre).

Returns, per program: expected yield preserved and net benefit with a confidence interval, the breakeven
cost, and the breakeven probability (see probability_note in the result for what it covers).

inputs: by name, any left out take their defaults (listed in defaults_applied). Severity and defoliation
are percentages (5 = 5%). Inputs per crop:
{_inputs_help()}

costs: product cost overrides by program id ($/acre for the whole program); null leaves a program out.
programs: only these program ids. level: confidence level of the intervals (default {DEFAULT_LEVEL})."""
)
def calculate_roi(
    crop: Crop,
    inputs: dict[str, float] | None = None,
    costs: dict[int, float | None] | None = None,
    programs: list[int] | None = None,
    level: float = DEFAULT_LEVEL,
) -> models.RoiResponse:
    try:
        calc = calculate(crop, inputs=inputs, costs=costs, programs=programs, level=level)
    except InputError as e:
        raise ToolError(f"Invalid request: {e}") from e
    return models.roi_response(calc)


@mcp_server.tool()
def sweep_roi(
    crop: Crop,
    vary: str,
    values: list[float] | None = None,
    inputs: dict[str, float] | None = None,
    costs: dict[int, float | None] | None = None,
    programs: list[int] | None = None,
    level: float = DEFAULT_LEVEL,
) -> models.SweepResponse:
    """How each program's results change across values of one input, every other input held fixed: for
    what-if questions ("what if severity is higher?", "at what price does this program pay?").

    vary: an input name (as in calculate_roi). values: in that input's units, sorted ascending (default: about 20 round
    values across its range). Other arguments as in calculate_roi. Returns one series per program, with
    an entry per value: expected yield preserved, net benefit with its interval, breakeven probability."""
    try:
        sw = sweep(crop, vary, values=values, inputs=inputs, costs=costs, programs=programs, level=level)
    except InputError as e:
        raise ToolError(f"Invalid request: {e}") from e
    return models.sweep_response(sw)


def mcp_transport_security() -> TransportSecuritySettings:
    """DNS-rebinding protection: on, for localhost, unless CPN_ROI_ALLOWED_HOSTS names the deployed hosts
    (comma-separated, e.g. "roi.example.org,*.workers.dev") or is "*" (off: a public, read-only API)."""
    hosts = os.environ.get("CPN_ROI_ALLOWED_HOSTS", "").strip()
    if hosts == "*":
        return TransportSecuritySettings(enable_dns_rebinding_protection=False)
    allowed = ["127.0.0.1:*", "localhost:*", "[::1]:*", "testserver"]
    allowed += [h.strip() for h in hosts.split(",") if h.strip()]
    origins = ["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]
    origins += [f"https://{h}" for h in allowed[4:]]
    return TransportSecuritySettings(allowed_hosts=allowed, allowed_origins=origins)
