"""The book's small text pieces: lists and callouts in Quarto's markdown (no plotting library needed)."""

from __future__ import annotations

from collections.abc import Iterable


def listing(items: Iterable[str]) -> str:
    return "".join(f"- {i}\n" for i in items)


def warning(title: str, body: str) -> str:
    """A Quarto warning callout: for anything left out of a figure or table."""
    return f"::: {{.callout-warning}}\n## {title}\n\n{body}\n:::\n"


def left_out_note(where: str, missing: list[str], of: int, why: str | dict[str, str]) -> str:
    """A warning naming the trials left out of `where`, grouped by reason; '' when none are."""
    if not missing:
        return ""
    by: dict[str, list[str]] = {}
    for tid in missing:
        by.setdefault(why if isinstance(why, str) else why.get(tid, "reason not recorded"), []).append(tid)
    n = len(missing)
    return warning(
        f"{n} of {of} trial{'s' if of != 1 else ''} left out of {where}",
        listing(f"{reason} ({len(ts)}): {', '.join(ts)}" for reason, ts in by.items()),
    )
