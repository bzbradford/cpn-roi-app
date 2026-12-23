# publish-validate: Bayesian model, publication, validation, efficacy

The published numbers reproduce; I found no wrong coefficient. The main problem is criterion C4 of the validation. Scripts and outputs: `review/publish-validate/`.

## Findings

**1. C4 fails most of the time even when the model is exactly right, so "fails C4" says little about the published chance** | medium (high for the 2026 test) | M | reproduced | `pipeline/validate.py:95` (`CHANCE_TOL`), `:1025` (`chance_table`), `:1163` (`judge`); `docs/methods.md` 9.3, 10
- C4 fails a class when |published − implied chance| > 0.10, with no allowance for the implied chance's own error. That chance rests on a bias and a spread estimated from 18–67 trials after subtracting plot noise larger than the signal.
- I rebuilt every fold, drew held-out residuals from the model's own predictive covariance (4,000 draws) and applied C4. Share of draws that fail although the model is true:

| crop | any judged class fails | none/trace | low | moderate | high |
| --- | --- | --- | --- | --- | --- |
| corn | **86%** | 30% | 53% | 46% | 29% |
| soybean foliar | **97%** | 32% | 72% | 69% | 50% |
| white mold | 28% | 28% | – | – | – |
| alfalfa | 12% | – | 1% | 11% | – |

  (Corn's simulation leaves out θ's small variance.)
- Against that null, corn's low-class gap (0.200) has p = 0.14 and foliar's (−0.303) p = 0.046, before allowing for four classes.
- A pass is weak too: the implied spread κ comes out exactly 0 in 53–67% of the none-or-trace draws, and is 0 in the real results for corn, white mold and foliar. The chance is then a step function.
- Affects: section 10's "Corn's chance to break even is overstated at low pressure (0.33 against 0.13)", the foliar "fails C4" note planned in `PLAN.md`, the "credit for fixing a failure" rule in `compare_runs`, and the 2026 check, which applies C4 to one year with fewer trials.
- Fix: judge the gap against its simulated distribution under the model (or require the bootstrap interval to exclude ±0.10), report κ = 0 as "not estimable", and reword the docs. This does not show the low-class chance is right, only that C4 can't tell. D25's skew evidence is separate (trial deviations) and I did not retest it.
- **Maintainer's choice:** yes. The criteria were set in advance, so amend them before the 2026 trials are scored.

**2. White mold's default answer rests on two trials beyond the severity the app allows** | medium | S | reproduced | `params/soybean.json` `pressure_classes[2].severities`; `pipeline/publish.py:653`, `:613`
- The input is capped at DIX 40 because "the trials above it are too few to extend the line" (D15). The default class averages over its 10 trials, including DIX 77.6 and 82.4, so it does extend the line. The page marks the class at DIX 32.
- Expected net at the defaults, $/acre:

| program | served | those two trials set to DIX 40 | at DIX 32 |
| --- | --- | --- | --- |
| Endura @ R3 | 85.25 | 54.24 | 53.69 |
| Endura @ R1 fb R3 | 77.82 | 36.80 | 36.04 |
| Cobra @ V4/V5 | 62.50 | 45.97 | 45.69 |
| Miravis Neo @ R3 | 16.32 | 5.33 | 5.13 |

  Chances move by 0.05 or less. Signs don't change, but Endura @ R1 fb R3 falls from 3rd to below Cobra.
- The notes disclose the averaging but not its size.
- Fix: cap the class's nodes at the input's maximum, or say on the page what the two trials add.
- **Maintainer's choice:** yes (D15 and D21 pull opposite ways).

**3. White mold's file misstates its trials and programs to users** | medium | S | reproduced | `pipeline/publish.py:1162`, `:1172`, `:404`
- `data_years` says 2019–2024 beside "25 trials, 157 comparisons". The fit's trials run 2017–2024. The years come from the published programs only; the counts come from the whole fit. 22 trials and 128 rows have a published program. 2017 and 2018 WI Hancock enter through unpublished programs. The other crops' years match.
- The note "weakly estimated (8 programs)" is out of date: 15 programs are fitted and 11 published.
- The "signs" and "losses" checks flag Cobra @ R1, which is not published.
- Affects: the About page and "About these estimates".
- Fix: take the years from the fit's rows, fill the program count from fit.json, limit those checks to published programs. Test: `data_years` equals the fit rows' range.

**4. The corn pipeline can't be rebuilt from a clean checkout** | medium | S | reproduced | `pipeline/fit/corn.py:1108` against `:1500`; `pipeline/fit/efficacy.py:112`; `pipeline/README.md:40`
- The README's first pass is `fit.corn`, to write `fit_rows.csv` for the efficacy fit. But `corn.run()` needs `efficacy.json` at line 1108 and writes `fit_rows.csv` at line 1500. With no `efficacy.json` it stops with "run pipeline.fit.efficacy first", and the efficacy fit stops with "run pipeline.fit.corn first". `build/` is gitignored, so a new machine is stuck.
- Fix: write `fit_rows.csv` right after `load_rows()`, or give it its own step. The rows don't depend on θ. That also removes the second pass.

**5. Nothing enforces that the corn and efficacy fits match** | medium | S | traced | `pipeline/publish_efficacy.py:53`, `pipeline/fit/corn.py:603`, `pipeline/publish.py:1307`
- `efficacy.json` records the hash of the `fit_rows.csv` it used, but no code compares it. `fit.json` records only the efficacy fit's date and version. Publishing corn checks `trials.csv`, not `diseases.csv`. `publish_efficacy` checks nothing.
- So new corn rows with an old efficacy fit publish cleanly, and the efficacy table can be published from a different fit than the calculator's θ.
- Partly guarded: if `efficacy.json` changes after the corn fit, publishing corn should stop, because the REML refit would no longer reproduce fit.json.
- Today's files are consistent: the hashes match, and all 79 published cells equal the calculator's θ (after the cap at 1).
- Fix: store the efficacy hash in fit.json, compare both hashes in both publish steps, and test that the two published files agree on θ (`tests/test_efficacy.py` compares only ids).

**6. The gates that refuse publication have no tests** | medium | S | traced | `pipeline/publish.py:1315`, `:1336`, `:1355`, `:1274`; `tests/test_publish.py`
- No test calls `publish()` or `realism_check`, or exercises the calibration, REML-reproduction or convergence refusals.
- The REML check would let a NaN through: `d > worst` is False for NaN, so `worst` stays 0 and the check passes.
- `--no-sensitivity` calls its result "not a publish to keep" but overwrites `params/`. A `-dirty` commit is recorded, not refused.
- Fix: move the gate decisions into a pure function and test each refusal, NaN included. Refuse a dirty tree or `--no-sensitivity` when writing to `params/`.

**7. Corn's validation has been rerun and the docs are behind** | low | S | reproduced | `docs/methods.md` 9.3, `PLAN.md:18`
- `validation.json` (2026-12-23 09:51) is now on the live `2026-12-21-bf474e5`. It fails C4 in **two** classes: low (0.324 published, 0.123 implied) and moderate (0.489 against 0.589, a gap of −0.1003). The docs list the low class only. C2 0.940/0.802, C3 skill 0.050, C5 p 0.41. See finding 1 before reading anything into the second failure.

**8. θ over corn's disease mix has an SE 12–48% too small** | low | S | reproduced | `pipeline/fit/corn.py:559`
- Known limit (methods 10), now measured. The diseases are treated as independent, but a program's estimates are positively correlated. Using the efficacy fit's full covariance multiplies the SE by 1.12 (Veltyma) to 1.48 (Xyway fb Trivapro).
- Effect on what is served: the 95% net interval widens by at most 3% at moderate and 6% at high pressure; net moves by under $0.02 and chance by under 0.001.
- Fix: export the per-program covariance in `efficacy.json` and use it.

## Checked and sound
- **Posterior:** I wrote a separate sampler (every Gaussian effect integrated out, Metropolis on the variances, priors coded from the docs). White mold: means within 0.01 on the slope and 0.0003 on the intercept, SDs within 4%, field SD within 0.0003 at DIX 0 and 1–2% from DIX 5 up. Alfalfa: coefficients within 0.001, field SD within about 3%, inside my chains' own spread. Soybean foliar: slopes within 1%, intercepts within 0.0001, SDs and field SD within 3%. Corn was not refitted this way.
- **Model code (read):** same rows, V₀, groupings, slope and severity scaling as the REML model; the rotated likelihood, the prior on the groupings' total, the law of total variance and the slope variance are right. The Bayesian problem's REML fit reproduces fit.json. Priors keep their "benefit scale" sizes on the log scale, and halving or doubling them moves corn's net by at most $0.25 and white mold's by $7.38 (disclosed).
- **Efficacy:** a refit matches the stored cells exactly. "Typical trial's median" is the right reading, and the mean θ is 25% higher as stated.
- **Leave-one-year-out:** folds, training-only θ (except corn's, disclosed), kriging and its variance check, the log-scale Jacobian and the threshold conversion are right. The methods table matches the current files for white mold, foliar and alfalfa.
- **Notes:** alfalfa's "no program pays in any class" still holds at the new prices (best: Quadris, 40-day, high class, −$1.31).
- **Not covered:** `outliers.py` was read in part and nothing recomputed; C1–C3 and C5 were not simulated.
