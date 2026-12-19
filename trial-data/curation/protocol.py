"""A trial's treatments against its protocol: the treatment code a cooperator recorded → the protocol's program,
compared with what the plot records (products, rates, timings). Crop-independent; each system's readers are in
its adapters and its check (soybean foliar: `checks/soybean_foliar_protocol.py`).

A product written in a code's place is compared with the protocol's product for that code (`compare`), each name
read by the system's `resolve` (name as written → product in the product list, or None):

- **match**: the same product, written the same way (but for case and spacing);
- **name variant**: the same product written otherwise ('Delaro complete', 'Generic Quite'), or a name the list
  doesn't know that is a short form of the protocol's ('Quilt' in 'Generic Quilt');
- **same active ingredients**: another product with the protocol product's active ingredients (schema/
  ingredients.csv) and no concentration known to differ: a generic or brand of it (Quilt Xcel or Tigris
  Azoxyprop in the generic Quilt's code);
- **same actives, other concentration**: the same active ingredients at concentrations the list gives as
  different (OxiDate 5.0 for OxiDate 2.0): another formulation, not the protocol's product;
- **unknown**: a product without ingredients in the list (not reported as a match);
- **substitution**: different active ingredients (Miravis Top for Delaro Complete), or a check for a product.

The rule the adapters apply (`is_protocol_product`, the maintainer, 2026-12-18): where the cooperator recorded the
protocol's code and the plot's product is the protocol's (match, name variant) or has its active ingredients,
the treatment is the protocol's product; anything else stays as written, and so does a plot without a code.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from functools import cache

from curation.adapters.common import clean_value, parse_rates
from curation.schema import SCHEMA_DIR

KINDS = (
    "match",
    "name variant",
    "same active ingredients",
    "same actives, other concentration",
    "unknown",
    "substitution",
)
NO_CODE = "no code"
NOT_IN_PROTOCOL = "code not in the protocol"
SAME = ("match", "name variant", "same active ingredients")  # the protocol's product, by the rule
CHECK_NAMES = {
    "control",
    "check",
    "non-treated",
    "nontreated",
    "non-treated control",
    "nontreated check",
    "nontreated control",
    "untreated",
    "untreated check",
    "utc",
    "ntc",
    "none",
    "na",
    "n/a",
}
STAGE = re.compile(r"R\d+(?:\.\d+)?|V\d+|VE|VC|2x0|2x2", re.IGNORECASE)

Resolve = Callable[[str], str | None]


@dataclass(frozen=True)
class Item:
    """One product in one application: the name, rate and timing as written (unit None for a bare number)."""

    name: str
    rate: float | None = None
    unit: str | None = None
    stage: str | None = None


Program = tuple[Item, ...]  # () is the untreated check


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def is_check(name: object) -> bool:
    return clean_value(name) is None or norm(str(name)) in CHECK_NAMES


def stages_of(text: object) -> list[str | None]:
    """'R3 fb R5', 'R3+R5', 'R3 and R5', 'R3R5' → ['R3', 'R5']; blank → [None]."""
    text = clean_value(text)
    if text is None:
        return [None]
    found = [s.upper() if s[0] in "rRvV" else s for s in STAGE.findall(str(text))]
    return found or [str(text).strip()]


NAME_RATE = re.compile(r"^(.*?[A-Za-z].*?)\s+(\d+(?:\.\d+)?)$")  # SD 2025: 'Delaro Complete 8'


def program(
    name: object, rate: object, stage: object, resolve: Resolve | None = None
) -> tuple[Program, list[str]]:
    """A treatment as one row of a sheet gives it (products 'A + B', applications 'A fb B', rates '36+4+20' or
    '12 fl oz/A + 1.33 lbs/A', timings 'R3 fb R5') → its program, and notes on what was read from where."""
    notes: list[str] = []
    if is_check(name):
        return (), notes
    apps = [a for a in re.split(r"\s+fb\s+", str(name).strip(), flags=re.IGNORECASE) if a.strip()]
    products = [
        [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\s*[+/]\s*", a) if p.strip()] for a in apps
    ]
    if isinstance(rate, datetime | date):  # '4/20' read as a date by the spreadsheet (SD 2024)
        notes.append(f"rate a date ({rate:%m/%d}: '{rate.month}/{rate.day}' as written?): left out")
        rates: list[tuple[float, str | None]] | None = []
    else:
        rates = parse_rates(rate) if clean_value(rate) is not None else []
    if len(apps) == 1 and len(products[0]) == 1 and (m := NAME_RATE.match(products[0][0])):
        # A rate written into the name (SD 2025: 'Delaro Complete 8'), where the name without it is a product
        # (and the name with it isn't: 'Oxidate 2.0') and the rate column is blank or says the same.
        same = not rates or (rates is not None and len(rates) == 1 and rates[0][0] == float(m[2]))
        if same and (resolve is None or (resolve(products[0][0]) is None and resolve(m[1]) is not None)):
            products, rates = [[m[1]]], rates or [(float(m[2]), None)]
            notes.append(f"rate written in the name: '{name}'")
    stages = stages_of(stage)
    if len(apps) == len(stages):
        by_app = list(zip(products, stages, strict=True))
    elif len(apps) == 1:
        by_app = [(products[0], s) for s in stages]
    else:
        by_app = [(p, stages[0] if len(stages) == 1 else None) for p in products]
    items = [(p, s) for ps, s in by_app for p in ps]
    if rates is None:
        notes.append(f"rate unreadable: '{rate}'")
        rates = []
    if len(rates) == len(items):
        values = rates
    elif len(rates) == len(by_app[0][0]) and all(ps == by_app[0][0] for ps, _ in by_app):
        values = rates * len(by_app)
    elif len(rates) == 1:
        values = rates * len(items)
    else:
        if rates:
            notes.append(f"rates '{rate}' don't match the products '{name}': left out")
        values = [(None, None)] * len(items)
    return tuple(Item(p, v, u, s) for (p, s), (v, u) in zip(items, values, strict=True)), notes


# ── Ingredients ──


@cache
def ingredients() -> dict[str, dict[str, float | None]]:
    """Product → {active ingredient: concentration % or None}, from schema/ingredients.csv."""
    out: dict[str, dict[str, float | None]] = {}
    with (SCHEMA_DIR / "ingredients.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            conc = float(r["concentration_pct"]) if r["concentration_pct"].strip() else None
            out.setdefault(r["product"], {})[r["active_ingredient"]] = conc
    return out


def short_name(written: str, protocol: str) -> bool:
    """'Quilt' is a short form of 'Generic Quilt (Tigris Azoxyprop)': its words run in order in the other's."""
    a = re.findall(r"[a-z0-9.]+", written.lower())
    b = re.findall(r"[a-z0-9.]+", protocol.lower())
    return bool(a) and len(a) < len(b) and any(b[i : i + len(a)] == a for i in range(len(b) - len(a) + 1))


def compare(written: str, protocol: str, resolve: Resolve) -> str:
    """A product as written against the protocol's product for its code: one of `KINDS` (module docstring)."""
    rw, rp = resolve(written), resolve(protocol)
    if rw is not None and rw == rp:
        return "match" if norm(written) == norm(protocol) else "name variant"
    if rw is None and rp is not None and short_name(written, protocol):
        return "name variant"
    aw, ap = ingredients().get(rw or ""), ingredients().get(rp or "")
    if not aw or not ap:
        return "unknown"
    if set(aw) != set(ap):
        return "substitution"
    if any(aw[k] is not None and ap[k] is not None and abs(aw[k] - ap[k]) > 0.05 for k in aw):
        return "same actives, other concentration"
    return "same active ingredients"


def is_protocol_product(written: str, protocol: str, resolve: Resolve) -> bool:
    """The rule: a product in a protocol code's place is the protocol's product when `compare` finds it the same
    product, a name variant or the same active ingredients."""
    return compare(written, protocol, resolve) in SAME


# ── Rates and timings ──

TO_FL_OZ = {None: 1.0, "fl oz/A": 1.0, "pt/A": 16.0, "qt/A": 32.0, "gal/A": 128.0}


def same_rate(a: Item, b: Item) -> bool | None:
    """Whether two rates agree (None when either is missing): the same number (NC's 'Badge' 1.5 for the
    protocol's '1.5 pts'; a bare number's unit is often a guess), or the same amount once in fl oz/A (24 for
    1.5 pt/A; a bare number read as fl oz/A)."""
    if a.rate is None or b.rate is None:
        return None
    if abs(a.rate - b.rate) < 1e-6:
        return True
    if a.unit == b.unit:
        return False
    if a.unit in TO_FL_OZ and b.unit in TO_FL_OZ:
        return abs(a.rate * TO_FL_OZ[a.unit] - b.rate * TO_FL_OZ[b.unit]) < 0.01
    return False


def stages(prog: Program) -> tuple[str, ...]:
    return tuple(dict.fromkeys(i.stage for i in prog if i.stage is not None))


def products(prog: Program) -> list[str]:
    return list(dict.fromkeys(i.name for i in prog))


# ── A plot against its code ──


@dataclass(frozen=True)
class Finding:
    kind: str  # one of KINDS, NO_CODE or NOT_IN_PROTOCOL
    rate_differs: bool = False
    timing_differs: bool = False
    pairs: tuple[tuple[str, str, str], ...] = ()  # (as written, the protocol's, kind) per product
    other_code: int | None = None  # the protocol's code whose program the plot's is, when not its own code


def worst(kinds: list[str]) -> str:
    return max(kinds, key=KINDS.index) if kinds else "match"


def same_program(a: Program, b: Program, resolve: Resolve) -> bool:
    """The same products (by the rule) at the same timings."""
    if not a or not b:
        return not a and not b
    pa, pb = products(a), products(b)
    return (
        len(pa) == len(pb)
        and all(is_protocol_product(x, y, resolve) for x, y in zip(pa, pb, strict=True))
        and (not stages(a) or not stages(b) or stages(a) == stages(b))
    )


def code_for(prog: Program, protocol: dict[int, Program], resolve: Resolve) -> int | None:
    """The protocol's code whose program this is (products by the rule, timings): the one whose products are
    the closest (the same product before the same active ingredients: Quilt Xcel is the master list's Quilt
    Xcel, not its generic Quilt), if exactly one."""
    codes = [c for c, p in protocol.items() if same_program(prog, p, resolve)]
    if len(codes) <= 1:
        return codes[0] if codes else None

    def distance(code: int) -> int:
        pairs = zip(products(prog), products(protocol[code]), strict=True)
        return max((KINDS.index(compare(a, b, resolve)) for a, b in pairs), default=0)

    best = min(distance(c) for c in codes)
    closest = [c for c in codes if distance(c) == best]
    return closest[0] if len(closest) == 1 else None


def classify(prog: Program, code: int | None, protocol: dict[int, Program], resolve: Resolve) -> Finding:
    """A plot's program against the protocol's program for the code it records."""
    if code is None or code not in protocol:
        other = code_for(prog, protocol, resolve)
        return Finding(NO_CODE if code is None else NOT_IN_PROTOCOL, other_code=other)
    want = protocol[code]
    if not prog or not want:
        kind = "match" if not prog and not want else "substitution"
        written = ", ".join(products(prog)) or "untreated"
        pairs = () if kind == "match" else ((written, ", ".join(products(want)) or "untreated", kind),)
        other = None if kind == "match" else code_for(prog, protocol, resolve)
        return Finding(kind, pairs=pairs, other_code=other)
    pw, pp = products(prog), products(want)
    if len(pw) == len(pp):
        pairs = tuple((w, p, compare(w, p, resolve)) for w, p in zip(pw, pp, strict=True))
    else:  # a product added or left out: each written one against the protocol's it is closest to
        closest = [(w, min(pp, key=lambda p, w=w: KINDS.index(compare(w, p, resolve)))) for w in pw]
        pairs = (
            *((w, best, compare(w, best, resolve)) for w, best in closest),
            ("(products)", " + ".join(pp), "substitution"),
        )
    kind = worst([k for *_, k in pairs])
    rate = any(
        same_rate(a, b) is False
        for w, p, _ in pairs
        for a in [next((i for i in prog if i.name == w), None)]
        for b in [next((i for i in want if i.name == p), None)]
        if a is not None and b is not None
    )
    timing = bool(stages(prog)) and stages(prog) != stages(want)
    other = code_for(prog, protocol, resolve) if kind not in SAME or timing else None
    return Finding(kind, rate, timing, pairs, other if other != code else None)
