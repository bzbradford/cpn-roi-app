# Data inventory

What trial data we hold, where it came from, how far it covers what the legacy models used, and what is wrong with it or still missing. Collected 2026-12-11. `docs/source-data.md` describes the legacy *analyses*; this file is about the *data*.

## The two workflows

1. **Curation** (`curation/`, run when data arrives): brings data up to the data template. `collect.py` copies legacy files into `data/<crop>/raw/` with checksums; one adapter per legacy format writes `data/<crop>/clean/<trial>.xlsx`; `validate.py` checks a clean file against the template. Adapters run once per source and then stay in git as the record of what was done; nothing downstream re-runs them. New data arrives in the template (or gets an adapter like old data) and goes into `clean/` once it validates.
2. **Analysis pipeline** (`pipeline/`): reads only `data/<crop>/clean/`, combines and summarises plots to trial × program, fits the models, publishes `params/`.

The clean files are plot-level. Where only trial means survive (DI1), they are patched in downstream, flagged, and never mixed in silently.

## Layout of `data/`

Gitignored except `manifest.csv` (every file, size, SHA-256, the rule that collected it) and `README.md`. `sources.csv` (gitignored) maps each file to its legacy path; legacy names include people's names, so they stay out of git.

| Folder | Contents |
| --- | --- |
| `<crop>/raw/` | Originals, byte for byte, renamed where the legacy name was unclear or carried a person's name |
| `<crop>/clean/` | (to come) one workbook per trial in the data template |
| `<crop>/reference/` | The legacy pipelines' derived datasets: only for checking our output against, never an input |
| `corn/templates-legacy/` | The upload-tool templates (v1, v2), the 2025 mycotoxin template, the 2025 Iowa disease-ratings template |
| `costs/raw/` | Cost surveys and program cost tables |

Rerun `uv run python -m curation.collect` after adding a rule for a new share; it refuses to overwrite a file whose content changed.

## Corn

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Upload-tool workbooks 2023–2025 | `raw/upload-tool/2023-2025/` | plot | 86 workbooks (all 2023–24 trials in the legacy fit, plus 2025 and two 2025 mycotoxin trials) |
| Upload-tool workbooks 2019–2022 | `raw/upload-tool/2019-2022/` | plot | 45 contributed trials (Xyway, MI/WI foliar), plus 3 dropped and 10 pre-edit originals |
| 2022 uniform trials, compiled | `raw/coordinator/2022_uniform-trials_plots.xlsx` | plot | 21 trials, one sheet per state plus a compiled sheet; IDs in a different scheme (`22-IA-Boone`) |
| 2019 IA O'Brien | `raw/coordinator/2019_IA-OBrien_anova-sas-with-plots.zip` | plot | one trial, as SAS `datalines` |
| Coordinator's ANOVA workbook 2019–2022 | `raw/coordinator/2019-2022_trial-means_anovas.xlsx` | trial means | all uniform and Xyway trials 2019–22: treatment and check means, MSE, rep count |
| 2019 checked effect sizes | `raw/coordinator/2019_trial-means_checked.zip` | trial means | 2019, with the 2019 SAS meta-analysis code |

Reference: the 2019–2024 fit input (`corn_2019-2024_fit-input.csv`, 190 trials), the 2019–22 NMA input, the upload tool's per-trial parquet exports, the analyst's codebook and count check, and the 2009–16 treatment master list (useful for product names and active ingredients).

Not collected: the 2009–16 network meta-analysis dataset (an older study; the ROI never used it), the published Dryad datasets, analysis outputs.

## Soybean (white mold)

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Standardised environment files | `raw/environments/` | plot | 32 environments 2017–2024 in one layout (the original analyst's); 31 xlsx and Environment_12 only as csv |
| Yearly workbooks 2019–2024 | `raw/yearly/<year>/` | plot | 22 workbooks, each with its own layout; 2021 also has a compiled workbook |
| Master file 2019–2023 | `raw/master/` | plot | combined plot data and trial metadata, the coordinator's analysis |

Reference: the upstream pipeline's output (`soybean_250401_pipeline.xlsx`, 316 rows), the analysis dataset (`soybean_250401_clean.csv`, 256 rows, 30 environments) and the program counts.

## Alfalfa

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Upload-tool workbooks 2011–2020 | `raw/upload-tool/` | plot | 105 workbooks, one per site × year × cut (× variety), one layout |

Reference: the upstream pipeline's output (`alfalfa_250109_pipeline.csv`, 312 rows, 105 trials).

## Costs

Seven files in `costs/raw/`: the 2024–25 U.S. fungicide cost summaries (all products; main corn products), the 2023 corn treatment costs used by the corn manuscript, the soybean program costs and price points, and two *different* copies of the 2025 alfalfa cost survey (the app's and the analysis repo's).

## Issues

DI IDs are stable; add new ones at the end. Each says what is affected, and what would resolve it.

- **DI1. Corn 2019–2022: most uniform-trial plot data is missing.** Of the 153 trials from 2019–22 in the legacy fit, 46 match a plot-level file by ID, and the 21 trials in the 2022 compiled workbook probably cover most of the 33 others from 2022 once their IDs are mapped. The rest is the 2019–2021 uniform trials and the 2021–22 Xyway coordinated trials (`-Xy`): roughly 80 trials. For those we have only the coordinator's ANOVA means (and the SAS code for one trial). *Ask:* the trial coordinator for the per-trial plot files or the SAS `datalines` behind the ANOVA workbook. *Meanwhile:* patch the trial means in downstream, flagged.
- **DI2. Corn 2024 GA: only half the trial was uploaded.** `24_GA_UFT.xlsx` (the upload tool's file, 16 plots: check, Aproach Prima, Trivapro, Veltyma) is what the legacy fit used; `24_GA_UFT(1).xlsx` has all 8 programs (48 plots, adding Absolute Maxx, Delaro, Delaro Complete and USF0115, names with the adjuvant appended). Only 8 of the 16 uploaded plots match the full file on plot, product and yield. Find out which file is right, then use the full trial.
- **DI3. Corn 2019–22 contributed workbooks were edited after receipt.** For 10 trials, `originals/` holds the pre-edit copies; they differ from the edited ones. Diff each pair and record what changed (and why, if known) in the clean file's provenance.
- **DI4. Corn: three trials were dropped** (`dropped/`: 21 LA Xyway3, 22 IN Xyway1–2), reason unrecorded. Find out why before excluding them again.
- **DI5. Corn 2022: two trial-ID schemes.** The 2022 compiled workbook (`22-IA-Boone-1`) and the analysis (`22_IA_1`) name trials differently; the ANOVA workbook's site and county columns should give the mapping.
- **DI6. Soybean: originals missing for six environments.** No yearly workbook backs the 2017–18 WI environments (1–3), 2019 IA Kanawha and Nashua (only in the 2019 master list) and MN, or 2024 OH. The environment files are then the only plot-level source. *Ask:* the white mold project coordinator.
- **DI7. Soybean: Environment_12 (2020 MI Entrican) exists only as csv**, and with environment 2 (2017 WI Hancock 17247) it is not in the analysis dataset (30 of 32 environments). Find out why they were left out.
- **DI8. Soybean 2024 IN has a yearly workbook but no environment file.** Either it was excluded (low disease?) or it was never standardised.
- **DI9. Soybean 2017–2021: environment files lack the trial's own treatment numbers** (`Trt - Environement Specific` is NA; product, rate, stage and type of every application are present, with a cross-environment `Program ID`). The yearly workbooks hold the numbers; recover them by plot so a clean file can be checked against its original.
- **DI10. Alfalfa: rates pooled and labels disagree** (from `docs/source-data.md`): the upstream aggregation pooled application rates, and raw rates disagree with the app's labels (Fontelis "1.5" vs "16 fl oz/a"). Clean files keep the rate as recorded; reconcile against the protocols.
- **DI11. Two different 2025 alfalfa cost surveys.** Find out which is current.
- **DI12. The legacy upload tool encodes missing as the text `NA`** and uses 0 for "no insecticide" rates. Adapters turn `NA` into blank and must not read 0 as a measurement where it means "not applied".
