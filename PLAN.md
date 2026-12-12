# Plan

## Handoff

**2026-12-08, end of session 1.** Everything is committed and pushed: docs, parameters, ROI core and legacy parity tests; the API (REST, MCP, Docker image); the web app wired to the API (crop specs and live results, ranked net-benefit chart, results table). `bin/dev` runs both; `bin/ci` is green.

**Later the same day:** the corn and soybean trial data and analyses arrived (`tmp/meta-analysis-corn-fungicides/`, `tmp/meta-analysis-soybean-white-mold/`; alfalfa moved to `tmp/meta-analysis-alfalfa-main/`). Surveyed in `docs/source-data.md`; findings in `docs/legacy-audit.md` (second pass, L20–L24). All three crops' legacy parameters are reconstructed or reproduced from analysis-ready datasets that are here, so Phase 4 can start; the plot → per-trial step and the upstream pipelines' code are missing.

**Session 2 (2026-12-08): UI/UX review, committed on branch `ui-review`.** The results view is redesigned around the questions users bring (D11): an answer above the charts, a ranking chart with two-tone interval bands, cost vs. benefit, a what-if view on the new sweep endpoint (REST and MCP), a table with phone cards and CSV download, program checkboxes (unchecked programs stay, grayed out, below the checked ones), severity presets with a Custom choice, a reset button, an About page and embed mode. A second agent reviewed the work; its findings are fixed (wording that claimed more than an interval for the average response supports, bad costs silently ignored, stale results after a failed request, soybean's index labelled %, focus lost on reset, redundant sweep requests). A first set of component tests documents the behaviour; complete them once the design settles. Decided: refit everything from the raw data when it arrives (D12). Cloudflare: account created by the maintainer, setup notes in `docs/deploy.md`. `bin/ci` is green.

**Session 3 (2026-12-09).** `bin/dev` starts the API on the first free port from 8000 and points Vite's proxy at it. The what-if chart no longer highlights a line on hover (it flickered with the axis tooltip). Per-program behaviour pass for the refit: every program swept across every input; the counterintuitive ones are documented (L9 fourth pass: corn's three negative slopes reorder the ranking across severity; L25: alfalfa single-program signs; L26: no alfalfa program pays at the default yield and price). No app changes: they wait for the refit, which adds a per-program behaviour check (Phase 4).

**Session 4 (2026-12-11): trial data.** The legacy trial data is collected into `trial-data/`, a self-contained curation project to be spun off later (D13): `curation/collect.py` copied 464 files (raw workbooks, legacy derived datasets, old templates, cost surveys) into `trial-data/data/` (gitignored; backed up by the maintainer; `manifest.csv` committed). `trial-data/docs/data-inventory.md` maps coverage and the issues (DI1–DI14; the big one: about 110 corn trials from 2019–22 exist only as ANOVA means). `trial-data/docs/data-template.md` drafts the one-workbook-per-trial Excel template (wide entry sheets; long form only from the export). `trial-data/curation/schema/` holds the product lists, checked against labels (52 of 82 verified) and aliases for every legacy spelling. `trial-data/open-questions.md` (now `questions.md`, with the problems in `problems.md`) went to the trial teams via the maintainer; record answers in the inventory and schema.

Since then (same day): the Excel templates, generator and validator (`trial-data/templates/`); adapters for every source, each checked against the legacy datasets (`trial-data/curation/checks/`); one export per system (`trial-data/exports/`), copied into `pipeline/data/` by `bin/import-trial-data`; and the pipeline's first step, `pipeline/ingest.py`. Problems found on the way are in `trial-data/problems.md` (DI1–DI25), questions for the trial teams in `trial-data/questions.md` (sent by the maintainer; answered ones move to its Answered section).

**Handoff for the next session (2026-12-11): the model fits.** Everything is committed; `bin/ci` checks both projects.

*What's there.* Clean trials, one workbook each, in `trial-data/data/<system>/clean/` (gitignored, backed up by the maintainer): corn 237 (129 upload-tool, 21 uniform 2022 and 87 2019–22 trials known only from the coordinator's ANOVA means), soybean 32 (environment 12 rebuilt from its yearly workbook, DI25), alfalfa 24. `pipeline/build/<crop>/trials.csv` (read it with `pipeline.ingest.load(crop)`, which checks it) has one row per trial × unit × treatment: the program (`program` with rates, stages and non-broadcast methods; `products`, `timing`, `rates`, `methods` to pool on), the check it is compared with (`check_program`: untreated, or for four alfalfa trials the insecticide-only treatment), `data_level` (plots or means), and per measure (`yield`, `severity`, alfalfa `rfq`) the treated and check means, plot counts, MSE and its df (blank df for means-only trials). Corn 1978 rows, 296 programs; soybean 370 rows, 120 programs; alfalfa 415 rows, 53 programs. Units: corn bu/A and % severity (total foliar, else the main disease, `severity_source`); soybean bu/A and DIX 0–100; alfalfa T/A dry matter and % defoliation per cut, with `cutting_interval_days` and `alfalfa_class`. The rules are in the ingest's docstring and L27; `uv run python -m pipeline.legacy.compare_ingest` compares with the legacy per-trial datasets (means agree where the grouping is the same; MSE median ratio 1.00 corn and soybean, 1.05 alfalfa).

*To rebuild from scratch* (only if the raw data or an adapter changes; adapters overwrite clean workbooks with `--force`, so once anyone fixes a clean workbook by hand, stop rerunning them): in `trial-data/`, `curation.collect`, then the adapters in order `corn_upload`, `corn_uniform_2022`, `corn_trial_means` (it skips trials that have plots), `soybean_environments`, `alfalfa_upload`, then `curation.export`; in the root, `bin/import-trial-data` and `uv run python -m pipeline.ingest`. Commands in `trial-data/README.md` and CLAUDE.md.

*Decisions the fits need from the maintainer first:* (1) which programs to pool per crop now that rates, placements and methods are apart (e.g. Xyway LFR 7.6 vs 15.2, Veltyma 7 vs 8, drop-nozzle vs broadcast, alfalfa repeat applications per cut), and whether pre-registration code names pool (DI13); (2) the minimum data per program (trials, years; L20, L22); (3) repeated rows within a trial (several timings or units): trial random effects or cluster-robust SEs (L24); (4) whether means-only corn trials (no df, no plots) enter the fits as they are, and how the two-checks-per-unit and insecticide-check rows are weighted; (5) zeros and treated > untreated severities for θ (L20); (6) Q2 (Python only) and Q6 (severity presets and ranges).

*Then:* the fits (θ/τ, yield response with covariance, residual variance, observed input ranges per program) with the audit's fixes (L1, L5, L9, L19–L27), the per-program behaviour checks, a parity report against `params/` (the legacy fit procedures are in `docs/source-data.md`), and a new parameter version with provenance (the `pipeline/build/<crop>/ingest.json` export checksums).

*Loose ends, not blocking:* the trial teams' answers (C1–C18, S1–S10, A1–A6, K1); DI3 (diff the 10 edited corn workbooks against their originals); DI8 (2024 IN soybean, never standardised); cost-survey ingest (Phase 4).

Next, outside trial data: merge `ui-review`; the maintainer's review of the design (Q4); the production Worker and first deploy (Phase 2/3).

## Open questions

- **Q1. Refit or keep?** Decided: refit (D12).
- **Q2. Fit in Python?** Every legacy fit reproduces in Python (statsmodels, scipy), so D5's "R allowed" may not be needed. Proposal: Python only.
- **Q3. Where the pipeline starts.** Decided: from the raw data (D12). The per-trial tables we have now stay useful for checking the plot → per-trial step against the legacy fits.

- **Q4. The UI direction (D11).** Does the redesign answer the right questions? Points to look at: the wording of the answer ("6 of 17 programs are expected to pay…", "Not certain: every 95% interval includes a loss"); "Chance to break even" instead of "breakeven probability" in the UI (the API keeps its names); the two-tone interval bands; cost vs. benefit as value of yield preserved against cost with a breakeven diagonal (the legacy chart plotted net benefit against cost); the what-if view (best 4 by default, colors that stay with a program). Settled: unchecked programs (products a grower doesn't have) stay in the results, grayed out below the checked ones; the answer covers the checked ones.
- **Q5. Credits on the About page.** Contributors, funding and contacts per crop (in the documentation drafts) are left out for now. Names may now go in the repo case by case (CLAUDE.md), so the credits can live on the About page once the project lead confirms the list (the drafts have open questions about who contributed to which crop). The draft's "simulations" wording is replaced by the exact calculation (D9).

- **Q6. Disease severity inputs** (to settle with the refit, D12). The input is the expected end-of-season disease level in an *untreated* field (corn: % severity on the ear leaf; soybean: the white mold disease severity index, DIX 0–100, which the app labels "%"); the model turns it into yield preserved as b0 + b1·(1 − θ)·severity, and the yield preserved is shown in the results, not the input. Questions for the project lead and the original analyst: (a) the intercept b0 credits every program with a yield gain at 0% disease and dominates corn at realistic severities (L5, L9): show as fitted, explain it in the UI, or refit? (b) presets: corn 1 / 5 (corn data median 8.2%, p90 42.7%); soybean 15 / 30 (DIX median 29.5; the paper uses 20 / 40 / 60) (L7); (c) custom ranges: corn 0–50 is inside the data; soybean DIX above ~40 rests on two environments (L7, L12); (d) relabel soybean's unit as a disease index rather than "%". Ranges and labels come from the parameter files (the pipeline), not the UI.

## Waiting on others

Answers needed from the original analyst (the merged 2019–2025 corn dataset and its fit script, the soybean b1 = 0.55, the soybean cleaning code, the upstream pipeline repos: `docs/source-data.md`; L5, L9, L11, L19–L22, L25, L26), the project lead (L7, UI edit notes, the CPN Cloudflare account) and the CPN website team (DNS, no rush). The maintainer tracks these in the gitignored `tmp/TODO.md`; record the answers here and in `docs/legacy-audit.md` as they arrive.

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
- **D12 (2026-12-08). Refit everything from the raw data.** Once the raw trial data arrive from the original analysis work, the pipeline refits all three crops from it (plot level → per-trial means → θ/τ and yield response, with covariances, residual variances and observed input ranges), fixing the defects found in the audit rather than reproducing the legacy numbers: the missing b0–b1 covariance (L1), soybean's shared and mixed fits (L5, L21), corn's negative slopes and intercept-driven benefit (L9), alfalfa's thin intercepts and single-program signs (L19, L25), and L20–L24; and whether alfalfa's defaults represent a field where a program could pay (L26). The refit publishes a new parameter version; the parity tests then report the differences from the legacy app. The legacy parameters stay as a stopgap until then. Presets, ranges and labels are revisited with the refit (Q6).
- **D13 (2026-12-11). Trial data: a separate curation project, then analysis.** Trial-data curation lives in `trial-data/`, self-contained so it can be spun off into its own project (code in git, data on a shared drive) once the design settles; it may serve other consumers (a trial database). Legacy and incoming data are brought once, by per-source adapters, into one Excel workbook per trial in the data template (wide, as people enter data; replaces the legacy upload tool's template). It publishes one export per crop system (tidy long tables, `trial-data/README.md`); the ROI pipeline reads only copies of those in `pipeline/data/`, starting from plot level, with trial means for trials without plot data (DI1) as a separate, flagged table.
- **D11 (2026-12-08, proposed, Q4). Results design:** the results answer three questions in order. *Which programs pay at my inputs?* A one-sentence answer and three figures (best expected return, best chance to break even, how many are expected to pay) above the charts. *How sure is that?* The ranking chart draws each 95% interval as a band, red left of zero and green right, with the chance to break even as a number beside each row (no unexplained point sizes); the answer says when every interval includes a loss. *What if it changes?* A what-if view over one input (severity or defoliation by default; price, yield, application cost) from `POST /v1/roi/{crop}/sweep`, comparing up to four programs in the validated series colors with the rest as faint context. Cost vs. benefit and the full table (cards on a phone, CSV download) sit in tabs. Inputs stay on the left on a desktop; programs and costs fold away on a phone, so the answer comes after the field inputs. Embedded (in any iframe, or `?embed=1`), the CPN header is dropped and the page posts its height to the parent.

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
- [x] Sweep: the calculation across values of one input (`POST /v1/roi/{crop}/sweep`, MCP `sweep_roi`), for what-if questions and the sensitivity chart.
- [ ] Flags for inputs outside the observed trial data, once the ranges are known (L12).
- [x] Dockerfile.
- [ ] Cloudflare Containers deploy test (needs the CPN account: setup steps and cost in `docs/deploy.md`); set `CPN_ROI_ALLOWED_HOSTS` there.
- [ ] Rate limiting at the edge (Cloudflare) rather than in the app.

### Phase 3: web app

- [~] **UI/UX review before building more UI** (maintainer, 2026-12-08). First pass done (D11), waiting on the maintainer's review (Q4). The current results view ports the legacy Shiny app's charts and table faithfully, and they look like it: functional, not beautiful. Step back and design for the questions users bring ("which programs pay at my prices and disease pressure?", "how sure is that?", "what if costs or severity change?") instead of carrying over what R Shiny and plotly made easy. Consider: what the first screen should answer; how to show uncertainty and breakeven probability intuitively (not raw whiskers and unexplained point sizes); comparing a few chosen programs; how inputs and results sit together on desktop and phone; sensitivity (results across severities or prices); typography, spacing and color in the chart to match the CPN look; an embed-friendly layout. Sketch options (an artifact or a prototype branch) and agree on a direction before the items below.
- [x] App shell: crop tabs; inputs from the crop specs; cost table (unrounded defaults, L18).
- [x] Generated API client; crop specs and results from the API; results table; ranked net-benefit chart with intervals.
- [x] Cost-vs-benefit scatter (legacy's other chart: total cost vs net benefit, with the breakeven probability shown readably, not as unexplained point size).
- [x] CSV download of the results (legacy had copy/CSV/Excel); each row carries the inputs and parameter version.
- [x] Phone layout for the results table (cards) and the cost table (fits at 390 px).
- [x] About/methods page from the documentation drafts (credits pending, Q5).
- [x] Program selection: a checkbox per program and a select-all checkbox (with the mixed state). Separate from the cost field (a blank cost still leaves a program out); unchecked programs stay in the results, grayed out and listed after the checked ones (`lib/compare.ts`); the answer at the top covers the checked ones, the what-if view compares checked ones by default, and the CSV has a `checked` column.
- [x] Cost table: the Total column aligned with the product cost input.
- [x] The UI edit notes ("Yield Preserved", "Not Profitable", tooltips; the point-size legend is gone with the point sizes).
- [x] Preset inputs (disease severity): preset buttons plus a Custom choice that opens the box and slider.
- [x] Iframe embed mode (`lib/embed.ts`: header dropped, height posted to the parent).
- [~] Accessibility: axe finds no violations on any results view or About (checked by hand with axe-core in a browser, not yet in CI).
- [~] Component tests: a first set documents the general behaviour (`web/src/components/*.test.ts`: presets and Custom, program checkboxes and costs, the answer, the table's checked/unchecked order, reset, the calculator call). **Make the suite complete once the design settles (Q4):** every component's states (loading, errors, empty, phone layouts), the what-if view, CSV download, embed mode.
- [ ] Playwright e2e against fixture-backed API routes, and axe in CI.
- [ ] Mark what-if values outside the trials' observed range once it's known (L12): the sweep runs over the whole input range, so corn severity's realistic values (presets 1 and 5) take a tenth of the chart and alfalfa defoliation runs past the observed 38.75%. Consider sweep ranges from the data or the presets.
- [ ] Production routing: the web build and `/api` on one host (a Worker serving the static build and forwarding `/api/*` to the API container, stripping the prefix).

### Phase 4: pipeline

- [ ] Cost-survey ingest (xlsx → default costs with medians, sources, year).
- [x] Per-trial table (one row per trial × experiment unit × treatment: treated and check means, plot counts, MSE and df per measure, program, year, state, trial type), validated on load (`pipeline/ingest.py`, `load`); one source, the trial-data exports (Q3, L27).
- [ ] **Refit from the raw data (D12)**, waiting on the raw data from the original analysis work:
  - [x] Collect the legacy trial data into `trial-data/data/` with a manifest; inventory in `trial-data/docs/data-inventory.md`, problems in `trial-data/problems.md` (D13).
  - [x] Data template: the spec (`trial-data/docs/data-template.md`, draft v0.1), the blank workbooks and the validator generated from `trial-data/curation/schema/`.
  - [x] Curation adapters per legacy format → `clean/` (corn and alfalfa upload tool, corn 2022 compiled, soybean environment files), checked against the legacy reference datasets.
  - [x] The export per system (`trial-data/README.md`), and `bin/import-trial-data` copying it into `pipeline/data/`; corn 2019–22 trial means for trials without plot data (DI1).
  - [x] Ingest of the exports → per-trial means and MSE, per crop; corn 2019–22 trial means patched in (DI1).
  - [ ] Fits per crop (θ/τ, yield response with covariance, residual variance, observed input ranges per program) with the audit's fixes (L1, L5, L9, L19–L25); slopes and other per-program terms with partial pooling across programs, so thin programs aren't drawn from noise (L9, L25); publish to `params/` as a new version with provenance. Q2.
  - [ ] Presets, custom ranges and labels from the refit data (Q6); flag inputs outside the observed ranges (L12).
  - [ ] **Per-program behaviour checks** before publishing (automated, in the pipeline's validation): sweep every program across every input's range, other inputs at their defaults and presets, and report (a) any term whose sign runs against the agronomic expectation or the other programs (benefit falling as disease rises, L9; L25), with its interval; (b) yield loss predicted anywhere in the observed ranges (L19); (c) rank changes across each input and what drives them (intercept vs slope); (d) programs that pay nowhere, or everywhere, in the ranges (L26); (e) each program's n, trials, years and observed input ranges, flagging thin ones (L20, L22). Review the report with the original analyst; a published version records the checks it passed.
  - [ ] Compare with the legacy parameters (parity report) and write up what changed and why.
- [ ] GitHub Actions: run, validate, commit parameter changes.

### Later

- Point the CPN agent at this API instead of its own `roi.py`.
