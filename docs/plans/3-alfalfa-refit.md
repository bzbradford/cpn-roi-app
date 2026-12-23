# 3. Alfalfa refit: random structure and response form (2026-12-16)

**Status: decided (the maintainer, 2026-12-16: candidate C, D32).** This note settles PLAN item 10: the two parked method decisions (the random structure and Q9's response form), taken together on the new trial data, and the publish decision that follows.

**Correction (2026-12-16, after the choice).** The first version of this note had wrong numbers for the harvest-event structures (C, E and trial + harvest event). Under pandas 3, a missing cutting interval turned into a missing label, and each of the 107 rows of the trials without a labelled interval became a level of its own. The script now labels them `unlabelled`. The tables below are the corrected run. C now leads on REML and leave-trial-out. Its validation fails C3 and C5, where the first run said C3 only.

Everything here is REML (`pipeline/fit/explore/alfalfa_structure.py`, output in `pipeline/build/alfalfa/structure.md` and `.json`) unless it says posterior. The published numbers would be the Bayesian posterior's.

## The data now

The full-precision upload sheets and the research station's own workbooks (trial-data DI49) give 26 alfalfa trials. The fit uses 273 rows from 15 trials (it used 255 rows from 13). Thirteen of the 15 are at Arlington, WI; the other two are the 2014 Waupaca trials, with 2 rows each.

- **Strip studies.** The 2017 and 2018 Arlington Priaxor strip studies (`2017_WI_Arlington_5`, `2018_WI_Arlington_2`) are new. They have one plot per program per variety, so they have no MSE. V₀ gives them the pooled CV.
- **Labelled cutting interval.** Only three trials label it (2015 Arlington 2, 2016 Arlington, 2017 Arlington 2). They carry the served level (A8, unanswered) and three of the four high-class environments.
- **Still left out:** Q16's 44 rows without RFQ (`REQUIRE_RFQ`) and DI32's suspect unit (`SUSPECT_UNITS`). DI49's merged disease ratings don't touch this fit, which uses defoliation.

The current model on the new data: calibration fails (p 0.006), and the leave-one-year-out validation fails C3 and C5. No program pays at the defaults in any class (`docs/history/pipeline-log.md`, 2026-12-16).

### What the pressure classes look like in the raw data

Each environment (trial × cut × cutting interval) counted once:

| Class | Environments | Median defoliation | Mean benefit | Median benefit |
| --- | --- | --- | --- | --- |
| Low (< 5%) | 31 | 1.3% | 1.4% | 2.2% |
| Moderate (5–15%) | 15 | 6.7% | 9.0% | 9.6% |
| High (≥ 15%) | 4 | 25% | 2.8% | 0.9% |

The high class is four environments, all in the three labelled trials:
- 2015 Arlington 2, 30-day cut 2 (17%, −3.1%);
- 2015 Arlington 2, 40-day cut 2 (30%, +3.8%);
- 2016 Arlington, 40-day cut 1 (33%, +12.7%);
- 2016 Arlington, 40-day cut 3 (20%, −1.9%).

So the high class is not "40-day cuttings only", as `docs/methods.md` says. The moderate class's large gains come mostly from the trials without a labelled interval: 2013 Arlington and 2013 Arlington 2, and 2014 Waupaca, whose environments are one row each and gained 12–25%.

The raw class means rise and then fall. That shape is a contrast **between trials**, not a dose response within them. No monotone form can follow it, and the admissibility rule (D20) requires a monotone one. Every candidate below misses the classes the same way: the low class is over-predicted by 1.3–2.5 points, the moderate class under-predicted by 4–6, and the high class over-predicted by 6–10 (the high class is too thin to be gated).

## What was compared

The published model (θ, the API's covariate, the fixed columns, program deviations on the intercept and the defoliation slope, the heterogeneity's severity slope) was refitted under each combination of form and random structure:

- **Forms:**
  - linear, the published form;
  - Q9's curve: a common severity level b_s · (1 − exp(−S/k)) beside the defoliation term, with k = 10. That k is the ML profile's best realistic constant under the trial × cut structures on the new data. On the old data it was 20, the grid's edge.
- **Structures:** the published one, D22's trial + site-year + year + program × year, plus:
  - trial × cut (`trial_cut`, the parked candidate);
  - trial × cut × cutting interval (`trial_cut_interval`, **the harvest event**: one cutting of one interval's plots on one day, and the same environment the pressure classes count);
  - the other structures in the script, for reference.

For each combination, `structure.md` reports:
- REML;
- the leave-trial-out log score;
- calibration by class;
- the field SD and the predictions by class;
- three stability checks: two block-adjusted rows, the jackknife by trial, and the strip studies left out together;
- the leave-one-year-out validation with every rule frozen.

**Chosen after seeing results** (as `structure.md`'s caveats record):
- trial × cut was added after the first results on the old data (2026-12-14);
- trial + harvest event was added the same day;
- **published + harvest event was added today, after today's results.** Its design argument (below) came after the numbers;
- the curve's k was picked from today's form study.

## Results

Each row adds the named grouping to the published structure, with the heterogeneity's severity slope. "High: Headline" is the REML prediction, ± SE, in points of benefit. "Jackknife" is the median, over trials left out, of the largest change in a class prediction (points).

| | A. Published (linear) | B. + trial × cut (linear) | C. + harvest event (linear) | D. + trial × cut (curve) | E. + harvest event (curve) |
| --- | --- | --- | --- | --- | --- |
| −2 log RL (lower is better) | −656.7 | −664.6 (7.9 better, one more parameter) | −665.2 (8.5 better) | −661.5 | −661.9 |
| Leave-trial-out vs A | 0 | +3.3 ± 1.5 | +3.7 ± 1.8 | +2.6 ± 1.7 | +2.7 ± 1.7 |
| Calibration p (gates at 0.05) | 0.006 | 0.036 | 0.022 | 0.014 | 0.021 |
| Gap low / moderate / high (points) | −2.5 / +4.3 / −6.1 | −1.7 / +4.1 / −8.5 | −1.7 / +4.7 / −6.2 | −1.8 / +4.9 / −9.1 | −1.7 / +4.7 / −6.3 |
| Intercept (points) | 0.25 ± 2.23 | −1.08 ± 2.19 | −0.88 ± 2.37 | −0.51 ± 2.24 | −0.85 ± 2.46 |
| 40-day (points) | 1.84 ± 1.74 | 1.20 ± 2.05 | 1.41 ± 2.64 | 1.35 ± 2.05 | 1.43 ± 2.69 |
| Defoliation slope (points per point averted) | 0.91 ± 0.38 | 1.47 ± 0.55 | 1.12 ± 0.52 | 2.08 ± 0.89 | 1.18 ± 0.98 |
| Severity level (curve) | | | | −5.3 ± 6.4 | −0.4 ± 7.5 |
| High: Headline | 9.2 ± 3.9 | 12.2 ± 5.0 | 9.8 ± 4.6 | 12.7 ± 5.4 | 9.9 ± 4.7 |
| Field SD low / moderate / high (points) | 4.0 / 5.5 / 7.3 | 3.9 / 6.1 / 9.2 | 4.3 / 5.9 / 8.0 | 3.9 / 6.4 / 10.3 | 4.4 / 6.1 / 8.2 |
| Two adjusted rows: max change (points) | 0.62 | 0.48 | 0.49 | 0.33 | 0.50 |
| Jackknife (worst trial: its change in points) | 1.33 (2015 Arl. 2: 8.9) | 0.75 (2016 Arl.: 7.6) | 0.83 (2016 Arl.: 5.4) | 0.89 (2016 Arl.: 7.5) | 0.85 (2017 Arl. 2: 4.6) |
| Strip studies out: max change; calibration p | 0.43; 0.008 | 1.19; 0.099 | 1.65; 0.060 | 0.45; 0.031 | 1.70; 0.046 |
| Leave one year out | fails C3, C5 | fails C5 (p 0.035) | fails C3 (the 0.6–0.7 bin), C5 (p 0.043) | fails C5 | fails C5 |
| 95% / 80% coverage; Brier skill | 0.964 / 0.831; 0.037 | 0.973 / 0.853; 0.063 | 0.978 / 0.849; 0.075 | 0.969 / 0.867; 0.014 | 0.978 / 0.858; 0.059 |

For reference, from `structure.md`:
- **Trial + harvest event** (site-year, year and program × year dropped): REML −663.6, leave-trial-out +1.7 ± 1.8, calibration p 0.018, fails C5. It would also give up D22's one rule for every crop.
- **Without the heterogeneity's severity slope:** every structure calibrates better in the high class (the field SD no longer grows with defoliation) but worse on REML, and every one fails validation.
- **No candidate passes the leave-one-year-out validation.** C5 fails because one year's mean residual sits at z 3.3.

The posterior for A, B and C is under *The posterior* below.

## Findings

### 1. Q9's form: the curve is out; linear stays

- **Under the published structure no curve is admissible.** For every k on the grid, and for S/(S + k) too, the severity level comes out negative, so the benefit falls as defoliation rises from 0. That fails D20's monotone check (8–16 realism violations; `report.md`, *Response form*).
- **Under the trial × cut structures, k = 10 is admissible but no better.** The level is still negative (−5.3 ± 6.4), so the "curve" is convex, not the concave, saturating shape Q9 had in mind. Against linear under the same structure it is worse on calibration (p 0.014 against 0.036), on leave-trial-out (−0.75 ± 0.69) and on ML AIC (+3.5).
- **Under the harvest event** the level is −0.4 ± 7.5: nothing. The curve is the linear form plus a constant the data cannot see, and it is worse on REML and leave-trial-out.
- **It is fragile.** Leaving out 2015 Arlington 2 moves its high-class prediction by 54–64 points under the published, trial + trial × cut and year + trial + trial × cut structures. The level term and the defoliation slope trade off against each other on the few high-defoliation environments.
- **Answer to Q9:** the linear form stays. No admissible form the API can carry fixes the calibration, because the miss is the rise-then-fall shape between trials (above), which a monotone form cannot follow. Publishing a non-linear alfalfa form (its design, Bayesian fit and publish terms) is not needed.

### 2. The structure: the harvest event, not trial × cut

Both groupings say what the model lacks: the cuts of one trial differ by more than the trial, site-year and year intercepts allow. Each cut is a harvest under its own weather and disease. With either grouping:
- REML improves by about 8;
- leave-trial-out improves by 3.3–3.7 (about 2 SE);
- the residual heterogeneity falls from 1.7 to 1.2–1.4 points;
- the predictions are steadier under the two adjusted rows and the jackknife;
- the calibration p rises from 0.006 to 0.022–0.036. That is still a fail.

The two groupings differ only in the three trials with a labelled interval:
- **Trial × cut** puts the 30- and 40-day cuttings with the same index into one group: cut 1 of the 30-day plots and cut 1 of the 40-day plots. These are different plots, harvested on different days. In 2016 Arlington their untreated defoliation was 5.6% against 38.8% on DKA40-51RR.
- Sharing one random intercept makes the contrast between them, a large difference in defoliation with a large difference in benefit, the identifying variation for the slope. That contrast is confounded with the interval: under trial × cut the 40-day term falls from 1.84 to 1.20 and the defoliation slope rises from 0.91 to 1.47. That is the steepening the parked note saw, and why its high class rises by 3 points.
- **The harvest event** (trial × cut × interval) groups what was actually harvested together. It is already the environment the pressure classes and the calibration count. Under it the slope moves less (1.12), and the high class rises by 0.6 points (Headline 9.2 → 9.8).

**What favours each:**
- **The harvest event fits as well or better:** REML 0.65 better, leave-trial-out 0.4 better, the same stability. It is the design: it does not borrow the interval's effect into the slope, and the extrapolated high class stays where it was.
- **Trial × cut calibrates a little better** (p 0.036 against 0.022). No class fails on its own under it, where the harvest event's moderate class does (+4.7, z 2.15). Its validation fails C5 only; the harvest event's fails C3 on one bin and C5 at p 0.043.

The design decides, and the scores no longer argue against it.

### 3. Calibration still fails, under every candidate

- The joint χ² fails for A to E: p 0.006–0.036.
- Which class fails under each, by the class rule (|gap| > 2 SE and > 1 point, classes of 5 or more environments):
  - A: the low class (z −2.6);
  - B: none on its own (moderate z 1.9), only the joint χ²;
  - C: the moderate class (+4.7 ± 2.2, z 2.15), as well as the joint χ². Under C the low class is fine (z −1.7).
- Without the strip studies, B and C pass (p 0.099, 0.060), and A still fails (0.008).
- So whichever is chosen, publishing needs `--allow-miscalibration`, as the current file did (Q9), and the decision says so.

### 4. The strip studies

Leaving the two Priaxor strip studies out moves the class predictions by at most:
- 0.4 points under A;
- 1.2 under B;
- 1.7 under C (0.4 SE).

It tips the calibration test across 0.05 under B and C. They have no MSE, so their weight rests on the pooled CV, the crop's typical plot noise. That is the honest default, and there is no reason in the data to drop them: their benefits are not outliers (2017 Arlington 5 cut 1: +13.9%). Keep them in, and report the fit without them as a sensitivity in `report.md`.

### 5. What a grower would see (REML, at the published defaults: 1 t/A, $150/t, $10 per application, legacy product costs)

No program is expected to pay in any class under any candidate. The default (moderate) class moves by about $1 under C. The high class moves most, and it is an extrapolation from four environments:

| Expected net, $/acre | A. Published | B. + trial × cut | C. + harvest event |
| --- | --- | --- | --- |
| Headline, moderate (default) | −14.91 | −15.10 | −15.92 |
| Priaxor, moderate | −17.31 | −17.37 | −18.39 |
| Headline, high | −5.79 | −1.36 | −4.92 |
| Priaxor, high | −8.97 | −4.47 | −8.16 |
| At 2 t/A × $300: Priaxor, moderate | +14.20 | +13.93 | +9.89 |
| At 2 t/A × $300: Headline, high | +35.68 | +53.39 | +39.16 |

The REML chance to break even at the defaults stays at 0.07 or less in the moderate class under all three. In the high class it is up to 0.32 under A, 0.45 under B and 0.36 under C (Headline).

## The posterior

The Bayesian model with the published priors (D23's Dirichlet split), sampled for A, B and C (`structure.md` section 5; 4 chains, seed 20261212, every R-hat ≤ 1.005, no divergences). Posterior means:

| | A. Published | B. + trial × cut | C. + harvest event |
| --- | --- | --- | --- |
| Headline low / moderate / high (points) | 0.69 / 2.66 / 8.63 | 0.25 / 2.99 / 11.32 | 0.21 / 2.50 / 9.49 |
| Field SD low / moderate / high (points) | 4.07 / 5.42 / 8.05 | 4.42 / 6.47 / 10.26 | 4.62 / 6.26 / 9.24 |
| The new grouping's SD; residual (points) | 1.75 | 3.21; 1.37 | 3.13; 1.42 |
| Two adjusted rows: max change (points) | 0.56 | 0.18 | 0.22 |

The posterior keeps every grouping, as D23 intends. It moves the way REML does:
- under B the high class rises 2.7 points and its field SD by 2.2;
- under C, 0.9 and 1.2.

The moderate class, the default, moves by under 0.4 points under either.

## Candidates and the choice

1. **C: linear, and the harvest event added to the structure. Chosen by the maintainer, 2026-12-16 (D32).** Published by override on calibration (p 0.022; the moderate class under-predicted by 4.7 ± 2.2 points). The validation fails C3 and C5, as A's does.
2. **B: linear, trial × cut added** (the parked candidate). It is confounded with the cutting interval in the three labelled trials, steepens the slope and raises the high class by 3 points. Also by override (p 0.036); the validation fails C5.
3. **A: keep the published structure and form; refit on the new data only.** Calibration is clearly worse (p 0.006, the low class failing at z −2.6), and the validation fails C3 and C5.
4. **Don't publish now.** The live file (13 trials, rounded sheets) would stand, though its rows are partly wrong (DI49).

Recorded in D32: the harvest-event grouping was added after seeing results, and its design argument came after the numbers.

## Implementation (C)

- `prepare.RANDOM_GROUPS` gains `harvest` (trial × harvest × cutting interval, a missing interval its own label), after program × year, kept by D22's rule. Corn's and soybean's rows have one harvest per trial, so it splits them as the trial does and is left out. `published`, `validate`, `bayes` and `publish` read the groupings from `prepare.random_groups`, so it reaches the posterior and the field SD with no other change.
- `alfalfa.py`: the docstring, the sensitivity fits (trial × cut in place of the published harvest event, the strip studies left out) and the note on the form study.
- PLAN item 9 (zero at zero in `response.ADMISSIBILITY` against D28) changes nothing for alfalfa: the form through the origin also fails (5), the collapsing interval, and the curves fail (2), monotone. It stays open for the next crop whose form the rule chooses. Small extra, not done: `checks.realism` reports z = inf when the benefit and its SE are both 0 (0/0).

## Carried along

- **A8:** the served level rests on the three labelled trials.
- **Q16:** the 44 rows without RFQ are still out.
- **DI32:** the suspect unit is still out.
- **The one-station caution** stays in the parameter file (13 of 15 trials at Arlington).
- **The closed-form field variance** against the posterior (PLAN loose end): recheck it after the publish.
