# Data inventory

What trial data we hold, where it came from, how far it covers what the legacy models used, and what is wrong with it or still missing. Collected 2026-12-11. The ROI repo's `docs/source-data.md` describes the legacy *analyses*; this file is about the *data*. Folder paths below are relative to `data/<system>/`.

How the folder is organised, and the workflow, are in `../README.md`. Run `uv run python -m curation.collect` after adding a rule for a new share; it refuses to overwrite a file whose content changed.

## Corn (`corn-foliar`)

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Upload-tool workbooks 2023–2025 | `raw/upload-tool/2023-2025/` | plot | 86 workbooks (all 2023–24 trials in the legacy fit, plus 2025 and two 2025 mycotoxin trials) |
| Upload-tool workbooks 2019–2022 | `raw/upload-tool/2019-2022/` | plot | 45 contributed trials (Xyway, MI/WI foliar), plus 3 dropped and 10 pre-edit originals |
| 2022 uniform trials, compiled | `raw/coordinator/2022_uniform-trials_plots.xlsx` | plot | 21 trials (all 2022 uniform trials), one sheet per state as sent plus the coordinator's compiled sheet; named by county (`22-IA-Boone`), mapped to the analysis IDs (DI5) |
| 2019 IA O'Brien | `raw/coordinator/2019_IA-OBrien_anova-sas-with-plots.zip` | plot | one trial, as SAS `datalines` |
| Coordinator's ANOVA workbook 2019–2022 | `raw/coordinator/2019-2022_trial-means_anovas.xlsx` | trial means | all uniform and Xyway trials 2019–22: treatment and check means, MSE, rep count |
| 2019 checked effect sizes | `raw/coordinator/2019_trial-means_checked.zip` | trial means | 2019, with the 2019 SAS meta-analysis code |

Reference: the 2019–2024 fit input (`corn_2019-2024_fit-input.csv`, 190 trials), the 2019–22 NMA input, the upload tool's per-trial parquet exports, the analyst's codebook and count check, and the 2009–16 treatment master list (useful for product names and active ingredients).

Not collected: the 2009–16 network meta-analysis dataset (an older study; the ROI never used it), the published Dryad datasets, analysis outputs.

## Soybean (`soybean-white-mold`)

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Standardised environment files | `raw/environments/` | plot | 32 environments 2017–2024 in one layout (the original analyst's); 31 xlsx and Environment_12 only as csv |
| Yearly workbooks 2019–2024 | `raw/yearly/<year>/` | plot | 22 workbooks, each with its own layout; 2021 also has a compiled workbook |
| Master file 2019–2023 | `raw/master/` | plot | combined plot data and trial metadata, the coordinator's analysis |
| Original environment exports | `raw/environments/originals/` | plot | the 32 environments as first compiled, before the analyst's fixes (`.` for missing, rep codes 22/33/44 in environment 1, no stage for at-planting products); from the second share |

Reference: the upstream pipeline's output (`soybean_250401_pipeline.xlsx`, 316 rows, with a `programs` column added later; `soybean_250401_pipeline_original.xlsx` and `.parquet` without it), three earlier pipeline snapshots (`pipeline-snapshots/`, January–March 2025), the pipeline's program definition (`draft_program_250321.xlsx`), the analysis dataset (`soybean_250401_clean.csv`, 256 rows, 30 environments) and the program counts. `templates-legacy/upload-tool_validation-rules.xlsx`: the upload tool's accepted values for soybean.

**Second share (2026-12-11, `soybean-white-mold-data`):** the upstream pipeline's data folder. Its standardised environment files are the ones we already had (same content); new are the original exports, the snapshots, the program definition and the validation rules. It answers none of the open questions: the originals are the analyst's compilations, not the cooperators' workbooks (S1 stays open).

## Alfalfa (`alfalfa-foliar`)

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Upload-tool workbooks 2011–2020 | `raw/upload-tool/` | plot | 105 workbooks, one per site × year × cut (× variety), one layout |

Reference: the upstream pipeline's output (`alfalfa_250109_pipeline.csv`, 312 rows, 105 trials).

## Costs (`data/costs/`)

Seven files in `costs/raw/`: the 2024–25 U.S. fungicide cost summaries (all products; main corn products), the 2023 corn treatment costs used by the corn manuscript, the soybean program costs and price points, and two *different* copies of the 2025 alfalfa cost survey (the app's and the analysis repo's).

## Curation status

| System | Source | Clean trials | Not converted |
| --- | --- | --- | --- |
| corn-foliar | upload-tool workbooks 2019–2025 (`adapters/corn_upload.py`) | 129 of 131 | 2024 GA, both versions (DI2); the 10 pre-edit `originals/` (DI3) and 3 `dropped/` (DI4) wait on answers |
| corn-foliar | 2022 uniform trials workbook, state sheets (`adapters/corn_uniform_2022.py`) | 21 of 21 | none (DI20) |
| alfalfa-foliar | upload-tool workbooks 2011–2020 (`adapters/alfalfa_upload.py`) | 24 site-year trials from all 105 files | none |
| soybean-white-mold | standardised environment files 2017–2024 (`adapters/soybean_environments.py`) | 32 of 32 environments | the yearly workbooks are not converted: they are the originals of most environments, kept for checking (DI6) |

Parity with the legacy datasets (`curation/checks/`): corn upload-tool trials 897 of 914 legacy treatment summaries reproduced (the rest are legacy pooling, DI16); corn 2022 uniform trials all 21 match the compiled sheet plot for plot and all 210 legacy treatment means are reproduced (with legacy errors in 12 of them, DI20); alfalfa 305 of 312 (DI18); soybean all 316 (280 directly, 36 after the legacy pipeline's timing relabels, DI19).

## Issues

The ones only others can answer are put to them in `../open-questions.md`; record answers here.

DI IDs are stable; add new ones at the end. Each says what is affected, and what would resolve it.

- **DI1. Corn 2019–2022: most uniform-trial plot data is missing.** Of the 154 trials from 2019–22 in the legacy fit, 67 now have clean plot data: 46 from upload-tool files and the 21 uniform trials of 2022 from the compiled workbook (DI20). The other 87 are the 2019–2021 uniform trials and the 2021–22 Xyway coordinated trials (`-Xy`, 13 of them from 2022). For those we have only the coordinator's ANOVA means (and the SAS code for one trial). *Ask:* the trial coordinator for the per-trial plot files or the SAS `datalines` behind the ANOVA workbook. *Meanwhile:* curate the trial means separately and export them as their own table (`trial_means`), flagged, so the analysis can patch them in where plot data is missing.
- **DI2. Corn 2024 GA: only half the trial was uploaded.** `24_GA_UFT.xlsx` (the upload tool's file, 16 plots: check, Aproach Prima, Trivapro, Veltyma) is what the legacy fit used; `24_GA_UFT(1).xlsx` has all 8 programs (48 plots, adding Absolute Maxx, Delaro, Delaro Complete and USF0115, names with the adjuvant appended). Only 8 of the 16 uploaded plots match the full file on plot, product and yield, and the full file is a working copy: 12 of its plots (timing R1) have no product name, and 5 stray rows below the data repeat yields from other plots. Neither is converted until question C7 is answered.
- **DI3. Corn 2019–22 contributed workbooks were edited after receipt.** For 10 trials, `originals/` holds the pre-edit copies; they differ from the edited ones. Diff each pair and record what changed (and why, if known) in the clean file's provenance.
- **DI4. Corn: three trials were dropped** (`dropped/`: 21 LA Xyway3, 22 IN Xyway1–2), reason unrecorded. Find out why before excluding them again.
- **DI5. Corn 2022: two trial-ID schemes.** The 2022 compiled workbook (`22-IA-Boone-1`) and the analysis (`22_IA_1`) name trials differently. *Resolved:* each trial's untreated-check mean and plot count match exactly one legacy trial; the mapping is `TRIALS` in `adapters/corn_uniform_2022.py` (e.g. Boone-1 is 22_IA_0, Boone 22_IA_1, Chatham-Kent-1 and -2 are 22_ON_1 and 22_ON_2, Suffolk 22_VA_2).
- **DI6. Soybean: originals missing for six environments.** No yearly workbook backs the 2017–18 WI environments (1–3), 2019 IA Kanawha and Nashua (only in the 2019 master list) and MN, or 2024 OH. The environment files are then the only plot-level source. *Ask:* the white mold project coordinator.
- **DI7. Soybean: Environment_12 (2020 MI Entrican) exists only as csv**, and with environment 2 (2017 WI Hancock 17247) it is not in the analysis dataset (30 of 32 environments). Find out why they were left out.
- **DI8. Soybean 2024 IN has a yearly workbook but no environment file.** Either it was excluded (low disease?) or it was never standardised.
- **DI9. Soybean 2017–2021: environment files lack the trial's own treatment numbers** (`Trt - Environement Specific` is NA; product, rate, stage and type of every application are present, with a cross-environment `Program ID`). The yearly workbooks hold the numbers; recover them by plot so a clean file can be checked against its original.
- **DI10. Alfalfa: rates pooled and labels disagree** (from the ROI repo's `docs/source-data.md`): the upstream aggregation pooled application rates, and raw rates disagree with the app's labels (Fontelis "1.5" vs "16 fl oz/a"). Clean files keep the rate as recorded; reconcile against the protocols.
- **DI11. Two different 2025 alfalfa cost surveys.** Find out which is current.
- **DI12. The legacy upload tool encodes missing as the text `NA`** and uses 0 for "no insecticide" rates. Adapters turn `NA` into blank and must not read 0 as a measurement where it means "not applied".
- **DI13. Soybean: two "experimental" products are registered products under their code names.** F9654-1 is Lucento and USF0728 is Delaro (the codes are on their EPA labels). The legacy analysis treated them as separate programs; the clean data records them as Lucento and Delaro (`curation/schema/aliases.csv`), and the analysis decides whether pre-registration trials pool with later ones.
- **DI14. Soybean trials include products without a white mold claim on their label** (Cadet, Badge X2, Phostrol; Heads Up is labelled as a seed treatment only), and Xyway LFR may not touch soybean seed in-furrow. Recorded as applied; worth a note wherever results for them are shown.
- **DI15. Soybean: the legacy program definition ignores rate and application method.** A program was product + growth stage per application (`reference/draft_program_250321.xlsx`), so 23 of its 99 programs merge treatments at different rates (Endura 6 or 8 oz; Cobra 6 or 8 fl oz) or with different equipment (above-canopy, drop nozzles, 360 Undercover). The template records both (`Rate`, `Method`), and the analysis decides what to pool.
- **DI16. Corn: the legacy upload tool pooled treatments the source keeps apart.** Its per-trial summaries merge Xyway LFR at different rates (5.9 and 11.8; 7.6 and 15.2 fl oz/A) and placements (in-furrow and 2x2), and Veltyma at 7 and 8 fl oz/A (19_WI_Foliar), in 15 trials. The clean files keep them apart; `curation/checks/corn_upload_parity.py` shows every other legacy summary reproduced (897 of 914).
- **DI17. Corn: data-entry errors in the upload-tool workbooks.** 2023_KS2 recorded the year as 2003 (corrected to 2023: the file name and planting date agree). Planting dates in another year: 21_IN_Xyway1 (2023-05-27), 2022_MI_Foliar014 (2021-05-24), 2022_MI_Foliar027 (2021-05-11), 2023_TN (2024-04-17); kept as recorded, question C12. 2023_ND and 2025_DE mycotoxin record a severity of 0 with no disease name (kept in Source extras).
- **DI18. Alfalfa: structure the source leaves implicit.** No plot numbers: a plot is taken to be rep × treatment × cutting interval × variety, the same plot in every cut (question A1; judged sound by the maintainer). Three trials repeat a product and rate within one rep (14219: Aproach 6 and 12; 16213: Aproach 6; 17218: Serenade ASO 32): kept as separate treatments in order of appearance (question A5); 17218 also has 2 treatments in cut 2 and 4 in cut 3. 'Application Timing' (Early / Mid / Late) is the cut's place in the season, not a growth stage. Rates have no units: taken from the label where the value is in the label's range, else blank (18 rates; question A2). Parity: 305 of 312 legacy rows reproduced; 3 have one plot fewer in the legacy count with the same mean, and 4 legacy rows (2019–20 Priaxor) have no yield where the source has 1.3, 1.0, 0.9 and 1.0 T/A (question A6).
- **DI19. Soybean: what the environment files needed.** Environment 18 (2021 MI Entrican) has its incidence and severity columns swapped (incidence ≤ 3, severity up to 83, index = their product / 3): read the other way round. Environment 16 (2021 IN Porter) has severities 0–4 with no incidence or index, not the 0–3 class scale: kept in Source extras, not as ratings (question S8). 2022 IA Marcus: 12 plots noted 'Cobra not applied' (kept on the plots; their treatment as labelled was not what they received). Timings like Sporecaster, 'SC or R3', 'V2 + V4' are not growth stages (kept in notes). Rates with an unnamed adjuvant ('5 + 0.25%') give the product its rate and note the adjuvant. The legacy pipeline relabelled timings (V5 → V4/V5, AfterPlanting → After Planting, In-furrow → IF), so its programs merge treatments sprayed at V4 and at V5.
- **DI20. Corn 2022 uniform trials: what the workbook needed, and what the legacy analysis got wrong.** The state sheets are converted (they keep rating dates, leaf position, moisture and test weight that the compiled sheet dropped); every trial matches the compiled sheet plot for plot. *Source:* the two Virginia trials ran each timing as its own experiment, with its own check and plots numbered 101–606 (plot IDs prefixed `V12-`/`VT-`); Suffolk coded the VT half 1–6 again (renumbered 7–12, as in the protocol) and rated only "Phomopsis sp." (kept in Source extras, not as a corn foliar disease); Alabama has no rep column (read from the plot number) and gives Lucento V12 and VT the same four plot numbers, Mississippi plot 403 twice (second suffixed `b`); Ontario's rate column holds the FRAC groups (protocol rates filled in, noted per application); Mississippi added Tilt 4 fl oz/A as treatments 7 and 14 (trt 7 without a timing); Kansas has 12 unexplained yields below its data (Source extras); timings as recorded (V10, V11, V12, VT, VT/R1, R1). Questions C13–C17. *Legacy:* the analysis relabelled all timings V10 and R1, used only check 1 (ignoring check 7, even where it is the VT experiment's own check in Virginia), gave 22_IA_1 a plot count of 4 instead of 6 for every treatment (its inverse-variance weights are off), and swapped Lucento and Delaro Complete at the second timing in both Boone trials (22_IA_0, 22_IA_1).
