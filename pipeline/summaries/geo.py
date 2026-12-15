"""Trial sites on a map, for the trial summaries: where each trial was, from its place or county name.

The exports carry no coordinates (their latitude and longitude are empty), so a trial is placed from its
names, in this order: its `location` as a Census place in its state, its `county` as a county (a trailing
digit dropped: 'Cass1'), its `county` as a place (some trials have the town there: 'Milan', 'Perkins'), its
`location` as a county, its `location` without a leading compass word ('North Waupaca'). A location that is a
county's name, with no county given, is taken as the county ('Tippecanoe'). Names match after lower-casing and dropping punctuation, else by a close spelling
(`difflib`, ratio ≥ `CUTOFF`: 'Tippacanoe', 'Shwanee'). Ontario has no Census gazetteer: its places are in
`CANADA`. A trial none of these finds is left off the map and counted.

The reference files in `pipeline/summaries/geo/` are committed, built once by

    uv run python -m pipeline.summaries.geo fetch DIR

from the downloads below (DIR holds them; nothing here touches the network):

- `outlines.json`: state and province outlines from Natural Earth's 1:50m admin-1 states and provinces
  (public domain), the United States and Canada, clipped to `BOX` and rounded to 0.01°.
- `counties.csv.gz`, `places.csv.gz`: the US Census Bureau's 2023 Gazetteer files for counties and places
  (public domain): state, name without its legal suffix ('County', 'Parish', 'city', 'CDP' …), and the
  internal point's latitude and longitude, rounded to 0.01°.

Coordinates are drawn on an Albers equal-area conic projection for the conterminous US (`albers`).
"""

from __future__ import annotations

import difflib
import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

GEO = Path(__file__).resolve().parent / "geo"
DOWNLOADS = {
    "ne_50m_admin_1_states_provinces_lakes.geojson": "https://raw.githubusercontent.com/nvkelso/"
    "natural-earth-vector/master/geojson/ne_50m_admin_1_states_provinces_lakes.geojson",
    "2023_Gaz_counties_national.txt": "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
    "2023_Gazetteer/2023_Gaz_counties_national.zip (unzipped)",
    "2023_Gaz_place_national.txt": "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
    "2023_Gazetteer/2023_Gaz_place_national.zip (unzipped)",
}
BOX = (
    -125.0,
    24.0,
    -66.0,
    50.0,
)  # lon min, lat min, lon max, lat max: the conterminous US and southern Canada
CUTOFF = 0.85
CANADA = {  # (province, name) → (lat, lon): Ontario's trial sites, from the municipality's centre
    ("ON", "ridgetown"): (42.44, -81.89),
    ("ON", "chatham kent"): (42.40, -82.18),
}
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


# ── building the reference files ──


def _gazetteer(path: Path) -> pd.DataFrame:
    g = pd.read_csv(path, sep="\t", dtype=str, encoding="latin-1")
    g.columns = [c.strip() for c in g.columns]
    return pd.DataFrame(
        {
            "state": g["USPS"],
            "name": [_SUFFIX.sub("", n.strip()) for n in g["NAME"]],
            "lat": pd.to_numeric(g["INTPTLAT"]).round(2),
            "lon": pd.to_numeric(g["INTPTLONG"].str.strip()).round(2),
        }
    )


def _ring(coords: list, box: tuple[float, float, float, float]) -> list | None:
    a = np.round(np.asarray(coords, float), 2)
    lo, la = a[:, 0], a[:, 1]
    if lo.max() < box[0] or lo.min() > box[2] or la.max() < box[1] or la.min() > box[3]:
        return None
    keep = np.r_[True, np.any(np.diff(a, axis=0) != 0, axis=1)]  # drop repeats left by the rounding
    a = a[keep]
    return a.tolist() if len(a) >= 4 else None


def fetch(src: Path, out: Path = GEO) -> None:
    out.mkdir(parents=True, exist_ok=True)
    ne = json.loads((src / "ne_50m_admin_1_states_provinces_lakes.geojson").read_text())
    shapes = []
    for f in ne["features"]:
        p = f["properties"]
        if p.get("admin") not in ("United States of America", "Canada"):
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        rings = [r for poly in polys if (r := _ring(poly[0], BOX))]  # outer rings: outlines only
        if rings:
            code = str(p.get("postal") or p.get("iso_3166_2", "")).split("-")[-1]
            shapes.append({"code": code, "name": p["name"], "country": p["admin"], "rings": rings})
    (out / "outlines.json").write_text(json.dumps(shapes, separators=(",", ":")) + "\n")
    for name, file in (
        ("counties", "2023_Gaz_counties_national.txt"),
        ("places", "2023_Gaz_place_national.txt"),
    ):
        with gzip.open(out / f"{name}.csv.gz", "wt", compresslevel=9) as fh:
            _gazetteer(src / file).to_csv(fh, index=False)


# ── reading them ──


def outlines(path: Path = GEO / "outlines.json") -> list[dict]:
    return json.loads(path.read_text())


def gazetteer(kind: str, path: Path = GEO) -> pd.DataFrame:
    g = pd.read_csv(path / f"{kind}.csv.gz", dtype={"state": str, "name": str})
    return g.assign(key=g["name"].map(norm))


class Locator:
    """Name → (lat, lon) within a state, from the gazetteers (`gazetteer`) and `CANADA`."""

    def __init__(self, counties: pd.DataFrame, places: pd.DataFrame):
        self.tables = {}
        for kind, g in (("county", counties), ("place", places)):
            # several places can share a name in a state (a city and a CDP): the first is kept
            g = g.drop_duplicates(["state", "key"])
            self.tables[kind] = {
                s: dict(zip(d["key"], zip(d["lat"], d["lon"], strict=True), strict=True))
                for s, d in g.groupby("state")
            }

    def find(self, kind: str, state: str, name: object) -> tuple[float, float] | None:
        key = norm(name)
        if not key:
            return None
        if (state, key) in CANADA:
            return CANADA[(state, key)]
        table = self.tables[kind].get(state, {})
        if key in table:
            return table[key]
        close = difflib.get_close_matches(key, table, n=1, cutoff=CUTOFF)
        return table[close[0]] if close else None

    def locate(self, trial: pd.Series) -> tuple[float, float, str] | tuple[None, None, None]:
        state, county, location = trial["state"], trial.get("county"), trial.get("location")
        county_plain = re.sub(r"\d+$", "", county) if isinstance(county, str) else county
        if not norm(county) and norm(location) in self.tables["county"].get(state, {}):
            # a county's name in the location column, with no county given: the county ('Tippecanoe',
            # not the town of that name in another county)
            hit = self.tables["county"][state][norm(location)]
            return hit[0], hit[1], "location column as a county"
        unprefixed = (
            re.sub(r"^(north|south|east|west)\s+", "", location, flags=re.I)
            if isinstance(location, str)
            else None
        )
        for kind, name, how in (
            ("place", location, "place"),
            ("county", county_plain, "county"),
            ("place", county_plain, "county column as a place"),
            ("county", location, "location column as a county"),
            ("place", unprefixed, "place, without its compass word"),
        ):
            hit = self.find(kind, state, name)
            if hit:
                return hit[0], hit[1], how
        return None, None, None


def locate(trials: pd.DataFrame, locator: Locator | None = None) -> pd.DataFrame:
    """Per trial: trial_id, state, lat, lon, how (which name placed it; missing when none did)."""
    loc = locator or Locator(gazetteer("counties"), gazetteer("places"))
    found = [loc.locate(r) for _, r in trials.iterrows()]
    return pd.DataFrame(
        {
            "trial_id": trials["trial_id"].to_numpy(),
            "state": trials["state"].to_numpy(),
            "lat": [f[0] for f in found],
            "lon": [f[1] for f in found],
            "how": [f[2] for f in found],
        }
    )


def albers(lon: np.ndarray, lat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Albers equal-area conic on a sphere, the conterminous US parameters (standard parallels 29.5° and
    45.5° N, origin 23° N 96° W), in units of the earth's radius."""
    p1, p2, p0, l0 = np.radians([29.5, 45.5, 23.0, -96.0])
    n = (np.sin(p1) + np.sin(p2)) / 2
    c = np.cos(p1) ** 2 + 2 * n * np.sin(p1)
    rho0 = np.sqrt(c - 2 * n * np.sin(p0)) / n
    phi, lam = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    rho = np.sqrt(c - 2 * n * np.sin(phi)) / n
    theta = n * (lam - l0)
    return rho * np.sin(theta), rho0 - rho * np.cos(theta)


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "fetch":
        print(__doc__)
        return 2
    fetch(Path(argv[1]))
    for f in sorted(GEO.iterdir()):
        print(f"{f.relative_to(GEO.parents[2])}: {f.stat().st_size / 1024:.0f} KiB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
