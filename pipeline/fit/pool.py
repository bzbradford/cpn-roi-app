"""Independent fits side by side: `each(fn, items)` is `[fn(x) for x in items]`, on several processes.

    CPN_FIT_WORKERS=10 OPENBLAS_NUM_THREADS=1 uv run python -m pipeline.fit.corn

One process unless `CPN_FIT_WORKERS` says otherwise. Give each one linear-algebra thread, as above: a fit is no
faster on many, and side by side they fight over the cores. The workers are forked, so `fn` may be a closure;
what it returns must pickle. The numbers are the serial run's."""

from __future__ import annotations

import multiprocessing
import os
from collections.abc import Callable, Iterable
from typing import Any

_fn: Callable[[Any], Any] | None = None
_items: list[Any] = []


def workers() -> int:
    return max(1, int(os.environ.get("CPN_FIT_WORKERS") or 1))


def _call(i: int) -> Any:
    assert _fn is not None
    return _fn(_items[i])


def each(fn: Callable[[Any], Any], items: Iterable[Any]) -> list[Any]:
    """`[fn(x) for x in items]`, in order; an exception in a worker is raised here."""
    global _fn, _items
    todo = list(items)
    n = min(workers(), len(todo))
    if n < 2 or "fork" not in multiprocessing.get_all_start_methods():
        return [fn(x) for x in todo]
    _fn, _items = fn, todo
    try:
        with multiprocessing.get_context("fork").Pool(n) as pool:
            return pool.map(_call, range(len(todo)), chunksize=1)
    finally:
        _fn, _items = None, []
