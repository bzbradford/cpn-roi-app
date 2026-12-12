# Problems with the trial data and the original analyses

Every problem found while bringing the legacy fungicide trial data into the data template: in the data as it reached us (missing files, entry errors, unclear products or units), and in the original analyses built from it (pooled treatments, wrong counts, mislabelled programs). Each says what it affects, what we did about it, and what would settle it. Those only the trial teams can answer are asked in `questions.md`, by question ID (C#, S#, A#, K#).

- **IDs** (DI#) are stable: never renumbered, new ones at the end. Code, provenance sheets and `docs/data-inventory.md` cite them.
- **Kind:** *data* (the source files), *analysis* (the legacy analyses or tools), *product* (the product list).
- **Status:** *open* (waiting on an answer or on files), *worked around* (the clean data handles it, noted in each trial's Provenance sheet; kept for the record), *for the analysis* (the clean data keeps everything apart; the analysis decides), *resolved* (answered or fixed; the entry says how and when).
- **When an answer arrives:** record it under the question in `questions.md` and move the question to Answered there; update the problem here (what changed, the date, status); fix the clean workbooks in place with a Provenance entry. A problem stays listed when resolved.

Problems in the legacy ROI app's models and parameters (rather than the trial data) are in the ROI repo's `docs/legacy-audit.md`.

| ID | System | Problem | Kind | Status | Questions |
| --- | --- | --- | --- | --- | --- |
| DI1 | corn | 2019–2022 plot data missing for 87 trials (means curated meanwhile) | data | open | C1 |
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
| DI18 | alfalfa | structure left implicit; units missing; odd yields | data, analysis | worked around | A1, A2, A5, A6 |
| DI19 | soybean | environment-file errors; legacy timing relabels | data, analysis | worked around | S8, S9 |
| DI20 | corn | 2022 uniform trials: source problems | data | worked around | C13–C17 |
| DI21 | corn | 2022 uniform trials: legacy analysis errors | analysis | for the analysis | |
| DI22 | all | products we can't identify or pin down | product | open | C2, C3, C5, C6, C10, C11, S4, S5, S7, A3, A4 |
| DI23 | corn | ANOVA workbook: trial IDs on the wrong rows | data | worked around | |
| DI24 | corn | ANOVA workbook: entry problems | data | worked around | C18 |
| DI25 | soybean | environment 12 has no treatments | data | resolved | S10 |

## Corn

### DI1. 2019–2022: most uniform-trial plot data is missing

- **Kind:** data · **Status:** open · **Questions:** C1
- **Affects:** 87 of the 154 trials from 2019–22 in the legacy corn fit: the 2019–2021 uniform trials and the 2021–22 Xyway coordinated trials (`-Xy`, 13 of them from 2022).
- **Found:** 67 have plot data (46 upload-tool files, and the 21 uniform trials of 2022 from the compiled workbook, DI20). For the rest we have only the coordinator's ANOVA workbook (treatment and check means, MSE, rep count) and, for one trial (2019 IA O'Brien), a SAS program with the plots as `datalines`.
- **Done:** the 87 trials are curated from the ANOVA workbook's means (`adapters/corn_trial_means.py`): Trial and Treatments as for any trial, and a Trial means sheet (treatment means of yield and foliar severity, plots behind each, MSE, p-value). The export flags them (`data_level` = `means`) and writes the means to `trial_means.csv`, so the analysis can use them where plot data is missing. All 760 legacy fit rows for them are reproduced (`checks/corn_trial_means_parity.py`); see DI23 and DI24 for what the workbook needed. Replace each with its plot data if it turns up.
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
- **Found:** Cadet, Badge X2 and Phostrol have no white mold claim on their labels; Heads Up is labelled only as a seed treatment; Xyway LFR may not touch soybean seed in-furrow. Recorded as applied; worth a note wherever results for them are shown.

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

## All systems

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
