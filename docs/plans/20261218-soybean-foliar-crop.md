# Soybean foliar diseases as a crop in the calculator (2026-12-18)

**Status:** decided by D39 (2026-12-19; Q17 answered, every recommendation in section 3 accepted, the default yield 55 bu/A). Phases 0–5 done: published `2026-12-19-f4af054` and served by the API; phase 5's web tab waits on the maintainer's dev-server review before its tests are tightened. Phase 6 (a disease choice) later. The adopted method is `docs/methods.md` §6.4.

**Why now:** the maintainer has been asked to add the soybean foliar trials to the ROI app.

**Progress (sessions 22–23, 2026-12-18 to 2026-12-19):**
- Phase 0 item 1 done (trial-data DI43, F5): Topguard EQ, Echo 720 / Equus 720 SST and Topsin 4.5 FL in fl oz/A, 2022–26 (2024–26 inferred, pending F5); re-exported (100 trials), imported, ingested (969 rows, 99 trials, 57 programs; seven program names changed one for one).
- Item 3 done: 2025's OxiDate is 128 fl oz/100 gal (a concentration, no per-acre rate), as 2026's.
- Item 4 done: `docs/plans/20261218-product-prices.xlsx` (and `.csv`, `.md`), 35 products over all four crops, the one to send. It found corn's Quilt Xcel default cost is its rate (legacy audit L34).
- Item 2 done (the maintainer, D38): Badge is Badge SC; the generic Quilt is a Quilt Xcel generic, every generic azoxystrobin + propiconazole grouped as `Generic (azoxystrobin + propiconazole)`; a cooperator's treatment code decides a product (trial-data DI55: 2025 NC's Quilt Xcel and 2026 MS's 'Quilt' are the generic; 2025 KY's OxiDate 5.0 its own product; OK and PA Quilt Xcel, without codes, stay branded).
- Before phase 1, done: form selection no longer counts zero at zero against a form (D28 aligned); a crop not yet published prices materiality and its calibration floor at its intended defaults (`response.Econ.from_defaults`); the held-out calibration's plot-noise term on the log scale; analysis 6 (the plan's θ-pressure specification): inconclusive, so θ is constant per program.
- **Phase 1 done** (`pipeline/fit/soybean_foliar.py`, rules `e97721b`; refitted on the final data): 892 rows, 23 programs, 97 trials; the log damage form, k = 10, on the log ratio; calibration p 0.72; no moderator, site slope or adjustment adopted. Section 3's choices are still provisional (Q17).
- Analysis 7 done: the prior's concentration 0.5 stays.
- **Phase 2 done** (2026-12-19, `pipeline/validate.py`, no code change; pipeline-log *Soybean foliar: leave-one-year-out validation*):
  - [x] leave-one-year-out: C1, C2, C3, C5 pass; **C4 fails** in the low class (published chance 0.196, implied 0.499; −0.12 without 2024 MS Stoneville, DI46); analysis 8: the high class covers 0.952 / 0.867, z² 0.74;
  - [x] the scale (D35): the proportional challenger −7.0 ± 12.9, ΔAIC +9.1: a tie AIC breaks, the log ratio stays;
  - [x] region leave-site-out: done in phase 1's fit (analysis 4: no region term gains or is material);
  - [x] θ by year (`explore/theta_by_year.py`): no program's 2026 θ beyond its SE; nothing for the parameter file's notes;
  - the moderate class's spread: trial-mean z² 2.41 held out, carried by three 2026 trials already asked about (F14: NE Concord, AL Tallassee, OH South Charleston); 1.13 without them.
- **D39** (2026-12-19): section 3 accepted; the fit rerun on it (55 bu/A; nothing in the model moved); OxiDate 2.0 / 5.0 spelled as the brand (trial-data DI43).
- **Cost-survey ingest** (`pipeline/costs.py`, 2026-12-19): the 2024–25 U.S. cost summary's medians, basis `survey`; 18 programs priced, 5 null (Viatude, Badge SC, the chlorothalonil mix, Topsin 4.5 FL, OxiDate 2.0).
- **Phases 3 and 4 done** (2026-12-19): published `2026-12-19-f4af054` (D28's gates pass; 4 of 18 priced programs pay at moderate pressure, most single sprays near breakeven, so the interim costs decide most ranks), served by the API (`roi_soybean_foliar`, `sweep_soybean_foliar`; pipeline-log).
- **Phase 5 done, pending the maintainer's review** (2026-12-19): the web tab (`catalog.ts`), white mold relabelled "Soybean: white mold" in the app, tabs wrap as pills below md, the About page's text and validation results, tips for programs without a default cost. Open from it: the pressure line reads "…main foliar disease, late in the season in an untreated field" (drop ", late in the season" from `publish`'s `severity_scale` at the next publish); white mold's parameter file still says "Soybean (white mold)" until its next publish.
- **Records** (section 5): `docs/methods.md` §6.4, `pipeline/README.md`, D39 and Q17, the pipeline log, the About page, `PLAN.md` done (2026-12-19).
- Still to come: the republish on the maintainer's prices; F14 and DI46 with the trial teams, then validation rerun; phase 6.

**Readers:** the maintainer, and whoever builds this next. It follows the corn foliar path end to end: ingest, fit, validation, the Bayesian publish, then the API and the web app. It reuses what D16–D37 already settled rather than reopening it.

**Where the evidence is:**
- `docs/plans/20261217-statistics-plan-review.md` (§4.1, §4.5, §5.8, §10), with D34, D35 and D37;
- the exploratory fits (`pipeline/fit/explore/soybean_foliar.py`, `soybean_foliar_intercept.py`; reports in `pipeline/build/soybean-foliar/`);
- trial-data DI41–DI54 and F1–F21.

## 1. Where things stand

**Data** (the 2026-12-18 export, ingested; trial-data DI54):
- 100 trials exported and 99 ingested, 2022–2026, 22 states; 969 treatment × check rows.
- Per year: 106 rows in 2022, 198 in 2023, 228 in 2024, 251 in 2025, 186 in 2026.
- Withheld from the export: three trials contradicted by their sources (2023 MS Stoneville, 2024 LA Winnsboro) or by their cooperator (2025 AL Tallassee, DI46). Seven more whose severity scale is unknown (DI51), among them 2025–26 MI Lansing and AR Kerr.

**Pressure:** the main foliar disease's untreated severity, by corn's rule (`ingest.soybean_foliar_severity`).

| Main disease | Trials |
| --- | --- |
| Septoria brown spot | 32 |
| Frogeye leaf spot | 30 |
| None found | 24 |
| Cercospora leaf blight | 10 |
| Target spot | 3 |

Untreated severity has a median of 2.6%, a third quartile of 13.8% and a 90th percentile of 31%. On corn's cuts (1, 5, 20%) the classes hold 35, 24, 24 and 16 trials. All four classes have five trials or more, so none is thin.

**Programs:** 19 meet D14's minimum (5 trials, 2 years). Most are R3 single sprays of the 2022–24 protocol, with 37–74 trials each: Delaro Complete, Lucento, Trivapro, Revytek, Quadris, Topguard, Veltyma, Echo + Folicur + Topsin, Topsin, Miravis Neo and Miravis Top. Then the 2025–26 additions, with 27–43 trials:
- Adastrio and Affiance;
- Delaro Complete at R5, and at R3 followed by R5;
- Viatude;
- Miravis Top at R5, and at R3 followed by R5;
- Aproach Prima (6 trials).

Badge and the generic Quilt miss the 2-year minimum only because their names differ between years (2025's 'Badge' against 2026's 'Badge SC'; F5).

**What the review settled for this crop** (D34, review §5.8, on 2022–2026):
- **Form:** the linear disease model, b = β₀ + β₁ · (1 − θ) · S / 100, is the baseline. It calibrates (p 0.63) and validates. The pressure-free model fails the high class (+3.8 ± 1.4 points), so it is out as a headline.
- **The concave challenger:** corn's log damage term (k = 10) lowers the intercept from 2.1% to 1.5% and gains ΔAIC −5.3 and leave-trial-out +2.5 ± 1.7. The form rule would choose it, subject to admissibility and realism, which haven't been run for this crop.
- **Scale:** the log response ratio is the leading candidate. 68% of trials favour it, and D37 adopted it for corn and white mold.
- **Random structure:** year enters by the design rule and REML puts it at 0. Region fails the moderator rule, and its leave-site-out retest is pending (PLAN *Next* 1).

## 2. The path, in the mold of corn foliar

Each phase ends with something checkable. Phases 1–3 are the statistics, 4–5 the app. They can overlap once the parameter file's shape is fixed (end of phase 3).

### Phase 0. Data readiness (trial-data)

Settle what changes program names or costs before any fit, because program ids and default costs follow from the names.

1. **Product identities that the workbooks already settle (F5, DI54):**
   - 'Topguard' is Topguard EQ;
   - the 36 fl oz chlorothalonil in Echo + Folicur + Topsin is a 720 SC;
   - 'Topsin' at 20 is Topsin 4.5 FL in fl oz/A (today it is labelled Topsin M 20 oz/A).

   Apply them in the adapters and the product list so that 2022–26 pool under one name.
2. **Badge and Badge SC; the generic Quilt.** Decide whether 2025's 'Badge' at 1.5 pt is Badge SC (DI48 says most likely). Decide whether the generic Quilt is a generic of Quilt or of Quilt Xcel (AR used Quilt Xcel). With an answer, or the maintainer's call, Badge reaches two years and enters the fit.
3. **OxiDate's rate** (128 fl oz/100 gal is a concentration, not a rate per acre). Without a per-acre rate there is no cost, so keep it out of the priced programs.
4. **A list of the products we need updated prices for**, for the maintainer to put in front of whoever can supply them (the price source for choice 6). It should be comprehensive:
   - every product in the soybean foliar programs that could be published (D14's minimum, after items 1–2), with the rates the trials applied and the unit a price is needed in ($/fl oz, $/oz or $/pt);
   - the corn, white mold and alfalfa products whose default costs are still the legacy app's or null (`default_cost_basis` in `params/*.json`), so one request covers every crop;
   - for each product, whether the 2024–25 U.S. cost summary (`trial-data/data/costs/raw/2024-25_fungicide-costs_US_all.xlsx`) already has a price, and its year.

   Write it as a spreadsheet or table that can be sent as it is (product, active ingredients, formulation, unit, crops and programs that use it, current default and its source, price wanted). Keep it beside this note (`docs/plans/`) and link it from `PLAN.md`.
5. **Re-export, import, ingest.** Record the export date that phase 1 fits.

Not blocking: the unknown scales (F6, F19) stay withheld. A sensitivity fit without the inferred-scale trials (15, DI51) is part of phase 1.

### Phase 1. The fit module (`pipeline/fit/soybean_foliar.py`)

Model it on `soybean.py` (white mold), which is closest in shape: one severity measure and pooled θ. Borrow corn's concave form and its D30 site-slope test.

- **Programs (`annotate`, `classify`):** products × growth stage per application, rates within label pooled (D14), adjuvants dropped. The rate check against `label-rates.csv` needs soybean label ranges for the new products (Adastrio, Affiance, Viatude, Badge SC, Miravis Top), which are draft or missing today.
- **Rows:** ingest's per-trial table, with:
  - the negative-control screen (`prepare.NEGATIVE_RULE`, D21);
  - plot outlier flags (`pipeline/outliers.py`, already run for this crop);
  - no hand exclusions beyond the export's (Q17 d).
- **θ:** the pooled ratio of sums on the main disease's severity (`theta.fit_theta`), as white mold does. A disease-aware θ (corn's D26/D27) is phase 6, not the first release.
- **Forms (`study`):** the candidates registered before the run (D35's pre-registration):
  - linear (the incumbent baseline);
  - the log damage term with k profiled over corn's grid (2.5, 5, 10, 20, 50, 100);
  - the form through the origin (eligible only if it beats linear clearly);

  each on both scales, proportional and log ratio. Then `response.RULE`: admissible, then calibrated, then leave-trial-out, AIC and calibration χ², then fewest parameters.
- **Random structure:** program intercept and slope (diagonal G) and the design's groupings (`prepare.random_groups`, D22). The site random slope on the disease term is a pre-registered challenger (D30: CR2 first, then REML and leave-trial-out).
- **Constants:** `CLASS_CUTS = [1, 5, 20]` (corn's, provisional, Q6), `RANGES`, `DEFAULTS` (section 3).
- **Output:** `build/soybean-foliar/fit.json`, `report.md` and `fit_rows.csv`, with every sensitivity fit:
  - without the inferred-scale trials;
  - without the "none found" trials;
  - main disease against FLS + SBS (the plan authors' measure);
  - without DI46's remaining odd plots.
- **Registration:** add the crop to `bayes.CROPS`, `validate.CROPS` and `outliers`' list.

### Phase 2. Validation (`pipeline/validate.py`)

- **Leave-one-year-out** (D21) with five years: classes C1–C5, coverage and z² by class (review analysis 8, which waits on this fit).
- **The scale decision under D35:** challenger against incumbent, with the arbiter matched to the level. The log ratio is decided here, as D37 did for corn and white mold.
- **Region, leave-site-out** (PLAN *Next* 1, analysis 4): the site SD is above 0 here, so leave-trial-out was the wrong arbiter for it.
- **θ's year shift** (PLAN "to watch", F6): report θ by year per program. If 2026 differs beyond its SE, say so in the parameter file's notes rather than model it.

### Phase 3. The Bayesian model and the parameter file

- **`bayes.py`:** a `spec` for the crop, built from fit.json like the others. The priors on D23's scales are unchanged.
- **`publish.py`:**
  - per-crop names and ids (`NEW`: no legacy ids, so new ids from 1);
  - the severity input's wording: "the main foliar disease's severity in an untreated field, % of leaf area, late in the season", and say which diseases the trials saw;
  - default costs (section 3);
  - the crop-level notes: provisional classes; scales inferred for some trials; trials 2022–26 from the uniform foliar trials;
  - the references.
- **Gates (D28):**
  - convergence;
  - REML agreement;
  - calibration by class;
  - realism through the API's own evaluation.

  Diagnostics: zero at zero, prior sensitivity, field SD against REML.
- **Output:** `params/soybean-foliar.json`, then `bin/types`.

### Phase 4. API (`src/cpn_roi/`)

The API reads parameter files. A new crop should need its id registered, and no new logic.

- **Register the id:** `params.CROPS`, the `crop: Literal[...]` in `params.py`, `mcp.Crop`, and the API's and MCP server's descriptions ("corn, soybean (white mold), soybean (foliar diseases) and alfalfa").
- **Check the hyphen.** Endpoint names are built as `roi_{crop}` and `sweep_{crop}` (`api/app.py`). A hyphen gives `roi_soybean-foliar`, an odd OpenAPI operation id for the generated client. Either map `-` to `_` there or use the id `soybean_foliar` throughout. The export, ingest and build already say `soybean-foliar`, so mapping in `app.py` is the smaller change.
- **The log-scale response** (`response_scale`) and the field-SD descriptions already handle any crop (D37).
- **Tests:** a fixture parameter file, the closed-form checks (`roi.py`) on it, the REST and MCP round trips, and a `/v1/crops` list that includes the crop.

### Phase 5. Web app (`web/`)

- **`catalog.ts`:** the crop id and its label. With two soybean crops the labels need the disease: "Soybean: white mold" and "Soybean: foliar diseases". White mold keeps the id `soybean`, so links and the API stay stable.
- **Fixtures** from `bin/types` (`soybean-foliar-spec.json`, `-roi.json`), and the tests that loop over crops (crop state, inputs, pressure, what-if, summary).
- **Layout:** four crop tabs on a phone and inside the CPN iframe. Check that they fit at 320 px or wrap cleanly.
- **The pressure field:** the classes come from the file. The severity description says "main foliar disease (frogeye, brown spot, Cercospora…)". No disease select in the first release (section 3, item 7).
- **About page:** a soybean foliar paragraph in each section that covers the crops (the model, the validation results, the trials and their sources). Credit to the trial team as agreed (roles by default).
- **The maintainer's dev-server review** before the tests are tightened (frontend conventions).

### Phase 6 (later). Disease-aware soybean foliar

Only after the first release, and only if a grower-facing disease choice is wanted. The model would be corn's D26/D27: efficacy by disease (frogeye, brown spot, Cercospora, target spot), each yield row's θ from its trial's disease mix, and an optional disease input with "unknown" falling back to the pooled θ. Frogeye and brown spot have 30 trials or more as the main disease, but Cercospora (10) and target spot (3) are thin. It needs the rating dates and leaf layers that most trials don't record (F6), so it waits on F6 and F19.

## 3. Choices for the maintainer

| # | Choice | Recommendation | Why |
| --- | --- | --- | --- |
| 1 | How it appears (Q17 a) | A crop of its own: id `soybean-foliar`, label "Soybean: foliar diseases"; white mold relabelled "Soybean: white mold", id unchanged | Different timing (R3 against R1), pressure measure, programs and trials; one crop with a disease choice would join two models that share nothing |
| 2 | Pressure input (Q17 b) | The main disease's severity (%), corn's rule, in pressure classes | It is what the fits used; FLS + SBS needs a rule for trials dominated by another disease (review §5.8: Tallassee's +134% sat at zero pressure under it), and is a sensitivity fit |
| 3 | Programs (Q17 c) | D14's minimum, after phase 0's product names; thin under 10 trials flagged | 19 programs today; Badge (and perhaps the generic Quilt) join once their names are settled |
| 4 | Odd trials (Q17 d) | The existing rules only (negative-control screen); nothing more by hand | 2025 AL Tallassee is already withheld on its cooperator's own account |
| 5 | Default yield and price | Yield 60 bu/acre (the untreated trial mean is about 57); price the same as white mold's ($12/bu) until Q11's USDA defaults | A soybean price shouldn't differ between the two soybean crops |
| 6 | Default costs | Updated prices from the list in phase 0 (item 4), once the maintainer has them; meanwhile, ingest the 2024–25 U.S. fungicide cost summary (`trial-data/data/costs/raw/2024-25_fungicide-costs_US_all.xlsx`; the PLAN Phase 4 item "cost-survey ingest") for these products, with source and year in `default_cost_source`. Where a product isn't in it, null: the user gives the cost | No legacy costs exist for this crop; missing is null, never 0 |
| 7 | A disease choice in the app | Not in the first release (phase 6) | Thin data beyond frogeye and brown spot, and rating dates and layers mostly unknown |
| 8 | Default class | Moderate (5–20%), as for every crop (Q8a) | Consistency; not thin (24 trials) |
| 9 | Release order | Publish the parameter file and the API first (the chat agent and outside users can use it), then the web tab after the dev-server review | The API is the product; the tab needs layout work |

## 4. Risks

- **Severity scales.** 15 trials are on scales the export inferred (DI51). If the trial teams answer F6 differently, the slope moves. The sensitivity fit in phase 1 shows by how much, and the parameter file's notes say the scales are partly inferred.
- **The intercept.** About 2% of yield at no disease (1.5% under the concave form) is a benefit with no disease to explain it. Calibration by class is a weak test of it (review §11). The low class's GLS mean (1.0 ± 0.7%) is the check to report.
- **Programs from one protocol.** The 2025–26 programs have two years each, and 2025's protocol dropped most of the 2022–24 programs. Thin flags and the field SD carry that; the About page should say the trials are one network's protocol.
- **θ shifting by year.** If 2026 changes θ for the long-running programs, the pooled θ understates current control. Report it (phase 2) before publishing.
- **The crop count in the UI.** Four tabs inside the CPN iframe on a phone.

## 5. Records to update as it lands

- `docs/methods.md` §6.4 (now a placeholder);
- a decision (D39, as it turned out) for the choices in section 3;
- Q17 moved to answered;
- `pipeline/README.md` (the crop's steps and modules);
- `docs/history/pipeline-log.md` (the fit's dated results);
- the About page;
- `PLAN.md`'s Phase 4 checklist.
