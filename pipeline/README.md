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
   │  (to build) publish        fit.json → params/<crop>.json, new version with provenance
   ▼
params/<crop>.json             served by the API (src/cpn_roi)
```

`build/` and `data/` are gitignored. The fits cap BLAS at one thread (`fit/__init__.py`; their matrices are a few hundred square, where threads cost more than they gain): corn runs in about 1.5 minutes with all its sensitivity fits, soybean and alfalfa in under 10 s. Commands are in CLAUDE.md. Decisions are PLAN.md D12–D16. Findings and their status are in `docs/legacy-audit.md` (L#), and data problems in `trial-data/problems.md` (DI#).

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
| `meta.py` | The published yield model (D16): a meta-analytic mixed model by REML. Each row's benefit carries a known sampling covariance V₀ (from its unit's MSE and plot counts; rows compared with one check share its error), and the model estimates the heterogeneity on top: program deviations on chosen terms (G, as `lmm`), random intercepts per grouping (the trial) and a residual heterogeneity σ_r². R = V₀ + σ_r² I is block-diagonal by trial unit, so each block is rotated once to the eigenvectors of its V₀ block, which makes R diagonal for every σ_r²; then one Cholesky factor of the penalised (random effects + fixed) system per evaluation, as lme4 does, with Λ applied by blocks and the cross-products cached per σ_r². Multiple starts (bounded L-BFGS-B, then a Nelder–Mead polish). Components at 0 are reported (`components`, `boundary`). A program's coefficients are β + u_p with their joint prediction-error covariance (Henderson). `field_sd` = √(trial + residual heterogeneity): the plot noise is left out. Corn's fit takes about 2 s. |
| `yield_model.py` | The crop's yield model from a design matrix the crop builds (`fit`: `meta` by default, or D14's `lmm` on unweighted rows, or `lmm_ivw`), the boundary check, one-row summaries for the sensitivity tables and fit.json's `alternatives`, the economics at named inputs, and the helpers for the legacy linear form (b0 + b1 · disease_diff: OLS, per-program OLS, per-trial slopes, program coefficient tables) that corn and soybean share. |
| `lmm.py` | Linear mixed model by REML. Fixed effects shared by all programs; each program's deviations on chosen terms (partial pooling: thin programs are pulled to the common fit); random intercepts for groupings (the trial). Fitted the lme4 way (u = Λθ w, one dense Cholesky of the penalised system, σ² profiled), with multiple starts. A program's coefficients are β + u_p, with their prediction-error covariance σ² C M⁻¹ Cᵀ (Henderson), so intervals include the uncertainty in β, in u_p and their covariance. `field_sd` = √(σ² + trial variance). |
| `oracle/` | `make_data.py` (seeded synthetic data) and `lme4_fixture.R`: lme4 fits that `tests/test_fit_lmm.py` matches to about 1e-8 (unstructured, diagonal, weighted). `metafor_fixture.R`: metafor `rma.mv` fits (V₀ built in R from the formula; GEN structure for program random slopes, diagonal and unstructured; intercepts only; a component at the boundary) that `tests/test_fit_meta.py` matches (REML criterion 1e-5, never worse than the oracle; β 1e-5, its covariance and the variance components 1e-4 relative); the same test checks β, the criterion, the BLUPs and the coefficients' covariance against the dense textbook formulas. R is a test oracle only (metafor in a user library: `install.packages("metafor")`). |
| `theta.py` | Disease control θ (treated severity as a proportion of the check's). The ratio of sums Σtreated / Σcheck over rows with check > 0 (zeros and treated > check kept), with an SE clustered by trial, pooled across programs on the log scale (REML τ², empirical-Bayes shrinkage). `mean_of_ratios`, where each trial counts once, is the sensitivity check: the ratio of sums is dominated by high-disease trials. |
| `prepare.py` | `assign` (rows → published programs, or `Skip(reason)`, counted), `responses` (yield benefit = treated / check − 1; disease_diff = (check − treated) / 100), `benefit_sampling_var` (the delta-method sampling variance of the benefit, from the MSE and plot counts) and `benefit_sampling_cov` (V₀: that variance plus the shared check's covariance within a trial unit, `ingest.UNIT`; rows without an MSE or plot counts get the crop's df-weighted pooled CV and are flagged; `pooled=True` gives every row the pooled CV, a sensitivity fit), `describe` (per-program data and observed input ranges; publish at ≥ 5 trials and ≥ 2 years, thin under 10 trials). |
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

## Next: the statistical strategy (D16)

1. ~~Meta-analytic model in the core, for all crops~~ (done, above).
2. **Response shape by disease-pressure class.** Fit the benefit per severity class (with a no-decrease constraint across classes, or a monotone smooth), and fit within regimes where the data say the response differs. Test moderators that could explain the remaining heterogeneity: the disease (tar spot, southern rust, gray leaf spot, northern leaf blight), region, year, timing.
3. **A Bayesian hierarchical model** (seeded MCMC in the pipeline, never in the API). It can carry the measurement error in severity ratings, shape constraints and literature-informed priors, and gives full predictive distributions. Compare it with item 1. Publish summaries the API can evaluate in closed form (D9).
4. **Inputs.** The app's severity slider becomes a few disease-pressure classes a grower can pick from experience or the outlook. The API keeps a continuous severity input as well. Both come from the same fit.
