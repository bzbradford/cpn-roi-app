"""fit.json's record of how the published form was chosen."""

from types import SimpleNamespace

from pipeline.fit.report import chosen_by


def test_chosen_by_the_rule():
    assert chosen_by(SimpleNamespace(notes=["something else"]), "the rule") == "the rule"


def test_chosen_by_the_maintainer_names_the_rule_it_overrides():
    note = "Chosen by the maintainer (the rule picks linear): averted_10. Judged tolerable."
    got = chosen_by(SimpleNamespace(notes=[note]), "the rule")
    assert got.startswith(note)
    assert got.endswith("The rule it overrides: the rule")
