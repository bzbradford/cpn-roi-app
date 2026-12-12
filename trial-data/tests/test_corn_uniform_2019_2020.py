"""The 2019–2020 uniform-trial adapter's helpers and the parity check's mixed model. No data files needed."""

from __future__ import annotations

from datetime import date

import numpy as np
from openpyxl import Workbook

from curation.adapters.corn_uniform_2019_2020 import (
    blocks,
    entries,
    fill_series,
    header_key,
    is_check,
    known_disease,
    read_rows,
    severity,
    treatment_key,
    where,
)
from curation.checks.corn_uniform_2019_2020_parity import reml


def test_headers() -> None:
    assert header_key("Replicate", 2019) == ("rep", None, "whole_plot")
    assert header_key("Treatment", 2019)[0] == "code"
    assert header_key("Treatment code (use codes on tab)", 2020)[0] == "code"
    assert header_key("Total disease severity (%)", 2019)[0] == "total"
    assert header_key("Secondary Disease \nSeverity %", 2020)[0] == "sev2"  # line breaks in the header
    assert header_key("Primary disease Severity (%) 8/1", 2019) == ("sev1", date(2019, 8, 1), "whole_plot")
    assert header_key("Primary disease Severity (%) Ear Leaf 35DAA", 2019) == ("sev1", None, "ear")
    assert header_key("Primary disease Severity (%) - ear leaf +2 26 Sep", 2019) == (
        "sev1",
        date(2019, 9, 26),
        "whole_plot",
    )
    assert header_key("Avg GLS % Severity 28 daa 8.11.20", 2020) == ("gls", date(2020, 8, 11), "whole_plot")
    assert header_key("Avg GLS % Incidence 14 daa 7.28.20", 2020) is None
    assert header_key("Test Weight 10.6.20", 2020)[0] == "test_weight"
    assert header_key("Weight 10.6.20", 2020) is None  # plot weight: Source extras
    assert header_key("Additional Disease_1 Severity (%)", 2020)[0] == "sev4"
    assert header_key("lbs", 2019)[0] == "lbs"
    assert header_key("Greensnap (%)", 2020) is None


def test_severity_and_diseases() -> None:
    assert severity(12.5) == (12.5, None)
    assert severity("2 (trace)") == (2.0, "'2 (trace)' read as 2")
    assert severity(".") == (None, None)
    assert known_disease("CR") == "common rust"
    assert known_disease("SouthernRust") == "southern rust"
    assert known_disease("Diplodia leaf streak") == "Diplodia leaf streak"
    assert known_disease("Pmaydisear") is None  # not guessed: Source extras


def test_checks_and_treatment_keys() -> None:
    assert is_check("None") and is_check("None 2") and is_check("Checkinoculated") and is_check(None)
    assert not is_check("Lucento")
    assert treatment_key({"fungicide": "None"}) == ("check", None)
    assert treatment_key({"fungicide": "Check-inoculated"}) == treatment_key({"fungicide": "Checkinoculated"})
    a = treatment_key({"fungicide": "HeadlineAMP", "rate": 10, "timing": "VT-R1"})
    b = treatment_key({"fungicide": "Headlin AMP", "rate": "10", "timing": "VT/R1 "})
    assert a == b == ("Headline AMP", (10.0,), "VT/R1")
    assert treatment_key({"fungicide": "AproachTilt", "rate": "6.8+4", "timing": "R1"}) == treatment_key(
        {"fungicide": "AproachTilt", "rate": "6.8 + 4", "timing": "R1"}
    )


def test_entries_by_position_and_by_runs() -> None:
    rows = [
        {"fungicide": f, "rate": 8, "timing": "VT", "rep": rep}
        for rep in (1, 2)
        for f in ("Delaro", "Delaro")
    ]
    assert entries(rows, None) == [entries(rows, None)[0]] * 4  # one treatment, two plots per rep
    assert entries(rows, "position") == [("entry", 1), ("entry", 2)] * 2
    runs = [{"fungicide": "Delaro", "rate": 8, "timing": "R1", "rep": rep} for rep in (1, 2, 1, 2)]
    keys = entries(runs, "groups")  # a run ends where its reps start over
    assert keys[0] == keys[1] != keys[2] == keys[3]


def test_where_and_fill_series() -> None:
    assert where(fungicide="Trivapro", rate=14.7)({"fungicide": " Trivapro", "rate": 14.7})
    assert not where(fungicide="Trivapro", rate=14.7)({"fungicide": "Trivapro", "rate": 13.7})
    assert where(_row=(5, 6))({"_row": 6})
    assert fill_series("IF + VT/R3") and not fill_series("IF + VT/R1")


def test_repeated_header_blocks() -> None:
    wb = Workbook()
    ws = wb.active
    header = ["Year", "State", "County", "Plot", "Rep", "Fungicide", "Yield (bu/a)", "lbs"]
    ws.append(["Plant 5/24/19"])
    ws.append(header)
    ws.append([2020, "AR", "Jefferson", 101, 1, "None", 180.0, 10080])
    ws.append(["Year", "State", "County", "Plot", "Rep", "Fungicide", "Yield (bu/a)", "#VALUE!"])
    ws.append([2020, "AR", "Jefferson", 101, 1, "Lucento", 190.0, 10640])
    ws.append([None, None, None, None, None, None, None, 0])  # formula leftovers below the data
    bs, above = blocks(ws)
    assert [b.header_row for b in bs] == [2, 4] and above[0][0] == 1
    rows, extras = read_rows(bs, 2020)
    assert [(r["_block"], r["plot"], r["yield"], r["lbs"]) for r in rows] == [
        (1, 101, 180.0, 10080),
        (2, 101, 190.0, 10640),  # the second block read with the first block's header
    ]
    assert extras == []


def test_reml_lsmeans() -> None:
    rng = np.random.default_rng(1)
    trt = np.repeat([1, 2, 3], 4)
    rep = np.tile([1, 2, 3, 4], 3)
    y = 200 + 5 * trt + np.array([3.0, -2, 1, -2])[rep - 1] + rng.normal(0, 2, 12)
    ls, mse = reml(y, trt, rep)
    for t in (1, 2, 3):  # balanced: the LS-means are the plot means
        assert abs(ls[t] - y[trt == t].mean()) < 1e-6
    resid = (
        y
        - np.array([y[trt == t].mean() for t in trt])
        - np.array([y[rep == r].mean() for r in rep])
        + y.mean()
    )
    assert abs(mse - (resid**2).sum() / 6) < 1e-6  # the RCBD error mean square
    keep = np.arange(12) != 0  # a missing plot: the LS-mean adjusts for its rep
    ls2, _ = reml(y[keep], trt[keep], rep[keep])
    assert abs(ls2[1] - y[1:4].mean()) > 0.01
