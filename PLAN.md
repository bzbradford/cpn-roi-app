# Plan

## Handoff

**2026-12-08, end of session 1.** Everything is committed and pushed: docs, parameters, ROI core and legacy parity tests; the API (REST, MCP, Docker image); the web app wired to the API (crop specs and live results, ranked net-benefit chart, results table). `bin/dev` runs both; `bin/ci` is green.

Start next session with the **UI/UX review** (Phase 3, first item): the app works and matches the legacy layout, but the chart in particular reproduces the Shiny/plotly design rather than asking what a grower or agronomist needs to see. Then the other Phase 3 items. Waiting on others: see below.

## Open questions

None open.

## Waiting on others

Answers needed from the original analyst (corn/soybean data and fitting code; L1, L3, L5, L6, L9–L14, L19), the project lead (L7, UI edit notes, the CPN Cloudflare account) and the CPN website team (DNS, no rush). The maintainer tracks these in the gitignored `tmp/TODO.md`; record the answers here and in `docs/legacy-audit.md` as they arrive.

## Decisions

- **D1 (2026-12-08). Stack:** Python (uv, FastAPI) pipeline and API; Svelte 5 + Vite + TypeScript web app calling the same API through a generated OpenAPI client; MCP endpoint over the same operations.
- **D2 (2026-12-08). Hosting:** Cloudflare, on a shared CPN account (paid by the project): static web build on Workers, API image on Cloudflare Containers. Stay portable (plain Docker image; Posit Connect as fallback). `*.workers.dev` addresses until the CPN domain's DNS is arranged.
- **D3 (2026-12-08). No database** for now: parameters are small, versioned files in git, published by the pipeline.
- **D4 (2026-12-08). Project context lives in repo docs** (`CLAUDE.md`, `PLAN.md`, `docs/`), not in Claude's memory.
- **D5 (2026-12-08). Pipeline split:** ingest (Python) → fit (R allowed until a Python port reproduces it) → publish versioned parameter files with provenance. Yearly cost-survey ingest comes first; model refits follow when raw data arrives.
- **D6 (2026-12-08). Repo:** `github.com/bzbradford/cpn-roi-app` (the legacy app stays at `bzbradford/cpn-roi-tools`).
- **D7 (2026-12-08). Charts:** ECharts, with pure, unit-tested option builders.
- **D8 (2026-12-08). Breakeven probability** means the chance the program pays for itself in a field like the user's (coefficient uncertainty + field-level residual variance), as the current interpretation (L3). Where a crop has no residual SD yet, results say `probability_basis: mean_response`.
- **D9 (2026-12-08). Closed-form statistics:** intervals by the delta method at a stated level, probabilities by the exact normal tail; no simulation in the API (L1, L2).
- **D10 (2026-12-08). Styling:** Tailwind v4 + Bits UI (headless components). The seed-treatment tool moves to Tailwind too when it gets its API.

## Phases

### Phase 1: calculation core

- [x] Python scaffold: uv project, ruff, pytest.
- [x] Web scaffold: pnpm Svelte 5 app (`web/`) with svelte-check, Vitest, ESLint/Prettier, Tailwind v4, Bits UI; `bin/ci`.
- [ ] pyright for the Python side; CI on GitHub Actions running `bin/ci`.
- [x] Parameter file format (`cpn_roi.params`): per crop, programs with coefficients, covariance, theta, costs, applications, rate; provenance (source, data years, cost source, citation, DOI, audit notes); input ranges and presets. Validated on load (ranges, symmetric PSD covariance, unique ids).
- [x] Import today's parameters from the legacy app, checking each against the original analysis (L5–L11, L17): `pipeline/import_legacy.py`.
- [x] Parity fixtures from the legacy R functions over an input grid: `pipeline/legacy/extract_legacy.R`.
- [x] Python ROI core for corn, soybean, alfalfa (`cpn_roi.roi`), with the L1/L2/L3 fixes; parity tests explain each intended difference.

### Phase 2: API

- [x] FastAPI: list crops; a crop's programs, defaults and input schema; `POST` an ROI calculation (ranked results, inputs and defaults echoed, parameter version, citation, `probability_basis`); full parameter files.
- [x] MCP endpoint over the same operations.
- [x] Input validation with explicit ranges (the parameter files' UI ranges).
- [ ] Flags for inputs outside the observed trial data, once the ranges are known (L12).
- [x] Dockerfile.
- [ ] Cloudflare Containers deploy test (needs the CPN account); set `CPN_ROI_ALLOWED_HOSTS` there.
- [ ] Rate limiting at the edge (Cloudflare) rather than in the app.

### Phase 3: web app

- [ ] **UI/UX review before building more UI** (maintainer, 2026-12-08). The current results view ports the legacy Shiny app's charts and table faithfully, and they look like it: functional, not beautiful. Step back and design for the questions users bring ("which programs pay at my prices and disease pressure?", "how sure is that?", "what if costs or severity change?") instead of carrying over what R Shiny and plotly made easy. Consider: what the first screen should answer; how to show uncertainty and breakeven probability intuitively (not raw whiskers and unexplained point sizes); comparing a few chosen programs; how inputs and results sit together on desktop and phone; sensitivity (results across severities or prices); typography, spacing and color in the chart to match the CPN look; an embed-friendly layout. Sketch options (an artifact or a prototype branch) and agree on a direction before the items below.
- [x] App shell: crop tabs; inputs from the crop specs; cost table (unrounded defaults, L18).
- [x] Generated API client; crop specs and results from the API; results table; ranked net-benefit chart with intervals.
- [ ] Cost-vs-benefit scatter (legacy's other chart: total cost vs net benefit, with the breakeven probability shown readably, not as unexplained point size).
- [ ] CSV download of the results (legacy had copy/CSV/Excel).
- [ ] Phone layout for the results table (cards, or fewer columns) and the cost table (the Total column runs off the edge at 390 px).
- [ ] About/methods pages from the documentation drafts.
- [ ] Program selection: a checkbox per program and a select-all checkbox (with the mixed state), so a few programs can be compared at a time instead of the whole list. Separate from the cost field (a blank cost still leaves a program out); decide whether results show only the checked programs.
- [ ] Cost table: the Total column sits higher than the product cost input in each row; align them vertically.
- [ ] The UI edit notes ("Yield Preserved", "Not Profitable", tooltips, point-size legend).
- [ ] Iframe embed mode; accessibility checks; Playwright e2e.
- [ ] Production routing: the web build and `/api` on one host (a Worker serving the static build and forwarding `/api/*` to the API container, stripping the prefix).

### Phase 4: pipeline

- [ ] Cost-survey ingest (xlsx → default costs with medians, sources, year).
- [ ] Trial data ingest and model fitting per crop, when the raw data and fitting code are in hand.
- [ ] GitHub Actions: run, validate, commit parameter changes.

### Later

- Point the CPN agent at this API instead of its own `roi.py`.
