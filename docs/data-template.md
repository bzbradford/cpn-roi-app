# Data template (draft for review)

The format every trial reaches before analysis: what collaborators fill in, what curation adapters write for legacy data, and what the pipeline reads. One workbook per trial; one design for all crops, with crop-specific lists of ratings and harvest measures. It replaces the legacy upload tool's template (D13). Status: **draft**, not yet generated or enforced.

## Principles

- **One trial per workbook.** A trial is one site-year experiment with one randomisation. Alfalfa cuts are harvests within a trial; corn hybrids or soybean varieties are a column on the plot, or separate trials when they were separate experiments.
- **Say each thing once.** Trial details on the trial sheet, a treatment's products on the treatment sheet, each plot's design on the plot sheet; measurements refer to them by plot and treatment number.
- **As recorded, not as analysed.** Products, rates and growth stages as applied; disease as rated (incidence, severity, index, per plant or leaf where it was rated that way). Program names, aggregation and derived indices belong to the pipeline.
- **Missing is blank.** Never 0, never `NA` text, never `.`. A 0 is a measurement of zero.
- **Units in the column, not in the cell.** Each measured column has a fixed unit; the validator rejects text in numeric columns.
- **Nothing lost.** Curated files carry a `provenance` sheet and keep any unmapped source columns in `source_extras`.

## Sheets

### `readme`

How to fill it in, the template version, and a contact. Not read by the pipeline.

### `trial` (one row, laid out vertically as field / value / notes)

| Field | Required | Notes |
| --- | --- | --- |
| `template_version` | yes | Filled by the template |
| `trial_id` | yes | `<year>_<state>_<site>[_<n>]`, e.g. `2025_IA_SERF`; also the file name |
| `crop` | yes | corn, soybean, alfalfa |
| `year`, `state`, `county`, `location` | yes | State as two-letter code (provinces too: ON) |
| `site` | yes | Station or farm name, as the cooperator calls it |
| `latitude`, `longitude` | recommended | Decimal degrees |
| `organization`, `contact`, `contact_email` | yes | Kept in the data, never in the repo |
| `trial_type` | yes | uniform, coordinated (e.g. a product program), independent |
| `design`, `reps` | yes | RCBD by default |
| `plot_length_ft`, `plot_width_ft`, `rows_per_plot`, `row_spacing_in`, `harvested_rows` | recommended | |
| `planting_date`, `seeding_rate` | yes / recommended | |
| `hybrid_variety` | yes, unless it varies by plot | |
| `previous_crop`, `tillage`, `residue` | recommended | residue: high / low |
| `irrigated`, `inoculated`, `inoculum` | yes / yes / if inoculated | |
| `soil_type`, `notes` | optional | Weather events, lodging, hail, anything that affects interpretation |

### `treatments` (one row per treatment × application × product)

| Column | Notes |
| --- | --- |
| `trt` | Treatment number as in the protocol |
| `trt_label` | The protocol's name for the treatment, free text |
| `application` | 1, 2, 3 … in order of application; blank for the untreated check |
| `product` | From the product list (dropdown); `Nontreated` for the check; adjuvants and tank-mix partners each get their own row under the same application |
| `rate`, `rate_unit` | Unit from a list: fl oz/a, oz/a, pt/a, qt/a, lb/a, % v/v |
| `growth_stage` | From the crop's stage list (corn V5, VT, R1 …; soybean R1, R3 …; alfalfa days before harvest) |
| `application_date` | |
| `method` | ground, aerial, chemigation |

A program like "Cobra V5 fb Endura R1 + NIS" is three rows: Cobra (application 1), Endura and NIS (application 2).

### `plots` (one row per plot)

`plot`, `rep`, `trt`, and `hybrid_variety` only when it varies by plot. `excluded` and `exclusion_reason` mark plots the cooperator considers invalid (kept, not deleted).

### `harvests` (one row per plot × harvest)

`plot`, `harvest` (1 for grain crops; the cut number for alfalfa), `harvest_date`, then the crop's measures:

- corn: `yield_bu_a` (at 15.5% moisture), `moisture_pct`, `test_weight_lb_bu`
- soybean: `yield_bu_a` (at 13%), `moisture_pct`, `sclerotia_lb_a`
- alfalfa: `dm_yield_t_a`, `rfq`, `rfv`, `days_since_last_harvest`

### `ratings` (one row per plot × rating × subsample)

| Column | Notes |
| --- | --- |
| `plot` | |
| `rating` | From the crop's rating list: e.g. corn `tar_spot_severity_pct`, `gls_severity_pct`, `nclb_severity_pct`, `southern_rust_severity_pct`, `total_foliar_severity_pct`, `don_ppm`; soybean `wm_incidence_pct`, `wm_severity_0_3`, `wm_index`; alfalfa `disease_severity_pct`, `defoliation_pct` |
| `date`, `growth_stage` | When rated |
| `harvest` | Alfalfa: the cut the rating belongs to |
| `leaf` | Where rated: `ear`, `ear-1`, `E+2` …; blank for whole plot |
| `subsample` | Plant or sub-plot number; blank for a plot-level value |
| `value` | Numeric |

The rating list carries each rating's unit, range and method (e.g. white mold severity 0–3 scale, index = DS/3 × DI). Long format holds every protocol (5 plants × 5 leaves, or one plot mean) without new columns.

**Entry sheets.** Long format is tedious to type. The template generator can add wide entry sheets for a protocol (like the 2025 Iowa ratings workbook: one sheet per disease, plants down, leaf positions across); curation melts them into `ratings`. Clean files hold `ratings` only.

### `provenance` (curation only)

One row per step: `date`, `step` (collected, adapted, corrected, validated), `source` (data path and SHA-256 from `data/manifest.csv`), `tool` (adapter and version), `description` (what changed and why: renames, unit conversions, plots excluded, values corrected after checking with the cooperator).

### `source_extras` (curation only)

Source columns the template has no place for, keyed by plot, verbatim. Nothing in a raw file is dropped silently.

## Reference lists (committed, in `curation/schema/`)

- `products.csv`: product, type (fungicide, insecticide, adjuvant), active ingredients, FRAC groups, and known aliases from the legacy data (`Headline_AMP`, `TopguardEQ_Lucento`, `Aproach Prima/Induce` …).
- `ratings.csv`, `harvest-measures.csv`: per crop, id, label, unit, valid range, method.
- `growth-stages.csv`: per crop.

The blank templates (dropdowns, column notes, the readme) and the validator are generated from these and the sheet definitions, so they never disagree.

## What changes from the legacy upload template

| Legacy | Here |
| --- | --- |
| One sheet, trial details repeated on every row | `trial` sheet once |
| One fungicide, rate and timing per row | `treatments`: any number of applications and tank-mix partners |
| Primary / secondary disease severity columns | `ratings`: any number of diseases, dates and subsamples |
| `NA` text for missing, 0 for "no insecticide" | Blank for missing; the check is a treatment, not a 0 rate |
| No rating date or growth stage | Both required |
| Free-text product names | Dropdown from the product list |

## Open points

1. Per-disease wide entry sheets: generate them for each crop's standard protocol, or only on request?
2. Corn trial means without plots (DI1): stored as a separate `treatment_means` sheet in the trial's workbook, or kept out of `clean/` altogether and patched in by the pipeline? Current plan: the latter.
3. Do collaborators fill the template in Excel (sent by email) or Google Sheets? The generator should produce whatever they use; data validation works in both.
