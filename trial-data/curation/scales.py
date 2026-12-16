"""Severity rating scales: which scale a trial's foliar severities are on, and their conversion to % (DI51).

The foliar sheets head a severity "Severity" or "(%)" and seldom state a scale (DI44, F6). Most trials rate
% leaf area; some rate classes. The export holds % only: a class score is converted where the adapter reads
it (the raw file keeps the score; the trial's Provenance names the scale and its table). The rule, per trial
(one scale for all its diseases: one team rates them all; 'total foliar' takes no part), in order:

1. **Ninths:** every value a multiple of 100/9 with some not whole: a 0–9 score the source turned into %
   linearly (× 100/9). The score is recovered (× 9/100) and converted on the state's scale if it has one,
   else kept at the source's linear %.
2. **Clearly %:** any severity above 12, or with a fraction other than .5 (0.1, 0.05, 2.55), or every value
   on the 5% grid reaching 10 (5, 10): no class scale gives those. % as recorded.
3. **The site's history** (`PERCENT_SITES`): a site whose other years are clearly % rates % unless there is
   strong evidence of a scale (the maintainer, 2026-12-16). The coordinator's word on a state (step 4) is not
   overruled; the analysis behind the list is in DI51.
4. **The state's scale** (`STATE_SCALES`, per system). The coordinator, 2026-12-16: Mississippi rates on its
   0–9 scale (the table on its corn sheets), North Carolina very likely on the same; Louisiana's soybean
   trials are read as Horsfall–Barratt (the maintainer, 2026-12-16). Louisiana's corn trials are not: its
   2019–21 corn ratings are clearly %.
5. **A class-scale pattern:** one disease's severities whole numbers of 12 or less, none 0 on any plot rated,
   at least 4 different values with no gaps (1 2 3 4 5): a rater on a scale, where a rater of % skips to the
   familiar 5, 10, 15. Read as Horsfall–Barratt.
6. **Otherwise %**, as recorded: small whole numbers (0 1 2 3) are as likely % as classes, and the two
   agree to within a few % there.

A score converts to its value in the scale's table: Mississippi's % for each score; Horsfall–Barratt's class
midpoint. A half score (the mean of two ratings?) takes the mean of its two neighbours; a 0 on
Horsfall–Barratt (which starts at 1 = 0%) is 0%.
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
    table: tuple[float, ...] = ()  # % per score, from `first`; empty for %
    first: int = 0

    def percent(self, score: float) -> float:
        if not self.table:
            return score
        if score == 0 and self.first == 1:
            return 0.0  # a 0 written on Horsfall–Barratt: no disease, its class 1
        i = score - self.first
        lo, hi = math.floor(i), math.ceil(i)
        if lo < 0 or hi >= len(self.table):
            raise ValueError(f"{score} is not on the {self.name} scale")
        return (self.table[lo] + self.table[hi]) / 2

    def describe(self) -> str:
        if not self.table:
            return self.name
        pairs = ", ".join(f"{k + self.first} → {v:g}%" for k, v in enumerate(self.table))
        return f"{self.name} ({pairs})"


PERCENT = Scale("percent", "% leaf area")
# Horsfall & Barratt (1945), class midpoints: 1 = 0%, 2 = 0–3, 3 = 3–6, 4 = 6–12, 5 = 12–25, 6 = 25–50,
# 7 = 50–75, 8 = 75–88, 9 = 88–94, 10 = 94–97, 11 = 97–100, 12 = 100%.
HORSFALL_BARRATT = Scale(
    "horsfall_barratt",
    "Horsfall–Barratt 1–12, class midpoints",
    (0.0, 1.5, 4.5, 9.0, 18.5, 37.5, 62.5, 81.5, 91.0, 95.5, 98.5, 100.0),
    first=1,
)
# Mississippi's 0–9 table, as on the station's corn sheets (corn-foliar raw 2019 and 2020 uniform-trial plot
# workbooks, sheet 'Mississippi', beside the plots: '0-9 scale' → '% conversion').
MS_0_9 = Scale("ms_0_9", "Mississippi 0–9", (0.0, 2.5, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0))
LINEAR_0_9 = Scale("linear_0_9", "0–9 × 100/9", tuple(100 * k / 9 for k in range(10)))
STATE_SCALES: dict[str, dict[str, Scale]] = {
    "soybean-foliar": {"MS": MS_0_9, "NC": MS_0_9, "LA": HORSFALL_BARRATT},
    "corn-foliar": {"MS": MS_0_9, "NC": MS_0_9},
}
# Sites (state, location or county) whose other years are clearly %, where an ambiguous trial would otherwise
# be read on a class scale by the state or the pattern (DI51's check of site histories, 2026-12-16).
PERCENT_SITES: dict[str, dict[tuple[str, str], str]] = {
    "corn-foliar": {("LA", "Franklin"): "its 2019–22 trials rated in % (decimals, values to 80)"},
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
    for disease, vs in by_disease.items():
        distinct = sorted(set(vs))
        if (
            distinct
            and all(_whole(v) for v in distinct)
            and distinct[0] >= 1
            and len(distinct) >= 4
            and distinct[-1] - distinct[0] == len(distinct) - 1
        ):
            return Decision(
                HORSFALL_BARRATT,
                f"a class-scale pattern: {disease} rated {_show(distinct)} (whole numbers, no 0, no gaps)",
            )
    return Decision(PERCENT, "% by default: nothing in the values says otherwise")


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
