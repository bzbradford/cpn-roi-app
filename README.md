# CPN Fungicide ROI

A calculator for whether a foliar fungicide pays in corn, soybean (white mold, and foliar diseases: two models) and alfalfa, for the [Crop Protection Network](https://cropprotectionnetwork.org). For a field's expected yield, crop price, disease pressure and costs, it gives each fungicide program's expected return per acre, an interval on it and the chance it pays for itself. The numbers come from multi-state, multi-year university fungicide trials, refitted from the trials' plot data.

This rebuilds the Crop Protection Network's Fungicide ROI Calculator, an R Shiny app (`bzbradford/cpn-roi-tools`), as three parts:

- **Pipeline** (`pipeline/`, Python): curated trial data → yield-response models (a meta-analytic mixed model, published from its Bayesian fit) → versioned parameter files in `params/`, each number with its source, data years and model version.
- **API** (`src/cpn_roi/`, FastAPI): the ROI calculation in closed form from those files, with OpenAPI docs and the same operations as MCP tools. The web app, the CPN chat agent and anyone else call the same endpoints.
- **Web app** (`web/`, Svelte 5): a static site calling the API; it also works embedded in an iframe.

The trial data are curated in a separate project, `cpn-trial-data`, cloned beside this one. This is one of the CPN tools: `cpn-tools-site` holds the site they share, the common look, and the plan for them together.

Live (preview): https://tools.cpn-tools.workers.dev/fungicide-roi/, with its API docs at `/fungicide-roi/api/docs` (Cloudflare Workers and Containers; `docs/deploy.md`). The trial summaries: https://tools.cpn-tools.workers.dev/trial-summaries/ (a separate deploy, `bin/publish-summaries`). Both also answer at their own addresses, `roi.` and `trials.cpn-tools.workers.dev`, without the tools' toolbar.

## Running it

Needs [uv](https://docs.astral.sh/uv/) (Python 3.13), Node with [pnpm](https://pnpm.io), and Docker for the API image.

```bash
uv sync                         # Python environment
(cd web && pnpm install)        # web dependencies
bin/dev                         # API on :8000 and the web app on :5173 (next free ports)
bin/ci                          # every check: Python tests and lint, then the web app's
```

The API alone: `uv run uvicorn cpn_roi.api.app:app --reload`, with its docs at `/docs` and MCP at `/mcp/`. For example:

```bash
curl -s localhost:8000/v1/crops
curl -s -X POST localhost:8000/v1/roi/corn -H 'content-type: application/json' -d '{}'   # every input at its default
curl -s localhost:8000/v1/products                                                       # one price per product and unit
curl -s -X POST localhost:8000/v1/roi/corn -H 'content-type: application/json' \
  -d '{"product_prices": {"trivapro": 1.6}, "default_price_change": 5}'   # Trivapro at $1.60/fl oz, other defaults +5%
```

Running the pipeline needs the trial data, which are not in the repo (`../cpn-trial-data/README.md`); the published parameter files are. Its commands, in order, are in `pipeline/README.md`.

## Documentation

- `PLAN.md`: the roadmap; `docs/plans/`: a numbered plan per piece of work.
- `docs/questions.md`: open questions, what waits on others, and the answered ones.
- `docs/methods.md`: how the numbers are made: the models in force, per crop, and the approaches tried.
- `docs/decisions.md`: the decisions (D#).
- `pipeline/README.md`: how the pipeline runs, step by step.
- `docs/legacy-audit.md`: what checking the legacy app's code and data found (L#).
- `docs/source-data.md`: the trial data and original analyses per crop.
- `docs/deploy.md`: the Cloudflare deployment.
- `../cpn-trial-data/README.md`: the trial-data curation project.
- `../cpn-tools-site/PLAN.md` and `docs/`: the tools as a set.
- `CLAUDE.md`: conventions and the repository layout (written for Claude Code, useful to anyone working in the code).
