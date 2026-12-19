"""The calculator as MCP tools, served by the API at /mcp (streamable HTTP, stateless).

The tools call the same service and return the same models as the REST endpoints.
"""

from __future__ import annotations

import os
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

from ..efficacy import EfficacyParams, QueryError, efficacy_crops, load_efficacy, query
from ..params import CROPS, load_params
from ..service import DEFAULT_LEVEL, InputError, calculate, sweep
from . import models

Crop = Literal["corn", "soybean", "soybean-foliar", "alfalfa"]
assert set(Crop.__args__) == set(CROPS)  # type: ignore[attr-defined]


def _inputs_help() -> str:
    lines = []
    for crop in CROPS:
        p = load_params(crop)
        parts = [
            f"{name} ({spec.unit}, {spec.min:g}–{spec.max:g}, default {spec.default:g})"
            for name, spec in p.inputs.items()
        ]
        classes = ", ".join(f"{c.id} ({c.representative_severity:g})" for c in p.pressure_classes)
        lines.append(f"- {crop}: " + "; ".join(parts) + f". Pressure classes ({p.severity_input}): {classes}")
    return "\n".join(lines)


INSTRUCTIONS = """Crop Protection Network fungicide return-on-investment calculator (corn, soybean (white mold),
soybean (foliar diseases) and alfalfa), from multi-year university fungicide trials. Results are estimates,
not predictions: report the numbers as the tool returns them, with their intervals, the probability note and
the source, say which inputs were defaults, and pass on each program's flags (inputs outside its trials, few trials) and any
programs left out (no default cost)."""

mcp_server = MCPServer("cpn-fungicide-roi", instructions=INSTRUCTIONS)


@mcp_server.tool()
def list_crops() -> list[models.CropSummary]:
    """List the crops the calculator covers, with their parameter versions and input names."""
    return [models.crop_summary(c) for c in CROPS]


@mcp_server.tool()
def get_crop(crop: Crop) -> models.CropSpecOut:
    """A crop's inputs (units, ranges, defaults, presets), the severity scale in words, disease-pressure
    classes, fungicide programs (ids, rates, sprayer passes and whether applied at planting, default costs
    or null with their basis, trials, observed input ranges), the thin-data thresholds and data sources. Use
    it to find program ids, classes and sensible inputs before calculate_roi."""
    return models.crop_spec(crop)


@mcp_server.tool(
    description=f"""Rank a crop's fungicide programs by expected net benefit ($/acre).

Returns, per program: expected yield preserved and net benefit with a confidence interval, the breakeven
cost, the chance to break even (breakeven_probability) and flags. The chance to break even is the chance
the program pays for itself in a field like the user's: it includes the uncertainty in the program's
estimated response and field-to-field variation in the true benefit, from the posterior of a hierarchical
model of the trials; not the trials' plot noise, nor uncertainty in the user's inputs.

Also returns by_pressure_class: for each disease-pressure class, the same calculation at that class's
representative severity with the other inputs, costs and programs as given: how many programs would pay
(n_expected_to_pay of programs), their ids, and the best program with its expected net benefit and chance
to break even. Use it when no program pays at the user's pressure ("would any pay at higher pressure?")
instead of calling sweep_roi.

inputs: by name, any left out take their defaults (listed in defaults_applied). Severity and defoliation
are percentages (5 = 5%); soybean (white mold) severity is the white mold disease index (DIX, 0–100);
soybean-foliar severity is the main foliar disease's, % of leaf area late in the season. Inputs per crop:
{_inputs_help()}

pressure_class: a class id instead of the severity input (not both); the result is calculated at the
class's representative severity (given in pressure_class in the result).
costs: product cost overrides by program id ($/acre for the whole program); null leaves a program out. A
program without a default cost (default_cost null in get_crop) is left out unless given a cost.
programs: only these program ids. level: confidence level of the intervals (default {DEFAULT_LEVEL}).
disease: the main disease in the field, where the crop offers a choice (get_crop's diseases; corn: e.g.
"tar-spot"): each program's control of that disease is used instead of its control over the trials' mix, and
the severity is that disease's. Leave it out (or "unknown") when the disease is not known. Pass on the
thin_disease_data flag when it appears."""
)
def calculate_roi(
    crop: Crop,
    inputs: dict[str, float] | None = None,
    pressure_class: str | None = None,
    costs: dict[int, float | None] | None = None,
    programs: list[int] | None = None,
    level: float = DEFAULT_LEVEL,
    disease: str | None = None,
) -> models.RoiResponse:
    try:
        calc = calculate(
            crop,
            inputs=inputs,
            costs=costs,
            programs=programs,
            level=level,
            pressure_class=pressure_class,
            disease=disease,
        )
    except InputError as e:
        raise ToolError(f"Invalid request: {e}") from e
    return models.roi_response(calc)


@mcp_server.tool()
def sweep_roi(
    crop: Crop,
    vary: str,
    values: list[float] | None = None,
    inputs: dict[str, float] | None = None,
    pressure_class: str | None = None,
    costs: dict[int, float | None] | None = None,
    programs: list[int] | None = None,
    level: float = DEFAULT_LEVEL,
    disease: str | None = None,
) -> models.SweepResponse:
    """How each program's results change across values of one input, every other input held fixed: for
    what-if questions ("what if severity is higher?", "at what price does this program pay?").

    vary: an input name (as in calculate_roi). values: in that input's units, sorted ascending (default: about 20 round
    values across its range). Other arguments (disease included) as in calculate_roi. Returns one series per program, with
    an entry per value: expected yield preserved, net benefit with its interval, the chance to break even,
    and the program's observed range of the varied input (values outside it extrapolate)."""
    try:
        sw = sweep(
            crop,
            vary,
            values=values,
            inputs=inputs,
            costs=costs,
            programs=programs,
            level=level,
            pressure_class=pressure_class,
            disease=disease,
        )
    except InputError as e:
        raise ToolError(f"Invalid request: {e}") from e
    return models.sweep_response(sw)


@mcp_server.tool()
def get_efficacy(crop: str, disease: str | None = None, program: str | None = None) -> EfficacyParams:
    """Fungicide efficacy by disease from the same trials (corn so far): each program's percent control of
    each disease's severity in a typical trial (the median over trials), 100 · (1 − θ), with its 95% interval
    (control_ci) and a 95%
    prediction interval for one new trial (control_pi), trials, years, states, timings and a thin flag.
    Severity control, not yield: for yield and return use calculate_roi. Only program × disease pairs with
    at least report_min trials are listed; the diseases not fitted are listed with their trial counts.

    disease: an id or name to narrow to one disease (e.g. "tar-spot"); program: a program name or its
    calculate_roi program id. Report thin estimates as such and the prediction interval when the question
    is about one field or season."""
    if crop not in efficacy_crops():
        raise ToolError(f"No efficacy for crop {crop!r}; available: {', '.join(efficacy_crops()) or 'none'}")
    try:
        return query(load_efficacy(crop), disease=disease, program=program)
    except QueryError as e:
        raise ToolError(f"Invalid request: {e}") from e


def mcp_transport_security() -> TransportSecuritySettings:
    """DNS-rebinding protection: on, for localhost, unless CPN_ROI_ALLOWED_HOSTS names the deployed hosts
    (comma-separated exact names, no wildcards, e.g. "roi.example.org,cpn-roi.example.workers.dev") or
    is "*" (off: a public, read-only API)."""
    hosts = os.environ.get("CPN_ROI_ALLOWED_HOSTS", "").strip()
    if hosts == "*":
        return TransportSecuritySettings(enable_dns_rebinding_protection=False)
    allowed = ["127.0.0.1:*", "localhost:*", "[::1]:*", "testserver"]
    allowed += [h.strip() for h in hosts.split(",") if h.strip()]
    origins = ["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]
    origins += [f"https://{h}" for h in allowed[4:]]
    return TransportSecuritySettings(allowed_hosts=allowed, allowed_origins=origins)
