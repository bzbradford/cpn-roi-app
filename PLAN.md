# Plan

The roadmap: what's next and what's left, a line or two each. An item we decide to tackle gets a numbered plan in [docs/plans/](docs/plans/README.md) with the details, and is linked here. A finished item leaves this file. Open questions are in [docs/questions.md](docs/questions.md), with what waits on other people; decisions in [docs/decisions.md](docs/decisions.md).

**Now (2026-12-24):** everything on `main` is live (redeployed 2026-12-27 with the CPN tools' shared look, also under https://tools.cpn-tools.workers.dev/roi/): the calculator with four crops (corn, white mold, soybean foliar, alfalfa) at `roi.cpn-tools.workers.dev`, on the parameters in `params/`, and the trial summaries at `trials.cpn-tools.workers.dev`.

## Next

1. **Send out what waits on others:** the price list ([plan 9](docs/plans/9-product-prices.md)), the trial-team questions, the statistics review with its shared definitions (plans [5](docs/plans/5-statistics-plan-review.md) and [7](docs/plans/7-shared-definitions.md)), and the live link to the project lead (`docs/questions.md`, *Waiting on others*).

## Roadmap

### Left from the whole-app review

The numbers are [plan 12](docs/plans/12-app-review.md)'s, which has the evidence and the options for each.

- **For the maintainer to choose:**
  - an "unsure" choice of disease pressure, and the loss if disease stays low (24);
  - notes that open on touch screens (44);
  - marking the trials the calculator uses in the public book (61);
  - alfalfa's disease control resting on a 3-trial program, a refit (16), and a note on Aproach's two rates (21, with Q22);
  - keeping or deleting the finished exploratory scripts (69).
- **Waiting:** the corn price default (28) on Q11; southern rust at moderate pressure (18) on the 2026 trials.
- **Later:** compact MCP answers (39); how far to type-check (70).

### Models

- **The 2026 corn trials, when they arrive:** the tests registered beforehand (D36), the frozen-model test of the skewed chance (D25), and another look at region (Q7) and at θ by pressure. Read D36 before opening that export. Its materiality threshold is the registered $3.00: set it by hand, as `response.published_econ` gives $3.20 since D49.
- **Two corn analyses left from the adoption rules** ([plan 6](docs/plans/6-adoption-rules.md)): calibration by region × class, and forward-chaining validation. Consider refitting the Bayesian model per fold.
- **Crop price defaults from USDA** ([plan 1](docs/plans/1-commodity-prices.md)): waits on Q11, then about 1.5 days of work.
- **A rate term** in place of pooling the label rates (Q22): waits on the collaborators; the trials hold few side-by-side rates.
- **Alfalfa:** the rows without RFQ (Q16), once A8 is answered.
- **A disease choice for soybean foliar** ([plan 8](docs/plans/8-soybean-foliar-crop.md), phase 6): waits on F6 and F19.
- **White mold's site slope:** revisit with more trials (likely unidentified with 25).
- **Corn efficacy, known limits to improve:** the 0.1 offset is the choice its results are most sensitive to; rare diseases aren't fitted; severity ranges aren't split by disease; timings and rates are pooled (V10–R3); Curvularia's programs barely differ.
- **To watch:** Xyway LFR's control eroding over 2019–22; soybean foliar's θ shifting by year (F6); corn's intercept SE, 1.58× too small by CR2 clustered by state (D37); corn's foliar timing term, which gains but stays under the bar; corn's slopes over-predicting programs against their own high-class trials (L30, last checked before D22: recheck).

### Pipeline

- **One-site caution:** corn's, white mold's and soybean foliar's `fit.json` have no `sites` table, so `publish.caution` can't fire for them.
- **Fit reports:** economics tables still use the legacy defaults (white mold 40 bu/acre, published 55); legacy-parity tables mix log and proportional scales; "no trial intercept" sensitivity fits drop every grouping (relabel).
- **Small code fixes:** `tests/test_summaries_coding_corn.py` fails when run on its own (`pipeline.summaries.components` and its codings import each other); `checks.realism` gives z = ∞ for a benefit and SE both 0; `published.fit` reruns the moderation trend's F test on whatever rows it gets; fits should emit a class's short name; `bayes.md`'s Student-t variant is exact only with one grouping; an outlier threshold that depends on the df.
- **Paths to the reference material:** `tmp/` was rearranged into `tmp/~reference/` and `tmp/~ingested/`. White mold's legacy comparison (`fit/soybean.py`, `LEGACY_CSV`) is now silently skipped, and `extract_legacy.R`'s defaults point at the old places.
- **Behaviour checks:** also report programs that pay nowhere, or everywhere, across the input ranges (L26).
- **The refit against the legacy parameters:** write up what changed and why.
- **Data odds and ends:** Cadet's label-rate units; soybean label ranges missing for many kept products; 2023 IN Vincennes' Topsin at 4.5 fl oz/A (DI54).

### Web

- **Finish the component tests** once the design settles (Q4): loading, errors, empty and phone states, the what-if view, CSV, embed mode.
- **Playwright and axe in CI,** against fixture-backed API routes.
- **White mold's note on what isn't shown** (`web/src/lib/coverage.ts`): move it to the parameter file at white mold's next publish, so the API and the chat agent carry it.
- **Paired differences between programs,** with their own uncertainty, from the API: the "set of options" sentence compares each estimate's own interval now (D50).
- **What-if ranges from the data or the presets:** corn's realistic severities take a tenth of the chart, and alfalfa's defoliation runs past what was observed (38.75%).

### API and hosting

- **The CPN tools site** (D52): this calculator beside the other tools under one address, with a shared toolbar ([plan 11](docs/plans/11-tools-site.md)).
- **CI on GitHub Actions** running `bin/ci` on every push (the deploy workflow runs it since plan 12), and **pyright** for the Python side.
- **Rate limiting** at the edge (Cloudflare).
- **A deploy can leave the old API container serving** (seen 2026-12-24, `docs/deploy.md`): find out why the image check misses it.
- **Check the Worker's logs** after a deploy that changes the image: the `container restarting` line, the idle stop and the cold start time; then try the cheaper `lite` instance (`docs/deploy.md`).
- **Point the CPN agent at this API** in place of its own ROI port.

### Yearly

- **CPN's corn efficacy table, each February:** reread the label status and harvest restrictions (`pipeline/labels.py`, D45).

### Docs

- **The soybean foliar chapter's text on rating scales** ("as recorded: the trials did not state their scale") is older than the conversion DI51 describes: bring it up to date.
- **The maintainer's read of the trial summaries book** (not yet done as of 2026-12-20).

## Ideas, not decided

- **A trial data repository:** an app over the curated trial data, after the tools site; `trial-data/` moves to its own repo first ([plan 11](docs/plans/11-tools-site.md#later-a-trial-data-repository)).
- **The Crop Risk Tool's output mapped to the pressure classes,** for the chat agent (D21), with that tool's owners.
- **A faster corn fit.**
- **Publishing parameters from GitHub Actions:** would need the trial data somewhere private; today they are only on the maintainer's machine.
