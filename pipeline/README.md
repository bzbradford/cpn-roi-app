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

`build/` and `data/` are gitignored. Commands are in CLAUDE.md. Decisions are PLAN.md D12–D16. Findings and their status are in `docs/legacy-audit.md` (L#), and data problems in `trial-data/problems.md` (DI#).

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
| `lmm.py` | Linear mixed model by REML. Fixed effects shared by all programs; each program's deviations on chosen terms (partial pooling: thin programs are pulled to the common fit); random intercepts for groupings (the trial). Fitted the lme4 way (u = Λθ w, one dense Cholesky of the penalised system, σ² profiled), with multiple starts. A program's coefficients are β + u_p, with their prediction-error covariance σ² C M⁻¹ Cᵀ (Henderson), so intervals include the uncertainty in β, in u_p and their covariance. `field_sd` = √(σ² + trial variance). |
| `oracle/` | `make_data.py` (seeded synthetic data) and `lme4_fixture.R`: lme4 fits that `tests/test_fit_lmm.py` matches to about 1e-8 (unstructured, diagonal, weighted). R is a test oracle only. |
| `theta.py` | Disease control θ (treated severity as a proportion of the check's). The ratio of sums Σtreated / Σcheck over rows with check > 0 (zeros and treated > check kept), with an SE clustered by trial, pooled across programs on the log scale (REML τ², empirical-Bayes shrinkage). `mean_of_ratios`, where each trial counts once, is the sensitivity check: the ratio of sums is dominated by high-disease trials. |
| `prepare.py` | `assign` (rows → published programs, or `Skip(reason)`, counted), `responses` (yield benefit = treated / check − 1; disease_diff = (check − treated) / 100), `benefit_sampling_var` (the delta-method sampling variance of the benefit, from the MSE and plot counts), `describe` (per-program data and observed input ranges; publish at ≥ 5 trials and ≥ 2 years, thin under 10 trials). |
| `checks.py` | Behaviour checks per program: signs against the common fit or the expected sign; predicted losses over the observed input range; rank changes across each input. "Pays nowhere or everywhere" needs prices and costs: it runs on the published files. |
| `report.py` | `fit.json` (the contract with the publishing step; fields in the module docstring) and `report.md`. |
| `explore/` | Exploratory scripts, not on the pipeline's path (`corn_meta.py`: the meta-analytic model below). |

### Per crop

Each `<crop>.py` documents its rules in its docstring. Each report holds the data and exclusions, the programs, the model with its alternatives, the coefficients and θ, the checks, sensitivity fits and parity with the legacy parameters, step by step.

- **Corn:**
  - *Programs:* products × placement. At planting, in-furrow, 2x2 and 2x0 pool. Foliar V10–R3 pools, with timing kept as `timing_group`. Label rates only, with 3% tolerance for rounded rates. The 2025 generic, additive and tank-mix treatments are left out (branded products alone in those trials stay).
  - *Data and model:* 19 programs, 1656 rows, 215 trials. Program covariance diagonal (the unstructured one is singular).
- **Soybean:**
  - *Programs:* products × growth stage per application. V4/V5 = V5. "Sporecaster" timing is its own stage. Drop-nozzle and 360 Undercover sprays are left out. Label rates pooled.
  - *Data and model:* 15 programs, 157 rows, 25 trials. Diagonal G.
- **Alfalfa:**
  - *Programs:* the fungicide applied before each cut.
  - *Terms:* intercept, 40-day cutting, defoliation, RFQ, plus a nuisance term for trials without a labelled interval (D15).
  - *Data and model:* random intercept and defoliation slope per program (diagonal). 4 programs, 258 rows, 13 trials. One suspect plot's unit is left out (DI32).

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

## Next: the statistical strategy (D16)

1. **Meta-analytic model in the core, for all crops.**
   - The response is a trial-level estimate with a known sampling variance, and rows sharing a check get a shared covariance.
   - Heterogeneity (trial, residual, program) is estimated on top of it.
   - The field-level variance for the chance to break even is the heterogeneity only, not the plot noise.
   - Needs a REML with a known covariance V₀ + estimated components. The dense version in `explore/corn_meta.py` takes minutes; use a sparse or block structure.
2. **Response shape by disease-pressure class.** Fit the benefit per severity class (with a no-decrease constraint across classes, or a monotone smooth), and fit within regimes where the data say the response differs. Test moderators that could explain the remaining heterogeneity: the disease (tar spot, southern rust, gray leaf spot, northern leaf blight), region, year, timing.
3. **A Bayesian hierarchical model** (seeded MCMC in the pipeline, never in the API). It can carry the measurement error in severity ratings, shape constraints and literature-informed priors, and gives full predictive distributions. Compare it with item 1. Publish summaries the API can evaluate in closed form (D9).
4. **Inputs.** The app's severity slider becomes a few disease-pressure classes a grower can pick from experience or the outlook. The API keeps a continuous severity input as well. Both come from the same fit.
