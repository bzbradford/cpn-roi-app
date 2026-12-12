"""The HTTP API: REST under /v1, the same operations as MCP tools at /mcp.

uv run uvicorn cpn_roi.api.app:app --reload
"""

import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .. import __version__
from ..params import CROPS, PARAMS_DIR
from ..service import InputError, calculate, sweep
from . import models
from .mcp import mcp_server, mcp_transport_security

DESCRIPTION = """
The Crop Protection Network's fungicide return-on-investment calculator, from multi-year university
fungicide trials. For corn, soybean (white mold) and alfalfa: each fungicide program's expected yield
benefit, net benefit with a confidence interval, breakeven cost and the chance to break even, for your
yield, prices, disease pressure (a value, or a disease-pressure class) and treatment costs.

The models are fitted to the trials by a hierarchical meta-analytic model; the published parameters are
its posterior summaries, and every number here is a closed-form calculation from them. The chance to break
even (`breakeven_probability`) is the chance the program pays in a field like yours: it includes the
uncertainty in each program's estimated response and the field-to-field variation in the true benefit,
not the trials' plot-level noise. Results flag inputs outside a program's trials and programs with few
trials.

Estimates, not predictions. Every response carries the parameter version, citation and caveats.
The same operations are available as MCP tools at `/mcp`.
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


app = FastAPI(title="CPN Fungicide ROI API", version=__version__, description=DESCRIPTION, lifespan=lifespan)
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
    return JSONResponse(status_code=422, content={"detail": detail})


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


def _roi_endpoint(crop: str) -> Callable[..., models.RoiResponse]:
    request_model = models.REQUEST_MODELS[crop]

    def endpoint(body: request_model) -> models.RoiResponse:  # type: ignore[valid-type]
        return run_roi(crop, body)

    endpoint.__name__ = f"roi_{crop}"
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
    )
    return models.roi_response(calc)


for _crop in CROPS:
    app.post(
        f"/v1/roi/{_crop}",
        tags=["roi"],
        summary=f"Rank {_crop} fungicide programs by expected net benefit",
        operation_id=f"roi_{_crop}",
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
        )
        return models.sweep_response(sw)

    endpoint.__name__ = f"sweep_{crop}"
    return endpoint


for _crop in CROPS:
    app.post(
        f"/v1/roi/{_crop}/sweep",
        tags=["roi"],
        summary=f"How {_crop} program results change across values of one input",
        description="The ROI calculation repeated with one input (severity, price, yield, ...) set to each "
        "of a list of values and every other input held fixed: for sensitivity charts and what-if questions.",
        operation_id=f"sweep_{_crop}",
    )(_sweep_endpoint(_crop))

app.mount("/mcp", mcp_app)
