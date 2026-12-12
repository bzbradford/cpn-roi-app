# Plan

## Handoff

**2026-12-12, end of session 7: the statistical strategy (D16), on branch `d16-stats` (not merged; `main` untouched).** An orchestrating session ran each step through sub-agents, reviewed it and committed it. Everything is committed and `bin/ci` is green. The branch is ready for the maintainer's review: look at the app in `bin/dev` (Q4) and at Q6–Q9, then merge.

*Done this session.*
- **Trial summaries** (Phase 4): a Quarto book, a chapter per crop system (`uv run --group summaries python -m pipeline.summaries` → `pipeline/build/summaries/book/`). It led to new trial-team questions C26 and C27 (DI37).
- **The meta-analytic model** (D16 step 1, `pipeline/fit/meta.py`, metafor as the test oracle): each row's known sampling covariance (shared check per trial unit), heterogeneity estimated on top; the field SD is heterogeneity only. `explore/corn_meta.py` had a unit-key bug; L30's numbers are corrected.
- **Weights, form, moderators, classes** (step 2, D17, `pipeline/fit/response.py`), **revised after the maintainer's sanity check** (D19): the first published corn fit under-predicted its own moderate class by half ("no program pays below 20% severity"). Two causes, both fixed: sampling variances computed at each row's own treated and check means made a row's weight depend on its own estimate (now at the trial unit's mean yield), and a linear form couldn't level off (corn now adds a severity level with a knot at 2.5% and a saturating disease difference). Forms must now pass a predicted-vs-observed calibration per pressure class, a publishing gate (D19). Soybean keeps its intercept (the origin form's intervals were ±$1–6). No moderator adopted (corn region × slope open, Q7).
- **The Bayesian comparison** (step 3, `pipeline/fit/bayes.py`, NumPyro): the published uncertainty comes from the posterior (D18).
- **Publishing** (step 5, `pipeline/publish.py`): `params/` are the refit (corn `2026-12-12-64d0c0a`, soybean `-0fbda4d`, alfalfa `-8864136`), one schema for every crop; legacy files in `pipeline/legacy/params/` for the parity tests. Overrides recorded in the files: soybean `--allow-disagreement` (posterior vs REML z 1.04: REML puts both program SDs at 0), alfalfa `--allow-miscalibration` (Q9). The API takes a pressure class or a severity, flags out-of-range inputs and thin programs, lists programs left out, and summarises every class in each ROI response (`by_pressure_class`, also in MCP).
- **The web app** for the refit: disease-pressure classes plus a custom value, caveat marks, left-out programs, costs without a default, "where would programs pay" in the answer, what-if range and class marks, About rewritten. Checked in headless Chromium at 1280 and 390 px; not checked: the iframe embed, axe, touch tooltips.
- Resolved loose ends: corn's run time, the duplicated helpers (`yield_model.py`), `model.alternatives` in the core, the Xyway default costs (derived).

**In progress:** replacing corn's 2.5% hinge (a dogleg in the what-if charts) with a smooth form, realism checks as a publishing gate, and a check of precision × disease pressure (D20).

*What the tool says now* (default yield, price and cost; programs expected to pay, by class): corn 0 / 4 / 11 / 17 of 19 (none-or-trace, low 1–5%, moderate 5–20%, high ≥ 20%; best at high: Veltyma +$32.61, chance 0.80); soybean 0 / 1 / 6 of 12 priced (default class now moderate-or-high; intervals about ±$22); alfalfa 0 in every class (as in the legacy app, L26). Corn's moderate class still sits 2.1 ± 1.3 points below the trials' mean, explained by a few low-yield trials (in bu/A: 6.0 predicted vs 6.6 observed).

*Next.*
1. The maintainer's review of the branch: the app (Q4), the classes (Q6, with the project lead), corn's region effect (Q7), the publishing choices (Q8), alfalfa's calibration (Q9); then merge.
2. A Student-t closed form for small chances, if it matters (Q8e, revisits D9).
3. Behaviour check (d), "pays nowhere or everywhere", in the publish report; the parity report against the legacy parameters written up (Phase 4).
4. Component tests once the design settles; Playwright and axe in CI.
5. Outside the fits: Q5 (credits), the first deploy (Phase 2/3).

*Loose ends.* The trial teams' answers (`trial-data/questions.md`, new: C26, C27); soybean Cadet label-rate units; the fit scripts should emit a class's short name instead of `publish.py` splitting the label; every republish changes the web fixtures (`bin/types`) and should run from a clean commit; the yield input says "absent any disease pressure" while the benefit is relative to the untreated yield (Q8f).

## Open questions

- **Q4. The UI direction (D11).** Does the redesign answer the right questions? Points to look at: the wording of the answer ("6 of 17 programs are expected to pay…", "Not certain: every 95% interval includes a loss"); "Chance to break even" instead of "breakeven probability" in the UI (the API keeps its names); the two-tone interval bands; cost vs. benefit as value of yield preserved against cost with a breakeven diagonal (the legacy chart plotted net benefit against cost); the what-if view (best 4 by default, colors that stay with a program). Settled: unchecked programs (products a grower doesn't have) stay in the results, grayed out below the checked ones; the answer covers the checked ones.
- **Q5. Credits on the About page.** Contributors, funding and contacts per crop (in the documentation drafts) are left out for now. Names may now go in the repo case by case (CLAUDE.md), so the credits can live on the About page once the project lead confirms the list (the drafts have open questions about who contributed to which crop). The draft's "simulations" wording is replaced by the exact calculation (D9).
- **Q6. Disease severity inputs.** Direction set by D16: a few disease-pressure classes in the app, a continuous input in the API. Provisional classes from the fits (D17; `fit.json` `pressure_classes`): corn < 1 / 1–5 / 5–20 / ≥ 20% severity; soybean DIX < 5 / 5–20 (thin) / ≥ 20; alfalfa defoliation < 5 / 5–15 / ≥ 15% (thin, 40-day cuttings only); labels none or trace / low / moderate / high. Open: the classes' names, cut points and wording for each crop (with the project lead; L7, L12, L28, L30). (a), the intercept, is answered by the refits: about 0 without disease for soybean (L5) and corn (L30).

- **Q7. Corn region × slope (DI37, C27).** The response per point of disease difference is 0.200 in northern trials and 0.052 in southern ones (ΔAIC −27.8), but it cross-validates only weakly (13.4 ± 12.9) and runs against the extension view that fungicides pay under heavy southern rust; later rating in the South may explain it. Not adopted; needs the project lead and the southern trial teams.

- **Q8. Publishing choices to review (D18).** (a) Soybean's default class was "low" (3 trials); now moderate-or-high by the rule "the next class up when the legacy default's class is thin", whose representative DIX 40 sits at the cap, pulled up by the two Michigan trials (the class median is 31.6). (b) Yield flags: the default 40 bu/A soybean yield is below two programs' trials (minimum 50.8); flag yield at all, or change the default? (c) The posterior-vs-REML limit (0.5 SE) and soybean's override (now z 1.04). (d) Derived default costs: corn's Xyway combinations priced at the legacy 15.2 fl oz Xyway (the Lucento trials used 5.9–8.35), fluazinam R1 fb Miravis Neo at 16 + 16 fl oz (trials 12 + 13.7); Cobra V4/V5 fb Domark, Heads Up and Heads Up fb Domark have no default cost. (e) A Student-t closed form would match the posterior predictive's tails for small chances (D9). (f) The yield input is described as "absent any disease pressure", but the benefit is relative to the untreated yield, so the bu/A gain is overstated by the untreated loss (a few percent): relabel it as the yield without a fungicide, or convert.

- **Q9. Alfalfa fails calibration (D19).** No smooth form passes (low class over-predicted by 1.9 ± 0.9 points, moderate under by 3.5 ± 2.3); only step forms do, which the API's form can't carry yet. Published linear by override; no program pays in any class either way. Options: support class terms in the API form, or accept the override for a crop that doesn't pay.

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
- **D14 (2026-12-11). The fits (Q2, Q7–Q11, settled with the maintainer).**
  - *Python only;* R only as a test oracle (e.g. lme4 on a fixture), never on the pipeline's path. Replaces D5's "R allowed".
  - *Programs:* corn, products × placement (at planting: in-furrow and 2x2 together; foliar: V10–R3 timings pooled, timing reported and checked as a covariate), label rates only; soybean, products × growth stage per application (V4/V5 and V5 together; rows with an unknown stage only where the source settles it, DI9, DI19), label rates pooled; drop-nozzle sprays (360 Undercover) left out of the analysis; alfalfa, the fungicide applied before each cut, insecticides ignored (plots pooled by fungicide only). Code names pool with their product only once a trial team confirms it (DI13). The 2025 corn tank-mix, additive and generic-product trials stay out of the published programs (L20) but in the fit's report.
  - *Minimum data:* publish at 5 trials and 2 years or more; flag under 10 trials as thin in the parameter file and the UI (L20, L22).
  - *Yield model:* one linear mixed model per crop by REML, the legacy response and terms (proportional yield benefit on the disease difference; alfalfa adds the 40-day cutting and RFQ), program-level random intercepts and slopes (L9, L25), a trial random intercept (L24), rows unweighted (inverse-variance as a sensitivity check). A program's coefficients are the fixed effects plus its predicted deviations, with their joint covariance (L1); the field-level residual SD is trial and residual variance together (D8, L3).
  - *Rows:* corn means-only trials enter as they are; pooled double checks as the ingest made them; alfalfa trials with an insecticide-only check enter.
  - *θ:* total treated over total check severity across a program's rows (rows with check severity 0 dropped and counted; zeros and treated above check kept), trial-clustered SE, partial pooling on the log scale; τ leaves the parameter files; the legacy beta fit runs in the parity report for comparison.
- **D15 (2026-12-11). Fit calls pending the trial teams and the original analyst** (revisit when they answer): soybean, publish the mixed-model fit and cap the custom disease range near DIX 40 (L28); alfalfa, leave the suspect 2016 Arlington cut-3 check plot out (DI32, A7) and give trials without a labelled cutting interval their own term, so the intercept is the labelled 30-day cutting's (DI33, A8).
- **D16 (2026-12-11). Statistical strategy after the first fits** (maintainer: the maximalist plan; L30).
  - *Meta-analytic model:* the response is a trial-level estimate with a known sampling (co)variance, and heterogeneity is estimated on top. The chance to break even uses the heterogeneity only, not plot noise. Replaces D14's unweighted rows for all crops.
  - *Bayesian hierarchical model* as a comparison (seeded MCMC in the pipeline only; the API stays closed-form, D9).
  - *Shape:* fit the response by disease-pressure regime where the data say it differs (corn's step), with monotone constraints.
  - *Inputs:* the app's severity slider becomes a few disease-pressure classes a grower picks from experience or the outlook; the API also keeps a continuous severity. Both come from the same fit.
  - *Trial summaries:* a Quarto report, generated by the pipeline from the cleaned data, with a chapter per crop system and disease.
- **D17 (2026-12-12; revised by D19). The response model (D16 step 2; revisit with Q6, Q7).** Sampling variances moderated (each trial unit's MSE shrunk toward the crop's pooled CV by its error df, empirical Bayes). The form is chosen per crop by leave-trial-out log score given the known sampling covariance, ties (within 2 paired SE) broken by ML AIC (more than 4 worse drops out) and then simplicity: corn and alfalfa linear in the disease difference, soybean through the origin. A moderator is adopted only if a grower can supply it, it gains ≥ 2 SE in cross-validation and ΔAIC ≤ −4; never year. Pressure classes are named points on the continuous severity (representative severity = mean untreated severity of the class's trials), so classes and the continuous input come from one fit. The AIC tie-break was added after seeing corn's results (recorded in the report).
- **D18 (2026-12-12). Published uncertainty from the posterior (D16 step 3; D8, D9).** The parameter files carry, per program, the posterior mean and covariance of β + u_p and the field SD as the posterior root-mean-square √E[σ²_trial + σ²_resid] of the Bayesian fit of the chosen model (seeded NumPyro, pipeline only); REML stays as the check, and publishing checks that they agree. Reason: REML's boundary zeros (soybean, alfalfa) understate the uncertainty, while a normal with the posterior predictive's mean and SD reproduces it closely, so the API stays closed-form.
- **D19 (2026-12-12). Calibration first (revises D17; after the maintainer's sanity check).** Every fit's predictions are compared with the observed mean benefit per pressure class (each environment once, the API's own prediction at each row's severity; a class fails at |gap| > 2 SE and > 1 point, a form fails when a class with ≥ 5 environments fails or the joint χ² has p < 0.05), and publishing refuses a fit that fails unless overridden (recorded). Form selection: calibration, then leave-trial-out score with 2-SE ties (a form through the origin must beat the linear form by 2 SE), AIC within 4, calibration χ² within 2, fewest parameters. Sampling variances are computed at the trial unit's mean yield (not each row's own means, which made weights depend on the estimate); likelihood can't compare weightings, so calibration decides. Corn: linear + severity level (knot 2.5%) + saturating disease difference (constant 0.5, held fixed); soybean linear with its intercept; alfalfa linear by override (Q9). The calibration rule was set after seeing corn's first fit (recorded in the report).
- **D20 (2026-12-12, the maintainer). Realism before metrics.** These are biological and economic systems: the response the calculator uses must be realistic and smooth across every input's domain. A form is admissible only if it is plausible a priori: smooth (no hinges, caps or knots), monotone non-decreasing in disease for a program that controls it, near zero benefit without disease (up to the intercept's uncertainty), saturating or at most linear, sensible at the input limits. Calibration, cross-validation and AIC choose only among admissible forms; a best-metric form that shows a kink or an implausible shape in the app is wrong. Every publish runs realism checks over every input's range (a gate, like calibration), and the what-if curves are looked at before a fit is reported. Precision weighting (plot-level MSE) stays, checked for bias where precision varies with disease pressure (e.g. moderate disease spottier in the field).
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
- [x] Flags for inputs outside the observed trial data (L12): per program, in every result (`flags[]`).
- [x] Dockerfile.
- [ ] Cloudflare Containers deploy test (needs the CPN account: setup steps and cost in `docs/deploy.md`); set `CPN_ROI_ALLOWED_HOSTS` there.
- [ ] Rate limiting at the edge (Cloudflare) rather than in the app.

### Phase 3: web app

- [~] **UI/UX review** (D11): first pass merged; waiting on the maintainer's review (Q4).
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
- [x] Disease-pressure classes instead of the severity slider (D16, Q6 provisional), with a custom value; the answer says at which class programs would pay when none does.
- [x] Iframe embed mode (`lib/embed.ts`: header dropped, height posted to the parent).
- [~] Accessibility: axe finds no violations on any results view or About (checked by hand with axe-core in a browser, not yet in CI).
- [~] Component tests: a first set documents the general behaviour (`web/src/components/*.test.ts`: presets and Custom, program checkboxes and costs, the answer, the table's checked/unchecked order, reset, the calculator call). **Make the suite complete once the design settles (Q4):** every component's states (loading, errors, empty, phone layouts), the what-if view, CSV download, embed mode.
- [ ] Playwright e2e against fixture-backed API routes, and axe in CI.
- [~] Mark what-if values outside the trials' observed range (L12): done (dashed outside a program's trials, shading beyond every program's, class marks). Open: the sweep runs over the whole input range, so corn severity's realistic values (presets 1 and 5) take a tenth of the chart and alfalfa defoliation runs past the observed 38.75%. Consider sweep ranges from the data or the presets.
- [ ] Production routing: the web build and `/api` on one host (a Worker serving the static build and forwarding `/api/*` to the API container, stripping the prefix).

### Phase 4: pipeline

- [ ] Cost-survey ingest (xlsx → default costs with medians, sources, year).
- [x] Per-trial table (one row per trial × experiment unit × treatment: treated and check means, plot counts, MSE and df per measure, program, year, state, trial type), validated on load (`pipeline/ingest.py`, `load`); one source, the trial-data exports (Q3, L27).
- [ ] **Refit from the raw data (D12).** Trial data curated and exported (`trial-data/`, D13) and ingested (above).
  - [x] Shared fitting core (`pipeline/fit/`): the yield mixed model, θ, observed ranges, the behaviour checks and a report per crop (D14).
  - [~] Fits per crop (D14): `pipeline/fit/<crop>.py`, reports in `pipeline/build/<crop>/`. Soybean and alfalfa are usable; corn is not (L30).
  - [x] Meta-analytic model in the core (D16): known sampling covariance, heterogeneity estimated; refit all crops (`fit/meta.py`, metafor as the test oracle).
  - [x] Response by disease-pressure class or monotone shape; moderators (disease, region, year, timing) (D16, D17, L30; region open, Q7).
  - [x] Bayesian hierarchical model as a comparison (D16, D18; `fit/bayes.py`).
  - [x] Publish step: `fit.json` + the posterior → `params/<crop>.json` as a new version with provenance (export checksums, commit, seed, checks), the new schema; `bin/types` (D18).
  - [x] Pressure classes and ranges from the data (Q6 provisional, D16, D17); flag inputs outside the observed ranges (L12).
  - [ ] **Per-program behaviour checks** before publishing (automated, in the pipeline's validation): sweep every program across every input's range, other inputs at their defaults and presets, and report (a) any term whose sign runs against the agronomic expectation or the other programs (benefit falling as disease rises, L9; L25), with its interval; (b) yield loss predicted anywhere in the observed ranges (L19); (c) rank changes across each input and what drives them (intercept vs slope); (d) programs that pay nowhere, or everywhere, in the ranges (L26); (e) each program's n, trials, years and observed input ranges, flagging thin ones (L20, L22). Review the report with the original analyst; a published version records the checks it passed.
  - [ ] Compare with the legacy parameters (parity report) and write up what changed and why.
- [x] **Trial summaries** (D16; `pipeline.summaries`, `reports/trial-summaries/`): a Quarto report generated by the pipeline from the cleaned data. A chapter per crop system and disease: coverage (years, states, trials, programs), disease pressure, yield response by program and pressure class, data quality (excluded rows and why).
- [ ] GitHub Actions: run, validate, commit parameter changes.

### Later

- Point the CPN agent at this API instead of its own `roi.py`.
