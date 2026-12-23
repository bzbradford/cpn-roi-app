# Session handoffs

The handoffs `PLAN.md` carried at the end of each session, moved here verbatim when `PLAN.md` was reorganised (2026-12-14), newest first. Their open *Next* items were carried into `PLAN.md`'s current handoff; what is done is recorded here and in git history.

*Closed on 2026-12-23:* session 25's is the last. `PLAN.md` is a roadmap now, and what a session did is in the commits, the decisions, the plans and the pipeline log. The items that were still open went to `PLAN.md` and `docs/questions.md`.

## 2026-12-20, session 25: D40 built as amended by D41 (the maintainer): one product catalog for every crop, priced per unit, shared across the tabs, a per-unit/per-application switch and a ±25% default-price adjustment; every crop republished with parts; on branch `d40-product-costs`, for the maintainer's dev-server review

*Done* (branch `d40-product-costs`, from `main`, not merged, not pushed; `bin/ci` passes: Python 509 + 135, web 230):
- **D41** (amends D40), the plan rewritten (`docs/plans/10-product-costs.md`). 57 programs over the four crops use 33 products.
- **The catalog** (`params/products.json` `2026-12-20-809fe39`; schema and the one pricing rule in `src/cpn_roi/products.py`; built by `pipeline/products.py`): one default price per unit per product, the 2024–25 cost summary's U.S. median per unit where it prices the product, else the legacy default per unit, else null (no proxies). Products with no per-acre rate (Heads Up, OxiDate 2.0) are priced per application. One application's cost is half-up to the cent (`application_cost`, the same expression in the web app): Python's `round` took Proline's $26.385 to $26.38.
- **Parts in place of per-program defaults:** each program lists `parts` (product, this crop's rate, uses); the crop files hold no default cost, the API prices them from the catalog. Publish stops on a parts problem (unknown product, two rates in a crop, rate text or passes disagreeing); the move from the pre-D41 defaults is a diagnostic (`cost_moves`, `MOVES`), so a new price list publishes. `tests/test_products.py` pins the D41 transition: retire it when the prices next change.
- **Eleven default costs moved** (one price per product; `docs/history/pipeline-log.md`, L35): corn's Quilt Xcel $10.50 → $14.27 (L34 resolved); white mold's Delaro Complete 27.03 → 23.44, Endura 41.32 → 35.72 (both single sprays; R1 fb R3 82.64 → 71.44; MW10's per-oz quote read per acre, 2026-12-20), Miravis Neo 27.92 → 27.69, fluazinam 59.04 → 58.75 and with Miravis Neo 86.96 → 86.44; alfalfa's Aproach 13.59 → 10.23, Priaxor 17.81 → 15.28, Quadris 14.77 → 10.80.
- **Republished:** white mold `2026-12-19-86a29f6`, soybean foliar `2026-12-19-cc0787e`, alfalfa `2026-12-17-1f092e4` (posteriors identical, checked), with ", late in the season" gone from soybean foliar's pressure text and Endura's "8 oz". **Corn was refit** (`2026-12-20-6dfda77`): its `fit.json` predated the 2026-12-19 export, which has the Ontario Quilt Xcel fix (D38; 1729 rows, was 1726; Quilt Xcel 35 trials, was 33). Every coefficient within 0.10 SE of `0626648`; nets move at most $0.55, the chance to break even at most 0.008; Quilt Xcel rank 6 → 8, Headline AMP and Veltyma swap.
- **API and MCP:** `product_prices` ($/unit, any catalog id, null leaves out the programs using it), `default_price_change` (−25 to 25, the defaults only), per-program `costs` kept as an override; responses echo the prices used, the catalog version and each program's parts; `GET /v1/products` and MCP `get_products`.
- **Web:** prices, product checkboxes, the switch (per application by default) and the adjustment shared across the crop tabs (`lib/products.ts`, `lib/product-prices.svelte.ts`); the cost tab one row per product (branded A–Z, then generics), the rate and the other view's price under each; product tips (default source, programs that use it); program notes and the product-cost composition ("2 × $23.44") on the results' program names (not the ranking chart's labels: ECharts labels can't hold a Tip); left-out lines name the products; CSV adds `products`, `default_price_change_percent`, `products_version`; About text.
- **The branch review's fixes** (2026-12-20): left-out entries split `products_cleared` / `products_without_default` (`products` their union) with a message that names both; the results name no program the user unchecked; per-unit prices typed and shown to 4 places (`CostInput` `decimals`); per-application products one rounding in both views; the rounding rule worded as it is in the MCP docs; dead code removed (`CropState.programs`, `CropPrices.missing`, `productCostNote`, `missingPrices`, `totalCost`); the slider's track in `--color-control`; the crop file's pays check and served answers price from the catalog `build` uses (its version in the check; takes effect at the next crop publish); a pricing parity fixture at non-default prices (`soybean-priced-roi.json`, `products-parity.test.ts`); docs.

*Start here next session:*
0. **D42, "non-treated" (2026-12-21): done and deployed.** The export rerun, every crop refit and republished (text only, except corn: the efficacy fit's second pass, at most $0.15/acre at the defaults; `docs/history/pipeline-log.md`), the calculator and the trial summaries redeployed. `bayes.md` stale for every crop. The product id `Nontreated` and cooperators' notes keep their spelling (a choice for the maintainer).
1. **Component tests for the new cost-tab layout** (the maintainer approved it in the dev server, 2026-12-20; the slider's default mark included). Merged into `main` (`ee15974`), pushed, deployed 2026-12-20: the calculator (`roi.cpn-tools.workers.dev`, catalog `2026-12-20-809fe39` and the four crops live, checked) and the trial summaries. Still to do: delete the merged branches (`session-19-plan-review`, `session-20-adoption-rules`, `trial-data-zeros-and-scales`, `session-22-soybean-foliar-2025`, `d40-product-costs`). Confirm in the Worker's logs that the deploy's `container restarting` line appeared.
2. **The rest of the maintainer's dev-server review** of the soybean foliar tab's results side.
3. **When the supplier's prices arrive:** they go in `pipeline/products.py` as `supplier` prices per unit and the catalog is republished alone (no crop republish, D41). Record the C4 failure in soybean foliar's parameter-file notes at its next publish.
4. **Stale after corn's refit:** `bayes.md` for corn and alfalfa, corn's validation report (rerun `validate corn`), the corn efficacy fit is unaffected. `tmp/cpn-agent`'s ROI port: note the new price fields for its replacement by the API.
5. **Chase F14 and F8 (DI46) with the trial teams**, then rerun `validate soybean-foliar`.
6. **For the trial teams** (`trial-data/questions.md`): Badge 28.8 fl oz/A in 12 trials against the protocol's 1.5 pt (F18); F22; F5.
7. **Small, from the fit:** two-pass programs are no better than one R3 spray; 2023 IN Vincennes' Topsin at 4.5 fl oz/A (DI54); soybean label ranges missing for many kept products. `docs/methods.md`'s header and §6.1 cite an older corn version (live: `2026-12-20-6dfda77`); §6.2's form and REML paragraphs still describe white mold's `fd79ded`.

*Next.*

1. **Package 6, what is left** (`docs/plans/6-adoption-rules.md`): corn's calibration by region × class (analysis 4's corn part); forward-chaining for corn (analysis 5). Analyses 6 and 7 done (2026-12-18); soybean foliar's leave-site-out region test is in its fit (not adopted); analysis 8 for soybean foliar done with its validation (2026-12-19). Consider validating the posterior per fold (analysis 7's side finding).
2. **Look at corn's foliar timing moderator.** Its pooled term gains +5.1 ± 3.6 leave-trial-out and is material, but it is below the 2.28 SE bar. Report only; no change.
3. **Deploy the calculator** (sessions 19–21 merged and pushed; sessions 22–24 merged into `main`, not pushed; session 25 on `d40-product-costs`): once merged it carries the catalog `2026-12-20-809fe39`, corn `2026-12-20-6dfda77`, white mold `2026-12-19-86a29f6`, soybean foliar `2026-12-19-cc0787e` and alfalfa `2026-12-17-1f092e4` (*Deploy and share* 1).
4. **Push `main`** and delete the merged branches (*Start here* 1).
5. **Small, statistical:**
   - The fit reports' legacy-parity tables mix scales: coefficients on the log scale beside the legacy proportional ones (≈ for small benefits). The benefit comparison is converted (e^η − 1, the median).

Carried from session 19 (still open):
- **Outlier lists to the trial teams** (`pipeline/build/<crop>/outliers.md`):
  - corn 2023 DE Sussex plot 302, 2022 IN Tippecanoe 2 plot 403, 2022 KS Shawnee plot 112;
  - alfalfa 2016 Arlington R2-T1-D30-V1;
  - soybean foliar 2025 KY Princeton plot 17108, 2024 NE Harvard plot 310;
  - white mold 2019 IA Kanawha plot 401.

  Consider a df-dependent flag threshold.
- **To watch:** Xyway LFR's at-planting control eroding over 2019–22; soybean foliar's θ shifting by year (F6; 2026-12-19: no 2026 shift, years go both ways, 2024 the lowest). Corn's intercept SE is 1.58× too small by CR2 clustered by state, unchanged by a state grouping (D37).
- **Reply to the plan's authors:** `docs/plans/5-statistics-plan-review.md` is the evidence record; with it, the shared-definitions draft.
- **The 2009–16 white mold trials** stay out (D34); revisit with S15.

Deploy and share:
0. **Review the trial summaries book** (the maintainer, next; re-render it first: alfalfa's chapter now has 26 trials and the corrected programs): `bin/publish-summaries --preview` (http://localhost:8788). New since session 16: figures sized for the 700 px column (1400 px images, at most 1.5× as tall as wide), titles and subtitles on each figure, numbered figures; the About page's floating outline. New in session 16: the soybean foliar chapter, the maps, programs by year, within trials, region and irrigation, disease prevented, trial CV.
1. **Deploy.** The live app still serves 2026-12-13's corn parameters; the next deploy carries soybean foliar `2026-12-19-f4af054` and its tab (sessions 23–24, merged into `main`), corn `2026-12-17-0626648` and white mold `2026-12-19-10f1dfd` (session 21's log-scale model `52c76bb`, republished with the shared soybean inputs), and before it session 12's refit (`2026-12-14-ab96e51`), D30's (`2026-12-14-25c71e7`), session 16's on the corrected trial IDs (`2026-12-15-2c95060`) and the alarm-based idle stop (session 11). Afterwards: the Worker's logs show `container stopping: idle 15 min` and a cold start's `container healthy after … ms`; the iframe embed works on the deployed host. The trial summaries are their own site (D31): first `bin/publish-summaries` (`npx wrangler login` once) to https://trials.cpn-tools.workers.dev, then the calculator's deploy, whose About page links there. The `trial-summaries` branch's rendered-book commits are not to reach `main`: bring its code changes over without them. Rerun `bin/publish-summaries` after every new export, corn efficacy refit or summaries change (`docs/deploy.md`). Optional: the `CLOUDFLARE_API_TOKEN` secret for deploys from GitHub; try `lite` now that `basic`'s cold start is known (`docs/deploy.md`, Cost).
2. **Share the link** with the project lead and a few trial-team members, for Q4–Q8 and the efficacy check.
3. **The maintainer, in the dev server:** the disease select's placement and wording; the ‡ mark; whether the CSV carries the disease name or id; the green tab badge's contrast; the 90rem width; the corn costs tab's height (long Xyway rate lines). Then push `main`.
4. **The About page:** D27, D30 and the validation results are in (session 15, edited by the maintainer); the rest of its wording is part of Q4.

Data and the trial teams:

5. **Send the questions:** F1–F14 to the soybean foliar trial team (F5, F6 and F10, product identity and severity scales, matter most for the fit; F9–F14 are the 2026 sheets'); C28–C30 and C25's update to the corn teams (`trial-data/questions.md`). Still unanswered from before: A8, C26, C27. New for the alfalfa team: A11–A14 (DI49), and what is left of A1–A5 and A7. Also DI47's station names used as the nearest town (AR Kerr, SD Felt Farm, PA Rock Springs, ND Prosper, MI Entrican, WI North and South Waupaca) and 2024 AR Pulaski's town.
   New (2026-12-16): the soybean foliar 2022–25 sheet checked against the cooperators' workbooks (`trial-data` DI54): corrected from them (2023 WI's layout, 2024 MO's brown spot under frogeye, 2022 IL's frogeye ×10, NE's dry-matter yields …), 2022–23 MI Lansing and 2023 ND Oakes back in the export, 2023 MS Stoneville and 2024 LA Winnsboro withheld; F15–F21 for the soybean foliar team (F21: the workbooks still missing, all of 2025 among them). Imported here (soybean foliar only), the trial summaries redeployed.
   New (2026-12-19): soybean foliar's validation leans on F14 (2026 NE Concord, AL Tallassee, OH South Charleston: the moderate class's spread) and F8 (2024 MS Stoneville, DI46: the low class's C4 gap); rerun `validate soybean-foliar` once answered.
   New (2026-12-18): the 2025 template (24 of 2025's 30 trials, `trial-data` DI54) checked and collected: yields all as compiled; corrected from it 2025 KY's frogeye (three dated ratings, each the mean of three readings, was one reading), NC Rocky Mount's rows (30 in; its '.' for disease stays 0, DI50), LA's Trivapro timing and dates; 2025 AL Tallassee withheld on its cooperator's note (DI46; export 100 trials). Imported here and ingested; the trial summaries redeployed (2026-12-18). F5, F7, F8, F19–F21 updated.
   New (2026-12-16): the 2009–2016 white mold trials (26, IL, IA, MI, WI; `trial-data` DI53) are curated and exported, with S12–S18 for the white mold teams (S15, how each state rated white mold, matters most). Imported (2026-12-16) so the trial summaries show them; the soybean fit leaves them out (`soybean.FIRST_YEAR` = 2017, its rows otherwise unchanged). *Decided (D34, 2026-12-17):* they stay out of the fit (their slope is half of today's; including them worsens prediction of 2017+); revisit with S15. Corn's and alfalfa's `pipeline/data` are a product list behind the exports, nothing else.
   **Programs as components in the trial summaries** (`docs/plans/4-program-components.md`): the thin programs in a collapsed table, and a model of the benefit on FRAC groups, timings and methods (`pipeline/summaries/components.py`). Done (D33, `docs/methods.md` §11): all four crops in the book. The book's table of contents now lists the h3 sections and marks the one being read in CPN green.
6. **Check the efficacy numbers against the CPN corn fungicide efficacy table** (the Corn Disease Working Group) before anyone quotes them.

Models:

7. **Soybean foliar after D39** (Q17 answered, published and served 2026-12-19; `docs/plans/8-soybean-foliar-crop.md`): the republish on the maintainer's prices (*Start here* 2); phase 6, a disease choice, later (waits on F6, F19). Its site slope was not adopted (REML SD 0); white mold's site slope is still worth revisiting with more trials (likely unidentified with 25 trials, `profiles.md`).
8. **Crop price defaults from USDA (Q11):** the maintainer's three decisions, then about 1.5 days of work (`docs/plans/1-commodity-prices.md`).
9. **Default costs (L34):** with the prices from the list, set corn's and white mold's defaults at their next publish (Quilt Xcel's $10.50 is its rate). Partly in place: `pipeline/costs.py` reads the 2024–25 survey and prices a crop by rules per program (soybean foliar's interim costs); corn and white mold would need their own `RULES`, or the supplier's prices.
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

## 2026-12-19, session 24: the maintainer's dev-server review of the cost tab (one row per program, a shared cost box, notes on underlined text), the two soybean crops' shared yield and price, tabs kept across crops, the API reloading on parameter changes; D40 planned (one cost per product); the branch merged into `main`

*Done* (branch `session-22-soybean-foliar-2025`, merged into `main`, not pushed; the web app, `bin/dev` and the records; no parameter file changed):
- **Cost tab** (`CostTable.svelte`), reviewed in the dev server step by step:
  - Two rows per program: the name and its cost box, then the rate, with "No default cost" (none published) or "Enter a cost" (a default cleared) right-aligned under the box until a cost is entered.
  - No total column. The application cost sits on one line with its box at the right edge, lined up with the product boxes; "Product cost" is the same size.
  - The summary line and the tab's marker count every program without a cost, checked or not (the checkbox, not a blank cost, is how to set a program aside).
- **`CostInput.svelte`**, the dollar box for the product costs and the application cost:
  - a "$" inside it once it holds a cost, and the text centred;
  - rounded to the cent as typed (`parseCost`), shown to the cent on leaving (`formatCost`), a typed "$" allowed;
  - a placeholder and a fill (light yellow) while empty.

  An unusable application cost clears its value, so the results wait.
- **`Tip.svelte`** replaces `InfoTip` (deleted): notes on the dotted-underlined text, with a pointing cursor. The note follows the pointer (`lib/cursor.ts`); opened by keyboard, it sits by the text. Every former (i) is now a tip: field labels, both cost headings, the results' "Breakeven cost" and "Chance to break even", the summary. The program names in the cost list aren't tab stops; their note is read with the cost box.
- **Program notes** (`programNote`, `flags.ts`): trials and years (few when thin, under the crop's `thin_below`), trials by disease for corn, then the default cost's source. A legacy default now reads "the earlier calculator's, from its cost surveys".
- **The two soybean crops share yield and sale price** (`SHARED_FIELD` in `catalog.ts`, the store in `crop-state.svelte.ts`): a change on one shows on the other; reset resets both. Everything else stays per crop.
- **The inputs tab and the results view are one choice across crops** (`lib/panel-tabs.svelte.ts`), so switching crops no longer flips them.
- **`bin/dev` reloads the API on `params/*.json` changes too** (`watchfiles`, a dev dependency). The dev server had been serving white mold's file from before its 2026-12-19 republish (yield up to 80).
- **D40** (the maintainer): one cost per product, a checkbox per product, generics last. Planned, not started: `docs/plans/10-product-costs.md` (pipeline and republish, API, web; about 1.5 sessions). The legacy app had one cost per program too.
- Tests for each of the above (195 web tests); `bin/ci` passes.

*Start here next session:*
1. **Push `main`** (this branch merged; sessions 22–24), then **deploy** (*Deploy and share* 1). Delete the merged branches: `session-19-plan-review`, `session-20-adoption-rules`, `trial-data-zeros-and-scales`, `session-22-soybean-foliar-2025`.
2. **The rest of the maintainer's dev-server review** (the results side of the soybean foliar tab), then the tests tightened. Open from it: the pressure line reads "…main foliar disease, late in the season in an untreated field": drop ", late in the season" from `publish`'s `severity_scale` at the next publish.
3. **Republish when the maintainer's prices arrive:** the supplier's prices replace `costs.py`'s rules for soybean foliar (costs don't enter the fit), and L34's corn and white mold defaults at their next publish (Quilt Xcel's $10.50 is its rate). Record the C4 failure in soybean foliar's parameter-file notes then. D40's republish could take them in the same go (its plan, *Order and size*).
4. **D40, one cost per product**, when the maintainer schedules it (`docs/plans/10-product-costs.md`).
5. **Chase F14 and F8 (DI46) with the trial teams** (the three 2026 trials behind the moderate class's spread; 2024 MS Stoneville behind C4), then rerun `validate soybean-foliar`.
6. **Redeploy the trial summaries** (`bin/publish-summaries`): the exports changed twice (names, generics and codes on 2026-12-18; OxiDate's spelling on 2026-12-19).
7. **For the trial teams** (`trial-data/questions.md`): Badge 28.8 fl oz/A in 12 trials against the protocol's 1.5 pt (F18); F22 (OK and PA Quilt Xcel without codes, KY's OxiDate 5.0 and spray volume, LA's checks at the generic's codes, IN Vincennes' swapped codes, DE's compiled numbers); F5 (2024–26 identities).
8. **Small, from the fit:** two-pass programs are no better than one R3 spray (different trial sets; they pay nowhere at the defaults); 2023 IN Vincennes' Topsin at 4.5 fl oz/A (the cooperator's application error, DI54) pools into the mix program for want of a label range; soybean label ranges are missing for many kept products. Corn's `report.md` has one stale sentence on the additives until corn's next run. `docs/methods.md`'s header and §6.1 still cite corn `fcdd326` (live: session 21's `0626648`); §6.2's published line is white mold's `10f1dfd`, but its form and REML paragraphs still describe `fd79ded` (proportional scale): bring them up to date.

## 2026-12-19, session 23: soybean foliar decided (D39, Q17 answered), published (`2026-12-19-f4af054`), served by the API and in the web app for the maintainer's review; validated (fails C4 in the low class only); interim default costs from the 2024–25 cost survey

*Done* (branch `session-22-soybean-foliar-2025`, not pushed, not merged; every step committed):
- **D39** (the maintainer): the plan's §3 accepted. Its own crop, `soybean-foliar`, "Soybean: foliar diseases" (white mold relabelled "Soybean: white mold", id `soybean` kept); the main disease's severity in corn's classes; D14's 23 programs, thin under 10 trials; 55 bu/A (up to 100), $12/bu, $10/application; moderate by default; interim survey costs, no averages of other products; OxiDate 2.0 published without a default cost; no disease choice yet. The fit rerun on it: nothing in the model moved. OxiDate 2.0 / 5.0 spelled as the brand in trial-data (DI43), exports regenerated.
- **Cost-survey ingest** (`pipeline/costs.py`): the 2024–25 U.S. cost summary's medians at the trials' rates, checked against the manifest's checksum; a `survey` cost basis in the schema. Soybean foliar: 18 programs priced ($7.20–23.71 a spray), 5 null (Viatude, Badge SC, the chlorothalonil mix, Topsin 4.5 FL, OxiDate 2.0).
- **Published** `2026-12-19-f4af054` (`bayes.py` and `publish.py` learned a crop without a legacy app: `BASES`, `SURVEY_IDS`, `NAMES`). D28's gates pass (R-hat 1.0018, ESS 1919; calibration p 0.72; kink 1.74). At the defaults 0 / 0 / 4 / 16 of 18 priced programs pay by class; at moderate Topguard EQ +$9.13 (chance 0.66), then the generic azoxystrobin + propiconazole, Affiance, Lucento. Most single sprays sit near breakeven, so the interim costs decide most ranks.
- **API:** routes `/v1/roi/soybean-foliar` and `/sweep`, operation ids `roi_soybean_foliar` / `sweep_soybean_foliar`, MCP; `bin/types` run.
- **Web tab** (phase 5), for the maintainer's review: the crop in `catalog.ts`, tabs wrap as pills below md, About page text (model and validation), tips for programs without a default cost.
- **Validation** (phase 2, `validate soybean-foliar --compare-scales`): fails C4 in the low class only (published chance 0.196 against 0.499 implied; −0.12 without 2024 MS Stoneville (DI46), +0.003 without 2023 KY Bowling Green as well); C1–C3, C5 pass. The log ratio stays (proportional −7.0 ± 12.9, ΔAIC +9.1). Analysis 8: the high class covers 0.952 / 0.867, z² 0.74. The moderate class's trial-mean z² 2.41 comes from three 2026 trials (F14: NE Concord, AL Tallassee, OH South Charleston; 1.13 without them). θ by year (`explore/theta_by_year.py`): no 2026 shift.
- **White mold republished** `2026-12-19-10f1dfd` (the maintainer's request): the shared soybean yield and price (`SOYBEAN_INPUTS`: 55 bu/acre up to 100, was 80; $12/bu) and the name "Soybean: white mold". Refitted on the 2026-12-19 export and session 22's rules first: rows (OxiDate's spelling aside), programs, form, every coefficient, θ, field SD, calibration and the posterior identical to `52c76bb`.
- Records: pipeline-log (five entries, 2026-12-19), `docs/methods.md` §6.4 (and the crop in §5.1, §7, §9, §10 and *Approaches tried*), `pipeline/README.md`, the plan's status.

*Start here next session:*
1. **The maintainer's dev-server review of the soybean foliar tab** (`bin/dev`), then the tests tightened. Open from it: the pressure line reads "…main foliar disease, late in the season in an untreated field": drop ", late in the season" from `publish`'s `severity_scale` at the next publish. White mold's file now says "Soybean: white mold" (republished 2026-12-19, below).
2. **Republish when the maintainer's prices arrive:** the supplier's prices replace `costs.py`'s rules for soybean foliar (costs don't enter the fit), and L34's corn and white mold defaults at their next publish (Quilt Xcel's $10.50 is its rate). Record the C4 failure in soybean foliar's parameter-file notes then.
3. **Chase F14 and F8 (DI46) with the trial teams** (the three 2026 trials behind the moderate class's spread; 2024 MS Stoneville behind C4), then rerun `validate soybean-foliar`.
4. **Redeploy the trial summaries** (`bin/publish-summaries`): the exports changed twice (names, generics and codes on 2026-12-18; OxiDate's spelling on 2026-12-19).
5. **Merge this branch into `main` and deploy** (*Next* 3, *Deploy and share* 1).
6. **For the trial teams** (`trial-data/questions.md`): Badge 28.8 fl oz/A in 12 trials against the protocol's 1.5 pt (F18); F22 (OK and PA Quilt Xcel without codes, KY's OxiDate 5.0 and spray volume, LA's checks at the generic's codes, IN Vincennes' swapped codes, DE's compiled numbers); F5 (2024–26 identities).
7. **Small, from the fit:** two-pass programs are no better than one R3 spray (different trial sets; they pay nowhere at the defaults); 2023 IN Vincennes' Topsin at 4.5 fl oz/A (the cooperator's application error, DI54) pools into the mix program for want of a label range; soybean label ranges are missing for many kept products. Corn's `report.md` has one stale sentence on the additives until corn's next run. `docs/methods.md`'s header and §6.1 still cite corn `fcdd326` (live: session 21's `0626648`); §6.2's published line is white mold's `10f1dfd`, but its form and REML paragraphs still describe `fd79ded` (proportional scale): bring them up to date.

## 2026-12-18, session 22 (later): soybean foliar phases 0 and 1 done (the price list, product identities, the first fit, refitted on the maintainer's product answers); D38 (generics by active ingredients, treatment codes decide); analyses 6 and 7; D28 aligned in form selection
*Done* (branch `session-22-soybean-foliar-2025`, not pushed, not merged; every step committed):
- **Product price list** (phase 0 item 4): `docs/plans/9-product-prices.xlsx` (the one to send; `.csv`, `.md`), 35 products over the four crops; no price anywhere for Viatude, the chlorothalonil 720, Badge SC, Zorina, Maxentis. Found: corn's Quilt Xcel default cost is its rate ($10.50; survey median $14.27) and white mold's defaults have rate and quote problems (legacy audit **L34**, to fix at their next publish).
- **Product identities** (trial-data DI43, DI55; D38): Topguard EQ, Echo 720 / Equus 720 SST, Topsin 4.5 FL in fl oz/A (2024–26 inferred, F5); by the 2025 protocol: Badge is Badge SC, OxiDate 2.0 at 128 fl oz/100 gal (no per-acre rate), the generic Quilt 12 fl oz/A. Generics grouped by active ingredients, apart from the brand they copy (`pipeline/fit/products.py`, corn and soybean foliar). A cooperator's treatment code decides a product: same actives → the protocol's product, other actives → a substitution kept, another concentration → its own product, no code → as written. Applied: 2025 NC's Quilt Xcel and 2026 MS's 'Quilt' are the generic; 2025 KY's OxiDate is 5.0; corn 2019–20 ON Chatham-Kent's 'Quilt' is Quilt Xcel (2020 by the protocol's treatment order). The protocol check: `uv run python -m curation.checks.soybean_foliar_protocol` (report `trial-data/docs/soybean-foliar-protocol-check.md`); the practice is in CLAUDE.md and `trial-data/README.md`.
- **Corn's generics** coded as soybean's: five 2025-only programs, none meets D14 yet (they will with 2026); corn's fit unchanged (1,726 rows, 19 programs, same coefficients). Set before the 2026 corn export is opened (D36 uses it).
- **Rules before the fit:** form selection counts realism (1), (2), (5); zero at zero is reported (D28 aligned). `response.Econ.from_defaults` for an unpublished crop. Held-out calibration on the log scale includes the plot noise's Jensen term.
- **Analysis 6** (rule first): the plan's θ-pressure specification is inconclusive (net slopes −0.05, −0.08; detectable 0.23–0.30): θ constant. **Analysis 7** (rule first): the Dirichlet concentration 0.5 stays; side finding: the posterior out-predicts validate's REML fold fits (corn +6.5 ± 2.8).
- **Soybean foliar fit** (`pipeline/fit/soybean_foliar.py`, rules `e97721b`; `pipeline/build/soybean-foliar/report.md`): 892 rows, 23 programs, 97 trials. Log damage form, k = 10, log ratio; intercept 0.0100, disease term 1.19; calibration p 0.72; realism passes. Programs differ only through θ (0.49 Lucento … 0.78 Quadris; the generic 0.61 at R3, 0.72 at R5). Site slope, state, region leave-site-out, irrigation, yield level, inoculation: none adopted. Sensitivity fits move the benefit ≤ 0.4 points. Section 3's choices provisional.

*Start here next session:*
1. **Read section 3 of `docs/plans/8-soybean-foliar-crop.md` with the maintainer** (Q17): crop id, pressure input and classes, defaults (60 bu/A, $12), default class, release order.
2. **Phase 2:** `validate.setup` reads `params/soybean-foliar.json`. Either let `setup` read fit.json for an unpublished crop, or publish a first version (phase 3: register the crop in `bayes.py` (its `_linear_crop` reads legacy costs; a new crop has none: null costs) and `publish.py`). Then leave-one-year-out (C1–C5), the scale challenger (`--compare-scales`), analysis 8 (high-class coverage), θ by year. Check the moderate class's spread (leave-trial-out z² 2.36, 0.78–0.96 elsewhere).
3. **Redeploy the trial summaries** (`bin/publish-summaries`): soybean foliar and corn exports changed today (names, generics, codes).
4. **For the trial teams** (`trial-data/questions.md`): Badge 28.8 fl oz/A in 12 trials against the protocol's 1.5 pt (F18); F22 (OK and PA Quilt Xcel without codes, KY's OxiDate 5.0 and spray volume, LA's checks at the generic's codes, IN Vincennes' swapped codes, DE's compiled numbers); F5 (2024–26 identities).
5. **Small, from the fit:** OxiDate 2.0 (5 trials) can't be priced; two-pass programs are no better than one R3 spray (different trial sets); 2023 IN Vincennes' Topsin at 4.5 fl oz/A (the cooperator's application error, DI54) pools into the mix program for want of a label range; soybean label ranges are missing for many kept products. Corn's `report.md` has one stale sentence on the additives until corn's next run.

*Next.*

1. **Package 6, what is left** (`docs/plans/6-adoption-rules.md`): corn's calibration by region × class (analysis 4's corn part); forward-chaining for corn (analysis 5). Analyses 6 and 7 done (2026-12-18); soybean foliar's leave-site-out region test is in its fit (not adopted); analysis 8 for soybean foliar comes with its validation. Consider validating the posterior per fold (analysis 7's side finding).
2. **Look at corn's foliar timing moderator.** Its pooled term gains +5.1 ± 3.6 leave-trial-out and is material, but it is below the 2.28 SE bar. Report only; no change.
3. **Deploy the calculator** (sessions 19–21 are merged and pushed): it carries corn `0626648` and white mold `52c76bb` (*Deploy and share* 1).
4. **Merge this session's branch** (`session-22-soybean-foliar-2025`) into `main`. The branches `session-19-plan-review`, `session-20-adoption-rules` and `trial-data-zeros-and-scales` are fully merged and can be deleted.
5. **Small, statistical:**
   - The fit reports' legacy-parity tables mix scales: coefficients on the log scale beside the legacy proportional ones (≈ for small benefits). The benefit comparison is converted (e^η − 1, the median).

Carried from session 19 (still open):
- **Outlier lists to the trial teams** (`pipeline/build/<crop>/outliers.md`):
  - corn 2023 DE Sussex plot 302, 2022 IN Tippecanoe 2 plot 403, 2022 KS Shawnee plot 112;
  - alfalfa 2016 Arlington R2-T1-D30-V1;
  - soybean foliar 2025 KY Princeton plot 17108, 2024 NE Harvard plot 310;
  - white mold 2019 IA Kanawha plot 401.

  Consider a df-dependent flag threshold.
- **To watch:** Xyway LFR's at-planting control eroding over 2019–22; soybean foliar's θ shifting by year (F6). Corn's intercept SE is 1.58× too small by CR2 clustered by state, unchanged by a state grouping (D37).
- **Reply to the plan's authors:** `docs/plans/5-statistics-plan-review.md` is the evidence record; with it, the shared-definitions draft.
- **The 2009–16 white mold trials** stay out (D34); revisit with S15.

Deploy and share:
0. **Review the trial summaries book** (the maintainer, next; re-render it first: alfalfa's chapter now has 26 trials and the corrected programs): `bin/publish-summaries --preview` (http://localhost:8788). New since session 16: figures sized for the 700 px column (1400 px images, at most 1.5× as tall as wide), titles and subtitles on each figure, numbered figures; the About page's floating outline. New in session 16: the soybean foliar chapter, the maps, programs by year, within trials, region and irrigation, disease prevented, trial CV.
1. **Deploy.** The live app still serves 2026-12-13's corn parameters; the next deploy carries corn `2026-12-17-0626648` and white mold `2026-12-17-52c76bb` (session 21, log scale; after sessions 19–21's branches are merged), and before it session 12's refit (`2026-12-14-ab96e51`), D30's (`2026-12-14-25c71e7`), session 16's on the corrected trial IDs (`2026-12-15-2c95060`) and the alarm-based idle stop (session 11). Afterwards: the Worker's logs show `container stopping: idle 15 min` and a cold start's `container healthy after … ms`; the iframe embed works on the deployed host. The trial summaries are their own site (D31): first `bin/publish-summaries` (`npx wrangler login` once) to https://trials.cpn-tools.workers.dev, then the calculator's deploy, whose About page links there. The `trial-summaries` branch's rendered-book commits are not to reach `main`: bring its code changes over without them. Rerun `bin/publish-summaries` after every new export, corn efficacy refit or summaries change (`docs/deploy.md`). Optional: the `CLOUDFLARE_API_TOKEN` secret for deploys from GitHub; try `lite` now that `basic`'s cold start is known (`docs/deploy.md`, Cost).
2. **Share the link** with the project lead and a few trial-team members, for Q4–Q8 and the efficacy check.
3. **The maintainer, in the dev server:** the disease select's placement and wording; the ‡ mark; whether the CSV carries the disease name or id; the green tab badge's contrast; the 90rem width; the corn costs tab's height (long Xyway rate lines). Then push `main`.
4. **The About page:** D27, D30 and the validation results are in (session 15, edited by the maintainer); the rest of its wording is part of Q4.

Data and the trial teams:

5. **Send the questions:** F1–F14 to the soybean foliar trial team (F5, F6 and F10, product identity and severity scales, matter most for the fit; F9–F14 are the 2026 sheets'); C28–C30 and C25's update to the corn teams (`trial-data/questions.md`). Still unanswered from before: A8, C26, C27. New for the alfalfa team: A11–A14 (DI49), and what is left of A1–A5 and A7. Also DI47's station names used as the nearest town (AR Kerr, SD Felt Farm, PA Rock Springs, ND Prosper, MI Entrican, WI North and South Waupaca) and 2024 AR Pulaski's town.
   New (2026-12-16): the soybean foliar 2022–25 sheet checked against the cooperators' workbooks (`trial-data` DI54): corrected from them (2023 WI's layout, 2024 MO's brown spot under frogeye, 2022 IL's frogeye ×10, NE's dry-matter yields …), 2022–23 MI Lansing and 2023 ND Oakes back in the export, 2023 MS Stoneville and 2024 LA Winnsboro withheld; F15–F21 for the soybean foliar team (F21: the workbooks still missing, all of 2025 among them). Imported here (soybean foliar only), the trial summaries redeployed.
   New (2026-12-18): the 2025 template (24 of 2025's 30 trials, `trial-data` DI54) checked and collected: yields all as compiled; corrected from it 2025 KY's frogeye (three dated ratings, each the mean of three readings, was one reading), NC Rocky Mount's rows (30 in; its '.' for disease stays 0, DI50), LA's Trivapro timing and dates; 2025 AL Tallassee withheld on its cooperator's note (DI46; export 100 trials). Imported here and ingested; the trial summaries redeployed (2026-12-18). F5, F7, F8, F19–F21 updated.
   New (2026-12-16): the 2009–2016 white mold trials (26, IL, IA, MI, WI; `trial-data` DI53) are curated and exported, with S12–S18 for the white mold teams (S15, how each state rated white mold, matters most). Imported (2026-12-16) so the trial summaries show them; the soybean fit leaves them out (`soybean.FIRST_YEAR` = 2017, its rows otherwise unchanged). *Decided (D34, 2026-12-17):* they stay out of the fit (their slope is half of today's; including them worsens prediction of 2017+); revisit with S15. Corn's and alfalfa's `pipeline/data` are a product list behind the exports, nothing else.
   **Programs as components in the trial summaries** (`docs/plans/4-program-components.md`): the thin programs in a collapsed table, and a model of the benefit on FRAC groups, timings and methods (`pipeline/summaries/components.py`). Done (D33, `docs/methods.md` §11): all four crops in the book. The book's table of contents now lists the h3 sections and marks the one being read in CPN green.
6. **Check the efficacy numbers against the CPN corn fungicide efficacy table** (the Corn Disease Working Group) before anyone quotes them.

Models:

7. **Q17, soybean foliar diseases:** decide how the crop appears and its pressure input, then a fit. *Asked for in the app (2026-12-18): the plan is `docs/plans/8-soybean-foliar-crop.md` (phases 0–6 in the mold of corn foliar; nine choices for the maintainer, with recommendations).* *Phases 0 and 1 done (2026-12-18): the fit, refitted on the maintainer's product answers (D38); section 3's choices still provisional.* `pipeline.ingest` has its `Crop` and severity rule (session 16, for the trial summaries' new chapter; the exploratory script uses them). Revisit soybean's site slope with it (its CR2 leaned as corn's did; with 25 white mold trials a site slope is likely unidentified, `profiles.md`).
8. **Crop price defaults from USDA (Q11):** the maintainer's three decisions, then about 1.5 days of work (`docs/plans/1-commodity-prices.md`).
9. **Default costs (L34):** with the prices from the list, set corn's and white mold's defaults at their next publish (Quilt Xcel's $10.50 is its rate).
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

## 2026-12-18, session 22: the 2025 soybean foliar template curated (trial-data DI54); 2025 AL Tallassee withheld; the plan for soybean foliar as a crop in the app (first part)
*Done* (branch `session-22-soybean-foliar-2025`, not pushed, not merged):
- **A new soybean foliar share** (`tmp/soy-foliar-20261218`, 32 files) checked file by file against what we hold. Only the 2025 template is new: collected as `trial-data/data/soybean-foliar/raw/2025_uniform-trials_state-sheets.xlsx` (24 of 2025's 30 trials). The rest are copies or re-saves of collected files, and two slide decks (`trial-data/docs/data-inventory.md`).
- **Checked against the pipeline input:** every yield as compiled. Corrected from it (`soybean_foliar_corrections.py`, trial-data DI54):
  - 2025 KY Princeton and Bowling Green: frogeye was one reading of three at the last rating; now three dated ratings, each the mean of its readings, with incidence (the adapter's new `SUPPLEMENTS`);
  - 2025 NC Rocky Mount: rows 30 in, not 36 (F20). Its '.' for disease is read as nothing found (DI50; the maintainer, after first blanking it);
  - 2025 LA Winnsboro: Trivapro at R5, not R3; planted 2025-03-26, harvested 2025-07-29.

  Phyto ratings, MS's canopy position and the cooperators' notes are in Source extras and trial notes.
- **2025 AL Tallassee withheld** from the export (`export.WITHHELD_TRIALS`; DI46): its cooperator reports unexplained low checks, plots lost to the irrigation wheel, taproot decline and southern blight. The export has 100 trials.
- The adapter writes only the trial IDs it's given (`soybean_foliar_uft [--force] [TRIAL_ID ...]`). Tests for the new rules.
- Imported, ingested, and the trial summaries redeployed.
- **The plan for soybean foliar in the app:** `docs/plans/8-soybean-foliar-crop.md`. Phases 0–6 in the mold of corn foliar (data readiness, fit module, validation, Bayesian publish, API, web, then a disease choice later). Section 3 has nine choices for the maintainer, with recommendations. Phase 0 now starts with **a comprehensive list of the products we need updated prices for**, which the maintainer will take to the right person.

*Start here next session:* the soybean foliar plan, phase 0. First the price list (plan, phase 0 item 4), then the product names (items 1–3). Read the plan's section 3 with the maintainer before phase 1.

## 2026-12-17, session 21: D37 carried into the published files. Corn and white mold are republished on the log scale, and corn's inoculation adjustment is in
*Done* (branch `session-20-adoption-rules`, not pushed, not merged):
- **The pipeline's scale flag.** `prepare.on_scale` and each crop's `SCALE` (corn and soybean `log`): the fit rows' `yield_benefit` is ln(T/C) after the negative-control screen, with `benefit_proportion` beside it. `model.form.scale` is in fit.json; `publish` writes `form.scale`, a scale note and corn's inoculation note (`publish.fit_notes`).
- **The reports price as the API does.** `yield_model.priced` goes through `cpn_roi.roi.economics` and is used by `published.class_economics`, `response.class_economics`, `yield_model.economics`, `corn.economics`, plausibility, materiality (`Econ.scale`), `breakeven_calibration` and `bayes.compare`. In-sample calibration stays on the model's scale (`response.CALIBRATION_SCALE`).
- **Validation reads the published scale.** `validate.setup` takes `form.scale`, and `--compare-scales` runs the other scale as the challenger (`validation_compare_<scale>.md`).
- **The API.** `response_scale` is in the crop spec and every ROI response, and the `field_sd` descriptions say which scale they are on. `bin/types` has been run.
- **White mold republished** (`2026-12-17-52c76bb`). Leave-one-year-out passes. Expected nets at the default class rose by $2–9; the same 6 of 8 programs pay.
- **Corn republished** (`2026-12-17-0626648`), on the log scale with the inoculation intercept served at natural infection:
  - leave-one-year-out fails C4 alone (low class, 0.33 against 0.13); the proportional challenger adds C1;
  - expected nets at the moderate class fell by about $4; 10 of 19 programs pay, against 13;
  - the moderator table's first run under the tiered rule adopts nothing (foliar timing +5.1 ± 3.6, material).
- **Analysis 8, white mold:** the high class's 95% coverage is 0.93 ± 0.06 and z² 0.91 ± 0.33, so the spread is not understated (weak: 9 environments).
- **Fixes found on the way:**
  - corn's report expected region as a fixed South × slope term (the cause of session 20's crash);
  - a variable shadowed the losses table;
  - the calibration table gained a NaN in the held-out case.
- **The About page** says corn and soybean are modelled on the log yield ratio, with the mean shown, not the median. The trial summaries' inoculation sentence reads the fit's scale.
- Records: `docs/history/pipeline-log.md` (*D37 carried into the published files*), D37 in `docs/decisions.md`, `docs/methods.md` §3, §8 item 10 and §9.1.

*Next.*

1. **Package 6, analyses 4–7** (`docs/plans/6-adoption-rules.md`):
   - region: soybean foliar leave-site-out; corn's calibration by region × class. Region as a pooled moderator is now in corn's report: not adopted;
   - forward-chaining for corn;
   - the plan's exact θ-pressure specification;
   - the prior's Dirichlet concentration.

   Analysis 8 for soybean foliar waits on Q17's fit.
2. **Look at corn's foliar timing moderator.** Its pooled term gains +5.1 ± 3.6 leave-trial-out and is material, but it is below the 2.28 SE bar. Report only; no change.
3. **Merge `session-19-plan-review` and this branch into `main`** (the maintainer's call), then deploy. The deploy carries corn `0626648` and white mold `52c76bb`.
4. **Redeploy the trial summaries** (`bin/publish-summaries`): the corn chapter now quotes the inoculation adjustment from the refit.
5. **Small, statistical:**
   - `validate.heldout_calibration` on the log scale compares the observed proportional mean with e^{η + τ²/2} − 1 without the plot noise's own Jensen term (about +0.1 point for corn). Report-only, but worth one line in §6b or a fix.
   - The fit reports' legacy-parity tables mix scales: coefficients on the log scale beside the legacy proportional ones (≈ for small benefits). The benefit comparison is converted (e^η − 1, the median).

Carried from session 19 (still open):
- **Outlier lists to the trial teams** (`pipeline/build/<crop>/outliers.md`):
  - corn 2023 DE Sussex plot 302, 2022 IN Tippecanoe 2 plot 403, 2022 KS Shawnee plot 112;
  - alfalfa 2016 Arlington R2-T1-D30-V1;
  - soybean foliar 2025 KY Princeton plot 17108, 2024 NE Harvard plot 310;
  - white mold 2019 IA Kanawha plot 401.

  Consider a df-dependent flag threshold.
- **To watch:** Xyway LFR's at-planting control eroding over 2019–22; soybean foliar's θ shifting by year (F6). Corn's intercept SE is 1.58× too small by CR2 clustered by state, unchanged by a state grouping (D37).
- **Reply to the plan's authors:** `docs/plans/5-statistics-plan-review.md` is the evidence record; with it, the shared-definitions draft.
- **The 2009–16 white mold trials** stay out (D34); revisit with S15.

Deploy and share:
0. **Review the trial summaries book** (the maintainer, next; re-render it first: alfalfa's chapter now has 26 trials and the corrected programs): `bin/publish-summaries --preview` (http://localhost:8788). New since session 16: figures sized for the 700 px column (1400 px images, at most 1.5× as tall as wide), titles and subtitles on each figure, numbered figures; the About page's floating outline. New in session 16: the soybean foliar chapter, the maps, programs by year, within trials, region and irrigation, disease prevented, trial CV.
1. **Deploy.** The live app still serves 2026-12-13's corn parameters; the next deploy carries corn `2026-12-17-0626648` and white mold `2026-12-17-52c76bb` (session 21, log scale; after sessions 19–21's branches are merged), and before it session 12's refit (`2026-12-14-ab96e51`), D30's (`2026-12-14-25c71e7`), session 16's on the corrected trial IDs (`2026-12-15-2c95060`) and the alarm-based idle stop (session 11). Afterwards: the Worker's logs show `container stopping: idle 15 min` and a cold start's `container healthy after … ms`; the iframe embed works on the deployed host. The trial summaries are their own site (D31): first `bin/publish-summaries` (`npx wrangler login` once) to https://trials.cpn-tools.workers.dev, then the calculator's deploy, whose About page links there. The `trial-summaries` branch's rendered-book commits are not to reach `main`: bring its code changes over without them. Rerun `bin/publish-summaries` after every new export, corn efficacy refit or summaries change (`docs/deploy.md`). Optional: the `CLOUDFLARE_API_TOKEN` secret for deploys from GitHub; try `lite` now that `basic`'s cold start is known (`docs/deploy.md`, Cost).
2. **Share the link** with the project lead and a few trial-team members, for Q4–Q8 and the efficacy check.
3. **The maintainer, in the dev server:** the disease select's placement and wording; the ‡ mark; whether the CSV carries the disease name or id; the green tab badge's contrast; the 90rem width; the corn costs tab's height (long Xyway rate lines). Then push `main`.
4. **The About page:** D27, D30 and the validation results are in (session 15, edited by the maintainer); the rest of its wording is part of Q4.

Data and the trial teams:

5. **Send the questions:** F1–F14 to the soybean foliar trial team (F5, F6 and F10, product identity and severity scales, matter most for the fit; F9–F14 are the 2026 sheets'); C28–C30 and C25's update to the corn teams (`trial-data/questions.md`). Still unanswered from before: A8, C26, C27. New for the alfalfa team: A11–A14 (DI49), and what is left of A1–A5 and A7. Also DI47's station names used as the nearest town (AR Kerr, SD Felt Farm, PA Rock Springs, ND Prosper, MI Entrican, WI North and South Waupaca) and 2024 AR Pulaski's town.
   New (2026-12-16): the soybean foliar 2022–25 sheet checked against the cooperators' workbooks (`trial-data` DI54): corrected from them (2023 WI's layout, 2024 MO's brown spot under frogeye, 2022 IL's frogeye ×10, NE's dry-matter yields …), 2022–23 MI Lansing and 2023 ND Oakes back in the export, 2023 MS Stoneville and 2024 LA Winnsboro withheld; F15–F21 for the soybean foliar team (F21: the workbooks still missing, all of 2025 among them). Imported here (soybean foliar only), the trial summaries redeployed.
   New (2026-12-16): the 2009–2016 white mold trials (26, IL, IA, MI, WI; `trial-data` DI53) are curated and exported, with S12–S18 for the white mold teams (S15, how each state rated white mold, matters most). Imported (2026-12-16) so the trial summaries show them; the soybean fit leaves them out (`soybean.FIRST_YEAR` = 2017, its rows otherwise unchanged). *Decided (D34, 2026-12-17):* they stay out of the fit (their slope is half of today's; including them worsens prediction of 2017+); revisit with S15. Corn's and alfalfa's `pipeline/data` are a product list behind the exports, nothing else.
   **Programs as components in the trial summaries** (`docs/plans/4-program-components.md`): the thin programs in a collapsed table, and a model of the benefit on FRAC groups, timings and methods (`pipeline/summaries/components.py`). Done (D33, `docs/methods.md` §11): all four crops in the book. The book's table of contents now lists the h3 sections and marks the one being read in CPN green.
6. **Check the efficacy numbers against the CPN corn fungicide efficacy table** (the Corn Disease Working Group) before anyone quotes them.

Models:

7. **Q17, soybean foliar diseases:** decide how the crop appears and its pressure input, then a fit. `pipeline.ingest` has its `Crop` and severity rule (session 16, for the trial summaries' new chapter; the exploratory script uses them). Revisit soybean's site slope with it (its CR2 leaned as corn's did; with 25 white mold trials a site slope is likely unidentified, `profiles.md`).
8. **Crop price defaults from USDA (Q11):** the maintainer's three decisions, then about 1.5 days of work (`docs/plans/1-commodity-prices.md`).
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

## 2026-12-17, session 20: D35's adoption rules implemented; the 2026 corn tests registered (D36); first analyses under the rules (D37)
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
  - the per-crop calibration floor: Q20, answered (the materiality threshold over the default revenue; `response.calibration_floor`).
- **Package 5:** the shared-definitions agreement for the plan's authors, `docs/plans/7-shared-definitions.md`. The maintainer sends it.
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
3. Q19 and Q20 are answered and implemented: corn's refit carries the inoculation intercept at natural infection (`corn.INOCULATION_RULE`, the amended `TIERED_RULE`), and every crop's calibration floor is its materiality threshold.
4. **Package 6, analyses 4–8:**
   - region: soybean foliar leave-site-out; corn's calibration by region × class; region as a pooled moderator;
   - forward-chaining for corn;
   - the plan's exact θ-pressure specification;
   - the prior's Dirichlet concentration;
   - high-class coverage and z² for white mold and soybean foliar.
5. Merge `session-19-plan-review` and this branch into `main` (the maintainer's call).
6. **Redeploy the trial summaries** (`bin/publish-summaries`): they now have an *Inoculated and naturally infected trials* section (corn, soybean foliar, white mold). Once corn is refitted, the corn chapter's text quotes the adjustment from its fit.json.

Carried from session 19 (still open):
- **Outlier lists to the trial teams** (`pipeline/build/<crop>/outliers.md`):
  - corn 2023 DE Sussex plot 302, 2022 IN Tippecanoe 2 plot 403, 2022 KS Shawnee plot 112;
  - alfalfa 2016 Arlington R2-T1-D30-V1;
  - soybean foliar 2025 KY Princeton plot 17108, 2024 NE Harvard plot 310;
  - white mold 2019 IA Kanawha plot 401.

  Consider a df-dependent flag threshold.
- **To watch:** Xyway LFR's at-planting control eroding over 2019–22; soybean foliar's θ shifting by year (F6). Corn's intercept SE is 1.58× too small by CR2 clustered by state, unchanged by a state grouping (D37).
- **Reply to the plan's authors:** `docs/plans/5-statistics-plan-review.md` is the evidence record; with it, the shared-definitions draft.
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
   **Programs as components in the trial summaries** (`docs/plans/4-program-components.md`): the thin programs in a collapsed table, and a model of the benefit on FRAC groups, timings and methods (`pipeline/summaries/components.py`). Done (D33, `docs/methods.md` §11): all four crops in the book. The book's table of contents now lists the h3 sections and marks the one being read in CPN green.
6. **Check the efficacy numbers against the CPN corn fungicide efficacy table** (the Corn Disease Working Group) before anyone quotes them.

Models:

7. **Q17, soybean foliar diseases:** decide how the crop appears and its pressure input, then a fit. `pipeline.ingest` has its `Crop` and severity rule (session 16, for the trial summaries' new chapter; the exploratory script uses them). Revisit soybean's site slope with it (its CR2 leaned as corn's did; with 25 white mold trials a site slope is likely unidentified, `profiles.md`).
8. **Crop price defaults from USDA (Q11):** the maintainer's three decisions, then about 1.5 days of work (`docs/plans/1-commodity-prices.md`).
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

## 2026-12-17, session 19: the soybean foliar statistics plan's ideas tested in every crop (D34); plot outlier flags; the framework's papers cited

*Done.*
- **The plan reviewed.** A trial coordinator and a graduate student wrote a statistics plan for soybean foliar diseases, with two papers (Willbur et al. 2019, Wise et al. 2019), in `tmp/~reference/statistical-methods/`. Most of it is our method. Its differences were tested on every crop where they apply, by six exploratory scripts in `pipeline/fit/explore/`: `theta_pressure.py`, `state_region.py`, `simex.py`, `log_ratio.py`, `soybean_older.py` and `time_drift.py`. Their reports are in `pipeline/build/<crop>/`; the results are in `docs/history/pipeline-log.md` (2026-12-17) and `docs/methods.md` *Approaches tried*.
- **Nothing passes D17, D19 and D20,** so no model or parameter file changed:
  - θ that changes with pressure;
  - a state grouping;
  - a region moderator, so no region input;
  - SIMEX;
  - a linear year trend.
- **Still open:** the log response ratio (white mold +2.2 SE, on one site; the leading candidate for soybean foliar), and the 2009–16 white mold trials (kept out: the maintainer, 2026-12-17).
- **Plot outlier flags** (`pipeline/outliers.py`, new step, flags only; `pipeline/README.md`; `ingest.py` refactored without changing its output: byte-identical files).
- **References:** the two papers on the About page (*What is the economic model based on?*, *References*) and in `provenance.references` (`params.py`, `publish.py`), which reaches the parameter files at the next publish. Tests for the new scripts (`tests/test_outliers.py`, `test_explore_simex.py`, `test_state_region.py`, `test_theta_pressure.py`).
- Committed on the branch `session-19-plan-review` (not pushed, not merged).

*Next.*

**Session 20: implement D35, the adoption rules** (the maintainer adopted the review's proposals). The work plan, in order, is `docs/plans/6-adoption-rules.md`:
0. Pre-register the 2026 corn tests (D36), **before** the 2026 corn export is opened.
1. The tiered rule, with AICc and materiality.
2. The arbiter by level (`response.loto` with site or year labels).
3. The symmetric challenger-against-incumbent comparison.
4. Power statements, and calibration on leave-one-year-out predictions.
5. The shared-definitions agreement for the plan's authors.
6. The analyses under the new rules, in order: the log scale for corn and white mold (`validate.py` needs a scale option), state against C4 (R10), inoculation as an adjustment term, region (leave-site-out; corn by region × class), forward-chaining for corn, the plan's exact θ-pressure specification, the prior's Dirichlet sensitivity.

First merge `session-19-plan-review` into `main` (the maintainer's call). Its commits are the review, D34, the outlier flags, the references, corn `2026-12-17-fcdd326`, and D35.

New from session 19:
- **The 2009–16 white mold trials stay out** of the fit (the maintainer, 2026-12-17; `soybean.FIRST_YEAR` = 2017; D34). Revisit if S15 shows the rating differs by state or era.
- **Corn refitted and republished** (done, 2026-12-17): efficacy `2026-12-17-2874b78`, corn `2026-12-17-fcdd326` on 221 trials and 1726 rows. Every gate passes; at moderate pressure Quadris +$10.65, chance 0.63 (before +$10.76, 0.63). The validation fails C3 (chances of 0.7–0.8 paid 0.55) and C4 (low class 0.32 against 0.16): D25's skew, frozen for the 2026 test. The About page's wording is updated. The Bayesian comparison was rerun: the closed form is within 0.021 of the posterior predictive. Left: deploy.
- **The log response ratio:** a leave-one-year-out comparison for white mold and corn before deciding; build soybean foliar (Q17) on both scales. If adopted, for every crop: a scale flag in the parameter file, the lognormal mean e^{η + (xᵀCx + F²)/2} − 1 in `roi.py`, and the threshold ln(1 + c) for the chance.
- **The outlier lists to the trial teams:** corn 2023 DE Sussex plot 302 (19.9 bu/A), 2022 IN Tippecanoe 2 plot 403 (422.9 bu/A), 2022 KS Shawnee plot 112; alfalfa 2016 Arlington R2-T1-D30-V1 (4.50 T/A); soybean foliar 2025 KY Princeton plot 17108, 2024 NE Harvard plot 310; white mold 2019 IA Kanawha plot 401 (`pipeline/build/<crop>/outliers.md`). Consider a flag threshold that depends on the unit's df: alfalfa's 2-df units flag by chance.
- **To watch:** Xyway LFR's at-planting control eroding over 2019–22; soybean foliar's θ shifting by year (likely scales, F6); corn's intercept SE 1.6× too small by CR2 clustered by state.
- **The review stress-tested (2026-12-17):** two independent reviews (one arguing the plan's side, one neutral on the rules) found errors and overclaims, now corrected in the review. The concave soybean foliar form wins by the form rule, not "short of D17". The prior shares variance, it doesn't add none. θ(S) is now judged under the form rule, with a power statement. The log scale wins 62% of corn's trials. Their objections and our answers: §11. The proposed rule changes: §12, adopted as D35.
- **Reply to the plan's authors:** `docs/plans/5-statistics-plan-review.md` is the evidence record (the maintainer asked for it). Section 5 answers their replies (on the intercept and on year they are right for soybean foliar); §11 anticipates their objections; D35 adopts the rule changes. Two points change their numbers. Year belongs in their model: their α by year runs 0.7–6.0%. And their τ term double-counts with the predicted covariate.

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
   **Programs as components in the trial summaries** (`docs/plans/4-program-components.md`): the thin programs in a collapsed table, and a model of the benefit on FRAC groups, timings and methods (`pipeline/summaries/components.py`). Done (D33, `docs/methods.md` §11): all four crops in the book. The book's table of contents now lists the h3 sections and marks the one being read in CPN green.
6. **Check the efficacy numbers against the CPN corn fungicide efficacy table** (the Corn Disease Working Group) before anyone quotes them.

Models:

7. **Q17, soybean foliar diseases:** decide how the crop appears and its pressure input, then a fit. `pipeline.ingest` has its `Crop` and severity rule (session 16, for the trial summaries' new chapter; the exploratory script uses them). Revisit soybean's site slope with it (its CR2 leaned as corn's did; with 25 white mold trials a site slope is likely unidentified, `profiles.md`).
8. **Crop price defaults from USDA (Q11):** the maintainer's three decisions, then about 1.5 days of work (`docs/plans/1-commodity-prices.md`).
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

## 2026-12-16, session 18: alfalfa's random structure and form settled (D32, Q9) and alfalfa republished; deployed

*Done.*
- **Forms × structures on the new data** (`explore/alfalfa_structure.py` extended: the form as a second dimension by patching `alfalfa.spec`, the harvest-event grouping, the strip studies left out, the Bayesian check on two alternatives; `pipeline/build/alfalfa/structure.md`). Write-up and the candidates: `docs/plans/3-alfalfa-refit.md`. Found on the way: under pandas 3, `NaN.astype(str)` is missing, so the first run's harvest-event labels were missing for the 107 rows without a labelled interval (each its own level); corrected, and the plan's tables are the corrected run.
- **The maintainer chose C (D32):** the linear form (Q9 answered: the curve is not admissible under D22's structure and no better where it is) and a harvest-event grouping, trial × cut × cutting interval (`prepare.RANDOM_GROUPS`'s `harvest`; it drops out for corn and soybean, one harvest per trial). Against D22's structure: REML 8.5 better, leave-trial-out +3.7 ± 1.8, calibration p 0.006 → 0.022 (still failing, by override). Trial × cut was rejected: it merges a trial's 30- and 40-day cuttings with one cut number and moved the 40-day effect into the slope. Recorded as chosen after seeing results.
- **`alfalfa.py`:** sensitivity fits with trial × cut in place of the harvest event and without the strip studies (`STRIP_STUDIES`). **`MetaFit.field_sd_x`** returned a scalar without random slopes (a D30 latent bug; alfalfa's Bayesian comparison failed on it): fixed, with a test.
- **Published** `params/alfalfa.json` `2026-12-16-52195fb` (`--allow-miscalibration`), `bin/types`; the About page's test updated (13 of 15 trials at Arlington). What a grower sees (`docs/history/pipeline-log.md`): no program pays in any class; the default class moves by under $0.25/acre, the thin high class up about $1.8. The closed-form field variance is now within 0.8% of the posterior (loose end closed). Validation fails C3 and C5, as before.
- **Docs:** D32, Q9 moved to the answered questions, `docs/methods.md` (§5.1, §6.3, §9.3, *Approaches tried*), the pipeline log. Session 17's curation committed on its own.
- **Deployed (2026-12-16):** the trial summaries (`bin/publish-summaries`, built from 12e353c, alfalfa's chapter on the 26-trial export) and the calculator (`worker`: `pnpm run deploy`). The live API served the old alfalfa file until the running container stopped idle (about 15 minutes): a deploy that changes only the API image, not the Worker's code, didn't trigger the restart-on-new-image check (`docs/deploy.md`). Fixed in `worker/` since (per-request image check, `DEPLOY_ID` stamped by `pnpm run deploy`), not yet deployed: check the logs and `parameters_version` on the next image-changing deploy. It serves `2026-12-16-52195fb` now.

*Next.*

Deploy and share:
0. **Review the trial summaries book** (the maintainer, next; re-render it first: alfalfa's chapter now has 26 trials and the corrected programs): `bin/publish-summaries --preview` (http://localhost:8788). New since session 16: figures sized for the 700 px column (1400 px images, at most 1.5× as tall as wide), titles and subtitles on each figure, numbered figures; the About page's floating outline. New in session 16: the soybean foliar chapter, the maps, programs by year, within trials, region and irrigation, disease prevented, trial CV.
1. **Deploy.** The live app still serves 2026-12-13's corn parameters; the next deploy carries session 12's refit (`2026-12-14-ab96e51`), D30's (`2026-12-14-25c71e7`), session 16's on the corrected trial IDs (`2026-12-15-2c95060`) and the alarm-based idle stop (session 11). Afterwards: the Worker's logs show `container stopping: idle 15 min` and a cold start's `container healthy after … ms`; the iframe embed works on the deployed host. The trial summaries are their own site (D31): first `bin/publish-summaries` (`npx wrangler login` once) to https://trials.cpn-tools.workers.dev, then the calculator's deploy, whose About page links there. The `trial-summaries` branch's rendered-book commits are not to reach `main`: bring its code changes over without them. Rerun `bin/publish-summaries` after every new export, corn efficacy refit or summaries change (`docs/deploy.md`). Optional: the `CLOUDFLARE_API_TOKEN` secret for deploys from GitHub; try `lite` now that `basic`'s cold start is known (`docs/deploy.md`, Cost).
2. **Share the link** with the project lead and a few trial-team members, for Q4–Q8 and the efficacy check.
3. **The maintainer, in the dev server:** the disease select's placement and wording; the ‡ mark; whether the CSV carries the disease name or id; the green tab badge's contrast; the 90rem width; the corn costs tab's height (long Xyway rate lines). Then push `main`.
4. **The About page:** D27, D30 and the validation results are in (session 15, edited by the maintainer); the rest of its wording is part of Q4.

Data and the trial teams:

5. **Send the questions:** F1–F14 to the soybean foliar trial team (F5, F6 and F10, product identity and severity scales, matter most for the fit; F9–F14 are the 2026 sheets'); C28–C30 and C25's update to the corn teams (`trial-data/questions.md`). Still unanswered from before: A8, C26, C27. New for the alfalfa team: A11–A14 (DI49), and what is left of A1–A5 and A7. Also DI47's station names used as the nearest town (AR Kerr, SD Felt Farm, PA Rock Springs, ND Prosper, MI Entrican, WI North and South Waupaca) and 2024 AR Pulaski's town.
   New (2026-12-16): the soybean foliar 2022–25 sheet checked against the cooperators' workbooks (`trial-data` DI54): corrected from them (2023 WI's layout, 2024 MO's brown spot under frogeye, 2022 IL's frogeye ×10, NE's dry-matter yields …), 2022–23 MI Lansing and 2023 ND Oakes back in the export, 2023 MS Stoneville and 2024 LA Winnsboro withheld; F15–F21 for the soybean foliar team (F21: the workbooks still missing, all of 2025 among them). Imported here (soybean foliar only), the trial summaries redeployed.
   New (2026-12-16): the 2009–2016 white mold trials (26, IL, IA, MI, WI; `trial-data` DI53) are curated and exported, with S12–S18 for the white mold teams (S15, how each state rated white mold, matters most). Imported (2026-12-16) so the trial summaries show them; the soybean fit leaves them out (`soybean.FIRST_YEAR` = 2017, its rows otherwise unchanged). **Decide** whether they enter it (older products, several industry screens, four trials without an index): then drop `FIRST_YEAR`, refit and publish. Corn's and alfalfa's `pipeline/data` are a product list behind the exports, nothing else.
   **Programs as components in the trial summaries** (`docs/plans/4-program-components.md`): the thin programs in a collapsed table, and a model of the benefit on FRAC groups, timings and methods (`pipeline/summaries/components.py`). Done (D33, `docs/methods.md` §11): all four crops in the book. The book's table of contents now lists the h3 sections and marks the one being read in CPN green.
6. **Check the efficacy numbers against the CPN corn fungicide efficacy table** (the Corn Disease Working Group) before anyone quotes them.

Models:

7. **Q17, soybean foliar diseases:** decide how the crop appears and its pressure input, then a fit. `pipeline.ingest` has its `Crop` and severity rule (session 16, for the trial summaries' new chapter; the exploratory script uses them). Revisit soybean's site slope with it (its CR2 leaned as corn's did; with 25 white mold trials a site slope is likely unidentified, `profiles.md`).
8. **Crop price defaults from USDA (Q11):** the maintainer's three decisions, then about 1.5 days of work (`docs/plans/1-commodity-prices.md`).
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

## 2026-12-16, session 17: the alfalfa share curated (trial-data DI49); alfalfa refitted, not published

*Done.*
- **The alfalfa team's share** (`tmp/alfalfa-data-20261215/`, 238 files): three layers of the same trials, collected into `trial-data/data/alfalfa-foliar/raw/` (226 files: `upload-tool-2024-11/` 135, `upload-tool-2024-10/` 79, `originals/` 12; the per-year stacks and two blank templates not collected). Our 105 upload sheets turned out to be copies rounded to 1–2 decimals (1 decimal in 2018–20); the adapter now reads the full-precision ones.
- **New trials** (DI36 resolved): 2017 Arlington MBI106-12 (an experimental product), the 2017 and 2018 Arlington Priaxor strip studies, 2019 Arlington's cut 2. Alfalfa has 26 clean trials (24 before).
- **What the station's own workbooks fixed** (`alfalfa_upload.PROGRAMS`, `RENAMES`, `UNITS`, `APPLIED_CUTS`, `DUPLICATES`): rows matched to the originals' plots by cut, rep and yield for 16213, 17218, 17219 and 19208, with the protocol's treatments (the sheets listed products in cuts they were not sprayed before, or 'None' read as extra checks); 2019's cut 2 and 2018 Priaxor's cut 1 were not sprayed; "2014 Arlington 2" is a copy of three of 2014 Arlington's treatments, no longer curated (Q16's shared checks); names and units from the protocols. Questions A1, A2, A3, A5 and A7 partly settled, A6, A9 and A10 settled; new A11–A14 (`trial-data/questions.md`). L29 confirmed (a tank mix).
- **Checks:** `checks/alfalfa_originals_parity.py` (new): every yield of the 21 trials with an original is in it (1651 of 1651). `alfalfa_upload_parity.py`: 295 of 312 legacy rows within the rounded copies' rounding; the rest explained (DI18, DI49). Tests for the plot matching.
- **Alfalfa refitted** on the new export with the current model (`docs/history/pipeline-log.md`, 2026-12-16): fit rows 255 → 273, trials 13 → 15 (Priaxor 7 → 9 trials); expected net benefits move by at most $0.53/acre, no program pays at the defaults either way; calibration fails more clearly (p 0.020 → 0.006); validation fails C3 and C5, as before. The IVW sensitivity fit gives rows without an MSE (the strip studies) the pooled CV, as V₀ does. **Not published:** `params/alfalfa.json` is unchanged.

## 2026-12-14/15, session 16: trial summaries brought up to date, soybean foliar chapter and new charts; place names checked; corn refitted on corrected trial IDs

*Done.*
- **2026 soybean foliar uniform trials** (2026-12-15, after the session's other work): the cooperators' workbook (`tmp/soybean-uft-2026/`, 19 trial sheets, 908 plots) collected and curated (`trial-data/curation/adapters/soybean_foliar_uft_2026.py`, DI48, questions F9–F14), exported, imported and ingested: `soybean-foliar` now 110 trials, 109 with a check. Schema: growth stage R6.5, rate unit fl oz/100 gal, Incidence (%) on soybean foliar's Foliar disease sheet, a White mold sheet for the system (2026 NY Geneva rated white mold; not in the ROI soybean white mold crop); draft products Badge SC, Zorina, Maxentis. The book's soybean foliar intro covers 2026.
- **Trial summaries: warnings for trials left out** (2026-12-15): every figure or table that leaves trials out names them in a warning callout, with the reason by the crop's own pressure rule (`summaries.data.severity_gaps`, `absent_reasons`). Found: 2022–25 WI Arlington soybean foliar have no ratings in the analyst's sheet ('NA', DI44, F6; the maintainer will look for the original files); corn 2022 IA Hancock and O'Brien rated only their checks, and the ingest gives a comparison an untreated severity only where its treated plots were rated (left as is: changing it moves the corn fit's data). Published with the 2026 data to the trial summaries site.
- **`trial-summaries` branch** rebased onto `main` (three times this session); it now carries only the About-page link and the rendered book in `web/public/trial-summaries/` (`bin/summaries-to-web`). The book had been rendered before corn's 2026-12-14 export and the efficacy refit: re-rendered.
- **Trial summaries** (`pipeline/summaries/`, on `main`): a soybean foliar chapter (`pipeline.ingest` has the `soybean-foliar` Crop and severity rule, Q17's first step; the exploratory script uses them); new charts in every chapter: a site map (`geo.py`; Natural Earth outlines and Census gazetteers committed in `pipeline/summaries/geo/`, as the exports have no coordinates), within-trial program differences, programs by year, by year, by region and irrigation, by main disease (corn, soybean foliar), per-check benefit against pressure and against untreated yield, against the disease prevented, and the trials' CV in data quality.
- **Place check in the trial-data validator** (`trial-data/curation/places.py`, warnings): county and nearest town against the Census gazetteers. Its findings and a look for trial IDs spelling one site two ways are DI47: counties, towns and trial IDs fixed in the workbooks (Provenance rows) and the adapters; the station names used as the town are still open.
- **Corn refitted and republished** because those IDs had split three of the fit's sites (53 → 50): corn `2026-12-15-2c95060` and corn efficacy `2026-12-15-ce9e62e` (estimates unchanged), `bin/types`; validation fails C4 only, as before. Expected net benefits moved by at most $3.79/acre (high class), chances by at most 0.022 (`docs/history/pipeline-log.md`, 2026-12-15; `docs/methods.md` 6.1).

## 2026-12-14, session 15: the project docs reorganised

*Done.*
- **Docs split:** decisions to `docs/decisions.md` (an index with each decision's later changes; the answered questions Q10, Q12–Q15); one methods document, `docs/methods.md` (what is adopted, per step and crop, in full; about 75 approaches tried, in brief, with why we moved on); `pipeline/README.md` is the operational guide, its dated sections moved verbatim to `docs/history/pipeline-log.md`; sessions 11–14's handoffs to `docs/history/handoffs.md`, their open items gathered below; the commodity-price research is a plan (`docs/plans/1-commodity-prices.md`, item 8 below).
- **New and refreshed:** a root `README.md`; a status index of the L# findings in `docs/legacy-audit.md` (7 findings got a dated status line); a status header on reviews A, B and the validation report; `docs/source-data.md`'s gaps table says where each step now stands; CLAUDE.md's documentation list and a shorter *Layout* (the detail is in `pipeline/README.md`); the loose ends below as a checklist; stale Phase checkboxes.
- **The About page:** the corn bullet explains the disease choice (D27) and the site slope (D30); a new *How well does it predict?* section; edited by the maintainer.
- **Code text only:** out-of-date docstrings across `pipeline/` and `src/cpn_roi/`, `checks.REALISM_RULE` (3.01; the gates per D28), and the parameter files' notes at their source (`publish.py`'s per-crop covariate note, a D30 note for corn; `publish_efficacy.py`'s corn note): `params/` keeps the old notes until the next republish, whose version hash they will change. One behaviour change: fit.json's `model.chosen_by` now records the maintainer's choice where `response.study` was given one (corn, Q14), with the rule it overrides (`report.chosen_by`, tested); it reaches the parameter files at corn's next refit and publish.

## 2026-12-14, session 14: statistics ideas from a silage meta-analysis; corn's disease slope by site (D30)

The maintainer asked for a comparison of a graduate student's corn silage meta-analysis (R: lme4, metafor, clubSandwich; a copy in the gitignored `tmp/`) with our pipeline. The ideas worth borrowing are in `docs/plans/2-statistics-ideas.md`, with what each found. The student's data are not used: they come in through `trial-data/` only when she and the project lead agree (her publication first).

*Done.*
- **Exploratory diagnostics** (`pipeline/fit/explore/`: `robust.py` CR2 robust SEs, checked against clubSandwich, new oracle `fit/oracle/clubsandwich_fixture.R`; `profiles.py` profile likelihoods and multilevel I²; `adjusted_means.py` block-adjusted means, no material difference, arithmetic means kept; `corn_timing.py` the ranking holds under VT–R1 only).
- **D30:** CR2 found corn's disease-slope SE 1.6× too small by trial. A random slope by site on the disease term is now in the published model, the Bayesian model, the parameter file (`Term.field_variance`) and the API (a program's field SD √(σ(S)² + v x²), per result). `params/corn.json` `2026-12-14-25c71e7`, every gate passing. Validation: **C3 now passes**; C4 still fails (the low classes' chance, D25). Numbers in `pipeline/README.md`, *Corn's disease slope by site*. `bayes.md` rebuilt. **Not deployed.**

*Next.*
1. Deploy (the live app still serves 2026-12-13's corn parameters; this file and session 12's go out together).
2. The About page could say what D30 means for a grower (wider intervals where disease is heavy); Q4 wording.
3. Soybean: its CR2 leaned the same way (slope 1.3 by trial, 1.6 by year, df 4–9); with 25 trials a site slope is likely unidentified (`profiles.md`: every soybean grouping is flat). Revisit with the soybean foliar fit (Q17).
4. **Parked (the maintainer, 2026-12-14): alfalfa's random structure, until more alfalfa trial data are in.** Adding a trial × cut grouping passed every check that matters (calibration, all five validation criteria, two-row stability; `docs/plans/2-statistics-ideas.md`, *Alfalfa's random structure*), but it steepens the high class under the linear form, so refit it together with Q9's form once the new trials are in. The published posterior is not fragile (0.56 points at most), so the current file stands meanwhile.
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
