# Problems with the trial data and the original analyses

Every problem found while bringing the legacy fungicide trial data into the data template: in the data as it reached us (missing files, entry errors, unclear products or units), and in the original analyses built from it (pooled treatments, wrong counts, mislabelled programs). Each says what it affects, what we did about it, and what would settle it. Those only the trial teams can answer are asked in `questions.md`, by question ID (C#, S#, F#, A#, K#).

- **IDs** (DI#) are stable: never renumbered, new ones at the end. Code, provenance sheets and `docs/data-inventory.md` cite them.
- **Kind:** *data* (the source files), *analysis* (the legacy analyses or tools), *product* (the product list).
- **Status:** *open* (waiting on an answer or on files), *worked around* (the clean data handles it, noted in each trial's Provenance sheet; kept for the record), *for the analysis* (the clean data keeps everything apart; the analysis decides), *resolved* (answered or fixed; the entry says how and when).
- **When an answer arrives:** record it under the question in `questions.md` and move the question to Answered there; update the problem here (what changed, the date, status); fix the clean workbooks in place with a Provenance entry. A problem stays listed when resolved.

Problems in the legacy ROI app's models and parameters (rather than the trial data) are in the ROI repo's `docs/legacy-audit.md`.

| ID | System | Problem | Kind | Status | Questions |
| --- | --- | --- | --- | --- | --- |
| DI1 | corn | 2019–2022 plot data missing (found: 2019–20 on 2026-12-11, 2021–22 on 2026-12-14) | data | resolved | C1 |
| DI2 | corn | 2024 GA: two versions, half the trial uploaded | data | open | C7 |
| DI3 | corn | 10 workbooks edited after receipt, changes unrecorded | data | open | C9 |
| DI4 | corn | 3 trials dropped, reason unrecorded | data, analysis | open | C8 |
| DI5 | corn | 2022: two trial-ID schemes | data | resolved | |
| DI6 | soybean | originals missing for six environments | data | open | S1 |
| DI7 | soybean | two environments left out of the analysis | analysis | open | S2 |
| DI8 | soybean | 2024 IN never standardised | data, analysis | open | S3 |
| DI9 | soybean | 2017–21 environment files lack treatment numbers | data | worked around | |
| DI10 | alfalfa | rates pooled; rates and labels disagree | analysis | for the analysis | A2 |
| DI11 | costs | two different 2025 alfalfa cost surveys | data | open | K1 |
| DI12 | all | upload tool writes missing as `NA`, "not applied" as 0 | data | worked around | |
| DI13 | soybean | code names that are registered products | product, analysis | worked around | S6 |
| DI14 | soybean | products without a white mold claim | product | for the analysis | |
| DI15 | soybean | legacy programs ignore rate and method | analysis | for the analysis | |
| DI16 | corn | legacy upload tool pooled rates and placements | analysis | for the analysis | C4 |
| DI17 | corn | data-entry errors in upload-tool workbooks | data | worked around | C12 |
| DI18 | alfalfa | structure left implicit; units missing; odd yields (partly settled by the originals, DI49) | data, analysis | worked around | A1, A2, A5 |
| DI19 | soybean | environment-file errors; legacy timing relabels | data, analysis | worked around | S8, S9 |
| DI20 | corn | 2022 uniform trials: source problems | data | worked around | C13–C17 |
| DI21 | corn | 2022 uniform trials: legacy analysis errors | analysis | for the analysis | |
| DI22 | all | products we can't identify or pin down | product | open | C2, C3, C5, C6, C10, C11, S4, S5, S7, A3, A4 |
| DI23 | corn | ANOVA workbook: trial IDs on the wrong rows | data | worked around | |
| DI24 | corn | ANOVA workbook: entry problems | data | worked around | C18 |
| DI25 | soybean | environment 12 has no treatments | data | resolved | S10 |
| DI26 | corn | 2019 AL Baldwin: two plantings in one block, the later one partly copied | data | worked around | C19 |
| DI27 | corn | 2020 MO: Knox missing from the ANOVA workbook and without a check; dates split by treatment | data | open | C22 |
| DI28 | corn | ANOVA workbook pools experiments the plots keep apart (2019 TN, 2020 AR, 2020 ON) | analysis | for the analysis | C23 |
| DI29 | corn | 2019–20 uniform trials: repeated treatments and extra checks | data, analysis | worked around | C20, C21 |
| DI30 | corn | 2019–20 uniform trials: entry errors in the plot and ANOVA workbooks | data | worked around | C21, C24 |
| DI31 | soybean | trials whose responses look wrong (found by the fit) | data | open | S11 |
| DI32 | alfalfa | a check plot ten times its neighbours (2016 Arlington, cut 3) | data | worked around | A7 |
| DI33 | alfalfa | what the 30- and 40-day cutting intervals are | data | open | A8 |
| DI34 | corn | gaps found by the ROI fit (no severity, unknown timings, off-label and missing rates) | data | open | C2, C15, C17 |
| DI35 | corn | 21_MI_1-Xy is the upload-tool trial 2021_MI_Foliar728: in the legacy fit twice | data, analysis | worked around | C25 |
| DI36 | alfalfa | 3 trials and one cut named in the analyst's trial list, with no data anywhere (found 2026-12-15, DI49) | data | resolved | A10 |
| DI37 | corn | found by the D16 fits: a low check (2025 AL Escambia) and a weaker response in the South | data, analysis | open | C26, C27 |
| DI38 | corn | the negative-control screen (D21): 2025 AL Escambia's additive treatments gain +71% over its check | data | open (left out of the fit) | C26 |
| DI39 | corn | 2021 uniform and 2021–22 Xyway trials: source problems, and how the ANOVA workbook was computed | data, analysis | worked around | C25, C28, C30 |
| DI40 | corn | 2019 MO Boone: an early planting no analysis used | data | open (held out) | C29 |
| DI41 | soybean foliar | 2022–25 uniform trials: only the analyst's compiled sheet; no rating dates, protocol or cooperators' files | data | open | F1 |
| DI42 | soybean foliar | layout errors: plot numbers, scrambled reps, a treatment number used twice, repeated and missing checks, a trial without yields | data | worked around | F2, F3, F4 |
| DI43 | soybean foliar | product names the list can't pin down (Badge, Oxidate, Revylok, Fortuna 75 WDG, SYG-1001, generic Quilt; Topguard, Echo, Equus and Topsin read as the 2022–23 workbooks name them since 2026-12-18, 2024–26 pending F5) | product | open | F5, F10 |
| DI44 | soybean foliar | disease ratings: scales not stated and inconsistent, one value per plot, no dates | data, analysis | open | F6 |
| DI45 | soybean foliar | trial details: location and county swapped, Excel fill-down errors, a planting year typo | data | worked around | F7 |
| DI46 | soybean foliar | responses that look odd (2025 AL Tallassee, 2024 MS Stoneville, four single plots); 2025 AL Tallassee withheld on its cooperator's note | data | open (Tallassee withheld) | F8 |
| DI47 | all | county and town names that don't match the Census gazetteer: typos, numbers added, county and town swapped (fixed, trial IDs with them); station names as the town (open) | data | open | |
| DI48 | soybean foliar | 2026 uniform trials: every cooperator edited the sheet differently: headings, shifted and missing columns, fill-downs, unnumbered or unrecorded treatments, substitutions | data | worked around | F9–F14 |
| DI49 | alfalfa | 2026-12-15 share: the upload sheets at full precision (our copies were rounded) and the station's originals; programs the sheets misstate, a trial that copies another, merged disease measures, applications the sheets list but the originals don't | data, analysis | worked around (open: A11–A14) | A11–A14 |
| DI50 | soybean foliar, corn foliar | blank disease ratings mean not found: the teams scout for every foliar disease at each rating and record only those they find | data | done | F6 |
| DI51 | soybean foliar, corn foliar | severity scales inferred per trial: 0–9 scores (MS, NC, LA, AR) converted to %; trials of unknown scale withheld | data, analysis | worked around (an inference; F6 open) | F6 |
| DI52 | corn | North Carolina's 2024–26 trials: ratings and yields thought invalid, withheld from the export | data | withheld | |
| DI53 | soybean | 2009–2016 white mold trials (IL, IA, MI, WI): the white mold columns mean different things per trial (whole-plot severity with a miscomputed index, swapped or fractional columns, a 1–4 scale, a count, incidence and index from different plants), a generated yield series, a copied check, plot and rep errors, trials without a location | data, analysis | worked around | S12–S18 |
| DI54 | soybean foliar | the cooperators' 2022–23 workbooks against the compiled 2022–25 sheet: values copied faithfully, but a treatment layout in plot order, diseases under the wrong column or from the wrong rating, a scale read as %, dry-matter yields, a lost yield; two trials contradicted by their sources. The 2025 template (2026-12-18): KY's frogeye one reading of three, NC Rocky Mount's row width, LA's Trivapro timing and dates | data | worked around (open: F15–F21) | F15–F21 |
| DI55 | soybean foliar | the trials against their protocols (2024–26): codes used as list places or last year's codes, substitutions in the protocol's codes, brands and generics of the code's product, rates and timings that differ; the code rule | data | worked around (open: F18, F22) | F3, F9, F18, F22 |
| DI56 | corn | 2019_WI_Columbia_2 is a copy of 2019_WI_Columbia (the 2019 'Rodeo' workbook holds the other's plots) | data, analysis | worked around | C31 |

## Corn

### DI1. 2019–2022: most uniform-trial plot data is missing

- **Kind:** data · **Status:** resolved (2026-12-14) · **Questions:** C1
- **Affects:** 87 of the 154 trials from 2019–22 (43 since the 2019–20 plots were found, below) in the legacy corn fit: the 2019–2021 uniform trials and the 2021–22 Xyway coordinated trials (`-Xy`, 13 of them from 2022).
- **Found:** 67 have plot data (46 upload-tool files, and the 21 uniform trials of 2022 from the compiled workbook, DI20). For the rest we have only the coordinator's ANOVA workbook (treatment and check means, MSE, rep count) and, for one trial (2019 IA O'Brien), a SAS program with the plots as `datalines`.
- **Done:** the 87 trials (now 43) are curated from the ANOVA workbook's means (`adapters/corn_trial_means.py`): Trial and Treatments as for any trial, and a Trial means sheet (treatment means of yield and foliar severity, plots behind each, MSE, p-value). The export flags them (`data_level` = `means`) and writes the means to `trial_means.csv`, so the analysis can use them where plot data is missing. All 760 legacy fit rows for them are reproduced (`checks/corn_trial_means_parity.py`); see DI23 and DI24 for what the workbook needed. Replace each with its plot data if it turns up.
- **2026-12-11, partly settled:** the maintainer found the coordinator's 2019 and 2020 uniform-trial plot workbooks (one sheet per state; collected as `raw/coordinator/2019_uniform-trials_plots.xlsx` and `2020_uniform-trials_plots.xlsx`). They hold the plots of all 44 means-only trials of 2019–20, now curated from them (`adapters/corn_uniform_2019_2020.py`, same trial IDs, replacing the means-only workbooks), plus two trials the ANOVA workbook lacks (2019 AL Baldwin's May planting, DI26; 2020 MO Knox, DI27). The workbook's means are the coordinator's mixed-model LS-means (SAS `GLIMMIX`, random reps), which `checks/corn_uniform_2019_2020_parity.py` refits: matching each workbook row to the plots of its own products: 32 of the 44 trials reproduce every workbook mean and the MSE, 3 every mean but not the MSE, 9 every mean within 1 bu/A (four of them through a row that matches only another product's plots: 19_IL_4, 19_ON_1, 20_AR_1, 20_MO_1, explained in DI29 and DI30); none differ by more. Every difference is explained in DI28–DI30 (pooled experiments and entries, slips in the workbook). 2019 AL Baldwin matches exactly once its two plantings are read apart (DI26); the tracker's "Issues" beside Alabama is the legend of its colour code, not a status. Still means-only: the 43 trials of 2021 (uniform and Xyway) and 2022 (Xyway).
- **2026-12-12:** searched the upload-tool workbooks for the rest: one, 21_MI_1-Xy, is `2021_MI_Foliar728` (DI35), now curated from those plots only. Still means-only: 42 trials.
- **2026-12-14, resolved:** the maintainer found the coordinator's 2021 uniform, 2021 Xyway and 2022 Xyway workbooks (collected as `raw/coordinator/2021_uniform-trials_plots.xlsx`, `2021_xyway-trials_plots.xlsx`, `2022_xyway-trials_plots.xlsx`; each the cooperators' state sheets and the coordinator's compiled sheet). They hold the plots of all 42 means-only trials, now curated from the state sheets (`adapters/corn_uniform_2021_2022.py`, same trial IDs, replacing the means-only workbooks); no corn trial is means-only now. `checks/corn_uniform_2021_2022_parity.py`: every trial's yields match its compiled sheet plot for plot; 40 of the 42 reproduce every ANOVA workbook mean and the MSE once the workbook's own choices are known (one untreated check in the 2021 uniform analyses; a rep-fixed ANOVA in seven trials with missing plots, DI39), and the other two are explained (2021 AR Jefferson needs yields for two blank plots, C28; 2022 AL Baldwin Xyway has no data for two treatments). 321 of 323 workbook means and 272 of 276 legacy fit rows are exact. The same share brought the 2019 workbook in the coordinator's compiled form (`2019_uniform-trials_compiled.xlsx`): the same plots as the 2019 plot workbook, plus a Boone, MO planting no analysis used (DI40). Its 2020 and 2022 workbooks hold the plots already collected (every yield matches) and are not collected.
- **Settles it:** the per-trial plot files or SAS `datalines` from the trial coordinator.

### DI2. 2024 GA: two versions, half the trial uploaded

- **Kind:** data · **Status:** open · **Questions:** C7
- **Affects:** 24_GA_UFT, not converted.
- **Found:** `24_GA_UFT.xlsx` (the upload tool's file, used by the legacy fit) has 16 plots and 4 programs (check, Aproach Prima, Trivapro, Veltyma). `24_GA_UFT(1).xlsx` has 48 plots and 8 programs (adding Absolute Maxx, Delaro, Delaro Complete and USF0115, names with the adjuvant appended). Only 8 of the 16 uploaded plots match the larger file on plot, product and yield. The larger file is a working copy: 12 plots (timing R1) have no product name and 5 stray rows below the data repeat other plots' yields.
- **Settles it:** which version is right, and what USF0115 is.

### DI3. Workbooks edited after receipt

- **Kind:** data · **Status:** open · **Questions:** C9
- **Affects:** 10 contributed trials 2019–22 (WI foliar and Xyway): the clean files come from the edited versions; `raw/upload-tool/2019-2022/originals/` holds the pre-edit copies, and they differ.
- **Done:** not yet. Diff each pair and record what changed in the clean file's provenance.
- **Settles it:** the reasons for the edits, if anyone recorded them.

### DI4. Three trials dropped, reason unrecorded

- **Kind:** data, analysis · **Status:** open · **Questions:** C8
- **Affects:** 21 LA Xyway3, 22 IN Xyway1 and Xyway2 (`dropped/`), excluded from the legacy fit; not converted.
- **Settles it:** why they were dropped; convert them if the reason doesn't hold.

### DI5. 2022: two trial-ID schemes

- **Kind:** data · **Status:** resolved (2026-12-11)
- **Found:** the 2022 compiled workbook names trials by county (`22-IA-Boone-1`), the analysis by number (`22_IA_1`).
- **Done:** each trial's untreated-check mean and plot count match exactly one legacy trial. The mapping is `TRIALS` in `curation/adapters/corn_uniform_2022.py` (e.g. Boone-1 is 22_IA_0, Boone 22_IA_1, Chatham-Kent-1 and -2 are 22_ON_1 and 22_ON_2, Suffolk 22_VA_2), and each clean trial records its legacy ID.

### DI16. The legacy upload tool pooled treatments the source keeps apart

- **Kind:** analysis · **Status:** for the analysis · **Questions:** C4 (placements)
- **Affects:** 15 trials: per-trial summaries merge Xyway LFR at different rates (5.9 and 11.8; 7.6 and 15.2 fl oz/A) and placements (in-furrow and 2x2), and Veltyma at 7 and 8 fl oz/A (19_WI_Foliar).
- **Done:** the clean files keep them apart; `curation/checks/corn_upload_parity.py` reproduces every other legacy summary (897 of 914).

### DI17. Data-entry errors in the upload-tool workbooks

- **Kind:** data · **Status:** worked around · **Questions:** C12
- **Found and done:** 2023_KS2 gives the year as 2003 (corrected to 2023: file name and planting date agree). Planting dates in another year than the trial: 21_IN_Xyway1 (2023-05-27), 2022_MI_Foliar014 (2021-05-24), 2022_MI_Foliar027 (2021-05-11), 2023_TN (2024-04-17): kept as recorded until C12 is answered. 2023_ND and 2025_DE (mycotoxin) record a severity of 0 with no disease name: kept in Source extras, not as ratings.

### DI20. 2022 uniform trials: problems in the source

- **Kind:** data · **Status:** worked around · **Questions:** C13–C17
- **Affects:** the 21 trials of `2022_uniform-trials_plots.xlsx`. The cooperators' state sheets are converted (they keep the rating dates, leaf position, moisture and test weight that the compiled sheet dropped); every trial matches the compiled sheet plot for plot.
- **Found and done:**
  - Virginia (22_VA_1 Nottoway, 22_VA_2 Suffolk) ran each timing as its own experiment, with its own untreated check and plots numbered 101–606: plot IDs prefixed `V12-` and `VT-` (C13). Suffolk numbers the VT set 1–6 again: renumbered 7–12, as in the protocol.
  - Suffolk rated only "Phomopsis sp.", not a corn foliar disease: kept in Source extras, not as ratings (C15).
  - Alabama has no rep column (read from the plot number's hundreds digit) and gives Lucento V12 and VT the same four plot numbers; Mississippi gives plot 403 to two plots: the second of each suffixed `b` (C14).
  - Ontario's rate column repeats the FRAC groups: the protocol rates filled in, noted on each application (C16).
  - Mississippi added Tilt 4 fl oz/A as treatments 7 and 14; trt 7 has no timing (C17). The cooperator's note about it is kept in Source extras.
  - Kansas has 12 yields below its plot data, without plots: kept in Source extras (C17).
  - Timings are kept as recorded (V10, V11, V12, VT, VT/R1, R1), not relabelled to the protocol's.

### DI21. 2022 uniform trials: errors in the legacy analysis

- **Kind:** analysis · **Status:** for the analysis
- **Affects:** the legacy corn fit input for the 21 trials (`reference/corn_2019-2024_fit-input.csv`); found by `curation/checks/corn_uniform_2022_parity.py`, which reproduces all 210 legacy treatment means from the clean plots.
- **Found:**
  - 22_IA_1 (Boone): every treatment's plot count is 4; the trial has 6 reps. Its inverse-variance weights are wrong.
  - 22_IA_0 and 22_IA_1 (both Boone trials): Lucento and Delaro Complete are swapped at the second timing (the means labelled Lucento are Delaro Complete's, and the reverse).
  - Only the first untreated check (trt 1) is used; the protocol's second check (trt 7) is ignored, including in Virginia, where it is the VT experiment's own check.
  - All timings relabelled V10 and R1, whatever the trial recorded (V10–V12, VT, VT/R1, R1).
  - Ontario's rates were taken as the protocol's without comment (DI20).
- **Cause:** the first two come from the coordinator's ANOVA workbook (`2019-2022_trial-means_anovas.xlsx`), which the legacy fit was built from: it labels the Boone-1 trial's rows 22_IA_1 too (DI23), gives the real 22_IA_1 rows Boone-1's rep count (4), and already has Lucento and Delaro Complete swapped at VT in both trials. `checks/corn_trial_means_parity.py` compares every workbook mean with the plots for the 21 trials that have both: these are the only differences.
- **Done:** the clean data has none of these; the new analysis starts from it.

### DI23. ANOVA workbook: trial IDs on the wrong rows

- **Kind:** data · **Status:** worked around
- **Affects:** `2019-2022_trial-means_anovas.xlsx`, sheet 'Compiled' (and the legacy fit built from it).
- **Found and done** (each fix agrees with the legacy fit input, noted in Provenance):
  - one 20_MO_1 row (Veltyma) is labelled 20_MO_2: read as 20_MO_1 (its check and MSE are 20_MO_1's);
  - the Boone County trial of 2021 is labelled 21_MO_1, like the Knox County one: read as 21_MO_2;
  - the 2022 Boone-1 trial (hybrid NK1082-5222A) is labelled 22_IA_1, like the Boone trial: read as 22_IA_0 (DI21).

### DI24. ANOVA workbook: entry problems

- **Kind:** data · **Status:** worked around · **Questions:** C18
- **Found and done:**
  - 20_TN_1 and 20_OH_1 have no county: Gibson (TN) and the town Columbus (OH) taken from the legacy fit input.
  - 20_TN_1's hybrid runs DKC6208, DKC6209 … DKC6221 down the rows, a spreadsheet fill series (probably DKC62-08 throughout): left blank on the trial, each row's value in Source extras.
  - Rep counts differ between treatments in six trials (e.g. 21_IN_2-Xy: 3, 4 and 6): each mean keeps its own; the check's is taken as the most common.
  - 22_AR_1-Xy (Pulaski) gives four planting dates, by treatment: kept per row in Source extras.
  - 22_AL_1-Xy has two treatments (Xyway LFR fb Topguard EQ, Topguard EQ) with no means: kept as treatments without means.
  - Rates written '8.35, 5' and '10.5 fb5', timings 'in furrow then VT/R1' and 'VT-R1': read as two rates, two timings and VT/R1.
- **2026-12-11:** the 2019–20 plot workbooks settle part of it: the 2020 Tennessee sheet has DKC6208 on every plot (the trial's hybrid now), no county for Tennessee or Ohio either (Gibson and the town Columbus kept, from the legacy fit input). The ANOVA workbook also swaps the planting dates of the two 2019 Indiana trials (the plot sheet: Tippecanoe 2019-06-04, Knox 2019-05-28).

### DI26. 2019 AL Baldwin: two plantings in one block, the later one partly copied

- **Kind:** data · **Status:** worked around · **Questions:** C19
- **Affects:** the Alabama sheet of `2019_uniform-trials_plots.xlsx` (36 rows); 19_AL_1.
- **Found:** the rows are two plantings. Planted 2019-03-19 (rows 18–37): five treatments × 4 reps (check, Trivapro and Headline AMP at R1 and R3), which reproduce the ANOVA workbook's 19_AL_1 exactly. Planted 2019-05-01 (rows 2–17): check, Trivapro R1, Delaro R1, Headline AMP R1, × 4 reps, which the workbook doesn't have; four of its plots repeat another plot's number and yield (Headline AMP 107, 205 and 410 are the March check's 107, 205 and 410; this planting's check 410 is the same plot again). Pooled, the two disagree with the workbook (2 of 5 means).
- **Done:** two trials: 2019_AL_Baldwin (March, legacy 19_AL_1) and 2019_AL_Baldwin_2 (May, no legacy ID), the four copied plots kept but excluded, with the reason.
- **Settles it:** whether the May planting was a trial, and its real plots 107, 205 and 410.

### DI27. 2020 MO: Knox missing from the ANOVA workbook and without a check; dates split by treatment

- **Kind:** data · **Status:** open · **Questions:** C22
- **Affects:** 2020_MO_Knox (new: 85 plots, 17 treatments × 5 reps) and 2020_MO_Boone (20_MO_1).
- **Found:** the Missouri sheet holds a Knox County trial the ANOVA workbook and the legacy fit lack. It has no untreated check: where Boone has the check, Knox has Aproach Prima at VT/R1 (and no Xyway treatments), so no treatment can be compared with a check (the ROI ingest drops it). In both trials the planting and harvest dates split by treatment, not by plot or rep: the first ten treatments in the sheet's order 2020-06-04 and 2020-10-19, the rest 2020-06-17 and 2020-11-09 (the ANOVA workbook gives Boone 2020-06-17).
- **Done:** Knox curated as written (the ROI ingest drops it: no check); the planting date left blank in both trials, the two dates noted in Provenance (harvest dates are per plot in Harvests).
- **Settles it:** Knox's check (or whether Aproach Prima stood in for it), and the two trials' planting dates.

### DI28. ANOVA workbook pools experiments the plots keep apart

- **Kind:** analysis · **Status:** for the analysis · **Questions:** C23
- **Affects:** 19_TN_1, 20_AR_1, 20_ON_1 in the ANOVA workbook and the legacy fit.
- **Found:** three trials are two experiments in the plot workbooks, each with its own untreated check, which the coordinator analysed as one trial of 4 reps (each mean then has 8 plots, reported as 4; the MSE is the pooled model's):
  - 2019 TN Gibson: two experiments with plots numbered from 101, harvested 2019-09-13 (Headline AMP and Trivapro at V10 and R1, Trivapro at both) and 2019-09-16 (Aproach Prima, Trivapro, Topguard EQ, Stratego YLD, Quadris). Both have a check and Trivapro at V10 and R1: the workbook's means pool them.
  - 2020 AR Jefferson: two blocks of the same 19 treatments × 4 reps under repeated headers, with the same plot numbers and different yields; the second block has the Xyway plots as untreated, and its header row is garbled ('#VALUE!', the hybrid's name as a header). The first block also gives four plot numbers to two check plots each.
  - 2020 ON Chatham-Kent (Ridgetown; 2020_ON_Ridgetown before DI47): two plantings (2020-05-05 and 2020-05-26), 15 treatments × 4 reps each, plots numbered range.plot (1.30–8.37 and 9.30–16.37).
- **Done:** each is one trial with two experiments (the Plots sheet's Experiment column: `E1`/`E2`, `B1`/`B2` with plot IDs prefixed, `planted 2020-05-05`/`planted 2020-05-26`), so each treatment is compared with its own experiment's check. The parity check reproduces the workbook's pooled means exactly.

### DI29. 2019–20 uniform trials: repeated treatments and extra checks

- **Kind:** data, analysis · **Status:** worked around · **Questions:** C20, C21
- **Affects:** six trials; what the ANOVA workbook did with each:
  - 2019 IL Champaign (19_IL_5): 28 entries per rep, several repeated (Trivapro 14 VT three times, Miravis Neo 14 VT three times, Delaro 8 VT, Lucento 5 VT and Quilt Xcel twice, four untreated; entry 1 written 'Untreated'/'Control' in rep 1). Each rep lists its plots in entry order, so entries are told apart (trt = entry). The workbook has 19 rows, two of them listed twice, from an analysis of some of the entries; its means are within 1 bu/A of entries' LS-means but not all exactly.
  - 2019 IL Warren (19_IL_4): Trivapro 14 R1 and Delaro 8 R1 twice per rep, with nothing to tell the two apart: one treatment each, two plots per rep. The workbook lists each twice with an eight-plot mean (Delaro's is the plots'; Trivapro's, 228.95, is not), so its model and MSE differ slightly.
  - 2019 IL White (19_IL_3): two untreated plots per rep; the workbook's check is the first of each rep (by plot number), its analysis leaves the second out. Kept as two treatments, 'Nontreated' and 'None (second)'.
  - 2019 IA Floyd (19_IA_3): a second check ('None 2'), left out of the workbook's analysis.
  - 2019 MO Boone (19_MO_1): Delaro 8 R1 listed twice, as two runs of four plots: two treatments; the workbook pools them (8 plots, reported as 4). The protocol's Lucento is missing from the trial: one of the two may be it.
  - 2020 IN Tippecanoe (20_IN_2): two runs of untreated plots (8): one check, as the workbook has it.
- **Done:** as above, noted in each trial's Provenance. The ROI ingest pools the untreated treatments of an experiment into its check, so White and Floyd's checks there include the plots the workbook left out.

### DI30. 2019–20 uniform trials: entry errors in the plot and ANOVA workbooks

- **Kind:** data · **Status:** worked around · **Questions:** C21, C24
- **Found and done in the plot workbooks** (each fix noted in Provenance as 'corrected'):
  - 2019 IA Boone and Floyd: the sixth rep of each fungicide is labelled one unit above the protocol rate (Trivapro and Miravis Neo 14.7, Veltyma 9, Quilt Xcel 11.5): read as 13.7, 8, 10.5. With them pooled, Boone reproduces the workbook's means and MSE exactly.
  - 2019 KY Caldwell: rep 1 gives the first timing as VT, reps 2–4 as R1: read as R1; one Veltyma plot at 8 fl oz/A read as 7.
  - 2019 LA Franklin: Miravis Neo at 3.7 fl oz/A (also in the workbook): read as 13.7.
  - 2019 MS Washington: plot 102 (rep 1) labelled None sits with Lucento VT/R1's other reps; only as Lucento do the workbook's Lucento and check means hold.
  - 2019 IL White and Warren: one Aproach + Tilt plot each at '6.8' (the others '6.8 + 4'): read as 6.8 + 4.
  - 2019 ON Chatham-Kent: the 'Replicate' column holds the treatment numbers; the rep is in the plot number (47xx–50xx). The trial was inoculated except for one check ('Checknoninoculated'), put in its own experiment so the treatments are compared with the inoculated check (as the workbook does). Rates are in L/ha (the header and the values say so).
  - 2020 AR, IA O'Brien and Washington, KY Caldwell: the Xyway LFR fb Lucento timings run 'IF + VT/R1', 'IF + VT/R2' … 'IF + VT/R4' down the reps (a spreadsheet fill series): read as IF + VT/R1. In Arkansas the treatment is also named 'XywayLFR' at 8.35 alone: read as the protocol's trt 11 (Lucento 5 fl oz/A at VT/R1).
  - 2020 IL St. Clair: no rates; the protocol's filled in. 2020 MS Washington: Tilt instead of Veltyma (the cooperator's note). 2020 ON: plot 8.3 is 8.30.
  - Delaware 2019 and 2020: the 'Total foliar disease severity' column (0–10) is not a total of the ratings (GLS 45–85 in 2019): kept in Source extras. The workbook's severities are the GLS rating (2019) and GLS + Curvularia (2020).
  - Mississippi: severities are percentages converted from a 0–9 score (the conversion table is beside the data); the 2020 header says '(0-9)'.
  - Severities as 'Pmaydisear' (2019 Warren; *Phyllachora maydis*, tar spot, on the ear leaf?) and 'Rust' (2020 IA Boone) are kept in Source extras, not filed under a disease; 'Diplodia leaf streak' (2019 KY) added to the disease list.
- **Found in the ANOVA workbook** (the plots are the source now; the legacy fit inherited these):
  - 19_IA_1 (O'Brien): Veltyma 233.6 and 233.4; the plots, and the coordinator's own SAS program for the trial, give 233.16 and 233.88.
  - 19_ON_1: Headline has Delaro's numbers (168.87; the plots give 158.8); the MSE (126.66) is not reproduced (89.23 from the plots).
  - 19_SD_1: 'Headline' 174.66; the plots give 174.76.
  - 20_MO_1: the workbook's Veltyma R3 and Xyway LFR fb Lucento rows both carry about Trivapro R3's value (117.21, Trivapro R3's plots 117.12); the plots give Veltyma R3 94.05 and Xyway LFR fb Lucento 134.12 (LS-mean 132.8). The other means are within 0.2 bu/A of the plots' LS-means. Unless the plot sheet's Veltyma R3 and Trivapro R3 labels are swapped (C24).
  - 20_MS_1: the check mean (230.73) and MSE need a yield of about 236.8 for plot 101, blank in the plot sheet.
  - 20_IA_3: Revytek 176.66; the plots give 176.645.

### DI34. Corn: gaps found by the ROI fit

- **Kind:** data · **Status:** open · **Questions:** C15, C17 and C2 where they apply
- **Found** (ROI fit, 2026-12-11, `pipeline/build/corn/report.md`):
  - No foliar severity, so out of the fit at the time (*since DI50, 2026-12-16, a blank rating is 0: these trials enter at severity 0, but for the two of 2022 IA, left out for other reasons*): 2020, 2021 and 2023 ND Cass; 2021 NE Clay; 2021 SD Brookings; 2022 IA Hancock and O'Brien; 2022 VA Suffolk (C15); 2023 KS Labette; 2024 OK Payne; 2025 ND Cass 1 and 2.
  - Foliar timing '?': 2019 IL Champaign (Trivapro 14, Miravis Neo 14, Priaxor fb Veltyma), 2022 MS Washington Tilt (C17), 2025 IN Porter and Tippecanoe 3 (Revytek), 2025 MI Ingham 2 (Lucento + azoxystrobin).
  - Rates outside the corn label: Revytek 7, Tilt 7, Topguard EQ 10 fl oz/A, Caramba 0.05 L/ha (C2); Ontario's L/ha rates against the US label (Proline 0.315, Miravis Neo 1.75 L/ha).
  - Rates not recorded: Trivapro (3 rows), Veltyma, a Topguard EQ / Adastrio treatment. No corn label range for Aproach (2019 IL Aproach + Tilt).
- **Done:** left out of, or counted in, the fit by reason.

### DI35. 21_MI_1-Xy is the upload-tool trial 2021_MI_Foliar728

- **Kind:** data, analysis · **Status:** worked around · **Questions:** C25
- **Found** (2026-12-12, searching the upload-tool workbooks for DI1's missing plots): the upload-tool workbook `2021_MI_Foliar728` (Ingham, 6 reps, planted 2021-05-13, DKC 55-85) holds the plots of 21_MI_1-Xy in the ANOVA workbook: the same five treatments, and every treatment mean is the same to 0.01 bu/A (check 277.09, Xyway LFR 273.01, Xyway LFR fb Topguard EQ 281.16, Topguard EQ 280.17, Veltyma 281.07). The legacy fit input has the trial twice (21_MI_1-Xy, 3 rows, and 2021_MI_Foliar728, 4 rows, same check mean and MSE 114.55), so the legacy analysis counted it twice. The two disagree on one rate: Xyway LFR fb Topguard EQ is 15.2 + 5 fl oz/A in the plots, 10.5 fb 5 (the Xyway protocol's) in the ANOVA workbook.
- **Not matches:** the other upload-tool trials that share a county and year with a means-only trial (e.g. 21_KY_Xyway1 and 21_KY_1-Xy, 21_IN_Xyway1 and 21_IN_2-Xy, 21_LA_Xyway1/2/4 and 21_LA_1-Xy, 22_LA_Xyway1 and 22_LA_1-Xy, 2021_MI_Foliar705/726 and 21_MI_1) differ in treatments, hybrid or every mean: separate trials at the same station.
- **Done:** curated once, from the plots (`2021_MI_Ingham_3`, legacy ID 2021_MI_Foliar728, trial type coordinated, noted in its Provenance); `corn_trial_means.py` skips 21_MI_1-Xy (`corn_upload.ANOVA_IDS`), and `checks/corn_trial_means_parity.py` checks the workbook's means against these plots. The rate stays as the plots give it (15.2 + 5).
- **Settles it:** the Michigan team's rate (C25).
- **2026-12-14:** the coordinator's 2021 Xyway workbook has the trial too (sheet MI, not converted): the same 30 yields as the upload-tool workbook, and Xyway LFR fb Topguard EQ at 10.5 fb 5 (timing IF fb R2), as the ANOVA workbook has it. Two coordinator sources now say 10.5, the upload-tool workbook 15.2; the clean workbook keeps 15.2 until the Michigan team answers C25.

### DI56. 2019_WI_Columbia_2 is a copy of 2019_WI_Columbia (2026-12-23)

- **Kind:** data, analysis · **Status:** worked around · **Questions:** C31
- **Found** (2026-12-23, the whole-app review): the upload-tool workbooks `19_WI_Foliar` and `19_WI_Foliar Rodeo` hold the same trial: all 96 plots have the same number, rep, treatment, tar spot and gray leaf spot severities and yield (to 13 decimals), and the hybrid (DKC52-68RIB) and the planting and harvest dates agree. Only the order of the rows differs. The copies we hold from before the files were edited (DI3) already agree, apart from spellings. The 2020 and 2021 'Rodeo' workbooks are trials of their own.
- **Affects:** corn's yield fit (19 rows and one trial too many) and its efficacy by disease, tar spot most: Revytek's 3 trials with tar spot are 2, under the minimum to report, and Delaro's and Quilt Xcel's 2 are this trial twice. The legacy fit input has both too.
- **Done:** 2019_WI_Columbia_2 withheld from the export (`export.WITHHELD_TRIALS`; its clean workbook kept, to be replaced if the team has another trial's data): 234 corn trials (was 235). The export now stops when two trials share half of their plots' yields, or nine in ten yields whatever the plot number (`export.copied_trials`): no other pair in any crop comes close (at most 19% and 67%, short trials with yields in whole bushels).
- **Settles it:** the Wisconsin team's answer on what the 2019 'Rodeo' workbook should hold.

### DI37. Corn: things the D16 fits and trial summaries found

- **Kind:** data, analysis · **Status:** open · **Questions:** C26, C27
- **Found** (2026-12-12, the trial summaries and `pipeline/build/corn/report.md`): 2025 AL Escambia's untreated check averages 38.6 bu/A, and its treatments gain 64–100% (C26). The yield response per point of disease difference is 0.200 in northern trials and 0.052 in southern ones (ΔAIC −27.8, but a cross-validated gain of only 13.4 ± 12.9 log-score units, carried by a few trials); the rating time is one possible cause (C27).
- **Done:** kept in the fit as recorded; the region term is reported, not adopted.
- **Settles it:** the trial teams' answers.

### DI38. Corn: a trial whose negative controls respond (the negative-control screen)

- **Kind:** data · **Status:** open (the trial is left out of the ROI fit) · **Questions:** C26
- **Found** (2026-12-12, D21, review B I4): a treatment whose products are all additives or foliar nutrients (the export's product types `other` and `nutrient`: Impact SIX, Monty's Liquid Carbon, NanoStress, Super Mn, Hydrogen) should yield about what the untreated check does. The ROI pipeline now screens every trial with such treatments (`pipeline/fit/prepare.py`, `NEGATIVE_RULE`, set before looking at which trials it catches): the GLS mean of their yield benefits over the check, with each unit's own sampling covariance, and a trial with |z| > 3 is left out whole. Of 11 corn trials with negative controls (2025) and 5 soybean trials, it catches one: **2025 AL Escambia**, where Impact SIX and Monty's Liquid Carbon gain +71% over a 38.6 bu/A check (z = 6.3; the other ten corn trials −4% to +2%, |z| ≤ 1.1; soybean |z| ≤ 1.6). So the check (or its plots) cannot be trusted as the trial's baseline, and its fungicide rows (Trivapro +83% at 8.8% severity) would carry that error.
- **Done:** 2025 AL Escambia left out of the corn fit (`corn.NEGATIVE_REASON`), recorded in each report's *What D21 changed* and fit.json `negative_controls`.
- **Settles it:** the trial team's answer to C26 (is the check right?); if it is, the trial returns.

### DI39. 2021 uniform and 2021–22 Xyway trials: source problems, and how the ANOVA workbook was computed

- **Kind:** data, analysis · **Status:** worked around · **Questions:** C25, C28, C30
- **Affects:** the 42 trials of DI1's last share (2026-12-14), curated by `adapters/corn_uniform_2021_2022.py`; each fix is in the trial's Provenance sheet.
- **How the workbook was computed** (found by `checks/corn_uniform_2021_2022_parity.py`, refitting each trial):
  - The 2021 uniform protocol has two untreated checks (codes 1 and 7, one per timing). The coordinator's analyses used code 1 only: without code 7's plots the MSE is the workbook's in all 17 trials with both checks but 2021 AR Jefferson (below); the two Missouri trials ran only the VT half. 2021 AL Baldwin has a third check (no code, trt 14 here) that the analysis also left out. The clean workbooks keep every check; the ROI ingest pools a trial's checks, as for 2022.
  - In seven Xyway trials with missing plots (2021 AR Jefferson and IN Tippecanoe; 2022 AL Baldwin, AR Pulaski, IN Tippecanoe, LA Franklin and VA Suffolk) the workbook's MSE is a rep-fixed ANOVA's, not the mixed model's (2019–20); the means are the plot means.
  - The workbook's rep count is the protocol's, not the plots': 2021 MO Boone has 5 reps (workbook 4); 2021 TN Gibson's rep 4 has no yields (workbook 4).
- **Spreadsheet fill series** (a cell dragged down, its number counting up): rates (2021 MS Washington uniform, reps 5–6: Veltyma 7, 8, 9; Trivapro 13.7, 14.7, 15.7 …), timings and rates of the foliar part (2021 AR Jefferson Xyway; 2022 AR Pulaski, IA Muscatine, MS Washington, NE Clay Xyway: 'IF fb VT/R2', 'VT/R3' … with '10.5 fb 6', '10.5 fb 7'), and the planting and harvest dates of 2022 AR Pulaski (one day later per row, 2022-05-10 to 06-08). Read as the series' first value (the protocol's).
- **Entry problems:**
  - 2021 MS Washington uniform: no treatment codes; the plots are listed as runs of six in the protocol's order: codes from the runs.
  - 2021 MS Washington Xyway: in reps 2–5, a few plots of codes 1, 3 and 5 carry other treatments' rates and timings (the check with '15.2 IF', '10.5 fb 5 IF fb R1', '5 VT'), and plot 203 (code 5, Veltyma elsewhere) is named Topguard EQ: each plot's treatment is its code, as the ANOVA workbook has it (its means reproduce).
  - 2022 IA Washington Xyway: the Rep and Treatment code columns are swapped. It and 2022 AL Baldwin Xyway, which ran no 2x2 treatment, number their treatments 1–5 (the 2021 protocol's); renumbered to the 2022 protocol's codes, as the compiled sheet does.
  - 2021 AL Baldwin: two treatments without a code: Headline AMP R1 fb R3 (trt 13, the ANOVA workbook's code 13) and the third check (trt 14).
  - 2021 IN Knox: the headers of the third and fourth diseases sit one column right of their data.
  - 2021 DE Sussex: two undated GLS ratings, 28 and 42 days after the VT application: the later is the rating, the earlier in Source extras.
  - 2022 AL Baldwin Xyway: trts 4 and 5 (Xyway LFR fb Topguard EQ, Topguard EQ) have no plot numbers, ratings or yields (the workbook has no means for them).
  - 2022 MS Washington Xyway: trt 3, 'Xyway LFR 2 x 2 application', was not applied as a 2x2 (the cooperator's note): read as in-furrow, like trt 2.
  - 2021 AR Jefferson uniform: plots 411 and 412 have no yield; the cooperator flagged 412 as flooded ("consider discarding"). The workbook's means for those two treatments and its MSE need yields for both (about 140.6 and 61.4): the coordinator had values we don't (C28).
- **Not read as ratings** (kept in Source extras): severities of 'Rust' (2021 IA Boone, both trials; 2022 AL Baldwin Xyway: which rust? C30), 'No Disease' (2021 ND Cass, zeros), 'Phompsis sp.' (2022 VA Suffolk Xyway).
- **Scales to confirm** (C30): 2021 AL Baldwin's northern corn leaf blight (1.0–1.8), 2021 MS Washington Xyway's Curvularia (1–3) and NCLB (0–2), and 2022 LA Franklin Xyway's ratings (whole numbers 0–5) look like scores, not percentages; kept as written.
- **Settles it:** the trial teams' answers to C28 and C30.

### DI40. 2019 MO Boone: an early planting no analysis used

- **Kind:** data · **Status:** open (held out) · **Questions:** C29
- **Found** (2026-12-14): the coordinator's 2019 workbook in its compiled form (`raw/coordinator/2019_uniform-trials_compiled.xlsx`, trial '19-MO-Boone-EPL', with the cooperator's sheet 'Missouri - …') has a second Boone County trial planted 2019-04-25, beside 19_MO_1 (planted 2019-06-05): the same hybrid (P1151R) and eight treatments (Delaro listed twice, as in 19_MO_1, DI29), 36 plots, yields 111–141 bu/A against about 220 in the June planting. It is in no other source: not the 2019 plot workbook, the ANOVA workbook or the legacy fit.
- **Done:** collected, not converted: held out by the maintainer (2026-12-14) until we know why the analysis left it out.
- **Settles it:** the Missouri team's answer (C29); if the trial is sound, an adapter run converts it.

## Soybean

### DI6. Originals missing for six environments

- **Kind:** data · **Status:** open · **Questions:** S1
- **Affects:** 2017–18 WI (environments 1–3), 2019 IA Kanawha and Nashua (only in the 2019 master list, yields without ratings), 2019 MN, 2024 OH: the standardised environment files are the only plot-level source, so their clean data can't be checked against an original.

### DI7. Two environments left out of the analysis

- **Kind:** analysis · **Status:** open · **Questions:** S2
- **Affects:** environment 2 (2017 WI Hancock, 17247) and environment 12 (2020 MI Entrican, which also exists only as csv): not in the legacy analysis dataset (30 of 32 environments). For environment 12 the reason is probably DI25.

### DI8. 2024 IN never standardised

- **Kind:** data, analysis · **Status:** open · **Questions:** S3
- **Affects:** a 2024 Indiana yearly workbook with no environment file, not in the analysis and not yet converted.

### DI9. 2017–2021 environment files lack the trials' treatment numbers

- **Kind:** data · **Status:** worked around
- **Found:** `Trt - Environement Specific` is NA; every application's product, rate, stage and type is present, with a cross-environment `Program ID`.
- **Done:** the adapter numbers treatments itself (noted in Provenance). The yearly workbooks hold the original numbers, to recover by plot when checking a clean file against its original.

### DI13. Code names that are registered products

- **Kind:** product, analysis · **Status:** worked around · **Questions:** S6
- **Found:** F9654-1 is Lucento and USF0728 is Delaro (the codes are on their EPA labels). The legacy analysis treated them as separate programs.
- **Done:** recorded as Lucento and Delaro (`curation/schema/aliases.csv`); whether pre-registration trials pool with later ones is for the analysis.

### DI14. Products without a white mold claim

- **Kind:** product · **Status:** for the analysis
- **Found:** Cadet, Badge X2 and Phostrol have no white mold claim on their labels; Heads Up is labelled only as a seed treatment (its label does claim white mold, as one; `products.csv`); Xyway LFR may not touch soybean seed in-furrow. Recorded as applied; worth a note wherever results for them are shown.

### DI15. Legacy programs ignore rate and method

- **Kind:** analysis · **Status:** for the analysis
- **Found:** a legacy program was product + growth stage per application (`reference/draft_program_250321.xlsx`), so 23 of its 99 programs merge treatments at different rates (Endura 6 or 8 oz; Cobra 6 or 8 fl oz) or with different equipment (above-canopy, drop nozzles, 360 Undercover).
- **Done:** the clean data records rate and method; the analysis decides what to pool.

### DI19. Environment-file errors, and the legacy pipeline's timing relabels

- **Kind:** data, analysis · **Status:** worked around · **Questions:** S8, S9
- **Found and done (data):**
  - Environment 18 (2021 MI Entrican) has incidence and severity swapped (incidence ≤ 3, severity up to 83, index = their product / 3): read the other way round.
  - Environment 16 (2021 IN Porter) has severities 0–4 and no incidence or index, not the 0–3 class scale: kept in Source extras, not as ratings (S8).
  - 2022 IA Marcus: 12 plots noted 'Cobra not applied': the note kept on the plots; they did not get their treatment as labelled (S9).
  - Timings that aren't growth stages (Sporecaster, 'SC or R3', 'V2 + V4') kept in the application notes; rates with an unnamed adjuvant ('5 + 0.25%') give the product its rate and note the adjuvant.
- **Found (analysis):** the legacy pipeline relabelled timings (V5 → V4/V5, AfterPlanting → After Planting, In-furrow → IF), so its programs merge treatments sprayed at V4 and at V5. All 316 legacy rows are reproduced from the clean data, 36 of them only after allowing for these relabels.

### DI25. Environment 12 (2020 MI Entrican) has no treatments

- **Kind:** data · **Status:** resolved (2026-12-11) · **Questions:** S10
- **Found:** `Environment_12.csv` (and its original export) has every application column empty and one program ID (92, "no applications") for all 55 plots, so its 11 treatments can't be told apart. The adapter first read every plot as untreated; the ROI pipeline's ingest found it (a trial with no treated plots). Probably why the legacy analysis left it out (DI7).
- **Done:** rebuilt from its originals (`adapters/soybean_mi_2020.py`): each plot matched one to one to the 2020 MI yearly workbook's Field Data (rep, incidence, index, yield) for its treatment number; the 2019–2023 master file names each treatment's program and cross-environment code; other environments' plots with that code give the applications (products, rates, stages, method). The white mold ratings are now the workbook's class counts (they reproduce the file's incidence and index exactly), with moisture added. Treatment 5 is excluded, as the cooperator's note in the workbook asks ("Messed up Treatment 5 and included both Endura and Priaxor at R1 app"). The adapter refuses any trial without treated plots.
- **Still odd:** the workbook's application dates are in 2023 (V3 2023-06-19 … R3 2023-08-05): kept in the trial notes, not used (S10).

### DI31. Soybean trials whose responses look wrong (found by the fit)

- **Kind:** data · **Status:** open · **Questions:** S11
- **Found** (ROI fit, 2026-12-11, `pipeline/build/soybean/report.md`): 2022 IA Marcus loses 13% on average with no disease (and its 'Cobra not applied' plots, S9); 2022 WI Hancock gains 26% with almost no disease reduction, on a check yield of 36 bu/A; 2021 WI Hancock loses 6.5% despite a 27-point reduction in the disease index; 2020 IA Larchwood records incidence equal to the index on every plot.
- **Done:** kept in the fit as recorded (none breaks a rule); the fit reports them.

### DI53. The 2009–2016 white mold trials (2026-12-16)

- **Kind:** data, analysis · **Status:** worked around (open: S12–S18) · **Questions:** S12–S18
- **Source:** `raw/2009-2016/2009-2016_full-dataset.xlsx`, brought by the maintainer as received: 26 trials, 2,180 plots, 2009–2016, DeKalb IL (2009–2011, 2013–2014), Iowa (2014–2016), Michigan (2013–2016), Wisconsin (2013–2016); a plot sheet ('All Data'), the treatment master list, the state teams' treatment lists and the analyst's product coding. Checked against the original analyst's version of the same plots (`raw/2009-2016/2009-2016_primary-anova_analysed.xlsx`, collected from the 2023 corn share, where it sat with the 2009–16 network meta-analysis): it has the dataset's values beside the analyst's corrections, its treatment means, and three trials the dataset lacks (below). The master list agrees with the state lists for every treatment but one (WI 16227 trt 7). Converted by `adapters/soybean_wm_2009_2016.py`; `checks/soybean_wm_2009_2016_parity.py` compares the clean plots with the analysed version (no unexplained difference).
- **White mold columns** (Incidence (%), Severity (0-3), DSI (0-100)): read per trial from their internal consistency (severity on diseased plants is ≥ 1 where incidence > 0; a whole-plot mean is ≤ 3 × incidence; the index is incidence × severity / 3) and the analysed version; the readings, with what the clean workbook keeps, are the adapter's `RATINGS`:
  - *as recorded*, consistent: 2013 IL, 2015–2016 MI, 2013 WI DS2-4 (index only), and the trials without disease (2014 IA, 2013 WI DS9_MANA).
  - *whole-plot severity, index miscomputed* (2009, 2010, 2011, 2014 IL): severity is the mean class over all plants (below 1 on plots with disease), and the index was computed as incidence × severity / 3, counting incidence twice (2011 IL: 60% incidence, severity 0.6, index 12 instead of 20). Index corrected to severity × 100 / 3 and severity divided by incidence, as the analyst did. Two plots whose severity exceeds what their incidence allows (2009 IL plot 101: 2.55 at 80%; the analyst raised the incidence to 90) keep the index and no severity.
  - *swapped* (2013 MI): incidence and severity columns exchanged, as in 2021 MI (DI19).
  - *fraction* (2014 MI): incidence as a fraction. The index is below incidence × severity / 3 on 98 of 105 plots (by a factor down to 0.24): the three were not computed from the same numbers. Kept as recorded (×100); the analyst recomputed the index (S15).
  - *1–4 scale* (2016 IA Manilla): severity 1 on every plot without disease, index = incidence × (severity − 1) / 3 on every plot: severity − 1. The analyst's severity and index differ from both (S15).
  - *a count* (2015 IA ADAMA): the 'DSI' column holds whole numbers of diseased plants (incidence = count / 2.574): incidence kept, the count in Source extras.
  - *incidence and index from different plants* (WI 2015–2016): incidence is an exact fraction of 100–270 plants, a count over the plot; severity a mean class over 30 plants (index = severity × 100 / 3, multiples of 1/90). Incidence and index kept; the severity on diseased plants can't be derived (the sample's incidence wasn't kept), so the sample's mean class is in Source extras. The analyst's 'estimated incidence' is the sample's, from a source we don't have (S15).
  - *withheld* (2014 WI 14208): the dataset's severity column repeats its index, and its diseased plots are not the analysed version's: no ratings until S15 is answered.
  The analyst also changed some Illinois incidences, apparently from the field sheets: 2009 plot 101 (80 → 90), 2010 twelve plots by 5 points and plot 407 (5 → 95, which its severity needs), 2014 plot 102 (90 → 40). The clean data keeps the dataset's values; the index doesn't depend on them (S15).
  No rating dates or growth stages anywhere.
- **Other corrections** (each in the trial's Provenance):
  - 2013 WI DS9_MANA: the yields are a generated series, one value per treatment in every rep, rising with the treatment number from 8.7 to 123.9 bu/A. The analysed version's yields (47–76 bu/A) are used (S16).
  - 2015 IA Manilla: the untreated check's four plots repeat 2015 IA ADAMA's check plot for plot, yield and incidence to full precision: blank, the values in Source extras. With treatments 2 and 3 recorded without data, Manilla has no check (S12).
  - Reps and plots: 2013 IL's check plots 216, 301, 412 and plot 401 entered one rep low (rep from the plot number, as the analysed version has it); 2014 IL plot 101 (trt 2) renumbered 102 (rep 1's plots are 100 + treatment, and the analysed version numbers it 102; there the analyst's incidence is 40%, not 90%); plot numbers entered for two treatments in a rep (2013 WI DS2-4 219, 15208 315, 15226 206, each with a number missing from the rep), both kept with the treatment appended (219-T6); 2015 IA Manilla without plot numbers (R1-T1 …); 2014 IA's 65th plot without a treatment and plot 233's yield of −0.27 bu/A (in Source extras); 2013 MI's plot 100, the only plot in a fifth rep, its yield and index unlike its treatment's others, kept (S14). 2016 MI's two trials lack plots in reps 1–2 (9 and 12 of 18; 15 and 15 of 20), kept as recorded.
  - Treatments: WI 16227 trt 7 is Ultra Blazer 0.75 pt/a (the Wisconsin list; the master list's 'Cadet 0.9 pt/a' is not a Cadet rate); 2015 IA Nashua's Trivapro, a co-pack then, one product at 14.6 fl oz/A; 'Topsin' in fl oz/A is Topsin 4.5 FL; 'Stratego' at 4–4.65 fl oz/A is Stratego YLD; ounces of Endura written as fl oz (Iowa's list heads every rate 'fl oz/A') read as oz, and of liquids written oz as fl oz; Proline in g ai/a converted at 480 g/L (3 and 5 fl oz/A); Heads Up seed treatment in g ai/cwt and poacic acid in ppm kept in notes. Michigan's application dates from its list. 36 products added to the list as drafts (registrant and label unchecked), and Omega 500F as a product of its own (verified with fluazinam's label; 2009–16 is before Lektivar); treatments without plots (2014 IL's uninoculated check) not written.
- **Not converted:** the analysed version's 2015 MN, 2015 NJ and 2016 MN trials (110 plots; their treatment lists are in the 2009–16 treatment master list collected as `corn-foliar/reference/treatment-master-list_2009-2016.xlsx`, a white mold list despite the folder): a follow-up once S17 is answered.
- **For the analysis:** several trials are industry or product-screening protocols rather than uniform trials (sponsor codes in WI 15226 and 16230, ADAMA's 2015 Iowa trial, the 2014 Cercobin trials in IL, MI and WI); trial type is blank (S13). 14208 has nine untreated treatments (1 and 33–40) and 2016 IA Manilla three (1, 10, 19), 2014 IL two inoculated checks (2, 16): each a Nontreated treatment.

## Soybean foliar

The 2022–2025 uniform fungicide trials for soybean foliar diseases (`soybean-foliar`), received 2026-12-14 as one workbook (`raw/2022-2025_uniform-trials_plots.xlsx`, `adapters/soybean_foliar_uft.py`): 91 trials, 3,977 plots, 22 states. The 2026 trials came on 2026-12-15 as the cooperators' own sheets in one workbook (`raw/2026_uniform-trials.xlsx`, `adapters/soybean_foliar_uft_2026.py`): 19 trials, 908 plots, 14 states (DI48).

### DI41. Only the analyst's compiled sheet

- **Kind:** data · **Status:** open · **Questions:** F1
- **Found:** the source is the original analyst's pipeline input (file name `UFT SOY_MetaAnalysis_PipelineInput.xlsx`), one sheet in the layout of the white mold environment files, not the cooperators' workbooks. It has no rating dates or growth stages at rating, no application dates or methods, no harvest moisture, no plot sizes, and no protocol (what each disease column measures, when it was rated, on which leaves). Its `Trial` and `Notes` columns are empty; `Location ID`, `Program 1` and `Program ID` are formulas over the other columns (`Program ID` numbers the programs in order of first appearance, so it is not a protocol code).
- **Done:** every value converted; the formulas' values kept in Source extras; ratings without dates (the validator warns on each).
- **Would settle it:** the protocol for each year and the cooperators' workbooks (F1).
- **2026-12-16 (DI54):** the cooperators' workbooks for 30 of the 36 2022–23 trials, the 2024 template's state sheets and the intermediate compilation have come: checked against this sheet, and its errors corrected from them where they could be (DI54). Still without a workbook: all of 2025, and some trials of 2022–24 (F21).

### DI42. Layout errors

- **Kind:** data · **Status:** worked around · **Questions:** F2, F3, F4
- **Found and done:**
  - *Plot numbers:* 2022 SD Felt Farm has none (`.` on all 40 plots); 2022 MI Lansing's run 7–21 with 38 of 40 repeated; 2023 VA Suffolk (8 plots), 2024 OK Bixby (2) and 2025 AL Tallassee (4) repeat a few. Every plot concerned is numbered `R<rep>-T<trt>`, its recorded number in Source extras.
  - *Reps:* in 2024 NE Harvard and 2025 ND Fargo the Replication column leaves treatments with 0, 2 or 3 plots in a rep, while the plot numbers (rep × 100 + n) give each treatment one plot per rep: the reps are taken from the plot numbers (23 and 30 of the trials' plots moved), the recorded rep in Source extras. Probably a sort that moved the Replication column alone (F2). 2024 LA Winnsboro has trt 12 twice in rep 1 and not in rep 2, and its plot numbers don't encode the rep: left as recorded.
  - *One treatment number, two programs:* 2025 MO Columbia numbers both generic Quilt at R3 and at R5 as trt 17: the R5 one is trt 20 in the clean file.
  - *Repeated treatments, left as recorded (F3):* 2022 and 2023 IA Ames have Topsin twice in every rep (13 plots a rep for 12 treatments); 2023–25 WI Arlington two untreated checks a rep; 2025 LA Winnsboro three checks a rep beside 7 treatments; 2025 NC Rocky Mount has no check in rep 3 but two Delaro Complete @ R3, and two Adastrio in rep 4 but no Delaro Complete.
  - *No untreated check:* 2025 IL Ewing (8 treatments, plots x01–x03 of every rep absent): no response can be computed (F4).
  - *No yields:* 2023 MS Stoneville_2 (no harvest date either; ratings only).
- **For the analysis:** the repeated checks are pooled per trial like corn's (DI29); 2025 NC Rocky Mount's reps are not balanced.

### DI43. Products the list can't pin down

- **Kind:** product · **Status:** open · **Questions:** F5, F10
- **Found:** names kept as written (the validator warns), because the list has more than one candidate or none: **Topguard** at 5 fl oz/A (58 trials; within Topguard EQ's 4–8 fl oz/A soybean range, and the corn data's 'Topguard' combinations were Topguard EQ), **Echo** at 36 (Echo 720 or Echo 90DF: fl oz or oz), **Equus** at 36 (Equus 720 SST or a DF), **Badge** at 1.5 pt (a liquid, so not Badge X2, the dry Badge in the list), **Oxidate** at 128 (2.0 or 5.0), **Revylok** at 6.5, **Fortuna 75 WDG** at 1.33 (R5), **SYG-1001** at 13.7 (a code). Mapped: 'Generic Quilt' (12 fl oz/A) to azoxystrobin & propiconazole (generic), its brand not recorded; 'Topsin' to Topsin M by the existing alias, though 20 at 'oz/ac' also fits Topsin 4.5 FL (fl oz); 'Xyway' (at planting, 2x0) to Xyway LFR, the only Xyway labelled for soybean. Added: Miravis Top (draft: registration and concentrations not checked against the label).
- **Done:** units read from each product's form where the list knows it (Topguard, Oxidate liquid; Fortuna WDG dry); left blank for Echo, Equus, Revylok, SYG-1001 and the generic Quilt.
- **2026 sheets (2026-12-15, DI48):** the protocol's 'Badge' at 1.5 pt is written 'Badge SC' (24 fl oz) in five trials and in IA's and IL's treatment details: the 2026 trials use **Badge SC** (added to the list, draft), and 2025's 'Badge' at 1.5 pt is most likely the same (left as written until F5 answers). **OxiDate 2.0** is written '(29.1% ai) 128 fl oz/100 gal of water' in AL and OH: a concentration (the label's 1:100 curative dilution), so 2025's '128' read as fl oz/A is probably this concentration too (left as it is until F5 answers; the 2026 trials have the rate in fl oz/100 gal, a new rate unit). The generic Quilt is written with brands: 'Tigris Azoxyprop' (most trials), 'Trevo P' (AR), 'Azoxyprop' (ND): kept as the generic, the brand in Provenance. New in 2026, added as draft products: **Zorina** (18.5 fl oz/A) and **Maxentis** (13.2), neither checked against a label.
- **Applied (2026-12-18, DI54):** the identities the 2022–23 cooperators' workbooks settle, in the soybean foliar adapters only (`soybean_foliar_uft.IDENTITIES`, used by the 2026 adapter too), for every year 2022–26 (one protocol): 'Topguard' → **Topguard EQ** (fl oz/A); 'Echo' at 36 → **Echo 720** and 'Equus' at 36 (2024 NC) → **Equus 720 SST** (added, draft), both a chlorothalonil 720 SC in fl oz/A, each brand as written (pooling equivalent generics is the consumer's choice); 'Topsin' at 20 → **Topsin 4.5 FL** in fl oz/A (was Topsin M in oz/A by the global alias; 2023 IN Vincennes' corrected 4.5 too). The global aliases are unchanged: the 2009–16 white mold trials' 'Topguard' is flutriafol alone and their 'Topsin' follows its unit. For 2024–26 the reading is an inference from 2022–23, said so in each trial's Provenance, until F5 answers. Treatment rows changed in the export: 2022 9 Echo, 9 Topguard, 17 Topsin; 2023 18 Echo, 21 Topguard, 34 Topsin; 2024 20 Echo, 2 Equus, 24 Topguard, 39 Topsin; none in 2025–26 (their protocols don't use these names).
- **OxiDate (2026-12-18, F10):** 2025's 'Oxidate' at 128, read until now as 128 fl oz/A, is recorded as **128 fl oz/100 gal** (of water), the concentration the 2026 sheets write (the label's 1:100 curative dilution), with a note on the row: the spray volume is not recorded, so there is no rate per acre. The name stays as written (OxiDate 2.0 and 5.0 both take 1:100). 5 treatment rows in the export (and 2025 AL Tallassee's, withheld). Badge (2025) and the generic Quilt were left for the maintainer.
- **The 2025 protocol (2026-12-18, the maintainer: within a year the trials follow one protocol; F5, F10):** 2025's 'Badge' at 1.5 pt is **Badge SC**, as the 2026 sheets write it (DI48; 27 treatment rows); 'Oxidate' is **OxiDate 2.0**, as the 2025 protocol's treatment list names it (the 2025 template's 'Trt List and Codes': 'Oxidate 2.0', '128 floz/100 gal of water'; 5 rows); the generic Quilt's 12 is **fl oz/A** (the protocol's rate column is 'Rate (fl oz)'; OH writes '12 fl oz/A'; 45 rows), so 2025's and 2026's generic Quilt pool. `soybean_foliar_uft.PROTOCOL_IDENTITIES`. The generic stays `azoxystrobin & propiconazole (generic)`: the sheets name its brand as Tigris Azoxyprop (2026 protocol's treatment codes, 'Generic Quilt (Tigris Azoxyprop)'; most 2026 sites; 2025 OH), AzoxyProp (2025 MO, 2026 ND) and Trevo P (2026 AR), none checked against a label; sites that used another product say so and keep it (AR 2025 and MI 2026 Quilt Xcel, MS 'Quilt'). *The maintainer (2026-12-18): Tigris Azoxyprop is a generic of Quilt Xcel; every generic is grouped together (the fit publishes them as 'Generic (azoxystrobin + propiconazole)'); Quilt and Quilt Xcel are different products (Quilt Xcel the newer formulation, with twice the azoxystrobin; the old Quilt is discontinued), so branded Quilt Xcel stays apart. 'Quilt' written where the protocol has the generic Quilt is the generic (the maintainer: the 2025–2026 master list's codes 17 and 20 are 'Generic Quilt', and 2025 MS writes 'Quilt' beside them; the old Quilt has not been sold since Quilt Xcel replaced it in 2010). 2026 MS Stoneville numbers its treatments in the protocol's order, so its 'Quilt' at trts 6 and 11 is the generic at codes 17 and 20 (`soybean_foliar_uft_2026.product_of`; briefly recorded as Quilt Xcel the same day). 2025 MS was already the generic in the compiled sheet. The 2026 adapter takes each plot's product as written and uses the codes to number treatments and fill missing rates and timings, so a site's real substitution stays (AR's and MS's Miravis Top for Delaro Complete, MS's Priaxor for Viatude, MI's Quilt Xcel); a short name for the protocol's own product is read as the protocol's; corn's 2019–20 ON Chatham-Kent 'Quilt' (1 L/ha, 13.6 fl oz/A) is an Ontario trial, left as written pending the maintainer.*
- **The code rule (2026-12-18, DI55):** where a cooperator's code says which product a plot had, the code decides: 2025 AR Kerr's 'Generic Quilt Xcel' and NC Lewiston-Woodville's and Rocky Mount's Quilt Xcel at the generic Quilt's codes 6 and 9 are now the generic (AR was Quilt Xcel); 2025 OK Perkins and PA Landisville (no codes) and 2026 MI Lansing (no numbers) keep Quilt Xcel.
- **The brand's spelling (2026-12-19):** the product list's 'Oxidate 2.0' and 'Oxidate 5.0' are now **OxiDate 2.0** and **OxiDate 5.0** (the brand: EPA 70299-12 and 70299-28, BioSafe Systems) in products, ingredients and label rates; the old spellings are aliases (the white mold files write them) and 'Cobra + Oxidate 5.0' maps to 'Cobra + OxiDate 5.0'. The soybean foliar adapters write the new names (`PROTOCOL_IDENTITIES`, `CONCENTRATIONS`); their 8 workbooks with OxiDate (2025 AL, IA, KY ×2, OH, OK; 2026 AL, OH) regenerated. The 9 white mold workbooks (2019 IA ×2, MN, WI; 2020 IA ×2, IN, MI, WI) corrected in place, each with a Provenance row, since rerunning `soybean_environments` would also redo older template changes and the 2026-12-14 hand fixes' provenance. Re-exported: in the treatments only the spelling changed (7 soybean foliar rows, 26 white mold rows); every system's product tables carry the new names, and white mold's and alfalfa's (last exported 2026-12-16) also catch up with the list's 2026-12-18 changes (Equus 720 SST, the generic Quilt's and Topsin 4.5 FL's notes).

### DI44. Disease ratings: scales, dates, what was rated

- **Kind:** data, analysis · **Status:** open · **Questions:** F6
- **Found:** one value per plot and disease: frogeye leaf spot (67 trials), Septoria brown spot (34), Cercospora leaf blight (24), target spot (1), soybean rust (1), each headed "Severity", and a sudden death syndrome index (8). 14 trials have no foliar rating: their disease columns are 'NA' on every plot in the source, among them all four WI Arlington trials (2022–25), though 2026's WI sheet rates every disease 0 (F6). The scale is never stated and differs between trials: most read as % leaf area, but 2024 AR Pulaski's frogeye is integers 1–5 (check mean 4.25), 2024 NC Lewiston-Woodville's 4–9, 2025 MS Stoneville_2's frogeye and target spot are multiples of 11.1 (a 0–9 rating × 100/9?), 2023 MO Columbia's brown spot is 25, 50 or 75 (% of canopy height?), and 2024 MS Stoneville rates frogeye 1 on every plot. Severities are low: 44 of the 77 rated trials have a check below 5% for every disease, 13 reach 20% or more.
- **Done:** converted as recorded, severities as Severity (%), SDS as Disease index; since 2026-12-16 the class scales the values point to are converted to % (DI51).
- **For the analysis:** a severity-driven model like corn's needs one scale per disease and a rating time comparable between trials; SDS is a root disease foliar fungicides don't target, so it is not a foliar pressure measure.

### DI45. Trial details

- **Kind:** data · **Status:** worked around · **Questions:** F7
- **Found and done:**
  - *Location and county swapped or misspelt:* 2023 NC 'Edgecombe' / county 'Rocky Mount', 2024 'Rocky_Mount' / 'Edgecomb', 2025 'Edgecomb' / 'Rocky Mount'; 2025 DE 'Sussex' / 'Georgetown'; 2025 PA 'Centre' / 'Rock Springs' and 'Lancaster' / 'Landisville'. Read as Rocky Mount (Edgecombe County), Georgetown (Sussex), Rock Springs (Centre), Landisville (Lancaster), the names the other years use, so a site keeps one trial ID across years.
  - *Excel fill-down series:* 2023 LA Winnsboro's variety runs 'Delta Grow 46x65', '46x66' … '46x104' down its 40 rows; 2025 MS Stoneville_2's row width runs 40, 41 … 79 in. The first row's value is used (46x65; 40 in), every row's kept in Source extras.
  - *Planting year:* 2023 KY Bowling Green planted 2025-05-25, harvested 2023-10-07: read as 2023-05-25.
  - 2022 SD Felt Farm has no variety. Trial numbers at a site (`Stoneville_1` … `_4`, `Winnsboro_1`, `Oakes_2`) become the trial ID's `_2`, `_3` … (the first trial without a suffix).

### DI46. Responses that look odd (first look, 2026-12-14)

- **Kind:** data · **Status:** open · **Questions:** F8
- **Found:** 2025 AL Tallassee's check yields 18–23 bu/A in every rep, the treatments 24–79 (+134% on average; soybean rust 8% in the check, the only rust rating); 2024 MS Stoneville yields 13–21 bu/A throughout, treatments +42% over the check with frogeye rated 1 on every plot. Single plots: 2024 NE Harvard plot 310 (Revytek) 1.7 bu/A against its treatment's 54; 2025 KY Princeton plot 17108 3.7 against 29.5; 2023 IN West Lafayette plot 110 (Lucento) 86.8 against 58.3.
- **Done:** kept as recorded; none excluded.
- **2025 AL Tallassee withheld (2026-12-18, the maintainer's decision):** the 2025 template's Alabama sheet (DI54) carries the cooperator's note: they cannot explain the check plots' low yields ("possibly 'plant health effect' … during a significant hot, dry period during pod fill?"), parts of some plots were lost to the irrigation wheel, and there was significant damage from taproot decline and southern blight. Neither the checks nor the treated plots can be trusted to show the programs' effect, so the trial is withheld from the export (`export.WITHHELD_TRIALS`; its clean workbook kept, the note in its trial notes). The export has 100 trials (was 101). F8's question about it is answered; the other trials here stay as recorded.

### DI48. 2026 uniform trials: each cooperator edited the sheet (2026-12-15)

- **Kind:** data · **Status:** worked around · **Questions:** F9–F14
- **Source:** `raw/2026_uniform-trials.xlsx`, received 2026-12-15 (`adapters/soybean_foliar_uft_2026.py`): a 'Treatment Codes' sheet (the protocol: 12 programs by code) and 19 trial sheets in 14 states, 908 plots. Each sheet starts from the 2022–25 compiled layout and each cooperator changed it. Everything below is in each trial's Provenance sheet; the clean workbooks keep every unmapped value in Source extras.
- **Headings:** spelt, cased and ordered differently (`Location ` with a space, `PlantingDate` / `Planting Date`, `Irrigated (Yes/No)`, `Row width`, `YIELD`, `FLS_INC`), rating dates written into them (`FLS severity 9/4`, `FLS Severity (Sept 3)`), qualifiers (`(avg.%)`, `(plotwide SIU rating)`). Matched after normalising; NE-1 repeats its six rating headings for a second date, given in a row of dates below the plots.
- **Shifted or missing columns:** MI put the product in `Trt`, the timing in a new `Application time`, a date column and the rate in the following ones, and has no treatment numbers; AL wrote OxiDate's timing one column to the right; OH and MO left the extra treatment's number blank, WI wrote `NA`; MS left the check's product blank (timing 'check').
- **Fill-downs:** NY's treatments 18 and 20 (R5 programs) at R3 in reps 2–4 (read as the protocol's R5); NE's R5 programs at R5, R6, R7, R8 down the reps (the name says R5); NY's trial code runs SOY26-01 … SOY26-48 down the rows; OH's last four plots run harvest dates 10-21 … 10-24 and row widths 31 … 34 (the trial's 10-20 and 30 used).
- **Treatments the sheets leave unclear (F9):** AL's treatments 8 and 9 have no product, rate or timing (kept, product 'not recorded'); SD has Viatude without rate on three plots and without timing on all four (16 fl oz at R3, from its fourth plot and the protocol), and a product name with neither beside its R5-only programs (read as R5 only); MS one plot of Quilt at R5 without a rate (12, from the others). AR used treatment 41 for three programs (Miravis Top at R3, at R3 and R5, and four plots planned for R5 but sprayed at R3, per their note): numbered 41, 42 and 43, the last kept apart as applied.
- **Substitutions (F9):** sites changed products: Miravis Top for Delaro Complete (AL, AR, MS), Stratego YLD 4 fl oz (WI for Maxentis, per its note; MO's three trials, without saying for which), Revytek where the others have Viatude (IL), Priaxor (MS), Quilt Xcel (MI) and 'Quilt' (MS) for the generic Quilt, Maxentis at 11 fl oz (AR), OxiDate (AL, OH). MO Rock Port sprayed the R5 programs at R4. Kept as recorded.
- **Trial details:** state names written out (Alabama, Nebraska); station names as the town (AL PBU, IN SWPAC, OH WARS; read as Tallassee, Vincennes, South Charleston, the site's earlier trials' towns, the station as Site); '30 inch', '140,00 seeds/A' (140,000), '140k'; Irrigated and Inoculated as Y/N/yes/NO and IL's 'None' (read as No). NE's `Row width` is 10 (NE-1's notes say plot width 10 ft, and the site's 2025 trials had 30-in rows): read as the plot width, row spacing blank (F12). NE's notes below the plots give coordinates, application dates, emergence, the spray setup (Induce 0.25% v/v, nozzle, 20 GPA: trial notes, not adjuvant rows, since no other trial records its adjuvant), NE Mead's previous crop and herbicides, and that its lodging (1–9) came from gall midge (Source extras).
- **Ratings:** downy mildew and incidence are new to the system (NE: frogeye, downy mildew and brown spot incidence and severity on 9/3 and 9/11; frogeye's and downy mildew's values are the same on both dates on 41 and 47 of 48 plots, brown spot's differ, F12); white mold in NY at R5, R6 and R6.5, incidence and index, without dates (the system's new White mold sheet; R6.5's column is headed 'SEVERITY' but holds the index's values, F11). Most trials rated without a date (F6). ND, IA and WI rated every disease 0 on every plot; MO Novelty found only target spot (0–1%).
- **Odd values (F13, F14):** AR's county is Pulaski (2025's trial at Kerr: Lonoke); NE Concord's checks 104 and 207 have the same yield (39.13); OH plot 413 'harvest error' (no yield); AL Tallassee's yields run 9–72 bu/A within treatments; NE Concord's treatments average +41% over a 37 bu/A check.
- **Schema changes for these trials:** growth stage R6.5, rate unit fl oz/100 gal, Incidence (%) on the soybean foliar Foliar disease sheet, a White mold sheet for the soybean foliar system; draft products Badge SC, Zorina, Maxentis. The validator now tells undated ratings apart by growth stage, and no longer warns that a curated workbook lacks a sheet or optional column added to the template after it was written.

## Alfalfa

### DI10. Rates pooled; rates and labels disagree

- **Kind:** analysis · **Status:** for the analysis · **Questions:** A2
- **Found:** the upstream aggregation pooled application rates, and raw rates disagree with the app's labels (Fontelis "1.5" vs "16 fl oz/a").
- **Done:** the clean files keep each rate as recorded.

### DI18. Structure the source leaves implicit; units; odd yields

- **Kind:** data, analysis · **Status:** worked around · **Questions:** A1, A2, A5, A6
- **Found and done:**
  - No plot numbers: a plot is taken to be rep × treatment × cutting interval × variety, the same plot in every cut (A1; judged sound by the maintainer).
  - Three trials repeat a product and rate within one rep (14219: Aproach 6 and 12; 16213: Aproach 6; 17218: Serenade ASO 32): kept as separate treatments in order of appearance (A5). 17218 also has 2 treatments in cut 2 and 4 in cut 3.
  - 'Application Timing' (Early / Mid / Late) is the cut's place in the season, not a growth stage: kept in notes.
  - Rates have no units: taken from the label where the value lies in the label's range, else blank (18 rates; A2).
- **Found (analysis):** 305 of 312 legacy rows reproduced; 3 have one plot fewer in the legacy count with the same mean, and 4 (2019–20 Priaxor) have no yield where the source has 1.3, 1.0, 0.9 and 1.0 T/A (A6).
- **Settled by the originals (2026-12-16, DI49):** the plot is the same in every cut (A1: the station's plot numbers carry through its harvest sheets); the repeated treatments of 16213 and 17218 are different programs (A5: by cut and timing; 14219's stay open, its workbook is not in the share); Fontelis 1.5 is pt/a and Serenade fl oz/a (A2, in part); the 2019–20 "1.3, 1.0, 0.9, 1.0" are real yields rounded in our copies (A6: the originals record them, e.g. 0.882 T/A). Since the adapter reads the full-precision files, the parity check allows for the copies' rounding (295 of 312 rows match; the rest are explained here and in DI49).

### DI32. Alfalfa: a check plot ten times its neighbours

- **Kind:** data · **Status:** worked around · **Questions:** A7
- **Found** (ROI fit): 2016 Arlington, cut 3, 30-day, DKA40-51RR, rep 2: an untreated plot at 4.50 T/A among 0.5–0.9 T/A. Not in the legacy fit's rows.
- **Done:** the ROI fit leaves its unit (7 rows) out until the trial team answers (maintainer, 2026-12-11); kept in, every program's intercept drops by about 0.035 and the residual SD rises from 0.081 to 0.115.
- **The original (2026-12-16, DI49):** the station's workbook (16212, 'Harvest #3 30-day data', plot 208) records a wet weight of 80 lb where the plot's neighbours weigh 9–15 lb: the 4.50 T/A is the field record's, not a copying error. An 8.0 typed as 80 would give 0.45 T/A. Still to the trial team (A7).

### DI33. Alfalfa: what the 30- and 40-day cutting intervals are

- **Kind:** data · **Status:** open · **Questions:** A8
- **Found** (ROI fit): only three trials (2015–17) label a cutting interval. In them both regimes had about the same days since the previous harvest (about 41 days in 2015–16, 36 in 2017); the 40-day plots were cut 8–11 days later. The other 10 trials label none.
- **Done:** the fit gives unlabelled trials their own term, so the published intercept is the labelled 30-day cutting's (maintainer, 2026-12-11, until the answer). Counting them as 30-day would raise the intercept by about 0.037.

### DI36. Alfalfa: trials named in the analyst's trial list, with no data

- **Kind:** data · **Status:** resolved (2026-12-16, DI49) · **Questions:** A10
- **Found** (2026-12-12, checking every file in the legacy folders against what was collected): the analyst's 2024 list of trials and moderators (`reference/alfalfa_2011-2020_trial-list.xlsx`, sheets 'Trial ID' and 'Raw list') names trial-cuts that have no workbook anywhere in the legacy material, and that the legacy pipeline never had:
  - 17_Arl_Priaxor, cuts 1–4: Priaxor; varieties 55V50, HF3400 and the 55V50/HF3400 blend; one disease named per cut (spring black stem and leaf spot, common leaf spot, Leptosphaerulina leaf spot, common leaf spot with Stemphylium).
  - 18_Arl_Priaxor, cuts 1–4: Priaxor; the same varieties; common leaf spot.
  - 17219_ArlKoch, cuts 1–4 (the 'Raw list' sheet has 1–3): MBI106-12 (an experimental biological); common leaf spot, lower and upper canopy.
  - 19208_Arl, cut 2: the trial's cuts 1, 3 and 4 are there.
  The list also says "No Data from 2021". The two Priaxor trials look like the start of the variety series that continues as 19208 and 20260. Everything else in the list (fungicides, insecticides, varieties, diseases per trial-cut) agrees with the workbooks.
- **Done:** nothing to curate; the list is collected as a reference.
- **Settles it:** the workbooks, from the alfalfa team (A10).
- **Resolved (2026-12-16):** the 2026-12-15 share has them all (DI49): 17_Arl_Priaxor and 18_Arl_Priaxor (cuts 1–4, curated as 2017_WI_Arlington_5 and 2018_WI_Arlington_2), 17219_ArlKoch (2017_WI_Arlington_4; the trial had three cuts, as the 'Raw list' sheet says), and 19208's cut 2 (in 2019_WI_Arlington; harvested, not sprayed). Nothing for 2021.

### DI49. Alfalfa: the 2026-12-15 share (upload sheets at full precision, the station's originals)

- **Kind:** data, analysis · **Status:** worked around (open: A11–A14) · **Questions:** A11–A14
- **What arrived** (`tmp/alfalfa-data-20261215/`, collected 2026-12-16; `docs/data-inventory.md`): three layers of the same trials. (1) 135 upload-tool sheets ('Updated Final Meta Standardized Nov1-24', `raw/upload-tool-2024-11/`); (2) 79 of the same a week earlier ('… 10-23-24', `raw/upload-tool-2024-10/`), with per-year workbooks stacking them (not collected: the same rows); (3) the research station's own workbooks (`raw/originals/`): ARM protocols, randomizations, plot sheets and its own analyses for 16212, 16213, 17218–17221, 18224, 18252, 19208 and 20260, the 2018 Priaxor study's map and ratings, and its 2011–2014 compiled sheet. No byte-identical copy of anything we held.
- **Found and done:**
  - **Our 105 upload sheets were rounded copies.** The Nov 1 sheets hold the same rows (every yield sum agrees) at full precision; ours had yields rounded to 2 decimals (1 decimal in 2018–2020, up to 0.05 T/A), RFQ to whole numbers (2012) and defoliation to 1 decimal. The adapter now reads the Nov 1 sheets (`upload-tool/` stays, as raw files never change). Every yield of the 21 trials with an original is in it, to 7 decimals (`checks/alfalfa_originals_parity.py`: 1651 of 1651).
  - **New:** 30 sheets for the trials DI36 missed: 2017 Arlington MBI106-12 (17219; an experimental product, added to the product list as draft), 2017 and 2018 Arlington Priaxor (strip trials: one 1500 × 45 ft strip per program in each of three reps, the rep being the variety: 55V50, the 55V50/HF3400 blend, HF3400), and 2019 Arlington's cut 2.
  - **Programs the sheets misstate** (`PROGRAMS` in the adapter). The sheets have one row per plot and cut naming "the fungicide", and two conventions for a plot not sprayed before that cut: 16213 names the treatment's product anyway (Serenade ASO 48 and 16 and QRD001.109, sprayed before cut 1 only, appear in every cut), while 17218 and 17219 write 'None', which the adapter read as extra untreated plots (A5's "four untreated plots per rep"). 16213's treatment 3 (Aproach, then Fontelis 16 before cut 2, then Aproach) was split into two treatments and its plots into two. For these trials and 19208, each row is matched to the original's plot by cut, rep and yield (exact; ties by defoliation, then severity), and the plots and treatments are the protocol's: 2016 Arlington 2 has 10 treatments and 40 plots (was 11 and 44), 2017 Arlington 20 plots (was 32), every application where the protocol puts it.
  - **19208's cut 2 was not sprayed** (the original's spray record: 'Crop 2 Spray: Not Sprayed'; its analysis: "no application made for this cut"): the sheets say 'None' for every plot. Curated on the Priaxor plots without an application before cut 2, so the ROI fit leaves it out ("no application before this cut").
  - **2018 Arlington Priaxor's first cut was not sprayed either**, by the study's map: "Treat with Priaxor 4 fl oz/acre plus 0.25% v/v NIS after 1st, 2nd, and 3rd cut"; the sheets list Priaxor before every cut (`APPLIED_CUTS`). 2017's has no original (A11).
  - **A trial that copies another** (`DUPLICATES`): every plot record of 14_Arl (2014 Arlington 2: check, Quadris 6 and Headline 6, 4 reps, 3 cuts) is one of 14219's (2014 Arlington), the same cut, rep, product, yield and defoliation; the compiled sheet numbers them 1, 3 and 4, as 14219's protocol would. No longer curated (the trial ID 2014_WI_Arlington_2 is gone). It was Q16's "may share their check plots". Out of the ROI fit before too (no RFQ), but in the trial summaries twice.
  - **What the protocols settle** (`RENAMES`, `UNITS`): 2016 Arlington 2's Serenade is Serenade ASO (fl oz/a); 2017 Arlington 3's Warrior is Warrior II (1.6 fl oz/a); Fontelis 1.5 is pt/a (15218's protocol, which the 16212 workbook carries); 2018's "Aproach+Fontelis 6+6" is Aproach 6 + Fontelis 6 fl oz/a in one pass (below Fontelis' 14–24 fl oz/a label, so the ROI fit now leaves its 3 rows out), and 2015–16's "6+14" is one pass too (A9). Every foliar spray had a nonionic surfactant at 0.25% v/v (in the treatments' notes, not as product rows, which the ROI fit would read as part of the program).
  - **Disease measures merged in the Nov 1 sheets.** The 10-23-24 sheets and the originals keep lower and upper canopy apart; the Nov 1 sheets average them into one severity. In 12_ArlSyn they average two different measures, % stems with black stem (70) and % stems with leaf spot (0.7), into a "spring black stem and leaf spot" severity of 35.35; in 14219 Phoma and Stemphylium ratings. The clean ratings are the Nov 1 sheets' (open: curate the canopies and the stem counts from the 10-23-24 sheets and the originals; the ROI fit uses defoliation, not severity).
  - **Other things the originals show:** 2016 Arlington's 4.50 T/A plot is the field record's (DI32); the 2019–20 "1.3, 1.0, 0.9, 1.0" yields are real (DI18, A6); the 18252 workbook (the long-term trial's seeding year, no yields) and 19208's have a rating sheet dated 5-25-18 for six plots (101–102, 201–202, 301–302: the Priaxor study's layout, not 18252's 18 plots) whose values differ from the Priaxor study's own ratings that day (A12); the 2018 Priaxor map's first-cut yields (2.02–2.24 T/A) are not the sheets' (1.63–1.90) and not proportional to them (A11); 20260's spray record has no date for cut 4, which the sheets list as sprayed (A13); there are no originals for 14219, 15216, 15218 or 2017's Priaxor study (A14).
- **What it changes downstream:** alfalfa now has 26 clean trials (24 before, one copy out, three in). The ROI fit's rows go from 255 (13 trials) to 273 (15): Priaxor gains 21 rows from the strip trials; the 2018 Aproach + Fontelis rows leave (off-label rate). See `docs/history/pipeline-log.md` (2026-12-16) in the ROI repo.

## All systems

### DI47. County and town names that don't match the Census gazetteer (2026-12-14)

- **Kind:** data · **Status:** open (the station names; the rest fixed)
- **Found:** by the validator's place check (`curation/places.py`, against the Census Bureau's 2023 county and place gazetteers) run over every clean workbook, and a look for trial IDs that spell one site two ways (the ROI pipeline takes a trial's site from its ID, so a misspelt ID made a site of its own):
  - *County typos:* 2023 KS Shwanee (Shawnee), 2023 IN Tippacanoe (Tippecanoe).
  - *A number added to the county:* 2025 IA Boone2, 2025 ND Cass1 and Cass2 (the site's trial number, written into County).
  - *A town as the county:* 2024 TN Milan (Milan is in Gibson County).
  - *County and town swapped:* 2025 OK Payne: County 'Perkins', Nearest town 'Payne' (Perkins is a town in Payne County), the same kind as DI45's NC, DE and PA swaps.
  - *A town misspelt:* 2019 MN Stewertville (Stewartville).
  - *Trial IDs spelling a site another way:* 2019, 2021 (two) and 2022 IN Tippacanoe (county Tippecanoe in the workbook); 2019 and 2020 IA Obrien (OBrien in 2022); 2019 ON ChathamKent and 2020 ON Ridgetown (Chatham-Kent in the other years; Ridgetown is the town).
  - *A county as the town:* 2024 AR Pulaski (soybean foliar, Nearest town 'Pulaski').
  - *Station or farm names as the town* (not Census places; the template asks for the nearest town and has Site for the station): AR Kerr (2022, 2023, 2025), 2022 SD Felt Farm, PA Rock Springs (2024, 2025), 2025 ND Prosper, MI Entrican (2020–24), WI North and South Waupaca (alfalfa, 2014).
  - Not checked: Ontario (no gazetteer); trials without a county (the alfalfa trials, 2020 MI Tarspot1, 2020 OH Columbus, 2020 IN Tippecanoe) or without a town (most corn trials), which the validator already warns about.
- **Done (2026-12-14, the maintainer's decision: the names were meant to be spelt as the site's others):** fixed in the clean workbooks, each with a Provenance row, and in the adapters so a rebuild gives the same (`corn_upload.COUNTIES`, `soybean_foliar_uft.LOCATIONS`, `soybean_environments.TOWNS`, the trial IDs in `corn_uniform_2019_2020` and `corn_uniform_2021_2022`). Trial IDs renamed: 2019_IN_Tippacanoe → 2019_IN_Tippecanoe; 2021_IN_Tippacanoe and _2 → 2021_IN_Tippecanoe_4 and _5; 2022_IN_Tippacanoe → 2022_IN_Tippecanoe_2; 2023_IN_Tippacanoe → 2023_IN_Tippecanoe; 2023_KS_Shwanee → 2023_KS_Shawnee; 2024_TN_Milan → 2024_TN_Gibson (corn; town Milan); 2025_IA_Boone2 → 2025_IA_Boone_2, with the site's other 2025 trials renumbered in legacy-ID order as the adapter numbers them (2025_IA_Boone_2 → _3, _3 → _4); 2025_ND_Cass1 and Cass2 → 2025_ND_Cass and _2; 2019 and 2020_IA_Obrien → _OBrien; 2019_ON_ChathamKent and 2020_ON_Ridgetown → 2019_ON_Chatham-Kent and 2020_ON_Chatham-Kent; 2019_MN_Stewertville → 2019_MN_Stewartville (soybean white mold); 2025_OK_Payne → 2025_OK_Perkins (soybean foliar, county Payne, town Perkins). Corn now has 50 sites where it had 53.
- **Still open:** the nearest town for the station names and 2024 AR Pulaski, from the trial teams.

### DI11. Two different 2025 alfalfa cost surveys

- **Kind:** data · **Status:** open · **Questions:** K1
- **Affects:** `data/costs/raw/`: two different copies of the 2025 alfalfa fungicide cost survey.

### DI12. The upload tool writes missing as `NA` and "not applied" as 0

- **Kind:** data · **Status:** worked around
- **Done:** adapters turn `NA` (and `.`, `-`, `???`, `…`) into blank, and never read a 0 as a measurement where it means "not applied" (e.g. insecticide rates).

### DI22. Products we can't identify or pin down

- **Kind:** product · **Status:** open · **Questions:** C2, C3, C5, C6, C10, C11, S4, S5, S7, A3, A4
- **Affects:** treatments recorded under these names, kept as written (the validator warns that they are not in the product list):
  - corn: Ontario 2019–20 rate units (C2), "HeadlineAMP1/2caramba" (C3), Revysol and Domark in 19_IL_3 (C5), the old Trivapro co-pack (C6), VJR90 (C10), Impact SIX and Monty's Liquid Carbon (C11);
  - soybean: Puroxi, Procidic, NanoStress, Hydrogen, P3, Super Mn, experimental codes (S4); Omega 500F or Lektivar (S5); the Badge formulation (S7);
  - alfalfa: Warrior or Warrior II, Serenade or Serenade ASO, Kocide formulation (A3); BAS 70004F, QRD001.109, QST713 HICFU 150FS, Respect (A4).
- **Settles it:** the answers, then `curation/schema/products.csv` and `aliases.csv`, and the clean workbooks.

### DI50. Blank disease ratings mean "not found" (2026-12-16)

- **Kind:** data · **Status:** done (soybean foliar, corn foliar) · **Questions:** F6 (in part)
- **Found:** reported by the maintainer (2026-12-16): at each rating the trial teams scout for every foliar disease, but record only those they find, leaving the rest blank or without a column; a disease found would have had a column added for that rating. So a blank is a 0, not a missing value. Not white mold: it is rated in its own protocol, and a white mold rating in one trial says nothing about the others. Some severities may be on a 0–9 scale rather than 0–100 (DI44, still open).
- **Done (soybean foliar):** `common.zero_unrated`, called by both soybean foliar adapters, the clean workbooks rewritten (`--force`) and re-exported. At each rating (date or growth stage; the 2022–25 sheet has one undated rating per trial), a foliar disease without a value on any plot is 0 on every plot rated then (frogeye leaf spot, Septoria brown spot, Cercospora leaf blight, target spot, soybean rust, downy mildew as Severity (%), sudden death syndrome as Disease index; Incidence (%) too where the rating records it for another disease). The 15 trials with no foliar rating (13 of 2022–25, among them WI Arlington every year, and 2026 NE Mead and NY Geneva) get one undated rating of 0s on their plots with a yield. Each file's Provenance says what was added. White mold is never filled. 26,453 rating rows added, all 0; no recorded value changed.
- **Not filled:** a blank in a disease column that has values on other plots at the same rating stays blank: these look like cells not filled in rather than zeros. 7 cells on plots rated for another disease (2024 MI Lansing's brown spot is 1–20% on every other plot and blank on five rep-1 plots, among them a check; 2025 TN Milan's check plot 101 and 2024 IA Ames' plot 409 likewise); and plots with no rating at all in a rated trial get none (2024 LA Winnsboro's check plot 209, which has a yield; plots with neither a yield nor a rating in 2023 MS Stoneville_4, 2023 ND Oakes and 2024 ND Fargo).
- **Effect (ROI pipeline, `pipeline/fit/explore/soybean_foliar.py`):** every trial with yields now has a main-disease severity (108, was 93); the 15 newly rated trials, and 8 whose recorded ratings were all 0, have the main disease "none found" (`ingest.NO_DISEASE`; before, the 8 were labelled with whichever disease came first). The none-or-trace class grows from 20 to 35 trials, its observed mean benefit falls from 3.1% to 2.3%; the linear form's intercept 3.1 → 2.7%, slope 0.31 → 0.33 per % prevented. Within the trials rated before, the main disease and its severities are unchanged.
- **Corn foliar (2026-12-16):** the same rule (`common.zero_unrated` in the four plot-level corn adapters, the clean workbooks rewritten with `--force` and checked: apart from the ratings and DI52's trials, the export is unchanged). The diseases scouted are the 15 named in any corn trial; 'total foliar' is never filled, and a rating of 'total foliar' alone separated no diseases, so nothing is filled there. Corn trials rate some diseases on some dates only (2020 DE Sussex_2's gray leaf spot on three dates, both diseases undated; 2022 MS Washington's rust and Curvularia on two dates): a disease the trial rates at another of its ratings gets a 0 only at ratings dated before its first value, never after it (a disease doesn't vanish; the team rated other diseases that day) nor at an undated rating. Leaf positions: a 0 goes in the positions the rating used (the ear leaf at 2022 AL Baldwin), else Whole plot. 142,158 rows added, all 0. The 10 corn trials without a foliar rating (ND Cass in 2020, 2023 and 2025, 2021 NE Clay, the two 2022 VA Suffolk trials and others) now have severity 0; with the 7 whose ratings were all 0, their main disease is "none found" (`ingest.NO_DISEASE`, now corn's rule too). The efficacy fit (D26) is not moved: it keeps checks with ≥ 2% of a disease.

### DI51. Severity scales inferred per trial; trials of unknown scale withheld (2026-12-16)

- **Kind:** data, analysis · **Status:** worked around (an inference until F6 answers) · **Questions:** F6
- **Found:** DI44's scales. The coordinator (2026-12-16, through the maintainer): Mississippi rates on its own 0–9 scale, the table on its corn sheets (corn-foliar raw 2019 and 2020 uniform-trial plot workbooks, sheet 'Mississippi', beside the plots: 0 → 0, 1 → 2.5, 2 → 10, then 10% a step to 9 → 80; DI30). The maintainer, from the soybean sheets: North Carolina on the same 0–9 scale in every site-year but 2025 Lewiston-Woodville (clearly %); Louisiana and Arkansas on a 0–9 scale with half scores (assumed). The advice the maintainer had: drop a trial whose rating scheme isn't known. The export holds % only. 2025 MS Stoneville_2's severities are a 0–9 score × 100/9.
- **Done:** `curation/scales.py` decides one scale per trial ('total foliar' aside), in order: multiples of 100/9 → the score recovered (× 9/100) and converted on the state's scale; any value above 12, a fraction other than .5, or every value on the 5% grid reaching 10 → %; the state's scale (`STATE_SCALES`: soybean MS, NC, LA, AR and corn MS, NC → Mississippi's table, the only 0–9 table we have; a whole number above 9 there → unknown); corn → %, its sheets heading the severities "(%)" (`STATED_PERCENT`); otherwise unknown where any severity is above 0 (% where all are 0). `UNKNOWN_TRIALS` names trials whose values pass a rule but are doubtful (2023 MO Columbia: brown spot only 25, 50 or 75, % of canopy height?). `common.rate_scale`, in every soybean and corn foliar adapter before DI50's 0s, converts the scores in place (a half score between its neighbours); the scores stay in the raw files; the trial's Severity scale (Trial field, `severity_scale` in trials.csv) names the scale, its Provenance the table and the reason. A trial of unknown scale keeps its values as % in the clean workbook with Severity scale 'unknown', and `export.WITHHOLD_UNKNOWN_SCALE` keeps it out of the export (`export.json` lists it): False brings it back. A 'total foliar' on a scale stops the adapter (a sum of scores can't be converted; none so far).
- **Result, soybean foliar:** Mississippi's table for Mississippi's 9 rated trials, Louisiana's 4 (2022 Winnsboro all 0), 2024 AR Pulaski (frogeye 1–5 → untreated 32.5%) and North Carolina's 2024 Lewiston-Woodville (frogeye 4–9 → untreated 62.5%), 2024 Rocky Mount (0, 3–8 → 25%) and 2025 Rocky Mount (all 0: its sheet's '.' read as nothing found, DI54); 2025 Lewiston-Woodville %. **Withheld, scale unknown (10):** 2022, 2023, 2025 and 2026 MI Lansing (whole or half numbers to 10), 2023 KS Parsons and Scandia (0–3), 2023 ND Oakes (0–8, halves), 2025 and 2026 AR Kerr (whole numbers to 10 and 12: above a 0–9 scale, Kerr's 2022–23 being %), 2023 MO Columbia. The export has 100 trials (was 110). **Corn foliar:** 2021 MS Washington_2 on Mississippi's table (its sheet has scores 0–3); every other trial % as its sheet says, none withheld for its scale.
- **Tried and set aside:** Horsfall–Barratt (1–12, class midpoints) for Mississippi (before the coordinator's answer), Louisiana's soybean trials and a pattern of consecutive whole numbers without a 0 (2024 AR Pulaski, 2025 LA Franklin); a site's other years in % over its state's scale (`PERCENT_SITES`, briefly: it read 2024 NC Lewiston-Woodville as %, which the maintainer's reading of the sheets undid); % by default for soybean trials of small whole numbers (now unknown, withheld); the scores kept beside the % in their own columns.
- **Evidence check (2026-12-16, on the raw values; a scratch script, not kept):** for each trial not clearly %, its untreated main-disease severity read as %, Horsfall–Barratt and Mississippi's table, against (a) the site's other years, (b) clearly-% trials of the same main disease within 500 km (the same year where 3 or more, else any year), as a z-score on log(1 + S), and (c) the yield link in the clearly-% trials (trial benefit on log(1 + S)). The yield link separates nothing: its residual SD (13% soybean, 6% corn) dwarfs the difference the readings make (a few tenths of an SD). Neighbours are few (0–9, mostly other years) and spread widely; no reading is an outlier (|z| > 2) for the trials in question, except some readings the rules already reject (2024 NE Clay corn on Mississippi's table z 4.5; MI Lansing's brown spot on a class scale z 1.8–2.3). Leaning, not proof: 2024 AR Pulaski (% z −1.3, Horsfall–Barratt −0.4, Mississippi 0.6) and 2024 NC Rocky Mount (−1.5, −0.1, 0.6) sit low as %; 2024 NC Lewiston-Woodville (−0.7, 1.7, 1.7) sits high on a scale, and its site rated % (decimals) in 2025. Louisiana's soybean trials have no neighbour or % year to compare with; their readings differ little (checks 0.9–4.0% on Horsfall–Barratt, 0.75–2.7% as %).
- **Effect (exploratory soybean fit, 98 trials with yields):** the linear form's slope 0.28 ± 0.07 per % prevented, intercept 2.2%; the pressure-free form 17.8 AIC worse; Spearman of trial benefit with the main disease's check severity 0.22 (p 0.03).
- **2026-12-16 (DI54):** the workbooks state % for 2022 and 2023 MI Lansing and 2023 ND Oakes (`scales.STATED_TRIALS`): back in the export. 2022 IL Shawneetown's frogeye is on a linear 0–9 scale (1 = 10%) its decimals hid: converted × 10 by the corrections. 2023 KS and MO stay withheld; 2025 and 2026 MI Lansing too, though the same team rated % in 2022–24 (F19).

### DI52. Corn: North Carolina's 2024–26 trials withheld (2026-12-16)

- **Kind:** data · **Status:** withheld from the export · **Questions:** none
- **Found:** the coordinator and the maintainer (2026-12-16) think the ratings and yields of North Carolina's 2024–26 corn trials invalid (2024 NC Rowan, 2025 NC Rowan and Rowan_2; none from 2026 yet).
- **Done:** `curation/export.py`'s `WITHHELD` keeps NC 2024–2026 out of the corn-foliar export; `export.json` lists the trials and the reason. The clean workbooks stay in `data/corn-foliar/clean/`, to be reinstated or fixed there if the doubt is resolved.

### DI54. The compiled 2022–25 soybean foliar sheet against the cooperators' workbooks (2026-12-16)

- **Kind:** data · **Status:** worked around (open: F15–F21) · **Questions:** F15–F21
- **Source:** brought by the maintainer 2026-12-16 (`raw/originals/`, named by trial; `raw/2024_uniform-trials_state-sheets.xlsx`; `raw/2022-2025_uniform-trials_combined.xlsx`): the cooperators' own workbooks for 30 of the 36 2022–23 trials (Iowa's 2024 too; two files each for Kansas's two trials), the 2024 template with a sheet per state (all 25 of 2024's trials, and 2023 VA Suffolk), and the intermediate compilation the pipeline input was made from: its '2022-2025' sheet is the pipeline input's parent, row for row and yield for yield, with per-year sheets, an older compilation ('Old data - 2022-2024') and a code table (treatments 1–36 with rates and timings, the states per year). This answers F1 in part (DI41).
- **Check:** every workbook against its environment in the pipeline input, plot by plot, by script (scratch scripts, not kept): about 7,600 values (rep, treatment, yield, each disease column the sheet fills). Values were copied faithfully: no row shifted, no plot dropped or added in a trial, yields to full precision or rounded to 1–2 decimals (KY, MI, DE, IN, and the 2024 DE sheet). Where a workbook has several rating dates, the compiler took the last (the intermediate compilation heads its disease columns "Last rating"). The errors are in how plots, treatments, diseases and trials were put together.
- **Corrected** (`adapters/soybean_foliar_corrections.py`, from the workbook named in each trial's Provenance; the replaced values in Source extras):
  - *2023 WI Arlington:* treatments and reps assigned in plot order (101–104 the check in reps 1–4, 105–108 Topguard …); the trial's randomization gives 101 trt 5, 102 trt 6 … Yields were on the right plot numbers, so 42 of 48 plots had the wrong treatment and 36 the wrong rep. From the randomization (trt 12, the second check, numbered 1 as compiled; DI42's two checks a rep are by design: the protocol lists trt 12 'Non-Treated').
  - *2024 MO Columbia:* the sheet's secondary disease, Septoria brown spot, under FLS on all 44 plots (SBS 'NA'): moved to brown spot; frogeye is not found (DI50).
  - *2022 IL Shawneetown:* frogeye on the cooperator's "linear severity rating scale 0-9 … 1 = 10% of leaf area covered … 9 = 90%" (Septoria in %), read as % (`curation/scales.py` took the decimal means for %): × 10, so the check's 0.68% is 6.8%.
  - *2023 MI Lansing:* 'FLS Severity' was the frogeye incidence (% DI, upper canopy, 8/14 R5): the severity of the same rating (differs on plots 101 and 108). The workbook states every rating a plot-wide 0–100 % estimate, and 2022's computes its index as (DS/100) × DI: both trials % (`scales.STATED_TRIALS`), no longer withheld (DI51). The seven plots the 2023 workbook highlights for a pivot track (204, 205, 303, 304, 311, 401, 402; 204 the trial's lowest yield) noted.
  - *2024 IA Ames:* frogeye from the R4 rating (8/16), brown spot and SDS from R5 (9/9): frogeye from R5 too (the later rating, the higher, and the one where the treatments differ: check 2.85 against 0.72 at R4). Plot 409 wasn't rated at R5 ("too badly lodged"): blank.
  - *2024 MS Stoneville_2 (sheet 'MS #1'):* 'CLB Severity' is the sheet's 'CLB incidence (1-4)', a class, which DI51 then converted on Mississippi's severity table: removed, and Cercospora leaf blight left blank rather than read as not found (`common.zero_unrated`'s `keep_blank`; the sheet also has a 'CLB categorical (0-6)' rating, scale unknown). *2025 IA Ames* likewise: its CLB, on the intermediate compilation (0, 33.3, 66.7, 100 on all 50 plots), is not in the pipeline input, so DI50 had read it as 0: blank (F19).
  - *2023 MS Stoneville_2:* target spot, rated with the other diseases at 10 days after application (8/31/23), left out (1 on plot 407): added.
  - *2023 ND Oakes:* plot 401's yield (64.9 bu/A) lost (its rating was missing); planting and harvest dates Fargo's: 2023-05-26 and 2023-10-19 from the workbook. Its severities are headed "Sev%": %, no longer withheld (DI51).
  - *2023 NE Harvard and Concord:* the workbooks' yields are dry matter (bushels = weight × (1 − moisture)/60), 13% below the export's 13% moisture basis: × 100/87 (responses within the trials unchanged).
  - *2023 IN Vincennes trt 8:* the cooperator notes "Topsin applied with 4.5 fl oz (protocol says 20 fl oz)" (an ARM setting error): 36 + 4 + 4.5.
  - *2022 AR Kerr:* applied 8/15 at early R4, every timing listed R4: R4, not R3.
  - Plot notes: 2023 AL Shorter plots 107 and 410 (100.2 and 86.6 bu/A, heavy weights and low test weights beside unharvested plots: combine carry-over?), 2023 IN West Lafayette plot 110 (DI46's 86.8: harvested length 20.9 ft against about 30).
- **Withheld** (`export.WITHHELD_TRIALS`; clean workbooks kept):
  - *2023 MS Stoneville* (trial 1, '15 SOUTH'): the cooperator's harvest sheet and rating sheets give different treatments for 29 of 40 plots (reps 2–4); the compiler took treatments from the harvest sheet and joined the ratings by plot number, so either the ratings or the yields sit under the wrong treatments. And 19 of 40 yields were computed with moisture and test weight entered as 0 (about 12% high; 3 of 4 checks, all 4 Topguard plots) (F15).
  - *2024 LA Winnsboro:* the 2024 template's Louisiana sheet (Franklin Parish: plots 101–410, 10 treatments × 4 reps, applied at R4, planted 9 May, no disease, 29–44 bu/A) is the trial the older compilation has; the pipeline input has another (plots 109–1012, varieties AG56XF2 and AG58XF3, trt 12 twice in rep 1, 15–32 bu/A, its coordinates about 20 km west of Winnsboro; its 1–5 ratings CLB in the per-year sheet, target spot in '2022-2025'; the variety 'AG 46X65' in neither). Neither is ingested until F16 is answered.
- **Not corrected, asked (F17–F21):** 2024 ND Oakes' sheet has no yields though the compiled sheet has 44; rates set to the protocol's where the cooperators recorded others (2024 PA Lucento 3, OK Topsin 13.7 and Miravis Top 8, MS Echo 32, MO Aproach Prima 20 on two plots; 2025 Badge 2 and 28.8 fl oz, Lucento 5.5, Adastrio 13.7; 2022 SD Miravis Neo 8); KY Princeton 'inoculated' 2022–23 that neither workbook mentions; trial details the workbooks leave blank (2022 MS seeding rate, 2022 WI variety and seeding rate, several 2024 seeding rates, 2024 SD row width) or give otherwise (2024 AL Elmore County, compiled Macon; 2025 NC row width 36 or 30; 2023 AR Kerr's application record R1, its treatment list R3; 2022 MS R3.5); rating choices (the last rating, not the peak: 2022 KY Princeton's 9/06 rating is up to 30 points higher on 14 plots; 2022 MI's lower-canopy frogeye, 2023's upper); 2022 AL (40 plots, no ratings) in the older compilation and dropped from the new one, and 2023 PA Rock Springs (56 plots) marked "not added".
- **Settled by the workbooks** (recorded where they belong):
  - *Scales (DI51, F6):* % stated in AR (2022, 2023), KY (2022, 2023), IN (2022, 2023), IA (2022–2024), MS 2022, NE, ND (2023) and MI (2022, 2023); 2023 LA Winnsboro heads frogeye "FLS 0-9" with half scores (the table unstated); 2023 MO Columbia's 25/50/75 is brown spot "DS" on the lower canopy at R5 (8/15), beside an incidence of 100 on every plot (not % of canopy height; still unknown, withheld); 2023 KS Parsons and Scandia's frogeye (0–3) has no unit, while the same sheets head a 1–9 SDS severity "(%)": still unknown, withheld. 2023 NC has no disease rating in its workbook.
  - *What the columns are:* 2024 IA Ames' 'SBS Severity' is a brown spot index (vertical spread × mean severity / 100), labelled "severity (%)" in the cooperator's own standardized sheet: kept. SDS indexes are incidence × 1–9 severity / 9 (IA, IN Vincennes); 2023 MO's SDS values 0.33 and 0.78 are 3/9 and 7/9 (withheld anyway); 2024 NE Harvard's SDS is a % severity.
  - *Rating dates and stages:* per trial in the scratch findings; e.g. 2022 IL R5.9, KY 9/13, MI 8/31; 2023 AR 8/23 (27 DAA), IN West Lafayette 9/11 (R6/R7), IN Vincennes 8/18 (R6), IA 9/13 (R6), KY 9/6 and 9/18, MI 8/14 (R5), MS 8/31 (10 DAA), ND 9/8 (late R6), KS 8/01 and 9/05 (R6); 2024 TN 9/11, VA 9/19, SD 9/13. Not yet carried into the clean data (the pipeline input has one undated rating per trial).
  - *Products (DI43, F5):* 'Topguard' is Topguard EQ in the workbooks that name it (WI's protocol, among others); the 36 fl oz chlorothalonil in the Echo + Folicur + Topsin mix is a 720 SC (written Equus 720 in MS, ND, LA, MO, NC; Chlorothalonil in WI); 'Topsin' at 20 is Topsin 4.5 FL in fl oz/A (IA, IN, SD, IL; WI writes 'Topsin M SC'). Applied 2026-12-18 to every year 2022–26 (Topguard EQ, Echo 720 or Equus 720 SST as written, Topsin 4.5 FL; DI43); for 2024–26 an inference from 2022–23, recorded in each trial's Provenance, while F5 asks whether it holds.
  - *Plots (DI42):* 2022 MI Lansing's 'Plot' is the field range; its plots are pass × range. 2022 SD Felt Farm has no plot numbers in its workbook either. 2022 and 2023 IA Ames run Topsin 20 fl oz twice a rep by design ("independent in the experimental design"; the workbook numbers the second trt 13). The repeated plot numbers in 2024 OK Bixby and 2023 VA Suffolk are in the cooperators' sheets too. 2024 NE Harvard's sheet has no rep column (DI42's reps from plot numbers stand). 2023 KS Scandia had 3 reps and no trt 11; Parsons' and Scandia's trt 8 were never sprayed, and the compiler left them out.
  - *Trial details (DI45):* 2023 KY Bowling Green's workbook leaves the planting date blank (the 2023 reading stays an inference, its spray and harvest dates fit it); 2023 LA Winnsboro_1's variety is 46x65.
- **Not ours to fix:** inside the cooperators' own files, 2023 ND Oakes' SAS sheet has Septoria 10 on plots 204 and 305 where its rating sheet has 8 (the compiled sheet has 8), and its yield sheet gives plot 202 trt 3 where the randomization has 9 (the compiled sheet has 9); 2023 IN West Lafayette's harvest sheet swaps plots 203 and 204's yields (0.3 bu/A apart) against its data sheet; KS Parsons plot 208 has stand count 0 at V8 and 53.4 bu/A.
- **Effect:** the export has 101 trials (was 100): 2022 and 2023 MI Lansing and 2023 ND Oakes back, 2023 MS Stoneville and 2024 LA Winnsboro out.
- **The 2025 template (2026-12-18):** a share of 32 files (`soy-foliar-20261218`), of which one is new: the 2025 template the cooperators filled in, a sheet per state (`raw/2025_uniform-trials_state-sheets.xlsx`; a 'Trt List and Codes' sheet with the protocol's 14 programs, a 'Template' sheet that is ND Fargo's plots with the variety in the yield column, and 19 state sheets holding 24 of 2025's 30 trials; none for IA Ames, MI Lansing, OK Perkins, PA Landisville, PA Rock Springs or VA Suffolk). The rest: 20 files byte for byte as collected; the 2022–23 workbooks of IA, KY, MI (2022 and 2023), MS Stoneville_2, ND Fargo and Oakes and IL with the same cells or plots (re-saved; KY's Rep and Trt columns swapped; ND Fargo's yields re-sorted without a header; MS three labels added); the 2024 template and the 2026 workbook with the same cells (floats written shorter; an empty sheet added); two slide decks of the coordinator's yearly updates (2022 and 2023 treatment means pooled over sites, with net returns; the 2025 deck's "2024" slides repeat 2023's charts), not trial data.
  - *Checked against the pipeline input* (scratch scripts, not kept): every plot of the 24 trials found; every yield equal (blanks where the sheet has '.': KY Bowling Green's 2, LA's 4); every product equal but names (Tigris Azoxyprop, AzoxyProp, Quilt for the generic Quilt; AR's 'Generic Quilt Xcel' compiled Quilt Xcel); every timing but LA's Trivapro (below) and SD's R3 fb R5 filled down as R6, R7, R8; every severity equal but KY's, NC Rocky Mount's and MS Stoneville_2's (the sheet's 0–9 scores, compiled × 100/9: DI51 converts them on Mississippi's table, which the sheet's notes support: "Disease evaluated on a 0-9"); trial details equal but those below and LA's seeding rate (blank in the sheet, 140,000 compiled: kept). The 'Treatment code' column is the protocol's code, not the compiled sheet's trial-specific number; MO's "two programs as trt 17" (DI42) are codes 6 and 9 in the sheet.
  - *Corrected* (`adapters/soybean_foliar_corrections.py`):
    - *2025 KY Princeton and Bowling Green:* the sheets rate frogeye on three dates (Princeton 8/15, 8/29, 9/11; Bowling Green 8/19, 9/3, 9/17), three severity readings a plot and an incidence each; the compiled value is the third reading of the last date on all 96 plots. Now three dated ratings, each the mean of its three readings, with the incidence (`SUPPLEMENTS`); the readings, a Phyto % and a defoliation % per plot in Source extras; severities stated % ("FLS Sev%", `scales.STATED_TRIALS`). Princeton's check at the last rating: 23.7% (was 24.5 from the third readings).
    - *2025 NC Rocky Mount:* its rows are 30 in, not 36 (F20: 36 is Lewiston-Woodville's). Its disease is '.' and its severity blank on all 40 plots (compiled as frogeye 0). Briefly blanked as not rated; then read as DI50 reads a blank (the maintainer, 2026-12-18: the team would have rated the field on the protocol's dates, so '.' is no disease found): every disease 0, as before.
    - *2025 LA Winnsboro:* Trivapro (13.7 fl oz/A) at R5 on all four plots, compiled R3; planted 2025-03-26 and harvested 2025-07-29, compiled 2025-05-06 and 2025-07-09 (64 days, too short for a soybean crop).
  - *Added without correcting* (Source extras; trial notes): LA's Phyto score (0–9) per plot; MS Stoneville's and Stoneville_2's Phyto ratings and Stoneville_2's target spot "incidence", which its notes say is the position in the canopy (0–9: 1–3 lower, 4–6 middle, 7–9 upper), not a %; the cooperators' notes on MS Stoneville_2's scales, on AR Kerr (the switch of Delaro Complete for Miravis Top "never made it to techs", and the Quilt used was Quilt Xcel: F5) and on AL Tallassee (DI46: withheld). "Phyto" is not defined in the sheets (phytotoxicity?).
  - *Not changed:* LA 2025's empty disease columns (DI50 reads them as no disease found, as before); ND Fargo's harvest date (blank in the sheet, 2025-10-06 compiled); MS Stoneville_2's row widths (40, 44, 48 down the plots here too: F7).
  - *Effect:* the export has 100 trials (AL Tallassee out, DI46); 2025 KY's ratings 1,872 rows a trial (was 336: three dates, incidence and the DI50 zeros at each); NC Rocky Mount's ratings unchanged (every disease 0).

### DI55. The trials against their protocols (2026-12-18)

- **Kind:** data · **Status:** worked around (open: F18, F22) · **Questions:** F3, F9, F18, F22
- **Practice (the maintainer, 2026-12-18):** when data comes with a treatment protocol, or one exists for its year, every trial's treatments are cross-referenced against it before an adapter is written (README, Workflow). A cooperator's treatment code, where it is the protocol's, decides what a treatment is; where a trial has no code (or only the original analyst's compiled number), we can't tell and the product stays as written.
- **The check:** `checks/soybean_foliar_protocol.py` → `docs/soybean-foliar-protocol-check.md`, with the classes in `curation/protocol.py` (match, name variant, same active ingredients, same actives at another concentration, unknown, substitution; code not in the protocol; no code; rate or timing differ; the code whose program the plot's is). Protocols with codes: 2024 and 2025 (the templates' 'Trt List and Codes', codes 1–13 and 1–14), 2026 ('Treatment Codes', in the original analyst's master codes 1–38). 2022–23 have none: the cooperators' workbooks number their own treatments, and the master list (combined file, 'Trt and State Codes') was assigned from the names. Each trial is read under the numbering that fits it best: the protocol's codes, their places in the protocol's list, or the previous year's codes. For 2024–25 the cooperators' codes are also set against the compiled sheet's master codes.
- **Found, 2024** (1,115 plots in the template; 73 not in the compiled sheet: 2024 LA's other trial (F16), TN Milan's six treatments outside the protocol, AL's Adastrio, one MI plot, NC Rocky Mount's unsprayed 10): 950 match, 28 name variants, 22 same active ingredients (ND, OH and PA's Equus 720 for the mix's Echo at code 8: compiled as Echo, already the protocol's), 75 substitutions, 4 unknown (AR's 'teb' for Folicur), 4 outside the protocol (MI's Quadris at 14), 32 without a code. AR Pulaski, MS Stoneville, NC (both), OK Bixby and VA Suffolk number Miravis Top 9 and Topsin 10 (the list's Delaro Complete and Miravis Neo): a southern list, compiled by the products' names; SD Brookings numbers its own (8 Delaro Complete, 9 Miravis Neo, 10 Folicur + Topsin, whose rate '4/20' the spreadsheet read as a date); MO Columbia's Aproach Prima at Topsin's 11; NC's code 8 is Equus alone (the protocol's Echo + Folicur + Topsin; compiled Equus). Rates: F18's (KY Princeton's Topsin 20, 21, 22, 23 is a fill-down, not a rate); LA (Franklin) at R4 throughout. 929 of 998 compiled master codes are the codes' programs'; the rest are the southern list, coded by name.
- **Found, 2025** (1,019 plots, 24 trials): 728 match, 98 name variants ('Generic Quite' is the protocol's own typo for code 9), 32 same active ingredients (NC Lewiston-Woodville and Rocky Mount's Quilt Xcel, MS's two trials' 'Quilt', at codes 6 and 9), 8 same actives at another concentration (KY's two trials write OxiDate 5.0 at OxiDate 2.0's code 10; compiled 'Oxidate'), 6 unknown (OH's Fortuna 75 WDG at its own 13), 147 substitutions: Viatude at 10 (Oxidate's) where the site has no OxiDate (AR, IN ×2, ND ×4, NE ×2, SD); Miravis Top for Delaro Complete (AL and MS ×2 at 2, 7 and 8; KY Bowling Green at 7 and 8; NC Lewiston-Woodville at 7) and at 10 (NC ×2); Priaxor (MS ×2), Veltyma (MO), Delaro (WI) and Trivapro at R5 (LA) at 10; checks at 6 and 9 (LA: no generic Quilt) and 12 (WI: its second check); Quadris 14 at Affiance's 5 (NC Rocky Mount); Adastrio on NC Rocky Mount plot 404 at Delaro Complete's 2 (F3); IN Vincennes' 6 and 8 swapped (Delaro Complete R3 fb R5 at 6, the generic at 8); OH's own 12 and 13 (generic fb Fortuna). Rates: Badge 28.8 fl oz (1.8 pt; the protocol 1.5 pt) in AR, AL, DE, IN ×2, MO, ND ×4, SD; AL's Adastrio 13.7. Timings: SD's 8 'R3 fb R6/R7/R8' (a fill-down), LA's Trivapro R5 (corrected, DI54). Compiled sheet: 803 of 1,019 master codes are the codes' programs'; the rest coded by the product's name, except DE Georgetown's, which are the cooperator's 2025 codes (3–14), not master codes; products differ only in AR's 'Generic Quilt Xcel' (compiled Quilt Xcel), KY's OxiDate 5.0 (compiled 'Oxidate'), MS's 'Quilt' (compiled the generic); rates in Badge, AL's Adastrio and NC Rocky Mount's Quadris (14, compiled 6).
- **Found, 2026** (908 plots, 19 trials): IA, IL, MS, ND (both) and SD number 1–12 by the places in the protocol's list (1, 9, 14, 15, 16, 17, 37, 38, 18, 19, 20, 22: their 6 and 11 are codes 17 and 20); AL by the 2025 codes; the rest by the codes. 708 match, 76 name variants, 8 same active ingredients (MS's 'Quilt' at 17 and 20: the generic, as the adapter has it since 2026-12-18), 8 unknown (AL's 8 and 9 unrecorded: by the 2025 codes Delaro Complete R3 fb R5, or AL's Miravis Top, and the generic Quilt R5; F9), 28 substitutions (AL's and MS's Miravis Top for Delaro Complete, MS's Priaxor for Viatude, IL's Revytek at Viatude's place 12), 12 outside the protocol (AR's 41, Miravis Top), 68 without a number (MI's 48; MO's and WI's Stratego YLD, OH's OxiDate). Rates: AR's Maxentis 11 (13.2). Timings: MO Rock Port's R4 for R5 (codes 18–20), NY's 18 and 20 at R3 on three plots (the fill-down DI48 reads as the protocol's).
- **The code rule** (`curation/protocol.py`, `is_protocol_product`; the maintainer, 2026-12-18): where the cooperator's code is the protocol's and the plot's product is the code's product, a name of it, or a product with its active ingredients (concentrations not known to differ), the treatment is the protocol's product; a product with other active ingredients is a substitution and stays as written; without a code, as written. Applied by `soybean_foliar_uft.by_protocol` (2024–25, the template's code per plot, found by plot number and yield) before the adapter reads the compiled sheet, recorded in each trial's Provenance with the value replaced in Source extras.
- **Changed:** 2025 NC Lewiston-Woodville and NC Rocky Mount: Quilt Xcel at codes 6 and 9 (R3, R5) → `azoxystrobin & propiconazole (generic)`, master codes 25/26 → 17/20 (8 plots and 2 treatment rows each); 2025 AR Kerr: 'Generic Quilt Xcel' at 6 and 9, compiled Quilt Xcel, likewise (withheld from the export, DI51; its notes quote the cooperator: "we used QX"). Export: 4 treatment rows, 16 plots' treatment numbers, NC Lewiston-Woodville's source files; still 100 trials. Nothing else changes under the rule: 2024's Equus 720 at code 8 is compiled as Echo already, MS's 'Quilt' (2025, 2026) is the generic already.
- **Left as written:** 2025 OK Perkins and PA Landisville (not in the 2025 template: no codes) keep Quilt Xcel, said so in their Provenance (F22); 2026 MI Lansing has no numbers: its Quilt Xcel stays, numbered 17 and 20 by inference (`soybean_foliar_uft_2026.NUMBERS`); KY's OxiDate 5.0 is not OxiDate 2.0 by the rule (another concentration): *recorded as OxiDate 5.0, a program of its own (the maintainer, 2026-12-18: likely 5.0; a different concentration is a different product), `by_protocol`'s concentration branch*; every substitution above.
- **For the analysis:** 2025 DE Georgetown's treatment numbers are its 2025 codes, not the master codes the other 2022–25 trials use; the southern 2024 list's 9 and 10 are coded by product. The clean data names products, so programs pool by product, not by number.
- **Corn, Ontario (2026-12-18, the maintainer; D38):** 2019 and 2020 ON Chatham-Kent's 'Quilt' is Quilt Xcel (`corn_uniform_2019_2020.FIXES`). 2020: the sheet has no code column, but lists its treatments in the order of the 2020 coordinator workbook's 'Treatment codes' table (Lucento, Trivapro, Miravis Neo, Veltyma, Delaro, then 'Quilt': codes 2–7, and 7 is Quilt Xcel at VT). 2019: Ontario's own design, no code table: by the maintainer's rule (the old Quilt not sold since 2010). Corn's Quilt Xcel program gains these 2 trials at its next refit.
