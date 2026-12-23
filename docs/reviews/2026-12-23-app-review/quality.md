# Quality review: tests, tooling, organisation, docs, trial summaries

Method: full suite in the repo and in a fresh `git clone`; 36 one-line mutations on clones (17 caught, 19 survived; 3-7 relevant test files run per mutation, not the whole suite); pyright from a sibling project's node_modules on a clone; book statistics recomputed from `trials.csv`. Nothing in the repo was changed.

## Findings

### 1. The public trial summaries say the calculator doesn't offer soybean foliar, and that its pressure classes are undecided
high | S | reproduced | `reports/trial-summaries/index.qmd:9,22`; `pipeline/summaries/book.py:350,1694`
- The front page says "the calculator doesn't offer that system yet". The soybean foliar chapter says "Not yet a crop in the ROI tool (Q17)". The front page and all four chapters say the classes "the ROI tool will offer are still to be decided".
- Soybean foliar has been live since 2026-12-19 (D39), and the calculator serves named classes for every crop (provisional, Q6). The local book was built 2026-12-21, after both; I did not fetch the live site.
- The calculator's About page links to the book (`About.svelte:20`), so users see the contradiction.
- Fix: correct the sentences, give the calculator's own cut points beside the book's, and republish. A test could check the book's crop list against `params.CROPS`.
- Maintainer choice: no (the redeploy is theirs).

### 2. The book is offered as "what the calculator rests on" but doesn't say which trials the calculator uses
medium | M | reproduced | `index.qmd:3`; `book.py` `intro`, `coverage`, `trial_list`
- White mold: 57 trials and 850 comparisons in the book, 25 trials and 157 comparisons in the published fit. 550 of the 850 comparisons come from trials wholly outside the fit, among them all of 2009-2016. The chapter never says so.
- Those white mold trials look different: median benefit 4.4%, against 2.0% for the trials in the fit.
- Corn is 234 trials against 221, alfalfa 26 against 15, soybean foliar 99 against 97.
- Fix: a "used by the calculator" column in the trial list and one sentence per chapter with both counts, from `fit_rows.csv` `in_fit` (alfalfa has no `fit_rows.csv`; its fit would have to write one).
- Maintainer choice: whether to also show the summaries on the fitted trials only.

### 3. One trial the fit rejects inflates the book's corn means
medium | S | reproduced | `book.py` `response`, `by_year`, `by_inoculation`; `data.benefit_summary`
- 2025 AL Escambia (check 38.6 bu/A, treated up to 77) is left out of the fit by the negative-control screen (D21, DI38) but is in every table of the book.
- With and without it, mean benefit: pressure class 5-10%, 7.2% and 5.6%; year 2025, 6.0% and 4.3%; Impact SIX, +4.2% and -0.5%; Monty's Liquid Carbon, +7.6% and -0.8%; generic azoxystrobin + propiconazole, 7.7% and 4.9%. Medians barely move.
- The only notice is one row of the known-problems table. The white mold chapter warns that means mislead; corn's does not.
- Fix: leave screened trials out of the means, or mark them and say so above the first table.
- Maintainer choice: yes, exclude or mark.

### 4. The step that writes the parameter files has no test: four mutations that change published numbers pass
medium | M | reproduced | `pipeline/publish.py:1079` (`build`), `:1297` (`publish`); `tests/test_publish.py`
- No test calls `build` or `publish`. These all passed test_publish, test_costs and test_products. The effect is what the API would serve at the defaults:
  - `form.scale` written as "proportion" instead of "log": white mold's Endura @ R3 falls from $85.25 to $64.31; largest change $30.13/acre; corn up to $1.32.
  - theta's covariance not added: white mold's lower bounds move by up to $7.09.
  - the site-slope `field_variance` written as 0: corn's chances move by up to 0.043.
  - REML coefficients written in place of the posterior means (effect not measured).
- From reading `publish`, its own gates look at convergence, REML reproduction, calibration and curve shape, not at these fields. I did not run a mutated publish.
- Fix: a small synthetic `fit.json` and posterior summary through `build`, asserting each field; plus a post-publish check that the API's closed form matches posterior draws at two severities.
- Maintainer choice: no.

### 5. The rules that choose a trial's disease pressure are untested
medium | S | reproduced | `pipeline/ingest.py:295` (`corn_severity`), `:319` (`white_mold_index`); `tests/test_ingest.py`
- Survived: main disease = the LEAST severe; main disease chosen from all plots instead of the checks; first white mold rating instead of the last; wrong DIX class weights; the DIX fallback without its division by 3.
- The main-disease rule sets pressure for 150 of 234 corn trials and every soybean foliar trial. `white_mold_index` has no test at all. The two DIX formulas matter less today: class counts supply the index for 1 trial, incidence x severity for none.
- The code reads correctly; this is a missing net, not a wrong number.
- Fix: three small ingest tests (two diseases without total foliar; two rating dates; an index from counts and from the summary).
- Maintainer choice: no.

### 6. Other survivors worth a test
low (first item medium) | S each | reproduced
- `roi.py` `class_benefit`: dropping theta's uncertainty from a class's SE passes all 146 API and core tests. It would narrow the default 95% intervals by up to 65% (white mold), 23% (soybean foliar), 4.5% (corn). `bin/types --check` would show a changed fixture, but anyone who then runs `bin/types` accepts it.
- `service.class_of` with its edges flipped (severity exactly on a cut).
- `theta.fit_theta`: small-sample inflation removed; zero-severity checks kept.
- `prepare.negative_controls` made one-sided; thin at <= 10 instead of < 10.
- `summaries/data.rows`: sampling interval without the check's error; "disease prevented" with its sign flipped. `components.fit` without the check's random effect.
- Multiplying corn's disease coefficients in `params/corn.json` by 1.2 passes pytest; only `bin/types --check` pins served numbers.

### 7. `bin/ci` fails on a fresh clone set up as the README says
medium | S | reproduced (missing packages simulated by blocking their import) | `tests/test_summaries.py:304`; `trial-data/tests/test_soybean_foliar_uft.py:138`; `pyproject.toml`
- `uv sync` installs neither matplotlib (`summaries` group) nor numpyro (`bayes`). `test_left_out_note_groups_trials_by_reason` imports `book.py`, so it fails with ModuleNotFoundError.
- `trial-data`'s `test_convert` opens a gitignored workbook and fails with FileNotFoundError.
- The four sampler tests skip without numpyro, and four more tests skip without the trial data, so a green run elsewhere checks less than the maintainer's. `-ra` lists the skips; nothing fails on them.
- This blocks the planned CI item in PLAN.md.
- Fix: move `left_out_note` out of `book.py` or put matplotlib in `dev`; give `test_convert` a fixture; have CI install every group and allow only a named list of skips.
- Maintainer choice: no.

### 8. The deploy workflow, the only automated gate, skips the pricing tests and the stale-fixture check
medium | S | traced | `.github/workflows/deploy.yml`
- It runs five Python test files. `test_products.py` (the catalog and the pricing rule) and `bin/types --check` are not among them, nor lint, `test_publish.py` or `test_terminology.py`.
- A price publish is "a catalog publish and an image redeploy", so this is the path a wrong price would take. Web tests would then run against old fixtures and pass.
- Fix: run `bin/types --check` and all of `tests/` (about 1 minute without the sampler tests) before deploying.
- Maintainer choice: no.

### 9. Four sampler tests take 144 of the suite's 201 seconds
low | S | reproduced | `tests/test_fit_bayes.py`
- 67, 29, 28 and 19 s; the next slowest is 4 s. The web suite takes 16 s, trial-data 6 s.
- Two full runs side by side both passed. pytest-xdist is not installed, so parallel running within one suite is untested.
- Fix: a `slow` marker, left out by default and run by `bin/ci`.

### 10. `pipeline/README.md` describes earlier fits as current
low | S | reproduced | `pipeline/README.md`, *Per crop*
- Corn "1669 rows, 214 trials" (live: 1729, 221); alfalfa "255 rows, 13 trials" (live: 273, 15); white mold program slope SD 0.29 (`docs/methods.md`: 0.22).
- Fix: drop the numbers and point to `docs/methods.md`, which is right.

### 11. Class descriptions in the book contradict the table under them
low | S | reproduced | `pipeline/summaries/data.py` `SYSTEMS`; `book.py` `prevented`
- White mold: "about a third of the checks had essentially no white mold (under 1)"; the table says 23% (11 of 48).
- Soybean foliar: "a handful of trials reached 20%"; the table says 18 of 99.
- "This is the quantity the calculator's corn and soybean models scale the response by" is printed in all four chapters. The models use the reduction predicted from theta (D21), and for corn and soybean foliar on a log damage scale, not the observed difference plotted.
- Fix: compute the shares in the text; reword the last sentence.

### 12. The public book prints internal notes about named trials
low | S | reproduced | `book.py` `quality`; `data.problems`
- Examples: a cooperator's note quoted word for word ("Messed up Treatment 5..."), and "North Carolina's 2024-26 trials: ratings and yields thought invalid, withheld from the export".
- No person is named, but the state and site identify the team, and the site has no access control in its config.
- Fix: a public wording per problem, or keep that table for an internal edition.
- Maintainer choice: yes.

### 13. Large modules and exploratory code
low | L | traced
- `response.py` (2305 lines), `corn.py` (2006), `book.py` (1781), `publish.py` (1665), `validate.py` (1590). Natural splits: `response.py` into forms, selection and the tiered rule, materiality; `publish.py` into tables of ids and wording, `build`, checks, report; `book.py` into one module per section. Do finding 4 first.
- `fit/explore/` is 10,773 lines in 20 scripts. Five are imported by tests; no pipeline module imports them. All are cited in a plan, methods or the log, so they are records, not dead code. Tagging the commit and deleting the finished ones would shrink the pipeline without losing the record.
- Little is copy-pasted between crops: only `negative_controls` is identical (three modules) and `_rate_status` nearly so (the two soybean modules).
- Unused by a name search: `LEVEL_KNOTS` (corn.py), `POWER_Z` (response.py), `MODEL_NAMES` (yield_model.py), `load_catalog` (products.py), `unit_in_label_range` (trial-data `adapters/common.py`). `predictive_z` (validate.py) and `SHAPES` (response.py) are used only by tests.
- Comments that tell history are concentrated in `publish.py` (71 lines matching a date, D# or review reference), `corn.py` (57) and `soybean_foliar.py` (56). Many are useful pointers; the ones to trim say when something changed (e.g. `publish.py:106,113`, `corn.py:797,1392`).

### 14. A type checker would report about 1,760 errors, nearly all pandas noise
low | M | reproduced | pyright basic mode on `src` and `pipeline` without `explore/`
- 1,758 errors, 15 of them in `src/`. I sampled about 75 of the 607 left after filtering obvious pandas and numpy messages and saw no real bug: mostly pandas unions and unnarrowed Optionals.
- Fix: start with `src/` only; add `pipeline/` with pandas-stubs or not at all.
- Maintainer choice: yes, how far to go.

## Checked and sound
- Suites: Python 511 passed; fresh clone with the full environment 507 passed, 4 skipped; trial-data 146; web 230, with no skips or snapshots. Ruff is clean in both Python projects.
- The closed-form ROI, log-scale mean and interval, field SD, V0's shared-check covariance, disease swap, price adjustment and application counts are well tested: 17 mutations were caught.
- `docs/methods.md`: for all four crops the published coefficients, field SDs, theta ranges, class counts and medians, REML fits, calibration p, default nets, intervals, chances and versions match `params/` and `build/`.
- Book statistics recomputed and equal: corn's pressure quartiles and class counts, four corn programs' rows, the by-year medians and means for all four crops, and the x3.7 new-trial factor. The sampling-interval formula is right and described truthfully.
- Privacy: no emails, phone numbers or local paths in the book. The exports' contact fields are blank, so I had no name list to search with; I read most of the corn, white mold and soybean foliar text and saw no person named.
- Links between the current docs all resolve. CLAUDE.md matches the layout.
- Not checked: dependency freshness (no network), a real `uv sync` from scratch, a Docker build, a Quarto render, the live sites, the component model beyond reading it.
