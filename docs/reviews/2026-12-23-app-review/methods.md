# Methods review (statistics)

Scripts and output: `(scratch, not kept) methods/` (raw.py, split.py, split2.py, nat.py, c4.py, inoc.py, api.py, diff.py). My refits are REML, not the posterior; the REML corn fit reproduces the published nets to within about $2.

**Overall:** the core approach is right and the raw data support it. No finding says the served expected benefits are wrong. The problems are in the validation's chance criterion, what users are told, how certain corn's intervals and headline are, and what the default class shows.

## Findings

### 1. Validation criterion C4 fails a correct model almost every time, so "corn's low-class chance is overstated" is not established
high | M | reproduced for the simulation | `pipeline/validate.py:95` (CHANCE_TOL), `:264-278`, `:1027`; docs/methods.md 9.3 and 10; `web/src/components/About.svelte` ("How well does the model predict?")
- C4 estimates a bias and a spread ratio κ from held-out residuals after subtracting plot noise, then requires |published − implied| ≤ 0.10. In the low class plot noise (SD 5.7 points) is over three times the field SD (1.7), so κ is barely identified. Reported κ: corn 0 / 0.78 / 1.27 / 1.10 by class; soybean foliar 0 / 2.5 / 2.6 / 0.48.
- I simulated 2,000 datasets from the published model itself on the real rows (real V0, trial/year/site sharing, coefficient error) and applied the project's own `deconvolve` and `implied_chance`. A **true** model fails C4 in at least one class 94% of the time for corn and 99% for soybean foliar. The low class alone fails 69% and 77%. The gap's SD in the low class is 0.18-0.19 against a tolerance of 0.10. Corn's +0.20 low-class gap or larger arises in 25% of true-model runs. Soybean foliar's -0.30 or lower arises in 6%.
- The report's own other check disagrees with "0.13 implied": the posterior check gives 0.29 against 0.32 published, and the bootstrap interval of the gap is 0.00 to 0.33.
- The none-or-trace class "passes" only because κ is 0 (a step function); its gap interval is -0.56 to +0.05.
- The rerun on the live fit (validation.json, 2026-12-21-bf474e5) now also fails the moderate class, by -0.100. That is the same noise.
- The stated cause is wrong too. methods.md calls it "the normal tail's skew problem (D25)", but `implied_chance` assumes a normal, so it cannot detect skew. The gap comes from the mean residual (-1.3 points) and κ. That mean is row-weighted: in sample the naturally infected low trials miss by -0.4 ± 0.6 points when each trial counts once.
- It matters for decisions: `SYMMETRIC_RULE` and the pre-registered D36 rule for state adopt a challenger that "fixes a C3 or C4 failure". On C4 that is close to a coin toss.
- Affects: readers of the About page; every model choice C4 feeds, including the 2026 tests.
- Fix: retire C4 as a pass/fail, or set its limit by simulation from the fitted model. Lean on C3 (observed outcomes, noise included) and the posterior check. Amend D36's C4 clause **before** the 2026 export is opened.
- Maintainer's choice: yes (it changes a pre-registered rule).

### 2. The "0.33 low-class chance" is not a number any user is served
medium | S | reproduced | methods.md 6.1, 9.3, 10; About page's corn bullet
- 97 of the 466 low-class rows (13 of 59 trials) are inoculated. The validation scores them with the inoculated intercept (+0.025), giving them a mean chance of 0.70. The calculator serves natural infection, where the row-weighted mean is 0.22. Across the 19 programs the API's low-class mean at the defaults is 0.19 (top: Tilt 0.43). With the inoculated intercept included I get 0.32, matching the validation.
- So the page tells growers the tool says "about 32%" at low pressure when it says about 20%.
- Fix: report C4, and any chance quoted to users, on naturally infected rows, evaluated as served.

### 3. The About page's corn accuracy figures describe a retired model
medium | S | traced | `web/src/components/About.svelte:263-266`
- It says 32% against 16%, and "programs given a 70-80% chance paid for themselves in about 55%... treat high chances as optimistic". The 55% belongs to the proportional-scale model replaced by D37. In the current validation that bin is 0.74 predicted, 0.65 observed (gap -0.09, SE 0.07; not a miss). The current low-class pair is 0.32 against 0.12, subject to findings 1 and 2.
- These two corn figures are typed into the page and nothing ties them to validation.json.
- Fix: rewrite after settling finding 1; generate the figures from validation.json or add a test that compares them.

### 4. Corn's intervals leave out year-to-year variation in the disease response
medium (high if it survives the posterior and leave-one-year-out) | M | reproduced (REML) | `pipeline/fit/corn.py` SLOPES (D30); `pipeline/fit/explore/corn_slopes.py`
- D30 tried random disease slopes by trial, site, year, and trial + site. It never tried **site + year**. The held-out high class swings by year: -4.2, -4.5, +5.0, -4.8, +1.8, +1.7, +5.6 points (2019-2025).
- Adding a year slope beside the site slope improves REML by 8.8 for one parameter (boundary p about 0.0015). Slope SDs: site 0.44, year 0.39. The disease slope barely moves (0.685 to 0.691) but its SE goes from 0.134 to 0.197.
- 95% half-widths, published structure against site + year: Revytek at high ±$18.9 to ±$26.9; Veltyma at high ±$18.3 to ±$26.4; Revytek at moderate ±$11.7 to ±$14.9; Quadris at moderate ±$9.7 to ±$10.8. Expected nets move by about $1. At high pressure Revytek's interval goes from clearly above zero to just above zero ($1.6), and Topguard EQ's from +$9 to +$2.
- The year slope would also widen the field spread behind the chance to break even.
- Site + trial slopes improve REML by a similar 9.7 but leave the slope's SE at 0.134. The two answer different questions, and with 7 years the year slope is weakly estimated.
- I did not run leave-one-year-out or the Bayesian fit on it. The year slope alone failed C3 and C4 in D30's comparison.
- Fix: run site + year through the leave-one-year-out comparison and the posterior; adopt if it holds, or widen the wording.
- Maintainer's choice: yes.

### 5. Corn's headline count at moderate pressure depends on a constant held fixed
medium | S to state, M to fix | reproduced | methods.md 6.1, section 8 item 5; `web/src/lib/summary.ts`
- "10 of 19 programs are expected to pay" sits on a knife edge: the median program's net is about $1. Refitting with other damage-scale constants k gives:

| form | REML criterion | programs paying at moderate | best at moderate | programs paying at high | best at high |
| --- | --- | --- | --- | --- | --- |
| k = 5 | -5943.6 | 10 | Topguard EQ +$7.4 | 16 | +$22.1 |
| k = 10 (published) | -5945.2 | 10 | Quadris +$7.0 | 17 | +$28.1 |
| k = 20 | -5943.2 | 7 | Quadris +$6.5 | 19 | +$32.5 |
| k = 50 | -5937.8 | 5 | Quadris +$5.4 | 19 | +$35.4 |
| linear | -5927.1 | 2 | Quadris +$3.3 | 19 | +$35.5 |

- k = 5 and 20 fit about as well as 10 (REML values across k are only roughly comparable because the column's scale changes). Within that range the best net at high moves $10 and the count at moderate moves from 10 to 7. methods.md says k's uncertainty is left out; it does not say how much that is, and users are not told.
- Fix: publish a form-sensitivity line beside the prior-sensitivity one, or average over k. In the headline, count "about break even" (say within ±$3) separately from "expected to pay".
- Maintainer's choice: yes, for the headline.

### 6. The default class decides the headline, most of all for white mold
medium | M | reproduced | `publish.DEFAULT_CLASS`; Q8(a), Q12 (open: this quantifies them)

| crop | paying at the default class | averaged over all the trials' severities | best at default | best averaged |
| --- | --- | --- | --- | --- |
| Corn | 10 of 19 | 6 | Quadris +$7.01 | Quadris +$5.16, chance 0.49 |
| White mold | 9 of 11 | 5 | Endura @ R3 +$85.25 | Cobra @ V4/V5 +$24.05, chance 0.51 |
| Soybean foliar | 4 of 18 | **0** | Topguard EQ +$9.13 | -$0.47 |
| Alfalfa | 0 of 4 | 0 | -$13.39 | -$14.65 |

- White mold opens on DIX 32, a severe epidemic, though 12 of its 25 trials had none or a trace, where 0 of 11 pay. Trials are usually sited where disease is likely, so growers' own mix is probably milder still (my judgement, not tested).
- Fix: an "unsure / average of the trials" option, exact with the existing mixture code, as the default or shown beside it. At least don't open white mold on its worst class.
- Maintainer's choice: yes.

### 7. Users are not told that programs differ almost only by disease control and price, and white mold's text says otherwise
medium | S | reproduced | About.svelte, white mold bullet; results page
- The page says each white mold program has "its own slope from its own trials". The published slopes run only 1.23 to 1.42 because they are pulled almost entirely to the shared one. For corn the program slope SD is 0.
- At moderate pressure corn's net ranking follows cost (Spearman 0.70 with low cost) and not yield benefit (0.03 with gross benefit). Quadris is first with one of the weaker controls because it costs $17. None of this is said beside the ranking.
- Much of each interval is shared by all programs (corn at moderate: median SE $5.9, of which about $3.5 is program-specific). Overlapping bands therefore don't show whether two programs differ. Using only the program-specific part, Quadris is truly best with probability about 0.3 (approximate; it treats programs' errors as independent).
- Fix: correct the white mold sentence. Add one line at the ranking: programs share one yield response; they differ by control of the disease and by cost; near neighbours are not distinguishable. Optionally serve a "chance it is the best" or a difference from the top.

### 8. Alfalfa's About text says benefits "held up well" for a file published by override
medium | S | traced | About.svelte, alfalfa bullet; `params/alfalfa.json` notes
- The calibration check failed (p 0.022): moderate under-predicted by 4.7 ± 2.2 points, high over-predicted by 6.2 ± 2.3. Held out, the high class is predicted 13.0% and observed 4.0% (2 trials). The page mentions neither the failure nor the override, and the file's note calls it "narrowly".
- Fix: say the model does not match the trials by pressure class, and that the one conclusion to take is that no program pays at default prices. That conclusion is sturdy: at moderate, no program pays even at $300/ton hay (best -$6.7).

### 9. Corn's site slope may not be what D30 says it is
low-medium | M | reproduced, interpretation unconfirmed | D30; `Term.field_variance`
- I split the disease term into severity at an average control, and the program's departure from average control. The site variation then falls entirely on the second part (SD 0.66) and none on the first (SD 0). Putting it only on the first loses the whole gain (REML -5913 against -5942 on the second and -5945 as published).
- So the data show sites differing in how much *better control* pays, not in how much yield a point of disease costs, which is how D30 and the About page describe it. The API applies the variance to the full term (0.225 x²), which drives the field spread at high pressure.
- Fix: check together with finding 4 before 2026.

### 10. The rules were revised often after results were seen, and the reported uncertainty does not say so
low (disclosure) | S | traced | methods.md 5.2, 9.1, "Approaches tried"
- Form rule: D17, D19, D20, D28. Prior: chosen after seeing four variants. Soybean program rule: after the counts. Corn's form: the maintainer's choice, not the rule's. Inoculation: rejected, then adopted under a changed rule. Each is recorded honestly in the docs, which is unusual and good.
- What remains: leave-one-year-out freezes the form, constants, classes, screen and program list, all chosen on the same years, and corn's θ sees the held-out year. It tests coefficients, not the procedure. The About page's "refitted... then tested on unseen results" reads stronger than that.
- Fix: one sentence there. The frozen 2026 test is the right remedy; keep it clean (finding 1).

## Checked and sound
- **Ranking by disease control is supported by yield.** This was my main doubt. I split the disease term into the severity part (mostly between trials) and the control part (between programs) and fitted both. Slopes agree: corn 0.70 ± 0.19 and 0.58 ± 0.19; white mold 1.06 ± 0.39 and 1.57 ± 0.36; soybean foliar 0.97 ± 0.38 and 1.28 ± 0.27. Programs that control disease better do yield more, by about what the severity slope implies.
- **Raw data against served.** Corn's trial-weighted mean benefit is 1.5 / 2.0 / 3.9 / 5.9% by class, a smooth rise the model follows. White mold: -1.2 / 2.6 / 13.0%. Soybean foliar: 1.7 / 4.9 / 3.8 / 6.2%; its low class sits above the model (known). Program means at moderate and high pressure rank like the predictions (Spearman 0.80, 0.64 and 0.52), and no published program is beyond 1.6 SE of its prediction there.
- **Inoculated trials.** Refitting corn on natural infection only changes expected benefits by under 0.15 points per class (median program); class gaps are all within 0.5 points.
- **The estimand is coherent.** The lognormal mean for dollars, the interval on the field-averaged benefit and the exact tail for the chance agree with each other and with the page's description. A positive expected net with a chance below 0.5 is possible and correct on the log scale.
- **Weights at the unit's mean, moderated MSEs, known sampling covariance and one total prior on the groupings** are well chosen. Corn's prior sensitivity is negligible ($0.25, 0.003).
- **White mold:** thin (10 heavy trials) but flagged, with wide intervals. "Nothing pays without mold" is supported by the raw means.
- I read docs/reviews only after forming these views. Review C had already shown that program ranking is mostly disease control and that corn's misses are mostly by year; review B had already objected to the default class.
