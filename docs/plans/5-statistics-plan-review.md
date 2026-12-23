# 5. The soybean foliar statistics plan: review, tests and evidence (2026-12-17)

**Status:** reviewed and tested (D34). One addition was adopted: plot outlier flags. The log response ratio was adopted later for corn and white mold (D37). Everything else was tested and not adopted under the project's rules. This note is the evidence record, and the starting point if any part has to be adopted later.

**Readers:** the trial coordinator and the graduate student who wrote the plan, and whoever maintains the ROI pipeline next. The plan is `tmp/~reference/statistical-methods/plan-soybean-foliar.md` (gitignored; dated 2026-12-16), with two papers: Willbur et al. 2019 and Wise et al. 2019.

**Where things are:**
- Every number below comes from an exploratory script in `pipeline/fit/explore/`, run on the trial-data exports as of 2026-12-17.
- Each script's docstring states its method. Its reports are in `pipeline/build/<crop>/` (not committed; rerun with the commands in section 9).
- Briefer records: `docs/history/pipeline-log.md` (2026-12-17), `docs/methods.md` (*Approaches tried*) and D34 in `docs/decisions.md`.

## Contents

1. [Summary](#1-summary)
2. [How the calculator decides what to adopt](#2-how-the-calculator-decides-what-to-adopt)
3. [Where the plan and the pipeline already agree](#3-where-the-plan-and-the-pipeline-already-agree)
4. [The ideas tested](#4-the-ideas-tested)
5. [Points of method we disagree with, and the authors' replies](#5-points-of-method-we-disagree-with-and-the-authors-replies)
6. [The two papers](#6-the-two-papers)
7. [If a part has to be adopted anyway](#7-if-a-part-has-to-be-adopted-anyway)
8. [Thesis analysis and calculator: what can differ](#8-thesis-analysis-and-calculator-what-can-differ)
9. [Reproducing every number](#9-reproducing-every-number)
10. [Open items](#10-open-items)
11. [Anticipated objections and corrections](#11-anticipated-objections-and-corrections)
12. [Proposed changes to the adoption rules](#12-proposed-changes-to-the-adoption-rules)

## 1. Summary

The plan is closer to the pipeline than it may look. Its Appendix B lists what it took from the pipeline, and most of its method is already ours (section 3). Where it differs, each idea that could be tested was tested on every crop system where it applies, not only soybean foliar. The systems are:
- corn (foliar diseases, 2019–2025);
- soybean white mold (2017–2024);
- alfalfa (2011–2020);
- soybean foliar (2022–2026).

| The plan proposes | Plan section | Our result | Status | Section here |
| --- | --- | --- | --- | --- |
| θ that changes with disease pressure | 10.2–10.7 | No crop's slope clears 2 SE beyond the noise check. Corn's rules out the plan's size; soybean foliar's test has low power. A smooth θ(S) gains a little in 3 of 4 yield models, but ties under the form rule, and parsimony keeps constant θ. The hard cap fails the realism check. | Not adopted (corn); open (soybean foliar) | 4.1 |
| State as a random-effect level (state / site / trial) | 8.2 | Variance estimated at 0 (corn, white mold), or no gain (soybean foliar) | Not adopted | 4.2 |
| Region as a moderator of the intercept | 4.6, 11.4 | Fails the moderator rule in corn and soybean foliar; undefined for white mold | Not adopted, so no region input | 4.3 |
| SIMEX for error in the check severity | 10.7, 11.5 | Under 0.3 SE on the covariate the calculator uses | Diagnostic only | 4.4 |
| The log response ratio as effect size | 7.1, 12.1 | Paired-SE ties for corn and alfalfa, but 62% of corn trials and 68% of soybean foliar trials favour it, and corn gains 2.4 SE without its one most different trial; +2.2 SE for white mold; leading candidate for soybean foliar. Leave-one-year-out on the log scale decides, next. | Open | 4.5 |
| (The maintainer's question) the 2009–16 white mold trials; time drift | n/a | Older trials have half today's slope and worsen prediction of today. No time trend passes. | Older trials kept out | 4.6 |
| Plot outlier flags at \|t\| > 4, never removed | 5.3 | Built for every crop | Adopted | 4.7 |
| No year random effect; zero-variance levels dropped | 8.2 | On today's soybean foliar rows year enters by our rule but REML puts it at 0, and leave-one-year-out coverage is on target without it: the authors are right for these data. We keep the design rule for the calculator. | Not adopted for the calculator; no effect on soybean foliar numbers | 5.1, 5.4 |
| Efficacy spread τ added in the break-even probability | 10.8, 12.3 | Double-counts with the predicted covariate | Not adopted | 5.2 |
| G = e^B − 1 as the expected gain | 12.1 | It is a median, not a mean | Correction needed if the log scale is adopted | 5.3 |
| Programs differ only through θ (common α, β) | 11.3 | Partial pooling keeps each program's own uncertainty | Not adopted | 5.5 |
| Unrated diseases as 0, no trial screens | 4.2, 17 | Conflicts with "missing is null" and the negative-control screen | Not adopted | 5.6 |
| State bootstrap + Monte Carlo for the break-even probability | 12.3–12.4 | The closed form is our method; the bootstrap has few clusters | Not adopted | 5.7 |

The intercept question the authors raise is real, and section 5.8 tests their three suspects. **There the evidence favours the authors.** The linear disease model calibrates and validates, and the pressure-free model does not: it under-predicts the high class by about 4 points. Our earlier recommendation of a pressure-free headline for soybean foliar is withdrawn. Today's intercept is 2.1 ± 0.7%, not 2.8%, and a concave disease term (as corn's) lowers it to 1.5%: the lead to test next.

## 2. How the calculator decides what to adopt

These rules were set before the plan arrived. Several were set only after we had been caught out, which is why they are strict.

Different kinds of change fall under different rules, and this review first applied the moderator rule to two changes that the form rule governs; section 11 corrects that:
- a moderator or adjustment term goes under D17;
- a form, scale or covariate definition goes under the form rule (`response.RULE`);
- a covariate swap that the API needs for an input goes under D27's non-inferiority rule.

**Our own incumbents do not meet every bar:**
- corn's form is the maintainer's choice against the rule (Q14);
- alfalfa is published miscalibrated, by override (D32);
- corn's published model fails two of the five leave-one-year-out criteria (C3 and C4, section 4.2);
- several rules were set after seeing results (D17's AIC tie-break, D19, D22, D23's prior, D30, D32), each recorded as such.

Validation is a diagnostic, not a publishing gate (D28). Section 12 proposes changes to the rules that would treat incumbents and challengers alike.

- **The calculator is a prediction tool.** Its numbers are a grower's expected return and the chance a program pays in a new field and season. So out-of-sample prediction decides, more than in-sample significance.
- **A new moderator or fixed adjustment term (a region, a trend) is adopted only if (D17):**
  - a grower could supply it (for an input);
  - it improves the leave-trial-out log predictive density by at least 2 paired SE;
  - and it improves the ML AIC by at least 4.

  A moderator adds an input and changes every answer, so the bar is higher than for choosing among forms. Year is never an input.
- **A form, scale or covariate definition (the shape of the disease term, the response scale, how θ is modelled) is chosen by the form rule (`response.RULE`, D19, D20):** admissible (realism) → calibrated → the best leave-trial-out score, with forms within 2 paired SE tied → among ties, drop any more than 4 ML AIC above the lowest → the fewest fixed parameters, then the lower AIC.
- **Calibration by pressure class gates publishing (D19).** Per class, each trial counted once, observed against predicted mean benefit. A class fails when |gap| > 2 SE and > 1 point. The model fails when a class with ≥ 5 trials fails, or the joint χ² has p < 0.05. The plan's section 13.2 uses the same rule.
- **Realism first (D20).** The curve a grower sees must be smooth, monotone in disease for a program that controls it, and have intervals that never collapse. Corners and caps that make kinks are inadmissible, whatever their metrics.
- **The design's random effects by one rule, not chosen on the data (D22, D23).** These are trial, site-year, year, site and program × year; a level drops out only for structural reasons (under 5 levels, or the same partition as an earlier level). A level the data cannot estimate is handled by the prior on the total SD in the published Bayesian model, not by deleting it.
- **Leave-one-year-out validation** with criteria fixed before any held-out prediction (`pipeline/validate.py`). The plan's section 13.1 mirrors four of the five.

Every result is weighed against these rules. "Not adopted" means the rule was not met; it does not mean the idea was dismissed.

## 3. Where the plan and the pipeline already agree

No action is needed on these; they are listed so nobody re-argues them. Each is in `docs/methods.md`.

- The trial as the unit of meta-analysis, with each effect size's sampling (co)variance treated as known, and heterogeneity estimated by REML on top (D16).
- Error variances moderated by empirical Bayes (limma), with a severity trend only where its test is significant (§3 of methods).
- Effect-size variance at the trial's mean yield, not each arm's own mean, and the exact shared-check covariance (D19).
- The covariate: the disease the program is predicted to prevent, (1 − θ)·S, not the observed difference (D21).
- Heterogeneity that grows with severity, as exp(b · (ln(1 + S) − z̄)), with b by REML (D21). This is the plan's location-scale form exactly.
- θ pooled across programs on the log scale by empirical Bayes, and capped at 1 (D14, D29).
- The log ratio with a 0.1-point offset for efficacy (corn's efficacy fit, D26).
- Pressure classes as mixtures over their trials' severities (D21), with the same provisional cut points (1, 5, 20%).
- The same calibration rule and realism gates, and almost the same leave-one-year-out criteria.
- Programs published with ≥ 5 trials over ≥ 2 years, flagged thin under 10 (D14).
- The break-even probability's meaning: a new field and season, including parameter uncertainty and field-to-field variation, excluding plot noise (D8).

## 4. The ideas tested

Each subsection gives the proposal, what was run, the results, the verdict, and what would change it.

**The data on 2026-12-17.** The rows differ from the published parameter files (corn `2026-12-15-2c95060`, white mold `2026-12-12-fd79ded`, alfalfa `2026-12-16-52195fb`):

| | rows | trials | years | published file |
| --- | --- | --- | --- | --- |
| Corn | 1726 | 221 | 2019–25 | 1669 rows, 214 trials |
| White mold | 157 | 25 | 2017–24 | |
| Alfalfa | 273 | 15 | 2011–20 | |
| Soybean foliar (exploratory, not published) | | 98 | 2022–26 | |

Corn was refitted and republished on these rows after the tests (`2026-12-17-fcdd326`; pipeline log, 2026-12-17). The tests ran against the published model structure on the same rows, so their conclusions are unaffected.

### 4.1 θ that changes with disease pressure

**Proposal** (plan 10.2–10.7, Appendix A). θ is the fraction of disease left on treated plots. The plan fits a log-ratio meta-regression, d = ln((T + 0.1)/(X + 0.1)), on (ln X − c), where X is the check's severity. It found a slope of −0.20 (CR2 p 0.0016), meaning programs remove a larger share of disease at high pressure. A null simulation gave −0.05, so the plan takes the real slope to be about −0.15. It feeds θ_p(X) into the yield covariate, capped at 1, with the pressure term held at the data's edge. It also says the pressure dependence explains why the ratio-of-sums θ and the mean-of-log-ratios θ differ by 0.10–0.15.

**What was run** (`explore/theta_pressure.py`; reports `theta_pressure.md` per crop, and `soybean-foliar/theta_pressure_ld.md` for the plan's own disease measure):
- *Rows:* corn's efficacy rows, extended with a common slope and with a slope per disease; for the other crops, a log-ratio meta-regression on their rows, with program random intercepts and the design's groupings. Primary threshold: check ≥ 2%, with sensitivities at 1, 5 and 10%.
- *The artifact:* a null simulation with each crop's real trial structure, true slope 0. Each crop got 400 GLS replicates with the variance components held, plus 40 full REML refits where feasible.
- *SIMEX:* in ln X, as the plan specifies, tested on null data too.
- *Yield models:* refitted with θ_p(S) in two versions. The plan's hard version uses the cap and edge-holding. A smooth version uses log θ = a_p + b·g(S), with g bounded smoothly and a smooth cap.
- *Sanity check:* raw θ by check class for every program.

**Results: the efficacy slope.**

| | Corn | White mold | Alfalfa | Soybean foliar, main disease | Soybean foliar, FLS + SBS (plan's measure) |
| --- | --- | --- | --- | --- | --- |
| Rows / trials | 1578 / 154 | 98 / 15 | 163 / 13 | 465 / 59 | 431 / 54 |
| Raw slope (model SE) | −0.011 (0.042) | +0.168 (0.116) | +0.164 (0.182) | −0.080 (0.087) | −0.135 (0.098) |
| CR2 SE by trial (df) | 0.051 (58) | 0.087 (5) | 0.129 (5) | 0.092 (18) | 0.093 (18) |
| ΔAIC against constant θ | +1.9 | −0.4 | +1.2 | +1.1 | +0.1 |
| Null-simulation mean (SD) | −0.023 (0.050) | +0.050 (0.16) | −0.081 (0.20) | −0.020 (0.09) | −0.021 (0.11) |
| Raw − null, in SE | 0.2 | 1.0 | 1.4 | 0.7 | 1.2 |
| Survives | no | no | no | no | no |

- **Corn by disease** (gray leaf spot, southern rust, northern corn leaf blight, tar spot, Curvularia leaf spot): all five slopes have |b| ≤ 0.11 with SE 0.08–0.14. A slope per disease against a common one: LRT p 0.82, ΔAIC +6.4.
- **The plan's −0.20 against ours.** On the plan's own measure (FLS + SBS) and threshold (check ≥ 1%), our data give −0.154 ± 0.094 with 55 trials, CR2 p 0.10. The point estimate is close to the plan's; the precision is not.

  Three possible reasons. The plan's run was on its own copy of the data, "with reps as entered (not yet corrected)" (plan Appendix A); ours is the curated export, which includes the corrections made from the cooperators' workbooks (trial-data DI54). Its random structure differs. And its null artifact was −0.05 where ours is −0.02.

  The raw θ by check class (`theta_pressure_ld.md`), over all programs, for check classes 2–5, 5–10, 10–20 and ≥ 20%:
  - ratio of sums: 0.58, 0.73, 0.47, 0.48;
  - geometric mean: 0.45, 0.58, 0.38, 0.37.

  So control is higher above 10% than below it, with one noisy class out of order. That is consistent with the plan's direction, at a size the trials cannot pin down.

  Our reproduction is not the plan's exact specification: our groupings are trial and site (no state), CR2 is clustered by trial, and the rows are the curated export. Running the plan's exact model (state / site / trial, CR2 by state, FLS + SBS ≥ 1%) on the curated rows is an open item.
- **The artifact's sign depends on the crop.** The check appears in the response's denominator and in the covariate, which pulls the slope negative. Normal noise on small treated means, taken through the log, pushes it positive. The second effect wins for white mold, whose plot variances are large.
- **SIMEX as specified over-corrects.** On null data its corrected mean is +0.013 to +0.10, where the truth is 0. It models only the check's error, not the treated plots' error, the truncation at 0 or the offset.
- **Raising the check threshold.** For soybean foliar the slope is stable from 1 to 5% (−0.13 to −0.15) and flips only at 10% (29 trials, SE 0.21). Corn's is about 0 throughout:

  | Threshold | Corn | Soybean foliar (FLS + SBS) |
  | --- | --- | --- |
  | 1% | −0.042 | −0.154 |
  | 2% | −0.011 | −0.135 |
  | 5% | −0.009 | −0.148 |
  | 10% | +0.17 | +0.097 |

  White mold at ≥ 5% leans the other way (+0.41 ± 0.14, 13 trials, CR2 df about 5): control looks *worse* under heavy mold. It is fragile, but it is the opposite of the plan's claim.

**Results: the yield models.** Each row is compared with the same crop's constant-θ model on the same rows.

| | LOTO gain ± paired SE | ΔAIC | Calibration p | Realism (violations / max kink index; limit 2) |
| --- | --- | --- | --- | --- |
| **Corn** | | | | |
| θ(S), hard | +0.3 ± 0.4 | −1.1 | 0.98 | **19 / 5.1** |
| θ(S), smooth | +0.6 ± 0.4 | −1.5 | 0.98 | 0 / 1.5 |
| **White mold** | | | | |
| θ(S), hard | +0.6 ± 2.4 | −3.1 | 0.38 | **7 / 3.5** |
| θ(S), smooth | +0.9 ± 2.1 | −3.7 | 0.30 | 0 |
| **Alfalfa** | | | | |
| θ(S), hard | −1.5 ± 1.4 | +0.4 | fails | **22 / 20.9**, not monotone |
| θ(S), smooth | −0.6 ± 1.1 | −1.4 | fails (as published) | 0 / 1.96 |
| **Soybean foliar** (main disease) | | | | |
| θ(S), hard | +0.8 ± 1.8 | −1.6 | 0.48 | 0 |
| θ(S), smooth | +0.8 ± 1.8 | −1.7 | 0.50 | 0 |
| **Soybean foliar** (FLS + SBS) | | | | |
| θ(S), hard | +0.6 ± 1.4 | −1.4 | 0.71 | 0 |
| θ(S), smooth | +0.8 ± 1.3 | −1.6 | 0.72 | 0 |

**What explains the ratio-of-sums against log-ratio gap.** The gap is 0.10–0.20 in corn, where the pressure slope is 0, so it cannot come from pressure. It comes from the spread of θ between trials. A log-ratio model averages log θ, which gives the median (typical) trial; a ratio of sums sits nearer the mean.

The plan's own simulation (Appendix A) found each estimator nearly unbiased for what it targets. That fits this explanation equally well.

**Power.** Corn's slope, −0.011 ± 0.042, rules out a slope of −0.15, so for corn this is evidence of no effect. Soybean foliar's test is not: with SE about 0.095, a true slope of −0.15 would clear 2 SE only about 30% of the time. There, "does not survive" means "not detected", not "absent".

**Verdict, under the rule that governs it.** θ(S) changes how θ is modelled, so it is a covariate definition under the form rule, not a D17 moderator. In every yield model the smooth θ(S) ties with constant θ on leave-trial-out, and its ML AIC is within 4 (−1.5 corn, −3.7 white mold, −1.7 soybean foliar). Among tied forms the rule keeps the one with fewer parameters: θ(S) adds the pressure slope, so constant θ stays. White mold is the closest call.

D27's non-inferiority rule does not apply: it was for a covariate the API needs once a grower names a disease, and θ(S) answers no input.
- Rejected for corn (the slope is about 0, and precise).
- Open for soybean foliar, until its pressure measure (main disease or FLS + SBS) and severity scales (trial-data F6) are settled, and the plan's exact specification has been run.
- If it is ever retested, it must be in a smooth form, never the hard cap with edge-holding: below the data, the hard version implies near-complete control at trace disease (Endura @ R3 at 0.16 for S = 0.5).

**What would change the verdict.** A slope that stays beyond 2 SE of its null mean after the scales are settled, and a smooth θ(S) that gains ≥ 2 paired SE out of sample. The 2026 corn trials are an independent test.

**Scale (needed whatever is decided).** Moving white mold, alfalfa and soybean foliar from the ratio of sums to the log-ratio (median) scale lowers θ by 0.1–0.2. The yield slope compensates: white mold goes from 1.45 to 1.02, alfalfa from 0.0112 to 0.0077. The fits tie (ΔAIC −2 to −3.4). The fit and the calculator must use the same scale: we mixed them once, in corn's "other" share (D27).

### 4.2 State as a random-effect level

**Proposal** (plan 8.2). Random effects state / site / trial / effect size. Once state is in, the plan found the site variance goes to 0, and state fitted slightly better than site.

**What was run** (`explore/state_region.py`; `state_region.md` per crop). State was added to the published groupings, and also put in place of site, scaled by severity like the others. Each variant got:
- REML against the published structure, with a boundary LRT;
- leave-trial-out score;
- calibration and field SD by class;
- CR2 by state;
- leave-one-year-out validation for corn and white mold.

The patched published structure reproduces the published REML exactly (corn −5809.911, white mold −333.519).

**Results.**

| | States | State SD | Site with state in | ΔREML | LOTO | Validation |
| --- | --- | --- | --- | --- | --- | --- |
| Corn (221 trials) | 24 | 0 (boundary) | already 0 without state | 0.00 | 0.0 | unchanged: still fails C3 and C4, as the published structure does |
| White mold (25) | 6 | 0 | already 0 | 0 | 0 | unchanged (passes) |
| Soybean foliar, pressure-free (98) | 22 | 0.75 points | about 1.7 points (does not go to 0) | −0.01 (p 0.46) | −0.0 ± 0.2 | n/a |
| Soybean foliar, state in place of site | 22 | 1.47 points | n/a | +0.12 (worse) | −0.2 ± 0.8 | n/a |
| Soybean foliar, linear form | 22 | 0 | | 0 | 0 | n/a |
| Alfalfa | 1 (WI) | not identifiable | | | | |

- **One diagnostic worth keeping.** Corn's intercept SE is 1.58× too small by CR2 clustered by state (11 df), and the slope's 1.23×. This holds whether or not state is in the model, since REML gives state no variance.
- **Corn, a state slope in place of D30's site slope:** REML 2.1 better, leave-trial-out +3.3 ± 2.2 (1.5 SE), validation unchanged.
- **The CR2 signal that led to D30.** CR2/model SE ratios of 1.6–2× are what led to D30. Today corn's intercept ratio is 1.58 by state (and 1.27 by site), and the slope's 1.42 by year. The intercept drives the chance in the low class, which is where C4 fails. D30's candidate comparison should be rerun with state intercepts and state slopes included, checking whether the wider intercept uncertainty fixes C4 (section 12).

**Why the plan's "site goes to 0" does not reproduce.** Our structure also has site-year and trial levels, and fits the predicted covariate, not the observed difference. In corn the site variance was already 0 without state.

**Verdict.** Not added to the design's groupings. Under the published Bayesian model's prior on the groupings' total SD (D23), an unidentified state level would be harmless, but it buys nothing.

**What would change it.** A state SD that REML estimates away from 0, with a leave-trial-out or validation gain.

### 4.3 Region as a moderator (and the optional input)

**Proposal** (plan 4.6, 11.4). Three regions (South: AL, AR, LA, MS; Mid: DE, KS, KY, MO, NC, OK, TN, VA; North: all others) shift the yield intercept. The North was about 3 points lower (p 0.10–0.15). The maintainer's instruction: if a region term passes, it becomes an optional input, as corn's disease is.

**What was run** (`explore/state_region.py`).
- *Definitions:* (a) the plan's three levels (TX put in the South; the plan's lookup would make it North); (b) corn's existing North/South split (`corn.SOUTH`).
- *Terms:* each as an intercept shift, and as intercept + region × the disease term.
- *Structures:* each without and with the state level. A region effect with no state effect is confounded with state-to-state heterogeneity.
- *The test:* the moderator rule (section 2), with raw means by region × class first.

**Results.**

*Corn* (plan regions: North 123 trials in 12 states, Mid 56 in 7, South 42 in 5).
- Raw means: North 3.0, Mid 5.1, South 2.9 points. At high pressure, North 6.9 against South 2.5.
- Plan regions on the intercept: Mid +0.40 ± 0.77, South −0.39 ± 0.89; ΔAIC +3.5, LOTO −1.6 ± 0.7.
- North/South on the intercept: South −0.58 ± 0.73; ΔAIC +1.4.
- North/South on intercept and slope: South × slope −0.17 ± 0.29; ΔAIC +3.0.
- Identical with state in (state SD 0). **Not adopted.**

*White mold:* all six states are north-central (IA, IN, MI, ND, OH, WI). Region cannot be defined.

*Soybean foliar* (plan regions: North 54 trials in 11 states, Mid 26 in 7, South 18 in 4).
- Raw means: North 2.6, Mid 5.9, South 12.1. The South figure is driven by DI46's 2025 AL Tallassee trial (+134% under rust).

| Form, region definition | Estimates | ΔAIC | LOTO | Adopted |
| --- | --- | --- | --- | --- |
| Pressure-free, plan regions | Mid +2.98 ± 1.55, South +3.26 ± 2.00 (reproduces the plan's "North about 3 points lower") | −0.7 | −0.5 ± 2.3 | no |
| Pressure-free, North/South | South +3.89 ± 1.40 | **−5.0** (meets the AIC bar) | +1.9 ± 2.9 (fails 2 SE) | no |
| Linear form, every variant | | −2.0 to +4.2 | at most +1.0 ± 2.3 | no |
| Without DI46's two odd southern trials | South: pressure-free +0.2 ± 2.2, linear +0.6 ± 1.8; Mid stays about +2 | none near the rule | | no |

**Verdict.** No region term in any crop, so there is no region input. The North-lower pattern is real in the raw means, but it does not predict trials left out, and in soybean foliar it rests on two southern trials the data rules already flag as odd.

**What would change it.** A region term that passes the rule on the 2026 trials. If one does, it would come in as Q7 (`docs/questions.md`) describes:
- an optional `region` input, with its states listed in the parameter file;
- the pooled answer when it is not given;
- a flag for a state outside the trial states;
- estimated with partial pooling, not a fit per region.

### 4.4 SIMEX for measurement error in the check severity

**Proposal** (plan 11.5). The check severity X is a mean of a few plots, so the covariate built from it carries error that attenuates β. SIMEX corrects it: add noise at multiples λ of the known error variance, refit, and extrapolate β(λ) to λ = −1. The plan reports β rising from 0.18 to 0.23 on the observed covariate.

**What was run** (`explore/simex.py`; `simex.md` per crop).
- *Draws:* λ ∈ {0.5, 1, 1.5, 2, 3}, 50 draws each, seed 20261217, quadratic extrapolation (linear and rational reported).
- *Noise:* one draw per unit, shared by every program in it; S reflected at 0 and capped at 100.
- *Error variance:* the severity MSE, moderated with a severity trend, over n_check.
- *Refits:* GLS with the variance components held, checked against full REML refits at λ = 1 and 2.
- *Both covariates:* the one the calculator evaluates, (1 − θ)·S (D21), and the observed check − treated.

**Results.**

| | Reliability of S | Slope, naive ± REML SE | Slope, corrected | Shift in SE | Served change |
| --- | --- | --- | --- | --- | --- |
| Corn | 0.985 | 0.712 ± 0.147 | 0.720 | +0.05 | ≤ +0.04 points |
| White mold | 0.978 | 1.451 ± 0.325 | 1.548 (linear 1.453) | +0.30 | within Monte Carlo noise; β(λ) not monotone |
| Alfalfa | 0.952 | 0.0112 ± 0.0052 | 0.0126 | +0.26 | +1.1 points in the thin high class |
| Soybean foliar | 0.986 | 0.292 ± 0.072 | 0.293 | +0.02 | ≤ +0.12 points |

- The intercept moves by at most 0.06 SE in any crop. SIMEX does not lower α at low pressure.
- The observed covariate reproduces the plan's finding: soybean foliar goes from 0.234 to 0.293. The other crops shift by +1.2 to +2.3 SE.
- That corrected slope, 0.293, lands on the naive slope of the covariate the calculator already uses (0.292). The predicted covariate (D21) already removes the dilution SIMEX corrects.

**Verdict.** Diagnostic only. There is no correctness reason to adopt it.

**What would change it.** A crop whose check severities are much noisier relative to their spread across trials (reliability well under 0.9).

### 4.5 The log response ratio

**Proposal** (plan 7.1, 12.1). The effect size is ln(Y_t / Y_c), with variance s̃²/Ȳ² · (1/n_t + 1/n_c) at the trial mean. The benefit is linear on the log scale, and the gain is G = e^B − 1. We use the proportional benefit, y = Y_t/Y_c − 1.

**What was run** (`explore/log_ratio.py`; `log_ratio.md` per crop). Each crop's published model was refitted on the log scale: same form, groupings, heterogeneity and program effects. On the log scale the sampling variance is exactly our V₀ at the unit's mean, so only the response scale changes.
- *Leave-trial-out density* on the proportion scale, with the Jacobian, paired by trial.
- *Calibration* on the proportion scale.
- *Skew* of the standardized trial residuals.
- *Median against mean* of the back-transform.

**Results.**

| | LOTO, log − proportion | Without the trial that differs most | Calibration p, proportion / log | Trial-residual skew, proportion → log |
| --- | --- | --- | --- | --- |
| Corn | +7.8 ± 14.4 (0.5 SE) | +19.5 ± 8.2 (2019 IA Boone out) | 0.96 / 0.90 | +0.35 → +0.20 |
| White mold | **+3.6 ± 1.6 (2.2 SE)** | +2.2 ± 0.9 (2022 WI Hancock out) | 0.27 / 0.26 | +0.27 → +0.15 |
| Alfalfa | −0.4 ± 2.8 | +1.7 ± 1.8 | 0.022 / 0.024 (both fail, as published) | +0.81 → +0.64 |
| Soybean foliar | +54 ± 48 (1.1 SE) | +6.5 ± 7.5 (2025 AL Tallassee out) | 0.63 / 0.49 | **+3.16 → +1.07** |

- Class predictions on the log scale are slightly lower (corn −0.1 to −0.3 points, white mold −0.4 to −0.5).
- Corn's chance at no disease falls a little (Lucento, P(benefit > 2%): 0.27 → 0.22). That is the direction C4 needs, but the log scale does not reproduce the right skew of corn's trial deviations (D25).
- **Median against mean.** With B normal on the log scale, e^{E[B]} − 1 is the median gain. The mean over coefficient uncertainty and fields is e^{η + (xᵀCx + F²)/2} − 1. Against what the calculator means by "expected benefit", the median is low by up to $1.54/acre (corn, high class) and $6.98/acre (white mold, moderate-or-high).

**Beyond the paired SE.** The paired-SE bar is inefficient when the per-trial differences are heavy-tailed. A sign test is not:
- 62% of corn's 221 trials score better on the log scale (137 of 221, sign test p < 0.001);
- 68% of soybean foliar's 98 (67 of 98).

Corn's gain without its one most different trial (2019 IA Boone) is +19.5 ± 8.2 (2.4 SE).

The scale is a form choice under the form rule. On leave-trial-out it ties, and with equal parameters the rule's last step is the lower AIC. That needs the Jacobian-adjusted ML AIC, which has not been computed.

**Verdict.** Open, and the leading open item:
- Corn and alfalfa tie by paired SE; corn's sign test and its gain without Boone favour the log scale.
- White mold clears 2 SE (+2.2 SE even without Hancock: +2.2 ± 0.9).
- **Next:** the leave-one-year-out validation on the log scale for corn and white mold, judged on C1–C5 (C4 especially, since corn fails it now), plus the Jacobian-adjusted AIC. Each crop can be decided separately: a per-crop scale flag works (section 7).
- For soybean foliar it is the better candidate when the crop is built: it tames ratios like Tallassee's and cuts the skew threefold.

If it is adopted, it should be adopted for every crop at once, for one implementation (section 7).

### 4.6 The 2009–2016 white mold trials, and change over time

The plan did not propose this. The maintainer asked it, with one concern: products, or the response to them, may have changed over time in a way that would bias the ROI for today.

**What was run** (`explore/soybean_older.py`, report `soybean/older.md`; `explore/time_drift.py`, `time_drift.md` per crop).
- The published white mold model on 2017+ against all years.
- An era indicator and a linear year trend on the intercept and the disease slope.
- θ by era for programs tested in both eras, and an efficacy trend.
- Each era fitted on its own and predicting the other.
- Paired leave-one-year-out predictions of 2017+ from models trained with and without the older trials.
- What the served numbers would become.
- For every crop, a centred linear year trend on the intercept and the disease term, with year still random, and how the latest years sit against a model fitted without them.

**Results: the older white mold trials.**

*What they add.* 198 rows from 21 trials and 22 programs. Of the 480 older rows ingested:

| Left out | Rows |
| --- | --- |
| No white mold index (2014 WI 14208, 2015 IA ADAMA, 2015 IA Nashua) | 56 |
| Rates off the label | 24 |
| Stage not recorded | 1 |
| Programs under the minimum | 201 |

*The slope.*

| | Disease slope (β₁) |
| --- | --- |
| 2009–16 alone | 0.73 ± 0.25 (Willbur et al. 2019: 0.71) |
| 2017+ (published) | 1.45 |
| Raw, through the origin | 0.73 ± 0.16 (2009–16) against 1.11 ± 0.34 (2017+) |

The older trials had much heavier disease (median DIX 36 against 10; 8 trials above DIX 40 against 2) for about the same benefit in the moderate-or-high class (12.8% against 14.1%).

*Era and trend terms.*

| Term | Estimate | ΔAIC | LOTO | Other | Passes D17 |
| --- | --- | --- | --- | --- | --- |
| Era on the slope | −0.77 ± 0.27 (LRT p 0.005) | −5.9 | +2.4 ± 3.5 | CR2 by year SE 0.47 (p 0.14) | no |
| Linear year trend on the slope | +0.75 ± 0.30 per decade | −4.2 | +1.2 ± 3.7 | | no |
| Era on the intercept | −0.038 ± 0.020 | | | | not significant |

*Predicting across eras.* The 2009–16 fit under-predicts 2017+ in the moderate-or-high class by 7.6 ± 2.7 points; the reverse over-predicts by 7.6 ± 3.3.

*The direct test of the concern:* 2017+ years held out one at a time.

| | Trained on 2017+ | Trained on all years |
| --- | --- | --- |
| Moderate-or-high bias (points) | +1.4 ± 3.4 | +2.8 ± 3.1 |
| z² | 0.99 | 1.54 |
| 80% coverage | 0.87 | 0.78 |
| Full validation | passes | fails C5 (years, p 0.03) |

The summed log score, all years minus 2017+, is −6.4 ± 10.7.

*θ for current products is stable.*
- Over the 6 programs with ≥ 3 trials in each era, the log ratio of θ (old/new) is −0.03 ± 0.11 (ratio 0.97).
- The efficacy trend over 2009–24 is −0.0005 ± 0.018 a year.
- The exception is Cobra @ V4/V5: θ 0.40 in its 4 old trials against 0.85 now.

*The served numbers* (net $/acre and chance, default class, 55 bu/acre, $12/bu; REML):

| Program | 2017+ | All years | All years + era terms |
| --- | --- | --- | --- |
| Endura @ R3 | +73.3 (0.73) | +49.8 (0.70) | +80.2 (0.83) |
| Endura @ R1 fb R3 | +64.4 (0.66) | +34.8 (0.57) | +72.3 (0.74) |
| Cobra @ V4/V5 | +57.1 (0.71) | +66.4 (0.80) | +94.5 (0.90) |

*Willbur's "no loss below 40 DIX"* is not borne out even in the old rows. The slope is about 0 at DIX 5–20, but 0.50 ± 0.07 at DIX 20–40.

**Decision (the maintainer, 2026-12-17; D34).** The older trials stay out of the fit (`soybean.FIRST_YEAR` = 2017).
- Their yield-to-disease relation differs: the slope halves, and an era term on the slope has LRT p 0.005 and ΔAIC −5.9, though it fails the leave-trial-out bar.
- Including them does not improve the predictions for today, and may worsen them. All three differences are within about 1 SE:
  - moderate-or-high bias +2.8 ± 3.1 against +1.4 ± 3.4;
  - 80% coverage 0.78 against 0.87;
  - log score −6.4 ± 10.7.

  Only C5 separates them (it fails with the older trials).
- The statistical case for leaving them out is moderate; the decision is a precautionary one, made on the concern that the response has changed.
- The difference looks at least as much like rating practice as biology: θ for current products agrees across eras, while the slope per DIX point halves. Question S15 to the white mold teams (how each state rated white mold) is what could reopen it.

**Results: time drift in every crop.** No crop's linear year trend passes D17.

| Crop | Trend on intercept (per decade) | Trend on slope | Latest years against a model without them |
| --- | --- | --- | --- |
| Corn 2019–25 | +0.032 ± 0.019 (ΔAIC −0.6) | +0.96 ± 0.47 (ΔAIC −1.7, CR2 by year p 0.18) | 2024–25 **above** the model by +2.6 ± 1.0 points (high class +4.8 ± 2.4) |
| White mold 2017–24 | +0.040 ± 0.048 (ΔAIC +1.3) | +0.67 ± 2.0 (ΔAIC +1.9) | 2023–24: −0.8 ± 1.0, no drift |
| Alfalfa 2013–20 | −0.10 ± 0.06 | −0.096 ± 0.040 (ΔAIC −3.3, LOTO +1.5 ± 1.2; implausible against a slope of 0.011: leverage from a few labelled cuttings) | 2019–20: −1.4 ± 0.5 (no program pays either way) |
| Soybean foliar 2022–26 | ΔAIC +1.6 to +3.5 | | 2025 +6.0 ± 3.9 (the rust year), 2026 0.0 |

So where the latest years miss, the model under-predicts the present. That is the conservative direction for the concern about overstated returns, but it is not costless: an under-prediction can steer a grower away from a spray that would pay. Corn's 2024–25 gap (+2.6 ± 1.0 points) and its slope trend (+0.96 ± 0.47 per decade) deserve a forward-chaining check (train on years up to y, predict y + 1), listed in section 12.

Two efficacy trends to watch:
- Xyway LFR at planting (corn) is losing control: log θ +0.29 ± 0.10 a year over 2019–22.
- Soybean foliar θ shifts −0.21 ± 0.08 a year. That is implausible as biology, and more likely ratings and scales differing between years (trial-data DI44, F6).

### 4.7 Plot outlier flags (adopted)

**Proposal** (plan 5.3). Flag plots whose externally studentized residual from y = program + rep exceeds 4; never remove them.

**What was built** (`pipeline/outliers.py`, `uv run python -m pipeline.outliers`; `tests/test_outliers.py`; `pipeline/README.md`).
- It uses ingest's own units, measures and exclusions. `pipeline/ingest.py` was refactored to share them, and its output is byte-identical.
- For each unit × measure it reports t, the tail p on the unit's df − 1, the flag level and the unit's MSE without the plot.
- The report also gives the number of flags expected by chance.

**Counts** (|t| > 3 / |t| > 4, expected by chance at 4):

| System | Measure | Plots | > 3 | > 4 | Expected > 4 |
| --- | --- | --- | --- | --- | --- |
| Corn | yield | 10,214 | 89 | 27 | 7.8 |
| Corn | severity | 10,105 | 178 | 86 | 8.5 |
| White mold | yield | 3,791 | 36 | 7 | 1.1 |
| White mold | severity | 3,299 | 20 | 6 | 0.9 |
| Alfalfa | yield | 2,158 | 59 | 34 | 27.4 |
| Alfalfa | defoliation | 1,779 | 53 | 38 | 25.2 |
| Soybean foliar | yield | 4,407 | 52 | 8 | 1.8 |
| Soybean foliar | severity | 4,469 | 63 | 21 | 1.8 |

- Soybean foliar's 52 plots over 3 compares with the plan's 47 of about 3,900.
- Alfalfa's flags come mostly from units with 2 error df, where |t| > 4 happens 16% of the time by chance. A df-dependent threshold is worth considering.
- Corn severity flags 10× chance: severity is zero-inflated and heavy-tailed.

**Likely data errors, for the trial teams:**

| Plot | Value | Fitted | MSE without the plot |
| --- | --- | --- | --- |
| Corn 2023 DE Sussex 302 | 19.9 bu/A | 143 | −87% |
| Corn 2022 IN Tippecanoe 2 403 | 422.9 bu/A | | −77% |
| Corn 2022 KS Shawnee 112 | 69 | 197 | |
| Alfalfa 2016 Arlington R2-T1-D30-V1 | 4.50 T/A | 1.87 | −99% |
| Soybean foliar 2025 KY Princeton 17108 | 3.7 bu/A | | |
| Soybean foliar 2024 NE Harvard 310 | 1.7 bu/A | | |
| White mold 2019 IA Kanawha 401 | | | |

## 5. Points of method we disagree with, and the authors' replies

These were raised in the first review (in conversation, before any tests), and some drew a reply from the authors. Each gives the point, the reply where there is one, and our assessment, including where the reply is right.

### 5.1 Year belongs in the model

**The point.** The plan leaves year out of the random structure, because its variance was 0 on 2022–25 and year as a fixed effect had p 0.46 (plan 8.2). But the plan's own α by year runs 0.7, 1.9, 2.1, 3.5 and 6.0% (2024, 2022, 2023, 2025, 2026; Appendix A). Corn taught us this lesson (D22): without a year level, the leave-one-year-out year test failed (χ² p 0.0015), and the intervals on the expected return were 2–4× too narrow. With 2022–2026 there are 5 years, and our rule keeps year and program × year.

**Evidence on today's soybean foliar rows** (2022–2026, 98 trials; `explore/soybean_foliar_intercept.py`, section 5.8). With 5 years, year and program × year enter by our rule, and REML puts both at 0.00 in every proportion-scale variant. Fits with year in and out agree to 4 digits. Year as fixed effects: 2022 −1.2 ± 1.8, 2023 +0.8 ± 1.3, 2024 −0.5 ± 1.3, 2025 +1.3 ± 1.2, 2026 −0.3 (all within 1.1 SE of 0). These move the intercept by 0.2. Leave-one-year-out coverage without a year level is on target: 0.958 at 95%, 0.851 at 80%.

**Assessment.** The plan's α by year, which suggested a year effect, came from per-year fits with the observed covariate. Once the predicted covariate, the trial-level sampling error and the site-year level are in, the year-to-year spread is no more than sampling noise. So on these data the authors' choice changes nothing, and their check (leave-one-year-out coverage) confirms it. We keep the year level in the calculator by the design rule, because it costs nothing where it is 0 and protects where it is not (corn, D22). The thesis can leave it out on this evidence.

### 5.2 The efficacy spread τ double-counts with the predicted covariate

**The point.** The plan's break-even probability adds β²(τ_p X)² to the field variance σ(X)² (plan 12.3, both methods). The yield model fits on the *predicted* disease prevented, D = (1 − θ_p(X))·X, not the trial's actual control. So the yield residuals already contain β·(actual D − predicted D), the field-to-field variation in control. σ(X), estimated from those residuals, already includes it, and adding τ counts it twice. Willbur et al. 2019's τ term was coherent because that model used the observed covariate. The plan notes that adding an extra yield-noise term would double-count, but this one does too.

**Status.** Not a matter for a test; it follows from the model's definition. Not adopted. Our corn site random slope (D30) carries the extra spread that grows with the disease a program prevents.

### 5.3 G = e^B − 1 is a median

**The point.** See section 4.5. If the log scale is adopted, the expected gain needs the lognormal mean.

Likewise, θ from a log-ratio model is the typical-trial (median) θ. The plan uses it as the *mean* of the beta distribution in its Monte Carlo (plan 10.8, 12.3). That is a scale mismatch of 0.1–0.2 in θ (section 4.1, *Scale*).

### 5.4 Dropping zero-variance levels against priors (the authors' point 8)

**Their reply, in brief:**
- Dropping a level REML estimates at zero barely changes the estimates.
- CR2 by state already protects inference on α, β and θ against a misspecified random structure.
- Bayesian priors are valid but not required; REML + CR2 is the standard, easier-to-defend approach for a thesis.
- The concern matters most for prediction, and the leave-one-year-out coverage check is designed to catch that.

**Assessment: largely right for a thesis, not enough for the calculator.**
- *Point estimates.* Dropping a level REML puts at exactly 0 changes nothing, by construction; the state grouping in section 4.2 showed exactly that. The question is the level estimated at 0 with only 4–5 levels. Its true variance is uncertain, not known to be 0, and deleting it reports zero uncertainty from it.
- *CR2.* It protects the fixed effects' SEs, subject to the cluster count. By state with about 22 clusters, β had about 3.5 df (plan 8.3), so a CR2 interval for β is very wide. CR2 does nothing for the field variance, and the break-even probability depends on that directly. This is why the calculator publishes posterior summaries (D18, D23): REML's boundary zeros understated the uncertainty, and a prior on the groupings' total SD makes the levels share one total. An unidentifiable level then takes a share of it instead of adding a variance of its prior's size, and is not deleted. That is not free: white mold's published field SD is 1.28× REML's at the mean severity and 1.97× at no disease (0.0056 against 0.0028), with site and year holding 20% of the posterior field variance where REML gives them about 0. A thesis reporting α, β and θ with CR2 SEs need not do this; a calculator serving probabilities does.
- *Leave-one-year-out coverage* is the right check, and we agree to let it decide. With 5 years, though, coverage is judged on few held-out years, so a missing year level can pass by luck. Corn's year problem was only visible with 7.
- *Selection on the data.* "A level whose variance is estimated at zero is dropped" picks the structure from the same data, and the reported uncertainty does not reflect that choice. We chose one rule set by the design instead (D22).

**What would satisfy both.** The thesis keeps REML + CR2 with its structure, and reports the leave-one-year-out coverage by class (its section 13). The calculator keeps its design rule and posterior. The two will give nearly the same α, β and θ point estimates; they differ in the spread, where the calculator's purpose decides.

### 5.5 Programs differ only through θ

**The point.** The plan makes α and β common to all programs. Its tests found program-specific α and β not supported once the two thinnest programs were set aside (p 0.16 and 0.09; between-program SDs 0.35 points and 0.027), with Miravis Top the exception (plan 11.8).

Our models keep program random intercepts and slopes (partial pooling). A program with good data keeps its own estimate, a thin one is pulled toward the rest, and each program's interval carries its own uncertainty. With SDs as small as the plan found, the two approaches give nearly the same point estimates; ours keeps Miravis Top's difference visible instead of setting it to 0. In our first soybean foliar fit every program shrank to about 4% ± 0.8, which is close to the plan's model.

**Status.** Not adopted. Low stakes either way.

### 5.6 Unrated diseases as zero; no trial screens

**The point.** The plan assumes an unrated disease is 0, and excludes no trial inside the pipeline (plan 4.2). So the 2025 AL Tallassee trial (+134% under rust, a disease outside the model) goes straight into α.
- "Missing is null, never 0" is a project rule. The trial-data note DI50 (teams record only the diseases they find) makes 0 plausible for a disease the team looked for and did not find. It is not plausible for one never rated.
- Our data rules handle odd trials by rule, set before their effect is seen. The negative-control screen (D21) is one; DI46 lists the odd soybean foliar trials, with a sensitivity fit without them.

**Status.** Not adopted. The plan's own sensitivity check (its section 14, "Unrated trials") is the right test. Section 5.8 runs it.

### 5.7 The bootstrap (the authors' point 9)

**Their reply.** The plan already compares the bootstrap with the closed form and picks after the data are run, and they expected the closed form to win. "Can't be served in closed form" is a calculator constraint, not a statistical one. The concern about about 22 state clusters, several with 1–2 trials, is fair, and CR2 has the same limitation.

**Assessment: agreed on all three.**
- The closed form (their method 2) is what the calculator does (D9), with parameter uncertainty from the posterior covariance and θ's by the delta method.
- The serving constraint is ours, not a statistical objection.
- The few-cluster limitation applies equally to CR2 by state.

No further test is needed. If the thesis runs the bootstrap as a comparison, the calculator's closed form can be checked against it.

### 5.8 The intercept (the authors' point 10)

**Their reply.** α ≈ 2.8% against 0.2–0.8% in the lowest-pressure trials is the biggest scientific open question. A pressure-free model throws away the disease relationship that is the point of a disease-based ROI tool. The plan runs pressure-free as a comparator, and its calibration rule will fail the lowest class if α is wrong: let that test decide. The suspects are unrated trials at 0, the year effect, and Tallassee.

**Assessment.** We agree that the test should decide. Our recommendation for soybean foliar (Q17) was never pressure-free in place of the disease model. It was a pressure-free headline with the linear form as the challenger, compared by leave-one-year-out once the severity scales are settled. That is the same comparison the plan proposes. Where we differ is the default while the test is pending: a calculator serves a number every day, and a model whose lowest class may be miscalibrated by 2 points is a risk in the class where most growers' fields are.

**The suspects, tested** (`explore/soybean_foliar_intercept.py`, report `soybean-foliar/intercept.md`; 771 rows, 98 trials, 2022–2026).

The linear form here is ours: b0 + b1·(1 − θ_p)·S/100, with S the main disease's untreated severity, program random intercepts and slopes, and the design's groupings. "Lowest gap" is observed − predicted in the < 1% class, with D19's joint calibration p.

| Variant | b0 (%) ± SE | Slope ± SE | Lowest gap ± SE; calibration p |
| --- | --- | --- | --- |
| Baseline, linear (groupings by our rule) | 2.08 ± 0.66 | 0.292 ± 0.072 | −0.15 ± 1.13; 0.63 passes |
| Baseline, pressure-free | 2.83 ± 0.69 | n/a | −0.88 ± 1.13; **0.036 fails** (high class +3.8 ± 1.4) |
| The plan's structure (no year, no program × year) | 2.08 ± 0.66 | 0.292 | identical |
| Trial + site + state | 2.07 ± 0.66 | 0.295 | −0.14; 0.62 |
| Year as fixed effects | 1.87 ± 0.73 | 0.294 | +0.06; 0.57 |
| *Suspect 1:* "none found" trials out (24) | 2.76 ± 0.95 | 0.269 | −0.21; 0.77 |
| *Suspect 1:* trials with no foliar rating out (14) | 2.64 ± 0.87 | 0.272 | 0.00; 0.76 |
| *Suspect 1:* neither FLS nor SBS recorded out (19) | 2.11 ± 0.77 | 0.253 | +0.45; 0.84 |
| *Suspect 3:* DI46's two odd trials out | 1.81 ± 0.60 | 0.274 | +0.13; 0.85 |
| *Suspect 3:* Tallassee out | 1.87 ± 0.61 | 0.271 | +0.06; 0.73 |
| All suspects ("none found" and DI46 out, year in) | 2.18 ± 0.80 | 0.256 | +0.37 ± 1.99; 0.96 |
| Log response ratio, baseline | 1.64 (median), 1.66 (mean) | 0.263 | +0.28; 0.49 |
| FLS + SBS (the plan's measure), baseline | 2.17 ± 0.62 | 0.213 | +2.74 ± 3.03; 0.70 |
| FLS + SBS, 2022–25, trial / site / state (the plan's setting) | 2.48 ± 0.70 (pressure-free 3.36) | 0.189 | +3.77 ± 3.73; 0.66 |
| The same without Tallassee | 2.06 ± 0.66 (pressure-free 2.68) | 0.202 | +0.59; 0.63 |
| Concave disease term (corn's log damage, k = 10) | **1.52 ± 0.67** | 1.21 ± 0.26 | +0.37; 0.74 |

*The lowest class itself* (< 1%, 35 trials): the trial-weighted mean is 1.95 ± 1.13% (median 1.40), and the precision-weighted (GLS) mean is 1.04 ± 0.68%. The two differ because imprecise low-yield trials (checks of 18–44 bu/A) carry large benefits either way.

*The suspects, one by one:*
1. **Unrated trials at 0: not the cause; they work the other way.** These are low-benefit trials at S = 0, so they pull the intercept *down*. Leaving them out raises it by 0.6–0.7.
2. **Year: it enters, at 0, and changes nothing** (section 5.1).
3. **Tallassee: small on our measure, large on the plan's.**
   - On the main disease, it is a rust trial with a main disease and moderate severity. Leaving it out lowers the intercept by 0.2, mostly through the field SD (4.3 → 2.9 points with both DI46 trials out).
   - On the plan's FLS + SBS measure, its LD is 0, so its +134% sits in the zero-pressure class. In the plan's setting it raises the intercept from 2.06 to 2.48 (pressure-free 2.68 to 3.36), and the lowest class's GLS mean from 1.13 to 6.84.
   - **This is the likeliest reason the plan's α is as high as 2.8%.** A rule screening trials dominated by a disease outside the measure (or the main-disease measure, where rust counts) would remove most of the problem.

*What remains looks like the linear form's shape.* With the odd trials out, the class means rise steeply from 0 to about 2.5% severity and then flatten, so a straight line overshoots at 0. Corn's concave log-damage term lowers the intercept to 1.52%, close to the lowest class's GLS mean (1.04%). Against the linear form it gains ML ΔAIC −5.3 and leave-trial-out +2.5 ± 1.7. That is a form choice, governed by the form rule, not D17 (an earlier draft of this note applied D17 here). The two tie on leave-trial-out, and the linear form, 5.3 AIC worse, drops out, so **the form rule would choose the concave form.** That is subject to its admissibility and realism checks, which have not been run for this crop. It also supports the authors' instinct that the linear α is too high.

*Calibration and validation.*
- No linear variant fails the lowest class: gaps −0.2 to +1.0, SE 1.1–2.0.
- Leave-one-year-out (new code, since `pipeline.validate` does not yet cover this system):
  - linear baseline: coverage 0.958 (95%) and 0.851 (80%), lowest-class bias −0.11 ± 1.14, high class −0.66 ± 1.58;
  - pressure-free: coverage 0.958 and 0.857, but the high class is under-predicted by +3.94 ± 1.33.
- A caution on "let calibration decide": the class rule counts each trial once (SE about 1.1 in the lowest class). It cannot tell an intercept of 2.1 from the precision-weighted 1.0, so it is a weak test of α specifically. The leave-one-year-out bias and coverage by class are the better test.

**Verdict on point 10.** The authors are right that the disease relationship should be kept. On today's data the linear model calibrates in and out of sample, and the pressure-free model does not. Our earlier recommendation (a pressure-free headline, `docs/methods.md` *Approaches tried*, from the 2026-12-14 data) is withdrawn. Their high α is mostly the Tallassee trial under the FLS + SBS measure, and partly the linear shape near 0. When soybean foliar is built (Q17):
- the concave (log damage) form is the expected choice by the form rule, with the linear form as the fallback if it fails admissibility;
- the log response ratio is the candidate scale;
- the odd trials go through the data rules.

## 6. The two papers

Both are the origin of the calculator's economic framework, and are now cited on the About page and in each parameter file's provenance (D34). Neither paper's estimation methods supersede the pipeline's: each limitation below was already fixed in our pipeline, for the reason given.

**Willbur et al. 2019** (Phytopathology 109:1157–1170; white mold, 2009–2016, 25 site-years). It sets out the framework: efficacy as a conditional beta distribution (mean θX, SD τX); a linear yield benefit in disease prevented; expected return P·Y·β(1 − θ)X − C; the break-even disease level; and the break-even probability by Monte Carlo.

| Limitation | How the pipeline fixed it |
| --- | --- |
| The network meta-analysis sets the within-study covariances to 0, ignoring the shared check | Exact shared-check covariance (D19). On the plan's data, ignoring it made SEs 18–24% too large and the between-trial variance about 3× too large (plan 7.3). |
| The economic model's yield regression is unweighted, treats trial rows as independent, uses the observed covariate and has no intercept (dropped after a test) | Trial-level sampling covariance with the design's random effects (D16, D22); the predicted covariate (D21); the intercept kept, with its uncertainty in every interval (D19) |
| θ comes from a beta likelihood, which is undefined at zero severity | The legacy app inherited this (L20). Corn uses a log-ratio meta-analysis with an offset, white mold and alfalfa a ratio of sums (D14, D26). |
| The Monte Carlo holds the parameters fixed, so the probabilities ignore estimation uncertainty and are too confident | Parameter uncertainty included in closed form (D8, D9) |
| Its logistic yield-loss curve (no loss below DIX about 40) is at odds with its own linear economic model through the origin | The linear form with an intercept, chosen by the form rule (D19, D20). On the same trials the slope at DIX 20–40 is 0.50 ± 0.07 (section 4.6). |
| Its slope (0.71) | Reproduced from those trials (0.73), and shown to differ from 2017+ (section 4.6) |

**Wise et al. 2019** (PLoS ONE 14:e0217510; corn, V6 against VT timing, 2014–2015). It computes the probability of recovering the fungicide cost from the mean response and the between-trial SD.

| Limitation | How the pipeline fixed it |
| --- | --- |
| The effect size is the absolute kg/ha difference, which does not scale with a grower's yield | Proportional benefit times the grower's yield |
| Rows from one trial are treated as independent | Shared-check covariance and the trial level |
| Disease enters only as a < 5% / ≥ 5% category, and the response came out lower at high disease | A continuous disease term with realism constraints |
| P(ROI) = Φ((D̄ − C)/τ̂) leaves out the uncertainty in D̄ | Both included (D8) |
| Post-hoc power analysis, which is a function of the p-value and adds nothing | None |

Its finding that VT applications beat V6 agrees with corn's V10–R3 window (D14).

## 7. If a part has to be adopted anyway

If some of the plan must be adopted regardless of the tests, these are the cost and the safeguards for each item, so it can be done without breaking the calculator's one implementation (`service.calculate` for REST, MCP and the web app). Anything adopted against the rule should be recorded as a decision saying so, as D22 and D32 did.

| Item | What it takes | Safeguards |
| --- | --- | --- |
| **The log response ratio** (the strongest case; open) | A `scale` flag per crop in the parameter file (`src/cpn_roi/params.py`). In `roi.py`: the expected benefit e^{η + (xᵀCx + F²)/2} − 1, the chance P(B > ln(1 + c)), still exact, and intervals back-transformed from the log scale. The response in `prepare.responses`, the Bayesian model's likelihood scale, the publish step, the calibration and the realism checks on the proportion scale. | Every crop at once; leave-one-year-out first |
| **θ(pressure)** | A θ-by-pressure block per program (level a_p, common slope b, their covariance, the smooth form's constants). `roi.terms` evaluates θ_p(S) at the severity. The delta method gets gradients for a_p and b; b is shared, so the programs' uncertainties correlate. The publish step's θ gradients change likewise. `/v1/efficacy/corn` reports θ by severity. | Only the smooth form: the hard cap fails the realism gate (section 4.1) |
| **State** | One word in `prepare.RANDOM_GROUPS`, then refit and republish every crop | Its REML variance is 0 where identified. Under the prior on the groupings' total SD (D23) it takes a share of the total instead of adding its own; check corn's C4 and its intercept SE |
| **Region** | An optional `region` input like corn's disease: a region block in the parameter file (states, trial counts, per-program offsets and their covariance, partial pooling), an optional API field (default: the pooled answer), a select in the web app beside the disease select (`DiseaseField.svelte` is the model), a flag for a state outside the trial states | Partial pooling, not a fit per region; the pooled answer as the default |
| **SIMEX** | Run in the fit step, shifting the coefficients by the full-data correction before publishing | The correction is under 0.3 SE (section 4.4), so this changes almost nothing; a report line is enough |
| **The plan's structure (no year, levels at 0 dropped)** | Not recommended for the calculator (section 5.4) | If required, keep the posterior and report the leave-one-year-out coverage by class beside every publish |

## 8. Thesis analysis and calculator: what can differ

The plan says it was written for a thesis chapter, a paper and the tool's parameters. Most disagreements dissolve once the two uses are separated.

- **The thesis can use REML + CR2 by state, its own structure and its own tests.** Its point estimates of θ, α and β will be close to the calculator's on the same rows. Where they differ, the reason is in this note.
- **The calculator serves predictions.** It needs the predictive spread to be honest (the posterior), its curves to be smooth (realism gates) and its answer to come from one implementation (closed form). Its adoption rules are about prediction, not significance.
- **Shared data and rules.** The same trial-data exports, curation fixes (the outlier list in 4.7 goes back to the trial teams), disease measure and pressure classes keep the two comparable.

## 9. Reproducing every number

From the repository root, with the exports imported (`bin/import-trial-data`) and ingested (`uv run python -m pipeline.ingest`):

```bash
uv run python -m pipeline.fit.explore.theta_pressure [crop ...] --force-yield   # 4.1 (corn about 16 min)
uv run python -m pipeline.fit.explore.state_region [crop ...]                   # 4.2, 4.3 (about 30 min)
uv run python -m pipeline.fit.explore.simex [crop ...]                          # 4.4 (corn about 11 min)
uv run python -m pipeline.fit.explore.log_ratio [crop ...]                      # 4.5
uv run python -m pipeline.fit.explore.soybean_older                             # 4.6, white mold (about 6 min)
uv run python -m pipeline.fit.explore.time_drift [crop ...]                     # 4.6, every crop
uv run python -m pipeline.outliers [system ...]                                 # 4.7
uv run python -m pipeline.fit.explore.soybean_foliar_intercept                  # 5.8
```

Crops are `corn`, `soybean` (white mold), `alfalfa` and `soybean-foliar`. The reports are written to `pipeline/build/<crop>/` as `.md` and `.json`. Simulations are seeded (20261217).

The numbers in this note are from the 2026-12-17 exports:
- corn: 221 trials;
- white mold: 25 trials from 2017, 47 with the older trials;
- alfalfa: 15 trials in the fit;
- soybean foliar: 98 trials, 2022–2026.

## 10. Open items

- The log response ratio: a leave-one-year-out comparison for white mold and corn, then decide for every crop together; soybean foliar built on both scales.
- Soybean foliar (Q17): the linear disease model as the baseline (section 5.8; the pressure-free headline is withdrawn), with a concave term as the challenger and the log response ratio as the candidate scale. Settle the pressure measure (main disease or FLS + SBS; under FLS + SBS a rule for trials dominated by an unmeasured disease is needed), the severity scales (F6) and θ's year-to-year shift. Add the system to `pipeline/validate.py`.
- S15 (white mold rating by state and era): could reopen the 2009–16 trials.
- The outlier list (4.7) to the trial teams; a df-dependent flag threshold.
- To watch: Xyway LFR's eroding control; corn's intercept SE by CR2 clustered by state (1.6×).
- The 2026 corn trials: the independent test of the frozen corn model (D25), and a second look at region (Q7) and θ(pressure).

## 11. Anticipated objections and corrections

Two independent reviews of this note and of the adopted methods were run on 2026-12-17. One argued the plan's side. The other was a neutral statistician reviewing the adoption rules. Their main points are below, with our assessment, so the discussion starts from them. Where they found an error, the sections above are corrected.

| Objection | Assessment | Action |
| --- | --- | --- |
| **Same bar for everyone.** Our incumbents fail bars we apply to the plan: corn's form against the rule (Q14), alfalfa miscalibrated by override (D32), corn's published model failing C3 and C4, rules set after seeing results (D17's tie-break, D19, D22, D23, D30, D32). | **Fair.** Each exception is recorded, but section 2 said the rules were "applied unchanged" without listing them. | Section 2 now lists them. Section 12 proposes a symmetric challenger-against-incumbent procedure. |
| **The wrong rule for the concave soybean foliar form** (§5.8). | **Correct.** It is a form choice: the form rule chooses the concave form (subject to admissibility). | §5.8 corrected. |
| **θ(S) would pass D27's bar** (non-inferior, calibrated, realistic), which adopted corn's disease mix at a tie. | **Partly.** D27's rule was for a covariate the API needs once a grower names a disease; θ(S) answers no input. Under the form rule that governs it, θ(S) ties, and parsimony keeps constant θ (white mold closest, ΔAIC −3.7). | §4.1 restates the verdict under the form rule, with the power statement. |
| **The θ-pressure test had low power for soybean foliar**, and "not monotone" and "moves around" overstate. | **Correct for soybean foliar** (about 30% power against −0.15; slope stable at 1–5%). **Not for corn**, whose estimate rules the effect out. | §4.1 corrected; the plan's exact specification is an open item. |
| **The log scale wins most trials** (62% of corn's, 68% of soybean foliar's); the corn "tie" rests on one trial. | **Fair.** The paired-SE test is inefficient with heavy tails. | §4.5 updated. The leave-one-year-out run on the log scale is the next analysis, decided per crop. |
| **The CR2 signal that led to D30 is filed as "to watch" when it points at state** (corn's intercept 1.58×, where C4 fails). | **Fair.** | §4.2 updated; D30's comparison rerun with state, checked against C4 (section 12). |
| **The prior "adds no variance"** is contradicted by the white mold file (site and year 20% of the posterior field variance; field SD 1.97× REML's at no disease). | **Correct; the wording overclaimed.** The prior makes levels share a total instead of each adding a prior-sized variance; it still widens the spread where REML is at a boundary. | §5.4 and §7 corrected. A Dirichlet-concentration sensitivity and a no-unidentified-levels posterior, compared on leave-one-year-out coverage, are proposed. |
| **The older white mold trials' exclusion rests on a 0.6-SE log-score difference.** | **Fair.** The predictive evidence is weak either way; the halved slope (era LRT p 0.005) and the present-day concern carry the decision. | §4.6 now calls it a moderate, precautionary decision. |
| **Under-prediction is not "safe"**: it suppresses sprays that would pay. | **Correct.** | §4.6 reworded; forward-chaining validation proposed. |
| **Leave-trial-out is the wrong arbiter for terms acting at year, site or state level.** The held-out trial borrows its year and site effects from other trials. | **Correct, and important.** It biases tests of year trends, region (where the site SD > 0: soybean foliar) and state towards a tie. Corn's region verdict holds (site and state SD 0). | Section 12: match the arbiter to the level. Soybean foliar's region to be retested leave-site-out. |
| **Nuisance terms are judged as moderators.** Inoculated corn trials respond more (intercept +2.9 ± 0.9 points, slope +0.22 ± 0.05, ΔAIC −25), but fail the predictive bar. The served estimand is natural infection, so the question is bias, not prediction. | **Correct in principle.** The pipeline already evaluates nuisance terms at their reference level (alfalfa's unlabelled interval). The served effect is about 0.2–0.3 points per class, about $2/acre at corn's defaults, upward. | Section 12: decide adjustment terms on estimate and materiality, served at the reference level. |
| **Calibration by class cannot test an intercept** (this note's own §5.8 admission), so it is a weak low-class safeguard in every crop. | **Fair.** It is a gross-error gate, not a test of α. | Section 12: report the class table on leave-one-year-out predictions; express the 1-point floor in $/acre per crop. |
| **ML AIC counts rows, not trials**, and requiring it together with leave-trial-out makes the conjunction a strict test (about α 0.02) with an unstated false-negative rate in small crops. | **Fair.** | Section 12: AICc with trial n, or AIC as a tie-break only; per-crop power statements. |
| **The τ double-count argument needs the heterogeneity's growth to carry the efficacy spread**; only corn has a random slope. | **Partly.** The argument holds by construction for the mean-zero part; whether the (1 + S)^b scaling is enough is testable. | Check high-class coverage and z² for white mold and soybean foliar. |
| **Region × class calibration in corn** (North 6.9 against South 2.5 points at high pressure, North higher in 7 of 7 years) may hide inside a pooled tie. | **Worth reporting.** | Calibration by region × class for the published corn model, as a diagnostic. |

**Conceded by the plan's side:** the median-against-mean point (§5.3), SIMEX's irrelevance at reliability about 0.98 (§4.4), and the bootstrap (§5.7).

## 12. Proposed changes to the adoption rules

*Outcome:* adopted as D35, implemented on 2026-12-17 (session 20). The 2026 corn tests are registered as D36. The first analyses under the new rules are D37: the log response ratio for corn and white mold, corn's inoculation as an adjustment, state not added. Details: `docs/history/pipeline-log.md`, 2026-12-17, *D35's first analyses*.

These are proposals for the maintainer, not decisions. They come from the neutral review and from the objections above. Each keeps the rules written down and set before the data they judge, which is what makes them defensible. Each also makes the rules more even-handed, more flexible where the data are few, and tied to what changes for a grower.

| # | Proposal | Why | Risk, and how to contain it | Our recommendation |
| --- | --- | --- | --- | --- |
| R1 | **A tiered rule by kind of change.** (a) *Adjustment terms* served at a reference level (inoculation, an era term, alfalfa's unlabelled interval): adopt on the estimate (\|z\| > 2) plus materiality. (b) *Grower-supplied moderators* (region): a paired predictive gain ≥ 2 SE at the level the term acts on, plus materiality, fitted with partial pooling so a weak term costs little. (c) *Forms, scales, covariate definitions:* the form rule as written. | One bar was being used for three different questions. | More discretion. Write the criteria per term before looking at the data. | **Adopt.** |
| R2 | **Match the arbiter to the term's level.** Leave-one-year-out for year-level terms; leave-site-out for site, state and region terms; leave-trial-out for trial-level terms and forms. | Leave-trial-out borrows year and site effects from the held-out trial's neighbours. | Fewer folds means noisier scores. Report SEs and the number of folds. | **Adopt.** |
| R3 | **A symmetric challenger-against-incumbent procedure.** Both scored on the same folds, paired. The incumbent's own validation failures and overrides are listed beside every rejection. A challenger that fixes an incumbent failure (e.g. C4) gets credit for it. | Status-quo bias: today the incumbent faces only the gates. | None beyond run time. | **Adopt.** |
| R4 | **Materiality in every comparison.** Report the change in expected net $/acre at the defaults by class, the share of the input grid where "pays or not" or the top-ranked program flips, and the change in each chance. A term that passes but changes nothing material need not be adopted. A term that fails but moves numbers materially is disclosed as a sensitivity. | Likelihood bars don't say whether a grower's answer changes. | The materiality threshold is a judgement. Set it per crop in $/acre, in advance. | **Adopt.** |
| R5 | **The calibration floor in $/acre per crop** (e.g. a fraction of a typical program's cost) instead of a fixed 1 point. Also report the class table on leave-one-year-out predictions. | 1 point is about $9/acre for corn (near the margin between paying and not) and generous for others. | Changing a gate after seeing results. Set it before the next refit and record it. | **Adopt the reporting now; decide the floor before the next refit.** |
| R6 | **AICc with n = trials, or AIC as a tie-break only.** | Row-level AIC overstates information in clustered data. | Small. | **Adopt AICc with trial n for moderators.** |
| R7 | **Per-crop power statements:** the smallest leave-trial-out gain and class gap each crop can detect, printed beside every "not adopted". | "Not adopted" reads as "no effect" in 15–25-trial crops. | None. | **Adopt.** |
| R8 | **Pre-register the 2026 corn tests now**, as D25 did: region, θ(S), the log scale, state, inoculation as an adjustment, the forward-chaining check, each with its decision rule. | The 2026 corn trials are the only hold-out left. Soybean foliar's 2026 trials are already in its data. | None. | **Adopt before the 2026 corn export is opened.** |
| R9 | **Stacking (predictive model averaging) for close calls** between admissible forms or scales, served as the mixture's mean and variance in closed form. | Avoids a hard switch on a 1.5–2 SE difference. | More complex parameter files; harder to explain. | **Defer.** Revisit if the log-scale decision is close. |
| R10 | **State in the design groupings under the total-SD prior** (D22's own logic), checked against corn's C4 and its intercept SE clustered by state. | State is a design level above site; leaving it out is a data-driven choice. | Small run-time cost; may widen the low class's interval. | **Test first** (D30's comparison rerun), then decide. |

**Thesis and production (section 8), agreed in writing.** Following the neutral review, the shared definitions should be written down with the authors:
- the export version (its checksum);
- the exclusion and screening rules, including one for trials dominated by a disease outside the measure (Tallassee);
- the disease measure (main disease or FLS + SBS: this one choice moves α by about 0.4 points);
- the pressure-class cut points;
- θ's scale (median or mean) and the response scale.

The paper reports parameters. Any grower-facing number either comes from the calculator or is labelled as a different estimand, with a reconciliation table on the same rows. Otherwise extension staff will quote whichever number is printed, and reviewers will ask why CPN's tool doesn't match its own paper.

**Analyses these proposals call for, in order of value:**
1. The leave-one-year-out validation on the log scale for corn and white mold (C1–C5, C4 especially), and the Jacobian-adjusted AIC.
2. D30's comparison rerun with state intercepts and slopes, checked against C4.
3. Inoculation as an adjustment term served at natural infection, with its materiality.
4. Soybean foliar's region leave-site-out; corn's calibration by region × class.
5. Forward-chaining validation for corn (the 2024–25 gap).
6. The plan's exact θ-pressure specification on the curated rows.
7. The prior's sensitivity to the Dirichlet concentration, on leave-one-year-out coverage.
