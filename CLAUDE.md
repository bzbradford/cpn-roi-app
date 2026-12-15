# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

CPN Fungicide ROI: a rebuild of the Crop Protection Network's Fungicide ROI Calculator (an R Shiny app on campus Posit Connect, copied with its source data into `tmp/cpn-roi-tools/`) as a Python pipeline and API with a Svelte frontend. The API is the product: the web app, the CPN chat agent and outside users all call the same endpoints, so every number has one implementation.

It is one service in the Crop Protection Network's modernization of its decision tools. Peer projects, for reference only (borrow what fits, don't copy by default):

- `../agweather2`: weather and disease/insect models (Django, Svelte via Inertia, uv workspace). Its "evaluate ported logic critically" practice applies here too.
- `../wisp3`: irrigation scheduling (Rails, Svelte via Inertia, ECharts charts with pure option builders).
- `../whats-on-your-seed-v2`: CPN seed-treatment search (static Svelte 5 site, Python uv pipeline, GitHub Actions). Closest in shape to this app's frontend.
- `tmp/cpn-agent/`: the chat agent prototype (FastAPI, Claude tool loop, MCP). It carries its own ROI port (`cpn_agent/roi.py`), which this API should replace.

## Documentation

All project context lives in the repo, not in Claude's memory, so anyone can read it.

- `PLAN.md`: where things stand. **Handoff** first (rewrite it at the end of each session), then open questions for the maintainer, decisions, what waits on others, and the phased work. Read it at the start of a session.
- `docs/legacy-audit.md`: what we found checking the legacy code and data (L# IDs, never renumbered), and what we did about each. Check it before porting anything.
- `docs/deploy.md`: the Cloudflare deployment (Worker + static assets + API container), account setup and cost.
- `pipeline/README.md`: the pipeline from trial-data exports to `params/`, the fitting methods (the mixed model, θ, checks), what the fits showed, and the statistical strategy ahead (D16). Read it before changing a fit.
- `docs/source-data.md`: the trial data and original analyses per crop, where each legacy parameter comes from, and what's missing for a reproducible pipeline.
- `trial-data/`: the trial-data curation project, self-contained (own `pyproject.toml`, README, docs) so it can move to its own repo later. Its `README.md` (workflow, export contract), `problems.md` (problems in the data and the original analyses, DI#), `questions.md` (for the trial teams), `docs/data-inventory.md` (what we hold) and `docs/data-template.md` (the one-workbook-per-trial format).
- `tmp/`: gitignored reference material (legacy app, the original analysis repos, cost surveys, UI edit notes, the agent prototype) and the maintainer's private `tmp/TODO.md`. Read-only.

## Target architecture

- **Pipeline** (`pipeline/`, Python, uv): ingest trial data and cost surveys, fit or import the yield-response models, validate, and publish versioned parameter files (`params/`, committed, generated: never hand-edit). Model fitting may call R until a Python port reproduces it.
- **API** (`api/`, FastAPI, Python 3.13, uv): stateless ROI calculations from the published parameters; OpenAPI docs; the same operations exposed as MCP tools. No database unless a need appears.
- **Web** (`web/`, Svelte 5 runes + Vite + TypeScript strict, pnpm): static build, calls the API through a client generated from its OpenAPI schema. Must work inside a cross-origin iframe (the CPN site embeds it).
- **Hosting:** Cloudflare (Workers static assets for the web build, Cloudflare Containers for the API image, $5/mo plan approved). Keep everything deployable elsewhere (a plain Docker image), e.g. campus Posit Connect as a fallback.

## Rules

- **Evaluate ported code and data critically.** Most of the legacy work predates careful review. Before porting a calculation, a parameter or a default, check it against its source (the original analysis code, the papers, the cost surveys), then keep, fix or replace it, and record the finding in `docs/legacy-audit.md`. A parity test against the legacy R output tells us where we differ and why; it is not a requirement to match.
- **One implementation.** REST, MCP and the web app all go through `service.calculate`; the API layer only translates. A new input or crop belongs in the parameter files, not in the API code.
- **Every number is traceable.** Parameters carry their source, data years, model version and citation; API responses echo the inputs used, the defaults applied and the parameter version.
- **Statistical terms mean what they say.** An interval labelled 95% is a 95% interval; a probability states what uncertainty it includes. Prefer exact calculations to unseeded simulation.
- **Missing is null, never 0.**
- **Business logic stays out of `.svelte` files**: pure TypeScript in `web/src/lib/` with Vitest tests; components render state.
- **Tests never use the network.**
- **Roles by default, names by choice.** In code, docs and data, refer to people by role (the original analyst, the project lead, the maintainer), so names don't come in by accident from the source data and repos. The maintainer may be named (e.g. the repo address). Name anyone else only case by case, when it's appropriate and agreed (e.g. credits on the About page). The maintainer's action items live in the gitignored `tmp/TODO.md`.

## Frontend conventions

- Svelte 5 runes only; TypeScript strict with `noUncheckedIndexedAccess`.
- **Look:** the CPN palette and type of the seed-treatment tool (`../whats-on-your-seed-v2/src/styles/base.css`): CPN green, a dark green title band (`bg-brand-700`) with a yellow eyebrow and a lime (`accent`) rule, Roboto Condensed headings, Arial body. CPN logo and favicons in `src/assets/` (copied from that repo). Yellow is for accents on green, never text on white.
- Tailwind v4 through design tokens in `src/app.css` (`bg-surface`, `text-ink`, `text-ink-muted`, `border-line`, `border-control` for input borders (3:1 on white), `brand-*`, `accent`, `yellow`, `text-gain` / `text-loss`), not raw palette colors. ESLint enforces Tailwind's canonical class spellings; Prettier sorts classes.
- Bits UI for controls that need it (Tabs, Tooltip, RadioGroup so far); native elements where they work as well (number inputs, range sliders, tables).
- Chart colors: the `--color-series-*` tokens (four, every pair checked for color-vision deficiencies) for compared programs, keyed to the program, not its rank; `gain`/`loss` only for profit and loss.
- ECharts through pure, unit-tested option builders (D7), rendered by `Chart.svelte` (loads ECharts on demand, starts once the chart has a size, passes its width to the builder for phone layouts).
- The web app talks to the API only through `src/lib/api/client.ts` at `VITE_API_URL` (default `/api`: Vite proxies it in development; in production the host routes `/api` to the API). Its types come from the API's OpenAPI schema: change the API, run `bin/types`, then fix what the type checker finds.
- Works in a cross-origin iframe; relative asset paths (`base: './'`); no CDN resources (fonts are bundled).
- Costs show to the cent (L18). Accessibility: every control has a label; errors are tied to their input with `aria-describedby`.
- Visual changes: make them, let the maintainer look in their own dev server, then add tests once the behaviour settles.

## Layout

- `src/cpn_roi/`: `params.py` (parameter file schema, validated on load: the response form as data (terms from inputs, scales, indicators and θ factors), per program coefficients with their full covariance, θ, a term's `field_variance` where a random slope varies it by site (D30), observed input ranges, data summary and a default cost or null; the crop's field SD, pressure classes, inputs and provenance (with a caution on the crop's evidence as a whole, or null: the API returns it with every result); the diseases a request may name, each with its θ key in every program's θ (D27); `CPN_ROI_PARAMS_DIR` overrides where the files are read from), `roi.py` (the closed-form ROI calculation: any form's terms, x·β with √(xᵀCx), the chance to break even as the exact normal tail with the field SD, √(σ(S)² + Σ field_variance · x²) per program), `service.py` (`calculate`: inputs by parameter-file name and unit, or a pressure class for the severity input, and optionally the main disease where the crop offers one (D27: `for_disease` swaps in the program's θ for it); validation, defaults, ranking, per-program flags (outside the observed range, thin data), programs left out with the reason; the one entry point for every client; `sweep` repeats it across values of one input, for what-if questions).
- `src/cpn_roi/efficacy.py`: fungicide efficacy by disease (D26): the schema of `params/efficacy/<crop>.json`, validated on load, and `query` (narrow to a disease or program), the one implementation REST and MCP serve.
- `src/cpn_roi/api/`: `app.py` (FastAPI: `/v1/crops`, `/v1/crops/{crop}`, `/v1/crops/{crop}/parameters`, `POST /v1/roi/{crop}`, `POST /v1/roi/{crop}/sweep`, `/v1/efficacy`, `/v1/efficacy/{crop}?disease=&program=`; MCP mounted at `/mcp`), `models.py` (request models built from each crop's parameter file, so OpenAPI carries the published units, ranges, defaults and pressure-class ids; response models), `mcp.py` (tools `list_crops`, `get_crop`, `calculate_roi`, `sweep_roi`, `get_efficacy`, calling the same service; `CPN_ROI_ALLOWED_HOSTS` sets the deployed hosts for DNS-rebinding protection, `*` turns it off).
- `Dockerfile`: the API image (uvicorn on 8080, params baked in; `CPN_ROI_ROOT_PATH` when served under a prefix that the proxy doesn't strip).
- `worker/`: the Cloudflare deployment (its own pnpm package; `docs/deploy.md`): `wrangler.jsonc` and `src/index.ts`, the Worker serving `web/dist` as static assets and forwarding `/api/*` unchanged to the API container, run by a Durable Object (the `durable_object` scheduling policy: start, health wait and the idle stop by alarm written out there; it logs starts and stops). `.github/workflows/deploy.yml` deploys it, run by hand.
- `params/<crop>.json`: published parameters (generated: change the pipeline, never the file). `params/efficacy/<crop>.json`: published efficacy by disease (generated by `pipeline/publish_efficacy.py`).
- `pipeline/`: `publish.py` (fit.json + the Bayesian posterior summaries → `params/<crop>.json`, a new version; gates: sampler convergence, calibration and the curves' shape; REML beside the posterior, the field SD, zero at zero and prior sensitivity recorded as diagnostics, D28; `build/<crop>/publish.md`); `validate.py` (leave-one-year-out validation of the published models, every rule frozen: `build/<crop>/validation.md`); `import_legacy.py` (the legacy app's parameters from its snapshot → `pipeline/legacy/params/`, for the parity tests, the fits' comparisons and the publish step's costs and labels); `ingest.py` (the trial-data exports in `pipeline/data/` → `pipeline/build/<crop>/trials.csv`, one row per trial × program with treated and check means, plot counts and MSE; `load` reads it back checked; corn also `diseases.csv`, the same per disease rated, read by `load_diseases`; `build/` is gitignored); `legacy/compare_ingest.py` (that table vs the legacy per-trial datasets); `fit/` (the model fits, D14: `lmm.py` the REML mixed model with program-level random coefficients and trial intercepts, checked against lme4 by `fit/oracle/`; `theta.py` disease control; `prepare.py` published programs, responses, data summaries, the publishing thresholds and the design's random groupings (`random_groups`, D22); `checks.py` the per-program behaviour checks; `report.py` writes `build/<crop>/fit.json` and `report.md`; `meta.py` the meta-analytic model (random slopes on groupings via `slopes`, D30); `response.py` forms, moderators and pressure classes; `efficacy.py` percent control by program × disease (corn, D26: a meta-analytic model on log θ → `build/corn/efficacy.json`, `efficacy.md`), published by `pipeline/publish_efficacy.py`; `bayes.py` the Bayesian hierarchical model (NumPyro, the `bayes` dependency group; one prior on the groupings' total SD, D23): the comparison report and the posterior summaries `publish.py` publishes; `<crop>.py` one per crop; `explore/` exploratory scripts, not on the pipeline's path: among them the statistics ideas of `docs/plans/20261214-statistics-ideas.md`, CR2 robust SEs `robust.py`, `profiles.py`, `corn_slopes.py`); `legacy/extract_legacy.R` (snapshot + parity fixtures from the legacy R functions); `legacy/snapshot/` (its output, do not edit); `legacy/params/` (the legacy parameters, from `import_legacy.py`).
- `tests/`: pytest; `fixtures/legacy/` holds the legacy app's outputs over input grids.
- `web/`: the Svelte app (its own pnpm package). `src/lib/` pure TypeScript with Vitest tests: `api/client.ts` (openapi-fetch client and types; `api/schema.d.ts` is generated), `catalog.ts` (crop specs from the API), `inputs.ts` (input and cost rules, program selection, the main disease (D27), the sidebar tabs' attention markers, the ROI request), `compare.ts` (checked programs first, unchecked ones muted after them), `summary.ts` (the answer above the charts), `what-if.ts` (which input to vary), `csv.ts` (results download), `embed.ts` (iframe mode: no CPN header, height posted to the parent as `cpn-roi:resize`), `charts/` (ECharts setup, palette, pure option builders: `netBenefit.ts` ranking, `costBenefit.ts`, `whatIf.ts`), `format.ts`. Runes glue: `crop-state.svelte.ts` (one crop's choices), `roi-query.svelte.ts` (debounced, cancelling calls to the calculator and its sweep) and `what-if.svelte.ts` (the what-if view's choices). `src/components/` render state (the sidebar, `CropPanel.svelte`, is two tabs: your field and program costs) (component tests beside them, rendered through `src/test/render.ts`, which adds the app's providers); `src/app.css` Tailwind entry and design tokens. `openapi.json` and `src/test/fixtures/` (crop specs, ROI responses, a sweep and corn's efficacy) are generated from the API by `bin/types`.
- `bin/types`: regenerate the web app's API types and fixtures after any API change (`--check` in CI).
- `trial-data/`: separate project (run `uv` from inside it): `curation/` (collect, adapters, schema, validator, export), `data/` (gitignored trial data per crop system), `exports/<system>/` (the hand-off). Nothing in the ROI code imports from it.
- `pipeline/summaries/` + `reports/trial-summaries/`: the trial summaries (D16), a Quarto book describing the cleaned trial data, a chapter per crop system (coverage, disease pressure, observed yield response by program and pressure class, data quality, trial list); descriptive, not the fit, except corn's section on control by disease, from `build/corn/efficacy.json` (skipped when absent). `data.py` tables (tested), `figures.py` matplotlib, `book.py` writes the chapters beside the static sources in `reports/trial-summaries/` and renders to `pipeline/build/summaries/book/` (gitignored). Needs Quarto and the `summaries` dependency group.
- `pipeline/data/`: the ROI pipeline's input, per-system exports copied from `trial-data/exports/` by `bin/import-trial-data` (gitignored). The pipeline reads only this.
- `bin/ci`: every check, Python then web.

## Commands

```bash
uv sync                                          # Python environment
uv run pytest                                    # tests
uv run ruff format . && uv run ruff check --fix . # format and lint
uv run uvicorn cpn_roi.api.app:app --reload      # API on :8000; docs at /docs, MCP at /mcp/
docker build -t cpn-roi-api .                    # API image (serves on 8080)
uv run python -m pipeline.import_legacy          # rewrite pipeline/legacy/params/ from the legacy snapshot
Rscript --vanilla pipeline/legacy/extract_legacy.R  # re-snapshot the legacy app and regenerate parity fixtures (slow: ~15 min; --snapshot-only skips the fixtures)
bin/dev                                          # API (:8000 or next free) + web (:5173 or next free, proxying /api to it)
bin/types                                        # after changing the API: web types and fixtures
bin/import-trial-data                            # copy trial-data/exports/<system>/ into pipeline/data/ (checksums verified)
uv run python -m pipeline.ingest                 # pipeline/data/ → pipeline/build/<crop>/trials.csv (per-trial table)
uv run python -m pipeline.legacy.compare_ingest  # that table vs the legacy per-trial datasets
uv run python -m pipeline.fit.<crop>             # fit one crop → pipeline/build/<crop>/fit.json, report.md
uv run --group summaries python -m pipeline.summaries [CROP ...]  # trial summaries (Quarto, ~25 s) → pipeline/build/summaries/book/index.html
uv run --group bayes python -m pipeline.fit.bayes <crop|all>  # Bayesian model vs REML → build/<crop>/bayes.md
uv run --group bayes python -m pipeline.publish [crop ...]   # fit.json + posterior → params/<crop>.json (then bin/types); from a clean commit
uv run python -m pipeline.validate [crop ...]    # leave-one-year-out validation → build/<crop>/validation.md
uv run python -m pipeline.fit.efficacy           # corn efficacy by disease → build/corn/efficacy.json, efficacy.md (~8 min; --quick skips the sensitivity refits)
uv run python -m pipeline.publish_efficacy       # efficacy.json → params/efficacy/corn.json (then bin/types); from a clean commit
Rscript --vanilla pipeline/fit/oracle/lme4_fixture.R  # regenerate the lme4 oracle fixture for the mixed model
bin/ci                                           # everything CI checks
(cd worker && pnpm dev)                          # the deployed shape locally: Worker + assets + the API container (Docker), :8787
(cd worker && pnpm run deploy)                   # deploy to Cloudflare (Docker; `npx wrangler login` once)

cd web
pnpm dev                                         # Vite dev server
pnpm check                                       # svelte-check + tsc
pnpm test                                        # vitest
pnpm lint / pnpm format                          # prettier + eslint (incl. Tailwind class rules)
```

Run R from the repo root with `--vanilla`: inside `tmp/cpn-roi-tools/app` its `.Rprofile` bootstraps renv.
