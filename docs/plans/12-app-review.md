# 12. Whole-app review: what to change

**Status:** findings collected 2026-12-23 (branch `review-plan-12`, code at `d610330`), being worked through. ✅ marks what's done (built on the branch; not deployed).

Eight independent reviewers covered the methods, the statistical core, the Bayesian model with publishing and validation, the trial data and costs, the API and deployment, the web app, the tests with tooling, docs and trial summaries, and the answers as an agronomist would judge them. Their full reports, with the evidence and file references, are in `docs/reviews/2026-12-23-app-review/`; this is the merged list.

**How to use it:** the numbers are fixed, so pick by number or by section. Items with a choice for the maintainer say **Choice**; those are gathered at the end.

- **Severity:** high (wrong or misleading answers served), medium (a real but narrower case, or a trap for the next change), low.
- **Size:** S is one place and its test, M several files, L needs its own plan. *Refit* or *republish* says when parameter files change.
- **Checked:** ✔ the coordinating session confirmed the main claim itself. R a reviewer reproduced it. T a reviewer traced it in the code.

**Overall:** the calculation and the core model are sound (see *Checked and sound*). What needs work is what goes into the calculation in a few places, two pass/fail tests that fail correct models, and what users are told.

## Next session

Done so far, on the branch `review-plan-12` (not merged, pushed or deployed): 3, 7, 31, 32, 33, 42, 43, 45 (fixes with no parameter change), then 36, 51–54, 56, 65 (the safety net), then 1, 4, 55 (white mold), then 5 (labels), then 2, 12, 15 and 20 (corn, refitted and published), then 8, 9, 10 (the pass/fail rules, D47), 6 and 11 (the About page), then 22, 23, 30, 57–60, then 17, 19, 26, 27, 34, 35, 37, 38, 40, 41, 46–48, 50, 64, 66, 67, then 13, 49, 68, 69's unused code and 14's report. Start at 5:

1. ✅ **White mold republished (1, 4, 55)** on 2026-12-23: `2026-12-23-4be3467`, catalog `2026-12-23-62ce316` (D43, D44; numbers in the pipeline log).
2. ✅ **Label status by disease (5)** on 2026-12-23 (D45). CPN revises its table each February: reread it then (`pipeline/labels.py`).
3. ✅ **Corn published with the year slope (2, 12, 15, 20; D44, D46)** on 2026-12-23: `2026-12-23-a550a57`, efficacy `2026-12-23-754ad7f` (numbers in the pipeline log). The trial summaries book is due a redeploy (234 corn trials) with the rest of the branch.
4. ✅ **The pass/fail rules (8, 9, 10; D47) and the About page (6, 11)** on 2026-12-23.
5. **Next:** what the maintainer picks from *Choices*; nothing else open can start without a choice, the collaborators (Q22) or the 2026 trials (18).

**Waiting on the maintainer:** the About page's wording (6, 30); what the collaborators say to a rate term in the model (Q22; programs are not split by rate until then, so 21 waits on it too); then the rest of the table under *Choices*. To look at in the dev server: corn's wider ranges (D46), where no program's whole range is above $0 at any pressure now (with no disease named); the "Try again" boxes, the label note under the results, the ranking chart on a phone; corn with tar spot chosen (the headline, the § mark, the order), a corn program's note (harvest restriction).

## A. Do first

1. ✅ **White mold's default answer averages in two trials beyond the tool's own severity limit.** High, M, republish, ✔ (found by four reviewers). `params/soybean.json` class `moderate-or-high`; `pipeline/publish.py:653`. The input stops at DIX 40 because too few trials lie above it (D15), but the default class averages over its 10 trials, two of them at DIX 78 and 82 (D21). Endura @ R3 shows +$85.25; with those two held at 40, $54.24; at the displayed DIX of 32, $53.69. Over the 11 programs the class is $20 higher on average than DIX 32. No program's sign or the top program changes. The other crops differ by at most $1.24. *Fix:* hold class severities to the input's maximum when publishing, and check it when a file loads. **Decided (the maintainer, 2026-12-23):** the two trials stay in the fit and are held at 40 in the class. Dropping them would leave 4 of the 11 programs (D21's rule: 5 trials at DIX 20 or more); they look like real, severe epidemics (non-treated about 30 bu/acre), not bad data. Refitted without them Endura @ R3 would be about $65, held at 40 about $54. *Built* for every crop at its next publish (D44): white mold and corn (16 of 58 trials in the high class) are done; soybean foliar (2 of 18) still averages over them. When it is republished, move the check from `tests/test_publish.py` (`BEFORE_D44`) to `params._problems`.
2. ✅ **One corn trial is in the fit twice.** High, S, corn and efficacy refit, ✔. `2019_WI_Columbia` and `2019_WI_Columbia_2`: all 96 plot yields and 1,440 ratings are identical. Without the copy (220 trials), returns rise about $0.25–0.50/acre. Revytek's tar spot control is published on "3 trials" that are 2, under the file's own minimum. *Fix:* drop the copy at the source with a DI entry, add a check for copied trials (a scan found no others), and ask the trial team whether the "Rodeo" workbook should hold another trial. *Built* (trial-data DI56, C31): the copy is withheld from the export (234 trials), which now stops on a copied trial; efficacy and corn refitted and published on 2026-12-23.
3. ✅ **The chat-agent tools ignore arguments they don't know and answer with the defaults.** High, S, ✔. `src/cpn_roi/api/mcp.py`. `calculate_roi(crop="corn", severity=30, price=9, yield=250)` answers for severity 9.6, $5 and 180 bu, with no note. REST refuses such a request. *Fix:* refuse unknown arguments, with a REST/MCP parity test.
4. ✅ **Heads Up is shown as paying under white mold; its trials show no effect.** High, M, republish, ✔. Served: +$32.36/acre, 61% chance, and the best program at no disease. In its five trials at DIX 20 or more, treated plots had DIX 49.6 against 49.0 and gained 0.5 bu, one trial carrying it. Pooling lends it 8% control and the common response. The "thin" flag doesn't say this. *Fix:* don't publish, or mark "no control shown", a program whose own control can't be told from zero; look at Heads Up fb Domark by the same rule. **Decided (the maintainer, 2026-12-23):** both Heads Up programs are removed, alone and before Domark (it cut disease about 5% in its five heavy trials). *To know:* Miravis Neo @ R3 cut it by the same 5% in the same trials (46.5 against 49.0) and is still published, now at +$5.33.
5. ✅ **With tar spot named, products not labeled for it rank at the top.** High, M, ✔ (CPN's 02/2026 table read). At high pressure Quadris is 1st and Tilt 4th; CPN lists Quadris, Tilt and Proline as not labeled for tar spot, and Xyway for southern rust. Nothing in the app, API or MCP text mentions labels, harvest intervals or resistance. *Fix:* a sourced label status per program and disease, CPN's harvest restriction, and a "read the label" line. **Decided (the maintainer, 2026-12-23):** flag products not labeled for the named disease and list them last. *Built* (D45): `params/labels/corn.json` from CPN's table, the `not_labeled` flag and order in the API, the MCP help and the app, the counts over labeled programs only, harvest restrictions, and a "read the label" note that says what was checked. Resistance is still unmentioned (30). *Why they rank high:* cost, not yield. In their three tar spot trials Quadris and Tilt left 84% and 98% of the disease; pooling with the other products makes that 67% and 72%, and about 40% of the yield they are credited with at moderate pressure comes without disease control.
6. ✅ **The About page's accuracy claims are out of date or too kind.** High, S, ✔. `web/src/components/About.svelte:186-280`. (a) It says every crop's curve had to match the trials in every pressure class; alfalfa's failed and was published by override, yet its benefits "held up well". (b) Corn's "70–80% chance paid in about 55%" is from the model before D37; now 74% given, 65% paid. (c) White mold programs have "their own slope from their own trials"; the slopes are pulled almost entirely to a shared one (1.23–1.42). (d) The log scale "predicted held-out years better" is claimed for soybean foliar, where it tied. (e) "95% intervals covered 94%" describes intervals for trial plots, not the ones the app shows. *Fix:* rewrite after 8 and 9, taking the figures from a generated file. **Choice** (wording).
7. ✅ **The public trial summaries say soybean foliar isn't in the calculator and the pressure classes are undecided.** Medium, S, redeploy the book, ✔ in the source (not confirmed on the live site). `reports/trial-summaries/index.qmd:9,22`, `pipeline/summaries/book.py:350,1694`. *Fix:* correct them, and test the book's crops against the calculator's.

## B. The pass/fail tests, before the 2026 trials are scored

8. ✅ **The validation's test of the chance to break even (C4) fails correct models.** High for the 2026 test, M, R by two reviewers independently. `pipeline/validate.py:95,1025,1163`. It fails any class whose published and implied chances differ by more than 0.10, without allowing for the implied chance's own error. Simulated from the published models, a correct model fails 86–94% of the time for corn and 97–99% for soybean foliar. So "corn's low-class chance is overstated" and "soybean foliar fails C4" are not established (nor shown to be fine). The skew explanation (D25) doesn't fit either: the implied chance assumes a normal. *Fix:* judge the gap against its simulated distribution, or drop C4 as pass/fail and rely on C3 and the posterior check; then correct `docs/methods.md` 9.3 and 10, and D36's clause that adopts a challenger for "fixing" C4, before the 2026 corn export is opened. **Choice.**
9. ✅ **Corn's quoted low-class chance (0.32) isn't what users are served.** Medium, S, ✔. 97 of the 466 rows behind it are inoculated trials, scored with the inoculated intercept. Served at natural infection the mean is about 0.19. *Fix:* score chances as served.
10. ✅ **The calibration gate would refuse a correct corn model about 1 time in 5.** Medium, S, R. `pipeline/fit/response.py` `calibration`. No allowance for testing up to four classes on small samples: false failures 21.5% corn, 14.8% soybean foliar, 7.4% alfalfa, 1.9% white mold. No current verdict changes; alfalfa's failure stands. *Fix:* a t limit per class with Bonferroni (8.4% and 4.8%), or SEs from the model. **Choice** (D19, Q20).
11. ✅ **Say what the validation covers.** Low, S, T. The form, constants, classes and program list were chosen on the same years, so it tests the coefficients, not the whole procedure. One sentence on the About page.

## C. The models

12. ✅ **Corn's intervals leave out how the disease response varies by year.** Medium, M, refit if adopted, R. D30 tried slopes by trial, site, year, and trial + site, never site + year. Adding year improves REML by 8.8 for one parameter; the slope's SE goes from 0.134 to 0.197, and Revytek's 95% range at high pressure from ±$18.9 to ±$26.9. Expected returns move about $1. 7 years estimate it weakly. **Run 2026-12-23** (pipeline log): REML 9.1 better (p 0.001); the slope's SE 0.134 → 0.197, and by year the robust SE goes from 1.30 times the model's to 0.96; predictions tie (leave-trial-out +4.9 ± 4.0, the same leave-one-year-out result). In the Bayesian fit expected returns move at most $2, chances at most 0.03, and the same programs are expected to pay; the 95% ranges widen by about a third at moderate pressure (±$11.9 → ±$16.0) and a half at high (±$19.2 → ±$28.2), where the programs whose whole range is above $0 go from 9 to 0. The year slope's variance is pulled up by its prior (site and year together 0.49, REML 0.35). Publishing it needs a change to the realism rule: the rule compares a program's range outside its trials with half the narrowest inside, and one program (Xyway fb Trivapro, southern rust) trips it because its range inside widened, not because the one outside shrank. **Decided (the maintainer, 2026-12-23):** adopted, as a random effect, never an input (D46); the rule is amended. *Published* 2026-12-23 (`2026-12-23-a550a57`).
13. ✅ **What the site slope stands for.** Low, M, R (interpretation unconfirmed). Split in two, all of its variation falls on the program's control and none on severity; the API applies it to the whole term. Look at it with 12. *Checked 2026-12-24* (`explore/corn_slope_split.py`; `docs/methods.md` 6.1): the split reproduces, the reading doesn't hold. Slopes on the control part alone fit 9.6 worse (REML), and 15 of 100 data sets simulated from the published model show the reviewer's pattern. The model and its wording stay; less sure for the site's slope by itself than for site and year together.
14. **"10 of 19 corn programs pay" depends on a fixed constant.** Medium, S to say, M to fix, R. The median program nets about $1 at moderate pressure. With the curve's k at 5, 10 (published), 20 or 50, 10, 10, 7 and 5 programs pay, and k = 5, 10 and 20 fit about equally well. *Fix:* report the sensitivity, or average over k; and see 25. *Reported 2026-12-24* on the model published now (`explore/corn_damage_k.py`; `docs/methods.md` 6.1): 11, 10 and 6 programs pay at k = 5, 10 and 20, and 6 at 50; k = 10 fits best, and k = 5 fails the realism rule's shape check. What's left is telling users, with 25.
15. ✅ **Corn's form and moderator comparisons run on a model without the site slope and the inoculation term.** Medium, M, ✔ in the code. `pipeline/fit/corn.py:857`. Region's effect looks material in the report ($8.18/acre) and vanishes on the published model; the verdict (not adopted) holds. The others weren't rerun. *Fix:* pass the published structure through `response.study`. *Built:* every comparison now has the site slope and the inoculation term. The rule picks the published form more clearly (14.4 ML AIC ahead of the linear form, was 4.3; 13.5 ahead of the next admissible one), region's effect goes to nothing ($1.40/acre, gain 0.1 ± 0.2) and no moderator is adopted; foliar timing comes closest, as before (5.6 ± 4.0).
16. **Alfalfa's one disease-control figure rests on an unpublished 3-trial program.** Medium, S–M, refit, ✔ (the weight). Aproach + Fontelis takes 66% of the weight, so all four programs show about 30% control, too precisely. Without it they range from 25% (Quadris) to 39% (Priaxor). Returns move at most $0.34; nothing pays either way. *Fix:* a small-sample SE that counts effective trials (`pipeline/fit/theta.py`). **Choice.**
17. ✅ **Veltyma beats Quadris side by side, but ranks 7th.** Medium, M, R on raw data, not a refit. In 34 shared trials Veltyma yielded 2.3 points more (SE 0.8), about $20, against a $15.50 cost gap. *Do:* compare head-to-head differences with what the model gives, for the main pairs. No pair stands out: of 76 pairs with 20 or more shared trials none passes the limit shared over them (4 pass 2 SE), and Veltyma against Quadris is z 1.5 (2.2 points observed, 1.1 by the model). The observed differences are 1.44 times the model's (95% 0.87 to 2.02): perhaps shrunk a little far; look again with 2026 (`explore/head_to_head.py`).
18. **One response for every disease may undersell southern rust at moderate pressure.** Medium, L, R, inconclusive. Observed 7.8% against 3.7% in 16 trials, the only one of 8 cells past 2 SE. Retest on the 2026 trials with Q7.
19. ✅ **Corn's efficacy against CPN's table (was open in `PLAN.md`).** Medium, S, R. The order agrees for southern rust (rank correlation 0.73) and tar spot (0.68), partly for northern corn leaf blight (0.57), and not for gray leaf spot (−0.08). *Do:* take the last two to the corn working group before anyone quotes them. Written up for the group in `docs/questions.md` (*Waiting on others*).
20. ✅ **θ over corn's disease mix has an SE 12–48% too small.** Low, S, R. Ranges widen by at most 6%. *Fix:* use the diseases' covariance from the efficacy fit. *Built* (`corn.efficacy_thetas`): the 19 programs' SEs rise 12–48%.
21. **Alfalfa's Aproach pools 6 and 12 fl oz, which differ.** Low, S–M, R. 12 beat 6 by 3.1 points in 19 units (2 trials), and it is priced at 6. **Choice.**
22. ✅ **Trials never rated for disease enter as 0% (DI50), and the methods don't say so.** Low, S, R. Leaving corn's out moves benefits by −0.13 to +0.30 points. *Fix:* state the rule, correct DI34, add corn's sensitivity fit. *Built:* without its 15 `none found` trials corn's median benefit moves by −0.17 to +0.11 points.
23. ✅ **Errors in the internal fit reports.** Low, S, R. Corn's credits the year grouping with changes from the site slope; it says the maintainer overrode the rule when the rule picked the same form; its per-severity table leaves out the site slope's variance (Quadris 0.618 against 0.608); detectable gains are understated for terms with several variants. *Fixed;* the reports show it at each crop's next fit, and no published number is touched.

## D. Defaults, prices and what the answer shows

24. **The default pressure class decides the headline.** Medium, M, R (Q8a). Averaged over all trials instead of the default class: corn 6 of 19 pay (10 now), white mold 5 of 11 (9), soybean foliar 0 of 18 (4). Nothing shows the cost of being wrong: Endura is +$85 or −$39. *Options:* an "unsure, average of the trials" choice, as the default or beside it; the loss if disease stays low, next to the headline. **Choice.**
25. **Rankings read as product differences when they are mostly price.** Medium, M, R. Corn's net return follows cost (rank correlation −0.70), not yield (0.03); the top ten span $7 to $1 with ranges about $25 wide. *Fix:* set "about break even" apart from "expected to pay", say when the leaders can't be told apart, and consider serving paired differences. **Choice** (wording).
26. ✅ **More programs are priced at rates the trials didn't use than Q8(d) says.** Medium, S, republish, R. At the tested rates: Xyway fb Topguard EQ −$16.58 → about −$9.47 (32 of 39 trials at 10.5 fl oz, priced at 15.2), Xyway fb Lucento −$21.13 → −$10.77, fluazinam fb Miravis Neo −$18.61 → −$3.92; Miravis Neo @ R3 the other way, +$16.3 → +$12.3 (7 of 9 trials at 16, priced at 13.7). **Choice.** **Decided (the maintainer, 2026-12-23):** the rate the trials used (D48). *Published.*
27. ✅ **Cobra's default price is the median of three quotes: about $42, $43 and $154 per gallon.** Medium, S, catalog publish, R by two reviewers. The low two may be a generic or per quart. At the high one Cobra's cost goes from $2.70 to $9.61. Topsin was refused a price for the same spread. *Fix:* ask the supplier; until then label it or give none. **Choice.** **Decided (the maintainer, 2026-12-23):** the high quote set aside, probably $53.70 mistyped (D48). The default was already the middle quote: $2.70 → $2.67.
28. **Corn's defaults look better than late 2026 does.** Medium, S, republish, R (market figures partly unconfirmed). At $4.60 corn, 6 of 19 pay; at $4.60 with a $12 application, 3. The defaults are $5.00 and $10. With Q11. **Choice.** *Application cost decided (the maintainer, 2026-12-24):* $12, corn only (D49), published as `2026-12-23-9e0076e`: 7 of 19 pay at moderate pressure (10 at $10). The corn price waits on Q11.
29. **White mold's tab doesn't say which timings and products are missing.** Medium, S, T. Only R3, Sporecaster-timed, early Cobra and Heads Up programs are shown (D21's rule); CPN's soybean table is based on R1–R2. *Fix:* a note naming what isn't shown and why. **Choice** (wording).
30. ✅ **List what the economics leave out:** Low, S, T. Drying, standability, silage, mycotoxins, resistance, next year's white mold. *Built* as a section of the About page (a draft).

## E. The API and deployment

31. ✅ **A cost of NaN ranks first with a 100% chance; other odd numbers crash the request.** Medium, S, ✔. *Fix:* accept finite numbers only, with upper limits, and test it.
32. ✅ **The API, MCP and app describe class results wrongly.** Medium, S, ✔. `mcp.py:74,85`, `models.py:868`, `PressureField.svelte:19`. They say "at the class's representative severity" (the app: "at the average severity"); results are averaged over the class's trials. Sending the echoed inputs back gives another answer. *Fix:* the texts, and say how to reproduce a class result.
33. ✅ **The interval fields don't say they are for the average field,** nor why a positive return can have a chance under 50%. Medium, S, R. *Fix:* field descriptions and a line in the MCP help.
34. ✅ **Corn recomputes everything on each request.** Medium, M, R locally. About 0.3 CPU-seconds, 3.5 for a 51-point sweep, more on the small live container. *Fix:* cache the benefits, which don't depend on prices. Before trying `lite`. *Built:* a corn answer 180 → 8 ms and a 51-point price sweep 2.2 s → 0.09 s once a class has been calculated, the same numbers.
35. ✅ **A request that reaches a stopping container gets Cloudflare's error page.** Medium, S, T. `worker/src/index.ts`. *Fix:* track the stopping state, catch forwarding errors, time out the health check. *Built,* tested with `wrangler dev` (stopped while idle, and killed: the next request took 2–2.5 s and was answered), not yet on Cloudflare: it waits for the stopping container, sends a failed request once more, and times out a health check.
36. ✅ **A deploy can ship untested or uncommitted code.** Medium, S, T by two reviewers. The workflow skips the pricing, publish, parity and wording tests, lint and `bin/types --check`; it doesn't require `main` or mark a dirty tree. *Fix:* run `bin/ci` first and refuse a dirty tree.
37. ✅ **No limit on request lists.** Low, S, R. 200,000 unknown ids return a 17 MB error. *Built:* 100 entries, 20 errors, 100 KB.
38. ✅ **A severity sweep's `thin` flag is the first value's.** Low, S, R. *Built:* `thin` is the program's in all, `thin_at` one per value.
39. **MCP answers are large for an agent** (corn 60 KB). Low, M, R. **Choice:** a compact default.
40. ✅ **Small:** Low, S. Net a cent off its parts in 9% of results; images and actions pinned by tag only; `.dockerignore` misses `trial-data/`; `/mcp` redirects; `docs/deploy.md` says "not yet deployed" of live changes. *Done*, but for pinning images and actions by digest, left by tag so security updates arrive; the cent is explained in the field's description.

## F. The web app

41. ✅ **"Rests on only 13 trials" when the shortage is in one class.** Medium, S, R. `web/src/lib/flags.ts:55-102`. The flag fires for under 5 trials in the class but always prints the total. *Fix:* the API sends the class's count. *Built.*
42. ✅ **A bad price typed on one crop blocks another crop's results** behind a box that looks fine. Medium, S, R. `CostInput.svelte`, `product-prices.svelte.ts`.
43. ✅ **A failed request is a dead end.** Medium, S, R. No retry, and the message can be a raw "Failed to fetch". *Fix:* retry 503s and dropped connections, then offer "Try again".
44. **Notes don't open on touch screens.** Medium, M, R in emulation. Definitions, price sources and caveats are unreachable on phones. **Choice** (design).
45. ✅ **Corn's last-ranked program has no name in the ranking chart on a phone.** Medium, S, R. `web/src/lib/charts/netBenefit.ts:148`.
46. ✅ **Alfalfa's class "trials" are cuttings** (31 + 15 + 4 from 15 trials). Medium, S, R. *Fix:* carry the unit in the parameter file. *Built:* "31 harvests from 12 trials".
47. ✅ **"0,5" is read as 5.** Low, S, R. `web/src/lib/inputs.ts:16`. *Built:* refused, with thousands separators still read.
48. ✅ **The CSV lacks the mark Excel needs for "×" and "–".** Low, S, R (Excel not tried). *Built.*
49. ✅ **Every crop loads and recalculates, open or not.** Low, M, R. 12 calls on opening. *Built:* 2 on opening; a crop loads when its tab is first opened, and a hidden one asks for nothing until it is reopened with something changed.
50. ✅ **Small wording and dead code.** Low, S. "Each band is the 95% interval" (two bands are drawn); "a application cost"; chart descriptions count unchecked programs; an unreachable "using defaults" note; mixed minus signs. *Done.*

## G. The pipeline and its safety net

51. ✅ **The step that writes the published files has no test.** Medium, M, ✔. `publish.build` and `publish.publish`. With a one-line break in a copy (the wrong scale recorded) every test passed, and Endura would have dropped from $85 to $64. *Fix:* a small synthetic fit through `build`, every field checked. Before any republish.
52. ✅ **The publishing gates are untested, and one passes on NaN.** Medium, S, T. `--no-sensitivity` and a dirty tree still overwrite `params/`. *Fix:* the gates as one tested function; refuse both.
53. ✅ **Corn can't be rebuilt from an empty `build/`.** Medium, S, ✔. The corn and efficacy fits each need the other's file. *Fix:* write `fit_rows.csv` before θ is needed, which also ends the second pass.
54. ✅ **Nothing checks that the corn and efficacy fits match.** Medium, S, T. They do today. *Fix:* record and compare the hashes at both publishes.
55. ✅ **White mold's file misstates its trials.** Medium, S, republish, ✔. "2019–2024" beside 25 trials that run 2017–2024; a note says 8 programs (15 fitted, 11 published); two checks flag an unpublished program.
56. ✅ **The rules that set a trial's disease pressure are barely tested.** Medium, S, ✔ (no test of the white mold index). Picking the least severe disease passes the tests. The code is right today. *Fix:* three ingest tests.
57. ✅ **Other breaks the tests miss.** Medium for the first, S each, R. Class intervals without θ's uncertainty (white mold's up to 65% narrower); class edges; θ's small-sample factor; the one-sided screen; and more in the quality report. *Built:* a test for each of the quality report's survivors (its finding 6), each seen to fail on the break it is for.
58. ✅ **Gaps in the core's tests.** Low, S, T. Severity scaling together with a random slope (what corn publishes), θ gradients, moderation against limma. *Built:* corn's whole structure and the refit on a changed design (θ's gradients rest on it) against dense formulas; moderation against its published equations, solved independently (limma isn't installed here).
59. ✅ **Trials without a check are dropped by count, not by name.** Low, S, R. *Fix:* list them in `ingest.json`. *Built:* `without_check`; today 2020 MO Knox, 2015 IA Manilla (white mold, yield) and 2025 IL Ewing.
60. ✅ **Unhelpful errors on odd rows** (a zero yield, complete control). Low, S, R. *Built:* the errors name the trial, column or program, and a fit lists the rows it leaves out for want of a θ (`without_theta`). How complete control should be treated is still open; no crop has a case.

## H. The trial summaries

61. **The book doesn't say which trials the calculator uses.** Medium, M, R. White mold: 57 trials in the book, 25 in the fit. **Choice:** mark them, or also summarise the fitted trials alone.
62. **A trial the calculator rejects lifts the book's corn averages.** Medium, S, R. 2025 AL Escambia: the 2025 mean is 6.0% with it, 4.3% without. **Choice:** leave it out of the means, or mark it.
63. **The public book prints internal notes about named trials,** a cooperator's words among them. Low, S, R. No person is named. **Choice.**
64. ✅ **Class descriptions disagree with their tables,** and one sentence misstates what the models use. Low, S, R. *Done;* needs the book's redeploy.

## I. Tooling, docs and code

65. ✅ **`bin/ci` fails on a fresh clone.** Medium, S, R. Missing packages and a test that needs a gitignored workbook; others skip silently. Do before CI on GitHub.
66. ✅ **Four sampler tests take 144 of the suite's 201 seconds.** Low, S, R. *Fix:* a `slow` marker that `bin/ci` still runs. *Built:* plain `pytest` skips them, `bin/ci` runs them beside the rest.
67. ✅ **`pipeline/README.md` gives earlier fits as current.** Low, S, R. Point to `docs/methods.md`. *Done.*
68. ✅ **Very long modules.** Low, L, T. `response.py` (2,305 lines) does five jobs; `corn.py`, `book.py`, `publish.py` and `validate.py` are over 1,500. *Built* ([plan 13](13-module-splits.md)): `publish.py`'s tables and `response.py`'s forms in files of their own; the other three reviewed and left whole.
69. **Unused and duplicated code,** and 10,800 lines of finished exploratory scripts. Low, S, T. Listed in the quality and stat-core reports. *Built* for the code (every number the same); the scripts are records cited in the plans, methods and log. **Choice:** keep them, or tag the commit and delete the finished ones.
70. **A type checker would report about 1,760 errors, nearly all pandas noise.** Low, M, R. Start with `src/` (15). **Choice:** how far.

## Checked and sound

- **The calculation:** rebuilt separately, about 15,600 results over the four crops agree to the published rounding.
- **The mixed model:** a separate dense version matches every crop's coefficients and uncertainties to rounding error; other starting points never beat the published fits.
- **The published Bayesian summaries:** white mold, alfalfa and soybean foliar reproduced by a separately written sampler (corn not refitted this way).
- **The data:** trial means, counts and severities recomputed from the plots match on nearly every row checked; prices agree with their sources. Not checked: the raw-to-clean adapters beyond one case, and label ranges against labels.
- **The approach:** raw means by class support the models; ranking programs by disease control is borne out by the yields.
- **The web app:** displayed numbers equal the API's, and old answers can't overwrite new ones. Not run: axe, contrast.

## Choices for the maintainer

| Items | Choice | Suggested |
| --- | --- | --- |
| 1 | White mold's two trials above DIX 40 in the default class | **Decided:** hold at 40 |
| 4 | Heads Up | **Decided:** both programs removed |
| 5 | Products not labeled for the named disease | **Decided:** flag, and list last |
| 8, 10 | How the two pass/fail tests are judged; amend D36 before the 2026 corn export is opened | **Decided (D47):** a simulated limit for C4, a t limit shared over the classes for calibration |
| 24 | The default class, and an "unsure" option | "Unsure" beside the classes, with the loss if disease stays low |
| 25 | How the headline and ranking are worded | Three groups: pays, about break even, doesn't |
| 26 | Label or tested rates (Q8d) | **Decided:** tested rates (D48) |
| 27, 28 | Cobra's price; the corn price and application cost defaults (Q11) | Cobra **decided** (D48); application cost **decided** (D49); the corn price with Q11 |
| 12 | A year slope for corn | **Decided:** adopted, a random effect (D46) |
| 16, 21 | Alfalfa's θ and Aproach's rates | Fix θ; a note for Aproach |
| 6, 29, 44 | Wording, and notes on phones | Draft, then the maintainer edits |
| 61, 62, 63 | The public book: which trials, the rejected trial, internal notes | Mark used trials; leave Escambia out of means; reword the notes |
| 39, 70 | Compact MCP answers; how far to type-check | Later |

## Suggested order

1. ✅ **Fixes with no parameter change:** 3, 31, 32, 33, 7, 42, 43, 45, and a "read the label" line from 5.
2. ✅ **The safety net:** 51, 52, 53, 54, 56, 65, 36. These come before any republish.
3. ✅ **White mold:** 1, 4, 55, 26, 27.
4. ✅ **Corn, refitted once:** 2, 12, 15, 20; and the label status by disease (5).
5. ✅ **The tests' rules, then the texts that quote them:** 8, 9, 10, 6.
6. The rest by section.
