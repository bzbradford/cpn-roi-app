"""Alfalfa's program components (docs/plans/20261216-program-components.md, `components.Coding`).

A comparison is one cut of one trial (the ingest's row: trial × cut × cutting interval × variety), and an
alfalfa program is a sequence of sprays timed 'before cut N'. A cut's yield is coded on the spray applied
before that cut only, as the summaries already group it (`data.program_group`):

- **Applications:** the one timed 'before cut <the row's cut>'. Earlier sprays are not components: a spray's
  canopy is harvested at the next cut, so what an earlier spray leaves is regrowth, and the data can't test
  it (15 comparisons in 5 trials have an earlier spray and none before their cut, nearly all biologicals and
  experimental codes; 9 in 4 trials have their first spray before a cut after the first, with no trial
  holding both cases against one check). A row with no spray before its cut has no component and drops out
  of the model (it stays in the chapter's other sections).
- **Timing classes:** the cut, 'at cut 1' … 'at cut 4' (cuts 1–3 in most trials, a fourth in 2017–20).
  With one application per row, the class is the row's cut: a property of the non-treated check, compared
  between checks, and it carries everything else that differs between cuts (the season's diseases, the
  number of sprays before it). Never more than one class per row, so no 'sprays at 2 or more timings'.
- **Methods:** none (every spray is a broadcast foliar one).
- **Names:** none (every product is in the product list). 'BAS 70004F', 'MBI106-12' and 'QRD001.109' are
  experimental codes there with no ingredients (MBI106-12 'an experimental biological' in the original
  analyst's 2024 trial list, unconfirmed), so they count as an unidentified fungicide. Insecticides never
  reach the rows: alfalfa is fungicides only (D14; the ingest pools a treatment without its insecticide with
  its equal).
"""

from __future__ import annotations

import re

import pandas as pd

from pipeline.summaries.components import Coding

CUTS = ("at cut 1", "at cut 2", "at cut 3", "at cut 4")


def alfalfa_stage(timing: str) -> str | None:
    """'before cut 2' → 'at cut 2'; anything else → 'timing not recorded'."""
    m = re.fullmatch(r"before cut (\d+)", timing.strip())
    return f"at cut {m.group(1)}" if m else "timing not recorded"


def before_this_cut(row: pd.Series, timings: list[str]) -> list[int]:
    """The application(s) timed before the row's cut."""
    want = f"before cut {int(row['harvest'])}"
    return [i for i, t in enumerate(timings) if re.sub(r"\s*\[.*\]$", "", t.strip()) == want]


CODING = Coding(
    alfalfa_stage,
    {},
    (*CUTS, "timing not recorded"),
    {},
    before_this_cut,
    lambda p: "the spray before " + " and ".join(s.removeprefix("at ") for s in p),
)
