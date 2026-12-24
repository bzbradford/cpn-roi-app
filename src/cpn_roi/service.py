"""The calculator as a service: crop specs in, program results out, grouped by whether they are expected to pay.

The REST API and the MCP tools both call `calculate`, so every client gets the same numbers, the same
validation and the same provenance. Inputs use the parameter files' names and units (severity and
defoliation in percent, soybean's DIX on its 0–100 scale); the form's terms carry any scaling.

Disease pressure is given either as a value of the crop's severity input or as a pressure class. A class
stands for its trials (D21): its results average over their non-treated severities (`roi.class_benefit`);
the inputs echo its representative severity, the median of those trials, and the result says which was
given. Where the crop offers it (corn, D27), a request may name the main disease: each program's θ for that
disease replaces its θ over the trials' mix (`for_disease`), and the severity is that disease's. Each
program's result is flagged when an input lies outside that program's trials (L12), its data are thin
(D14), few of its trials fall in the pressure class used (D21), or few rated the disease named (D27). With a
disease named, a program none of whose products is labeled for it is flagged and listed after the others,
whatever its net benefit (D45, `labels.py`); its numbers don't change. A
program with a product that has no price is left out, with the reason.

Whether a program pays is said in three groups (`pay_group`, D50): expected to pay, about break even (within
`BREAKEVEN_BAND` of $0) and not expected to pay. There is usually a menu of programs that pay, not one to
always choose, so nothing here names a best one. Every result carries its group and the calculation counts
them; `pay_groups` asks for the programs of some groups only. The same groups are given per pressure class with
the other inputs as given (`by_pressure_class`): where programs pay, without a second call.

Product costs (D40, D41): a program's product cost is priced from its parts (`params.Part`: product, rate,
uses) at the product catalog's prices per unit (`products.program_cost`), so a price given once reaches every
program that uses the product. `product_prices` gives prices ($ per the product's unit; null leaves out every
program that uses the product); `default_price_change` (percent, ±`PRICE_CHANGE_LIMIT`) moves the catalog's
default prices, never a price given. A program's `costs` entry ($/acre for its products) overrides the
parts' sum. The result echoes the prices used (each `default` or `user`), the adjustment and the catalog's
version, and each program's parts with their cost per application.
"""

from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from threading import Lock
from typing import Literal, get_args

from .labels import load_labels
from .params import CROPS, CropParams, DiseaseOption, NumberInput, PressureClass, Program, load_params
from .products import (
    PRICE_CHANGE_LIMIT,
    ProductCatalog,
    application_cost,
    crop_rates,
    load_products,
    ordered,
    program_cost,
)
from .roi import Benefit, Economics, ProbabilityBasis, benefit, class_benefit, economics

DEFAULT_LEVEL = 0.95
MAX_LEVEL = 0.999  # a wider interval says nothing the normal tails can support
MAX_PRICE = 10_000.0  # $ per unit of product or per acre: far above any fungicide, so a typo is refused
MAX_LIST = 100  # entries in a request's programs, costs or prices: more than any crop has
INNER_LEVEL = 0.80  # the inner interval every result also carries (net_benefit_inner_*)
# $/acre either side of $0 that counts as about break even (D50). Near what the model can't settle: corn's
# materiality threshold is $3.20 (D35, D49), and its middle program moves $3.40 with the yield curve's k between
# 5 and 20 (docs/methods.md)
BREAKEVEN_BAND = 3.00

FlagKind = Literal[
    "not_labeled", "part_not_labeled", "outside_observed_range", "thin_data", "thin_disease_data"
]
UNKNOWN_DISEASE = "unknown"
LeftOutReason = Literal["cost_null", "price_null", "no_default_cost"]
SeverityGivenAs = Literal["pressure_class", "value", "default"]
PriceSource = Literal["default", "user"]
ProductCostFrom = Literal["parts", "override"]
PayGroup = Literal["expected_to_pay", "about_breakeven", "not_expected_to_pay"]
PAY_GROUPS: tuple[PayGroup, ...] = get_args(PayGroup)


class InputError(ValueError):
    """A request the calculator can't answer; `problems` maps each field to what's wrong with it."""

    def __init__(self, problems: dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in problems.items()))
        self.problems = problems


@dataclass(frozen=True)
class Flag:
    """A caveat on one program's result."""

    kind: FlagKind
    message: str
    input: str | None = None  # outside_observed_range: the input, its value and the program's range
    value: float | None = None
    observed_min: float | None = None
    observed_max: float | None = None
    program_trials: int | None = None  # thin_data: the program's trials, when they are few in all
    class_trials: int | None = None  # thin_data: its trials in the pressure class used, when those are few
    pressure_class: str | None = None  # and that class's id


@dataclass(frozen=True)
class PartCost:
    """One product of a program, priced: its price per unit used and one application's cost (None: no
    price)."""

    product: str
    name: str
    unit: str
    rate: float
    uses: int
    price: float | None
    price_source: PriceSource
    application_cost: float | None  # one application, $/acre, to the cent


@dataclass(frozen=True)
class PriceUsed:
    """A product of the crop with the price the calculation used ($ per its unit) and its cost per
    application at the crop's reference rate (`products.product_rates`; a program's parts have their own)."""

    product: str
    name: str
    generic: str | None
    unit: str
    rate: float  # in this crop: the reference rate
    price: float | None
    source: PriceSource
    default_price: float | None  # the catalog's, before the adjustment
    application_cost: float | None


@dataclass(frozen=True)
class Pricing:
    """The prices a calculation uses: the catalog's defaults moved by `change` percent, then the user's."""

    catalog: ProductCatalog
    prices: dict[str, float | None]
    user: frozenset[str]
    change: float

    def source(self, product: str) -> PriceSource:
        return "user" if product in self.user else "default"


def pricing(
    product_prices: Mapping[str, float | None] | None = None,
    default_price_change: float = 0.0,
    catalog: ProductCatalog | None = None,
) -> Pricing:
    """Prices per product: the catalog's defaults moved by `default_price_change` percent, replaced by the
    given ones (`price_problems` validates them first)."""
    catalog = catalog or load_products()
    given = dict(product_prices or {})
    k = 1 + default_price_change / 100
    prices = {p.id: None if p.default_price is None else p.default_price * k for p in catalog.products}
    prices |= given
    return Pricing(catalog, prices, frozenset(given), default_price_change)


def price_problems(
    catalog: ProductCatalog, product_prices: Mapping[str, float | None], change: float
) -> dict[str, str]:
    problems: dict[str, str] = {}
    known = catalog.by_id
    for pid, price in product_prices.items():
        if pid not in known:
            problems[f"product_prices.{pid}"] = "unknown product id; the crop spec lists its products' ids"
        elif price is not None and not 0 <= price <= MAX_PRICE:
            problems[f"product_prices.{pid}"] = f"must be between 0 and {MAX_PRICE:,.0f} ($)"
    if not -PRICE_CHANGE_LIMIT <= change <= PRICE_CHANGE_LIMIT:
        problems["default_price_change"] = (
            f"must be between {-PRICE_CHANGE_LIMIT:g} and {PRICE_CHANGE_LIMIT:g} (%)"
        )
    return problems


def part_costs(program: Program, pr: Pricing) -> list[PartCost]:
    by = pr.catalog.by_id
    out = []
    for part in program.parts:
        prod = by[part.product]
        price = pr.prices.get(part.product)
        out.append(
            PartCost(
                product=part.product,
                name=prod.name,
                unit=prod.unit,
                rate=part.rate,
                uses=part.uses,
                price=price,
                price_source=pr.source(part.product),
                application_cost=None if price is None else application_cost(price, part.rate),
            )
        )
    return out


def prices_used(params: CropParams, pr: Pricing) -> list[PriceUsed]:
    """The crop's products (catalog order: branded A–Z, then generics) with the prices used."""
    rates = crop_rates(params.programs)
    by = pr.catalog.by_id
    out = []
    for prod in ordered(by[pid] for pid in rates):
        price = pr.prices.get(prod.id)
        out.append(
            PriceUsed(
                product=prod.id,
                name=prod.name,
                generic=prod.generic,
                unit=prod.unit,
                rate=rates[prod.id],
                price=price,
                source=pr.source(prod.id),
                default_price=prod.default_price,
                application_cost=None if price is None else application_cost(price, rates[prod.id]),
            )
        )
    return out


def pay_group(net_benefit: float) -> PayGroup:
    """Whether an expected net benefit pays, decided on the number served (to the cent), so every client agrees
    with what it shows; exactly `BREAKEVEN_BAND` either way is about break even."""
    net = round(net_benefit, 2)
    if net > BREAKEVEN_BAND:
        return "expected_to_pay"
    return "not_expected_to_pay" if net < -BREAKEVEN_BAND else "about_breakeven"


@dataclass(frozen=True)
class ProgramResult:
    program_id: int
    program: str
    rate: str
    applications: int
    product_cost: float
    cost_source: str  # "default": every part at its default price; "user": the override, or a price given
    application_cost: float  # for all applications
    total_cost: float
    economics: Economics
    field_sd: float | None = (
        None  # a new field's SD around this program's mean (a class: the root mean square)
    )
    trials: int = 0
    thin: bool = False
    flags: list[Flag] = field(default_factory=list)
    parts: list[PartCost] = field(default_factory=list)
    product_cost_from: ProductCostFrom = "parts"

    @property
    def pay_group(self) -> PayGroup:
        """By its expected net benefit alone: a program not labeled for the disease named has one too, but isn't
        counted (`grouped`)."""
        return pay_group(self.economics.net_benefit)


def grouped(results: Sequence[ProgramResult]) -> dict[PayGroup, list[int]]:
    """The program ids in each group, in the results' order, leaving out those not labeled for the disease named
    (D45: the answer to "would any pay?" isn't one of them)."""
    out: dict[PayGroup, list[int]] = {g: [] for g in PAY_GROUPS}
    for r in results:
        if not is_not_labeled(r):
            out[r.pay_group].append(r.program_id)
    return out


@dataclass(frozen=True)
class LeftOut:
    program_id: int
    program: str
    reason: LeftOutReason
    message: str
    products: list[str] = field(default_factory=list)  # the products without a price (ids): the two below
    products_cleared: list[str] = field(default_factory=list)  # set to null by the request
    products_without_default: list[str] = field(default_factory=list)  # no default price, none given


@dataclass(frozen=True)
class ClassSummary:
    """Where programs would pay: the same calculation averaged over one pressure class's trials (D21),
    every other input and cost as requested, over the request's programs: those with a cost and, with a disease
    named, labeled for it (D45), whatever `pay_groups` asks for."""

    pressure_class: PressureClass
    severity: float
    programs: int  # programs compared (the request's, less those left out or not labeled)
    pay_groups: dict[PayGroup, list[int]]  # program ids, highest expected net benefit first


@dataclass(frozen=True)
class Calculation:
    crop: str
    parameters_version: str
    inputs: dict[str, float]
    defaults_applied: list[str]
    level: float
    probability_basis: ProbabilityBasis
    results: list[ProgramResult]  # highest expected net benefit first; only the groups asked for, if any were
    inner_level: float = INNER_LEVEL
    left_out: list[LeftOut] = field(default_factory=list)
    # a new field's SD at the severity used, the root mean square over the programs compared (and a class's
    # severities): each program's is in its result (they differ with random slopes, D30)
    field_sd: float | None = None
    severity_input: str = "severity"
    severity_given_as: SeverityGivenAs = "value"
    pressure_class: PressureClass | None = None  # the class given (or the default one), else None
    by_pressure_class: list[ClassSummary] = field(default_factory=list)
    disease: DiseaseOption | None = None  # the disease named (D27); None: unknown, the trials' mix
    products_version: str = ""
    default_price_change: float = 0.0
    prices: list[PriceUsed] = field(default_factory=list)  # the crop's products, catalog order
    notes: list[str] = field(default_factory=list)
    # programs per group, over every program compared (`grouped`), also those `pay_groups` keeps out of `results`
    pay_group_counts: dict[PayGroup, int] = field(default_factory=dict)
    pay_groups: list[PayGroup] | None = None  # the groups asked for; None: no filter


def check_input(name: str, value: float, spec: NumberInput) -> str | None:
    if not spec.min <= value <= spec.max:
        return f"must be between {spec.min:g} and {spec.max:g} {spec.unit}"
    if spec.presets and choice_only(spec) and value not in spec.presets.values():
        allowed = ", ".join(f"{v:g}" for v in spec.presets.values())
        return f"must be one of {allowed}"
    return None


def choice_only(spec: NumberInput) -> bool:
    allowed = round((spec.max - spec.min) / spec.step) + 1
    return allowed == len(spec.presets)


def for_disease(params: CropParams, program: Program, disease: DiseaseOption | None) -> Program:
    """The program as the form sees it with `disease` named (D27): its θ, SE and gradient for the disease
    swapped with the ones the form reads (the θ over the trials' mix), so the delta method carries the
    named disease's θ through the covariate and the mix θ's only through the coefficients."""
    if disease is None or params.disease_theta is None:
        return program
    a, b = params.disease_theta, disease.theta_key

    def swap(d: dict) -> dict:
        out = dict(d)
        if a in d or b in d:
            out[a], out[b] = d.get(b), d.get(a)
            out = {k: v for k, v in out.items() if v is not None}
        return out

    return program.model_copy(
        update={"theta": swap(program.theta), "theta_se": swap(program.theta_se),
                "theta_gradient": swap(program.theta_gradient)}
    )  # fmt: skip


def resolve_disease(params: CropParams, disease: str | None) -> DiseaseOption | None:
    """The named disease (by id or name, any case), None for unknown; InputError when the crop has none."""
    if disease is None or disease.strip().lower() == UNKNOWN_DISEASE:
        return None
    key = disease.strip().lower()
    hit = next((d for d in params.diseases if key in (d.id, d.name.lower())), None)
    if hit is None:
        allowed = ", ".join([UNKNOWN_DISEASE, *(d.id for d in params.diseases)]) if params.diseases else ""
        raise InputError(
            {
                "disease": f"unknown disease; expected one of {allowed}"
                if allowed
                else "this crop has no disease choice"
            }
        )
    return hit


def asked_groups(pay_groups: Sequence[str] | None) -> list[PayGroup] | None:
    """The groups a request asks for, each once and in `PAY_GROUPS`' order; None: every program."""
    if pay_groups is None:
        return None
    unknown = [g for g in pay_groups if g not in PAY_GROUPS]
    if unknown or not pay_groups:
        said = "unknown group" if unknown else "give at least one group, or leave it out for every program"
        raise InputError({"pay_groups": f"{said}; expected {', '.join(PAY_GROUPS)}"})
    return [g for g in PAY_GROUPS if g in pay_groups]


def calculate(
    crop: str,
    inputs: Mapping[str, float | None] | None = None,
    costs: Mapping[int, float | None] | None = None,
    programs: Sequence[int] | None = None,
    level: float = DEFAULT_LEVEL,
    pressure_class: str | None = None,
    by_class: bool = True,
    disease: str | None = None,
    product_prices: Mapping[str, float | None] | None = None,
    default_price_change: float = 0.0,
    pay_groups: Sequence[str] | None = None,
) -> Calculation:
    """A crop's programs: their expected net benefit, chance to break even and whether they are expected to pay.

    inputs: by parameter-file name; missing or None takes the default (listed in `defaults_applied`).
    pressure_class: a class id instead of a value of the severity input (not both); the results
      average over the class's trials' severities (D21), and the inputs echo their median.
    costs: product cost overrides by program id ($/acre for the program's products, in place of its parts'
      sum); None leaves that program out.
    product_prices: $ per the product's unit, by catalog product id; None leaves out every program that uses
      the product. A product without a default price needs one here, or its programs are left out.
    default_price_change: percent (−25 to 25) applied to the catalog's default prices, not to given ones.
    programs: only these program ids (default: all).
    by_class: also summarise, per pressure class, which programs would pay over its trials' severities
      with the other inputs as given (`by_pressure_class`; the sweep leaves it out).
    disease: a disease id or name the crop offers (`params.diseases`, D27), or None / "unknown": the trials'
      mix. The severity input is then that disease's severity.
    pay_groups: return only the programs in these groups (`PAY_GROUPS`), of those `programs` selects. Programs
      not labeled for the disease named are in no group asked for. The counts, the per-class groups, the field SD
      and the programs left out still cover every program considered; no program in the groups is an empty
      `results`, not an error.
    """
    wanted = asked_groups(pay_groups)
    if crop not in CROPS:
        raise InputError({"crop": f"unknown crop; expected one of {', '.join(CROPS)}"})
    params = load_params(crop)
    named = resolve_disease(params, disease)
    inputs = dict(inputs or {})
    costs = dict(costs or {})
    problems: dict[str, str] = {}
    sev = params.severity_input

    unknown = set(inputs) - set(params.inputs)
    for name in sorted(unknown):
        problems[f"inputs.{name}"] = f"unknown input; expected {', '.join(params.inputs)}"
    values: dict[str, float] = {}
    defaults: list[str] = []
    for name, spec in params.inputs.items():
        value = inputs.get(name)
        if value is None:
            values[name] = spec.default
            defaults.append(name)
            continue
        if problem := check_input(name, value, spec):
            problems[f"inputs.{name}"] = problem
        values[name] = value

    given_as: SeverityGivenAs = "value"
    klass: PressureClass | None = None
    ids = [c.id for c in params.pressure_classes]
    if pressure_class is not None:
        if pressure_class not in ids:
            problems["pressure_class"] = f"unknown class; expected one of {', '.join(ids) or '(none)'}"
        elif inputs.get(sev) is not None:
            problems["pressure_class"] = f"give a pressure class or inputs.{sev}, not both"
        else:
            klass = params.pressure_class(pressure_class)
            values[sev] = klass.representative_severity
            defaults.remove(sev)
            given_as = "pressure_class"
    elif sev in defaults:
        given_as = "default"
        if params.default_pressure_class is not None:
            klass = params.pressure_class(params.default_pressure_class)

    if not 0.5 <= level <= MAX_LEVEL:
        problems["level"] = f"must be between 0.5 and {MAX_LEVEL:g}"

    for key, given_list in (
        ("programs", programs or ()),
        ("costs", costs),
        ("product_prices", product_prices or ()),
    ):
        if len(given_list) > MAX_LIST:
            raise InputError({key: f"at most {MAX_LIST} entries"})
    by_id = {p.id: p for p in params.programs}
    for pid in sorted(set(costs) - set(by_id)):
        problems[f"costs.{pid}"] = "unknown program id"
    for pid, cost in costs.items():
        if cost is not None and not 0 <= cost <= MAX_PRICE:
            problems[f"costs.{pid}"] = f"must be between 0 and {MAX_PRICE:,.0f} ($/acre)"
    selected = list(dict.fromkeys(programs)) if programs is not None else list(by_id)
    for pid in selected:
        if pid not in by_id:
            problems[f"programs.{pid}"] = "unknown program id"
    catalog = load_products()
    given = dict(product_prices or {})
    problems |= price_problems(catalog, given, default_price_change)
    if problems:
        raise InputError(problems)

    pr = pricing(given, default_price_change, catalog)
    chosen = [for_disease(params, by_id[pid], named) for pid in selected]
    results, left_out = _results(params, chosen, costs, pr, values, level, klass, named)
    summaries = (
        [_class_summary(params, k, chosen, costs, pr, values, level, named) for k in params.pressure_classes]
        if by_class
        else []
    )
    notes = []
    for p in chosen:
        both = [x.product for x in p.parts if x.product in pr.user]
        if p.id in costs and costs[p.id] is not None and both:
            notes.append(
                f"{p.name} (program {p.id}): its cost in `costs` is used in place of its products' prices, "
                f"so the price given for {', '.join(both)} does not change it."
            )
    counts = {g: len(ids) for g, ids in grouped(results).items()}
    return Calculation(
        crop=crop,
        parameters_version=params.version,
        inputs=values,
        defaults_applied=defaults,
        level=level,
        probability_basis="mean_response" if params.field_sd is None else "field",
        results=results if wanted is None else [r for r in results if _in_groups(r, wanted)],
        left_out=left_out,
        field_sd=field_sd_used(params, values, klass, results),
        severity_input=sev,
        severity_given_as=given_as,
        pressure_class=klass,
        by_pressure_class=summaries,
        disease=named,
        products_version=catalog.version,
        default_price_change=default_price_change,
        prices=prices_used(params, pr),
        notes=notes,
        pay_group_counts=counts,
        pay_groups=wanted,
    )


def _in_groups(r: ProgramResult, wanted: Sequence[PayGroup]) -> bool:
    return r.pay_group in wanted and not is_not_labeled(r)


def field_sd_used(
    params: CropParams,
    values: Mapping[str, float],
    klass: PressureClass | None,
    results: Sequence[ProgramResult] = (),
) -> float | None:
    """A new field's SD at the severity used: the root mean square of the results' (each over a class's
    severities, with its random slopes, D30); without results, the crop's σ(S) alone, over a class's
    severities its root mean square."""
    f = params.field_sd
    if f is None:
        return None
    sds = [r.field_sd for r in results if r.field_sd is not None]
    if sds:
        return math.sqrt(sum(v * v for v in sds) / len(sds))
    sev = klass.severities if klass is not None and klass.severities else [values[params.severity_input]]
    return math.sqrt(sum(f.at(float(s)) ** 2 for s in sev) / len(sev))


def program_benefit(
    params: CropParams, p: Program, values: Mapping[str, float], klass: PressureClass | None = None
) -> Benefit:
    """A program's benefit at the values, or over a class's trial severities (D21)."""
    if klass is not None and klass.severities:
        return class_benefit(params.form, p, values, params.severity_input, klass.severities, params.field_sd)
    return benefit(params.form, p, values, params.field_sd)


class _BenefitCache:
    """Benefits already calculated, the oldest used dropped first. A benefit depends on the program, the disease
    named, the class or severity and the form's other inputs, never on the yield, prices or costs, yet it is
    nearly all of a request's time: a class's is an average over up to 67 trials for each program. Keyed by the
    parameters' identity, and each entry keeps them, so an entry can't outlive or be mistaken for another file's."""

    def __init__(self, size: int) -> None:
        self.size = size
        self._entries: OrderedDict[tuple, tuple[CropParams, Benefit]] = OrderedDict()
        self._lock = Lock()  # requests run in threads

    def get(
        self,
        params: CropParams,
        p: Program,
        values: Mapping[str, float],
        klass: PressureClass | None,
        disease: DiseaseOption | None,
    ) -> Benefit:
        used = {t.input for t in params.form.terms if t.input is not None}
        if params.field_sd is not None:
            used.add(params.field_sd.input)
        by_class = klass is not None and bool(klass.severities)
        if by_class:
            used.discard(params.severity_input)  # the class's severities stand in for it
        key = (
            id(params),
            p.id,
            disease.id if disease else None,
            klass.id if klass is not None and by_class else None,
            tuple((k, values[k]) for k in sorted(used)),
        )
        with self._lock:
            hit = self._entries.get(key)
            if hit is not None:
                self._entries.move_to_end(key)
                return hit[1]
        b = program_benefit(params, p, values, klass)
        with self._lock:
            self._entries[key] = (params, b)
            while len(self._entries) > self.size:
                self._entries.popitem(last=False)
        return b


# every crop's classes and diseases are about 700 entries; the rest is for custom severities and sweeps
BENEFITS = _BenefitCache(4096)


def _results(
    params: CropParams,
    programs: Sequence[Program],
    costs: Mapping[int, float | None],
    pr: Pricing,
    values: Mapping[str, float],
    level: float,
    klass: PressureClass | None = None,
    disease: DiseaseOption | None = None,
) -> tuple[list[ProgramResult], list[LeftOut]]:
    """Each program's result at these values (over the class's severities when `klass`), highest expected
    net benefit first, those not labeled for the disease named after the rest (D45), and those left out."""
    appl = values["application_cost"]
    results: list[ProgramResult] = []
    left_out: list[LeftOut] = []
    for p in programs:
        parts = part_costs(p, pr)
        override = p.id in costs
        if override:
            product = costs[p.id]
            if product is None:
                left_out.append(LeftOut(p.id, p.name, "cost_null", "Its cost was set to null."))
                continue
        else:
            product = program_cost(p.parts, pr.prices)
            if product is None:
                left_out.append(_left_out(p, parts))
                continue
        user = override or any(x.price_source == "user" for x in parts)
        total = product + appl * p.applications
        b = BENEFITS.get(params, p, values, klass, disease)
        e = economics(
            b,
            crop_yield=values["yield"],
            price=values["price"],
            total_cost=total,
            level=level,
            inner_level=INNER_LEVEL,
        )
        results.append(
            ProgramResult(
                program_id=p.id,
                program=p.name,
                rate=p.rate,
                applications=p.applications,
                product_cost=product,
                cost_source="user" if user else "default",
                application_cost=appl * p.applications,
                total_cost=total,
                economics=e,
                field_sd=b.field_sd,
                trials=p.data.trials,
                thin=p.data.thin or class_thin(params, p, values, klass)[0],
                flags=flags(params, p, values, klass, disease),
                parts=parts,
                product_cost_from="override" if override else "parts",
            )
        )
    results.sort(key=lambda r: (is_not_labeled(r), -r.economics.net_benefit))
    return results, left_out


def _class_summary(
    params: CropParams,
    klass: PressureClass,
    programs: Sequence[Program],
    costs: Mapping[int, float | None],
    pr: Pricing,
    values: Mapping[str, float],
    level: float,
    disease: DiseaseOption | None = None,
) -> ClassSummary:
    at = {**values, params.severity_input: klass.representative_severity}
    results, _ = _results(params, programs, costs, pr, at, level, klass, disease)
    groups = grouped(results)
    return ClassSummary(
        pressure_class=klass,
        severity=klass.representative_severity,
        programs=sum(len(ids) for ids in groups.values()),
        pay_groups=groups,
    )


def class_of(params: CropParams, severity: float) -> PressureClass | None:
    """The pressure class a severity falls in."""
    for c in params.pressure_classes:
        if severity >= c.lower and (c.upper is None or severity < c.upper):
            return c
    return None


def class_thin(
    params: CropParams, p: Program, values: Mapping[str, float], klass: PressureClass | None = None
) -> tuple[bool, PressureClass | None, int | None]:
    """(few of the program's trials in the class used, the class, its trials there): the class given, or
    the one the severity falls in (D21; review B I8). Unknown counts are not flagged."""
    c = klass or class_of(params, values[params.severity_input])
    if c is None or params.class_thin_below is None or c.id not in p.data.class_trials:
        return False, c, None
    n = p.data.class_trials[c.id]
    return n < params.class_thin_below, c, n


def flags(
    params: CropParams,
    p: Program,
    values: Mapping[str, float],
    klass: PressureClass | None = None,
    disease: DiseaseOption | None = None,
) -> list[Flag]:
    """A program's caveats at these inputs: products not labeled for the disease named (D45), each input outside its trials' range (L12) (a class: its
    representative severity), thin data overall (D14), few trials in the class used (D21) and few trials
    of the disease named (D27)."""
    out = label_flags(params.crop, p, disease)
    for name, r in p.observed_ranges.items():
        v = values[name]
        if v < r.min or v > r.max:
            spec = params.inputs[name]
            out.append(
                Flag(
                    kind="outside_observed_range",
                    input=name,
                    value=v,
                    observed_min=r.min,
                    observed_max=r.max,
                    message=f"{spec.label} {v:g} {spec.unit} is outside this program's trials "
                    f"({r.min:.3g}–{r.max:.3g} {spec.unit}): the estimate extrapolates.",
                )
            )
    thin_class, c, n = class_thin(params, p, values, klass)
    if p.data.thin or thin_class:
        parts = []
        if p.data.thin:
            parts.append(f"{p.data.trials} trials in all (under {params.thin_below})")
        if thin_class and c is not None:
            unit = "" if params.class_unit == "trial" else f"{params.class_unit}{'' if n == 1 else 's'} "
            parts.append(f"{n} {unit}at {c.name.lower()} disease pressure (under {params.class_thin_below})")
        out.append(
            Flag(
                kind="thin_data",
                message=f"Few trials: {' and '.join(parts)}, so this estimate is less certain and leans on "
                "the other programs.",
                program_trials=p.data.trials if p.data.thin else None,
                class_trials=n if thin_class else None,
                pressure_class=c.id if thin_class and c is not None else None,
            )
        )
    if disease is not None and params.disease_thin_below is not None:
        n_d = p.data.disease_trials.get(disease.id, 0)
        if n_d < params.disease_thin_below:
            out.append(
                Flag(
                    kind="thin_disease_data",
                    message=f"{n_d} of its trials had {disease.name} (under {params.disease_thin_below}): its "
                    f"control of {disease.name} leans on the other programs and its control of other diseases.",
                )
            )
    return out


def label_flags(crop: str, p: Program, disease: DiseaseOption | None) -> list[Flag]:
    """With a disease named: `not_labeled` when none of the program's products is labeled for it,
    `part_not_labeled` when some are (an at-planting product before a labeled foliar one)."""
    table = load_labels(crop) if disease is not None else None
    if table is None or disease is None or not (bad := table.not_labeled(p, disease.id)):
        return []
    catalog = load_products().by_id
    names = _list_names([catalog[x].name for x in bad])
    said = (
        f"{names} {'is' if len(bad) == 1 else 'are'} not labeled for {disease.name.lower()} ({table.cited})"
    )
    if len(bad) == len(p.parts):
        return [Flag(kind="not_labeled", message=f"{said}: listed after the programs that are.")]
    return [Flag(kind="part_not_labeled", message=f"{said}; the program's other products are.")]


def is_not_labeled(r: ProgramResult) -> bool:
    return any(f.kind == "not_labeled" for f in r.flags)


def _left_out(p: Program, parts: Sequence[PartCost]) -> LeftOut:
    """A program priced from its parts with a part that has no price: set to null by the request
    (`price_null`, whatever its other parts), else without a default price (`no_default_cost`). The
    message names both groups: "The prices of A and B were cleared; C has no default price: ..." """
    cleared = list(dict.fromkeys(x.product for x in parts if x.price is None and x.price_source == "user"))
    missing = list(dict.fromkeys(x.product for x in parts if x.price is None and x.price_source == "default"))
    names = {x.product: x.name for x in parts}
    clauses = []
    if cleared:
        clauses.append(
            f"The price of {_list_names([names[x] for x in cleared])} was cleared"
            if len(cleared) == 1
            else f"The prices of {_list_names([names[x] for x in cleared])} were cleared"
        )
    if missing:
        clauses.append(
            f"{_list_names([names[x] for x in missing])} "
            f"{'has no default price' if len(missing) == 1 else 'have no default prices'}"
        )
    n = len(cleared) + len(missing)
    message = (
        "; ".join(clauses)
        + f": give {'its price' if n == 1 else 'their prices'} in product_prices (or the program's cost in costs) "
        "to include it."
    )
    return LeftOut(
        p.id,
        p.name,
        "price_null" if cleared else "no_default_cost",
        message[0].upper() + message[1:],
        cleared + missing,
        cleared,
        missing,
    )


def _list_names(names: Sequence[str]) -> str:
    """ "A", "A and B", "A, B and C"."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


MAX_SWEEP_VALUES = 51


@dataclass(frozen=True)
class Sweep:
    """`calculate` repeated with one input set to each of `values`: how the results change with it."""

    vary: str
    values: list[float]
    calculations: list[Calculation]  # one per value, in the order of `values`
    pay_groups: list[PayGroup] | None = None  # the groups asked for; None: no filter


def sweep_values(spec: NumberInput, count: int = 21) -> list[float]:
    """About `count` values across an input's range: its ends and the round numbers between them (a
    1, 2, 2.5 or 5 × 10^k step on the input's own step); its presets when they are the
    only values allowed."""
    if spec.presets and choice_only(spec):
        return sorted(spec.presets.values())
    raw = (spec.max - spec.min) / max(count - 1, 1)
    power = 10 ** math.floor(math.log10(raw))
    candidates = [m * power for m in (1, 2, 2.5, 5, 10, 20)]
    on_grid = [c for c in candidates if c >= raw * (1 - 1e-9) and _multiple(c, spec.step)]
    step = max(on_grid[0] if on_grid else spec.step, spec.step)
    inner = [k * step for k in range(math.floor(spec.min / step) + 1, math.ceil(spec.max / step))]
    values = [spec.min, *(v for v in inner if spec.min < v < spec.max), spec.max]
    return [round(float(v), 10) for v in values]


def _multiple(x: float, step: float) -> bool:
    return math.isclose(x / step, round(x / step), abs_tol=1e-9)


def sweep(
    crop: str,
    vary: str,
    values: Sequence[float] | None = None,
    inputs: Mapping[str, float | None] | None = None,
    costs: Mapping[int, float | None] | None = None,
    programs: Sequence[int] | None = None,
    level: float = DEFAULT_LEVEL,
    pressure_class: str | None = None,
    disease: str | None = None,
    product_prices: Mapping[str, float | None] | None = None,
    default_price_change: float = 0.0,
    pay_groups: Sequence[str] | None = None,
) -> Sweep:
    """Calculate across values of one input, every other input held as given (or its default).

    values: sorted ascending, duplicates dropped; default `sweep_values` over the input's range. inputs[vary],
    if given, is replaced by each value; so is a pressure class when the severity input is varied (the
    classes are named points on its continuous range).
    pay_groups: only the programs in one of these groups at one or more of the values, each with all its values
      (a program's group changes along the sweep); the counts at each value still cover every program considered.
    """
    wanted = asked_groups(pay_groups)
    if crop not in CROPS:
        raise InputError({"crop": f"unknown crop; expected one of {', '.join(CROPS)}"})
    params = load_params(crop)
    if vary not in params.inputs:
        raise InputError({"vary": f"unknown input; expected {', '.join(params.inputs)}"})
    spec = params.inputs[vary]
    chosen = sorted(set(values)) if values is not None else sweep_values(spec)
    problems: dict[str, str] = {}
    if not 1 <= len(chosen) <= MAX_SWEEP_VALUES:
        problems["values"] = f"give 1 to {MAX_SWEEP_VALUES} values"
    for i, v in enumerate(chosen):
        if problem := check_input(vary, v, spec):
            problems[f"values.{i}"] = problem
    if problems:
        raise InputError(problems)
    base = dict(inputs or {})
    klass = None if vary == params.severity_input else pressure_class
    calcs = [
        calculate(
            crop,
            {**base, vary: v},
            costs,
            programs,
            level,
            klass,
            by_class=False,
            disease=disease,
            product_prices=product_prices,
            default_price_change=default_price_change,
        )
        for v in chosen
    ]
    if wanted is not None:
        kept = {r.program_id for c in calcs for r in c.results if _in_groups(r, wanted)}
        calcs = [replace(c, results=[r for r in c.results if r.program_id in kept]) for c in calcs]
    return Sweep(vary=vary, values=chosen, calculations=calcs, pay_groups=wanted)
