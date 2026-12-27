# Legacy audit

Findings from checking the legacy ROI calculator (`tmp/~reference/cpn-roi-tools/app`, "the app") against the original analysis code (the analyst's repos in `tmp/~reference/cpn-roi-tools/`), the docs and the cost surveys. IDs are permanent. The status in each heading is as first written; the index below gives the current one.

First pass 2026-12-08, from reading the code. Second pass the same day, after the corn and soybean trial data and analyses arrived: `docs/source-data.md` maps them and says where each legacy parameter comes from; updates below are marked *Second pass*. The legacy functions' outputs are recorded as fixtures (`pipeline/legacy/extract_legacy.R` → `tests/fixtures/legacy/`) and `tests/test_legacy_parity.py` compares the new core with them. Numbers marked "verify" still need checking against data.

Most findings predate the refit from the raw trial data (D12 onward). Decisions (D#) are in `docs/decisions.md`, the methods now adopted, and the legacy ones they superseded, in `docs/methods.md`, questions (Q#) in `docs/questions.md`, and questions for the trial teams (A#, C#) in `../cpn-trial-data/questions.md`.

## Index

Status (2026-12-14): **fixed** (corrected in the current code, parameters or app), **replaced** (what the finding concerns is gone, superseded by the refit or a decision), **decided** (a recorded call, to revisit when the people named answer), **kept** (checked and left as it is, or a historical record), **open** (needs a decision, tracked where shown), **waiting** (needs an answer from the trial teams, the original analyst or the project lead).

| Id | Finding | Status | Where |
| --- | --- | --- | --- |
| L1 | "95% interval" was ±1 SE on both coefficients | fixed | D9; full covariance published, D18 |
| L2 | Breakeven probability from unseeded random draws | fixed | D9: the exact normal tail |
| L3 | Breakeven probability means different things per crop | fixed | D8; field SD for every crop, D18, D21, D22 |
| L4 | Probability floors the benefit at 0, the mean does not | fixed | D9: one untruncated normal throughout |
| L5 | Soybean: every program shares one intercept and slope | replaced | refit, D14, D21: zero-disease trials in, program slopes |
| L6 | Soybean θ named as a reduction, used as the remainder | fixed | θ described as the proportion remaining; τ dropped, D14 |
| L7 | Soybean severity scale disagrees with the docs | waiting | DIX labelled; classes provisional, Q6 (project lead) |
| L8 | Soybean cost of Endura R1 fb R3 differs from the original API | replaced | D41: Endura priced from the 2024–25 cost summary, per oz, one price for every program (L35) |
| L9 | Corn: negative disease slopes | replaced | partial pooling, D14; the form, D21, D27 |
| L10 | Corn: Xyway LFR has no sprayer pass | fixed | the refit derives sprayer passes, D14 |
| L11 | Corn: provenance gaps | fixed | coefficients refitted, D12, D14; the default costs are the 2024–25 U.S. cost summary's medians (L34), now the catalog's (D41) |
| L12 | Severity inputs reach beyond the data | fixed | observed ranges and flags, D18; whether to flag yield is open |
| L13 | Alfalfa: yield and hay price on the same basis | open | yield labelled dry; the price basis, Q11 |
| L14 | Units of defoliation and RFQ | kept | verified against the fit; RFQ dropped, D24 |
| L15 | Cutting duration default | kept | 30 days |
| L16 | Alfalfa input check that never fires | fixed | the API validates explicit ranges |
| L17 | Alfalfa covariance matrices not checked | fixed | import and schema checks |
| L18 | Default costs rounded to $2.50 | fixed | unrounded defaults, shown to the cent |
| L19 | Alfalfa: negative intercepts predict loss without disease | replaced | pooled refit, D14, D16 |
| L20 | Corn: the fit pools data unevenly | replaced | programs and minimum data, D14; random effects, D22 |
| L21 | Soybean: the app's yield model mixes two fits | replaced | refit, D14 |
| L22 | Alfalfa: the fit's filters and sample | replaced | refit, D14, D16 |
| L23 | Original corn Monte Carlo used the wrong coefficients | kept | historical record; D9 |
| L24 | Standard errors ignore clustering | fixed | trial intercept, D14; the design's random effects, D22; site slope, D30 |
| L25 | Alfalfa: single programs' terms run against the rest | replaced | pooling, D14; RFQ term dropped, D24 |
| L26 | Alfalfa: no program pays at the defaults | kept | confirmed by every refit and said in the app; price default, Q11 |
| L27 | The per-trial step: pooled treatments, one check | fixed | `pipeline/ingest.py` |
| L28 | Soybean: within-trial slope steeper than between-trial | decided | D15: DIX capped at 40, until the original analyst answers |
| L29 | Alfalfa: "Aproach fb Fontelis" is a tank mix | replaced | confirmed by the protocols (trial-data DI49, A9, 2026-12-16); not published |
| L30 | Corn: plot noise read as field variation; a step shape | fixed | D16, D19, D21; per-program over-prediction noted in the finding |
| L31 | Alfalfa: the RFQ term has nothing to act on | replaced | D24; rows without RFQ, Q16 |
| L32 | Yield input described as disease-free | fixed | Q8f |
| L33 | Soybean default yield of 40 bu/acre | replaced | Q8b: 55 bu/acre |
| L34 | Default costs: Quilt Xcel's is its rate; white mold's rates and quotes | fixed | D41: the product catalog (`params/products.json`, 2026-12-20): Quilt Xcel $14.27, Endura in oz, white mold's prices the summary's (L35) |
| L35 | One product, different legacy prices per crop | replaced | D41: one price per product and unit for every crop, from the 2024–25 U.S. cost summary where it prices the product; each program at the rate most of its own trials applied (D48; until 2026-12-23 the pricing sheet's: white mold's Miravis Neo 13.7 fl oz, alfalfa's Quadris 6) |

## Calculation

### L1. "95% confidence interval" is actually ±1 SE on both coefficients at once (fixed)

`app/src/module_crop.R` `calc_benefit` (corn, soybean) computes the low/high yield benefit with `b0 - b0_se, b1 - b1_se` and `b0 + b0_se, b1 + b1_se`. The README and the plot call these 95% confidence intervals. Moving both coefficients a full SE together is neither a 95% interval nor the ~68% interval of one coefficient, and it ignores their covariance. The original soybean API (`soybean-api/auxiliar.R`) did it properly: delta-method SE, then ±1.96 SE. The original corn v2 app used `b_0_lower/upper` columns from `fung_models_df.rds` (definition to check). Alfalfa (`module_alfalfa.R`) already uses delta method + 1.96 SE with a covariance matrix.

Fixed: `cpn_roi.roi.economics` gives a delta-method interval at a stated level (95% by default) for all crops; the parity test confirms the legacy construction. Corn and soybean still need the b0–b1 covariance from the original analysis; until then `b0_b1_cov` is null (taken as 0) and the parameter files say so.

*Second pass:* recoverable by refitting from the analysis datasets, and not negligible: corn corr(b0, b1) is −0.43 to −0.64 per program; soybean cov = −0.004142 (corr −0.70) for the n = 80 OLS that gave b0 and the SEs.

*Published (2026-12-12, D18; `params/<crop>.json`, versions 2026-12-12-e12c130, -2f64f50, -84ec1b8):* every program's full coefficient covariance (the posterior covariance of β + u_p) is in the parameter files, and the interval uses it.

### L2. Breakeven probability comes from 10,000 unseeded random draws (fixed)

Corn and soybean (`rnorm`) and alfalfa (`rmvnorm` + `rnorm`) draw fresh samples on every recalculation, so the shown probability jitters by about ±0.5 points for the same inputs. All three are linear in normally distributed quantities, so the probability has an exact normal-tail form (the original soybean API already used it). Fixed: exact normal tail in `cpn_roi.roi.economics`; it agrees with the legacy simulation (rerun at 400,000 draws) within Monte Carlo error for every fixture row.

### L3. "Breakeven probability" means different things per crop (decided; corn and soybean data pending)

Corn and soybean: uncertainty in the mean response only (parameter SEs). Alfalfa: parameter covariance plus residual variance (`residuals_sd`), i.e. a field-level predictive probability, which is wider. The original corn app used a third method: stored Monte Carlo draws (`master_mc_list.rds`, 90 MB) at fixed severities only. The docs say "proportion of simulations with net benefit ≥ 0". Decided (2026-12-08, as the current interpretation): the chance the program pays for itself in a field like the user's, i.e. coefficient uncertainty plus field-level residual variance. Alfalfa has the residual SD; corn and soybean don't yet (ask the original analyst), so their probability still covers coefficient uncertainty only, and every result carries `probability_basis` (`field` or `mean_response`) so the UI and API can say which.

*Second pass:* corn residual SDs from a refit are 0.047–0.111 (proportional yield benefit, per program). The soybean pooled fit's residual SD is 0.184, but its rows are program means per environment, heteroscedastic and clustered by environment, so it is not a field-level SD as it stands (L24).

*Meta-analytic refit (2026-12-12, D16):* the field SD is now the heterogeneity only (trial and residual), with each row's sampling error modelled as known: corn 0.034, soybean 0.056, alfalfa 0.048 (D14 fits, which counted plot noise as field variation: 0.088, 0.139, 0.090). The program-level variance enters through each program's coefficient covariance, not the field SD.

*Published (2026-12-12, D18; `params/<crop>.json`, versions 2026-12-12-e12c130, -2f64f50, -84ec1b8):* the field SD is the posterior root-mean-square of the field-level SD (corn 0.034, soybean 0.059, alfalfa 0.051), so it carries the uncertainty in the heterogeneity itself; `probability_basis` is `field` for every crop. Against the exact posterior predictive, the closed-form chance to break even is within 0.003 (corn), 0.034 (soybean) and 0.010 (alfalfa); for chances under 5% it is about half the exact value (soybean, alfalfa), because the predictive's tails are heavier than a normal's when the field SD is uncertain (a Student-t closed form would close most of the gap; D9). The UI shows extremes as "<1%".

*D21 (2026-12-12; params 2026-12-12-0a1ed29, -405c2fa, -fbf6689):* every heterogeneity component now grows with disease, as exp(b·(log(1+S) − z̄)) with b estimated (a location-scale meta-analysis; metafor `rma(scale=)` as the oracle). The field SD at no disease → the top class is corn 0.010 → 0.068, soybean 0.006 → 0.13, alfalfa 0.035 → 0.10, published in closed form (a quadratic in z for log E[σ²], within 2% of the posterior). θ's uncertainty now enters the intervals (delta method; `theta_se`, `theta_gradient`). A class's chance to break even is the mean over its trials' severities (a mixture). Leave-trial-out, the chance to break even matches the observed share of trials paying in every corn class except the middle (predicted 0.6–0.8, observed about 0.49), left for the out-of-sample validation.

### L4. The corn and soybean probability ignores the yield-benefit floor inconsistently (open)

The app truncates draws at 0 (`pmax(0, rnorm(...))`) before comparing with the cost threshold: harmless when cost > 0, but it encodes "a fungicide never reduces yield", while the mean and interval use the untruncated values (and can be negative, see L9). Decide whether negative responses are possible and treat both the same way.

*Status (2026-12-14):* fixed by D9: the mean, the interval and the chance to break even all come from one untruncated normal, so a negative response is allowed in all three.

## Parameters

### L5. Soybean: every program shares one intercept and slope (open)

All 8 rows of `soybean-programs.csv` have `b0 = 0.0733, b1 = 0.55, b0_se = 0.029, b1_se = 0.204` (as in the original API's `MODEL_PARAMS`); programs differ only by `theta`. The intercept gives every program a 7.3% yield gain at zero disease (2.9 bu/ac at 40 bu/ac), Cobra at V4/V5 included. Verify with the original analyst and the white mold paper that this is the intended model and that the intercept belongs in the benefit at low disease.

*Second pass:* one pooled model is intended (the paper judged program-specific fits too variable) and the paper reports the intercept as significant, without an agronomic explanation. But the app's numbers mix two fits (L21). Still open: whether the intercept belongs in the benefit at low disease.

*Refit (2026-12-11, D14; `pipeline/build/soybean/report.md`):* the legacy dataset has no disease index for the environments with almost no white mold, so the n = 80 fit never saw zero disease. With them in, the intercept is about 0 (mixed model: −0.023, 95% −0.071 to 0.026) and their mean yield benefit is −1%: the legacy 7% gain at zero disease was an extrapolation. Answered by the refit; the slope is L28.

*D16 step 2 (2026-12-12):* soybean is now fitted through the origin (b0 = 0): with moderated weights the linear form's intercept is −0.031 (−0.062 to 0.000), and the two forms tie on leave-trial-out cross-validation, so the simpler wins (`pipeline/fit/response.py`). Program variation moves to the slope.

*Published (2026-12-12, D18; `params/<crop>.json`, versions 2026-12-12-e12c130, -2f64f50, -84ec1b8):* the soybean form fixes the intercept at 0; the file says so (`form.fixed_at_zero`).

*D19–D21:* the intercept is back (the origin form's intervals were ±$1–6), and with the API's disease term (D21) program slopes vary (REML SD 0.29), so programs are separated by their own yield data, not θ alone. Programs are published only with at least 5 trials at DIX ≥ 20 (rule set after seeing review B's counts, recorded): 11 of 15, leaving out Cobra @ R1, Endura @ R1, Endura @ R2 and fluazinam @ R1 fb R3.

### L6. Soybean `theta`: named "proportional disease reduction", used as the proportion remaining (answered; rename planned)

The original API calls it `proportional_disease_reduction`, but the formula uses `(1 - theta)` as the reduction, and the values only make sense that way (Endura R1 fb R3 = 0.35, the strongest program). `tau` is a copy of `theta` in every soybean row and unused. Name it for what it is once confirmed.

*Second pass, verified in the economic notebooks and the paper:* θ is the mean of treated disease as a proportion of untreated (proportion remaining), as for corn. τ is a separately fitted spread (SD of treated disease as a proportion of untreated; 0.22–0.37), so the legacy `tau = theta` is a copy error. Neither the app nor the API uses τ.

*Status (2026-12-14):* done: the parameter schema describes θ as the measure with the program as a proportion of untreated, and τ left the parameter files (D14).

### L7. Soybean severity scale disagrees with the docs (open)

The app offers Low 15% / High 30% (and a custom slider 0–50, default 5). `docs/about-soybean.md` describes disease index bands: low 0–20, moderate 21–40, high 41–60. The original API accepted 0–100. Need the variable (disease index vs incidence vs severity), its range in the trial data, and the presets.

*Second pass:* the variable is the disease severity index (DIX, 0–100). Untreated DIX in the 80 regression rows: 1.4–82.4, median 29.5, IQR 22.6–37.2; by environment the median is 26.5 and only two exceed 40. The app's 15 / 30 presets sit inside the data; the paper's scenarios are 20 / 40 / 60. Presets remain the project lead's call. *2026-12-08:* the unit is now labelled `DIX` rather than `%`, and the description says it's an index; presets and range unchanged until the refit (D12, Q6).

*D16 step 2 (2026-12-12, provisional, Q6):* pressure classes from the fit: none or trace (DIX < 5; 12 trials; representative 0.6), low (5–20; 3 trials, thin; 12.2), moderate or high (≥ 20; 10 trials; 40.1, median 31.6, pulled up by the two Michigan trials). The representative value of a class is the mean untreated DIX of its trials.

### L8. Soybean costs: Endura R1 fb R3 differs from the original API (verify)

The original API (product + application) gives 112.00; the app's 82.64 + 2 × $10 gives 102.64. The other programs agree. Cobra changed from 8 fl oz to 6 fl oz at R1 (cost scaled to match). Check both against `documents/Soybean program costs.xlsx`.

*Replaced (2026-12-20, D41):* white mold's programs are priced from the product catalog. Endura is priced once, from the 2024–25 U.S. cost summary (U.S. median $33.425 at 8 oz, 4 quotes from $4.48 to $48.96), so Endura @ R3 is $33.43 and R1 fb R3 is 2 × $33.43 = $66.86 (were $41.32 and $82.64). *Amended (2026-12-20, the maintainer):* one of the summary's quotes, MW10's $4.48, is a price per oz (MW10's other cells are per-acre prices; $0.56/oz against the others' $3.91–$6.12); read as $35.84/acre at 8 oz (`pipeline/costs.py`, `QUOTE_FIX`, checked against the value as written), the median is $35.72: Endura @ R3 $35.72, R1 fb R3 $71.44. Cobra keeps the legacy price per fl oz (Cobra @ V4/V5, $2.70 at 8 fl oz); the summary has no Cobra.

### L9. Corn: negative disease slopes (open)

`b1 < 0` for Delaro, Quilt Xcel and Revytek: the modelled benefit falls as disease rises. Their SEs are large, so b1 is probably indistinguishable from 0. Ask the original analyst whether to show these as fitted, constrain them, or drop the disease term for those programs.

It matters for the ranking: at the default inputs with 5% severity, Revytek (b1 = −0.036) ranks first, on the largest intercept (b0 = 0.051): its benefit comes almost entirely from the part of the model that doesn't depend on disease. More generally, the intercepts carry most of every corn program's benefit at realistic severities, so how the intercept should be read (L5 for soybean) matters for corn too.

*Third pass (2026-12-08, from the app):* with the default yield and price, corn's yield benefit spans 1.56–9.23 bu/acre at 0% severity, 1.58–9.20 at 1% and 1.64–9.06 at 5% (the Low and High presets), and 5, 6 and 7 of 17 programs pay. The severity input barely moves corn's answer across the presets; at 0% the model still credits every program with its intercept. The UI says nothing about this yet. Soybean: 2.93 bu/acre for every program at DIX 0 (the shared intercept), 3.51–5.08 at 15.

*Fourth pass (2026-12-09, the what-if chart):* sweeping severity 0–50% at the defaults (180 bu/acre, $5/bu) makes the slopes visible as lines falling while every other program's rises. Revytek: yield benefit 9.23 → 7.51 bu/acre, net +$12.76 → +$4.12, rank 1 → 13. Quilt Xcel: 4.07 → 3.12 bu/acre, net −$0.17 → −$4.89, rank 7 → 15. Delaro: 5.18 → 3.72 bu/acre, net −$3.03 → −$10.30, rank 8 → 16. Meanwhile Adastrio rises from rank 10 to 1 and Quadris from 11 to 3: the ranking at high severity is driven by the slopes, at low severity by the intercepts. None of the three negative slopes is distinguishable from zero (95% intervals: Revytek −0.21 to +0.14, Delaro −0.24 to +0.16, Quilt Xcel −0.21 to +0.17), and Delaro and Quilt Xcel rest on 2019–2020 data only (L20). Agronomically, a fungicide's yield benefit should not shrink as the disease it controls gets worse; the fit has no evidence either way for these three, and draws the noise as a confident trend.

For the refit: fit the programs together with partial pooling (program-level random intercepts and slopes, plus trial-level effects for L24), so a program's slope is pulled toward the common slope unless its own data say otherwise; report each program's n, trials, years and severity range beside its fit; and check every program's behaviour across the input ranges (PLAN, Phase 4: per-program behaviour checks). Constraining b1 ≥ 0 or dropping the term per program are fallbacks if pooling isn't adopted; decide with the original analyst.

*Refit (2026-12-11, D14; `pipeline/build/corn/report.md`):* pooling removes the negative slopes (Delaro 0.149, Quilt Xcel 0.148, Revytek 0.153; each program's own data still say about 0, so the pooled slope comes from the other programs). Programs barely differ (program SD 0.005 on the intercept, 0.018 on the slope). The intercept (0.028) still carries 90–98% of every program's benefit at the 1% and 5% presets: L30.

### L10. Corn: Xyway LFR has `n_appl = 0` (verify)

Plausibly deliberate (applied in-furrow at planting, no sprayer pass), and "Xyway LFR + Topguard EQ" has 1 (the foliar Topguard pass). Confirm, and record the reason in the parameter file.

*Refit (2026-12-11, D14; `pipeline/build/corn/report.md`):* the fit derives `sprayer_passes` from the program (at-planting applications are not sprayer passes).

### L11. Corn: provenance gaps (partly answered)

`tau` is unused; program ids 6 and 9 are missing; the docs say trials 2019–2022 and flag that this may be out of date. Need: which trial years and model run produced these coefficients, and which cost survey the defaults come from (`documents/24-25 Fungicide cost summary U.S._*.xlsx`?).

*Second pass:* the coefficients are a 2019–2025 refit (about 1,560 rows, 212 trials), reproduced to 7 decimals for 9 of 17 programs and closely for the rest (`docs/source-data.md`). The script run and merged file are missing. The default costs match neither the manuscript's cost survey nor anything in the corn folder: still unknown.

*Status (2026-12-14):* the coefficients are now refitted from the trial data (D12, D14); the default costs' survey is still unconfirmed (`params/corn.json`, `provenance.cost_source`).

*Status (2026-12-20):* the costs' source is answered by L34 (the 2024–25 U.S. fungicide cost summary's medians); since D41 corn's default costs are priced from the product catalog, which takes those medians per unit (`params/products.json`).

### L12. Severity inputs reach beyond the data (flagged in the API)

Corn and soybean custom sliders go to 50%. A linear model extrapolated past the observed severities can give confident nonsense. Need the observed range per crop; the API should flag (or refuse) values outside it.

*Second pass:* corn untreated severity 0–89.45% (median 8.2, p90 42.7, p95 64.8; per program the maximum ranges from 58% to 89%), so 50% is inside the data overall, though thin. Soybean DIX: L7. Alfalfa (78 fitting rows): untreated defoliation 0.5–38.75% (30-day cuttings 0.5–15%, 40-day 6.25–38.75%), untreated RFQ 135–233, untreated yield 0.57–2.15 dry t/ac per cutting. Alfalfa defoliation above ~39% and RFQ outside 135–233 are extrapolation, and so is high defoliation on a 30-day cutting. The ranges should be computed by the pipeline per program and published in the parameter files.

*D16 step 2 (2026-12-12):* computed per program and input (min, 5th percentile, median, 95th percentile, max, trials) in `fit.json`'s `programs[].observed_ranges`; the publish step carries them into the parameter files.

*Published (2026-12-12, D18; `params/<crop>.json`, versions 2026-12-12-e12c130, -2f64f50, -84ec1b8):* published per program (`observed_ranges`), and every ROI result flags an input outside its program's trials (`flags[]`, kind `outside_observed_range`). Yield is flagged too: at soybean's default 40 bu/A two programs are flagged (their trials' minimum is 50.8). Open: whether to flag yield at all (the benefit is proportional) or change the default yield. The web app shows the flags as tags in the table and cards, marks in the ranking chart and a caution in the answer; the what-if view dashes a program's line outside its trials and shades values beyond every program's.

*Status (2026-12-14):* soybean's default yield is now 55 bu/acre (L33); with the current trials' ranges it flags four programs instead (fluazinam @ R3, Cobra @ V4/V5 fb Domark @ R3 and the two Heads Up programs, whose trials reach 54.1). Whether to flag yield at all is still open.

## Alfalfa

### L13. Yield units: the original alfalfa app multiplied by a dry-matter factor (answered; label planned)

The original alfalfa app used `HY * tondm * benefit` (hay price × tons of dry matter); the app uses `hay_price * hay_yield`, labelled "Hay Yield (dry ton/acre)", "expected alfalfa dry yield on the next cutting", range 0.1–2, default 1. Still to confirm: whether the hay price ($/ton) is per dry ton or per as-fed ton; if as-fed, the benefit is understated by the hay's moisture fraction.

*Second pass:* the fitting data are dry-matter tons/acre per cutting, and the response is a ratio (treated / untreated − 1), so the model is unit-free: the benefit is right as long as the yield and the price are on the same basis. The inputs should say so (dry tons and $/dry ton, or both as-fed) and that the yield is the treated cutting's, not the season's.

*Status (2026-12-14):* the yield input now says dry tons for the next cutting; whether the hay price is per dry or as-fed ton is part of Q11.

### L14. Units of defoliation and RFQ (kept)

The app passes defoliation in percent (0–50) and RFQ as the index (100–250) straight into the model. Confirm against the fitting data in `meta-analysis-alfalfa-main` that the coefficients were fitted on the same scales.

*Second pass, verified by reproducing the fit:* defoliation in percent (0–100) and RFQ in index points, as the app passes them. The model's terms are differences (untreated − treated defoliation; treated − untreated RFQ), computed from the user's untreated value and θ. Ranges: L12.

### L15. Cutting duration default (kept)

The original alfalfa app defaulted to 40 days; the UI edit notes ask for 30, and the legacy app already defaults to 30. Kept at 30. The model only distinguishes 30 vs 40 (a dummy, `duration_40`).

### L16. Input check that never fires (planned)

`module_alfalfa.R` validates with `any(is.null(inputs))` on a list, which is always FALSE. The API validates inputs with explicit ranges.

### L17. Covariance matrices not checked (fixed)

`data/alfalfa_cov_matrix.R` holds six hand-copied 4×4 matrices. Checked 2026-12-08: all six are identical to the original analysis's `cov_matrix_list`, symmetric and positive semi-definite. `pipeline/import_legacy.py` refuses copies that differ, and the parameter schema refuses asymmetric or non-PSD matrices.

## Costs

### L18. Default costs are rounded to $2.50 in the inputs (planned)

`global.R` `build_costs_ui` fills each program's cost input with `round_to(default_cost, 2.5)`, so the calculation uses the rounded value, not the U.S. median the tooltip promises: Tilt $3.23 → $2.50 (−23%), Cobra @ R1 $2.03 → $2.50 (+23%), Quadris $7.20 → $7.50. The API uses the unrounded defaults (the parity fixtures do too); the web app should show them to the cent.

*Status (2026-12-14):* fixed: the API and the web app use the unrounded defaults, shown to the cent (`web/src/lib/format.ts`).

*2026-12-20 (D41):* a program's cost is now priced from its products, one application to the cent, half-up (`cpn_roi.products.application_cost`: floor(price × rate × 100 + 0.5 + 1e-6) / 100). Python's `round` would give Proline's $26.385 median as $26.38 (its double is 26.38499…) where the legacy default and the summary's display say $26.39; the half-up rule with a millionth-of-a-cent nudge gives $26.39, and every client that evaluates the same expression gets the same cents.

### L34. Default costs: Quilt Xcel's is its rate; white mold's rates and quotes (fixed)

Found 2026-12-18 while building the product price list (`docs/plans/9-product-prices.md`), checking each legacy default against the 2024–25 U.S. fungicide cost summary (`../cpn-trial-data/data/costs/raw/2024-25_fungicide-costs_US_all.xlsx`).

- **Corn:** 15 of the 16 single-product legacy defaults are that summary's U.S. medians to the cent (with Delaro's rate-less column read as 8 fl oz), which answers L11's question of the costs' source for corn. The 16th, **Quilt Xcel, is $10.50: its rate (10.5 fl oz), not a price**; the summary's median is $14.27. Published in `params/corn.json` since the first import.
- **White mold:** the defaults are medians of one to three retailer quotes in the white mold cost workbook (April 2025). `params/soybean.json` writes Endura's rate as "8 fl oz" (Endura is a dry product, in oz), prices Miravis Neo at 16 fl oz where most of its trials applied 13.7, and has Delaro Complete at $27.03 against the summary's $23.44.

*To do (as found, done below):* with the updated prices the maintainer is collecting (the price list), set the defaults from them at the next publish of corn and white mold, with their source and year (then planned as the crop files' `default_cost_source`, removed by D41: the catalog's `default_price_source` and `default_price_detail` now say it); until then Quilt Xcel's $10.50 understated its cost by about $3.77/acre.

*Fixed (2026-12-20, D41):* default costs come from the product catalog (`params/products.json`, `pipeline/products.py`), one price per product and unit, the summary's U.S. median ÷ its rate where it prices the product. Quilt Xcel is $1.359/fl oz, $14.27 at 10.5 fl oz. Endura's rate is "8 oz" (its unit, oz). White mold's Delaro Complete and Miravis Neo take the summary's price per fl oz (L35). Miravis Neo stayed at 16 fl oz in white mold, the rate the legacy default priced, until the maintainer chose the pricing sheet's rates for now (2026-12-20): 13.7 fl oz (15 of its 23 trials applied it), $23.71; the rate basis is still theirs to settle.

### L35. One product, different legacy prices per crop (replaced)

Found 2026-12-20 building the product catalog (D41). The legacy defaults priced the same product from different sources by crop: corn from the 2024–25 U.S. fungicide cost summary (L34), white mold from one to three retailer quotes in the soybean program cost workbook (L8), alfalfa from the 2025 alfalfa cost survey's median $/gal (unconfirmed). Per unit they disagree: Delaro Complete $2.93/fl oz (summary) against $3.38 (white mold); Miravis Neo $1.73 against $1.745; fluazinam (Omega 500F) $3.67 against $3.69; Endura $4.18/oz against $5.17; Quadris $1.20 against alfalfa's $1.64; Aproach $1.705 against $2.265; Priaxor $3.82 against $4.45.

*Replaced (D41):* one price per product and unit for every crop: the summary's where it prices the product, else the legacy default per unit where a legacy program is that product alone (Delaro, whose summary column gives no rate; Cobra; Headline, whose summary column is Headline SC, not the EC the alfalfa trials used), else the median of the soybean program cost workbook's retailer quotes (Domark, $9.53 at 5 fl oz, 2 quotes; Heads Up, $6.00 per application, 1 quote: the maintainer, 2026-12-20), else none. The same day the maintainer set the rates to the pricing sheet's for now: white mold's Miravis Neo at 13.7 fl oz (was 16, $27.69 → $23.71) and alfalfa's Quadris at 6 (was 9, $10.80 → $7.20). The defaults that moved are listed in `docs/history/pipeline-log.md` (2026-12-20, two entries) and `pipeline/products.py` (`MOVES`).

## Model behaviour

### L19. Alfalfa: negative intercepts predict yield loss without disease (explained; presentation open)

Aproach (−0.034), Aproach fb Fontelis (−0.091) and Fontelis (−0.119) have negative intercepts, so at low defoliation the model predicts the fungicide *reduces* yield (Fontelis at 0% defoliation, 30-day cut: about −12% before the RFQ term). The duration and RFQ terms partly offset it, and the intercept and duration coefficients are strongly negatively correlated, so the intercept alone may not mean much. Ask the original analyst whether this reflects the data (a real yield penalty) or the parameterization, and how the app should present it. Related to L4 and L9.

*Second pass:* the intercept is the predicted change on a 30-day cutting (the reference level of duration) with no disease or RFQ difference, and for these three programs the 30-day level rests on **one** trial (9 rows each, 4 parameters, 5 residual degrees of freedom). At 40 days Aproach's baseline is +0.015. A small-sample artefact, not evidence of a yield penalty. How to present (or whether to publish) programs this thin is part of L22.

*Refit (2026-12-11, D14; `pipeline/build/alfalfa/report.md`):* intercepts pooled across programs: −0.043 (Aproach) to +0.006 (Priaxor) on a labelled 30-day cutting, every interval including 0. Small predicted losses remain at low defoliation on 30-day cuttings (worst −4%), none confident. What a 30-day cutting is: DI33.

### L25. Alfalfa: single programs whose terms run against the rest (open)

Found sweeping each input per program (2026-12-09), at the defaults otherwise:

- **Priaxor** has a negative `duration_40` (−0.026): its benefit *falls* on a 40-day cutting (0.066 → 0.039 t/acre) while every other program's rises; it drops from rank 1 to 4.
- **Aproach** and **Fontelis** have negative `rfq` coefficients (−0.0023, −0.0029): their benefit falls as the untreated RFQ rises, the other four rise. The effect is tiny over 100–250 (under 0.01 t/acre).

All of these sit on fits of 4 parameters to as few as 9 rows (L19, L22) and are probably noise. Treat with the same pooling as corn (L9) in the refit and check each program's behaviour across the input ranges.

*Refit (2026-12-11, D14; `pipeline/build/alfalfa/report.md`):* gone under pooling: the 40-day, defoliation and RFQ terms are shared (the data give the defoliation slope no between-program variance), no sign runs against expectation and no ranking changes by 2 or more places across any input.

### L26. Alfalfa: no program pays at the default yield and price (open)

At the defaults (1 dry ton/acre per cutting, $150/ton, $10 application), every program's expected net benefit is negative at every combination of RFQ, defoliation and cutting interval in the input ranges: the best is Priaxor at −$3.37 (50% defoliation, beyond the observed 38.75%, L12). Fontelis never pays anywhere in the input ranges, even at 2 t/acre and $300/ton with free application. Aproach, Fontelis and Aproach fb Fontelis predict a yield *loss* at the defaults (L19). Programs only pay at high yield × price (e.g. 2 t/acre at $300/ton: Priaxor up to +$80, Headline and Quadris up to about +$30).

This may be the honest answer (fungicide on a single alfalfa cutting rarely pays), but check it against the original alfalfa app and paper, and decide whether the defaults (1 t/acre per cutting, $150/ton) represent a typical field. If the refit agrees, the UI should say plainly that no program is expected to pay at these inputs rather than leave the grower to infer it.

*Refit (2026-12-11, D14; `pipeline/build/alfalfa/report.md`):* confirmed: at the defaults the expected net benefit is −$20 to −$28.50 per acre (chance to break even 2–8%), and still negative at the most favourable observed inputs; at 2 t/acre × $300/t all four programs pay (+$16 to +$49). Robust to every sensitivity fit. The UI should say so plainly.

*D16 step 2:* with the provisional pressure classes (defoliation < 5, 5–15, ≥ 15%; the last thin and from 40-day cuttings only), no program pays in any class at the defaults (1 t × $150); at 2 t × $300 Priaxor reaches about breakeven in the high class only.

*Published (2026-12-12, D18; `params/<crop>.json`, versions 2026-12-12-e12c130, -2f64f50, -84ec1b8):* at the defaults no program pays in any class (best: Headline, −$21.93 / −$21.04 / −$17.87 per acre at low / moderate / high; chance to break even at most 2%).

*Meta-analytic refit (2026-12-12, D16; `pipeline/build/alfalfa/report.md`):* with each row's sampling error known, the residual heterogeneity is 0.023 (from 0.081) and the field SD 0.048 (from 0.090). At the defaults the chance to break even is under 0.5%. At the best observed inputs with 2 t/acre × $300/t, Priaxor (+$28), Headline (+$10) and Quadris (+$1.8) pay and Aproach (−$6) does not; the D14 fit had all four paying. The suspect check plot (DI32) moves the intercept by only −0.004 now, because its inflated MSE takes its weight away.

*Status (2026-12-14):* the parameter file says so (its notes) and the app's answer says plainly when no program is expected to pay (`web/src/lib/summary.ts`).

### L28. Soybean: the within-trial slope is steeper than the between-trial slope (decided for now)

Refit (2026-12-11): with a trial random intercept the yield benefit's slope on the disease index difference is 1.41 (95% 1.18–1.64), against the legacy 0.55–0.62. Adding each trial's mean disease difference as a term separates the two: within trials 1.49 (1.26–1.71), between trials 0.52 (−0.06 to 1.10); the legacy slope is essentially the between-trial one. Two Michigan trials (2022, 2023; untreated DIX 78–82) drive the steep slope: without trials above DIX 40 it is 0.99 (SE 0.09); per-trial slopes run from −0.6 to 2.56 (median 0.95). At the DIX 15 preset the refit's benefits are much lower than the legacy (Endura R3 3.8% vs 11.7%); at 60 they are similar.

*Meta-analytic refit (2026-12-12, D16):* slope 0.94, shared by every program (program slope variance 0), intercept −0.030 (−0.060 to 0.001); residual heterogeneity 0 and field SD 0.056 (D14: 0.139). The within/between split is 1.02 vs 0.36. With every MSE replaced by the crop's pooled CV the slope is 1.23: the weights matter here (moderated MSEs are being tested). Cobra R1, Endura at Sporecaster and fluazinam R1 fb Miravis Neo R3 have intercept intervals below 0.

*D16 step 2:* with moderated weights the slope through the origin is 0.925 on all trials and 0.776 on trials up to DIX 40: the D15 cap stays. Why the pooled CV raised the slope: a trial's CV rises with white mold (r = 0.63), and the two Michigan trials above DIX 40 carry 3% of the weight with their own MSEs and 15% with the pooled CV; their own MSEs describe them, so the pooled fit cross-validates much worse.

*Published (2026-12-12, D18; `params/<crop>.json`, versions 2026-12-12-e12c130, -2f64f50, -84ec1b8):* the custom DIX range stops at 40.

Decided (maintainer, 2026-12-11, until the original analyst says otherwise): publish the mixed-model fit as it is and cap the custom disease range near DIX 40, where the slope rests on more than two trials (L7, L12, Q6).

θ: the ratio-of-sums estimator weights trials by their untreated disease, so 2022 Michigan (Endura R3 θ 0.98 there) dominates the Endura programs (R1 fb R3: 0.60 pooled, 0.45 raw, legacy 0.35); the legacy beta fit on the same rows reproduces the legacy θs. The fits now report the mean of per-trial ratios beside it.

### L29. Alfalfa: "Aproach fb Fontelis" looks like a tank mix (open, A9)

The legacy app names the program "Aproach fb Fontelis" (6 + 16 fl oz/a) and charges it two applications. Nothing in the data says "fb". Every raw cut file (2015–2016 Arlington, the upload tool's one-row-per-plot-per-cut format) records it as fungicide `Aproach+Fontelis` at rate `6+14`, in the same field as the single products, with one application date per cut, the same date as every other treatment's spray for that cut. The upload tool's own product list has `Aproach+Fontelis` as one entry, and the original analyst's dataset (`alfalfa_250109.csv`) keeps the name `Aproach+Fontelis`. So the trials most likely sprayed both products in one pass before each cut, and "fb" was introduced by the legacy app. If so, it is one application per cut, and the rate is 6 + 14, not 6 + 16. A9 asks the trial team to confirm. Not published by the refit (3 trials), so it matters only if it returns.

*Confirmed (2026-12-16, trial-data DI49):* the research station's protocols say so. 15218's (2015, reused for 2016 and carried in the 16212 workbook) lists Aproach 6 fl oz/a and Fontelis 14 fl oz/a under one application code, one pass at 6–8 in. of regrowth; 18224's (2018) lists Aproach 6 + Fontelis 6 fl oz/a the same way. So: one application per cut, at 6 + 14 (2015–16) or 6 + 6 (2018), never 6 + 16 in sequence. If the program returns, it is "Aproach + Fontelis" with one application's cost per cut.

### L30. Corn: plot noise read as field variation, and a step-shaped response (resolved, D16, D19)

The first corn refit (D14) gives an intercept of 0.028 that carries 90–98% of every program's benefit at the presets, four cheap programs that pay at any severity, and a chance to break even of 0.41–0.56 for every program at both presets. Two causes, from exploratory fits (`pipeline/fit/explore/corn_meta.py`: the published model's 1660 rows, programs pooled):

- **The field SD is mostly sampling error.** At low disease, the spread of observed benefits (SD 0.057–0.061) equals what the trials' plot error alone produces (0.057–0.062). A meta-analytic model with each row's known sampling variance (and the covariance of rows compared with one check) puts the residual heterogeneity at 0 and the true field-to-field SD at 0.047–0.049, against the D14 fit's 0.088 (at 180 bu/A and $5: $44 against $79 per acre). The same applies to soybean and alfalfa.
- **The benefit is a step, not a line.** Weighted mean benefit by untreated severity class: under 1%, 0.5% ± 1.1 (26 trials); 1–5%, 3.1% ± 0.6; 5–10%, 3.9%; 10–20%, 3.1%; 20–50%, 4.5%; over 50%, −0.2% ± 0.9 (18 trials; unweighted +4.1%: unresolved). So there is no benefit without disease (no visible "plant health" effect), and a roughly flat 3–4% with any. The linear model's intercept is that step smeared over the range. A line through the origin, a squared term, and saturating or log curves in untreated severity all fit worse than the D14 form, whose disease difference also captures the within-trial link between disease and yield, which the app can't use directly.

*Correction (2026-12-12):* `explore/corn_meta.py` built its trial-unit key by concatenating strings, which gives a missing key wherever experiment or hybrid is missing (most corn rows), so those rows lost the shared-check covariance. The "field SD 0.047–0.049, no residual heterogeneity" above came from that. Fixed (it now uses the core's V0); the corrected weighted mean benefit by untreated severity class is: under 1%, 0.1% ± 0.9; 1–5%, 1.3 ± 0.6; 5–10%, 2.8 ± 0.8; 10–20%, 2.1 ± 0.9; 20–50%, 3.9 ± 0.7; over 50%, 1.4 ± 1.1. The step is smaller and more gradual than first read, and the linear disease-difference form still has the best AIC of the shapes that script compares.

*Meta-analytic refit (2026-12-12, D16 step 1; `pipeline/fit/meta.py`, `pipeline/build/corn/report.md`):* β = 0.011 (0.004–0.018) + 0.135 × disease difference; trial SD 0.031, residual 0.014, field SD 0.034 (D14: 0.088); a row's median sampling SD is 0.045, so heterogeneity is about a fifth of a row's variance. At the 1% and 5% presets (180 bu/A × $5) no program is expected to pay; chances to break even 0.13–0.43 (D14: 0.41–0.56). Four programs (Delaro Complete, Proline, Xyway LFR, Xyway LFR fb Topguard EQ) pay nowhere over 0–50% severity.

*D16 step 2 (2026-12-12; `pipeline/fit/response.py`, `pipeline/build/corn/report.md`):* the step does not survive the comparison. Within the meta model and on leave-trial-out cross-validation, the linear disease-difference form beats a monotone step in untreated severity (−44 ± 30 log score, +99 AIC), because the disease difference carries the within-trial contrast between programs; a hinge never levels off. The over-50% trials (16) are a mix (northern leaf blight in Ontario, southern rust in MS and KY, gray leaf spot in MI, 5 means-only), unbiased on average with four large misses. Moderated weights (each trial unit's MSE shrunk toward the crop's pooled CV by its error df) cross-validate best for corn. No moderator is adopted: disease, timing and trial type don't cross-validate; region × slope (North 0.200, South 0.052, ΔAIC −27.8) does weakly and needs the trial teams (DI37, C27). Provisional classes (Q6): none or trace (< 1%), low (1–5), moderate (5–20), high (≥ 20); at 180 bu × $5 no program pays below 20%, and 11 of 17 pay in the high class. Unweighted, the noisier 5–50% trials show larger benefits than the precise ones the fit follows, so the moderate and high predictions may be conservative.

*D16 step 3 (2026-12-12; `pipeline/fit/bayes.py`):* a Bayesian fit of the same model agrees with REML for corn to the third decimal, and the closed-form chance to break even is within 0.002 of the posterior predictive. Trial effects look heavier-tailed than normal (Student-t ν ≈ 8; the chance to break even about 0.02 lower).

*Calibration (2026-12-12, D19):* the first D16 publication under-predicted its own data: observed benefit by class (each trial once) 0.7 / 2.0 / 5.2 / 5.7% (< 1, 1–5, 5–20, ≥ 20%), predicted 1.1 / 1.2 / 1.7 / 3.5%, so no program paid below 20% severity. Causes: sampling variances at each row's own means (a check lowered by disease raises both the benefit and its variance, so the GLS weights put noisy high-loss trials at 1/20–1/100 of precise ones; trial benefit correlated 0.43 with log sampling SD), and a linear form through a saturating response. With variances at the trial unit's mean yield and a severity level plus a saturating disease difference, predicted 0.9 / 2.3 / 3.2 / 5.3% (calibration p 0.58; in bu/A at the trials' yields 1.9 / 4.8 / 6.0 / 10.4 vs observed 1.1 / 4.1 / 6.6 / 9.7). Programs expected to pay at 180 bu × $5: 0 / 4 / 11 / 17 of 19. Resolved for publishing; region × slope stays open (Q7).

*D21 (2026-12-12; review A, review B):* the fit now uses the disease term the API evaluates, (1 − θ_p)·S, instead of the observed disease difference; under the realism checks this changes corn's form to disease averted on a log damage scale, b0 + b1·10·[log(1 + S/10) − log(1 + θS/10)]/100 (the severity-level forms failed zero at zero). Calibration p 0.90; predicted 1.0 / 1.8 / 3.5 / 5.5% by class against observed 0.7 / 2.0 / 4.1 / 5.7%; at no disease 0.5–1.5% (SE about 0.45) against 0.7%. A negative-control screen (non-fungicide products, |z| > 3, set before running) drops 2025 AL Escambia (+71%, z 6.3; DI38, C26). Inoculated trials respond more (ΔAIC −23) but don't cross-validate beyond 2 SE: not adopted, reported as a sensitivity. Programs expected to pay at 180 bu × $5 (classes as mixtures): 0 / 0 / 12 / 18 of 19. Open: partially pooled slopes over-predict some programs against their own high-class trials (Quilt Xcel 6.1% vs 1.1% in 8 trials; Delaro 5.0 vs 1.7; Xyway LFR fb Lucento 5.8 vs −2.5).

## Source analyses (second pass)

### L20. Corn: the fit pools data it shouldn't, unevenly (open)

From the reconstructed 2019–2025 dataset (`docs/source-data.md`):

- Programs rest on different years: Adastrio, Aproach Prima, Proline, Quadris and Tilt on 2023–2025 only (29–50 rows); Delaro and Quilt Xcel on 2019–2020 only; Veltyma and Trivapro on 200+ rows across all years. Comparing them in one ranking mixes seasons.
- The 2025 rows include tank-mix, additive and mycotoxin trials (48 trials), pooled with standard foliar trials.
- 382 trial × program groups have more than one row (several timings, in-furrow included), treated as independent observations.
- 14 rows have treated severity 0 and 7 untreated severity 0, where the beta likelihood for θ is −∞; how the R fit handled them is unknown. 212 rows have treated severity above untreated.
- One Adastrio row (`22_LA_Xyway1`) was dropped from the legacy fit without a record.

For the pipeline: define the trial types and timings that count, one row per trial × program (or a model that accounts for repeats), explicit handling of zeros, and minimum data per program.

*Refit (2026-12-11, D14; `pipeline/build/corn/report.md`):* the 2025 generic, additive and tank-mix treatments are left out; branded products applied alone in those trials stay (moving the intercept from 0.024 to 0.028); mycotoxin trials stay. A trial × program random intercept has variance 0, so a program's repeated rows in one trial need nothing beyond the trial intercept. Zeros: θ by the ratio of sums keeps them (D14).

*Published (2026-12-12, D18):* 19 corn programs published (ids 1–19 as the legacy; new: 20 Xyway LFR fb Lucento, 13 trials; 21 Xyway LFR fb Trivapro, 5 trials, thin). Programs under 10 trials carry `thin` and the results say so.

### L21. Soybean: the app's yield model mixes two fits (open)

b0 = 0.0733 and both SEs come from the June 2025 pooled OLS (n = 80; slope 0.616), but b1 = 0.55 matches no saved fit (the final notebook hard-codes 0.0737 / 0.5526). The published model is WLS on n = 69: α = 0.082 (SE 0.031), β = 0.559 (SE 0.216). θ also changed between notebook versions and the paper (Cobra V4/V5: 0.823 / 0.859 / 0.74). And the notebooks' program relabelling merges distinct programs (Cobra V4/V5 fb Domark R3 into Cobra V4/V5, inflating its n; Oxidate 5.0 and Phostrol + Topsin into Oxidate 2.0). Proposal: refit in the pipeline from the clean dataset with correct program labels, and treat the published fit as the citable reference to compare against.

*Refit (2026-12-11, D14; `pipeline/build/soybean/report.md`):* done: program labels kept apart (Cobra V4/V5 fb Domark is its own program), 15 programs published under D14. The legacy pooled OLS reproduces exactly (0.0733 / 0.6163, cov −0.004142).

### L22. Alfalfa: the fit's filters and sample (open)

The legacy alfalfa parameters reproduce exactly (`docs/source-data.md`), and the reproduction shows:

- A filter on disease severity being present (312 → 201 rows) that the model doesn't use: probably accidental.
- Application rates pooled by the upstream aggregation (e.g. Aproach 6 and 12 fl oz as one program), and raw rates that disagree with the app's labels (Fontelis "1.5" vs "16 fl oz/a"; "6+14" vs "6 + 16").
- `residuals_sd` is the SD of residuals with ddof 1, not the regression σ (Aproach: 0.059 vs 0.075), so the predictive probability is too narrow.
- 78 rows, 17 trials, one site (Arlington WI), 2015–2017; four programs fit 4 parameters to 9 rows.

Decide the filters, rate handling, the residual variance definition and a minimum sample for the pipeline's refit.

*Refit (2026-12-11, D14; `pipeline/build/alfalfa/report.md`):* the legacy fit is 78 rows from **3 trials** (17 trial × cut × interval × variety units), not 17 trials; the severity filter cost only 6 rows; the legacy dataset lacks defoliation for 72 rows of those trials (mostly low-disease 30-day cuttings), which the clean data have. The refit uses 258 rows, 13 trials, 2013–2020 (all WI), plots pooled by fungicide only (insecticide partners ignored, insecticide-only plots as checks; D14); four programs publish (Headline, Priaxor, Quadris, Aproach with 6–12 fl oz pooled), Fontelis and Aproach + Fontelis fall below the thresholds. The field SD (trial and residual variance) is 0.090.

*Published (2026-12-12, D18):* 4 alfalfa programs published; Aproach (5 trials), Priaxor (7) and Quadris (6) are thin.

### L23. Original corn Monte Carlo used the wrong program's coefficients (kept, historical)

`monte_carlo_calcs.R` uses the stale loop variable `fcide` instead of `fung`, so every program's simulated draws use the last program's b0, b1 and residual SD. It produced `master_mc_list.rds`, which the original corn app used for its breakeven probability (L3). The legacy CPN app and this rebuild don't use it (closed form, D9); recorded so nobody revives those draws.

### L24. Standard errors ignore clustering (open)

All three yield fits are OLS on rows that share trials or environments (soybean: 80 rows from 13 environments; corn: several timings per trial; alfalfa: cuts of the same trial). The SEs, intervals and probabilities are therefore too narrow. The pipeline's fits should use trial- or environment-level random effects or cluster-robust SEs, and say which.

*Refit (2026-12-11):* every fit has a trial random intercept. Corn corr(b0, b1) is −0.14 to −0.31 per program. But the trial and residual variances also absorb each trial's own sampling error: L30.

*D22 (2026-12-12):* trials also cluster by year and by site, which the trial intercept alone left out (the leave-one-year-out validation found corn's year means beyond the model, χ² p 0.0015). Every fit now has the design's random intercepts: trial, site-year, year, site and program × year (`prepare.random_groups`). With them corn's year test passes out of sample (p 0.34).

### L27. The per-trial step: pooled treatments, a mixed model, one check (fixed in the ingest)

How the legacy pipelines turned plots into per-trial rows (the corn upload tool's notebook, `New Corn Fungicide/processing_tx_tankmix_2025_fixed_v2.ipynb`; the soybean and alfalfa upstream pipelines, by their outputs):

- Treatments were grouped by product × timing (corn), product × growth stage per application (soybean) or product (alfalfa) before the means, pooling rates, placements and methods the trials kept apart (trial-data problems DI10, DI15, DI16).
- The error mean square was the residual variance of a REML mixed model with rep as a random intercept, fitted on those groups.
- Corn severity was primary + secondary disease severity, summed, whatever the diseases.
- The 2022 uniform corn trials were compared with check 1 only (DI21), and the coordinator's ANOVA workbook gave 22_IA_1 the wrong plot count (DI23).

`pipeline/ingest.py` (decided with the maintainer, 2026-12-11) keeps treatments apart (a program is products, rates, stages and non-broadcast methods), pools a unit's untreated checks within the same experiment, takes the MSE from a fixed-effect ANOVA (treatment + rep) per trial unit and measure, and picks one severity per trial (corn: total foliar where recorded, else the main disease; soybean: the disease index; alfalfa: defoliation). `pipeline/legacy/compare_ingest.py` compares the result with the legacy per-trial datasets: where the grouping is the same the treated and check means agree (corn 1381 of 1571 matched rows share the check mean, the rest are the 2022 uniform trials' pooled checks; soybean 292 of 292; alfalfa 235 of 244); MSEs agree exactly for 1061 corn and 95 soybean rows, with a median ratio of 1.00 (10–90%: 0.98–1.03) for corn and soybean and 1.05 (0.95–1.27) for alfalfa, where the legacy pooled more. Rows the legacy pooled have no single ingested match (corn 16, soybean 24, alfalfa 64). The fits decide what to pool, explicitly.

### L31. Alfalfa: the RFQ term has nothing to act on (replaced, D24)

The legacy model's fourth term is the change in relative forage quality, treated − untreated RFQ, which the app evaluates as (θ_rfq − 1) · RFQ from the user's untreated RFQ (L14). In the trials fungicide hardly changes RFQ: treated / untreated is about 1.007 for every program (θ_rfq pools completely, τ = 0). So the term is a coefficient times almost nothing, nearly a multiple of the intercept, and the data cannot estimate it: 0.005 ± 0.034 in the refit (z 0.15), with the legacy per-program fits giving it either sign (L25). Across the RFQ input's whole range (100–250) it moved the benefit by about half a point, under $1/acre at the defaults, while it raised the intercept's SE from 2.3 to 5.5 points and so widened every interval (review C, R6).

*Replaced (2026-12-13, D24):* the yield model has no RFQ term and the API no RFQ input. Expected benefits move by under 1 point; no program pays in any class, as before. The fit's report keeps the model with the term as a sensitivity fit, and θ_rfq as a reported number. Rows without an RFQ measurement (48 rows, three 2014–2015 trials) are still left out, pending a decision (PLAN Q16).

### L32. The yield input: "absent any disease pressure" (fixed)

The legacy corn and soybean yield inputs are described as the "typical yield, absent any disease pressure". The benefit is a proportion of the untreated yield (treated / untreated − 1), so multiplying it by a disease-free yield overstates the gain by the untreated loss (a few percent at the pressures where programs pay).

*Fixed (2026-12-13, Q8f):* the published inputs describe the yield as the one expected without a fungicide (`publish.YIELD_DESCRIPTION`; alfalfa's too). `pipeline/legacy/params/` keeps the legacy wording.

### L33. Soybean: the default yield of 40 bu/acre (replaced)

The legacy default soybean yield is 40 bu/acre. The white mold trials' untreated yields run from 29 to 77 bu/acre with program medians of 50 to 61, so 40 sat well below the middle of them, and it understates the value of a given proportional benefit for a typical field.

*Replaced (2026-12-13, Q8b, the maintainer):* 55 bu/acre, about Wisconsin's recent average and the middle of the trials (`publish.DEFAULTS`). At the default class 6 of 8 priced programs are then expected to pay (5 at 40). The fit reports' economics tables still use 40.
