# Pipeline log

The dated record of the yield-response fits, the publishing runs and the validation, as written at the time (moved here from `pipeline/README.md` on 2026-12-14; the text is unchanged, the headings one level up). Each section describes the pipeline and the numbers as they stood on its date: later sections, `docs/methods.md` and the current `pipeline/README.md` supersede it where they differ (for instance, corn has had no means-only trials since 2026-12-14, and the published files are now corn `2026-12-14-25c71e7`, soybean `2026-12-12-fd79ded` and alfalfa `2026-12-13-3350647`).

- The models in use and why: `docs/methods.md`.
- Decisions (D#): `docs/decisions.md`.
- How to run the pipeline today: `pipeline/README.md`.

"Above" and "below" refer to this file; the current reports are in `pipeline/build/<crop>/` (`report.md`, `publish.md`, `bayes.md`, `validation.md`, `efficacy.md`).

## What the first fits showed (2026-12-11)

- **Soybean.** The intercept is about 0: the legacy 7% came from leaving out the zero-disease trials. The within-trial slope (1.49) is steeper than the between-trial slope (0.52), and two Michigan trials above DIX 40 drive it (L28, D15).
- **Alfalfa.** Pooling removes the odd signs (L25). No program pays at the app's defaults (L26).
- **Corn, the hard case (L30).**
  - The intercept carries about 90–98% of every program's benefit at the presets.
  - Four cheap programs pay at any severity.
  - Every chance to break even is 41–56%.

  Two reasons:
  1. The model's field SD (0.088) is mostly plot noise. A meta-analytic model with each row's known sampling error, and the error shared by rows compared with one check, gives a true field-to-field SD of 0.047–0.049, with no residual heterogeneity at all.
  2. The response is a step, not a line. About 0.5% benefit under 1% untreated severity; a flat 3–4% from 1% to 50%; the over-50% class is unresolved. Smooth curves and an intercept pinned to 0 fit worse.

## The meta-analytic refit (2026-12-12, D16 step 1)

Every crop's published model is now `meta.py`; D14's unweighted fit is in each report's Sensitivity section and fit.json's `model.alternatives`. Same rows, programs, exclusions and D15 calls. On the same rows and fixed terms the meta-analytic REML criterion is lower than D14's by 1016 (corn), 87 (soybean) and 143 (alfalfa).

| | Corn D14 → D16 | Soybean D14 → D16 | Alfalfa D14 → D16 |
| --- | --- | --- | --- |
| Intercept | 0.028 → 0.011 | −0.023 → −0.030 | −0.024 → −0.031 |
| Disease slope | 0.148 → 0.135 | 1.41 → 0.94 | 0.0054 → 0.0038 (per % defoliation) |
| Trial SD | 0.071 → 0.031 | 0.114 → 0.056 | 0.039 → 0.042 |
| Residual SD | 0.053 → 0.014 (heterogeneity only) | 0.079 → 0 (boundary) | 0.081 → 0.023 |
| Field SD | 0.088 → 0.034 | 0.139 → 0.056 | 0.090 → 0.048 |
| A row's sampling SD (median) | 0.045 | 0.072 | 0.063 |

- **Corn.** The intercept falls by more than half; at the presets (1%, 5%) no program is expected to pay and the chance to break even is 0.13–0.43 (D14: 0.41–0.56 for every program, four cheap programs paying on the intercept alone). Four programs (Delaro Complete, Proline, Xyway LFR, Xyway LFR fb Topguard EQ) pay nowhere over 0–50%.
- **Soybean.** The slope falls from 1.41 to 0.94 (the precise trials weigh more; the pooled-CV sensitivity fit gives 1.23) and the programs share it. The intercept is slightly negative (−3%, interval −6% to 0); Cobra R1, Endura at Sporecaster and fluazinam R1 fb Miravis Neo R3 have their own intercept's interval below 0. At the defaults only Cobra R1 is expected to pay, at DIX 30 (D14: Cobra R1 at both presets and Cobra V4/V5 at DIX 30); the chances to break even spread out (0.0001–0.72, D14: 0.07–0.70).
- **Alfalfa.** Still no program pays at the defaults (L26), now with a chance to break even under 0.5%; at the most favourable observed inputs and 2 t/A × $300/t Priaxor, Headline and Quadris pay, Aproach does not (D14: all four). The suspect check plot (DI32) barely matters now: it inflates its unit's MSE, which takes its weight.
- **`explore/corn_meta.py` had a bug:** its unit label was NaN wherever experiment or hybrid was missing, so most rows lost their shared-check covariance. Its L30 numbers (field SD 0.047–0.049, residual 0) were from that version. Rerun with the core's V₀ (2026-12-12): weighted mean benefit by untreated severity class < 1%: 0.1% ± 0.9; 1–5%: 1.3% ± 0.6; 5–10%: 2.8% ± 0.8; 10–20%: 2.1% ± 0.9; 20–50%: 3.9% ± 0.7; > 50%: 1.4% ± 1.1. The step is smaller and more gradual than first read. D14's linear form in disease_diff still has the best AIC of the shapes it compares.

## Shape, weights, moderators and pressure classes (2026-12-12, D16 step 2)

Each crop's `study` (`response.study`; report sections *Weights*, *Response form*, *Moderators*, *What the selection found*, *Pressure classes*; fit.json `model.form`, `model.weights`, `model.moderators`, `pressure_classes`, `programs[].observed_ranges`, contract in `report.py`).

**Criteria, fixed before the comparison.** Forms: the leave-trial-out log predictive density (`response.loto`, exact given the variance components) first; forms within 2 paired SE of the best are tied, tied forms more than 4 ML AIC units above the lowest drop out, and of the rest the fewest fixed parameters wins (the AIC step was added after corn's origin form came within 2 SE while 14 AIC units worse). Moderators: adopted only if a grower could supply it, the leave-trial-out score improves by ≥ 2 SE and ML AIC by ≥ 4; never year as a fixed term (a grower can't say what year is coming; year is a random effect since D22).

**Weights: moderated MSEs**, one rule for all crops. Prior CV 0.061 / 0.082 / 0.092 and prior df 3.1 / 3.0 / 2.5 (corn / soybean / alfalfa): the trials' true variances differ a lot, so each unit keeps most of its own MSE. Against the units' own MSEs: corn +2.2 ± 2.5 log score and 3.9 AIC better, alfalfa +3.1 ± 1.9 and 5.7 better, soybean −1.9 ± 0.9 and 3.4 worse (slope 0.949 vs 0.943). The pooled CV is far worse everywhere (corn −342 log score, soybean −29, alfalfa −19). **Soybean's 0.94 → 1.23** under the pooled CV: the trials' CV rises with white mold (r = 0.63 between log CV and DIX); the two Michigan trials above DIX 40 (CV 0.38, 0.19; median 0.09) carry 3% of the weight with their own MSEs and 15% with the pooled CV, and they have the largest benefits.

**Forms** (leave-trial-out difference from the current form ± paired SE; ΔAIC):

| | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Linear in disease difference (current) | chosen | 0; 0 | chosen |
| Through the origin | −9.9 ± 5.2; +14.4 | −2.1 ± 1.9; +0.5: **chosen** (tie, simpler) | −12.4 ± 4.9; +19.6 |
| Hinge (levels off; knot profiled) | +1.4 ± 2.4; +0.2 (knot at the largest tried: no levelling) | +0.1 ± 1.9; +2.1 | −0.2 ± 0.4; +2.6 |
| Monotone step in untreated severity | −44 ± 30; +99 (classes 1/5/20%; from 1/5/10/20/50% the 10% and 50% cuts merge) | −56 ± 21; +118 | −6.3 ± 4.5; +8.3 (the 15% cut merges) |
| Step + disease difference | −3.4 ± 2.2; +4.0 | −0.3 ± 1.7; −1.9 | −1.4 ± 0.5; 0.0 |

The step L30 saw in the trials' mean benefits is not the better model: the disease difference carries the within-trial contrast between programs (a program that controls more disease yields more in the same trial), which a step on the trial's untreated severity cannot. Corn and alfalfa stay linear; soybean goes through the origin (published in the linear form's terms with b0 fixed at 0: slope 0.925, SE 0.078; the linear form's −3% intercept would mean a loss from any spray without white mold).

**Corn's over-50% trials** (16): not one thing: northern corn leaf blight in Ontario, southern rust in Mississippi and Kentucky, gray leaf spot in Michigan, five means-only trials. The linear form predicts their mean benefit without bias on average, but four trials miss by 9–24 points (two to four times the model's uncertainty). No data error a rule could catch.

**Moderators.** Corn: disease (intercept, or intercept and slope), region (South: AL, AR, KY, LA, MS, NC, TN, TX, VA), foliar timing, trial type, data level, year. None adopted. The strongest is **region × slope**: slope 0.20 in the North, 0.05 in the South, ΔAIC −28, robust in AIC to dropping the means-only, southern-rust, over-50% or four high-severity southern trials, but its leave-trial-out gain is 13 ± 13. It would cut a southern grower's high-pressure benefit to about a third, against the extension view that fungicides pay under heavy southern rust; a rating-timing artefact is as likely as biology. For the project lead and trial teams. Timing (VT–R1 best by 0.5–1.5 points, ΔAIC −6) has no out-of-sample gain. Soybean (state, year) and alfalfa (cut, year): nothing.

**Pressure classes** (Q6, provisional), each represented by its environments' mean untreated severity (so a linear form's class prediction is the average over the class's trials):

| Crop | Classes (environments; representative) |
| --- | --- |
| Corn (% leaf area) | none or trace < 1% (25 trials; 0.4), low 1–5% (62; 2.7), moderate 5–20% (69; 10.7), high ≥ 20% (59; 41.5) |
| Soybean (DIX) | none or trace < 5 (12; 0.6), low 5–20 (3, thin; 12.2), moderate or high ≥ 20 (10; 40.1, median 31.6: the two Michigan trials) |
| Alfalfa (% defoliation, per trial × cut × interval) | low < 5% (25; 1.5), moderate 5–15% (14; 7.5), high ≥ 15% (4, thin, 40-day cuttings only; 25) |

At the app's defaults: corn, no program pays below 20% and 11 of 17 are expected to pay in the high class (chance to break even 0.13–0.42 below 5%, 0.17–0.45 at moderate, 0.35–0.67 at high; unweighted, the 5–50% trials beat their leave-trial-out predictions by about 3 points: the noisier trials there show larger benefits than the precise ones the fit follows, so these classes' predictions may be low); soybean, Cobra R1 pays from the low class and Cobra V4/V5 and Endura R3 at moderate or high; alfalfa, nothing pays at 1 t × $150 in any class (at 2 t × $300 Priaxor reaches break-even in the high class).

## Calibration, weights and shape revisited (2026-12-12)

**Why.** The published corn model (linear in the disease difference, weights at each row's own means) said no program pays below 20% severity. Its predictions had never been checked against the trials: by pressure class (each trial once) the observed mean benefit was 0.7 / 2.0 / 5.2 / 5.7% (none or trace / low / moderate / high), the model's 1.1 / 1.2 / 1.7 / 3.5%. Two causes, both found by the check now in the core.

**The calibration check** (`response.calibration`, `CALIBRATION_RULE`; fit.json `model.calibration`, report section *Calibration of the published form*): per pressure class, the mean over the class's environments of observed − predicted benefit, the prediction being what the API gives for each row (its program's coefficients and θ at the row's own untreated severity), with the SD of the environments' gaps / √environments as SE. A class fails when |gap| > 2 SE and > 1 point; a form fails when a class with ≥ 5 environments fails or the joint χ² of the classes has p < 0.05. Finer bins and crop units per acre (predictions × each row's check yield) are reported beside it. `plausibility` adds, per class at the default inputs, how many programs pay and the predicted against the observed benefit. **Publishing refuses a fit that fails it** (`--allow-miscalibration` overrides and records the check as flagged).

**Weights (the main cause).** With the delta method at each row's own means the weight is a function of the estimate: a check lowered by disease raises both the benefit (T / C − 1) and its variance (through C² and T / C). In corn the trials' mean benefit correlated with their log sampling SD at 0.43 (moderate class: least precise third 9.8%, at 161 bu/A; most precise third 1.9%, at 214 bu/A), and the GLS weights in the moderate class put the noisiest high-loss trials at 1/20 of the precise ones (some negative, through T/C in the shared-check covariance). Evaluated at the unit's mean yield (`prepare.SCALE = "unit"`) the weight is the same for every row of a unit; the correlation falls to 0.27. The likelihood prefers the estimate-dependent weights (corn ML AIC 120 lower, soybean 63, alfalfa 9) because they explain the large benefits as noise: V₀ built from y is not data, so neither AIC nor the leave-trial-out score can judge this choice; calibration can. Calibration p of the linear form (`weights_table`, report section *Weights*):

| | own MSE | pooled CV | moderated, row's means (before) | moderated, unit's mean (now) |
| --- | --- | --- | --- | --- |
| Corn | 0.10 | 0.046 (fails) | 0.013 (fails: moderate +3.5 ± 1.3, high +2.2 ± 1.1) | 0.10 |
| Soybean | 0.83 | 0.76 | 0.06 | 0.83 |
| Alfalfa | 0.04 (fails) | 0.02 (fails) | 0.08 (fails: moderate +5.1 ± 2.3) | 0.03 (fails, below) |

The pooled CV calibrates the moderate class too but overstates the field SD (corn 0.067) and over-predicts high-yield trials in bu/A (moderate class, upper yield half: 11.2 predicted vs 5.2 bu/A observed). **Yield as a moderator** (the log of the unit's mean yield, which the app could evaluate from the grower's yield): with the unit-scale weights it explains nothing (corn −0.012 ± 0.017 per log unit, ΔAIC +1.5; soybean −0.15 ± 0.10, ΔAIC −0.5); under equal weights it is −0.10 but over-corrects the low class (+5 / −4 bu/A by yield half). The check yield is partly the disease's own effect, and the app's yield is "absent disease", so it is not adopted.

**Shape.** New forms: a severity level min(S, k) / k beside the disease difference (the trials gain about 2–3% once disease is present at all, whatever the program's control), a saturating disease difference c · tanh(d / c), and both; constants profiled by ML (−2 log L) and held fixed (in the fit, the Bayesian model and the API, `Term.cap`, `Term.saturation`; their uncertainty is not in the coefficients' covariance). **Selection** (`RULE`): calibration first; a form through the origin is eligible only if it beats the linear form by 2 paired SE (it removes the intercept's uncertainty from every interval); then the leave-trial-out score with 2-SE ties, AIC within 4, calibration χ² within 2 of the best, fewest parameters. The calibration steps were added after the corn finding; the forms were then re-run under them.

| Corn (unit-scale weights) | fixed (+ constants) | ΔAIC vs linear | LOTO vs linear | calibration by class (gap ± SE, points) | p |
| --- | --- | --- | --- | --- | --- |
| linear | 2 | 0 | 0 | −1.6 ± 0.9, −0.4 ± 0.6, +2.3 ± 1.3, +0.9 ± 1.1 | 0.10 |
| through the origin | 1 | +38 | −22.7 ± 6.7 | +0.7, +1.8, +4.5, +2.8 (fails) | < 0.001 |
| step 1/5/20% + disease difference | 5 | +4.2 | −3.2 ± 2.7 | −0.6, −0.1, +1.9, +0.7 | 0.57 |
| severity level (knot 2.5%) + disease difference | 3 + 1 | +1.2 | +0.6 ± 1.2 | −0.2, −0.4, +2.0, +0.7 | 0.53 |
| saturating disease difference (0.3) | 2 + 1 | −4.0 | +4.5 ± 7.2 | −1.4, −0.2, +2.3, +0.5 | 0.21 |
| **both (knot 2.5%, saturation 0.5): chosen** | 3 + 2 | −1.9 | +4.1 ± 4.2 | −0.2, −0.3, +2.1, +0.5 | 0.58 |

Soybean: the linear form is chosen (calibrated, p 0.83; the origin form ties on the leave-trial-out score, +0.4 ± 0.7, so it is not eligible). Alfalfa: no form passes (linear: low class −1.9 ± 0.9 points, moderate +3.5 ± 2.3; p 0.03); only the step forms do (step at 5/15% + defoliation, p 0.06), which the API's alfalfa form can't carry, so alfalfa stays linear and is published by override (no program pays in any class under either form).

**Corn now** (published, default yield 180 bu/A, $5, legacy costs; median program): none or trace 0.9% (0 of 19 pay), low 2.5% (4 pay), moderate 3.0% (11 pay), high 5.0% (17 pay); median break-even 3.2% ($28.9 / $900). The moderate class's observed trial mean (5.2%) is inflated by a few low-yield trials (2025 AL Escambia, 39 bu/A, +83%; 2025 NC Rowan, 78 bu/A, +20%; 2020 MO Boone, 113 bu/A, +23%); its median is 3.4%, and in bu/A at the trials' own yields the model predicts 6.0 against 6.6 observed. Field SD 0.042 (was 0.034).

## Admissibility first: smooth, realistic forms (2026-12-12, later the same day)

**The governing principle (the maintainer).** These are biological and economic systems. The yield response the calculator uses must be realistic and smooth across every input's whole domain. A form is admissible only if it is plausible a priori; metrics (calibration, leave-trial-out score, AIC) then choose among admissible forms, never the other way round. A model with the best metric that draws a kink, a dogleg or an implausible shape in the app is wrong. An admissible yield-benefit form, as a function of untreated severity (and of the program's θ), is:

- smooth (a continuous first derivative: no hinges, caps, knots or steps);
- monotone non-decreasing in severity for a program that controls the disease;
- near 0 without disease, up to the intercept's uncertainty (an intercept is allowed; its estimate is reported);
- bounded, saturating, or at most linear (no curvature that accelerates beyond the data);
- sensible when extrapolated to the inputs' range limits. The same holds for every other input the form uses.

**Why.** The form chosen by the calibration revisit (above) capped its severity level: b0 + b_s · min(S, 2.5) / 2.5 + b1 · 0.5 · tanh(d / 0.5). In the app's what-if chart that is a dogleg at 2.5% (a steep ramp, then a near-straight line, tanh at 0.5 being almost linear over the data).

**What changed.**
- `response.ADMISSIBILITY` and `RULE`: 0. admissibility, 1. calibration, 2. leave-trial-out score with 2-SE ties, AIC within 4, calibration χ² within 2, 3. fewest parameters. Hinges, caps and steps are out a priori (kept in the tables as references). A form whose fit fails the realism check is out too.
- Constants come from grids stated in advance (`corn.SATURATIONS`, `LEVEL_KS`, `DAMAGE_KS`; the same for soybean; alfalfa's on defoliation). Each is profiled by ML among the values whose fit is realistic (`profile_smooth`). They are held fixed, and their uncertainty is not in the coefficients' covariance.
- Candidates:
  - a saturating disease difference, c · tanh(d / c);
  - the disease averted on a log damage scale, k · [log(1 + S/k) − log(1 + θS/k)] (each point of severity costs less yield the more disease there is; bounded by k · log(1/θ));
  - a smooth severity level beside the disease difference, linear or saturating: 1 − exp(−S/k), S/(S + k) or k · log(1 + S/k).
- The API carries these as a `Transform` on a term (`cpn_roi.params`: kinds `exp`, `hyperbolic`, `log`; with a control the term is g(S) − g(θS), which for no transform is the old (1 − θ) · S). `Term.cap` is gone.
- **Realism checks** (`checks.realism`, `REALISM_RULE`). Every program is swept over every input's published range (401 points; other inputs at their defaults, at each pressure class, at each value of a discrete input), as the API evaluates it. Checks:
  1. *smooth*: over any 5% of the range the slope changes by at most 2 × the curve's mean slope (`kink_index`);
  2. *monotone* in severity (θ < 1);
  3. *0 at 0*: within its interval, family-wise 95% over the crop's programs (Bonferroni). This threshold was set after seeing corn's per-program z of 2.2–2.6 at the per-program 95% level, with 19 programs;
  4. *bounded by the data*: the program's own largest observed benefit within its observed range, the crop's beyond it. This is about a program's data, not the form's shape, so it gates publishing but not the choice of form;
  5. *intervals never collapse* (SE ≥ 0.0001, and outside a program's range at least half its smallest SE inside).

  These checks are part of the form comparison (columns `admissible`, `why_not`, `realism_violations`, `beyond_data`, `max_kink`), of each report (*Realism of the published form*) and of the publish step (`--allow-unrealistic` overrides it, and the check is recorded as flagged). The old corn form has a kink index of 5–11 for every program (limit 2).

**Is "transforming severity" the answer?** In effect that is what the smooth level does: the chosen corn form adds 1 − exp(−S/5), a concave transform of untreated severity, beside the disease the program controls. The form was already non-linear in S. Severity's skewed distribution is not itself a problem for the regression (nothing assumes the predictor is normal). Leverage is the question: do the few high-severity trials set the curve? (`response.leverage`, report section *Leverage of the high-severity trials*.)
- Corn's 16 trials over 50% are 8% of the rows and 17% of the fixed effects' leverage. Without them the common curve moves by under 0.003 anywhere (at 41.5%: 0.059 → 0.060).
- Corn's 58 trials over 20% are 28% of the rows and 48% of the leverage. Without them: 0.014–0.067 instead of 0.017–0.064 between 1% and 50%.
- Soybean is different. Its 10 trials over DIX 20 carry 96% of the leverage, the only white mold there is: the slope rests on them, and without the two Michigan trials over DIX 40 the benefit at DIX 40 falls from 0.159 to 0.131 (D15, L28).
- √S was not tried: its infinite slope at 0 would make the curve jump at trace disease. log(1 + S/k), S/(S + k) and 1 − exp(−S/k) all have a finite slope at 0.

**Corn: the form comparison** (unit-scale weights; Δ vs linear):

| Form | fixed (+ constants) | admissible | max kink | calibration p | LOTO vs linear | ΔAIC |
| --- | --- | --- | --- | --- | --- | --- |
| linear | 2 | no: benefit at 0 is 2.1–2.7%, z up to 5.1 (17 programs) | 0 | 0.10 | 0 | 0 |
| through the origin | 1 | no: interval collapses at 0 | 0 | < 0.001 | −22.7 ± 6.7 | +38.2 |
| saturating d (no c gives a realistic fit: benefit at 0 not 0) | — | — | — | — | — | — |
| log damage scale (none realistic) | — | — | — | — | — | — |
| **1 − exp(−S/5) + d saturating at 0.3: chosen** | 3 + 2 | yes | 1.43 | 0.48 | +3.7 ± 7.7 | −0.8 |
| S/(S + 5) + d saturating at 0.3 | 3 + 2 | yes | 1.82 | 0.39 | +3.4 ± 7.7 | −0.4 |
| hinge (knot at the grid's edge), steps at 1/5/20% | 3–5 | no, a priori (a corner, steps; the steps' fits kink at 59–81) | | 0.11–0.57 | | |
| min(S, 2.5)/2.5 + d saturating at 0.5 (published before) | 3 + 2 | no (a cap) | 11.3 | 0.58 | +4.1 ± 4.2 | −1.9 |

The k grid was 1, 2.5, 5, 10, 20, 40% for each smooth level. k ≤ 2.5 kinks (index 3.5–7.5, the cap again in smooth dress). k ≥ 7.5 leaves the intercept at 1.6–2.1%, which fails *0 at 0* for 3–16 programs. The saturating constant was ML-profiled at 0.3 (−2 log L: 0.1 −5364.8, 0.2 −5382.3, 0.3 −5386.9, 0.5 −5386.5, 1 −5383.2, 2 −5381.5): an interior optimum, a real but mild levelling off. The log damage scale fits much worse than linear at every k (−2 log L −5335 to −5372 against −5381): the data do not show diminishing returns per point of severity; they show a benefit that appears quickly once disease is present at all.

Calibration by class (observed − predicted, points; none or trace / low / moderate / high):
- linear: −1.6 ± 0.9, −0.4 ± 0.6, +2.3 ± 1.3, +0.9 ± 1.1;
- the capped form: −0.2, −0.3, +2.1, +0.5;
- **chosen: −0.8 ± 0.9, −0.0 ± 0.6, +2.1 ± 1.3, +0.2 ± 1.1 (p 0.48)**, predicted 1.6 / 2.0 / 3.1 / 5.5% against observed 0.7 / 2.0 / 5.2 / 5.7%.

The moderate class's gap is the same in every form: the few low-yield trials (above), not the shape.

**Soybean.** Every smooth candidate is admissible but none beats linear. The saturating constant goes to 1, effectively linear over DIX 0–40 (leave-trial-out +0.1 ± 0.5, ΔAIC +1.8). The smooth levels go to k = 40, the grid's edge (−0.9 to −1.0 on the leave-trial-out score, ΔAIC +3.8 to +5.8). The log damage scale fits far worse (−14.9 ± 6.0, ΔAIC +31.7). **The linear form is chosen** (calibration p 0.82). Its one realism finding is about the data: Cobra @ R1's trials (up to DIX 33) never showed more than 6.0%, while the shared slope predicts 12.0% at DIX 33. It is published by `--allow-unrealistic`, recorded.

**Alfalfa.** The linear form is admissible and realistic but uncalibrated (p 0.03). Of the smooth candidates, defoliation + 1 − exp(−S/20) (k at its grid's edge) passes calibration at p 0.056, with no likelihood gain (−2 log L 0.3 lower for one more coefficient, ΔAIC +3.7) and a leave-trial-out score 1.0 ± 0.7 worse. The rule would choose it. Alfalfa's pipeline publishes a fixed design (`alfalfa.design_matrix`, the Bayesian fit's and the publish step's alfalfa terms), so it stays linear, by `--allow-miscalibration` as before. No program pays in any class either way. A decision for the maintainer (Q9).

## Precision and disease pressure (2026-12-12)

The question: does plot precision vary with disease pressure (moderate disease spottier, very low or very high uniform)? If plot CV varies with untreated severity, inverse-variance weights down-weight some pressures and bias the response's shape. `response.precision` (report section *Precision and disease pressure*; fit.json `model.precision`) reports, per class:
- the units' own plot CV (√MSE / the unit's mean yield);
- the moderation's mean change of log CV²;
- each class's share of the weight (GLS weights of a common mean) against its share of the environments.

It also fits a smooth trend of CV in log(1 + S) with its SE and an F test. **The fix, one rule for all crops:** the moderation's prior CV follows that smooth trend (limma-trend: a natural spline, 3 columns, `prepare.Trend`) when its F test against one constant CV has p < 0.05; otherwise one CV.

| | CV by class (median; pooled by df) | trend F p | weight share vs environment share, by class | moderation's log change by class |
| --- | --- | --- | --- | --- |
| Corn | 0.067 / 0.069 / 0.066 / 0.062; 0.080 / 0.084 / 0.103 / 0.076 | 0.999 (flat 0.059–0.060 at 0–40%) | 0.11 vs 0.12, 0.29 vs 0.29, 0.31 vs 0.32, 0.28 vs 0.27 | −0.05, +0.04, +0.01, 0.00 |
| Soybean | 0.073 / 0.113 / 0.102; 0.110 / 0.098 / 0.149 | **0.020**: CV 0.079 ± 0.011 at DIX 0, 0.057 ± 0.010 at 5, 0.077 ± 0.010 at 20, 0.109 ± 0.014 at 40 | 0.50 vs 0.48, 0.12 vs 0.12, 0.38 vs 0.40 (sampling covariance alone: 0.63, 0.11, 0.26) | +0.07, −0.04, −0.03 |
| Alfalfa | 0.110 / 0.101 / 0.086; 0.124 / 0.113 / 0.083 | 0.19 | 0.54 vs 0.58, 0.37 vs 0.33, 0.09 vs 0.09 | −0.08, +0.22, +0.05 |

- **Corn:** no relationship. The moderate class's pooled CV is high because of a few noisy, low-yield trials, not because moderate pressure is noisier (its median CV is the crop's). Weight shares equal trial shares.
- **Soybean** confirms the earlier finding (log CV against log(1 + DIX): r = 0.34 at the unit's mean yield; 0.63 was at each row's own means). The trend is adopted. Its effect is negligible: the slope moves 1.220 → 1.210, the class predictions by under 0.1 point, calibration p 0.55 both ways. The trials' heterogeneity, not their plot noise, dominates the weights: by sampling covariance alone the heavy white-mold trials would carry 26% of the weight against 40% of the trials, but in the fitted model they carry 38%.
- **Alfalfa:** no significant trend. The moderation raises the moderate class's variances (+0.22 in log CV²), but its weight share is still above its share of environments (0.37 vs 0.33). Its under-prediction is not a weighting artefact.
- **Does the moderation itself bias this?** Shrinking toward one prior moves each class's mean log variance by at most ±0.08 except alfalfa's moderate class (above), and the classes' weight shares stay within 0.04 of their environment shares (corn, soybean) and 0.04 (alfalfa).

## Published 2026-12-13, after the maintainer's decisions on review C (D24; from commit `4ab7dc9`)

The current files: corn `2026-12-13-a5c24eb`, soybean `2026-12-12-fd79ded`, alfalfa `2026-12-13-3350647`.

- **Alfalfa** was refitted without the RFQ term (D24) and republished with `--allow-miscalibration`, as before (calibration p 0.020). The common intercept's SE is 0.023 (0.055 with the term, in the report's sensitivity fit); 255 rows, 13 trials. Field SD by class 0.038 / 0.053 / 0.082, 1.01 / 0.97 / 1.10 × REML's; posterior vs REML max |z| 0.46. At the defaults no program pays in any class: Headline at moderate −$15.73 [−23.42, −8.04] (before −$15.74 [−27.46, −4.01]); the best chance by class 0.00 / 0.04 / 0.31. One check is newly flagged (not a gate): the field variance's closed form is off the posterior by up to 4.6% in variance (limit 2%), 1.2% in SD or less at the classes. The file carries `provenance.caution` (11 of the 13 trials at one research station).
- **Corn and soybean** were republished from the same fit.json for their inputs alone (`publish.inputs`): the yield is described as the yield without a fungicide (Q8f), and soybean's default yield is 55 bu/acre (Q8b). Corn's numbers are unchanged. Soybean's model is unchanged; at the new default 0 / 1 / 6 of 8 programs are expected to pay by class (0 / 1 / 5 at 40 bu/acre), Endura @ R3 +$76.62 [+3.49, +149.76], chance 0.73.
- **Validation rerun:** corn fails C3 and C4 as before; soybean passes; alfalfa fails C3 and C5 (before: C2 and C3): its 95% intervals cover 0.975 (inside the 0.90–0.98 band now that the RFQ term no longer widens them), and the year test fails narrowly (p 0.049, 2014's 4 rows at z 3.4).

## Published 2026-12-13, under the prior on the groupings' total SD (D23, review C; from commit `f06db95`)

The files before those. Same fit.json as the versions before them (no REML refit): only the Bayesian model's prior on the groupings changed (below, *The prior on the groupings' total SD*).

| | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Version (before) | 2026-12-13-514e566 (2026-12-13-a79fe8d) | 2026-12-12-cb8a73b (2026-12-12-ff9df34) | 2026-12-12-36599e0 (2026-12-12-7412c38) |
| Field SD by class, before → now | 0.012 / 0.021 / 0.036 / 0.070 → 0.010 / 0.018 / 0.032 / 0.065 | 0.010 / 0.076 / 0.185 → 0.006 / 0.048 / 0.124 | 0.057 / 0.084 / 0.131 → 0.039 / 0.055 / 0.085 |
| Published / REML field SD by class, before → now | 1.23 / 1.17 / 1.13 / 1.10 → 1.06 / 1.03 / 1.02 / 1.03 | 3.54 / 1.92 / 1.59 → 1.97 (0.0056 vs 0.0028, inside the 0.005 floor) / 1.20 / 1.06 | 1.52 / 1.45 / 1.57 → 1.04 / 0.95 / 1.02 |
| Field-SD gate | passed | passed | passed |
| Calibration | passed | passed | **failed** (p 0.018): `--allow-miscalibration` (Q9, as before) |
| Posterior vs REML, max abs. z | 0.43 (Xyway LFR fb Lucento's slope): passed, no override | 0.30: passed, no override (was 0.51 with `--allow-disagreement`) | 0.25 |
| Sampler | R-hat ≤ 1.004, ESS ≥ 609, no divergences | ≤ 1.005, ≥ 1258, none | ≤ 1.006, ≥ 1179, none |
| Programs expected to pay by class at the defaults, before → now | 0 / 3 / 14 / 19 → 0 / 2 / 13 / 19 of 19 | 0 / 1 / 5 of 8 priced, unchanged | 0 in every class |
| The first program at the default class, before → now | Quilt Xcel +$18.86 [+3.70, +34.02], chance 0.70 → +$17.96 [+3.64, +32.28], 0.71 | Endura @ R3 +$46.60 [−15.04, +108.24], 0.63 → +$41.73 [−11.46, +94.92], 0.66 | Headline −$14.03 → −$15.74; best chance by class 0.06 / 0.17 / 0.43 → 0.01 / 0.07 / 0.32 |
| Field SD at the default severity, heterogeneity priors × 0.5 / × 1 / × 2 | 0.0320 / 0.0320 / 0.0321 | 0.1214 / 0.1236 / 0.1222 | 0.0506 / 0.0552 / 0.0560 |
| Served numbers, program-SD priors × 0.5 and × 2: largest change in expected net; in chance | $0.42; 0.006 (four near-tied programs swap ranks) | **$4.70**; 0.021 (ranks 4 and 5 swap at × 2: Delaro Complete @ R3, Endura @ R1 fb R3) | $0.16; 0.003 |

- **Corn** moved least, as the review expected: its field SD is down 6 to 14% (the year component is real, its uncertainty is not from the prior's scale), and no chance to break even moved by more than 0.044.
- **Soybean's** intervals on the expected net are 3 to 16% narrower and its chances further from 0.5, since the spread was the priors'. Its program differences still lean on the program-SD prior (R4): the posterior's program slope SD is 0.18 (0.10 and 0.26 with the prior halved and doubled; REML 0.29). The top three programs and the five expected to pay hold under every refit; the parameter file's notes say so. Whether the app should say it is Q15d.
- **Alfalfa:** no program pays under any refit. The heterogeneity prior still matters most here (13 trials: the field SD is 8% lower with the prior halved). The parameter file's notes now say the level rests on one Wisconsin station (11 of 13 trials, 248 of 252 comparisons; R6).
- Corn's program-SD × 2 sensitivity refit had R-hat 1.012, just over the published model's limit of 1.01; sensitivity refits are not gated.

## Published 2026-12-12, after the reviews' fixes (D21; from an uncommitted tree: republish from a commit)

| | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Version | 2026-12-12-0a1ed29 | 2026-12-12-405c2fa | 2026-12-12-fbf6689 |
| Form | b0 + b1 · 10 · [log(1 + S/10) − log(1 + θ S/10)] / 100 (the disease averted on a log damage scale) | linear in (1 − θ) · DIX / 100, program slopes from their own data | linear (alfalfa terms) |
| Programs (thin overall) | 19 (1) | 11 published of 15 fitted (8 priced) | 4 (3) |
| Field SD at S = 0 / the top class (RMS) | 0.010 / 0.068 | 0.006 / 0.13 | 0.035 / 0.10 |
| Calibration | passed (p 0.90) | passed (p 0.27) | **failed** (p 0.03): `--allow-miscalibration` (Q9, as before) |
| Realism | passed (largest kink 1.79) | passed (Cobra @ R1, the earlier override, is no longer published) | passed |
| Posterior vs REML, max abs. z | **0.60**: `--allow-disagreement` (Xyway LFR fb Lucento's slope, 3 trials in the high class: the posterior shrinks it further) | 0.36 | 0.36 |
| Programs expected to pay by class at the defaults (before → now) | 0 / 1 / 11 / 18 → 0 / 0 / 12 / 18 of 19 | 0 / 1 / 6 of 12 priced → 0 / 1 / 5 of 8 | 0 in every class |

## The reviews' fixes (2026-12-12, D21)

The two independent reviews (`docs/reviews/2026-12-12-statistical-review-a.md`, `-b.md`) agreed the fixes below; each report's first section, *What D21 changed*, has the evidence for its crop, and fit.json carries it (`model.d21`, `published`, `negative_controls`, `model.inoculation`).

1. **The covariate the API evaluates** (`published.py`, `yield_model.api_covariates`). Every row's disease term is now (1 − θ_p) · S with the program's pooled θ, not the row's observed check − treated difference (kept as `*_obs`). θ is estimated from the ratings first and plugged in. Review A's 0.205 → 0.077 for corn's old form was mostly the constant field SD: with the field SD a function of severity the slope barely moves (0.197 → 0.176 on the old form). With the new covariate the realism checks admit one corn form, the disease averted on a log damage scale (k = 10, profiled), which also calibrates best (p 0.90; predicted 1.0 / 1.8 / 3.5 / 5.5% against observed 0.7 / 2.0 / 4.1 / 5.7%).
2. **Heterogeneity that grows with disease** (`meta.py`; `SamplingCov.het_z`, `prepare.HET_K = 1`). Every heterogeneity component scales with exp(b · (log(1 + S) − z̄)), b by REML (a location-scale meta-analysis; checked against metafor's `rma(scale = ~ z)`, `tests/test_fit_meta.py`). b = 0.54 (corn), 1.06 (soybean), 0.29 (alfalfa); REML improves by 80–100 units for corn and soybean. Leave-trial-out z² by class (≈ 1 when the predictive's spread is right), before → now: corn 0.47 / 0.67 / 0.69 / 2.01 → 0.96 / 1.26 / 0.89 / 1.10; soybean 0.14 / 0.26 / 2.46 → 0.83 / 1.67 / 1.00. The chance to break even against the trials (leave-trial-out, the predictive of the observed result including plot noise; `response.breakeven_calibration`): corn's none-or-trace class 0.40 predicted vs 0.33 observed → 0.33 vs 0.33; soybean's 0.18 vs 0.07 → 0.14 vs 0.07. Still overstated: corn rows predicted 0.6–0.8 pay about 0.49 (z ≈ −2), and the high class by about 0.09 (z −1.6): skewed benefits, not spread, for the validation to judge.
3. **θ's uncertainty** (`published.fit`: the gradient of the coefficients by refitting the GLS and BLUPs at θ ± h; `cpn_roi.roi`: the delta method). θ's clustered SE is widened by t_{0.975, k−1} / z_{0.975} for few trials (`theta.SMALL_SAMPLE`). θ is taken as independent of the yield data given it.
4. **Data rules.** (a) The negative-control screen (`prepare.NEGATIVE_RULE`, set before running it): it flags one trial, 2025 AL Escambia (additives +71% over the check, z 6.3; DI38, C26), left out of corn. (b) Inoculated corn trials (`corn.INOCULATION_RULE`): they respond more (intercept and slope shift ΔAIC −23) but the leave-trial-out gain is 10.5 ± 7.6, under 2 SE, so the term is not adopted; the fit without the 31 inoculated trials is the sensitivity in the report.
5. **Soybean programs** (`soybean.PROGRAM_RULE`): published only with at least 5 trials at DIX 20 or more (D14's minimum; set after seeing review B's counts for five programs, recorded). Cobra @ R1, Endura @ R1, Endura @ R2 and fluazinam @ R1 fb R3 stay in the fit, not published. With the API's covariate the programs' own yield data now separate them (program slope SD 0.29, REML), and every published program's prediction in the heavy class is within 1.2 SE of its own trials. **Classes as mixtures** for every crop: a class's expected benefit is the mean over its trials' severities and its chance the mean of their tails (`published.class_predictions`, `cpn_roi.roi.class_benefit`); `representative_severity` is now the class's median (its mark on the axis).
6. **Thin flags per class:** a program is flagged when it has under 5 trials in the class used (`data.class_trials`), as well as under 10 overall.
7. **Zero at zero:** corn predicts 0.5–1.5% at the none-or-trace class (SE about 0.45 points) against 0.73% observed (before: 1.4–2.3%); the rule was not loosened.

**Open (for the maintainer and the validation):** corn's program slopes are partially pooled, so a few programs are predicted well above their own heavy-disease trials: Quilt Xcel 6.1% predicted in the high class against 1.1% in its 8 trials (2019–20), Delaro 5.0 vs 1.7 (14), Xyway LFR fb Lucento 5.8 vs −2.5 (3) (in-sample z −2.2 to −2.3); Quilt Xcel (θ 0.47, cheap) ranks first at moderate and high pressure. No rule was set for this after seeing it.

## Validation: leave one year out (`validate.py`, 2026-12-12, D21)

`uv run python -m pipeline.validate [crop ...] [--years 2026]` (about 75 s for all three) → `build/<crop>/validation.md`, `validation.json`, `validation_reliability.png` (if matplotlib is installed). The write-up for the maintainer, with the criteria and the 2026 procedure, is `docs/reviews/2026-12-12-loyo-validation.md`.

- **Frozen:** every rule a fit chose (fit.json's form and constants, `HET_K`, the moderation's CV trend held at the all-data decision by `frozen_trend`, the negative-control screen and D14's minimum via `<crop>.fit_rows`, the class cuts, the soybean program rule, the published programs from `params/`). **Re-estimated per fold:** θ and the REML fit (`<crop>.published_model` on the training years, `gradients=False`; θ's effect is computed here). The REML fit is what is validated, not the posterior.
- **The held-out predictive** is exact for the Gaussian model given the variance components (universal kriging over the held-out rows: the BLUP mean and the Henderson variance, checked to 1e-13 every run, plus the covariance the rows of a year share), plus θ by the delta method through every program's θ, the field variance at the row's severity and the row's V₀. A program missing from the training years gets β and the pooled θ (`basis`).
- **The chance to break even** is scored two ways: with plot noise against the observed results (reliability, Brier skill against the training years' class frequency), and without (the published chance against the chance implied by the held-out residuals once the known plot noise is removed: per class a bias and κ, the true spread over the published; `deconvolve`, `implied_chance`; `posterior_chance` as a check).
- **Criteria** (`CRITERIA`, set before the first run, pinned by `tests/test_validate.py`): C1 class bias, C2 coverage and z², C3 reliability and Brier skill, C4 the published chance, C5 the years' mean residuals; a class judged at ≥ 10 held-out environments.

**Results (2026-12-12):** corn **fails** (C3: chances of 0.6–0.8 paid about 0.52–0.56; C5: χ² 23.3 on 7 df, p 0.0015, an extra between-year SD of about 1.5 points); soybean **passes** (only its none-or-trace class has ≥ 10 held-out trials; the heavy class has 9); alfalfa **fails** (C3, C5 on 2014's two trials). Corn's class means are on target out of sample (within 1.1 points, all |bias| < 1.2 SE); its 95% intervals cover 94%; its ranking is stable (Spearman ≥ 0.92 with the all-years ranking). The open concern above holds out of sample in size, but is the year: Quilt Xcel's and Delaro's high-class trials are all from 2019–20, when every program fell 4–5 points short at high pressure; beyond the year's shared miss they are within 0.2 points. Alfalfa's RFQ term is ill-conditioned (θ_RFQ pools to about 1, so its coefficient swings 0.005 → 0.26 between folds and θ's delta-method variance explodes in the 2016 fold). Not acted on: the published intervals on the expected return leave out the year (2–4× too narrow for corn).

**Diagnostics added 2026-12-13 (review C, R3, R7).** The criteria and the verdict rule are unchanged; these sit beside them in validation.md and validation.json.

- **The year as the unit of the chance's reliability** (`reliability(..., year=)`, `chance_by_year`, `year_gap`, `bins_by_year`). Each reliability bin has a second SE from the spread of the years' gaps, and each year its mean predicted chance beside the share that paid. C3 still judges with the trial-clustered SE (Q15c asks whether the year should be the unit).
- **Which field SD** (`published_field_var`, section 7 of validation.md). The fit of each fold is REML, but the tool serves the published field SD. Every score is repeated with the published field SD in place of the fold's, the fold's means and coefficient covariance kept. This is not a refit of the Bayesian model per fold (a sampler run for every held-out year), which stays the fuller test.

**Rerun on the files published 2026-12-13:** corn **fails** C3 and C4 as before (rows given a chance of 0.7–0.8 paid 0.19 less often, SE 0.059 by trial and 0.071 by year; the low class's published chance 0.34 against 0.20 implied). By year the gap is −0.05 on average (SE 0.04), carried by 2019 (0.44 predicted, 0.28 paid) and 2022 (0.40, 0.21). Soybean **passes**; alfalfa **fails** C2 and C3. The verdicts are the same with the published field SD (published / fold RMS: corn 1.04, soybean 0.99, alfalfa 0.88). With the field SD published before D23, soybean failed C2 (its 95% intervals covered every held-out result) and C3, and corn also failed C4 in the none-or-trace class: the validation would have caught R1 had it scored the published spread.

**Rerun on corn `2026-12-14-ab96e51`** (the plot-level 2021–22 trials, D29): corn **fails** C3 and C4 as before. C3: Brier skill 0.0002 against the class frequency; rows given 0.7–0.8 paid 0.52 (0.22 less often, SE 0.074). C4: the low class's published chance 0.35 against 0.17 implied (was 0.34 against 0.20), and now the none-or-trace class, 0.12 against 0 implied, where the class's implied residual SD estimates at 0 (κ = 0), a degenerate estimate (gap's 95% interval −0.01 to 0.14). C1, C2 (95% coverage 0.945) and C5 (p 0.32, was 0.29) pass. The middle-of-the-range overconfidence is D25's skew, frozen for the 2026 test.

## The design's random effects (`prepare.random_groups`, 2026-12-12, D22)

The validation found corn's years beyond the model: the only grouping was the trial. Every yield model now has the design's random intercepts, each scaled with disease like the other heterogeneity: **trial, site-year, year, site** (`<state>_<site>` from the trial id, `prepare.site`) and **program × year**. A grouping is left out when it splits the rows as an earlier one does, has under 5 levels (`RANDOM_MIN_LEVELS`) or one per row; program × year also when year has under 5. Program × site was tried (corn REML −15) and left out by the maintainer: 556 levels made every corn fit 79 s. The field SD sums every grouping, so the chance to break even is for a field in a year and site to come; the coefficients' SEs now count years and sites, not only trials.

REML SDs at the mean severity (points of benefit):

| | trial | site-year | year | site | program × year | residual | field SD |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Corn (linear form; the published log-damage form is within 0.1) | 1.9 | 0.9 | 1.3 | 1.2 | 0.3 | 1.1 | 3.0 (was 2.9, trial + residual) |
| Soybean | 1.5 | (= trial) | 0.2 | 0 | 0 | 2.1 | about as before |
| Alfalfa | 0 | 4.2 | 1.9 | (3 sites) | 0.7 | 1.6 | |

- **Little change for one field, a real change for the year.** The trial term had absorbed the year differences, so the field SD and a field's chance move little. The shared year deviation is now modelled: corn's leave-one-year-out year test passes (χ² p 0.34, was 0.0015) with 95% coverage still 94%.
- **Corn's form (Q14).** With these terms the fixed intercept rises (0.8% → 1.2% in the log-damage form), and that form fails zero-at-zero on Miravis Neo alone (z 3.3 > 3.01). No smooth form passes, so the rule fell back to the linear form (intercept 2.0%, slope 0.27, 17 realism violations), which over-predicted out of sample (C1, C3, C4 failed). The maintainer kept the log-damage form (`corn.FORM_CHOICE`, `response.study(choice=…)`): published `2026-12-13-a79fe8d`, every publish gate passing on the posterior parameters. Out of sample: C1, C2 and C5 pass (year test p 0.29), C3 and C4 fail (chances of 0.7–0.8 paid 0.54; the low class's published chance 0.33 against 0.19 implied). At the defaults corn now pays in 0 / 3 / 14 / 19 of 19 programs by class (was 0 / 0 / 12 / 18).
- **Why the intercept rose (review C, R5; `published.random_structures`, in corn's report from its next refit).** It is the weighting, not a bias: with the trial alone the intercept is 0.83%, with the year added 1.10%, with every grouping 1.19% (SE 0.42; −2 log restricted likelihood −5439 / −5449 / −5458, lower is better). The 25 none-or-trace trials average 0.73% over trials and 1.10% over the years' means, since the years with many clean trials responded least; a model with a year term weights years more evenly. The class's prediction is 1.39%. So the zero-at-zero rule's failure on Miravis Neo follows from counting years, and Q14's choice of the log-damage form stands on that.
- **Soybean** passes the validation (as before); published with `--allow-disagreement` (z +0.51). **Alfalfa** now fails C2 (95% coverage 0.980) and C3, passes C5; still no program pays.
- **Run time.** A corn REML fit takes about 14 s (2 s with the trial alone): `meta.py` got a fast path for a diagonal G and stops its optimiser starts once two agree; the rest is the number of criterion evaluations (an analytic gradient would help most). `pipeline.fit.corn` takes about 42 min. The BLAS one-thread cap is set in `pipeline/__init__.py`, so every entry point gives the same numbers.

## Efficacy by disease (`fit/efficacy.py`, corn, 2026-12-13, D26)

The corn yield model gives each trial one severity: total foliar where the trial rated it, otherwise its main disease. θ is pooled over diseases. Disease as a moderator of the yield response failed D17's rule. But the trials rate each disease separately, and control differs by disease, so efficacy is now its own fit. Later it will also supply θ by disease to the ROI model, D26's second step.

- **Data.** `ingest.ingest_diseases` builds `build/corn/diseases.csv`: one row per trial unit × treatment × disease rated, with the main table's units and checks. Each row has treated and check means, the unit's mean over all its plots, and the MSE from `value ~ treatment + rep`. The fit joins the corn fit's in-fit rows (`fit_rows.csv`) for the program and its exclusions. 'Total foliar' is left out because it is a composite of the named diseases. Rows enter when the unit's check had at least 2% of the disease: 1342 rows from 129 trials, 2019–2025.
- **Model.** The response is log((T + 0.1)/(C + 0.1)). Its sampling error comes from the unit's CV², moderated with 4 prior df, by the delta method at the unit's mean, so a row's own good control does not lower its weight (as D19). Rows that share a check covary. Fixed effects: one mean per disease. Program × disease effects have an unstructured covariance between diseases. Trial and trial × disease intercepts and a residual term follow, all fitted by REML (`meta.fit_meta`).
- **What it shows.** Mean control is 67% for southern rust, 63% gray leaf spot, 51% northern corn leaf blight, 40% tar spot and 23% Curvularia leaf spot. Programs differ most on southern rust and northern corn leaf blight (between-program SD of log θ 0.50 and 0.46; 0.17–0.20 for tar spot and gray leaf spot). Their effects correlate across diseases (0.35–0.92), and G is singular (rank about 3): a boundary estimate, kept because REML is 26.5 better than with a diagonal G. In one trial, θ varies about ×3.7 either way around a program's mean (SD 0.67 on the log scale). The 95% prediction intervals are therefore wide even where the mean is tight.
- **Agreement and sensitivity.** Correlation with the raw trial averages: 0.90 on the log scale, with a median difference of 5 points of control. The largest differences are thin cells pulled toward the disease and the program's other diseases. The check threshold at 1% or 5%, a diagonal G, or VT–R1 foliar applications only moves the reported cells by a median of 2 points, with at most 1 cell beyond half its interval. The offset matters more: at 0.5, 3 cells move beyond half their interval (median 3.6 points).
- **Published.** `pipeline.publish_efficacy` writes `params/efficacy/corn.json` with the reported cells only (≥ 3 trials, thin under 5), each program named and numbered as in `params/corn.json`. The API serves it at `/v1/efficacy/{crop}` and the MCP tool `get_efficacy`. The trial summaries' corn chapter shows it by disease.

## Disease-aware corn ROI (D27, 2026-12-13)

The yield model now takes each row's θ from its trial unit's disease mix: θ_row = Σ_d w_d θ_p,d + w_other θ_p,mix. Here w_d is each named disease's share of the unit's untreated named-disease severity. θ_p,d comes from the efficacy fit. θ_p,mix is the program's θ over the trials' mix on the same scale, exp(Σ_d s_d log θ_p,d), where s_d is the rows' mean share. It is used for diseases not fitted, for rows without ratings by disease (334 of 1655: the means-only trials, total foliar alone), and by the API when no disease is named. The severity S and the form are unchanged. The rules were set before the tests (PLAN D27). The tests are in `fit/explore/corn_disease_mix.py` (`build/corn/disease_mix.md`).

- **One rule changed after the first test.** The rule first used the pooled ratio of sums θ_p for the "other" share. That θ is on a different scale from the efficacy fit's: the efficacy fit's θ is a median over trials (it averages log ratios), and with a between-trial SD of 0.67 on the log scale it runs about 25% below a ratio of sums. Mixing the two within one covariate was a mistake. The "other" share, and the API's unknown disease, now use θ_p,mix.
- **The mix covariate against the pooled θ (D27 (2)).** Both are calibrated: p 0.86 for the mix, and 0.87 when every row is at θ_p,mix as the API evaluates an unknown disease. The pooled θ's calibration p is 0.93. The leave-trial-out log score is +1.1 ± 6.2 for the mix, so the data do not tell the two apart. ML AIC is 1 lower for the mix. By the rule the mix is adopted, being the covariate the API evaluates once a disease is named. b1 is 0.73 ± 0.11 against 1.23 ± 0.18, because the efficacy fit's θ are lower (more control). The predictions at the classes barely move.
- **A disease-specific yield response (D27 (3)) is not adopted.** The test interacted the main fitted disease with the disease term: ΔAIC +3.7, leave-trial-out −2.7 ± 2.4. The yield lost per point of disease is the same for every disease. Disease enters through each program's control of it.
- **What changes for a grower.** Example at 20% severity: Trivapro, which controls southern rust well (θ 0.14), gains about 7.5% against southern rust and about 3.6% against northern corn leaf blight (θ 0.59). Without a disease named the answer is close to before.
- **In the parameter file.** Each program's `theta` holds `severity` (θ_p,mix) and `severity:<disease>` per fitted disease, with their SEs and coefficient gradients; `diseases`, `disease_theta`, `disease_thin_below` and `data.disease_trials` say what may be named. The service swaps a named disease's entries with `severity` (`service.for_disease`), so `roi.py` is unchanged. The publish step's realism gate runs once without a disease and once per disease.
- **Caveats.** θ_p,mix's SE treats the diseases' estimates as independent. The leave-one-year-out validation uses the efficacy fit from every year, so θ by disease leaks the held-out year (θ_p did not). The observed severity ranges per program are not split by disease.

## Corn's disease slope by site (D30, 2026-12-14)

The response per point of disease the program prevents varies by location about as much as its mean. The published model now gives the disease term a random slope by site (`corn.SLOPES`; `meta.fit_meta(slopes=…)`, `published.Spec.slopes`): a field's coefficient on the term departs from its program's by N(0, σ_s²), independent of the intercepts and not scaled by the heterogeneity's severity function. The evidence is in `docs/plans/2-statistics-ideas.md`: CR2 robust SEs (`fit/explore/robust.py`) put the slope's model SE 1.6× too small clustered by trial; of slopes by trial, site, year and both (`fit/explore/corn_slopes.py`) the site slope closed that gap and was the only one to pass the leave-one-year-out reliability.

- **REML:** σ_s 0.59; the mean slope 0.80 → 0.73 (SE 0.099 → 0.154); REML 36 better; leave-trial-out +18 ± 9; calibration p 0.69.
- **Bayesian:** σ_s ~ half-normal(0.1 / r), scaled with the heterogeneity priors in the sensitivity refits (`bayes.SLOPE_SD`); posterior median 0.60 (95% 0.40–0.88), the same under the old per-grouping priors.
- **Published** (`2026-12-14-25c71e7`, every gate passing): the disease term's `field_variance` = E[σ_s²] = 0.386. The API's field variance for a program is σ(S)² + 0.386 · x², x the program's disease term at the inputs (`cpn_roi.roi.field_sd_at`; each result carries its own `field_sd`). At the defaults:
  - none-or-trace: 0 of 19 programs pay, as before;
  - low: 2 of 19, as before;
  - moderate: 13 of 19 (was 14); Quilt Xcel first, +$12.14 [−0.79, +25.08], chance 0.63 (was +$13.18 [+1.68, +24.67], 0.65);
  - high: 19 of 19; Revytek first, +$34.80 [+10.30, +59.30], chance 0.70 (was Veltyma, +$37.28 [+20.12, +54.43], 0.74).
- **Validation** (leave one year out, on the published file): **fails C4 only**. C3 now passes: no reliability bin is missed (rows given 0.7–0.8 paid 0.58, was 0.52), Brier skill 0.013 (was 0.0002). C4 still fails in the none-or-trace and low classes (published chance 0.14 and 0.35 against 0.00 and 0.17 implied): the level near zero disease (D25's skew), which no slope reaches. C1, C2 (95% coverage 0.953) and C5 (p 0.36) pass.

## Corn refitted on the corrected trial IDs (2026-12-15, DI47)

The trial-data place check (`trial-data/curation/places.py`) found trial IDs that spelt one site two ways (2019–23 IN Tippacanoe beside Tippecanoe, 2019–20 IA Obrien beside OBrien, 2019 ON ChathamKent and 2020 ON Ridgetown beside Chatham-Kent; and outside the fit's rows KS Shwanee, TN Milan for Gibson, IA Boone2, ND Cass1 and Cass2). `prepare.site` takes the site from the ID, so the published corn model had 53 sites where the data have 50. Fixed in the workbooks (DI47), re-exported and re-ingested (same rows), then the documented order: `fit.corn`, the efficacy fit, `fit.corn` again, `pipeline.fit.bayes corn`, the publish (`2026-12-15-2c95060`) and `publish_efficacy` (`2026-12-15-ce9e62e`).

- **Efficacy:** unchanged (largest θ difference 2e-7; its model has trial intercepts, no site). The new version carries the new export's checksums and the notes rewritten on 2026-12-14.
- **Yield model:** REML −5564.8 (the same). The site slope's SD falls from 0.59 to 0.50 and the mean disease slope from 0.728 to 0.682 (SE 0.149); the site intercept stays at 0. Every publish gate passes; posterior beside REML max |z| 0.34; Miravis Neo still fails zero at zero (z 3.4, a diagnostic).
- **What a grower sees:** at the defaults, expected net benefits move by at most $0.45 / $0.98 / $2.14 / $3.79 per acre by class (none / low / moderate / high) and chances by at most 0.011 / 0.014 / 0.022 / 0.020; still 0 / 2 / 13 / 19 of 19 programs expected to pay. The high class's field SD is ±6.5% (was 6.6%).
- **Validation** (leave one year out): **fails C4 only**, as before. C4: published chance 0.14 and 0.35 against 0.00 and 0.17 implied in the none-or-trace and low classes. C3 passes (Brier skill 0.015; rows given 0.7–0.8 paid 0.58), C2 (95% coverage 0.950, 80% 0.809), C1 and C5 (p 0.36) pass.

## Alfalfa refitted on the 2026-12-15 share (2026-12-16, trial-data DI49; not published)

The alfalfa team's share brought the upload sheets at full precision (the 105 the analysis used were copies rounded to 1–2 decimals), the 30 sheets DI36 had missed, and the research station's own workbooks. The curation now reads the full-precision sheets and takes plots and treatments from the originals where the sheets misstate the programs (2016 Arlington 2, 2017 Arlington, the new 2017 Arlington 4, 2019 Arlington); "2014 Arlington 2" turned out to be a copy of three of 2014 Arlington's treatments and is no longer curated. The export has 26 trials (24 before). Fit with the current model (`pipeline.fit.alfalfa`, unchanged but for the IVW sensitivity fit's weights, below); nothing published.

- **Rows:** ingest 409 rows from 26 trials (367 from 24); the fit 273 rows from 15 trials (255 from 13). New in the fit: the 2017 and 2018 Arlington Priaxor strip studies (Priaxor 58 → 79 rows, 7 → 9 trials). Left out anew: 2018 Arlington's Aproach + Fontelis rows (3; its protocol gives Fontelis 6 fl oz/A, below the label), 2019's cut 2 and 2018 Priaxor's cut 1 (not sprayed, by the originals), and the 16213 / 17218 rows whose plots had no spray before that cut (21 rows "no application before this cut" in all).
- **Model:** intercept 0.0028 → 0.0025, defoliation slope 0.0194 → 0.0184 (per point of (1 − θ) · defoliation), heterogeneity's severity slope b 0.268 → 0.256; field SD 0.0480 → 0.0470. Priaxor's intercept deviation 0.0554 → 0.0518.
- **What a grower would see** (if published): at the report's inputs, expected net benefits move by at most $0.53 per acre (Priaxor, low class: −$19.51 → −$20.04); no program pays in any class, before or after. At 2 t/A × $300, Priaxor's moderate class +$16.26 → +$14.20 (chance to break even 0.67 → 0.65).
- **Calibration** still fails, now more clearly: joint χ² 10.31 on 2 df, p = 0.006 (was 7.84, p = 0.020); the low class is over-predicted by 2.5 points (SE 1.0; was 1.9). **Validation** (leave one year out) fails C3 and C5, as before (C5 p 0.022, was 0.049).
- **The IVW sensitivity fit** (`yield_model.fit(model="lmm_ivw")`) failed on the strip studies' rows, which have one plot per program in each variety and so no MSE: those rows now take the crop's pooled CV, as V₀'s `own` variance already did.

These are the "more alfalfa trial data" PLAN item 10 was waiting for: the random structure and Q9's form can now be refitted together.

## Alfalfa republished with a harvest-event grouping (2026-12-16, D32)

Forms × random structures compared on the 2026-12-16 data (`explore/alfalfa_structure.py`, `docs/plans/3-alfalfa-refit.md`); the maintainer chose the linear form with a harvest-event grouping (trial × cut × cutting interval) added to D22's. Published as `params/alfalfa.json` `2026-12-16-52195fb` (`--allow-miscalibration`), then `bin/types`.

- **Rows:** 273 from 15 trials (255 from 13 in the file it replaces, `2026-12-13-3350647`, which was fitted on the rounded upload sheets and partly misstated programs, DI49).
- **Model:** REML 8.5 better than D22's structure on the same rows; the harvest event's SD is 3.5 points, the largest component; the trial intercept goes to its boundary. β₀ −0.009, β₄₀ 0.014, β_def 0.011 per point of defoliation averted. θ 0.699 for every program (0.690).
- **Checks:** calibration fails (p 0.022: moderate class under-predicted by 4.7 ± 2.2 points), published by override as before; the leave-one-year-out validation fails C3 (the 0.6–0.7 bin) and C5 (p 0.043, 2014), as before; sampler max R-hat 1.0015, min ESS 2063, no divergences; posterior within 0.12 REML SE of REML; the field variance's closed form now within 0.8% of the posterior (4.6% before, a loose end closed). Without the two Priaxor strip studies the class predictions move by at most 1.7 points.
- **What a grower would see** (the API at the defaults, 1 t/A, $150/t, $10/application, against the old file): no program is expected to pay in any class, before or after. Low class: expected nets $0.44–0.82 lower. Moderate (the default): within $0.25 (Headline −$15.73 → −$15.84, 95% interval −$23.68 to −$8.01); chances to break even 0.01–0.06, up by about 0.01–0.02. High (4 environments, thin): $1.73–1.89 higher (Headline −$7.06 → −$5.33, chance 0.31 → 0.36). At 2 t/A × $300: moderate within $1 (Priaxor +$10.28 → +$9.30, chance 0.61 → 0.59), high about $7 higher (Priaxor +$41.58 → +$48.61), low $1.75–3.28 lower.

## Next: the statistical strategy (D16)

1. ~~Meta-analytic model in the core, for all crops~~ (done, above).
2. ~~Response shape by disease-pressure class; moderators~~ (done, above: the linear form stays for corn and alfalfa, soybean goes through the origin; no moderator adopted; region × slope for corn open).
3. **A Bayesian hierarchical model** (seeded MCMC in the pipeline, never in the API). It can carry the measurement error in severity ratings, shape constraints and literature-informed priors, and gives full predictive distributions. Compare it with item 1. Publish summaries the API can evaluate in closed form (D9).
4. **Inputs.** The app's severity slider becomes a few disease-pressure classes a grower can pick from experience or the outlook. The API keeps a continuous severity input as well. Both come from the same fit: the classes and their representative severities are in fit.json (above) and the parameter files; the API takes `pressure_class` or the severity (publish step, above). The web app's redesign around them is next.

## The Bayesian comparison (2026-12-12, D16 step 3; rerun on the published models for step 5)

`fit/bayes.py` refits each crop's meta-analytic model (same rows, design, diagonal G, trial groups and V₀, likelihood in `meta`'s eigen-rotated form) by NUTS in NumPyro: seeded, 4 chains × 1000 draws, weakly informative priors on the benefit scale (stated in the module docstring), a prior-sensitivity pair (SD priors' scales × 0.5 and × 2) and a Student-t trial-effect variant. It writes `build/<crop>/bayes.json` and `bayes.md`: REML vs posterior for β, the heterogeneity SDs and the programs' coefficients, and at the presets the API's closed form (delta-method interval, normal-tail chance to break even) against the posterior predictive. Pipeline only, never published (D9). NumPyro is in the `bayes` dependency group, not installed by `uv sync`: `uv run --group bayes python -m pipeline.fit.bayes <crop|all>` (about 4 minutes for all three, most of it the t variant's exact predictive quantiles; the sampling itself takes seconds). `tests/test_fit_bayes.py` skips its sampler test without the group.

**Rerun for D21.** `bayes.load` builds each crop's problem from `<crop>.published_model` (the API's covariate, the published form and nuisance terms), and the model carries the heterogeneity's severity slope, b ~ N(0, 1) (trial effects s · v, residual σ_r² s², s = exp(b (z − z̄))); NUTS target acceptance 0.99 (0.9 gave alfalfa 2 divergences with the slope). Posterior b: corn 0.53 (95% 0.40–0.72), soybean 0.97 (0.69–1.34), REML 0.54 and 1.06; the prior-sensitivity fits move it by under 0.03. The closed form's chance to break even against the posterior predictive: max |Δ| 0.020 (corn), 0.069 (soybean, the scale mixture's heavier tails). The full comparison runs in 90 s (soybean, alfalfa) to 5 minutes (corn).

**Rerun for the publish step (D16 step 5).** `bayes.load` now builds each crop's problem from fit.json, so it is exactly the published model: the moderated weights (`yield_model.SAMPLING`; step 3 had each unit's own MSE), and soybean through the origin (the slope alone, program deviations on it; step 3 fitted the linear form). Its REML fit reproduces fit.json's coefficients exactly. The economics points are the pressure classes' representative severities (alfalfa: at the default RFQ and 30-day cutting, plus the most favourable observed inputs), costs the legacy defaults (`pipeline/legacy/params/`). Results (`build/<crop>/bayes.md`; R-hat ≤ 1.006, ESS ≥ 757, no divergences):

| | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Field SD: REML; posterior median; posterior RMS (published) | 0.0337; 0.0337; 0.0340 | 0.0562; 0.0549; 0.0589 | 0.0448; 0.0457; 0.0505 |
| Program slope SD: REML; posterior median | 0.022; 0.025 | 0.070; 0.100 | 0 (boundary); 0.0007 |
| Chance to break even vs the exact posterior predictive, max (mean) abs. difference: REML closed form | 0.013 (0.001) | 0.030 (0.010) | 0.028 (0.011) |
| … the published closed form (posterior mean and covariance, RMS field SD) | 0.0025 (0.0017) | 0.034 (0.013) | 0.010 (0.005) |
| Chances under 5%, closed form / exact (median): REML; published | — | 0.31; 0.43 | 0.11; 0.39 |

The published closed form has the posterior predictive's mean and variance exactly (law of total variance); what it misses is shape. Where the field SD is uncertain (soybean: 25 trials, posterior 95% interval 0.017–0.097) the predictive is a scale mixture of normals with heavier tails than the matched normal, so its chance to break even is off by up to 0.034 near the middle and small chances are still understated about 2.5-fold. Corn's predictive is normal to 0.0025. A Student-t closed form matched to the mixture would close most of the gap (a revisit, D9).

## The prior on the groupings' total SD (2026-12-13, D23; review C, R1)

D22 gave every model up to five groupings, and the Bayesian model gave each its own half-normal(0.1) prior on its SD. Where the data cannot estimate a grouping (soybean's year and site with 25 trials, alfalfa's with 13), its posterior stays near the prior, and five such priors add up: the published field SD was 1.5 to 3.5 × REML's for soybean and 1.45 to 1.65 × for alfalfa, and it followed the priors' scale (× 0.5 / × 1 / × 2: soybean at DIX 32, 0.169 / 0.184 / 0.195; alfalfa at 7%, 0.071 / 0.083 / 0.090), where corn's did not move. That is variance from the priors, published as if the trials had shown it.

The model now has **one prior on the groupings' total**: `sd_total` ~ half-normal(0.1), `shares` ~ Dirichlet(0.5), σ_g = `sd_total` · √share_g, and the residual its own half-normal(0.1) as before (`bayes._model`, `SHARE_CONCENTRATION`, `VERSION` 2). The prior on the field variance no longer grows with the number of groupings, and a concentration under 1 lets a grouping the data cannot see go to nothing. `default_priors(per_component=True)` keeps the old prior, and `pipeline.fit.bayes` fits it beside the new one so bayes.md shows both.

**Chosen after seeing results.** The review tried four variants and recommended this one from their effect on the field SD; that is recorded in the code (`PRIOR_CHOSEN`), in each parameter file's priors and in D23, which is provisional until the maintainer confirms it (Q15a).

| | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Published / REML field SD by class, old prior → new | 1.23 / 1.17 / 1.13 / 1.10 → 1.06 / 1.03 / 1.02 / 1.03 | 3.54 / 1.92 / 1.59 → 1.97 / 1.20 / 1.06 | 1.52 / 1.45 / 1.57 → 1.04 / 0.95 / 1.02 |
| Heterogeneity's severity slope b, posterior | 0.55 | 0.96 | 0.25 |
| Program slope SD: REML; posterior median (SD priors × 0.5; × 2) | | 0.293; 0.179 (0.096; 0.256) | |
| Year SD, points: REML; posterior median (95%), new prior; old prior | 1.20; 1.16 (0.50–2.35); 1.38 (0.55–3.42) | | |
| Chance to break even, the closed form vs the posterior predictive, max abs. difference | 0.025 | 0.067 | 0.156 |

- **What it does not fix.** Soybean's none-or-trace class is still about twice REML's field SD (0.0056 against 0.0028), both under a point of benefit and inside the gate's floor. Soybean's program slope SD still follows its prior (R4). Alfalfa's closed form is 0.16 from the posterior predictive at its most favourable observed point (Quadris, defoliation 38.75%, 40-day cutting: 0.44 closed form, 0.36 exact, REML 0.52): heavy tails with 13 trials, at inputs beyond the defaults.
- **Tests** (`tests/test_fit_bayes.py`): sampling the prior alone, the groupings' variances sum to the total's; on 18 synthetic trials, three groupings that are not in the data's truth leave the field SD within 1.2 × the trial-only model's (over 1.3 × under a prior per grouping).
- **Run time:** `pipeline.fit.bayes` now takes about 15 minutes for corn and 3 to 4 for each of the others (the extra fit under the old prior).

The step 5 table above (field SD 0.0337 / 0.0562 / 0.0448) is from before D22 and is kept as the record of that step; `build/<crop>/bayes.md` has the current comparison.

Findings of step 3 (own-MSE weights, soybean's linear form): R-hat ≤ 1.01, ESS ≥ 470, no divergences anywhere. Corn: posterior and REML agree to the third decimal (chance to break even within 0.003); the closed form is adequate. Soybean and alfalfa: the boundary components (soybean program slope SD and residual, alfalfa program slope SD) are 0 in REML but clearly positive in the posterior, and the field SD's uncertainty (13 and 25 trials) widens the predictive: chance to break even up by at most 0.05, and small chances (under 1%) several-fold larger. A Student-t on the trial effects gives ν ≈ 8 (corn, soybean): heavier tails than normal, moving the chance to break even by about 0.02 in corn.

## The soybean foliar statistics plan's ideas, tested in every crop (2026-12-17, D34)

A trial coordinator and a graduate student wrote a statistics plan for soybean foliar diseases, drawing on our methods and two papers (Willbur et al. 2019, Wise et al. 2019). The maintainer's copy is in `tmp/~reference/statistical-methods/`. Each of its ideas we had not tried was tested on every crop system where it applies, in exploratory scripts in `pipeline/fit/explore/`. The reports are in `pipeline/build/<crop>/`. The rules for adopting a change: a fixed term needs at least 2 paired SE of leave-trial-out gain and an ML AIC at least 4 lower (D17); calibration (D19); realism (D20).

Today's rows differ from the published files' rows because the exports have moved on since those fits:

- corn: 1726 rows from 221 trials, against 1669 from 214 published;
- soybean foliar: 98 trials, 2022–2026.

On today's corn rows, the published structure fails C3 (the 0.7–0.8 bin) as well as C4.

**Disease control that changes with pressure** (`theta_pressure.py`). The plan fits a log-ratio meta-regression on ln(check severity). No crop's slope survives once we account for the slope that sampling noise alone produces, simulated with each crop's real trial structure under a true slope of 0:

| | raw slope | null-simulation mean | raw − null, in SE |
| --- | --- | --- | --- |
| corn | −0.011 | −0.023 | 0.2 |
| white mold | +0.168 | +0.050 | 1.0 |
| alfalfa | +0.164 | −0.081 | 1.4 |
| soybean foliar, main disease | −0.080 | −0.020 | 0.7 |
| soybean foliar, the plan's FLS + SBS | −0.135 | −0.021 | 1.2 |

- The plan's −0.20 does not reproduce: on its own measure and threshold we get −0.154 ± 0.09, CR2 p 0.10.
- The sign of the artifact depends on the crop. The check appearing on both sides pulls the slope negative; noise on small treated means, taken through the log, pushes it positive.
- SIMEX, as the plan specifies it, over-corrects on null data, because it models only the check's error.
- Putting θ(S) into the yield models gains under 2 SE everywhere, and ΔAIC never reaches −4.
- The plan's hard cap at 1 with the pressure term held at the data's edge fails the realism check wherever the slope matters (corn: 19 kinks, max index 5.1). Only a smooth form is admissible.
- The 0.10–0.20 gap between the ratio-of-sums θ and the log-ratio θ is still there in corn, where the slope is 0. It comes from the spread between trials (median against mean), not from pressure.
- Moving white mold, alfalfa and soybean foliar onto the log-ratio (median) scale lowers θ by 0.1–0.2. Their yield slopes compensate (white mold 1.45 → 1.02); the fits tie.

**State and region** (`state_region.py`).

- *State grouping.* REML puts the state variance at 0 for corn (24 states) and white mold (6), and site was already at 0 in both. In soybean foliar, state adds nothing to the fit: the plan's finding that site goes to 0 once state is in does not reproduce under our groupings. Alfalfa has a single state.
- *Region.* No region term passes the moderator rule:
  - corn, the plan's three regions: ΔAIC +3.5, leave-trial-out −1.6 ± 0.7;
  - corn, South × slope: −0.17 ± 0.29;
  - soybean foliar, pressure-free form with corn's North/South split: ΔAIC −5.0, but leave-trial-out only +1.9 ± 2.9;
  - with DI46's two odd southern trials out, the South shift falls to +0.2 ± 2.2.
- White mold's states are all north-central, so region cannot be defined there.
- The diagnostic worth keeping: corn's intercept SE is 1.58× too small clustered by state (CR2, 11 df), although REML finds no state variance.

**Measurement error in the check severity** (`simex.py`). The severity the API evaluates is already reliable: reliability 0.95–0.99. With the covariate the API evaluates, (1 − θ)·S, SIMEX moves the disease slope by 0.02–0.30 REML SE and the intercept by at most 0.06 SE. Corn's slope, for example, goes from 0.712 to 0.720. The plan's large correction applies only to the observed check − treated covariate (soybean foliar 0.234 → 0.293), which we stopped fitting in D21. Its corrected value lands on our naive slope (0.292).

**Log response ratio** (`log_ratio.py`). On the log scale the sampling variance is exactly our V₀ at the unit's mean. Leave-trial-out scores below are on the proportion scale, with the Jacobian, log scale minus proportion scale:

| | leave-trial-out | without the trial that differs most | trial-residual skew, proportion → log |
| --- | --- | --- | --- |
| corn | +7.8 ± 14.4 | +19.5 ± 8.2 | +0.35 → +0.20 |
| white mold | +3.6 ± 1.6 (2.2 SE) | +2.2 ± 0.9 | +0.27 → +0.15 |
| alfalfa | −0.4 ± 2.8 | | +0.81 → +0.64 |
| soybean foliar | +54 ± 48 | +6.5 ± 7.5 (2025 AL Tallassee out) | +3.16 → +1.07 |

- White mold's gain rests mostly on the WI Hancock trials.
- Calibration is unchanged.
- If adopted, the expected benefit is e^{η + (xᵀCx + F²)/2} − 1. The plan's e^B − 1 is a median, low by up to $7/acre for white mold at the heavy class. The chance to break even stays exact: P(B > ln(1 + c)).

**The 2009–2016 white mold trials** (`soybean_older.py`; DI53). They are probably the trials behind Willbur et al. 2019.

- *What they add:* 198 rows from 21 trials.
- *A different slope:* on 2009–16 alone, β₁ = 0.73 ± 0.25 (the paper's 0.71), against 1.45 published. The older trials have heavier disease (median DIX 36 against 10) but the same benefit in the moderate-or-high class (12.8% against 14.1%).
- *Era term on the slope:* −0.77 ± 0.27, ΔAIC −5.9, but leave-trial-out +2.4 ± 3.5, and its CR2 SE by year is 0.47. It fails D17.
- *Predicting 2017+ (leave-one-year-out):* trained on all years, the moderate-or-high bias is +2.8 ± 3.1 points with 80% coverage 0.78, against +1.4 ± 3.4 and 0.87 trained on 2017+ alone. Summed log score −6.4 ± 10.7 against the 2017+ fit. On all years, C5 fails (p 0.03).
- *Control for current products:* θ by era agrees across the 6 programs with 3 or more trials in each era (ratio 0.97), and there is no efficacy trend over 2009–24. The exception is Cobra @ V4/V5: θ 0.40 in its old trials against 0.85 now.
- *Served at the default class:* Endura @ R3 would fall from +$73 to +$50.
- *The paper's "no loss below DIX 40":* not borne out even in the old trials (slope 0.50 ± 0.07 at DIX 20–40).
- *Reading:* the difference looks at least as much like rating practice (S15) as biology.

**Time drift** (`time_drift.py`).

- No crop's linear year trend on the intercept or the disease term passes D17.
- Where the latest years miss, they sit above the model, so the model under-predicts there:
  - corn 2024–25: +2.6 ± 1.0 points (high class +4.8 ± 2.4);
  - soybean foliar 2025: +6.0 ± 3.9.
- Alfalfa 2019–20 sits slightly below (−1.4 ± 0.5). White mold shows no drift.
- Two efficacy trends to look at:
  - Xyway LFR at planting is losing control: log θ +0.29 ± 0.10 a year over 2019–22.
  - Soybean foliar θ shifts −0.21 ± 0.08 a year. That is implausible as biology, and more likely ratings and scales differing by year (DI44, F6).

**The two papers, read critically.** Neither paper's methods supersede ours.

- *Willbur et al. 2019* (white mold, 2009–16):
  - The network meta-analysis sets the shared-check covariances to 0.
  - The economic model's yield regression is unweighted, treats rows as independent, has no intercept and uses the observed covariate.
  - θ comes from a beta likelihood, which fails at zero severity (L20).
  - The Monte Carlo break-even probability holds the parameters fixed, so it is too confident.
  - Its logistic yield-loss curve (no loss below DIX 40) is at odds with its own linear economic model.
- *Wise et al. 2019* (corn, V6 against VT):
  - It is a univariate random-effects analysis of the kg/ha difference.
  - Rows from one trial are treated as independent.
  - Disease enters only as a < 5% / ≥ 5% category.
  - P(ROI) = Φ((D̄ − C)/τ̂) leaves out the uncertainty in D̄.
  - Its VT-over-V6 finding agrees with corn's V10–R3 window (D14).
- Both are the origin of the framework the calculator refits, now cited on the About page (D34).

**Plot outlier flags** (`pipeline/outliers.py`, the one addition). Externally studentized residuals come from value ~ treatment + rep per unit. Plots with |t| > 4 are flagged for the curation team, never removed. Counts, with the number expected by chance at 4:

| system | yield | severity |
| --- | --- | --- |
| corn | 27 (7.8) | 86 (8.5) |
| white mold | 7 (1.1) | 6 (0.9) |
| soybean foliar | 8 (1.8) | 21 (1.8) |

Alfalfa's flags (34 yield, 38 defoliation) come from units with 2 error df, as many as chance would give. Some are almost certainly data errors:

- corn 2023_DE_Sussex plot 302: 19.9 bu/A against 143 fitted;
- corn 2022_IN_Tippecanoe_2 plot 403: 422.9 bu/A;
- alfalfa 2016_WI_Arlington plot R2-T1-D30-V1: 4.50 T/A against 1.87, nearly all of its unit's MSE;
- soybean foliar 2025_KY_Princeton plot 17108: 3.7 bu/A;
- soybean foliar 2024_NE_Harvard plot 310: 1.7 bu/A.

## Corn refitted and republished on the 2026-12-17 export (2026-12-17)

Corn's export had moved on since `2026-12-15-2c95060`: 221 trials and 1726 fit rows, against 214 and 1669 in that file. Nothing in the model changed (form, structure, rules), and the efficacy fit was rerun first because corn's θ comes from it.

- **Efficacy** `2026-12-17-2874b78`: 1578 rows from 154 trials (before 1590 from 157); 79 reported cells. Mean control by disease:

  | | gray leaf spot | southern rust | northern corn leaf blight | tar spot | Curvularia |
  | --- | --- | --- | --- | --- | --- |
  | Control | 64% | 66% | 50% | 40% | 26% |
  | Change | 0 | 0 | +1 | 0 | +2 |

- **REML:**
  - β₀ = 0.0126 (SE 0.0040), against 0.0142.
  - β₁ = 0.723 (SE 0.146), against 0.682.
  - Site slope σ_s 0.49; severity slope b 0.43.
  - Calibration p 0.99, every class within 0.3 points.
- **Published** `2026-12-17-fcdd326`:
  - Program β₀ 0.007–0.017; β₁ 0.66–0.73.
  - Field SD 0.012 at 0% to 0.055 at 40%.
  - The none-or-trace class has 37 trials, against 27; most of the new trials are low-disease.
  - Every gate passes: calibration, realism (max kink 1.91), the sampler (R-hat 1.0032, ESS 964) and the REML reproduction.
  - It carries `provenance.references` (D34) for the first time.
- **What a grower sees, at the defaults:**

  | Class | Programs expected to pay | Best program, net $/acre (95% interval), chance | Before |
  | --- | --- | --- | --- |
  | None or trace | 0 of 19 | Tilt −2.91 (−12.20 to +6.39), 0.41 | −1.34, 0.46 |
  | Low | 2 of 19 | Tilt +1.60, 0.53 | +2.58, 0.55 |
  | Moderate | 13 of 19 | Quadris +10.65 (−1.02 to +22.32), 0.63 | +10.76, 0.63 |
  | High | 19 of 19 | Revytek +31.70 (+7.86 to +55.55), 0.69 | +31.01, 0.69 |

  The chance at no disease fell (0.46 → 0.41): the direction C4 asked for.
- **Leave-one-year-out validation** (`pipeline.validate corn`): **fails C3 and C4**, as the published structure had on today's rows before the refit.
  - C1 and C5 pass (C5 p 0.40). C2 passes: coverage 0.944 at 95%, 0.807 at 80%.
  - C3: Brier skill 0.025 (passes), but the 0.7–0.8 bin misses: rows predicted 0.73 paid 0.55 (gap −0.18 ± 0.08, 54 trials; clustered by year ± 0.05).
  - C4: the low class's published chance is 0.32 against 0.16 implied. The none-or-trace class, which failed before, is now within 0.06.
  - Both are the normal tail overstating the chance in the middle-to-high range: the right skew of corn's field deviations. D25's shifted-lognormal challenger is frozen for the 2026 trials. The 2026-12-15 file failed C4 alone on 214 trials; the new low-disease trials sharpened C3's bin.
  - Validation is a diagnostic, not a publishing gate (D28).
- **Bayesian comparison** (`pipeline.fit.bayes corn`, rerun the same day, 930 s): converged (max R-hat 1.0042, min ESS 561, no divergences).
  - The served closed-form chance is within 0.021 of the posterior predictive (mean |Δ| 0.007).
  - The SD-prior sensitivity (× 0.5, × 2) moves the chance by at most 0.021.
  - The Student-t variant's degrees of freedom sit at their prior (posterior median about 15–18 against a prior median of 17): the data say little about heavier tails at the trial level. D25's skew test on the 2026 trials remains the test of the tail.

## D35's first analyses: the scale, state, inoculation (2026-12-17, D37)

The adoption rules of D35 were implemented and committed first (`response.TIERED_RULE`, `MATERIAL_RULE`, `validate.SYMMETRIC_RULE`, `explore/state_design.STATE_RULE`), then each analysis was run. Data: the 2026-12-17 exports (corn 221 trials, white mold 25, alfalfa 15).

**The response scale** (`uv run python -m pipeline.validate <crop> --compare-scales`): each crop's published model refitted per fold on ln(1 + benefit), the same form, groupings, heterogeneity and V₀. Scored on the proportion scale (lognormal mean for C1, the Jacobian in the log density; the chance at ln(1 + c), so C3 and C4 judge the same events).

| | Corn | White mold | Alfalfa |
| --- | --- | --- | --- |
| Held-out log density, log − proportion | +9.8 ± 15.1 (0.65 SE; 59% of 221 trials better) | +4.0 ± 2.6 (1.55 SE; 59% of 22) | +1.1 ± 3.5 |
| Validation, proportion → log | fails C3, C4 → fails C4 | passes → passes | fails C3 → fails C2 |
| Jacobian-adjusted ML ΔAIC | −14.7 | −6.6 | +0.4 |
| Verdict (`RULE`, `form_verdict`) | **log** | **log** | proportion |

- **Corn's classes on the log scale.** Held-out bias −0.6 to +1.0 points against −1.0 to +0.9. C3's 0.7–0.8 bin no longer misses. Brier skill 0.029 against 0.025.
- **Corn's C4** in the low class: published 0.287 against implied 0.142, gap 0.146 (proportion scale 0.164). The log scale narrows the gap but does not close it (D25 and D36 test 2).
- **Calibration on the held-out predictions** (R5, now in `validation.md` §6b), corn by class, $/acre at $900 revenue:
  - proportion: +0.91, −1.76, +2.37, +4.78;
  - log: +1.61, −0.70, +3.60, +5.42.

  No gap exceeds 2 SE.

**State in the design's groupings** (`explore/state_design.py`; `build/corn/state_design.md`):

| Variant | ΔREML | State SD | LOYO gain | Leave-site-out | C1–C5 |
| --- | --- | --- | --- | --- | --- |
| A: state intercept | 0.00 | 0 | −0.01 ± 0.03 | 0.0 | fails C3, C4 |
| B: + state and site slopes | −1.89 | 0.0024 (slope 0.52; site slope → 0) | +0.15 ± 0.65 | +1.9 ± 1.6 | fails C3, C4 |
| C: state slope for site's | −1.89 | as B | −0.51 ± 0.75 | +1.9 ± 1.6 | fails C3, C4 |

CR2/model SE by state stays 1.56–1.58 for the intercept. Not adopted.

**Corn's inoculated trials as an adjustment** (`corn.inoculation`, served at natural infection):

| Variant | Estimates | Wald p | Median \|Δ net\|, worst class | Flips | Verdict |
| --- | --- | --- | --- | --- | --- |
| Intercept | +0.0289 (0.0086) | 0.0008 | $3.06 (none or trace) | 6% | **adopted** (fewer terms) |
| Intercept and slope | +0.0210 (0.0089); slope +0.220 (0.050) | 2 × 10⁻⁷ | $10.46 (high) | 10% | passes |

Leave-trial-out gains, reported only: +4.1 ± 3.2 and +11.8 ± 7.9. ΔAICc −8.7 and −24.9.

**Moderators in the fit reports** (partially pooled, each at its arbiter):
- *White mold:* state SD 0, so state is the incumbent's fit. Yield level −0.5 ± 0.7, material at $7.73.
- *Alfalfa:* the cut, +0.0 ± 0.4, $0.73.
- *Power* (R7):
  - white mold detects a leave-trial-out gain of 3.1 and a calibration gap of 3.8 points in its none-or-trace class;
  - alfalfa detects 4.2 and 2.8 points in its low class.

## D37 carried into the published files: the log scale (2026-12-17, session 21)

The pipeline's scale flag (`prepare.on_scale`, each crop's `SCALE`): corn's and white mold's fit rows carry `yield_benefit` = ln(treated / check) after the negative-control screen, with the proportional benefit beside it; fit.json's `model.form.scale` and the parameter file's `form.scale` record it. The reports price on it as the API does (`yield_model.priced` through `cpn_roi.roi.economics`: the lognormal mean, the chance at ln(1 + c)); materiality too (`Econ.scale`). In-sample calibration stays on the model's scale (`response.CALIBRATION_SCALE`). `validate.setup` reads the published scale; `--compare-scales` now runs the other scale as the challenger. The API's crop spec and results carry `response_scale`.

**White mold refitted and republished** (`2026-12-17-52c76bb`, 25 trials, 2017–2025):
- *Realism (RULE step 0) on the log scale:* (1)–(3) and (5) pass for every form; the only flag is (4), Cobra @ R1 (not published) above its own trials' largest benefit (0.108 against 0.058, log scale). The rule chooses the linear form again.
- *Coefficients (REML):* intercept 0.0054, slope 1.262 (proportional fit: 0.0055, 1.451).
- *Calibration:* passes; gaps by class −0.021 (0.014), −0.018 (0.057, not gated), −0.021 (0.027), log scale; joint p 0.25.
- *Moderators:* state's pooled SD is 0; yield level −0.6 ± 0.7, material ($8.52) but not adopted.
- *Served at the defaults* (moderate-or-high class): the expected nets rise by $2–9 (Endura @ R1 fb R3 $57.63 → $66.62), the intervals are right-skewed, the chances fall by up to 0.04; the same 6 of 8 programs pay, ranks nearly unchanged (Endura @ R1 fb R3 and Cobra @ V4/V5 swap).
- *Publish checks:* all gates pass; posterior means within 0.22 REML SE.
- *Leave-one-year-out* (`validation.md`, log, the published model): **PASS**. Against the proportional challenger: −4.0 ± 2.6, ΔAIC +6.6 (the session-20 comparison, mirrored).
- *Analysis 8 (D35 package 6), high-class spread:* in the moderate-or-high class (9 held-out environments, 68 rows) 95% coverage 0.926 ± 0.057, 80% coverage 0.868 ± 0.066, z² 0.91 ± 0.33. Nothing says the high class's spread is understated; with 9 environments the check is weak.

**Corn refitted and republished** (`2026-12-17-0626648`, 221 trials, 2019–2025; log scale with the inoculation adjustment at natural infection):
- *Realism (RULE step 0) on the log scale:* the maintainer's log-damage form (Q14) is still the best by leave-trial-out score and AIC; one diagnostic flag, zero at zero for Miravis Neo (z 3.2 against 3.01; four programs before). At publishing every gate passes (114 sweeps, largest kink 1.87).
- *Coefficients (REML):* intercept 0.0085, disease term 0.687, inoculated +0.0252 (SE 0.0075); the site-slope variance 0.224 on the log scale.
- *Inoculation* (`INOCULATION_RULE` as amended by Q19): the intercept term adopted (Wald p 0.0008; reported materiality $2.87, no bar for an adjustment); the slope variant's added term +0.052 ± 0.061 is not clear on its own. Median expected benefit by class, served at natural infection against the naturally infected trials alone: 0.97 / 1.69 / 3.14 / 5.25% against 1.03 / 1.81 / 3.28 / 5.27%.
- *Calibration* (model scale): passes; gaps +0.17, −0.34, +0.48, −0.19 points.
- *Moderators* (tiered rule, first run on corn's published structure): none adopted. Foliar timing's pooled term gains +5.1 ± 3.6 leave-trial-out (bar 2.28 SE), material ($5.19); region +0.1 ± 0.7 (intercept) and −0.1 ± 3.9 (with slope) leave-site-out; disease (intercept) SD 0; yield level material but no gain.
- *Served at the defaults* (moderate class): expected nets fall by about $4/acre (Quadris $10.65 → $7.01), the chances by about 0.04–0.07; 10 of 19 programs expected to pay against 13, the ranking nearly unchanged (Miravis Neo and Trivapro swap).
- *Leave-one-year-out* (`validation.md`, the published model): fails **C4** alone, the low class's chance (published 0.33, implied 0.13, gap 0.20, 95% 0.00–0.32); C1, C2, C3 and C5 pass. Held-out bias by class +1.05, −1.13, +1.20, −0.81 points (SE 0.6–1.0). The proportional challenger: −10.3 ± 15.1, adds C1 (low class), ΔAIC +15.2: the incumbent stays. C4 is D25's and D36's test 2 on the 2026 trials.

## D35 package 6, analysis 6: the plan's exact θ-pressure specification on soybean foliar (2026-12-18)

`explore/theta_pressure_plan.py`, its rule committed (`a34341e`) before the run, on the 2026-12-18 export (100 trials; the product identities of trial-data DI43 applied). The plan's specification: y = log((T + 0.1)/(C + 0.1)) on log check severity, check ≥ 1%, program random intercepts, state / site / trial random intercepts, CR2 clustered by state (Satterthwaite df); the null artifact from theta_pressure's simulation with the same groupings (400 GLS replicates).

| Measure | Rows / trials / states | Slope (model SE) | Null mean | Net slope | 95% (CR2 by state, df) | 90% | Verdict | Detectable (80%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Main disease (the fit's) | 496 / 62 / 20 | −0.093 (0.074) | −0.043 | −0.051 | −0.237 to +0.135 (9.5) | −0.202 to +0.100 | inconclusive | 0.23 |
| FLS + SBS (the plan's) | 442 / 55 / 18 | −0.113 (0.087) | −0.030 | −0.083 | −0.335 to +0.169 (7.4) | −0.286 to +0.119 | inconclusive | 0.30 |

Neither measure detects a slope, and neither rules out one the size of the plan's (−0.15): clustered by state there are 18–20 clusters with 7–10 df, so the test detects only slopes of 0.23–0.30. The state SD (0.50–0.52) is larger than the trial's and the site's goes to 0. Raw θ by check class shows no trend (main disease, ratio of sums 0.56, 0.70, 0.50, 0.52). *By the rule set before the run:* θ stays constant per program in the soybean foliar fit; the verdict and its interval go in its report. The 2026–27 trials would narrow it.

## D35 package 6, analysis 7: the prior's Dirichlet concentration (2026-12-18)

`explore/prior_concentration.py`, its rule committed (`13ab111`) before any variant ran (the script refuses to run if `RULE` changed since). Leave-one-year-out with the Bayesian model refitted per fold (the published sampler: 4 chains, 2000 + 2000, target acceptance 0.99), the fold's REML structure, each held-out row scored by the posterior predictive on the proportion scale (the Jacobian on the log scale). Variants: concentration 0.5 (published), 1 and 2; and, reported only, the groupings REML puts at 0 dropped per fold. Corn, white mold and alfalfa on their current exports; the folds and held-out rows are validate's (the REML totals match `validation.json`).

| Crop (held-out trials) | Concentration 1 | Concentration 2 | No unidentified levels | REML fold fits (validate's) |
| --- | --- | --- | --- | --- |
| Corn (221) | −1.24 ± 0.84 | −1.65 ± 0.93 | −0.43 ± 0.39 | −6.47 ± 2.83 |
| White mold (22) | −0.09 ± 0.11 | −0.09 ± 0.23 | +0.18 ± 0.59 | +0.03 ± 1.29 |
| Alfalfa (15) | −0.82 ± 0.50 | −1.59 ± 0.88 | −0.95 ± 1.03 | −4.63 ± 2.60 |

Held-out log density against the published 0.5, summed over trials ± paired SE. **Verdict by the rule: 0.5 stays** (no challenger gains 2 SE in any crop; every point estimate is slightly worse). No coverage flag: 95% coverage by class 0.935–0.950 for corn, 0.957–1.000 for alfalfa; white mold's none-or-trace class covers 1.000 (11 environments) under every variant and under REML, so no challenger fixes it. Materiality is negligible: served nets move by at most $0.49 (corn), $2.13 (white mold), $0.51 (alfalfa); no rank changes and no change in which programs pay. Every fold converged (0 divergences; R-hat ≤ 1.008).

- *The boundary widening is not the concentration's doing.* White mold's field SD at no disease is 1.78× REML's under 0.5 and 1.70× under 2; dropping the zero groupings makes it 1.87×, since the trial grouping then takes the whole total. The prior keeps a level REML puts at 0 uncertain, by design (D23); the concentration hardly moves it.
- *Side finding:* the posterior predicts held-out years better than the REML fold fits `pipeline.validate` scores (corn +6.47 ± 2.83, z 2.3; alfalfa +4.63 ± 2.60; white mold a tie), so the published validation slightly understates the served model out of sample (corn 95% coverage 0.940 against 0.944). It supports the loose end "the validation could refit the Bayesian model per fold" (review C, R7's fuller option); the script shows it runs in about 25 minutes with 5 workers.

## Soybean foliar: the first fit (phase 1, 2026-12-18)

`pipeline/fit/soybean_foliar.py` (phase 1 of `docs/plans/8-soybean-foliar-crop.md`), its rules committed before the first run on the real rows (`e97721b`, D35's pre-registration; no rule changed after seeing a result). Data: the 2026-12-18 export with phase 0 item 2 applied (2025's 'Badge' is Badge SC, the generic Quilt's 2025 unit, 2025's 'Oxidate' is Oxidate 2.0; `a1fdd57`). The provisional choices (the plan's §3, Q17) are marked in the module and the report. Run time 17 minutes. Report: `build/soybean-foliar/report.md`.

**Rows.** 969 rows (99 trials) ingested; 880 rows from 98 trials assigned to a program. Left out: the generic Quilt (74 rows, 37 trials; generics left out as corn's, `GENERIC`), one trial without yield (2023 MS Stoneville 2, 9 rows), products not recorded (2), SYG-1001, Revylok and Fortuna 75 WDG (not identified in the product list; 4). The negative-control screen flags nothing (no additive or nutrient treatments). The fit: **816 rows, 21 programs, 97 trials**, 2022–2026, 22 states (2022 AR Kerr, all at R4, has no published program). 404 of the kept rows have no soybean label range to check (Trivapro, Quadris, Veltyma, Miravis Top, Badge SC, Topsin 4.5 FL, the chlorothalonil mix and others): kept and counted. The equivalent-generics rule names the Echo + Folicur + Topsin mix `chlorothalonil 720 (Echo/Equus) + Folicur + Topsin 4.5 FL @ R3` (46 trials); 2024 NC's Equus alone is 2 trials, unpublished.

**Programs** (D14's minimum): 21, among them Badge SC @ R3 (43 trials, 2025–26, now two years), Oxidate 2.0 @ R3 (7, thin; no per-acre rate, so no cost), Aproach Prima (6, thin), Miravis Top @ R3 fb R5 (8, thin). Not published: Zorina and Maxentis (2026 only), Quilt Xcel, Stratego YLD, Priaxor, the R4 programs.

**Form** (`response.RULE`): **the disease averted on a log damage scale, k = 10** (corn's form), on the log response ratio. Its leave-trial-out score beats the linear form's by +3.8 ± 2.0 (a tie), and the linear form, 4.9 ML AIC units worse, drops out. k = 2.5 and 5 fail realism (kinks); every smooth candidate calibrates. Through the origin is inadmissible (its interval collapses at 0). β (REML, log scale): intercept **0.0108** (95% −0.001 to 0.023), disease term **1.144 ± 0.220**; linear form for comparison: intercept 0.0154 ± 0.0057, slope 0.272 ± 0.060. Program SDs: intercept 0.0012, slope 0 (programs differ through θ alone). Groupings (D22): trial 0.015, site 0.014, site-year 0.008, residual 0.008; year and program × year at 0. Severity slope b = 0.32. Unstructured G at the boundary (correlation +1): diagonal.

**θ** (pooled ratio of sums, constant: analysis 6 inconclusive): 0.49–0.78 across programs; lowest (best) Lucento 0.485, Topguard EQ 0.491, Miravis Neo and Revytek 0.496; highest Badge SC 0.734 and Quadris 0.777 (strobilurin alone, consistent with resistance in frogeye leaf spot). Oxidate 2.0's raw θ 0.739 is pooled to 0.600 (7 trials).

**Calibration** by class (gap ± SE, points on the log scale): none or trace +0.4 ± 1.1 (35 trials), low +2.0 ± 1.6 (23), moderate −1.2 ± 2.7 (21), high +0.1 ± 1.3 (18); p 0.75, passed (floor $2 / $720 = 0.28 points). Realism passed (max kink 1.74). Zero at zero not met (the intercept; reported). Raw class means (trial means of the proportional benefit): 1.9%, 4.8%, 3.9%, 6.4% (medians 1.4%, 2.4%, 3.7%, 6.8%) against the fit's median over programs 1.1%, 2.3%, 4.3%, 6.2%. The low class's raw mean is pulled up by a few large benefits; its median agrees with the fit. Leave-trial-out z² of the trial means is 2.3 in the moderate class (0.8–0.9 elsewhere): the predictive spread there is narrow, to be checked by phase 2's coverage.

**Field SD** (log scale) at the classes' median severities: 0.014 (0%), 0.022 (2.5%), 0.033 (11.9%), 0.045 (33.8%).

**The site slope** (D30's structure, `SITE_SLOPE_RULE`): **not adopted**. REML puts its SD at 0 (Δ 0, boundary p 1; leave-site-out 0). CR2 / model SE without it: disease term 1.11 by trial (df 20), 0.73 by site (df 12), 1.31 by year (df 3); intercept 0.90 / 0.92 / 0.28. No sign of missing structure.

**Tests under the tiered rule** (on the chosen form; materiality on the |Δ net| clause at application-only costs, `MATERIAL_PRICING`). None adopted:
- state (leave-site-out): +0.1 ± 0.3 (bar 2 SE); state SD 0.006.
- region (analysis 4, leave-site-out, bar 2.53 SE): corn's North/South split has its SD at 0; the plan's South/Mid/North gains +0.04 ± 0.18 and is not material ($1.45).
- irrigation (leave-site-out, bar 2.28): +0.6 ± 1.1, material ($8.22) but not detected.
- yield level (leave-trial-out, bar 2.28): intercept −1.1 ± 0.2; intercept and slope +0.4 ± 2.9 (the slope on log yield × disease term −0.72 ± 0.33: lower-yielding fields gain more per point of disease, not adopted).
- inoculation (adjustment): +0.9 ± 1.7 points, Wald p 0.58; with the slope p 0.85. Not adopted.
- main disease (reported): SD 0.001. Year (reported): REML year variance 0.

**Sensitivity** (the published structure refitted, θ re-estimated). Median expected benefit over programs at 0 / 2.5 / 10 / 30% severity: all rows 1.1 / 2.2 / 4.1 / 6.1%; without the 14 inferred-scale trials 0.8 / 2.0 / 4.1 / 6.3% (intercept 0.0074, slope 1.06); without the 24 'none found' trials 1.1 / 2.2 / 4.1 / 6.1%; FLS + SBS in place of the main disease 1.1 / 2.2 / 4.0 / 5.9% (slope 0.99); without 2024 MS Stoneville 1.1 / 2.2 / 4.1 / 6.1%; naturally infected trials only 1.0 / 2.2 / 4.2 / 6.2%. Nothing moves by more than 0.4 points.

**Economics at the provisional defaults** (60 bu/A, $12/bu; no product prices): expected benefit by class, none / low / moderate / high: 0.67–0.72 / 1.0–1.5 / 1.5–2.9 / 2.0–4.3 bu/A, i.e. $8 / $12–17 / $19–34 / $24–52 per acre. Highest at high pressure: Lucento $51.5, Topguard EQ $51.2, Revytek $50.8, Miravis Neo $50.6; lowest Quadris $24.4 and Badge SC $27.8. The product cost at which the expected net is 0 at moderate pressure: $8.5 (Quadris) to $24.4 (Lucento, Topguard EQ) for one pass; for the two-pass programs $8.6 (Delaro Complete R3 fb R5) and $11.4 (Miravis Top R3 fb R5). In the none-or-trace class no program covers its $10 application.

**Plot outlier flags** (`pipeline.outliers`, rerun on this export): 8 yield and 20 severity plots at |t| > 4 in the fit's trials, among them single plots at 1–4 bu/A in otherwise normal plots (2024 NE Harvard Revytek 1.7, 2025 KY Princeton 3.7, 2025 VA Suffolk 0.9 bu/A) and 2025 DE Georgetown's check plot 301 (severity 12.8 against 4.3, t 23.6): for the curation team. Flagged, not removed (D34).

**Validation** (`validate soybean-foliar`) needs the parameter file (`validate.setup` reads `params/<crop>.json`): phase 2 runs after phase 3's publish, or `setup` learns to run from fit.json alone.

## Generics grouped by active ingredients, corn and soybean foliar (2026-12-18)

The maintainer, 2026-12-18: generics under different brand names are one product per set of active ingredients, published as `Generic (azoxystrobin + propiconazole)`, kept apart from the branded product they copy. The naming moved into `pipeline/fit/products.py` (`generic_name`, `GENERICS_RULE`), used by both fits; soybean foliar's own `GENERICS` table is gone, its names unchanged (old and new `classify` agree on all 969 soybean foliar rows of the current import). Corn left every generic out until now (D14's "generic-product trials"); it now treats a generic as a product like any other: alone, its own program; tank-mixed with a fungicide or another generic, a tank mix, its own program; with an additive (Impact SIX, Monty's Liquid Carbon), still out under the additive rule. Generics have no corn label range: their rates are kept and counted as unchecked.

Set before the 2026 corn export was opened: `pipeline/data/corn-foliar/` and `trial-data/exports/corn-foliar/` held 235 trials of 2019–2025, none of 2026. A rule change after corn's last published fit (`2026-12-17-0626648`).

**Effect on corn** (`pipeline.fit.corn` run before and after on the same import). Every corn generic is from 2025, so none meets D14's two-year minimum:

| Program | Rows | Trials | Years | Published |
| --- | --- | --- | --- | --- |
| Generic (azoxystrobin + propiconazole) (foliar) | 21 | 21 | 1 | no |
| Priaxor + Generic (propiconazole) (foliar) | 18 | 18 | 1 | no |
| Generic (azoxystrobin) (foliar) | 16 | 16 | 1 | no |
| Lucento + Generic (azoxystrobin) (foliar) | 16 | 16 | 1 | no |
| Generic (azoxystrobin) + Generic (propiconazole) (foliar) | 3 | 3 | 1 | no |

Kept rows 1787 → 1861 (left out 206 → 132); the generic tank mixes with an additive stay out (20 rows, 10 trials, and 2 in the screened 2025 AL Escambia); one Lucento + generic row moved to "rate outside the corn label range" (Lucento's rate) and one to "foliar timing not recorded". The fit's rows (1726, 221 trials), its 19 programs, the fixed effects, variance components, θ, classes, checks, sensitivity fits and parity are identical before and after; only `excluded` and the 2025 table (now with each treatment's outcome) changed. Nothing to republish. The generic programs reach D14's minimum only with a second year of trials (2026 onward).

## Soybean foliar refitted after the maintainer's product answers (2026-12-18, later)

The same module and rules (`e97721b`, plus the generics rule set after the first run, `0e3a00f`, and D38), on the export with the treatment codes' rule (trial-data DI55; imported after `5705454`): the generic azoxystrobin + propiconazole (a Quilt Xcel generic) is one program, `Generic (azoxystrobin + propiconazole)`; 2025 NC's Quilt Xcel at the generic's codes and 2026 MS's 'Quilt' are the generic; 2025 KY's OxiDate 5.0 is its own product (2 trials, out).

- **Rows:** 892 rows (816 before), 23 programs: the generic at R3 (40 trials, θ 0.61) and at R5 (38, θ 0.72) enter; OxiDate 2.0 falls to 5 trials (θ 0.58).
- **Form:** the rule's choice is unchanged, the log damage scale with k = 10 on the log ratio. REML intercept 0.0100 (0.0108 before), disease term 1.188 (1.144); field SD 0.0227 (0.0235).
- **Calibration:** passes (p 0.72): gaps +0.3, +2.2, −1.2, −0.1 points by class (SE 1.0–2.7).
- **θ of the other programs** moves by at most 0.01.

## Soybean foliar refitted on D39's decisions, OxiDate's spelling (2026-12-19)

The same module and rules on the maintainer's decisions (D39: the plan's §3 accepted, after the first fit had been seen): the provisional choices are recorded as decided (`CHOICES`, fit.json's `choices` in place of `provisional`; the report's "Decisions (D39) and the rules"; `RULES_SET` says the decisions came after the first fit), and the economic default yield is 55 bu/A (was 60; $12/bu and $10/acre per application unchanged; no product costs in the fit). The yield-level moderator's centring stays at 60 bu/A (`YIELD_CENTRE`, white mold's): a reference level, not the default. The trial data spell the brand **OxiDate 2.0 / 5.0** (was 'Oxidate'; trial-data DI43): re-exported 2026-12-19, where only the spelling changed in the treatments (7 soybean foliar rows, 26 white mold rows) and the product tables; the ingested tables are identical apart from the name.

- **Unchanged:** 892 rows, 97 trials, 23 programs; the form (log damage, k = 10, log ratio), every coefficient, θ, the field SDs, the expected benefits as proportions, and the calibration (passes; the floor $2 / $660 = 0.30 points, was 0.28).
- **Economics at 55 bu/A:** every bu/A and $/A benefit × 55/60. Moderate class, single sprays: the product cost at which the expected net is 0 is $6.72–21.88, median $17.99 (was $8.24–24.77, median $20.54); D39's "$19–21" was at 60 bu/A.
- **Materiality at the lower revenue:** the state moderator's median |Δ net| falls from $2.07 to $1.90/acre (threshold $2.00), so it is now not material; it was not adopted either way (leave-site-out gain +0.1 ± 0.3, under its 2 SE bar). The other tests' |Δ net| fall by the same 8%, with no other verdict changing.

## Soybean foliar published: `2026-12-19-f4af054` (phases 3 and 4, 2026-12-19)

The first `params/soybean-foliar.json`, from fit.json of 2026-12-19 (97 trials, 892 rows, 2022–2026, 23 programs; log damage form, k = 10, log response ratio, D37) at pipeline commit 5e111bc (clean). The crop has no legacy app: `publish.BASES` holds its name ("Soybean: foliar diseases", D39 (1)), inputs (55 bu/acre up to 100, $12/bu, $10/acre per application, severity 0–50% in steps of 0.1) and no citation; ids 1–23 in fit.json's order (`SURVEY_IDS`); default costs from `pipeline/costs.py` (18 priced at the 2024–25 U.S. cost summary's medians, basis `survey`; Viatude, Badge SC, the chlorothalonil + Folicur + Topsin mix, Topsin 4.5 FL and OxiDate 2.0 null), the survey's file and SHA-256 in `provenance.cost_source`. Default class moderate (5–20%, severity 11.9). `bayes.py` prices its economics comparison from the same survey costs (unpriced programs left out). Priors unchanged (D23).

- **Gates (D28), all pass.** Convergence: max split R-hat 1.0018, min ESS 1919, 0 divergences (4 × 2000 + 2000). The Bayesian problem's REML reproduces fit.json to 0 SE. Calibration by class: gaps +0.003 (SE 0.010), +0.022 (0.016), −0.012 (0.027), −0.001 (0.012) on the log scale; joint p 0.72. Realism through the API: 23 sweeps, largest kink 1.74 (limit 2); no program off zero at zero or above its data.
- **Coefficients:** REML intercept 0.0100 (SE 0.0059), disease term 1.188 (0.216); posterior means 0.0096, 1.159. Posterior means within 0.36 REML SE of REML over 46 program terms.
- **Diagnostics.** Field SD published / REML by class: 0.0141 / 0.0135 (none or trace), 0.0191 / 0.0206 (low), 0.0283 / 0.0321 (moderate), 0.0401 / 0.0450 (high), all inside the reporting line; the posterior gives the year grouping (REML 0) about 10% of the field variance. Prior sensitivity: the field SD at 11.9% is 0.0270 / 0.0283 / 0.0278 under the heterogeneity priors × 0.5 / × 1 / × 2; the chance to break even moves by at most 0.010 and the expected net by at most $0.32, no rank changes under the heterogeneity priors, 2 under the program-SD priors. Pays nowhere over 0–50% at the defaults: the two R3 fb R5 programs. The closed form against the posterior predictive (`bayes.md`): chance to break even within 0.086 (mean 0.031).
- **Served at the defaults** (moderate class, 55 bu/A, $12/bu, survey costs): 4 of 18 priced programs expected to pay: Topguard EQ @ R3 $9.13 (95% −3.47 to 21.90, chance 0.66), generic azoxystrobin + propiconazole @ R3 $5.21 (0.59), Affiance @ R3 $5.07 (0.58), Lucento @ R3 $0.29 (0.49); Miravis Top @ R3 −$0.18, Quadris @ R3 −$0.90, Delaro Complete @ R3 −$5.27; the two-spray programs −$31 and −$41. The single sprays sit near breakeven, so the interim costs decide most ranks (D39 (6)): a republish on the maintainer's prices will move them.
- **API (phase 4):** `soybean-foliar` in `params.CROPS`, the schema's literal and `mcp.Crop`; routes `/v1/roi/soybean-foliar` and `/sweep`, operation ids `roi_soybean_foliar` / `sweep_soybean_foliar`, schema names `SoybeanFoliar…`. The web app's crop list is its own (`catalog.ts`): the crop is not in the UI until phase 5.
- **White mold's name** becomes "Soybean: white mold" at its next publish (`publish.NAMES`); its file is unchanged.

## Soybean foliar: leave-one-year-out validation (phase 2, 2026-12-19)

`pipeline/validate.py soybean-foliar --compare-scales` on the published model (`2026-12-19-f4af054`; REML refitted per fold, every rule frozen as for the other crops; no code change was needed for a 5-year crop). 97 held-out trials, 892 rows, folds 2022–2026 (10, 20, 24, 26, 17 trials); 7 rows predicted from the mean (programs absent from training: 2025's additions held out in 2025's fold). Reports: `build/soybean-foliar/validation.md`, `validation_proportion.md`, `validation_compare_proportion.md`.

- **Verdict: FAIL on C4 alone** (the low class's chance to break even); C1, C2, C3 and C5 pass.
  - *C1:* bias by class (points, proportion scale) +0.8 ± 1.1, +2.8 ± 1.8, −0.2 ± 2.8, −0.4 ± 1.3.
  - *C2:* 95% coverage 0.939, 80% 0.807 overall. By class, 95% / 80% / z²: none or trace 0.969 / 0.849 / 0.81; low 0.949 / 0.795 / 1.00; moderate 0.871 / 0.701 / 1.90 (± 0.55); high 0.952 / 0.867 / 0.74.
  - *C3:* Brier skill +0.046 (95% 0.013 to 0.079); no reliability bin misses.
  - *C4:* the low class's published chance 0.196 against 0.499 implied by the held-out residuals (gap −0.30, 95% −0.48 to +0.18; κ 2.5); the other classes within 0.07. The posterior check agrees with the published chance (0.213). The gap rests on one or two trials: without 2024 MS Stoneville (DI46's odd trial: frogeye rated 1 on every plot, +42% yield; held-out z +2.2) it is −0.12 (κ 1.0), and without 2023 KY Bowling Green as well +0.003.
  - *C5:* the years' standardised mean residuals −0.35, +0.42, +0.35, +1.06, −0.96; χ² p 0.78, extra between-year SD 0.
  - *Held-out calibration by class* (6b, a report): gaps +$1.86, +$16.15, −$4.61, −$4.12 per acre at the default revenue (SE $7–19).
  - With the published field SD (section 7, a diagnostic): the same verdict; the published field SD is 0.83× the folds' REML on average.
- **The scale (D35, R3; `--compare-scales`):** the proportional challenger against the published log ratio: held-out log density −7.0 ± 12.9 over 97 trials (better in 41%; detectable at 80%: 36.6), fixes none, adds none (it fails C4 in the low class as well: 0.262 against 0.525). Jacobian-adjusted ML ΔAIC +9.1. A tie on the arbiter, which AIC breaks: **the log response ratio stays** (as D37 for corn and white mold).
- **Analysis 8 (D35 package 6), high-class spread:** 18 held-out environments, 165 rows: 95% coverage 0.952 ± 0.020, 80% 0.867 ± 0.053, z² 0.74 ± 0.19; every high-class trial mean inside its 95% interval (trial-mean z² 0.62). With the published field SD 0.927 / 0.855 / 0.87. Nothing says the high class's spread is understated; if anything it is a little wide. As white mold's, a weak check (18 environments).
- **The moderate class's spread** (the fit's leave-trial-out z² 2.36): leave-one-year-out shows the same. Trial means' z² 2.41 (median 0.81), 16 of 21 trial means inside their 95% interval; the rows' z² 1.90, inside C2's range but near its top. Three 2026 trials carry it, all open questions to the trial teams (trial-data F14, DI48):

  | Trial | Main disease | Untreated severity | Benefit (trial mean) | Held-out z |
  | --- | --- | --- | --- | --- |
  | 2026 NE Concord | Septoria brown spot | 13.8% | +40% (every treatment +13 to +55% over a 37 bu/A check; treated severity 13.6%, no control) | +4.0 |
  | 2026 AL Tallassee | frogeye leaf spot | 19.9% | −18% (yields 9–72 bu/A within treatments) | −2.8 |
  | 2026 OH South Charleston | Septoria brown spot | 6.3% | −18% (every treatment 9–26% below a 76 bu/A check) | −2.5 |
  | 2024 VA Suffolk | frogeye leaf spot | 16.3% | −8% | −2.3 |
  | 2023 MI Lansing | Septoria brown spot | 5.5% | +14% | +2.0 |

  Without Concord the moderate z² is 1.73; without the three 2026 trials 1.13. 2026's six moderate trials average 5.06, the other fifteen 1.35. *Raw class means* (trial means of the proportional benefit): 1.7%, 4.9%, 3.8%, 6.2% (medians 1.4%, 2.4%, 3.9%, 6.5%) against the held-out predictions 1.4%, 2.5%, 4.5%, 6.8%; the moderate class's mean agrees, its SD over trials (12.9 points) is the largest (low 9.2, high 5.4). So the spread is three suspect trials, not the model's field SD; nothing to change in the model until F14 is answered.
- **θ by year per program** (`explore/theta_by_year.py`, new: the ratio of sums per program × year with its trial-clustered SE, unpooled; `build/soybean-foliar/theta_by_year.md`). No program's 2026 θ differs from its earlier years beyond its SE: Delaro Complete @ R3 0.50 ± 0.15 (9 trials) against 0.49 over 2022–25 (z +0.1); Miravis Top @ R3 0.48 ± 0.43 (2 trials) against 0.57 (z −0.2); Revytek @ R3 one trial. Among the 2025–26 programs the largest moves are Delaro Complete @ R3 fb R5 0.75 → 0.48 (z −1.9) and Badge SC 0.85 → 0.63 (z −1.8). Pooled over programs (program-years of ≥ 5 trials, inverse-variance weights; the SEs ignore between-program spread), each year's θ against the program's all-years θ: 2022 ×1.10, 2023 ×1.07, 2024 ×0.88 (± 0.06 on the log scale), 2025 ×1.07, 2026 ×0.91 (± 0.07). The year shifts go both ways, with 2024 the lowest for most of the 2022–24 programs (Delaro Complete 0.68, 0.49, 0.30, 0.44, 0.50 over 2022–26; the chlorothalonil mix 0.64, 0.71, 0.31): year-to-year rating differences (F6), not a steady trend. By the plan's rule nothing goes in the parameter file's notes for 2026.

## White mold republished for the shared soybean inputs: `2026-12-19-10f1dfd` (2026-12-19)

The maintainer asked for one yield and price input for both soybean crops (`publish.SOYBEAN_INPUTS`, commit 14703c4: 55 bu/acre, 1–100; $12/bu, 0.01–18); white mold's file had the legacy maximum of 80 bu/acre. The republish also brings its display name "Soybean: white mold" (`publish.NAMES`, D39). Only these were wanted, so the model was checked first.

- **Refit** (`pipeline.fit.soybean`) on the 2026-12-19 export (product tables of 2026-12-18; OxiDate's spelling, 26 white mold treatment rows) and session 22's shared rules (form selection counts realism (1), (2), (5); zero at zero reported only). Against fit.json of 2026-12-17: the rows identical but for the spelling (157 rows, 25 trials, 11 published programs); the form (linear in disease_diff, log scale), every coefficient and covariance, θ, the variance components, field SD and calibration (passed, joint p 0.251) identical to 1e-6. The one change is a rejected candidate's count: the form through the origin has 15 realism violations under the new rule (was 30), still not admissible.
- **Bayesian model** (`pipeline.fit.bayes soybean`) and **publish** (from clean commit 14703c4): the posterior identical (same seed, same problem): R-hat 1.0012, ESS 2772, calibration p 0.251, kink 0.00; publish.md differs from 52c76bb's only in the version, dates and fit.json's hash.
- **The file against `2026-12-17-52c76bb`:** `name` "Soybean: white mold" (was "Soybean (white mold)"), `inputs.yield.max` 100 (was 80), the version, provenance (export date and checksums, fit and publish dates, pipeline commit) and `form.chosen_by`'s rule text. Programs, coefficients, field SD and classes unchanged. Served at the defaults (moderate or high, 55 bu/acre, $12/bu): 0 / 1 / 6 of 8 priced programs pay by class; Endura @ R3 +$79.65 (95% +$5.90 to +$158.87), chance 0.72. `bin/types`: the OpenAPI maximum and description, the soybean fixtures.

## The product catalog and the republish for parts (D40, D41, 2026-12-20)

**The catalog** (`pipeline/products.py` → `params/products.json`, `2026-12-20-be3ea40`, from clean commit b230842): 33 products, one default price per product and unit for every crop. 24 priced: 21 from the 2024–25 U.S. fungicide cost summary (U.S. median ÷ its column's rate: Adastrio, Affiance, Aproach, Aproach Prima, Delaro Complete, Endura (per oz), Headline AMP, Lucento, Miravis Neo, Miravis Top, Priaxor, Proline, Quadris, Quilt Xcel, Revytek, Tilt, Topguard EQ, Trivapro, Veltyma, Xyway LFR, the generic azoxystrobin + propiconazole, fluazinam from Omega 500F), 3 from a legacy default per unit (Delaro: its column gives no rate; Cobra; Headline, which the summary prices only as Headline SC). 9 without: Badge SC, chlorothalonil 720, Domark, Folicur, Heads Up and OxiDate 2.0 (per application), Topsin 4.5 FL, Viatude. Each product's source: `docs/source-data.md`, *Product prices*.

**Cents.** One application is priced to the cent, half-up (`cpn_roi.products.application_cost`, floor(price × rate × 100 + 0.5 + 1e-6) / 100). Python's `round` gave Proline $26.38 from the summary's $26.385 (stored as 26.38499…) and would have moved its default; the half-up rule keeps $26.39 and makes Endura's $33.425 $33.43.

**The defaults that moved** (at the catalog's prices against each crop file's last default; `pipeline/products.py`, `MOVES`; every other program's default is unchanged to the cent):

| Crop | Program | Was | Now | Why |
| --- | --- | --- | --- | --- |
| corn | Quilt Xcel (foliar) | $10.50 | $14.27 | L34: the legacy default was the rate; the summary's median |
| white mold | Delaro Complete @ R3 | $27.03 | $23.44 | the summary's price (corn's and soybean foliar's) in place of the retailer quotes (L35) |
| white mold | Endura @ R3 | $41.32 | $33.43 | the summary's $33.425 at 8 oz (4 quotes, $4.48–$48.96) |
| white mold | Endura @ Sporecaster | $41.32 | $33.43 | as Endura @ R3 |
| white mold | Endura @ R1 fb R3 | $82.64 | $66.86 | 2 × Endura |
| white mold | Miravis Neo @ R3 | $27.92 | $27.69 | the summary's $1.7307/fl oz at white mold's 16 fl oz |
| white mold | fluazinam @ R3 | $59.04 | $58.75 | the summary's Omega 500F |
| white mold | fluazinam @ R1 fb Miravis Neo @ R3 | $86.96 | $86.44 | $58.75 + $27.69 |
| alfalfa | Aproach | $13.59 | $10.23 | the summary's $1.705/fl oz (priced at 8) at 6 fl oz |
| alfalfa | Priaxor | $17.81 | $15.28 | the summary's $3.82/fl oz (priced at 5) at 4 fl oz |
| alfalfa | Quadris | $14.77 | $10.80 | the summary's $1.20/fl oz at alfalfa's 9 fl oz |

**The republish** (`pipeline.publish`, from clean commit b230842; corn from 67619b0): each program's `parts` in place of `default_cost`, `default_cost_basis`, `default_cost_source`; no `provenance.cost_source`; a new `info` check, *product parts and default costs*, with the moves. With it the waiting text fixes: Endura's rate "8 oz" (white mold, `RATE_FIX`), soybean foliar's severity scale "% of leaf area with the main foliar disease" (without ", late in the season"). For white mold, soybean foliar and alfalfa the posteriors are identical to the files replaced (same seed, same problems; every coefficient, covariance, θ and field SD the same): the differences are the parts, the cost fields, the version, publish date and commit, and the checks that depend on costs. Corn's model moved a little, on data (below).

- **White mold** `2026-12-19-a3bbf32` (was `2026-12-19-10f1dfd`): at the defaults still 6 of 8 priced programs expected to pay; prior sensitivity's rank-change counts trade places between the program-SD × 0.5 and × 2 lines (2 of 8 change rank under × 2, was under × 0.5).
- **Soybean foliar** `2026-12-19-cc0787e` (was `2026-12-19-f4af054`): no cost moves; its program notes on missing costs moved to the products' notes in the catalog.
- **Alfalfa** `2026-12-17-e130e6f` (was `2026-12-16-52195fb`; `--allow-miscalibration`, as since 2026-12-12): its fit.json of 2026-12-17 on the same rows (the export's product tables re-exported; their checksums in the file), with `form.scale` and `provenance.references`, schema fields added since its last publish. Pays nowhere: none (was Aproach, now $10.23); still no program expected to pay at the defaults. `bayes.md` is stale for this fit.json (the comparison report, not the publish).
- **Corn** `2026-12-20-6dfda77` (was `2026-12-17-0626648`): **refitted, not costs only.** Its fit.json predated the 2026-12-19 export (fit.json is checked against the ingest), and that export carries the 2026-12-18 Ontario fix (D38, trial-data: 2019–20 ON Chatham-Kent's 'Quilt' is Quilt Xcel; "Corn's Quilt Xcel program gains these 2 trials at its next refit"). `pipeline.fit.corn` (50 min) on it: 1729 rows (was 1726), 234 trials; the same 19 programs, form, terms and choices; Quilt Xcel 35 trials (was 33; θ 0.566, was 0.512); calibration passes (p 0.884); every coefficient within 0.11 of its SE of the last publish (the largest Quilt Xcel's intercept); field SD at no disease 0.0214 (was 0.0214); R-hat 1.0042, ESS 1191. At the same prices the served answer at the defaults moves by at most $0.55/acre in expected net and 0.008 in the chance to break even; 10 programs expected to pay before and after; Quilt Xcel 6th → 8th, Headline AMP and Veltyma swap. With its new price ($14.27, was $10.50) Quilt Xcel is the one cost move. `bayes.md` is stale for this fit.json (the comparison report).

## The catalog's sources and quotes, Domark and Heads Up priced, the pricing sheet's rates (D41, 2026-12-20)

The maintainer's decisions of 2026-12-20 on the catalog: the default-price adjustment widens to ±25% (`PRICE_CHANGE_LIMIT`); Domark and Heads Up take the soybean program cost workbook's retailer quotes (a new basis, `retailer`); white mold prices Miravis Neo, and alfalfa Quadris, at the pricing sheet's "Rate to price at" (`docs/plans/9-product-prices.csv`), for now (the rate basis is the maintainer's to settle); each product's source is written for users, with the full provenance and the quotes beside it.

**The catalog** `2026-12-20-95cb92e` (was `2026-12-20-be3ea40`; from clean commit bd71864):
- `default_price_source` is now short and for users ("2024–25 U.S. fungicide cost summary", "Retailer quotes (soybean program costs, 2025)", "The earlier calculator's default (its 2025 alfalfa cost survey)"); `default_price_detail` keeps the file, column or row, quotes and arithmetic; `default_price_quotes` gives `{count, low, high}` in $ per the product's unit (a per-acre quote ÷ the rate it was quoted at) for the summary's prices, the retailer prices, and the legacy defaults known to be a median of quotes (Cobra: the retailer workbook's 3; Delaro: the summary's rate-less column, 6, read at 8 fl oz). Headline's (the 2025 alfalfa cost survey's 9 quotes) are not read: null.
- **The retailer workbook** (`trial-data/data/costs/raw/soybean-program-costs.xlsx`, created 2025-04-25, SHA-256 as in the manifest; `pipeline.costs.read_retailer`, sheet "Product Price Points"): each quote per gallon, oz or 200 oz read as $ per unit and checked against the workbook's own median at the row's rate. **Domark** $1.9053/fl oz: 2 quotes, $243.75 and $244.00/gal ($1.9043 and $1.9062/fl oz), $9.53 at 5 fl oz. **Heads Up** $6.00 per application: 1 quote, $2,400 per 200 oz ($12.00/oz) at the workbook's 0.5 oz/acre. (The check catches one row the catalog doesn't use: Lucento's median, $17.62, uses only the second of its two prices.)
- **Endura's quotes:** 4 in the summary, $4.48, $31.25, $35.60 and $48.96/acre at 8 oz; the $4.48 looks like a price per oz (the median would be $35.60 without it). Kept, per the maintainer; noted on the product.

**The defaults that moved** (against `PREVIOUS`, the pre-D41 defaults; `MOVES`):

| Crop | Program | Pre-D41 | Catalog be3ea40 | Now | Why |
| --- | --- | --- | --- | --- | --- |
| white mold | Miravis Neo @ R3 | $27.92 | $27.69 | $23.71 | at 13.7 fl oz, the pricing sheet's rate (was 16) |
| white mold | fluazinam @ R1 fb Miravis Neo @ R3 | $86.96 | $86.44 | $82.46 | $58.75 + Miravis Neo's $23.71 |
| white mold | Cobra @ V4/V5 fb Domark @ R3 | none | none | $12.23 | $2.70 + Domark $9.53 |
| white mold | Heads Up @ planting (seed treatment) | none | none | $6.00 | Heads Up's retailer quote |
| white mold | Heads Up @ planting fb Domark @ R3 | none | none | $15.53 | $6.00 + $9.53 |
| alfalfa | Quadris | $14.77 | $10.80 | $7.20 | at 6 fl oz, the pricing sheet's rate (was 9) |

**The republish, costs only** (`pipeline.publish`, from clean commit c25846c): the posteriors are identical to the files replaced (every coefficient, covariance, θ and field SD); the parts, rate texts ("13.7 fl oz", "16 + 13.7 fl oz"; alfalfa "6 fl oz/a", `RATE_FIX`), the cost-dependent checks, the commit and the version change.
- **White mold** `2026-12-19-86a29f6` (was `2026-12-19-a3bbf32`): every program priced (11 of 11, was 8); at the default class and costs 9 of 11 expected to pay; Endura @ R3 first.
- **Alfalfa** `2026-12-17-1f092e4` (was `2026-12-17-e130e6f`; `--allow-miscalibration`, as since 2026-12-12): still no program expected to pay at the defaults; Quadris ($7.20) now first.

## Endura's per-oz quote read per acre: the catalog `2026-12-20-809fe39` (2026-12-20)

The maintainer: one of the 2024–25 U.S. cost summary's four Endura quotes, MW10's $4.48 "at 8 oz/A", is a price per oz ($0.56/oz against the other quotes' $3.91–$6.12/oz; MW10's other cells are per-acre prices). The survey reader now reads it as $4.48 × 8 = $35.84/acre (`pipeline/costs.py`, `QUOTE_FIX`: the workbook's own median is checked on the cells as written, the fixed cell must still hold $4.48, and the column's median is recomputed). Endura's median is $35.72 at 8 oz ($4.4650/oz; the summary printed $33.425); its quotes $31.25–$48.96.

**The catalog** `2026-12-20-809fe39` (was `2026-12-20-95cb92e`). No crop republished: the programs are priced from the catalog when served (D41).

| Crop | Program | Before | Now |
| --- | --- | --- | --- |
| white mold | Endura @ R3 | $33.43 | $35.72 |
| white mold | Endura @ Sporecaster | $33.43 | $35.72 |
| white mold | Endura @ R1 fb R3 | $66.86 | $71.44 |

The white mold file's publish-time check details still cite the earlier catalog and Endura's $33.43 until its next publish.

## "Non-treated" in every published text: the four crops and corn's efficacy republished (D42, 2026-12-21)

The trial-data export of 2026-12-21 words the check "non-treated" in treatment names (only `treatments.csv` and `products.csv` changed; the ingested tables are byte-identical). Every crop was refit on the same rows (`fit_rows.csv` unchanged) with the new wording in its scale labels and rules.

- **White mold** `2026-12-21-8ccc680`, **soybean foliar** `2026-12-21-d730e4c`, **alfalfa** `2026-12-21-3f5a2af` (`--allow-miscalibration`, as since 2026-12-12): text only, no number changed. White mold's moderator diagnostics moved by cents ($8.52 → $8.50 median |Δ net|), from the D41 prices since its 2026-12-19 fit.
- **Corn's efficacy** `2026-12-21-b120f28`: the second pass the order calls for (the 2026-12-17 efficacy fit was on the rows before corn's 2026-12-20 refit): 1,581 rows (was 1,578), one cell 7 → 9 trials; θ moved in the third decimal (severity overall 0.3562 → 0.3564).
- **Corn** `2026-12-21-bf474e5` (was `2026-12-20-6dfda77`): θ by disease from that efficacy fit, so the coefficients moved a little (the disease-difference slope 0.6870 → 0.6852). At the defaults the ranking is unchanged; expected net moved at most $0.15/acre, the chance to break even at most 0.18 points.

`bayes.md` is stale for every crop (a comparison report, not on the publish path).

## White mold republished: classes held at DIX 40, Heads Up out (D43, D44; plan 12, items 1, 4 and 55; 2026-12-23)

Refitted on the same rows (`fit_rows.csv` and every coefficient identical), then the catalog `2026-12-23-62ce316` (was `2026-12-20-809fe39`: Heads Up removed, nothing else) and **white mold** `2026-12-23-2f30321` (was `2026-12-21-8ccc680`), from clean commit 042fcc3. For the 9 programs kept, the coefficients, covariances, θ and field SD are identical to the file replaced: the differences are the class's severities, the programs left out, and what the file says of itself.

At the defaults (moderate or high, 55 bu/acre, $12, the catalog's prices):

| Program | Net, before | Net, now | 95% interval, now | Chance, before → now |
| --- | --- | --- | --- | --- |
| Endura @ R3 | +$85.25 | +$54.24 | −$2.64 to +$114.46 | 0.747 → 0.732 |
| Endura @ Sporecaster | +$81.38 | +$50.12 | −$13.77 to +$118.26 | 0.727 → 0.710 |
| Cobra @ V4/V5 | +$62.50 | +$45.97 | −$0.40 to +$94.66 | 0.723 → 0.718 |
| Endura @ R1 fb R3 | +$77.82 | +$36.80 | −$35.52 to +$114.39 | 0.659 → 0.632 |
| Delaro Complete @ R3 | +$42.07 | +$25.99 | −$26.95 to +$81.99 | 0.623 → 0.611 |
| Cobra @ V4/V5 fb Domark @ R3 | +$33.18 | +$17.31 | −$55.29 to +$95.87 | 0.573 → 0.559 |
| Miravis Neo @ R3 | +$16.32 | +$5.33 | −$48.53 to +$62.43 | 0.516 → 0.502 |
| fluazinam @ R3 | −$2.22 | −$16.94 | −$81.26 to +$51.99 | 0.413 → 0.386 |
| fluazinam @ R1 fb Miravis Neo @ R3 | −$18.61 | −$39.48 | −$95.77 to +$20.25 | 0.329 → 0.283 |

- **Expected to pay** by class (none or trace / low / moderate or high): 0 / 1 / 7 of 9 (was 0 / 2 / 9 of 11; of the 9 kept, 7 before too). Cobra @ V4/V5 passes Endura @ R1 fb R3 for third.
- **Heads Up**, before: +$32.36 (chance 0.61) alone, +$22.74 (0.55) before Domark.
- **The file:** trials 2017–2024 (was "2019–2024", the published programs' years); 15 programs fitted, 9 published (a note said 8); the signs and losses checks over published programs (one flag each, fluazinam @ R1 fb Miravis Neo @ R3).
- **Sampler:** R-hat 1.0012, ESS 2772, no divergences. **Prior sensitivity:** at most $5.27 and 0.022, no program changes rank.
- **Leave-one-year-out** (`validate soybean`, now over the 9 programs, 112 held-out rows): passes, C2 0.946 and 0.830, C3 skill 0.12, C5 p 0.36. Its ranking tables hold classes at the input's maximum too.
- **Republished the same day** as `2026-12-23-4be3467` (was `2026-12-23-2f30321`), wording only: the note on Heads Up said it had no white mold claim; its label claims it as a seed treatment. Every number is the same.

## Corn refitted without the copied trial, and the year slope tried (plan 12, items 2, 12, 15 and 20; 2026-12-23, not published)

**The data.** 2019_WI_Columbia_2, a copy of 2019_WI_Columbia (trial-data DI56), is withheld: 234 trials exported (was 235), 220 trials and 1,710 rows in the fit (was 221 and 1,729).

**Efficacy** (1,562 rows, 153 trials; was 1,581 and 154): 78 reported cells (was 79: Revytek against tar spot has 2 trials, under the minimum of 3). Mean control moves by at most 0.1 points but for tar spot, 40.5% → 41.4%. The largest cell move is Trivapro against tar spot, 3.4 points more control.

**θ over the disease mix** has its SE from the covariance between a program's diseases (they were taken as independent): 12–48% larger, θ itself unchanged by it.

**The comparisons on the published structure** (the site slope and the inoculation term in every fit; they ran without both): the rule picks the published form, 14.4 ML AIC ahead of the linear form (was 4.3) and 13.5 ahead of the next admissible one; region's effect is $1.40/acre with a gain of 0.1 ± 0.2 (was $8.18); disease, yield level and trial type add nothing; foliar timing gains 5.6 ± 4.0. No moderator is adopted.

**REML:** β₀ 0.0089 (SE 0.0038), β₁ 0.681 (0.134), inoculated 0.025 (0.0075), site slope SD 0.44. Calibration p 0.90, the largest class gap 0.5 points (moderate, SE 0.6).

**A trial publish** (no prior-sensitivity refits, not kept) passes every gate: R-hat 1.0032, ESS 1160, no divergences. Against `2026-12-21-bf474e5` at the defaults: moderate returns +$0.04 to +$0.46/acre, 10 of 19 expected to pay as before, Quadris first at +$7.32; high −$1.30 to +$0.05, where D44 now holds the 16 trials above 50% at 50.

**The year slope** (`explore/corn_slopes.py`, against the site slope alone, which is published):

| | Site slope | Site + year slopes |
| --- | --- | --- |
| −2 log restricted likelihood | −5856.6 | −5865.6 (boundary p 0.001) |
| Disease slope (SE) | 0.681 (0.134) | 0.686 (0.197) |
| Robust (CR2) / model SE, by trial / year / site | 0.92 / 1.30 / 1.17 | 0.63 / 0.96 / 0.80 |
| Leave-trial-out | | +4.9 ± 4.0 |
| Leave-one-year-out | fails C4 (low) | fails C4 (low; moderate at −0.11 against the 0.10 limit) |
| Cover 95 / 80, C3 skill, C5 p | 0.939 / 0.802, 0.050, 0.42 | 0.942 / 0.806, 0.050, 0.43 |
| Field variance of the slope (posterior; REML) | 0.226; 0.194 | 0.495; 0.346 |
| Median 95% half-width, moderate / high | $11.9 / $19.2 | $16.0 / $28.2 |
| Programs with the whole range above $0 at high pressure | 9 | 0 |

Trial + site slopes fit as well as site + year (−5866.2; leave-trial-out +5.1 ± 4.6) but leave the slope's SE at 0.134. Expected returns differ by at most $2.00 (high) and chances by at most 0.03. The trial publish of site + year is refused by the realism rule's (5) on 1 of 114 sweeps: Xyway LFR fb Trivapro against southern rust has an SE of 0.0057 at no disease, the same as with the site slope alone (0.0056), but its SE inside its own trials' range rose, so the ratio falls below a half. The numbers above are from a scratch copy, published there by override. **Adopted the same day (D46)**, with the rule amended: the same file passes it. The refit for publishing was started on 2026-12-23.

## Corn published with the year slope: `2026-12-23-a550a57` (D44, D46; plan 12, items 2, 12, 15 and 20; 2026-12-23)

The refit started above finished as the scratch run had it: REML −5865.6, slope variances 0.197 (site) and 0.149 (year), β₁ 0.686 (SE 0.197), β₀ 0.0078 (0.0033), calibration p 0.89. Published from clean commit 1a32520, the efficacy first:

- **Corn's efficacy** `2026-12-23-754ad7f` (was `2026-12-21-b120f28`): 1,562 rows, 153 trials, 78 cells.
- **Corn** `2026-12-23-a550a57` (was `2026-12-21-bf474e5`): 220 trials, 1,710 rows. Four things changed at once: the copied trial is out, θ's SE uses the diseases' covariance, the year slope is in, and the high class holds its 16 trials above 50% at 50 (D44).

At the defaults (180 bu/acre, $5, the catalog's prices), before → now; the intervals are the new 95% ones:

| Program | Moderate: net | 95% interval | Chance | High: net | 95% interval | Chance |
| --- | --- | --- | --- | --- | --- | --- |
| Quadris (foliar) | +$7.01 → +$7.54 | −$6.75 to +$21.99 | 0.59 → 0.59 | +$20.01 → +$20.24 | −$2.61 to +$43.50 | 0.65 → 0.65 |
| Tilt (foliar) | +$5.83 → +$5.99 | −$7.14 to +$19.25 | 0.58 → 0.58 | +$16.16 → +$15.92 | −$3.97 to +$36.14 | 0.63 → 0.63 |
| Topguard EQ (foliar) | +$5.60 → +$5.99 | −$11.23 to +$23.45 | 0.56 → 0.55 | +$23.92 → +$23.87 | −$5.80 to +$54.25 | 0.66 → 0.65 |
| Revytek (foliar) | +$4.53 → +$5.60 | −$13.84 to +$25.34 | 0.53 → 0.53 | +$29.86 → +$30.56 | −$4.75 to +$66.85 | 0.68 → 0.66 |
| Adastrio (foliar) | +$4.54 → +$4.96 | −$13.10 to +$23.29 | 0.54 → 0.53 | +$26.90 → +$26.80 | −$5.41 to +$59.83 | 0.67 → 0.65 |
| Veltyma (foliar) | +$2.25 → +$3.28 | −$15.29 to +$22.13 | 0.50 → 0.51 | +$27.75 → +$28.50 | −$6.16 to +$64.10 | 0.67 → 0.65 |
| Headline AMP (foliar) | +$2.67 → +$2.84 | −$11.30 to +$17.15 | 0.52 → 0.52 | +$17.97 → +$17.69 | −$6.27 to +$42.11 | 0.63 → 0.62 |
| Quilt Xcel (foliar) | +$1.97 → +$1.97 | −$13.52 to +$17.65 | 0.51 → 0.50 | +$18.75 → +$18.23 | −$7.90 to +$44.90 | 0.63 → 0.62 |
| Trivapro (foliar) | +$1.01 → +$1.65 | −$15.23 to +$18.75 | 0.49 → 0.49 | +$22.02 → +$22.42 | −$7.95 to +$53.52 | 0.64 → 0.63 |
| Miravis Neo (foliar) | +$1.12 → +$1.36 | −$15.24 to +$18.17 | 0.49 → 0.49 | +$21.07 → +$20.81 | −$8.19 to +$50.48 | 0.64 → 0.63 |
| Aproach Prima (foliar) | −$0.61 → −$0.22 | −$14.83 to +$14.57 | 0.47 → 0.48 | +$13.14 → +$13.17 | −$10.52 to +$37.32 | 0.59 → 0.59 |
| Lucento (foliar) | −$1.47 → −$1.21 | −$17.12 to +$14.91 | 0.46 → 0.46 | +$16.17 → +$16.07 | −$11.87 to +$44.63 | 0.61 → 0.60 |
| Delaro (foliar) | −$2.75 → −$3.09 | −$16.82 to +$10.79 | 0.44 → 0.44 | +$10.62 → +$9.74 | −$12.19 to +$32.04 | 0.57 → 0.57 |
| Delaro Complete (foliar) | −$6.15 → −$6.04 | −$21.13 to +$9.24 | 0.39 → 0.40 | +$10.56 → +$10.15 | −$15.85 to +$36.69 | 0.57 → 0.56 |
| Xyway LFR (at planting) | −$9.44 → −$9.62 | −$22.05 to +$2.94 | 0.34 → 0.34 | −$0.96 → −$1.51 | −$18.93 to +$16.15 | 0.48 → 0.47 |
| Proline (foliar) | −$13.18 → −$12.62 | −$26.38 to +$1.29 | 0.29 → 0.31 | −$1.05 → −$0.78 | −$22.60 to +$21.42 | 0.48 → 0.48 |
| Xyway LFR (at planting) fb Topguard EQ (foliar) | −$16.58 → −$16.28 | −$33.46 to +$1.13 | 0.27 → 0.29 | +$1.52 → +$1.37 | −$28.41 to +$31.86 | 0.49 → 0.49 |
| Xyway LFR (at planting) fb Trivapro (foliar) | −$18.89 → −$18.56 | −$40.11 to +$3.36 | 0.26 → 0.29 | +$6.21 → +$5.99 | −$33.32 to +$46.54 | 0.52 → 0.52 |
| Xyway LFR (at planting) fb Lucento (foliar) | −$21.13 → −$20.64 | −$43.21 to +$2.34 | 0.24 → 0.27 | +$3.88 → +$3.89 | −$36.57 to +$45.66 | 0.51 → 0.50 |

- **Expected returns** move −$0.34 to +$1.07 at moderate pressure and −$0.89 to +$0.75 at high; chances by at most 0.034. Expected to pay by class (none or trace / low / moderate / high): 0 / 0 / 10 / 17 of 19, as before; Quadris first at moderate, Revytek at high, as before.
- **The 95% ranges** (median half-width): moderate ±$11.6 → ±$16.0, high ±$19.1 → ±$28.2, low ±$8.9 → ±$9.3. Programs with the whole range above $0 at high pressure: 10 → 0 (with southern rust or gray leaf spot named, 10 → 1 and 11 → 1). With the whole range below $0 at moderate: 4 → 0 (Proline and the three Xyway programs followed by a foliar spray).
- **With a disease named,** the same number of labeled programs is expected to pay in every class (tar spot, southern rust, gray leaf spot, northern corn leaf blight).
- **Sampler:** R-hat 1.0015, ESS 1138, no divergences. Every gate passes; largest kink 1.90 (limit 2). **Prior sensitivity:** at most $0.33 and 0.005, 10 expected to pay under each. The disease term's `field_variance` is 0.495 (REML 0.346).
- **Leave-one-year-out** (`validate corn`, 220 trials): fails C4 only, as before. Low class 0.32 published against 0.15 implied (gap 0.17, 95% −0.02 to +0.32; was 0.20); moderate 0.48 against 0.59 (−0.108 against the 0.10 limit; was −0.100). C2 0.942 and 0.806, C3 skill 0.050, C5 p 0.43. Whether C4 can judge this is plan 12's item 8.

`bayes.md` is stale for corn (a comparison report, not on the publish path).

## The two pass/fail tests reworked; the validation rerun (D47; plan 12, items 6, 8, 9, 10; 2026-12-23)

**C4** against a correct model's gaps (4,000 simulated sets of held-out years), on the rows predicted as served. Published and implied chance, p, and how often a correct model passes 0.10 (the old rule's false failures):

| | None or trace | Low | Moderate | High | Verdict |
| --- | --- | --- | --- | --- | --- |
| Corn (1,510 of 1,710 rows) | 0.04 / 0.01, p 0.94 (30%) | 0.22 / 0.08, 0.74 (65%) | 0.47 / 0.59, 0.44 (48%) | 0.60 / 0.47, 0.24 (42%) | passes (failed C4) |
| Soybean foliar | 0.05 / 0.00, 0.98 (31%) | 0.20 / 0.50, 0.08 (72%) | 0.45 / 0.44, 0.93 (70%) | 0.64 / 0.71, 0.73 (49%) | passes (failed C4) |
| White mold | 0.02 / 0.00, 0.91 (16%) | not judged | not judged | | passes |
| Alfalfa | | 0.01 / 0.00, 0.76 (1%) | 0.09 / 0.08, 0.84 (12%) | not judged | fails C3, C5, as before |

Every other figure is unchanged, but soybean foliar's expected returns in the high class (its decisions table): its last run was before D44, which holds its 2 trials above 50% at 50 (at most $0.65/acre).

**Reliability on naturally infected corn trials** (C3 itself stays on every row): 0.6–0.7 paid 0.52 (76 trials, p 0.15), 0.7–0.8 paid 0.49 (24 trials, p 0.07; four trials of 2022 paid 0.19); 0.7 or more, 0.73 given, 0.48 paid, p 0.06. A correct model misses at least one of C3's bins in 18% of runs on these rows, 10% on all of corn's, 9% on soybean foliar's.

**The calibration gate**, 20,000 data sets simulated from each published fit (variances held, coefficients refitted). Share of correct models refused:

| | Corn | Soybean foliar | Alfalfa | White mold |
| --- | --- | --- | --- | --- |
| 2 SE per class and the joint χ² (until now) | 13.4% | 14.8% | 7.3% | 2.0% |
| t shared over the classes and the joint χ² (D47) | 4.4% | 4.8% | 4.3% | 0.9% |
| A limit set by simulation | 5.0% | 5.0% | 5.0% | 5.0% |

A 2-point miss in one class is caught in corn 45–86% of the time by the new rule, 47–87% by the simulated one, 65–94% by the old. (The review's 21.5% for corn was on the fit without the year slope.)

**Running the years side by side** (`CPN_FIT_WORKERS`): corn's validation 12 → 5 minutes.

## The trials' rates priced, Cobra's odd quote set aside, every crop republished (D44, D48; plan 12, items 17, 26, 27, 46; 2026-12-23)

**The catalog** `2026-12-23-1aa626d` (was `2026-12-23-62ce316`): Cobra $0.3375 → $0.3341/fl oz, the median of $42.40 and $43.14 per gal, with $153.70 set aside. Nothing else changed.

**The crops** (the posteriors are the files' before, every coefficient identical):

- **Corn** `2026-12-23-b99307d` (was `2026-12-23-a550a57`) and **white mold** `2026-12-23-05639eb` (was `2026-12-23-4be3467`): the rates of four programs.
- **Soybean foliar** `2026-12-21-6ef23ba` (was `2026-12-21-d730e4c`): its 2 trials above 50% held at 50 (D44). High pressure moves by at most $0.39/acre, nothing else. Every crop now follows D44, and `params._problems` refuses a file that doesn't.
- **Alfalfa** `2026-12-23-d1a1b42` (was `2026-12-21-3f5a2af`; `--allow-miscalibration`, refitted for the counts, the same numbers): its classes say how many trials their harvests come from (31 from 12, 15 from 8, 4 from 2).

At the default inputs, net $/acre:

| Program | Cost | Moderate | High |
| --- | --- | --- | --- |
| corn, Xyway LFR fb Topguard EQ | $34.97 → $27.86 | −$16.28 → −$9.17 | +$1.37 → +$8.48 |
| corn, Xyway LFR fb Lucento | $41.53 → $31.17 | −$20.64 → −$10.28 | +$3.89 → +$14.25 |
| white mold, Miravis Neo @ R3 | $23.71 → $27.69 | +$5.33 → +$1.35 (moderate or high) | |
| white mold, fluazinam fb Miravis Neo | $82.46 → $67.77 | −$39.48 → −$24.79 (moderate or high) | |
| white mold, Cobra @ V4/V5 | $2.70 → $2.67 | +$45.97 → +$46.00 (moderate or high) | |

As many programs are expected to pay in every class as before (corn 10 of 19 at moderate and 17 at high, white mold 7 of 9). The validation was rerun on the new files: corn, white mold and soybean foliar pass, alfalfa fails C3 and C5, as before.

**Programs side by side** (`explore/head_to_head.py`, item 17): the 76 pairs of corn programs with 20 or more trials in common, their difference in the same trial units against the model's. 4 are beyond 2 SE and none beyond the limit shared over the pairs (the largest: Veltyma over Aproach Prima, 3.7 points against 1.2, z 2.7); mean z² 1.09. Veltyma over Quadris: 2.2 points (SE 0.7) against 1.1. The observed differences are 1.44 times the model's (95% 0.87 to 2.02): the pooling may draw the programs a little too close, which these trials can't settle.

**Corn's full fit rerun in a scratch folder** with the report fixes of plan 12's item 23 (49 minutes, 10 workers; nothing kept): the model is the published one to the last digit (REML −5865.618), and no moderator is adopted. `build/corn/report.md` takes the fixes at corn's next fit.

## Corn: the constant k's sensitivity, and what the disease slopes stand for (plan 12, items 13 and 14; 2026-12-24, nothing published)

REML refits of the published structure (`2026-12-23-b99307d`; REML −5865.618, as `fit.json`) on the same 1710 rows.

**k** (`explore/corn_damage_k.py`), served through `cpn_roi.service` at the defaults, $/acre. At k = 10 the REML fit gives the file's counts (10 and 17), its nets −$0.99 to +$1.67 from the published ones at moderate pressure (mean −$0.21) and −$1.66 to +$3.35 at high (mean +$0.05).

| | ML −2 log L above the best | Leave-trial-out against k = 10 | Largest kink (limit 2) | Moderate: pay, best, median net | High: pay, best, median net |
| --- | --- | --- | --- | --- | --- |
| k = 5 | 1.8 | −1.2 ± 2.1 | 4.39 | 11, Topguard EQ +$7.98, +$2.42 | 17, Revytek +$24.93, +$13.67 |
| k = 10 | 0 | | 1.55 | 10, Quadris +$7.09, +$1.00 | 17, Revytek +$29.02, +$17.42 |
| k = 20 | 2.6 | −1.5 ± 1.6 | 0.54 | 6, Quadris +$6.16, −$1.00 | 19, Revytek +$32.09, +$19.66 |
| k = 50 | 8.8 | −5.0 ± 3.2 | 0.14 | 6, Quadris +$5.42, −$2.43 | 19, Revytek +$33.73, +$22.47 |
| Linear | 20.3 | −9.9 ± 5.7 | 0.00 | 2, Quadris +$3.77, −$5.08 | 19, Revytek +$31.58, +$20.72 |

The published nets moved by these differences give 11, 10, 8, 6 and 2 paying at moderate pressure. k's 95% range by ML is about 4 to 24. The REML criterion itself (−5864.5, −5865.6, −5862.3, −5855.2, −5843.4) isn't comparable between forms: it moves with the disease column's scale. All five pass calibration (p 0.34 to 0.88).

**The slopes** (`explore/corn_slope_split.py`). The disease term split into the severity an average program would face in the trial (the mean over the 19 programs at its disease mix) and the program's departure from it; site and year slopes on each, the fixed effects as published:

| Site and year slopes on | REML against published | SDs, site / year | Leave-trial-out | Field SD, moderate / high (median) | Chance against published, moderate / high |
| --- | --- | --- | --- | --- | --- |
| The whole term (published) | 0 | 0.44 / 0.39 | | 0.032 / 0.053 | |
| Severity | +37.0 | 0.37 / 0.38 | −19.9 ± 6.7 | 0.029 / 0.053 | 0.00 to +0.06 / +0.01 to +0.08 |
| Departure | +9.6 | 0.66 / 0.39 | −3.7 ± 4.5 | 0.028 / 0.050 | −0.06 to 0.00 / −0.04 to 0.00 |
| Both, independent | +7.5 | severity 0.35 / 0.34, departure 0.65 / 0.38 | −2.4 ± 3.9 | 0.029 / 0.050 | −0.05 to 0.00 / −0.04 to 0.00 |
| Whole and departure | −2.0 | whole 0.40 / 0.39, departure 0.40 / 0 | +1.5 ± 1.9 | 0.031 / 0.052 | −0.02 to 0.00 / −0.02 to −0.01 |
| None | +40.0 | | −21.6 ± 7.0 | 0.028 / 0.053 | −0.01 to +0.06 / +0.01 to +0.07 |

- **The review's finding reproduces, but doesn't mean what it was taken to.** Split at one average θ for every trial, the site's SD on severity is 0 and on the departure 0.68. Of 100 data sets simulated from the published whole-term model, 15 show the like (severity under 0.05, departure over 0.4). Severity hardly varies inside a trial, so the trials' intercepts take up that part.
- **The two parts together do tell.** The whole term's lead over the departure alone is 9.6; simulated from the whole term its median is 10.4, and from departure-only slopes 0 of 100 sets reach it.
- **The raw trials agree.** In the 132 trials with enough programs, a trial whose better programs pay more than usual also has a larger average benefit: 0.75 ± 0.19 of what a cost per point would give (simulated: median 0.68 from the whole term, 0.03 from the departure, where 2 of 100 reach 0.75). The spread of trial means by class (7.4 points at high pressure) is matched by every variant (6.9 to 7.1), so it can't choose.
- **Less sure:** the site alone (on the departure with the year on the whole term, REML 3.1 worse). Trials also differ in how far apart their programs' control was (quartiles 0.33 to 1.40 of what the pooled θ gives), which may be part of either slope.

No change to the model.

## Corn republished with a $12 application: `2026-12-23-9e0076e` (D49; plan 12, item 28; 2026-12-24)

Corn's default application cost goes from $10 to $12 per acre, from Iowa State's 2026 custom rate survey (D49). Nothing was refitted: the same `fit.json`, seed and priors, with the prior-sensitivity refits. Every gate passes. The file differs from `2026-12-23-b99307d` in the default, the note citing the survey, two diagnostics computed at the defaults, the version, date and commit. Every coefficient, covariance, field SD, θ and class is identical.

At the defaults, net $/acre with its 95% interval and the chance to break even:

| Class | Expected to pay, of 19 | Best program | At $10 | At $12 |
| --- | --- | --- | --- | --- |
| None or trace | 0 → 0 | Tilt | −$6.67 (−$15.39 to +$2.11), 0.26 | −$8.67 (−$17.39 to +$0.11), 0.20 |
| Low | 0 → 0 | Tilt | −$2.29 (−$11.49 to +$6.98), 0.43 | −$4.29 (−$13.49 to +$4.98), 0.38 |
| Moderate | 10 → 7 | Quadris | +$7.54 (−$6.75 to +$21.99), 0.59 | +$5.54 (−$8.75 to +$19.99), 0.56 |
| High | 17 → 17 | Revytek | +$30.56 (−$4.75 to +$66.85), 0.66 | +$28.56 (−$6.75 to +$64.85), 0.65 |

- **Below $0 now at moderate pressure:** Quilt Xcel (+$1.97 → −$0.03), Trivapro (+$1.65 → −$0.35) and Miravis Neo (+$1.36 → −$0.64). All three are close enough to $0 that the priors' scale moves the count: 7 or 8 pay under the four refits.
- **Every program with a spray is $2.00 lower.** Xyway LFR alone has none and is unchanged, so it moves up one or two places in each class. Proline now pays at no severity from 0 to 50%.
- **The materiality threshold** goes from $3.00 to $3.20 and the calibration floor from 0.33 to 0.36 points. No verdict in `fit.json` changes: every moderator fails on its predictive gain, inoculation is adopted on its Wald test, and no class's calibration gap reaches its SE limit.
- **The validation, rerun, passes C1 to C5.** C1, C2 and C5 don't depend on the cost. C3's skill is 0.050 as before; C4's smallest p is 0.25 (was 0.24).
