# Session handoffs

The handoffs `PLAN.md` carried at the end of each session, moved here verbatim when `PLAN.md` was reorganised (2026-12-14), newest first. Their open *Next* items were carried into `PLAN.md`'s current handoff; what is done is recorded here and in git history.

## 2026-12-14, session 15: the project docs reorganised

*Done.*
- **Docs split:** decisions to `docs/decisions.md` (an index with each decision's later changes; the answered questions Q10, Q12–Q15); one methods document, `docs/methods.md` (what is adopted, per step and crop, in full; about 75 approaches tried, in brief, with why we moved on); `pipeline/README.md` is the operational guide, its dated sections moved verbatim to `docs/history/pipeline-log.md`; sessions 11–14's handoffs to `docs/history/handoffs.md`, their open items gathered below; the commodity-price research is a plan (`docs/plans/20261212-commodity-prices.md`, item 8 below).
- **New and refreshed:** a root `README.md`; a status index of the L# findings in `docs/legacy-audit.md` (7 findings got a dated status line); a status header on reviews A, B and the validation report; `docs/source-data.md`'s gaps table says where each step now stands; CLAUDE.md's documentation list and a shorter *Layout* (the detail is in `pipeline/README.md`); the loose ends below as a checklist; stale Phase checkboxes.
- **The About page:** the corn bullet explains the disease choice (D27) and the site slope (D30); a new *How well does it predict?* section; edited by the maintainer.
- **Code text only:** out-of-date docstrings across `pipeline/` and `src/cpn_roi/`, `checks.REALISM_RULE` (3.01; the gates per D28), and the parameter files' notes at their source (`publish.py`'s per-crop covariate note, a D30 note for corn; `publish_efficacy.py`'s corn note): `params/` keeps the old notes until the next republish, whose version hash they will change. One behaviour change: fit.json's `model.chosen_by` now records the maintainer's choice where `response.study` was given one (corn, Q14), with the rule it overrides (`report.chosen_by`, tested); it reaches the parameter files at corn's next refit and publish.

## 2026-12-14, session 14: statistics ideas from a silage meta-analysis; corn's disease slope by site (D30)

The maintainer asked for a comparison of a graduate student's corn silage meta-analysis (R: lme4, metafor, clubSandwich; a copy in the gitignored `tmp/`) with our pipeline. The ideas worth borrowing are in `docs/plans/20261214-statistics-ideas.md`, with what each found. The student's data are not used: they come in through `trial-data/` only when she and the project lead agree (her publication first).

*Done.*
- **Exploratory diagnostics** (`pipeline/fit/explore/`: `robust.py` CR2 robust SEs, checked against clubSandwich, new oracle `fit/oracle/clubsandwich_fixture.R`; `profiles.py` profile likelihoods and multilevel I²; `adjusted_means.py` block-adjusted means, no material difference, arithmetic means kept; `corn_timing.py` the ranking holds under VT–R1 only).
- **D30:** CR2 found corn's disease-slope SE 1.6× too small by trial. A random slope by site on the disease term is now in the published model, the Bayesian model, the parameter file (`Term.field_variance`) and the API (a program's field SD √(σ(S)² + v x²), per result). `params/corn.json` `2026-12-14-25c71e7`, every gate passing. Validation: **C3 now passes**; C4 still fails (the low classes' chance, D25). Numbers in `pipeline/README.md`, *Corn's disease slope by site*. `bayes.md` rebuilt. **Not deployed.**

*Next.*
1. Deploy (the live app still serves 2026-12-13's corn parameters; this file and session 12's go out together).
2. The About page could say what D30 means for a grower (wider intervals where disease is heavy); Q4 wording.
3. Soybean: its CR2 leaned the same way (slope 1.3 by trial, 1.6 by year, df 4–9); with 25 trials a site slope is likely unidentified (`profiles.md`: every soybean grouping is flat). Revisit with the soybean foliar fit (Q17).
4. **Parked (the maintainer, 2026-12-14): alfalfa's random structure, until more alfalfa trial data are in.** Adding a trial × cut grouping passed every check that matters (calibration, all five validation criteria, two-row stability; `docs/plans/20261214-statistics-ideas.md`, *Alfalfa's random structure*), but it steepens the high class under the linear form, so refit it together with Q9's form once the new trials are in. The published posterior is not fragile (0.56 points at most), so the current file stands meanwhile.
5. Sessions 11–13's *Next* still stand.

## 2026-12-14, session 13: soybean foliar trial data (new system)

The maintainer brought a second soybean dataset, the 2022–2025 uniform fungicide trials for foliar diseases (`tmp/soybean-foliar/`, the original analyst's pipeline input: one sheet, 91 trials, 3,977 plots, 22 states). Curated as a new crop system, `soybean-foliar`, beside `soybean-white-mold`.

*Done.*
- **Curation:** collect rule `soyf-uft-2022-2025`; the system's schema (Foliar disease sheet: disease, severity %, disease index; soybean foliar diseases list; harvest measures); `trial-data/curation/adapters/soybean_foliar_uft.py` with tests; 91 clean workbooks, no validator errors; exported and imported (`pipeline/data/soybean-foliar/`). Product list: Miravis Top added (draft), aliases for 'Generic Quilt' and 'Xyway', soybean added to seven products' crops; the other three exports were rebuilt for the changed product tables (their data tables are unchanged, `pipeline/data/` not reimported).
- **Problems DI41–DI46, questions F1–F8** (`trial-data/problems.md`, `questions.md`): no protocol, rating dates or cooperators' files; plot numbers missing or repeated in five trials; scrambled reps in 2024 NE Harvard and 2025 ND Fargo (reps taken from the plot numbers); a treatment number used twice; repeated and missing checks (2025 IL Ewing has none; 2023 MS Stoneville_2 has no yields); ambiguous products (Topguard at 5 fl oz is likely Topguard EQ; Echo, Equus, Badge, Oxidate, Revylok, Fortuna, SYG-1001); severity scales not stated and some clearly not percent; location/county swaps, Excel fill-down errors and a planting-year typo, corrected; odd responses (2025 AL Tallassee +134% under rust, 2024 MS Stoneville +42% at 13–21 bu/A).
- **First look at the response** (exploratory, scratch script, nothing in the pipeline): treated plots out-yield the check by 3.7% on average (log ratio, trial means, 87 trials without the two odd ones; about three in four positive), and the gain hardly depends on the disease rated: 4.5% in trials whose check had under 1% severity, 3.3% at 1–5%, 3.7% at 5–20%, 5.9% at 20% or more (13 trials); Spearman 0.14 (p 0.22) against the highest severity, 0.24 (p 0.05) against frogeye alone. Severities are low: 44 of 77 rated trials stay under 5%. The 2022–24 protocol's eleven programs (Delaro Complete, Lucento, Trivapro, Revytek, Quadris, Veltyma, Topguard, Echo + Folicur + Topsin, Topsin, Miravis Top, Miravis Neo, all at R3) have 41–65 trials each, +3% to +7%; 2025 changed the protocol (Adastrio, Badge, Affiance, generic Quilt at R3 and R5, Delaro Complete at R5 and R3 fb R5, Viatude; 18–30 trials each), keeping only Delaro Complete and Miravis Top.

*Next.*
1. **Q17** (below): how this crop enters the app and what pressure input it gets; then `pipeline.ingest` (a `Crop` for the system, its severity rule) and a fit.
2. Send F1–F8 to the soybean foliar trial team; F5 and F6 matter most for the fit (product identity, severity scales).
3. Sessions 11 and 12's *Next* below still stand.

## 2026-12-14, session 12: the last corn trial plots (DI1 resolved)

The maintainer brought six coordinator workbooks (`tmp/trial-data-20261214/`). Four were collected (`trial-data/curation/collect.py`, rules `corn-uft-2021`, `corn-xyway-2021`, `corn-xyway-2022`, `corn-uft-2019-compiled`); the 2020 and 2022 uniform workbooks hold plots we already had (every yield matches) and were not.

*Done.*
- **The 42 means-only corn trials now come from plots** (2021 uniform, 2021–22 Xyway): `trial-data/curation/adapters/corn_uniform_2021_2022.py` (the cooperators' state sheets; same trial IDs, replacing the means-only workbooks), checked by `curation/checks/corn_uniform_2021_2022_parity.py`. All 42 match the coordinator's compiled sheets plot for plot; 40 reproduce every ANOVA workbook mean and MSE, the other two are explained (`trial-data/problems.md` DI39). The coordinator's 2021 uniform analyses used one untreated check (code 1) and some Xyway MSEs are rep-fixed ANOVAs: the 2019–20 parity check gained both options (`run(drop=…)`, `fixed_mse`), its own results unchanged. No corn trial is means-only now: the export's `trial_means` table is empty.
- **Held out by the maintainer:** a 2019 Boone, MO early planting in the 2019 compiled workbook that no analysis used (DI40, question C29); collected, not converted.
- New questions for the trial teams: C28 (2021 AR blank plots, one flooded), C29 (the Boone planting), C30 (severity scales, which rust); C25 got new evidence (the coordinator's sheet also says Xyway 10.5 fb 5).
- `bin/import-trial-data` and `pipeline.ingest` run: corn 237 trials, all plot-level, 2016 rows (2021 uniform checks pooled, codes 1 and 7, as for 2022). The published parameters are unchanged.

*Next.*
1. **Done: corn refitted and published** on the plot-level data: `params/corn.json` `2026-12-14-ab96e51`, efficacy `2026-12-14-b63d133`. Order matters: the efficacy fit first (the corn fit reads it), then `fit.corn`, then publish. The publish's realism gate failed on Xyway LFR × southern rust (θ 1.19 bent the curve: kink 2.4), settled by D29 (θ capped at 1); its sampler then missed R-hat (1.0125 at 1000 + 1000), so `publish.SAMPLER` is now 2000 warmup + 2000 draws. Every gate passes (calibration p 0.78, R-hat 1.0033, largest kink 1.97); the same 19 programs, intercepts within 0.0014, every disease slope about 11% higher; class severities 0.2 / 2.6 / 9.7 / 36.6. Validation: fails C3 and C4 as before (`pipeline/README.md`). The trial summaries and `bayes.md` are rebuilt; web tests updated for the new class severities. **Not deployed:** the live app still serves 2026-12-13's parameters until the next deploy.
2. Send C28–C30 (and C25's update) to the trial teams.
3. Session 11's *Next* below still stands.

## 2026-12-14, session 11: deployed to Cloudflare

The maintainer deployed from the `trial-summaries` branch (so the live app carries the trial summaries; that branch's one commit is not on `main`, pending whether the summaries belong in the live app longer term) and shared the link in Teams. This session's commits are on `main`, not pushed (`main` is ahead of `origin/main`).

*Done.*
- **Deploy (D2):** `worker/`, the deploy workflow and `CPN_ROI_ROOT_PATH` (commit `d932838`); live at `https://roi.cpn-tools.workers.dev`.
- **Cold start on `basic`: 2.4 s** to the first API answer, then about 0.1 s (`docs/deploy.md`). The maintainer saw the page, then the data a few seconds later, on first opening it.
- **The idle stop:** the deployed Worker relies on the runtime's inactivity timeout, which counts from the Durable Object going idle, and the pending `monitor()` call holds that off for up to 15 minutes: the container stopped 15 to 30 minutes after the last request. `worker/src/index.ts` now stops it with a Durable Object alarm 15 minutes after the last request (the inactivity timeout kept as a 20-minute backstop) and logs starts, time to healthy and stops. Checked locally with a 20 s idle (stop, then a 4.6 s restart); **not yet deployed**: it goes out with the next deploy.
- **Dashboard numbers:** an API request counts as two invocations (Worker and Durable Object); static files don't run the Worker. The first day's 56 included requests from Salt Lake City and Columbus, likely link scanners after the Teams post; not checked which paths they hit (Observability → Events shows URL and user agent). `wrangler containers instances` says `inactive` even while the container answers; its `CREATED` time is the last start.

*Next.*
0. **Deploy follow-ups:** decide whether the trial summaries stay in the live app (then merge `trial-summaries` into `main`, or redeploy from `main` without them); the next deploy carries the alarm-based idle stop: afterwards check the Worker's logs show `container stopping: idle 15 min` and a cold start's `container healthy after … ms`; check the iframe embed on the deployed host; share the link with the project lead and a few trial-team members for Q4–Q8 and the efficacy check. Optional: the `CLOUDFLARE_API_TOKEN` secret for deploys from GitHub; try `lite` now that `basic`'s cold start is known (`docs/deploy.md`, Cost).
1. **The maintainer, in the dev server:** the disease select's placement and wording; the ‡ mark; whether the CSV carries the disease name or id; the green tab badge's contrast; the 90rem width; the corn costs tab's height (long Xyway rate lines). Then push `main`.
2. **Check the efficacy numbers against the CPN corn fungicide efficacy table** (the Corn Disease Working Group) before anyone quotes them.
3. **At the next refit whose form the rule chooses:** align `response.ADMISSIBILITY`'s zero at zero with D28.
4. **The streamlining** (*Later*): best done before the 2026 trials arrive.
5. **From before:** the 2026 trials (the frozen-model test, D25; D27's θ by disease leaks the held-out year in today's leave-one-year-out); questions for the project lead (Q4–Q8, Q11); the Crop Risk Tool mapping; a faster corn fit. Computing the ROI in the browser was discussed and not pursued: keep the server as the one implementation unless the deployed latency calls for it (warm calls about 0.1 s, a cold start 2.4 s).
