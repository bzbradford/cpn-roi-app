"""Request and response models for the REST API and the MCP tools.

Each crop's request model is built from its parameter file, so the input names, units, ranges, defaults
and descriptions in the OpenAPI schema are the published ones.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from ..efficacy import EfficacyParams
from ..params import CROPS, CropParams, DefaultCostBasis, NumberInput, PressureClass, load_params
from ..roi import ProbabilityBasis, field_sd_at
from ..service import (
    DEFAULT_LEVEL,
    MAX_SWEEP_VALUES,
    Calculation,
    ClassSummary,
    FlagKind,
    LeftOutReason,
    SeverityGivenAs,
    Sweep,
    choice_only,
)

PROBABILITY_NOTES: dict[str, str] = {
    "field": "The chance the program's yield benefit pays for its total cost in a field like yours. It "
    "includes the uncertainty in the program's estimated response (with the uncertainty in its disease "
    "control) and the field-to-field (trial-to-trial) variation in the true benefit, which grows with "
    "disease pressure, from the posterior of a hierarchical model of the trials. For a disease-pressure class "
    "it averages over the untreated severities of the class's trials. It leaves out the plot-level "
    "measurement noise of the trials and any uncertainty in your own inputs (yield, price).",
    "mean_response": "The chance the program's expected yield benefit pays for its total cost, from the "
    "uncertainty in the trial estimates only; field-to-field variation is not available for this crop, so the "
    "chance in any one field is more uncertain than this suggests.",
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


class ObservedRangeOut(Out):
    min: float
    max: float


class ProgramOut(Out):
    id: int
    name: str
    rate: str = Field(description="Product rate per application the default cost assumes.")
    applications: int = Field(description="Sprayer passes, each charged the application cost.")
    at_planting: bool = Field(
        description="Part or all of the program is applied at planting (in furrow or on the seed), with no "
        "sprayer pass: `applications` counts the sprayer passes only."
    )
    default_cost: float | None = Field(
        description="Default product cost for the whole program, $/acre; null when none is published "
        "(give a cost, or the program is left out)."
    )
    default_cost_basis: DefaultCostBasis | None = Field(
        description="legacy: the legacy calculator's default, from its cost surveys; derived: the sum of the "
        "legacy defaults of the program's parts; survey: a cost survey's U.S. median for the product at the "
        "trials' rate, times the applications (default_cost_source names the survey, its column and any "
        "scaling); null: no default cost."
    )
    default_cost_source: str | None
    trials: int = Field(description="Trials behind the program's estimate.")
    years: int
    thin: bool = Field(description="Fewer trials than the crop's threshold: an uncertain estimate.")
    disease_trials: dict[str, int] = Field(
        default_factory=dict,
        description="Its trials of each disease the crop offers (by disease id); empty without diseases.",
    )
    observed_ranges: dict[str, ObservedRangeOut] = Field(
        description="Each input's range in this program's trials; results outside it are flagged."
    )
    notes: list[str] = Field(default_factory=list)


class CheckOut(Out):
    name: str
    result: Literal["passed", "flagged", "failed", "info"]
    detail: str


class ProvenanceOut(Out):
    source: str
    data_years: str | None
    cost_source: str | None
    citation: str | None
    doi: str | None
    notes: list[str]
    caution: str | None = Field(
        description="A caution on the crop's evidence as a whole, to show beside any result; null when none."
    )
    trials: int | None = Field(description="Trials in the published model's fit.")
    rows: int | None = Field(description="Treated-vs-check comparisons in the published model's fit.")
    model: str | None = Field(description="The published model and its version.")
    data_export: str | None = Field(description="The trial-data export behind the fit (system and date).")
    pipeline_commit: str | None
    checks: list[CheckOut] = Field(description="The checks the publish step ran.")


class PressureClassOut(Out):
    id: str
    name: str = Field(description="Short name: 'Low'.")
    range: str = Field(description="Its range on the severity scale: 'under 1%', '1–5%', '20 DIX or more'.")
    label: str = Field(description="Name and range: 'Low (1–5%)'.")
    lower: float = Field(description="Lowest untreated severity in the class (included).")
    upper: float | None = Field(description="Upper bound (excluded); null for the last class.")
    representative_severity: float = Field(
        description="The median untreated severity of the class's trials: its mark on the severity scale (the "
        "class's results average over `severities`)."
    )
    trials: int
    thin: bool = Field(description="Few trials in the class.")
    description: str
    severities: list[float] = Field(
        description="The untreated severity of each of the class's trials: the class's expected benefit is "
        "the mean of the predictions over them, its chance to break even the mean of their chances."
    )


class FieldSdOut(Out):
    """The crop's field SD σ(S), shared by every program, with summaries that add each program's random
    slopes (D30) where the form has them."""

    expression: str = Field(
        description="The field SD as a function of the untreated severity S, in words (with random slopes: "
        "plus the terms' field variances, so it differs by program)."
    )
    input: str
    k: float
    log_variance: list[float] = Field(
        description="c₀, c₁, c₂ in σ(S) = √exp(c₀ + c₁ z + c₂ z²), z = log(1 + S/k)."
    )
    at_zero: float = Field(
        description="The field SD without disease: the root mean square over the crop's programs at the other "
        "inputs' defaults (random slopes included; without them, σ(0))."
    )
    by_class: dict[str, float] = Field(
        description="Per pressure class, the root mean square field SD over its trials' severities and the "
        "crop's programs at the other inputs' defaults (random slopes included; without them, σ(S) alone)."
    )


class CropSummary(Out):
    crop: str
    name: str
    parameters_version: str
    programs: int
    inputs: list[str]


class EfficacyDiseaseRef(Out):
    id: str
    name: str


class EfficacySummary(Out):
    crop: str
    name: str
    version: str
    data_years: str
    diseases: list[EfficacyDiseaseRef]
    programs: int


class DiseaseOut(Out):
    id: str
    name: str


class CropSpecOut(Out):
    crop: str
    name: str
    parameters_version: str
    yield_units: str
    probability_basis: ProbabilityBasis
    probability_note: str
    response_scale: Literal["proportion", "log"] = Field(
        description="The scale the model's coefficients and field SDs are on (D37): `proportion`, the "
        "proportional yield benefit (treated / untreated − 1); `log`, the log response ratio "
        "ln(treated / untreated), whose expected benefit is the lognormal mean. Benefits and dollars in the "
        "results are in the yield's and the price's units either way."
    )
    field_sd: FieldSdOut | None = Field(
        description="SD of a new field's true yield benefit around its program's mean, on `response_scale` "
        "(proportional benefit, or log response ratio): it grows with the untreated severity."
    )
    field_sd_basis: str
    model: str = Field(description="The response form in words.")
    provenance: ProvenanceOut
    severity_input: str = Field(description="The input a pressure class sets.")
    severity_scale: str | None = Field(
        description="What the severity input measures, in words: '% of ear-leaf area with disease'."
    )
    pressure_classes: list[PressureClassOut] = Field(
        description="Disease-pressure classes: a request may give one instead of a value of the severity input."
    )
    default_pressure_class: str | None
    thin_below: int = Field(description="A program with fewer trials than this is flagged thin.")
    class_thin_below: int | None = Field(
        description="A pressure class with fewer trials than this is flagged thin."
    )
    inputs: dict[str, InputSpecOut] = Field(
        description="The severity input's presets are the pressure classes' representative severities."
    )
    programs: list[ProgramOut]
    diseases: list[DiseaseOut] = Field(
        default_factory=list,
        description="Diseases a request may name (`disease`): each program's control of that disease is used "
        "in place of its control over the trials' mix. Empty when the crop has no disease choice.",
    )
    disease_thin_below: int | None = Field(
        None, description="A program with fewer trials of the named disease is flagged."
    )
    disease_note: str | None = Field(None, description="What naming a disease changes, in words.")


def crop_summary(crop: str) -> CropSummary:
    p = load_params(crop)
    return CropSummary(
        crop=crop, name=p.name, parameters_version=p.version, programs=len(p.programs), inputs=list(p.inputs)
    )


def efficacy_summary(e: EfficacyParams) -> EfficacySummary:
    return EfficacySummary(
        crop=e.crop,
        name=e.name,
        version=e.version,
        data_years=e.provenance.data_years,
        diseases=[EfficacyDiseaseRef(id=d.id, name=d.name) for d in e.diseases],
        programs=len(e.programs),
    )


def _basis(p: CropParams) -> ProbabilityBasis:
    return "mean_response" if p.field_sd is None else "field"


def class_out(c: PressureClass) -> PressureClassOut:
    return PressureClassOut(**c.model_dump())


def field_sd_out(p: CropParams) -> FieldSdOut | None:
    f = p.field_sd
    if f is None:
        return None
    defaults = {name: spec.default for name, spec in p.inputs.items()}

    def rms(severities: list[float]) -> float:
        sds = [
            field_sd_at(p.form, prog, {**defaults, f.input: s}, f) or 0.0
            for s in severities
            for prog in p.programs
        ]
        return (sum(v * v for v in sds) / len(sds)) ** 0.5

    by = {c.id: rms(c.severities or [c.representative_severity]) for c in p.pressure_classes}
    slopes = [t.name for t in p.form.terms if t.field_variance]
    expression = f"√exp(c₀ + c₁ z + c₂ z²), z = log(1 + {f.input} / {f.k:g})"
    if slopes:
        expression = (
            f"√(σ(S)² + Σ v_t x_t²), σ(S) = {expression}, with v_t each term's field variance "
            f"({', '.join(slopes)}) and x_t its value for the program"
        )
    return FieldSdOut(
        expression=expression,
        input=f.input,
        k=f.k,
        log_variance=f.log_variance,
        at_zero=rms([0.0]),
        by_class=by,
    )


def provenance_out(p: CropParams) -> ProvenanceOut:
    pv = p.provenance
    return ProvenanceOut(
        source=pv.source,
        data_years=pv.data_years,
        cost_source=pv.cost_source,
        citation=pv.citation,
        doi=pv.doi,
        notes=pv.notes,
        caution=pv.caution,
        trials=pv.trials,
        rows=pv.rows,
        model=f"{pv.fit.model} ({pv.fit.model_version})" if pv.fit else None,
        data_export=f"{pv.data.system}, exported {pv.data.exported}" if pv.data else None,
        pipeline_commit=pv.fit.pipeline_commit if pv.fit else None,
        checks=[CheckOut(**c.model_dump()) for c in pv.fit.checks] if pv.fit else [],
    )


def crop_spec(crop: str) -> CropSpecOut:
    p = load_params(crop)
    basis = _basis(p)

    def spec_out(name: str, spec: NumberInput) -> InputSpecOut:
        presets = spec.presets
        if name == p.severity_input and p.pressure_classes:
            presets = {c.label: c.representative_severity for c in p.pressure_classes}
        return InputSpecOut(
            **(spec.model_dump() | {"presets": presets}), choice_only=bool(spec.presets) and choice_only(spec)
        )

    return CropSpecOut(
        crop=crop,
        name=p.name,
        parameters_version=p.version,
        yield_units=p.inputs["yield"].unit,
        probability_basis=basis,
        probability_note=PROBABILITY_NOTES[basis],
        response_scale=p.form.scale,
        field_sd=field_sd_out(p),
        field_sd_basis=p.field_sd_basis,
        model=p.form.expression,
        provenance=provenance_out(p),
        severity_input=p.severity_input,
        severity_scale=p.severity_scale,
        pressure_classes=[class_out(c) for c in p.pressure_classes],
        default_pressure_class=p.default_pressure_class,
        thin_below=p.thin_below,
        class_thin_below=p.class_thin_below,
        inputs={name: spec_out(name, spec) for name, spec in p.inputs.items()},
        programs=[
            ProgramOut(
                id=x.id,
                name=x.name,
                rate=x.rate,
                applications=x.applications,
                at_planting=x.at_planting,
                default_cost=x.default_cost,
                default_cost_basis=x.default_cost_basis,
                default_cost_source=x.default_cost_source,
                trials=x.data.trials,
                years=x.data.years,
                thin=x.data.thin,
                disease_trials=x.data.disease_trials,
                observed_ranges={
                    k: ObservedRangeOut(min=r.min, max=r.max) for k, r in x.observed_ranges.items()
                },
                notes=x.notes,
            )
            for x in p.programs
        ],
        diseases=[DiseaseOut(id=d.id, name=d.name) for d in p.diseases],
        disease_thin_below=p.disease_thin_below,
        disease_note=p.disease_note,
    )


# Requests -------------------------------------------------------------------------------------------


def _input_field(spec: NumberInput) -> tuple[Any, Any]:
    description = f"{spec.label} ({spec.unit}). {spec.description} Default {spec.default:g}."
    if spec.presets and choice_only(spec):
        values = tuple(int(v) if v.is_integer() else v for v in spec.presets.values())
        return (Literal[values] | None, Field(None, description=description))  # type: ignore[valid-type]
    return (float | None, Field(None, ge=spec.min, le=spec.max, description=description))


def _class_field(p: CropParams) -> tuple[Any, Any]:
    ids = tuple(c.id for c in p.pressure_classes)
    listed = "; ".join(
        f"`{c.id}`: {c.label}, {len(c.severities) or 1} trials, median {c.representative_severity:g}"
        for c in p.pressure_classes
    )
    description = (
        f"A disease-pressure class instead of `inputs.{p.severity_input}` (not both): its results average "
        f"over the untreated {p.severity_input} ({p.inputs[p.severity_input].unit}) of the class's trials. "
        f"{listed}. Default: neither, which uses `{p.default_pressure_class}`."
    )
    kind = Literal[ids] if ids else str  # type: ignore[valid-type]
    return (kind | None, Field(None, description=description))


def _disease_field(p: CropParams) -> tuple[Any, Any]:
    ids = ("unknown", *(d.id for d in p.diseases))
    listed = "; ".join(f"`{d.id}`: {d.name}" for d in p.diseases)
    description = (
        f"The main disease in the field (D27): {listed}. Each program's control of it replaces its control over "
        f"the trials' mix of diseases, and the severity input is that disease's. Default (or `unknown`): the "
        "trials' mix."
    )
    return (Literal[ids] | None, Field(None, description=description))  # type: ignore[valid-type]


def _title(crop: str) -> str:
    """A crop id as a schema name's prefix: 'soybean-foliar' → 'SoybeanFoliar'."""
    return "".join(w.capitalize() for w in crop.split("-"))


def _request_model(crop: str) -> type[BaseModel]:
    p = load_params(crop)
    title = _title(crop)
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
        pressure_class=_class_field(p),
        **({"disease": _disease_field(p)} if p.diseases else {}),
        costs=(
            dict[int, float | None],
            Field(
                default_factory=dict,
                description="Product cost overrides, $/acre for the whole program, by program id. "
                "null leaves the program out. Programs not listed use their default cost; a program without "
                "a default cost is left out unless it is given one here.",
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


def _sweep_request_model(crop: str) -> type[BaseModel]:
    p = load_params(crop)
    names = tuple(p.inputs)
    return create_model(
        f"{_title(crop)}SweepRequest",
        __base__=REQUEST_MODELS[crop],
        vary=(
            Literal[names],  # type: ignore[valid-type]
            Field(
                description="The input to vary; its value in `inputs`, if any, is replaced by each of `values` "
                "(so is `pressure_class` when the severity input is varied)."
            ),
        ),
        values=(
            list[float] | None,
            Field(
                None,
                min_length=1,
                max_length=MAX_SWEEP_VALUES,
                description="Values of the varied input, in its units; sorted ascending, duplicates dropped "
                "(default: about 20 round values "
                "across its range, or its choices).",
            ),
        ),
    )


SWEEP_REQUEST_MODELS: dict[str, type[BaseModel]] = {crop: _sweep_request_model(crop) for crop in CROPS}


# Responses ------------------------------------------------------------------------------------------


class FlagOut(Out):
    kind: FlagKind = Field(
        description="outside_observed_range: an input lies outside this program's trials (the estimate "
        "extrapolates); thin_data: few trials behind the program; thin_disease_data: few of its trials had the "
        "disease named."
    )
    message: str
    input: str | None = None
    value: float | None = None
    observed_min: float | None = None
    observed_max: float | None = None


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
    net_benefit_inner_low: float = Field(description="The net benefit's interval at `inner_level` (80%).")
    net_benefit_inner_high: float
    breakeven_cost: float = Field(
        description="The total cost at which the expected net benefit is zero, $/acre."
    )
    breakeven_probability: float = Field(
        description="The chance to break even (see probability_note), rounded to 4 decimals: 0 means under "
        "0.00005."
    )
    field_sd: float | None = Field(
        description="SD of a new field's true benefit around this program's mean, on the crop's "
        "`response_scale` (proportional benefit, or log response ratio), as in its chance to break even: the "
        "crop's field SD at the severity with the program's random slopes (D30) (a pressure class: the root "
        "mean square over its trials' severities). Null: not available."
    )
    trials: int = Field(description="Trials behind this program's estimate.")
    thin: bool = Field(description="Fewer trials than the crop's threshold.")
    flags: list[FlagOut] = Field(description="Caveats on this result: inputs outside its trials, thin data.")


class LeftOutOut(Out):
    program_id: int
    program: str
    reason: LeftOutReason = Field(
        description="cost_null: the request set its cost to null; no_default_cost: no default cost is "
        "published and the request gave none."
    )
    message: str


class SourceOut(Out):
    citation: str | None
    doi: str | None
    source: str
    notes: list[str]
    caution: str | None = Field(
        description="A caution on the crop's evidence as a whole (e.g. nearly all the trials are from one "
        "site): say it with the results; null when there is none."
    )


class ClassSummaryOut(Out):
    """Where programs would pay: the calculation at one pressure class's severity, everything else as
    requested."""

    pressure_class: str = Field(description="The class id.")
    name: str
    severity: float = Field(
        description="The class's representative (median) severity; the calculation averages over its trials' "
        "severities."
    )
    programs: int = Field(description="Programs compared: the request's, less those left out.")
    n_expected_to_pay: int = Field(description="Programs with a positive expected net benefit.")
    expected_to_pay: list[int] = Field(description="Their program ids, highest expected net benefit first.")
    best_program_id: int | None = Field(
        description="The program with the highest expected net benefit (null: no program compared)."
    )
    best_program: str | None
    best_net_benefit: float | None = Field(description="Its expected net benefit, $/acre.")
    best_breakeven_probability: float | None = Field(description="Its chance to break even.")


def class_summary_out(c: ClassSummary) -> ClassSummaryOut:
    best = c.best
    return ClassSummaryOut(
        pressure_class=c.pressure_class.id,
        name=c.pressure_class.name,
        severity=c.severity,
        programs=c.programs,
        n_expected_to_pay=len(c.expected_to_pay),
        expected_to_pay=c.expected_to_pay,
        best_program_id=best.program_id if best else None,
        best_program=best.program if best else None,
        best_net_benefit=round(best.economics.net_benefit, 2) if best else None,
        best_breakeven_probability=round(best.economics.breakeven_probability, 4) if best else None,
    )


class RoiResponse(Out):
    crop: str
    parameters_version: str
    inputs: dict[str, float] = Field(description="Every input used, defaults included.")
    defaults_applied: list[str]
    severity_input: str = Field(description="The input the disease pressure sets.")
    severity_given_as: SeverityGivenAs = Field(
        description="pressure_class: from the class given; value: the severity input given; default: "
        "neither given, the default class's severity used."
    )
    pressure_class: PressureClassOut | None = Field(
        description="The class given (or the default one); null when a severity value was given."
    )
    disease: DiseaseOut | None = Field(
        None, description="The disease named; null: none named (the trials' mix of diseases)."
    )
    yield_units: str
    level: float = Field(description="Confidence level of the _low/_high intervals.")
    inner_level: float = Field(
        description="Confidence level of the net benefit's _inner_low/_inner_high interval."
    )
    probability_basis: ProbabilityBasis
    probability_note: str
    field_sd: float | None = Field(
        description="SD of a new field's true benefit around a program's mean at the severity used, on "
        "`response_scale` (proportional benefit, or log response ratio; a pressure class: the root mean "
        "square over its trials' severities), as in the chance to break even: the root mean square over the "
        "programs in `results`, whose own values differ where the model has random slopes (each result's "
        "`field_sd`)."
    )
    response_scale: Literal["proportion", "log"] = Field(
        description="The scale `field_sd` and the crop's coefficients are on (the crop spec's "
        "`response_scale`, D37)."
    )
    results: list[ProgramResultOut] = Field(description="Highest expected net benefit first.")
    left_out: list[LeftOutOut] = Field(description="Programs left out, with the reason.")
    by_pressure_class: list[ClassSummaryOut] = Field(
        description="Per pressure class, the same calculation at the class's representative severity with "
        "every other input, cost and program as requested: how many programs would pay, which, and the best "
        "one. Answers 'at what disease pressure would a program pay?' without a sweep."
    )
    source: SourceOut


def roi_response(calc: Calculation) -> RoiResponse:
    p = load_params(calc.crop)
    return RoiResponse(
        crop=calc.crop,
        parameters_version=calc.parameters_version,
        inputs=calc.inputs,
        defaults_applied=calc.defaults_applied,
        severity_input=calc.severity_input,
        severity_given_as=calc.severity_given_as,
        pressure_class=class_out(calc.pressure_class) if calc.pressure_class else None,
        disease=DiseaseOut(id=calc.disease.id, name=calc.disease.name) if calc.disease else None,
        yield_units=p.inputs["yield"].unit,
        level=calc.level,
        inner_level=calc.inner_level,
        probability_basis=calc.probability_basis,
        probability_note=PROBABILITY_NOTES[calc.probability_basis],
        field_sd=calc.field_sd,
        response_scale=p.form.scale,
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
                net_benefit_inner_low=round(r.economics.net_benefit_inner_low, 2),
                net_benefit_inner_high=round(r.economics.net_benefit_inner_high, 2),
                breakeven_cost=round(r.economics.breakeven_cost, 2),
                breakeven_probability=round(r.economics.breakeven_probability, 4),
                field_sd=r.field_sd,
                trials=r.trials,
                thin=r.thin,
                flags=[FlagOut(**f.__dict__) for f in r.flags],
            )
            for r in calc.results
        ],
        left_out=[LeftOutOut(**x.__dict__) for x in calc.left_out],
        by_pressure_class=[class_summary_out(c) for c in calc.by_pressure_class],
        source=SourceOut(
            citation=p.provenance.citation,
            doi=p.provenance.doi,
            source=p.provenance.source,
            notes=p.provenance.notes,
            caution=p.provenance.caution,
        ),
    )


class SweepSeriesOut(Out):
    program_id: int
    program: str
    total_cost: float = Field(description="Product plus application cost, $/acre (the same at every value).")
    thin: bool
    observed_min: float | None = Field(
        description="The varied input's lowest value in this program's trials (null: no range kept)."
    )
    observed_max: float | None
    yield_benefit: list[float] = Field(description="One per value of the varied input.")
    net_benefit: list[float]
    net_benefit_low: list[float]
    net_benefit_high: list[float]
    breakeven_probability: list[float]


class SweepResponse(Out):
    crop: str
    parameters_version: str
    vary: str = Field(description="The input varied.")
    values: list[float] = Field(description="Its values; each series has one entry per value.")
    inputs: dict[str, float] = Field(description="Every other input used, defaults included.")
    defaults_applied: list[str]
    pressure_class: PressureClassOut | None = Field(
        description="The class that set the severity input, when it is not the one varied."
    )
    pressure_classes: list[PressureClassOut] = Field(
        description="The crop's classes: named points on the severity input's range."
    )
    disease: DiseaseOut | None = Field(None, description="The disease named; null: the trials' mix.")
    yield_units: str
    level: float
    probability_basis: ProbabilityBasis
    probability_note: str
    series: list[SweepSeriesOut] = Field(description="One per program, in the parameter file's order.")
    left_out: list[LeftOutOut]
    source: SourceOut


def sweep_response(sw: Sweep) -> SweepResponse:
    first = roi_response(sw.calculations[0])
    params = load_params(first.crop)
    by_value = [{r.program_id: r for r in roi_response(c).results} for c in sw.calculations]
    programs = {p.id: p for p in params.programs}
    order = [pid for pid in programs if pid in by_value[0]]
    series = []
    for pid in order:
        rows = [m[pid] for m in by_value]
        rng = programs[pid].observed_ranges.get(sw.vary)
        series.append(
            SweepSeriesOut(
                program_id=pid,
                program=rows[0].program,
                total_cost=rows[0].total_cost,
                thin=rows[0].thin,
                observed_min=rng.min if rng else None,
                observed_max=rng.max if rng else None,
                yield_benefit=[x.yield_benefit for x in rows],
                net_benefit=[x.net_benefit for x in rows],
                net_benefit_low=[x.net_benefit_low for x in rows],
                net_benefit_high=[x.net_benefit_high for x in rows],
                breakeven_probability=[x.breakeven_probability for x in rows],
            )
        )
    varied_severity = sw.vary == params.severity_input
    return SweepResponse(
        crop=first.crop,
        parameters_version=first.parameters_version,
        vary=sw.vary,
        values=sw.values,
        inputs={k: v for k, v in first.inputs.items() if k != sw.vary},
        defaults_applied=[d for d in first.defaults_applied if d != sw.vary],
        pressure_class=None if varied_severity else first.pressure_class,
        pressure_classes=[class_out(c) for c in params.pressure_classes],
        disease=first.disease,
        yield_units=first.yield_units,
        level=first.level,
        probability_basis=first.probability_basis,
        probability_note=first.probability_note,
        series=series,
        left_out=first.left_out,
        source=first.source,
    )
