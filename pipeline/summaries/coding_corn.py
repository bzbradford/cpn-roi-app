"""Corn's program components for the trial summaries (`components.Coding`; docs/plans/
20261216-program-components.md).

**Growth-stage classes.** Corn's foliar sprays cluster around tasseling and silking, recorded three ways: VT,
VT/R1 (a protocol's label for the window, not a stage between them) and R1. Which of the three a trial wrote
follows its protocol and year more than its timing (VT/R1 in the uniform trials and 2025, VT in the 2021–24
Xyway and contributed trials), and agronomically they are one window, a few days apart; so they are one class,
"at VT–R1", the reference (by far the most common). The other classes:

- at planting: Xyway LFR or 3D (and Headline in four 2020 trials) in-furrow or beside the row;
- early vegetative (V5–V8): in this data V5 or V6, alone (2019–20 Delaro, Topguard EQ) or before a VT–R1 spray,
  and the 2025 additives (Impact SIX, Monty's Liquid Carbon) at V5;
- late vegetative (V9 to V15): V10 to V15, mostly V12 in the 2021–22 Xyway trials;
- R2; R3 or later (R3 and a few R4: the late sprays of the 2019–20 uniform trials);
- timing not recorded ('?').

**Methods.** At planting the product goes in the furrow (most) or beside the row (2x2, two 2x0 trials). The
placement is the one method that changes what reaches the plant, so "beside the row" (2x2 or 2x0) is a
component, in-furrow the baseline it is compared with (the at-planting class carries in-furrow's effect).
"foliar" is the default and not a component.

**Names, applications.** Every corn product is in the product list (generics by their ingredients), so there
are no names to map; 'VJR90', an experimental code, has no ingredients and counts as an unidentified fungicide.
Every application of a program counts.
"""

from __future__ import annotations

import re

from pipeline.summaries.components import Coding

PLANTING = "at planting"
EARLY_V = "at V5–V8"
LATE_V = "at V9–V15"
VT_R1 = "at VT–R1"
R2 = "at R2"
R3_LATER = "at R3 or later"
NOT_RECORDED = "timing not recorded"
BESIDE_ROW = "placed beside the row at planting (2x2, 2x0)"


def corn_stage(stage: str) -> str:
    """A corn timing (brackets already stripped) → its class."""
    s = stage.strip()
    if s.startswith("planting"):
        return PLANTING
    if s in ("VT", "VT/R1", "R1"):
        return VT_R1
    m = re.fullmatch(r"V(\d+)", s)
    if m:
        return EARLY_V if int(m.group(1)) <= 8 else LATE_V
    if s == "R2":
        return R2
    m = re.fullmatch(r"R(\d)", s)
    if m and int(m.group(1)) >= 3:
        return R3_LATER
    return NOT_RECORDED


CODING = Coding(
    corn_stage,
    {"2x2": BESIDE_ROW, "2x0": BESIDE_ROW},
    (PLANTING, EARLY_V, LATE_V, VT_R1, R2, R3_LATER, NOT_RECORDED),
)
