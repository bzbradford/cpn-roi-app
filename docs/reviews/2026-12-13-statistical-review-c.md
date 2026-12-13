# Statistical review C: the models with the design's random effects (2026-12-13)

A review of branch `d16-stats` at `0dd73d9` (params corn `2026-12-13-a79fe8d`, soybean `2026-12-12-ff9df34`, alfalfa `2026-12-12-7412c38`), asked for by the maintainer after D22 put the design's random effects in every model. Reviewer role: a statistician reading the methods of each fit (the mixed model, the Bayesian refit that is published, the validation), rerunning them, and refitting with changed priors. Reviews A and B (2026-12-12) and the leave-one-year-out validation came before D22; this one covers what D22 changed and what the publish step does with it.

Written so that a fresh session can implement it: each work item gives the finding, the evidence, where the code is, what to change, how to tell it is done, and what needs the maintainer first. No repo file was changed apart from this report and a pointer to it in `PLAN.md`. The review's scripts ran from a scratchpad and are not kept; the appendix has the code needed to reproduce the main results.

## Status (2026-12-13, the implementing sessions)

Added by the sessions that acted on the review, on branch `review-c`; the review's text below is unchanged. The first session left everything that needed a decision as a question in `PLAN.md` (Q15) with the review's recommended default and the evidence gathered. **The maintainer answered them the same day (the second session): the review is closed.** The table is the first session's; what the decisions changed follows it.

**The maintainer's decisions (PLAN Q15, D23 to D25).**

| Item | Decision | Done |
| --- | --- | --- |
| R1 | The prior on the groupings' total SD stays, for corn too. | D23 confirmed. |
| R2 | The gate's limit stays at 30% or half a point. | D23 confirmed. |
| R3 | The skewed chance is **not adopted now** (the review recommended it). The shape s = 0.44 is frozen and the 2026 trials decide between it and the normal tail, by Brier score; C3 will be judged with year-clustered SEs once they are in. | D25. No code. |
| R4 | No caveat in the app. | Nothing to do. |
| R6 | The RFQ term is dropped; the app and the API say the evidence is one station; the served level stays the labelled 30-day cutting's until the trial team answers. | D24: alfalfa refitted and republished (`2026-12-13-3350647`); the intercept's SE 0.055 → 0.023; Headline at moderate −$15.74 [−27.46, −4.01] → −$15.73 [−23.42, −8.04]; no program pays. `provenance.caution` in the parameter file, the API and the app. New: the 48 rows without RFQ are still out, with a sensitivity fit that lets them in (Q16). |

| Item | Status | Where |
| --- | --- | --- |
| R1 | **Done, provisional on the maintainer's confirmation** (Q15a). One prior on the groupings' total SD, split by a Dirichlet(0.5), for every crop; all three crops republished from a clean commit. Published / REML field SD away from zero severity: corn ≤ 1.03, soybean ≤ 1.20, alfalfa 0.95 to 1.04 (the review's tested prior: 1.04, 1.20, 1.03). No publish override is needed for the coefficients any more (soybean's max z 0.30). | `pipeline/fit/bayes.py`, `tests/test_fit_bayes.py`, PLAN D23, `pipeline/README.md` (*The prior on the groupings' total SD*, *Published 2026-12-13*) |
| R2 | **Done; the limit awaits confirmation** (Q15b). The gate `max(0.3 × REML, 0.005)` with `--allow-field-sd`; it fails on the earlier soybean and alfalfa files and passes on the new ones. Field SD and its components beside REML, and the prior-scale refits, in `publish.md` and `bayes.md`. `bayes.json` carries fit.json's hash, the model version and the priors, and `publish` names a stale report. | `pipeline/publish.py`, `tests/test_publish.py` |
| R3 | **Parts 1 and 2 done; part 3 (the skew) not started: needs the maintainer** (Q15c). The Handoff no longer names the intercept. `validation.md` has year-clustered SEs beside the trial-clustered ones and the by-year table; C3's rule is unchanged and says which SE it uses. | `pipeline/validate.py`, `docs/reviews/2026-12-12-loyo-validation.md` (the last section) |
| R4 | **Measured; the caveat in the app is the maintainer's** (Q15d). With the program-SD prior halved and doubled, soybean's expected net moves by at most $4.70 and its chance by 0.021; ranks 4 and 5 swap at × 2; the top three and the five that pay hold. Recorded in the parameter file's notes and checks. The prior was not changed. | `publish.py` (`SENSITIVITY`, `served`), `build/soybean/publish.md` |
| R5 | **Recorded.** The intercept under nested random structures and the none-or-trace class by year are in corn's report from its next refit (no refit was run: fit.json is unchanged). Q14's open part is answered. | `pipeline/fit/published.py` (`random_structures`, `lowest_class_by_year`), PLAN Q14 |
| R6 | **Not started: needs the maintainer** (Q9, Q15e). The one-station caveat is in the parameter file's notes (not yet in the app). Prepared for the decision, by REML without the RFQ term: the intercept's SE 0.055 → 0.023; the expected benefit's SE at the moderate class 3.8 → about 2.4 points; no program pays either way (Headline at high pressure −$4.78 → −$5.80); the calibration gate fails either way (p 0.018 → 0.020). | PLAN Q9 |
| R7 | **The lighter option done.** The validation was rerun on the new files, and every score is repeated with the published field-SD function (same verdicts; published / fold RMS 1.04, 0.99, 0.88). The per-fold Bayesian refit was not built. | `pipeline/validate.py` (section 7 of `validation.md`) |
| R8 | **Recorded** under Q7. No change. | PLAN Q7 |

**What moved in what the tool serves** (before → now, at the defaults): corn's programs expected to pay by class 0 / 3 / 14 / 19 → 0 / 2 / 13 / 19 of 19, no chance moved by more than 0.044; soybean's 0 / 1 / 5 of 8 unchanged, with intervals on the expected net 3 to 16% narrower; alfalfa still has no program that pays, and its best chance by class fell from 0.06 / 0.17 / 0.43 to 0.01 / 0.07 / 0.32.

**One difference from the review's expectation.** The review's sensitivity for alfalfa under the tested prior (0.0500 / 0.0545 / 0.0572 at × 0.5 / 1 / 2) scaled the program SDs with the heterogeneity priors; the publish step scales them separately. Heterogeneity priors alone: 0.0506 / 0.0552 / 0.0560.

## For the implementing session

- Read `PLAN.md` (Handoff, Q8, Q9, Q12 to Q14, D18, D21, D22) and `pipeline/README.md` first. The rules in `CLAUDE.md` apply: parameter files are generated, a republish runs from a clean commit and is followed by `bin/types`, a rule set after seeing its effect is recorded as such, commit only when asked.
- **R1 and R2 are ready to implement** and do not need a REML refit: `fit.json` stays as it is, only `pipeline.fit.bayes` and `pipeline.publish` rerun (sampler time: soybean about 30 s, alfalfa about 55 s, corn about 3 to 4 minutes).
- **R3, R4 and R6 each need a decision from the maintainer** before code changes. Each gives a recommended default. R5 and R8 are findings to record, with no model change. R7 follows R1.
- Numbers below are benefit proportions unless they say "points" (0.01 = 1 point of yield benefit). "Field SD" is the published SD of a new field's true benefit around its expected benefit (plot noise excluded). "REML" is the model in `fit.json`; "published" is the posterior summary in `params/`.

## Summary

| | Expected benefit (the curve) | Field SD (the spread) | Chance to break even |
| --- | --- | --- | --- |
| Corn | Sound. D22's groupings are supported by the data. | Published is 1.10 to 1.25 × REML, from real uncertainty about the year component; it does not depend on the prior's scale. | Overstated in the middle of its range. Partly skew (R3), mostly two low-response years out of seven. Not the intercept. |
| Soybean | Sound for the data there is (25 trials). | **Published is 1.5 to 3.5 × REML, and the excess comes from the priors** (R1). | Pulled toward 0.5 by the inflated spread: by up to 0.12 in the low class. |
| Alfalfa | The level rests on 3 trials and one research station (R6). | **Published is 1.45 to 1.65 × REML, same cause** (R1). | Small chances are overstated (0.17 where REML's spread gives 0.11). |

No conclusion flips: the programs expected to pay, the rankings and "no alfalfa program pays" all stand. What changes is how confident the tool sounds.

**The main finding (R1, R2).** D22 gave every model four or five variance components. REML handles the ones the data cannot estimate by putting them at zero (soybean: year, site, program × year add 0.00 to the likelihood). The Bayesian refit that is published gives each component its own half-normal(0.1) prior, so every component the data cannot estimate keeps some of its prior, and their variances add. For soybean, year and site make up 48% of the published field variance although the data have no information on them. Nothing in the publish step compares the published field SD with REML, and the local `bayes.md` reports predate D22, so it went unseen. A prior on the total spread, split among the components, fixes it (tested here on all three crops; for corn, which did not have the problem, it costs a little: R1's caveat).

### What the random effects do, and don't

The maintainer's description was that the random effects "account for year and site-level variation to isolate the fixed effects of fungicide program". Two corrections, because they change how to read every item below:

1. **The response is already a within-trial contrast** (treated / check − 1). Whatever a year or a site does to yield cancels before the model sees the data. The random effects describe how much the *fungicide response* differs between years, sites and trials. They matter for two things: the standard errors of the shared curve (which now count years, not trials), and the field SD behind the chance to break even. They do little for the comparison of programs, which was already made within trials.
2. **Programs are not fixed effects.** There is one response curve shared by all programs. A program differs through θ, its disease control, plus a small shrunken deviation (corn, REML: intercept SD 0.30 points, slope SD 0). The ranking of programs is therefore mostly a ranking of disease control. That design rests on disease control predicting yield, which this review tested and which holds (below).

## What holds: do not change

- **Corn's D22 groupings.** The REML criterion (−2 log restricted likelihood, lower is better) is −5439.37 with the trial alone and −5458.33 with all five groupings: 19.0 better for 4 parameters. Dropping one at a time costs: year 8.85, trial 7.24, site 5.94, program × year 1.29, site-year 0.13. Year, trial and site are each supported; program × year and site-year are not, and do no harm in REML. Year SD 1.2 points at the mean severity (posterior 95% interval 0.56 to 3.2, from 7 years).
- **The θ link (disease control predicts yield).** Splitting the covariate into the part common to all programs and the part from between-program differences in θ, the yield slopes are: corn 1.09 ± 0.34 (common) and 1.29 ± 0.21 (between programs), z of the difference 0.5; soybean 1.18 ± 0.48 and 1.80 ± 0.47. A model with one common θ for every program is far worse (−2 log likelihood: corn 21.9 higher, soybean 9.6 higher, same number of parameters). Programs that control more disease do yield more, at about the rate the shared curve says.
- **One rule for every crop's groupings in REML (D22).** For soybean the extra groupings change nothing (REML −333.52 with or without year, site and program × year); for alfalfa almost nothing (−636.13 → −637.79: 1.7 better for 3 parameters). They are harmless in REML because it puts unsupported components at zero. The problem is only in how the Bayesian refit treats them (R1). Keep the groupings; fix the prior.
- **The coefficients' agreement between the posterior and REML**, which the publish gate already checks.
- **Class-mean calibration.** Corn's expected benefit is on target out of sample in every class (validation C1 passes).

## Work items

### R1. The published field SD comes from the priors where the data cannot estimate a component

**Finding.** `bayes._model` ([pipeline/fit/bayes.py](../../pipeline/fit/bayes.py), `_model`, `default_priors`, `HETEROGENEITY_SD = 0.1`) gives each grouping's SD and the residual SD their own half-normal(0.1) prior. A half-normal(0.1) has a mean variance of 0.01, an SD of 10 points of benefit, which is several times the components REML estimates (corn 0.3 to 1.9 points, alfalfa 0.7 to 4.2). Where a grouping has few levels or duplicates another, the likelihood is flat near zero and the posterior keeps much of that prior. The published field variance is the posterior mean of the *sum* of the components (`bayes.field_variance`), so each unidentified component adds to it. D18 chose the posterior over REML because REML's boundary zeros understate uncertainty; that was sound with one trial component, and D22 multiplied the components without changing the priors.

**Evidence.** Field SD on a severity grid spanning each crop's pressure classes (the published classes' representative severities are corn 0.2 / 2.7 / 9.6 / 37.2, soybean 0 / 11 / 32, alfalfa 1 / 7 / 25):

| Crop (severity) | REML | Published | Ratio | Tested prior (below) | Ratio |
| --- | --- | --- | --- | --- | --- |
| Corn (0 / 5 / 9.5 / 20 / 40 %) | 0.0086 / 0.0230 / 0.0312 / 0.0456 / 0.0658 | 0.0108 / 0.0265 / 0.0353 / 0.0507 / 0.0724 | 1.25 / 1.15 / 1.13 / 1.11 / 1.10 | 0.0092 / 0.0236 / 0.0319 / 0.0468 / 0.0681 | 1.07 / 1.03 / 1.02 / 1.03 / 1.04 |
| Soybean (DIX 0 / 11 / 32 / 40) | 0.0028 / 0.0397 / 0.1161 / 0.1462 | 0.0101 / 0.0762 / 0.1852 / 0.2252 | 3.54 / 1.92 / 1.59 / 1.54 | 0.0056 / 0.0476 / 0.1230 / 0.1518 | 1.96 / 1.20 / 1.06 / 1.04 |
| Alfalfa (0 / 1.25 / 6.8 / 25 % defoliation) | 0.0304 / 0.0391 / 0.0575 / 0.0836 | 0.0502 / 0.0589 / 0.0834 / 0.1313 | 1.65 / 1.51 / 1.45 / 1.57 | 0.0351 / 0.0402 / 0.0545 / 0.0836 | 1.16 / 1.03 / 0.95 / 1.00 |

- **It is the prior, not the data.** Scaling every heterogeneity prior by 0.25 / 0.5 / 1 / 2 moves the field SD: soybean at DIX 32, 0.148 / 0.169 / 0.184 / 0.195; alfalfa at 7%, 0.055 / 0.071 / 0.083 / 0.090. Corn at 20% does not move (0.0503 / 0.0507 / 0.0509 for × 0.5 / 1 / 2). Its excess over REML sits in the year component (posterior root mean square 1.66 points against REML's 1.20: seven years leave a long upper tail) and in site-year (1.09 against 0.75). For corn that is the data's own uncertainty, not the prior's scale (see the corn caveat below).
- **Where the variance sits.** Shares of the posterior mean field variance under the current priors: soybean trial 0.19, year 0.18, site 0.30, program × year 0.02, residual 0.30 (REML: year 0.2 points, site and program × year 0); alfalfa trial 0.22, site-year 0.41, year 0.29, program × year 0.03, residual 0.05. Levels: soybean 25 trials, 8 years, 10 sites; alfalfa 13 trials, 9 site-years, 8 years; corn 214 trials, 148 site-years, 7 years, 53 sites.
- **A Bayesian fit with the trial grouping alone** (the structure before D22) gives soybean 0.130 at DIX 32 and alfalfa 0.061 at 7%: 1.12 and 1.06 × REML. That is the size of the legitimate difference between a posterior mean and a REML estimate here.
- **Out of sample, REML's spread is not too narrow for these two crops.** The validation's κ (the held-out true spread over the fold model's field SD, `validation.md` section 3) is 0.84 for soybean and 0.33 for alfalfa (13 trials, so imprecise). The published spread is another 1.5 × on top.
- **Effect on what the tool says** (published → the same parameters with REML's field SD): soybean low class, chances fall by up to 0.12 (Endura @ R3 0.30 → 0.20, Delaro Complete 0.33 → 0.23); soybean moderate-or-high, Endura @ R3 0.63 → 0.68; alfalfa moderate, Headline 0.17 → 0.11; alfalfa low, 0.06 → 0.02; corn, at most 0.04.
- The same mechanism moves soybean's mean slope: posterior 1.59 under the current priors, 1.49 under the tested prior, REML 1.45. Soybean's `--allow-disagreement` override (Q8c, z +0.51) is probably a symptom and may no longer be needed.

**What to change.** Replace the per-component priors by one prior on the total, split among the groupings:

- `sd_total ~ half-normal(0.1)`: the SD of everything the groupings contribute together, at the mean severity.
- `shares ~ Dirichlet(0.5, …, 0.5)` over the groupings; grouping g gets `sd_total · √shares[g]`.
- The residual SD keeps its own half-normal(0.1). It is the one component every crop's data identify well.
- Program deviations, β and the heterogeneity slope b: unchanged.

The model code as tested is in the appendix. Keep the site names (`sd_group_{g}`, `z_group_{g}`, `v_group_{g}`, `sd_resid`) so that `Posterior` builds unchanged; the group SDs become deterministic sites. Carry the choice in `Priors` (the total's scale and the concentration replace `groups`), record it in `Priors.to_dict` (it goes into the parameter file's provenance), keep the Student-t variant (`pri.nu`) working, and bump `bayes.VERSION`.

**Variants tried** (ratio of the posterior field SD to REML on the grids above):

| Prior | Soybean | Alfalfa | Corn |
| --- | --- | --- | --- |
| Current: half-normal(0.1) per component | 3.5 / 1.9 / 1.6 / 1.5 | 1.65 / 1.5 / 1.45 / 1.55 | 1.25 / 1.15 / 1.13 / 1.11 / 1.10 |
| One total over groupings and residual, Dirichlet(1) | 1.93 / 1.32 / 1.23 / 1.22 | 1.05 / 0.91 / 0.82 / 0.85 | 1.01 / 0.98 / 0.99 / 1.00 / 1.01 |
| The same, Dirichlet(0.5) | 1.9 / 1.28 / 1.20 / 1.19 | 1.06 / 0.95 / 0.91 / 1.01 | not run |
| Total over the groupings, residual separate, Dirichlet(1) | 1.94 / 1.17 / 1.03 / 1.01 | 1.12 / 0.98 / 0.88 / 0.89 | not run |
| **Total over the groupings, residual separate, Dirichlet(0.5)** (recommended) | 1.96 / 1.20 / 1.06 / 1.04 | 1.16 / 1.03 / 0.95 / 1.00 | 1.07 / 1.03 / 1.02 / 1.03 / 1.04 |

- Why this one: with the residual inside the split, alfalfa's well-identified residual is tied to the total and the spread comes out below REML; a concentration of 0.5 favours a few components carrying most of the variance, which is what REML finds. **It was chosen after seeing all the variants and must be recorded as such.** The choice among them matters much less than leaving the per-component priors: every variant is within about 20% of REML away from zero severity.
- Convergence under the recommended prior: no divergences; R-hat at most 1.008; ESS at least 1010 (soybean, alfalfa) and 591 (corn; the gate is 400).
- Sensitivity to the prior's scale (× 0.5 / 1 / 2 on the total, the residual and the program SDs together): soybean at DIX 32, 0.1226 / 0.1230 / 0.1228; alfalfa at 6.8%, 0.0500 / 0.0545 / 0.0572. Alfalfa still moves by 5 to 8% either way: 13 trials do not pin a variance down, and the parameter file's notes should say so.
- The ratio at zero severity stays high for soybean (1.96) because REML's value there is near nothing (0.28 points against 0.56): not a concern.
- Not recommended: dropping, per crop, the groupings REML puts at zero. It selects the structure on the data and breaks D22's one rule.
- REML is not the truth, and the target is not a ratio of exactly 1. The targets are that the field SD does not move with the prior's scale, and that a component the data cannot estimate adds no variance.

**Corn caveat: the tested prior is not neutral for corn.** Corn's field SD falls by 8 to 10%, to just above REML's, because the split shortens the upper tail of the year SD: median 1.17 points with a 95% interval of 0.44 to 2.34, against 1.36 and 0.56 to 3.20 under the current priors (REML 1.20). A concentration of 1 does the same (1.16, 0.53 to 2.18). With seven years that tail is real uncertainty, and corn's validation suggested REML's spread is, if anything, slightly narrow out of sample (κ 1.21, mean z² 1.12). So for corn the change is not an improvement in itself. It is small (chances move by at most 0.04), and one prior for every crop is simpler to defend than a prior per crop, so the recommendation stands. The maintainer should see this when confirming the variant; the alternative is to leave corn on its per-component priors. Either way, rerun the validation and look at corn's C2 and C4 (R7).

**Done when.**
- `bayes._model` uses the new prior for every crop; `tests/test_fit_bayes.py` covers it (the group SDs' squares sum to the total's; a prior-predictive or small-data check that an unidentified grouping adds no variance).
- `uv run --group bayes python -m pipeline.fit.bayes all` and `pipeline.publish` rerun from a clean commit; the field SDs are within a few percent of the "tested prior" column; the publish gates pass or their overrides are re-justified (check whether soybean still needs `--allow-disagreement`); `bin/types`, then the web tests that read fixture values.
- Recorded: a new decision in `PLAN.md` (it amends D18: the field SD is still the posterior's, under a prior on the total), the post hoc choice of variant, `pipeline/README.md`'s Bayesian section, the `publish.py` docstring, the Handoff's "what the tool says now".

**For the maintainer.** Confirm the variant (default: the recommended one, for every crop), with the corn caveat in view. Nothing else in R1 needs a decision.

### R2. Nothing compares the published field SD with REML

**Finding.** The publish gate `AGREE_SE` covers the coefficients only ([pipeline/publish.py](../../pipeline/publish.py), `agreement`, `publish`). `FIELD_TOL` checks that the closed form matches the posterior, not that the posterior is reasonable. The validation scores the REML fit of each fold (R7). So a field SD 1.5 to 3.5 × REML passed every check. The local `build/<crop>/bayes.md` reports, which do show prior sensitivity, were written on 2026-12-12 at 18:30 to 18:33, before D22 (20:37), and describe a model that is no longer the published one.

**What to change.**
1. A publish gate on the field SD: at each pressure class's representative severity, fail if `|published − REML| > max(0.3 × REML, 0.005)`. The absolute floor is there because the ratio is ill-conditioned near zero severity. An override flag in the pattern of the others (`--allow-…`, recorded in the checks). **The 0.3 is set after seeing the results** (ratios on R1's grid away from zero severity, now: corn up to 1.15, soybean up to 1.92, alfalfa up to 1.57; after R1: 1.04, 1.20, 1.03) and must be recorded as such.
2. In `publish.md` and `bayes.md`: the field SD on the class grid, posterior beside REML; each component's posterior SD beside REML's; the field SD at × 0.5 and × 2 of the prior scale. The prior-scale sensitivity is the direct test that the data, not the prior, set the number.
3. Rerun `pipeline.fit.bayes all` so the reports describe the published model, and make a stale report hard to miss (for example, write the fit's content hash or `fit.json`'s date into `bayes.md` and have `publish` compare).

**Done when.** The gate fails on the current parameter files (soybean, alfalfa) and passes after R1; tests in `tests/test_publish.py`; the limit and its post hoc status are in `PLAN.md` (with Q8c, Q10).

### R3. Corn's chance to break even: what the validation failure is, and is not

**Finding.** `PLAN.md`'s Handoff (Next, item 1) attributes corn's remaining failures (C3: chances of 0.7 to 0.8 paid 0.54; C4: low class 0.33 published against 0.19 implied) to "the response's shape at low pressure (the intercept, Q14)". The evidence does not support that. There are three separate things:

1. **Not the intercept.** Out of sample, the none-or-trace class, where the intercept decides the answer, is calibrated (predicted 0.263, paid 0.253). The shortfall is in the low class (0.347 against 0.270) and the high class (0.566 against 0.446). In sample, the share of trials above their program's line is the same in every class: 0.44 / 0.40 / 0.43 / 0.39.
2. **Mostly two years.** By held-out year (predicted → paid, all thresholds): 2019 0.444 → 0.284; 2022 0.401 → 0.205; 2020 0.456 → 0.408; 2023 0.411 → 0.337; 2021 0.472 → 0.461; 2024 0.384 → 0.453; 2025 0.432 → 0.497. The overall gap (0.435 against 0.369) is 2019 and 2022. With the year as the unit, which is what the model has said since D22, the mean gap over the seven years is −0.05 with an SE of 0.04. That is within what a year effect allows; the C5 test agrees (p 0.29). The validation's reliability table clusters its SEs by trial, which treats the trials of one year as independent.
3. **Partly skew.** The trial-to-trial deviations are skewed to the right: a few large responses and many small ones, so the typical field sits below the mean. In sample, 41% of trial means are above their line (24% in 2019 and in 2022, 57% in 2025); the standardised trial residuals have mean −0.09, median −0.20, skewness +0.57. A shifted lognormal for the true deviation (mean 0, the model's variance, one shape parameter s) fits better than the normal by 7.05 log-likelihood units for one parameter (s = 0.44, 95% profile interval 0.25 to 0.65; skewness of the true deviation about 1.5). The test treats trials as independent, so it overstates the evidence somewhat, and a third-moment estimate of the skewness is far too noisy to use (+3.5, bootstrap interval 0.65 to 7.8). Soybean (40% of 25 trials above the line) and alfalfa (46% of 13) have too few trials to say.

**What the skew does to the chance.** For a field's true benefit (leaving aside the coefficients' own, smaller, uncertainty), the same mean and SD with s = 0.44 turns a normal chance of 0.33 into 0.26, 0.50 into 0.41, 0.60 into 0.53, 0.70 into 0.66, 0.80 into 0.82, 0.90 into 0.96. It lowers the chances in the middle of the range and raises the highest.

**What it does not do.** Rescoring the leave-one-year-out predictions with the skewed deviation (s fixed at 0.44, which was estimated on all years): mean predicted 0.421 instead of 0.435 against 0.369 paid; Brier score 0.2166 instead of 0.2194. That is about a fifth of the gap, because the validation scores observed rows, where plot noise dilutes the skew. The 0.7 to 0.8 bin stays where it was (0.736 predicted, 0.557 paid). That bin is 417 row × threshold cases, 314 of them in the high class and 310 at the lowest threshold; by year it paid 0.36 (2019), 0.37 (2022), 0.55 (2020), 0.62 (2023), 0.65 (2025), 0.75 (2021), 0.93 (2024). Its gap of −0.19 has an SE of 0.059 clustered by trial and 0.071 clustered by year: still about 2.7 SE from 7 years. That is the one result here that a year effect and skew do not explain.

**What to change.**
1. *Ready:* correct the diagnosis in `PLAN.md` (done in the pointer added with this review; carry it into the next Handoff).
2. *Ready, recorded as post hoc:* in `pipeline/validate.py`, report the reliability SEs clustered by year beside the trial-clustered ones (`reliability`, `clustered_mean`), and the predicted and paid shares by held-out year. Do not change C3's rule quietly: the criteria were fixed before the predictions, so show both and say which the verdict uses.
3. *Needs the maintainer:* a skewed predictive for corn's chance. Options:
   - **(a) A shape parameter in the parameter file.** The field deviation becomes a shifted lognormal with mean 0, SD σ(S) and shape s; the chance is the normal coefficient uncertainty convolved with it, by Gauss–Hermite quadrature in `roi.py` (deterministic, exact to tolerance; s null or 0 gives today's normal tail, so other crops are untouched). s is estimated in the pipeline, by maximum likelihood on the trial-level deviations as in the appendix or inside the Bayesian model, with its interval recorded. Touches the parameter schema, `roi.py`, the realism checks that evaluate chances, the API docs and `bin/types`. The expected benefit and its interval do not change.
   - **(b) Keep the normal and show the chance coarsely** (review B's interim suggestion: unlikely / about even / likely), stating the reason.
   - **(c) Recalibrate the chances empirically.** Not recommended: it is not a model, and the label would no longer mean what it says.
   - Recommended: (a) for corn, after R1 and R2, judged by the leave-one-year-out reliability and C4 as a diagnostic and by the 2026 trials as the test. It is a modest, honest correction (a "coin flip" becomes "4 in 10"), not a fix for C3. If the maintainer prefers not to change the API's contract now, (b).

**Done when.** The Handoff no longer names the intercept; `validation.md` shows year-clustered SEs and the by-year table; the maintainer's choice on the skew is recorded as a decision, and if (a): tests in `tests/test_roi.py` (s → 0 reproduces the normal tail; a known lognormal case), the validation rerun.

### R4. Soybean's program differences depend on the program-SD prior

**Finding.** The program slope SD (how much programs may differ from the shared slope beyond their θ) is half-normal(0.05 / r) with r the covariate's range (`PROGRAM_SD`, `default_priors`). With 8 programs the data hardly estimate it, and the posterior follows the prior: medians 0.046 / 0.093 / 0.166 / 0.239 at × 0.25 / 0.5 / 1 / 2 of the scale (0.094 / 0.176 / 0.257 at × 0.5 / 1 / 2 under R1's prior), against 0.29 by REML. So how strongly each soybean program is pulled toward the shared curve is a choice, not an estimate. Review B's point that soybean's ranking is thinly supported stands.

**Not measured here:** how much the served numbers (rank, net benefit, chance per program) move across that range.

**What to change.** Measure it first: the per-program economics at the default class under × 0.5 and × 2 of the program-SD prior, in `bayes.md` and `publish.md` (with R2's sensitivity table). If ranks or chances move materially, say so in the parameter file's notes. Do not change the prior without the maintainer.

**For the maintainer.** Whether soybean's program-level results need a caveat in the app, once the size is known.

### R5. Corn's intercept depends on the random-effect structure

**Finding.** The benefit without disease is 0.83% with the trial grouping alone, 1.10% with year added, 1.19% with all groupings (SE 0.42). This answers the open part of Q14 (why it rises): a year random effect moves the estimate from an average over trials toward an average over years. Among the 25 none-or-trace trials the mean over trials is 0.73% and the mean of the year means is 1.10% (2019 and 2021 have one such trial each, at +6.3% and −3.9%; 2020 has six averaging −0.6%). The model predicts 1.39% at those trials.

**Why it matters.** At none or trace, a cheap program's answer is the intercept against its cost: Tilt has a chance of 0.45 (net −$1.50, interval −11.20 to +8.19) where the trace trials average 0.7%.

**What to change.** No change of form: the maintainer settled Q14, and out of sample the none-or-trace class is calibrated (R3). Add to corn's report the intercept and slope under each nested random structure (trial; + year; all), so the dependence is visible, and record the by-year table as the answer to Q14's open part. If R3(a) is adopted, chances near 0.45 fall to about 0.37.

### R6. Alfalfa is built beyond its data

**Finding.**
- **One station.** 11 of 13 trials and 248 of 252 rows are from one Wisconsin research station. The year and site-year components are estimated from 8 and 9 levels at essentially one place.
- **The served level rests on 3 trials.** The API evaluates the unlabelled-interval term at 0 (`nuisance=["interval_unlabelled"]` in `alfalfa.spec`), so the level a user sees comes from the 3 trials with a labelled cutting interval.
- **The RFQ term is not estimable.** Its coefficient is 0.0052 ± 0.0341 (z 0.15). θ for RFQ is 1.007 for every program, so the term (θ_rfq − 1) · RFQ is nearly a multiple of the intercept: the intercept's SE is 0.055 with the term and 0.022 without. The expected benefit's SE of about 4.2 to 4.5 points is mostly this (Q9 notes the same from the validation).
- **θ is the same for every program** (0.69), so alfalfa's programs differ only by their shrunken deviations and their cost.

**What to change (needs the maintainer, with Q9).**
1. Drop the RFQ term from the yield model: recommended. It adds nothing to the mean and most of the interval's width. RFQ is an API input today, so this changes alfalfa's inputs (`alfalfa.TERMS`, `design_matrix`, `publish.TERMS`, the legacy parity notes); needs a refit (about a minute), republish and `bin/types`.
2. Say in the parameter file's notes and on the app that alfalfa's evidence is one station in Wisconsin.
3. Decide what the served level should be: the labelled-interval trials alone (3 trials, as now, flagged as thin), or the average over the trials' intervals.

**Done when.** The decision is recorded (Q9); if the term is dropped, alfalfa's expected-benefit SE at the default class is reported before and after, and "no program pays" is rechecked.

### R7. The validation scores the REML fit, not the published parameters

**Finding.** `pipeline/validate.py` refits the model by REML in each fold and scores chances from that fold's REML field SD (`p_pub` uses `tau2` from the fold's fit). The chance a user sees uses the posterior's field SD, which is 1.5 × larger for two crops today. The validation therefore passed soybean on a spread that is not the published one.

**What to change.** After R1 the two are close, so first rerun the validation and compare each fold's field SD with the published one. Then add an option that refits the Bayesian model per fold and scores the chances from it (about 7 × 4 minutes for corn, under 10 minutes for the others), or at least a table scoring the held-out rows with the published field-SD function. Report it as a diagnostic: the criteria and the frozen rules stay, and the 2026 trials remain the test.

**Done when.** `validation.md` states which field SD each table uses, and the two versions of C2 to C4 are side by side.

### R8. Corn North and South (Q7): more evidence, no change

For the record under Q7. At 20% severity or more, northern trials gained 8.3% on average (33 trials, median 8.8) and southern ones 2.4% (26 trials, median 1.7); the North is higher in 7 of 7 years. In the moderate class the order reverses (3.5 against 4.8). In the current model a South × slope term is −0.185 ± 0.260 (z −0.7, AIC 1.5 worse): the site random effect now absorbs most of what review B saw. Still one curve serving two regions that differ at high pressure, still a question for the project lead and the southern trial teams (late rating in the South may explain it). No model change recommended here.

## Order of work

1. R1, then R2 (the gate should fail before R1 and pass after: write the gate first if convenient). Republish all three crops.
2. R7's rerun of the validation on the new parameters; R3's year-clustered SEs and by-year table.
3. Bring the maintainer the decisions: R1's variant (default given), R2's limit, R3's skew (a or b), R4 once measured, R6 (RFQ, the served level, the station caveat).
4. R5 and R8 are notes for the reports and `PLAN.md`.

## Appendix: reproducing the results

All run from the repo root with `PYTHONPATH=.` and, for the sampler, `uv run --group bayes python`.

**Building blocks.**
- The published model and its rows: `pub = <crop>.published_model(gradients=False)` (`pub.fit`, `pub.rows`, `pub.spec`, `pub.thetas`); corn takes about a minute.
- A REML fit with any subset of groupings: `X = pub.spec.design(pub.rows)`, `S = prepare.benefit_sampling_cov(rows, variance="moderated")`, `groups = prepare.random_groups(rows)` (a dict; pass a subset), then `meta.fit_meta(X, y, prog, list(spec.random), S, groups, cov="diagonal")` (add `method="ML"` to compare fixed parts). This gives the drop-one table and the intercept under each structure (R5).
- The Bayesian problem exactly as published: `crop = bayes.load(name)`, `prob = crop.prob`, `fit = bayes.reml(prob)`, `fit.field_sd_at(s)`; `post = bayes.sample(prob, bayes.default_priors(prob, scale))`; the posterior RMS field SD at s is `np.sqrt((post.flat(post.field_sd_at(s)) ** 2).mean())`.
- The published field SD from a parameter file: `c = params["field_sd"]["log_variance"]`, `k = params["field_sd"]["k"]`, `z = log(1 + s/k)`, SD = `sqrt(exp(c0 + c1·z + c2·z²))`.
- The θ link: add to the design a column holding the term at each program's θ minus the term at one common θ (`exp(pub.thetas["severity"].mu)`, design rebuilt from `pm.observed_rows(rows)`), fit by ML, and compare the two slopes.
- Chances with REML's field SD: replace `field_sd.log_variance` in the loaded parameters by `[2·log(sd_c) − 2·b·z_c, 2·b, 0]` (REML's field SD at the mean severity, its slope b and the centring z_c) and call `roi.class_benefit` and `roi.economics`.

**R1: the tested prior.** Monkeypatched over `bayes._model` and sampled with `bayes.sample(prob, bayes.default_priors(prob, scale))`:

```python
def model_total(a, pri):  # ALPHA = 0.5; the residual keeps its own prior
    import jax.numpy as jnp
    import numpyro
    import numpyro.distributions as dist

    P, q = len(a.prog_levels), len(a.ri)
    X = jnp.asarray(a.X)
    b_het = numpyro.sample("het_b", dist.Normal(0.0, bayes.HET_SLOPE_SD))
    s_row = jnp.exp(b_het * jnp.asarray(a.hz))
    s_blk = jnp.exp(b_het * jnp.asarray(a.hz_block))
    beta = numpyro.sample("beta", dist.Normal(0.0, jnp.asarray(pri.beta)))
    mu = X @ beta
    sd_prog = numpyro.sample("sd_program", dist.HalfNormal(jnp.asarray(pri.program)))
    z_u = numpyro.sample("z_program", dist.Normal(0.0, 1.0).expand([P, q]).to_event(2))
    u = numpyro.deterministic("u_program", z_u * sd_prog)
    mu = mu + jnp.sum(X[:, a.ri] * u[a.prog], axis=1)
    G = len(a.group_codes)
    total = numpyro.sample("sd_total", dist.HalfNormal(float(pri.resid)))  # 0.1 × scale
    shares = numpyro.sample("shares", dist.Dirichlet(ALPHA * jnp.ones(G)))
    for g, (codes, levels) in enumerate(zip(a.group_codes, a.group_levels, strict=True)):
        sd_g = numpyro.deterministic(f"sd_group_{g}", total * jnp.sqrt(shares[g]))
        z_g = numpyro.sample(f"z_group_{g}", dist.Normal(0.0, 1.0).expand([len(levels)]).to_event(1))
        v_g = numpyro.deterministic(f"v_group_{g}", sd_g * z_g)
        mu = mu + v_g[codes] * s_row
    sd_r = numpyro.sample("sd_resid", dist.HalfNormal(float(pri.resid)))
    mu_pad = jnp.concatenate([mu, jnp.zeros(1)])
    mr = jnp.einsum("bij,bj->bi", jnp.asarray(a.Qt), mu_pad[a.idx])
    sd = jnp.sqrt(jnp.asarray(a.lam) + sd_r**2 * s_blk**2)
    with numpyro.handlers.mask(mask=jnp.asarray(a.mask)):
        numpyro.sample("y", dist.Normal(mr, sd), obs=jnp.asarray(a.yr))
```

The "one total over groupings and residual" variants draw `shares` over `G + 1` parts and set `sd_resid = total · √shares[G]` as a deterministic site. The shares of the field variance are the posterior means of each component's variance over their sum. As written it assumes the heterogeneity slope is present (`a.hz`), a crop has at least one grouping, and normal group effects; the real change must keep `_model`'s other branches.

**R3: the skew of corn's trial deviations (in sample).** Per trial: the mean marginal residual m (observed benefit minus the program's line, no random effects subtracted), its model variance v_tot (the mean of the trial's block of `fit.marginal_cov()`), and the plot-noise part v_noise (the same block of `fit.V0.dense()`). With z = m / √v_tot and ρ = 1 − v_noise / v_tot, the model is z = √ρ · ε + √(1 − ρ) · n, n standard normal, ε a standardised shifted lognormal:

```python
xk, wk = np.polynomial.hermite_e.hermegauss(80)
wk = wk / wk.sum()


def eps(s):  # mean 0, variance 1, skewness (e^{s²} + 2) √(e^{s²} − 1); s → 0 is the normal
    return (np.exp(s * xk - s * s / 2) - 1) / np.sqrt(np.expm1(s * s))


def density(z, rho, s):
    a = (z[:, None] - np.sqrt(rho)[:, None] * eps(s)[None, :]) / np.sqrt(1 - rho)[:, None]
    return (norm.pdf(a) / np.sqrt(1 - rho)[:, None]) @ wk
```

Maximise `np.log(density(z, rho, s)).sum()` over s. Results on the published corn model: 214 trials; ρ median 0.38; log-likelihood −312.96 (normal), −312.05 (normal with a free shift, −0.09), −305.91 (skewed, s 0.437), −304.39 (skewed with a free shift, s 0.495, shift −0.11). Share of trial means above the line: observed 0.411; implied 0.500, 0.463, 0.474, 0.425. The skew alone does not reproduce the 41% for trial means (plot noise dilutes it, and the line sits a little above the trials' centre); for a field's true deviation it gives P(above the mean) = 1 − Φ(s/2) = 0.41.

**R3: the leave-one-year-out rescoring.** Wrap `validate.summarise` to capture its `st` and `long` arguments, call `validate.run_crop("corn")` (about 2 minutes), and for each threshold c (the programs' default costs over the revenue, and `validate.THRESHOLD_GRID`) compute per held-out row:

```python
v_normal = d["var_coef"] + d["var_theta"] + d["var_sampling"]
a = c[:, None] - d["pred"].to_numpy()[:, None] - np.sqrt(d["var_field"].to_numpy())[:, None] * eps(s)[None, :]
p_skew = (
    norm.sf(a / np.sqrt(v_normal.to_numpy())[:, None]) @ wk
)  # s = 0: norm.sf(c, pred, sqrt(v_normal + var_field))
```

then bin as `validate.reliability` does, with `validate.clustered_mean(paid − p, cluster)` once by `trial_id` and once by `fold`.
