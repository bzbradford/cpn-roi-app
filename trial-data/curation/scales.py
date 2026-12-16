"""Severity rating scales: which scale a trial's foliar severities are on, and their conversion to % (DI51).

The foliar sheets head a severity "Severity" or "(%)" and seldom state a scale (DI44, F6). Most trials rate
% leaf area; some rate on a 0–9 scale. The export holds % only: a score is converted where the adapter reads
it (the raw file keeps the score; the trial's Provenance names the scale and its table). % is the default:
a trial is read on a scale only on strong evidence (the maintainer, 2026-12-16). The rule, per trial (one
scale for all its diseases: one team rates them all; 'total foliar' takes no part), in order:

1. **Ninths:** every value a multiple of 100/9 with some not whole: a 0–9 score the source turned into %
   linearly (× 100/9). The score is recovered (× 9/100) and converted on the state's scale if it has one,
   else kept at the source's linear %.
2. **Clearly %:** any severity above 12, or with a fraction other than .5 (0.1, 0.05, 2.55), or every value
   on the 5% grid reaching 10 (5, 10): no scale gives those. % as recorded.
3. **The site's history** (`PERCENT_SITES`): a site whose other years are clearly % rates %, over its state's
   scale, where the evidence says so (DI51).
4. **The state's scale** (`STATE_SCALES`, per system). The coordinator, 2026-12-16: Mississippi rates on its
   0–9 scale (the table on its corn sheets), North Carolina very likely on the same.
5. **Otherwise %**, as recorded.

Tried and set aside (DI51): Horsfall–Barratt for Louisiana's soybean trials and for a pattern of consecutive
whole numbers without a 0 (2024 AR Pulaski, 2025 LA Franklin): no strong evidence, and the readings differ
little at those values.

A score converts to its value in the scale's table; a half score (the mean of two ratings?) takes the mean of
its two neighbours.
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
    "soybean-foliar": {"MS": MS_0_9, "NC": MS_0_9},
    "corn-foliar": {"MS": MS_0_9, "NC": MS_0_9},
}
# Sites (state, location or county) whose other years are clearly %, read as % over their state's scale (DI51).
PERCENT_SITES: dict[str, dict[tuple[str, str], str]] = {
    "soybean-foliar": {
        ("NC", "Lewiston-Woodville"): (
            "its 2025 trial is clearly % (2.55–17.6) with an untreated mean like 2024's as % (12.6, 7.3); on the "
            "0–9 table 2024 would have 30% or more frogeye on every plot, with a 4% yield gain"
        ),
    },
}
NOT_A_DISEASE = {"total foliar"}  # a sum or overall rating: no part in the decision


@dataclass(frozen=True)
class Decision:
    scale: Scale
    rule: str  # why, for the Provenance sheet
    scores_from_ninths: bool = False


def _whole(v: float) -> bool:
    return abs(v - round(v)) < 1e-9


def _ninths(values: list[float]) -> bool:
    return bool(values) and all(_whole(v * 9 / 100) for v in values) and not all(_whole(v) for v in values)


def decide(system: str, state: str, by_disease: dict[str, list[float]], site: str | None = None) -> Decision:
    """The scale of one trial's severities (`by_disease`: each disease's recorded values, any rating; `site`
    its location, else county)."""
    by_disease = {d: vs for d, vs in by_disease.items() if d not in NOT_A_DISEASE}
    values = [v for vs in by_disease.values() for v in vs]
    states = STATE_SCALES.get(system, {})
    if _ninths([v for v in values if v > 0]):
        scale = states.get(state, LINEAR_0_9)
        why = "multiples of 100/9: a 0–9 score the source turned into % × 100/9"
        if scale is not LINEAR_0_9:
            why += f", converted on {state}'s scale instead"
        return Decision(scale, why, True)
    clear = [v for v in values if v > 12 or not _whole(2 * v)]
    if clear:
        return Decision(PERCENT, f"clearly %: values such as {_show(clear)} are on no class scale")
    positive = [v for v in values if v > 0]
    if positive and max(positive) >= 10 and all(_whole(v / 5) for v in positive):
        return Decision(PERCENT, f"clearly %: every value on the 5% grid ({_show(positive)})")
    if (why := PERCENT_SITES.get(system, {}).get((state, site or ""))) is not None:
        return Decision(PERCENT, f"% as the site's other years: {why}")
    if state in states:
        return Decision(states[state], f"{state}'s trials rate on a class scale")
    return Decision(PERCENT, "% by default: no strong evidence of a scale")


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
