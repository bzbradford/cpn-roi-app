"""Fungicide efficacy by disease: the published files (`params/efficacy/<crop>.json`) and the one query on them.

The pipeline writes them (`pipeline/publish_efficacy.py`, from `pipeline/fit/efficacy.py`, D26); the API and
MCP serve them through `query`. Each estimate is a program's percent control of one disease in a typical
trial (the median over trials), 100 · (1 − θ), θ the disease left on treated plots as a share of the
non-treated check's, with its 95% interval and a 95% prediction interval for one new trial. No calculation happens here: the numbers are the
fit's, so every client gets the same ones.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

from pydantic import Field, model_validator

from .params import PARAMS_DIR, Strict

EFFICACY_DIR = PARAMS_DIR / "efficacy"


class EfficacyDisease(Strict):
    id: str = Field(description="Stable id, used to filter (e.g. 'tar-spot').")
    name: str
    trials: int = Field(ge=0, description="Trials in the fit with this disease on the non-treated check.")
    rows: int = Field(ge=0, description="Treated-vs-check comparisons in the fit.")
    programs: int = Field(ge=0, description="Programs with at least one trial of this disease.")
    control: float = Field(
        description="Percent control in a typical trial (the median over trials) for a typical program (the "
        "disease's β on the log scale)."
    )
    control_ci: tuple[float, float] = Field(description="Its 95% interval.")


class NotFitted(Strict):
    name: str
    trials: int = Field(ge=0, description="Trials with enough of it on the non-treated check.")


class EfficacyEstimate(Strict):
    disease: str = Field(description="The disease's id.")
    trials: int = Field(ge=0)
    rows: int = Field(ge=0)
    control: float = Field(
        description="Percent control in a typical trial (the median over trials), 100 · (1 − θ): negative when "
        "treated plots had more. The mean over trials is lower, the spread between trials being wide."
    )
    control_ci: tuple[float, float] = Field(
        description="95% interval of the typical trial's percent control."
    )
    control_pi: tuple[float, float] = Field(
        description="95% prediction interval: the percent control to expect in one new trial."
    )
    theta: float = Field(gt=0, description="Disease left on treated plots as a share of the check's.")
    theta_log_se: float = Field(ge=0, description="SE of log θ (the interval's scale).")
    thin: bool = Field(description="Fewer trials than `thin_below`.")
    first_year: int
    last_year: int
    states: int = Field(ge=0)
    median_check_severity: float = Field(description="Median non-treated severity (%) in its trials.")
    timings: dict[str, int] = Field(description="Treatments by application timing group.")


class EfficacyProgram(Strict):
    name: str = Field(description="The program, as the ROI calculator names it.")
    roi_program_id: int | None = Field(
        description="The program's id in the crop's ROI parameters, or null when it is not there."
    )
    estimates: list[EfficacyEstimate]


class EfficacyFitInfo(Strict):
    model: str
    model_version: str
    covariance: str = Field(description="Between-disease covariance of the program effects.")
    new_trial_sd: float = Field(ge=0, description="SD of log θ between trials, around a program's typical θ.")
    fitted: str
    published: str
    pipeline_commit: str
    rules: dict[str, float | int | str | list[str]]
    sensitivity: list[dict[str, float | int | str]] = Field(default_factory=list)


class EfficacyProvenance(Strict):
    source: str
    data_years: str
    measure: str = Field(description="What θ and percent control are, in words.")
    notes: list[str] = Field(default_factory=list)
    caution: str | None = None
    export: dict[str, str | dict[str, str]] = Field(description="The trial-data export, by checksum.")
    trials: int = Field(ge=0)
    rows: int = Field(ge=0)
    fit: EfficacyFitInfo


class EfficacyParams(Strict):
    crop: str
    name: str
    version: str
    level: float = Field(description="Level of every interval.")
    report_min: int = Field(description="Programs with fewer trials of a disease have no estimate for it.")
    thin_below: int
    provenance: EfficacyProvenance
    diseases: list[EfficacyDisease]
    not_fitted: list[NotFitted]
    programs: list[EfficacyProgram]

    @model_validator(mode="after")
    def _consistent(self) -> EfficacyParams:
        ids = [d.id for d in self.diseases]
        problems = []
        if len(set(ids)) != len(ids):
            problems.append("duplicate disease ids")
        names = [p.name for p in self.programs]
        if len(set(names)) != len(names):
            problems.append("duplicate program names")
        for p in self.programs:
            for e in p.estimates:
                if e.disease not in ids:
                    problems.append(f"{p.name}: unknown disease {e.disease!r}")
                if e.trials < self.report_min:
                    problems.append(f"{p.name}, {e.disease}: under report_min trials")
                if e.thin != (e.trials < self.thin_below):
                    problems.append(f"{p.name}, {e.disease}: thin must mean under {self.thin_below} trials")
                for lo, hi in (e.control_ci, e.control_pi):
                    if not lo <= e.control <= hi:
                        problems.append(f"{p.name}, {e.disease}: interval does not hold the estimate")
        if problems:
            raise ValueError("; ".join(problems))
        return self


class QueryError(ValueError):
    """An unknown disease or program: `field` and the allowed values."""

    def __init__(self, field: str, value: str, allowed: list[str]):
        self.field, self.value, self.allowed = field, value, allowed
        super().__init__(f"unknown {field} {value!r}; expected one of: {', '.join(allowed)}")


def efficacy_crops(efficacy_dir: Path = EFFICACY_DIR) -> tuple[str, ...]:
    return tuple(sorted(p.stem for p in efficacy_dir.glob("*.json"))) if efficacy_dir.is_dir() else ()


@cache
def load_efficacy(crop: str, efficacy_dir: Path = EFFICACY_DIR) -> EfficacyParams:
    path = efficacy_dir / f"{crop}.json"
    if not path.is_file():
        raise KeyError(
            f"no efficacy for {crop!r}; available: {', '.join(efficacy_crops(efficacy_dir)) or 'none'}"
        )
    e = EfficacyParams.model_validate_json(path.read_text())
    if e.crop != crop:
        raise ValueError(f"{path.name} declares crop {e.crop!r}")
    return e


def query(e: EfficacyParams, disease: str | None = None, program: str | None = None) -> EfficacyParams:
    """The file narrowed to one disease (by id or name) and/or one program (by name or ROI id); programs left
    without an estimate are dropped."""
    out = e
    if disease is not None:
        hit = next((d for d in e.diseases if disease.lower() in (d.id, d.name.lower())), None)
        if hit is None:
            raise QueryError("disease", disease, [d.id for d in e.diseases])
        progs = [
            p.model_copy(update={"estimates": [x for x in p.estimates if x.disease == hit.id]})
            for p in e.programs
        ]
        out = out.model_copy(update={"diseases": [hit], "programs": [p for p in progs if p.estimates]})
    if program is not None:
        key = program.strip().lower()
        hit_p = next(
            (p for p in out.programs if key == p.name.lower() or key == str(p.roi_program_id)), None
        ) or next((p for p in e.programs if key == p.name.lower() or key == str(p.roi_program_id)), None)
        if hit_p is None:
            raise QueryError("program", program, [p.name for p in e.programs])
        out = out.model_copy(update={"programs": [p for p in out.programs if p.name == hit_p.name]})
    return out
