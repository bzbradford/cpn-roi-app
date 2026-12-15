# Statistical review B: end-to-end validity (2026-12-12)

An independent review of branch `d16-stats` (params corn `2026-12-12-a4d4af9`, soybean `2026-12-12-744eb78`, alfalfa `2026-12-12-6f9b1b6`). Reviewer role: a quantitative plant pathologist and agricultural economist. This review set the modelling aside. It re-analysed the trial table with deliberately simple methods, checked the tool's answers against the trials it was fitted to and against the literature, and asked what the numbers mean to a grower. No repo file was changed apart from this report. The scripts are in the reviewer's scratchpad (`simple.py`, `progcal.py`, `pcal.py`, `alf.py`, `inoc.py`, `spot.py`); every number below can be reproduced from `pipeline/build/<crop>/fit_rows.csv` (or `trials.csv`) and `cpn_roi.service.calculate`.

## Status (2026-12-14)

Added after the fact; the review's text below is unchanged. **Closed:** acted on with review A under D21 (`PLAN.md` Q12 at the time; both now in `docs/decisions.md`), then D22, D25 and D28. What became of each finding:

- **C1** (soybean programs not supported by their own data): fixed, a program is published only with 5 or more trials at DIX 20 or more (D21).
- **C2** (the chance overstated): the field SD by severity (D21) and the design's random effects (D22). Corn still overstates the chance in the two lowest classes (validation C4); a skewed form is frozen for the 2026 test (D25).
- **C3** (the pressure input): the classes stay, explored with the what-if view; the Crop Risk Tool mapping is the integration point (D21).
- **I1** (one curve for North and South): not adopted (Q7); the site random slope (D30) likely absorbs it.
- **I2** (a benefit without disease): as review A, I2 (D21, Q14, D28).
- **I3** (inoculated trials): tested as a covariate; it did not cross-validate beyond 2 SE, so it is reported as a sensitivity (L30).
- **I4** (a negative-control screen): adopted (D21; DI38).
- **I5** (rules set after results): as review A, I3 (D21, D25).
- **I6** (defaults and the yield input's meaning): soybean's default yield is 55 bu/acre and the yield is described as the yield without a fungicide (Q8 (b), (f)).
- **I7** (θ's uncertainty): fixed (D21).
- **I8** (the thin flag): a per-class thin threshold of 5 trials (D21).

The methods now in force: `docs/methods.md`.

## Executive summary (for the maintainer)

**Would I stand behind these numbers today? For alfalfa, yes, with one caveat. For corn, partly: the average size of the yield benefit is about right, but the chance to break even and some of the rankings are not ready. For soybean, no.**

- **Corn: the average yield benefit is credible.** A plain average of the trials, class by class, agrees with the model within about a point (table A1). It also agrees with the published multi-state meta-analyses: a few bushels per acre on average, more with more disease, and often not enough to pay below about 5% severity.
- **Corn: the "chance to break even" is too optimistic.** It is wrong even on the trials the model was fitted to. Where the tool says 65–80%, only 48% of the trial results actually paid (table A4). At low pressure it is about 10 points too high. The model assumes trial-to-trial variation is the same at every disease level, but it is much larger at high disease and smaller at low disease. Benefits are also skewed: a few large responses pull the average above the typical trial.
- **Corn: one curve serves the North and the South, and it fits neither at high pressure.** In southern trials with ≥ 20% severity the benefit averaged 2.4% (median 1.7%). In northern ones it averaged 8.2%. The tool says 5.5% for both.
- **Soybean: the program rankings contradict the programs' own trials.**
  - The tool's second-best program in heavy white mold is Cobra @ R1: an 86% chance to pay and +$54/acre. In its own heavy-mold trials the yield benefit averaged −0.05%.
  - The top program, Endura @ R2, rests on 5 trials, only 2 of them with heavy disease.
  - All of soybean's white mold signal comes from 10 trials at 3 locations.
  - The slope is about twice the one in the project's own published paper. It is very sensitive to the weighting rule chosen this week.
- **Alfalfa: "no program pays at the defaults" is robust.** A fungicide would have to raise yield 13–18% to pay at 1 t/A × $150/t; the trials show 2–6%. The caveat: the data are all from Wisconsin, mostly one research station. The default price is also below current USDA hay prices.
- **For every crop, the main input is something a grower cannot know when deciding to spray.** The tool asks for the disease pressure class. That is the untreated end-of-season severity, and it is rated at an unstandardised time on a leaf that is mostly not recorded. The headline answer also depends strongly on where inside a class the calculation is made: corn "moderate" gives 3, 9 or 11 programs that pay at 5%, at the class median and at the class mean. Moderate is the default class, a choice made by the maintainer.
- **How the rules were set.** Several rules were added or loosened after the results were seen, and three publishing gates were overridden. My simple re-analysis supports the corn moderate-class answer those changes produced, so I see no tuning toward a false answer in corn. Still, the process is not one a reader can trust without an out-of-sample check.

**What must change before release (minimum):**
1. **Soybean:** don't publish program-level ROI as it stands. Pool to a "bloom-timed fungicide" response, or publish only programs with enough heavy-mold trials. Drop or flag Cobra @ R1. Put θ's uncertainty into the intervals. Take the class result at the class median (DIX ≈ 32), not at the cap of 40.
2. **The chance to break even:** let the field-to-field SD depend on severity, and check that the number matches reality (out-of-sample, trials left out by year or by trial) before it is shown. Until then, show it in coarse words ("unlikely / about even / likely"), not to two decimals.
3. **Corn's North–South difference:** show it or condition on it. Don't serve one curve that is wrong for both.
4. **The pressure input:** describe each class by what a grower can see or forecast when spraying, and add an "I don't know" choice that averages over the classes. Reconsider "moderate" as the default.
5. **Data and defaults:** remove the 2025 AL Escambia trial (its untreated check fails a negative-control test). Run a sensitivity fit without the inoculated trials. Relabel the yield input. Update the default prices.

## Findings ranked by severity

### Critical

#### C1. Soybean program results are not supported by the programs' own yield data

**Evidence.**
- **The ranking comes from disease control, not yield.** Programs differ only through θ (disease control) times a near-common slope (the program slope SD is near 0 in REML and about 0.10 in the posterior).
- **The yield data disagree.** Per program, observed minus predicted in each program's own trials, high class, from `progcal.py`:

  | Program | Trials (high) | θ (SE) | Observed (high) | Predicted (high) | z (high) | API at DIX 40 |
  | --- | --- | --- | --- | --- | --- | --- |
  | Cobra @ R1 | 11 (4) | 0.67 (0.12) | −0.05% | 10.2% | −3.1 | +$54.00, P 0.86, rank 2 |
  | Miravis Neo @ R3 | 9 (5) | 0.92 (0.08) | 8.3% | 3.6% | +4.7 | −$25.12, P 0.31 |
  | Cobra @ V4/V5 | 13 (7) | 0.84 (0.06) | 20.0% | 8.7% | +1.6 | +$24.67 |
  | Endura @ R1 fb R3 | 17 (9) | 0.60 (0.11) | 29.2% | 18.6% | +1.7 | −$15.69 |
  | Endura @ R2 | 5 (2) | 0.45 (0.04 from 4 rows) | 40.0% (2 trials) | 35.5% | — | +$71.52, P 0.92, rank 1 |

- **The publish gates already caught Cobra @ R1.** The realism gate flagged it (11.1% predicted at DIX 33 against at most 6.0% observed), and it was published by `--allow-unrealistic`.
- **Agronomy points the same way.** Lactofen (Cobra) is a PPO herbicide. Its white mold effect works through crop injury and induced resistance, and R1 applications can cost yield in their own right. A "yield follows disease control" model is the wrong model for it.
- **Thin data.**
  - White mold signal: of 25 trials, 12 have essentially no white mold (DIX < 5) and 3 are low. The 10 trials with DIX ≥ 20 come from 3 sites: Hancock WI (4), Entrican MI (5) and Oakes ND (1).
  - Weight of a few trials: the two Entrican trials above DIX 77 have 30 bu/A checks. They lift the class mean to DIX 40.1 (median 31.6) and the slope.
- **The slope is fragile and steep.**
  - Against the project's own work: the published PhytoFrontiers fit is β = 0.559, the legacy value 0.55 (`docs/source-data.md`). The refit gives 1.16–1.31, about twice that.
  - Against its own weighting: it moved 0.94 → 1.22 across weighting choices in this week's work (README, *Weights*).
  - Against the literature: the published network analysis behind the CPN white mold work found no yield loss until DIX 20–25 and about 10 bu/A (≈ 17%) at DIX 68 [Willbur et al. 2019]. The tool's slope implies about 1.2% yield per DIX point controlled. At DIX 40 Endura @ R2's predicted benefit (25.6%, 10.2 bu at 40 bu/A) exceeds the *total* loss that analysis attributes to DIX 68, from a product that removes only 55% of the disease.
- **θ's uncertainty is not in any interval** (C2, I7). Endura @ R2's θ SE of 0.04 comes from a trial-clustered SE over 4 rows, which is not credible.

**Consequence.** The soybean ranking is close to arbitrary among the bloom-timed programs, and confidently wrong for Cobra @ R1. "6 of 12 programs pay in moderate-or-high pressure" rests on 3 locations.

**Recommendation.**
1. Publish soybean as one pooled response for "a bloom-timed (R1–R3) fungicide program", with programs listed by cost only. Alternatively, publish per-program results only where a program has at least 5 trials with DIX ≥ 20, and then let its own yield data enter (program random slopes not shrunk to zero, or program-specific intercepts), not θ alone.
2. Leave out Cobra programs, or model them separately.
3. Take the class value at the class median (DIX ≈ 32).
4. Propagate θ's uncertainty (I7).
5. Give the slope's sensitivity to the two Entrican trials in the About page.

#### C2. The chance to break even is overstated, even in-sample

**Evidence.**
- **The test.** For every fitted row, I computed the API's chance to break even at the row's own untreated severity, with the defaults and default costs, and widened it by the row's own plot sampling variance so that it predicts the observed trial result. I then compared it with the share of rows that actually paid (`pcal.py`; table A4). Bootstrapping over trials gives the intervals.
- **Corn, where the tool is confident.** Rows predicted 0.65–0.80 (API 0.77) paid 48% of the time: Δ −0.21, 95% CI −0.37 to −0.06, 41 trials.
- **Corn, low and none classes.** Overstated by 0.10 (CI −0.17 to −0.02, 88 trials).
- **Corn, high class.** Overstated by 0.12 (CI −0.22 to 0.00).
- **Soybean, without white mold.** Predicted 0.18, observed 0.05.
- **The cause is visible in the standardised residuals.** Their SD is 0.69 / 0.84 / 0.92 / 1.33 across corn's classes, and 0.44 / 0.79 / 1.36 for soybean's. One field SD is too wide at low pressure and too narrow at high pressure. Benefits are also right-skewed in the classes where programs pay: corn high class mean 5.7%, median 4.1%. A normal centred on the mean overstates the chance of clearing a threshold that sits between the median and the mean.
- **The published checks cannot see this.** The Bayesian check compared the closed form with the same model's posterior predictive. That measures arithmetic fidelity, not calibration against the data.

**Consequence.**
- **Corn.** At high pressure the tool says 0.59–0.83 (Veltyma 0.83). The trial record suggests something nearer 0.5–0.65. At trace pressure it says 0.27–0.47, against a realised 0.32 that already includes plot noise.
- **Literature.** Paul et al. (2011) reported a probability of not recovering costs of 0.55–0.98 at < 5% severity, i.e. a chance to pay of 0.02–0.45 [Paul et al. 2011]. The tool sits at or above the top of that range (0.31–0.51 in the low class), with higher prices today.

**Recommendation.**
1. Model the heterogeneity as a function of severity (log field SD linear in log(1 + S), as already done for soybean's plot CV) and consider a skewed or t predictive (Q8e).
2. Add a reliability check of the chance to break even, by leave-year-out or leave-trial-out, as a publishing gate.
3. Until it passes, show the chance in coarse bands and say plainly what it assumes: that the user knows the end-of-season severity (C3).

#### C3. The pressure-class input is not knowable at decision time, its scale is not the one described, and the answer depends on where in a class it is evaluated

**Evidence.**
- **Not knowable.** The class is the untreated end-of-season severity. The grower decides at VT–R1 (corn) or R1–R3 (soybean), when severity is near zero.
- **Not the scale described.**
  - The corn input says "ear-leaf severity at the end of the season". In the export, 173 of 176 trials' last ratings have `measure = whole_plot`, which the data template defines as "a single estimate, or a severity whose leaf was not recorded".
  - The growth stage is missing on every last rating.
  - Ratings mix "total foliar" with single diseases (tar spot, gray leaf spot, southern rust, NCLB, …) and means-only "all diseases" values.
- **The answer moves within a class.** Programs expected to pay at default yield, price and cost:

  | Severity | Programs that pay |
  | --- | --- |
  | 5% | 3 |
  | 9.5% (moderate median) | 9 |
  | 10.7% (moderate mean, used) | 11 |
  | 15–20% | 13 |
  | 37.4% (high median) | 17 |
  | 41.5% (high mean, used) | 18 |

- **The default frames the headline.** "Moderate" was made the default for every crop by the maintainer's choice (commit 2fe54fe). Corn's headline is then "11 of 19 pay" rather than 1 of 19 at low. Moderate-or-high disease is common in these trials (128 of 215, 60%), which were often sited, irrigated (44%) or inoculated (13%) for disease. It is not that common in commercial fields.

**Consequence.** The tool's precise-looking answer is conditional on information the grower does not have. The headline answer is sensitive to a framing choice.

**Recommendation.**
1. Relabel the classes by what can be observed or forecast at application: disease present on the leaves below the ear at VT, hybrid susceptibility rating, previous crop, irrigation, and forecasts such as Tarspotter and Sporecaster.
2. State that results assume the class.
3. Add an "unsure" option that averages benefit and chance over a class distribution (the user's, or a stated default).
4. Make the default "unsure" or "low", not "moderate".
5. Evaluate a class by integrating over its observed severities, not at its mean. Show the within-class range.
6. Re-word the severity input to match the data, or confirm with the trial teams that "whole plot" is the ear leaf at R5–R6.

### Important

#### I1. Corn: one curve for North and South, wrong for both at high pressure

**Evidence.** Mean benefit per trial at high severity (≥ 20%), from `inoc.py`:

| Region | Trials | Observed mean | Observed median | Predicted |
| --- | --- | --- | --- | --- |
| South (AL, AR, KY, LA, MS, NC, TN, TX, VA) | 26 | 2.4% | 1.7% | 5.5% |
| North | 33 | 8.2% | 8.8% | 5.5% |

The same split appears in the region × slope moderator (ΔAIC −28, Q7). The non-fungicide products in the 2025 southern trials (I4) show about zero benefit at 29–45% severity, so the southern severities are real disease that came too late to cost yield.

**Consequence.** At high pressure the tool over-predicts by about 3 points (≈ $28/acre at 180 bu × $5) for southern growers and under-predicts by a similar amount for northern ones. "Veltyma +$36, chance 0.83" is wrong in both regions.

**Recommendation.** Before release, either condition on region (an input a grower can supply) or tell users outside the North that the high-pressure numbers are not supported. Ask the southern trial teams about rating timing (C27).

#### I2. Corn predicts a benefit with no disease, and the parameter notes misdescribe it

**Evidence.**
- **The coefficients.** The fixed intercept is 0.0140 and the severity-level term b_s = 0.0099.
- **Benefit at S = 0.** Every program predicts 0.7–2.2% (SE about 0.9). Across 19 programs that is 2–4 bu/A, worth $10–20/acre at the defaults.
- **The trials.** Non-inoculated trials under 1% severity gained 0.4% on average (median 0.65%; 23 trials; model 1.6%). The non-fungicide products in 2025 trials (I4) gained −0.5% (median).
- **The notes.** `params/corn.json` says "the trials gain 2–3% once disease is present, whatever the program's control". The disease-level term contributes about 1%; most of the 2–3% is already there with no disease.
- **The rule.** The "0 at 0" realism rule was loosened to a Bonferroni family-wise level after corn's per-program z of 2.2–2.6 was seen (Q10).

**Consequence.** Chances to pay at trace disease of 0.27–0.47 overstate the case for spraying healthy corn.

**Recommendation.**
1. Correct the notes.
2. Report the zero-disease benefit openly on the About page.
3. Consider an informative prior on the intercept centred at 0. The literature and the negative controls justify one.
4. Check calibration of the none class without the inoculated trials.

#### I3. Inoculated trials are pooled with natural infection

**Evidence.**
- **How many.** 31 corn trials are inoculated, 13 of them in the low class and 11 in the high class.
- **High class.** Inoculated trials gained 9.8% (median 10.5%), non-inoculated 4.9% (median 3.2%). The model predicts 5.35% for the non-inoculated trials: more than their mean and well above their median.
- **Irrigation.** 104 of 238 trials are irrigated.

**Consequence.** A grower's naturally infected field at high pressure is over-predicted, by about the median-to-mean gap.

**Recommendation.** Add inoculation as a sensitivity fit or moderator, report the high class without inoculated trials, and say which kinds of trials the curve comes from.

#### I4. A negative-control screen would catch at least one corrupt trial

**Evidence.**
- **Impact SIX and Monty's Liquid Carbon** ("other" products, no fungicide) appear in 12 trials in 2025. In 11 of them their benefit is −13% to +4% (median −0.5%), including trials at 29–45% severity.
- **2025 AL Escambia is the exception.** These same products show +45% to +100% there. The check averages 38.6 bu/A over 12 plots, and every treatment yields 47–77 bu/A (MSE 329; CV about 30%).
- **What enters the fit.** Escambia's Trivapro row (+83% at 8.8% severity) enters the fit. It is the largest single driver of the "moderate class 2 points above the model" gap (README).
- **Weight.** The unit-scale weights give it little weight in the model, but it still drives the simple moderate-class mean (5.2% mean against a 3.4% median).

**Recommendation.**
1. Make a rule: wherever a trial includes non-fungicide treatments, a benefit beyond, say, 3 sampling SE flags the check, and the trial is dropped pending the trial team (C26).
2. Remove Escambia now.
3. Ask the trial teams to keep non-fungicide entries in future protocols; they are free negative controls.

#### I5. Rules set after seeing results, and gates overridden

**Evidence.**
- **Selection rules added after results** (from PLAN D17–D20 and the README):
  - the AIC tie-break (after corn's origin form);
  - the calibration gate and the weighting change (after the maintainer's sanity check found "no program pays below 20%");
  - the realism thresholds (kink limit 2×; Bonferroni "0 at 0") and the constants' grids.
- **The defaults.** The default class became "moderate".
- **The overrides.** Three publish gates were overridden: soybean `--allow-unrealistic` and `--allow-disagreement`, alfalfa `--allow-miscalibration`.
- **Direction.** For corn, every change moved the answer toward more programs paying.
- **Is it tuning?**
  - In mitigation, the weighting change fixes a known bias of delta-method weights computed at each estimate's own means in ratio meta-analyses. My simple re-analysis (A1) agrees with the corn moderate-class answer the changes produced: robust benefit 3.4–3.5% against the model's 3.1%. I see no evidence of tuning toward a false answer in corn.
  - The calibration gate is in-sample and has 4 degrees of freedom. A flexible enough form always passes it, so it is not validation.

**Recommendation.**
1. Freeze the rules now and write them down as a pre-specified protocol.
2. Validate out of sample:
   - fit 2019–2024 and predict the 2025 trials, as benefit and as chance to pay;
   - better, treat the 2026 season's trials, once in, as a prospective test, with pass criteria stated in advance.
3. Report every override on the About page.

#### I6. Defaults and the yield input's meaning decide headline answers

**Evidence.**
- **The yield input versus the benefit (Q8f).** The yield input says "absent any disease pressure", but the benefit is a proportion of the *untreated* yield. Taking the input as disease-free overstates the gain by 1/(1 − loss). That is about 5% at corn's high class, where the treated plot is at least 5% above the untreated one. For soybean at DIX 40 it is about 15%.
- **Soybean's default yield.** At 40 bu/A it is below the trials (check yields 29–77, median about 60) and below the observed range of two programs. White mold fields are typically high-yield environments.
- **Prices.**
  - Corn: $5/bu, against the November 2026 WASDE season-average of $4.60. At $4.60 the moderate class has 7 programs that pay instead of 11.
  - Soybean: $12, in line with the WASDE $12.10.
  - Alfalfa: $150/t, against USDA's 2026 all-alfalfa average of $159–203/t (premium and supreme about $243/t).
- **Costs.** Corn product costs are legacy values of unknown source (L11).

**Recommendation.**
1. Relabel yield as "expected yield without a fungicide".
2. Set soybean's default to the trials' median, or about 60.
3. Date-stamp prices and costs, and update them yearly from WASDE and a cost survey.
4. Show the answer's sensitivity to price, for example "pays at prices above $X".

#### I7. θ's uncertainty is not propagated

**Evidence.**
- **The API treats θ as known.** `roi.py` uses `program.theta` as a constant, and the covariance covers β only.
- **Soybean.** For Cobra @ R1 at DIX 40, θ's SE (0.12) alone adds about 5.6 points of SE against a reported 2.9 (b1 × 0.4 × 0.12). Endura @ R2's θ SE (0.04 from 4 clustered rows) is itself understated.
- **Corn.** The effect is small (Veltyma at 41.5%: about 0.3 against 0.6 points).

**Recommendation.** Carry θ into the covariance by the delta method: θ's sampling variance enters through ∂x/∂θ. Floor clustered SEs computed from fewer than about 8 clusters, or take θ from the Bayesian model.

#### I8. The "thin" flag counts the wrong trials

**Evidence.** The flag fires below 10 trials over all severities. Endura @ R2 (5 trials, 2 with DIX ≥ 20) is flagged thin but still shown as the top program with a 0.92 chance. Corn's Quilt Xcel ranks second at high pressure (P 0.80) on 8 high-class trials, from 2019–20 only, where it gained 1.1% (median −0.9%; table A2).

**Recommendation.** Flag per program and per class: the number of the program's trials in the class being evaluated. Below about 5, suppress the chance and show only the direction.

### Minor

- **M1. Alfalfa is from one state.** 24 trials, all in Wisconsin, 17 at Arlington, 2011–2020. Calibration fails (Q9), and whether the price is per dry or as-fed ton is open (L13). The conclusion is robust at the defaults (table A3), but the About page should say "Wisconsin research-station trials". At 2 t × $300 Priaxor's median response (4.8%) would clear its 4.6% break-even in 55% of environments, so the answer depends on yield and price.
- **M2. Plots versus fields.** Research plots are sprayed without wheel traffic. Commercial ground applications at VT–R1 (corn) or R3 (soybean) can cost about 1–3% in wheel tracks unless the boom is wide. Mention this, or let the application cost stand for it.
- **M3. Pooled timings.** Corn's V10–R3 timings are pooled (VT–R1 best by 0.5–1.5 points, ΔAIC −6). A grower spraying at R2–R3 should expect less. Say so.
- **M4. Doc inconsistencies.**
  - The README's soybean field SD reads 0.056 or 0.059 in places; 0.100 is published.
  - The README's publish table gives corn's default class as "low"; it is now moderate.
  - The params notes (I2) are wrong.
  - Fix these before anyone cites them.
- **M5. Severity measures are pooled across diseases.** 20% tar spot, 20% gray leaf spot and 20% late southern rust are not the same threat. The disease moderator was not adopted, but per-disease calibration should be reported, given I1.
- **M6. Means-only trials.** 42 corn trials enter from the coordinator's LS-means. That is sound, but their df are imputed. A sensitivity fit without them exists. Keep it in the report.

## Simple re-analysis tables

Method: one value per trial (the mean proportional benefit, treated / untreated − 1, over the trial's published programs), grouped by the trial's untreated severity class. Bootstrap CIs resample trials. Economics are at the defaults: corn 180 bu × $5 = $900/acre, soybean 40 × $12 = $480, alfalfa 1 t × $150; $10 per application plus each program's default cost.

### A1. Benefit by pressure class: trials against the model

Corn (215 trials). The model column is the mean over the 19 programs, from the API at the class's representative severity.

| Class | Trials | Mean severity | Mean (95% CI) | Median (95% CI) | 20% trimmed | Huber | bu/A observed | Trials > 0 | Model (API) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| None or trace < 1% | 25 | 0.4 | 0.73% (−0.95, 2.33) | 0.73% (−0.15, 2.48) | 0.92% | 0.90% | 1.1 | 60% | 1.52% |
| Low 1–5% | 63 | 2.7 | 2.01% (0.89, 3.24) | 1.12% (0.01, 2.84) | 1.50% | 1.71% | 4.2 | 63% | 2.04% |
| Moderate 5–20% | 69 | 10.7 | 5.24% (3.10, 8.19) | 3.36% (2.26, 4.74) | 3.41% | 3.50% | 6.6 | 78% | 3.14% |
| High ≥ 20% | 59 | 42.0 | 5.68% (3.56, 7.89) | 4.14% (1.97, 5.87) | 4.47% | 4.66% | 9.5 | 76% | 5.44% |

Reading: the model sits between the robust estimates and the mean. It is about 0.6–0.8 points high at none or trace, and at high it sits at the mean, above the median. The moderate class's mean is inflated by 2025 AL Escambia and other low-yield trials (I4).

Soybean (25 trials):

| Class | Trials | Mean DIX | Mean (95% CI) | Median | Huber | bu/A observed | Model (mean of 12) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| < 5 | 12 | 0.6 | −1.23% (−4.0, 1.0) | −0.26% | −0.59% | −0.7 | −0.99% |
| 5–20 | 3 | 12.2 | 2.61% (−7.3, 10.0) | 5.07% | — | 1.8 | 2.54% |
| ≥ 20 | 10 | 40.1 (median 31.6) | 13.0% (6.5, 19.4) | 8.7% | 13.4% | 5.8 | 11.5% |

Alfalfa (environment = trial × cut × interval; 13 trials):

| Class | Environments | Trials | Mean defoliation | Mean | Median |
| --- | --- | --- | --- | --- | --- |
| < 5% | 25 | 10 | 1.4 | 1.9% | 2.2% |
| 5–15% | 16 | 9 | 7.0 | 6.1% | 4.0% |
| ≥ 15% | 5 | 3 | 23.0 | 6.2% | 3.7% |

### A2. Corn per program, moderate and high classes: trials against the API

"Simple net" is the trial mean benefit × $900 − cost. "Empirical share" is the share of the program's trials in the class whose benefit paid; it includes plot noise, which pulls it toward 0.5.

| Program | Moderate trials | Moderate: observed mean / median | Moderate: simple net | Moderate: API net (P) | High trials | High: observed mean / median | High: simple net | High: empirical share | High: API net (P) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Veltyma | 51 | 4.1 / 3.1 | +4.0 | +3.9 (0.54) | 46 | 8.5 / 5.3 | +44.0 | 0.54 | +36.0 (0.83) |
| Trivapro | 44 | 7.0 / 4.1 | +32.9 | +0.1 (0.50) | 44 | 7.0 / 4.6 | +32.5 | 0.55 | +23.6 (0.73) |
| Headline AMP | 33 | 4.0 / 3.8 | +11.8 | +1.6 (0.52) | 43 | 5.1 / 4.7 | +21.2 | 0.58 | +19.0 (0.69) |
| Miravis Neo | 32 | 7.9 / 6.6 | +37.3 | +2.1 (0.52) | 26 | 4.3 / 3.7 | +5.2 | 0.50 | +24.3 (0.74) |
| Delaro Complete | 28 | 4.0 / 3.5 | +2.8 | −7.1 (0.43) | 27 | 6.2 / 5.3 | +22.5 | 0.63 | +12.0 (0.62) |
| Lucento | 19 | 4.6 / 3.0 | +12.8 | −3.1 (0.47) | 28 | 3.7 / 2.6 | +4.5 | 0.43 | +16.7 (0.67) |
| Adastrio | 18 | 4.2 / 3.5 | +7.5 | +4.5 (0.55) | 14 | 11.1 / 9.1 | +69.7 | 0.79 | +31.5 (0.79) |
| Revytek | 13 | 10.1 / 7.9 | +57.4 | +3.9 (0.54) | 17 | 5.0 / 6.4 | +11.4 | 0.53 | +31.7 (0.80) |
| Delaro | 9 | 8.5 / 5.6 | +47.1 | −0.1 (0.50) | 14 | 1.2 / 0.8 | −18.5 | 0.43 | +18.3 (0.68) |
| Xyway LFR (at planting) | 28 | 3.5 / 1.6 | +8.1 | −5.0 (0.45) | 13 | 0.1 / 1.0 | −22.2 | 0.38 | +7.7 (0.58) |
| Quilt Xcel | 11 | 5.7 / 3.8 | +30.9 | +8.2 (0.59) | 8 | 1.1 / −0.9 | −10.4 | 0.25 | +32.4 (0.80) |
| Topguard EQ | 16 | 6.0 / 3.5 | +32.4 | +5.5 (0.56) | 11 | 2.1 / 2.4 | −3.1 | 0.45 | +27.3 (0.76) |
| Tilt | 8 | 2.7 / 2.3 | +11.3 | +6.9 (0.57) | 12 | 1.1 / 2.0 | −3.0 | 0.50 | +16.7 (0.67) |
| Quadris | 11 | 2.8 / 3.6 | +7.9 | +8.4 (0.59) | 9 | 5.0 / 4.6 | +28.1 | 0.67 | +25.2 (0.75) |
| Proline | 18 | 3.4 / 3.4 | −5.8 | −9.9 (0.40) | 11 | 8.3 / 5.7 | +38.4 | 0.55 | +8.5 (0.59) |
| Aproach Prima | 11 | 0.6 / 1.0 | −19.9 | +0.5 (0.51) | 13 | 3.5 / 6.1 | +6.5 | 0.69 | +15.8 (0.66) |

Counts of programs that pay (programs with ≥ 5 trials in the class): simple 1 / 1 / 14 / 12 against the API's 0 / 1 / 11 / 18 (none / low / moderate / high). Per program, partial pooling makes the API reasonable on average: χ² of the 19 programs' overall z is 10.7 on 19 df. Its high-class ranking, though, follows θ more than yield (Quilt Xcel, Delaro, Topguard EQ, Tilt, Xyway LFR).

### A3. Alfalfa: break-even against observed response (defaults: 1 t × $150 = $150/acre)

| Program | Environments | Mean | Median | Break-even needed | Share of environments that paid | At 2 t × $300: needed / share |
| --- | --- | --- | --- | --- | --- | --- |
| Aproach | 19 | −1.6% | −1.4% | 15.7% | 0.00 | 3.9% / 0.11 |
| Headline | 36 | 4.3% | 1.9% | 13.1% | 0.14 | 3.3% / 0.44 |
| Priaxor | 29 | 6.3% | 4.8% | 18.5% | 0.00 | 4.6% / 0.55 |
| Quadris | 25 | 2.1% | 1.6% | 16.5% | 0.04 | 4.1% / 0.36 |

The tool and the simple analysis agree: nothing pays at the defaults.

### A4. Does the chance to break even match the trials? (in-sample, rows at default economics)

"Predicted" includes each row's plot noise; "observed" is the share of rows that paid.

Corn:

| Predicted (with plot noise) | Rows | Trials | Mean predicted | API (without noise) | Observed |
| --- | --- | --- | --- | --- | --- |
| 0.20–0.35 | 54 | 34 | 0.31 | 0.26 | 0.20 |
| 0.35–0.50 | 904 | 160 | 0.44 | 0.41 | 0.39 |
| 0.50–0.65 | 520 | 115 | 0.57 | 0.60 | 0.53 |
| 0.65–0.80 | 169 | 41 | 0.70 | 0.77 | **0.48** |
| 0.80–1.00 | 9 | 5 | 0.82 | 0.86 | 0.78 |

By class, observed − predicted (trial bootstrap): none and low −0.10 (−0.17, −0.02); high −0.12 (−0.22, 0.00). Standardised residual SD by class: 0.69 / 0.84 / 0.92 / 1.33.

Soybean: < DIX 5, predicted 0.18 and observed 0.05 (residual SD 0.44); ≥ DIX 20, predicted 0.41 and observed 0.46 (residual SD 1.36). Overall share of |z| > 1.96 is 0.09 (0.05 expected).

## Spot checks of the pipeline

- **2025 AL Escambia.** Raw plots → `trials.csv` → `fit_rows.csv` reproduce exactly: check 38.58 bu/A over 12 plots, Trivapro 70.55 over 4, MSE 329.2 on 32 df, southern rust 8.83%. One Trivapro row enters the fit; the generic and additive treatments are left out (L20). The pipeline is faithful. The trial is the problem (I4).
- **2019 AL Baldwin.** Trivapro @ R1 and @ R3 both pool into "Trivapro (foliar)" with timing groups VT–R1 and R2–R3. They share one check, whose covariance V₀ carries. 46% severity with a 0.1–0.6% benefit is typical of the southern high-severity trials (I1).
- **Rows and counts.** Rows, trials and classes match the docs: corn 1656 rows and 215 trials; soybean 157 and 25; alfalfa 258 and 13, with 43 environments. Pooling rules match D14. I found no double counting beyond DI35, which is handled.

## Literature used

- Paul, P. A., et al. 2011. Meta-analysis of yield response of hybrid field corn to foliar fungicides in the U.S. Corn Belt. *Phytopathology* 101:1122–1132. Mean responses of 230–390 kg/ha (about 3.7–6.2 bu/A). Probability of not recovering costs 0.55–0.98 at < 5% severity, lower above 5%. https://apsnet.org/publications/phytopathology/2011/September/Pages/101_9_1122.aspx
- Wise, K. A., et al. 2019. Meta-analysis of yield response of foliar fungicide-treated hybrid corn in the United States and Ontario, Canada. *PLoS ONE* 14(6):e0217510. 68% of responses positive; VT timing and DMI + QoI mixes best. https://www.doi.org/10.1371/JOURNAL.PONE.0217510
- Willbur, J. F., et al. 2019. Meta-analytic and economic approaches for evaluation of pesticide impact on Sclerotinia stem rot control and soybean yield in the North Central United States. *Phytopathology* 109:1157–1170. No yield loss until DIX 20–25; about 10 bu/A at DIX 68. https://pubmed.ncbi.nlm.nih.gov/30860431/
- USDA WASDE, November 2026: corn $4.60/bu and soybeans $12.10/bu (2026/27 season average). https://esmis.nal.usda.gov/sites/default/release-files/796142/wasde1126.pdf
- USDA NASS Agricultural Prices, 2026: all alfalfa hay $159/t (February) to $203/t (August); premium and supreme $243/t. https://release.nass.usda.gov/reports/agpr0626.pdf and the 2026 `agpr` series.
