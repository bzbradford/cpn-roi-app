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

**Next:** a sensitivity fit with a random disease slope by trial, then by site (needs `meta.py` to take random slopes on groupings, not just on programs). Then check whether it closes the CR2 gap and improves C3 and C4 in the LOYO validation.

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
