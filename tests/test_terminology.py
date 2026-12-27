"""The check's word is "non-treated" (D42): the Crop Protection Network's term, asked for in place of
"untreated". This scans what users read (the parameter files the API serves, the OpenAPI schema and MCP
docs, the web app, the trial summaries) and the code that writes them, so an "untreated" can't come back
in a new description. The trial data's treatment names get the same wording at export
(`cpn-trial-data/curation/export.py`, `non_treated`); the product id `Nontreated` is a code, not text, and
stays. The docs under `docs/` keep their wording where it is a record (reviews, history, audits).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# What users read, and the code that writes it. `pipeline/legacy/snapshot/` is the legacy app as it was.
SCANNED = (
    ("params", "**/*.json"),
    ("web", "openapi.json"),
    ("web/src", "**/*.ts"),
    ("web/src", "**/*.svelte"),
    ("web/src", "**/*.json"),
    ("src", "**/*.py"),
    ("pipeline", "**/*.py"),
    ("pipeline/legacy/params", "*.json"),
    ("reports", "**/*.qmd"),
)
SKIPPED = ("pipeline/legacy/snapshot/",)
# "untreated", "un-treated", "non treated", in any case; a word, so `untreated_yield` (a name) is left alone
WRONG = re.compile(r"\b(?:un-?treated|non treated)\b", re.IGNORECASE)


def scanned() -> list[Path]:
    files = {p for d, pattern in SCANNED for p in (ROOT / d).glob(pattern) if p.is_file()}
    return sorted(p for p in files if not any(p.relative_to(ROOT).as_posix().startswith(s) for s in SKIPPED))


def test_scans_what_users_read() -> None:
    names = {p.relative_to(ROOT).as_posix() for p in scanned()}
    for f in (
        "params/corn.json",
        "params/efficacy/corn.json",
        "web/openapi.json",
        "web/src/components/About.svelte",
        "src/cpn_roi/api/models.py",
        "pipeline/publish.py",
        "pipeline/publish_tables.py",
        "pipeline/summaries/book.py",
    ):
        assert f in names


def test_non_treated_not_untreated() -> None:
    found = [
        f"{p.relative_to(ROOT)}:{n}: {m.group(0)!r}"
        for p in scanned()
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        for m in WRONG.finditer(line)
    ]
    assert not found, "say 'non-treated' (D42):\n" + "\n".join(found)
