# Data inventory

What trial data we hold, where it came from, how far it covers what the legacy models used, and what is wrong with it or still missing. Collected 2026-12-11. The ROI repo's `docs/source-data.md` describes the legacy *analyses*; this file is about the *data*. Folder paths below are relative to `data/<system>/`.

How the folder is organised, and the workflow, are in `../README.md`. Run `uv run python -m curation.collect` after adding a rule for a new share; it refuses to overwrite a file whose content changed.

## Corn (`corn-foliar`)

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Upload-tool workbooks 2023–2025 | `raw/upload-tool/2023-2025/` | plot | 86 workbooks (all 2023–24 trials in the legacy fit, plus 2025 and two 2025 mycotoxin trials) |
| Upload-tool workbooks 2019–2022 | `raw/upload-tool/2019-2022/` | plot | 45 contributed trials (Xyway, MI/WI foliar), plus 3 dropped and 10 pre-edit originals |
| 2022 uniform trials, compiled | `raw/coordinator/2022_uniform-trials_plots.xlsx` | plot | 21 trials (all 2022 uniform trials), one sheet per state as sent plus the coordinator's compiled sheet; named by county (`22-IA-Boone`), mapped to the analysis IDs (DI5) |
| 2019 and 2020 uniform trials | `raw/coordinator/2019_uniform-trials_plots.xlsx`, `2020_uniform-trials_plots.xlsx` | plot | the coordinator's restacking of the cooperators' plots, one sheet per state (2020 adds the protocol's treatment codes): every 2019–20 uniform trial of the ANOVA workbook (44), plus 2019 AL Baldwin's May planting and 2020 MO Knox (DI26, DI27); found by the maintainer 2026-12-11 |
| 2021 uniform trials, 2021 and 2022 Xyway trials | `raw/coordinator/2021_uniform-trials_plots.xlsx`, `2021_xyway-trials_plots.xlsx`, `2022_xyway-trials_plots.xlsx` | plot | the cooperators' state sheets and the coordinator's compiled sheet: every 2021 uniform (19) and 2021–22 Xyway (24) trial of the ANOVA workbook; found by the maintainer 2026-12-14 (21_MI_1-Xy's sheet not converted: the same plots as its upload-tool workbook, DI35) |
| 2019 uniform trials, compiled | `raw/coordinator/2019_uniform-trials_compiled.xlsx` | plot | the same share: the cooperators' sheets and the coordinator's compiled sheet; the same plots as the 2019 plot workbook, plus a Boone, MO early planting no analysis used (DI40; not converted, held out) |
| 2019 IA O'Brien | `raw/coordinator/2019_IA-OBrien_anova-sas-with-plots.zip` | plot | one trial, as SAS `datalines` (the same plots as the 2019 workbook's) |
| Coordinator's ANOVA workbook 2019–2022 | `raw/coordinator/2019-2022_trial-means_anovas.xlsx` | trial means | all uniform and Xyway trials 2019–22: treatment and check means, MSE, rep count (every trial now has its plots: kept for the parity checks) |
| 2019 checked effect sizes | `raw/coordinator/2019_trial-means_checked.zip` | trial means | 2019, with the 2019 SAS meta-analysis code |
| Earlier ANOVA workbook 2019–2020 | `raw/coordinator/2019-2020_trial-means_anovas_earlier.xlsx` | trial means | an earlier version of the 2019–22 workbook's 2019–20 part; not converted (the plots supersede it) |

Reference: the 2019–2024 fit input (`corn_2019-2024_fit-input.csv`, 190 trials), the 2023–24 trial means the legacy pipeline derived from the upload-tool workbooks (`corn_2023-2024_trial-means_250210.csv`; we have those trials' plots), the coordinator's 2019–22 progress tracker (`2019-2022_coordinator-tracker.xlsx`: per state and year, which editing and analysis steps were done, in cell colours keyed to a legend "Issues", "Done", "Still running", "No data" written beside the first states; notes: Tennessee 2021 "Missing data", Arkansas 2021 "Missing PFDN", Ohio's county "???"), the 2019–22 NMA input, the upload tool's per-trial parquet exports, the analyst's codebook and count check, and the 2009–16 treatment master list (`treatment-master-list_2009-2016.xlsx`: the soybean white mold trials' list, not corn's, with the 2015 MN and NJ and 2016 MN trials the white mold dataset lacks; DI53).

Not collected: the 2019–2022 ANOVA workbook's second copy in the 2026-12-11 share (identical to the one collected), the 2020 and 2022 uniform-trial workbooks of the 2026-12-14 share (every yield is in the plot workbooks already collected for those years), the published Dryad datasets, analysis outputs. The 2009–16 white mold network meta-analysis files in the same share are soybean's (below).

## Soybean (`soybean-white-mold`)

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Standardised environment files | `raw/environments/` | plot | 32 environments 2017–2024 in one layout (the original analyst's); 31 xlsx and Environment_12 only as csv |
| Yearly workbooks 2019–2024 | `raw/yearly/<year>/` | plot | 22 workbooks, each with its own layout; 2021 also has a compiled workbook |
| Master file 2019–2023 | `raw/master/` | plot | combined plot data and trial metadata, the coordinator's analysis |
| Original environment exports | `raw/environments/originals/` | plot | the 32 environments as first compiled, before the analyst's fixes (`.` for missing, rep codes 22/33/44 in environment 1, no stage for at-planting products); from the second share |
| White mold trials 2009–2016, compiled | `raw/2009-2016/2009-2016_full-dataset.xlsx` | plot | 26 trials, 2,180 plots: DeKalb IL (2009–11, 2013–14), Iowa (2014–16), Michigan (2013–16), Wisconsin (2013–16); the plots, the treatment master list, the state teams' treatment lists and the analyst's product coding. Brought by the maintainer 2026-12-16, unchecked (DI53) |
| White mold trials 2009–2016, as analysed | `raw/2009-2016/2009-2016_primary-anova_analysed.xlsx` | plot, trial means | the original analyst's version of the same plots for the 2009–16 network meta-analysis (from the 2023 corn share): the dataset's values beside the analyst's corrections, 29 trials (the 26 and 2015 MN, 2015 NJ, 2016 MN), the per-trial ANOVA means. Source of 2013 WI DS9_MANA's yields; for checking otherwise (DI53). Its SAS input (the plots rounded to 0.1) and the meta-analysis program (its trial means) are not collected |

Reference: the upstream pipeline's output (`soybean_250401_pipeline.xlsx`, 316 rows, with a `programs` column added later; `soybean_250401_pipeline_original.xlsx` and `.parquet` without it), three earlier pipeline snapshots (`pipeline-snapshots/`, January–March 2025), the pipeline's program definition (`draft_program_250321.xlsx`), the analysis dataset (`soybean_250401_clean.csv`, 256 rows, 30 environments) and the program counts. `templates-legacy/upload-tool_validation-rules.xlsx`: the upload tool's accepted values for soybean.

**Second share (2026-12-11, `soybean-white-mold-data`):** the upstream pipeline's data folder. Its standardised environment files are the ones we already had (same content); new are the original exports, the snapshots, the program definition and the validation rules. It answers none of the open questions: the originals are the analyst's compilations, not the cooperators' workbooks (S1 stays open).

## Soybean foliar (`soybean-foliar`)

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| 2022–2025 uniform foliar fungicide trials, the original analyst's pipeline input | `raw/2022-2025_uniform-trials_plots.xlsx` | plot | 91 trials (environments) in 22 states, 3,977 plots, one sheet in the white mold environment files' layout; brought by the maintainer 2026-12-14 |
| 2022–2025 uniform trials, the intermediate compilation (the pipeline input's parent sheet, per-year sheets, an older compilation, the treatment and state codes) | `raw/2022-2025_uniform-trials_combined.xlsx` | plot | 92 environments (2023 PA Rock Springs "not added" to the pipeline input), and 2022 AL in the older compilation; brought by the maintainer 2026-12-16 |
| 2024 uniform trials, the template the cooperators filled in, a sheet per state | `raw/2024_uniform-trials_state-sheets.xlsx` | plot | all 25 of 2024's trials (2024 LA a different trial from the compiled one, DI54) and 2023 VA Suffolk; the protocol's treatment list; brought 2026-12-16 |
| The cooperators' own workbooks, 2022–23 (and Iowa's 2024) | `raw/originals/<trial>.xlsx` | plot | 30 of 2022–23's 36 trials (Kansas: two files a trial), and 2024 IA Ames; ARM exports, field sheets, analyses; brought 2026-12-16. The source of DI54's corrections |
| 2025 uniform trials, the template the cooperators filled in, a sheet per state | `raw/2025_uniform-trials_state-sheets.xlsx` | plot | 24 of 2025's 30 trials (none for IA, MI, OK, PA ×2, VA), the protocol's codes; every yield as compiled; the source of DI54's 2025 corrections and additions (KY's dated ratings); brought 2026-12-18 |
| 2026 uniform foliar fungicide trials, the cooperators' sheets in one workbook | `raw/2026_uniform-trials.xlsx` | plot | 19 trials in 14 states, 908 plots, a sheet per trial and the protocol's treatment codes; brought by the maintainer 2026-12-15 |

No legacy analysis of these trials. The pipeline input was checked against the cooperators' workbooks and the intermediate compilation (2026-12-16, DI54) and the 2025 template (2026-12-18): corrected from them in `adapters/soybean_foliar_corrections.py`. Every 2024–26 plot is cross-referenced against its year's protocol (`checks/soybean_foliar_protocol.py` → `docs/soybean-foliar-protocol-check.md`, DI55), and the cooperators' codes decide a treatment's product where they give the code's product, a name of it or its active ingredients (the code rule). Without a workbook still: six 2025 trials and a few 2022–24 trials (F21).

**Share of 2026-12-18 (`soy-foliar-20261218`, 32 files):** only the 2025 template is new. Not collected: 20 files identical to collected ones; ten with the same data re-saved (the 2022 IA, IL, KY and MI and 2023 MI, MS Stoneville_2 and ND workbooks, the 2024 template, the 2026 workbook: same cells, or the same plots re-sorted or with columns swapped); two slide decks of the coordinator's yearly updates (pooled 2022 and 2023 treatment means, not trial data). The 2026 sheets are the cooperators' own, each edited differently (DI48); one (2026 NY Geneva) rated white mold, curated on the system's White mold sheet.

## Alfalfa (`alfalfa-foliar`)

| Source | Folder | Level | Coverage |
| --- | --- | --- | --- |
| Upload-tool workbooks 2011–2020, full precision ('Updated Final Meta Standardized Nov1-24'; the adapter's source since 2026-12-16) | `raw/upload-tool-2024-11/` | plot | 135 workbooks, one per site × year × cut (× cutting interval × variety): the 105 below at full precision, and 30 more (2017 Arlington MBI106-12; 2017 and 2018 Arlington Priaxor; 2019 Arlington cut 2); brought by the maintainer 2026-12-15 |
| The same, a week earlier ('Final Alfalfa Meta Disease Raw 10-23-24') | `raw/upload-tool-2024-10/` | plot | 79 workbooks, not split by variety or interval; the disease columns as recorded (lower and upper canopy apart, the stem counts of 2012 Syngenta). Not converted (DI49) |
| The research station's workbooks (ARM protocols, randomizations, plot sheets, its own analyses) | `raw/originals/` | plot | 2016: 16212 (with 2015's 15218 protocol), 16213; 2017: 17218–17221; 2018: 18224, the Priaxor study (map and ratings, no yields), 18252 (the long-term trial's seeding year: protocol and one rating sheet); 2019: 19208; 2020: 20260; and its 2011–2014 compiled sheet (a sheet per site-year, no plot numbers, forage quality columns). For checking and for what the protocols settle (DI49) |
| Upload-tool workbooks 2011–2020, rounded copies (superseded) | `raw/upload-tool/` | plot | 105 workbooks, the same rows as the 2024-11 ones with yields rounded to 1–2 decimals; the adapter's source until 2026-12-15 |

Reference: the upstream pipeline's output (`alfalfa_250109_pipeline.csv`, 312 rows, 105 trials), and the analyst's 2024 list of trials and moderators (`alfalfa_2011-2020_trial-list.xlsx`: fungicide, insecticide, variety and diseases per trial-cut), which named 3 trials and one cut we had no data for until the 2026-12-15 share (DI36, DI49).

Not collected from that share: its per-year workbooks ('Raw Data - Alfalfa 10-23-24/20xx Alfalfa …', the 10-23-24 per-cut rows stacked by year: same rows and yields) and two copies of 'Draft Template.xlsx' (a blank upload sheet). Checks: every yield of the 21 clean trials with an original is in it (`checks/alfalfa_originals_parity.py`, 1651 of 1651); the legacy pipeline's rows, which were built from the rounded copies (`checks/alfalfa_upload_parity.py`: 295 of 312 match within the copies' rounding, 3 differ only in the legacy plot count (DI18), 6 are 2014 Arlington 2's (a copy, not curated), 6 pool plots by what the sheets listed rather than what was sprayed, and 2 are 2020 Priaxor plots the legacy dropped (A6)).

## Checked, not collected

On 2026-12-12 every data file in the legacy folders (845 spreadsheets, CSV, parquet, SAS, R data and archives, outside the agent prototype and R/git internals) was checked against `data/sources.csv`: 512 are collected files byte for byte. The rest, opened where it mattered, hold no trial data we lack:

- **The same data in another form:** soybean `soybean-white-mold-data/raw_data/Environment_*.xlsx` and `manuscript/mechanistic/raw_data/orginal_csv/*.csv` (31 each) match the collected environment files and originals cell for cell (dates and thousands separators formatted differently); the `(1)` copies of the soybean pipeline outputs and snapshots are identical to the collected ones; the 2021 white mold SAS program (`2021_WM_UFT_GLIMMIX.sas`, 274 plots as `CARDS`) has every yield in the collected 2021 compiled workbook.
- **Corn analysis datasets** (`corn2023*.csv`, `inputv1_fromsas.csv`, `data_snapshot_*`, the `old_corn_*` snapshots, the manuscript's working tables): every trial in them is in the export or the legacy fit input. The working tables' 'Pri.Sec.Dis list' is one sample plot per trial, listing its diseases.
- **Not trial data:** the legacy apps' `.rds` and `.RData` files and program lists, analysis outputs and results tables, papers, manuscripts, slides, meeting notes, data-entry templates, `.bak` result tables.
- **Not ours:** `NMA data sample file.xlsx` (2018–19 Iowa trials of soybean foliar products, an example table for the corn manuscript's revision). Skipped on purpose, as above: the Dryad archives. (The 2009–16 white mold network meta-analysis dataset, skipped until 2026-12-16, is now collected as the analysed version of the 2009–2016 trials.)

## Costs (`data/costs/`)

Seven files in `costs/raw/`: the 2024–25 U.S. fungicide cost summaries (all products; main corn products), the 2023 corn treatment costs used by the corn manuscript, the soybean program costs and price points, and two *different* copies of the 2025 alfalfa cost survey (the app's and the analysis repo's).

## Curation status

| System | Source | Clean trials | Not converted |
| --- | --- | --- | --- |
| corn-foliar | upload-tool workbooks 2019–2025 (`adapters/corn_upload.py`) | 129 of 131 (one withheld from the export: 2019_WI_Columbia_2, a copy of 2019_WI_Columbia, DI56) | 2024 GA, both versions (DI2); the 10 pre-edit `originals/` (DI3) and 3 `dropped/` (DI4) wait on answers |
| corn-foliar | 2022 uniform trials workbook, state sheets (`adapters/corn_uniform_2022.py`) | 21 of 21 | none (DI20) |
| corn-foliar | 2019 and 2020 uniform-trial plot workbooks (`adapters/corn_uniform_2019_2020.py`) | 46: the 44 trials of these years first curated from their means (same trial IDs), 2019 AL Baldwin's May planting and 2020 MO Knox | none (DI26–DI30) |
| corn-foliar | 2021 uniform and 2021–22 Xyway plot workbooks (`adapters/corn_uniform_2021_2022.py`) | 42: the trials first curated from their means (same trial IDs) | 21_MI_1-Xy's sheet (its plots come from the upload-tool workbook, DI35) |
| corn-foliar | coordinator's ANOVA workbook 2019–2022, trial means (`adapters/corn_trial_means.py`) | none: every trial has plot data now (DI1) | all 108, whose plots are the source |
| alfalfa-foliar | upload-tool workbooks 2011–2020 at full precision (`adapters/alfalfa_upload.py`; plots and treatments from the originals for 16213, 17218, 17219 and 19208) | 26 site-year trials from all 135 files (2026-12-16; 24 before) | 14_Arl, a copy of 14219's plots (DI49) |
| soybean-white-mold | standardised environment files 2017–2024 (`adapters/soybean_environments.py`) | 32 of 32 environments (environment 12 rebuilt from its yearly workbook and the master file, DI25) | the yearly workbooks are not converted: they are the originals of most environments, kept for checking (DI6) |
| soybean-white-mold | 2009–2016 compiled dataset (`adapters/soybean_wm_2009_2016.py`) | 26 of 26 trials; 2014 WI 14208 without white mold ratings, 2015 IA Manilla without its (copied) check | the analysed version's 2015 MN, 2015 NJ and 2016 MN trials (S17) |
| soybean-foliar | 2022–2025 uniform-trial pipeline input (`adapters/soybean_foliar_uft.py`), corrected from the cooperators' workbooks (`adapters/soybean_foliar_corrections.py`, DI54) | 91 of 91 environments (2023 MS Stoneville, 2024 LA Winnsboro and 2025 AL Tallassee withheld from the export, DI54, DI46) | the workbooks, the 2024 and 2025 state sheets and the combined file: read for the corrections and additions only (DI54) |
| soybean-foliar | 2026 uniform-trial workbook, a sheet per trial (`adapters/soybean_foliar_uft_2026.py`) | 19 of 19 sheets | none (DI48) |

Parity with the legacy datasets (`curation/checks/`): corn upload-tool trials 897 of 914 legacy treatment summaries reproduced (the rest are legacy pooling, DI16); corn 2022 uniform trials all 21 match the compiled sheet plot for plot and all 210 legacy treatment means are reproduced (with legacy errors in 12 of them, DI21); corn trial means (`corn_trial_means_parity.py`): the workbook's 2022 uniform means agree with the plots except 22_IA_1's rep count (DI21) (before 2026-12-14 it also reproduced all 274 legacy fit rows of the 42 means-only trials, now curated from plots); corn 2021 uniform and 2021–22 Xyway trials (`corn_uniform_2021_2022_parity.py`): all 42 match their compiled sheet plot for plot; 40 reproduce every workbook mean and the MSE (with the workbook's choices: one untreated check in the 2021 uniform analyses, a rep-fixed ANOVA in seven trials), 2021 AR Jefferson needs yields for two blank plots (C28) and 2022 AL Baldwin Xyway has no data for two treatments; 321 of 323 workbook means and 272 of 276 legacy fit rows exact (DI39); corn 2019–20 uniform trials (`corn_uniform_2019_2020_parity.py`, which refits the coordinator's mixed model): of the 44 trials in the ANOVA workbook, 33 reproduce every workbook mean and the MSE, 4 every mean but not the MSE, 7 every mean within 1 bu/A but not all exactly; 545 of 574 workbook means and 419 of 483 legacy fit rows exact, the rest within 1 bu/A, each trial's difference explained (DI28–DI30); alfalfa 295 of 312 within the rounded copies' rounding, the rest explained (DI18, DI49), and every yield of the 21 trials with an original in it; soybean all 316 (280 directly, 36 after the legacy pipeline's timing relabels, DI19). Soybean 2009–2016 (`soybean_wm_2009_2016_parity.py`, against the analyst's version): every plot of the 26 trials found, every yield equal but the blanked ones (2015 IA Manilla's copied check, 2014 IA's −0.27), the index equal on every plot in 18 trials and on all but one or two in 11 and 14 IL, different where DI53 says why (the analyst recomputed 2014 MI and 2016 IA; 2014 WI and 2015 IA ADAMA have no clean index), and the analyst's own incidence changes listed (2009, 2010 and 2014 IL, S15); the analysis's treatment means differ from plot means where plots are missing (its lsmeans carry rep effects).

## Problems

The problems found in the data and in the original analyses (DI1–DI55: what each affects, what we did, its status) are in `../problems.md`; the questions they raise for the trial teams, in `../questions.md`.
