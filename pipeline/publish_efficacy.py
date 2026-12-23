"""The efficacy fit (pipeline/build/<crop>/efficacy.json) → params/efficacy/<crop>.json, for the API (D26).

    uv run python -m pipeline.publish_efficacy [corn]

Run `python -m pipeline.fit.efficacy` first. Refuses uncommitted changes, and an efficacy fit on other rows than
the build directory's. Only the reported cells (at least `report_min` trials) are published; the
programs are named as in the crop's ROI parameters and carry their ROI id. The version is the fit date and
a digest of the content, so republishing the same fit gives the same version.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

from cpn_roi.efficacy import EFFICACY_DIR, EfficacyParams
from cpn_roi.params import PARAMS_DIR
from pipeline import ingest
from pipeline.fit.efficacy import mismatches
from pipeline.publish import PublishError, git_commit

CROPS = {"corn": "Corn foliar diseases"}
NOTES = {
    "corn": [
        "Percent control of each disease's severity at the last rating, not yield. The ROI calculator's "
        "corn model takes its θ from the same fit (D27): with no disease named, each program's control over the "
        "trials' mix of diseases; with one named, its control of that disease. There an estimate above 1 "
        "(no control) is capped at 1 (D29); this table reports it as fitted.",
        "From the trials in the corn ROI fit: label rates, foliar applications V10–R3 (most at VT–R1) or at "
        "planting, rates and timings pooled within a program. Rows where the non-treated check had under 2% of "
        "the disease are left out.",
        "Partially pooled (D26): a program with few trials of a disease is pulled toward the disease's mean "
        "and toward the program's control of the other diseases, so thin estimates differ from the raw "
        "trial averages.",
        "Severity was rated on the ear leaf or the whole plot, on dates set by each trial team; diseases "
        "arriving late may be rated when their damage is already done.",
    ]
}


def control_interval(lo_theta: float, hi_theta: float) -> list[float]:
    return [100 * (1 - hi_theta), 100 * (1 - lo_theta)]


def build(crop: str, build_dir: Path = ingest.BUILD, params_dir: Path = PARAMS_DIR) -> dict:
    fj = json.loads((build_dir / crop / "efficacy.json").read_text())
    roi = json.loads((params_dir / f"{crop}.json").read_text())
    roi_ids = {p["name"]: p["id"] for p in roi["programs"]}
    by_id = {d["name"]: d["id"] for d in fj["diseases"]}
    programs: dict[str, list[dict]] = {}
    for c in fj["cells"]:
        if not c["reported"]:
            continue
        programs.setdefault(c["program"], []).append(
            {
                "disease": by_id[c["disease"]],
                "trials": c["trials"],
                "rows": c["rows"],
                "control": 100 * (1 - c["theta"]),
                "control_ci": control_interval(c["ci_lo"], c["ci_hi"]),
                "control_pi": control_interval(c["pi_lo"], c["pi_hi"]),
                "theta": c["theta"],
                "theta_log_se": c["log_se"],
                "thin": c["thin"],
                "first_year": c["first_year"],
                "last_year": c["last_year"],
                "states": c["states"],
                "median_check_severity": c["median_check"],
                "timings": c["timing"],
            }
        )
    exp = fj["source"]["export"]
    data = fj["data"]
    out = {
        "crop": crop,
        "name": CROPS[crop],
        "version": "",
        "level": fj["level"],
        "report_min": fj["rules"]["report_min"],
        "thin_below": fj["rules"]["thin_below"],
        "provenance": {
            "source": f"pipeline/publish_efficacy.py: pipeline/build/{crop}/efficacy.json (pipeline/fit/efficacy.py), "
            "from the trial-data export below",
            "data_years": f"{data['first_year']}–{data['last_year']}",
            "measure": fj["measure"],
            "notes": NOTES.get(crop, []),
            "caution": None,
            "export": {"system": exp["system"], "exported": exp["exported"], "tables": exp["tables"]},
            "trials": data["trials"],
            "rows": data["rows"],
            "fit": {
                "model": fj["model"]["name"],
                "model_version": fj["version"],
                "covariance": fj["model"]["covariance"],
                "new_trial_sd": fj["model"]["new_trial_sd"],
                "fitted": fj["fitted"],
                "published": dt.date.today().isoformat(),
                "pipeline_commit": git_commit(),
                "rules": fj["rules"],
                "sensitivity": fj["sensitivity"],
            },
        },
        "diseases": [
            {
                "id": d["id"],
                "name": d["name"],
                "trials": d["trials"],
                "rows": d["rows"],
                "programs": d["programs"],
                "control": 100 * (1 - d["theta"]),
                "control_ci": control_interval(d["ci_lo"], d["ci_hi"]),
            }
            for d in fj["diseases"]
        ],
        "not_fitted": [{"name": k, "trials": v} for k, v in data["diseases_not_fitted"].items()],
        "programs": [
            {"name": name, "roi_program_id": roi_ids.get(name), "estimates": est}
            for name, est in sorted(programs.items(), key=lambda kv: (roi_ids.get(kv[0], 10**6), kv[0]))
        ],
    }
    return versioned(out)


def versioned(data: dict) -> dict:
    core = json.loads(json.dumps(data))
    core.pop("version")
    for k in ("published", "pipeline_commit"):
        core["provenance"]["fit"].pop(k)
    digest = hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:7]
    return {**data, "version": f"{data['provenance']['fit']['fitted']}-{digest}"}


def publish(crop: str, out_dir: Path = EFFICACY_DIR) -> Path:
    if why := mismatches():
        raise PublishError(f"{crop}: {'; '.join(why)}")
    if not re.fullmatch(r"[0-9a-f]{40}", commit := git_commit()):
        raise PublishError(f"the pipeline's commit is {commit!r}: publish from a clean commit")
    data = build(crop)
    EfficacyParams.model_validate(data)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{crop}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return path


def main(argv: list[str]) -> int:
    for crop in argv or list(CROPS):
        if crop not in CROPS:
            print(f"no efficacy fit for {crop!r}; expected one of {', '.join(CROPS)}", file=sys.stderr)
            return 2
        try:
            path = publish(crop)
        except PublishError as e:
            print(f"{crop}: NOT PUBLISHED: {e}", file=sys.stderr)
            return 1
        v = json.loads(path.read_text())["version"]
        print(f"{crop}: efficacy {v} → {path.relative_to(PARAMS_DIR.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
