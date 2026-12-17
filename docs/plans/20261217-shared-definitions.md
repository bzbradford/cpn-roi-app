# Shared definitions: the soybean foliar thesis analysis and the calculator (draft, 2026-12-17)

**For:** the authors of the soybean foliar statistics plan (a trial coordinator and a graduate student), from the calculator's maintainer.

**Status:** a draft to agree. Nothing here is decided until both sides sign below (D35).

## Why write this down

The thesis chapter, the paper and the calculator will all report numbers from the same trials. They can use different methods; section 8 of the review (`docs/plans/20261217-statistics-plan-review.md`) explains why. What they must not differ on, without saying so, is *what they are about*:
- which rows;
- which disease measure;
- which classes;
- which scale.

Extension staff will quote whichever number is printed. Reviewers will ask why CPN's tool doesn't match its own paper. Each item below says what we propose, what the alternative is, and what it changes.

## 1. The data: one export, named by its checksum

**Proposed.** Both analyses read the curated `soybean-foliar` export of the trial-data project. Every result names the export it used:
- its date (`export.json` `exported`);
- the SHA-256 of `trials.csv` and `plots.csv`.

When the export is updated, both analyses move to the new one or say they did not.

**Today's export** (2026-12-16; 101 trials, 2022–2026):

| Table | Rows | SHA-256 (first 16) |
| --- | --- | --- |
| `trials.csv` | 101 | `86a80dacd56d9c92` |
| `plots.csv` | 4526 | `44bfb8d28a4aef07` |
| `ratings.csv` | 32930 | `8bd53fcf73924d6b` |
| `treatments.csv` | 1227 | `6250273a1220382d` |

This export includes the corrections made from the cooperators' workbooks (trial-data DI54). Two trials are withheld until the team answers F15 and F16: 2023 MS Stoneville and 2024 LA Winnsboro.

The plan's Appendix A ran on its own copy, "with reps as entered (not yet corrected)". That copy is one reason its numbers differ from ours (review §4.1).

## 2. Which trials and rows

**Proposed, as the calculator does now (D21):**
- **Negative-control screen.** A treatment whose products are all additives or foliar nutrients should yield about what the check does. A trial where they differ by more than 3 SE is left out whole.
- **Publishing minimum.** A program is published with at least 5 trials and 2 years; under 10 trials it is flagged thin.
- **Missing is not zero.** A disease the team scouted for and did not find counts as 0 (trial-data DI50: the teams record only what they find). A disease never rated is missing, not 0.

**New, needed under either disease measure: trials dominated by a disease outside the measure.**
- 2025 AL Tallassee had +134% under soybean rust (8% in the check) and no frogeye or Septoria.
- Under the plan's FLS + SBS measure it sits at zero pressure. That alone raises the plan's α from about 2.1% to 2.5% (review §5.8).
- *Proposed rule:* a trial whose highest untreated severity is a disease outside the measure, at 5% or more, is set aside from the fit and reported in a sensitivity fit. Under the main-disease measure (section 3) the rule never fires, because rust *is* that trial's main disease.
- The cut-off (5%) is a proposal. Fix it before anyone looks at what it removes.

**The odd trials (DI46)** go through these rules, not by hand.

## 3. The disease measure

| | Main disease (calculator's proposal) | FLS + SBS (the plan's) |
| --- | --- | --- |
| Definition | The disease with the highest untreated severity in the trial, its last rating | Frogeye leaf spot plus Septoria brown spot severity |
| Slope (ours, 2022–2026) | 0.292 ± 0.072 | 0.213 |
| Intercept α | 2.08 ± 0.66% | 2.17 ± 0.62% (2.48% in the plan's 2022–25 setting) |
| Needs | the severity scales settled (F6) | a rule for other diseases (section 2) |

**Proposed:** main disease as the measure, FLS + SBS reported as a sensitivity. This choice alone moves α by about 0.4 points, so both analyses state which one they use.

**What would change it:** the trial teams' answers on rating scales (F6), and whether the calculator asks growers for "the main disease" or for frogeye and Septoria by name.

## 4. Pressure classes

The calculator shows a few named pressure classes and takes a continuous severity in the API (D16). Soybean foliar's classes are not set yet (Q6, Q17).

**Proposed:** agree the cut points before either side fits with them. A starting point is corn's: under 1%, 1–5%, 5–20% and 20% or more untreated severity of the measure in section 3. Merge classes with too few trials before fitting, not after seeing the fit.

## 5. θ's scale

θ is the fraction of disease left on treated plots. It can be estimated two ways:
- a log-ratio model gives the **typical (median) trial's** θ;
- a ratio of sums sits nearer the **mean**.

In our data they differ by 0.1–0.2, and the yield slope compensates (review §4.1, *Scale*).

**Proposed:** each analysis states its scale, and the yield model uses θ on the same scale it was fitted with. The plan's Monte Carlo uses a log-ratio θ as the *mean* of a beta distribution, which mixes the two (review §5.3). We made the same mistake once, in corn's "other" share (D27).

## 6. The response scale

Two scales are in play:
- the calculator uses the **proportional benefit**, Y_t / Y_c − 1;
- the plan uses the **log response ratio**, ln(Y_t / Y_c).

The log scale is a live candidate for the calculator too (review §4.5): it wins most trials in every crop, and clears 2 SE in white mold. We are running the leave-one-year-out comparison now (D35, work package 6).

**Proposed, whichever scale is used:**
- An *expected* gain on the log scale is the lognormal mean, e^{η + v/2} − 1, where v is the coefficients' variance plus the field variance.
- e^{B} − 1 is the median gain. Label it as such.

At the calculator's defaults the median is low by up to $1.54/acre for corn and $6.98/acre for white mold.

## 7. Grower-facing numbers

**Proposed.**
- A number meant for growers (an expected return, a chance to break even, a "pays at X% severity") comes from the calculator, cited with its parameter version.
- If the thesis or paper prints such a number from its own model, it is labelled as a different estimand, with a reconciliation table on the same rows:

| Parameter | Thesis (REML + CR2, its structure) | Calculator (posterior, design rule) | Same rows and export? | Why they differ |
| --- | --- | --- | --- | --- |
| α (intercept, % benefit) | | | | |
| β (per point of disease prevented) | | | | |
| θ per program (state the scale) | | | | |
| Field SD at the median severity | | | | |
| Chance to break even, one program, default costs | | | | |

Point estimates of α, β and θ should agree closely on the same rows. The spread will differ, because the calculator serves probabilities and so carries the uncertainty REML puts at a boundary (review §5.4).

## Already agreed

These need no further work (review §5):
- **Year:** it enters our model at 0 on these data and changes nothing; the thesis may leave it out.
- **The closed form** for the break-even chance, with the bootstrap as an optional comparison.
- **Leave-one-year-out coverage by class** as the check of the predictive spread.
- **Keeping the disease relationship**, not a pressure-free model.

## Sign-off

| Item | Agreed (yes / with changes) | Notes |
| --- | --- | --- |
| 1. Export by checksum | | |
| 2. Screening rules, the outside-disease rule and its cut-off | | |
| 3. Disease measure | | |
| 4. Pressure-class cut points | | |
| 5. θ's scale stated, never mixed | | |
| 6. The log-scale mean, the median labelled | | |
| 7. Grower-facing numbers and the reconciliation table | | |

Signed by the trial coordinator, the graduate student and the maintainer, with dates.
