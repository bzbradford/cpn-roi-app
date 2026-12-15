"""County and nearest-town names against the Census gazetteers (small tables here; one test reads the
committed files)."""

import pytest

from curation import places

COUNTIES = {
    "KS": {"shawnee": ("Shawnee", 39.04, -95.76)},
    "ND": {"cass": ("Cass", 46.93, -97.25)},
    "IN": {"tippecanoe": ("Tippecanoe", 40.39, -86.89)},
    "OK": {"payne": ("Payne", 36.08, -96.98), "tulsa": ("Tulsa", 36.12, -95.94)},
    "TN": {"gibson": ("Gibson", 35.99, -88.93)},
    "MN": {"olmsted": ("Olmsted", 44.00, -92.40)},
}
PLACES = {
    "IN": {"west lafayette": ("West Lafayette", 40.44, -86.92), "tippecanoe": ("Tippecanoe", 41.21, -86.11)},
    "OK": {"perkins": ("Perkins", 35.98, -97.03), "bixby": ("Bixby", 35.95, -95.88)},
    "TN": {"milan": ("Milan", 35.91, -88.75)},
    "MN": {"stewartville": ("Stewartville", 43.86, -92.49)},
}


def check(state, county, location):
    return places.check(state, county, location, COUNTIES, PLACES)


def test_matching_names_pass():
    assert check("IN", "Tippecanoe County", "West Lafayette") == []
    assert check("OK", "Tulsa", "Bixby") == []


@pytest.mark.parametrize(
    ("state", "county", "location", "column", "says"),
    [
        ("KS", "Shwanee", None, "County", "Shawnee?"),
        ("ND", "Cass2", None, "County", "with a number added"),
        ("TN", "Milan", None, "County", "a town in TN, not a county"),
        ("OK", "Payne", "Payne", "Nearest town", "a county in OK, not a town"),
        ("MN", None, "Stewertville", "Nearest town", "Stewartville?"),
        ("IN", None, "Felt Farm", "Nearest town", "belongs in Site"),
        ("OK", "Tulsa", "Perkins", "Nearest town", "km from the centre of Tulsa"),
    ],
)
def test_names_to_look_at(state, county, location, column, says):
    got = check(state, county, location)
    assert len(got) == 1
    assert got[0][0] == column and says in got[0][1]


def test_no_gazetteer_no_warning():
    assert check("ON", "Chatham-Kent", "Ridgetown") == []
    assert check(None, "x", "y") == []


def test_norm():
    assert places.norm("St. Clair County") == "st clair"
    assert places.norm("Lewiston-Woodville") == "lewiston woodville"


def test_committed_gazetteers():
    assert places.check("IA", "Story", "Ames") == []
    assert places.km((40.0, -90.0), (41.0, -90.0)) == pytest.approx(111.2, abs=0.5)
