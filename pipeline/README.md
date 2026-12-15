# ROI pipeline

From the curated trial data to the parameter files the API serves (`params/<crop>.json`). Each step reads only the previous step's output. Every published number traces back to an export checksum.

```
trial-data/exports/<system>/   (the curation project's hand-off, trial-data/README.md)
   │  bin/import-trial-data     copy, checksums verified
   ▼
pipeline/data/<system>/
   │  pipeline/ingest.py        plots → one row per trial × unit × treatment
   ▼
pipeline/build/<crop>/trials.csv, ingest.json
   │  pipeline/fit/<crop>.py    published programs, yield model, θ, checks, sensitivity, parity
   ▼
pipeline/build/<crop>/fit.json, report.md, fit_rows.csv
   │  pipeline/fit/bayes.py     the same model, Bayesian (comparison: bayes.json, bayes.md)
   │  pipeline/publish.py       fit.json + the posterior summaries → params/<crop>.json, a new version
   ▼
params/<crop>.json             served by the API (src/cpn_roi); build/<crop>/publish.md, its checks
```

`build/` and `data/` are gitignored. The fits cap BLAS at one thread (`fit/__init__.py`; their matrices are a few hundred square, where threads cost more than they gain): corn runs in about 12 minutes with its form comparison, moderators, sensitivity fits and θ gradients (every fit now estimates the heterogeneity's severity slope, D21), soybean and alfalfa in about a minute. Commands are in CLAUDE.md. Decisions are PLAN.md D12–D16. Findings and their status are in `docs/legacy-audit.md` (L#), and data problems in `trial-data/problems.md` (DI#).

## Ingest (`ingest.py`)

The rules are in the module docstring. In brief:
- A **unit** is the set of plots compared with one untreated check: same experiment, hybrid or variety, alfalfa cutting interval, class and cut. Two untreated treatments in one unit are pooled.
- A **program** is the treatment's applications with their rates, stages and non-broadcast methods, so nothing is pooled before the fits.
- **Means and error:** arithmetic means; the error variance (MSE) comes from `value ~ treatment + rep` per unit and measure.
- **Severity:**
  - Corn: total foliar, else the main disease.
  - Soybean: the white mold disease index (DIX).
  - Alfalfa: defoliation.
- **Alfalfa only:** insecticides are treated as absent. Insecticide-only plots are checks, and a fungicide + insecticide plot pools with the fungicide alone (D14).
- **Corn means-only trials:** none since the 2026-12-14 export: the 2021 uniform and 2021–22 Xyway trials (42), which entered from the coordinator's means (`data_level = means`, no df), now come from their plots (`trial-data/problems.md` DI1, DI39). Corn was refitted and republished on them on 2026-12-14 (`2026-12-14-ab96e51`, with D29's θ cap); fit results below that mention means-only trials describe the fits before. A trial's untreated checks are pooled (the 2021 uniform protocol has two, codes 1 and 7; the coordinator's analyses used code 1 only).

## Fits (`fit/`)

### The shared core

| Module | What it does |
| --- | --- |
| `meta.py` | The published yield model (D16): a meta-analytic mixed model by REML. Each row's benefit carries a known sampling covariance V₀ (from its unit's MSE and plot counts; rows compared with one check share its error), and the model estimates the heterogeneity on top: program deviations on chosen terms (G, as `lmm`), random intercepts per grouping (the design's: trial, site-year, year, site, program × year; `prepare.random_groups`, D22) and a residual heterogeneity σ_r². R = V₀ + σ_r² I is block-diagonal by trial unit, so each block is rotated once to the eigenvectors of its V₀ block, which makes R diagonal for every σ_r²; then one Cholesky factor of the penalised (random effects + fixed) system per evaluation, as lme4 does, with Λ applied by blocks (with a diagonal G, as one elementwise product) and the cross-products cached per σ_r². Multiple starts (bounded L-BFGS-B, stopping once two reach the same criterion, `START_AGREE`; then a Nelder–Mead polish). Components at 0 are reported (`components`, `boundary`). A program's coefficients are β + u_p with their joint prediction-error covariance (Henderson). `field_sd` = √(Σ grouping variances + residual heterogeneity): the plot noise is left out. Corn's fit takes about 14 s with the D22 groupings (2 s with the trial alone; 79 s with program × site too, left out for that). `method="ML"` gives −2 log likelihood for comparing fixed effects by AIC (`aic`, `n_params`); `marginal_cov` the rows' V for `response.loto`. |
| `response.py` | D16 step 2 (revisited 2026-12-12): the response's form, its calibration, its selection, moderators and disease-pressure classes. Forms as design builders, each marked inadmissible a priori when it is not smooth (`ADMISSIBILITY`): `linear_form`, `origin_form`, `saturating_form` (c · tanh(d / c)), `averted_form` (the disease averted on a log damage scale, k · [log(1 + S/k) − log(1 + θS/k)]), `level_form` (a severity level beside the disease difference: smooth `exp` 1 − exp(−S/k), `hyperbolic` S/(S + k), `log` k · log(1 + S/k); `min` min(S, k)/k is the inadmissible cap), and the inadmissible references `hinge_form`, `step_form` (one program shift for every class), `monotone_step`; `profile_smooth` profiles each constant by ML over a grid stated in advance among the values whose fit passes the realism check, `smooth_forms` builds corn's and soybean's candidates; `form_spec` / `form_from_spec` record and rebuild a form); `fit_curve`, `RealismSpec` and `realism_spec` sweep a fit as the API evaluates it (`Api.frame`) for `checks.realism`; `precision` (plot CV against disease pressure: by class, as a smooth trend, weight shares, the moderation's effect) and `leverage` (how much the high-severity trials drive the fit); `loto`, the exact leave-trial-out predictive log density (variance components fixed, flat prior on β); `calibration` (`CALIBRATION_RULE`: observed vs predicted mean benefit per pressure class, environments counted once, predictions as the API evaluates each row (`Api`: θ applied to the row's untreated severity), trial-clustered SE; the gate the publish step enforces) and `plausibility` (per class at the defaults: programs that pay, predicted vs observed benefit, in proportion and crop units); `compare` and `choose` (`RULE`); `moderators` (`MODERATOR_RULE`); `zero_terms`; `pressure_classes`, `class_predictions`, `class_economics`, `observed_ranges`; `weights_table`; `study`, which runs all of it for a crop. |
| `yield_model.py` | The crop's yield model from a design matrix the crop builds (`fit`: `meta` by default, or D14's `lmm` on unweighted rows, or `lmm_ivw`), the boundary check, one-row summaries for the sensitivity tables and fit.json's `alternatives`, the economics at named inputs, and the helpers for the legacy linear form (b0 + b1 · disease_diff: OLS, per-program OLS, per-trial slopes, program coefficient tables) that corn and soybean share. |
| `lmm.py` | Linear mixed model by REML. Fixed effects shared by all programs; each program's deviations on chosen terms (partial pooling: thin programs are pulled to the common fit); random intercepts for groupings (the trial; `meta.py` takes the design's, D22). Fitted the lme4 way (u = Λθ w, one dense Cholesky of the penalised system, σ² profiled), with multiple starts. A program's coefficients are β + u_p, with their prediction-error covariance σ² C M⁻¹ Cᵀ (Henderson), so intervals include the uncertainty in β, in u_p and their covariance. `field_sd` = √(σ² + trial variance). |
| `oracle/` | `make_data.py` (seeded synthetic data) and `lme4_fixture.R`: lme4 fits that `tests/test_fit_lmm.py` matches to about 1e-8 (unstructured, diagonal, weighted). `metafor_fixture.R`: metafor `rma.mv` fits (V₀ built in R from the formula; GEN structure for program random slopes, diagonal and unstructured; intercepts only; a component at the boundary) that `tests/test_fit_meta.py` matches (REML criterion 1e-5, never worse than the oracle; β 1e-5, its covariance and the variance components 1e-4 relative); the same test checks β, the criterion, the BLUPs and the coefficients' covariance against the dense textbook formulas. R is a test oracle only (metafor in a user library: `install.packages("metafor")`). |
| `theta.py` | Disease control θ (treated severity as a proportion of the check's). The ratio of sums Σtreated / Σcheck over rows with check > 0 (zeros and treated > check kept), with an SE clustered by trial, pooled across programs on the log scale (REML τ², empirical-Bayes shrinkage). `mean_of_ratios`, where each trial counts once, is the sensitivity check: the ratio of sums is dominated by high-disease trials. |
| `prepare.py` | `assign` (rows → published programs, or `Skip(reason)`, counted), `responses` (yield benefit = treated / check − 1; disease_diff = (check − treated) / 100), `benefit_sampling_var` (the delta-method sampling variance of the benefit, from the MSE and plot counts) and `benefit_sampling_cov` (V₀: that variance plus the shared check's covariance within a trial unit, `ingest.UNIT`; `scale`: the delta method at each row's own treated and check means (`row`, the textbook formula, the metafor oracle's) or at the unit's mean yield (`unit`, published since 2026-12-12, `SCALE`, `unit_mean_yield`: Var = s²(1/n_T + 1/n_C), Cov = s²/n_C, s² = MSE / mean², the same for every row of the unit, so a row's weight is not a function of its own estimate); `variance` = `own` (rows without an MSE or plot counts get the crop's df-weighted pooled CV and are flagged), `pooled` (every row the pooled CV, a sensitivity fit) or `moderated`, the published one: `moderation`, each unit's MSE / check² shrunk toward the crop's by its error df, empirical Bayes as limma's `squeezeVar`, toward a prior CV that follows a smooth trend in the unit's untreated severity (`Trend`, `ns_basis`: limma-trend, a natural spline in log(1 + S)) when its F test against one CV has p < 0.05, means-only units' df imputed as (n_check − 1) × rows), `describe` (per-program data and observed input ranges; publish at ≥ 5 trials and ≥ 2 years, thin under 10 trials). |
| `checks.py` | Behaviour checks per program: signs against the common fit or the expected sign; predicted losses over the observed input range; rank changes across each input. **Realism** (`realism`, `REALISM_RULE`, `kink_index`; `params_realism` on a parameter file through `cpn_roi.roi`): every program swept over every input's published range (defaults, each pressure class, each value of a discrete input): smooth, monotone in severity, 0 at 0 within its interval, bounded by the data, intervals that never collapse; the admissibility gate in the form comparison and a publishing gate. "Pays nowhere or everywhere" needs prices and costs: it runs on the published files. |
| `report.py` | `fit.json` (the contract with the publishing step; fields in the module docstring: the model's name and version, components and boundary, field SD and its basis, the typical sampling SD, per-program coefficients and full covariance, the alternative fits) and `report.md`. |
| `explore/` | Exploratory scripts, not on the pipeline's path (`corn_meta.py`: the meta-analytic model below). |

### Per crop

Each `<crop>.py` documents its rules in its docstring. Each report holds the data and exclusions, the programs, the model with its alternatives, the coefficients and θ, the checks, sensitivity fits and parity with the legacy parameters, step by step.

- **Corn:**
  - *Programs:* products × placement. At planting, in-furrow, 2x2 and 2x0 pool. Foliar V10–R3 pools, with timing kept as `timing_group`. Label rates only, with 3% tolerance for rounded rates. The 2025 generic, additive and tank-mix treatments are left out (branded products alone in those trials stay).
  - *Data and model:* 19 programs, 1656 rows, 215 trials (249 rows from the 42 means-only trials, entered with the coordinator's MSE and plot counts; a sensitivity fit leaves them out). Program covariance diagonal (the unstructured one is at the boundary).
- **Soybean:**
  - *Programs:* products × growth stage per application. V4/V5 = V5. "Sporecaster" timing is its own stage. Drop-nozzle and 360 Undercover sprays are left out. Label rates pooled.
  - *Data and model:* 15 programs, 157 rows, 25 trials. Diagonal G (the program slope variance is 0: the programs share the slope).
- **Alfalfa:**
  - *Programs:* the fungicide applied before each cut.
  - *Terms:* intercept, 40-day cutting, defoliation, plus a nuisance term for trials without a labelled interval (D15). The legacy RFQ term was dropped on 2026-12-13 (D24): fungicide changes RFQ by under 1%, so it was a coefficient times almost nothing. Rows without RFQ are still left out (`REQUIRE_RFQ`, Q16); the report has the fit with the term and the fit with those rows.
  - *Data and model:* random intercept and defoliation slope per program (diagonal; the slope variance is 0). 4 programs published, 258 rows, 13 trials. One suspect plot's unit is left out (DI32). The cuts of one trial are the same plots: their sampling errors are taken as independent across cuts (a trial × cut intercept is a sensitivity fit).

### What the first fits showed (2026-12-11)

- **Soybean.** The intercept is about 0: the legacy 7% came from leaving out the zero-disease trials. The within-trial slope (1.49) is steeper than the between-trial slope (0.52), and two Michigan trials above DIX 40 drive it (L28, D15).
- **Alfalfa.** Pooling removes the odd signs (L25). No program pays at the app's defaults (L26).
- **Corn, the hard case (L30).**
  - The intercept carries about 90–98% of every program's benefit at the presets.
  - Four cheap programs pay at any severity.
  - Every chance to break even is 41–56%.

  Two reasons:
  1. The model's field SD (0.088) is mostly plot noise. A meta-analytic model with each row's known sampling error, and the error shared by rows compared with one check, gives a true field-to-field SD of 0.047–0.049, with no residual heterogeneity at all.
  2. The response is a step, not a line. About 0.5% benefit under 1% untreated severity; a flat 3–4% from 1% to 50%; the over-50% class is unresolved. Smooth curves and an intercept pinned to 0 fit worse.

### The meta-analytic refit (2026-12-12, D16 step 1)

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

### Shape, weights, moderators and pressure classes (2026-12-12, D16 step 2)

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

### Calibration, weights and shape revisited (2026-12-12)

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

### Admissibility first: smooth, realistic forms (2026-12-12, later the same day)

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

### Precision and disease pressure (2026-12-12)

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

## Publishing (`publish.py`, D16 step 5)

`uv run --group bayes python -m pipeline.publish [crop ...]` (with the four prior-sensitivity refits about 8 minutes for corn, less for the others; `--no-sensitivity` skips them, for a trial run only) writes `params/<crop>.json` and `build/<crop>/publish.md`. Run it from a clean commit, or the file records the commit as `-dirty`. The module docstring has the rules; in brief:

- **What is published:** per program the posterior mean of β + u_p and its posterior covariance (the full matrix, b0–b1 included) plus what the other programs' θ uncertainty adds, θ's SE and the gradient of the coefficients with respect to the program's own θ (D21); the crop's field SD as a function of severity, log E[σ²(S)] = c₀ + c₁ z + c₂ z², z = log(1 + S), fitted to the posterior (`bayes.field_variance`, checked to 2%): x·C·x + σ(S)² is then the posterior predictive variance of a new field's benefit at S; each class's trial severities (the API averages over them) and each program's trials per class (for the thin flag). The sampler (`bayes.sample`, seed 20261212, 4 × 1000 draws, the main model only) runs here, never in the API.
- **Calibration is a gate.** fit.json's `model.calibration` must pass (`response.CALIBRATION_RULE`); `--allow-miscalibration` overrides it and records the check as flagged (alfalfa, 2026-12-12).
- **Gates and diagnostics (D28).** Four checks gate publishing: the sampler converged, the Bayesian problem's REML fit reproduces fit.json, calibration, and the curves' shape. They are there because the numbers would otherwise be wrong or computed wrongly. Every other comparison is recorded as an `info` check, in the parameter file and in publish.md, so it is clear how the chosen model performs without the comparison choosing for us. Before D28 the REML agreement, the field SD and zero at zero were gates too.
- **Realism of shape is a gate.** The parameter file is swept through the API's own evaluation (`checks.params_realism`, `REALISM_RULE`, with the fit's observed maxima from fit.json `model.realism_spec`), without a disease named and with each disease. Smooth, monotone in severity, intervals that never collapse: `--allow-unrealistic` overrides it and records the check as flagged. Zero at zero and bounded by the data are diagnostics (D28). Each program off zero at no disease is listed with its z (corn: Miravis Neo +1.9%, z 3.4), and any curve above its trials' largest benefit is listed too.
- **REML beside the posterior.** The Bayesian problem's REML fit must reproduce fit.json's coefficients, and R-hat must be ≤ 1.01, ESS ≥ 400, with no divergences: these are gates. Each posterior mean is reported against the REML coefficient in REML SEs. Those beyond 0.5 SE (`AGREE_SE`, a reporting line) are listed. That comparison was a gate until D28. Where the two part, REML usually holds a variance at its boundary, the case for the Bayesian model in the first place (D18). fit.json must be newer than the ingest.
- **The field SD beside REML's** (review C, R2; a diagnostic since D28). At each pressure class's representative severity the published field SD is reported against max(30% of REML's, 0.005) (`FIELD_SD_REL`, `FIELD_SD_ABS`, `field_sd_check`), and classes beyond that line are listed. The prior-sensitivity refits below are the direct test of whether the priors set it. publish.md has the table and the field variance's parts by grouping, REML beside the posterior.
- **Prior sensitivity is recorded, not gated** (review C, R2, R4; `SENSITIVITY`, `sensitivity_summary`). The model is refitted four more times, with the heterogeneity priors' scale (the groupings' total SD and the residual) halved and doubled, and the same for the program-SD priors. Each refit is built into a parameter file and run through the API's own calculation at the default class and costs (`served`). publish.md shows chance, expected net and rank per program under each; the parameter file records the largest changes as an `info` check.
- **The priors are in the file** (`provenance.fit.priors`, from `bayes.Priors.to_dict`), with the note that the groupings' prior was chosen after seeing results (D23).
- **A stale comparison report is named.** `bayes.json` carries fit.json's hash, the model version and the priors (`bayes.fit_stamp`); publish.md says whether `bayes.md` describes the model being published and warns when it does not.
- **Checks recorded** in `provenance.fit.checks`: those three, fit.json's behaviour checks (signs, losses, rank changes) and whether each program pays nowhere or everywhere over the severity range at the defaults (L26).
- **Programs:** those meeting D14's minimum (fit.json `data.publish`), thin under 10 trials. Ids are the legacy app's where the program matches (`LEGACY`), new ones after them otherwise (`NEW`). Default costs: the legacy default where the program matches; a sum of legacy defaults where the parts are priced (`NEW`: corn's Xyway LFR fb Lucento and fb Trivapro; soybean's Endura at R1, R2 and Sporecaster as Endura @ R3; fluazinam R1 fb R3 as twice fluazinam R3), recorded in `default_cost_source`; null otherwise (soybean's Domark and Heads Up programs): the user gives the cost, or the API leaves the program out and says why.
- **A crop-level caution** (`caution`, `ONE_SITE_SHARE`; D24): where one site holds 75% or more of the fit's trials (fit.json `sites`, written by the alfalfa fit only so far), `provenance.caution` says so in words for a grower; the API returns it with the crop and with every result.
- **Inputs:** the legacy app's, with the yield described as the yield without a fungicide (`YIELD_DESCRIPTION`, Q8f), soybean's default yield 55 bu/acre (`DEFAULTS`, Q8b), alfalfa without the RFQ input (D24), the severity input's default at the default pressure class (`DEFAULT_CLASS`, the maintainer's choice: moderate pressure for every crop, i.e. corn moderate, soybean moderate or high, alfalfa moderate; never a thin class), corn's severity step 0.1, soybean's DIX capped at 40 (D15, L28). The pressure classes' representative severities are rounded to the input's step.
- **Version** `<fit date>-<hash of the content>`: republishing the same numbers gives the same version (the publish date and git commit are recorded but not hashed). Publishing is reproducible: the same seed on the same rows gives the same file.

The legacy app's parameters moved to `pipeline/legacy/params/` (`import_legacy.py`): the parity tests run the core on them, and the fits and the publish step read their costs, labels and citations.

### Published 2026-12-13, after the maintainer's decisions on review C (D24; from commit `4ab7dc9`)

The current files: corn `2026-12-13-a5c24eb`, soybean `2026-12-12-fd79ded`, alfalfa `2026-12-13-3350647`.

- **Alfalfa** was refitted without the RFQ term (D24) and republished with `--allow-miscalibration`, as before (calibration p 0.020). The common intercept's SE is 0.023 (0.055 with the term, in the report's sensitivity fit); 255 rows, 13 trials. Field SD by class 0.038 / 0.053 / 0.082, 1.01 / 0.97 / 1.10 × REML's; posterior vs REML max |z| 0.46. At the defaults no program pays in any class: Headline at moderate −$15.73 [−23.42, −8.04] (before −$15.74 [−27.46, −4.01]); the best chance by class 0.00 / 0.04 / 0.31. One check is newly flagged (not a gate): the field variance's closed form is off the posterior by up to 4.6% in variance (limit 2%), 1.2% in SD or less at the classes. The file carries `provenance.caution` (11 of the 13 trials at one research station).
- **Corn and soybean** were republished from the same fit.json for their inputs alone (`publish.inputs`): the yield is described as the yield without a fungicide (Q8f), and soybean's default yield is 55 bu/acre (Q8b). Corn's numbers are unchanged. Soybean's model is unchanged; at the new default 0 / 1 / 6 of 8 programs are expected to pay by class (0 / 1 / 5 at 40 bu/acre), Endura @ R3 +$76.62 [+3.49, +149.76], chance 0.73.
- **Validation rerun:** corn fails C3 and C4 as before; soybean passes; alfalfa fails C3 and C5 (before: C2 and C3): its 95% intervals cover 0.975 (inside the 0.90–0.98 band now that the RFQ term no longer widens them), and the year test fails narrowly (p 0.049, 2014's 4 rows at z 3.4).

### Published 2026-12-13, under the prior on the groupings' total SD (D23, review C; from commit `f06db95`)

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

### Published 2026-12-12, after the reviews' fixes (D21; from an uncommitted tree: republish from a commit)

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

### The reviews' fixes (2026-12-12, D21)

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

The response per point of disease the program prevents varies by location about as much as its mean. The published model now gives the disease term a random slope by site (`corn.SLOPES`; `meta.fit_meta(slopes=…)`, `published.Spec.slopes`): a field's coefficient on the term departs from its program's by N(0, σ_s²), independent of the intercepts and not scaled by the heterogeneity's severity function. The evidence is in `docs/plans/20261214-statistics-ideas.md`: CR2 robust SEs (`fit/explore/robust.py`) put the slope's model SE 1.6× too small clustered by trial; of slopes by trial, site, year and both (`fit/explore/corn_slopes.py`) the site slope closed that gap and was the only one to pass the leave-one-year-out reliability.

- **REML:** σ_s 0.59; the mean slope 0.80 → 0.73 (SE 0.099 → 0.154); REML 36 better; leave-trial-out +18 ± 9; calibration p 0.69.
- **Bayesian:** σ_s ~ half-normal(0.1 / r), scaled with the heterogeneity priors in the sensitivity refits (`bayes.SLOPE_SD`); posterior median 0.60 (95% 0.40–0.88), the same under the old per-grouping priors.
- **Published** (`2026-12-14-25c71e7`, every gate passing): the disease term's `field_variance` = E[σ_s²] = 0.386. The API's field variance for a program is σ(S)² + 0.386 · x², x the program's disease term at the inputs (`cpn_roi.roi.field_sd_at`; each result carries its own `field_sd`). At the defaults:
  - none-or-trace: 0 of 19 programs pay, as before;
  - low: 2 of 19, as before;
  - moderate: 13 of 19 (was 14); Quilt Xcel first, +$12.14 [−0.79, +25.08], chance 0.63 (was +$13.18 [+1.68, +24.67], 0.65);
  - high: 19 of 19; Revytek first, +$34.80 [+10.30, +59.30], chance 0.70 (was Veltyma, +$37.28 [+20.12, +54.43], 0.74).
- **Validation** (leave one year out, on the published file): **fails C4 only**. C3 now passes: no reliability bin is missed (rows given 0.7–0.8 paid 0.58, was 0.52), Brier skill 0.013 (was 0.0002). C4 still fails in the none-or-trace and low classes (published chance 0.14 and 0.35 against 0.00 and 0.17 implied): the level near zero disease (D25's skew), which no slope reaches. C1, C2 (95% coverage 0.953) and C5 (p 0.36) pass.

## Next: the statistical strategy (D16)

1. ~~Meta-analytic model in the core, for all crops~~ (done, above).
2. ~~Response shape by disease-pressure class; moderators~~ (done, above: the linear form stays for corn and alfalfa, soybean goes through the origin; no moderator adopted; region × slope for corn open).
3. **A Bayesian hierarchical model** (seeded MCMC in the pipeline, never in the API). It can carry the measurement error in severity ratings, shape constraints and literature-informed priors, and gives full predictive distributions. Compare it with item 1. Publish summaries the API can evaluate in closed form (D9).
4. **Inputs.** The app's severity slider becomes a few disease-pressure classes a grower can pick from experience or the outlook. The API keeps a continuous severity input as well. Both come from the same fit: the classes and their representative severities are in fit.json (above) and the parameter files; the API takes `pressure_class` or the severity (publish step, above). The web app's redesign around them is next.

### The Bayesian comparison (2026-12-12, D16 step 3; rerun on the published models for step 5)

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

### The prior on the groupings' total SD (2026-12-13, D23; review C, R1)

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
