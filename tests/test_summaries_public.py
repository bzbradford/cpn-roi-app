"""What the public book leaves out: trials the negative-control screen flags stay listed but out of every
average, and none of the trial data's own notes reach a page."""

import math

import numpy as np
import pandas as pd
import pytest

from pipeline.summaries import data as D
from pipeline.summaries import wording

SECRET = "SENTINEL the cooperator mixed it up"
WITHHELD = [
    {"trial_id": "2025_ZZ_Gone", "reason": SECRET},
    {"trial_id": "2023_YY_Known_2", "reason": "as reviewed"},
]
TYPES = {"Additive": "nutrient", "Fungo": "fungicide", "Sticker": "adjuvant"}


def _rows() -> pd.DataFrame:
    """Ten ordinary corn trials gaining 5% and one, 2024_XX_Odd, whose additive gains 80%."""
    out = []
    for i in range(11):
        odd = i == 10
        tid = "2024_XX_Odd" if odd else f"{2023 + i % 2}_XX_T{i}"
        for trt, product in (("2", "Additive"), ("3", "Fungo")):
            gain = 1.8 if odd else (1.0 if product == "Additive" else 1.05)
            out.append(
                {
                    "crop": "corn", "trial_id": tid, "year": int(tid[:4]), "state": "WI", "trial_type": "uniform", "data_level": "plots",
                    "harvest": "1", "experiment": np.nan, "hybrid_variety": np.nan, "trt": trt,
                    "program": f"{product} 1 pt/A @ R1", "products": product, "timing": "R1", "methods": "foliar",
                    "yield_treated": 100 * gain, "yield_check": 100.0, "yield_treated_n": 4, "yield_check_n": 4,
                    "yield_mse": 25.0, "yield_df": 9.0, "severity_check": 8.0, "severity_treated": 4.0,
                    "severity_source": "tar spot",
                }
            )  # fmt: skip
    return pd.DataFrame(out)


def _export() -> dict[str, pd.DataFrame]:
    d = _rows()
    ids = sorted(set(d["trial_id"]))
    plots = pd.DataFrame(
        [(t, f"{trt}0{r}", str(trt), "Yes" if (t, trt, r) == ("2024_XX_Odd", 3, 1) else np.nan)
         for t in ids for trt in (1, 2, 3) for r in (1, 2)],
        columns=["trial_id", "plot", "trt", "excluded"],
    )  # fmt: skip
    treatments = pd.DataFrame(
        [(t, trt, p) for t in ids for trt, p in (("1", "Nontreated"), ("2", "Additive"), ("3", "Fungo"))],
        columns=["trial_id", "trt", "product"],
    )
    return {
        "plots": plots.assign(exclusion_reason=SECRET, notes=SECRET),
        "treatments": treatments.assign(
            growth_stage=pd.Series(None, dtype=object), notes=f"before cut 2; {SECRET}"
        ),
        "harvests": plots[["trial_id", "plot"]].assign(yield_bu_a="100", notes=SECRET),
        "trials": pd.DataFrame({"trial_id": ids}).assign(contact=SECRET, notes=SECRET, source_files=SECRET),
        "products": pd.DataFrame({"product": list(TYPES), "type": list(TYPES.values()), "notes": SECRET}),
        "ratings": pd.DataFrame({"trial_id": ids, "notes": SECRET}),
    }


@pytest.fixture
def corn(monkeypatch):
    known = ("2023_YY_Known_2", wording.key("as reviewed"))
    monkeypatch.setitem(wording.WITHHELD, known, "said plainly")
    monkeypatch.setattr(D.ingest, "load", lambda crop, build=None: _rows())
    monkeypatch.setattr(
        D.ingest, "read_export", lambda system, data=None: (_export(), {"withheld": WITHHELD})
    )
    monkeypatch.setattr(D, "unit_key", lambda d: d["trial_id"])
    monkeypatch.setattr(
        D,
        "provenance",
        lambda crop: {
            "export": {"system": "x", "exported": "x"},
            "dropped": {SECRET: 3, "excluded plots": 1},
        },
    )


def _anywhere(text: str, tables: dict[str, pd.DataFrame]) -> bool:
    return any(text in t.to_csv() for t in tables.values())


# ── the screened trials ──


def test_the_screen_decides_which_trials_are_left_out(corn):
    why = D.screened_trials("corn", D.export_tables("corn"))
    assert list(why) == ["2024_XX_Odd"]
    assert "80% more than the non-treated check" in why["2024_XX_Odd"]


def test_no_screened_trials_without_negative_controls(corn, monkeypatch):
    d = _rows()
    monkeypatch.setattr(D.ingest, "load", lambda crop, build=None: d[d["products"] == "Fungo"])
    assert D.screened_trials("corn", D.export_tables("corn")) == {}


@pytest.fixture
def chapter(corn, monkeypatch, tmp_path):
    pytest.importorskip("matplotlib")
    from pipeline.summaries import book

    index = tmp_path / "problems.md"
    index.write_text(f"| DI999 | corn | {SECRET} | data, {SECRET} | open ({SECRET}) | C1 {SECRET} |\n")
    problems = D.problems
    monkeypatch.setattr(D, "problems", lambda crop: problems(crop, index))
    return book.Chapter("corn", tmp_path)


def test_a_screened_trial_is_out_of_the_averages_and_marked_in_the_lists(chapter):
    assert "2024_XX_Odd" in chapter.trials.index and "2024_XX_Odd" not in set(chapter.d["trial_id"])
    assert "2024_XX_Odd" not in set(chapter.u["trial_id"])
    chapter.by_year((-10, 100))
    text = "\n".join(chapter.lines)
    assert "| 2024 | 5 | 10 | 2.5 | 2.5 | 50% |" in text  # five trials' 0% and 5%, without the 80%
    assert chapter.head("t", of=chapter.d).subtitle.startswith("Corn: foliar diseases · 10 trials, 2023–2024")
    chapter.lines.clear()
    chapter.extremes()
    chapter.trial_list()
    text = "\n".join(chapter.lines)
    assert "| 2024_XX_Odd ‡ | Additive 1 pt/A @ R1 |" in text
    assert "| 2024_XX_Odd ‡ | 2024 |" in text and "| 2024_XX_T1 | 2024 |" in text
    assert text.count("‡ Left out of every average") == 2


def test_sections_that_average_name_the_screened_trials(chapter):
    chapter.warn_screened("every yield response figure and table")
    assert "## 1 of 11 trials left out of every yield response figure and table" in chapter.lines[0]
    chapter.lines.clear()
    chapter.warn_left_out("the map", chapter.d["trial_id"], "x")  # the rest counts among the averaged trials
    assert chapter.lines == []


# ── the notes ──


def test_the_exports_internal_text_does_not_reach_the_summaries(corn):
    t = D.export_tables("corn")
    assert not _anywhere("SENTINEL", t)
    assert not any(c in x for x in t.values() for c in D.INTERNAL_COLUMNS)
    assert set(t["treatments"]["growth_stage"]) == {"before cut 2"}  # what the summaries need from a note
    x = D.excluded_plots(t)
    assert list(x["why"]) == [wording.EXCLUSION_DEFAULT]
    assert list(x["waiting"]) == [wording.key(SECRET)]


def test_an_unreviewed_note_shows_a_neutral_default_and_is_named_to_the_builder(chapter):
    chapter.quality()
    chapter.trial_list()
    text = "\n".join(chapter.lines)
    assert "SENTINEL" not in text and "cooperator" not in text
    assert wording.EXCLUSION_DEFAULT in text and wording.PROBLEM_DEFAULT in text
    assert f"{wording.ROWS_DEFAULT}: 3" in text
    assert "| data | open | C1 |" in text
    assert len(chapter.unreviewed) == 3
    assert all(wording.key(SECRET) in n for n in chapter.unreviewed)
    assert not any("SENTINEL" in n for n in chapter.unreviewed)


def test_withheld_trials_are_named_with_a_reviewed_reason_or_the_default(corn, tmp_path):
    pytest.importorskip("matplotlib")
    from pipeline.summaries import book

    chapter = book.Chapter("corn", tmp_path)
    chapter.trial_list()
    text = "\n".join(chapter.lines)
    assert "SENTINEL" not in text and "as reviewed" not in text
    assert "Not in this list: 2 trials left out" in text and "2 trials were left out when" in text
    first = "| 2023_YY_Known_2 | 2023 | YY | said plainly |"
    assert f"{first}\n| 2025_ZZ_Gone | 2025 | ZZ | {wording.WITHHELD_DEFAULT} |" in text
    assert chapter.unreviewed == [f"corn: why 2025_ZZ_Gone is withheld (key {wording.key(SECRET)})"]
    assert not set(chapter.withheld["trial_id"]) & set(chapter.trials.index)


def test_a_withheld_trial_that_is_summarised_stops_the_build(chapter):
    chapter.withheld = chapter.withheld.assign(trial_id=["2024_XX_T1", "2025_ZZ_Gone"])
    with pytest.raises(ValueError, match="2024_XX_T1"):
        chapter.not_included()


def test_no_section_without_withheld_trials(chapter):
    chapter.withheld = chapter.withheld.iloc[0:0]
    chapter.trial_list()
    assert "not-included" not in "\n".join(chapter.lines) and "Not in this list" not in "\n".join(
        chapter.lines
    )


def test_a_problem_of_several_crops_is_in_each_ones_chapter_only(tmp_path):
    index = tmp_path / "problems.md"
    cells = ("soybean foliar, corn foliar", "corn and alfalfa", "soybean", "all", "costs")
    index.write_text("".join(f"| DI{900 + i} | {c} | x | data | open | |\n" for i, c in enumerate(cells)))
    found = {crop: list(D.problems(crop, index)["id"]) for crop in D.SYSTEMS}
    assert found == {
        "corn": ["DI900", "DI901", "DI903"],
        "soybean": ["DI902", "DI903"],
        "alfalfa": ["DI901", "DI903"],
        "soybean-foliar": ["DI900", "DI903"],
    }


@pytest.mark.skipif(not D.PROBLEMS.exists(), reason="the problem list is in cpn-trial-data")
def test_every_listed_problem_reaches_a_chapter_or_is_about_costs():
    lines = [line for line in D.PROBLEMS.read_text().splitlines() if line.startswith("| DI")]
    rows = [D._ROW.match(line) for line in lines]
    assert lines and all(rows)
    shown = {i for crop in D.SYSTEMS for i in D.problems(crop)["id"]}
    unlisted = {pid for pid, (_, text) in wording.PROBLEMS.items() if text is None}
    assert unlisted == {"DI35", "DI56"}
    assert {m.group(1) for m in rows if m.group(2).strip() != "costs"} == shown | unlisted


def test_a_copied_trial_is_not_listed(corn, monkeypatch):
    before = set(D.withheld_trials("corn")["trial_id"])
    monkeypatch.setitem(wording.WITHHELD, ("2023_YY_Known_2", wording.key("as reviewed")), None)
    assert before - set(D.withheld_trials("corn")["trial_id"]) == {"2023_YY_Known_2"}
    # an edited reason is looked at again, not left out unseen
    assert wording.withheld("2023_YY_Known_2", "something else")[0] == wording.WITHHELD_DEFAULT


def test_a_wording_holds_only_for_the_note_it_was_written_for(monkeypatch):
    monkeypatch.setitem(wording.PROBLEMS, "DI1", (wording.key("as it was"), "Said plainly"))
    monkeypatch.setitem(wording.EXCLUSIONS, ("t", wording.key("why")), "left out, plainly")
    assert wording.problem("DI1", "as  it was") == ("Said plainly", "")
    assert wording.problem("DI1", "as it is") == (wording.PROBLEM_DEFAULT, wording.key("as it is"))
    assert wording.problem("DI2", "as it was")[0] == wording.PROBLEM_DEFAULT
    assert wording.exclusion("t", "why") == ("left out, plainly", "")
    assert wording.exclusion("u", "why")[0] == wording.EXCLUSION_DEFAULT
    monkeypatch.setitem(wording.WITHHELD, ("t", wording.key("why")), "not included, plainly")
    assert wording.withheld("t", "why") == ("not included, plainly", "")
    assert wording.withheld("t", "why now") == (wording.WITHHELD_DEFAULT, wording.key("why now"))
    assert wording.withheld("u", "why")[0] == wording.WITHHELD_DEFAULT
    assert wording.exclusion("t", math.nan) == (wording.EXCLUSION_DEFAULT, "blank")


def test_status_kind_and_questions_keep_only_their_terms():
    assert wording.status("open (Tallassee withheld)") == "open"
    assert wording.status("worked around (an inference; F6 open)") == "worked around"
    assert wording.status("withheld") == "left out"
    assert wording.status("whatever") == "open"
    assert wording.terms("data, analysis, gossip", wording.KINDS) == "data, analysis"
    assert wording.question_ids("C13–C17, S4 (ask them)") == "C13–C17, S4"


@pytest.mark.skipif(not D.PROBLEMS.exists(), reason="the problem list is in cpn-trial-data")
def test_the_problem_list_is_never_shown_as_written():
    raw = {m.group(1).strip(): m.group(3).strip() for line in D.PROBLEMS.read_text().splitlines()
           if (m := D._ROW.match(line))}  # fmt: skip
    assert raw
    for crop in D.SYSTEMS:
        for r in D.problems(crop).itertuples():
            assert r.problem != raw[r.id]


def test_the_wordings_blame_and_quote_nobody():
    texts = [*wording.EXCLUSIONS.values(), *(t for _, t in wording.PROBLEMS.values()), *wording.ROWS.values()]
    texts += [
        *wording.WITHHELD.values(),
        wording.WITHHELD_DEFAULT,
        wording.EXCLUSION_DEFAULT,
        wording.PROBLEM_DEFAULT,
        wording.ROWS_DEFAULT,
    ]
    for t in filter(None, texts):  # None: not shown
        low = t.lower()
        assert not any(
            w in low for w in ("cooperator", "coordinator", "maintainer", "analyst", "mess", "error")
        )
        assert not set(t) & set('"“”')  # no quotation
