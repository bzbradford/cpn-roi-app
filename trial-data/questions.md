# Questions about the fungicide trial data

We are rebuilding the Crop Protection Network's fungicide ROI calculator from the original trial data, and bringing that data into one consistent format so it can be reused (ROI models now, a trial database later). Going through the files turned up gaps and things we can't tell from the data alone. If you ran or coordinated any of these trials, or know where the files are, we'd be grateful for whatever you can answer, even partly.

Trial IDs are as they appear in the data: `<year>_<state>_<n>` (e.g. `21_IN_2`), with `-Xy` for the Xyway trials. Each question has an ID for replies, its status, and the problem it belongs to (DI#, described in `problems.md`).

**Keeping this file:** an answered question moves to *Answered* at the end, with the answer, who gave it (by role), the date and what we changed; a partly answered one stays here with the answer so far. Questions are never renumbered; new ones take the next ID in their section.

## Corn: uniform foliar fungicide trials, 2019–2022

**C1. Plot-level data for the 2019–2022 uniform and Xyway trials.** *Settled (2026-12-14) · DI1.* For about 90 of these trials we have only each trial's ANOVA summary (treatment and check means, MSE), not the plot data behind it. We'd like to start from plots for every trial. One trial (2019 IA O'Brien) came as a SAS program with its plot data typed in as `datalines`, so the others may exist in the same form. Do the plot data (spreadsheets or SAS files) still exist for these?

*2026-12-11: 2019 and 2020 found (the coordinator's uniform-trial workbooks) and curated; still needed for 2021 uniform, 2021 Xyway and 2022 Xyway. The 2019–20 workbooks raise C19–C24.*

*2026-12-12: searched the upload-tool workbooks (`user_input` sheets, 45 plus 3 dropped) against every means-only trial's yield means. One is a listed trial: `2021_MI_Foliar728` is 21_MI_1-Xy (Ingham, 6 reps, all five means exact; its Xyway LFR + Topguard EQ rate reads 15.2 + 5, the ANOVA workbook's 10.5 fb 5), so that trial was in the dataset twice (as in the legacy fit input); now curated once, from the plots (DI35). The others share a county and year with a listed trial but not its treatments or means (e.g. 21_IN_Xyway1 vs 21_IN_2-Xy, 22_LA_Xyway1 vs 22_LA_1-Xy): separate trials at the same site. The dropped 22_IN_Xyway2 (Porter, check and Xyway 2x0) does not match 22_IN_2-Xy's means either.*

- ~~2019: AL_1, AR_1, DE_1, IA_2–5, IL_2–5, IN_1–2, KY_1–2, LA_1, MI_1, MO_1, MS_1, ND_1, ON_1, SD_1, TN_1, VA_1~~ (found)
- ~~2020: AR_1, DE_1, IA_1–3, IL_1, IN_1–2, KY_1, LA_1, MI_1, MO_1, MS_1, ND_1, NE_1, OH_1, ON_1, SD_1, TN_1~~ (found)
- ~~2021 uniform: AL_1, AR_1, DE_1, IA_1, IN_1–2, KS_1, KY_1, LA_1, MI_1, MO_1–2, MS_1, ND_1, NE_1, ON_1–2, SD_1, TN_1~~ (found)
- ~~2021 Xyway: AR_1, IA_1, IN_1, IN_2, KS_1, KY_1, LA_1, MI_1 (`2021_MI_Foliar728`, DI35), MS_1, NE_1, SD_1, TN_1~~ (found)
- ~~2022 Xyway: AL_1, AR_1, IA_1, IA_2, IN_1, IN_2, KY_1, LA_1, MI_1, MS_1, NE_1, VA_1~~ (found)

*2026-12-14: settled: the maintainer found the coordinator's 2021 uniform, 2021 Xyway and 2022 Xyway workbooks, with the plots of every trial above; all curated. They raise C28–C30.*

**C2. Ontario trials: rate units.** *Open · DI22.* 19_ON_1 and 20_ON_1 record rates like 0.8 (Acapela) and "1.0 + .05" (Headline AMP + Caramba): litres per hectare? And was "Acapela(Approach)" in 20_ON_1 the Canadian Acapela at 10.9 (fl oz/A?)?

**C3. 19_ON_1 "HeadlineAMP1/2caramba".** *Open · DI22.* Headline AMP plus half a rate of Caramba, tank-mixed at VT–R1?

*2026-12-11: the 2019 plot workbook writes the rate column as 'Rate per acre (L/ha)' with values '0.6 L/ha' etc., so 2019 is L/ha (now recorded so); 2020 Ontario's rates (10.9, 13.6, 15 …) look like fl oz/A. Its Headline AMP + Caramba is '1.0 L/ha + .05 L/ha': with Caramba alone at 1.0 L/ha in the same trial, was the half rate 0.5 L/ha?*

**C4. 2022 Xyway trials, "XywayLFR2X2".** *Open · DI16.* Timings are recorded as IF, 2x2 and 2x0. Was Xyway LFR placed in-furrow in some trials and 2×2 or 2×0 beside the row in others? Which trials used which?

**C5. 19_IL_3: "Revysol" at 8 fl oz/A (VT).** *Open · DI22.* Mefentrifluconazole alone was never sold under that name in the US: was this an experimental formulation, and what was in it? Also "Domark" in the same trial: Domark 230 ME, 210 ME or another formulation?

**C6. Trivapro in 2019–2020.** *Open · DI22.* 19_TN_1 has "TrivaproTrivapro" (13.7 + 13.7, V10 + R1): two applications? 20_ON_1 has "TrivaproA&B" at "13.6,10.3": the old two-part co-pack (Trivapro A + B), at those two rates?

**C13. 2022 Virginia trials (22_VA_1 Nottoway, 22_VA_2 Suffolk): two experiments?** *Open · DI20.* Both sheets list the V12 treatments and the VT treatments as separate sets, each with its own untreated check and plots numbered 101–606. Were they two separately randomized experiments side by side? Suffolk also numbers the VT set 1–6 again; we've read it as 7–12 (the protocol's codes).

**C14. Plot numbers given to two plots.** *Open · DI20.* 22_AL_1 (Baldwin): Lucento at V12 (trt 6) and at VT (trt 12) both have plots 104, 212, 311 and 403. 22_MS_1 (Washington): plot 403 is both Delaro Complete V12 (trt 5) and Tilt R1 (trt 14). What are the right plot numbers? (The yields differ, so these are different plots.)

**C15. 22_VA_2 (Suffolk): "Phomopsis sp."** *Open · DI20.* The only disease rated (2–50%). Which corn disease was this? We've kept the values aside rather than file them under a foliar disease.

**C16. 2022 Ontario trials (22_ON_1, 22_ON_2): rates.** *Open · DI20.* The rate column repeats the FRAC groups (3+11, 3+7+11). We've assumed the protocol rates (Headline AMP 10, Veltyma 7, Trivapro 13.7, Delaro Complete 8, Lucento 5 fl oz/A). Right?

**C17. 22_MS_1 (Washington) and 22_KS_1 (Shawnee).** *Open · DI20.* Mississippi's Tilt treatment 7 has no timing: V12, like treatments 2–6? Kansas has 12 yields below the plot data, without plots (231.7, 244.8, … 105.1): what are they?

**C18. 2020 Tennessee and Ohio (20_TN_1, 20_OH_1).** *Open · DI24.* The ANOVA workbook has no county for either: Gibson County, TN, and Columbus, OH (which county)? The Tennessee hybrid is written DKC6208, DKC6209, … DKC6221 down the rows: was it DKC62-08 throughout?

*2026-12-11: the 2020 plot workbook has DKC6208 on every Tennessee plot, so the ANOVA workbook's sequence looks like an Excel fill; we now record DKC6208. Its Tennessee and Ohio sheets have no county either (the coordinator's tracker lists Ohio's as "???"), so the county questions stand.*

**C19. 2019 AL Baldwin (19_AL_1): a second planting.** *Open · DI26.* The Alabama sheet has two plantings: 2019-03-19 (check, Trivapro and Headline AMP at R1 and R3; the trial analysed) and 2019-05-01 (check, Trivapro, Delaro and Headline AMP at R1). Was the May planting a trial of its own? Four of its plots repeat another plot's number and yield (Headline AMP 107, 205 and 410 have the March check's values; its check 410 is the same plot again): what are the real values?

**C20. 2019 Illinois trials (19_IL_2–5).** *Open · DI29.* (a) The sheet's first row reads "Plant 5/24/19, Harvest 11/8/19, Hybrid PO306Q": which of the four trials does it describe, and what are the others' dates and hybrids? (b) Champaign has 28 entries per rep, with Trivapro 14 VT and Miravis Neo 14 VT three times each, Delaro 8 VT, Lucento 5 VT and Quilt Xcel 11 VT twice, and four untreated: how did the repeated entries differ (another protocol, adjuvant, sprayer)? (c) Warren has Trivapro 14 R1 and Delaro 8 R1 twice per rep: the same question, and which plots are which. (d) White has two untreated plots per rep; the analysis used the first: what was the second? (e) Warren's disease is written "Pmaydisear": tar spot (*Phyllachora maydis*) on the ear leaf?

**C21. 2019–20 entries we corrected: please confirm.** *Open · DI29, DI30.* 2019 IA Boone and Floyd: the sixth rep's rates are one unit above the protocol's (Trivapro 14.7, Veltyma 9, Quilt Xcel 11.5); we read the protocol rates. 2019 KY Caldwell: the first timing is VT in rep 1 and R1 in reps 2–4; we read R1 (and one Veltyma at 8 as 7). 2019 LA Franklin: Miravis Neo at 3.7; we read 13.7. 2019 MS Washington: plot 102 is labelled None; we read it as Lucento VT/R1 (rep 1). 2019 MO Boone: Delaro 8 R1 is listed twice (two sets of four plots) and Lucento not at all: was one set Lucento? 2020 AR Jefferson: Xyway LFR at 8.35 with a second timing; we read Xyway LFR fb Lucento (the protocol's trt 11). 2019 SD Brookings: "Headline" at 10 fl oz/A: Headline or Headline AMP (the protocol's)?

**C22. 2020 Missouri (20_MO_1 Boone, and Knox).** *Open · DI27.* The sheet has a Knox County trial the ANOVA workbook doesn't: was it left out on purpose? It has no untreated check; Aproach Prima VT/R1 is where Boone has the check: was it the check, mislabelled? In both trials the planting and harvest dates split by treatment (2020-06-04 and 10-19 for the first ten treatments, 06-17 and 11-09 for the rest): what were the dates?

**C23. Trials run as two experiments.** *Open · DI28.* The analysis pooled each of these as one trial of 4 reps; the plots say two experiments, each with its own check. 2019 TN Gibson: two sets of plots numbered from 101 (harvested 2019-09-13 and 09-16), one with Headline AMP and Trivapro at V10 and R1, the other with Aproach Prima, Topguard EQ, Stratego YLD, Quadris and Trivapro: two trials side by side? 2020 AR Jefferson: two blocks with the same plot numbers and treatments and different yields (the second with the Xyway plots untreated): two fields, two years' files, or a corrected resubmission? 2020 ON Ridgetown: two plantings (May 5 and 26), as we read it?

**C24. ANOVA workbook values the plots don't give.** *Open · DI30.* 19_IA_1 Veltyma 233.6 and 233.4 (plots and SAS program: 233.16 and 233.88); 19_ON_1 Headline 168.87, Delaro's value (plots: 158.8); 20_MO_1 Veltyma R3 and Xyway LFR fb Lucento both 117.21, about Trivapro R3's value (plots: Veltyma R3 94.05, Xyway LFR fb Lucento 134.12; are the plot sheet's Veltyma R3 and Trivapro R3 labels swapped?); 20_MS_1 check 230.73, which needs a yield of about 236.8 for plot 101, blank in the plot sheet: was there a yield for plot 101?

**C28. 2021 AR Jefferson uniform trial (21_AR_1): two blank plots.** *Open · DI39.* Plots 411 (Delaro Complete VT/R1, rep 4) and 412 (Headline AMP V15, rep 4) have no yield in the plot sheets; the note on 412 says "Yield was off in this plot due to flooding. Consider discarding". The ANOVA workbook's means for those two treatments (144.15 and 122.17) need yields of about 140.6 and 61.4 for them. What were the yields, and was plot 412 meant to be left out of the analysis?

**C29. 2019 Boone County, MO: an early planting.** *Open · DI40.* The 2019 workbook has a second Boone trial ('19-MO-Boone-EPL', planted April 25, the same hybrid and treatments as the June 5 planting, 19_MO_1), with yields of 111–141 bu/A against about 220. It is not in the 2019 analysis. Why was it left out (stand, weather, an experiment of its own)? Should it count as a fungicide trial?

**C30. Severity scales and disease names.** *Open · DI39.* These ratings look like scores rather than percent severity: 2021 AL Baldwin's northern corn leaf blight (1.0–1.8), 2021 MS Washington Xyway's Curvularia (1–3) and northern corn leaf blight (0–2), 2022 LA Franklin Xyway's ratings (whole numbers 0–5). What scale was used? And which rust is 'Rust' in 2021 IA Boone (both trials) and 2022 AL Baldwin Xyway: common or southern?

## Corn: contributed trials and the upload tool

**C7. 2024 GA uniform trial.** *Open · DI2.* There are two versions of the workbook. The one uploaded has 16 plots and 4 programs (check, Aproach Prima, Trivapro, Veltyma); the other has 48 plots and 8 programs (adding Absolute Maxx, Delaro, Delaro Complete and USF0115, each with Induce). Only half of the uploaded plots match the larger file. Which is correct, and what is USF0115?

**C8. Three trials marked dropped: 21_LA_Xyway3, 22_IN_Xyway1, 22_IN_Xyway2.** *Open · DI4.* Why were they excluded?

**C9. Ten workbooks were edited after they were received.** *Open · DI3.* We have both the original and the edited version of 19_WI_Foliar, 19_WI_Foliar Rodeo, 20_WI_Foliar, 20_WI_Foliar Rodeo, 21_WI_Foliar, 21_WI_Foliar Rodeo, 21_WI_Xyway1, 22_WI_Foliar, 22_WI_Xyway1 and 22_WI_Xyway2. Is there a record of what was changed and why? (We can diff them; the reasons are what we can't see.)

**C31. The 2019 'Rodeo' workbook.** *Open · DI56.* `19_WI_Foliar Rodeo` and `19_WI_Foliar` (Columbia County, 2019) hold the same 96 plots, with the same treatments, ratings and yields. In 2020 and 2021 the 'Rodeo' workbook is a trial of its own. Was there a separate 2019 Rodeo trial, and could we have its data? We use the plots once until then.

**C10. VJR90** *Open · DI22.* (2022_MI_Foliar014: alone at R1, after Topguard EQ, and after Xyway LFR 2×2). What is it?

**C11. 2025 "additive" trials: Impact SIX and Monty's Liquid Carbon.** *Open · DI22.* What is Impact SIX (maker, contents)? Which Monty's Liquid Carbon formulation was used, and at what rate?

**C12. Planting dates in the wrong year.** *Open · DI17.* These trials give a planting date in another year than the trial: 21_IN_Xyway1 (Porter Co., planted 2023-05-27?), 2022_MI_Foliar014 (Ingham, 2021-05-24?), 2022_MI_Foliar027 (Van Buren, 2021-05-11?), 2023_TN (Gibson, 2024-04-17?). What are the right dates? (2023_KS2 gave its year as 2003; we've read that as 2023.)

**C25. 2021 MI Ingham Xyway trial (21_MI_1-Xy, uploaded as 2021_MI_Foliar728): Xyway LFR rate.** *Open · DI35.* The plot workbook has Xyway LFR fb Topguard EQ at 15.2 + 5 fl oz/A; the ANOVA workbook has 10.5 fb 5, the Xyway protocol's rate for that program. Which was applied? *(2026-12-14: the coordinator's 2021 Xyway workbook also has 10.5 fb 5, with the same yields.)*

**C26. 2025 AL Escambia: a low untreated yield.** *Open · DI37, DI38.* The untreated check averages 38.6 bu/A and the treatments gain 64–100% over it, the largest gains in the corn data. The additive treatments, which control no disease (Impact SIX, Monty's Liquid Carbon), gain +71% too, where in the other ten 2025 trials with them they gain −4% to +2%; so the trial is left out of the fit for now. Is the check right (stand, lodging, a plot or entry error), and was disease the reason? Future protocols: please keep a non-fungicide entry (an additive or a water spray); it is a free negative control.

**C27. When were the southern trials rated?** *Open · DI37.* In the ROI fit the yield response per point of disease is about a quarter as large in southern trials (AL, AR, KY, LA, MS, NC, TN, TX, VA) as in northern ones. One explanation is that southern trials are rated later in the season, when severity is higher for the same yield effect. At what growth stage was foliar disease rated in your trials, and on which leaves?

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

**S11. Responses that look wrong.** *Open · DI31.* 2022 IA Marcus: treated plots yield 13% less than untreated on average with no white mold. 2022 WI Hancock: 26% more with almost no disease reduction, untreated at 36 bu/A. 2021 WI Hancock: 6.5% less despite a 27-point lower disease index. 2020 IA Larchwood: incidence equals the index on every plot. Anything known about these trials (lodging, hail, stand, harvest problems, how the index was computed)?

### White mold trials 2009–2016 (Illinois, Iowa, Michigan, Wisconsin)

From the compiled 2009–2016 white mold dataset and the earlier analysis of it (DI53). Trials are named as in the dataset: year, state and site or trial number.

**S12. 2015 Iowa, Manilla: the untreated check.** *Open · DI53.* The four untreated plots have exactly the yields and incidences of the untreated plots in the 2015 Iowa ADAMA trial, to every decimal, so they look copied. Treatments 2 and 3 have no data. Do Manilla's own check data exist?

**S13. Where and how were these trials run?** *Open · DI53.* The dataset names some trials only by number: 2014 Iowa "1", 2015 Iowa "ADAMA", Michigan 2014–2016 ("1", and "Trial1"/"Trial2" in 2016), Wisconsin 2013 "DS2-4" and "DS9_MANA", and the Wisconsin station trials 14208, 15208, 15209, 15226, 15231, 16224, 16227, 16229 and 16230. Where were they (farm or station, nearest town, county)? Was 2013 Michigan "Montcalm" the Montcalm Research Center? For every trial: planting date, variety, whether it was inoculated (the DeKalb checks say "Inoculated"), irrigated, and whether it was a uniform (multi-state) trial or the team's or a company's own.

**S14. Plot records.** *Open · DI53.*
- Plot numbers used for two treatments in one rep, with another number missing: 2013 Wisconsin DS2-4 rep 2, plot 219 for treatments 6 and 15 (217 missing); 15208 rep 3, plot 315 for treatments 10 and 17 (305 missing); 15226 rep 2, plot 206 for treatments 14 and 22 (216 missing). Which is which?
- 2013 Michigan Montcalm: plot 100 is the only plot in a fifth rep (treatment 21), with a yield of 49.5 bu/A and a disease index of 0.4 where treatment 21's other plots have 28–36 bu/A and 21–63. A plot from another trial?
- 2014 Iowa: plot 421 (rep 4) has a yield but no treatment number; plot 233 (treatment 9) has a yield of −0.27 bu/A.
- 2014 Illinois: rep 1, treatment 2 is plot 101 in the dataset and 102 in the earlier analysis, with 90% incidence in one and 40% in the other. Which is right?
- 2016 Michigan, both trials: reps 1 and 2 have only part of the plots (9 and 12 of 18; 15 and 15 of 20). Were the others lost?

**S15. How was white mold rated?** *Open · DI53.* The three white mold columns (incidence, severity 0–3, disease index) were not computed the same way in every trial. Could you confirm:
- Illinois 2009–2014: was severity the average class over all plants (healthy ones as 0)? The index in the dataset was then computed as incidence × severity / 3, which counts incidence twice; we use severity × 100 / 3.
- Illinois: the earlier analysis changed some incidences: 2009 plot 101 from 80 to 90%, 2010 twelve plots by 5 points and plot 407 from 5 to 95%, 2014 plot 102 from 90 to 40%. Were these corrections from the field sheets, and do the sheets still exist?
- Wisconsin 2014–2016: was incidence counted over all the plants in the plot, and severity rated on 30 plants? Are the 30 plants' class counts available? For 2014 (trial 14208) we have two versions that disagree on which plots had white mold: which is right?
- Michigan 2014: incidence is a fraction (0–1), and the index is lower than incidence × severity / 3 on almost every plot. How was it computed (averaged over subsamples?)?
- Iowa 2016 Manilla: severity is 1 on every plot without disease. A 1–4 scale (1 = healthy)?
- Iowa 2015 ADAMA: the column labelled DSI holds whole numbers (0–72), and incidence is that number / 2.574. Is it the number of diseased plants, out of how many?

**S16. 2013 Wisconsin DS9_MANA yields and 2016 Wisconsin 16227 treatment 7.** *Open · DI53.* The dataset's DS9_MANA yields rise steadily with the treatment number (8.7 to 123.9 bu/A, the same in every rep), which can't be right; the earlier analysis has yields of 47–76 bu/A, which we use. Are those the trial's? In 16227, the compiled list has treatment 7 as Cadet at 0.9 pt/A, the Wisconsin list as Ultra Blazer at 0.75 pt/A (we use the latter). Which was applied?

**S17. Trials in the analysis but not in the dataset.** *Open · DI53.* The earlier analysis includes 2015 Minnesota, 2015 New Jersey and 2016 Minnesota (110 plots), with treatment lists in the 2009–2016 treatment master list. Who ran them, where, and can they be added? The 2015 Iowa Nashua list notes that treatments 15 and 16 were "not performed in Armstrong and Sutherland": were there 2015 trials at Armstrong and Sutherland, and do their data exist?

**S18. Product names and codes, 2009–2016.** *Open · DI53, DI22.* What were: ADAMA BS1; Syngenta A19649 and A21461; "BAS 793..F"; SA-0040309, SA-0040314, SA-0450107 and SA-0450108 (Wisconsin 15226 and 16230, with Andiamo, Andiamo Duo, Mazinga and Echo 720); poacic acid (Wisconsin 15208)? Was "Leverage" (2015 Nashua) Leverage 360, "Cercobin" a thiophanate-methyl liquid, and "Regalia Maxx" Regalia?

## Soybean: uniform foliar fungicide trials, 2022–2026

Trial IDs here are `<year>_<state>_<town>`, with `_2`, `_3` … for further trials at the same site that year (`2023_MS_Stoneville_3` is the source's Stoneville_3).

**F1. The protocol and the cooperators' files.** *Open · DI41.* We have these trials only as one compiled sheet. Could we have each year's protocol (treatment list, timing, what to rate and when) and, where they exist, the cooperators' own workbooks? We are missing rating dates and growth stages at rating, application dates and methods, harvest moisture and plot sizes. *Answered in part (2026-12-16, DI54): the maintainer brought the cooperators' workbooks for 30 of the 36 2022–23 trials, the 2024 state sheets and the 2022–25 combined file with its treatment codes; what is still missing is F21.*

**F2. Reps in 2024 NE Harvard and 2025 ND Fargo.** *Open · DI42.* In both, the rep column disagrees with the plot numbers (e.g. Fargo plot 110 is marked rep 2), and only the plot numbers give every treatment one plot per rep. We took the reps from the plot numbers. Is that right, and are the yields and ratings on the right plots? 2024 LA Winnsboro has Miravis Top twice in rep 1 and not in rep 2: which plot is rep 2? (Now part of F16.)

**F3. Repeated treatments and checks.** *Open · DI42.* 2022 and 2023 IA Ames have Topsin twice in every rep; 2023–2025 WI Arlington two untreated checks per rep; 2025 LA Winnsboro three checks per rep beside seven treatments; 2025 NC Rocky Mount has no check in rep 3 but two Delaro Complete @ R3 there, and two Adastrio but no Delaro Complete in rep 4. Which of these are by design, and which are mislabelled plots (and what were they)? Also 2025 MO Columbia numbers both generic Quilt @ R3 and @ R5 as treatment 17: which number does the R5 treatment have?

**F4. 2025 IL Ewing has no untreated check, 2023 MS Stoneville (trial 2) no yields.** *Open · DI42.* Ewing's plots x01–x03 of every rep are absent from the sheet: were there check plots, and do their yields exist? Was Stoneville trial 2 in 2023 harvested?

**F5. Which products exactly?** *Open · DI43.*
- "Topguard" at 5 fl oz/A (all years): Topguard or Topguard EQ? 5 fl oz is within Topguard EQ's soybean rates.
- "Echo" at 36 in the Echo + Folicur + Topsin mix, and "Equus" at 36 (2024 NC): the 720 (fl oz) or the dry (oz) formulation?
- "Topsin" at 20: Topsin M (oz of product) or Topsin 4.5 FL (fl oz)?
- "Badge" at 1.5 pt/A (2025): Badge SC?
- "Oxidate" at 128 (2025): OxiDate 2.0 or 5.0, and is 128 fl oz/A of product?
- "Generic Quilt" at 12 fl oz/A (2025): which product? Arkansas notes that "there is a difference in Quilt and Quilt Xcel … we used QX" (2025 template, DI54), and the protocol's 12 fl oz/A suits either: did the other sites use a generic of Quilt or of Quilt Xcel?
- "Revylok" at 6.5 (2025 VA Suffolk), "Fortuna 75 WDG" at 1.33 oz (2025 OH South Charleston), "SYG-1001" at 13.7 (2025 PA): what are these, and in what units?
- "Xyway" at 15.2 fl oz/A at planting (2x0, 2025 PA Rock Springs): Xyway LFR?
- *Answered in part by the 2022–23 workbooks (DI54): 'Topguard' is Topguard EQ; the chlorothalonil at 36 is a 720 SC in fl oz/A (written Equus 720 or Chlorothalonil); 'Topsin' at 20 is Topsin 4.5 FL in fl oz/A. Applied 2026-12-18 to every year (one protocol): Topguard EQ, Echo 720 (and 2024 NC's Equus 720 SST), Topsin 4.5 FL, all in fl oz/A (DI43). Still asked: do these hold for 2024–2026 (the same products at the other sites; was 2024 NC's 'Equus' the 720)? And 2025's 'Oxidate' 128 is now recorded as 128 fl oz/100 gal of water, as 2026's (F10); still asked: OxiDate 2.0 or 5.0, and the spray volume.* *Applied 2026-12-18 (the maintainer: one protocol within a year): 2025's 'Badge' is Badge SC; 'Oxidate' is OxiDate 2.0 (the 2025 protocol's treatment list); the generic Quilt is 12 fl oz/A (the protocol's rate column). Still asked: the OxiDate spray volume. The generic Quilt answered by the maintainer (2026-12-18): Tigris Azoxyprop is a generic of Quilt Xcel, and the generics are grouped as one product.*

**F6. Disease ratings.** *Open · DI44.* Each disease has one value per plot, headed "Severity", without a date or growth stage. When were they rated, on which leaves or canopy layer, and on what scale? Some trials look like a rating scale rather than percent: 2024 AR Pulaski (frogeye 1–5), 2024 NC Lewiston-Woodville (frogeye 4–9), 2025 MS Stoneville trial 2 (frogeye and target spot as 11.1, 22.2, 33.3, 44.4: a 0–9 scale × 100/9?), 2023 MO Columbia (brown spot 25, 50, 75: % of canopy height?), 2024 MS Stoneville (frogeye 1 on every plot). Which diseases were present but not rated (e.g. aerial blight, pod and stem blight, anthracnose late in the season)? 14 trials have no rating at all ('NA' on every plot), among them WI Arlington in every year 2022–25: were they not rated, or rated with no disease found (2026's WI sheet has 0 for every disease)? *Scales inferred meanwhile (2026-12-16, DI51): Mississippi, North Carolina (but 2025 Lewiston-Woodville, in %), Louisiana and Arkansas on a 0–9 scale, read on Mississippi's table (0 → 0, 1 → 2.5, 2 → 10 … 9 → 80): is that the table Louisiana, Arkansas and North Carolina use? Withheld until their scale is known: MI Lansing 2025, 2026 (2022 and 2023 are % by their workbooks, DI54); KS Parsons and Scandia 2023 (F19); AR Kerr 2025 and 2026 (whole numbers to 10 and 12); MO Columbia 2023. Answered in part (2026-12-16, DI50): the teams scout for every disease at each rating and leave the ones not found blank, so blanks and trials without a rating are read as 0. Still open: the scales, the timing and leaves rated, and whether blanks in a rated disease's column are missing or 0 (2024 MI Lansing's brown spot on five rep-1 plots, 2025 TN Milan's on check plot 101, 2024 LA Winnsboro's check plot 209 with no rating at all).*

**F7. Site names.** *Open · DI45.* Some rows have location and county swapped (2023–25 NC, 2025 DE, 2025 PA): we read them as Rocky Mount (Edgecombe County), Georgetown (Sussex), Rock Springs (Centre) and Landisville (Lancaster). Right? Are 2022 SD Felt Farm and 2024 SD Brookings the same station? What variety was planted in 2022 SD Felt Farm and in 2023 LA Winnsboro trial 1 (the sheet runs Delta Grow 46x65, 46x66 … down the rows), and what row width in 2025 MS Stoneville trial 2 (40 in? the 2025 template runs 40, 44, 48 down the plots too)?

**F8. Yields that look odd.** *Open · DI46.* 2025 AL Tallassee: checks at 18–23 bu/A in every rep, treatments up to 79 (soybean rust 8% in the check): was rust that damaging there, or did something else hit the checks? 2024 MS Stoneville: 13–21 bu/A throughout: drought, or a harvest problem? Single plots: 2024 NE Harvard plot 310 (1.7 bu/A), 2025 KY Princeton plot 17108 (3.7), 2023 IN West Lafayette plot 110 (86.8): real, or entry errors? *2025 AL Tallassee answered by its cooperator's note in the 2025 template (DI46): the low checks are unexplained, plots were partly lost to the irrigation wheel, and taproot decline and southern blight did significant damage. Withheld (2026-12-18).*

**2026 trials** (the cooperators' sheets, received 2026-12-15; DI48). Most of the questions above apply to 2026 too: the ratings mostly have no date (F6), and the products F5 asks about recur.

**F9. 2026: treatments the sheets leave unclear.** *Open · DI48.* AL Tallassee: treatments 8 and 9 have no product, rate or timing: what were they? *(AL numbers its 2026 treatments by the 2025 protocol's codes, the protocol check finds (DI55): 8 and 9 would be Delaro Complete R3 fb R5 (AL used Miravis Top for Delaro Complete) and the generic Quilt at R5.)* NY Geneva: treatments 18 and 20 (Delaro Complete and the generic Quilt at R5) are recorded at R3 in reps 2–4; we read them as R5, as in rep 1 and the protocol: right? SD Beresford: Viatude's rate and timing are missing on most plots (we read 16 fl oz/A at R3). AR Kerr: treatment 41 is three programs (Miravis Top at R3, at R3 and R5, and four plots planned for R5 but sprayed at R3, per their note), and Maxentis is at 11 fl oz/A, not 13.2: right? Which treatment did Stratego YLD replace in the three MO trials (WI's note says Maxentis)? Did IL's Revytek take Viatude's place? MI used Quilt Xcel and MS 'Quilt' where the protocol has the generic Quilt: those brands, or generics? *(Answered for 'Quilt' by the maintainer, 2026-12-18: MS's 'Quilt' sits in the protocol's generic Quilt places (codes 17 and 20), as in 2025, so it is the generic; the old Quilt has not been sold since 2010.)* MO Rock Port sprayed the R5 programs at R4: right?

**F10. 2026: products.** *Open · DI43, DI48.* The protocol's 'Badge' at 1.5 pt is written 'Badge SC' in five trials: is it Badge SC, and was 2025's 'Badge' at 1.5 pt the same? What are Zorina (18.5 fl oz/A) and Maxentis (13.2 fl oz/A): registrant and active ingredients? The generic Quilt is written 'Tigris Azoxyprop', 'Trevo P' (AR) and 'Azoxyprop' (ND): which products exactly? OxiDate 2.0 is given as 128 fl oz per 100 gal of water: what spray volume per acre, and was 2025's '128' the same? *Meanwhile (2026-12-18, DI43): 2025's '128' is recorded as 128 fl oz/100 gal, as 2026's, with no rate per acre; without a spray volume there is no cost per acre.*

**F11. 2026 NY Geneva: white mold.** *Open · DI48.* When were the R5, R6 and R6.5 ratings taken, and how were incidence and the index computed? The R6.5 column is headed 'SEVERITY', the others 'SEVERITY INDEX': we read it as the index (its values are on that scale). Plot 405 has an index of 0.9 at R6.5 with an incidence of 0.3, which the index can't exceed: an entry error?

**F12. 2026 Nebraska.** *Open · DI48.* 'Row width' is 10 in both trials: the plot width in feet (NE-1's notes say so), with rows at 30 in as in 2025? Concord: the 9/3 and 9/11 frogeye and downy mildew ratings are the same on 41 and 47 of 48 plots: rated twice, or copied? Frogeye severity is 0 or 1 only: on what scale? Mead: no disease was rated, and lodging from gall midge was: should the trial count as a fungicide response at all?

**F13. 2026 site details.** *Open · DI48.* AR Kerr's county is written Pulaski (2025's trial at Kerr: Lonoke): which? OH South Charleston: the last four plots' harvest dates (10-21 … 10-24) and row widths (31 … 34) look like a fill-down: all harvested 10-20 at 30 in? NY Geneva's trial code runs SOY26-01 … SOY26-48 down the rows: what is the trial's code? Were the trials at AL PBU, IN SWPAC and OH WARS at the same stations as 2024–25's Tallassee, Vincennes and South Charleston trials?

**F14. 2026 yields that look odd.** *Open · DI48.* AL Tallassee: yields run 9–72 bu/A within treatments (Affiance plot 402 9.1, Badge SC plot 408 12.0): damage, or entry errors? NE Concord: checks 104 and 207 have the same yield (39.13), and the treatments average 41% above the check: anything known? OH South Charleston: treatments average 17% below the checks (69–81 bu/A): anything known? OH plot 413 is marked 'harvest error': is there a yield?

**Checking the compiled sheet against the cooperators' workbooks** (2026-12-16; DI54). We now have the cooperators' own workbooks for most 2022–23 trials and the 2024 state sheets, and corrected the compiled sheet from them where they were clear. These are the cases they don't settle.

**F15. 2023 MS Stoneville trial 1 ('15 SOUTH').** *Open · DI54.* The harvest sheet and the rating sheets give different treatments for 29 of the 40 plots (reps 2–4). Which layout is right? And 19 plots' yields were computed with moisture and test weight entered as 0 (about 12% high against the others): were moisture readings taken, and what were they? The trial is left out until then.

**F16. 2024 LA Winnsboro: which trial?** *Open · DI54.* The 2024 Louisiana sheet (Franklin Parish, plots 101–410, 10 treatments × 4 reps, sprayed at R4, planted 9 May, no disease, 29–44 bu/A) and the compiled sheet's trial (plots 109–1012, varieties AG56XF2 and AG58XF3, Miravis Top twice in rep 1 and not in rep 2, 1–5 ratings, 15–32 bu/A, about 20 km west of Winnsboro) are different trials. Which was the uniform trial, or were both? Is there a workbook for the second, and was its rating Cercospora leaf blight or target spot, on what scale? Both are left out until then. (Replaces F2's question on this trial.)

**F17. 2024 ND Oakes yields.** *Open · DI54.* The 2024 North Dakota sheet for Oakes (Dickey) has no yields, but the compiled sheet has a yield on all 44 plots. Where do they come from?

**F18. Rates that differ from the protocol.** *Open · DI54.* The compiled sheet has the protocol's rate where the cooperators' sheets record another. Were these the rates applied, or typing slips? 2024 PA Landisville and Rock Springs: Lucento 3 (protocol 5); 2024 OK Bixby: Topsin 13.7 and Miravis Top 8 (protocol 20 and 13.7: swapped?); 2024 MS (both trials): Echo 32 (36); 2024 MO Columbia: Aproach Prima 20 on two plots (6.8); 2025 TN and MS: Badge 2 pt (1.5); 2025 DE: Badge 28.8 fl oz; 2025 VA Suffolk: Lucento 5.5; 2025 AL Tallassee: Adastrio 13.7; 2022 SD Felt Farm: Miravis Neo 8 (13.7). *Found by the protocol check (DI55):* 2025's Badge at 28.8 fl oz (1.8 pt; the protocol 1.5 pt, 24 fl oz) in AR, AL, DE, IN (both), MO, ND (all four) and SD, where KY, LA and WI write 24; 2025 NC Rocky Mount's Quadris at 14 fl oz in Affiance's code (compiled 6, the 2024 protocol's Quadris rate); 2026 AR's Maxentis 11 (13.2). 2024 KY Princeton's Topsin 20, 21, 22, 23 down the reps is a fill-down, read as 20.

**F19. Which rating, and on what scale?** *Open · DI54, DI51.* Where a trial was rated more than once, the compiled sheet takes the last rating. Is that the protocol, or should it be the peak (2022 KY Princeton's 9/06 rating is higher than 9/13's on 14 plots, by up to 30 points)? On which canopy layer is frogeye rated (2022 MI Lansing's compiled value is the lower canopy, 2023's the upper)? Scales still unknown: 2023 KS Parsons and Scandia's frogeye (0–3, no unit given); 2023 LA Winnsboro's "FLS 0-9" (which table converts it to %?); 2023 MO Columbia's brown spot DS (25, 50 or 75, lower canopy); 2025 IA Ames' Cercospora leaf blight (0, 33.3, 66.7, 100, in the 2022–25 combined file but not the final sheet); 2024 MS Stoneville trial 2's 'CLB categorical (0-6)'. 2025 and 2026 MI Lansing (whole and half numbers to 10): % as in 2022–24? *2025 KY (2026-12-18, DI54): the compiled value was the third of three readings at the last rating; the clean data now has each rating's mean of the three. The 2025 template's LA, MS and KY sheets also record 'Phyto' (LA 0–9, KY %): phytotoxicity, or Phytophthora?*

**F20. Trial details the workbooks don't support.** *Open · DI54.* KY Princeton 2022 and 2023 are 'inoculated' in the compiled sheet, though neither workbook mentions inoculation: were they? 2024 AL Tallassee's sheet says Elmore County (compiled Macon). 2025 NC: rows 36 in (compiled) or 30 in (combined file)? *(Answered by the 2025 template: Lewiston-Woodville 36, Rocky Mount 30; corrected, DI54.)* 2023 AR Kerr: the application record says R1 on 7/27, the treatment list R3: which? Values in the compiled sheet with no source in the workbooks: 2022 MS seeding rate 143,748; 2022 WI variety XO2472E and 140,000 seeds; 2024 seeding rates for MS Stoneville trial 1 (170,000), OK (137,500), VA and SD (140,000), and SD's row width (30 in).

**F21. Trials and files still missing.** *Open · DI54.* We have no workbook for: the 2025 trials missing from the 2025 template (IA Ames, MI Lansing, OK Perkins, PA Landisville, PA Rock Springs, VA Suffolk; the template, received 2026-12-18, holds the other 24, as one sheet per state rather than the cooperators' own files); 2022 LA Winnsboro and IN Vincennes; 2023 LA Winnsboro trial 2, MS Stoneville trials 3 and 4, VA Suffolk (only its 2024-template sheet); the 2024 LA trial in the compiled sheet (F16). Also each year's protocol (2022, 2023, 2025; the 2024 treatment list is in its template). Two trials are in the combined file but not the final sheet: 2022 AL (40 plots, no ratings), dropped without a note, and 2023 PA Rock Springs (56 plots, 14 treatments), marked "not added". Why were they left out?

**F22. Products the treatment codes leave open.** *Open · DI55.* Where a cooperator's sheet gives the protocol's code, the code says which product was meant (a brand or generic of the code's product is read as the protocol's product: 2025 NC's Quilt Xcel and AR's 'Generic Quilt Xcel' at the generic Quilt's codes are now the generic). Open: 2025 OK Perkins and PA Landisville have Quilt Xcel at R3 and R5, but no sheet with codes: Quilt Xcel, or the protocol's generic? 2026 MI Lansing's Quilt Xcel likewise (no treatment numbers). 2025 KY Princeton and Bowling Green write OxiDate 5.0 at OxiDate 2.0's code 10 (the compiled sheet: 'Oxidate'): *recorded as 5.0, as the cooperators wrote (the maintainer, 2026-12-18); confirm, with the spray volume.* 2025 LA Winnsboro has untreated checks at the generic Quilt's codes 6 and 9 and Trivapro at OxiDate's 10: was the generic Quilt left out? 2025 IN Vincennes: codes 6 and 8 hold each other's programs (Delaro Complete R3 fb R5 at 6, the generic at 8): a swap of the labels, or of the plots? 2025 DE Georgetown's treatment numbers in the compiled sheet are its own 2025 codes, not the master list's: was its row of the compilation made differently?

## Alfalfa: foliar fungicide trials, 2011–2020 (Arlington and other WI sites)

**A1. What a trial is.** *Partly settled · DI18.* The data comes as one file per site × year × cut (and variety). Were the cuts of a site-year one randomization (the same plots harvested repeatedly), and were varieties separate experiments or part of the same layout?

*2026-12-16, from the station's workbooks (DI49): for 2016–2020 the plots are the same in every cut (their plot numbers run through the harvest sheets). Varieties are part of one layout: 16212 and 17220 split plots (variety × fungicide), 19208 and 20260 a 3 × 2 factorial in 3 reps, and the 2017–18 Priaxor strip studies one variety per rep. Open for 2011–2015, which have no plot records (A14).*

**A2. Rate units.** *Partly settled · DI18, DI10.* Fontelis is recorded as 1.0, 1.5 and 16 (2013, 2015, 2016): pints and fl oz per acre? "Aproach+Fontelis" is "6+14" and "6+6". Serenade (2016) is 16, 32 and 48: fl oz or oz per acre? Is there a record of units per trial?

*2026-12-16, from the protocols (DI49): Fontelis 1.5 is pt/a (15218's protocol, in the 16212 workbook), 16 is fl oz/a (16213); "6+14" and "6+6" are Aproach + Fontelis in fl oz/a (15218, 18224); Serenade ASO 16, 32 and 48 are fl oz/a (16213). Open: Fontelis 1.0 (2013 DuPont), and the 2011–2015 trials without a protocol.*

**A3. Product versions.** *Partly settled · DI22.* Warrior (2012–2014, 2017) and Warrior II (2014, 2018) are both in the data, at 1.2–1.92: is each name right for its trial? (Warrior II is twice as concentrated, so the rate means something different.) Same for Serenade (2016) vs Serenade ASO (2017), and Kocide (2013: Kocide 3000 or 2000?).

*2026-12-16, from the protocols (DI49): 2016's Serenade is Serenade ASO (16213); 2017's Warrior is Warrior II at 1.6 fl oz/a (17221). Open: Warrior in 2012–2014, Kocide.*

**A4. Products we can't identify:** *Open · DI22.* BAS 70004F (2014), QRD001.109 (2016), "QST713 HICFU 150FS" (2017; a Bacillus subtilis QST 713 formulation?). And "Respect" (2011 Arlington and Monroe, insecticide at 4): Respect EC (zeta-cypermethrin)?

**A5. Treatments that look identical.** *Partly settled · DI18.* Within one rep, these trials have two treatments with the same product and rate: 2014 Arlington (trial 14219: Aproach at 6 and at 12), 2016 Arlington (16213: Aproach at 6), 2017 Arlington (17218: Serenade ASO at 32; this trial also has 2 treatments in cut 2 and 4 in cut 3, and four untreated plots per rep). How did they differ (number of applications, timing, adjuvant)?

*2026-12-16, from the protocols (DI49): 16213's two Aproach 6 treatments are Aproach before every cut and Aproach, then Fontelis 16 before cut 2, then Aproach; 17218's two Serenade ASO 32 are one sprayed on the stubble after the 1st and 2nd harvests and one at 6–8 in. before the 3rd cut only, and its 'four untreated plots per rep' in cut 2 are the check and the three third-cut-only treatments. Open: 14219 (2014 Arlington), whose workbook is not in the share (A14).*

**A6. 2019–2020 Priaxor yields.** *Settled (2026-12-16) · DI18.* In trials 19208 and 20260 a few Priaxor plots have yields of exactly 1.3, 1.0, 0.9 and 1.0 T/A (Hybriforce-3430 and DKA40-51RR, cuts 2–4), which the earlier analysis treated as missing. Are these real or placeholders?

*Settled 2026-12-16 (DI49): real yields. The station's plot sheets record them (e.g. 2020 cut 2, plot 104: 0.882 T/A); our copies had rounded them to one decimal.*

**A7. 2016 Arlington, cut 3: a 4.50 T/A plot.** *Open · DI32.* The untreated plot in rep 2 (30-day cutting, DKA40-51RR) yields 4.50 T/A where the others yield 0.5–0.9. An entry error (0.45?), or a real value?

*2026-12-16 (DI49): the station's workbook (16212, plot 208) records a wet weight of 80 lb, where the neighbouring plots weigh 9–15 lb. So the value is the field record's; was it 8.0?*

**A8. 30- and 40-day cutting intervals.** *Open · DI33.* In 2015–2017 the two regimes had about the same days since the previous harvest; the 40-day plots were cut 8–11 days later. What did 30 and 40 days mean (days of regrowth, of disease development after the spray)? And the trials that don't say: which regime were they cut on?

**A9. Aproach + Fontelis.** *Settled (2026-12-16) · L29 (ROI audit).* 2015–2016 Arlington record `Aproach+Fontelis` at `6+14` before each cut, with one spray date. Were both products tank-mixed in one pass, or applied in sequence (Aproach, then Fontelis)? The earlier ROI app called it "Aproach fb Fontelis" at 6 + 16 fl oz/a.

*Settled 2026-12-16, from the protocols (DI49): one pass. 15218's protocol (carried in the 16212 workbook) gives Aproach 6 + Fontelis 14 fl oz/a with one application code, and 18224's Aproach 6 + Fontelis 6 fl oz/a the same way.*

**A10. Alfalfa trials without data: 2017 and 2018 Arlington Priaxor, 2017 Arlington MBI106-12, 2019 cut 2.** *Settled (2026-12-16) · DI36.* The analyst's trial list names 17_Arl_Priaxor and 18_Arl_Priaxor (cuts 1–4, Priaxor on 55V50, HF3400 and their blend), 17219_ArlKoch (MBI106-12, cuts 1–4) and cut 2 of 19208_Arl, but we have no data for any of them. Do the workbooks exist? Was 19208's cut 2 harvested? And was there no trial in 2021, as the list says?

*Settled 2026-12-16 (DI49): all in the 2026-12-15 share. 17219 had three cuts; 19208's cut 2 was harvested but not sprayed ('Crop 2 Spray: Not Sprayed'). Nothing for 2021.*

**A11. 2017 and 2018 Arlington Priaxor studies: when Priaxor went on, and which yields.** *Open · DI49.* The 2018 study's map says "Treat with Priaxor 4 fl oz/acre plus 0.25% v/v NIS after 1st, 2nd, and 3rd cut", so the first cut was not sprayed; the upload sheets list Priaxor before all four cuts. We follow the map. Was the first cut unsprayed in 2017 too (no workbook for 2017)? And the map's first-cut yields (2.02–2.24 T/A per strip) differ from the sheets' (1.63–1.90) and not by a constant factor: which are the dry matter yields, and what is the other?

**A12. A rating sheet dated 5-25-18 in the long-term trial's workbooks.** *Open · DI49.* The 18252 workbook (the long-term strip trial's seeding year, May 2018) and 19208's carry a 'Disease Rating 5-25-18' sheet for six plots, 101–102, 201–202 and 301–302: the 2018 Priaxor study's layout, not 18252's 18 plots. Its values (lower and upper canopy, defoliation, six stops per plot) differ from the Priaxor study's own ratings that day. Which plots and which study is it?

**A13. 2020 Arlington (20260), cut 4: sprayed?** *Open · DI49.* The workbook's spray record has dates for crops 1–3 and none for crop 4; the upload sheets list Priaxor before cut 4. We curate it as sprayed. (In 2019 the record says "Not Sprayed" for crop 2, and we follow it.)

**A14. Workbooks still missing.** *Open · DI49.* The share has the station's own workbooks for 2016–2020 and a compiled sheet for 2011–2014 (no plot numbers). Do the workbooks exist for 14219 (2014 Arlington: its protocol would settle A5's Aproach 6 and 12), 15216 and 15218 (2015 Arlington), the 2017 Priaxor study, and the 2011–2014 trials' plots?

## Costs

**K1. 2025 alfalfa fungicide cost survey.** *Open · DI11.* There are two different versions of this workbook in circulation. Which is current?

## Answered

None yet.

---

*Answers: reply with the question ID. We record them here and in `problems.md`, and fix the data and the product list (`curation/schema/`) to match.*
