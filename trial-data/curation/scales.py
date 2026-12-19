"""Severity rating scales: which scale a trial's foliar severities are on, and their conversion to % (DI51).

The foliar sheets head a severity "Severity" or "(%)" and seldom state a scale (DI44, F6). Most trials rate
% leaf area; some rate on a 0–9 scale. The export holds % only: a score is converted where the adapter reads
it (the raw file keeps the score; the trial's Severity scale names the scale, its Provenance the table). The
rule, per trial (one scale for all its diseases: one team rates them all; 'total foliar' takes no part), in
order:

1. **Ninths:** every value a multiple of 100/9 with some not whole: a 0–9 score the source turned into %
   linearly (× 100/9). The score is recovered (× 9/100) and converted on the state's scale.
2. **Clearly %:** any severity above 12, or with a fraction other than .5 (0.1, 0.05, 2.55), or every value
   on the 5% grid reaching 10 (5, 10): no scale gives those. % as recorded.
3. **The state's scale** (`STATE_SCALES`, per system): Mississippi on its 0–9 table (the coordinator,
   2026-12-16); North Carolina on the same in every site-year but 2025 Lewiston-Woodville, which step 2
   catches (the maintainer, from the sheets); Louisiana's and Arkansas's soybean trials on a 0–9 scale with
   half scores (the maintainer, from the sheets: assumed, read on Mississippi's table, the only 0–9 table
   we have). A whole number above 9 there is on no 0–9 scale: the scale is unknown.
4. **The sheets' own unit:** corn's sheets head the severities "(%)" (`STATED_PERCENT`): %.
5. **Otherwise unknown** where a trial has a severity above 0 (soybean: small whole or half numbers, as
   likely a score as %); % where every severity is 0 (no scale changes a 0).

Trials whose scale is unknown (`Decision.known` false) are converted as % in the clean workbook, named
'unknown' in its Severity scale, and withheld from the export (`curation.export`; the advice the maintainer
had, 2026-12-16: drop a trial whose rating scheme isn't known), so they can be brought back. `UNKNOWN_TRIALS`
names the trials whose values pass a rule but are known to be doubtful.

Tried and set aside (DI51): Horsfall–Barratt (1–12) for Mississippi, Louisiana, Arkansas and a pattern of
consecutive whole numbers; a site's other years in % over its state's scale.

A score converts to its value in the scale's table; a half score takes the mean of its two neighbours.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Scale:
    id: str
    name: str
    table: tuple[float, ...] = ()  # % per score from 0; empty for %

    def percent(self, score: float) -> float:
        if not self.table:
            return score
        lo, hi = math.floor(score), math.ceil(score)
        if lo < 0 or hi >= len(self.table):
            raise ValueError(f"{score} is not on the {self.name} scale")
        return (self.table[lo] + self.table[hi]) / 2

    def describe(self) -> str:
        if not self.table:
            return self.name
        pairs = ", ".join(f"{k} → {v:g}%" for k, v in enumerate(self.table))
        return f"{self.name} ({pairs})"


PERCENT = Scale("percent", "% leaf area")
# Mississippi's 0–9 table, as on the station's corn sheets (corn-foliar raw 2019 and 2020 uniform-trial plot
# workbooks, sheet 'Mississippi', beside the plots: '0-9 scale' → '% conversion').
MS_0_9 = Scale("ms_0_9", "Mississippi 0–9", (0.0, 2.5, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0))
LINEAR_0_9 = Scale("linear_0_9", "0–9 × 100/9", tuple(100 * k / 9 for k in range(10)))
STATE_SCALES: dict[str, dict[str, Scale]] = {
    "soybean-foliar": {"MS": MS_0_9, "NC": MS_0_9, "LA": MS_0_9, "AR": MS_0_9},
    "corn-foliar": {"MS": MS_0_9, "NC": MS_0_9},
}
STATED_PERCENT = {"corn-foliar": "the sheets head the severities '(%)'"}
# (system, year, state, location) → why the scale is in doubt though the values pass a rule.
UNKNOWN_TRIALS: dict[tuple[str, int, str, str], str] = {
    ("soybean-foliar", 2023, "MO", "Columbia"): "brown spot only 25, 50 or 75: % of canopy height? (DI44)",
}
# (system, year, state, location) → (scale, why): the trial's own workbook states the scale (DI54). Decides
# before the rules (and over UNKNOWN_TRIALS); the location as the clean trial names it. A disease on a scale
# of its own beside %-rated ones is converted by the adapter's corrections.
STATED_TRIALS: dict[tuple[str, int, str, str], tuple[Scale, str]] = {
    ("soybean-foliar", 2022, "IL", "Shawneetown"): (
        PERCENT,
        "% (the cooperator's workbook: Septoria in %; frogeye on a linear 0–9 scale, 1 = 10% of leaf area, "
        "converted × 10 by adapters/soybean_foliar_corrections.py; DI54)",
    ),
    ("soybean-foliar", 2022, "MI", "Lansing"): (
        PERCENT,
        "% (the cooperator's workbook computes its disease index as (DS/100) × DI; DI54)",
    ),
    ("soybean-foliar", 2023, "MI", "Lansing"): (
        PERCENT,
        "% (the cooperator's workbook: 'a plot-wide estimate of disease severity and incidence (0-100)'; DI54)",
    ),
    ("soybean-foliar", 2023, "ND", "Oakes"): (
        PERCENT,
        "% (the cooperator's workbook heads each 'Sev%'; DI54)",
    ),
    ("soybean-foliar", 2025, "KY", "Princeton"): (
        PERCENT,
        "% (the 2025 template's Kentucky sheets head each reading 'FLS Sev%'; DI54)",
    ),
    ("soybean-foliar", 2025, "KY", "Bowling Green"): (
        PERCENT,
        "% (the 2025 template's Kentucky sheets head each reading 'FLS Sev%'; DI54)",
    ),
}
UNKNOWN = "unknown"
NOT_A_DISEASE = {"total foliar"}  # a sum or overall rating: no part in the decision


@dataclass(frozen=True)
class Decision:
    scale: Scale
    rule: str  # why, for the Provenance sheet
    scores_from_ninths: bool = False
    known: bool = True


def _whole(v: float) -> bool:
    return abs(v - round(v)) < 1e-9


def _ninths(values: list[float]) -> bool:
    return bool(values) and all(_whole(v * 9 / 100) for v in values) and not all(_whole(v) for v in values)


def decide(system: str, state: str, by_disease: dict[str, list[float]]) -> Decision:
    """The scale of one trial's severities (`by_disease`: each disease's recorded values, any rating)."""
    by_disease = {d: vs for d, vs in by_disease.items() if d not in NOT_A_DISEASE}
    values = [v for vs in by_disease.values() for v in vs]
    states = STATE_SCALES.get(system, {})
    if _ninths([v for v in values if v > 0]):
        why = "multiples of 100/9: a 0–9 score the source turned into % × 100/9"
        if state in states:
            return Decision(states[state], why + f", converted on {state}'s scale instead", True)
        return Decision(
            LINEAR_0_9, why + ": the source's % kept, the scale's table unknown", True, known=False
        )
    clear = [v for v in values if v > 12 or not _whole(2 * v)]
    if clear:
        return Decision(PERCENT, f"clearly %: values such as {_show(clear)} are on no class scale")
    positive = [v for v in values if v > 0]
    if positive and max(positive) >= 10 and all(_whole(v / 5) for v in positive):
        return Decision(PERCENT, f"clearly %: every value on the 5% grid ({_show(positive)})")
    if state in states:
        scale = states[state]
        above = [v for v in positive if v > len(scale.table) - 1]
        if above:
            return Decision(
                PERCENT,
                f"{state} rates on a 0–9 scale, but values such as {_show(above)} are above it",
                known=False,
            )
        return Decision(scale, f"{state}'s trials rate on a 0–9 scale")
    if system in STATED_PERCENT:
        return Decision(PERCENT, f"%: {STATED_PERCENT[system]}")
    if not positive:
        return Decision(PERCENT, "every severity 0: no scale changes it")
    return Decision(PERCENT, f"unknown: values such as {_show(positive)} could be % or a score", known=False)


def _show(values: list[float]) -> str:
    out = sorted(set(values))[:6]
    return ", ".join(f"{v:g}" for v in out)


def rescale(rows: list[dict[str, Any]], decision: Decision, measures: Iterable[str]) -> int:
    """Convert the severity `measures` of rating rows on a class scale to % in place. Returns the values
    converted. A 'total foliar' row on a class scale (a sum of scores?) is not converted: an error, to be
    looked at when it happens."""
    scale = decision.scale
    if not scale.table:
        return 0
    measures = tuple(measures)
    n = 0
    for r in rows:
        for m in measures:
            v = r.get(m)
            if v is None:
                continue
            if r.get("disease") in NOT_A_DISEASE:
                raise ValueError(f"'{r['disease']}' on the {scale.name} scale: convert by hand")
            score = round(v * 9 / 100, 6) if decision.scores_from_ninths else v
            r[m] = round(scale.percent(score), 4)
            n += 1
    return n
