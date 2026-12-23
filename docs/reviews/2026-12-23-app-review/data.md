# Review: trial data -> model rows, and product costs (`data`)

Scripts: (scratch, not kept) data/ (recompute.py, alf.py, dup2.py, refit.py, cost.py).

## Findings

**1. One corn trial is in the fit twice: 2019_WI_Columbia and 2019_WI_Columbia_2 are the same 96 plots** | severity high | size S (+ corn refit and republish) | confidence: reproduced | `trial-data/data/corn-foliar/raw/upload-tool/2019-2022/19_WI_Foliar.xlsx` and `19_WI_Foliar Rodeo.xlsx`; exported in `pipeline/data/corn-foliar/`; no check in `trial-data/curation/validate.py`
- All 96 plot numbers, reps, treatments and yields (to 13 decimals) are equal; so are planting and harvest dates, hybrid, and the tar spot and gray leaf spot summaries. Only the treatment numbering differs. The copy is already in the pre-edit originals and was in the legacy fit input. It is not in problems.md or questions.md (DI35 and DI49 record the same kind of error for other trials).
- Yield fit: 19 duplicate rows. The real count is 220 trials / 1,710 rows, not 221 / 1,729. REML refit without the copy: intercept 0.86% -> 0.89%, slope 0.685 -> 0.681; expected benefit by class and program rises 0.03 points on average, at most 0.055 (about $0.25 and $0.50/acre at 180 bu x $5). Net figures barely move, but eight programs' trial counts are one too high.
- Efficacy: another 19 duplicate rows. Tar spot is hit hardest: Revytek x tar spot is published (46.7% control, CI 29-60, "3 trials") on 2 real trials, below the file's own `report_min` of 3. Delaro's and Quilt Xcel's "2 trials" of tar spot are this one trial twice (not published on their own, but they inform the pooling). The published Revytek tar-spot theta is used by the calculator when tar spot is chosen.
- Affects: corn users, the efficacy table, every stated corn trial count.
- Fix: drop one copy at the source with a DI entry; ask the trial team whether the "Rodeo" file should hold a different trial; add a cross-trial check (same plot + yield pairs in two trials), refit corn efficacy then yield, republish. My all-pairs scan found no other copy in any crop.
- Maintainer's choice: no, except asking the team.

**2. Cobra's default price rests on three quotes that disagree 3.6-fold** | severity medium | size S | confidence: numbers reproduced; which quotes are right unconfirmed | `pipeline/products.py` `Def("cobra")`; workbook sheet "Product Price Points"
- Quotes: $42.40, $43.14 and $153.70 per gal. The median gives $0.3375/fl oz, $2.70/acre. Two explanations fit the low pair: a generic lactofen (one online listing is about $48/gal), or a per-quart price (x4 = $170 and $173/gal, near the third quote). If the low pair is generic, it breaks the no-proxy rule (D39); if per quart, it is an error like Endura's MW10 quote.
- Topsin was refused a price for exactly this ("3 quotes ... too few and too spread"), so the rule is applied unevenly.
- At $153.70/gal, Cobra @ V4/V5 costs $9.61 instead of $2.70: net $62.50 -> $55.59, chance to break even 0.72 -> 0.69; Cobra fb Domark net $33.18 -> $26.27.
- Affects: white mold users. Fix: ask the source or supplier what the two quotes were for; until then flag the spread in the product's note, or use no default. Maintainer's choice: yes.

**3. More two-pass programs are priced at rates not tested than Q8(d) says** | severity medium | size S | confidence: reproduced | `pipeline/products.py` `PARTS`; `docs/questions.md` Q8(d); D41
- Q8(d) names only the Lucento trials for Xyway. Xyway fb Topguard EQ, the best-supported two-pass program, used 10.5 fl oz of Xyway in 32 of 39 trials and the priced 15.2 in 2. D41 describes a part's rate as "the rate in that crop's trials"; for these it is not.
- At the tested rates (corn and white mold defaults): Xyway fb Topguard EQ $34.97 -> $27.86, net -$16.58 -> about -$9.47; Xyway fb Lucento (8.35, 12 of 13 rows) $41.53 -> $31.17, net -$21.13 -> about -$10.77; fluazinam fb Miravis Neo (12, all 12 rows) $82.46 -> $67.77, net -$18.61 -> about -$3.92. In the other direction, white mold's Miravis Neo @ R3 was tested at 16 in 7 of 9 trials and is priced at 13.7 (the maintainer's recorded choice; $3.98 less).
- The served benefit is from the lower rate and the cost from the higher one, so these programs look worse than what was tested. The rate shown is also not the tested one.
- Fix: price the most-tested rate, or say on the program which rate the trials used. The catalog's one-rate-per-product-within-a-crop check would need to allow it. Maintainer's choice: yes (Q8(d)).

**4. Alfalfa's Aproach pools 6 and 12 fl oz, which differ, and is priced and labelled at 6** | severity low (no alfalfa program pays either way) | size S-M | confidence: reproduced; simple paired comparison | `pipeline/fit/alfalfa.py` `program_of`; `PARTS["alfalfa"]`
- 19 of 52 rows are at 12 fl oz, 3 at 9. In the 19 units with both rates, 12 beat 6 by 3.1 points of yield (naive SE 1.1; only 2 trials, shared checks) and cut defoliation 3.3 points more. At 12 the product costs $20.46, not $10.23. The "6 fl oz/a" result therefore includes a benefit from doubled rates.
- Fix: a rate sensitivity fit, or separate programs; at least a note. Maintainer's choice: yes (D14 pools label rates).

**5. The methods do not say that trials never rated for disease enter as 0% severity** | severity low | size S | confidence: reproduced | `docs/methods.md` 2.2 and 2.3; `trial-data/problems.md` DI34, DI50
- DI50 (the maintainer's rule) fills unrated diseases with 0, including trials with no foliar rating at all (10 corn, 15 soybean foliar). methods.md 2.2 is silent, and DI34 still lists several (2024 OK Payne, 2023 KS Labette, 2022 VA Suffolk) as left out; they are in the fit, with mean gains of +21%, +8% and +13% at "0%" disease. Corn's report has no sensitivity fit for this; soybean foliar's does.
- I ran one, without all 15 corn "none found" trials (113 rows) and the duplicate: intercept 0.89% -> 0.99%, slope 0.681 -> 0.663, benefits by class and program -0.13 to +0.30 points against the published rows. The rule does not drive the results.
- Fix: state the rule, correct DI34, add the sensitivity fit to corn's report. No choice needed.

**6. Trials without a check are dropped with a count but no name** | severity low | size S | confidence: reproduced | `pipeline/ingest.py` `ingest` (the "units without a check" counter)
- 2020_MO_Knox (84 plots with yield), 2015_IA_Manilla (24) and 2025_IL_Ewing (32) never reach trials.csv, and so never appear in a fit's `excluded` table. ingest.json says only "units without a check (unit x measure): 2" (1 for white mold). All three drops are justified and in problems.md, but a new one would pass unnoticed.
- Fix: write the trial ids to ingest.json. No choice needed.

## Checked and sound
- **Ingest arithmetic, whole tables rather than a sample.** My own pandas code reproduces every row. Yield means, plot counts, MSE and df: corn 1,993, white mold 850, soybean foliar 960; severity: 1,973, 726, 969; no differences. Alfalfa: all 409 rows' yield and defoliation means and counts, with insecticides treated as absent (its MSE and RFQ not recomputed). Corn's and soybean foliar's choice of main disease agrees in every trial.
- **Tables:** no duplicate plot ids, orphan harvests or ratings, or treatments missing from the list; `pipeline/data/` equals `trial-data/exports/`.
- **Rating dates and leaves:** the last-rating rule cannot bias corn much: 7 of 217 trials have a dated main rating, 2 have several dates, none ends below 80% of its peak. 215 of 217 use whole-plot ratings; treated and check plots use the same position.
- **"Total foliar" beside a single main disease:** median ratio 1.1 where both exist (85 units). Summing diseases instead would move 11 of 146 other units up one pressure class.
- **Programs and rates:** the rates and timings within each published program match its name and the documented pooling. The exceptions are findings 3 and 4. Extreme responses left in the fit are mostly the recorded ones (2022 IA Marcus, 2022 WI Hancock, 2024 MS Stoneville, 2026 NE Concord).
- **Costs:** the published prices agree with the source workbooks' medians, rates, units and quote counts as I read them, including Endura's per-oz correction, Trivapro's "oz" read as fl oz, Delaro's missing rate, Domark and Heads Up. The source texts are true.
- **Not checked:** the raw-to-clean adapters beyond the 2019 Wisconsin files; label ranges against the labels themselves.
