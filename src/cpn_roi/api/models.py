"""Request and response models for the REST API and the MCP tools.

Each crop's request model is built from its parameter file, so the input names, units, ranges, defaults
and descriptions in the OpenAPI schema are the published ones.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from ..params import CROPS, AlfalfaCrop, NumberInput, SeverityCrop, load_params
from ..roi import ProbabilityBasis
from ..service import DEFAULT_LEVEL, Calculation, choice_only

PROBABILITY_NOTES: dict[str, str] = {
    "field": "Chance the program's yield benefit pays for its total cost in a field like yours: includes "
    "uncertainty in the trial estimates and field-to-field variation.",
    "mean_response": "Chance the program's expected yield benefit pays for its total cost, from uncertainty in "
    "the trial estimates only; field-to-field variation is not yet available for this crop, so the chance "
    "in any one field is more uncertain than this suggests.",
}


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Crop specs -----------------------------------------------------------------------------------------


class InputSpecOut(Out):
    label: str
    unit: str
    default: float
    min: float
    max: float
    step: float
    description: str
    presets: dict[str, float] = Field(default_factory=dict, description="Named values offered in the UI.")
    choice_only: bool = Field(description="True when the presets are the only values allowed.")


class ProgramOut(Out):
    id: int
    name: str
    rate: str = Field(description="Product rate per application.")
    applications: int = Field(description="Sprayer passes, each charged the application cost.")
    default_cost: float = Field(description="Default product cost for the whole program, $/acre.")
    notes: list[str] = Field(default_factory=list)


class ProvenanceOut(Out):
    source: str
    data_years: str | None
    cost_source: str | None
    citation: str | None
    doi: str | None
    notes: list[str]


class CropSummary(Out):
    crop: str
    name: str
    parameters_version: str
    programs: int
    inputs: list[str]


class CropSpecOut(Out):
    crop: str
    name: str
    parameters_version: str
    yield_units: str
    probability_basis: ProbabilityBasis
    provenance: ProvenanceOut
    inputs: dict[str, InputSpecOut]
    programs: list[ProgramOut]


def crop_summary(crop: str) -> CropSummary:
    p = load_params(crop)
    return CropSummary(
        crop=crop, name=p.name, parameters_version=p.version, programs=len(p.programs), inputs=list(p.inputs)
    )


def crop_spec(crop: str) -> CropSpecOut:
    p = load_params(crop)
    return CropSpecOut(
        crop=crop,
        name=p.name,
        parameters_version=p.version,
        yield_units=p.inputs["yield"].unit,
        probability_basis=_basis(p),
        provenance=ProvenanceOut(**p.provenance.model_dump()),
        inputs={
            name: InputSpecOut(**spec.model_dump(), choice_only=bool(spec.presets) and choice_only(spec))
            for name, spec in p.inputs.items()
        },
        programs=[
            ProgramOut(
                id=x.id,
                name=x.name,
                rate=x.rate,
                applications=x.applications,
                default_cost=x.default_cost,
                notes=x.notes,
            )
            for x in p.programs
        ],
    )


def _basis(p: SeverityCrop | AlfalfaCrop) -> ProbabilityBasis:
    if isinstance(p, AlfalfaCrop) or p.residual_sd is not None:
        return "field"
    return "mean_response"


# Requests -------------------------------------------------------------------------------------------


def _input_field(spec: NumberInput) -> tuple[Any, Any]:
    description = f"{spec.label} ({spec.unit}). {spec.description} Default {spec.default:g}."
    if spec.presets and choice_only(spec):
        values = tuple(int(v) if v.is_integer() else v for v in spec.presets.values())
        return (Literal[values] | None, Field(None, description=description))  # type: ignore[valid-type]
    return (float | None, Field(None, ge=spec.min, le=spec.max, description=description))


def _request_model(crop: str) -> type[BaseModel]:
    p = load_params(crop)
    title = crop.capitalize()
    inputs = create_model(
        f"{title}Inputs",
        __config__=ConfigDict(extra="forbid"),
        **{name: _input_field(spec) for name, spec in p.inputs.items()},  # type: ignore[arg-type]
    )
    inputs.__doc__ = (
        f"{p.name} inputs. Leave any out to use its default; the response lists defaults applied."
    )
    return create_model(
        f"{title}RoiRequest",
        __config__=ConfigDict(extra="forbid"),
        inputs=(inputs, Field(default_factory=inputs)),
        costs=(
            dict[int, float | None],
            Field(
                default_factory=dict,
                description="Product cost overrides, $/acre for the whole program, by program id. "
                "null leaves the program out. Programs not listed use their default cost.",
            ),
        ),
        programs=(
            list[int] | None,
            Field(None, description="Only these program ids (default: every program)."),
        ),
        level=(
            float,
            Field(
                DEFAULT_LEVEL, ge=0.5, lt=1, description="Confidence level of the intervals (default 0.95)."
            ),
        ),
    )


REQUEST_MODELS: dict[str, type[BaseModel]] = {crop: _request_model(crop) for crop in CROPS}


# Responses ------------------------------------------------------------------------------------------


class ProgramResultOut(Out):
    program_id: int
    program: str
    rate: str
    applications: int
    product_cost: float = Field(description="$/acre for the whole program.")
    cost_source: Literal["default", "user"]
    application_cost: float = Field(
        description="Application cost for all of the program's applications, $/acre."
    )
    total_cost: float = Field(description="Product plus application cost, $/acre.")
    yield_benefit: float = Field(description="Expected yield preserved, in the crop's yield units per acre.")
    yield_benefit_low: float
    yield_benefit_high: float
    net_benefit: float = Field(description="Expected yield benefit × price − total cost, $/acre.")
    net_benefit_low: float
    net_benefit_high: float
    breakeven_cost: float = Field(
        description="The total cost at which the expected net benefit is zero, $/acre."
    )
    breakeven_probability: float = Field(description="See probability_note.")


class SourceOut(Out):
    citation: str | None
    doi: str | None
    source: str
    notes: list[str]


class RoiResponse(Out):
    crop: str
    parameters_version: str
    inputs: dict[str, float] = Field(description="Every input used, defaults included.")
    defaults_applied: list[str]
    yield_units: str
    level: float = Field(description="Confidence level of the _low/_high intervals.")
    probability_basis: ProbabilityBasis
    probability_note: str
    results: list[ProgramResultOut] = Field(description="Highest expected net benefit first.")
    left_out: list[int] = Field(description="Program ids left out because their cost was set to null.")
    source: SourceOut


def roi_response(calc: Calculation) -> RoiResponse:
    p = load_params(calc.crop)
    return RoiResponse(
        crop=calc.crop,
        parameters_version=calc.parameters_version,
        inputs=calc.inputs,
        defaults_applied=calc.defaults_applied,
        yield_units=p.inputs["yield"].unit,
        level=calc.level,
        probability_basis=calc.probability_basis,
        probability_note=PROBABILITY_NOTES[calc.probability_basis],
        results=[
            ProgramResultOut(
                program_id=r.program_id,
                program=r.program,
                rate=r.rate,
                applications=r.applications,
                product_cost=round(r.product_cost, 2),
                cost_source=r.cost_source,  # type: ignore[arg-type]
                application_cost=round(r.application_cost, 2),
                total_cost=round(r.total_cost, 2),
                yield_benefit=round(r.economics.yield_benefit, 3),
                yield_benefit_low=round(r.economics.yield_benefit_low, 3),
                yield_benefit_high=round(r.economics.yield_benefit_high, 3),
                net_benefit=round(r.economics.net_benefit, 2),
                net_benefit_low=round(r.economics.net_benefit_low, 2),
                net_benefit_high=round(r.economics.net_benefit_high, 2),
                breakeven_cost=round(r.economics.breakeven_cost, 2),
                breakeven_probability=round(r.economics.breakeven_probability, 4),
            )
            for r in calc.results
        ],
        left_out=calc.left_out,
        source=SourceOut(
            citation=p.provenance.citation,
            doi=p.provenance.doi,
            source=p.provenance.source,
            notes=p.provenance.notes,
        ),
    )
