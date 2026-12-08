# Legacy audit

Findings from checking the legacy ROI calculator (`tmp/cpn-roi-tools/app`, "the app") against the original analysis code (the analyst's repos in `tmp/cpn-roi-tools/`), the docs and the cost surveys. IDs are permanent. Status: **open** (needs a decision or information), **planned** (fix agreed, not built), **fixed** (with where), **kept** (checked, deliberately unchanged).

First pass 2026-12-08, from reading the code. The legacy functions' outputs are recorded as fixtures (`pipeline/legacy/extract_legacy.R` → `tests/fixtures/legacy/`) and `tests/test_legacy_parity.py` compares the new core with them. Numbers marked "verify" still need checking against data.

## Calculation

### L1. "95% confidence interval" is actually ±1 SE on both coefficients at once (fixed, pending covariance)

`app/src/module_crop.R` `calc_benefit` (corn, soybean) computes the low/high yield benefit with `b0 - b0_se, b1 - b1_se` and `b0 + b0_se, b1 + b1_se`. The README and the plot call these 95% confidence intervals. Moving both coefficients a full SE together is neither a 95% interval nor the ~68% interval of one coefficient, and it ignores their covariance. The original soybean API (`soybean-api/auxiliar.R`) did it properly: delta-method SE, then ±1.96 SE. The original corn v2 app used `b_0_lower/upper` columns from `fung_models_df.rds` (definition to check). Alfalfa (`module_alfalfa.R`) already uses delta method + 1.96 SE with a covariance matrix.

Fixed: `cpn_roi.roi.economics` gives a delta-method interval at a stated level (95% by default) for all crops; the parity test confirms the legacy construction. Corn and soybean still need the b0–b1 covariance from the original analysis; until then `b0_b1_cov` is null (taken as 0) and the parameter files say so.

### L2. Breakeven probability comes from 10,000 unseeded random draws (fixed)

Corn and soybean (`rnorm`) and alfalfa (`rmvnorm` + `rnorm`) draw fresh samples on every recalculation, so the shown probability jitters by about ±0.5 points for the same inputs. All three are linear in normally distributed quantities, so the probability has an exact normal-tail form (the original soybean API already used it). Fixed: exact normal tail in `cpn_roi.roi.economics`; it agrees with the legacy simulation (rerun at 400,000 draws) within Monte Carlo error for every fixture row.

### L3. "Breakeven probability" means different things per crop (decided; corn and soybean data pending)

Corn and soybean: uncertainty in the mean response only (parameter SEs). Alfalfa: parameter covariance plus residual variance (`residuals_sd`), i.e. a field-level predictive probability, which is wider. The original corn app used a third method: stored Monte Carlo draws (`master_mc_list.rds`, 90 MB) at fixed severities only. The docs say "proportion of simulations with net benefit ≥ 0". Decided (2026-12-08, as the current interpretation): the chance the program pays for itself in a field like the user's, i.e. coefficient uncertainty plus field-level residual variance. Alfalfa has the residual SD; corn and soybean don't yet (ask the original analyst), so their probability still covers coefficient uncertainty only, and every result carries `probability_basis` (`field` or `mean_response`) so the UI and API can say which.

### L4. The corn and soybean probability ignores the yield-benefit floor inconsistently (open)

The app truncates draws at 0 (`pmax(0, rnorm(...))`) before comparing with the cost threshold: harmless when cost > 0, but it encodes "a fungicide never reduces yield", while the mean and interval use the untruncated values (and can be negative, see L9). Decide whether negative responses are possible and treat both the same way.

## Parameters

### L5. Soybean: every program shares one intercept and slope (open)

All 8 rows of `soybean-programs.csv` have `b0 = 0.0733, b1 = 0.55, b0_se = 0.029, b1_se = 0.204` (as in the original API's `MODEL_PARAMS`); programs differ only by `theta`. The intercept gives every program a 7.3% yield gain at zero disease (2.9 bu/ac at 40 bu/ac), Cobra at V4/V5 included. Verify with the original analyst and the white mold paper that this is the intended model and that the intercept belongs in the benefit at low disease.

### L6. Soybean `theta`: named "proportional disease reduction", used as the proportion remaining (open)

The original API calls it `proportional_disease_reduction`, but the formula uses `(1 - theta)` as the reduction, and the values only make sense that way (Endura R1 fb R3 = 0.35, the strongest program). `tau` is a copy of `theta` in every soybean row and unused. Name it for what it is once confirmed.

### L7. Soybean severity scale disagrees with the docs (open)

The app offers Low 15% / High 30% (and a custom slider 0–50, default 5). `docs/about-soybean.md` describes disease index bands: low 0–20, moderate 21–40, high 41–60. The original API accepted 0–100. Need the variable (disease index vs incidence vs severity), its range in the trial data, and the presets.

### L8. Soybean costs: Endura R1 fb R3 differs from the original API (verify)

The original API (product + application) gives 112.00; the app's 82.64 + 2 × $10 gives 102.64. The other programs agree. Cobra changed from 8 fl oz to 6 fl oz at R1 (cost scaled to match). Check both against `documents/Soybean program costs.xlsx`.

### L9. Corn: negative disease slopes (open)

`b1 < 0` for Delaro, Quilt Xcel and Revytek: the modelled benefit falls as disease rises. Their SEs are large, so b1 is probably indistinguishable from 0. Ask the original analyst whether to show these as fitted, constrain them, or drop the disease term for those programs.

It matters for the ranking: at the default inputs with 5% severity, Revytek (b1 = −0.036) ranks first, on the largest intercept (b0 = 0.051): its benefit comes almost entirely from the part of the model that doesn't depend on disease. More generally, the intercepts carry most of every corn program's benefit at realistic severities, so how the intercept should be read (L5 for soybean) matters for corn too.

### L10. Corn: Xyway LFR has `n_appl = 0` (verify)

Plausibly deliberate (applied in-furrow at planting, no sprayer pass), and "Xyway LFR + Topguard EQ" has 1 (the foliar Topguard pass). Confirm, and record the reason in the parameter file.

### L11. Corn: provenance gaps (open)

`tau` is unused; program ids 6 and 9 are missing; the docs say trials 2019–2022 and flag that this may be out of date. Need: which trial years and model run produced these coefficients, and which cost survey the defaults come from (`documents/24-25 Fungicide cost summary U.S._*.xlsx`?).

### L12. Severity inputs reach beyond the data (open)

Corn and soybean custom sliders go to 50%. A linear model extrapolated past the observed severities can give confident nonsense. Need the observed range per crop; the API should flag (or refuse) values outside it.

## Alfalfa

### L13. Yield units: the original alfalfa app multiplied by a dry-matter factor (verify)

The original alfalfa app used `HY * tondm * benefit` (hay price × tons of dry matter); the app uses `hay_price * hay_yield`, labelled "Hay Yield (dry ton/acre)", "expected alfalfa dry yield on the next cutting", range 0.1–2, default 1. Still to confirm: whether the hay price ($/ton) is per dry ton or per as-fed ton; if as-fed, the benefit is understated by the hay's moisture fraction.

### L14. Units of defoliation and RFQ (verify)

The app passes defoliation in percent (0–50) and RFQ as the index (100–250) straight into the model. Confirm against the fitting data in `meta-analysis-alfalfa-main` that the coefficients were fitted on the same scales.

### L15. Cutting duration default (kept)

The original alfalfa app defaulted to 40 days; the UI edit notes ask for 30, and the legacy app already defaults to 30. Kept at 30. The model only distinguishes 30 vs 40 (a dummy, `duration_40`).

### L16. Input check that never fires (planned)

`module_alfalfa.R` validates with `any(is.null(inputs))` on a list, which is always FALSE. The API validates inputs with explicit ranges.

### L17. Covariance matrices not checked (fixed)

`data/alfalfa_cov_matrix.R` holds six hand-copied 4×4 matrices. Checked 2026-12-08: all six are identical to the original analysis's `cov_matrix_list`, symmetric and positive semi-definite. `pipeline/import_legacy.py` refuses copies that differ, and the parameter schema refuses asymmetric or non-PSD matrices.

## Costs

### L18. Default costs are rounded to $2.50 in the inputs (planned)

`global.R` `build_costs_ui` fills each program's cost input with `round_to(default_cost, 2.5)`, so the calculation uses the rounded value, not the U.S. median the tooltip promises: Tilt $3.23 → $2.50 (−23%), Cobra @ R1 $2.03 → $2.50 (+23%), Quadris $7.20 → $7.50. The API uses the unrounded defaults (the parity fixtures do too); the web app should show them to the cent.

## Model behaviour

### L19. Alfalfa: negative intercepts predict yield loss without disease (open)

Aproach (−0.034), Aproach fb Fontelis (−0.091) and Fontelis (−0.119) have negative intercepts, so at low defoliation the model predicts the fungicide *reduces* yield (Fontelis at 0% defoliation, 30-day cut: about −12% before the RFQ term). The duration and RFQ terms partly offset it, and the intercept and duration coefficients are strongly negatively correlated, so the intercept alone may not mean much. Ask the original analyst whether this reflects the data (a real yield penalty) or the parameterization, and how the app should present it. Related to L4 and L9.
