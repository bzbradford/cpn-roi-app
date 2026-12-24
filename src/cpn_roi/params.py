"""Parameter files: the published, versioned model parameters for each crop (`params/<crop>.json`).

The pipeline writes them (`pipeline/publish.py`); the API reads them. Each file carries its provenance, so
every number the API returns can be traced to a source and version.

Every crop has one form: a program's proportional yield benefit is x · coefficients, where x is the
form's terms evaluated at the inputs (`Term`: a constant, an input's value or an indicator of it, or a
smooth transform of it, the change the program's disease control makes to it, scaled, possibly levelling
off), and its coefficients have a full covariance. A new field's
benefit varies around that by the crop's `field_sd`, a function of the non-treated severity (`FieldSd`), and,
where a term has a `field_variance` (random slopes over sites and years, D30, D46), by its coefficient's departure from the
program's, which adds field_variance · x² at the term's value x.
Each program's disease control θ carries its SE and the gradient of the coefficients with respect to it,
so intervals include θ's uncertainty (D21). The core (`cpn_roi.roi`) evaluates any form the same way, so a
new crop or term is a parameter-file change, not code.
"""

from __future__ import annotations

import math
import os
from functools import cache
from itertools import pairwise
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# The repo's params/ in development; CPN_ROI_PARAMS_DIR where the package is installed (the API image)
PARAMS_DIR = Path(os.environ.get("CPN_ROI_PARAMS_DIR") or Path(__file__).resolve().parents[2] / "params")
CROPS = ("corn", "soybean", "soybean-foliar", "alfalfa")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# Provenance ------------------------------------------------------------------------------------------


class DataSource(Strict):
    """The trial-data export behind a fit, by checksum."""

    system: str = Field(description="The trial-data export's crop system.")
    exported: str = Field(description="The export's date.")
    tables: dict[str, str] = Field(description="sha256 of each exported table.")
    ingest_sha256: str = Field(description="sha256 of the pipeline's per-trial table built from the export.")
    rows: int = Field(description="Rows in the per-trial table (before the fit's exclusions).")
    trials: int = Field(description="Trials in the per-trial table.")


class Check(Strict):
    name: str
    result: Literal["passed", "flagged", "failed", "info"]
    detail: str


class FitProvenance(Strict):
    """How the published coefficients and field SD were estimated."""

    model: str = Field(description="The published model, by name.")
    model_version: str
    reml_model: str = Field(description="The REML fit published beside it as the check.")
    weights: str = Field(description="The sampling variances behind the meta-analytic model.")
    fitted: str = Field(description="Date of the fit (fit.json).")
    published: str = Field(description="Date of the publish step.")
    pipeline_commit: str = Field(description="The pipeline's git commit; '-dirty' when it had changes.")
    seed: int | None = Field(None, description="The sampler's seed (reproducible publishing).")
    sampler: dict[str, float | int | str] = Field(default_factory=dict)
    priors: dict[str, float | str | list[str] | dict[str, float]] = Field(
        default_factory=dict,
        description="The Bayesian model's priors (pipeline.fit.bayes): the scale of each, and how the "
        "variance priors were chosen.",
    )
    checks: list[Check] = Field(default_factory=list, description="The checks the publish step ran.")


class Provenance(Strict):
    source: str = Field(description="Where these parameters came from (repository, file, commit or survey).")
    data_years: str | None = Field(None, description="Trial years behind the model, when known.")
    citation: str | None = None
    doi: str | None = None
    references: list[str] = Field(
        default_factory=list,
        description="The published work the model's framework follows (efficacy as a share of the disease "
        "removed, the benefit from the disease prevented, the expected return, break-even and its chance).",
    )
    notes: list[str] = Field(default_factory=list, description="Caveats, with audit IDs (L#, DI#).")
    caution: str | None = Field(
        None,
        description="A caution on the crop's evidence as a whole, in words for a grower, for every client to "
        "show beside a result (e.g. nearly all the trials are from one site); null when there is none.",
    )
    data: DataSource | None = None
    trials: int | None = Field(
        None, ge=0, description="Trials in the published model's fit (every program in it, published or not)."
    )
    rows: int | None = Field(
        None, ge=0, description="Treated-vs-check comparisons in the published model's fit."
    )
    fit: FitProvenance | None = None


# Inputs ----------------------------------------------------------------------------------------------


class NumberInput(Strict):
    label: str
    unit: str
    default: float
    min: float
    max: float
    step: float
    description: str
    presets: dict[str, float] = Field(default_factory=dict, description="Named values offered in the UI.")

    @model_validator(mode="after")
    def _in_range(self) -> NumberInput:
        if not self.min <= self.default <= self.max:
            raise ValueError(f"default {self.default} outside [{self.min}, {self.max}]")
        for name, v in self.presets.items():
            if not self.min <= v <= self.max:
                raise ValueError(f"preset {name}={v} outside [{self.min}, {self.max}]")
        return self


class PressureClass(Strict):
    """A named disease-pressure class: a grower picks it instead of a severity (D16, Q6)."""

    id: str
    name: str = Field(description="The class's short name: 'Low'.")
    range: str = Field(description="Its range on the severity scale: 'under 1%', '1–5%', '20 DIX or more'.")
    label: str = Field(description="Name and range: 'Low (1–5%)'.")
    lower: float = Field(description="Lowest non-treated severity in the class (included).")
    upper: float | None = Field(description="Upper bound (excluded); null for the last class.")
    representative_severity: float = Field(
        description="The severity the inputs echo for the class and the chart marks it at: its trials' "
        "median non-treated severity, rounded to the input's step (the results average over `severities`, D21)."
    )
    trials: int = Field(
        ge=0,
        description="How many of the crop's `class_unit` the class has (trials; alfalfa: "
        "harvests, a trial's cuts under each cutting interval).",
    )
    from_trials: int | None = Field(
        None, ge=0, description="The trials those harvests come from; null where the unit is the trial."
    )
    thin: bool = Field(description="Fewer trials than the crop's threshold: few data behind the class.")
    description: str
    severities: list[float] = Field(
        default_factory=list,
        description="The non-treated severity of each of the class's trials (each once), held at the severity "
        "input's maximum (D44): a class's results "
        "average over them (D21): the expected benefit is the mean of the predictions, the chance to break "
        "even the mean of their chances. Empty: the class is evaluated at its representative severity.",
    )


# The response form -----------------------------------------------------------------------------------


class FieldSd(Strict):
    """A new field's SD around its program's mean as a function of the non-treated severity S (D21): the
    field-to-field variation grows with disease. σ(S) = √exp(c₀ + c₁ z + c₂ z²), z = log(1 + S / k): the
    posterior mean of the field variance, E[σ²(S)], of a model whose heterogeneity is log-linear in z."""

    input: str = Field(description="The severity input S is read from.")
    k: float = Field(gt=0, description="The constant in z = log(1 + S / k), in the input's units.")
    log_variance: list[float] = Field(
        min_length=3, max_length=3, description="c₀, c₁, c₂: log of the field variance as a quadratic in z."
    )

    def at(self, value: float) -> float:
        z = math.log1p(max(value, 0.0) / self.k)
        c0, c1, c2 = self.log_variance
        return math.exp(0.5 * (c0 + c1 * z + c2 * z * z))


class Control(Strict):
    """A program's disease-control factor: (1 − θ) for a reduction, (θ − 1) for an increase (RFQ)."""

    theta: str = Field(description="Key into each program's `theta`.")
    sign: Literal["reduction", "increase"]


class Transform(Strict):
    """A smooth, concave transform g of an input's value v (v ≥ 0), with a constant k fixed in the fit:
    `exp`: 1 − exp(−v / k) (rises from 0, levels off at 1); `hyperbolic`: v / (v + k) (the same, more
    slowly); `log`: k · log(1 + v / k) (v for small v, then grows ever more slowly). Each is 0 at 0 with a
    finite slope there (no jump at trace disease) and is smooth (no hinge or cap)."""

    kind: Literal["exp", "hyperbolic", "log"]
    k: float = Field(gt=0, description="The transform's constant, in the input's units.")


class Term(Strict):
    """One term of the form, from the input's value v (or 1 when it equals `equals`, or 1 without an
    input): with a `transform` g, g(v), else v; with a `control` (the program's θ), the change the program
    makes, g(v) − g(θ · v) for a reduction (the disease averted: (1 − θ) · v without a transform) or
    g(θ · v) − g(v) for an increase (RFQ); times `scale`; and with `saturation` s, s · tanh(term / s),
    which is the term for small values and levels off at s. Every term is smooth in the inputs."""

    name: str
    description: str
    input: str | None = None
    equals: float | None = Field(None, description="With `input`: an indicator of input == equals.")
    transform: Transform | None = Field(
        None, description="With `input`: a smooth concave transform of its value (`Transform`)."
    )
    scale: float = 1.0
    control: Control | None = None
    saturation: float | None = Field(
        None, gt=0, description="The term levels off: s · tanh(v / s) of its value v (s fixed in the fit)."
    )
    field_variance: float | None = Field(
        default=None,
        ge=0,
        description="Variance of a new field's coefficient on this term around its program's (random slopes "
        "over sites and years, summed; D30, D46): adds field_variance · x² to the field variance at the inputs. Null: none.",
    )

    @model_validator(mode="after")
    def _equals_needs_input(self) -> Term:
        if self.equals is not None and self.input is None:
            raise ValueError(f"term {self.name}: `equals` needs an `input`")
        if self.transform is not None and (self.input is None or self.equals is not None):
            raise ValueError(f"term {self.name}: `transform` needs an `input` value (not an indicator)")
        return self


class Form(Strict):
    name: str
    expression: str = Field(description="The form in words.")
    terms: list[Term]
    fixed_at_zero: list[str] = Field(
        default_factory=list, description="Terms whose coefficient is exactly 0 with no variance."
    )
    chosen_by: str = Field("", description="How the form was chosen.")
    scale: Literal["proportion", "log"] = Field(
        "proportion",
        description=(
            "The response scale x · β is on: `proportion`, the proportional benefit Y_t / Y_c − 1; `log`, the "
            "log response ratio ln(Y_t / Y_c), whose expected benefit is the lognormal mean (D35)."
        ),
    )

    @property
    def names(self) -> list[str]:
        return [t.name for t in self.terms]


# Programs --------------------------------------------------------------------------------------------


class ObservedRange(Strict):
    """An input's values over a program's trial rows (L12)."""

    min: float
    max: float
    p05: float | None = None
    median: float | None = None
    p95: float | None = None

    @model_validator(mode="after")
    def _ordered(self) -> ObservedRange:
        if self.min > self.max:
            raise ValueError("min above max")
        return self


class DataSummary(Strict):
    trials: int = Field(ge=0)
    rows: int = Field(ge=0, description="Treated-vs-check comparisons in the fit.")
    years: int = Field(ge=0)
    first_year: int | None = None
    last_year: int | None = None
    states: int | None = None
    thin: bool = Field(description="Fewer trials than the crop's threshold (D14: 10): an uncertain estimate.")
    class_trials: dict[str, int] = Field(
        default_factory=dict,
        description="The program's trials in each pressure class (by class id): the results in a class with "
        "few of them are flagged (D21).",
    )
    disease_trials: dict[str, int] = Field(
        default_factory=dict,
        description="The program's trials of each disease the calculator offers (by disease id, D27): with "
        "few of them its control of that disease leans on the other programs and diseases.",
    )


class Part(Strict):
    """One product of a program (D40): the product (`params/products.json`), the rate per application in
    this crop's trials (in the product's unit; 1 for a product priced per application), and its uses."""

    product: str = Field(description="The product's id in the product catalog.")
    rate: float = Field(gt=0, description="Rate per application, in the product's unit.")
    uses: int = Field(
        ge=1,
        description="Applications of the product in the program (R3 fb R5: 2). Not the sprayer passes: a "
        "seed treatment is one use and no pass.",
    )


class Program(Strict):
    id: int
    name: str
    rate: str = Field(description="The program's rates per application, as text ('8 fl oz ea.').")
    applications: int = Field(ge=0, description="Sprayer passes charged the per-application cost.")
    at_planting: bool = Field(
        False,
        description="Part or all of the program is applied at planting (in furrow or on the seed), with no "
        "sprayer pass: `applications` counts the sprayer passes only.",
    )
    parts: list[Part] = Field(
        min_length=1,
        description="The products it is made of; its product cost is priced from them (`products.program_cost`).",
    )
    theta: dict[str, float] = Field(
        description="Disease control: the measure with this program as a proportion of non-treated (by measure)."
    )
    theta_se: dict[str, float] = Field(
        default_factory=dict,
        description="θ's standard error per measure (D21): the intervals and the chance to break even carry "
        "it by the delta method. Absent: θ taken as known.",
    )
    theta_gradient: dict[str, list[float]] = Field(
        default_factory=dict,
        description="Per measure, the gradient of the coefficients with respect to this program's own θ, in "
        "the form's term order (the fit's coefficients move when the covariate (1 − θ) · S does).",
    )
    coefficients: dict[str, float]
    covariance: list[list[float]] = Field(
        description="Coefficient covariance, in the form's term order: the posterior covariance plus what the "
        "other programs' θ uncertainty adds through the shared fit (D21)."
    )
    observed_ranges: dict[str, ObservedRange] = Field(
        default_factory=dict, description="Each input's range in this program's trials (L12)."
    )
    data: DataSummary
    treatments: list[str] = Field(default_factory=list, description="The trial treatments pooled into it.")
    notes: list[str] = Field(default_factory=list)


class DiseaseOption(Strict):
    """A disease the user can name (D27): each program's θ for it is under `theta_key` in its `theta`,
    `theta_se` and `theta_gradient`; naming it puts that θ where the form's control reads `theta` (the
    crop's `disease_theta`, otherwise the θ over the trials' disease mix)."""

    id: str
    name: str
    theta_key: str


# The crop --------------------------------------------------------------------------------------------


class CropParams(Strict):
    crop: Literal["corn", "soybean", "soybean-foliar", "alfalfa"]
    name: str
    version: str
    provenance: Provenance
    form: Form
    field_sd: FieldSd | None = Field(
        description="SD of a new field's true proportional benefit around its program's mean, as a function "
        "of the non-treated severity; null when not available (the chance to break even then covers the "
        "estimate's uncertainty only).",
    )
    field_sd_basis: str = Field(description="What the field SD includes, and how it was estimated.")
    severity_input: str = Field(description="The input the pressure classes set.")
    severity_scale: str | None = Field(
        None, description="What the severity input measures, in words: '% of ear-leaf area with disease'."
    )
    pressure_classes: list[PressureClass] = Field(default_factory=list)
    default_pressure_class: str | None = None
    thin_below: int = Field(10, description="A program with fewer trials is flagged thin (D14).")
    class_thin_below: int | None = Field(
        None, description="A pressure class with fewer trials is flagged thin; null when not recorded."
    )
    class_unit: Literal["trial", "harvest"] = Field(
        "trial", description="What a pressure class counts (`trials`) and averages over."
    )
    inputs: dict[str, NumberInput]
    programs: list[Program]
    diseases: list[DiseaseOption] = Field(
        default_factory=list,
        description="Diseases the user may name (D27); empty when the crop has no disease choice.",
    )
    disease_theta: str | None = Field(
        None,
        description="The θ the form reads that a named disease replaces (its value without a disease is the "
        "program's θ over the trials' disease mix); null without diseases.",
    )
    disease_thin_below: int | None = Field(
        None,
        description="A program with fewer trials of the named disease is flagged; null without diseases.",
    )
    disease_note: str | None = Field(None, description="What naming a disease changes, in words.")

    @model_validator(mode="after")
    def _consistent(self) -> CropParams:
        problems = _problems(self)
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def pressure_class(self, class_id: str) -> PressureClass:
        return next(c for c in self.pressure_classes if c.id == class_id)


def _problems(p: CropParams) -> list[str]:
    out: list[str] = []
    names = p.form.names
    if len(set(names)) != len(names):
        out.append("form: duplicate term names")
    for t in p.form.terms:
        if t.input is not None and t.input not in p.inputs:
            out.append(f"form term {t.name}: unknown input {t.input!r}")
        elif t.transform is not None and t.input is not None and p.inputs[t.input].min < 0:
            out.append(f"form term {t.name}: a transform needs a non-negative input")
    if not set(p.form.fixed_at_zero) <= set(names):
        out.append("form: fixed_at_zero names an unknown term")
    if p.severity_input not in p.inputs:
        out.append(f"severity_input {p.severity_input!r} is not an input")
    if p.field_sd is not None and p.field_sd.input not in p.inputs:
        out.append(f"field_sd: unknown input {p.field_sd.input!r}")
    ids = [x.id for x in p.programs]
    if len(ids) != len(set(ids)):
        out.append("duplicate program ids")
    n = len(names)
    for x in p.programs:
        where = f"program {x.id} ({x.name})"
        if list(x.coefficients) != names:
            out.append(f"{where}: coefficients must be the form's terms in order {names}")
        cov = x.covariance
        if len(cov) != n or any(len(r) != n for r in cov):
            out.append(f"{where}: covariance must be {n}x{n}")
            continue
        if any(not math.isfinite(v) for r in cov for v in r) or any(
            not math.isfinite(v) for v in x.coefficients.values()
        ):
            out.append(f"{where}: non-finite coefficient or covariance")
            continue
        for i in range(n):
            for j in range(i):
                if abs(cov[i][j] - cov[j][i]) > 1e-12 * max(1.0, abs(cov[i][j])):
                    out.append(f"{where}: covariance not symmetric at ({i}, {j})")
        if not is_positive_semidefinite(cov):
            out.append(f"{where}: covariance is not positive semi-definite")
        for i, t in enumerate(names):
            if t in p.form.fixed_at_zero and (
                x.coefficients.get(t) != 0 or any(cov[i][j] != 0 for j in range(n))
            ):
                out.append(f"{where}: {t} is fixed at 0 but has a value or variance")
        for t in p.form.terms:
            if t.control is not None and t.control.theta not in x.theta:
                out.append(f"{where}: no theta {t.control.theta!r} for term {t.name}")
        if any(v <= 0 for v in x.theta.values()):
            out.append(f"{where}: theta must be positive")
        if not set(x.theta_se) <= set(x.theta) or not set(x.theta_gradient) <= set(x.theta):
            out.append(f"{where}: theta_se and theta_gradient must name measures in theta")
        if any(v < 0 or not math.isfinite(v) for v in x.theta_se.values()):
            out.append(f"{where}: theta_se must be finite and non-negative")
        if any(len(g) != n or not all(math.isfinite(v) for v in g) for g in x.theta_gradient.values()):
            out.append(f"{where}: each theta_gradient must have one finite value per term")
        if not set(x.data.class_trials) <= {c.id for c in p.pressure_classes}:
            out.append(f"{where}: class_trials names an unknown pressure class")
        uses = [part.product for part in x.parts]
        if len(set(uses)) != len(uses):
            out.append(f"{where}: a product listed twice in its parts (count it in `uses`)")
        if x.applications == 0 and not x.at_planting:
            out.append(f"{where}: no sprayer pass, so it must be applied at planting")
        if not set(x.observed_ranges) <= set(p.inputs):
            out.append(f"{where}: observed range for an unknown input")
    if p.diseases:
        if p.disease_theta is None or p.disease_thin_below is None:
            out.append("diseases need disease_theta and disease_thin_below")
        if len({d.id for d in p.diseases}) != len(p.diseases) or any(d.id == "unknown" for d in p.diseases):
            out.append("disease ids must be unique and not 'unknown'")
        for x in p.programs:
            for d in p.diseases:
                if p.disease_theta is not None and not (
                    d.theta_key in x.theta
                    and (d.theta_key in x.theta_se) == (p.disease_theta in x.theta_se)
                    and (d.theta_key in x.theta_gradient) == (p.disease_theta in x.theta_gradient)
                ):
                    out.append(f"program {x.id} ({x.name}): no consistent θ for disease {d.id}")
                if d.id not in x.data.disease_trials:
                    out.append(f"program {x.id} ({x.name}): no trial count for disease {d.id}")
    cls = p.pressure_classes
    if len({c.id for c in cls}) != len(cls):
        out.append("duplicate pressure class ids")
    if p.severity_input in p.inputs:
        spec = p.inputs[p.severity_input]
        for a, b in pairwise(cls):
            if a.upper is None or a.upper != b.lower:
                out.append(f"pressure classes {a.id} and {b.id} are not contiguous")
        for c in cls:
            if p.class_thin_below is not None and c.thin != (c.trials < p.class_thin_below):
                out.append(f"pressure class {c.id}: thin must mean under {p.class_thin_below} trials")
            if not spec.min <= c.representative_severity <= spec.max:
                out.append(f"pressure class {c.id}: representative severity outside the input's range")
            if any(s > spec.max for s in c.severities):  # D44
                out.append(f"pressure class {c.id}: averages over a severity above the input's maximum")
            if c.representative_severity < c.lower or (
                c.upper is not None and c.representative_severity > c.upper
            ):
                out.append(f"pressure class {c.id}: representative severity outside the class")
    if p.default_pressure_class is not None:
        if p.default_pressure_class not in {c.id for c in cls}:
            out.append("default_pressure_class is not a class")
        elif p.severity_input in p.inputs and (
            p.pressure_class(p.default_pressure_class).representative_severity
            != p.inputs[p.severity_input].default
        ):
            out.append("the severity input's default must be the default class's representative severity")
    return out


def parse_params(data: dict) -> CropParams:
    return CropParams.model_validate(data)


@cache
def load_params(crop: str, params_dir: Path = PARAMS_DIR) -> CropParams:
    if crop not in CROPS:
        raise KeyError(f"unknown crop {crop!r}; expected one of {CROPS}")
    params = CropParams.model_validate_json((params_dir / f"{crop}.json").read_text())
    if params.crop != crop:
        raise ValueError(f"{crop}.json declares crop {params.crop!r}")
    return params


def is_positive_semidefinite(m: list[list[float]], tol: float = 1e-12) -> bool:
    """Cholesky with a tolerance: True when every pivot is ≥ −tol (scaled to the diagonal)."""
    n = len(m)
    scale = max(abs(m[i][i]) for i in range(n)) or 1.0
    low = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = m[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            if i == j:
                if s < -tol * scale:
                    return False
                low[i][i] = max(s, 0.0) ** 0.5
            else:
                low[i][j] = s / low[j][j] if low[j][j] > 0 else 0.0
    return True
