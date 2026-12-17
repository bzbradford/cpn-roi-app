# Plan

Where things stand: the handoff, the open questions, what waits on others and the work ahead. Decisions are in `docs/decisions.md` (D#, and the answered questions), the methods in `docs/methods.md`, plans for work not yet started in `docs/plans/`, and earlier handoffs and the dated fit log in `docs/history/`.

## Handoff

**2026-12-17, session 20: D35's adoption rules implemented; the 2026 corn tests registered (D36); first analyses under the rules (D37).**

*Done* (branch `session-20-adoption-rules`, off `session-19-plan-review`; not pushed, not merged):
- **Package 0: D36**, the 2026 corn tests, registered and committed before anything else. On that day the corn export held 2019–2025 only.
- **Package 1: the tiered rule** in `pipeline/fit/response.py`:
  - `TIERED_RULE`: adjustment, moderator, reported;
  - `MATERIAL_RULE` and `materiality`, with thresholds corn $3.00, white mold $5.13, alfalfa $2.42;
  - `Test`, `term_test`, `verdict`, AICc, `detectable`.

  Categorical moderators are partially pooled. Corn's inoculation test is an adjustment. Each crop's study gets `econ` from its published file.
- **Package 2:** `response.arbiter_labels`, `score_at_level`.
- **Package 3:** in `pipeline/validate.py`, `compare_runs` and `form_verdict` (`SYMMETRIC_RULE`), with per-trial held-out log density (`trial_log_density`), `INCUMBENT_EXCEPTIONS`, and `run_crop(…, st=)` for a challenger.
- **Package 4:**
  - a *Power* table in every fit report (`response.power_table`);
  - calibration on the held-out predictions in `validation.md` §6b (`heldout_calibration`);
  - the per-crop calibration floor proposed (Q20).
- **Package 5:** the shared-definitions agreement for the plan's authors, `docs/plans/20261217-shared-definitions.md`. The maintainer sends it.
- **The log scale's tools:**
  - `validate.py --scale log` and `--compare-scales`;
  - `roi.py` serves the log response ratio when a file's `form.scale` is `log`: the lognormal mean, its interval, and the chance at ln(1 + c), with tests.

  No file uses it yet.
- **Package 6, analyses 1–3 (D37):**
  - **log scale adopted for corn and white mold**, alfalfa stays proportional;
  - **corn's inoculation intercept adopted as an adjustment**, served at natural infection: +2.89 ± 0.86 points, material by $3.06 against $3.00;
  - **state stays out** of the groupings: no variant fixes C3 or C4.

  Results: `docs/history/pipeline-log.md` (*D35's first analyses*). `docs/methods.md` §5.2 is rewritten for the tiered rule.
- Corn's full fit has **not** been rerun to completion with the new code. Its first run crashed in the natural-infection sensitivity once inoculation was adopted (fixed). `pipeline/build/corn/` still holds the published fit's files; `fit.json` was checked unchanged.

*Next.*

**Session 21: carry D37 into the published files.**
1. **The pipeline's scale flag.**
   - A per-crop `SCALE` (corn and soybean `log`): the fit rows' `yield_benefit` becomes ln(1 + benefit) after the negative-control screen, with the proportional benefit kept beside it.
   - fit.json's `model.form.scale`; `publish` writes `form.scale`.
   - The reports' economics (`published.class_economics`, `response.class_economics`, plausibility) use the lognormal mean and the log threshold, as `roi.economics` does.
   - `validate.setup` reads the published scale, and its challenger is the other scale.
   - The Bayesian model needs nothing beyond its rows.
   - Check what the API returns as `field_sd` on a log-scale crop: it is in log units; say so in its description.
2. **Refit corn** (log scale, inoculation adjustment at 0) **and white mold** (log scale): `pipeline.fit.corn` takes about 40 minutes now, with the pooled moderator tests. Then:
   - check realism (RULE step 0) on the log scale;
   - read corn's moderator table under the tiered rule (its first run);
   - run `pipeline.fit.bayes`, `pipeline.publish` from a clean commit, `pipeline.validate`, `bin/types`;
   - update the About page's wording if the "expected benefit" text needs the log scale.
3. **Q19 and Q20** (below) before the refit if the maintainer can answer: the inoculation variant, and the calibration floor.
4. **Package 6, analyses 4–8:**
   - region: soybean foliar leave-site-out; corn's calibration by region × class; region as a pooled moderator;
   - forward-chaining for corn;
   - the plan's exact θ-pressure specification;
   - the prior's Dirichlet concentration;
   - high-class coverage and z² for white mold and soybean foliar.
5. Merge `session-19-plan-review` and this branch into `main` (the maintainer's call).

Carried from session 19 (still open):
- **Outlier lists to the trial teams** (`pipeline/build/<crop>/outliers.md`):
  - corn 2023 DE Sussex plot 302, 2022 IN Tippecanoe 2 plot 403, 2022 KS Shawnee plot 112;
  - alfalfa 2016 Arlington R2-T1-D30-V1;
  - soybean foliar 2025 KY Princeton plot 17108, 2024 NE Harvard plot 310;
  - white mold 2019 IA Kanawha plot 401.

  Consider a df-dependent flag threshold.
- **To watch:** Xyway LFR's at-planting control eroding over 2019–22; soybean foliar's θ shifting by year (F6). Corn's intercept SE is 1.58× too small by CR2 clustered by state, unchanged by a state grouping (D37).
- **Reply to the plan's authors:** `docs/plans/20261217-statistics-plan-review.md` is the evidence record; with it, the shared-definitions draft.
- **The 2009–16 white mold trials** stay out (D34); revisit with S15.

Deploy and share:
0. **Review the trial summaries book** (the maintainer, next; re-render it first: alfalfa's chapter now has 26 trials and the corrected programs): `bin/publish-summaries --preview` (http://localhost:8788). New since session 16: figures sized for the 700 px column (1400 px images, at most 1.5× as tall as wide), titles and subtitles on each figure, numbered figures; the About page's floating outline. New in session 16: the soybean foliar chapter, the maps, programs by year, within trials, region and irrigation, disease prevented, trial CV.
1. **Deploy.** The live app still serves 2026-12-13's corn parameters; the next deploy carries 2026-12-17's (`2026-12-17-fcdd326`, after session 19's branch is merged), and before it session 12's refit (`2026-12-14-ab96e51`), D30's (`2026-12-14-25c71e7`), session 16's on the corrected trial IDs (`2026-12-15-2c95060`) and the alarm-based idle stop (session 11). Afterwards: the Worker's logs show `container stopping: idle 15 min` and a cold start's `container healthy after … ms`; the iframe embed works on the deployed host. The trial summaries are their own site (D31): first `bin/publish-summaries` (`npx wrangler login` once) to https://trials.cpn-tools.workers.dev, then the calculator's deploy, whose About page links there. The `trial-summaries` branch's rendered-book commits are not to reach `main`: bring its code changes over without them. Rerun `bin/publish-summaries` after every new export, corn efficacy refit or summaries change (`docs/deploy.md`). Optional: the `CLOUDFLARE_API_TOKEN` secret for deploys from GitHub; try `lite` now that `basic`'s cold start is known (`docs/deploy.md`, Cost).
2. **Share the link** with the project lead and a few trial-team members, for Q4–Q8 and the efficacy check.
3. **The maintainer, in the dev server:** the disease select's placement and wording; the ‡ mark; whether the CSV carries the disease name or id; the green tab badge's contrast; the 90rem width; the corn costs tab's height (long Xyway rate lines). Then push `main`.
4. **The About page:** D27, D30 and the validation results are in (session 15, edited by the maintainer); the rest of its wording is part of Q4.

Data and the trial teams:

5. **Send the questions:** F1–F14 to the soybean foliar trial team (F5, F6 and F10, product identity and severity scales, matter most for the fit; F9–F14 are the 2026 sheets'); C28–C30 and C25's update to the corn teams (`trial-data/questions.md`). Still unanswered from before: A8, C26, C27. New for the alfalfa team: A11–A14 (DI49), and what is left of A1–A5 and A7. Also DI47's station names used as the nearest town (AR Kerr, SD Felt Farm, PA Rock Springs, ND Prosper, MI Entrican, WI North and South Waupaca) and 2024 AR Pulaski's town.
   New (2026-12-16): the soybean foliar 2022–25 sheet checked against the cooperators' workbooks (`trial-data` DI54): corrected from them (2023 WI's layout, 2024 MO's brown spot under frogeye, 2022 IL's frogeye ×10, NE's dry-matter yields …), 2022–23 MI Lansing and 2023 ND Oakes back in the export, 2023 MS Stoneville and 2024 LA Winnsboro withheld; F15–F21 for the soybean foliar team (F21: the workbooks still missing, all of 2025 among them). Imported here (soybean foliar only), the trial summaries redeployed.
   New (2026-12-16): the 2009–2016 white mold trials (26, IL, IA, MI, WI; `trial-data` DI53) are curated and exported, with S12–S18 for the white mold teams (S15, how each state rated white mold, matters most). Imported (2026-12-16) so the trial summaries show them; the soybean fit leaves them out (`soybean.FIRST_YEAR` = 2017, its rows otherwise unchanged). *Decided (D34, 2026-12-17):* they stay out of the fit (their slope is half of today's; including them worsens prediction of 2017+); revisit with S15. Corn's and alfalfa's `pipeline/data` are a product list behind the exports, nothing else.
   **Programs as components in the trial summaries** (`docs/plans/20261216-program-components.md`): the thin programs in a collapsed table, and a model of the benefit on FRAC groups, timings and methods (`pipeline/summaries/components.py`). Done (D33, `docs/methods.md` §11): all four crops in the book. The book's table of contents now lists the h3 sections and marks the one being read in CPN green.
6. **Check the efficacy numbers against the CPN corn fungicide efficacy table** (the Corn Disease Working Group) before anyone quotes them.

Models:

7. **Q17, soybean foliar diseases:** decide how the crop appears and its pressure input, then a fit. `pipeline.ingest` has its `Crop` and severity rule (session 16, for the trial summaries' new chapter; the exploratory script uses them). Revisit soybean's site slope with it (its CR2 leaned as corn's did; with 25 white mold trials a site slope is likely unidentified, `profiles.md`).
8. **Crop price defaults from USDA (Q11):** the maintainer's three decisions, then about 1.5 days of work (`docs/plans/20261212-commodity-prices.md`).
9. **At the next refit whose form the rule chooses:** align `response.ADMISSIBILITY`'s zero at zero with D28. It would have changed nothing for alfalfa's D32 refit (the origin form also fails (5), the curves (2)), so it was left for the next crop.
10. **Alfalfa, after D32:** A8 (the served level rests on the 3 labelled trials) and Q16's rows are what's left; the strip studies stay in with their sensitivity fit. Small: `checks.realism` reports z = inf for a benefit and SE both 0 (0/0); the 2026-12-14 run's `trial + trial_cut_interval` rows (on the old data, not carried into the ideas note) had the same NaN-label bug.
11. **When the 2026 trials arrive:** the frozen-model test (D25; D27's θ by disease leaks the held-out year in today's leave-one-year-out). Also from before: questions for the project lead (Q4–Q8, Q11); the Crop Risk Tool mapping (D21); a faster corn fit. Computing the ROI in the browser was discussed and not pursued: keep the server as the one implementation unless the deployed latency calls for it (warm calls about 0.1 s, a cold start 2.4 s).

*Loose ends* (small, none blocking; sessions 9 and 10 and before. The trial teams' answers are *Next* item 5.)

Web:
- [ ] The ranking chart's wrapped Xyway labels overlap at phone width.

Corn efficacy and θ by disease:
- [ ] θ_p,mix's SE treats the diseases' estimates as independent.
- [ ] Observed severity ranges per program are not split by disease.
- [ ] The efficacy fit's offset (0.1) is the choice its sensitivity moves most (3 cells beyond half their interval at 0.5).
- [ ] Curvularia's programs barely differ (SD 0.08).
- [ ] Rare diseases (southern corn leaf blight, common rust) are not fitted.
- [ ] Efficacy is pooled over V10–R3 timings and rates.

Publishing:
- [ ] Corn's and soybean's fit.json have no `sites` table, so `publish.caution` cannot fire for them (their trials span 50 and 10 sites; corn's was 53 before DI47's trial-ID fixes).

Fit reports (at the next refit):
- [ ] The fit reports' and `bayes.md`'s economics tables still use the legacy defaults (soybean 40 bu/acre); only the published file and `publish.md` use 55.
- [ ] Corn's report and fit.json get the R5 tables.
- [ ] The corn report's note on the maintainer's form choice shows its corrected wording.
- [ ] The sensitivity fits labelled "no trial intercept" in the corn and alfalfa reports drop every grouping: relabel.
- [ ] Fit scripts should emit a class's short name.

Statistical notes:
- [ ] The validation could refit the Bayesian model per fold (review C, R7's fuller option).
- [ ] `bayes.md`'s Student-t variant takes every grouping's mixing variable at the same quantile, exact only with one grouping (a report-only variant).
- [ ] `published.fit` re-runs the moderation trend's F test on whatever rows it gets (`validate.py` holds the all-data decision; `Spec` should carry it).
- [ ] Corn's partially pooled slopes over-predicted some programs against their own high-class trials when last checked (2026-12-12, before D22 and D30: Quilt Xcel 6.1% against 1.1% in 8 trials; L30, and the validation report's *open concern*): recheck on the current model.
- [ ] Leave-trial-out scores condition on a held-out trial's year- and site-mates (fine for comparing forms; the leave-one-year-out validation is the out-of-sample test).

Data:
- [ ] Soybean Cadet label-rate units.

Standing practice: every republish runs from a clean commit, then `bin/types` (a corn publish takes about 8 minutes, `pipeline.fit.bayes corn` about 15).

## Open questions

Answered questions move to `docs/decisions.md`, keeping their ids.

- **Q19. A nested adjustment's larger variant (new, D37).** `response.TIERED_RULE` adopts, among the passing variants of one adjustment, the one with fewer terms. For corn's inoculated trials both pass:
  - the intercept: +2.89 ± 0.86 points, material by $3.06 against $3.00;
  - the intercept and slope: slope +0.220 ± 0.050, z 4.4; $10.46/acre at high pressure.

  Leaving a clear slope shift out leaves the pooled slope biased upward at natural infection. Should the larger variant win when its added terms are themselves clear (|z| > 2)? That would serve corn about $10/acre lower at high pressure. This was raised after seeing the result, so a change is recorded as such.
- **Q20. The calibration floor in $/acre (D35's R5, second step).** The gate's floor is 1 point of benefit, which is corn $9.00, white mold $6.60 and alfalfa $1.50 at the defaults. Options, to decide before the next refit of any crop:
  - (a) the materiality threshold: corn $3.00 (0.33 points), white mold $5.13 (0.78), alfalfa $2.42 (1.61);
  - (b) half of it: $1.50, $2.57, $1.21;
  - (c) keep 1 point.

  With (a) or (b), corn's gate tightens and becomes mostly the 2-SE test. My reading is (a): one dollar figure per crop serves both rules.

- **Q4. The UI direction (D11).** Does the redesign answer the right questions? Points to look at: the wording of the answer ("6 of 17 programs are expected to pay…", "Not certain: every 95% interval includes a loss"); "Chance to break even" instead of "breakeven probability" in the UI (the API keeps its names); the two-tone interval bands; cost vs. benefit as value of yield preserved against cost with a breakeven diagonal (the legacy chart plotted net benefit against cost); the what-if view (best 4 by default, colors that stay with a program). Settled: unchecked programs (products a grower doesn't have) stay in the results, grayed out below the checked ones; the answer covers the checked ones.
- **Q5. Credits on the About page.** Contributors, funding and contacts per crop (in the documentation drafts) are left out for now. Names may now go in the repo case by case (CLAUDE.md), so the credits can live on the About page once the project lead confirms the list (the drafts have open questions about who contributed to which crop). The draft's "simulations" wording is replaced by the exact calculation (D9).
- **Q6. Disease severity inputs.** Direction set by D16: a few disease-pressure classes in the app, a continuous input in the API. Provisional classes from the fits (D17; `fit.json` `pressure_classes`): corn < 1 / 1–5 / 5–20 / ≥ 20% severity; soybean DIX < 5 / 5–20 (thin) / ≥ 20; alfalfa defoliation < 5 / 5–15 / ≥ 15% (thin, 40-day cuttings only); labels none or trace / low / moderate / high. Open: the classes' names, cut points and wording for each crop (with the project lead; L7, L12, L28, L30). (a), the intercept, is answered by the refits: about 0 without disease for soybean (L5) and corn (L30).
- **Q7. Corn region × slope (DI37, C27).** The response per point of disease difference is 0.200 in northern trials and 0.052 in southern ones (ΔAIC −27.8), but it cross-validates only weakly (13.4 ± 12.9) and runs against the extension view that fungicides pay under heavy southern rust; later rating in the South may explain it. Not adopted; needs the project lead and the southern trial teams. *More evidence, no change (review C, R8):* at 20% severity or more, northern trials gained 8.3% on average (33 trials) and southern ones 2.4% (26), the North higher in 7 of 7 years; in the moderate class the order reverses (3.5 against 4.8). With D22's site effect in the model a South × slope term is −0.185 ± 0.260 (z −0.7, AIC 1.5 worse): the site random effect now absorbs most of it. Still one curve serving two regions that differ at high pressure. *A region or state input (asked by the maintainer, 2026-12-13): not now.* By the moderator rule (D17) a region × slope term is not adopted: ΔAIC −0.9 where the rule asks −4, and a leave-trial-out gain of 0.4 ± 2.6 where it asks 2 SE. A state input has less behind it still: 24 states and provinces, 12 of them with under 9 trials. A location is a stand-in for what differs (which disease, when it arrives relative to grain fill, when severity was rated), so the questions for the project lead and the southern teams come first (C27), and the main disease, which the trials record, may be the better input (southern rust's slope shift says the same as region's). If a term passes on the 2026 trials: an optional `region` input from the parameter file (its states listed there, the pooled answer when it is not given, a flag for a state outside the trial states), estimated with partial pooling, not a fit per region. Cheap in the meantime: each crop's states and trial counts in the crop spec and on the About page.
- **Q8. Publishing choices to review (D18).** (a) Default classes: moderate pressure for every crop (the maintainer, `publish.DEFAULT_CLASS`; corn moderate 5–20%, soybean moderate-or-high, alfalfa moderate). A class is now a mixture over its trials' severities (D21); the axis marks are class medians (soybean moderate-or-high 32). (b) *Answered (the maintainer, 2026-12-13):* soybean's default yield is 55 bu/acre (`publish.DEFAULTS`), about Wisconsin's recent average and the middle of the trials' untreated yields (program medians 50–61); the legacy 40 sat well below them. (c) The posterior-vs-REML limit (0.5 SE): no crop needs an override since D23 (max z: corn 0.43, soybean 0.30). Soybean's override after D22 (z +0.51) was a symptom of the per-grouping priors (review C, R1); corn's under D21 (z −0.60) went with D22. (d) Derived default costs: corn's Xyway combinations priced at the legacy 15.2 fl oz Xyway (the Lucento trials used 5.9–8.35), fluazinam R1 fb Miravis Neo at 16 + 16 fl oz (trials 12 + 13.7); Cobra V4/V5 fb Domark, Heads Up and Heads Up fb Domark have no default cost. (e) *Answered: not pursued.* A Student-t closed form would match the posterior predictive's tails for small chances (D9); the gain is too small for another form. (f) *Answered: relabelled.* The yield input was described as "absent any disease pressure", but the benefit is relative to the untreated yield, so the gain was overstated by the untreated loss (a few percent); it is now "the yield you expect without a fungicide" (`publish.YIELD_DESCRIPTION`). Open: (a) and (d).
- **Q11. Crop price defaults from USDA (`docs/plans/20261212-commodity-prices.md`).** Recommended: corn and soybean from the WASDE projected season-average farm price (national, monthly, no key: $4.60 and $12.10 in the Dec 10, 2026 release), alfalfa from NASS prices received for alfalfa hay by state (monthly, about a month behind), fetched by a scheduled pipeline job into a dated, sourced `params/prices.json` that the API serves as the default (the user can still override). Futures can't be republished without a licence. To decide first: alfalfa price per dry or as-fed ton (the yield is dry, L13), the hay price range (100–300 excludes some states), and whether to offer a state selector (alfalfa first). About 1.5 days of work.
- **Q16. Alfalfa's rows without RFQ (new, from D24).** 44 rows of two trials (2014 Arlington, 2015 Arlington) have yield and defoliation but no RFQ (48 rows of three trials before session 17: the third, "2014 Arlington 2", is a copy of three of 2014 Arlington's treatments and is no longer curated, trial-data DI49). They were left out because the model had an RFQ term. It no longer has, and they are still out (`alfalfa.REQUIRE_RFQ`), because letting them in changes the evidence and nobody has decided that: their mean benefit is +9.8% against +2.2% for the fit's rows, at little defoliation (0.75–10%), and none labels its cutting interval. Let in (the report's sensitivity fit as of 2026-12-13, 300 rows, 16 trials, before the copy was dropped): the unlabelled-interval term takes their level, the labelled 30-day intercept falls by 1.8 points, and the expected net at the defaults falls by $2 to $7 (Headline −$16.0 → −$19.3); no program pays either way. To settle first, with the trial team: what the served level stands for (A8), which these rows make matter more. (The shared check plots asked about here were the copy, now settled.) My reading: once those are answered there is no reason left to keep the rows out.
- **Q17. Soybean foliar diseases in the app (new, 2026-12-14).** The 2022–25 uniform trials (`soybean-foliar`, DI41–DI46) could give the calculator a second soybean model. To decide before fitting: (a) *How it appears:* a crop of its own (e.g. `soybean-foliar`, "Soybean: foliar diseases", R3 programs) beside white mold (R1 programs, DIX), or one soybean crop with a disease choice as corn's D27. They share little (timing, pressure measure, programs, trials), so my reading is a crop of its own. (b) *The pressure input:* corn's form (response proportional to the disease the program prevents) fits these data poorly: the gain is about 4% whatever the rated severity, and most trials had little disease, so the fit would be mostly an intercept and "zero at zero" (D20) would likely fail. Options: classes by the main disease's severity (frogeye, the one with a hint of a slope), once the scales are known (F6); a pressure-free model (the mean response with its field SD, perhaps by region or irrigation) stating that the trials did not show a link to rated disease; or both, compared by the leave-one-year-out validation. (c) *Which programs:* the eleven of the 2022–24 protocol (41–65 trials) are well supported, though 2025's protocol kept only Delaro Complete and Miravis Top of them (the others' evidence ends in 2024); the 2025 additions (Adastrio, Badge, Affiance, generic Quilt, Delaro Complete at R5 or R3 fb R5, Viatude: 18–30 trials, one year) and the rest (≤ 9 trials) need the publishing thresholds' rule. (d) *The odd trials* (DI46): by the existing rules (the negative-control screen, D21), not by hand. *From the plan's review (D34, 2026-12-17; data 2022–2026, 98 trials):* fit it on the log response ratio as well, since it tames Tallassee's +134% and the skew. No region term passes. θ shows no pressure slope that survives, but does shift by year, so settle the scales first (F6). The plan's FLS + SBS measure is a candidate pressure input beside the main disease. Its slope (0.29 ± 0.07) is unchanged by SIMEX. **The pressure-free headline is withdrawn** (§5.8 of the review): on 2022–2026 the linear model calibrates and validates out of sample, and the pressure-free one under-predicts the high class by 4 points. Linear is the baseline, a concave term the challenger. The intercept is 2.1 ± 0.7%; the plan's 2.8% is mostly the Tallassee rust trial sitting at zero pressure under FLS + SBS.

## Waiting on others

Answers needed from the original analyst (the merged 2019–2025 corn dataset and its fit script, the soybean b1 = 0.55, the soybean cleaning code, the upstream pipeline repos: `docs/source-data.md`; still open: L11, the default costs' survey, and L28, the soybean slope; the refit settled L5, L9, L19–L22, L25 and L26, see the index in `docs/legacy-audit.md`), the project lead (L7, UI edit notes) and the CPN website team (DNS, no rush). The maintainer tracks these in the gitignored `tmp/TODO.md`; record the answers here and in `docs/legacy-audit.md` as they arrive.

## Integration with a Crop Protection Network tools site

An idea under discussion (the maintainer, 2026-12-13), not decided: a tools site split off from cropprotectionnetwork.org, so integrations and updates can move faster than the main site. It would gather this calculator, the seed-treatment database (`../whats-on-your-seed-v2`), a fungicide efficacy ranking from extension staff, a disease-reporting tool, the Crop Risk Tool (R Shiny for now) and more later.

The direction, as discussed:

- **Separate apps under a small parent site, not one app with every tool in it.** The tools are built differently (a static Svelte site, Svelte with a Python API in a container, R Shiny), release on their own schedules and may be owned by different teams. Each keeps its own repo and deploy, and a broken deploy breaks one tool, not the site.
- **One domain, one subdomain per tool** (e.g. `roi.`, `seed.`, `risk.`), the parent at the root. Each tool keeps its own origin and needs no path prefix (paths on one hostname work on Cloudflare too, but every app then has to know its prefix). Until a domain is arranged: `*.cpn-tools.workers.dev`; this app is the Worker `roi`.
- **The parent is a small static site:** a card per tool saying what it answers, linking out. Every tool carries the same thin header linking back. Link to the tools rather than framing them: opened directly, a tool keeps working links, the back button and phone layouts. Iframes stay for embedding single tools in cropprotectionnetwork.org pages (this app supports that; its resize message, `cpn-roi:resize`, could become one convention shared by every tool).
- **A shared look:** the CPN tokens and fonts already shared with the seed tool, as a small shared stylesheet and header (copied, or a tiny package).
- **Shiny as it is:** the Crop Risk Tool linked on Posit Connect, moved to its own subdomain whenever convenient.
- **Share data through APIs, not code:** this API already serves efficacy by disease, and the chat agent calls the tools' APIs.

To settle early:

- **The domain.** A Worker custom domain needs the domain's DNS zone on the Cloudflare account. If cropprotectionnetwork.org's DNS lives elsewhere, putting only a subdomain such as `tools.cropprotectionnetwork.org` on Cloudflare is (to check) an Enterprise-plan feature; a separate inexpensive domain held wholly on the account avoids that. Moving this app means a DNS change, the new host in `worker/wrangler.jsonc`'s `ALLOWED_HOSTS`, and a redeploy.
- **Two efficacy sources.** This API's efficacy by disease (D26) comes from trial data; the extension staff's ranking is expert judgement. If both appear on the tools site, label each with its source and link between them, so growers don't meet two tables that seem to disagree (with *Next* item 2, the check against the CPN corn efficacy table).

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
- [x] Cloudflare Containers deploy (2026-12-14, `https://roi.cpn-tools.workers.dev`; `docs/deploy.md`): cold start 2.4 s on `basic`; `CPN_ROI_ALLOWED_HOSTS` set from `wrangler.jsonc`.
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
- [x] Production routing: the web build and `/api` on one host (`worker/`: the Worker serves the static build and forwards `/api/*` unchanged to the API container, which takes the prefix from `CPN_ROI_ROOT_PATH`; D2, `docs/deploy.md`).

### Phase 4: pipeline

- [ ] Cost-survey ingest (xlsx → default costs with medians, sources, year).
- [x] Per-trial table (one row per trial × experiment unit × treatment: treated and check means, plot counts, MSE and df per measure, program, year, state, trial type), validated on load (`pipeline/ingest.py`, `load`); one source, the trial-data exports (Q3, L27).
- [x] **Refit from the raw data (D12).** All three crops refitted and published from the curated data (`docs/methods.md`). Trial data curated and exported (`trial-data/`, D13) and ingested (above).
  - [x] Shared fitting core (`pipeline/fit/`): the yield mixed model, θ, observed ranges, the behaviour checks and a report per crop (D14).
  - [x] Fits per crop (D14): `pipeline/fit/<crop>.py`, reports in `pipeline/build/<crop>/`; corn, soybean (white mold) and alfalfa published. Soybean foliar diseases: Q17.
  - [x] Meta-analytic model in the core (D16): known sampling covariance, heterogeneity estimated; refit all crops (`fit/meta.py`, metafor as the test oracle).
  - [x] Response by disease-pressure class or monotone shape; moderators (disease, region, year, timing) (D16, D17, L30; region open, Q7).
  - [x] Bayesian hierarchical model as a comparison (D16, D18; `fit/bayes.py`).
  - [x] Publish step: `fit.json` + the posterior → `params/<crop>.json` as a new version with provenance (export checksums, commit, seed, checks), the new schema; `bin/types` (D18).
  - [x] Pressure classes and ranges from the data (Q6 provisional, D16, D17); flag inputs outside the observed ranges (L12).
  - [~] **Per-program behaviour checks** before publishing (signs, losses, rank changes and the realism sweep run in `fit/checks.py` and are recorded in each parameter file; open: (d) and the review with the original analyst) (automated, in the pipeline's validation): sweep every program across every input's range, other inputs at their defaults and presets, and report (a) any term whose sign runs against the agronomic expectation or the other programs (benefit falling as disease rises, L9; L25), with its interval; (b) yield loss predicted anywhere in the observed ranges (L19); (c) rank changes across each input and what drives them (intercept vs slope); (d) programs that pay nowhere, or everywhere, in the ranges (L26); (e) each program's n, trials, years and observed input ranges, flagging thin ones (L20, L22). Review the report with the original analyst; a published version records the checks it passed.
  - [ ] Compare with the legacy parameters (parity report) and write up what changed and why.
- [x] **Efficacy by disease, corn** (D26 step 1): `fit/efficacy.py`, `publish_efficacy.py` → `params/efficacy/corn.json`, `/v1/efficacy`, MCP `get_efficacy`, a section of the corn chapter of the trial summaries.
- [x] **Disease-aware corn ROI** (D26 step 2, D27): θ by disease from the efficacy fit, an optional main-disease input (unknown: pooled θ), the yield response's disease test set before it was run (one response for every disease). Several diseases at once: later, if asked.
- [ ] **Soybean foliar diseases** (Q17): a fit and, if it passes, a crop in the app.
- [ ] **Crop price defaults from USDA** (Q11; `docs/plans/20261212-commodity-prices.md`): a scheduled pipeline step writing a dated, sourced `params/prices.json`, served as the price default.
- [x] **Trial summaries** (D16; `pipeline.summaries`, `reports/trial-summaries/`): a Quarto report generated by the pipeline from the cleaned data. A chapter per crop system and disease: coverage (years, states, trials, programs), disease pressure, yield response by program and pressure class, data quality (excluded rows and why).
- [ ] GitHub Actions: run, validate, commit parameter changes.

### Later

- [x] **Streamline the paper trail (the maintainer, 2026-12-13; done 2026-12-14).** `docs/methods.md` (adopted methods in full, approaches tried in brief), `docs/decisions.md`, `docs/history/`.
- Point the CPN agent at this API instead of its own `roi.py`.
