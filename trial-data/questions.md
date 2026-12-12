# Questions about the fungicide trial data

We are rebuilding the Crop Protection Network's fungicide ROI calculator from the original trial data, and bringing that data into one consistent format so it can be reused (ROI models now, a trial database later). Going through the files turned up gaps and things we can't tell from the data alone. If you ran or coordinated any of these trials, or know where the files are, we'd be grateful for whatever you can answer, even partly.

Trial IDs are as they appear in the data: `<year>_<state>_<n>` (e.g. `21_IN_2`), with `-Xy` for the Xyway trials. Each question has an ID for replies, its status, and the problem it belongs to (DI#, described in `problems.md`).

**Keeping this file:** an answered question moves to *Answered* at the end, with the answer, who gave it (by role), the date and what we changed; a partly answered one stays here with the answer so far. Questions are never renumbered; new ones take the next ID in their section.

## Corn: uniform foliar fungicide trials, 2019–2022

**C1. Plot-level data for the 2019–2022 uniform and Xyway trials.** *Open · DI1.* For about 90 of these trials we have only each trial's ANOVA summary (treatment and check means, MSE), not the plot data behind it. We'd like to start from plots for every trial. One trial (2019 IA O'Brien) came as a SAS program with its plot data typed in as `datalines`, so the others may exist in the same form. Do the plot data (spreadsheets or SAS files) still exist for these?

- 2019: AL_1, AR_1, DE_1, IA_2–5, IL_2–5, IN_1–2, KY_1–2, LA_1, MI_1, MO_1, MS_1, ND_1, ON_1, SD_1, TN_1, VA_1
- 2020: AR_1, DE_1, IA_1–3, IL_1, IN_1–2, KY_1, LA_1, MI_1, MO_1, MS_1, ND_1, NE_1, OH_1, ON_1, SD_1, TN_1
- 2021 uniform: AL_1, AR_1, DE_1, IA_1, IN_1–2, KS_1, KY_1, LA_1, MI_1, MO_1–2, MS_1, ND_1, NE_1, ON_1–2, SD_1, TN_1
- 2021 Xyway: AR_1, IA_1, IN_1, IN_2, KS_1, KY_1, LA_1, MI_1, MS_1, NE_1, SD_1, TN_1
- 2022 Xyway: AL_1, AR_1, IA_1, IA_2, IN_1, IN_2, KY_1, LA_1, MI_1, MS_1, NE_1, VA_1

**C2. Ontario trials: rate units.** *Open · DI22.* 19_ON_1 and 20_ON_1 record rates like 0.8 (Acapela) and "1.0 + .05" (Headline AMP + Caramba): litres per hectare? And was "Acapela(Approach)" in 20_ON_1 the Canadian Acapela at 10.9 (fl oz/A?)?

**C3. 19_ON_1 "HeadlineAMP1/2caramba".** *Open · DI22.* Headline AMP plus half a rate of Caramba, tank-mixed at VT–R1?

**C4. 2022 Xyway trials, "XywayLFR2X2".** *Open · DI16.* Timings are recorded as IF, 2x2 and 2x0. Was Xyway LFR placed in-furrow in some trials and 2×2 or 2×0 beside the row in others? Which trials used which?

**C5. 19_IL_3: "Revysol" at 8 fl oz/A (VT).** *Open · DI22.* Mefentrifluconazole alone was never sold under that name in the US: was this an experimental formulation, and what was in it? Also "Domark" in the same trial: Domark 230 ME, 210 ME or another formulation?

**C6. Trivapro in 2019–2020.** *Open · DI22.* 19_TN_1 has "TrivaproTrivapro" (13.7 + 13.7, V10 + R1): two applications? 20_ON_1 has "TrivaproA&B" at "13.6,10.3": the old two-part co-pack (Trivapro A + B), at those two rates?

**C13. 2022 Virginia trials (22_VA_1 Nottoway, 22_VA_2 Suffolk): two experiments?** *Open · DI20.* Both sheets list the V12 treatments and the VT treatments as separate sets, each with its own untreated check and plots numbered 101–606. Were they two separately randomized experiments side by side? Suffolk also numbers the VT set 1–6 again; we've read it as 7–12 (the protocol's codes).

**C14. Plot numbers given to two plots.** *Open · DI20.* 22_AL_1 (Baldwin): Lucento at V12 (trt 6) and at VT (trt 12) both have plots 104, 212, 311 and 403. 22_MS_1 (Washington): plot 403 is both Delaro Complete V12 (trt 5) and Tilt R1 (trt 14). What are the right plot numbers? (The yields differ, so these are different plots.)

**C15. 22_VA_2 (Suffolk): "Phomopsis sp."** *Open · DI20.* The only disease rated (2–50%). Which corn disease was this? We've kept the values aside rather than file them under a foliar disease.

**C16. 2022 Ontario trials (22_ON_1, 22_ON_2): rates.** *Open · DI20.* The rate column repeats the FRAC groups (3+11, 3+7+11). We've assumed the protocol rates (Headline AMP 10, Veltyma 7, Trivapro 13.7, Delaro Complete 8, Lucento 5 fl oz/A). Right?

**C17. 22_MS_1 (Washington) and 22_KS_1 (Shawnee).** *Open · DI20.* Mississippi's Tilt treatment 7 has no timing: V12, like treatments 2–6? Kansas has 12 yields below the plot data, without plots (231.7, 244.8, … 105.1): what are they?

**C18. 2020 Tennessee and Ohio (20_TN_1, 20_OH_1).** *Open · DI24.* The ANOVA workbook has no county for either: Gibson County, TN, and Columbus, OH (which county)? The Tennessee hybrid is written DKC6208, DKC6209, … DKC6221 down the rows: was it DKC62-08 throughout?

## Corn: contributed trials and the upload tool

**C7. 2024 GA uniform trial.** *Open · DI2.* There are two versions of the workbook. The one uploaded has 16 plots and 4 programs (check, Aproach Prima, Trivapro, Veltyma); the other has 48 plots and 8 programs (adding Absolute Maxx, Delaro, Delaro Complete and USF0115, each with Induce). Only half of the uploaded plots match the larger file. Which is correct, and what is USF0115?

**C8. Three trials marked dropped: 21_LA_Xyway3, 22_IN_Xyway1, 22_IN_Xyway2.** *Open · DI4.* Why were they excluded?

**C9. Ten workbooks were edited after they were received.** *Open · DI3.* We have both the original and the edited version of 19_WI_Foliar, 19_WI_Foliar Rodeo, 20_WI_Foliar, 20_WI_Foliar Rodeo, 21_WI_Foliar, 21_WI_Foliar Rodeo, 21_WI_Xyway1, 22_WI_Foliar, 22_WI_Xyway1 and 22_WI_Xyway2. Is there a record of what was changed and why? (We can diff them; the reasons are what we can't see.)

**C10. VJR90** *Open · DI22.* (2022_MI_Foliar014: alone at R1, after Topguard EQ, and after Xyway LFR 2×2). What is it?

**C11. 2025 "additive" trials: Impact SIX and Monty's Liquid Carbon.** *Open · DI22.* What is Impact SIX (maker, contents)? Which Monty's Liquid Carbon formulation was used, and at what rate?

**C12. Planting dates in the wrong year.** *Open · DI17.* These trials give a planting date in another year than the trial: 21_IN_Xyway1 (Porter Co., planted 2023-05-27?), 2022_MI_Foliar014 (Ingham, 2021-05-24?), 2022_MI_Foliar027 (Van Buren, 2021-05-11?), 2023_TN (Gibson, 2024-04-17?). What are the right dates? (2023_KS2 gave its year as 2003; we've read that as 2023.)

## Soybean: uniform white mold fungicide trials

**S1. Original data for six environments.** *Open · DI6.* We have plot data for these only in the standardized environment files, not the original trial workbooks: 2017 WI Hancock (two trials, 17247 and 17250), 2018 WI Hancock, 2019 IA Kanawha and Nashua (a 2019 master list has their yields but no disease ratings), 2019 MN Stewartville, 2024 OH Wooster. Do the original workbooks exist?

**S2. Environments left out of the analysis.** *Open · DI7.* Environment 2 (2017 WI Hancock, trial 17247) and environment 12 (2020 MI Entrican) were not in the published analysis. Why? (Low disease, a problem with the trial, or by accident?)

**S3. 2024 Indiana.** *Open · DI8.* There's a 2024 Indiana trial workbook but no standardized environment file for it, and it isn't in the analysis. Was it excluded, and why?

**S4. Products we can't identify:** *Open · DI22.*
- Puroxi (also written "Puroxi (OxyBlast)"): 2019 IA Kanawha, IA Nashua, MN Stewartville, WI Hancock
- Procidic: 2018 WI Hancock; 2019 IA, MN, WI
- NanoStress: 2021 IA Inwood, IA Larchwood, MI Entrican, WI Hancock. Aqua-Yield's nanoliquid fertilizer?
- Hydrogen, P3, Super Mn: 2018 WI Hancock
- Exp1 (2019 IL Monmouth), Syngenta Exp (2019 IL Monmouth), Exp2 (2023 IA Nashua)
- Syngenta codes A23751A (2021 IN, MI, WI), A24184A and A2458A (2024 WI Hancock)
- OR-079B, OR-329H, OR-009EPA (2024 WI Hancock, alone and with Contans or Endura)

**S5. Fluazinam: Omega 500F or Lektivar?** *Open · DI22.* The standardized files record "Lektivar/Omega" for every trial 2019–2024. Which product was used where? (Same active ingredient; we'd like the record to be exact.)

**S6. Code names that turned out to be registered products.** *Open · DI13.* F9654-1 (2017 WI Hancock) is Lucento's code name and USF0728 (2017 WI Hancock) is Delaro's. Can you confirm these were those products (or their pre-registration formulations)?

**S7. "Domark + Badge"** *Open · DI22.* (2020 IA Larchwood and Nashua): which Badge formulation (Badge X2 or another)?

**S8. 2021 Indiana (Porter County): white mold severity scale.** *Open · DI19.* Severities run 0 to 4, with no incidence or index recorded. What scale was used, and are incidence or the plant counts available?

**S9. 2022 Iowa (Marcus): 'Cobra not applied'.** *Open · DI19.* Twelve plots carry this note. Were they sprayed with the rest of their treatment (so they're effectively a different treatment), and should they be analysed as such?

**S10. 2020 Michigan (Entrican): application dates.** *Open · DI25.* The 2020 workbook's Trial Info gives the application dates as V3 2023-06-19, V5 2023-06-30, R1 2023-07-20 and R3 (early R4) 2023-08-05. Were these the 2020 dates with the year mistyped, or copied from a 2023 sheet?

## Alfalfa: foliar fungicide trials, 2011–2020 (Arlington and other WI sites)

**A1. What a trial is.** *Open · DI18.* The data comes as one file per site × year × cut (and variety). Were the cuts of a site-year one randomization (the same plots harvested repeatedly), and were varieties separate experiments or part of the same layout?

**A2. Rate units.** *Open · DI18, DI10.* Fontelis is recorded as 1.0, 1.5 and 16 (2013, 2015, 2016): pints and fl oz per acre? "Aproach+Fontelis" is "6+14" and "6+6". Serenade (2016) is 16, 32 and 48: fl oz or oz per acre? Is there a record of units per trial?

**A3. Product versions.** *Open · DI22.* Warrior (2012–2014, 2017) and Warrior II (2014, 2018) are both in the data, at 1.2–1.92: is each name right for its trial? (Warrior II is twice as concentrated, so the rate means something different.) Same for Serenade (2016) vs Serenade ASO (2017), and Kocide (2013: Kocide 3000 or 2000?).

**A4. Products we can't identify:** *Open · DI22.* BAS 70004F (2014), QRD001.109 (2016), "QST713 HICFU 150FS" (2017; a Bacillus subtilis QST 713 formulation?). And "Respect" (2011 Arlington and Monroe, insecticide at 4): Respect EC (zeta-cypermethrin)?

**A5. Treatments that look identical.** *Open · DI18.* Within one rep, these trials have two treatments with the same product and rate: 2014 Arlington (trial 14219: Aproach at 6 and at 12), 2016 Arlington (16213: Aproach at 6), 2017 Arlington (17218: Serenade ASO at 32; this trial also has 2 treatments in cut 2 and 4 in cut 3, and four untreated plots per rep). How did they differ (number of applications, timing, adjuvant)?

**A6. 2019–2020 Priaxor yields.** *Open · DI18.* In trials 19208 and 20260 a few Priaxor plots have yields of exactly 1.3, 1.0, 0.9 and 1.0 T/A (Hybriforce-3430 and DKA40-51RR, cuts 2–4), which the earlier analysis treated as missing. Are these real or placeholders?

## Costs

**K1. 2025 alfalfa fungicide cost survey.** *Open · DI11.* There are two different versions of this workbook in circulation. Which is current?

## Answered

None yet.

---

*Answers: reply with the question ID. We record them here and in `problems.md`, and fix the data and the product list (`curation/schema/`) to match.*
