"""Soybean foliar diseases: the program components' coding (`components.Coding`, docs/plans/
20261216-program-components.md).

The uniform trials (2022–26) spray almost every program once at R3; the other protocols are one spray at R5
(2025–26; a few sprayed at R4 where a site ran late: MO Rock Port's R5 programs, per its note, DI54), R3
followed by R5 (2025–26), and Xyway LFR at planting (one trial). So the comparison is mostly of chemistry.

- **Stage classes:** white mold's `components.soybean_stage` but for its last class, split in two: R4 and R5
  together ('at R4–R5': the R4 sprays are the late protocol sprayed early, and alone they are in too few
  trials to stand apart), R6 or later apart (none yet; a spray that late is a different question). So: at
  planting, at R3, at R4–R5, timing not recorded; vegetative, R1 and R2 stay in the order for later data. One
  spray at R3 is the most common class, so it becomes the timing reference.
- **Methods:** none count. Every spray is foliar but the at-planting Xyway (2x0), which the planting class
  already marks.
- **Names kept as written** (not in the product list, DI43), mapped only where the curation's evidence says
  what the product is whichever candidate it is:
  - 'Echo' and 'Equus' at 36 → chlorothalonil (M05): DI43's candidates (Echo 720 or 90DF, Equus 720 SST or a
    DF) are all chlorothalonil, and the 2022–23 workbooks write the 36 fl oz chlorothalonil of the Echo +
    Folicur + Topsin mix as Equus 720 or Chlorothalonil (DI54). Since the 2026-12-18 export they arrive as
    Echo 720 and Equus 720 SST, which the product list codes (M05); the fallback is kept for older exports.
  - 'Badge' at 1.5 pt (2025) → copper (M01): a liquid Badge, most likely Badge SC as in 2026 (DI48); every
    Badge in the list is copper either way.
  - 'Oxidate' at 128 (2025) → a fungicide without a FRAC group ('none'): OxiDate 2.0 and 5.0 are both hydrogen
    peroxide with peroxyacetic acid, which the FRAC code list doesn't hold (products.csv notes). Since the
    2026-12-18 export it arrives as OxiDate 2.0 or 5.0 (the brand's spelling since 2026-12-19), which the product
    list codes the same way ('none'); the fallback is kept for older exports.
  - 'not recorded' (AL 2026, treatments with no product, rate or timing, DI54) → no chemistry: what was applied
    is unknown, not necessarily a fungicide; the rows keep only their 'timing not recorded'.
  - 'Fortuna 75 WDG', 'Revylok', 'SYG-1001': no evidence in the curation of what they hold, so they count as an
    unidentified fungicide (the shared default), as do Maxentis and Zorina (2026 draft products without
    ingredients).
"""

from __future__ import annotations

import re

from pipeline.summaries.components import Coding, soybean_stage


def stage(timing: str) -> str:
    """A timing ('R3', 'R5', 'planting', '?') → its class: white mold's, with R4–R5 apart from R6 on."""
    c = soybean_stage(timing)
    if c != "at R4 or later":
        return c
    m = re.match(r"R(\d)", timing.strip())
    return "at R4–R5" if m and int(m.group(1)) <= 5 else "at R6 or later"


CODING = Coding(
    stage,
    {},
    (
        "at planting",
        "at a vegetative stage",
        "at R1",
        "at R2",
        "at R3",
        "at R4–R5",
        "at R6 or later",
        "timing not recorded",
    ),
    names={
        "Echo": ["M05"],
        "Equus": ["M05"],
        "Badge": ["M01"],
        "Oxidate": ["none"],
        "not recorded": [],
    },
)
