# stat-core: numerical and statistical core of the fits

No error found in a served estimate from the shared core. The problems are in a publish gate, alfalfa's θ, and report tables that describe a different corn model from the published one. Scripts: `(scratch, not kept) stat-core/` (a_dense, b_calnull, c_opt, d_theta, e_edge, f_corn, g_theta2, h_mod, i_null, j_alf).

## Findings

### 1. The calibration gate rejects a correct corn model about 1 time in 5
medium | S | reproduced | `pipeline/fit/response.py` `calibration`, `_bins`, `CALIBRATION_RULE`
A form fails if any class has |gap| > 2 SE (and over the floor) OR the joint χ² has p < 0.05. There is no correction for up to four classes, and z from as few as 5 environments is read as normal, not t. I simulated 4000 data sets per crop from each published fit (its own V and predictions, variance components held) and applied the rule. False-failure rate: **corn 21.5%** (class rule alone 21.2%, joint alone 8.3%), soybean foliar 14.8%, alfalfa 7.4%, white mold 1.9%. Reported SEs are also too small for corn's high class (true/reported 1.20: trials share years and sites) and too large for white mold (0.74-0.79: in-sample predictions). Since Q20 lowered the floor from 1 point to 0.30-0.33, the floor no longer protects corn or soybean foliar.
Affects: the next refit or 2026 data, where a sound fit could be refused or a form thrown out in step 1. No current verdict changes: alfalfa's failure stands (Monte Carlo p 0.024 against the reported 0.022).
Fix: a per-class bar from t(k-1), Bonferroni over the gated classes. In the same simulation that gives 8.4% for corn and 4.8% for soybean foliar. Better: gap SEs from the model's covariance.
Maintainer's choice: yes (it is a recorded rule, D19/Q20).

### 2. Alfalfa's one θ for every program, and its narrow SE, rest on one unpublished program with 3 trials
medium | S-M | reproduced | `pipeline/fit/theta.py` `ratio_estimate`, `fit_theta`
The clustered SE uses k-1 df with k = trials, however unequal the trials. "Aproach + Fontelis" has 3 trials, one with check defoliation summing to 3.4 against 110 and 120 for the others: about 2.1 effective trials. The two large ones happen to agree (0.716, 0.712), so its log SE is 0.015 (0.033 after the small-sample widening) and it takes **66% of the pooling weight**. Without it τ goes from 0 to 0.12, the pooled log SE from 0.027 to 0.075, and the programs separate: Priaxor 0.61, Aproach 0.68, Headline 0.69, Quadris 0.75 (published: 0.699 +/- 0.019 for all; SEs become 0.04-0.07).
Effect on money is small: with that program also out of the yield fit, moderate-class nets move by at most $0.34/acre and none pays either way. What is wrong is the served statement that every fungicide leaves 69.9% +/- 1.9 points.
White mold has the same weakness in unpublished programs (jackknife SE / reported SE 1.7 for Endura @ R2 and fluazinam @ R1 fb R3, 1.4 for Endura @ R1); its published ones and soybean foliar are mostly within 1.0-1.2 (Aproach Prima 1.27, Miravis Neo 1.21).
Fix: CR2 or jackknife SE with Satterthwaite or effective-cluster df; report each program's pooling weight.
Maintainer's choice: yes (it changes published θ).

### 3. Corn's form comparison and moderator tests run on a model that is not the published one
medium | M | reproduced | `pipeline/fit/corn.py:857` (`response.study` called without `slopes` or the inoculation column)
Everything in `study` for corn (forms, leave-trial-out, realism screens, weights, precision, leverage, moderators) uses a baseline without the D30 site slope or the adopted inoculation term. Only `inoculation()` and `pm.fit` have the slope. The tiered rule says a term is tested against the incumbent. The gap is not small: REML -5910.9 against -5945.2; disease slope 0.757 (SE 0.091) against 0.685 (SE 0.134).
Example: "region (intercept and slope)" is reported as material, median |change in net| $8.18/acre, with a region slope SD of 0.22. On the published model that SD is 0.0007 and the leave-site-out gain is 0.09 +/- 0.22 (study baseline: -0.07 +/- 3.99). The verdict (not adopted) is the same; the reported size is an artefact of the missing site slope. I did not rerun the other moderators or the forms.
Affects: anyone reading corn's report, and Q7 (region).
Fix: pass the published `slopes` and nuisance columns through `study` (`fit_form` already takes `slopes`; step forms and `leverage`'s refits on subsets need care).
Maintainer's choice: no.

### 4. The report credits the year grouping with changes that come from the site slope
low | S | reproduced | `pipeline/fit/published.py` `random_structures`, `structures_section`; same pattern in `diagnostics`
The table refits "trial" and "trial + year" without the site slope, then reuses the published fit, which has it, as "every grouping". It calls the REML values comparable and explains the change by a year effect. With every grouping but no slope: REML **-5914.5** (table: -5945.2), disease slope 0.760 (SE 0.091; table 0.685, SE 0.134), intercept 0.0074 (table 0.0086). So most of the REML gain and all of the SE increase are the slope's. `diagnostics` compares its two earlier steps with the published fit the same way.
Fix: carry the slopes into every row, or add a "+ site slope" row. Maintainer's choice: no.

### 5. Corn's report says the maintainer overrode the rule when the rule picked the same form
low | S | reproduced | `pipeline/fit/corn.py` `FORM_CHOICE` and `forms.setdefault`; `pipeline/build/corn/report.md:452`
The rule's label is "..., k = 10%", the choice's "..., k = 10 (the maintainer's choice, Q14)". The names differ, so the form is fitted and listed twice and the note reads "the rule picks ... k = 10%" as if it were another form. `docs/methods.md` has it right. Fix: match on `form_spec`, not the label. Maintainer's choice: no.

### 6. Corn's per-severity economics table leaves out the site slope's field variance
low | S | reproduced | `pipeline/fit/corn.py` `economics`; also `yield_model.economics`, `response.class_predictions`
They use `field_sd_at` where the API's formula needs `field_sd_x`. For Quadris the report's chance to break even is 0.618 against 0.608 at 9.6%, and 0.671 against 0.655 at 20%; nets differ by $0.06-0.19. Report only: the class tables (`published.class_economics`) and the API include it. Fix: use `field_sd_x`. Maintainer's choice: no.

### 7. "Detectable gain" is understated for terms tried in several variants
low | S | traced | `response.py` `term_test` (`detectable(gain_se)`), `power_table`
The bar is raised to 2.28 or 2.53 SE for two or four variants, but the effect detectable 80% of the time is always (2 + 0.84) SE. It should be 3.12 or 3.37 SE, so the report overstates power by 10-19%. Fix: pass `moderator_bar(variants)`. Maintainer's choice: no.

### 8. Edge cases stop with unhelpful errors, or drop rows quietly
low | S | reproduced on synthetic rows (the last point traced)
- A treated yield of 0 on the log scale gives -inf, then "design and response must be finite", with no trial named.
- A program whose treated severity is 0 in every trial (complete control) gets a null θ, as if it had no data. In the shared path that gives the same error; `published.fit` instead drops the program's rows with no count.
- One row per unit: `loto` raises KeyError 'trial', because the trial grouping was dropped as one level per row. No current crop hits these.
Fix: name the rows in the error; count what `published.fit` drops; have `loto` callers pass trial labels. Maintainer's choice: only how to treat complete control.

### 9. `response.py` does five jobs, and some of it is unused or duplicated
low | M | traced
- `response.class_economics` is called only by tests, and `response.class_predictions` only by alfalfa. Both are single-severity versions of the functions of the same name in `published.py`, which the crops use. The tests on the first therefore cover code no fit runs.
- `moderator_test` and `score_at_level` are used only by `fit/explore/`.
- `yield_model.api` contains its own copy of `api_frame`.
- Steps, hinges and the knot profile are inadmissible a priori but are still fitted for every crop, with their own machinery (`_step_levels`, `monotone_step`, `profile_knot`).
- `Realism.zero_violations` finds its cases by the message ending in ", not 0", so rewording a message would change what gates publishing. Use a rule number per violation.
Suggested split: scores (loto, calibration), forms and selection, the tiered rule and materiality, pressure classes, the study. The rule texts could move to docs, with tests pinning the constants. Maintainer's choice: whether to keep the inadmissible reference forms.

### 10. Test gaps
low | S | traced
The tests of the core are good: metafor, lme4 and clubSandwich fixtures, dense formulas, brute-force leave-one-out. Not covered: severity scaling together with groupings, program deviations and a random slope (what corn publishes; the metafor scale fixture has none of these); `coefficients_at` on a changed design, and the θ gradients and covariance built from it; `moderate` against limma (only recovery of simulated values). My checks below found the first and last correct on the real data; I did not check the θ gradients independently. `a_dense.py` could become the first test.

## Checked and sound
- **Mixed model, all four crops on real rows.** An independent dense V (severity-scaled groupings and residual, unscaled site slope, program deviations, V0) reproduces the REML criterion to 1e-11, β, its covariance, and every program's coefficients and prediction-error covariance to about 1e-14. My refits match fit.json's heterogeneity values.
- **V0 and moderation.** Rebuilt from the formulas: identical to 1e-13. Prior CV and df match an independent root-finder (corn 0.0591 and 3.10, soybean foliar 0.0766 and 2.71, alfalfa 0.0903 and 2.46). For white mold I took the severity-trend prior from the code and checked only what follows from it.
- **Leave-trial-out scores.** Equal to brute-force deletion for the first 25 trials of each crop, to 1e-13.
- **Optimiser.** Random starts (12 white mold, 12 alfalfa, 4 soybean foliar, 3 corn) never beat the published optimum. Alfalfa has local optima 2.5 REML units worse, so keep the multiple starts. Corn had few starts because each is slow.
- **Holding variance components fixed in leave-trial-out** does not produce false adoptions: 455 simulated data sets with no moderator gave a 2 SE gain in under 0.5%.
- **Read and found right:** ML constant, AIC and AICc, the ratio-of-sums SE formula, the empirical-Bayes variance with uncertain mean, Wald tests, the Bonferroni bar, materiality pricing on both scales, the kink window, `lmm.py`'s criterion, generic product names.
- **Missing or zero MSE, zero error df, missing plot counts** all fit without error.
- **Not checked:** `robust.py` beyond reading it and its clubSandwich tests; the Bayesian fit; publishing.
