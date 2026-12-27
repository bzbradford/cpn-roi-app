"""The HTTP API: REST under /v1, the same operations as MCP tools at /mcp.

uv run uvicorn cpn_roi.api.app:app --reload
"""

import json
import math
import os
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from .. import __version__
from ..efficacy import EfficacyParams, QueryError, efficacy_crops, load_efficacy, query
from ..params import CROPS, PARAMS_DIR
from ..products import ProductCatalog, load_products
from ..service import InputError, calculate, sweep
from . import models
from .mcp import mcp_server, mcp_transport_security

DESCRIPTION = f"""
The Crop Protection Network's fungicide return-on-investment calculator, from multi-year university
fungicide trials. For corn, soybean (white mold), soybean (foliar diseases) and alfalfa: each fungicide
program's expected yield benefit, net benefit with a confidence interval, breakeven cost and the chance to
break even, for your yield, prices, disease pressure (a value, or a disease-pressure class) and treatment costs.
Product costs come from one price per product and unit (`/v1/products`), shared by every crop: give your
prices in `product_prices`, or move every default price at once with `default_price_change` (±25%).

The models are fitted to the trials by a hierarchical meta-analytic model; the published parameters are
its posterior summaries, and every number here is a closed-form calculation from them. The chance to break
even (`breakeven_probability`) is the chance the program pays in a field like yours: it includes the
uncertainty in each program's estimated response and the field-to-field variation in the true benefit,
not the trials' plot-level noise. The intervals are for the average over fields and years, not one field's
range. Results flag inputs outside a program's trials and programs with few
trials.

Fungicide efficacy by disease (`/v1/efficacy`, corn so far): each program's percent control of each
disease's severity in a typical trial of the same trials (the median over trials), partially pooled, with 95%
intervals on that and for one new trial.

{models.PAY_GROUP_HELP} A request's `pay_groups` returns only the programs in the groups it names.

{models.LABEL_HELP}

Estimates, not predictions. Every response carries the parameter version, citation and caveats.
The same operations are available as MCP tools at `mcp/` beside this API's `v1/` (deployed: `/api/mcp/`, with
the trailing slash).
"""

mcp_app = mcp_server.streamable_http_app(
    streamable_http_path="/",
    stateless_http=True,
    json_response=True,
    transport_security=mcp_transport_security(),
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with mcp_server.session_manager.run():
        yield


# Served under a prefix by a proxy that forwards the path unchanged (the Cloudflare Worker sends /api/... to
# the container as is), CPN_ROI_ROOT_PATH=/api routes it and gives the docs page and OpenAPI's server URL the
# prefix. A proxy that strips the prefix (the Vite dev server) needs no root path. Stripping and setting
# it together breaks the mounted MCP app.
# On the CPN tools site the API is one level deeper, /fungicide-roi/api/...: its router strips /fungicide-roi and names it in
# X-Forwarded-Prefix, and this puts it back, so that the docs page and the server URL are right there too.
class ForwardedPrefix:
    """Restores the path prefix a proxy stripped (one path segment, else the header is ignored)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            prefix = Headers(scope=scope).get("x-forwarded-prefix", "")
            if re.fullmatch(r"/[a-z0-9-]{1,40}", prefix):
                scope = dict(scope)
                scope["path"] = prefix + scope["path"]
                scope["root_path"] = prefix + scope.get("root_path", "")
        await self.app(scope, receive, send)


app = FastAPI(
    title="CPN Fungicide ROI API",
    version=__version__,
    description=DESCRIPTION,
    lifespan=lifespan,
    root_path=os.environ.get("CPN_ROI_ROOT_PATH", ""),
)
app.add_middleware(ForwardedPrefix)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # public, read-only, no credentials
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)


@app.exception_handler(InputError)
async def input_error(_: Request, exc: InputError) -> JSONResponse:
    detail = [
        {"loc": ["body", *key.split(".")], "msg": msg, "type": "value_error"}
        for key, msg in exc.problems.items()
    ]
    return JSONResponse(status_code=422, content={"detail": _short(detail)})


MAX_ERRORS = 20  # listed in one answer
MAX_ECHO = 200  # characters of the refused value an error repeats


def _short(errors: list[dict]) -> list[dict]:
    """The errors to send: the first `MAX_ERRORS` and how many more, without echoing a long input back, so an
    answer doesn't grow with a bad request."""
    out = [
        {k: v for k, v in e.items() if k != "input" or len(json.dumps(v, default=str)) <= MAX_ECHO}
        for e in errors[:MAX_ERRORS]
    ]
    if more := len(errors) - len(out):
        out.append({"loc": ["body"], "msg": f"and {more} more problems", "type": "value_error"})
    return out


def _finite(x: Any) -> Any:
    """x with its NaN and infinite numbers as text: JSON has none, so an error that echoes one can't be sent."""
    if isinstance(x, float) and not math.isfinite(x):
        return str(x)
    if isinstance(x, dict):
        return {k: _finite(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_finite(v) for v in x]
    return x


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": _short(_finite(jsonable_encoder(exc.errors())))})


def _crop_or_404(crop: str) -> str:
    if crop not in CROPS:
        raise HTTPException(404, f"Unknown crop {crop!r}; expected one of {', '.join(CROPS)}")
    return crop


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/crops", tags=["crops"], summary="List the crops")
def list_crops() -> list[models.CropSummary]:
    return [models.crop_summary(c) for c in CROPS]


@app.get("/v1/crops/{crop}", tags=["crops"], summary="A crop's inputs, programs and sources")
def get_crop(crop: str) -> models.CropSpecOut:
    return models.crop_spec(_crop_or_404(crop))


@app.get(
    "/v1/crops/{crop}/parameters",
    tags=["crops"],
    summary="A crop's full parameter file",
    description="The published model parameters behind the calculation: the response form, each program's "
    "coefficients and their covariance, θ, observed input ranges and data, the field SD, the pressure "
    "classes and the provenance (trial-data checksums, model, seed, checks).",
)
def get_parameters(crop: str) -> dict[str, Any]:
    return json.loads((PARAMS_DIR / f"{_crop_or_404(crop)}.json").read_text())


@app.get(
    "/v1/products",
    tags=["crops"],
    summary="The product catalog: every product's default price per unit",
    description="Every product the crops' programs use, with one default price per unit for every crop (D41), "
    "its basis and source. A request's `product_prices` takes these ids; each crop spec lists its own "
    "products with their rates there.",
)
def get_products() -> ProductCatalog:
    return load_products()


@app.get("/v1/efficacy", tags=["efficacy"], summary="List the crops with fungicide efficacy by disease")
def list_efficacy() -> list[models.EfficacySummary]:
    return [models.efficacy_summary(load_efficacy(c)) for c in efficacy_crops()]


@app.get(
    "/v1/efficacy/{crop}",
    tags=["efficacy"],
    summary="Fungicide efficacy by disease for a crop",
    description="Each program's percent control of each disease's severity in a typical trial (the median over "
    "trials), 100 · (1 − θ) with θ the disease left on treated plots as a share of the non-treated check's: the "
    "estimate, its 95% interval (`control_ci`) and a 95% prediction interval for one new trial "
    "(`control_pi`), with trials, years, states and timings behind it, and a thin flag. Only program × "
    "disease pairs with at least `report_min` trials are listed. `disease` (id or name) and `program` (name "
    "or ROI program id) narrow the answer. The numbers are severity control, not yield.",
)
def get_efficacy(crop: str, disease: str | None = None, program: str | None = None) -> EfficacyParams:
    if crop not in efficacy_crops():
        raise HTTPException(
            404, f"No efficacy for crop {crop!r}; available: {', '.join(efficacy_crops()) or 'none'}"
        )
    try:
        return query(load_efficacy(crop), disease=disease, program=program)
    except QueryError as e:
        raise HTTPException(
            422, [{"loc": ["query", e.field], "msg": str(e), "type": "value_error", "allowed": e.allowed}]
        ) from e


def _ident(crop: str) -> str:
    """A crop id as an identifier, for operation ids: 'soybean-foliar' → 'soybean_foliar' (the route keeps the id)."""
    return crop.replace("-", "_")


def _roi_endpoint(crop: str) -> Callable[..., models.RoiResponse]:
    request_model = models.REQUEST_MODELS[crop]

    def endpoint(body: request_model) -> models.RoiResponse:  # type: ignore[valid-type]
        return run_roi(crop, body)

    endpoint.__name__ = f"roi_{_ident(crop)}"
    return endpoint


def run_roi(crop: str, body: BaseModel) -> models.RoiResponse:
    data = body.model_dump()
    calc = calculate(
        crop,
        inputs=data["inputs"],
        costs=data["costs"],
        programs=data["programs"],
        level=data["level"],
        pressure_class=data["pressure_class"],
        disease=data.get("disease"),
        product_prices=models.given_prices(body),
        default_price_change=data["default_price_change"],
        pay_groups=data["pay_groups"],
    )
    return models.roi_response(calc)


for _crop in CROPS:
    app.post(
        f"/v1/roi/{_crop}",
        tags=["roi"],
        summary=f"Which {_crop} fungicide programs are expected to pay, and how sure that is",
        operation_id=f"roi_{_ident(_crop)}",
    )(_roi_endpoint(_crop))


def _sweep_endpoint(crop: str) -> Callable[..., models.SweepResponse]:
    request_model = models.SWEEP_REQUEST_MODELS[crop]

    def endpoint(body: request_model) -> models.SweepResponse:  # type: ignore[valid-type]
        data = body.model_dump()
        sw = sweep(
            crop,
            data["vary"],
            values=data["values"],
            inputs=data["inputs"],
            costs=data["costs"],
            programs=data["programs"],
            level=data["level"],
            pressure_class=data["pressure_class"],
            disease=data.get("disease"),
            product_prices=models.given_prices(body),
            default_price_change=data["default_price_change"],
            pay_groups=data["pay_groups"],
        )
        return models.sweep_response(sw)

    endpoint.__name__ = f"sweep_{_ident(crop)}"
    return endpoint


for _crop in CROPS:
    app.post(
        f"/v1/roi/{_crop}/sweep",
        tags=["roi"],
        summary=f"How {_crop} program results change across values of one input",
        description="The ROI calculation repeated with one input (severity, price, yield, ...) set to each "
        "of a list of values and every other input held fixed: for sensitivity charts and what-if questions.",
        operation_id=f"sweep_{_ident(_crop)}",
    )(_sweep_endpoint(_crop))

app.mount("/mcp", mcp_app)
