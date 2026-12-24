"""Request and response models for the REST API and the MCP tools.

Each crop's request model is built from its parameter file, so the input names, units, ranges, defaults
and descriptions in the OpenAPI schema are the published ones.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from ..efficacy import EfficacyParams
from ..labels import load_labels
from ..params import CROPS, CropParams, DiseaseOption, NumberInput, PressureClass, load_params
from ..products import (
    APPLICATION,
    BASIS_DESCRIPTION,
    PRICE_CHANGE_LIMIT,
    PriceBasis,
    ProductCatalog,
    Quotes,
    application_cost,
    default_prices,
    load_products,
    ordered,
    product_rates,
    program_cost,
)
from ..roi import ProbabilityBasis, field_sd_at
from ..service import (
    BREAKEVEN_BAND,
    DEFAULT_LEVEL,
    MAX_LEVEL,
    MAX_LIST,
    MAX_PRICE,
    MAX_SWEEP_VALUES,
    Calculation,
    ClassSummary,
    FlagKind,
    LeftOutReason,
    PayGroup,
    PriceSource,
    PriceUsed,
    ProductCostFrom,
    SeverityGivenAs,
    Sweep,
    choice_only,
)

PROBABILITY_NOTES: dict[str, str] = {
    "field": "The chance the program's yield benefit pays for its total cost in a field like yours. It "
    "includes the uncertainty in the program's estimated response (with the uncertainty in its disease "
    "control) and the field-to-field (trial-to-trial) variation in the true benefit, which grows with "
    "disease pressure, from the posterior of a hierarchical model of the trials. For a disease-pressure class "
    "it averages over the non-treated severities of the class's trials. It leaves out the plot-level "
    "measurement noise of the trials and any uncertainty in your own inputs (yield, price).",
    "mean_response": "The chance the program's expected yield benefit pays for its total cost, from the "
    "uncertainty in the trial estimates only; field-to-field variation is not available for this crop, so the "
    "chance in any one field is more uncertain than this suggests.",
}

INTERVAL_NOTE = (
    "The intervals are for the average over many fields and years like the one described: how well the trials "
    "pin down the program's expected return. One field in one year varies much more; the chance to break even "
    "is the number for that. Neither includes uncertainty in your own inputs."
)
# The trials say what a program did, not where it may be used: for every client to pass on
READ_LABEL = "Read and follow the label for the crop, disease, rate, timing and harvest interval."
LABEL_NOTE = (
    "The calculator does not check product labels here: a program can be expected to pay against a disease its "
    f"products are not labeled for. {READ_LABEL}"
)
LABEL_HELP = (
    "Labels: with a disease named, programs whose products are not labeled for it (by the Crop Protection Network's "
    "efficacy table) are flagged not_labeled, listed last and not counted in the pay groups, whatever their net "
    f"benefit: never recommend one for that disease. Nothing else on the label is checked. {READ_LABEL}"
)
# How to talk about the groups, for the API's docs and the MCP tools (D50)
PAY_GROUP_HELP = (
    f"Each program is in one of three groups (pay_group) by its expected net benefit: expected_to_pay (more than "
    f"${BREAKEVEN_BAND:g}/acre), about_breakeven (within ${BREAKEVEN_BAND:g}/acre of $0 either way) or "
    f"not_expected_to_pay (a loss of more than ${BREAKEVEN_BAND:g}/acre). When any program is "
    "expected to pay, usually several are, and most of the differences among them are smaller than the uncertainty in each estimate: "
    "they are a set of options, not a ranking. The order (highest expected net benefit first) is not a "
    "recommendation. Choose among them on the diseases expected, the product label, local price and "
    "availability, and rotating modes of action."
)


def label_note(crop: str, disease: DiseaseOption | None) -> str:
    """What the calculator did about labels, for this request (D45)."""
    table = load_labels(crop)
    if disease is None or table is None:
        return LABEL_NOTE
    name = disease.name.lower()
    if disease.id in table.not_covered:
        return (
            f"The calculator does not check whether products are labeled for {name}: {table.cited} does not cover it. "
            f"{READ_LABEL}"
        )
    return (
        f"Programs whose products are not labeled for {name} are listed last ({table.cited}). Labels can differ "
        f"by state, and the calculator checks nothing else on them. {READ_LABEL}"
    )


BAND_DESCRIPTION = (
    "$/acre either side of $0 that counts as about break even (`pay_group`), the ends included."
)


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


class PartOut(Out):
    product: str = Field(
        description="The product's id (the crop spec's `products`, the request's `product_prices`)."
    )
    name: str
    unit: str = Field(description="The unit of its price and rate; 'application': priced per application.")
    rate: float = Field(description="Rate per application, in the product's unit (1 for 'application').")
    uses: int = Field(description="Applications of the product in the program (R3 fb R5: 2).")
    default_application_cost: float | None = Field(
        description="One application at the default price, $/acre, to the cent; null: no default price."
    )


class ProgramOut(Out):
    id: int
    name: str
    rate: str = Field(description="The program's rates per application, in words ('8 fl oz ea.').")
    applications: int = Field(description="Sprayer passes, each charged the application cost.")
    at_planting: bool = Field(
        description="Part or all of the program is applied at planting (in furrow or on the seed), with no "
        "sprayer pass: `applications` counts the sprayer passes only."
    )
    parts: list[PartOut] = Field(
        description="Its products: the product cost is Σ uses × one application's cost."
    )
    default_cost: float | None = Field(
        description="Default product cost for the whole program, $/acre, priced from its parts at the "
        "catalog's default prices; null when a part has no default price (give its price, or the program "
        "is left out)."
    )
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
    lower: float = Field(description="Lowest non-treated severity in the class (included).")
    upper: float | None = Field(description="Upper bound (excluded); null for the last class.")
    representative_severity: float = Field(
        description="The median non-treated severity of the class's trials: its mark on the severity scale (the "
        "class's results average over `severities`)."
    )
    trials: int = Field(
        description="How many trials the class averages over (alfalfa: harvests; the crop spec's `class_unit`)."
    )
    from_trials: int | None = Field(
        description="The trials those harvests come from; null where the class counts trials."
    )
    thin: bool = Field(description="Few trials in the class.")
    description: str
    severities: list[float] = Field(
        description="The non-treated severity of each of the class's trials, a trial above the severity input's "
        "maximum counted at it: the class's expected benefit is "
        "the mean of the predictions over them, its chance to break even the mean of their chances."
    )


class FieldSdOut(Out):
    """The crop's field SD σ(S), shared by every program, with summaries that add each program's random
    slopes (D30) where the form has them."""

    expression: str = Field(
        description="The field SD as a function of the non-treated severity S, in words (with random slopes: "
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


class CropProductOut(Out):
    """A product the crop's programs use, as the product catalog has it, with its rate in this crop."""

    id: str = Field(description="The product's id: the key in a request's `product_prices`.")
    name: str
    generic: str | None = Field(
        description="A generic's active ingredients (listed after the branded products); null when branded."
    )
    active_ingredients: str | None
    unit: str = Field(
        description="The unit its price is per ('fl oz', 'oz'); 'application': priced per acre per application."
    )
    rate: float = Field(
        description="Its rate per application in this crop, in its unit (1 for 'application'): that of the "
        "program of this product alone. A program is priced at its own parts' rates."
    )
    other_rates: list[float] = Field(
        description="The other rates the crop's programs apply it at (their trials' usual rates), ascending."
    )
    default_price: float | None = Field(
        description="Default price, $ per unit (full precision); null: none, the user gives it."
    )
    default_price_basis: PriceBasis | None = Field(description=BASIS_DESCRIPTION)
    default_price_source: str | None = Field(
        description="Where the default price comes from, for a user: the source by name and date; null: none."
    )
    default_price_detail: str | None = Field(
        description="The default price's full provenance (file, column or row, quotes, arithmetic); null: none."
    )
    default_price_quotes: Quotes | None = Field(
        description="The quotes behind the default price: how many and their range, $ per the product's unit; "
        "null where they aren't known."
    )
    default_application_cost: float | None = Field(
        description="One application at this crop's rate and the default price, $/acre, to the cent."
    )
    programs: list[int] = Field(description="The crop's programs that use it (ids).")
    not_labeled_for: list[str] | None = Field(
        None,
        description="The crop's diseases (ids) it is not labeled for, by `label_source`; null: not known.",
    )
    harvest_restriction: str | None = Field(
        None, description="Its harvest restriction, by `label_source`; null: not known."
    )
    notes: list[str] = Field(default_factory=list)


class LabelSourceOut(Out):
    """Where the products' label status and harvest restrictions come from."""

    title: str
    publication: str
    revised: str
    url: str
    note: str
    diseases_not_covered: list[str] = Field(description="The crop's diseases it says nothing about.")


class CropSpecOut(Out):
    crop: str
    name: str
    parameters_version: str
    products_version: str = Field(description="The product catalog's version (`params/products.json`).")
    products: list[CropProductOut] = Field(
        description="The products the crop's programs use, branded A–Z, then generics A–Z (D40): one price per "
        "product and unit, shared by every crop (D41)."
    )
    default_price_change_limit: float = Field(
        description="A request's `default_price_change` (percent) is within ± this."
    )
    breakeven_band: float = Field(description=BAND_DESCRIPTION)
    yield_units: str
    probability_basis: ProbabilityBasis
    probability_note: str
    response_scale: Literal["proportion", "log"] = Field(
        description="The scale the model's coefficients and field SDs are on (D37): `proportion`, the "
        "proportional yield benefit (treated / non-treated − 1); `log`, the log response ratio "
        "ln(treated / non-treated), whose expected benefit is the lognormal mean. Benefits and dollars in the "
        "results are in the yield's and the price's units either way."
    )
    field_sd: FieldSdOut | None = Field(
        description="SD of a new field's true yield benefit around its program's mean, on `response_scale` "
        "(proportional benefit, or log response ratio): it grows with the non-treated severity."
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
    class_unit: str = Field(description="What a pressure class counts: 'trial', or 'harvest' (alfalfa).")
    disease_thin_below: int | None = Field(
        None, description="A program with fewer trials of the named disease is flagged."
    )
    disease_note: str | None = Field(None, description="What naming a disease changes, in words.")
    label_source: LabelSourceOut | None = Field(
        None,
        description="The source of the products' `not_labeled_for` and `harvest_restriction`; null: none for "
        "this crop.",
    )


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


def crop_products(p: CropParams, catalog: ProductCatalog) -> list[CropProductOut]:
    rates = product_rates(p.programs)
    by = catalog.by_id
    table = load_labels(p.crop)
    labels = {pid: table.of(pid) if table else None for pid in rates}
    return [
        CropProductOut(
            id=x.id,
            name=x.name,
            generic=x.generic,
            active_ingredients=x.active_ingredients,
            unit=x.unit,
            rate=rates[x.id][0],
            other_rates=rates[x.id][1:],
            default_price=x.default_price,
            default_price_basis=x.default_price_basis,
            default_price_source=x.default_price_source,
            default_price_detail=x.default_price_detail,
            default_price_quotes=x.default_price_quotes,
            default_application_cost=None
            if x.default_price is None
            else application_cost(x.default_price, rates[x.id][0]),
            programs=[q.id for q in p.programs if any(part.product == x.id for part in q.parts)],
            not_labeled_for=None
            if (label := labels[x.id]) is None
            else [d.id for d in p.diseases if label.diseases.get(d.id) == "not_labeled"],
            harvest_restriction=label.harvest_restriction if label else None,
            notes=x.notes,
        )
        for x in ordered(by[pid] for pid in rates)
    ]


def part_out(part, catalog: ProductCatalog) -> PartOut:
    x = catalog.by_id[part.product]
    return PartOut(
        product=x.id,
        name=x.name,
        unit=x.unit,
        rate=part.rate,
        uses=part.uses,
        default_application_cost=None
        if x.default_price is None
        else application_cost(x.default_price, part.rate),
    )


def crop_spec(crop: str) -> CropSpecOut:
    p = load_params(crop)
    catalog = load_products()
    prices = default_prices(catalog)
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
        products_version=catalog.version,
        products=crop_products(p, catalog),
        default_price_change_limit=PRICE_CHANGE_LIMIT,
        breakeven_band=BREAKEVEN_BAND,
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
        class_unit=p.class_unit,
        inputs={name: spec_out(name, spec) for name, spec in p.inputs.items()},
        programs=[
            ProgramOut(
                id=x.id,
                name=x.name,
                rate=x.rate,
                applications=x.applications,
                at_planting=x.at_planting,
                parts=[part_out(part, catalog) for part in x.parts],
                default_cost=program_cost(x.parts, prices),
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
        label_source=label_source(crop),
    )


def label_source(crop: str) -> LabelSourceOut | None:
    table = load_labels(crop)
    if table is None:
        return None
    s = table.source
    return LabelSourceOut(
        title=s.title, publication=s.publication, revised=s.revised, url=s.url, note=table.note,
        diseases_not_covered=table.not_covered,
    )  # fmt: skip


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
        f"over the non-treated {p.severity_input} ({p.inputs[p.severity_input].unit}) of the class's trials. "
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


def _product_prices_model() -> type[BaseModel]:
    """One optional field per catalog product, by its id, so the schema lists the ids, units and defaults."""
    catalog = load_products()
    fields: dict[str, Any] = {}
    for x in ordered(catalog.products):
        unit = "application" if x.unit == APPLICATION else x.unit
        default = (
            f"default ${x.default_price:.4f}/{unit}" if x.default_price is not None else "no default price"
        )
        fields[x.id.replace("-", "_")] = (
            float | None,
            Field(None, alias=x.id, ge=0, le=MAX_PRICE, description=f"{x.name}: $ per {unit} ({default})."),
        )
    model = create_model(
        "ProductPrices",
        __config__=ConfigDict(extra="forbid", populate_by_name=True),
        **fields,
    )
    model.__doc__ = (
        "Prices by product id, $ per the product's unit; a product left out takes its default, null leaves "
        "out its programs."
    )
    return model


ProductPrices = _product_prices_model()


def given_prices(body: BaseModel) -> dict[str, float | None]:
    """The prices a request gave (null included; left out: not given)."""
    pp = getattr(body, "product_prices", None)
    return pp.model_dump(by_alias=True, exclude_unset=True) if pp is not None else {}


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
        product_prices=(
            ProductPrices,
            Field(
                default_factory=ProductPrices,
                description="Product prices, $ per the product's unit (the crop spec's `products`: fl oz, oz, or "
                "'application' for a product priced per acre per application), by product id. A price reaches "
                "every program that uses the product, at the program's rate. null leaves out every program "
                "that uses the product. Products not listed take their default price (moved by "
                "`default_price_change`); a product without a default price leaves its programs out unless "
                "given one here. Any catalog product may be given, used by this crop or not.",
            ),
        ),
        default_price_change=(
            float,
            Field(
                0.0,
                ge=-PRICE_CHANGE_LIMIT,
                le=PRICE_CHANGE_LIMIT,
                description=f"Percent added to every default product price (−{PRICE_CHANGE_LIMIT:g} to "
                f"{PRICE_CHANGE_LIMIT:g}; default 0): moves the "
                "defaults, not the prices given in `product_prices`.",
            ),
        ),
        costs=(
            dict[int, float | None],
            Field(
                default_factory=dict,
                max_length=MAX_LIST,
                description="Overrides: product cost for the whole program, $/acre, by program id, used in place "
                "of its products' prices (the response says so when a price of one of its products is given "
                f"too), 0 to {MAX_PRICE:,.0f}. null leaves the program out. Most requests need `product_prices` instead.",
            ),
        ),
        programs=(
            list[int] | None,
            Field(None, max_length=MAX_LIST, description="Only these program ids (default: every program)."),
        ),
        pay_groups=(
            list[PayGroup] | None,
            Field(
                None,
                min_length=1,
                max_length=MAX_LIST,
                description='Return only the programs in these groups, e.g. `["expected_to_pay"]` for every '
                "program expected to pay for itself at these inputs (default: every program). It narrows "
                "`programs`, when both are given. Programs not labeled for the disease named are never "
                "returned by it. `pay_group_counts` and `by_pressure_class` still cover every program "
                "considered; `results` is empty when none is in the groups. In a sweep: the programs in one "
                "of the groups at one or more of the values.",
            ),
        ),
        level=(
            float,
            Field(
                DEFAULT_LEVEL,
                ge=0.5,
                le=MAX_LEVEL,
                description="Confidence level of the intervals (default 0.95).",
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


GROUP_DESCRIPTION = (
    f"Whether the program is expected to pay for itself, by `net_benefit` as served: expected_to_pay (over "
    f"${BREAKEVEN_BAND:g}/acre), about_breakeven (−${BREAKEVEN_BAND:g} to ${BREAKEVEN_BAND:g}, the ends "
    f"included) or not_expected_to_pay (under −${BREAKEVEN_BAND:g}). By the dollars alone: a program flagged "
    "not_labeled has a group too, but is not counted or returned as one of it."
)


class PayGroupCounts(Out):
    """How many programs are in each group: every program compared (the request's, less those left out and, with
    a disease named, those not labeled for it), whether or not `pay_groups` asked for its group."""

    expected_to_pay: int
    about_breakeven: int
    not_expected_to_pay: int


class PayGroupPrograms(Out):
    """The ids of the programs in each group, highest expected net benefit first."""

    expected_to_pay: list[int]
    about_breakeven: list[int]
    not_expected_to_pay: list[int]


class FlagOut(Out):
    kind: FlagKind = Field(
        description="not_labeled: none of its products is labeled for the disease named, so it is listed last; "
        "part_not_labeled: some of its products aren't; outside_observed_range: an input lies outside this program's trials (the estimate "
        "extrapolates); thin_data: few trials behind the program; thin_disease_data: few of its trials had the "
        "disease named."
    )
    message: str
    input: str | None = None
    value: float | None = None
    observed_min: float | None = None
    observed_max: float | None = None
    program_trials: int | None = Field(
        None, description="thin_data: the program's trials, when they are few in all; else null."
    )
    class_trials: int | None = Field(
        None, description="thin_data: its trials in the pressure class used, when those are few; else null."
    )
    pressure_class: str | None = Field(None, description="The class `class_trials` counts (its id).")


class PartCostOut(Out):
    product: str
    name: str
    unit: str
    rate: float = Field(description="Rate per application, in the product's unit.")
    uses: int
    price: float | None = Field(description="The price used, $ per unit.")
    price_source: PriceSource
    application_cost: float | None = Field(
        description="One application's product cost, $/acre, to the cent: the program's product cost is "
        "Σ uses × this (unless overridden)."
    )


class ProgramResultOut(Out):
    program_id: int
    program: str
    rate: str
    applications: int
    product_cost: float = Field(description="$/acre for the whole program.")
    cost_source: Literal["default", "user"] = Field(
        description="default: every product at its default price; user: an override in `costs`, or a price "
        "given in `product_prices`."
    )
    product_cost_from: ProductCostFrom = Field(
        description="parts: priced from its products (`parts`); override: the request's `costs` for it."
    )
    parts: list[PartCostOut] = Field(description="Its products with the prices used.")
    application_cost: float = Field(
        description="Application cost for all of the program's applications, $/acre."
    )
    total_cost: float = Field(description="Product plus application cost, $/acre.")
    yield_benefit: float = Field(description="Expected yield preserved, in the crop's yield units per acre.")
    yield_benefit_low: float = Field(
        description="The interval at `level` on the average yield preserved over many fields and years like "
        "this one (see interval_note), not the range for one field."
    )
    yield_benefit_high: float
    net_benefit: float = Field(
        description="Expected yield benefit × price − total cost, $/acre: the average over fields and years. It can "
        "be positive with a chance to break even under 50%, when a few large gains outweigh many small losses."
    )
    pay_group: PayGroup = Field(description=GROUP_DESCRIPTION)
    net_benefit_low: float = Field(
        description="The interval at `level` on the average net benefit (see interval_note), not the range for "
        "one field."
    )
    net_benefit_high: float
    net_benefit_inner_low: float = Field(description="The net benefit's interval at `inner_level` (80%).")
    net_benefit_inner_high: float
    breakeven_cost: float = Field(
        description="The total cost at which the expected net benefit is zero, $/acre. Every amount is rounded "
        "on its own, so this less `total_cost` can differ from `net_benefit` by a cent."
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
    thin: bool = Field(
        description="Fewer trials than the crop's threshold, in all or in the pressure class used (its "
        "thin_data flag says which)."
    )
    flags: list[FlagOut] = Field(description="Caveats on this result: inputs outside its trials, thin data.")


class LeftOutOut(Out):
    program_id: int
    program: str
    reason: LeftOutReason = Field(
        description="cost_null: the request set its cost to null; price_null: the request set the price of one "
        "of its products to null; no_default_cost: a product of it has no default price and the request gave "
        "none."
    )
    message: str
    products: list[str] = Field(
        description="The products without a price (ids): products_cleared then products_without_default; "
        "empty for cost_null."
    )
    products_cleared: list[str] = Field(
        description="Of those, the products whose price the request set to null."
    )
    products_without_default: list[str] = Field(
        description="Of those, the products with no default price and none given."
    )


class ProductPriceOut(Out):
    product: str
    name: str
    generic: str | None
    unit: str
    rate: float = Field(description="Its rate per application in this crop.")
    price: float | None = Field(description="The price used, $ per unit; null: none (its programs left out).")
    source: PriceSource = Field(
        description="default: the catalog's default price, moved by default_price_change; user: given."
    )
    default_price: float | None = Field(description="The catalog's default price, before the adjustment.")
    application_cost: float | None = Field(description="One application at this crop's rate, $/acre.")


def price_out(x: PriceUsed) -> ProductPriceOut:
    return ProductPriceOut(**x.__dict__)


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
    """Where programs would pay: the calculation averaged over one pressure class's trials, everything else
    as requested."""

    pressure_class: str = Field(description="The class id.")
    name: str
    severity: float = Field(
        description="The class's representative (median) severity; the calculation averages over its trials' "
        "severities."
    )
    programs: int = Field(
        description="Programs compared: the request's, less those left out and, with a disease named, those not "
        "labeled for it."
    )
    pay_group_counts: PayGroupCounts
    pay_groups: PayGroupPrograms


def class_summary_out(c: ClassSummary) -> ClassSummaryOut:
    return ClassSummaryOut(
        pressure_class=c.pressure_class.id,
        name=c.pressure_class.name,
        severity=c.severity,
        programs=c.programs,
        pay_group_counts=PayGroupCounts(**{g: len(ids) for g, ids in c.pay_groups.items()}),
        pay_groups=PayGroupPrograms(**c.pay_groups),
    )


class RoiResponse(Out):
    crop: str
    parameters_version: str
    products_version: str = Field(
        description="The product catalog's version, whose default prices were used."
    )
    default_price_change: float = Field(description="The adjustment applied to the default prices, percent.")
    prices: list[ProductPriceOut] = Field(
        description="The crop's products (branded A–Z, then generics) with the prices used."
    )
    notes: list[str] = Field(
        default_factory=list,
        description="Notes on the request: a program whose `costs` override sets aside a price given for one "
        "of its products.",
    )
    inputs: dict[str, float] = Field(
        description="Every input used, defaults included. With a pressure class (given or default) the severity "
        "shown is the median of the class's trials, while the results average over all of them: to repeat the "
        "result send `pressure_class`, not this severity."
    )
    defaults_applied: list[str]
    severity_input: str = Field(description="The input the disease pressure sets.")
    severity_given_as: SeverityGivenAs = Field(
        description="pressure_class: from the class given; value: the severity input given; default: "
        "neither given, the default class used."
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
    interval_note: str = Field(description="What the _low/_high intervals cover, in words.")
    label_note: str = Field(description="What the calculator checks of product labels: pass this on.")
    field_sd: float | None = Field(
        description="SD of a new field's true benefit around a program's mean at the severity used, on "
        "`response_scale` (proportional benefit, or log response ratio; a pressure class: the root mean "
        "square over its trials' severities), as in the chance to break even: the root mean square over the "
        "programs compared, whose own values differ where the model has random slopes (each result's "
        "`field_sd`)."
    )
    response_scale: Literal["proportion", "log"] = Field(
        description="The scale `field_sd` and the crop's coefficients are on (the crop spec's "
        "`response_scale`, D37)."
    )
    breakeven_band: float = Field(description=BAND_DESCRIPTION)
    pay_group_counts: PayGroupCounts
    pay_groups: list[PayGroup] | None = Field(
        description="The groups the request asked for: `results` holds only their programs. Null: no filter, every "
        "program."
    )
    results: list[ProgramResultOut] = Field(
        description="Each program with its group (`pay_group`), highest expected net benefit first; with a "
        "disease named, the programs not labeled for it (flag not_labeled) after all the others. The order is "
        "not a recommendation: the programs expected to pay are a set of options. Only the groups in `pay_groups`, when the request gave them: empty when no "
        "program is in them."
    )
    left_out: list[LeftOutOut] = Field(description="Programs left out, with the reason.")
    by_pressure_class: list[ClassSummaryOut] = Field(
        description="Per pressure class, the same calculation averaged over the severities of the class's trials, with "
        "every other input, cost and program as requested: how many programs are in each group, and which "
        "(`pay_groups` in the request doesn't narrow it). Answers 'at what disease pressure would a program pay?' without a sweep."
    )
    source: SourceOut


def roi_response(calc: Calculation) -> RoiResponse:
    p = load_params(calc.crop)
    return RoiResponse(
        crop=calc.crop,
        parameters_version=calc.parameters_version,
        products_version=calc.products_version,
        default_price_change=calc.default_price_change,
        prices=[price_out(x) for x in calc.prices],
        notes=calc.notes,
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
        interval_note=INTERVAL_NOTE,
        label_note=label_note(calc.crop, calc.disease),
        field_sd=calc.field_sd,
        response_scale=p.form.scale,
        breakeven_band=BREAKEVEN_BAND,
        pay_group_counts=PayGroupCounts(**calc.pay_group_counts),
        pay_groups=calc.pay_groups,
        results=[
            ProgramResultOut(
                program_id=r.program_id,
                program=r.program,
                rate=r.rate,
                applications=r.applications,
                product_cost=round(r.product_cost, 2),
                cost_source=r.cost_source,  # type: ignore[arg-type]
                product_cost_from=r.product_cost_from,
                parts=[PartCostOut(**x.__dict__) for x in r.parts],
                application_cost=round(r.application_cost, 2),
                total_cost=round(r.total_cost, 2),
                yield_benefit=round(r.economics.yield_benefit, 3),
                yield_benefit_low=round(r.economics.yield_benefit_low, 3),
                yield_benefit_high=round(r.economics.yield_benefit_high, 3),
                net_benefit=round(r.economics.net_benefit, 2),
                pay_group=r.pay_group,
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
    thin: bool = Field(description="Fewer trials in all than the crop's threshold.")
    thin_at: list[bool] = Field(
        description="One per value of the varied input: few trials in all, or in the pressure class used there."
    )
    not_labeled: bool = Field(
        False, description="None of its products is labeled for the disease named (null disease: false)."
    )
    observed_min: float | None = Field(
        description="The varied input's lowest value in this program's trials (null: no range kept)."
    )
    observed_max: float | None
    yield_benefit: list[float] = Field(description="One per value of the varied input.")
    net_benefit: list[float]
    pay_group: list[PayGroup] = Field(
        description="The program's group at each value, by its net benefit there (the ROI result's `pay_group`)."
    )
    net_benefit_low: list[float]
    net_benefit_high: list[float]
    breakeven_probability: list[float]


class SweepResponse(Out):
    crop: str
    parameters_version: str
    products_version: str
    default_price_change: float
    prices: list[ProductPriceOut] = Field(description="The crop's products with the prices used.")
    notes: list[str] = Field(default_factory=list)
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
    breakeven_band: float = Field(description=BAND_DESCRIPTION)
    pay_group_counts: list[PayGroupCounts] = Field(
        description="One per value of the varied input: how many of the programs compared are in each group there."
    )
    pay_groups: list[PayGroup] | None = Field(
        description="The groups the request asked for: `series` holds only the programs in one of them at one or "
        "more of the values. Null: no filter, every program."
    )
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
                thin=programs[pid].data.thin,
                thin_at=[x.thin for x in rows],
                not_labeled=any(f.kind == "not_labeled" for f in rows[0].flags),
                observed_min=rng.min if rng else None,
                observed_max=rng.max if rng else None,
                yield_benefit=[x.yield_benefit for x in rows],
                net_benefit=[x.net_benefit for x in rows],
                pay_group=[x.pay_group for x in rows],
                net_benefit_low=[x.net_benefit_low for x in rows],
                net_benefit_high=[x.net_benefit_high for x in rows],
                breakeven_probability=[x.breakeven_probability for x in rows],
            )
        )
    varied_severity = sw.vary == params.severity_input
    return SweepResponse(
        crop=first.crop,
        parameters_version=first.parameters_version,
        products_version=first.products_version,
        default_price_change=first.default_price_change,
        prices=first.prices,
        notes=first.notes,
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
        breakeven_band=BREAKEVEN_BAND,
        pay_group_counts=[PayGroupCounts(**c.pay_group_counts) for c in sw.calculations],
        pay_groups=sw.pay_groups,
        series=series,
        left_out=first.left_out,
        source=first.source,
    )
