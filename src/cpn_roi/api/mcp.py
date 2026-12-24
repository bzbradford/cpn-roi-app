"""The calculator as MCP tools, served by the API at /mcp (streamable HTTP, stateless).

The tools call the same service and return the same models as the REST endpoints.
"""

from __future__ import annotations

import os
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import ConfigDict

from ..efficacy import EfficacyParams, QueryError, efficacy_crops, load_efficacy, query
from ..params import CROPS, load_params
from ..products import PRICE_CHANGE_LIMIT, ProductCatalog, load_products
from ..service import DEFAULT_LEVEL, InputError, PayGroup, calculate, sweep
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


INSTRUCTIONS = f"""Crop Protection Network fungicide return-on-investment calculator (corn, soybean (white mold),
soybean (foliar diseases) and alfalfa), from multi-year university fungicide trials. Results are estimates,
not predictions: report the numbers as the tool returns them, with their intervals, the probability note and
the source, say which inputs were defaults, and pass on each program's flags (inputs outside its trials, few trials) and any
programs left out (a product without a price). The intervals are for the average over fields and years, not
one field's range (interval_note).

{models.PAY_GROUP_HELP} Present the programs expected to pay together, as options: don't name a winner, a best
or a top program, and don't read a recommendation into the order. When none is expected to pay, say so, then
which are about break even.

{models.LABEL_HELP} Say so when you compare products."""

mcp_server = MCPServer("cpn-fungicide-roi", instructions=INSTRUCTIONS)


@mcp_server.tool()
def list_crops() -> list[models.CropSummary]:
    """List the crops the calculator covers, with their parameter versions and input names."""
    return [models.crop_summary(c) for c in CROPS]


@mcp_server.tool()
def get_crop(crop: Crop) -> models.CropSpecOut:
    """A crop's inputs (units, ranges, defaults, presets), the severity scale in words, disease-pressure
    classes, its products (ids, units, rate in this crop, default price per unit or null, with the basis and
    source, and the programs that use each), fungicide programs (ids, rates, sprayer passes and whether
    applied at planting, their parts (product, rate, uses) and default cost from the default prices, trials,
    observed input ranges), the thin-data thresholds and data sources. Use it to find program and product
    ids, classes and sensible inputs before calculate_roi."""
    return models.crop_spec(crop)


@mcp_server.tool(
    description=f"""A crop's fungicide programs at the user's inputs: which are expected to pay for themselves, and
how sure that is.

Returns, per program: its group (pay_group), expected yield preserved and net benefit with a confidence interval on that average (not
a range for one field), the breakeven cost, the chance to break even (breakeven_probability) and flags. The chance to break even is the chance
the program pays for itself in a field like the user's: it includes the uncertainty in the program's
estimated response and field-to-field variation in the true benefit, from the posterior of a hierarchical
model of the trials; not the trials' plot noise, nor uncertainty in the user's inputs.

{models.PAY_GROUP_HELP} pay_group_counts gives the number of programs in each group.

pay_groups: return only the programs in these groups. For "which programs are expected to pay for themselves at
these inputs?" send ["expected_to_pay"]. An empty results is an answer: none is. The counts still cover every
program considered (the ones in `programs`, when given), and programs not labeled for the disease named are never
returned by it.

Also returns by_pressure_class: for each disease-pressure class, the same calculation averaged over the
severities of that class's trials, with the other inputs, costs and programs as given: how many programs are in
each group (pay_group_counts, of programs) and their ids (pay_groups). Use it when no program pays at the user's pressure ("would any pay at higher pressure?")
instead of calling sweep_roi.

inputs: by name, any left out take their defaults (listed in defaults_applied). Severity and defoliation
are percentages (5 = 5%); soybean (white mold) severity is the white mold disease index (DIX, 0–100);
soybean-foliar severity is the main foliar disease's, % of leaf area. Inputs per crop:
{_inputs_help()}

pressure_class: a class id instead of the severity input (not both); the result averages over
the severities of the class's trials. The severity echoed in inputs is only their median: to repeat a class
result send pressure_class again, not that number.
product_prices: prices by product id (get_crop's products), in $ per the product's unit: per fl oz or oz
of product, or per acre per application for a product whose unit is "application". A price reaches every
program that uses the product, at that program's rate (a program's product cost is the sum over its parts of
uses × one application's cost: price × rate, to the cent, half-up). null leaves out every program that
uses the product. A product with no default price (default_price null) leaves its programs out unless given a price here. When the user gives
a price per acre for one application, divide it by the product's rate in this crop to get the price per unit.
default_price_change: percent (−{PRICE_CHANGE_LIMIT:g} to {PRICE_CHANGE_LIMIT:g}) added to every default price, e.g. 5 when prices have risen about
5% since the defaults' survey; it does not change prices given in product_prices.
costs: overrides by program id ($/acre for the whole program's products), used in place of its products'
prices; null leaves a program out. Prefer product_prices: one price serves every program.
programs: only these program ids. level: confidence level of the intervals (default {DEFAULT_LEVEL}).
disease: the main disease in the field, where the crop offers a choice (get_crop's diseases; corn: e.g.
"tar-spot"): each program's control of that disease is used instead of its control over the trials' mix, and
the severity is that disease's. Leave it out (or "unknown") when the disease is not known. Pass on the
thin_disease_data flag when it appears. Programs flagged not_labeled are listed last: their products are not labeled
for that disease, so don't recommend them for it."""
)
def calculate_roi(
    crop: Crop,
    inputs: dict[str, float] | None = None,
    pressure_class: str | None = None,
    costs: dict[int, float | None] | None = None,
    programs: list[int] | None = None,
    level: float = DEFAULT_LEVEL,
    disease: str | None = None,
    product_prices: dict[str, float | None] | None = None,
    default_price_change: float = 0.0,
    pay_groups: list[PayGroup] | None = None,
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
            product_prices=product_prices,
            default_price_change=default_price_change,
            pay_groups=pay_groups,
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
    product_prices: dict[str, float | None] | None = None,
    default_price_change: float = 0.0,
    pay_groups: list[PayGroup] | None = None,
) -> models.SweepResponse:
    """How each program's results change across values of one input, every other input held fixed: for
    what-if questions ("what if severity is higher?", "at what price does this program pay?").

    vary: an input name (as in calculate_roi). values: in that input's units, sorted ascending (default: about 20 round
    values across its range). Other arguments (disease, product_prices and default_price_change included) as
    in calculate_roi; pay_groups keeps the programs in one of the groups at one or more of the values, and
    pay_group_counts says how many are in each group at each value. Returns one series per program, with
    an entry per value: expected yield preserved, net benefit with its interval, its group (pay_group), the chance to break even,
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
            product_prices=product_prices,
            default_price_change=default_price_change,
            pay_groups=pay_groups,
        )
    except InputError as e:
        raise ToolError(f"Invalid request: {e}") from e
    return models.sweep_response(sw)


@mcp_server.tool()
def get_products() -> ProductCatalog:
    """The product catalog: every product the crops' programs use (ids, names, generics' active ingredients,
    units), with one default price per unit for every crop, its basis (survey, legacy, retailer, supplier or null) and source.
    calculate_roi's product_prices take these ids; get_crop gives each product's rate in that crop."""
    return load_products()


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


def _refuse_unknown_arguments() -> None:
    """Make every tool refuse an argument it doesn't have, as the REST models do. The SDK's argument models
    ignore extras, so calculate_roi(crop="corn", severity=30) would answer for the default severity, unsaid."""
    for tool in mcp_server._tool_manager.list_tools():
        model = tool.fn_metadata.arg_model
        strict = type(model.__name__, (model,), {"model_config": ConfigDict(extra="forbid")})
        tool.fn_metadata.arg_model = strict
        tool.parameters = strict.model_json_schema(by_alias=True)


_refuse_unknown_arguments()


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
