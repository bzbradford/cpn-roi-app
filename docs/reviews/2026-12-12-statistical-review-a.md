# Statistical review A of the refit (branch `d16-stats`), 2026-12-12

One of two independent reviews, written by an outside reviewer (applied statistics: meta-analysis, REML mixed models, Bayesian hierarchical models). It covers the fitting pipeline (`pipeline/fit/`), the publish step, the API's ROI calculation (`src/cpn_roi/roi.py`, `service.py`), the build outputs in `pipeline/build/<crop>/` and the published `params/<crop>.json` (corn `2026-12-12-a4d4af9`, soybean `-744eb78`, alfalfa `-6f9b1b6`). I treated the docs' claims as claims to check, and reproduced the numbers that matter. My scripts are listed at the end. No repository file other than this one was changed.

## Status (2026-12-14)

Added after the fact; the review's text below is unchanged. **Closed:** acted on with review B under D21 (`PLAN.md` Q12 at the time; both now in `docs/decisions.md`), then D22, D25 and D28. What became of each finding:

- **C1** (one field SD for every disease level): fixed, the heterogeneity is a smooth function of severity and the field SD is published per severity (D21).
- **C2** (θ treated as known): fixed, θ's uncertainty is in the intervals (D21).
- **I1** (fitted on the observed disease difference): fixed, fitted on the covariate the API evaluates (D21).
- **I2** (a benefit without disease): corn's form changed (D21); with the design's random effects one program still exceeds zero at zero, accepted by the maintainer (Q14), and zero at zero is now a diagnostic (D28).
- **I3** (forking paths): every rule frozen and validated leave-one-year-out (D21); the frozen-model test on the 2026 trials (D25); post hoc choices are recorded where made.
- **I4** (in-sample calibration): the leave-one-year-out validation is the out-of-sample test (D21).
- **I5** (a class at one severity): a class is a mixture over its trials' severities (D21).
- **I6** (small, clustered samples): the soybean program rule (D21) and alfalfa's one-site caution (D24).
- **I7** (corn's regional difference): not adopted (Q7); the site random slope (D30) likely absorbs it.

The methods now in force: `docs/methods.md`.

## Executive summary (for the maintainer)

**Is it sound enough to publish? Not yet as it stands, but it is close, and much better than the legacy tool.** The core machinery is correct. I refitted the published corn model independently in R (metafor) and got the same coefficients and variance components to every printed digit. I also reproduced the API's net return, 95% interval and chance to break even by hand from the parameter file. The pipeline's approach is the right one, and it is the approach the plant-pathology literature uses for exactly this question: a random-effects meta-analysis with each trial's known sampling error, and a break-even probability taken from the predictive distribution (Paul et al. 2011). The expected net returns for corn are defensible.

Two problems make some of the headline numbers wrong by more than their stated uncertainty. They should be fixed before the tool replaces the legacy one:

1. **The chance to break even uses one "field SD" for every disease level, but in the data the field-to-field spread grows strongly with disease.** In corn the spread is about 0.016 in trials with under 1% disease and about 0.068 in trials with 20% or more. The tool uses 0.042 everywhere. In soybean the spread is effectively 0 without white mold and about 0.19 under heavy white mold, while the tool uses 0.10 everywhere. As a result the tool tells a corn grower with no disease that a fungicide has a 1-in-3 to 1-in-2 chance of paying for itself, where the data say roughly 1 in 7 to 1 in 10. A soybean grower without white mold is told up to 38%, where the data suggest close to 0. Under heavy disease the chances are somewhat overconfident instead. The chance to break even is the number growers will read first, so this matters most.
2. **Soybean's "95% intervals" are about half as wide as they should be.** In soybean the programs differ only through their disease control θ, which is estimated from 4 to 15 trials per program. The interval treats θ as exactly known. Adding θ's uncertainty widens the interval of the mean from about ±$23 to between ±$36 and ±$78 per acre at the default inputs. For corn the same omission is smaller: 5–25% wider, mostly for thin programs.

Several other issues should be fixed or disclosed, but they don't overturn the answers:
- The response form and several gates were chosen after seeing results. The docs say so honestly. The resulting model uncertainty is about as large as the stated uncertainty of the mean, and it is not in any interval.
- The model is fitted on one disease measure and evaluated on another.
- A pressure class is summarised by the mean severity of its trials. For soybean that mean is pulled up by two outlying trials.
- Soybean and alfalfa have very few independent sites.

**What to change first:** (a) model the heterogeneity as a function of disease severity, and publish a field SD per severity (or per class); (b) carry θ's uncertainty into the intervals, ideally by estimating θ inside the Bayesian model; (c) freeze the selection rules, and test the frozen model on data it has not seen (leave-one-year-out, or the next season's trials) before trusting its probabilities. Until (a) and (b) are done, I would show soybean's and alfalfa's chances to break even only coarsely (for example "unlikely / about even / likely"), and avoid presenting corn's chances below 5% severity as meaningful.

## Findings, ranked by severity

### Critical

#### C1. One field SD for every disease level, though heterogeneity rises steeply with disease: the chance to break even is miscalibrated

**Evidence.**
- *Leave-trial-out standardised errors.* `response.loto` reports the mean z² of each trial's mean benefit, predicted from the other trials. A well-calibrated predictive gives about 1. For the published corn form (my run of `loto` on it, `exp_corn.py`), by untreated-severity class: < 1%: 0.45; 1–5%: 0.66; 5–20%: 0.96; 20–50%: 1.60; ≥ 50%: 3.14. Corn's own report shows the same pattern for the linear form (0.47 / 0.67 / 0.95 / 1.62 / 3.13). For soybean's published linear form (`soy.py`): DIX < 5: 0.14; 5–20: 0.26; ≥ 20: 2.46.
- *The same model fitted within severity bands* (heterogeneity on top of the same V₀; `exp_corn.py`, `soy.py`). The field SD √(trial² + residual²):
  - corn: < 1%: 0.016; 1–5%: 0.025; 5–20%: 0.029; ≥ 20%: 0.068; published: 0.042;
  - soybean: DIX < 5: 0.000 (both components at 0); DIX ≥ 20: 0.190; published: 0.100.
- *What this does to the API's answers* (default yield, price and costs; `exp_corn2.py`). The chance to break even with the published SD, against the same calculation with the band's SD:

  | Corn program | None or trace | Low | Moderate | High |
  | --- | --- | --- | --- | --- |
  | Veltyma | 0.34 → 0.15 | 0.40 → 0.33 | 0.54 → 0.56 | 0.83 → 0.72 |
  | Proline | 0.27 → 0.07 | 0.31 → 0.20 | 0.40 → 0.36 | 0.59 → 0.56 |

  - Soybean, none-or-trace class: the API gives Cobra @ V4/V5 0.38 and Cobra @ R1 0.35, for programs whose expected net is −$15 to −$19 per acre. With no heterogeneity observed below DIX 5, the right figure is near 0. Under the moderate-or-high class, an SD of 0.19 instead of 0.10 pulls every chance toward 0.5.
- The pattern is biologically expected. Without disease a fungicide has little to act on, so trials agree. Under heavy disease, timing, disease species, hybrid and weather make responses diverge. Paul et al. (2011) analysed the < 5% and ≥ 5% severity groups separately for this reason.

**Consequence.** The tool's most prominent probability is biased toward 0.5 at no or low pressure (it overstates a non-paying program's chance) and too extreme at high pressure. A grower at low pressure is told the decision is close to a coin toss when the data say it rarely pays. The calibration gate cannot catch this, because it checks only means.

**Recommendation.**
- Let the heterogeneity depend on severity, in the REML fit and the Bayesian fit alike: for example log τ_trial and log σ_r linear in log(1 + S) (two extra parameters each), or one τ per pressure class. metafor's `rma.mv` with `struct = "DIAG"` on a class factor is a ready oracle for the class version.
- Publish the field SD as a function of severity: a small closed-form expression, so D9 still holds.
- Add a calibration check of the *predictive distribution* to the publishing gates, beside the check of the mean: leave-trial-out PIT values or coverage of the 50/80/95% predictive intervals, by class. It should be on the same footing as the mean calibration.

#### C2. θ (disease control) is treated as known, and in soybean it is the only thing that separates programs

**Evidence.**
- The API's benefit is b0 + b1·(1 − θ)·S. Its SE is √(xᵀCx), where C is the posterior covariance of the coefficients only (`roi.py`; `bayes.py` "θ is held at its point estimate in both").
- Soybean's REML puts both program SDs at 0, so every program has the same b0 and b1. Programs differ only by θ (report, *Per-program coefficients*). Those θs come from 4 to 15 rows each, with 95% intervals such as Endura @ R1 0.51–1.14 and fluazinam @ R1 fb R3 0.55–1.03.
- Delta-method contribution, b1·S·SE(θ), at the default class (DIX 40, 40 bu/A × $12; `soy_theta.py`):
  - coefficients only: SE 0.024–0.037;
  - θ's contribution alone: 0.020–0.078;
  - 95% interval of the net return: ±$22–35 → ±$36–78 (Endura @ R1 ±$25 → ±$78; Cobra @ R1 ±$27 → ±$60).
- Corn at the high class (`exp_class.py`): θ adds 0.0019 to Veltyma's 0.0063 SE, but 0.0052 to the 0.0102 SE of Xyway LFR fb Trivapro (the thin program, θ SE 0.087). That widens the interval by 5–25%.
- The field SD dominates the chance to break even, so the chance moves only 0.01–0.03. The intervals are what is wrong.

**Consequence.** The intervals labelled 95% are not 95% intervals for soybean (CLAUDE.md's rule). The soybean ranking rests on θs that the interval presents as certain. For example, Endura @ R2 has 5 trials and θ from 4 rows, yet it ranks first with a 0.92 chance.

**Recommendation.**
- Best: estimate θ inside the Bayesian model. Each program's θ enters the yield equation, and its likelihood comes from the severity ratings. Then publish the posterior mean and covariance of the program's coefficients *at the evaluated x*. The API's x depends on θ, so in practice publish (b0, b1·(1 − θ)) or a small set of moment summaries per class.
- Minimum: add (b1·S·∂/∂θ)²·Var(θ) to the variance in `roi.py` (θ's SE is already in fit.json; publish it), and state that θ and the coefficients are taken as independent.
- Either way, flag soybean programs whose θ rests on fewer than about 8 trials and leave them out of the "best" summaries.

### Important

#### I1. The yield model is fitted on the observed disease difference and evaluated on θ·S: the split between "disease controlled" and "severity level" is not robust

**Evidence.**
- The fit's covariate is each row's observed (check − treated)/100. The API's is (1 − θ_p)·S/100. The observed difference carries rating error, which is shared with the yield error through the same check plots: chance disease on the check plots both lowers the check's yield and raises every row's disease difference.
- Refitting the published corn form with the API's covariate in place of the observed one (`exp_corn.py`, E1):
  - disease-difference coefficient: 0.205 → 0.077;
  - severity-level coefficient: 0.010 → 0.023;
  - field SD unchanged.
- Predictions at the high class move by up to a point (`exp_corn2.py`):
  - Proline: 5.0% → 3.9%;
  - Quadris: 4.7% → 4.0%;
  - Tilt: 3.3% → 2.8%;
  - Veltyma: 7.6% → 8.0%.
- The linear form is stable to the same swap (0.143 → 0.158), so it is the two-term form that is fragile.

**Consequence.** How much of a program's benefit comes from its own disease control, rather than from the severity alone, is not well identified. Differences between programs at high pressure are uncertain by about as much as the stated SE of each program.

**Recommendation.** Either fit on the covariate the API uses, so the estimand matches the prediction, or treat severity and yield jointly: a measurement-error or structural model in the Bayesian fit. At least publish E1 as a sensitivity fit and mention it in the per-program caveats.

#### I2. A positive benefit without disease, kept by a gate that was loosened after the fact

**Evidence.**
- Corn's published intercepts are 0.010–0.022, so at the none-or-trace class (0.4%) the predicted benefit is 1.4–2.3%.
- The trials in that class average 0.73% (median 0.73%), and the report's calibration gap is −0.8 ± 0.9 points.
- The "zero at zero" realism check was relaxed to a Bonferroni family-wise level after corn's programs failed it at z 2.2–2.6 (Q10, report text). The programs' intercepts share β₀ and are strongly correlated, so treating them as separate tests is not well founded.
- More basically, a non-rejection test rewards imprecision: a noisier fit passes more easily.

**Consequence.** Together with C1, the tool attributes 2.5–4 bu/A, or $13–20 per acre, to a fungicide in a field with no disease, and gives it a 13–47% chance of paying. Paul et al. (2011) found a 0.55–0.99 probability of *not* recovering costs under < 5% severity.

**Recommendation.**
- Replace the "interval includes 0" check with an equivalence-style bound stated in advance (for example, |benefit at S = 0| below 1 point with 95% confidence), or with a prior on the intercept centred on 0 in the Bayesian model.
- Report the none-or-trace class's prediction next to its observed 0.7%.
- Revisit once C1 is fixed: the severity-dependent heterogeneity will also change how the intercept is estimated.

#### I3. Forking paths: post-hoc rules, and model uncertainty left out of the intervals

**Evidence.** The docs record these, to their credit; I count them as follows. Each of these was added after seeing results:
- the weighting scale (row → unit);
- the calibration gate and its χ² tie-break;
- the AIC tie-break;
- the admissibility rule;
- the Bonferroni level for "zero at zero";
- soybean's default class rule;
- the 0.5-SE posterior agreement limit.

Effect on the chosen form:
- Corn's k grid {1, 2.5, 5, 10, 20, 40}, filtered by realism, leaves exactly one admissible value (k = 5). k ≤ 2.5 is too kinked, and k ≥ 10 fails "zero at zero" for 3–16 programs. So the thresholds pick the form.
- The chosen form beats the inadmissible linear form by only +3.7 ± 7.7 in leave-trial-out score.
- Across admissible or near-admissible forms, the class predictions spread by about as much as their stated SE:
  - linear vs chosen: none or trace 2.3% vs 1.6%; high 4.8% vs 5.5%;
  - a typical program's mean SE: 0.5–0.8 points.
- The profiled constants (k, the saturation constant) are held fixed, so their uncertainty is excluded too.

**Consequence.** The published intervals are conditional on one form chosen from many. The real uncertainty of the mean is larger than shown, perhaps by a factor of 1.3–1.5 at the extremes of severity. Each post-hoc rule was reasonable by itself, but together they mean the in-sample calibration p-values are no longer honest tests.

**Recommendation.**
- Freeze the rule set now and record it with a date.
- Validate the frozen pipeline once on data it has not seen: leave-one-year-out (refit without 2025, predict 2025), then the 2026 trials.
- Add the between-form spread to the published variance, either by stacking or Bayesian model averaging over the admissible forms, or simply by adding the variance of the admissible forms' predictions.
- Integrate over k in the Bayesian fit, with a prior on a small grid, rather than fixing it.

#### I4. The calibration gate is in-sample and unweighted, and the default class is under-predicted by 40% in proportion

**Evidence.**
- `response.calibration` compares *in-sample* predictions with unweighted environment means.
- At corn's default (moderate) class: observed 5.2%, predicted 3.1%, gap +2.1 ± 1.3. In bu/A at the trials' own yields: 6.6 observed vs 5.9 predicted.
- The fit is precision-weighted, and precision still correlates with the benefit: r = 0.27 between trial benefit and log sampling SD at unit scale. Low-yield trials have large proportional benefits and higher CVs. With heterogeneity only 33% of a corn row's variance, the weights differ a lot between trials, so the estimate is a precision-weighted average and not the average field.

**Consequence.** The estimand is not clearly "a typical field". The gate passes partly because its SE includes sampling noise and the comparison uses the fitted data.

**Recommendation.**
- Run the calibration on leave-trial-out predictions (the `loto` machinery already gives them).
- State the estimand. If it is the average field, consider modelling the benefit in bu/A, or with yield level as a moderator, rather than in proportion.
- Report the weighted and unweighted class means side by side, as the report already does in prose.

#### I5. A pressure class is evaluated at one severity

**Evidence.**
- Each class is evaluated at its trials' mean untreated severity.
- For corn's concave form, averaging over the high class's trials instead (`exp_class.py`): Veltyma's mean 7.6% → 7.4%, chance 0.83 → 0.80. The within-class spread of f(S) (SD 0.0125) is left out of the predictive.
- Soybean's moderate-or-high class is evaluated at DIX 40, the input's cap. The class mean is pulled up by the two Michigan trials at 78–82 DIX; the median is 31.6 and 8 of its 10 trials are at 22–37.
- The severity is an end-of-season ear-leaf (or DIX) rating, which a grower cannot know when deciding.

**Consequence.** Soybean's default class overstates the typical benefit by about a quarter: the benefit is linear in DIX, and 40 vs 31.6 is 27% more. Corn's high class is mildly overconfident.

**Recommendation.**
- Make the class prediction a mixture over the class's empirical severity distribution: a fixed set of quadrature nodes, still closed form and deterministic.
- Or use the class median as its representative.
- Label classes as "end-of-season severity in untreated crop, e.g. last year's or the outlook's".

#### I6. Soybean and alfalfa are small, clustered samples

**Evidence.**
- Soybean has 25 trials at about 10 sites. Its white-mold signal (10 trials ≥ DIX 20) comes from three sites (Hancock WI, Entrican MI, Oakes ND), and two Michigan trials carry most of the slope's leverage (96% of the leverage sits in the ≥ 20 trials).
- One soybean trial (2021 WI Hancock, DIX 31.6, −6.5% benefit) has a leave-trial-out z² of 12.5.
- Soybean's posterior program-slope SD depends on the prior: median 0.095, 0.059 with the scale halved and 0.113 doubled. The posterior-vs-REML agreement check was overridden because REML sits at the boundary.
- Alfalfa has 13 trials. Its high class has 4 environments, and it was published despite failing its own calibration gate (Q9).

**Consequence.** Soybean's program-specific numbers are mostly prior and θ. The default class's representative severity depends on 2 trials. These are reasons for caution, not errors.

**Recommendation.**
- Present soybean as one shared response with program differences in disease control only, until there are more trials.
- Don't rank or headline thin programs.
- For alfalfa, since nothing pays in any class, say so plainly and show no probabilities finer than "<5%".
- Consider a site random effect once more sites exist (it is estimated at 0 now).

#### I7. A large regional difference in corn is left out without any caveat

**Evidence.** Region × slope has ΔAIC −28 (North 0.28, South 0.13 in the published form's terms), but a weak leave-trial-out gain (14 ± 10).

**Consequence.** Southern growers may be told a benefit at high pressure about twice what the southern trials show, or the difference may be a rating-timing artefact (Q7). Either way the pooled answer hides material uncertainty.

**Recommendation.** Until the trial teams answer, add the regional spread to the field-level variance for corn, or show a caveat for southern states.

### Minor

- **M1. Normal tails.** With an uncertain field SD the predictive is a scale mixture of normals. The normal closed form understates small chances about 2.5-fold for soybean (bayes.md; documented). A Student-t closed form fitted to the posterior predictive (Q8e) is cheap and keeps D9.
- **M2. The posterior-vs-REML agreement check is ill-posed at the boundary.** When REML puts a component at 0, a disagreement is expected and the override becomes routine. Replace the check with posterior predictive checks (C1's coverage check) and a prior-sensitivity limit.
- **M3. Response scale and the yield input.** T/C − 1 with the delta method is acceptable: the ratio's bias is about CV²/n_C ≈ 0.001, and evaluating at the unit's mean yield is a sound fix for the weight–estimate dependence. The log response ratio would be the more standard, symmetric choice. The bigger issue is Q8f: the benefit is relative to the *untreated* yield, but the input is labelled "absent any disease pressure". At high pressure that overstates the bu/A benefit by the untreated loss, 1/(1 − loss), several percent. Relabel the input as the expected yield without a fungicide.
- **M4. Year and site structure.** Trials are site-years, so year-to-year and site-to-site variation are pooled into one trial effect. That is acceptable for "a field next year". But corn's year effects (2024–25 about 3–4 points above 2019, ΔAIC −7.6) suggest a drift, which the predictive should at least mention.
- **M5. θ's estimator.** The ratio of sums is dominated by high-disease trials (documented), and proportional control is assumed constant across severity. Within the scope of C2 this is fine. The shrinkage on the log scale is sensible.
- **M6. Stale documentation.**
  - `pipeline/README.md`'s publishing tables give soybean's field SD as 0.056/0.0589 and its form as "through the origin", while the published file has the linear form and 0.100. They also give the corn version as fe9e7e8, while `params/corn.json` is a4d4af9.
  - Soybean's report still cites "0.94 … 8.0%" in *What the selection found*.
  - A non-statistician reading the docs to decide trust will be misled. Regenerate or date-stamp these sections.
- **M7. Moderation details.** The means-only units' error df is imputed as a lower bound, and the moderated-variance machinery (limma's squeezeVar with a trend) looks right. The prior df (about 3) means little shrinkage, which is fine.

## What I checked and found correct

- **REML core.** I exported corn's rows, the published design and V₀ and refitted in metafor 5.2.1 (`rma.mv`, GEN structure with ρ = 0, trial and row intercepts). Both fits give: intercept 0.0140 (SE 0.0081), severity level 0.0099 (0.0110), disease difference 0.2049 (0.0240); program SDs 0.0052 / 0.0373, trial SD 0.0377, residual SD 0.0170, field SD 0.0414. Identical to fit.json. The oracle tests (`tests/test_fit_meta.py`) pass.
- **The API end to end.** For Veltyma at corn's moderate class (S = 10.7, θ = 0.4513, 180 bu × $5, cost $22.70 + $10), by hand from params/corn.json: x = (1, 0.8823, 0.0580); mean 0.04069; SE 0.00477; net +$3.92; 95% interval −$4.50 to +$12.33; chance 0.541. The API returns the same numbers.
- **The posterior predictive variance.** xᵀCx + E[field SD²] is the exact predictive variance by the law of total variance. The publish step's root-mean-square field SD is correct.
- **The sampling covariance.** V₀ at unit scale (Var = s²(1/n_T + 1/n_C), Cov = s²/n_C) is correct for rows sharing one check. The eigen-rotation in `meta.py` is exact.
- **The leave-trial-out score.** The cluster-deletion identity in `response.loto` is correct, given fixed variance components.

I found no coding errors on the paths I traced. The problems above are modelling choices.

## Reference

Paul, P. A., Madden, L. V., Bradley, C. A., et al. (2011). Meta-analysis of yield response of hybrid field corn to foliar fungicides in the U.S. Corn Belt. *Phytopathology* 101:1122–1132. Random-effects meta-analysis; probability of not offsetting costs from the predictive distribution; separate results for < 5% and ≥ 5% severity.

## Reproduction

Scripts (scratch, not in the repo), run from the repo root with `PYTHONPATH=. uv run python …`:
- `api_check.py`: the hand calculation against `service.calculate`;
- `exp_corn.py`: the published fit, the covariate swap (E1), the fits by severity band, leave-trial-out z² by class;
- `exp_corn2.py`: chances with the band SDs;
- `exp_class.py`: class mixtures and θ's contribution in corn;
- `soy.py`, `soy_theta.py`: soybean's z² by class, the fits by band, a site effect, θ's contribution;
- `export_r.py` + `het.R`: the metafor refit.
