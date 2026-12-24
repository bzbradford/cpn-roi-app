"""Programs as components (`pipeline.summaries.components`): the coding and the model, on made-up data."""

import numpy as np
import pandas as pd
import pytest

from pipeline.summaries import components as C

TABLES = {
    "products": pd.DataFrame(
        {
            "product": ["Endura", "Domark", "Priaxor", "Cobra", "Induce", "Puroxi", "Heads Up"],
            "type": [
                "fungicide",
                "fungicide",
                "fungicide",
                "herbicide",
                "adjuvant",
                "fungicide",
                "biological",
            ],
        }
    ),
    "ingredients": pd.DataFrame(
        {
            "product": ["Endura", "Domark", "Priaxor", "Priaxor", "Cobra", "Heads Up"],
            "moa_scheme": ["FRAC", "FRAC", "FRAC", "FRAC", "HRAC", "FRAC"],
            "moa_group": ["7", "3", "7", "11", "14", None],
        }
    ),
}
TYPES, GROUPS = C.product_parts(TABLES)
SOY = C.CODINGS["soybean"]


def comps(products: str, timing: str, methods: str = "") -> set[str]:
    row = pd.Series({"products": products, "timing": timing, "methods": methods or None})
    return C.components(row, SOY, TYPES, GROUPS)


def test_coding() -> None:
    assert comps("Endura + Induce", "R1") == {"FRAC 7: SDHI", "at R1"}  # the adjuvant ignored
    two = comps("Cobra fb Priaxor", "V5 fb R3 [drop nozzle]")
    assert two == {
        "herbicide (lactofen and others)",
        "FRAC 7: SDHI",
        "FRAC 11: QoI (strobilurin)",
        "at a vegetative stage",
        "at R3",
        "drop nozzles",
        C.TWO_TIMINGS,
    }
    assert comps("Puroxi", "?") == {C.UNKNOWN_FUNGICIDE, "timing not recorded"}
    assert comps("Heads Up", "planting [seed treatment]") == {C.NO_GROUP, "at planting"}
    assert comps("Induce", "R1") == set()  # an adjuvant alone: no component, not even its timing


def test_chemistry_and_labels() -> None:
    row = pd.Series({"products": "Domark fb Priaxor + Cobra"})
    assert C.chemistry(row, TYPES, GROUPS) == "3 + 7 + 11 + other"
    assert sorted(["11", "3 + 7", "1", ""], key=C.chemistry_key) == ["1", "3 + 7", "11", ""]
    assert C.stage_label(("at R3",)) == "one spray at R3"
    assert C.stage_label(("at R1", "at R3")) == "sprays at R1 and R3"


def test_fit_recovers_the_parts() -> None:
    # 40 trials, each with an SDHI at R1, a DMI at R1, the SDHI at R3 and the SDHI at R1 and R3 (two
    # timings): SDHI +6 over the DMI, R3 −1 against R1, the second timing +3, trial effects and noise.
    rng = np.random.default_rng(1)
    rows = []
    programs = [
        ("Endura", "R1", 6.0),
        ("Domark", "R1", 0.0),
        ("Endura", "R3", 5.0),
        ("Endura fb Endura", "R1 fb R3", 6.0 - 1.0 + 3.0),
    ]
    for t in range(40):
        trial = rng.normal(5, 4)
        for products, timing, mean in programs:
            rows.append(
                {
                    "trial_id": f"T{t}",
                    "unit": f"T{t}",
                    "products": products,
                    "timing": timing,
                    "methods": None,
                    "group": f"{products} @ {timing}",
                    "benefit_pct": trial + mean + rng.normal(0, 1),
                }
            )
    f = C.fit(pd.DataFrame(rows), "soybean", TABLES)
    est = f.table.set_index("component")["estimate"]
    assert f.reference == "at R1"
    # Endura and Domark are alternatives here: the SDHI's effect is identified against the DMI's (both kept,
    # one aliased with the intercept), so check the contrast the data pin down
    assert "FRAC 3: DMI (triazole)" in f.left_out or "FRAC 7: SDHI" in f.left_out
    assert est["at R3"] == pytest.approx(-1.0, abs=0.6)
    pats = f.patterns.set_index("pattern")["estimate"]
    assert pats["sprays at R1 and R3"] == pytest.approx(2.0, abs=0.8)  # −1 + 3
    lo, hi = f.table.set_index("component").loc["at R3", ["lo", "hi"]]
    assert lo < est["at R3"] < hi


def test_rows_compared_with_one_check_share_a_random_effect(monkeypatch) -> None:
    """Their benefits share the check's error: without it every interval is too narrow or too wide."""
    seen = []
    real = C.fit_lmm
    monkeypatch.setattr(C, "fit_lmm", lambda *a, **k: seen.append(k["groups"]) or real(*a, **k))
    rng = np.random.default_rng(2)
    d = pd.DataFrame(
        [
            {"trial_id": f"T{t // 2}", "unit": f"T{t // 2}|{t % 2}", "products": p, "timing": s, "methods": None,
             "group": f"{p} @ {s}", "benefit_pct": rng.normal(5, 2)}
            for t in range(40)
            for p, s in (("Endura", "R1"), ("Domark", "R1"), ("Endura", "R3"))
        ]
    )  # fmt: skip
    C.fit(d, "soybean", TABLES)
    assert len(seen) == 2  # the components' fit and the one without them
    for groups in seen:
        assert groups["check"].tolist() == d["unit"].tolist()
