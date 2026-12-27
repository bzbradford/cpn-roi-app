# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

CPN Fungicide ROI: a rebuild of the Crop Protection Network's Fungicide ROI Calculator (an R Shiny app on campus Posit Connect, copied with its source data into `tmp/~reference/cpn-roi-tools/`) as a Python pipeline and API with a Svelte frontend. The API is the product: the web app, the CPN chat agent and outside users all call the same endpoints, so every number has one implementation.

It is one of the Crop Protection Network's decision tools, served together at https://tools.cpn-tools.workers.dev. `../cpn-tools-site/CLAUDE.md` describes the set, how the repos depend on each other and the conventions they share; its `PLAN.md` is the plan for them together. Read both before work that touches more than this app.

- `../cpn-tools-site`: the parent site, the router (this app is under `/fungicide-roi/`, the trial summaries under `/trial-summaries/`) and the shared look, `@cpn/ui`.
- `../cpn-trial-data`: the curated trial data, whose exports the pipeline reads.

Other projects, for reference only (borrow what fits, don't copy by default):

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
- `docs/reviews/`: the statistical reviews, the leave-one-year-out validation report and the whole-app review's eight reports (`2026-12-23-app-review/`), as written (history; their outcomes are in the decisions and `docs/methods.md`).
- `docs/history/`: `pipeline-log.md`, the dated record of the fits as written at the time (still added to), and `handoffs.md`, the session handoffs up to 2026-12-20 (closed).
- `docs/legacy-audit.md`: what we found checking the legacy code and data (L# IDs, never renumbered), and what we did about each. Check it before porting anything.
- `docs/deploy.md`: the Cloudflare deployment (Worker + static assets + API container), the trial summaries' own deploy, account setup and cost.
- `pipeline/README.md`: how the pipeline runs, from trial-data exports to `params/`: each step, its modules, rules and outputs. The models and why are in `docs/methods.md`; the dated results in `docs/history/pipeline-log.md`.
- `docs/source-data.md`: the trial data and original analyses per crop, where each legacy parameter comes from, and what's missing for a reproducible pipeline.
- `../cpn-trial-data`: the trial-data curation project, its own repo since 2026-12-27 (cloned beside this one, or `$CPN_TRIAL_DATA`; `pipeline/trial_data.py`). Its `README.md` (workflow, export contract), `problems.md` (problems in the data and the original analyses, DI#) and `questions.md` (for the trial teams).
- `tmp/`: gitignored reference material (legacy app, the original analysis repos, cost surveys, UI edit notes, the agent prototype) and the maintainer's private `tmp/TODO.md`. Read-only.

## Architecture

- **Pipeline** (`pipeline/`, Python): trial data and cost surveys → fitted, validated models → versioned parameter files in `params/` (committed, generated: change the pipeline, never the file). Python only; R is a test oracle (D14).
- **API** (`src/cpn_roi/`, FastAPI, Python 3.13): stateless ROI calculations from `params/`, as REST and MCP. No database unless a need appears.
- **Web** (`web/`, Svelte 5 runes, Vite, TypeScript strict): a static build calling the API through its generated client. Must work inside a cross-origin iframe.
- **Hosting:** Cloudflare (`worker/`, `docs/deploy.md`). Keep everything deployable elsewhere: the API is a plain Docker image.

## Rules

- **Evaluate ported code and data critically.** Most of the legacy work predates careful review. Before porting a calculation, a parameter or a default, check it against its source (the original analysis code, the papers, the cost surveys), then keep, fix or replace it, and record the finding in `docs/legacy-audit.md`. A parity test against the legacy R output tells us where we differ and why; it is not a requirement to match.
- **Check new trial data against its protocol first.** When incoming data has a treatment protocol, or one already exists for that year, cross-reference every trial's treatment codes against it (product, rate, timing) to find inconsistencies before writing or changing the adapter (`../cpn-trial-data/README.md`). A cooperator's code decides what a treatment is; without one, the product stays as written. Generics are grouped by active ingredients, apart from the brand they copy.
- **One implementation.** REST, MCP and the web app all go through `service.calculate`; the API layer only translates. A new input or crop belongs in the parameter files, not in the API code.
- **Every number is traceable.** Parameters carry their source, data years, model version and citation; API responses echo the inputs used, the defaults applied and the parameter version.
- **Statistical terms mean what they say.** An interval labelled 95% is a 95% interval; a probability states what uncertainty it includes. Prefer exact calculations to unseeded simulation.
- **Missing is null, never 0.**
- **Options, not a winner** (D50). Programs are grouped by whether they are expected to pay (`service.pay_group`, the only place with the rule); no text, field or tile names a single best program, and no wording presents the order as a recommendation.
- **"Non-treated", not "untreated"** (D42), in anything users read; `tests/test_terminology.py` checks.
- **Business logic stays out of `.svelte` files**: pure TypeScript in `web/src/lib/` with Vitest tests; components render state.
- **Tests never use the network.**
- **Roles by default, names by choice.** In code, docs and data, refer to people by role (the original analyst, the project lead, the maintainer), so names don't come in by accident from the source data and repos. The maintainer may be named (e.g. the repo address). Name anyone else only case by case, when it's appropriate and agreed (e.g. credits on the About page). The maintainer's action items live in the gitignored `tmp/TODO.md`.

## Frontend conventions

- **Look:** the toolbar, title band, fonts, logos and shared Tailwind v4 tokens come from `@cpn/ui` (`../cpn-tools-site/packages/cpn-ui`, pinned to a commit in `web/package.json`); the results' own tokens are in `src/app.css`. Use the tokens (`bg-surface`, `text-ink`, `border-control`, `text-gain` …), not raw palette colors. Yellow is for accents on green, never text on white.
- **Controls:** Bits UI where a control needs it (Tabs, Tooltip, RadioGroup), else native elements. Range inputs go through `Slider`, dollar amounts through `CostInput` (to the cent, L18; `decimals` for prices per unit), notes through `Tip` on the text they explain, not on (i) buttons.
- **Charts:** ECharts through pure, unit-tested option builders (`src/lib/charts/`, D7), rendered by `Chart.svelte`. `--color-series-*` for compared programs, keyed to the program, not its rank; `gain`/`loss` only for profit and loss.
- **The API** is called only through `src/lib/api/client.ts` (`/api`, or `/fungicide-roi/api` on the tools site: `src/lib/tools-site.ts`). After an API change, run `bin/types`, then fix what the type checker finds.
- **The iframe:** relative asset paths (`base: './'`), no CDN resources.
- **Accessibility:** every control has a label; errors are tied to their input with `aria-describedby`.
- **Visual changes:** make them, let the maintainer look in their own dev server, then add tests once the behaviour settles.

## Layout

Module docstrings and header comments hold the details; this is the map.

- `src/cpn_roi/`: `service.py` (`calculate`, `sweep`: the one entry point for every client), `roi.py` (the closed-form calculation), `params.py` (the parameter files' schema), `products.py` (the catalog's schema and the one pricing rule, D41), `efficacy.py` (D26), `labels.py` (D45). `api/`: the REST routes, the request models built from the parameter files, the MCP tools at `/mcp`. Environment: `CPN_ROI_PARAMS_DIR`, `CPN_ROI_ALLOWED_HOSTS`, `CPN_ROI_ROOT_PATH`.
- `params/`: `<crop>.json`, `efficacy/<crop>.json`, `labels/<crop>.json` (label status by disease, D45), `products.json` (the product catalog: published before the crops; new prices are a catalog publish and an image redeploy).
- `pipeline/`: every step, module, command and output in `pipeline/README.md`. `data/` (its only input) and `build/` (its output) are gitignored; `fit/explore/` is off the pipeline's path; `legacy/` holds the legacy app's snapshot (do not edit).
- `reports/trial-summaries/`: the Quarto book's sources; the built book is its own site (D31).
- `tests/`: pytest; `fixtures/legacy/` holds the legacy app's outputs over input grids.
- `web/src/`: `lib/` pure TypeScript and its tests, plus the runes state (`*.svelte.ts`); `components/` render state, tests beside them. `api/schema.d.ts`, `openapi.json` and `test/fixtures/` are generated by `bin/types`.
- `worker/`: the Cloudflare Worker and its configs, its own pnpm package; CI deploys by hand (`.github/workflows/deploy.yml`).

## Commands

```bash
uv sync                        # Python environment
bin/dev                        # API (:8000 or next free) + web (:5173 or next free)
bin/ci                         # every check, Python then web
bin/types                      # after changing the API: web types and fixtures
uv run pytest                  # Python tests (-m slow: the sampler's, over a minute; bin/ci runs both)
uv run ruff format . && uv run ruff check --fix .
(cd web && pnpm check)         # svelte-check + tsc; also pnpm test, pnpm lint, pnpm format
(cd worker && pnpm dev)        # the deployed shape locally (Docker), :8787; pnpm run deploy deploys
bin/publish-summaries          # render and deploy the trial summaries (--preview: serve only)
bin/import-trial-data          # ../cpn-trial-data/exports/ → pipeline/data/
```

The pipeline's commands, in order, are in `pipeline/README.md`. Publishing runs from a clean commit, then `bin/types`.
