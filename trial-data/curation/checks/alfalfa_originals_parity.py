"""Clean alfalfa trials vs the research station's own workbooks (raw/originals/).

    uv run python -m curation.checks.alfalfa_originals_parity

The upload sheets the trials were curated from (raw/upload-tool-2024-11/) were typed from these workbooks.
For each clean trial with an original, every harvest's dry matter yield must be one of the original's
yields for that cut (to 7 decimals): the 2016–2020 workbooks' plot sheets ('Harvest #N …',
'Crop #N …', 'Crop #N Data for SAS'), and the station's 2011–2014 compiled sheet (a sheet per site-year).
2014 Arlington (14219) and the 2015 trials have no original; 2017 and 2018 Arlington Priaxor have none
with yields (the 2018 workbook's map gives first-cut yields of another measure, DI49).
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

DATA = Path(__file__).resolve().parent.parent.parent / "data" / "alfalfa-foliar"
ORIGINALS = DATA / "raw/originals"
PLOT_WORKBOOKS = {
    "16212_Arl": "16212_reduced-lignin.xlsx",
    "16213_Arl": "16213_foliar.xlsx",
    "17218_ArlBayer": "17218_bayer.xlsx",
    "17219_ArlKoch": "17219_koch.xlsx",
    "17220_Arl": "17220_reduced-lignin.xlsx",
    "17221_ArlDup": "17221_dupont.xlsx",
    "18224_Arl": "18224_dupont.xlsx",
    "19208_Arl": "19208_long-term-strips.xlsx",
    "20260_Arl": "20260_long-term-strips.xlsx",
}
COMPILED = "2011-2014_compiled.xlsx"
COMPILED_SHEETS = {
    "11_Arl": "Arlington 2011",
    "11_Mon": "Monroe 2011",
    "12_Arl": "Arlington 2012",
    "12_ArlSyn": "Syngenta 2012",
    "12_Tom": "Tomah 2012",
    "12_Wau": "Waupaca 2012",
    "13_Arl": "Arlington 2013",
    "13_ArlDuP": "DuPont 2013",
    "13_Mon": "Monroe 2013",
    "13_Wau": "Waupaca 2013",
    "14_Nwaup": "N Waupaca 2014",
    "14_Swaup": "S Waupaca 2014",
}


ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4}


def key(v: float) -> float:
    return round(float(v), 7)  # the sheets' yields agree to 1e-9; 7 decimals absorb float noise


def sheet_cut(title: str) -> int | None:
    """'Harvest #2 30-day Data', 'Crop #3 Disease and Yield', 'Crop 1 short …', 'Third Long …' → the cut."""
    t = title.lower()
    if "quality" in t:
        return None
    if m := re.match(r"(?:harvest|crop) #?(\d)", t):
        return int(m[1])
    return next((n for word, n in ORDINALS.items() if t.startswith(word)), None)


def plot_yields(path: Path) -> dict[int, set[float]]:
    """{cut: yields} from every sheet named for a harvest with a yield-per-acre column (its header in the
    first three rows)."""
    out: dict[int, set[float]] = defaultdict(set)
    wb = load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        cut = sheet_cut(ws.title)
        if cut is None:
            continue
        rows = list(ws.iter_rows(values_only=True))
        for i, row in enumerate(rows[:3]):
            header = [str(x).strip().lower() if x is not None else "" for x in row]
            cols = [j for j, x in enumerate(header) if x == "dmyield" or ("yield" in x and "ton" in x)]
            if cols:
                for r in rows[i + 1 :]:
                    out[cut] |= {key(r[j]) for j in cols if j < len(r) and isinstance(r[j], int | float)}
                break
    return out


def compiled_yields(sheet: str) -> dict[int, set[float]]:
    out: dict[int, set[float]] = defaultdict(set)
    wb = load_workbook(ORIGINALS / COMPILED, read_only=True, data_only=True)
    rows = list(wb[sheet].iter_rows(values_only=True))
    header = [str(x).strip() for x in rows[0]]
    cut, y = header.index("Inseason Crop"), header.index("DMYield (T/A)")
    for r in rows[1:]:
        if isinstance(r[y], int | float):
            out[int(r[cut])].add(key(r[y]))
    return out


def main() -> None:
    totals = defaultdict(int)
    for path in sorted((DATA / "clean").glob("*.xlsx")):
        wb = load_workbook(path, read_only=True)
        trial = {
            r[0].removesuffix(" *"): r[1] for r in wb["Trial"].iter_rows(min_row=2, values_only=True) if r[0]
        }
        legacy = trial["Legacy trial ID"]
        if legacy in PLOT_WORKBOOKS:
            original, ref = PLOT_WORKBOOKS[legacy], plot_yields(ORIGINALS / PLOT_WORKBOOKS[legacy])
        elif legacy in COMPILED_SHEETS:
            original, ref = (
                f"{COMPILED} '{COMPILED_SHEETS[legacy]}'",
                compiled_yields(COMPILED_SHEETS[legacy]),
            )
        else:
            print(f"{path.stem:22} {legacy:15} no original with yields")
            continue
        rows = list(wb["Harvests"].iter_rows(values_only=True))
        header = [str(x).removesuffix(" *") for x in rows[0]]
        cut, y = header.index("Harvest"), header.index("Dry matter yield (T/A)")
        harvests = [(r[cut], key(r[y])) for r in rows[1:] if isinstance(r[y], int | float)]
        missing = [(c, v) for c, v in harvests if v not in ref.get(c, set())]
        totals["trials"] += 1
        totals["yields"] += len(harvests)
        totals["missing"] += len(missing)
        print(
            f"{path.stem:22} {legacy:15} {len(harvests) - len(missing):4} of {len(harvests):4} yields in {original}"
        )
        for c, v in missing[:5]:
            print(f"    cut {c}: {v} not in the original")
    print(dict(totals))


if __name__ == "__main__":
    main()
