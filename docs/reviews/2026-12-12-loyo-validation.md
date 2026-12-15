# Leave-one-year-out validation of the published models (2026-12-12)

For the maintainer. The question: **would a grower trust what this tool says for a year it has never seen?**
To answer it, each year of trials was hidden in turn, the published model was refitted on the other years
with every rule frozen, and its predictions were compared with what the hidden year's trials actually showed.
The pass/fail criteria were written down before any prediction was computed (section *Criteria*). The model
was not changed in response to the results.

Reproduce: `uv run python -m pipeline.validate [corn soybean alfalfa]` (about 75 s for all three) writes
`pipeline/build/<crop>/validation.md` (every table), `validation.json` and a reliability figure. Code and
method: `pipeline/validate.py` (its docstring); tests: `tests/test_validate.py`.

## Status (2026-12-14)

Added after the fact; the report below is unchanged except for its later sections, added the same and next day. Its verdicts are on the models of 2026-12-12. What followed: corn's and alfalfa's year failures (C5) led to the design's random effects in every model (D22); alfalfa's RFQ weakness to dropping the term (D24); corn's chance near zero disease to the frozen 2026 test (D25); the site slope (D30) made corn pass C3. **Today corn fails C4 only, soybean passes (one class judged), alfalfa fails C3 and C5**: the current results are in `docs/methods.md` (*Leave-one-year-out validation*), and `pipeline/validate.py` reruns them.

## The short answer

**Corn: the average is right, the year is not predictable, and the confidence is overstated.** Out of
sample, the expected yield benefit is on target in every pressure class (within about 1 point of the trials'
average), and the spread of individual trial results is about right (95% intervals cover 94% of results).
But years differ far more than the model allows. In three of the seven years (2019, 2020, 2022) almost no
program paid under high pressure, although the model said nearly all would; in the other four almost all did.
The model can't know which kind of year is coming, and its stated uncertainty on the *expected* return
leaves this out: an honest 95% interval on a program's expected return is about 2 to 4 times wider than the
one published (about ±$28/acre instead of ±$7–15 at the defaults). When the tool says a program has a 70–80%
chance to pay, it paid about half the time in the held-out years. The ranking of programs is very stable.
**Verdict: fails** (C3, the chance to break even is overstated at the high end; C5, year-to-year variation
beyond the model).

**Soybean: passes, but on thin evidence.** Every criterion passes, but only the no-disease class has enough
held-out trials to be judged (11). The class where programs are expected to pay (white mold at DIX 20 or
more) has 9 held-out trials: there, the predictions match on average (14.6% predicted against 16.0%
observed) and the intervals have the right width, but one year (2021, 2 trials) gained 0.6% where 16.6% was
predicted, and which program ranks first changes from fold to fold. **Verdict: passes** (with only
one class judged).

**Alfalfa: the "no program pays" answer holds; the probabilities don't.** The tool says no program pays in
any pressure class at the defaults, and the held-out trials agree in 28 of 29 program-years at low and
moderate defoliation. But its chances are too high (predicted 35–46% where 20–24% happened), one year (2014,
two trials) is far off, and with 13 trials over 8 years every fold is tiny. A numerical weakness in the RFQ
term also showed up (below). **Verdict: fails** (C3, C5).

What this means for the tool, in one line per crop: corn's ranking and average returns can be shown with
confidence, but its intervals and chances should carry the year-to-year risk before release; soybean's
answers are consistent with the data but need the 2026 trials before anyone relies on them; alfalfa's
"no program pays at the defaults" stands, its probabilities shouldn't be shown as precise.

## How the test works

For each year (corn 2019–2025, soybean 2019–2024, alfalfa 2013–2020), the model is fitted to the other
years' trials and predicts the hidden year's results. **Frozen** (decided once, on all the data, and not
revisited in any fold): the response form and its constants (corn's log damage scale k = 10, soybean's
intercept, alfalfa's terms), the heterogeneity's dependence on severity (HET_K), the plot-precision
moderation and its CV trend (on for soybean, off for corn and alfalfa), the negative-control screen (2025 AL
Escambia stays out), D14's minimum data, the pressure-class cut points, the soybean program rule and the
published programs. **Re-estimated per fold:** disease control θ and the REML fit (variance components,
the heterogeneity's slope, the average response β and each program's deviation). What was validated is the
REML fit (`published.fit`); the parameter files carry the Bayesian posterior, which publishing checks
against REML (within 0.5 SE). The held-out rows are those of the published programs.

Each held-out trial result is predicted from its program's own fitted response at the trial's untreated
severity (alfalfa: also its RFQ and cutting interval); a program absent from the training years is
predicted from the average response (11 corn rows: Xyway LFR fb Lucento in the 2020 fold). The prediction's
uncertainty has four parts: the coefficients' (exact for the model, including what the rows of one year
share), θ's (delta method, through every program's θ), the field-to-field spread at that severity, and the
trial's own plot noise.

**The chance to break even, two ways.** The tool's published chance is the probability that a field's *true*
benefit exceeds the cost; it leaves out plot noise, because a grower's field has no plot noise. A trial's
observed result does carry plot noise, so the published chance can't be scored against observed results
directly. So: (1) *As a trial sees it*: the same prediction with plot noise added, scored against how often
observed results cleared the bar (reliability table, Brier score). (2) *The published chance*: plot noise has
a known size (from the trial's error mean square), so the held-out residuals can be split into true
miss and noise: per class, the true residual's average (bias) and spread (κ, as a multiple of the published
spread) give the chance the held-out data imply, Φ((pred + bias − cost)/(κ τ)), compared with the published
one. It equals the published chance when the bias is 0 and κ is 1.

## Criteria (set before the results)

These criteria were written down at **2026-12-12T18:40-06:00**, and copied into `pipeline/validate.py`
(`CRITERIA`; `tests/test_validate.py` pins the constants), before the validation was run for the first time:
at that point no held-out prediction had been computed or looked at. They are applied unchanged to the
leave-one-year-out (LOYO) results and to the 2026 trials.

A class is **judged** only if it has at least 10 held-out environments (trials; alfalfa: trial × cut ×
cutting interval) pooled over the folds; thinner classes are reported, not judged. SEs are clustered by
trial (environment).

- **C1. Expected benefit.** In each judged class, the pooled mean of observed − predicted benefit fails if it
  is more than 1 percentage point *and* more than 2 SE from 0 (the in-sample calibration gate's rule,
  `response.CALIBRATION_RULE`, out of sample).
- **C2. Spread of the predictive.** Pooled over rows, the 95% predictive interval covers 90–98% of the
  observed benefits and the 80% interval 72–88%; in each judged class the mean z² is between 0.5 and 2.0.
- **C3. The chance to break even, as a trial would see it (plot noise included).** Pooled over the
  thresholds (each row's program cost at the default yield, price and application cost, and 2, 4, 6 and 8% of
  the yield's value), the Brier skill score against the training years' frequency per class (climatology)
  is at least 0; and no bin of predicted chance with at least 30 rows from at least 10 trials misses the
  observed frequency by more than 0.15 *and* 2 SE.
- **C4. The published chance (a field's true benefit, no plot noise).** In each judged class, at the
  programs' default costs, the mean published chance is within 0.10 of the chance implied by the held-out
  residuals once plot noise is removed (the method is in *How the test works*).
- **C5. Year as a unit.** The years' mean standardised residuals are consistent with the model: the χ² test
  of the per-year mean residual against its model SE (which includes what the rows of a year share: the
  coefficients' and θ's errors) has p ≥ 0.05. A failure means the published intervals understate the
  year-to-year risk.
- The decisions (which programs pay per class) and the ranking's stability are **descriptive**: no
  pass/fail.

**Verdict per crop:** passes if C1–C5 all pass; otherwise fails, naming the criteria failed.

*One clarification, added after the first run:* in C3, a bin's "rows" are row × threshold pairs (a held-out
row enters once per threshold), as the code's `CRITERIA` text says. Nothing else was changed.

## Results

Benefits are percent of the untreated yield. ± is one SE, clustered by trial.

### Summary

| | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Folds (held-out years) / trials / rows | 7 / 214 / 1655 | 6 / 22 / 128 | 8 / 13 (43 environments) / 204 |
| Judged classes | all four | none or trace only | low, moderate |
| C1 expected benefit | pass | pass | pass |
| C2 spread (95% / 80% coverage) | pass (94.3% / 80.4%) | pass (95.3% / 85.2%) | pass (97.5% / 86.3%) |
| C3 chance with plot noise (Brier skill; bins) | **fail** (skill 0.020, 95% −0.020 to 0.060; bin 0.7–0.8 observed 0.56) | pass (skill 0.097, −0.17 to 0.28) | **fail** (skill 0.031, −0.12 to 0.17; bins 0.3–0.5 observed 0.20–0.24) |
| C4 published chance (largest gap, judged classes) | pass (0.08, low class) | pass (0.01) | pass (0.08) |
| C5 year (χ², p) | **fail** (23.3 on 7 df, p 0.0015) | pass (7.2 on 6, p 0.30) | **fail** (18.4 on 8, p 0.018) |
| Verdict | **fail** | pass | **fail** |

### 1. Expected benefit, by class (held out, pooled over the years)

| Crop · class | environments | observed | predicted | observed − predicted |
| --- | --- | --- | --- | --- |
| Corn · none or trace (< 1%) | 25 | 0.99 | 0.98 | +0.01 ± 0.77 |
| Corn · low (1–5%) | 62 | 1.27 | 2.07 | −0.80 ± 0.68 |
| Corn · moderate (5–20%) | 68 | 4.68 | 3.63 | +1.05 ± 0.94 |
| Corn · high (≥ 20%) | 59 | 4.71 | 5.60 | −0.89 ± 1.07 |
| Soybean · none or trace (DIX < 5) | 11 | −2.19 | 0.80 | −2.99 ± 2.08 |
| Soybean · low (5–20), not judged | 2 | 6.6 | 4.0 | +2.6 ± 6.0 |
| Soybean · moderate or high (≥ 20), not judged | 9 | 16.0 | 14.6 | +1.4 ± 3.4 |
| Alfalfa · low (< 5% defoliation) | 25 | 1.03 | 2.97 | −1.95 ± 2.04 |
| Alfalfa · moderate (5–15%) | 14 | 6.41 | 4.65 | +1.76 ± 1.93 |
| Alfalfa · high (≥ 15%), not judged | 4 | 4.0 | 11.4 | −7.4 ± 4.6 |

Plausibility: corn 1–5% is 2–9 bu/A at 180 bu/A; soybean's 16% under heavy white mold is about 6 bu/A at
40 bu/A; both in line with the trials' own summaries. The year-by-year tables are in each `validation.md`.

### 2. The spread of results

z² (≈ 1 when the stated spread is right) and coverage of the predictive intervals, held out:

| Crop · class | z² | 50% covers | 80% covers | 95% covers |
| --- | --- | --- | --- | --- |
| Corn · all | 1.11 ± 0.09 | 49% | 80% | 94% |
| Corn · none / low / moderate / high | 0.94 / 1.22 / 1.09 / 1.09 | 48 / 48 / 49 / 51% | 82 / 79 / 79 / 83% | 95 / 94 / 94 / 95% |
| Soybean · all | 0.87 ± 0.23 | 59% | 85% | 95% |
| Alfalfa · all | 0.75 ± 0.22 | 63% | 86% | 98% |

For one trial result at a time, the spread is right for corn and soybean, and too wide for alfalfa (partly
the RFQ term, below).

### 3. The chance to break even

**As a trial sees it (plot noise included).** Reliability, every threshold pooled (predicted chance against
how often the observed benefit cleared the bar; the full tables, per threshold and class, are in
`validation.md`):

| Predicted | Corn: observed (rows, trials) | Soybean | Alfalfa |
| --- | --- | --- | --- |
| 0.0–0.1 | 0.09 (517, 62) | 0.02 (59, 10) | 0.04 (71, 10) |
| 0.1–0.2 | 0.17 (734, 114) | 0.09 (56, 16) | 0.09 (89, 13) |
| 0.2–0.3 | 0.23 (982, 169) | 0.15 (53, 12) | 0.26 (103, 11) |
| 0.3–0.4 | 0.32 (1446, 209) | 0.20 (76, 17) | **0.20** (154, 13) |
| 0.4–0.5 | 0.41 (1815, 208) | 0.34 (86, 17) | **0.24** (217, 12) |
| 0.5–0.6 | 0.51 (1594, 166) | 0.57 (72, 11) | 0.43 (205, 13) |
| 0.6–0.7 | 0.52 (939, 109) | 0.69 (115, 11) | 0.52 (113, 10) |
| 0.7–0.8 | **0.56** (239, 59) | 0.82 (65, 9) | 0.54 (52, 6) |

Corn is well calibrated up to 0.6 and overstated above it: rows predicted 0.6–0.8 paid about 0.52–0.56. At
the programs' default costs alone, corn's 0.7–0.8 bin (39 rows, 21 trials, mostly cheap programs in the high
class) paid 0.41. The Brier skill against simply quoting the training years' class frequency is small for
every crop (corn 0.02, soybean 0.10, alfalfa 0.03, all with intervals including 0): knowing the pressure class
carries most of what can be known about whether one trial pays; the program and the exact severity add
little for a single trial, because plot noise and field-to-field spread are large.

**The published chance (a field's true benefit).** At the default costs, the published chance against the
chance the held-out data imply once plot noise is removed (bias, and κ = the true spread over the published
spread; 95% bootstrap interval of the gap over trials):

| Crop · class | published | implied | gap [95%] | κ |
| --- | --- | --- | --- | --- |
| Corn · none or trace | 0.05 | 0.00 | 0.05 [−0.13, 0.06] | 0 (spread below the plot noise) |
| Corn · low | 0.27 | 0.19 | 0.08 [−0.12, 0.28] | 1.13 |
| Corn · moderate | 0.52 | 0.59 | −0.07 [−0.18, 0.08] | 1.57 |
| Corn · high | 0.63 | 0.57 | 0.06 [−0.05, 0.17] | 1.12 |
| Soybean · none or trace | 0.01 | 0.00 | 0.01 [0.00, 0.02] | 0 |
| Soybean · moderate or high (not judged) | 0.52 | 0.56 | −0.04 [−0.23, 0.22] | 0.84 |
| Alfalfa · low | 0.09 | 0.01 | 0.08 [−0.02, 0.17] | 0.20 |
| Alfalfa · moderate | 0.07 | 0.05 | 0.02 [−0.24, 0.10] | 0.70 |

Within 0.10 everywhere it is judged, but the intervals are wide (±0.1–0.2), so this is weak evidence either
way. Corn's moderate class is more spread out than published (κ 1.57).

### 4. Decisions and ranking

At the default yield, price and costs, the training years' model's call (expected net > 0, the class as the
API evaluates it) against whether the program paid on average over the held-out year's trials of that class:

| Crop · class | program-years | model says pays | ... and it paid | model says not | ... but it paid |
| --- | --- | --- | --- | --- | --- |
| Corn · none or trace | 56 | 0 | – | 56 | 14 |
| Corn · low | 67 | 1 | 0 | 66 | 17 |
| Corn · moderate | 68 | 51 | 26 | 17 | 6 |
| Corn · high | 73 | 71 | 40 | 2 | 2 |
| Soybean · moderate or high | 23 | 15 | 10 | 8 | 5 |
| Alfalfa · low / moderate | 16 / 13 | 0 / 0 | – | 16 / 13 | 0 / 1 |
| Alfalfa · high | 8 | 3 | 0 | 5 | 0 |

The year decides most of it. Corn, high class, programs that paid out of those the model said would:
2019 2 of 14, 2020 2 of 12, 2022 1 of 9; 2021 9 of 9, 2023 10 of 10, 2024 10 of 10, 2025 7 of 7. Moderate
class: 2019 0 of 8, 2022 2 of 8, 2023 2 of 8; 2020 9 of 9, 2021 6 of 6, 2024 7 of 7. (Each program-year rests
on a few trials, usually 2–10.)

**Ranking.** Corn's ranking hardly moves: Spearman correlation with the all-years ranking 0.92–1.00 in every
fold and class; the top program is Quilt Xcel at moderate pressure in 7 of 7 folds and at high pressure in 6
of 7 (Veltyma once). Soybean's heavy-class ranking is less stable (Spearman 0.69–0.98): the top program is
Endura @ Sporecaster in 3 of 6 folds, Cobra @ V4/V5 in 2, Endura @ R3 in 1 (all years: Endura @ R3).

### 5. The open concern: programs over-predicted in corn's high class

In sample, Quilt Xcel, Delaro and Xyway LFR fb Lucento were predicted well above their own high-pressure
trials. Out of sample the gap is the same size:

| Program (high class) | trials, years | observed | predicted (held out) | in sample | obs − pred | beyond the year |
| --- | --- | --- | --- | --- | --- | --- |
| Quilt Xcel | 8, 2 | 1.6 | 6.4 | 6.2 | −4.8 (z −1.9) | −0.2 (z −0.1) |
| Delaro | 14, 2 | 0.7 | 5.1 | 4.8 | −4.4 (z −3.0) | +0.1 (z 0.1) |
| Xyway LFR (at planting) | 13, 4 | 0.0 | 3.6 | 3.0 | −3.6 (z −2.5) | −1.0 (z −0.6) |
| Xyway LFR fb Lucento | 3, 2 | −2.5 | 5.8 | 6.3 | −8.4 (z −2.1) | −3.8 (z −1.0) |
| Adastrio (the other way) | 14, 3 | 11.1 | 5.5 | 5.9 | +5.5 (z 2.4) | +2.2 (z 0.9) |

"Beyond the year" subtracts what the *other* programs did in the same held-out year and class (largely the
same trials). That accounts for almost all of it: Quilt Xcel's and Delaro's high-pressure trials are from
2019–2020, when every program came in 4–5 points under its prediction at high pressure. So the concern holds
out of sample as a *fact about those trials*, but it is not evidence that partial pooling over-predicts
these programs: it is the year effect, confounded with which programs were tested when. No program is
systematically over- or under-predicted across folds once the year is accounted for (per program, over every
class and fold, the residual is within 1.6 SE of zero for all 19 programs; the trial-clustered SEs ignore the
year effect, so these z's are optimistic). Quilt Xcel's top rank rests on 33 trials in two years, both poor;
the ranking can't separate "Quilt Xcel works less well" from "2019–20 were poor years".

### 6. Year as a unit

Trials in one year share weather, so their misses go together. Corn's trial-weighted mean miss per held-out
year, against what the model allows for it:

| Year | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| trials | 29 | 30 | 50 | 37 | 16 | 17 | 35 |
| mean obs − pred (points) | −2.1 | −0.3 | +1.6 | −2.4 | 0.0 | +0.4 | +3.6 |
| model SD (points) | 1.2 | 1.1 | 1.0 | 0.9 | 1.4 | 1.4 | 1.1 |
| z | −1.8 | −0.3 | +1.6 | −2.6 | 0.0 | +0.3 | +3.3 |

χ² = 23.3 on 7 df, p = 0.0015: the years vary more than the model allows. A moment estimate of the extra
between-year SD is 1.5 points of benefit (soybean 3.0, not significant with 6 small years; alfalfa's test fails
on 2014's two trials alone, and its moment estimate is 0). It is larger under heavy disease: corn's high-class year means range from −5.3 to +6.3
points.

What it means for the published numbers (not fixed here):
- **The 95% interval on the expected return** is the coefficients' uncertainty only, as if each trial were
  independent. For a new year it should also carry the year's shared deviation. With a 1.5-point year SD at
  the corn defaults ($900/A of crop), the interval's half-width goes from $7–15 to about $28/A (2–4× wider).
  Soybean's widens less (×1.1 at heavy mold, where its coefficient uncertainty is already large).
- **The chance to break even** for one field is roughly right on average (the field-to-field spread was
  estimated from trials across years, so it partly contains the year), but the outcomes of all programs in
  one year move together: a grower's "70% chance" is not 70% in each year, it is high in some years and low
  in others, and the tool can't tell which year is coming.
- The model's trials-as-independent assumption also makes the program-by-program SEs (and the in-sample
  z's quoted for the open concern) optimistic.

### Other findings

- **Alfalfa's RFQ term is numerically fragile.** RFQ's disease control θ_RFQ pools to about 1.00 for every
  program (between-program SD 0), so the covariate (θ_RFQ − 1) · RFQ is a tiny number nearly proportional to
  the intercept. Its coefficient swings across folds (0.005 all years; 0.26 without 2016; −0.02 without 2015)
  and θ's delta-method variance explodes where θ_RFQ is closest to 1 (the 2016 fold: θ's SD up to 72 points
  of benefit). In the published all-years fit θ's SD is up to 5 points. This inflates alfalfa's intervals
  and is one reason its spread is too wide. For the maintainer: whether the RFQ term should stay (its gain
  is real data, but the parametrisation through θ_RFQ − 1 is ill-conditioned).
- **The moderation's trend is re-decided by `published.fit`.** The fit entry points re-run the moderation
  trend's F test on whatever rows they get, so calling them on a subset is not fully frozen. The validation
  held the all-data decision (`validate.frozen_trend`); left free, the decision would have flipped in one
  fold (soybean, 2023). The `Spec` could carry the decision.
- **Corn's 0.6–0.8 chances overstated** was already seen in sample (review notes in `pipeline/README.md`,
  D21 item 2: "skewed benefits, not spread"); it holds out of sample.

## What was validated, and what wasn't

- The REML fit, not the Bayesian posterior the parameter files carry (checked equal to within 0.5 SE at
  publishing; soybean and corn have had overrides of that check, PLAN Q8c).
- The held-out rows' sampling variances use the plot-precision moderation estimated from all the rows (a
  prior on plot CV, not the outcomes); the training fits estimate their own.
- A program missing from the training years gets the average response and the pooled θ; the θ-gradient of
  the average response with respect to the other programs' θ is left out for those rows (11 corn rows).
- Alfalfa's held-out rows are predicted at their own unlabelled-interval indicator (the API evaluates it at
  0); corn has no nuisance term.
- The χ² for C5 treats the folds' estimates as independent; they overlap (each fold shares most training
  years), so the reference is approximate.
- C4's decomposition assumes normal residuals and one κ per class; the bootstrap intervals are wide.

## The 2026 check

When the 2026 trials arrive (D21), the check is this run with 2026 as the only held-out year:

1. Export and ingest as usual (`bin/import-trial-data`, `uv run python -m pipeline.ingest`); no change to any
   fit rule, form, class cut, screen or program list. The frozen rules are read from the current
   `pipeline/build/<crop>/fit.json` and `params/<crop>.json`, so do **not** rerun the fits or publish first.
2. Run `uv run python -m pipeline.validate --years 2026` (it overwrites `validation.md` and `.json`: keep a
   copy of the LOYO ones, or rerun them without `--years`). The 2026 fold is the frozen model fitted to every
   earlier year (corn 2019–2025, soybean 2017–2025, alfalfa 2013–2025 if any alfalfa trials come in)
   predicting each 2026 trial, with the same tables; with one held-out year the code applies C5 as |z| ≤ 2.
3. Apply the same criteria to the 2026 rows alone: C1–C4 as written, a class judged at 10 or more 2026
   environments; C5 becomes "the 2026 mean standardised residual is within ±2". **Pass:** C1–C5 all pass for
   the crop. **Fail:** any judged criterion fails; the failure is reported, the model is not tuned to it.
4. If a crop has no class with 10 or more 2026 environments, the check is reported as *not judged* for that
   crop, with the same tables for information.

Given the LOYO results, the most likely 2026 outcome for corn is a pass of C1–C4 within the year's noise and a
year mean anywhere within about ±3 points: one year can't show that the year effect is modelled, only whether
2026 was an ordinary year.

## After D22: the design's random effects (added later the same day)

The maintainer's answer to the year problem (PLAN Q13, D22): every model now has random intercepts for the trials' design (trial, site-year, year, site, program × year), not only the trial. This changes the model **after** these results, so rerunning the validation is a diagnostic, not a pass; the 2026 trials remain the test.

| | Before (trial only) | After D22 |
| --- | --- | --- |
| Corn (published log-damage form) | fails C3, C5 | fails C3, C4; **passes C1, C2, C5** (year test p 0.29, was 0.0015); 95% coverage 94.5% |
| Soybean | passes | passes |
| Alfalfa | fails C3, C5 | fails C2 (95% coverage 0.980, limit 0.98), C3; passes C5 (p 0.053) |

The year term does what it was for: the years' mean misses are now within what the model allows. With the new terms corn's log-damage form failed the realism gate on one program by a small margin and the selection rule fell back to the linear form, which over-predicted the none-or-trace class by 1.1 points and the high class by 2.3 (C1, C3, C4 failed). The maintainer kept the log-damage form (PLAN Q14); on it, corn's class biases pass (within 1.4 points, all under 2 SE) and what still fails is the chance at the high end (predicted 0.7–0.8, paid 0.54: C3) and in the low class (published 0.33 against 0.19 implied: C4).

What the year term does **not** do is make a single field's chance much less confident: the trial term had been absorbing the year differences, so the field SD barely moves (corn 0.029 → 0.030). The "about ±$28" interval quoted above was an interval on next year's average; the published interval stays on the long-run average, now with SEs that count years rather than trials.

## After review C: the published field SD and the year as the unit (2026-12-13)

Statistical review C (`2026-12-13-statistical-review-c.md`) found that the published field SD of soybean and alfalfa came largely from the Bayesian model's priors (its R1), and that this validation could not have seen it, because each fold's chances use that fold's REML field SD, not the published one (R7). The prior was changed (PLAN D23), all three crops were republished, and two diagnostics were added to `validate.py`. **The criteria, the frozen rules and the verdict are unchanged**; the additions are reported beside them, and they were designed after the results above, so they are diagnostics.

**1. The reliability's SE with the year as the unit.** Since D22 the model says the trials of one year share a deviation, but C3 clusters its SEs by trial. Each bin now has both SEs, and each held-out year its mean predicted chance beside the share that paid. Corn, all thresholds:

| Year | Trials | Predicted | Paid | Gap |
| --- | --- | --- | --- | --- |
| 2019 | 29 | 0.444 | 0.284 | −0.160 |
| 2020 | 30 | 0.456 | 0.408 | −0.047 |
| 2021 | 50 | 0.472 | 0.461 | −0.011 |
| 2022 | 37 | 0.401 | 0.205 | −0.197 |
| 2023 | 16 | 0.411 | 0.337 | −0.074 |
| 2024 | 17 | 0.384 | 0.453 | +0.069 |
| 2025 | 35 | 0.432 | 0.497 | +0.065 |

The mean gap over the seven years is −0.051 (SE 0.039, z −1.3): within what a year effect allows, and carried by 2019 and 2022. The bin that fails C3 (predicted 0.7–0.8, paid 0.19 less often) has an SE of 0.059 by trial and 0.071 by year, so it is still about 2.7 SE out with the year as the unit: it fails either way. Soybean's mean gap is −0.118 (SE 0.095, 6 years, one of them a single trial); alfalfa's −0.023 (SE 0.081, 8 years). Whether C3 should use the year-clustered SE from here on is the maintainer's call (PLAN Q15c); until then the verdict uses the trial-clustered one, as set.

**2. Which field SD.** Every spread and chance score is repeated with the published field SD (the parameter file's function of severity) in place of the fold's REML one, keeping the fold's means and coefficient covariance (validation.md, section 7). It is not a refit of the Bayesian model per fold, which stays the fuller test: the published function was fitted to every year, the held-out one included, so this comparison slightly favours it.

| | Published / fold field SD (RMS over held-out rows; range over folds) | C2–C4 with the fold's field SD | … with the published one |
| --- | --- | --- | --- |
| Corn (`2026-12-13-514e566`) | 1.04 (0.99–1.23) | fails C3, C4 | the same: fails C3 (0.7–0.8 bin), C4 (low class); 95% coverage 0.949 |
| Soybean (`2026-12-12-cb8a73b`) | 0.99 (0.85–1.31) | passes | passes (95% coverage 0.961, Brier skill 0.10) |
| Alfalfa (`2026-12-12-36599e0`) | 0.88 (0.81–1.03; 2.9 in 2014's fold of 4 rows) | fails C2, C3 | the same: C2 (95% coverage 0.980), C3 (the 0.4–0.5 bin) |

With the parameter files published before D23 the answer differed: soybean failed C2 (its 95% intervals covered every held-out row) and C3, and corn also failed C4 in the none-or-trace class. So the inflated spread was detectable out of sample; the validation simply was not scoring it. Under the new prior the published spread and each fold's agree, and the verdicts above describe what the tool serves.

**What has not changed:** corn's two failures. They are not the intercept (the none-or-trace class is calibrated out of sample) and mostly not the year (above). Review C's R3 puts part of it on right-skewed trial deviations and proposes a skewed predictive for corn's chance; that is a change to the API's contract and waits for the maintainer (Q15c).

## Files

- `pipeline/validate.py`, `tests/test_validate.py`.
- `pipeline/build/<crop>/validation.md`, `validation.json`, `validation_reliability.png` (gitignored).
