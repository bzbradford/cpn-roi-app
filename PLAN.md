# Plan

The roadmap: what's next and what's left, a line or two each. An item we decide to tackle gets a numbered plan in [docs/plans/](docs/plans/README.md) with the details, and is linked here. A finished item leaves this file. Open questions are in [docs/questions.md](docs/questions.md), with what waits on other people; decisions in [docs/decisions.md](docs/decisions.md).

**Now (2026-12-23):** everything built is on `main` and live: the calculator with four crops (corn, white mold, soybean foliar, alfalfa) at `roi.cpn-tools.workers.dev`, on the parameters in `params/`, and the trial summaries at `trials.cpn-tools.workers.dev`.

## Next

1. **Review the whole app and its methods** (to be plan 12): the statistics, the pipeline, the API, the web app, the tests and the docs, by independent reviewers, as one numbered list of findings to pick from.
2. **Send out what waits on others:** the price list ([plan 9](docs/plans/9-product-prices.md)), the trial-team questions, the statistics review with its shared definitions (plans [5](docs/plans/5-statistics-plan-review.md) and [7](docs/plans/7-shared-definitions.md)), and the live link to the project lead (`docs/questions.md`, *Waiting on others*).

## Roadmap

### Models

- **The 2026 corn trials, when they arrive:** the tests registered beforehand (D36), the frozen-model test of the skewed chance (D25), and another look at region (Q7) and at θ by pressure. Read D36 before opening that export.
- **Two corn analyses left from the adoption rules** ([plan 6](docs/plans/6-adoption-rules.md)): calibration by region × class, and forward-chaining validation. Consider refitting the Bayesian model per fold.
- **Rerun the stale reports:** `bayes.md` for every crop, and corn's validation, which predates its last two refits.
- **Check corn's efficacy numbers against the CPN corn fungicide efficacy table** before anyone quotes them.
- **Crop price defaults from USDA** ([plan 1](docs/plans/1-commodity-prices.md)): waits on Q11, then about 1.5 days of work.
- **Alfalfa:** the rows without RFQ (Q16), once A8 is answered.
- **A disease choice for soybean foliar** ([plan 8](docs/plans/8-soybean-foliar-crop.md), phase 6): waits on F6 and F19.
- **White mold's site slope:** revisit with more trials (likely unidentified with 25).
- **Corn efficacy, known limits to improve:** θ's SE treats the diseases as independent; the 0.1 offset is the choice its results are most sensitive to; rare diseases aren't fitted; severity ranges aren't split by disease; timings and rates are pooled (V10–R3); Curvularia's programs barely differ.
- **To watch:** Xyway LFR's control eroding over 2019–22; soybean foliar's θ shifting by year (F6); corn's intercept SE, 1.58× too small by CR2 clustered by state (D37); corn's foliar timing term, which gains but stays under the bar; corn's slopes over-predicting programs against their own high-class trials (L30, last checked before D22: recheck).

### Pipeline

- **At soybean foliar's next publish:** say in the parameter file's notes that its low class fails C4.
- **One-site caution:** corn's, white mold's and soybean foliar's `fit.json` have no `sites` table, so `publish.caution` can't fire for them.
- **Fit reports:** economics tables still use the legacy defaults (white mold 40 bu/acre, published 55); legacy-parity tables mix log and proportional scales; "no trial intercept" sensitivity fits drop every grouping (relabel).
- **Small code fixes:** `checks.realism` gives z = ∞ for a benefit and SE both 0; `published.fit` reruns the moderation trend's F test on whatever rows it gets; fits should emit a class's short name; `bayes.md`'s Student-t variant is exact only with one grouping; an outlier threshold that depends on the df.
- **Paths to the reference material:** `tmp/` was rearranged into `tmp/~reference/` and `tmp/~ingested/`. White mold's legacy comparison (`fit/soybean.py`, `LEGACY_CSV`) is now silently skipped, and `extract_legacy.R`'s defaults point at the old places.
- **Behaviour checks:** also report programs that pay nowhere, or everywhere, across the input ranges (L26).
- **The refit against the legacy parameters:** write up what changed and why.
- **Data odds and ends:** Cadet's label-rate units; soybean label ranges missing for many kept products; 2023 IN Vincennes' Topsin at 4.5 fl oz/A (DI54).

### Web

- **Finish the component tests** once the design settles (Q4): loading, errors, empty and phone states, the what-if view, CSV, embed mode.
- **Playwright and axe in CI,** against fixture-backed API routes.
- **What-if ranges from the data or the presets:** corn's realistic severities take a tenth of the chart, and alfalfa's defoliation runs past what was observed (38.75%).
- **The ranking chart's wrapped Xyway labels** overlap at phone width.

### API and hosting

- **CI on GitHub Actions** running `bin/ci`, and **pyright** for the Python side.
- **Rate limiting** at the edge (Cloudflare).
- **Check the Worker's logs** after a deploy that changes the image: the `container restarting` line, the idle stop and the cold start time; then try the cheaper `lite` instance (`docs/deploy.md`).
- **Point the CPN agent at this API** in place of its own ROI port.

### Docs

- **Bring `docs/methods.md` up to the live parameters:** its header and §6 cite older versions, and §6.2 partly describes a superseded white mold model.
- **The maintainer's read of the trial summaries book** (not yet done as of 2026-12-20).
- **Trim `CLAUDE.md`:** its layout and frontend sections repeat module docstrings.

## Ideas, not decided

- **A CPN tools site** gathering this calculator with the other tools ([plan 11](docs/plans/11-tools-site.md)).
- **The Crop Risk Tool's output mapped to the pressure classes,** for the chat agent (D21), with that tool's owners.
- **A faster corn fit.**
- **Publishing parameters from GitHub Actions:** would need the trial data somewhere private; today they are only on the maintainer's machine.
