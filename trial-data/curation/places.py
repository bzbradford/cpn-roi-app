"""County and nearest-town names checked against the US Census Bureau's 2023 Gazetteer files.

The validator calls `check` on each workbook's Trial sheet; its findings are warnings (a name to look at),
never errors: the gazetteer has no Canadian provinces, and a station name in the town field may be
deliberate. For a US state:

- **County** must be one of the state's counties (or parishes, boroughs, independent cities) by name. Else
  the warning names a close spelling ('Shwanee' → Shawnee), says when a trailing digit was added ('Cass2'),
  or when the name is a town rather than a county ('Milan').
- **Nearest town** should be a Census place in the state (an incorporated place or a census-designated
  place). Else the warning names a close spelling ('Stewertville' → Stewartville), says when the name is a
  county's ('Tippecanoe'), or that it is not a place (a farm or station name belongs in Site).
- **Both:** a town more than `FAR_KM` from its county's centre suggests the two don't belong together
  (swapped, or the wrong county).

Names match after lower-casing and dropping legal suffixes ('County', 'city', 'CDP' …) and punctuation.
The reference files in `schema/places/` are the gazetteers' state, name and internal point, rounded to
0.01° (public domain; downloaded 2026-12-14 from
https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2023_Gazetteer/, files
2023_Gaz_counties_national.zip and 2023_Gaz_place_national.zip). The ROI repo keeps the same two files for
its trial maps.
"""

from __future__ import annotations

import csv
import difflib
import gzip
import math
import re
from functools import cache
from pathlib import Path

PLACES = Path(__file__).resolve().parent / "schema" / "places"
CUTOFF = 0.85  # difflib ratio for "did you mean"
FAR_KM = 80.0  # a town this far from its county's centre is probably not in it
_SUFFIX = re.compile(
    r"\s+(county|parish|borough|census area|municipality|city and borough|city|town|village|cdp|"
    r"township|urban county|consolidated government|unified government|metropolitan government)"
    r"(\s+\(balance\))?$",
    re.IGNORECASE,
)


def norm(name: object) -> str:
    """A name for matching: lower case, legal suffix and punctuation dropped, hyphens as spaces."""
    if not isinstance(name, str):
        return ""
    s = _SUFFIX.sub("", name.strip())
    s = s.lower().replace("-", " ").replace("saint ", "st ")
    s = re.sub(r"[^a-z0-9 ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


Table = dict[str, dict[str, tuple[str, float, float]]]  # state → key → (name, lat, lon)


@cache
def gazetteer(kind: str, path: Path = PLACES) -> Table:
    """kind 'counties' or 'places': per state, normalized name → (name, lat, lon); a name repeated in a
    state (a city and a CDP) keeps its first row."""
    out: Table = {}
    with gzip.open(path / f"{kind}.csv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out.setdefault(r["state"], {}).setdefault(
                norm(r["name"]), (r["name"], float(r["lat"]), float(r["lon"]))
            )
    return out


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance between two (lat, lon) points."""
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dl, dp = math.radians(b[1] - a[1]), p2 - p1
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def _close(key: str, table: dict[str, tuple[str, float, float]]) -> str | None:
    hit = difflib.get_close_matches(key, table, n=1, cutoff=CUTOFF)
    return table[hit[0]][0] if hit else None


def check(
    state: object,
    county: object,
    location: object,
    counties: Table | None = None,
    places: Table | None = None,
) -> list[tuple[str, str]]:
    """(column label, message) for each name to look at; [] when both match or the state has no gazetteer."""
    counties = gazetteer("counties") if counties is None else counties
    places = gazetteer("places") if places is None else places
    if not isinstance(state, str) or state not in counties:
        return []
    cs, ps = counties[state], places.get(state, {})
    out: list[tuple[str, str]] = []
    ck, lk = norm(county), norm(location)
    if ck and ck not in cs:
        plain = re.sub(r"\s*\d+$", "", ck)
        if plain in cs:
            msg = f"'{county}' is not a county in {state}: {cs[plain][0]} with a number added?"
        elif ck in ps:
            msg = f"'{county}' is a town in {state}, not a county: the county it is in?"
        elif hint := _close(ck, cs):
            msg = f"'{county}' is not a county in {state}: {hint}?"
        else:
            msg = f"'{county}' is not a county in {state} (Census gazetteer)"
        out.append(("County", msg))
    if lk and lk not in ps:
        if lk in cs:
            msg = f"'{location}' is a county in {state}, not a town: the nearest town?"
        elif hint := _close(lk, ps):
            msg = f"'{location}' is not a town in {state}: {hint}?"
        else:
            msg = f"'{location}' is not a Census place in {state}: a farm or station name belongs in Site"
        out.append(("Nearest town", msg))
    if ck in cs and lk in ps:
        name, *c = cs[ck]
        d = km((c[0], c[1]), ps[lk][1:])
        if d > FAR_KM:
            out.append(
                (
                    "Nearest town",
                    f"'{location}' is {d:.0f} km from the centre of {name}: county and town don't go "
                    "together (swapped, or another county)?",
                )
            )
    return out
