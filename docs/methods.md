# Methods

How the calculator's numbers are made: from the trial data to the parameter files the API serves, and the calculation the API does with them. Two parts:

- **Currently adopted:** the models and rules in force today, per pipeline step and per crop, in enough detail to follow them without reading the code.
- **Approaches tried:** what was tried and passed over, superseded, parked or deferred, each in brief with the reason.

Decisions (D#) are in `docs/decisions.md`, questions (Q#) in `docs/questions.md`, legacy-audit findings (L#) in `docs/legacy-audit.md`, data problems (DI#) in `../cpn-trial-data/problems.md`. How to run each step is in `pipeline/README.md`; the dated record of the fits, as written at the time, in `docs/history/pipeline-log.md`; the reviews in `docs/reviews/`. Update this document when a decision changes a method: the adopted part describes what is in force, and a method it replaces moves to the approaches tried.

## Currently adopted

What is in force on 2026-12-24: the rules in the code and the numbers in the published files: corn `2026-12-23-9e0076e`, soybean (white mold) `2026-12-23-05639eb`, soybean foliar `2026-12-21-6ef23ba`, alfalfa `2026-12-23-d1a1b42`, corn efficacy `2026-12-23-754ad7f`, and the product catalog `2026-12-23-1aa626d`. Each choice cites the decision that set it (D# in `docs/decisions.md`, questions Q# in `docs/questions.md`), the legacy-audit finding (L#), the data problem (DI#) or the review (review C R#). Where a rule was chosen on an earlier fit, the numbers that decided it are given as they were then. Ideas that were tried and set aside are in *Approaches tried*.

### 1. The question and the shape of the pipeline

The calculator answers one question per crop: for a field with a given expected yield, price, disease pressure and product and application costs, what does each fungicide program return per acre, how sure is that, and how likely is it to pay for itself? Every number comes from fungicide trials in which treated plots are compared with non-treated checks in the same trial.

The work runs in one direction, each step reading only the previous step's output:

```
trial workbooks ─ ../cpn-trial-data/ (curation) ─ exports/<system>/            one export per crop system
   bin/import-trial-data (checksums verified) ─ pipeline/data/<system>/
   pipeline/ingest.py      ─ build/<crop>/trials.csv                    one row per trial × unit × treatment
   pipeline/fit/efficacy.py ─ build/corn/efficacy.json                  corn only: θ by program × disease
   pipeline/fit/<crop>.py  ─ build/<crop>/fit.json, report.md           REML fit, θ, checks, form, classes
   pipeline/publish.py     ─ params/<crop>.json, build/<crop>/publish.md  Bayesian posterior summaries
   pipeline/publish_efficacy.py ─ params/efficacy/corn.json
   pipeline/validate.py    ─ build/<crop>/validation.md                 leave-one-year-out check
   src/cpn_roi (API)       ─ closed-form ROI from params/<crop>.json
```

The pipeline is Python only; R is used as a test oracle (lme4, metafor, clubSandwich fixtures), never on the pipeline's path (D14). The Bayesian sampler runs only in the publish step; the API evaluates published summaries in closed form, with no simulation (D9, D16, D18). Every parameter file records the export's table checksums, the ingest's checksum, the pipeline commit, the seed and the checks run, so each published number traces to its data (`provenance`).

### 2. Data

#### 2.1 Curation and export (`../cpn-trial-data/`)

Trial data are curated in a self-contained project (`../cpn-trial-data`, D13; its `README.md` is the reference). Each source format has an adapter, run once, that brings its trials into **one Excel workbook per trial** in a common data template (`../cpn-trial-data/docs/data-template.md`); from then on the clean workbook is the source of truth, fixed in place with a provenance entry, and raw files never change. A validator checks every workbook. Parity checks compare the curated trials with the legacy analysis datasets and the coordinators' ANOVA workbooks (`../cpn-trial-data/curation/checks/`).

Each crop system (`corn-foliar`, `soybean-white-mold`, `soybean-foliar`, `alfalfa-foliar`) is exported as tidy long tables (`trials`, `treatments`, `plots`, `harvests`, `ratings`, `trial_means`, the product and label-rate lists) with an `export.json` holding a data dictionary and each table's SHA-256. Excluded plots stay in the tables with their flag; the consumer decides. Problems found in the data are recorded as DI# in `../cpn-trial-data/problems.md`, questions for the trial teams in `../cpn-trial-data/questions.md`.

Since the 2026-12-14 export every corn trial in the fit comes from plot data (DI1 resolved; DI39); the `trial_means` table (trials known only from their means) is empty for corn.

#### 2.2 Ingest (`pipeline/ingest.py`)

The ingest turns plots into one row per **trial × unit × treatment**:

- **Unit.** The plots compared with one non-treated check: within a trial, the same experiment, hybrid or variety, alfalfa cutting interval and class, and harvest (alfalfa cut). Two non-treated treatments in one unit (the corn protocol's codes 1 and 7) are pooled as the check.
- **Program.** A treatment's applications in order, each with its products, rates, growth stage and non-broadcast method. Nothing is pooled at ingest; the fits decide what to pool (2.3).
- **Means and error.** Arithmetic means and plot counts per treatment. The error mean square (MSE) and its degrees of freedom come from an additive model, value ~ treatment + rep, fitted per unit and measure (rep as blocks; treatment alone when there are no reps). Excluded plots are left out and counted. Block-adjusted means were compared and made no material difference, so arithmetic means are kept (`docs/plans/2-statistics-ideas.md`, item 3).
- **Severity**, per crop:
  - Corn: the trial's "total foliar" rating where it recorded one, otherwise its main disease (the highest mean on the non-treated plots); each plot's last rating; the whole plot, else the ear leaf, else the mean of the leaves around it. Percent of leaf area, 0–100.
  - Soybean: the white mold disease index (DIX, 0–100), from the class counts, or incidence × severity / 3 where the index itself is missing.
  - Soybean foliar: the main foliar disease's severity (% of leaf area), by corn's rule (section 6.4).
  - Alfalfa: defoliation (%) on each cut's total foliar row.
  - **A trial never rated for disease enters at 0%** (corn and soybean foliar; trial-data DI50): the teams scout for every foliar disease and record only what they find, so a blank rating means not found. In the fits, 15 of corn's 220 trials (113 rows) and 24 of soybean foliar's 97 (221 rows) are at 0 because no disease was recorded in them (`none found`), many of them never rated. If some of them had disease, their benefit is credited to the baseline. The sensitivity is small: without those 15, corn's median expected benefit moves by +0.11 / +0.02 / −0.02 / −0.17 points (none or trace / low / moderate / high) and soybean foliar's by at most 0.05 points at any severity. Both crops' reports carry the fit without them.
- **Alfalfa: fungicides only** (D14). Insecticides are treated as absent: an insecticide-only treatment is a check, and a fungicide + insecticide treatment is pooled plot by plot with the same fungicide alone before means and MSE.
- **Plot outlier flags** (`pipeline/outliers.py`, D34): from the same additive model per unit and measure, each plot's externally studentized residual; plots with |t| > 4 are listed in `build/<crop>/outliers.md` for the curation team, with the unit's MSE without the plot and the number of flags expected by chance (Student's t on the unit's df − 1; units with under 5 error df flag often by chance, alfalfa's 2019 strip-like units especially). Nothing is removed: a data error is fixed at the source in `../cpn-trial-data/`.
- **Corn by disease** (for the efficacy fit and the disease mix): `ingest_diseases` writes `build/corn/diseases.csv`, one row per unit × treatment × named disease rated, with treated and check means, plot counts, the unit's mean over all its plots and the MSE from the same model.

#### 2.3 Programs and rows in the fits

Each crop's fit names the published program a row belongs to, or leaves it out with a counted reason (`prepare.assign`; the reasons and counts are in each `report.md` and fit.json's `excluded`).

- **Corn** (`pipeline/fit/corn.py`): products × placement. At-planting applications (in-furrow, 2x2, 2x0) pool as `at planting`; foliar applications at V10–R3 pool, with the timing kept per row (`timing_group`: V10–V15, VT–R1, R2–R3); earlier (V5, V6), later (R4) or unrecorded timings are left out. Label rates only, each product's rate checked against its corn label range with 3% tolerance for rounded rates. A tank mix of two products is its own program. Generics are products like any other, grouped by their active ingredients (below); a generic tank-mixed with a fungicide or another generic is a tank mix, its own program (`Lucento + Generic (azoxystrobin) (foliar)`). Additives (the 2025 additive trials, L20, alone or with a generic), and experimental or unidentified products are left out; code names pool with a product only once a trial team confirms it. Rows without a foliar severity are left out. *Changed 2026-12-18* (the maintainer): until then every generic was left out (D14); every corn generic is from 2025, so none meets D14's two-year minimum and the published programs did not change. Set before the 2026 corn export was opened, so it is among the rules D36 freezes.
- **Soybean** (`pipeline/fit/soybean.py`): products × growth stage per application (V4/V5 and V5 one stage; "timed by Sporecaster" its own stage). Drop-nozzle and 360 Undercover sprays are left out (D14). Rates within the label pooled (1% tolerance). Rows without a DIX or yield are left out, as are the 2022 IA Marcus treatments recorded as not applied.
- **Generics, every crop** (`pipeline/fit/products.py`, the maintainer, 2026-12-18; corn and soybean foliar use it, the other crops' trials have none): the product list records a generic whose brand wasn't recorded, or whose brands differ between trials, by its active ingredients (`azoxystrobin & propiconazole (generic)`). Every generic of the same ingredients is one product, published as `Generic (azoxystrobin + propiconazole)`, kept apart from the branded product it copies (not Quilt Xcel). A generic whose name gives no ingredients stays out. Generics have no label range, so their rates are kept and counted as unchecked.
- **Alfalfa** (`pipeline/fit/alfalfa.py`): the fungicide applied before each cut is that cut's program (D14). Rows with biological, experimental or unlisted products (DI22), rates off the label, or missing yield or defoliation are left out. The unit with the suspect 2016 Arlington cut-3 check plot is left out (DI32, D15). Rows without an RFQ measurement are still left out (`REQUIRE_RFQ`, 44 rows of two 2014–15 Arlington trials; Q16), although the model no longer has an RFQ term (D24).

Data rules applied in the fits (D21; each set before its effect was seen unless noted):

- **Negative-control screen** (`prepare.NEGATIVE_RULE`). A treatment whose products are all additives or foliar nutrients should yield about what the check does. Per trial, the GLS mean of such treatments' yield benefits, with each unit's sampling covariance; a trial with |z| > 3 is left out whole. It removes one trial, 2025 AL Escambia (additives +71% over its check; DI38, question C26).
- **Inoculated corn trials** (`corn.INOCULATION_RULE`): an adjustment term under D35's tiered rule, served at natural infection (0). Fitted on the published structure (with the site and year slopes), the intercept shift is +0.024 ± 0.0076 on the log scale (Wald p 0.0017), and it is adopted (D37, Q19) and in the published file. The slope shift (+0.040 ± 0.064) is not clear on its own. Until 2026-12-17 it was judged as a moderator and not adopted (leave-trial-out gains under 2 SE). The fit without the inoculated trials stays a sensitivity in `report.md`.
- **Publishing minimum** (D14, `prepare.PUBLISH_MIN_TRIALS`, `PUBLISH_MIN_YEARS`): a program is published with at least 5 trials and 2 years; under 10 trials it is flagged thin (`THIN_TRIALS`; L20, L22).
- **Soybean program rule** (`soybean.PROGRAM_RULE`): a soybean program is published only if at least 5 of its trials had DIX 20 or more in the non-treated check, since a soybean program differs from the others only through its response under white mold. Set after seeing review B's counts for five programs (recorded). Cobra @ R1, Endura @ R1, Endura @ R2 and fluazinam @ R1 fb R3 stay in the fit (they inform the common response) but are not published. So do the two Heads Up programs, by name (`soybean.NOT_PUBLISHED`, D43): their trials meet the rule but show no control of white mold.
- **Thin flags per class and disease** (D21, D27): in the API a program is also flagged when it has under 5 trials in the pressure class used, or (corn) under 5 trials rating the disease named.

The resulting data, as recorded in the parameter files:

| | Corn | Soybean (white mold) | Soybean (foliar diseases) | Alfalfa |
| --- | --- | --- | --- | --- |
| Years | 2019–2025 | 2017–2024 | 2022–2026 | 2013–2020 |
| Trials / rows in the yield fit | 220 / 1710 | 25 / 157 | 97 / 892 | 15 / 273 |
| Programs fitted / published | 19 / 19 | 15 / 11 | 23 / 23 (18 with a default price) | 7 / 4 |
| Sites | 48 | 10 | 38 | 3 (13 of 15 trials at Arlington, WI) |

### 3. Quantities

**Yield benefit.** For a treated mean T and its unit's check mean C, the proportional benefit is T / C − 1 (`prepare.responses`). Benefits are proportions of the non-treated yield throughout; the API multiplies by the grower's yield and price.

**The response scale** (D37, `prepare.on_scale`, each crop's `SCALE`). The fit's response y is the proportional benefit (alfalfa) or the log response ratio ln(T / C) = ln(1 + benefit) (corn, white mold and soybean foliar; adopted for the first two under D35's rules because it predicted the held-out years better). On the log scale the rows' `yield_benefit` is ln(T / C), set after the negative-control screen (which judges proportional benefits), with the proportional benefit kept beside it as `benefit_proportion`; fit.json's `model.form.scale` and the parameter file's `form.scale` record it. Everything the model estimates (coefficients, their covariance, the field SD, random-slope variances) is on that scale; the expected benefit served is the lognormal mean (section 8).

**Disease term.** The model's disease covariate is the disease the program prevents, computed as the API computes it, not as each trial observed it (D21): from the unit's non-treated severity S and the program's θ, (1 − θ) · S / 100 (soybean; alfalfa in % points of defoliation without the /100), or corn's transformed form (5.2). θ is estimated first from the severity ratings and plugged in (not jointly). The observed check − treated difference is kept in the rows (`*_obs`) for comparison only. This removes the rating error that the observed difference shares with the yield through the same check plots.

**Sampling (co)variance V₀** (`prepare.benefit_sampling_cov`, `scale="unit"`, `variance="moderated"`). The yield model treats each row's sampling error as known (D16). By the delta method on T / C, evaluated at the unit's mean yield m (the mean of the check and the unit's treated means, each once), not at the row's own means:

  Var(yᵢ) = s² (1/n_T + 1/n_C),  Cov(yᵢ, yⱼ) = s² / n_C for two rows of one unit,  s² = MSE / m².

Evaluating at the unit's mean keeps a row's weight from depending on its own estimate (at the row's own means, a check lowered by disease raised both the benefit and its variance, and the largest losses were down-weighted; D19). Rows of one unit share the check's error, so V₀ is block-diagonal by unit. At T = C = m the delta method gives the same V₀ for ln(T / C), so the log scale uses it unchanged.

**Moderated MSEs** (`prepare.moderation`; Smyth 2004, limma's `squeezeVar`). Each unit's s² on its error df d is shrunk toward the crop's prior s₀² with prior df d₀ estimated from the units: s̃² = (d₀ s₀² + d s²) / (d₀ + d). The prior's CV follows a smooth trend in log(1 + S) (a natural spline, 3 columns; limma-trend) only where its F test against one constant CV has p < 0.05. Current values:

| | prior CV | prior df d₀ | trend in severity |
| --- | --- | --- | --- |
| Corn | 0.059 | 3.1 | no |
| Soybean | 0.060 (at the median severity) | 4.1 | yes (F test p 0.020) |
| Soybean foliar | 0.077 | 2.7 | no |
| Alfalfa | 0.090 | 2.5 | no |

The trials' true plot variances differ a lot, so each unit keeps most of its own MSE.

**θ, disease control.** The disease left on treated plots as a share of the non-treated check's (so percent control is 100 · (1 − θ)).

- *Pooled θ (soybean, alfalfa; `pipeline/fit/theta.py`, D14).* θ_p = Σ treated / Σ check over the program's rows with check severity above 0 (rows with a clean check carry no information and are dropped and counted; zeros and treated above check stay in). Its SE is the ratio estimator's, clustered by trial, widened by t₀.₉₇₅,ₖ₋₁ / z₀.₉₇₅ for k trials (`SMALL_SAMPLE`: 1.62× at 4 trials, 1.04× at 30; D21). Programs are then pooled on the log scale by a random-effects model fitted by REML, log θ_p ~ N(μ, τ² + s_p²), each program taking its empirical-Bayes mean. Soybean: τ = 0.21 on the log scale, θ 0.65–0.92 across published programs. Alfalfa: τ = 0, so every program takes the pooled θ = 0.699.
- *Corn's θ by disease (D27, D29).* Corn's θ comes from the efficacy fit (section 4), per program and fitted disease, θ_p,d, each capped at 1 (`corn.THETA_MAX`, D29: a fungicide does not add disease, so θ above 1 means no control, a disease term of 0 and a benefit flat in severity; its SE is the delta method's at the capped value). Currently one cell is capped: Xyway LFR (at planting) against southern rust. The program's θ over the trials' mix of diseases, on the same scale, is θ_p,mix = exp(Σ_d s_d log θ_p,d), with s_d the fit rows' mean share of each fitted disease (renormalised); its SE by the delta method, √(sᵀ C s), with C the efficacy fit's covariance between the program's estimates (the diseases share their trials; until 2026-12-23 they were taken as independent, which left the SE 11–32% too small). Each yield row's θ is its unit's disease mix,

  θ_row = Σ_d w_d θ_p,d + w_other θ_p,mix,

  w_d each named disease's share of the unit's non-treated named-disease severity, w_other the share of diseases not fitted; rows without ratings by disease take θ_p,mix. In the API, θ_p,mix is used when no disease is named and θ_p,d when one is (section 8). The pooled ratio-of-sums θ is still computed and reported for corn but does not enter the model.

### 4. Corn efficacy by disease (D26, D29)

Efficacy by disease is its own product (`pipeline/fit/efficacy.py`, published as `params/efficacy/corn.json`, served at `/v1/efficacy/corn` and the MCP tool `get_efficacy`) and the source of corn's θ. Its rules were set before the fit (an exploratory table had been seen); one changed after the first fit, recorded below.

- **Rows.** The corn yield fit's in-fit rows (same programs, exclusions and screen), joined with every named disease rated on those plots. "Total foliar" is a composite and is left out. A row enters when its unit's non-treated check averaged at least 2% of the disease (`CHECK_MIN`). Published fit (2026-12-23): 1562 rows from 153 trials, 2019–2025.
- **Response.** y = log((T + c) / (C + c)), c = 0.1 percentage points (`OFFSET`, the ratings' usual resolution), so complete control stays finite.
- **Sampling error.** Each unit × disease's MSE as a squared CV of its mean over all plots M, moderated toward the disease's median CV² with 4 prior df (`DF_PRIOR`), then by the delta method at M (not each row's own means, as D19 for yield): Var = CV²ₘ · (M / (M + c))² · (1/n_T + 1/n_C), rows sharing a check covarying by the check's part.
- **Model** (`meta.fit_meta`, REML):

  log θ = β_d + u_p,d + v_trial + v_trial×disease + e + ε,

  β_d one mean per disease; u_p,d the program's deviation for each disease, with an **unstructured** covariance between diseases (a program good on one disease tends to be good on another); trial and trial × disease random intercepts; e the residual heterogeneity; ε the known sampling error. The fitted G is singular (rank about 3 of 5): a boundary estimate, kept because its REML criterion is 26.5 better than a diagonal G's (this rule was changed after the first fit; the diagonal fit is a sensitivity). A program's θ for a disease is exp(β_d + u_p,d), partially pooled toward the disease's mean and the program's other diseases. Because the model averages log θ, θ is the control in a typical trial (the median over trials); the mean of θ over trials is about 25% higher.
- **Diseases fitted.** Named diseases with at least 10 trials at the check threshold (`MIN_DISEASE_TRIALS`): gray leaf spot (64 trials), southern rust (49), northern corn leaf blight (38), tar spot (30), Curvularia leaf spot (12). Southern corn leaf blight (5), common rust (3) and six rarer diseases are not fitted.
- **Intervals.** 95% intervals on the typical trial's θ from the prediction-error variance of β + u (normal on the log scale); 95% prediction intervals for a new trial add the trial, trial × disease and residual variances (SD 0.67 on the log scale, about ×2 either way).
- **Reported cells.** Program × disease with at least 3 trials (`REPORT_MIN`), flagged thin under 5: 78 cells over 18 programs. Mean control: southern rust 66%, gray leaf spot 64%, northern corn leaf blight 50%, tar spot 41%, Curvularia leaf spot 26%. The ROI model uses θ_p,d for every program × fitted disease, reported or not, with the cap of D29; the efficacy file reports the estimate as fitted.
- **Sensitivity** (reported, not used): check threshold 1% and 5%, offset 0.5, diagonal G, VT–R1 foliar only. The offset moves cells most (median 4.3 points, 3 cells beyond half their interval).

### 5. The yield model shared by every crop

#### 5.1 The meta-analytic mixed model (`pipeline/fit/meta.py`, D16, D22)

Each row's benefit is a trial-level estimate with the known sampling covariance V₀ of section 3; the model estimates the heterogeneity on top:

  y = X β + Σ_j X_j u_p,j + Σ_g s · v_g + Σ_l w_l x_slope + e + ε,

  u_p,j ~ N(0, τ_j²),  v_g ~ N(0, σ_g² I),  w_l ~ N(0, σ_s²),  e ~ N(0, σ_r² s² I),  ε ~ N(0, V₀).

- **Fixed effects β:** the crop's form (section 6).
- **Program random coefficients u_p** on the intercept and the disease term (alfalfa: intercept and defoliation), so thin programs are pulled toward the common fit (L9, L25). G is diagonal for every crop (the unstructured G is at the boundary). A program's published coefficients are β + u_p with their joint prediction-error covariance (Henderson), b0–b1 covariance included (L1).
- **The design's random intercepts v_g** (D22, D32, `prepare.random_groups`): trial, site-year, year, site (`<state>_<site>` from the trial id), program × year and the harvest event (trial × harvest × cutting interval: one cutting of one interval's plots on one day), in that order. A grouping is left out when it partitions the rows exactly as an earlier one, has under 5 levels (`RANDOM_MIN_LEVELS`), or has one level per row; program × year also when year has under 5 levels. In force: corn trial, site-year, year, site, program × year; soybean trial, year, site, program × year (its site-years are its trials); alfalfa trial, site-year, year, program × year and the harvest event (its 3 sites are too few); soybean foliar trial, site-year, year, site, program × year. Corn and soybean have one harvest per trial, so the harvest event is the trial again for them and drops out. Program × site is not in the model (the maintainer's choice, for run time).
- **Heterogeneity that grows with disease** (D21, a location-scale meta-analysis): with z = log(1 + S / k), k = 1 (`prepare.HET_K`), S the unit's non-treated severity, every heterogeneity component is scaled by s = exp(b · (z − z̄)); b is estimated with the variance components by REML. The field SD at severity S is then field_sd · exp(b · (log(1 + S) − z̄)). REML b: corn 0.47, soybean 0.99, alfalfa 0.26, soybean foliar 0.34. s is constant within a unit, so the eigen-rotation below still applies. Checked against metafor's `rma(scale = ~ z)`.
- **Random slopes** (D30, corn only, `corn.SLOPES`; by year too since D46): each site's coefficient on the disease term departs from its program's by w_l ~ N(0, σ_s²), independent of the intercepts and not scaled by s (the term already grows with severity). Section 6.1.
- **Residual heterogeneity e:** the true row-to-row variation left over.

The **field SD** (D8, D16) is √(Σ_g σ_g² + σ_r²) at the given severity: how far a new field's true benefit falls from its program's line. It sums every grouping, so it is the spread for a field in a year and at a site to come (D22). It leaves out V₀: plot noise is the trials' measurement error, not something a grower's field has. A random slope adds σ_s² x² for the program's term value x at the inputs (section 8).

**Computation.** R = V₀ + σ_r² I is block-diagonal by unit; each block is rotated once to the eigenvectors of its V₀ block, which makes R diagonal for every σ_r². The model is then solved by the lme4 method (random effects b = Λ_θ w, one Cholesky factor of the penalised system per evaluation), minimising the REML criterion

  log|R| + log|ΛᵀZᵀR⁻¹ZΛ + I| + log|XᵀV⁻¹X| + rᵀV⁻¹r + (n − p) log 2π

with bounded L-BFGS-B from several starts (stopping once two agree), then a Nelder–Mead polish. Components at the boundary are reported. ML (`method="ML"`) is used only for AIC comparisons of fixed effects.

**Oracles.** `meta.py` is checked against metafor's `rma.mv` on fixtures written by `pipeline/fit/oracle/metafor_fixture.R` (REML criterion 1e-5, β 1e-5, covariances and variance components 1e-4 relative) and against dense textbook formulas; the random slopes against metafor with a second GEN term; `lmm.py` against lme4 (`lme4_fixture.R`, about 1e-8). The CR2 cluster-robust SEs (`fit/explore/robust.py`, a diagnostic) match clubSandwich to 1e-8.

#### 5.2 How the form and moderators are chosen (`pipeline/fit/response.py`)

A crop's form is chosen by `response.RULE` (D17, D19, D20), from candidates built on constants from grids stated in advance and profiled by ML:

0. **Admissibility** (`ADMISSIBILITY`, D20): a form must be plausible a priori: smooth (no hinge, cap, knot or step), able to rise monotonically with severity for a program that controls the disease, near 0 without disease up to the intercept's uncertainty, bounded or at most linear, sensible at the range limits; and its fitted curves must pass the realism check (section 9.2) for every program.
1. **Calibration** by pressure class (`CALIBRATION_RULE`, section 9.1). A form fixing a term at 0 (through the origin) is eligible only if it beats the form with that term by 2 paired SE in leave-trial-out log score.
2. The best **leave-trial-out log predictive density** (`response.loto`, exact given the variance components); forms within 2 paired SE tie; among ties, those more than 4 ML AIC units above the lowest drop out, then those whose calibration χ² is more than 2 above the lowest.
3. The fewest fixed parameters (a profiled constant counts), then the lower AIC.

Corn's form is the maintainer's choice rather than the rule's (Q14, section 6.1). Zero at zero was still part of admissibility in `response.ADMISSIBILITY` after D28 made it a diagnostic at publishing; aligned on 2026-12-18, before the soybean foliar fit: it is reported in the forms table (`zero_at_zero`), not counted against a form. Corn's published form is unaffected (the maintainer's choice); smooth candidates that failed only on zero at zero become admissible, so the rule's own pick for corn is seen at its next refit.

**Other terms: the tiered rule** (D35, `response.TIERED_RULE`; it replaced D17's moderator rule on 2026-12-17, before the analyses it decides). Each term tested beside the form has a kind, and each kind its own rule:

- **Adjustment:** a term served at a reference level that defines what the calculator answers. Examples: inoculated corn trials served at natural infection (`corn.INOCULATION_RULE`); alfalfa's unlabelled cutting interval. Adopted when its estimate is clear (Wald p < 0.0455, which is |z| > 2 for one term). Its materiality is reported, not required (Q19): it adds no input, and the question is bias in the served answer, not prediction. Of nested variants, a larger one wins only if its added terms are clear on their own.
- **Moderator:** a term a grower supplies, such as disease, region, timing or yield level.
  - *The bar:* a paired log-score gain of at least 2 SE at its level's arbiter, plus materiality. With several variants of one moderator the bar is Bonferroni-raised (`moderator_bar`: 2.28 SE for two, 2.53 for four).
  - *The arbiter:* leave-trial-out for trial-level terms, leave-site-out for site, state and region terms, leave-year-out for year-level terms (`ARBITER`, `score_at_level`). Leaving a site out still borrows year effects, and vice versa.
  - *Partial pooling:* a categorical moderator is fitted as a grouping, a random intercept plus a random slope for its slope variant, so a weak one shrinks to the pooled answer.
  - Never year.
- **Reported:** terms nobody could supply and with no reference level (year, trial type, data level). Estimated, never adopted.
- **Materiality** (`MATERIAL_RULE`, `materiality`). Each program is evaluated at each environment of each class, as the API would, at the defaults, before and after. A change is material when the largest class's median over programs of the mean |Δ expected net| reaches the crop's threshold. The threshold is the larger of $2/acre and 10% of the median default program cost: corn $3.20 ($3.00 until its application default rose, D49; the tests registered for 2026 in D36 keep $3.00), white mold $5.13, alfalfa $2.42. A change is also material when "pays or not" flips in 10% or more of the program × environment × yield × price cells (yield and price each at 0.8, 1 and 1.2 × the default). The change in each chance and in the top-ranked program are reported beside it.
- **Beside every test** (R6, R7): ΔAICc with n = trials, and the effect the test could detect 80% of the time, (2 + 0.84) × SE. Each fit report has a *Power* table for the crop's tests, calibration classes and fixed terms.
- **Challenger against incumbent** (R3, `validate.compare_runs`, `SYMMETRIC_RULE`). Both models are refitted on the same leave-one-year-out folds and scored on the same held-out trials: the paired per-trial log density, and C1–C5 for each. The incumbent's exceptions are listed (`INCUMBENT_EXCEPTIONS`). For a form, a challenger that fixes a criterion the incumbent fails, without failing a new one, wins a tie (within 2 paired SE) before AIC does. It never outweighs a clear loss.

`RULE` keeps the row-level ML AIC as its tie-break. Moving it to AICc would re-decide published forms by a rule set after their results.

### 6. Per crop

Severity S below is the non-treated severity at the field (the API's severity input), θ the program's control, β₀, β₁, … the program's coefficients (β + u_p).

#### 6.1 Corn (foliar diseases)

**Form** (`averted_disease_diff`, the disease averted on a log damage scale):

  ln(1 + b) = β₀ + β₁ · k · [log(1 + S/k) − log(1 + θS/k)] / 100 (+ β_i · [inoculated], evaluated at 0),  k = 10,

on the log response ratio (D37). Inoculated trials carry the indicator, served at natural infection (2.3).

Each point of severity costs less yield the more disease there is, so the benefit rises with severity and levels off, bounded by β₁ · k · log(1/θ) / 100. With θ = 1 the disease term is 0 and the benefit is β₀. k was profiled by ML over a grid stated in advance (2.5, 5, 10, 20, 50, 100) and is held fixed (its uncertainty is not in the coefficients' covariance). The form was published since D21; with D22's random effects it failed zero at zero on one program by the form-selection rule, and the maintainer kept it (`corn.FORM_CHOICE`, Q14); since zero at zero became a diagnostic the rule picks the same form. In the parameter file the term is `disease_diff` with `transform: log, k = 10`, `scale 0.01`.

**How much k matters** (2026-12-24, `explore/corn_damage_k.py`; the published structure refitted by REML and served as the app served it, at the $10 application default of the time; at $12 (D49) every net with one spray is $2 lower). k = 10 fits best, and the trials allow about 4 to 24 (ML, 95%). k = 5 fits about as well but bends too sharply near zero for the realism rule (kink 4.4, limit 2); 50 and the linear form fit worse (−2 log L 8.8 and 20.3 higher).

| | k = 5 | 10 | 20 | 50 | linear |
| --- | --- | --- | --- | --- | --- |
| Programs expected to pay at moderate / high pressure, of 19 | 11 / 17 | 10 / 17 | 6 / 19 | 6 / 19 | 2 / 19 |
| Median program's net at moderate pressure, $/acre | +2.42 | +1.00 | −1.00 | −2.43 | −5.08 |

So "10 of 19 pay" at moderate pressure (7 at the $12 default) is a count of programs near break-even, not a firm split: between k = 5 and 20 the middle program moves by $3.40, against a 95% range of about ±$16, while the best program there stays at $6 to $8 (all at $10). The served ranges and chances don't include this.

**θ:** each row's disease mix (section 3), from the efficacy fit, capped at 1 (D29). One yield response for every disease: a disease-specific slope (the trial's main fitted disease × the disease term) failed the moderator rule (ΔAIC +3.7, leave-trial-out −2.7 ± 2.4; D27 (3)). The mix covariate was adopted over the pooled θ by D27 (2): both calibrated, leave-trial-out +1.1 ± 6.2 (a tie), and the mix is the covariate the API evaluates once a disease is named.

**Random structure:** program random intercept and disease slope (diagonal G); trial, site-year, year, site and program × year intercepts; residual heterogeneity, all scaled by the severity function; and **random slopes on the disease term by site and by year** (D30, D46): the yield saved per point of disease prevented varies between places and between years, so the ranges allow for both; the year is never an input. D30 came from a diagnostic: CR2 cluster-robust SEs put the disease slope's model SE 1.6× too small clustered by trial (about 2× by year and site), with the intercepts fine (`docs/plans/2-statistics-ideas.md`). Of slopes by trial, site, year and trial + site, the site slope closed the CR2 gap by every clustering (1.0–1.3), improved REML by 36 and the leave-trial-out score by 18 ± 9, and was the only one to pass the leave-one-year-out reliability (C3). It likely absorbs Q7's region × slope finding. D46 added the year on 2026-12-23: REML 9.1 better, the slope's SE 0.134 → 0.197 and its CR2 SE by year from 1.30 to 0.96 times the model's, with the predictions a tie.

**What the slopes stand for** (2026-12-24, `explore/corn_slope_split.py`): how much yield a point of disease costs, as D30 has it. The whole-app review split the term into the severity an average program would face and the program's departure from it, and read the site's variation as belonging to the departure alone: how much *better control* pays. The trials don't support that reading. On the same fixed effects, slopes on the departure alone fit 9.6 worse (REML) and on the two parts independently 7.5 worse; adding a departure slope to the whole-term one gains 2.0 for two variances. In data simulated from departure-only slopes the whole term never came out that far ahead (0 of 100 sets); from whole-term slopes it did in 56. And where a trial's better programs pay more than usual, its average benefit is larger too (0.75 ± 0.19 of what a cost per point would give; departure only: 0). The site's slope by itself is less clear than the two together (3.1 worse on the departure, the year's kept whole). The severity part can't be judged by itself: it varies only between trials, where the trials' own intercepts take it up.

**REML fit** (fit.json, 2026-12-23; 1710 rows, 220 trials; log scale): β₀ = 0.0078 (SE 0.0033), β₁ = 0.686 (SE 0.197), inoculated 0.024 (SE 0.0076). SDs at the mean severity: trial 0.018, residual 0.010, program × year 0.002, year, site-year and site 0 (boundary: the year's spread is now in its slope), program intercept 0.004, program slope 0 (boundary); slopes σ_s = 0.44 by site and 0.39 by year (on β₁'s scale; 0.59 together); severity slope b = 0.42; field SD 0.020 at the mean z, 0.009 at S = 0.

**Published** (`2026-12-23-9e0076e`; the model and coefficients of `2026-12-23-b99307d`, republished on 2026-12-24 for the application default, D49; with efficacy `2026-12-23-754ad7f`): 19 programs, 220 trials. Program β₀ 0.002–0.013, β₁ 0.63–0.70; θ_p,mix 0.28–0.66. Field SD σ(S) (log scale): 0.009 at 0%, 0.012 at 1%, 0.019 at 5%, 0.031 at 20%, 0.042 at 40%; the disease term's field variance E[σ_s²] = 0.495, the site's and the year's together (REML 0.346: seven years estimate a variance weakly, and the prior pulls it up). Pressure classes (non-treated severity): none or trace < 1% (37 trials, median 0.1%), low 1–5% (58, 2.6%), moderate 5–20% (67, 9.6%), high ≥ 20% (58, 36.6%; the 16 above 50% count as 50, D44); provisional (Q6). Defaults: 180 bu/acre, $5/bu, $12/acre application (D49; $10 before), the moderate class (severity 9.6%). At the defaults by class (none / low / moderate / high), 0 / 0 / 7 / 17 of 19 programs have a return above $0 (0 / 0 / 10 / 17 at $10), and 0 / 0 / 4 / 17 are expected to pay as the calculator counts them since D50 (more than $3 above $0); at moderate pressure the first is Quadris, +$5.54 (95% interval −$8.75 to +$19.99), chance to break even 0.56; at high pressure Revytek, +$28.56 (−$6.75 to +$64.85), 0.65. With no disease named, no program's whole 95% interval is above $0 in any class. On the proportional scale before D37 the nets were about $4/acre higher. Calibration p 0.89; realism max kink 1.90; sampler max R-hat 1.0015, min ESS 1138.

**Diseases the API accepts** (D27): gray leaf spot, southern rust, northern corn leaf blight, tar spot, Curvularia leaf spot, or unknown (the default: θ_p,mix).

**Labels** (D45): with a disease named, a program none of whose products is labeled for it (`params/labels/corn.json`, from CPN-2011-W) is flagged `not_labeled`, listed after the others, not counted in the pay groups and not returned by a request for one (D50). Its numbers are the same.

#### 6.2 Soybean (white mold)

**Form** (`linear_disease_diff`):

  ln(1 + b) = β₀ + β₁ · (1 − θ) · S / 100,  S the DIX (0–100),

on the log response ratio (D37).

Chosen by the rule (calibrated; the form through the origin is inadmissible, its interval collapsing at 0, and only tied the linear form on the leave-trial-out score). Every smooth candidate (saturating, smooth severity levels, the log damage scale) was admissible and none beat the linear one. Calibration p 0.25 (9.1). The intercept and its uncertainty stay in every interval; it is about 0, not the legacy 7.3% (L5).

**θ:** pooled ratio of sums (section 3), θ 0.65–0.92 across published programs.

**Random structure:** program random intercept and slope (diagonal G); trial, year, site and program × year intercepts (year, site and program × year at REML's boundary); residual heterogeneity; severity slope b = 0.99 (REML), so the field SD grows steeply with white mold. Moderated MSEs follow severity (limma-trend). No random slope (CR2 leaned the same way as corn's, 1.3 by trial, but with 25 trials a site slope is likely unidentified; revisited with Q17).

**REML fit** (fit.json, 2026-12-21; 157 rows, 25 trials; log scale): β₀ = 0.0054 (SE 0.010), β₁ = 1.26 (SE 0.27); SDs: residual 0.019, trial 0.014, program intercept 0.008, program slope 0.22; field SD 0.024 at the mean severity, 0.003 at DIX 0.

**Published** (`2026-12-23-4be3467`; the coefficients of `2026-12-17-52c76bb`, D37; republished on 2026-12-23 without Heads Up, D43, and with the class held at DIX 40, D44): 9 of the 15 fitted programs, all priced from the catalog (Domark from the retailer quotes, D41). The trials run 2017–2024. Program posterior means β₀ −0.003 to 0.014, β₁ 1.24–1.42. Field SD σ(S): 0.006 at DIX 0, 0.010 at 1, 0.023 at 5, 0.066 at 20, 0.119 at 40. Pressure classes (DIX): none or trace < 5 (12 trials, median 0), low 5–20 (3, thin, median 11), moderate or high ≥ 20 (10, median 32, mean 32 with the two above 40 counted at 40). The severity input is capped at DIX 40 (D15, L28): two Michigan trials above it drive the slope. Defaults: 55 bu/acre (up to 100, Q8b), $12/bu, the moderate-or-high class (DIX 32). At the defaults (catalog `2026-12-23-62ce316`) 0 / 1 / 7 of 9 programs are expected to pay by class; at moderate or high, Endura @ R3 +$54.24 (95% interval −$2.64 to +$114.46), chance 0.73 (before D44 +$85.25, 0.75). Calibration p 0.25; sampler max R-hat 1.0012, min ESS 2772.

The program differences lean on the program-SD prior (review C R4): the prior-sensitivity refits move the served numbers by at most $5.27 and a chance by 0.02, and no program changes rank (publish.md); the parameter file's notes say so.

#### 6.3 Alfalfa (foliar diseases)

**Form** (`alfalfa_linear`):

  b = β₀ + β₄₀ · [interval = 40] + β_def · (1 − θ) · D  (+ β_u · [interval unlabelled], evaluated at 0),

D the non-treated defoliation in % on the day of cutting. Only three trials label their cutting interval; the others carry the nuisance indicator `interval_unlabelled`, so the intercept is the labelled 30-day cutting's benefit without disease (D15, DI33); the API evaluates it at 0. The served level stays the labelled 30-day cutting's (3 trials) pending question A8.

**No RFQ term** (D24): fungicide changes relative forage quality by under 1% (θ_rfq about 1.007), so the legacy (θ_rfq − 1) · RFQ term was a coefficient times almost nothing; it moved the answer by under $1/acre and more than doubled the intercept's SE. RFQ is not an input.

**θ:** pooled ratio of sums on defoliation, from every row of the program with the measure; τ = 0, so every program has θ = 0.699.

**Random structure** (D32): program random intercept and defoliation slope (diagonal G); β₄₀ is shared; trial (at REML's boundary), site-year, year, program × year and **harvest-event** intercepts (trial × cut × cutting interval, 50 levels: the plots harvested together on one day, the classes' environment); residual heterogeneity; severity slope b = 0.26. The harvest event carries what one cutting's rows share; the trial, site-year and year intercepts what a trial's cuts share; their sampling errors are taken as independent across cuts. Trial × cut, the parked alternative, merged a trial's 30- and 40-day cuttings with one cut number (different plots on different days) and moved the 40-day effect into the defoliation slope (*Approaches tried*).

**REML fit** (fit.json, 2026-12-21, unchanged since 2026-12-16; 273 rows from 15 trials): β₀ = −0.009 (SE 0.024), β₄₀ = 0.014 (SE 0.026), β_def = 0.011 per % point of defoliation averted (SE 0.005), β_u = 0.018. SDs (points of benefit): harvest event 3.5, site-year 2.6, year 2.1, program × year 1.0, residual 1.4, trial about 0, program intercept 2.7.

**Published** (`2026-12-21-3f5a2af`; the numbers of `2026-12-16-52195fb`, republished since for parts and wording): Aproach, Headline, Priaxor, Quadris. Field SD σ(D): 0.039 at 0%, 0.058 at 5%, 0.086 at 20%; the closed form is within 0.8% of the posterior's variance. Pressure classes, by environment (trial × cut × interval): low < 5% (31, median 1.3%), moderate 5–15% (15, 6.7%), high ≥ 15% (4, thin, 25%: three 40-day cuttings and one 30-day, all in the 2015 and 2016 labelled trials). Defaults: 1 dry ton/acre, $150/ton, 30-day interval, the moderate class (7%). No program is expected to pay in any class (L26): at moderate (catalog `2026-12-20-809fe39`), Quadris first at $7.20 (the pricing sheet's 6 fl oz, D41) −$13.39 (95% interval −$21.42 to −$5.37), chance to break even 0.10.

**Published by override.** Calibration fails (p 0.022: the moderate class under-predicted by 4.7 ± 2.2 points, the low class over by 1.7 ± 1.0, the high class (not gated) over by 6.2). The raw class means rise and fall (1.4%, 9.0%, 2.8%), a contrast between trials that no monotone form follows; no admissible form calibrates under any structure tried, and no program pays in any class either way (Q9, D32). The file is published with `--allow-miscalibration`, recorded in its checks. The 2017 and 2018 Priaxor strip studies have one plot per program per variety (no MSE; V₀ gives them the pooled CV); without them the class predictions move by at most 1.7 points and the calibration passes (p 0.06): a sensitivity fit in the report. **One-site caution** (D24): 13 of the 15 trials (269 of 273 comparisons) are at Arlington, WI; the parameter file's `provenance.caution` says so, and the API returns it with the crop and every result (`publish.ONE_SITE_SHARE`, written where one site holds 75% or more of the trials).

#### 6.4 Soybean (foliar diseases)

A crop of its own since D39 (id `soybean-foliar`, "Soybean: foliar diseases"; white mold keeps `soybean`), with no legacy calculator: everything below is refitted from the trial data. `pipeline/fit/soybean_foliar.py`, its rules committed before the first run (`e97721b`, D35); the maintainer's choices (D39) came after the first fit had been seen and changed nothing in the model. The path: `docs/plans/8-soybean-foliar-crop.md`.

**Data and programs.** The 2022–2026 uniform soybean foliar fungicide trials, one network's protocol (trial-data DI41–DI46, DI55; 2025 AL Tallassee withheld at its cooperator's note, DI46): 892 rows, 97 trials, 22 states. Programs as section 2.3's soybean rules: products × growth stage per application, label rates pooled (products without a soybean label range kept and counted); equivalent generics pool (Echo 720 and Equus 720 SST as `chlorothalonil 720 (Echo/Equus)`); generics grouped by active ingredients, apart from the brand they copy (D38: the Quilt Xcel generic is `Generic (azoxystrobin + propiconazole)`); a cooperator's treatment code decides a product (D38); experimental and unidentified products left out. D14's minimum gives 23 programs, thin under 10 trials: Aproach Prima @ R3 (6), Miravis Top @ R3 fb R5 (8), OxiDate 2.0 @ R3 (5; its rate is per 100 gal of spray, so it has no per-acre rate). Odd trials by the existing rules only (D39 (4)); the negative-control screen flags nothing.

**Pressure input** (D39 (2)): S, the main foliar disease's non-treated severity (% leaf area; the disease with the highest non-treated mean, corn's rule; 0 where none was found, about a quarter of the trials). In these trials Septoria brown spot, frogeye leaf spot, Cercospora leaf blight and target spot. 14 trials' severities come from class scales the export inferred (trial-data DI51). One response for every disease; no disease input yet (D39 (7), the plan's phase 6).

**Form** (chosen by `response.RULE`), on the log response ratio (D37):

  ln(1 + b) = β₀ + β₁ · 10 · [log(1 + S/10) − log(1 + θS/10)] / 100,

corn's form, k = 10 by ML profile (k = 2.5 and 5 fail realism). It ties the linear form on leave-trial-out (+4.3 ± 2.3) and is 5.8 ML AIC units better; every smooth candidate calibrates; through the origin is inadmissible (its interval collapses at 0). Calibrated (p 0.72; gaps +0.3, +2.2, −1.2, −0.1 points by class, on the log scale); realism passes (largest kink 1.74); zero at zero not met (the intercept; reported, D28).

**θ:** pooled ratio of sums per program, constant in severity (D35 analysis 6 inconclusive); published 0.49–0.78 (Lucento 0.49, Topguard EQ 0.49 … Badge SC 0.74, Quadris 0.78: strobilurin alone, consistent with resistance in frogeye). Programs differ mostly through θ.

**Random structure:** program random intercept and disease slope (diagonal G; the intercept's SD at 0, the slope's 0.043); trial, site-year and site intercepts (year and program × year at REML's boundary); residual heterogeneity; severity slope b = 0.34. The site random slope (D30) was a pre-registered challenger: REML puts it at 0 (CR2 / model SE on the disease term 1.18 by trial, 0.80 by site: no missing structure), not adopted.

**REML fit** (fit.json, 2026-12-21, unchanged since 2026-12-19): β₀ = 0.0100 (SE 0.0059), β₁ = 1.188 (SE 0.216). SDs (log scale): site 0.014, site-year 0.012, trial 0.011, residual 0.007. Field SD 0.0135 at 0%, 0.0227 at the mean severity.

**Tests** (D35's tiered rule, on the chosen form; materiality on the |Δ net| clause at application-only costs, `MATERIAL_PRICING`). None adopted: state (leave-site-out +0.1 ± 0.3; not material at 55 bu/A); region, North/South (SD 0) and South/Mid/North (+0.0, $0.12) leave-site-out; irrigation (+0.5 ± 1.0, material, not detected); yield level (−1.1 ± 0.2; with its slope +0.7 ± 3.3); the inoculation adjustment (Wald p 0.53). Main disease and year reported (SDs about 0). Sensitivity fits (inferred scales out, 'none found' trials out, FLS + SBS as the measure, 2024 MS Stoneville out, natural infection only) move the expected benefit by at most 0.4 points.

**Published** (`2026-12-21-d730e4c`; the numbers of `2026-12-19-f4af054`, republished since for parts and wording; D28's gates pass: R-hat 1.0018, ESS 1919, no divergences; REML reproduced; posterior means within 0.36 REML SE). Posterior means β₀ 0.0096, β₁ 1.159. Field SD σ(S) (log scale): 0.014 at 0%, 0.017 at 1%, 0.022 at 5%, 0.033 at 20%, 0.043 at 40%; the posterior gives the year grouping (REML 0) about 10% of the field variance. Pressure classes, corn's cuts (provisional, Q6): none or trace < 1% (35 trials, median 0), low 1–5% (23, 2.5%), moderate 5–20% (21, 11.9%), high ≥ 20% (18, 33.8%). Defaults (D39 (5), (8)): 55 bu/acre (up to 100), $12/bu, $10/acre per application, the moderate class (11.9%). At the defaults 0 / 0 / 4 / 16 of 18 priced programs are expected to pay by class; at moderate, Topguard EQ @ R3 +$9.13 (95% interval −$3.47 to +$21.90), chance to break even 0.66, then the generic azoxystrobin + propiconazole @ R3, Affiance and Lucento; the two R3 fb R5 programs pay nowhere over 0–50%. Prior sensitivity: chances move by at most 0.010, nets by $0.32.

**Default costs** (D39 (6), interim; since D41 from the product catalog, `params/products.json`): the 2024–25 U.S. fungicide cost summary's U.S. medians per unit, at the trials' rates (Affiance at 14 fl oz, priced at 15; the generic at 12, priced at 10.5), times the applications: 18 programs priced ($7.20 Quadris to $23.71 Miravis Neo for one spray). None, the user giving the price: Viatude and Badge SC (no price), chlorothalonil 720 in the mix (no chlorothalonil price), Folicur (only a generic tebuconazole price, a proxy), Topsin 4.5 FL (3 quotes, $1.94–19.90, under a "Topsin M" column), OxiDate 2.0 (no per-acre rate: priced per application). No averages of other products: the single sprays sit near breakeven at moderate pressure (breakeven product costs $6.72–21.88), so a stand-in price would decide the answer. The interim costs decide most ranks; the maintainer's prices replace them with a catalog publish (costs don't enter the fit).

**Validation** (leave-one-year-out, 97 held-out trials, folds 2022–2026; 9.3): **passes** (C4 as amended by D47: the low class's published chance 0.196 against 0.499 implied, κ 2.5, p 0.08; it failed the rule before); the rest (95% coverage 0.939, 80% 0.807; Brier skill +0.046; years p 0.78). The C4 gap rests on one or two trials: −0.12 without 2024 MS Stoneville (DI46, frogeye 1 on every plot, +42% yield), +0.003 without 2023 KY Bowling Green as well. The proportional scale ties (−7.0 ± 12.9 held out, Jacobian ΔAIC +9.1): the log ratio stays. The high class's spread is not understated (analysis 8: 95% coverage 0.952, z² 0.74, 18 environments). The moderate class's held-out trial-mean z² (2.41) is carried by three 2026 trials open with the trial team (trial-data F14: NE Concord +40%, AL Tallassee −18%, OH South Charleston −18%); 1.13 without them. θ by year (`explore/theta_by_year.py`): no program's 2026 θ differs from its earlier years beyond its SE; year shifts go both ways (2024 the lowest), rating differences (F6) rather than a trend.

### 7. Publication

#### 7.1 The Bayesian model (`pipeline/fit/bayes.py`, D16, D18, D23, D28, D30)

The published numbers are posterior summaries of a Bayesian version of exactly the published REML model: the same rows, form, terms, program deviations (diagonal G), groupings, slopes, heterogeneity function and V₀ (built from fit.json; its REML fit must reproduce fit.json's coefficients). The likelihood is in `meta`'s rotated form (exact). Random effects are non-centred. θ is held at its point estimate, as in the API; its uncertainty is added by the delta method (7.2).

Priors (weakly informative, on the benefit scale; r_j is the 95th percentile of |x_j| over the rows, 1 for the intercept and indicators):

| Parameter | Prior | Corn's values |
| --- | --- | --- |
| Fixed effects | N(0, 0.1) for the intercept and indicators; N(0, 0.5 / r_j) for a continuous term | 0.1; 6.32 |
| Program SD on term j | half-normal(0.05 / r_j) | 0.05; 0.632 |
| Groupings' total SD (D23) | sd_total ~ half-normal(0.1), split by shares ~ Dirichlet(0.5, …): σ_g = sd_total · √share_g | |
| Residual heterogeneity SD | half-normal(0.1) | |
| Heterogeneity's severity slope b | N(0, 1) | |
| Random slope SD, each grouping's (D30, D46) | half-normal(0.1 / r_j) | 1.26 |

One prior on the groupings' total replaced one prior per grouping (D23, review C R1): with D22's four or five groupings, each one the data could not estimate kept a variance of its prior's size, and the published field SD was 1.5–3.5 × REML's for soybean and alfalfa. Under the total, a grouping the data cannot see adds no variance. The variant was chosen after seeing four variants' results and is recorded as such (`bayes.PRIOR_CHOSEN`, in each file's `provenance.fit.priors`).

**Sampler:** NUTS (NumPyro), 4 chains, seed 20261212, target acceptance 0.99, 2000 warmup + 2000 draws (`publish.SAMPLER`). Current diagnostics: corn max R-hat 1.0015, min ESS 1138; soybean 1.0012, 2772; alfalfa 1.0015, 2063; soybean foliar 1.0018, 1919; no divergences.

#### 7.2 What the parameter file carries (`pipeline/publish.py`, `src/cpn_roi/params.py`)

- **Per program:** the posterior mean of β + u_p and its posterior covariance C (full, b0–b1 included; L1), plus what the other programs' θ uncertainty adds, Σ_{q≠p} (∂b_p/∂θ_q)(∂b_p/∂θ_q)ᵀ Var(θ_q) (a quadratic form in x, so exact in the covariance). θ (per measure; corn per disease and the mix), its SE, and the gradient of the coefficients with respect to the program's own θ, computed by refitting the GLS and BLUPs at θ ± h with the variance components held (D21). θ is taken as independent of the yield data given it, and independent across programs. Observed input ranges (L12), trials per class and per disease, data summary, its parts (product, the rate most of the program's own trials applied, uses; D40, D41, D48): its default cost is priced from the product catalog when served, null when a product has no price (never 0).
- **The field SD as a function of severity** (D21): σ(S)² = exp(c₀ + c₁ z + c₂ z²), z = log(1 + S), fitted to the posterior mean of the field variance E[σ²(S)] over S from 0 to the crop's largest observed severity, checked to 2% relative error (corn 0.9%, soybean 1.0%, soybean foliar 0.7%, alfalfa 0.8%). Then xᵀCx + σ(S)² is the posterior predictive variance of a new field's benefit (law of total variance). Field SD coefficients: corn (−9.349, 0.719, 0.025), soybean (−10.253, 1.437, 0.048), soybean foliar (−8.526, 0.429, 0.045), alfalfa (−6.472, 0.305, 0.068).
- **Random-slope variance** (D30, D46): the term's `field_variance`, E[σ_s²] from the posterior, summed over its groupings (corn's disease term: 0.495 on the log scale, site and year).
- **Pressure classes as mixtures** (D21): each class's cut points, the non-treated severities of its environments (each once), those above the severity input's maximum held at it (D44; white mold's two trials at DIX 78 and 82 count as 40, corn's 16 above 50% and soybean foliar's 2 as 50), their median as the representative severity (the axis mark and the value echoed), trial counts and a thin flag (under 5); alfalfa's classes count harvests (trial × cut × interval) and also give the trials they come from. Classes come from the fit's trials and are provisional (Q6). The default class is moderate pressure for every crop (`publish.DEFAULT_CLASS`, Q8a), never a thin one.
- **Inputs** (the legacy app's, with the changes above: yield described as the yield without a fungicide, Q8f; soybean 55 bu/acre; soybean DIX capped at 40; alfalfa without RFQ; soybean foliar, with no legacy app, its own inputs, `publish.BASES`, D39), the severity scale in words, corn's diseases (D27) and thin threshold, the crop-level caution, notes with audit IDs, and the priors.
- **Provenance:** export checksums, ingest checksum, data years, trials and rows, the REML and Bayesian model versions (`pipeline.fit.meta 1`, `pipeline.fit.bayes 3`), the weights' description, fit and publish dates, pipeline commit, seed, sampler diagnostics, and every check with its result.
- **Version** `<fit date>-<hash of the content>`: the same numbers give the same version; the same seed on the same rows gives the same file.

#### 7.3 Gates and diagnostics (D28)

Publishing fails only when the numbers would be wrong or computed wrongly:

1. **Convergence:** max split R-hat ≤ 1.01, ESS ≥ 400, no divergences.
2. **The Bayesian problem is the published model:** its REML fit reproduces fit.json's coefficients (to 0.001 REML SE); fit.json is newer than the ingest.
3. **Calibration** by pressure class (section 9.1); `--allow-miscalibration` overrides and records the check as flagged (alfalfa).
4. **Realism of shape** on the parameter file through the API's own evaluation, without a disease and with each disease: smooth, monotone in severity, intervals that never collapse (`checks.REALISM_RULE` (1), (2), (5)); `--allow-unrealistic` overrides and records.

Recorded as diagnostics (`info` checks in the file and `publish.md`): the posterior means beside REML in REML SEs (reporting line 0.5; corn max 0.44); the published field SD beside REML's at each class (reporting line 30% or 0.005; corn 0.0097 / 0.0151 / 0.0234 / 0.0404 against REML 0.0089 / 0.0146 / 0.0229 / 0.0390); zero at zero (family-wise z 3.01 over corn's 19 programs; no published program of any crop is off zero) and bounded by the data (realism checks (3), (4)); the field variance's closed form; behaviour checks (signs, losses, rank changes; L9, L19, L25); programs that pay nowhere or everywhere (L26); and **prior sensitivity**: the model refitted with the heterogeneity priors' scale and the program-SD priors' scale each halved and doubled, each refit run through the API at the default class (corn: chance moved by at most 0.005 and expected net by $0.33; field SD at 9.6% 0.0232 / 0.0234 / 0.0232).

### 8. The calculation the API does (`src/cpn_roi/roi.py`, `service.py`)

All clients (REST, MCP, the web app) call `service.calculate`; the API layer only translates. Inputs use the parameter files' names and units.

1. **Terms.** x, the form's terms at the inputs and the program's θ (`roi.terms`): a constant, an indicator (alfalfa's 40-day interval), or a controlled severity term, (1 − θ) · S · scale, or with a transform g, [g(S) − g(θS)] · scale (corn: g(v) = 10 log(1 + v/10)).
2. **Expected benefit** x · β, with SE √(xᵀCx + Σ_k d_k² Var(θ_k)), where d_k = (∂x/∂θ_k) · β + x · g_k is how the benefit moves with the program's own θ_k (through the covariate and through the published gradient g_k). C already carries the other programs' θ.
3. **Dollars.** Revenue R = yield × price. Total cost = product cost + application cost × sprayer passes (an at-planting part has no pass). Net benefit = R · x · β − cost; break-even cost R · x · β.
4. **Intervals:** at 95% (`level`, by default) and 80% (the inner band), mean ± z · SE, on the **expected** benefit: the long-run average over fields, years and sites for this program at these inputs. It includes the uncertainty in the coefficients (with the years' and sites' shared deviations, D22) and in θ; it is not a range for one field's outcome.
5. **The chance to break even** (D8, D9, L3): the probability that a new field's true benefit pays for the program, P(benefit > cost / R) with benefit ~ N(x · β, SE² + F²), the exact normal upper tail (`erfc`), no simulation. F² is the field variance for this program at these inputs,

   F² = σ(S)² + Σ_t v_t x_t²  (`roi.field_sd_at`),

   σ(S) the crop's field SD at the non-treated severity and v_t a term's random-slope variance (corn: 0.495 × the program's disease term², so the spread grows with the disease the program prevents, D30, D46). It includes coefficient and θ uncertainty and how fields, sites and years differ; it excludes plot noise (a field has none), the uncertainty of the variance components beyond their posterior mean (the predictive is a scale mixture of normals, matched in mean and variance), the fixed constants (k) and any skew of field deviations (D25). Each result carries its own `field_sd`; `probability_basis` is `field` (or `mean_response` where a crop has no field SD).
6. **Pressure classes** (D21): a class's expected benefit is the mean prediction over its environments' severities (x̄ · β, SE from x̄), its chance the mean of their normal tails (exact: given the severity, the benefit is normal), its field SD the root mean square over them. The inputs echo the representative severity, and the result says whether a class or a value was given.
7. **Disease** (corn, D27): an optional disease id or name, or unknown (the default). Naming one swaps the program's θ, SE and gradient for that disease's into the slot the form reads (`service.for_disease`), so θ_p,d enters through the covariate and the delta method; the severity input is then that disease's severity. The yield response is the same for every disease.
8. **Groups, order and flags.** Each program is *expected to pay*, *about break even* (within $3.00/acre of $0, the ends included) or *not expected to pay*, by its expected net benefit rounded to the cent as served (`service.pay_group`, D50). Results are listed by expected net benefit, highest first; the order is not a recommendation, and no response names a best program. Each program is flagged when an input lies outside its trials' observed range (L12; for a class, its representative severity), its data are thin (under 10 trials, or under 5 in the class used), or (corn) under 5 of its trials rated the disease named. A program with a product without a price (no default and none given, or cleared by the request) is left out with the reason, the products named. `pay_groups` in a request returns only the programs in the groups named; the counts still cover every program compared. `by_pressure_class` gives the programs in each group in each class with the other inputs as given (D21's integration point for the chat agent and the Crop Risk Tool). Responses echo the inputs used, the defaults applied, the parameter version and the crop's caution.
9. **Sweep** (`service.sweep`): the same calculation across values of one input, for the what-if view.
10. **On the log scale** (`form.scale` `log`, D37: corn, white mold and soybean foliar). x · β is η = ln(1 + benefit), with the same SE s and field SD F on that scale. The expected benefit is the lognormal mean over the coefficients' uncertainty and a new field, e^{η + (s² + F²)/2} − 1 (a class: the mean over its severities), and that is what the dollars and the ranking use; e^η − 1 would be the median. The interval is the field-averaged benefit's, e^{η + F²/2} − 1, as η ranges over its own interval: the point times e^{±z s − s²/2}. The chance to break even is P(η + e > ln(1 + cost / R)), e ~ N(0, s² + F²), exact. The API's `response_scale` says which scale a crop's coefficients and `field_sd` are on.

### 9. How it is checked

#### 9.1 Calibration by pressure class (D19, `response.CALIBRATION_RULE`)

Per class, each environment (trial; alfalfa trial × cut × interval) counted once: the gap is the mean over the class's environments of observed − predicted mean benefit, the prediction being what the API gives for each row (its program's coefficients at the row's own non-treated severity and θ). The SE is the SD of the environments' gaps over √(environments), so it includes the sampling noise. On the log scale the gap is on the model's scale, the mean log ratio observed against predicted (`response.CALIBRATION_SCALE`): there the two have the same expectation, while a mean of proportional benefits carries each row's field and plot variance. A class fails when |gap| > t SE, t the two-sided 5% limit shared over the gated classes on environments − 1 df (`calibration_limit`, D47: about 2.6 SE for corn; 2 SE for every class until 2026-12-23, which refused a correct corn model 13% of the time against 4% now), and > the crop's floor (Q20: its materiality threshold over the default revenue; corn 0.36 points, white mold 0.78, alfalfa 1.61, soybean foliar 0.30); the form fails when any class with at least 5 environments fails or the joint χ² of the classes' z has p < 0.05. The rule was set after seeing corn's first fit (recorded). It chooses forms (5.2) and gates publishing (7.3).

| | gaps by class, points (observed − predicted, SE) | joint p | result |
| --- | --- | --- | --- |
| Corn | +0.2 (0.9), −0.2 (0.5), +0.6 (0.6), −0.1 (1.0) | 0.89 | passes |
| Soybean | −2.1 (1.4), −1.8 (5.7, not gated), −2.1 (2.7) | 0.25 | passes |
| Soybean foliar | +0.3 (1.0), +2.2 (1.6), −1.2 (2.7), −0.1 (1.2) | 0.72 | passes |
| Alfalfa | −1.7 (1.0), +4.7 (2.2), −6.2 (2.3, not gated) | 0.022 | fails, published by override (Q9) |

#### 9.2 Realism checks (D20, `checks.REALISM_RULE`)

Every program is swept over every input's published range (401 points; other inputs at their defaults, at each class's severity and each value of a discrete input; corn also with each disease named), as the API evaluates it:

1. *smooth:* over any 5% of the range the slope changes by at most 2 × the curve's mean slope (a rise under half a point counts as half a point);
2. *monotone:* for a program that controls the disease, the benefit never falls as severity rises;
3. *zero at zero:* at the lowest severity the benefit's interval includes 0, family-wise 95% over the crop's programs (Bonferroni);
4. *bounded by the data:* within a program's own range it never predicts more than its trials' largest benefit, beyond it never more than the crop's;
5. *honest intervals:* the SE never falls below 0.0001, nor outside the program's range below half the smallest SE any of the crop's programs has inside its own (D46; before, half the program's own).

At publishing (1), (2) and (5) gate, and in form selection the same three decide admissibility (`Realism.gated`, 5.2); (3) and (4) are diagnostics in both (D28; form selection counted (3) until 2026-12-18). Corn's largest kink index is 1.90 over 114 sweeps. The kink limit, the Bonferroni threshold and the data bound were judgement calls confirmed by the maintainer (Q10).

#### 9.3 Leave-one-year-out validation (`pipeline/validate.py`, D21)

For each year, the model is fitted to the other years and predicts the held-out year. **Frozen:** the form and its constants, HET_K, the moderation's CV trend (decided on all data), the negative-control screen, D14's minimum, the class cut points, the soybean program rule, the published programs, the diagonal G, and corn's random slopes. **Re-estimated per fold:** the REML fit, and θ for soybean and alfalfa. Corn's θ by disease comes from the efficacy fit on every year and is not refitted per fold; only the disease-mix shares come from the training rows (the leak noted below). What is validated is the REML fit, not the posterior; a diagnostic section repeats the scores with the published field SD.

A held-out row's prediction is its program's BLUP coefficients at the row's covariates; its predictive variance is exact for the Gaussian model given the variance components (universal kriging, checked against the Henderson variance every run), plus θ's uncertainty by the delta method, the field variance at the row's severity and the row's V₀. The published chance excludes plot noise, so it is scored by deconvolution: per class, the true residual's bias b and spread κ (relative to the published spread) are estimated from the held-out residuals less their known sampling variance, and the implied chance Φ((pred + b − c) / (κ τ)) is compared with the published one.

**Criteria**, set at 2026-12-12T18:40-06:00 before any held-out prediction was computed (`CRITERIA`, pinned by `tests/test_validate.py`); a class is judged at 10 or more held-out environments:

- **C1** expected benefit: no judged class's mean observed − predicted beyond 1 point and 2 SE;
- **C2** spread: the 95% predictive interval covers 90–98% and the 80% covers 72–88% of held-out rows; mean z² 0.5–2.0 per judged class;
- **C3** the chance as a trial sees it (plot noise included): Brier skill against the training years' class frequency ≥ 0, pooled over thresholds (the default cost; 2, 4, 6, 8% of the yield's value), and no bin of predicted chance (≥ 30 rows from ≥ 10 trials) off by more than 0.15 and 2 SE. Trials of 2026 on count only where predicted as served (natural infection; D47, set before any was seen);
- **C4** the published chance, over the rows predicted as served (corn: naturally infected trials): a judged class fails when the chance the held-out residuals imply without plot noise is more than 0.10 away and further than a correct model's would be (p < 0.05 over the judged classes, against 4,000 sets of held-out years simulated from the model). *Amended 2026-12-23 (D47), before any 2026 corn trial was seen;* until then the 0.10 alone over every row, which a correct model fails most of the time. It has little power: a pass is not a confirmation;
- **C5** years: χ² test of the per-year standardised mean residuals, p ≥ 0.05.

Current results (rerun 2026-12-23 on the files listed at the top):

| | Judged classes | Result | Detail |
| --- | --- | --- | --- |
| Corn | all four | passes | 220 trials. C2 covers 0.942 (95%) and 0.806 (80%); C3 skill 0.050; C5 p 0.43. C4 (published against implied, p): none or trace 0.03 / 0.00 (1.00), low 0.20 / 0.07 (0.80), moderate 0.45 / 0.57 (0.41), high 0.58 / 0.46 (0.25). **To watch:** on naturally infected trials alone, chances of 0.7 or more (0.74 on average) paid 0.49 of the time, 24 trials, p 0.06 (with the inoculated trials 0.7–0.8 paid 0.65) |
| Soybean | none or trace only | passes | C2 0.946 and 0.830; C3 skill 0.12; C5 p 0.36 (rerun 2026-12-23 on the 9 published programs). The heavy class has 9 held-out trials, so it is not judged |
| Soybean foliar | all four | passes | 97 trials. C2 0.939 and 0.807; C3 skill 0.046; C5 p 0.78. C4: the low class's published chance is 0.20 against 0.50 implied (p 0.08; the limit is 0.0125), resting on 2024 MS Stoneville (DI46) and 2023 KY Bowling Green (−0.12 without the first, +0.003 without both). The moderate class's z² 1.90 (near C2's top) is three 2026 trials open with the trial team (F14) |
| Alfalfa | low, moderate | fails C3 and C5 | C2 0.978 and 0.849; C3 skill 0.072, misses the 0.6–0.7 bin; C5 p 0.043 (2014's two Waupaca trials, z 3.3) |

Three diagnostics sit beside the criteria: reliability with SEs clustered by held-out year, the scores with the published field SD in place of each fold's (review C R3, R7), and reliability over the rows predicted as served, each bin against a correct model's (D47). The figures the About page quotes are written to `web/src/lib/accuracy/<crop>.json`; a test ties them to the published version. Known leak: corn's θ by disease comes from the efficacy fit on every year, so it sees the held-out year (the pooled θ did not).

#### 9.4 The 2026 test (D21, D25)

The 2026 trials are the out-of-sample test of the frozen models: exported and ingested as usual, then `pipeline.validate --years 2026` with no refit, no change of form, class, screen or program list, and the same criteria (C3 and C4 on the naturally infected trials, D47; C5 as |z| ≤ 2 for the one year; a crop without a class of 10 or more 2026 environments is reported as not judged). The procedure is in `docs/reviews/2026-12-12-loyo-validation.md`, *The 2026 check*. Set in advance for corn (D25): the challenger to the normal tail is a shifted lognormal field deviation (mean 0, SD σ(S), shape s = 0.44) convolved with the normal coefficient uncertainty; the form with the lower Brier score on the 2026 rows is adopted (log score as a check, trial-bootstrap interval reported); and with 2026 in, C3's bins are judged with SEs clustered by year over the eight years.

### 10. Known limits

- Pressure classes, their names and cut points are provisional (Q6); the default classes and some priced rates are open (Q8).
- Corn serves one response for northern and southern trials; region is not an input (Q7).
- Corn's high chances to break even may be too high: 0.7 or more paid 0.49 of the time on naturally infected held-out trials (24 trials, p 0.06; 9.3). The validation can't tell whether the low class's chance is right (D47). The skew test is frozen for 2026 (D25).
- The leave-one-year-out validation tests the coefficients and spread, not the whole procedure: the forms, their constants, the classes and the program lists were chosen on the same years.
- Alfalfa is uncalibrated and published by override (Q9), rests on one station (D24), its served level on 3 labelled trials (A8), and 44 rows without RFQ are out (Q16).
- Soybean's program differences follow the program-SD prior (review C R4); only its none-or-trace class is judged out of sample.
- θ is taken as independent of the yield data and across programs; efficacy is pooled over V10–R3 timings and rates; rare corn diseases are not fitted; observed severity ranges are not split by disease.
- Corn's efficacy numbers have not yet been checked against the CPN corn fungicide efficacy table.
- Soybean foliar's default costs are interim survey medians, and most single sprays sit near breakeven at moderate pressure, so those prices decide most of its ranking until the maintainer's prices arrive (D39 (6)). Its low class did better than predicted on one or two trials (9.3); 14 trials' severity scales are inferred (DI51); one response serves every foliar disease (no disease input, D39 (7)).

### 11. The trial summaries (descriptive; `pipeline/summaries/`, D16, D31, D33)

The trial summaries book describes the cleaned trials; nothing in it is the calculator's model, except corn's control by disease, read from the efficacy fit (§4). Its statistics:

- **Observed benefit:** a treatment's mean yield minus its non-treated check's, as a percentage of the check's (the ingest's per-trial table, §2.2). Its *sampling interval* is ± t₀.₉₇₅,df · √(MSE (1/n_t + 1/n_c)), the trial's own error and degrees of freedom (normal where the df are unknown): the range of differences the trial could show by chance around the same true effect. Programs are summarised by medians, means and the share above 0, not tested.
- **Within trials:** each comparison minus the mean of its check's comparisons (checks with 3 or more), so programs compare against the other treatments of the same trials.
- **Pressure classes:** the crop's non-treated severity cut at the book's own descriptive cut points (`data.SYSTEMS`), not the calculator's classes (Q6).
- **Trial precision:** the yield CV, 100 · √MSE / the check's yield.
- **Programs as components (D33):** each comparison's program is coded into indicator parts: each FRAC group of its fungicides (the product list's ingredients; products kept as written mapped where the curation's evidence says what they are), a fungicide of unknown ingredients, each non-fungicide product type (adjuvants ignored), the growth-stage class of each spray (per crop: soybean planting, vegetative, R1, R2, R3, R4 or later; corn planting, V5–V8, V9–V15, VT–R1, R2, R3 or later; soybean foliar R3, R4–R5, R6 or later; alfalfa the cut a spray precedes, only that spray counting for a cut's yield), placements or nozzles that change what reaches the crop, and sprays at two or more timings. The benefit (% of the non-treated yield) is fitted by REML (`fit/lmm.py`, §5) as β₀ + Σ β_k x_k + u_program + v_check + ε: the check's random intercept compares parts mostly within trials, the program's absorbs what its parts don't explain (rate, formulation) so a program's comparisons don't count as independent evidence about its parts. Timing classes are coded against the most common (every program has one) and reported as timing patterns against one spray at it (the sum of its classes' coefficients, plus the two-timing term). Intervals are Wald, β ± t · SE with trials − columns degrees of freedom, from REML's covariance of β given the variance components. Parts in fewer than 5 trials are left out (rows timed only at such classes are dropped, not counted as the reference), and parts aliased in the design are named, not estimated. The fit is repeated on the trials with disease (the crop's second pressure cut), and the between-program SD with and without the parts says how much of the programs' differences the parts account for. Descriptive: the trials are not factorial (premixes, products tied to timings and years), effects are averages over the trials a part was tested in, and with this many parts some intervals clear zero by chance; the chapter lists the parts clear of zero in both fits as leads, not findings.

## Approaches tried

This section lists every statistical approach the project tried and then superseded, rejected, parked or deferred, so that a reader of the adopted method (above) can see what else was considered and why it was set aside. Each entry says what was tried, what it showed, why we moved on and where the full record is. The adopted models appear here only as the "replaced by" pointer. Entries run in pipeline order and, within each step, roughly in date order.

Status words: *superseded* (replaced by a later approach), *rejected* (tested and not adopted), *parked* (promising, waiting on data or a decision), *deferred to the 2026 trials* (frozen now and tested prospectively), *diagnostic only* (kept as a report, never changes a published number), *open* (no decision yet), *not pursued* (discussed, not built).

Pointers: D# are in `docs/decisions.md`; Q# in `docs/questions.md`; L# is `docs/legacy-audit.md`; DI# is `../cpn-trial-data/problems.md`. Reviews A, B and C are `docs/reviews/2026-12-12-statistical-review-a.md`, `-b.md` and `docs/reviews/2026-12-13-statistical-review-c.md`; the validation write-up is `docs/reviews/2026-12-12-loyo-validation.md`; "the statistics ideas" is `docs/plans/2-statistics-ideas.md`. The dated sections of the pipeline's record are in `docs/history/pipeline-log.md` under their original titles.

### The legacy analyses

**The legacy yield fits** (*superseded*, D12, D14; L5, L9, L19–L22, L25). The legacy app used ordinary least squares of the proportional yield benefit on the observed disease difference: per program for corn (about 1,560 rows; three programs with negative disease slopes, L9) and alfalfa (4 parameters on as few as 9 rows, 78 rows from 3 trials, with signs running against the other programs, L19, L25), and one pooled fit for soybean whose app values mixed two fits (b0 from an n = 80 OLS, b1 = 0.55 from no saved fit, L21). No fit allowed for rows sharing a trial (L24), so every SE was too small, and soybean's 7% intercept was an extrapolation from a dataset without its zero-disease environments (L5). Replaced by one partially pooled model per crop fitted from the raw trial data (D12, D14, then D16). Record: L5, L9, L21, L22; `docs/source-data.md`.

**The legacy interval and covariance** (*superseded*, D9; L1, L17). Corn's and soybean's "95% interval" moved both coefficients by one SE at once, and their b0–b1 covariance was never stored. Replaced by the delta method on the full coefficient covariance at a stated level. Record: L1.

**Simulated chances to break even** (*superseded*, D9; L2, L3, L23). The app drew 10,000 unseeded normal samples on every recalculation (about ±0.5 points of jitter); the original corn app read stored draws at fixed severities that used the wrong program's coefficients (a stale loop variable). The quantity is linear in normal terms, so the exact normal tail replaces simulation. The legacy probability also meant different things per crop (coefficient uncertainty only for corn and soybean, a field-level predictive for alfalfa); D8 settled on the field-level one for every crop. Record: L2, L3, L23.

**θ by a beta likelihood, with τ** (*superseded*, D14; L6, L20, L28). The legacy θ (proportion of disease remaining) came from a per-program beta likelihood with a separately fitted spread τ; the beta likelihood fails at treated or check severity 0 (14 and 7 corn rows), and the soybean app's τ was a copy of θ. Replaced by the ratio of sums with a trial-clustered SE, pooled on the log scale (D14), and for corn later by the efficacy fit (D26, D27). The beta fit still runs in soybean's report as a parity check. Record: L20, L28; `pipeline/fit/soybean.py` (`legacy_beta_theta`).

**The legacy per-trial step** (*superseded*, L27). Upstream pipelines pooled rates, placements and stages before taking means, took the MSE from a mixed model with rep random, summed primary and secondary severity whatever the diseases, and compared 2022 corn trials with one of two checks. Replaced by `pipeline/ingest.py`, which keeps treatments apart and leaves pooling to the fits. Record: L27.

**R in the pipeline** (*superseded*, D5 → D14). D5 allowed model fitting to call R until a Python port reproduced it. D14 made the pipeline Python only, with lme4, metafor and clubSandwich as test oracles on fixtures (`pipeline/fit/oracle/`).

### Data and weighting

**D14's unweighted mixed model** (*superseded*, D14 → D16; L24, L30). The first refit was a REML mixed model on unweighted per-trial rows, with program random intercepts and slopes and a trial intercept; inverse-variance weights were only a sensitivity fit. Its field SD (corn 0.088) was mostly plot noise: corn's intercept carried 90–98% of every program's benefit and every chance to break even sat at 0.41–0.56. The meta-analytic model, with each row's known sampling covariance and heterogeneity estimated on top, lowered the REML criterion by 1016 (corn), 87 and 143 and the field SD to 0.034, 0.056, 0.048. D14's fit stays in each report's sensitivity table (`yield_model.fit`: `lmm`, `lmm_ivw`). Record: pipeline-log, *What the first fits showed*, *The meta-analytic refit*; L30.

**Each unit's own MSE, or one pooled CV** (*rejected*, D17). Against moderated MSEs (each unit's shrunk toward the crop's CV by its error df), the units' own MSEs scored corn −2.2 ± 2.5 on the leave-trial-out log score and soybean +1.9 ± 0.9; the pooled CV was far worse everywhere (corn −342) and, for soybean, raised the slope from 0.94 to 1.23 by giving two noisy heavy-mold trials 15% of the weight instead of 3%. Moderation was adopted as one rule for all crops, soybean's small loss included. Record: pipeline-log, *Shape, weights, moderators and pressure classes*.

**Sampling variances at each row's own means** (*superseded*, D19). The textbook delta method evaluates a row's variance at its own treated and check means, so a check lowered by disease raises both the benefit and its variance: corn's trial benefit correlated 0.43 with its log sampling SD and the noisiest high-loss trials got 1/20 of the precise ones' weight. The likelihood preferred these weights (corn AIC 120 lower) because they explain large benefits as noise, but the fit failed calibration (p 0.013). Replaced by variances at the trial unit's mean yield (`prepare.SCALE = "unit"`), which calibrated (p 0.10). Record: pipeline-log, *Calibration, weights and shape revisited*; L30.

**Precision varying with disease pressure** (*diagnostic only*, D20). Checked whether plot CV changes with non-treated severity, which would bias the shape through the weights. Corn and alfalfa showed no trend; soybean did (F test p 0.020), so the moderation's prior CV follows a smooth trend there, which moved its slope by under 1%. The check stays in each report. Record: pipeline-log, *Precision and disease pressure*.

**Means-only corn trials** (*superseded*, D13; DI1, DI39). 42 corn trials (249 rows) first entered from the coordinator's means and MSEs, flagged, with a sensitivity fit without them. From 2026-12-14 they come from their plots (40 of 42 reproduce every workbook mean and MSE), and the `trial_means` table is empty. Record: PLAN Handoff, session 12.

**Inoculated trials as a moderator** (*rejected; sensitivity fit*, D21; review B, I3). 31 inoculated corn trials respond more (intercept and slope shift, ΔAIC −23), but the leave-trial-out gain was 10.5 ± 7.6, under 2 SE. The fit without them is in corn's report. Record: pipeline-log, *The reviews' fixes*.

**Block-adjusted means** (*diagnostic only*, 2026-12-14). Least-squares treatment means from value ~ treatment + rep, in place of arithmetic means, for unbalanced units (177 of corn's 1669 fit rows). Under 1% of rows moved by more than half a sampling SD and corn's class predictions by at most 0.06 points, so arithmetic means stay. Record: the statistics ideas, *3. Block-adjusted means*.

### Disease control (θ)

**Mean of per-trial ratios** (*diagnostic only*, D14; L28). Each trial counted once, against the adopted ratio of sums, which high-disease trials dominate (Endura R1 fb R3: 0.60 pooled, 0.45 as a raw mean of ratios, legacy 0.35). Kept as the sensitivity check in `theta.py`.

**θ treated as known** (*superseded*, D21; review A, C2; review B, I7). Until D21 the intervals carried only the coefficients' covariance; for soybean, where θ alone separated the programs, adding θ's uncertainty widened the 95% interval of the net return from about ±$23 to ±$36–78. Replaced by the delta method through each program's θ, with the clustered SE widened by t for few trials (`theta.SMALL_SAMPLE`). Estimating θ inside the Bayesian model, review A's preferred fix, was not built. Record: pipeline-log, *The reviews' fixes*.

**Pooled θ across diseases in corn** (*superseded*, D26, D27). Corn's θ was one ratio of sums per program over every disease; disease as a moderator of the yield response had failed D17's rule. Replaced by θ by disease from the efficacy fit, mixed over each trial unit's diseases (leave-trial-out +1.1 ± 6.2 against the pooled θ, a tie, adopted as the covariate the API evaluates once a disease is named). Soybean and alfalfa keep the pooled ratio of sums. Record: pipeline-log, *Disease-aware corn ROI*.

**The ratio-of-sums θ for the "other" share** (*superseded*, D27, after the first test). D27's rule first filled the share of undiagnosed disease with the pooled ratio of sums, which sits about 25% above the efficacy fit's typical-trial θ (a median over trials). Mixing the two scales in one covariate was a mistake; θ_p,mix, on the efficacy fit's scale, replaced it. Record: pipeline-log, *Disease-aware corn ROI*.

**Uncapped θ above 1** (*superseded*, D29). After the plot-level refit, Xyway LFR against southern rust estimated θ 1.19 (95% 0.84–1.70, 11 trials), and the log-damage form then bent its curve enough to fail the kink limit (2.4 > 2). θ is now capped at 1 in the yield model (no control, not added disease); the efficacy table still reports the fitted value.

**A diagonal fallback for a singular efficacy G** (*rejected*, D26). The efficacy fit's rules said a singular program × disease covariance would fall back to a diagonal one. After the first fit that rule was dropped (recorded in the module): the singular G (rank about 3) was REML 26.5 better. The diagonal G stays as a sensitivity fit, as do check thresholds of 1% and 5% and an offset of 0.5 (the offset moves 3 cells beyond half their interval). Record: pipeline-log, *Efficacy by disease*.

**θ that changes with disease pressure** (*rejected for corn and soybean foliar*, D34, D35 analysis 6). From the soybean foliar statistics plan: a log-ratio meta-regression on ln(check severity), with θ_p(S) in the yield covariate. No crop's slope survives a null simulation with its own trial structure. Raw slopes: corn −0.011, white mold +0.168, alfalfa +0.164, soybean foliar −0.08 (−0.135 on the plan's FLS + SBS). Each is within 1.4 SE of the slope sampling noise alone produces, whose sign depends on the crop. θ(S) gains under 2 SE in every yield model. The plan's hard cap with edge-holding fails realism (corn: 19 kinks), so a retest needs a smooth form. The ratio-of-sums against log-ratio gap (0.1–0.2) is the spread between trials (mean against median), not pressure. Record: pipeline-log, 2026-12-17; `explore/theta_pressure.py`. *Soybean foliar, the plan's exact specification* (analysis 6, rule set before the run, 2026-12-18): net slopes −0.05 (main disease) and −0.08 (FLS + SBS), inconclusive; clustered by state the test detects only slopes of 0.23–0.30, so one the plan's size (−0.15) is not ruled out. θ stays constant per program; the 2026–27 trials would narrow it. Record: pipeline-log, 2026-12-18; `explore/theta_pressure_plan.py`.

### The yield response's form

**A step in non-treated severity** (*rejected*, D16 → D17; L30). The first look at corn read the response as a step: about 0.5% under 1% severity, then a flat 3–4%. Part of that came from a bug in `explore/corn_meta.py` (rows lost their shared-check covariance); corrected, the step was smaller and more gradual. A monotone step scored −44 ± 30 on the leave-trial-out score and +99 AIC against the linear form, which carries the within-trial contrast between programs; a step beside the disease difference was −3.4 ± 2.2. Steps were later inadmissible a priori (D20). Record: pipeline-log, *The meta-analytic refit*, *Shape, weights, moderators and pressure classes*; L30.

**A hinge (levelling off at a profiled knot)** (*rejected*, D17, D20). The knot went to the largest value tried for corn, so the data showed no levelling off; inadmissible a priori under D20 (a corner). Record: as above.

**Squared, saturating and log curves in non-treated severity** (*rejected*, 2026-12-11; L30). Fitted in `explore/corn_meta.py` in place of the disease difference; all fitted worse than the linear disease-difference form. √S was never tried: its infinite slope at 0 would make the curve jump at trace disease.

**Through the origin** (*superseded for soybean, rejected for corn and alfalfa*, D17 → D19). Soybean's origin form tied the linear one (−2.1 ± 1.9, ΔAIC +0.5) and was published as the simpler, but it removed the intercept's uncertainty from every interval (±$1–6). D19 required an origin form to beat the linear one by 2 SE, and soybean went back to linear. For corn it lost badly (−22.7 ± 6.7, ΔAIC +38, calibration p < 0.001); under D20 its interval collapses at 0. Record: pipeline-log, *Calibration, weights and shape revisited*; L5.

**The capped severity level with a saturating disease difference** (*superseded*, D19 → D20). b0 + b_s · min(S, 2.5)/2.5 + b1 · 0.5 · tanh(d/0.5), the knot and constant profiled and held fixed, fixed corn's under-prediction (calibration p 0.58). In the what-if chart it drew a dogleg at 2.5% (kink index 11.3 against a limit of 2), which led the maintainer to D20: only smooth, monotone, plausible forms are admissible, and metrics choose among those. Record: pipeline-log, *Admissibility first*.

**Smooth severity levels beside a saturating disease difference** (*superseded*, D20 → D21). Under D20 the rule chose 1 − exp(−S/5) + a disease difference saturating at 0.3 (calibration p 0.48, kink 1.43); S/(S + 5) was admissible and close behind. k ≤ 2.5 kinked, k ≥ 7.5 failed zero at zero. When the fit moved to the covariate the API evaluates (D21), the severity-level forms failed zero at zero and the log-damage form, which had fitted worse than linear on the observed disease difference, became the only admissible one. Record: pipeline-log, *Admissibility first*, *The reviews' fixes*.

**A saturating disease difference alone, c · tanh(d/c)** (*rejected*, D20). For corn no c gave a realistic fit (benefit at 0 not 0); for soybean c went to 1, linear over the data. Record: pipeline-log, *Admissibility first*.

**The fitted covariate: the observed disease difference** (*superseded*, D21; review A, I1). Fitting on each row's observed (check − treated)/100 but evaluating (1 − θ)·S in the API made the split between the disease term and a severity level fragile (corn's disease coefficient 0.205 → 0.077 when swapped). Every crop now fits on (1 − θ_p)·S, the observed difference kept as a column. Record: pipeline-log, *The reviews' fixes*.

**The rule's linear fallback for corn under D22** (*rejected by the maintainer*, Q14). With the design's random effects corn's intercept rose and the log-damage form failed zero at zero on Miravis Neo alone (z 3.3 against 3.01). No smooth form passed, so the rule fell back to linear (17 realism violations), which over-predicted out of sample (C1, C3, C4 failed). The maintainer kept the log-damage form (`corn.FORM_CHOICE`). Record: PLAN Q14; pipeline-log, *The design's random effects*.

**The log response ratio** (*adopted for corn, white mold and soybean foliar; not for alfalfa*, D34 → D37). ln(T/C) with the same V₀ (exact at the unit's mean), compared on the proportion scale with the Jacobian (log minus proportion):

- corn +7.8 ± 14.4 and alfalfa −0.4 ± 2.8: ties;
- white mold +3.6 ± 1.6 (2.2 SE), resting mostly on the WI Hancock trials;
- soybean foliar +54 ± 48, and +6.5 ± 7.5 without the +134% Tallassee trial; it cuts the trial-residual skew from 3.2 to 1.1.

If adopted, the expected benefit needs the lognormal mean, e^{η + (xᵀCx + F²)/2} − 1, not e^B − 1. White mold waits on a leave-one-year-out comparison. Record: pipeline-log, 2026-12-17; `explore/log_ratio.py`.

*Decided under D35's rules (D37, 2026-12-17): adopted for corn and white mold, not for alfalfa.* The leave-one-year-out comparison with every fold refitted on both scales (`validate.py --compare-scales`):

| Crop | Gain, log − proportion | Validation | Jacobian ΔAIC | Verdict |
| --- | --- | --- | --- | --- |
| Corn | +9.8 ± 15.1 | fixes C3 | −14.7 | log |
| White mold | +4.0 ± 2.6 | both pass | −6.6 | log (leave-trial-out 2.2 SE) |
| Alfalfa | +1.1 ± 3.5 | fixes C3, adds C2 | +0.4 | proportion |
| Soybean foliar (2026-12-19) | +7.0 ± 12.9 | both fail C4 alone | −9.1 | log |

`roi.py` serves the log scale (`Form.scale`); the pipeline carries it (`prepare.on_scale`, `<crop>.SCALE`), and corn and white mold were republished on it on 2026-12-17 (section 3; pipeline-log, *D37 carried into the published files*).

**Earlier form-selection rules** (*superseded*, D17 → D19 → D20 → D28). D17 chose by leave-trial-out score, ties within 2 SE broken by ML AIC (added after corn's origin form tied while 14 AIC worse), then simplicity. D19 put in-sample calibration first; D20 put admissibility before calibration; D28 retired zero at zero as a gate but left it in `response.ADMISSIBILITY`; aligned on 2026-12-18 before the soybean foliar fit, so (3) is now reported in form selection too. Each change was made after seeing results and is recorded as such (review A, I3; review B, I5).

**Soybean foliar: pressure-free or linear in the disease prevented** (*rejected: the pressure-free headline withdrawn*, D34, D39). A first fit found the programs indistinguishable (about 4% ± 0.8) and the linear form better by AIC (15) but tied out of sample, with an intercept of 2.8% that fails zero at zero and a slope on about 13 heavy-disease trials of unsettled severity scales. The recommendation is a pressure-free headline with the linear form as challenger, compared by leave-one-year-out once F6 settles the scales. Record: the statistics ideas, *Follow-ups*. *Revised (D34, 2026-12-17, on 2022–2026 data, 98 trials):* the linear form calibrates (p 0.63) and passes leave-one-year-out (coverage 0.958 and 0.851, lowest-class bias −0.11 ± 1.14). The pressure-free form fails calibration (p 0.036) and under-predicts the high class by 3.9 ± 1.3 points out of sample. The pressure-free headline is withdrawn: linear is the baseline, with a concave (log-damage) term as challenger (intercept 1.52 against 2.08, leave-trial-out +2.5 ± 1.7). Record: `docs/plans/5-statistics-plan-review.md` §5.8; `explore/soybean_foliar_intercept.py`. *Then the fit* (2026-12-18, rules set before the run): `response.RULE` chose the log damage form (k = 10) over the linear one, tied out of sample (+4.3 ± 2.3) and 5.8 AIC better; adopted (section 6.4, D39).

### Moderators

**Year as a fixed moderator** (*rejected*, D17; random since D22). A grower cannot say what year is coming, so year was never eligible as a fixed term. The validation then found corn's years beyond the model, and D22 put year in as a random effect.

**Region × disease slope for corn** (*rejected; revisit on the 2026 trials*, Q7; DI37, C27). North 0.200 against South 0.052 per point of disease (ΔAIC −27.8), but a leave-trial-out gain of only 13.4 ± 12.9, against the extension view that fungicides pay under heavy southern rust, and possibly a rating-time artefact. With D22's site effect the South × slope term fell to −0.185 ± 0.260 (AIC 1.5 worse); D30's site slope likely absorbs it. A region or state input was declined (24 states, 12 with under 9 trials); if a term passes on the 2026 trials it would enter as an optional region input with partial pooling. Record: Q7; review B, I1; review C, R8.

**Disease as a moderator of the yield response** (*rejected*, D17, D26, D27). Disease on the intercept, or intercept and slope: ΔAIC +5.7 / +9.9, leave-trial-out −3.8 / −7.6. Retested on the mix covariate as D27 (3), the main fitted disease × the disease term: ΔAIC +3.7, −2.7 ± 2.4. The yield lost per point of disease is the same for every disease; disease enters through each program's control of it. Record: pipeline-log, *Disease-aware corn ROI*.

**Foliar timing** (*rejected*, D17). VT–R1 best by 0.5–1.5 points (ΔAIC −6), with no out-of-sample gain. See the single-timing fit below.

**Yield level** (*rejected*, D19). The log of the unit's mean yield, which the app could take from the grower: with unit-scale weights it explained nothing (corn −0.012 ± 0.017, ΔAIC +1.5); under equal weights it over-corrected the low class, and the check yield is partly the disease's own effect. Record: pipeline-log, *Calibration, weights and shape revisited*.

**Region, three levels or North/South, for corn and soybean foliar** (*rejected*, D34). The soybean foliar plan's South/Mid/North intercept shift, and corn's North/South split, were tested as intercept and intercept × disease term, with and without a state grouping:

- corn: ΔAIC +1.4 to +3.5, leave-trial-out negative;
- soybean foliar, pressure-free form with the North/South split: ΔAIC −5.0 but leave-trial-out +1.9 ± 2.9; with DI46's two odd southern trials out, the shift is +0.2 ± 2.2. In the fit (2026-12-18, analysis 4, partially pooled, leave-site-out): North/South's SD is 0; South/Mid/North gains +0.0 and is not material ($0.12);
- white mold: its states are all north-central, so region is undefined.

No region input (it would have been optional, as corn's disease is). Record: pipeline-log, 2026-12-17; `explore/state_region.py`.

**A linear year trend** (*rejected*, D34). On the intercept and the disease term, with year still random: no crop passes D17. Where the latest years miss, they sit above the model (corn 2024–25 +2.6 ± 1.0 points), so the model under-predicts there. Xyway LFR's at-planting control erodes over 2019–22 (log θ +0.29 ± 0.10 a year): to watch. Record: `explore/time_drift.py`.

**Other moderators** (*rejected*, D17). Corn trial type and data level; soybean state and year; alfalfa cut and year; soybean foliar state, irrigation, yield level (with and without its slope), the inoculation adjustment, main disease and year (its fit, 2026-12-18; section 6.4). None passed. Inoculation is under *Data and weighting*.

**D17's moderator rule** (*superseded*, D35 → the tiered rule, section 5.2). One bar served three questions:
- a grower-supplied moderator;
- a nuisance adjustment served at a reference level (inoculation);
- a design question.

Its arbiter, leave-trial-out, borrowed year and site effects for terms acting at those levels. Its conjunction with ML AIC on rows made it stricter than stated. On the 2026-12-17 export, the tiered rule's first run adopted corn's inoculation intercept as an adjustment, and nothing else (D37).

### Random structure

**A trial intercept only** (*superseded*, D14 → D22; L24). D14's only grouping was the trial. The leave-one-year-out validation found corn's year means beyond the model (χ² p 0.0015, intervals on the expected return 2–4× too narrow). D22 added the design's groupings (site-year, year, site, program × year); corn's year test then passed (p 0.34). Record: pipeline-log, *Validation: leave one year out*, *The design's random effects*.

**Trial × program intercept** (*rejected*, D14; L20). Its variance was 0, so a program's repeated rows in one trial need nothing beyond the trial intercept.

**An unstructured program covariance** (*rejected*). Corn's unstructured G sat at its boundary in the first fits (soybean's program slope variance was then 0, since estimated at 0.29 by REML); the published G is diagonal. Record: `pipeline/README.md` *Per crop* as it stood before the 2026-12-14 reorganisation (git history).

**Program × site** (*rejected for speed*, D22). Part of the design and REML 15 better for corn, but its 556 levels made each corn fit take 79 s instead of 14 s; the maintainer left it out.

**A site grouping for alfalfa** (*rejected*, D22). Alfalfa has 3 sites; REML put every trial-level difference on them. Groupings with under 5 levels are left out.

**Dropping groupings REML puts at zero** (*not done*, D23; review C, R1). It would select the structure on the data and break D22's one rule; the prior on the groupings' total SD handles unidentified groupings instead.

**Random disease slopes by trial, year, or trial and site, for corn** (*rejected in favour of the site slope*, D30). All beat the published structure on REML (trial −41.9, year −12.7, trial + site −49.8), and trial and trial + site gained more than 2 SE out of sample; only the site slope closed the CR2 gap by every clustering and passed the leave-one-year-out reliability (C3). Site + year, not tried then, was run on 2026-12-23: REML 9.1 better than the site slope, the same predictions, ranges a third to a half wider; adopted for the ranges (D46), published at corn's next publish. Record: the statistics ideas, *Followed up: random disease slopes by environment*; `explore/corn_slopes.py`.

**Random disease slopes for soybean white mold** (*rejected; revisit with more trials*, 2026-12-14). The site slope is not identified (10 sites; REML −0.2); the trial slope is (REML −8.3) but gains 4.8 ± 3.6, 1.3 SE, short of D17's bar. Record: the statistics ideas, *Follow-ups*.

**A site disease slope for soybean foliar** (*rejected*, 2026-12-18, a pre-registered challenger, `SITE_SLOPE_RULE`). REML puts its SD at 0; CR2 / model SE on the disease term without it is 1.18 by trial, 0.80 by site, 1.47 by year (3 df): no sign of missing structure. Record: pipeline-log, *Soybean foliar: the first fit*.

**Alfalfa's trial × cut grouping** (*rejected for the harvest event*, D32). A trial's cuts are the same plots in different weather. On the 2026-12-14 data it improved REML by 6.5 and passed calibration (p 0.128) and all five validation criteria, but steepened the defoliation slope and raised the thin high class by 2.3 points; it was parked to be decided with Q9's form. On the 2026-12-16 data it fitted about as well as the harvest event (REML 0.65 worse, leave-trial-out 0.4 worse, calibration p 0.036 against 0.022) but merges a trial's 30- and 40-day cuttings with one cut number, different plots on different days: the 40-day effect moved into the defoliation slope (0.91 → 1.47) and the high class rose by 3 points. Record: `docs/plans/3-alfalfa-refit.md`; `explore/alfalfa_structure.py`.

**State in the design's groupings, corn** (*rejected*, D35's R10 → D37). A state intercept, and a state slope beside or in place of D30's site slope, refitted per fold (`explore/state_design.py`, `STATE_RULE` set before the run). The intercept is at 0. The state slope takes the site slope's variance (REML 1.9 better; leave-one-year-out +0.2 ± 0.6 and −0.5 ± 0.7). None fixes C3 or C4. Record: pipeline-log, 2026-12-17 (*D35's first analyses*).

**A state grouping** (*rejected*, D34). From the soybean foliar plan (state / site / trial). REML puts the state variance at 0 for corn and white mold, where site was already 0. For soybean foliar it adds nothing (REML −0.01), and site does not go to 0 under our groupings. Corn's intercept SE is 1.58× too small by CR2 clustered by state (11 df): a diagnostic to watch. Record: `explore/state_region.py`.

**Student-t trial effects** (*diagnostic only*, D16 step 3). A Bayesian variant estimated ν ≈ 8 for corn and soybean, moving corn's chance by about 0.02. It stays in `bayes.md`; with several groupings it takes every mixing variable at the same quantile, exact only with one.

### Uncertainty and priors

**One field SD for every severity** (*superseded*, D21; review A, C1). The published field SD was constant, though corn's spread ran from about 0.016 in trials under 1% severity to 0.068 at 20% or more (0.042 used everywhere): the chance at no disease was overstated and at high disease too extreme. Every heterogeneity component now scales with exp(b · (log(1 + S) − z̄)), b by REML (REML 80–100 better for corn and soybean). Review A's alternative, one variance per pressure class, was not fitted. Record: pipeline-log, *The reviews' fixes*.

**Published uncertainty from REML** (*superseded*, D16 → D18). The first parameter files took coefficients and field SD from REML. Its boundary zeros (soybean's program slope SD and residual, alfalfa's program slope SD) understated the uncertainty; the Bayesian model, at first a comparison only, became the source of the published mean, covariance and field SD (D18), and D28 committed to it. Record: pipeline-log, *The Bayesian comparison*.

**A half-normal(0.1) prior per variance component** (*superseded*, D18 → D23; review C, R1). Sound with the trial grouping alone, but after D22 each grouping the data could not estimate kept a variance of its prior's size and they added: soybean's published field SD was 1.5–3.5× REML's, with year and site 48% of its field variance, and it moved with the prior's scale. Four variants were tried (one total over the groupings and residual, or over the groupings alone, each with a Dirichlet(1) or (0.5) split); the groupings-only total with Dirichlet(0.5) was chosen after seeing all four. Leaving corn on the old priors (its field SD fell 8–10%) was offered and declined (Q15a). Record: pipeline-log, *The prior on the groupings' total SD*.

### The chance to break even

**A Student-t closed form** (*not pursued*, Q8e; D9). Where the field SD is uncertain the posterior predictive is a scale mixture of normals: soybean's normal-tail chance was off by up to 0.034 near the middle and chances under 5% about 2.5-fold too small. A t matched to the mixture would close most of that; the gain was judged too small for another form in the API. Record: pipeline-log, *The Bayesian comparison*.

**A skewed field deviation (shifted lognormal)** (*deferred to the 2026 trials*, D25; review C, R3). Corn's trial deviations are right-skewed (41% of trials above their line), so the normal tail overstates middle-range chances (0.50 would be about 0.41). The challenger is frozen (shape s = 0.44, profile 95% 0.25–0.65), to be adopted if its Brier score beats the normal tail on the 2026 trials. Not adopted now: measured on the years it would be judged on, it closes about a fifth of the back-test gap and would need wording the app lacks. C4 (the low classes' chance) still fails and is attributed to this.

### Inputs and pressure classes

**A continuous severity slider** (*superseded in the app*, D16). Replaced by a few disease-pressure classes a grower picks from experience or the outlook; the API keeps a continuous severity, both from one fit. Classes by what a grower can observe at spray time, and an "unsure" option averaging over classes (review B, C3), were raised as product questions (Q12); D21 kept the classes, with the Crop Risk Tool mapping as the future route.

**A class at one representative severity** (*superseded*, D17 → D21; review A, I5; review B, C3). D17 evaluated each class at its trials' mean non-treated severity. The answer moved within a class (corn moderate: 3, 9 or 11 programs pay at 5%, the median and the mean), and soybean's moderate-or-high class sat at the DIX 40 cap against a median of 31.6. A class is now a mixture over its trials' severities, its median the mark on the axis.

**The RFQ input** (*superseded*, D24). Removed with alfalfa's RFQ term (below).

**The legacy yield input and soybean's default yield** (*superseded*, Q8b, Q8f; L32, L33). "Absent any disease pressure" overstated the gain by the non-treated loss: relabelled as the yield without a fungicide. Soybean's default 40 bu/acre sat below the trials: now 55.

### Alfalfa

**The RFQ term** (*superseded*, D24; L31; review C, R6). The legacy model's (θ_RFQ − 1)·RFQ: fungicide changes RFQ by under 1% (θ_RFQ about 1.007, τ = 0), so the term was a coefficient (0.005 ± 0.034) times almost nothing, swinging between folds (0.26 without 2016) and raising the intercept's SE from 2.3 to 5.5 points. Dropped; the fit with it is a sensitivity fit.

**A severity level beside the defoliation term, 1 − exp(−S/k)** (*rejected*, Q9, D32). On the 2026-12-13 data the admissibility rule would have chosen it at k = 20 (calibration p 0.056 against the linear form's 0.020), with no likelihood gain (ΔAIC +3.7), a worse leave-trial-out score and k at its grid's edge; alfalfa stayed linear by override. On the 2026-12-16 data no k on the grid is admissible under D22's structure (the level comes out negative, so the benefit falls as defoliation rises from 0); where it is admissible (with trial × cut or the harvest event) it is convex or flat (level −5.3 ± 6.4, −0.4 ± 7.5), no better calibrated, and leaving out 2015 Arlington 2 moved its high class by up to 64 points. No admissible form calibrates; the step forms that come closer cannot be carried by the API. Record: `docs/plans/3-alfalfa-refit.md`.

**Letting in the rows without RFQ** (*open*, Q16). 44 rows of two trials (48 of three before the copied "2014 Arlington 2" was dropped, DI49), left out while the model had an RFQ term and still out (`alfalfa.REQUIRE_RFQ`): they average +9.8% against +2.2%, may share check plots, and lower the expected net by $2–7; no program pays either way. Waits on the trial team (A8).

### Publication gates

**Gates D28 retired to diagnostics** (*superseded*, D28). Four comparisons once refused a publish: the posterior within 0.5 REML SE of each coefficient (D18; overridden for corn at z −0.60 and soybean at +0.51 before D23 made both unnecessary), the field SD within max(30%, 0.5 points) of REML's (D23; set after seeing results), zero benefit at zero disease at a family-wise 95% (D20; loosened from per-program after corn's z of 2.2–2.6, Q10), and bounded by the data (D20). None had a basis beyond a judgement made when the Bayesian model was new or after seeing results, and where the posterior and REML part it is usually REML's boundary variance, the reason for the Bayesian model. All are now `info` checks; `--allow-disagreement` and `--allow-field-sd` are gone. The equivalence bound or zero-centred prior on the intercept proposed for zero at zero (review A, I2; review B, I2) was not adopted.

**Publishing every fitted soybean program** (*superseded*, D21; review B, C1). Cobra @ R1 ranked second at heavy white mold with a 0.86 chance while its own heavy-mold trials averaged −0.05%. Programs now publish only with 5 or more trials at DIX 20 or above (set after seeing review B's counts); 11 of 15 publish. Review B's other option, one pooled bloom-timed response, was not taken.

### The 2009–2016 white mold trials

**In the white mold fit** (*not included, the maintainer's decision; revisit with S15*, D34; DI53). They add 198 rows from 21 trials. Alone they give β₁ = 0.73 ± 0.25, Willbur et al. 2019's 0.71, against 1.45 for 2017+: heavier disease for the same benefit. An era term on the slope (−0.77 ± 0.27, ΔAIC −5.9, leave-trial-out +2.4 ± 3.5) fails D17. Trained on all years, prediction of 2017+ gets worse (moderate-or-high bias +2.8 against +1.4 points, 80% coverage 0.78 against 0.87), and C5 fails. θ for current products agrees across the eras (ratio 0.97). Kept out by `soybean.FIRST_YEAR`. Record: pipeline-log, 2026-12-17; `explore/soybean_older.py`.

### Diagnostics borrowed from the silage meta-analysis

From a graduate student's corn silage meta-analysis, tried 2026-12-14 as exploratory scripts in `pipeline/fit/explore/`; none is a gate (D28). Record: the statistics ideas, *Results*.

**SIMEX for measurement error in the check severity** (*diagnostic only*, D34). From the soybean foliar plan. The check severity's reliability is 0.95–0.99. On the covariate the API evaluates, the correction moves the disease slope by 0.02–0.30 REML SE and the intercept by at most 0.06 SE. The plan's large correction applies to the observed covariate we stopped using (D21). Record: `explore/simex.py`.

**CR2 cluster-robust SEs** (*diagnostic only; led to D30*). A Python port matching clubSandwich to 1e-8. Corn's intercepts held, but its disease slope's model SE was 1.56× too small by trial (about 2× by year and site), which led to the random slope by site.

**t-based inference for β** (*diagnostic only*). Satterthwaite df beside the normal intervals in `robust.md`; with 7 years the year-clustered df are about 5. No published interval changed.

**Profile likelihoods and multilevel I²** (*diagnostic only*). Corn identifies trial, year, site, the residual and b; soybean only the residual and b; alfalfa's groupings trade off. Where a component is flat the priors set its posterior, as D23 expected.

**A single-timing fit** (*diagnostic only*). Corn with foliar rows at VT–R1 only (1221 of 1669 rows): Spearman 0.97–0.98 with the pooled ranking, no program beyond 0.44 SE. Program differences are not mainly timing differences.

### Computation

**Simulation in the API** (*rejected*, D9). Every interval and chance is closed form; MCMC runs only in the pipeline, seeded.

**The ROI in the browser** (*not pursued*, `docs/history/handoffs.md`, session 11). Discussed after the deploy; the server stays the one implementation unless latency calls for it (warm calls about 0.1 s, a cold start 2.4 s).

**A Bayesian refit per validation fold** (*not built*; review C, R7). The validation scores each fold's REML fit and, since review C, repeats every score with the published field SD; refitting the posterior per held-out year stays the fuller test.

### Proposed, not tried

Raised by the reviews or the plans and not taken up, listed so they are not mistaken for tried and rejected: θ estimated jointly with yield in the Bayesian model (review A, C2); model averaging over admissible forms or integrating over the forms' constants (review A, I3); calibration on leave-trial-out rather than in-sample predictions (review A, I4); the benefit in bu/acre rather than in proportion (review A, I4); literature-informed priors (D16 step 3); chances shown in words rather than numbers (reviews A and B).
