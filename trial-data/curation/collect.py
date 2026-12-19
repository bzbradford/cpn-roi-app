"""Copy the legacy trial data into `data/`, as an inventory with checksums.

Run from `trial-data/` once per new share (it is idempotent): `uv run python -m curation.collect`.
The legacy material is read from `CPN_LEGACY_DIR` (default: the ROI repo's `tmp/`, next to this folder), and from
its `~ingested/` and `~reference/` folders, where the maintainer moves a share once it is collected (a rule's glob
is looked up in all three; `sources.csv` records the path within whichever holds it).

Each rule below maps files in the legacy folders (globs relative to the legacy folder) to a folder under `data/`,
optionally renaming them. Originals are copied byte for byte. The script writes:

- `data/manifest.csv` (committed): every collected file with its size, SHA-256 and the rule that brought it in.
- `data/sources.csv` (gitignored, backed up with the data): the legacy path each file came from. The legacy
  folder and file names include people's names, which stay out of git (README.md, "names").

What each source is is in `docs/data-inventory.md`; what is wrong or missing, in `problems.md`.
"""

from __future__ import annotations

import csv
import hashlib
import os
import re
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # trial-data/
TMP = Path(os.environ.get("CPN_LEGACY_DIR", ROOT.parent / "tmp"))
LEGACY_ROOTS = (TMP, TMP / "~ingested", TMP / "~reference")  # new shares; collected ones; reference material
DATA = ROOT / "data"

CORN = "meta-analysis-corn-fungicides"
CORN_OLD = f"{CORN}/Corn Fungicide WI"
CORN_NEW = f"{CORN}/New Corn Fungicide"
COORD = f"{CORN_OLD}/Materials/from *"  # the trial coordinator's shares (folder named after them)
# A later share (2026-12-11): the coordinator's 2019 and 2020 plot workbooks, an earlier ANOVA workbook, the
# progress tracker. Its copy of the 2019–2022 ANOVA workbook ('META_…2019-20-21-22…xlsx') matches the one
# collected from COORD byte for byte, so it is not collected.
UFT1920 = "2019-corn-uft-data"
# A third share (2026-12-14): the coordinator's 2019–2022 uniform and Xyway workbooks, each the cooperators'
# state sheets plus a compiled sheet. New: the plots of the 2021 uniform and 2021–22 Xyway trials, and (2019)
# a second Boone, MO planting. Its 2020 and 2022 uniform workbooks hold the same plots as those collected
# (every yield matches), so they are not collected.
UFT2122 = "trial-data-20261214"
SOY = "meta-analysis-soybean-white-mold"
WM = f"{SOY}/White Mold Meta-Analysis Project/Raw Data"
ALF = "meta-analysis-alfalfa-main"
SOY2 = "soybean-white-mold-data"  # second soybean share (2026-12-11): the upstream pipeline's data folder
TOOLS = "cpn-roi-tools/documents"
# Soybean foliar disease uniform trials 2022–2025 (2026-12-14): the original analyst's pipeline input, one
# sheet of plots in the white mold environment files' layout, all 91 environments together.
SOYF = "soybean-foliar"
# The same folder, 2026-12-16: the cooperators' own 2022–23 workbooks (and Iowa's 2024), named here by the trial
# they hold (their names carry people's names); the 2024 shared template with a sheet per state; and the
# intermediate compilation the pipeline input was made from. Checked against the pipeline input (DI54).
SOYF_ORIGINALS = {
    "2022 MS UFT Data.xlsx": "2022_MS_Stoneville.xlsx",
    "UFT Foliar Fungicides 2022 South Dakota.xlsx": "2022_SD_Felt-Farm.xlsx",
    "UFT Fungicide Soybean 2022 Arkansas.xlsx": "2022_AR_Kerr.xlsx",
    "UFT Fungicide Soybean 2022 Indiana.xlsx": "2022_IN_West-Lafayette.xlsx",
    "UFT Fungicide Soybean 2022 Iowa.xlsx": "2022_IA_Ames.xlsx",
    "UFT Fungicide Soybean 2022 Kentucky1.xlsx": "2022_KY_Princeton.xlsx",
    "UFT Fungicide Soybean 2022 Michigan.xlsx": "2022_MI_Lansing.xlsx",
    "UFT Fungicide Soybean 2022 Wisconsin.xlsx": "2022_WI_Arlington.xlsx",
    "UFT fungicide SIUC 2022.xlsx": "2022_IL_Shawneetown.xlsx",
    "UFT Foliar Fungicides 2023 Alabama.xlsx": "2023_AL_Shorter.xlsx",
    "UFT Foliar Fungicides 2023 Delaware.xlsx": "2023_DE_Georgetown.xlsx",
    "UFT Foliar Fungicides 2023 MSU.xlsx": "2023_MI_Lansing.xlsx",
    "UFT Fungicide Soy 2023 Arkansas.xlsx": "2023_AR_Kerr.xlsx",
    "UFT Fungicide Soybean 2023 Indiana.xlsx": "2023_IN_West-Lafayette.xlsx",
    "UFT Fungicide Soybean 2023 Indiana 2.xlsx": "2023_IN_Vincennes.xlsx",
    "UFT Fungicide Soybean 2023 Iowa.xlsx": "2023_IA_Ames.xlsx",
    "UFT Fungicide Soybean 2023 Kentucky Bowling Green.xlsx": "2023_KY_Bowling-Green.xlsx",
    "UFT Fungicide Soybean 2023 Kentucky Princeton.xlsx": "2023_KY_Princeton.xlsx",
    "UFT Fungicide Soybean 2023 Louisiana.xlsx": "2023_LA_Winnsboro.xlsx",  # the file's name adds a person's name
    "UFT Fungicide Soybean 2023 Mississippi-1.xlsx": "2023_MS_Stoneville.xlsx",
    "UFT Fungicide Soybean 2023 Mississippi-2.xlsx": "2023_MS_Stoneville_2.xlsx",
    "UFT Fungicide Soybean 2023 Missouri.xlsx": "2023_MO_Columbia.xlsx",
    "UFT Fungicide Soybean 2023 Nebraska Clay Center.xlsx": "2023_NE_Harvard.xlsx",
    "UFT Fungicide Soybean 2023 Nebraska Concord.xlsx": "2023_NE_Concord.xlsx",
    "UFT Fungicide Soybean 2023 North Carolina.xlsx": "2023_NC_Rocky-Mount.xlsx",
    "UFT Fungicide Soybean 2023 North Dakota 2.xlsx": "2023_ND_Fargo.xlsx",
    "UFT Fungicide Soybean 2023 North Dakota1.xlsx": "2023_ND_Oakes.xlsx",
    "UFT Fungicide Soybean 2023 Wisconsin.xlsx": "2023_WI_Arlington.xlsx",
    "Soy_UFT 23_Parsons_Final_KS.xlsx": "2023_KS_Parsons_details.xlsx",
    "Soy_UFT2023_Data_Parsons_Final_KS.xlsx": "2023_KS_Parsons_data.xlsx",
    "Soy_UFT 23_Scandia_Final_KS.xlsx": "2023_KS_Scandia_details.xlsx",
    "UFT2023_Data_Scandia_Final_KS.xlsx": "2023_KS_Scandia_data.xlsx",
    "Iowa 4_0 NCSRP.xlsx": "2024_IA_Ames.xlsx",
}
# Alfalfa share (2026-12-15), three layers of the same trials (docs/data-inventory.md, DI49):
# - 'Updated Final Meta Standardized Nov1-24': the upload-tool workbooks at full precision (the 105 collected
#   from ALF are copies of these rounded to 1–2 decimals) and 30 more (2017 Arlington MBI106-12, 2017 and
#   2018 Arlington Priaxor, 2019 Arlington cut 2). The adapter's source since 2026-12-16.
# - 'Raw Data - Alfalfa 10-23-24/Final Alfalfa Meta Disease Raw 10-23-24': the same rows a week earlier, before
#   the disease columns were merged (lower and upper canopy apart, measures as recorded). Kept, not converted.
# - 'Raw Data': the research station's own workbooks (protocols, randomizations, plot numbers) for 2016–2020
#   and its 2011–2014 compiled sheet. Kept for checking and for what the protocols settle.
# Not collected: the per-year workbooks in 'Raw Data - Alfalfa 10-23-24' (the 10-23-24 per-cut rows stacked
# by year: same rows, same yields) and the two copies of 'Draft Template.xlsx' (a blank upload sheet).
ALF2 = "alfalfa-data-20261215"
ALF_ORIGINALS = {  # names without the people in them (README.md, "names")
    "16212 Reduced Lignin alfalfa Maps.xlsx": "16212_reduced-lignin.xlsx",
    "16213 Foliar Alfalfa Trial.xlsx": "16213_foliar.xlsx",
    "17218 Bayer Alfalfa Fungicide Trial.xlsx": "17218_bayer.xlsx",
    "17219 Koch Alfalfa Fungicide Trial.xlsx": "17219_koch.xlsx",
    "17220 Reduced Lignin Alfalfa Fungicide Trial.xlsx": "17220_reduced-lignin.xlsx",
    "17221 Dupont Alfalfa Fungicide Trial.xlsx": "17221_dupont.xlsx",
    "18224 Dupont Foliar Alfalfa.xlsx": "18224_dupont.xlsx",
    "18252 - Smith Long Term Alfalfa Fungicide Strip Trial.xlsx": "18252_long-term-strips.xlsx",
    "19208 - Smith Long Term Alfalfa Fungicide Strip Trial.xlsx": "19208_long-term-strips.xlsx",
    "20260-Smith Long Term Alfalfa Fungicide Strip Trial.xlsx": "20260_long-term-strips.xlsx",
    "2011-2014 Alfalfa Fungicide Full Data Set.xlsx": "2011-2014_compiled.xlsx",
    "2018 Arlington Priaxor Alfalfa.xlsx": "2018_arlington-priaxor.xlsx",
}

STATES = {"Iowa": "IA", "Indiana": "IN", "Michigan": "MI", "Wisconsin": "WI", "North Dakota": "ND"}


def uft_soy(name: str) -> str:
    """`UFT White Mold 2023 North Dakota.xlsx` → `2023_ND.xlsx`; `IA_UFT_2020_WM_Raw.xlsx` → `2020_IA.xlsx`."""
    if m := re.match(r"UFT White [Mm]old (\d{4}) (.+)\.xlsx$", name):
        return f"{m[1]}_{STATES[m[2]]}.xlsx"
    if m := re.match(r"([A-Z]{2})_UFT_(\d{4})_WM_Raw\.xlsx$", name):
        return f"{m[2]}_{m[1]}.xlsx"
    raise ValueError(f"unexpected soybean workbook name: {name}")


def soyf_key(name: str) -> str:
    """A soybean foliar workbook's name as `SOYF_ORIGINALS` knows it: Louisiana's without the person's name."""
    return re.sub(r"^(UFT Fungicide Soybean 2023 Louisiana)_[^.]+(\.xlsx)$", r"\1\2", name)


def strip_names(name: str) -> str:
    """`22_IA_Xyway from <person>.xlsx` → `22_IA_Xyway1.xlsx` (the only Iowa Xyway trial that year)."""
    return re.sub(r"^(\d\d_[A-Z]{2}_Xyway) from [^.]+(\.\w+)$", r"\g<1>1\g<2>", name)


@dataclass(frozen=True)
class Rule:
    rule: str  # short id, recorded in the manifest
    glob: str  # relative to tmp/
    dest: str  # folder relative to data/
    rename: Callable[[str], str] | str | None = None  # new file name, or a function of the old one
    expect: int | None = None  # number of files the glob must match (guards against silent misses)
    names: frozenset[str] | None = (
        None  # only these file names among the glob's matches (as `key` gives them)
    )
    key: Callable[[str], str] = lambda name: name


RULES: list[Rule] = [
    # ── Corn: plot-level trial data ──────────────────────────────────────────────────────────────
    Rule(
        "corn-upload-2023-2025",
        f"{CORN_NEW}/automation/rawdata/*.xlsx",
        "corn-foliar/raw/upload-tool/2023-2025",
        expect=86,
    ),
    Rule(
        "corn-upload-2019-2022",
        f"{CORN_OLD}/automation/rawdata/*_*.xlsx",
        "corn-foliar/raw/upload-tool/2019-2022",
        strip_names,
        expect=45,
    ),
    Rule(
        "corn-upload-2019-2022-dropped",
        f"{CORN_OLD}/automation/rawdata/dropped/*.xlsx",
        "corn-foliar/raw/upload-tool/2019-2022/dropped",
        expect=3,
    ),
    Rule(
        "corn-upload-2019-2022-originals",
        f"{CORN_OLD}/automation/rawdata/xlsx(backup originals, do not edit)/*.xlsx",
        "corn-foliar/raw/upload-tool/2019-2022/originals",
        expect=10,
    ),
    Rule(
        "corn-uft-2022",
        f"{COORD}/230731/Copy of 2022 Uniform corn foliar fungicide trial_.xlsx",
        "corn-foliar/raw/coordinator",
        "2022_uniform-trials_plots.xlsx",
        expect=1,
    ),
    Rule(
        "corn-uft-2019",
        f"{UFT1920}/2019 Corn fungicide uniform trials dataset*.xlsx",
        "corn-foliar/raw/coordinator",
        "2019_uniform-trials_plots.xlsx",
        expect=1,
    ),
    Rule(
        "corn-uft-2020",
        f"{UFT1920}/2020 Corn fungicide uniform* trials dataset*.xlsx",
        "corn-foliar/raw/coordinator",
        "2020_uniform-trials_plots.xlsx",
        expect=1,
    ),
    Rule(
        "corn-uft-2021",
        f"{UFT2122}/2021 Uniform corn fungicide trial.xlsx",
        "corn-foliar/raw/coordinator",
        "2021_uniform-trials_plots.xlsx",
        expect=1,
    ),
    Rule(
        "corn-xyway-2021",
        f"{UFT2122}/2021 Xyway comparison uniform fungicide trial.xlsx",
        "corn-foliar/raw/coordinator",
        "2021_xyway-trials_plots.xlsx",
        expect=1,
    ),
    Rule(
        "corn-xyway-2022",
        f"{UFT2122}/2022 Xyway comparison uniform trial.xlsx",
        "corn-foliar/raw/coordinator",
        "2022_xyway-trials_plots.xlsx",
        expect=1,
    ),
    Rule(
        "corn-uft-2019-compiled",
        f"{UFT2122}/2019 Corn fungicide uniform trial 2.0 data .xlsx",
        "corn-foliar/raw/coordinator",
        "2019_uniform-trials_compiled.xlsx",
        expect=1,
    ),
    Rule(
        "corn-uft-2019-sas",
        f"{COORD}/230731/Primary ANOVA SAS Code Files.zip",
        "corn-foliar/raw/coordinator",
        "2019_IA-OBrien_anova-sas-with-plots.zip",
        expect=1,
    ),
    # ── Corn: trial-level means where plot data is missing (to patch in downstream) ────────────────
    Rule(
        "corn-anova-2019-2022",
        f"{COORD}/230707/META_Corn fungicide trials_ANOVAs_*.xlsx",
        "corn-foliar/raw/coordinator",
        "2019-2022_trial-means_anovas.xlsx",
        expect=1,
    ),
    Rule(
        "corn-anova-2019-2020-earlier",
        f"{UFT1920}/META_Corn fungicide trials_ANOVAs_Part 1 2019-2020.xlsx",
        "corn-foliar/raw/coordinator",
        "2019-2020_trial-means_anovas_earlier.xlsx",
        expect=1,
    ),
    Rule(
        "corn-2019-checked",
        f"{COORD}/230731/2019 Corrected Analysis.zip",
        "corn-foliar/raw/coordinator",
        "2019_trial-means_checked.zip",
        expect=1,
    ),
    # ── Corn: legacy derived datasets, for parity checks only ────────────────────────────────────
    Rule(
        "corn-upload-db-2023-2025",
        f"{CORN_NEW}/automation/database/*.parquet",
        "corn-foliar/reference/upload-tool-db/2023-2025",
        expect=85,
    ),
    Rule(
        "corn-upload-db-2019-2022",
        f"{CORN_OLD}/automation/database_backup/*.parquet",
        "corn-foliar/reference/upload-tool-db/2019-2022",
        strip_names,
        expect=45,
    ),
    Rule(
        "corn-fit-2019-2024",
        f"{CORN_OLD}/NMA-oldcorn-v2-2025/datasets/processed/corn2023_pipeline1_newcorn.csv",
        "corn-foliar/reference",
        "corn_2019-2024_fit-input.csv",
        expect=1,
    ),
    Rule(
        "corn-nma-2019-2022",
        f"{CORN_OLD}/NMA-results/NMA-final-results/0224/0224_revised_.csv",
        "corn-foliar/reference",
        "corn_2019-2022_nma-input_0224.csv",
        expect=1,
    ),
    Rule(
        "corn-old-2019-2022",
        f"{CORN_OLD}/automation/old_corn_250410.parquet",
        "corn-foliar/reference",
        "corn_2019-2022_old_corn_250410.parquet",
        expect=1,
    ),
    Rule(
        "corn-tracker-2019-2022",
        f"{UFT1920}/Tracking data and anova results 2019-2022.xlsx",
        "corn-foliar/reference",
        "2019-2022_coordinator-tracker.xlsx",
        expect=1,
    ),
    Rule(
        "corn-means-2023-2024",
        f"{UFT1920}/corn2_raw_250210.csv",
        "corn-foliar/reference",
        "corn_2023-2024_trial-means_250210.csv",
        expect=1,
    ),
    Rule("corn-codebook", f"{CORN_OLD}/codebook.xlsx", "corn-foliar/reference", "codebook.xlsx", expect=1),
    Rule(
        "corn-count-check",
        f"{CORN_OLD}/old_corn_count_check*.xlsx",
        "corn-foliar/reference",
        "old_corn_count_check.xlsx",
        expect=1,
    ),
    Rule(
        "corn-treatment-list",
        f"{CORN_OLD}/Materials/references/data/Treatment Master List.xlsx",
        "corn-foliar/reference",
        "treatment-master-list_2009-2016.xlsx",
        expect=1,
    ),
    # ── Corn: the legacy data-entry templates ────────────────────────────────────────────────────
    Rule(
        "corn-template-v1",
        f"{CORN_OLD}/automation/rawdata/Data input template.xlsx",
        "corn-foliar/templates-legacy",
        "upload-tool_v1.xlsx",
        expect=1,
    ),
    Rule(
        "corn-template-v2",
        f"{CORN_NEW}/automation/Data input template v2.xlsx",
        "corn-foliar/templates-legacy",
        "upload-tool_v2.xlsx",
        expect=1,
    ),
    Rule(
        "corn-template-mycotoxin",
        f"{CORN_NEW}/2025 corn mycotoxin UFT data input template_.xlsx",
        "corn-foliar/templates-legacy",
        "2025_mycotoxin-uft.xlsx",
        expect=1,
    ),
    Rule(
        "corn-template-iowa-2025",
        "2025 Corn Disease Ratings - Iowa.xlsx",
        "corn-foliar/templates-legacy",
        "2025_disease-ratings_IA.xlsx",
        expect=1,
    ),
    # ── Soybean: plot-level trial data ───────────────────────────────────────────────────────────
    Rule(
        "soy-uft-2019-IL",
        f"{WM}/2019 */Copy of 2019 Uniform White Mold Trial Monmouth*.xlsx",
        "soybean-white-mold/raw/yearly/2019",
        "2019_IL.xlsx",
        expect=1,
    ),
    Rule(
        "soy-uft-2019-list",
        f"{WM}/2019 */Master List 2019 Uniform WM Trial.xlsx",
        "soybean-white-mold/raw/yearly/2019",
        "2019_IL-IA_master-list.xlsx",
        expect=1,
    ),
    Rule(
        "soy-uft-2020",
        f"{WM}/2020 */Raw Data/*.xlsx",
        "soybean-white-mold/raw/yearly/2020",
        uft_soy,
        expect=4,
    ),
    Rule(
        "soy-uft-2021-all",
        f"{WM}/2021 */2021 White Mold UFT.xlsx",
        "soybean-white-mold/raw/yearly/2021",
        "2021_compiled.xlsx",
        expect=1,
    ),
    Rule(
        "soy-uft-2021-WI",
        f"{WM}/2021 */Raw Data/21262-*.xlsx",
        "soybean-white-mold/raw/yearly/2021",
        "2021_WI.xlsx",
        expect=1,
    ),
    Rule(
        "soy-uft-2021-IA",
        f"{WM}/2021 */Raw Data/2021 Product evaluation WM trial*.xlsx",
        "soybean-white-mold/raw/yearly/2021",
        "2021_IA.xlsx",
        expect=1,
    ),
    Rule(
        "soy-uft-2021-IN",
        f"{WM}/2021 */Raw Data/SOY21-02_UFTWHITEMOLD.PPAC.xlsx",
        "soybean-white-mold/raw/yearly/2021",
        "2021_IN.xlsx",
        expect=1,
    ),
    Rule(
        "soy-uft-2021-MI",
        f"{WM}/2021 */Raw Data/2021 Uniform WM summary.xlsx",
        "soybean-white-mold/raw/yearly/2021",
        "2021_MI.xlsx",
        expect=1,
    ),
    Rule(
        "soy-uft-2022",
        f"{WM}/2022 */Raw Data/*.xlsx",
        "soybean-white-mold/raw/yearly/2022",
        uft_soy,
        expect=4,
    ),
    Rule(
        "soy-uft-2023",
        f"{WM}/2023 */Raw Data/*.xlsx",
        "soybean-white-mold/raw/yearly/2023",
        uft_soy,
        expect=5,
    ),
    Rule(
        "soy-uft-2024",
        f"{WM}/2024 */Raw Data/*.xlsx",
        "soybean-white-mold/raw/yearly/2024",
        uft_soy,
        expect=5,
    ),
    Rule(
        "soy-master",
        f"{WM}/Master File/WM UFT Master.xlsx",
        "soybean-white-mold/raw/master",
        "wm-uft-master_2019-2023.xlsx",
        expect=1,
    ),
    Rule(
        "soy-master-csv",
        f"{WM}/Master File/WM UFT Master Data.csv",
        "soybean-white-mold/raw/master",
        "wm-uft-master-data_2019-2023.csv",
        expect=1,
    ),
    Rule(
        "soy-master-analysis",
        f"{WM}/Master File/Master Analysis.xlsx",
        "soybean-white-mold/raw/master",
        "master-analysis.xlsx",
        expect=1,
    ),
    Rule(
        "soy-environments",
        f"{SOY}/manuscript/mechanistic/raw_data/Environment_*.xlsx",
        "soybean-white-mold/raw/environments",
        expect=31,
    ),
    Rule(
        "soy-environment-12",
        f"{SOY}/manuscript/mechanistic/raw_data/orginal_csv/Environment_12.csv",
        "soybean-white-mold/raw/environments",
        expect=1,
    ),
    # ── Soybean: the 2009–2016 white mold trials (IL, IA, MI, WI) ────────────────────────────────
    # The compiled plot dataset with its treatment lists, brought by the maintainer 2026-12-16 as received
    # (unchecked): the adapter's source (adapters/soybean_wm_2009_2016.py, DI53).
    Rule(
        "soy-wm-2009-2016",
        "2009-16 Soybean White Mold Full Dataset.xlsx",
        "soybean-white-mold/raw/2009-2016",
        "2009-2016_full-dataset.xlsx",
        expect=1,
    ),
    # The original analyst's version of the same plots, as analysed for the 2009–16 network meta-analysis
    # (in the corn share, 2023-07-31): its corrections, the 2015 MN and NJ and 2016 MN trials the dataset above
    # lacks, the trial means. Source of 2013 WI DS9_MANA's yields (DI53); the rest is for checking. Its SAS
    # input ('…_withNTdata copy.txt') is this workbook's plots rounded to 0.1, and the network meta-analysis
    # program carries its trial means: neither is collected.
    Rule(
        "soy-wm-2009-2016-analysed",
        f"{COORD}/230731/2009-16 Full Dataset Primary ANOVA_FIXED_for Network Meta.xlsx",
        "soybean-white-mold/raw/2009-2016",
        "2009-2016_primary-anova_analysed.xlsx",
        expect=1,
    ),
    # ── Soybean: legacy derived datasets ─────────────────────────────────────────────────────────
    Rule(
        "soy-pipeline-250401",
        f"{SOY}/from_pipeline/soybean_250401.xlsx",
        "soybean-white-mold/reference",
        "soybean_250401_pipeline.xlsx",
        expect=1,
    ),
    Rule(
        "soy-clean-250401",
        f"{SOY}/manuscript/meta-analysis/Dataset/soybean_250401_clean.csv",
        "soybean-white-mold/reference",
        "soybean_250401_clean.csv",
        expect=1,
    ),
    Rule(
        "soy-program-counts",
        f"{SOY}/from_pipeline/countings/program_counts.csv",
        "soybean-white-mold/reference",
        "program_counts.csv",
        expect=1,
    ),
    # ── Soybean, second share: the upstream pipeline's data folder ───────────────────────────────
    # Its raw_data/Environment_*.xlsx match raw/environments/ cell for cell, and soybean_250401(1).xlsx
    # and the obsolete/*(1).xlsx files match their namesakes, so they are not collected.
    Rule(
        "soy-env-originals",
        f"{SOY2}/raw_data/orginal_csv/Environment_*.xlsx",
        "soybean-white-mold/raw/environments/originals",
        expect=32,
    ),
    Rule(
        "soy-upload-validation-rules",
        f"{SOY2}/soybean acceptable value validation.xlsx",
        "soybean-white-mold/templates-legacy",
        "upload-tool_validation-rules.xlsx",
        expect=1,
    ),
    Rule(
        "soy-draft-programs",
        f"{SOY2}/draft_program_250321.xlsx",
        "soybean-white-mold/reference",
        "draft_program_250321.xlsx",
        expect=1,
    ),
    Rule(
        "soy-pipeline-250401-original",
        f"{SOY2}/soybean_250401.xlsx",
        "soybean-white-mold/reference",
        "soybean_250401_pipeline_original.xlsx",
        expect=1,
    ),
    Rule(
        "soy-pipeline-250401-parquet",
        f"{SOY2}/soybean_250401.parquet",
        "soybean-white-mold/reference",
        "soybean_250401_pipeline.parquet",
        expect=1,
    ),
    Rule(
        "soy-pipeline-snapshots",
        f"{SOY2}/obsolete/df_*[!)].xlsx",  # not the "(1)" copies
        "soybean-white-mold/reference/pipeline-snapshots",
        expect=3,
    ),
    # ── Alfalfa ──────────────────────────────────────────────────────────────────────────────────
    # ── Soybean foliar: plot-level trial data ──────────────────────────────────────────────────────
    Rule(
        "soyf-uft-2022-2025",
        f"{SOYF}/UFT SOY_MetaAnalysis_PipelineInput.xlsx",
        "soybean-foliar/raw",
        "2022-2025_uniform-trials_plots.xlsx",
        expect=1,
    ),
    # 2026: the cooperators' sheets gathered into one workbook, a sheet per trial (received 2026-12-15).
    Rule(
        "soyf-uft-2026",
        "soybean-uft-2026/2026_UFT Soy.xlsx",
        "soybean-foliar/raw",
        "2026_uniform-trials.xlsx",
        expect=1,
    ),
    # The cooperators' workbooks behind the 2022–25 pipeline input (2026-12-16): the source of DI54's corrections.
    Rule(
        "soyf-uft-originals",
        f"{SOYF}/*.xlsx",
        "soybean-foliar/raw/originals",
        lambda name: SOYF_ORIGINALS[soyf_key(name)],
        expect=len(SOYF_ORIGINALS),
        names=frozenset(SOYF_ORIGINALS),
        key=soyf_key,
    ),
    # The 2024 template the cooperators filled in, a sheet per state (and 2023 VA Suffolk as 'Virginia 2').
    Rule(
        "soyf-uft-2024-template",
        f"{SOYF}/2024 Uniform soybean foliar fungicide trial .xlsx",
        "soybean-foliar/raw",
        "2024_uniform-trials_state-sheets.xlsx",
        expect=1,
    ),
    # The 2025 template the cooperators filled in, a sheet per state (2026-12-18, 'soy-foliar-20261218'): 24 of
    # 2025's 30 trials, the source of DI54's 2025 corrections. The rest of that share is collected already: 20 of
    # its workbooks byte for byte, ten more (the 2022–23 workbooks, the 2024 template, the 2026 workbook) with the
    # same cells or plots re-saved, re-sorted or reformatted; its two slide decks are summaries, not trial data.
    Rule(
        "soyf-uft-2025-template",
        "soy-foliar-20261218/2025 Uniform Soybean Foliar Fungicide Trials.xlsx",
        "soybean-foliar/raw",
        "2025_uniform-trials_state-sheets.xlsx",
        expect=1,
    ),
    # The intermediate compilation: the pipeline input's parent sheet ('2022-2025'), per-year sheets, an older
    # compilation ('Old data - 2022-2024') and the treatment and state codes.
    Rule(
        "soyf-uft-combined",
        f"{SOYF}/Soybean Combined data 2022 to 2025.xlsx",
        "soybean-foliar/raw",
        "2022-2025_uniform-trials_combined.xlsx",
        expect=1,
    ),
    # Superseded by alf-upload-2024-11 (the same rows at full precision); kept, as raw files never change.
    Rule("alf-upload", f"{ALF}/1_data/raw_data/*.xlsx", "alfalfa-foliar/raw/upload-tool", expect=105),
    Rule(
        "alf-upload-2024-11",
        f"{ALF2}/Updated Final Meta Standardized Nov1-24/*/*.xlsx",  # the year folders, not the blank template
        "alfalfa-foliar/raw/upload-tool-2024-11",
        expect=135,
    ),
    Rule(
        "alf-upload-2024-10",
        f"{ALF2}/Raw Data - Alfalfa 10-23-24/Final Alfalfa Meta Disease Raw 10-23-24/*/*.xlsx",
        "alfalfa-foliar/raw/upload-tool-2024-10",
        expect=79,
    ),
    Rule(
        "alf-originals",
        f"{ALF2}/Raw Data/*.xlsx",
        "alfalfa-foliar/raw/originals",
        lambda name: ALF_ORIGINALS[name],
        expect=12,
    ),
    # The analyst's 2024 list of trials and moderators: named 4 trial-cuts without workbooks until ALF2 (DI36, DI49).
    Rule(
        "alf-trial-list",
        f"{ALF}/4_materials/AlfalfaResources/Moderators Alfalfa Meta-analysis.xlsx",
        "alfalfa-foliar/reference",
        "alfalfa_2011-2020_trial-list.xlsx",
        expect=1,
    ),
    Rule(
        "alf-pipeline-250109",
        f"{ALF}/1_data/from_pipeline/alfalfa_250109.csv",
        "alfalfa-foliar/reference",
        "alfalfa_250109_pipeline.csv",
        expect=1,
    ),
    # ── Costs ────────────────────────────────────────────────────────────────────────────────────
    Rule(
        "cost-us-2024-25-all",
        f"{TOOLS}/Updated-24-25 Fungicide cost summary U.S._all.xlsx",
        "costs/raw",
        "2024-25_fungicide-costs_US_all.xlsx",
        expect=1,
    ),
    Rule(
        "cost-us-2024-25-corn",
        f"{TOOLS}/24-25 Fungicide cost summary U.S._main corn products.xlsx",
        "costs/raw",
        "2024-25_fungicide-costs_US_corn.xlsx",
        expect=1,
    ),
    Rule(
        "cost-corn-2023",
        f"{COORD}/230929/Treatment costs in corn.xlsx",
        "costs/raw",
        "2023_treatment-costs_corn.xlsx",
        expect=1,
    ),
    Rule(
        "cost-soy-programs",
        f"{TOOLS}/Soybean program costs.xlsx",
        "costs/raw",
        "soybean-program-costs.xlsx",
        expect=1,
    ),
    Rule(
        "cost-soy-price-points",
        f"{SOY}/manuscript/Econ-analysis/UTF-8Price Points per Program.xlsx",
        "costs/raw",
        "soybean-price-points-per-program.xlsx",
        expect=1,
    ),
    Rule(
        "cost-alf-2025-app",
        f"{TOOLS}/2025 Alfalfa fungicide Cost Survey.xlsx",
        "costs/raw",
        "2025_alfalfa-cost-survey_app-copy.xlsx",
        expect=1,
    ),
    Rule(
        "cost-alf-2025-repo",
        f"{ALF}/4_materials/2025 Alfalfa fungicide Cost Survey.xlsx",
        "costs/raw",
        "2025_alfalfa-cost-survey_analysis-copy.xlsx",
        expect=1,
    ),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def legacy_path(src: Path) -> str:
    """A collected file's path within the legacy root that holds it."""
    root = next(r for r in sorted(LEGACY_ROOTS, key=lambda r: -len(r.parts)) if src.is_relative_to(r))
    return src.relative_to(root).as_posix()


def plan() -> list[tuple[Rule, Path, Path]]:
    """Every (rule, source, destination), checked: counts as expected, no two sources to one destination."""
    out: list[tuple[Rule, Path, Path]] = []
    errors: list[str] = []
    for r in RULES:
        matches = sorted(
            p
            for root in LEGACY_ROOTS
            for p in root.glob(r.glob)
            if p.is_file()
            and not p.name.startswith((".", "~$"))
            and (r.names is None or r.key(p.name) in r.names)
        )
        if r.expect is not None and len(matches) != r.expect:
            errors.append(f"{r.rule}: expected {r.expect} files, found {len(matches)}")
        for src in matches:
            name = r.rename(src.name) if callable(r.rename) else (r.rename or src.name)
            out.append((r, src, DATA / r.dest / name))
    seen: dict[Path, Path] = {}
    for _, src, dst in out:
        if dst in seen:
            errors.append(
                f"{legacy_path(seen[dst])} and {legacy_path(src)} both map to {dst.relative_to(DATA)}"
            )
        seen[dst] = src
    if errors:
        sys.exit("collect: " + "\n  ".join(["rules do not match the legacy folders:", *errors]))
    return out


def main() -> None:
    if not TMP.is_dir():
        sys.exit(f"collect: the legacy folder {TMP} is not here (set CPN_LEGACY_DIR)")
    manifest, sources = [], []
    copied = 0
    for r, src, dst in plan():
        digest = sha256(src)
        if dst.exists() and sha256(dst) != digest:
            sys.exit(f"collect: {dst.relative_to(DATA)} exists with different content; not overwriting")
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
        rel = dst.relative_to(DATA).as_posix()
        manifest.append({"path": rel, "bytes": src.stat().st_size, "sha256": digest, "rule": r.rule})
        sources.append({"path": rel, "source": legacy_path(src), "sha256": digest})
    manifest.sort(key=lambda row: row["path"])
    sources.sort(key=lambda row: row["path"])
    for name, rows in (("manifest.csv", manifest), ("sources.csv", sources)):
        with (DATA / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    dupes: dict[str, list[str]] = {}
    for row in manifest:
        dupes.setdefault(str(row["sha256"]), []).append(str(row["path"]))
    print(f"collect: {len(manifest)} files in data/ ({copied} copied now)")
    for paths in (p for p in dupes.values() if len(p) > 1):
        print("  identical copies: " + ", ".join(paths))


if __name__ == "__main__":
    main()
