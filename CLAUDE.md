# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

CPN Fungicide ROI: a rebuild of the Crop Protection Network's Fungicide ROI Calculator (an R Shiny app on campus Posit Connect, copied with its source data into `tmp/~reference/cpn-roi-tools/`) as a Python pipeline and API with a Svelte frontend. The API is the product: the web app, the CPN chat agent and outside users all call the same endpoints, so every number has one implementation.

It is one service in the Crop Protection Network's modernization of its decision tools. Peer projects, for reference only (borrow what fits, don't copy by default):

- `../agweather2`: weather and disease/insect models (Django, Svelte via Inertia, uv workspace). Its "evaluate ported logic critically" practice applies here too.
- `../wisp3`: irrigation scheduling (Rails, Svelte via Inertia, ECharts charts with pure option builders).
- `../whats-on-your-seed-v2`: CPN seed-treatment search (static Svelte 5 site, Python uv pipeline, GitHub Actions). Closest in shape to this app's frontend.
- `tmp/~reference/cpn-agent/`: the chat agent prototype (FastAPI, Claude tool loop, MCP). It carries its own ROI port (`cpn_agent/roi.py`), which this API should replace.

## Documentation

All project context lives in the repo, not in Claude's memory, so anyone can read it.

- `README.md`: the front page for people: what the project is, how to run it, where the docs are.
- `PLAN.md`: the roadmap: what's next and what's left, a line or two per item. Read it at the start of a session. Details go in a numbered plan, not here; finished items are removed, not ticked; no session logs or handoffs.
- `docs/questions.md`: the questions (Q#, never renumbered): open (for the maintainer, for the project lead), waiting on others, and answered. A new question goes here; an answered one moves to its *Answered* section.
- `docs/decisions.md`: the decisions (D#, never renumbered; a later one says what it amends) with an index. Record a new decision here.
- `docs/methods.md`: the statistical methods: what is adopted, per pipeline step and crop, in full; the approaches tried, each in brief with why we moved on. Read it before changing a fit; update it when a decision changes a method.
- `docs/plans/`: one numbered plan per piece of work (`<n>-<topic>.md`, the next number in its `README.md`, which lists them with their status). Write one when we decide to tackle a roadmap item, keep its status line current, and freeze it when done: what stays true moves to the living docs, leftovers to `PLAN.md`.
- `docs/reviews/`: the statistical reviews and the leave-one-year-out validation report, as written (history; their outcomes are in the decisions and `docs/methods.md`).
- `docs/history/`: `pipeline-log.md`, the dated record of the fits as written at the time (still added to), and `handoffs.md`, the session handoffs up to 2026-12-20 (closed).
- `docs/legacy-audit.md`: what we found checking the legacy code and data (L# IDs, never renumbered), and what we did about each. Check it before porting anything.
- `docs/deploy.md`: the Cloudflare deployment (Worker + static assets + API container), account setup and cost.
- `pipeline/README.md`: how the pipeline runs, from trial-data exports to `params/`: each step, its modules, rules and outputs. The models and why are in `docs/methods.md`; the dated results in `docs/history/pipeline-log.md`.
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
- **Check new trial data against its protocol first.** When incoming data has a treatment protocol, or one already exists for that year, cross-reference every trial's treatment codes against it (product, rate, timing) to find inconsistencies before writing or changing the adapter (`trial-data/README.md`). A cooperator's code decides what a treatment is; without one, the product stays as written. Generics are grouped by active ingredients, apart from the brand they copy.
- **One implementation.** REST, MCP and the web app all go through `service.calculate`; the API layer only translates. A new input or crop belongs in the parameter files, not in the API code.
- **Every number is traceable.** Parameters carry their source, data years, model version and citation; API responses echo the inputs used, the defaults applied and the parameter version.
- **Statistical terms mean what they say.** An interval labelled 95% is a 95% interval; a probability states what uncertainty it includes. Prefer exact calculations to unseeded simulation.
- **Missing is null, never 0.**
- **"Non-treated", not "untreated"** (D42), in anything users read; `tests/test_terminology.py` checks.
- **Business logic stays out of `.svelte` files**: pure TypeScript in `web/src/lib/` with Vitest tests; components render state.
- **Tests never use the network.**
- **Roles by default, names by choice.** In code, docs and data, refer to people by role (the original analyst, the project lead, the maintainer), so names don't come in by accident from the source data and repos. The maintainer may be named (e.g. the repo address). Name anyone else only case by case, when it's appropriate and agreed (e.g. credits on the About page). The maintainer's action items live in the gitignored `tmp/TODO.md`.

## Frontend conventions

- Svelte 5 runes only; TypeScript strict with `noUncheckedIndexedAccess`.
- **Look:** the CPN palette and type of the seed-treatment tool (`../whats-on-your-seed-v2/src/styles/base.css`): CPN green, a dark green title band (`bg-brand-700`) with a yellow eyebrow and a lime (`accent`) rule, Roboto Condensed headings, Arial body. CPN logo and favicons in `src/assets/` (copied from that repo). Yellow is for accents on green, never text on white.
- Tailwind v4 through design tokens in `src/app.css` (`bg-surface`, `text-ink`, `text-ink-muted`, `border-line`, `border-control` for input borders (3:1 on white), `brand-*`, `accent`, `yellow`, `text-gain` / `text-loss`), not raw palette colors. ESLint enforces Tailwind's canonical class spellings; Prettier sorts classes.
- Bits UI for controls that need it (Tabs, Tooltip, RadioGroup so far); native elements where they work as well (number inputs, range sliders, tables). Range inputs go through `Slider` (a native range, ticks and labels beneath, a mark above for the default).
- Chart colors: the `--color-series-*` tokens (four, every pair checked for color-vision deficiencies) for compared programs, keyed to the program, not its rank; `gain`/`loss` only for profit and loss.
- ECharts through pure, unit-tested option builders (D7), rendered by `Chart.svelte` (loads ECharts on demand, starts once the chart has a size, passes its width to the builder for phone layouts).
- The web app talks to the API only through `src/lib/api/client.ts` at `VITE_API_URL` (default `/api`: Vite proxies it in development; in production the host routes `/api` to the API). Its types come from the API's OpenAPI schema: change the API, run `bin/types`, then fix what the type checker finds.
- Works in a cross-origin iframe; relative asset paths (`base: './'`); no CDN resources (fonts are bundled).
- Notes go on the text they explain, not on (i) buttons: `Tip` (dotted underline, pointing cursor, the note follows the pointer), a string or lines with bold labels (`TipLine`: "**Source:** …"). Dollar amounts are typed in `CostInput` ("$", to the cent, filled while empty; `decimals` for prices per unit, 4 places).
- The dev server has the Svelte inspector (Alt+X, or the button at the bottom right: click an element to open its component).
- Costs show to the cent (L18). Accessibility: every control has a label; errors are tied to their input with `aria-describedby`.
- Visual changes: make them, let the maintainer look in their own dev server, then add tests once the behaviour settles.

## Layout

Module docstrings hold the rules; this is the map.

- `src/cpn_roi/`: `params.py` (the parameter file schema, validated on load; `CPN_ROI_PARAMS_DIR` overrides where files are read from), `roi.py` (the closed-form calculation), `service.py` (`calculate` and `sweep`: validation, defaults, ranking, flags, the main disease (D27); the one entry point for every client), `efficacy.py` (efficacy by disease, D26: schema and `query`), `products.py` (the product catalog's schema, D41; `application_cost` / `program_cost`, the one pricing rule; `part_problems`).
- `src/cpn_roi/api/`: `app.py` (FastAPI, the `/v1/...` routes, `GET /v1/products` the catalog; MCP mounted at `/mcp`), `models.py` (request models built from each crop's parameter file, so OpenAPI carries the published units, ranges, defaults and class ids), `mcp.py` (the MCP tools over the same service, `get_products` among them; `CPN_ROI_ALLOWED_HOSTS` sets the hosts for DNS-rebinding protection, `*` turns it off).
- `Dockerfile`: the API image (uvicorn on 8080, params baked in; `CPN_ROI_ROOT_PATH` when served under a prefix the proxy doesn't strip).
- `worker/`: the Cloudflare deployment, its own pnpm package (`docs/deploy.md`); `.github/workflows/deploy.yml`, run by hand. `trials.wrangler.jsonc`: the trial summaries' own static site (`trials.cpn-tools.workers.dev`), deployed separately by `bin/publish-summaries`, never by CI.
- `params/<crop>.json`, `params/efficacy/<crop>.json`: published parameters and efficacy. `params/products.json`: the product catalog (`pipeline/products.py`), published before the crops (their parts are checked against it); new prices are a catalog publish, then an image redeploy. Generated: change the pipeline, never the file.
- `pipeline/`: ingest, fits, the Bayesian model, publish, efficacy, validation and the trial summaries (`pipeline/summaries/` → `reports/trial-summaries/`, Quarto): every step, its modules and outputs in `pipeline/README.md`. `pipeline/data/` (gitignored) is its only input, copied from `trial-data/exports/` by `bin/import-trial-data`; `build/` (gitignored) its working output. `fit/explore/` holds exploratory scripts, not on the pipeline's path. `legacy/`: the legacy app's snapshot (do not edit), its parameters and the parity fixtures' extractor.
- `tests/`: pytest; `fixtures/legacy/` holds the legacy app's outputs over input grids.
- `web/`: the Svelte app, its own pnpm package. `src/lib/`: pure TypeScript with Vitest tests (`api/client.ts` the only way to the API, `api/schema.d.ts` generated; `catalog.ts`, `inputs.ts`, `compare.ts`, `summary.ts`, `what-if.ts`, `csv.ts`, `embed.ts` (iframe mode, `cpn-roi:resize`), `format.ts`, `products.ts` (prices, the pricing rule as the API's, checks, notes), `slider.ts`, `tip.ts`, `charts/` the pure option builders) and the runes glue (`*.svelte.ts`; `product-prices.svelte.ts` the price store shared across the crop tabs). `src/components/`: render state (`Slider.svelte`, `Tip.svelte`, `CostInput.svelte` among them), component tests beside them through `src/test/render.ts`. `src/app.css`: Tailwind entry and design tokens. `openapi.json` and `src/test/fixtures/` are generated by `bin/types` (among them a request at non-default prices with its response: the pricing parity test).
- `trial-data/`: the separate curation project (run `uv` from inside it). Nothing in the ROI code imports from it.
- `bin/`: `dev`, `ci` (every check, Python then web), `types` (after any API change; `--check` in CI), `import-trial-data`, `publish-summaries` (render and deploy the trial summaries to their own site, D31).

## Commands

```bash
uv sync                                          # Python environment
uv run pytest                                    # tests
uv run ruff format . && uv run ruff check --fix . # format and lint
uv run uvicorn cpn_roi.api.app:app --reload      # API on :8000; docs at /docs, MCP at /mcp/
docker build -t cpn-roi-api .                    # API image (serves on 8080)
uv run python -m pipeline.import_legacy          # rewrite pipeline/legacy/params/ from the legacy snapshot
Rscript --vanilla pipeline/legacy/extract_legacy.R  # re-snapshot the legacy app and regenerate parity fixtures (slow: ~15 min; --snapshot-only skips the fixtures)
bin/dev                                          # API (:8000 or next free; reloads on src/ and params/ changes) + web (:5173 or next free, proxying /api to it)
bin/types                                        # after changing the API: web types and fixtures
bin/publish-summaries [--preview]                # render the trial summaries, deploy them to trials.cpn-tools.workers.dev (a separate deploy: after new exports, corn's efficacy refit or summaries changes)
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
uv run python -m pipeline.products [--write]     # the product catalog (prices from the cost surveys) → params/products.json with --write (then bin/types); from a clean commit, before the crops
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

Run R from the repo root with `--vanilla`: inside `tmp/~reference/cpn-roi-tools/app` its `.Rprofile` bootstraps renv.
