"""What the public book says about problems in the trial data, in its own words.

The trial data's notes (why a plot was excluded, why a trial was withheld, the problem list's entries) are
written for the project: they quote cooperators and describe how a file reached us. None of that text is
printed. Each note shown has a wording here, reviewed for a public reader: what was done and why, naming and
blaming nobody. It is tied to the note it was written for by `key`, a hash of that note's text, so a new
note, or one edited since, gets the neutral default (`EXCLUSION_DEFAULT`, `WITHHELD_DEFAULT`, `PROBLEM_DEFAULT`)
until someone writes a wording for it. The build prints the notes that are waiting, with their keys (`book.build`).

To add one: read the note, write the wording below with the key the build printed, and render again.
`None` in place of a wording: reviewed, and not shown (a copied trial, which nobody misses).
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

EXCLUSION_DEFAULT = "left out when the data were checked"
WITHHELD_DEFAULT = "held back when the data were checked; a description is being prepared"
PROBLEM_DEFAULT = "a problem recorded for these data; a description is being prepared"
ROWS_DEFAULT = "other data set aside or changed"


def key(note: Any) -> str:
    """The note's fingerprint: any change to its words changes it (spacing doesn't). 'blank' for no note."""
    text = " ".join(note.split()) if isinstance(note, str) else ""
    return hashlib.sha256(text.encode()).hexdigest()[:10] if text else "blank"


# (trial, key of the exclusion reason) → why its plots are left out
EXCLUSIONS: dict[tuple[str, str], str] = {
    ("2020_MI_Entrican", "d537b61cf3"): "treatment 5 left out: applied differently from the protocol",
    (
        "2019_AL_Baldwin_2",
        "84299ae51b",
    ): "these plots' numbers and yields are the same as other plots', so their own yields aren't known",
}

_UNCONFIRMED = "its disease ratings and yields could not be confirmed"
_SCALE_UNKNOWN = "the scale its disease ratings were recorded on is not known"

# (trial, key of the reason in export.json) → why the whole trial is not included
WITHHELD: dict[tuple[str, str], str | None] = {
    ("2019_WI_Columbia_2", "9b774a8c4f"): None,  # a copy of 2019_WI_Columbia: no trial is missing
    ("2024_NC_Rowan", "a4e6fa9ee3"): _UNCONFIRMED,
    ("2025_NC_Rowan", "a4e6fa9ee3"): _UNCONFIRMED,
    ("2025_NC_Rowan_2", "a4e6fa9ee3"): _UNCONFIRMED,
    ("2023_KS_Parsons", "63d23f08b4"): _SCALE_UNKNOWN,
    ("2023_KS_Scandia", "63d23f08b4"): _SCALE_UNKNOWN,
    ("2023_MO_Columbia", "63d23f08b4"): _SCALE_UNKNOWN,
    ("2025_AR_Kerr", "63d23f08b4"): _SCALE_UNKNOWN,
    ("2025_MI_Lansing", "63d23f08b4"): _SCALE_UNKNOWN,
    ("2026_AR_Kerr", "63d23f08b4"): _SCALE_UNKNOWN,
    ("2026_MI_Lansing", "63d23f08b4"): _SCALE_UNKNOWN,
    ("2023_MS_Stoneville", "7798956486"): "its records disagree on which treatment many of the plots had, "
    "and about half of the yields were calculated without the grain's moisture",
    (
        "2024_LA_Winnsboro",
        "2aa8db0c14",
    ): "its data do not match the other records of that year's trial there, "
    "and its original records have not been found",
    ("2025_AL_Tallassee", "7ab14f0307"): "its non-treated plots yielded far less than the others for reasons "
    "that are not known, and irrigation equipment and soilborne diseases damaged part of the trial",
}

# problem ID → (key of its text in cpn-trial-data/problems.md's index, what the book says)
PROBLEMS: dict[str, tuple[str, str | None]] = {
    "DI2": (
        "978d9c4b03",
        "One 2024 trial is not included: two versions of its data differ, and which one is right is not "
        "settled",
    ),
    "DI3": (
        "4df74e7943",
        "Ten contributed data files were revised after they were first received; the revised versions are "
        "used",
    ),
    "DI4": (
        "e0bc2eae79",
        "Three trials are not included: an earlier analysis left them out, and the reason is not known",
    ),
    "DI6": (
        "6d5d909f9a",
        "For six trials only a standardised copy of the data is available, so they could not be checked "
        "against the originals",
    ),
    "DI7": (
        "a04d1961de",
        "Two trials that an earlier analysis left out are included here",
    ),
    "DI8": (
        "72d9b7ebda",
        "One 2024 trial is not included yet: its data have not been put into the common format",
    ),
    "DI9": (
        "de6cb57b3d",
        "The 2017–21 data do not give treatment numbers; the treatments were numbered from their "
        "products, rates and timings",
    ),
    "DI10": (
        "9177025604",
        "An earlier analysis combined application rates, and some rates do not match the product's label; "
        "the data keep each rate as recorded",
    ),
    "DI12": (
        "247c0cb721",
        "Missing values were entered in several ways; they are treated as missing, never as 0",
    ),
    "DI13": (
        "0154e95941",
        "Two products tested under code names were later registered; they are shown under their "
        "registered names",
    ),
    "DI14": (
        "2ba030609a",
        "Some products tested have no white mold claim on their labels; they are shown as tested",
    ),
    "DI15": (
        "59d8676fac",
        "An earlier analysis combined programs with different rates and application methods; the data "
        "keep them apart",
    ),
    "DI16": (
        "1983f39a7e",
        "An earlier analysis combined some rates and placements of the same product; the data keep them "
        "apart",
    ),
    "DI17": (
        "6f4bf285fc",
        "Some dates and disease records do not agree with the rest of their trial; corrected where the "
        "right value was clear, otherwise kept as recorded or left out",
    ),
    "DI18": (
        "2df2bd5fb4",
        "Plot numbers, rate units and repeated treatments were not always stated; taken from the original "
        "records and the labels where possible",
    ),
    "DI19": (
        "33b0de9278",
        "A few trials' disease ratings and spray timings needed interpreting; read from the trial's other "
        "values, or left out where unclear",
    ),
    "DI20": (
        "bff80e5435",
        "2022 uniform trials: plot numbers, rates and side-by-side experiments were labelled in different "
        "ways; brought into one form",
    ),
    "DI21": (
        "6766e040a8",
        "2022 uniform trials: an earlier analysis differs from the plot data in places; the plot data are "
        "used",
    ),
    "DI22": (
        "f9bb5e8214",
        "Some products were recorded under names or codes that do not match one known product; they are "
        "shown as recorded",
    ),
    "DI23": (
        "960d018ca0",
        "Some rows in a table of treatment means carried another trial's ID; they were matched to the "
        "right trial",
    ),
    "DI24": (
        "57b237a64e",
        "Some details were missing or unclear in a table of treatment means; filled in from other records "
        "or left blank",
    ),
    "DI26": (
        "b2246f4ac0",
        "One 2019 site had two plantings; they are kept apart, and four plots whose own yields are not "
        "known are left out",
    ),
    "DI27": (
        "c256544cc7",
        "One 2020 trial has no non-treated check, so it has no comparisons here; in it and one other, "
        "planting and harvest dates differ between treatments",
    ),
    "DI28": (
        "d915f306ad",
        "An earlier analysis combined side-by-side experiments at three sites; here each is compared with "
        "its own non-treated plots",
    ),
    "DI29": (
        "6407d35f21",
        "2019–20 uniform trials: some repeated a treatment or had extra non-treated plots, which earlier "
        "analyses handled in different ways; the data keep them all",
    ),
    "DI30": (
        "5e77a499be",
        "2019–20 uniform trials: some rates, timings and plot labels did not agree with the rest of the "
        "trial or its protocol; corrected where the right value was clear",
    ),
    "DI31": (
        "1bfac65c95",
        "In a few trials the yield response is unusual for the disease they had; they are kept as recorded",
    ),
    "DI32": (
        "fd75f8bcb2",
        "One non-treated plot in 2016 yielded about ten times as much as its neighbours; it is shown as "
        "recorded",
    ),
    "DI33": (
        "3b156a31c1",
        "Three trials name a 30- or 40-day cutting interval; how the intervals were defined is not settled",
    ),
    "DI34": (
        "22fb8de512",
        "Some comparisons lack a disease rating, a spray timing or a rate, or used a rate outside the label",
    ),
    "DI35": (
        "79afbd27d2",
        None,  # a copied trial, dropped in curation: nothing for a reader to know
    ),
    "DI37": (
        "7a241130c3",
        "One trial has a low non-treated yield (it is left out of the averages here), and yield responded "
        "less to disease in the South",
    ),
    "DI38": (
        "5dd55da68d",
        "In one trial, products that should not change yield much yielded far more than the non-treated "
        "check; it is left out of the averages here (marked ‡ in the trial list)",
    ),
    "DI39": (
        "544120278a",
        "2021 uniform trials and 2021–22 at-planting trials: some rates, timings and plot counts were "
        "unclear in the records; settled from the plot data and protocols where possible",
    ),
    "DI40": (
        "ba80399709",
        "An early planting at one 2019 site, used in no earlier analysis, is not included until more is "
        "known about it",
    ),
    "DI41": (
        "e65e8930db",
        "The 2022–25 trials came mainly as one compiled sheet, without rating dates or the trial protocol",
    ),
    "DI42": (
        "11bacf3430",
        "Some plot numbers, replicates and non-treated plots were repeated, missing or unclear; settled "
        "from the trial's layout where possible, otherwise kept as recorded",
    ),
    "DI43": (
        "94e98f5ef4",
        "Some product names could mean more than one product; they are shown as recorded",
    ),
    "DI44": (
        "abdd345db2",
        "Disease ratings: the scale and the rating date are often not stated, and scales differ between "
        "trials",
    ),
    "DI45": (
        "ba3d46b348",
        "Some locations, planting dates and varieties were recorded inconsistently; corrected where the "
        "right value was clear",
    ),
    "DI46": (
        "e9759fc0f5",
        "A few trials and plots have unusually large or small yield differences; they are kept as "
        "recorded, but for one 2025 trial left out because its plots cannot show the programs' effect "
        "reliably",
    ),
    "DI47": (
        "229570d466",
        "Some county and town names did not match the Census lists; corrected where the place was clear",
    ),
    "DI48": (
        "7f4cacbb09",
        "2026 uniform trials: each trial's data came in a different layout; matched to the protocol, or "
        "kept as recorded where that was unclear",
    ),
    "DI49": (
        "3b18742140",
        "Original records received later replaced rounded copies and settled which treatments some trials "
        "had; a few questions are open",
    ),
    "DI50": (
        "970d05e4e1",
        "At each rating, trials recorded only the diseases they found; a foliar disease recorded on no plot "
        "is generally taken as not found (0), while a blank on only some of the plots stays missing",
    ),
    "DI51": (
        "1c0b8458f0",
        "The scale of the disease ratings was not always stated; 0–9 scores were converted to %, judging the "
        "scale from each trial's values and state, and soybean trials whose scale could not be established "
        "are not included",
    ),
    "DI52": (
        "20e709c807",
        "Some trials from 2024 on are not included until their ratings and yields can be confirmed",
    ),
    "DI53": (
        "7bebcf92bd",
        "2009–16 trials: disease was rated in different ways from trial to trial, and some yields, plot "
        "details and locations were unclear; read from each trial's own values, or left out",
    ),
    "DI54": (
        "db701c88ef",
        "2022–25 trials checked against the original records: some treatments, disease ratings and yields "
        "were corrected, and two trials whose records disagree are not included",
    ),
    "DI55": (
        "28f3d7a3af",
        "2024–26 trials checked against their protocols: where a product, rate or timing differed from "
        "the treatment's code, the code decides",
    ),
    "DI56": (
        "180f985d55",
        None,  # a copied trial, dropped in curation: nothing for a reader to know
    ),
}

# what the ingest counts as set aside or changed (`ingest.Report.dropped`) → what the book says
ROWS: dict[str, str] = {
    "units without a check (unit × measure)": "groups of plots without a non-treated check to compare with, "
    "left out (yield and disease counted separately)",
    "units compared with a treatment without fungicide, not non-treated (kept)": "groups of plots compared "
    "with a treatment without fungicide, as they had no non-treated plots (kept)",
    "treatments without their insecticide: checks (kept)": "treatments with only an insecticide, counted as "
    "non-treated (kept)",
    "treatments without their insecticide: fungicide programs (kept)": "treatments with a fungicide and an "
    "insecticide, counted as the fungicide alone (kept)",
}

KINDS = ("data", "analysis", "product")
STATUSES = {  # the status's fixed term in the problem list → the book's; anything after the term is dropped
    "open": "open",
    "worked around": "worked around",
    "for the analysis": "for the analysis",
    "withheld": "left out",
    "done": "settled",
    "resolved": "resolved",
}


def exclusion(trial: str, reason: Any) -> tuple[str, str]:
    """Why a trial's plots were excluded, in the book's words, and '' or, where no wording was reviewed for
    this reason, its key."""
    at = key(reason)
    text = EXCLUSIONS.get((trial, at))
    return (EXCLUSION_DEFAULT, at) if text is None else (text, "")


def withheld(trial: str, reason: Any) -> tuple[str | None, str]:
    """Why a whole trial is not included, in the book's words (None: reviewed, and not to be listed), and '' or,
    where no wording was reviewed for this reason, its key."""
    at = key(reason)
    return (WITHHELD[trial, at], "") if (trial, at) in WITHHELD else (WITHHELD_DEFAULT, at)


def problem(pid: str, note: str) -> tuple[str | None, str]:
    """A listed problem in the book's words (None: reviewed, and not to be listed), and '' or, where no wording was reviewed for the note as it is,
    its key."""
    at, text = PROBLEMS.get(pid, ("", ""))
    return (text, "") if at == key(note) else (PROBLEM_DEFAULT, key(note))


def rows(what: str) -> str:
    return ROWS.get(what, ROWS_DEFAULT)


def terms(text: str, known: tuple[str, ...]) -> str:
    """The known terms of a comma-separated cell; anything else in it is dropped."""
    return ", ".join(t for t in (p.strip() for p in text.split(",")) if t in known)


def status(text: str) -> str:
    """The status's fixed term, without what was written after it ('open' when it has none)."""
    return next((out for term, out in STATUSES.items() if re.match(rf"{term}\b", text)), "open")


def question_ids(text: str) -> str:
    """The question IDs of a cell ('C13–C17, S4'), without any words around them."""
    return ", ".join(re.findall(r"\b[A-Z]\d+(?:–[A-Z]?\d+)?\b", text))
