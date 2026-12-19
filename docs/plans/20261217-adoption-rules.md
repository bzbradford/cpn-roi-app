# Adoption rules: implementing D35 (plan, 2026-12-17)

**Status:** decided (D35). Session 20 (2026-12-17) did packages 0–5 and the first three analyses of package 6, and added the log scale to `roi.py`:
- **Package 0:** D36.
- **Packages 1–4:** `response.TIERED_RULE`, `validate.compare_runs`, the power tables, the held-out calibration.
- **Package 5:** `docs/plans/20261217-shared-definitions.md`.
- **Package 6, analyses 1–3:** D37.

Session 21 (2026-12-17) added the pipeline's scale flag, refitted and republished corn and white mold (log scale; corn's inoculation adjustment), and settled Q19 and Q20 (the calibration floor: each crop's materiality threshold over its default revenue, `response.calibration_floor`). Analysis 8 ran for white mold.

**Left** (as of 2026-12-18):
- package 6, analysis 4: soybean foliar leave-site-out (with its fit, `docs/plans/20261218-soybean-foliar-crop.md` phase 2) and corn's calibration by region × class (region as a pooled moderator is in corn's report: not adopted);
- analysis 5, forward-chaining for corn;
- ~~analysis 6~~ done 2026-12-18: inconclusive on both measures (net slope −0.05 and −0.08, 95% intervals ±0.19 and ±0.25 by CR2 over states); θ stays constant (pipeline-log);
- ~~analysis 7~~ done 2026-12-18: the published concentration 0.5 stays (no challenger gains 2 paired SE in any crop; served numbers move by at most $2.13); pipeline-log;
- analysis 8 for soybean foliar, with its fit.

Read it with:
- `docs/plans/20261217-statistics-plan-review.md` §11 (the objections) and §12 (the proposals R1–R10, with the reasons and risks);
- `docs/methods.md` §5.2 (form selection and the moderator rule), §7.3 (gates), §9 (calibration, realism, validation);
- D17, D19, D20, D22, D23, D25, D28, D30 and D34 in `docs/decisions.md`.

**Readers:** the next session (a Claude Code session or a person) working in this repo.

## The decision (D35)

The maintainer adopted the review's recommendations:

| # | Proposal | Status |
| --- | --- | --- |
| R1 | A tiered rule by kind of change: adjustment terms, grower-supplied moderators, forms/scales/covariate definitions | Adopt |
| R2 | The arbiter matches the term's level (leave-one-year-out, leave-site-out, leave-trial-out) | Adopt |
| R3 | A symmetric challenger-against-incumbent comparison | Adopt |
| R4 | Materiality in every comparison | Adopt |
| R5 | Calibration reported on leave-one-year-out predictions now; the floor in $/acre per crop, decided before the next refit | Adopt in two steps |
| R6 | AICc with n = trials for moderators | Adopt |
| R7 | Per-crop power statements beside every "not adopted" | Adopt |
| R8 | Pre-register the 2026 corn tests before the 2026 corn export is opened | Adopt, **first** |
| R9 | Stacking for close calls | Deferred |
| R10 | State in the design groupings | Test first (work package 6), then decide |

Also adopted: a written shared-definitions agreement with the statistics plan's authors (thesis against production, review §8 and §12).

## Constraints

- **Rules are set before the data they judge.** Write each rule's code, constants and docstring, and commit them, *before* running the analyses in work package 6 that the rule will decide. Record in each result whether it was set before or after the result was seen. This discipline is what makes the rules defensible, as in D25.
- **One implementation.** Rules live in `pipeline/fit/response.py` (forms and moderators) and `pipeline/validate.py` (validation), with constants named and pinned by tests (`tests/test_validate.py` pins `CRITERIA`, as an example). The exploratory scripts in `pipeline/fit/explore/` stay exploratory.
- **No change to a published number without a refit and publish** from a clean commit (`pipeline/README.md`). If a rule change would alter a published crop's model (inoculation as an adjustment term, R1a; state, R10), refit and republish that crop, then run `bin/types`.
- **The 2026 corn export must not be opened before R8 is committed.** Check `trial-data/exports/corn-foliar/` and `pipeline/data/corn-foliar/` for 2026 trials first. On 2026-12-17 corn ran 2019–2025.
- Stay on a branch. The session-19 branch `session-19-plan-review` may need merging to `main` first (ask the maintainer).

## Work packages, in order

### 0. Pre-register the 2026 corn tests (R8)

A decision record (D36), written like D25, set before any 2026 corn row is seen. For each test it states:
- the model it changes;
- the exact comparison: rows, folds, metric;
- the decision rule under the tiered rule (R1);
- what is adopted if it passes.

| Test | What it compares |
| --- | --- |
| The log response ratio | Against the proportional benefit (review §4.5): the frozen 2019–2025 model on both scales predicting 2026, scored on C1–C5 and the log score with the Jacobian |
| Region | The plan's three levels and North/South, as a partially pooled moderator (R1b), scored leave-site-out and on 2026 |
| θ(S) | The smooth form only, against constant θ, under the form rule |
| State | State intercepts and state slopes against D30's site slope (R10), on C4 especially |
| Inoculation | As an adjustment term served at natural infection (R1a) |
| Forward-chaining | Trained on years up to 2025, predicting 2026 by class: corn's 2024–25 under-prediction |
| D25's skew test | Already registered: keep it, and say how it combines with the log-scale test (the log scale also changes the tail) |

Commit D36 before anything else.

### 1. The tiered rule (R1), with AICc (R6) and materiality (R4)

In `pipeline/fit/response.py`:

- **Kinds of change.** Give each change a kind, with its own rule:
  - `adjustment`: served at a reference level (inoculation, an era term, alfalfa's unlabelled interval). Adopted on the estimate (|z| > 2) and materiality.
  - `moderator`: a grower supplies it. Adopted on a paired predictive gain ≥ 2 SE at the term's level (R2) and materiality, fitted with partial pooling. A region is a random intercept with shrinkage, not fixed indicators: `meta.fit_meta` takes groupings, and the API serves a level's BLUP or the pooled answer.
  - `form`: forms, scales and covariate definitions. Decided by `RULE` as it stands.

  Today `MODERATOR_RULE` and `moderators()` serve both adjustments and moderators, and `corn.INOCULATION_RULE` handles inoculation its own way. Unify these.
- **AICc with n = trials** (R6) for moderators and adjustments, beside the row-level ML AIC (kept in reports). AIC stays a tie-break inside `RULE`; decide whether `RULE` also moves to AICc, and record which.
- **Materiality** (R4), a function used by every comparison. Through the API's own evaluation (`cpn_roi.service.calculate` on a candidate parameter file, or `published.fit` plus `roi.terms`), it reports:
  - the change in expected net $/acre by class at the defaults;
  - the change in each chance;
  - the share of a grid (severity × the classes × the price and yield presets) where "pays or not" or the top-ranked program flips.

  The materiality threshold is per crop in $/acre, as a constant set in this package (proposal: the larger of $2/acre and 10% of the median default program cost). Record it in D35's outcome.

### 2. The arbiter by level (R2)

`response.loto(fit, trial=labels)` already takes any grouping of the rows: pass site labels for leave-site-out, year labels for leave-year-out. It holds the variance components fixed and is exact for the Gaussian model given them.

Add a helper that scores a term at its level:
- year-level terms → leave-year-out;
- site-, state- and region-level terms → leave-site-out (or leave-state-out);
- trial-level terms and forms → leave-trial-out, as now.

Each paired against the incumbent, with the number of folds and the SE. Note in the docstring that leave-site-out still borrows year effects, and vice versa. For a full refit per fold, `validate.run_crop` is the model.

### 3. The symmetric comparison (R3)

A report section, and a function in `response.py` or `validate.py`, that scores challenger and incumbent on the same folds:
- leave-trial-out, or the level's arbiter;
- leave-one-year-out with C1–C5 for both;
- the incumbent's own failures and overrides listed beside the challenger's (Q14's form choice, alfalfa's calibration override, corn's C3 and C4).

A challenger that fixes an incumbent failure gets the credit in the report; whether that alone can adopt it is part of this package's rule text. Wire it into the fit reports (`report.md`), where the moderator and form tables are written now (`pipeline/fit/report.py`, each crop's `run()`).

### 4. Power statements (R7) and calibration on held-out predictions (R5, reporting)

- **Power.** Beside every "not adopted", print the smallest effect the test could detect:
  - for a paired leave-trial-out comparison, about 2.8 × the paired SE for 80% power at the 2-SE bar;
  - for a class gap, 2.8 × the class SE;
  - for a fixed term, 2.8 × its SE on the term's scale.

  Add a crop-level summary to each `report.md`.
- **Calibration on leave-one-year-out predictions:** the same class table as `response.calibration`, computed from `validate.py`'s held-out predictions, reported in `validation.md`. Not a gate.
- **The calibration floor in $/acre (R5, second step).** Propose the per-crop floors (e.g. half of the materiality threshold, or a fraction of a typical program's cost, converted at the default yield and price). The maintainer decides them before the next refit of any crop; then change `CALIBRATION_MIN` to per-crop values and record it.

### 5. The shared-definitions agreement (thesis against production)

A short document for the plan's authors, `docs/plans/<date>-shared-definitions.md`, written for them. It covers:
- the export version and checksum;
- the screening rules, including a rule for trials dominated by a disease outside the measure (Tallassee, DI46);
- the disease measure: main disease or FLS + SBS, which moves α by about 0.4 points;
- the pressure-class cut points;
- θ's scale (median or mean) and the response scale;
- that grower-facing numbers come from the calculator or are labelled as a different estimand, with a reconciliation table.

The maintainer sends it.

### 6. The analyses, under the new rules

Run each after packages 1–4 are committed. Write each as an exploratory script or an extension of an existing one, with its result judged by the tiered rule, the matching arbiter, the symmetric comparison, materiality and power. Order by value:

1. **The log scale for corn and white mold** (review §4.5). `pipeline/validate.py` needs a response-scale option: response, V₀ (already exact on the log scale at the unit mean), the back-transform with the lognormal mean e^{η + (xᵀCx + F²)/2} − 1, and the chance at ln(1 + c). Start from `explore/log_ratio.py`.
   - Score C1–C5 on both scales, plus the Jacobian-adjusted ML AIC, which is the form rule's last tie-break.
   - Decide per crop. If adopted for a published crop, the scale flag goes into `src/cpn_roi/params.py` and `roi.py` (review §7), with tests, then refit and publish.
2. **State (R10).** D30's comparison rerun with state intercepts, and state slopes in place of and beside the site slope (`explore/corn_slopes.py`, `explore/state_region.py`). Check C4 (the low class's chance, 0.32 against 0.16) and corn's intercept SE clustered by state (1.58×). Decide whether state joins `prepare.RANDOM_GROUPS` for every crop.
3. **Inoculation as an adjustment term** (R1a), served at natural infection, with materiality (about $2/acre upward at corn's defaults). If adopted: a nuisance column at 0 in corn's published model, as alfalfa's unlabelled interval is (`corn.INOCULATION_RULE`); refit and publish corn.
4. **Region:**
   - soybean foliar leave-site-out (its site SD is 1.7 points, so the leave-trial-out test was biased towards a tie);
   - corn's calibration by region × class for the published model (North 6.9 against South 2.5 points at high pressure);
   - as a partially pooled moderator under R1b.

   If one passes, the optional region input is built as review §7 describes, like corn's disease select (`web/src/components/DiseaseField.svelte`, `service.for_disease`).
5. **Forward-chaining validation for corn** (train on years up to y, predict y + 1), on the 2024–25 under-prediction.
6. **The plan's exact θ-pressure specification** on the curated soybean foliar rows: state / site / trial, CR2 by state, FLS + SBS ≥ 1% (`explore/theta_pressure.py`). Report an interval and an equivalence statement, not "survives / doesn't".
7. **The prior's Dirichlet concentration** (0.5 against 1 and 2), and a posterior without the levels REML puts at 0, compared on leave-one-year-out coverage by class (D23; review §5.4).
8. **Also checked:** high-class coverage and z² for white mold and soybean foliar (the τ point, review §11); the concave form's admissibility for soybean foliar (it is the form rule's expected choice, review §5.8) when Q17's fit is built.

### 7. Documentation, every package

- D35's outcome and D36, in `docs/decisions.md`.
- `docs/methods.md`: §5.2 rewritten for the tiered rule; *Approaches tried* for each analysis.
- `docs/history/pipeline-log.md`: the results, dated.
- The review: a pointer from §12 to D35, D36 and the results.
- `PLAN.md`'s handoff.

## Done when

- Packages 0–5 are committed, with tests for the new rule functions (no network).
- The analyses in package 6 are run in order, each recorded with its verdict under the new rules.
- Any crop whose published model changed is republished, with `bin/types` run.
- The docs are updated.
