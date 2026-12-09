"""The calculator as a service: crop specs in, ranked program results out.

The REST API and the MCP tools both call `calculate`, so every client gets the same numbers, the same
validation and the same provenance. Inputs use the parameter files' names and units (severity and
defoliation in percent); the conversion to the model's scales happens here, once.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from .params import CROPS, AlfalfaCrop, NumberInput, SeverityCrop, load_params
from .roi import Economics, ProbabilityBasis, alfalfa_benefit, economics, severity_benefit

DEFAULT_LEVEL = 0.95


class InputError(ValueError):
    """A request the calculator can't answer; `problems` maps each field to what's wrong with it."""

    def __init__(self, problems: dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in problems.items()))
        self.problems = problems


@dataclass(frozen=True)
class ProgramResult:
    program_id: int
    program: str
    rate: str
    applications: int
    product_cost: float
    cost_source: str  # "default" or "user"
    application_cost: float  # for all applications
    total_cost: float
    economics: Economics


@dataclass(frozen=True)
class Calculation:
    crop: str
    parameters_version: str
    inputs: dict[str, float]
    defaults_applied: list[str]
    level: float
    probability_basis: ProbabilityBasis
    results: list[ProgramResult]  # highest expected net benefit first
    left_out: list[int] = field(default_factory=list)  # programs whose product cost was set to null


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


def calculate(
    crop: str,
    inputs: Mapping[str, float | None] | None = None,
    costs: Mapping[int, float | None] | None = None,
    programs: Sequence[int] | None = None,
    level: float = DEFAULT_LEVEL,
) -> Calculation:
    """Rank a crop's programs by expected net benefit.

    inputs: by parameter-file name; missing or None takes the default (listed in `defaults_applied`).
    costs: product cost overrides by program id; None leaves that program out.
    programs: only these program ids (default: all).
    """
    if crop not in CROPS:
        raise InputError({"crop": f"unknown crop; expected one of {', '.join(CROPS)}"})
    params = load_params(crop)
    inputs = dict(inputs or {})
    costs = dict(costs or {})
    problems: dict[str, str] = {}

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

    if not 0.5 <= level < 1:
        problems["level"] = "must be at least 0.5 and less than 1"

    by_id = {p.id: p for p in params.programs}
    for pid in sorted(set(costs) - set(by_id)):
        problems[f"costs.{pid}"] = "unknown program id"
    for pid, cost in costs.items():
        if cost is not None and cost < 0:
            problems[f"costs.{pid}"] = "must not be negative"
    selected = list(dict.fromkeys(programs)) if programs is not None else list(by_id)
    for pid in selected:
        if pid not in by_id:
            problems[f"programs.{pid}"] = "unknown program id"
    if problems:
        raise InputError(problems)

    if isinstance(params, SeverityCrop):
        severity = values["severity"] / 100  # percent in the inputs, a proportion in the model
        benefits = {p.id: severity_benefit(p, severity, params.residual_sd) for p in params.programs}
    else:
        benefits = {
            p.id: alfalfa_benefit(
                p,
                rfq=values["rfq"],
                defoliation=values["defoliation"],
                duration_40=values["cutting_interval"] == 40,
            )
            for p in params.programs
        }

    appl = values["application_cost"]
    results: list[ProgramResult] = []
    left_out: list[int] = []
    for pid in selected:
        p = by_id[pid]
        user = pid in costs
        product = costs[pid] if user else p.default_cost
        if product is None:
            left_out.append(pid)
            continue
        total = product + appl * p.applications
        e = economics(
            benefits[pid], crop_yield=values["yield"], price=values["price"], total_cost=total, level=level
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
            )
        )

    results.sort(key=lambda r: r.economics.net_benefit, reverse=True)
    return Calculation(
        crop=crop,
        parameters_version=params.version,
        inputs=values,
        defaults_applied=defaults,
        level=level,
        probability_basis=_basis(params),
        results=results,
        left_out=left_out,
    )


def _basis(params: SeverityCrop | AlfalfaCrop) -> ProbabilityBasis:
    if isinstance(params, AlfalfaCrop):
        return "field"
    return "mean_response" if params.residual_sd is None else "field"


MAX_SWEEP_VALUES = 51


@dataclass(frozen=True)
class Sweep:
    """`calculate` repeated with one input set to each of `values`: how the results change with it."""

    vary: str
    values: list[float]
    calculations: list[Calculation]  # one per value, in the order of `values`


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
) -> Sweep:
    """Calculate across values of one input, every other input held as given (or its default).

    values: sorted ascending, duplicates dropped; default `sweep_values` over the input's range. inputs[vary],
    if given, is replaced by each value.
    """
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
    calcs = [calculate(crop, {**base, vary: v}, costs, programs, level) for v in chosen]
    return Sweep(vary=vary, values=chosen, calculations=calcs)
