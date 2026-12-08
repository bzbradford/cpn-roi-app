# Plan

## Handoff

**2026-12-08, session 1.** Repo created locally (`main`, nothing committed; GitHub remote `bzbradford/cpn-roi-app` not created yet). In place:

- `CLAUDE.md`, this plan, `docs/legacy-audit.md` (L1–L19).
- Python project (uv, Python 3.13, ruff, pytest): `src/cpn_roi/params.py` (parameter file schema, validated on load), `src/cpn_roi/roi.py` (closed-form ROI core).
- `params/{corn,soybean,alfalfa}.json`, written by `pipeline/import_legacy.py` from the legacy snapshot in `pipeline/legacy/snapshot/`, with provenance and audit notes.
- `pipeline/legacy/extract_legacy.R`: snapshots the legacy parameters and runs the legacy R functions themselves over input grids → `tests/fixtures/legacy/*.csv`. `tests/test_legacy_parity.py` compares: point estimates identical; exact breakeven probabilities agree with the legacy simulation within Monte Carlo error; the legacy "95% CI" confirmed as ±1 SE on both coefficients (L1).

Next: Phase 1's web scaffold, then Phase 2 (API).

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
- [ ] Web scaffold: pnpm Svelte 5 app (`web/`) with svelte-check, Vitest, ESLint/Prettier; `bin/ci`; pyright.
- [x] Parameter file format (`cpn_roi.params`): per crop, programs with coefficients, covariance, theta, costs, applications, rate; provenance (source, data years, cost source, citation, DOI, audit notes); input ranges and presets. Validated on load (ranges, symmetric PSD covariance, unique ids).
- [x] Import today's parameters from the legacy app, checking each against the original analysis (L5–L11, L17): `pipeline/import_legacy.py`.
- [x] Parity fixtures from the legacy R functions over an input grid: `pipeline/legacy/extract_legacy.R`.
- [x] Python ROI core for corn, soybean, alfalfa (`cpn_roi.roi`), with the L1/L2/L3 fixes; parity tests explain each intended difference.

### Phase 2: API

- [ ] FastAPI: list crops; a crop's programs, defaults and input schema; `POST` an ROI calculation (ranked results, inputs and defaults echoed, parameter version, citation, `probability_basis`); metadata.
- [ ] MCP endpoint over the same operations.
- [ ] Input validation with explicit ranges; flags for inputs outside the data (L12).
- [ ] Dockerfile; Cloudflare Containers deploy test.

### Phase 3: web app

- [ ] Generated API client; crop tabs; inputs; cost table (unrounded defaults, L18); results table and cost-vs-benefit chart (ECharts); about/methods pages from the documentation drafts.
- [ ] The UI edit notes ("Yield Preserved", "Not Profitable", tooltips, point-size legend).
- [ ] Iframe embed mode; accessibility checks; Playwright e2e.

### Phase 4: pipeline

- [ ] Cost-survey ingest (xlsx → default costs with medians, sources, year).
- [ ] Trial data ingest and model fitting per crop, when the raw data and fitting code are in hand.
- [ ] GitHub Actions: run, validate, commit parameter changes.

### Later

- Point the CPN agent at this API instead of its own `roi.py`.
