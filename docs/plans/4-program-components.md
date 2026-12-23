# 4. Programs as components: ingredients and timing in the trial summaries (2026-12-16)

**Status:** done (2026-12-16): all four crops in the book, reviewed by the maintainer; recorded as D33, the
method in `docs/methods.md` §11, the modules in `pipeline/README.md`.

## Why

The trial summaries group comparisons by program: the products with their timings (soybean) or the products
alone (corn). Every permutation of product, rate, timing and protocol (at planting, one or two foliar sprays,
drop nozzles) is a program of its own, so most have too few trials to say anything: in the white mold chapter,
263 programs have fewer than 5 trials and only appear in a list. Yet a program is made of a few components
that recur across programs: its fungicides' active ingredients and their FRAC groups (a QoI, a DMI, an SDHI …),
the growth stage of each application, the application method, non-fungicide products (lactofen, biologicals).
Looking at those components lets every comparison count, thin programs included.

This is descriptive, for the summaries' own sake. It feeds nothing in the calculator, whose programs are
grouped by the fits' rules (D14).

## A. The thin programs

The list of programs with fewer than `MIN_TRIALS` trials becomes a collapsed panel (a Quarto callout, closed by
default) holding a table: program, its FRAC groups, trials, comparisons, median benefit. Sorted by FRAC
composition, then trials, so the same chemistry at another rate or timing sits together.

## B. The component model

**Coding** (`pipeline/summaries/components.py`, shared; per crop only the growth-stage classes and which
methods count as components): each comparison's program is parsed into its applications (` fb `) and each
application's products (` + `). Components, each an indicator (1 if any application has it):

- a FRAC group, from the product list's ingredients (`ingredients.csv`), whatever the product's type;
- a fungicide without known ingredients (experimental codes, unidentified products);
- a non-fungicide product type (herbicide, insecticide, nutrient or other; adjuvants are ignored);
- an application at a growth-stage class (soybean: planting, vegetative, R1, R2, R3, R4 or later, not recorded);
- an application method that changes what reaches the canopy (drop nozzle, 360 Undercover);
- more than one spray timing (beyond the sum of the timings' own effects: whether a second spray adds less
  than it does alone).

Rates are not components (they vary within products and the summaries pool them already). Components found in
fewer than `MIN_TRIALS` trials are left out of the model (their rows stay in, their effect in the program's).

**Model:** the observed benefit (% of the untreated check, as everywhere in the summaries) on the components,
by REML with `pipeline.fit.lmm` (checked against lme4):

    benefit_ij = β0 + Σ_k β_k x_k(program) + u_program + v_unit + ε_ij

- `v_unit`, the untreated check's random intercept: comparisons against one check share its noise and its
  trial's overall response, so components are compared mostly within trials (a good site or season isn't
  credited to whatever was sprayed there);
- `u_program`, the program's random intercept: what the components don't explain about a program (its rate,
  its formulation), so comparisons of one program aren't counted as independent evidence about its components;
- β_k: the added benefit (percentage points of the untreated yield) of a program having component k, the
  others held equal. Its 95% interval is β ± t·SE from REML's covariance of β (a Wald interval, conditional on
  the variance components).

**What it says and doesn't.** The trials aren't factorial experiments: products come as premixes (a QoI with
a DMI), some products appear only in some years or protocols, and timing goes with product (Endura at R1).
Components that can't be told apart in the data (aliased: the design matrix is rank-deficient) are named, not
estimated. Effects are averages over the trials a component appears in; a component tested mostly in trials
without disease shows little. So the fit is repeated on trials with disease (untreated severity at or above
the second pressure cut), and the chapter shows both. Also reported: the between-program SD with and without
the components (how much of the differences between programs they account for).

**Not done:** ingredient × timing interactions beyond the one above (too few trials per cell); rates; selecting
components by p-value.

## Per crop (one agent each, after white mold)

- **Soybean white mold:** the most permutations: many ingredients, R1 vs R3, one or two sprays, seed
  treatments and lactofen. First.
- **Corn:** QoI, DMI and SDHI combinations; V-stage vs VT/R1 vs R2–R3; Xyway at planting (in-furrow, 2x2).
- **Soybean foliar:** one protocol (one spray at R3) in most trials: chemistry only, likely a clean comparison.
- **Alfalfa:** few programs, sprays before each cut: probably too little to separate; say so if so.

Each agent: the crop's stage classes and methods, the run, a read of the results against the raw data (does a
component's effect agree with the programs that carry it?), and a short write-up in this file.

## Data

The 2009–16 white mold products added on 2026-12-16 had no ingredients in the product list: added from the
original analyst's coding recorded in each product's notes (drafts, concentrations blank; `trial-data`
`curation/schema/ingredients.csv`), and Badge SC's copper. Still without: Puroxi (unidentified), Maxentis and
Zorina (2026, unidentified), and the names kept as written (Echo, Equus, …; DI43).

## Results

**Soybean white mold** (2026-12-16; 850 comparisons, 57 trials; with disease, white mold index 10 or more on
the untreated plots: 550, 32). Timing reference: one spray at R1. The parts account for 73% of the variance
between programs (program SD 3.6 → 1.9 percentage points of the untreated yield). Intervals clear of zero in
both fits:

| Part | All trials | With disease |
| --- | --- | --- |
| SDHI (boscalid, fluopyram …) | +3.8 (1.6 to 6.1) | +5.3 (2.0 to 8.7) |
| DMI (triazole) | −3.1 (−5.1 to −1.0) | −3.9 (−6.9 to −1.0) |
| sprays at R1 and R3, vs one at R1 | +4.7 (2.3 to 7.0) | +7.0 (3.6 to 10.4) |

QoI, MBC, fluazinam and lactofen: intervals across zero. Raw check: within-trial relative benefit (each
comparison minus its check's mean) agrees in sign: with an SDHI +2.4 points against −1.2 without, with a DMI
−1.5 against +0.8, two timings +2.3 against −1.0. The DMI's negative effect is relative (programs with a DMI
gained less than otherwise similar programs, e.g. Domark or Proline alone against Endura), not a yield loss.
Not estimated (under 5 trials): copper, chlorothalonil, BM02 biologicals, insecticides. Reviewed by the
maintainer (2026-12-16).

**Corn** (`summaries/coding_corn.py`; 1,993 comparisons, 234 trials; with disease, untreated foliar severity 5%
or more: 1,079, 131). Timing classes: at planting, V5–V8 (with the herbicide pass), V9–V15 (pre-tassel), VT–R1
(VT, VT/R1 and R1: the protocols' three labels for one window; split, they don't differ), R2, R3 or later;
placement beside the row at planting (2x2, 2x0) a component against in-furrow. Reference: one spray at VT–R1.
The parts account for 50% of the variance between programs, but corn's programs differ little (program SD
0.73 → 0.52 points of the untreated yield). No part is clear of zero in both fits. Chemistry agrees with
within-trial pairs: QoI +0.9 (0.0 to 1.8; with disease +1.4), DMI +0.9 (+1.7), SDHI +0.4 (+0.6), intervals
across zero; raw paired differences: a QoI with a DMI beats a DMI alone by 1.2 and a QoI alone by 0.7. Every
trial tested a DMI, so its effect is a second mode of action next to a QoI. Timing: one spray at R3 or later
−1.2 (−2.1 to −0.3; with disease −1.2, −2.6 to 0.2), driven by Veltyma and Trivapro; V9–V15 −0.8 (with disease
−1.8, −3.4 to −0.2); at planting (Xyway) −1.4 and −2.0 (across zero), and in-furrow before a VT–R1 spray didn't
beat the spray alone (raw +3.6 against +4.4, 51 checks). Beside the row −2.1 (−4.9 to 0.8), two trials. A trial
intercept beside the check's (5 trials have two checks) changes nothing.

**Soybean foliar** (`summaries/coding_soybean_foliar.py`; 966 comparisons, 99 trials; with disease, the main
disease 5 or more on the untreated plots as recorded: 402, 41). Timing: R4 and R5 one class (the R4 sprays are
R5 programs sprayed early); reference one spray at R3 (the protocol). Names kept as written: Echo and Equus
chlorothalonil (DI43, DI54), Badge copper, OxiDate a fungicide without a FRAC group; Fortuna 75 WDG, Revylok,
SYG-1001, Maxentis and Zorina unidentified. The programs differ no more than the comparisons' noise: the
between-program SD is zero with or without the parts. Chlorothalonil +4.1 (0.2 to 7.9; with disease +3.6,
across zero) is the Echo + Folicur + Topsin M mix against Topsin M alone (raw within-trial +1.5 against −1.8;
about +3 without checks under 25 bu/A). The peroxide (OxiDate, 8 trials) +7.9 (1.2 to 14.5) and +10.4 (0.9 to
20.0) and the unidentified fungicides +4.3 rest on low-yield trials: without the two 2025–26 Tallassee, Alabama
trials (untreated about 20 bu/A) OxiDate is −2.8 (−9.0 to 3.4). The chapter says so. DMI, SDHI, QoI, MBC,
copper and the late or second spray: within ±2.7 points, intervals across zero. The 2022–24 and 2025–26 trials
tested different products, so each part is compared within its own years; the disease cut pools diseases and
rating scales (DI44, DI51): rough.

**Alfalfa** (`summaries/coding_alfalfa.py`; 388 comparisons, 26 trials; with disease, untreated defoliation 5%
or more: 114, 11). A comparison is one cut, coded on the spray before that cut (`Coding.applications`): its
FRAC groups and the cut; earlier sprays not counted (15 comparisons in 5 trials could tell them apart). The 21
comparisons without a spray before their cut drop out. Reference: the spray before cut 2. The parts account
for 55% of the variance between programs (SD 2.5 → 1.7; 14 program groups: rough). QoI +4.4 (1.5 to 7.3) and
+5.9 with disease (0.5 to 11.4), relative to programs with neither QoI nor SDHI (biologicals, copper,
experimental codes); raw: QoI only − neither +6.4 (4 trials), QoI + SDHI − SDHI only +3.5 (3). SDHI +2.3 (−0.5
to 5.2), +2.1: one premix (Priaxor − Headline +5.3 against the same checks, 7 trials; Aproach + Fontelis −
Aproach +0.3, 4). Cuts 3 and 4 −5.2 and −6.9 against cut 2 (across zero), as untreated defoliation falls, but
the cut also counts the sprays before it. Not estimated: biologicals, copper, experimental codes; with disease
cut 3 (its 26 comparisons dropped). Robust to a trial or harvest-event intercept (D32) and to leaving out the
strip studies. 22 of 26 trials at Arlington: a picture of QoI against the rest, not a separation of
ingredients.

**Shared-code changes from the three crops:** `Coding.names` (products kept as written), `Coding.applications`
(which sprays count for a row), `Coding.pattern_label`; rows timed only at classes left out for too few trials
are dropped (they would otherwise count as the reference) and the count reported; the variance-explained
sentence reads "no variance between programs" when the null model's program SD is under 0.1 (soybean foliar).
Crop-specific wording in `book.COMPONENT_TEXT`.
