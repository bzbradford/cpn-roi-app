# Statistics ideas from the silage meta-analysis (parked 2026-12-14)

A graduate student's corn silage fungicide meta-analysis (R: lme4, metafor, clubSandwich; a copy of its code is in the gitignored `tmp/`) uses the same core model as our pipeline. It is a two-stage meta-analysis: per-trial means and residual SD, then `rma.mv` by REML with the shared-check covariance and random effects environment > trial > comparison. Comparing the two turned up a few practices worth adopting here. This note collects them so they can be picked up later. The first try at ideas 1–5 is under *Results*.

None of these is a gate. In D28's terms, each would be a diagnostic or a sensitivity fit unless it shows that a published number is wrong.

## Ideas to borrow

### 1. Cluster-robust SEs (CR2) as a diagnostic

**What:** report CR2 cluster-robust SEs for β beside the model-based ones in each crop's report and in publish.md. Cluster them by year and, separately, by site. Use clubSandwich's small-sample correction (Pustejovsky & Tipton 2018), and the HTZ Wald test for any multi-coefficient test.

**Why:** robust variance estimation checks whether the random-effects structure carries the dependence in the data. Before D22, the leave-one-year-out validation found intervals that left out the year (2–4× too narrow for corn). A CR2-by-year column would have shown this cheaply, in every fit. Since D22 it should mostly agree with the model-based SEs. Where it doesn't, that points at a grouping the model misses.

**How:**
- R stays a test oracle, so it needs a Python port. CR2 is a small amount of linear algebra on the GLS fit `meta.py` already has: the bias-reduced adjustment matrices per cluster, and Satterthwaite df.
- Check the port against clubSandwich on the metafor oracle fixtures (`fit/oracle/metafor_fixture.R`).
- Corn has about 7 years. CR2 is designed for that few clusters, but the df will be small, so report them.

### 2. t-based inference for β in the thin crops

**What:** compare β intervals and tests on t with containment df (metafor's `dfs = "contain"`) against the normal ones we use now.

**Why:** soybean has 25 trials and alfalfa 13. θ already gets a t widening (`theta.SMALL_SAMPLE`); the yield coefficients don't. This matters most for reporting. The chance to break even is the Bayesian predictive, so it already carries the variance components' uncertainty.

### 3. Block-adjusted means in ingest

**What:** where a unit is unbalanced (missing plots across reps), use the treatment means adjusted for blocks from `value ~ treatment + rep`, not arithmetic means. The model already fits this to get the MSE.

**First step:** count how many units, and which rows, are unbalanced in each crop. If it's a handful, record that and stop. Otherwise refit with adjusted means as a sensitivity fit.

### 4. Profile likelihoods and multilevel I²

**What:** two descriptive additions to the report:
- the profile REML likelihood of each variance component, which shows whether it is identified;
- the multilevel I² (Nakagawa & Santos 2012): the share of total variance at each grouping, against the sampling variance.

**Why:** both are cheap and easier for an outside reader to interpret than our components table. The Bayesian comparison and boundary reporting already cover most of the substance. Low priority; it may fit best in the methods document (PLAN.md, "Streamline the paper trail").

### 5. A single-timing sensitivity fit

**What:** refit corn with foliar programs restricted to one timing group (VT–R1), and compare the program ranking with the pooled fit.

**Why:** the silage analysis did this (R1 only) to show product differences aren't timing differences. We test timing as a moderator (no out-of-sample gain), but "same programs, one timing, same ranking" is easier to explain to growers and reviewers.

## Results (2026-12-14, first try)

Each idea was tried as an exploratory script in `pipeline/fit/explore/`. Each writes `pipeline/build/<crop>/<name>.md` and `.json`. Nothing on the pipeline's path or in `params/` changed. All of this is REML; the published numbers are the Bayesian posterior's.

### 1–2. CR2 and t df

`explore/robust.py`; report `robust.md`. The CR2 port matches clubSandwich 0.7.1 on `rma.mv` fits to 1e-8. The fixture comes from `oracle/clubsandwich_fixture.R`; run it with `OPENBLAS_NUM_THREADS=1`. The test is `tests/test_fit_robust.py`. For crossed groupings, which clubSandwich refuses, the code is checked against the dense formulas.

The table gives CR2 SE / model SE, with the Satterthwaite df after the comma:

| Corn | by trial (214) | by year (7) | by site (53) |
| --- | --- | --- | --- |
| intercept | 0.92, df 64 | 0.98, df 5 | 1.16, df 20 |
| disease slope | **1.56**, df 42 | 2.11, df 4.8 | 2.36, df 11 |
| high class, fixed part | 1.26 | 1.59 | 1.90 |

- **Corn's intercepts hold**, so D22's groupings carry the year and site dependence in the level of benefit.
- **Corn's disease slope is under-covered.** The trial-clustered ratio of 1.6 rests on 214 clusters and is the firm result. The year and site ratios are suggestive only.
- **A likely cause:** the response per point of disease varies by environment, but the model lets the slope vary only by program, and that variance is at 0. The profile below allows a program slope SD up to 0.16. There is no trial, site or year random slope.
- **Effect on the app:** the high class's intervals are affected (1.3–1.9×); the none-or-trace and low classes are not (0.85–1.13).
- **Possibly linked** to corn's validation failing C3 and C4 (overconfident chances in the middle of the range). Not tested.
- **Soybean** points the same way (slope 1.3 by trial, 1.6 by year, df 4–9): suggestive only. **Alfalfa** has too few clusters (3 sites, df ≈ 1–2) to say anything.

**Followed up: random disease slopes by environment** (`explore/corn_slopes.py`; report `build/corn/slopes.md`).

The tooling behind it:
- `meta.fit_meta` takes `slopes`: an independent random slope on a fixed column per level of a grouping. It is checked against metafor (a second GEN term with phi = 0, `tests/test_fit_meta.py`).
- `published.Spec.slopes` passes them through. Its default is empty, so nothing published changes.
- `validate.py` carries them in the held-out predictive: new levels, like the intercepts.
- The slopes are not scaled by the heterogeneity's severity function; the disease term already grows with severity.

Results, REML on corn, against the published structure:

| Corn | Δ −2 log RL (p) | slope SD | disease slope | LOTO gain | CR2/model, slope (trial / year / site) | LOYO |
| --- | --- | --- | --- | --- | --- | --- |
| published | | | 0.801 ± 0.099 | | 1.56 / 2.11 / 2.36 | fails C3, C4 |
| trial slope | −41.9 (5e-11) | 0.74 | 0.794 ± 0.127 | +20.0 ± 7.2 | 1.02 / 1.75 / 1.48 | fails C3, C4 |
| site slope | −36.1 (9e-10) | 0.59 | 0.728 ± 0.154 | +18.4 ± 8.8 | 0.98 / 1.27 / 1.11 | **fails C4 only** |
| year slope | −12.7 (2e-4) | 0.45 | 0.861 ± 0.198 | +5.1 ± 4.9 | 0.75 / 1.10 / 1.27 | fails C3, C4 |
| trial + site slopes | −49.8 (5e-12) | 0.57 + 0.48 | 0.747 ± 0.153 | +26.0 ± 8.6 | 0.90 / 1.34 / 1.09 | fails C3, C4 |

- **The response per point of disease varies by environment, and strongly.** The trial slope's SD (0.74) is about the size of the mean slope (0.79). Every variant beats the published structure on REML. The trial, site and trial + site variants also beat it on the leave-trial-out score by more than 2 SE, which would pass the moderator rule's out-of-sample bar (D17).
- **The site slope closes the CR2 gap best** (1.0–1.3 by every clustering). It is also the only variant whose leave-one-year-out reliability passes C3: no bin is missed; rows given a chance of 0.7–0.8 paid 0.58, against 0.52 published.
- **It probably absorbs Q7's region × slope finding.** Some places gain more per point of disease than others: the disease, its timing against grain fill, when severity was rated.
- **What a grower sees:**
  - At high pressure the field SD hardly changes in total (6.5 → 6.3–6.4 points), but more of it now depends on the program's disease term.
  - The slope's SE grows by 30–55%, which widens the intervals on the expected benefit at moderate and high pressure.
  - The mean slope falls a little with the site slope (0.80 → 0.73).
- **C4 still fails in every variant.** The published chance in the none-or-trace and low classes is 0.11–0.19 above the implied one. There the disease term is small, so slopes can't help: that failure is about the level near zero disease (D25's skew), not the slope.

**Adopted as D30 (2026-12-14):** the site slope, published in corn `2026-12-14-25c71e7`. The leave-one-year-out validation on the published file passes C3 and still fails C4 (`pipeline/README.md`, *Corn's disease slope by site*). The steps it took, for the record:

**To adopt a slope:**
- Add it to the Bayesian model (`bayes.py`).
- Have the publish step write its variance.
- Extend the parameter file and `cpn_roi.roi`: Var adds σ²_slope · x², where x is the program's disease term at the inputs, so it depends on θ.
- Republish corn, then rerun the validation on the posterior.
- Decide whether soybean gets one too: its CR2 leaned the same way, but there are 25 trials.

### 3. Block-adjusted means

`explore/adjusted_means.py`; report `adjusted_means.md`.

- **Unbalanced rows:** 177 of corn's 1669 fit rows, 2 of soybean's 157, and 9 of alfalfa's 258 (cut 1 only).
- **Size of the change:** under 1% of fit rows move by more than half a sampling SD, and none by more than 1 SD. There is no systematic direction (corn −0.06 points over all rows).
- **Refits:** corn's class predictions move by ≤ 0.06 points and soybean's by ≤ 0.1 SE.
- **Verdict:** it doesn't matter for the published fits, so keep arithmetic means. One unit is a real case: 2021_AR_Jefferson_3's check is missing its highest-yielding rep, which overstates that unit's benefits by 7–8 points.
- **If ingest ever switches:** take the sampling variance from the adjusted means' covariance too.

**A side finding: alfalfa's random structure is fragile.** Adjusting two rows flips the variance split. On arithmetic means it is trial 0, site-year 0.040, year 0.018; on adjusted means it is trial 0.031, site-year 0, year 0. REML moves by only 0.2, and every program's class prediction falls 1.3–3.2 points (up to 0.9 SE). This is consistent with the profiles below.

### 4. Profile likelihoods and multilevel I²

`explore/profiles.py`; report `profiles.md` and `.png`. The test is `tests/test_explore_profiles.py`.

- **Corn** identifies trial, year and site, the residual and the heterogeneity's severity slope b. Site-year, program × year and the program intercept SD are weak. The program slope SD is 0 by REML, with a profile interval of [0, 0.16].
- **Soybean** identifies only the residual and b. Every grouping and both program SDs are flat, with 0 inside their intervals.
- **Alfalfa** identifies only the program intercept SD. Trial, site-year and year trade off against each other; b's interval includes 0 (p 0.16).
- **Posterior vs profile:** where a component is identified, the posterior intervals match the profile intervals closely. Where it is flat, the priors set them, as D23 expected.
- **Multilevel I² by class** (heterogeneity's share of the variance), following from D21's b > 0:

  | Crop | none or trace | low | moderate | high |
  | --- | --- | --- | --- | --- |
  | Corn | 16% | 31% | 58% | 83% |
  | Soybean | 3% | 49% | 91% (moderate or high) | |

- **`MetaFit.heterogeneity_share` understates I²** (corn 0.21, against 0.51 with the typical sampling variance from the P matrix). It uses the mean V₀, which the noisy rows dominate.

### 5. Corn at one timing

`explore/corn_timing.py`; report `timing.md`. Foliar rows were restricted to VT–R1 and the at-planting rows kept: 1221 of the 1669 rows.

- **The ranking holds:** Spearman 0.97 at moderate pressure and 0.98 at high. No program moves by more than 0.44 of its SE, and none changes sign in expected net at the defaults.
- **The fit barely moves:** slope 0.80 → 0.79, and the field SD is about the same.
- **The programs with the least VT–R1 data** (Quilt Xcel, Lucento, Delaro) move by ≤ 0.3 SE.
- **Limits:**
  - The subset shares 73% of its rows with the full fit.
  - θ by disease was not refitted on VT–R1 alone. A pooled-ratio check moves θ by ≤ 0.04.
- **Verdict:** program differences are not mainly timing differences. That rules out a large timing confound, not a small one.

## Ideas we already apply that the silage analysis lacks

These have been shared with the student. They are recorded here so the comparison stands on its own when we reach the silage data:

- **Moderated variances** (`prepare.moderation`): no trial's weight rests on a near-zero, few-df residual SD.
- **Weights not computed from the estimate**: the log ratio's variance is evaluated at the unit's mean, not each pair's own means (D19).
- **Offset log ratio for disease** (`fit/efficacy.py`): the pairs where the treatment worked best are not dropped. Geary's test applied to the treated arm drops them.
- **Plot exclusions as recorded decisions** (DI#), not automatic studentized-residual removal.
- **Boundary components kept**, not the random structure simplified when it won't fit.
- **Partial pooling of programs, joint models across diseases, and LOYO validation.**

## The silage data (later)

We want silage in the ROI app eventually. Two possible uses:

- **A silage crop**: yield and quality responses as a new parameter file.
- **More trials for corn's efficacy fit**: control of a disease shouldn't depend on whether the crop goes to grain or silage. The silage trials rate tar spot, northern corn leaf blight and others in Wisconsin and Michigan (2017–2026), where corn's cells are thin.

**Constraint:** the student is working through this analysis herself, and it is to become her publication. We don't use her data, results or code in the pipeline, and we don't push our methods into her analysis, until she and the project lead agree on timing. That means after her analysis is settled, or once she is ready to publish. When we do use her data, she is credited as she and the project lead agree (CLAUDE.md, "Roles by default, names by choice").

**When that time comes:**
- The data come in through `trial-data/` like any other system: the one-workbook-per-trial template, curation and export. Her compiled workbook is not read directly.
- Check her stage-1 choices against our ingest rules before reusing any of them: the control groups (hybrid × seeding rate × N rate, our unit), the Michigan harvest-date filter (the ~65% moisture harvest only), and the pooled Tarspotter plots.
- One Wisconsin site holds about half the trials: the `ONE_SITE_SHARE` caution may apply to a silage crop.

## Follow-ups (2026-12-14, after D30)

Both are exploratory scripts. Their reports are in `pipeline/build/`, which is not committed, so the numbers are summarised here.

### Soybean (`explore/soybean_slopes.py`, `explore/soybean_foliar.py`)

**White mold: no slope.** The published structure reproduces fit.json.

| Variant | REML Δ | Slope SD [profile 95%] | Leave-trial-out gain |
| --- | --- | --- | --- |
| Site slope (D30's) | −0.2 | 0.34 [0, 2.5] | −0.1 ± 0.8 |
| Trial slope | −8.3 (p 0.002) | 1.14 [0.56, 2.10] | +4.8 ± 3.6 |
| Year slope | −4.2 | | +1.5 ± 3.1 |

- The site slope is not identified: there are only 10 sites.
- The trial slope is identified and closes the CR2 gap, but its gain is 1.3 SE, short of D17's 2 SE. With 25 trials it mostly re-expresses D21's variance that grows with severity.
- Every variant passes the leave-one-year-out validation.
- Revisit when more white mold trials come in.

**Foliar (Q17), a first fit.**

The rows, built in the script with ingest's own functions:
- 853 rows from 90 trials; mean gain 3.74%, three in four trials positive. No year or program × year grouping: there are only four years.
- D14's minimum publishes 12 programs: the eleven 2022–24 protocol programs and Aproach Prima.
- Every program shrinks to about 4% ± 0.8: the programs are indistinguishable.

The forms, on the 76 rated trials:
- **Pressure-free:** 4.5 ± 0.9%, field SD about 4%; calibrated (p 0.63).
- **Linear in the disease prevented:** the better fit (ML AIC 15 lower). Its leave-trial-out gain is a tie (8.3 ± 4.6), it is calibrated (p 0.50), and its slope is 0.27 ± 0.08. But its intercept is 2.8% at no disease, so zero at zero fails. Its slope rests on about 13 heavy-disease trials and on unsettled severity scales: the main disease is frogeye in 33 trials, brown spot in 28, Cercospora in 13, and five trials look off-scale.
- **A site slope:** not identified (SD 0).
- **Moderators:** neither irrigation nor the main disease passes.

The recommendation for Q17:
- A crop of its own, headlined by the pressure-free estimate, saying plainly that the trials showed little link to rated disease.
- The linear form kept as a challenger until F6 settles one severity scale per disease. Then compare the two by the leave-one-year-out validation (which needs this system's ingest and validate paths).

### Alfalfa's random structure (`explore/alfalfa_structure.py`)

*Superseded on the 2026-12-16 data by `docs/plans/20261216-alfalfa-refit.md` (forms × structures, and the harvest-event grouping). What follows is the 2026-12-14 result on the earlier data.*

**Why the split moves.** Trial, site-year and year differ in only a few cases: three Arlington site-years hold more than one trial, and 2014 holds two Waupaca trials. The class predictions rest on the 3 trials with a labelled cutting interval, two of which share a site-year with unlabelled trials. So whether the variance sits on trial or on site-year moves the labelled level by 1.3–3.2 points.

**The candidate: add a trial × cut grouping** (35 levels: a trial's cuts are the same plots, harvested under different weather and disease). It is the only change that improves every check that matters for the app:

| Check | Published | With trial × cut |
| --- | --- | --- |
| REML | | 6.5 better for one parameter (boundary p ≈ 0.005) |
| Leave-trial-out | | +2.4 ± 1.5 |
| Calibration | fails (p 0.020) | passes (p 0.128) |
| Two-row stability (REML) | moves up to 3.16 points | moves up to 0.72 |
| Validation | fails C3 and C5 | **passes all five** (on knife edges: C5 p 0.066, from 2014's 4 rows) |

- **The cost is in the high class (4 environments):**
  - the defoliation slope steepens from 0.87 to 1.34;
  - the high class's prediction rises about 2.3 points;
  - its field SD goes from 7.5 to 8.9 (posterior 8.0 to 10.0);
  - its in-sample gap worsens from −6.1 to −8.0 points.

  That is the linear form's extrapolation, so decide the grouping together with Q9 (the form).
- **The posterior is not fragile.** The Dirichlet split spreads the variance over the three groupings, so the two adjusted rows move the published posterior's predictions by at most 0.56 points. The case for the change is calibration and the design, not rescuing the published file.
- **No program pays in any class either way.**
- **Chosen after seeing results:** the "published + trial × cut" variant was added after the first results.
