"""The label tables (D45): which of a crop's products are labeled for each disease the calculator offers →
`params/labels/<crop>.json` (schema `cpn_roi.labels.CropLabels`).

    uv run python -m pipeline.labels            # check and print; write nothing
    uv run python -m pipeline.labels --write    # write params/labels/

Transcribed by hand from the Crop Protection Network's efficacy table (`SOURCE`), the disease columns the
calculator offers and the harvest restriction: 'NL' is "not labeled for use against this disease"; any rating,
and 'U' (labeled, efficacy unknown), is labeled; '³' marks a 2(ee) label for tar spot, which not every state
has. Only the label status is published, not the ratings. Curvularia leaf spot has no column: unknown. The table
is revised each February: read the new one, change `SOURCE` and `CORN`, and write. The labels
themselves are the authority; the table is CPN's reading of them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

from cpn_roi.labels import LABELS_DIR, CropLabels, problems
from cpn_roi.params import PARAMS_DIR

SOURCE = {
    "title": "Fungicide Efficacy for Control of Corn Foliar Diseases",
    "publication": "CPN-2011-W",
    "revised": "02/2026",
    "url": "https://cropprotectionnetwork.s3.amazonaws.com/corn-foliar-efficacy-guide-2026.pdf",
    "sha256": "95321a32db88eafe630b55d3040332f4ddce9b7ccd4c891089f19a70db121f94",
    "read": "2026-12-23",
}
NOTE = (
    "Label status as the table gives it, for field corn harvested for grain; the product label is the authority, "
    "and it can differ by state. Harvest restrictions vary for other types and uses of corn."
)
COLUMNS = ("gray-leaf-spot", "northern-corn-leaf-blight", "southern-rust", "tar-spot")
NOT_COVERED = ["curvularia-leaf-spot"]

# product id: (the table's name, its cells in COLUMNS' order, the harvest restriction)
CORN = {
    "quadris": ("Quadris 2.08 SC, multiple generics", ("E", "G", "VG", "NL"), "7 days"),
    "xyway-lfr": ("Xyway LFR 1.92 SC", ("G", "VG", "NL", "P³"), "7 days"),
    "tilt": ("Tilt 3.6 EC, multiple generics", ("G", "G", "F", "NL"), "30 days"),
    "proline": ("Proline 480 SC", ("U", "VG", "G", "NL"), "14 days"),
    "quilt-xcel": ("Quilt Xcel 2.2 SE, multiple generics", ("E", "VG", "VG", "G"), "30 days"),
    "trivapro": ("Trivapro 2.21 SE", ("E", "VG", "E", "G-VG"), "30 days"),
    "aproach-prima": ("Aproach Prima 2.34 SC", ("E", "VG", "G", "G-VG"), "30 days"),
    "lucento": ("Lucento 4.17 SC", ("VG-E", "VG", "G-VG", "G"), "30 days"),
    "topguard-eq": ("Topguard EQ 4.29 SC", ("VG", "G-VG", "G-VG", "G-VG³"), "7 days"),
    "veltyma": ("Veltyma 3.34 SC", ("VG-E", "VG-E", "G-VG", "G-VG"), "21 days"),
    "revytek": ("Revytek 4.44 SC", ("VG-E", "VG-E", "VG", "VG"), "21 days"),
    "delaro": ("Delaro 325 SC", ("E", "VG", "G-VG", "G-VG"), "14 days"),
    "delaro-complete": ("Delaro Complete 3.83 SC", ("E", "VG", "G-VG", "VG"), "14 days"),
    "miravis-neo": ("Miravis Neo 2.5 SE", ("E", "VG-E", "VG", "G-VG"), "30 days"),
    "headline-amp": ("Headline AMP 1.68 SC", ("E", "VG", "G", "G-VG³"), "20 days"),
    "adastrio": ("Adastrio 4.0 SC", ("VG-E", "U", "VG", "G-VG³"), "30 days"),
}


def content() -> dict:
    products = []
    for pid, (name, cells, harvest) in sorted(CORN.items()):
        by = dict(zip(COLUMNS, cells, strict=True))
        products.append(
            {
                "product": pid,
                "listed_as": name,
                "diseases": {d: "not_labeled" if c == "NL" else "labeled" for d, c in by.items()},
                "two_ee": [d for d, c in by.items() if c.endswith("³")],
                "harvest_restriction": harvest,
            }
        )
    out = {"crop": "corn", "source": SOURCE, "note": NOTE, "not_covered": NOT_COVERED, "products": products}
    digest = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()[:7]
    return {"crop": "corn", "version": f"{SOURCE['read']}-{digest}", **out}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.labels", description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="write params/labels/corn.json")
    args = ap.parse_args(argv)
    data = content()
    labels = CropLabels.model_validate(data)
    corn = json.loads((PARAMS_DIR / "corn.json").read_text())
    used = {x["product"] for p in corn["programs"] for x in p["parts"]}
    if found := problems(labels, [d["id"] for d in corn["diseases"]], used):
        print("\n".join(found), file=sys.stderr)
        return 1
    for p in labels.products:
        out = [d for d, s in p.diseases.items() if s == "not_labeled"]
        print(
            f"{p.product:<18} not labeled for: {', '.join(out) or '-':<32} harvest: {p.harvest_restriction}"
        )
    if args.write:
        LABELS_DIR.mkdir(parents=True, exist_ok=True)
        path = LABELS_DIR / "corn.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {path} ({labels.version})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
