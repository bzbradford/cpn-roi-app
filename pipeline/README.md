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

`build/` and `data/` are gitignored. The fits cap BLAS at one thread (`fit/__init__.py`; their matrices are a few hundred square, where threads cost more than they gain): corn runs in about 3 minutes with its form comparison, moderators and sensitivity fits, soybean and alfalfa in 10–15 s. Commands are in CLAUDE.md. Decisions are PLAN.md D12–D16. Findings and their status are in `docs/legacy-audit.md` (L#), and data problems in `trial-data/problems.md` (DI#).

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
- **Corn means-only trials:** 2021 uniform plus 2021–22 Xyway (42 trials) enter from the coordinator's means (`data_level = means`, no df).

## Fits (`fit/`)

### The shared core

| Module | What it does |
| --- | --- |
| `meta.py` | The published yield model (D16): a meta-analytic mixed model by REML. Each row's benefit carries a known sampling covariance V₀ (from its unit's MSE and plot counts; rows compared with one check share its error), and the model estimates the heterogeneity on top: program deviations on chosen terms (G, as `lmm`), random intercepts per grouping (the trial) and a residual heterogeneity σ_r². R = V₀ + σ_r² I is block-diagonal by trial unit, so each block is rotated once to the eigenvectors of its V₀ block, which makes R diagonal for every σ_r²; then one Cholesky factor of the penalised (random effects + fixed) system per evaluation, as lme4 does, with Λ applied by blocks and the cross-products cached per σ_r². Multiple starts (bounded L-BFGS-B, then a Nelder–Mead polish). Components at 0 are reported (`components`, `boundary`). A program's coefficients are β + u_p with their joint prediction-error covariance (Henderson). `field_sd` = √(trial + residual heterogeneity): the plot noise is left out. Corn's fit takes about 2 s. `method="ML"` gives −2 log likelihood for comparing fixed effects by AIC (`aic`, `n_params`); `marginal_cov` the rows' V for `response.loto`. |
| `response.py` | D16 step 2: the response's form, its selection, moderators and disease-pressure classes. Forms as design builders (`linear_form`, `origin_form`, `hinge_form`, `step_form` with one program shift for every class, `monotone_step` merging adjacent classes until the levels never fall); `loto`, the exact leave-trial-out predictive log density (variance components fixed, flat prior on β: trial k given the rest is N with covariance P_kk⁻¹ and residual P_kk⁻¹(Py)_k); `compare` and `choose` (`RULE`); `moderators` (`MODERATOR_RULE`); `zero_terms` (a form through the origin in the linear form's terms); `pressure_classes`, `class_predictions`, `class_economics`, `observed_ranges`; `study`, which runs all of it for a crop. |
| `yield_model.py` | The crop's yield model from a design matrix the crop builds (`fit`: `meta` by default, or D14's `lmm` on unweighted rows, or `lmm_ivw`), the boundary check, one-row summaries for the sensitivity tables and fit.json's `alternatives`, the economics at named inputs, and the helpers for the legacy linear form (b0 + b1 · disease_diff: OLS, per-program OLS, per-trial slopes, program coefficient tables) that corn and soybean share. |
| `lmm.py` | Linear mixed model by REML. Fixed effects shared by all programs; each program's deviations on chosen terms (partial pooling: thin programs are pulled to the common fit); random intercepts for groupings (the trial). Fitted the lme4 way (u = Λθ w, one dense Cholesky of the penalised system, σ² profiled), with multiple starts. A program's coefficients are β + u_p, with their prediction-error covariance σ² C M⁻¹ Cᵀ (Henderson), so intervals include the uncertainty in β, in u_p and their covariance. `field_sd` = √(σ² + trial variance). |
| `oracle/` | `make_data.py` (seeded synthetic data) and `lme4_fixture.R`: lme4 fits that `tests/test_fit_lmm.py` matches to about 1e-8 (unstructured, diagonal, weighted). `metafor_fixture.R`: metafor `rma.mv` fits (V₀ built in R from the formula; GEN structure for program random slopes, diagonal and unstructured; intercepts only; a component at the boundary) that `tests/test_fit_meta.py` matches (REML criterion 1e-5, never worse than the oracle; β 1e-5, its covariance and the variance components 1e-4 relative); the same test checks β, the criterion, the BLUPs and the coefficients' covariance against the dense textbook formulas. R is a test oracle only (metafor in a user library: `install.packages("metafor")`). |
| `theta.py` | Disease control θ (treated severity as a proportion of the check's). The ratio of sums Σtreated / Σcheck over rows with check > 0 (zeros and treated > check kept), with an SE clustered by trial, pooled across programs on the log scale (REML τ², empirical-Bayes shrinkage). `mean_of_ratios`, where each trial counts once, is the sensitivity check: the ratio of sums is dominated by high-disease trials. |
| `prepare.py` | `assign` (rows → published programs, or `Skip(reason)`, counted), `responses` (yield benefit = treated / check − 1; disease_diff = (check − treated) / 100), `benefit_sampling_var` (the delta-method sampling variance of the benefit, from the MSE and plot counts) and `benefit_sampling_cov` (V₀: that variance plus the shared check's covariance within a trial unit, `ingest.UNIT`; `variance` = `own` (rows without an MSE or plot counts get the crop's df-weighted pooled CV and are flagged), `pooled` (every row the pooled CV, a sensitivity fit) or `moderated`, the published one: `moderation`, each unit's MSE / check² shrunk toward the crop's by its error df, empirical Bayes as limma's `squeezeVar`, means-only units' df imputed as (n_check − 1) × rows), `describe` (per-program data and observed input ranges; publish at ≥ 5 trials and ≥ 2 years, thin under 10 trials). |
| `checks.py` | Behaviour checks per program: signs against the common fit or the expected sign; predicted losses over the observed input range; rank changes across each input. "Pays nowhere or everywhere" needs prices and costs: it runs on the published files. |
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
  - *Terms:* intercept, 40-day cutting, defoliation, RFQ, plus a nuisance term for trials without a labelled interval (D15).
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

**Criteria, fixed before the comparison.** Forms: the leave-trial-out log predictive density (`response.loto`, exact given the variance components) first; forms within 2 paired SE of the best are tied, tied forms more than 4 ML AIC units above the lowest drop out, and of the rest the fewest fixed parameters wins (the AIC step was added after corn's origin form came within 2 SE while 14 AIC units worse). Moderators: adopted only if a grower could supply it, the leave-trial-out score improves by ≥ 2 SE and ML AIC by ≥ 4; never year.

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

## Publishing (`publish.py`, D16 step 5)

`uv run --group bayes python -m pipeline.publish [crop ...]` (about a minute per crop, most of it loading the rows) writes `params/<crop>.json` and `build/<crop>/publish.md`. The module docstring has the rules; in brief:

- **What is published:** per program the posterior mean of β + u_p and its posterior covariance (the full matrix, b0–b1 included), and the crop's field SD as the posterior root mean square of √(σ_trial² + σ_resid²): x·C·x + field_sd² is then the posterior predictive variance of a new field's benefit, and the API's normal tail carries the uncertainty in the heterogeneity (REML puts soybean's and alfalfa's program-slope SDs at 0). The sampler (`bayes.sample`, seed 20261212, 4 × 1000 draws, the main model only) runs here, never in the API.
- **REML is the check.** The Bayesian problem's REML fit must reproduce fit.json's coefficients; every posterior mean must be within 0.5 REML SE of the REML coefficient (`AGREE_SE`); R-hat ≤ 1.01, ESS ≥ 400, no divergences. Publishing fails otherwise; `--allow-disagreement` overrides the agreement check only, and the parameter file records it as `flagged`. fit.json must be newer than the ingest.
- **Checks recorded** in `provenance.fit.checks`: those three, fit.json's behaviour checks (signs, losses, rank changes) and whether each program pays nowhere or everywhere over the severity range at the defaults (L26).
- **Programs:** those meeting D14's minimum (fit.json `data.publish`), thin under 10 trials. Ids are the legacy app's where the program matches (`LEGACY`), new ones after them otherwise (`NEW`). Default costs: the legacy default where the program matches; a sum of legacy defaults where the parts are priced (`NEW`: corn's Xyway LFR fb Lucento and fb Trivapro; soybean's Endura at R1, R2 and Sporecaster as Endura @ R3; fluazinam R1 fb R3 as twice fluazinam R3), recorded in `default_cost_source`; null otherwise (soybean's Domark and Heads Up programs): the user gives the cost, or the API leaves the program out and says why.
- **Inputs:** the legacy app's, with the severity input's default at the default pressure class (the class holding the legacy default: corn low, soybean low, alfalfa moderate), corn's severity step 0.1, soybean's DIX capped at 40 (D15, L28). The pressure classes' representative severities are rounded to the input's step.
- **Version** `<fit date>-<hash of the content>`: republishing the same numbers gives the same version (the publish date and git commit are recorded but not hashed). Publishing is reproducible: the same seed on the same rows gives the same file.

The legacy app's parameters moved to `pipeline/legacy/params/` (`import_legacy.py`): the parity tests run the core on them, and the fits and the publish step read their costs, labels and citations.

### Published 2026-12-12

| | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Version | 2026-12-12-e12c130 | 2026-12-12-2f64f50 | 2026-12-12-84ec1b8 |
| Programs (thin) | 19 (1) | 15 (9) | 4 (3) |
| Null default cost | none | 3 | none |
| Field SD | 0.0340 | 0.0589 | 0.0505 |
| Posterior vs REML, max abs. z | 0.30 | **0.57** (Cobra @ R1 slope: published by override) | 0.23 |

Soybean's one excess is the posterior's larger program-slope SD (median 0.10 vs REML 0.07): less shrinkage, so Cobra @ R1's slope sits further from the common slope (0.82 vs REML 0.87, SE 0.10). The next largest is 0.45.

## Next: the statistical strategy (D16)

1. ~~Meta-analytic model in the core, for all crops~~ (done, above).
2. ~~Response shape by disease-pressure class; moderators~~ (done, above: the linear form stays for corn and alfalfa, soybean goes through the origin; no moderator adopted; region × slope for corn open).
3. **A Bayesian hierarchical model** (seeded MCMC in the pipeline, never in the API). It can carry the measurement error in severity ratings, shape constraints and literature-informed priors, and gives full predictive distributions. Compare it with item 1. Publish summaries the API can evaluate in closed form (D9).
4. **Inputs.** The app's severity slider becomes a few disease-pressure classes a grower can pick from experience or the outlook. The API keeps a continuous severity input as well. Both come from the same fit: the classes and their representative severities are in fit.json (above) and the parameter files; the API takes `pressure_class` or the severity (publish step, above). The web app's redesign around them is next.

### The Bayesian comparison (2026-12-12, D16 step 3; rerun on the published models for step 5)

`fit/bayes.py` refits each crop's meta-analytic model (same rows, design, diagonal G, trial groups and V₀, likelihood in `meta`'s eigen-rotated form) by NUTS in NumPyro: seeded, 4 chains × 1000 draws, weakly informative priors on the benefit scale (stated in the module docstring), a prior-sensitivity pair (SD priors' scales × 0.5 and × 2) and a Student-t trial-effect variant. It writes `build/<crop>/bayes.json` and `bayes.md`: REML vs posterior for β, the heterogeneity SDs and the programs' coefficients, and at the presets the API's closed form (delta-method interval, normal-tail chance to break even) against the posterior predictive. Pipeline only, never published (D9). NumPyro is in the `bayes` dependency group, not installed by `uv sync`: `uv run --group bayes python -m pipeline.fit.bayes <crop|all>` (about 4 minutes for all three, most of it the t variant's exact predictive quantiles; the sampling itself takes seconds). `tests/test_fit_bayes.py` skips its sampler test without the group.

**Rerun for the publish step (D16 step 5).** `bayes.load` now builds each crop's problem from fit.json, so it is exactly the published model: the moderated weights (`yield_model.SAMPLING`; step 3 had each unit's own MSE), and soybean through the origin (the slope alone, program deviations on it; step 3 fitted the linear form). Its REML fit reproduces fit.json's coefficients exactly. The economics points are the pressure classes' representative severities (alfalfa: at the default RFQ and 30-day cutting, plus the most favourable observed inputs), costs the legacy defaults (`pipeline/legacy/params/`). Results (`build/<crop>/bayes.md`; R-hat ≤ 1.006, ESS ≥ 757, no divergences):

| | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Field SD: REML; posterior median; posterior RMS (published) | 0.0337; 0.0337; 0.0340 | 0.0562; 0.0549; 0.0589 | 0.0448; 0.0457; 0.0505 |
| Program slope SD: REML; posterior median | 0.022; 0.025 | 0.070; 0.100 | 0 (boundary); 0.0007 |
| Chance to break even vs the exact posterior predictive, max (mean) abs. difference: REML closed form | 0.013 (0.001) | 0.030 (0.010) | 0.028 (0.011) |
| … the published closed form (posterior mean and covariance, RMS field SD) | 0.0025 (0.0017) | 0.034 (0.013) | 0.010 (0.005) |
| Chances under 5%, closed form / exact (median): REML; published | — | 0.31; 0.43 | 0.11; 0.39 |

The published closed form has the posterior predictive's mean and variance exactly (law of total variance); what it misses is shape. Where the field SD is uncertain (soybean: 25 trials, posterior 95% interval 0.017–0.097) the predictive is a scale mixture of normals with heavier tails than the matched normal, so its chance to break even is off by up to 0.034 near the middle and small chances are still understated about 2.5-fold. Corn's predictive is normal to 0.0025. A Student-t closed form matched to the mixture would close most of the gap (a revisit, D9).

Findings of step 3 (own-MSE weights, soybean's linear form): R-hat ≤ 1.01, ESS ≥ 470, no divergences anywhere. Corn: posterior and REML agree to the third decimal (chance to break even within 0.003); the closed form is adequate. Soybean and alfalfa: the boundary components (soybean program slope SD and residual, alfalfa program slope SD) are 0 in REML but clearly positive in the posterior, and the field SD's uncertainty (13 and 25 trials) widens the predictive: chance to break even up by at most 0.05, and small chances (under 1%) several-fold larger. A Student-t on the trial effects gives ν ≈ 8 (corn, soybean): heavier tails than normal, moving the chance to break even by about 0.02 in corn.
