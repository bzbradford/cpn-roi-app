"""Which products are labeled for which disease: the published tables (`params/labels/<crop>.json`), for a crop
with a disease choice (corn, D27).

The pipeline writes them (`pipeline/labels.py`, from the Crop Protection Network's efficacy table). They change no
number: with a disease named, a program none of whose products is labeled for it is flagged and listed after
the others (D45, `service.calculate`). A disease the table doesn't cover, or a product it doesn't list, is unknown, never
"labeled".
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from .params import PARAMS_DIR, Program, Strict

LABELS_DIR = PARAMS_DIR / "labels"
LabelStatus = Literal["labeled", "not_labeled"]


class LabelSource(Strict):
    title: str
    publication: str = Field(description="The publication's number: 'CPN-2011-W'.")
    revised: str = Field(description="The table's date, as printed: '02/2026'.")
    url: str
    sha256: str = Field(description="sha256 of the file read.")
    read: str = Field(description="The date it was read.")


class ProductLabel(Strict):
    product: str = Field(description="The product's id in the product catalog.")
    listed_as: str = Field(description="The product as the table names it.")
    diseases: dict[str, LabelStatus] = Field(
        description="Label status by the crop's disease ids; a disease the table doesn't cover is left out."
    )
    two_ee: list[str] = Field(
        default_factory=list,
        description="Diseases the table marks as covered by a 2(ee) label, which not every state has.",
    )
    harvest_restriction: str = Field(description="As the table gives it, for field corn harvested for grain.")

    @model_validator(mode="after")
    def _two_ee_is_labeled(self) -> ProductLabel:
        if any(self.diseases.get(d) != "labeled" for d in self.two_ee):
            raise ValueError(f"{self.product}: a 2(ee) disease must be labeled")
        return self


class CropLabels(Strict):
    crop: str
    version: str
    source: LabelSource
    note: str
    not_covered: list[str] = Field(description="The crop's diseases the table has no column for.")
    products: list[ProductLabel]

    @model_validator(mode="after")
    def _unique(self) -> CropLabels:
        ids = [p.product for p in self.products]
        if len(ids) != len(set(ids)):
            raise ValueError("a product listed twice")
        return self

    @property
    def cited(self) -> str:
        return f"{self.source.publication}, {self.source.revised}"

    def of(self, product: str) -> ProductLabel | None:
        return next((p for p in self.products if p.product == product), None)

    def not_labeled(self, program: Program, disease: str) -> list[str]:
        """The program's products (ids) the table lists as not labeled for the disease."""
        return [
            x.product
            for x in program.parts
            if (p := self.of(x.product)) is not None and p.diseases.get(disease) == "not_labeled"
        ]


@cache
def load_labels(crop: str, labels_dir: Path = LABELS_DIR) -> CropLabels | None:
    """The crop's label table; None for a crop without one."""
    path = labels_dir / f"{crop}.json"
    if not path.exists():
        return None
    out = CropLabels.model_validate_json(path.read_text())
    if out.crop != crop:
        raise ValueError(f"{path.name} declares crop {out.crop!r}")
    return out


def problems(labels: CropLabels, diseases: Iterable[str], products: Iterable[str]) -> list[str]:
    """The table against the crop: every product it uses listed, every disease covered or named as not covered."""
    want, known = set(products), {p.product for p in labels.products}
    ids = set(diseases)
    covered = ids - set(labels.not_covered)
    out = [f"no label row for {p}" for p in sorted(want - known)]
    out += [f"a label row for {p}, which the crop doesn't use" for p in sorted(known - want)]
    out += [
        f"not_covered names {d}, not a disease of the crop" for d in sorted(set(labels.not_covered) - ids)
    ]
    for p in labels.products:
        if set(p.diseases) != covered:
            out.append(f"{p.product}: diseases {sorted(p.diseases)}, expected {sorted(covered)}")
    return out
