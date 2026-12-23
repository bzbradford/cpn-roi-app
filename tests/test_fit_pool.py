"""The fits' process pool: the serial run's results, in order, errors raised."""

from __future__ import annotations

import os

import pytest

from pipeline.fit import pool


def test_one_process_by_default(monkeypatch) -> None:
    monkeypatch.delenv("CPN_FIT_WORKERS", raising=False)
    assert pool.each(lambda x: os.getpid(), [1, 2]) == [os.getpid()] * 2


def test_same_results_in_order_on_several(monkeypatch) -> None:
    monkeypatch.setenv("CPN_FIT_WORKERS", "3")
    k = 10  # a closure, as the fits' are
    assert pool.each(lambda x: x * k, range(7)) == [x * k for x in range(7)]
    assert os.getpid() not in pool.each(lambda x: os.getpid(), range(4))


def test_an_error_in_a_worker_is_raised(monkeypatch) -> None:
    monkeypatch.setenv("CPN_FIT_WORKERS", "2")
    with pytest.raises(ZeroDivisionError):
        pool.each(lambda x: 1 / x, [1, 0])
