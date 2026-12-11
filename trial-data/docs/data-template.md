# Data template (draft for review)

The format every trial reaches before analysis: what collaborators fill in, what curation adapters write for legacy data, and what the exports are built from. One workbook per trial; one design for all crops, with crop-specific lists of ratings and harvest measures. It replaces the legacy upload tool's template. Status: **draft**, not yet generated or enforced.

## Principles

- **One trial per workbook.** A trial is one site-year experiment with one randomisation. Alfalfa cuts are harvests within a trial; corn hybrids or soybean varieties are a column on the plot, or separate trials when they were separate experiments.
- **Say each thing once.** Trial details on the trial sheet, a treatment's products on the treatment sheet, each plot's design on the plot sheet; measurements refer to them by plot and treatment number.
- **As recorded, not as analysed.** Products, rates and growth stages as applied; disease as rated (incidence, severity, index, per plant or leaf where it was rated that way). Program names, aggregation and derived indices belong to the analysis (the consumers of the exports).
- **Wide for people, long for code.** Sheets are laid out the way data is entered (Excel, by collaborators). Clean files keep that layout; tidy long tables are generated from them by code: the export (`../README.md`).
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

### Rating sheets (wide, one sheet per rating protocol)

People enter ratings the way they take them: one sheet per disease or measure, one row per plot (or plot × plant where subsamples are rated), one column per value taken, as in the 2025 Iowa ratings workbook. The clean file keeps this layout; the long form (one row per value) is produced by code (the data project's export), never typed.

Every rating sheet starts with the same identifying columns, then the protocol's value columns:

| Column | Notes |
| --- | --- |
| `plot` | |
| `date`, `growth_stage` | When rated; a second rating date is more rows, not more columns |
| `harvest` | Alfalfa only: the cut the rating belongs to |
| `subsample` | Plant or sub-plot number; blank when the row is a plot-level value |
| *value columns* | Fixed by the protocol, each with its unit in the header row's note |
| `notes` | |

Standard protocols (each a sheet the generator adds for the crop; a trial includes the ones it rated):

- corn foliar disease, one sheet per disease (`tar_spot`, `gls`, `nclb`, `southern_rust`, …): value columns per leaf position `ear-2` … `ear+2`, % severity; or a single `ear_leaf` / `whole_plot` column when only that was rated.
- corn ear rots: `fusarium_pct`, `diplodia_pct`; mycotoxins: `don_ppm`, `fumonisin_ppm`, …
- soybean white mold: `plants_rated` and the counts per severity class `class_0` … `class_3`, or, where only summaries were recorded, `incidence_pct`, `severity_0_3`, `index`. Incidence, severity and index are derived from the counts by code when the counts exist.
- alfalfa: `disease`, `severity_pct`, `defoliation_pct` (one sheet per disease rated).

The protocol list (`curation/schema/protocols.csv`) carries each column's unit, valid range and method, so a new protocol is a new row there, not a code change.

### `provenance` (curation only)

One row per step: `date`, `step` (collected, adapted, corrected, validated), `source` (data path and SHA-256 from `data/manifest.csv`), `tool` (adapter and version), `description` (what changed and why: renames, unit conversions, plots excluded, values corrected after checking with the cooperator).

### `source_extras` (curation only)

Source columns the template has no place for, keyed by plot, verbatim. Nothing in a raw file is dropped silently.

## Reference lists (committed, in `curation/schema/`)

- `products.csv`: product, type (fungicide, insecticide, adjuvant), active ingredients, FRAC groups, and known aliases from the legacy data (`Headline_AMP`, `TopguardEQ_Lucento`, `Aproach Prima/Induce` …).
- `protocols.csv`, `harvest-measures.csv`: per crop, the rating sheets and their value columns, harvest measures; unit, valid range, method.
- `growth-stages.csv`: per crop.

The blank templates (dropdowns, column notes, the readme) and the validator are generated from these and the sheet definitions, so they never disagree.

## What changes from the legacy upload template

| Legacy | Here |
| --- | --- |
| One sheet, trial details repeated on every row | `trial` sheet once |
| One fungicide, rate and timing per row | `treatments`: any number of applications and tank-mix partners |
| Primary / secondary disease severity columns | A sheet per disease rated: any number of dates, subsamples and leaf positions |
| `NA` text for missing, 0 for "no insecticide" | Blank for missing; the check is a treatment, not a 0 rate |
| No rating date or growth stage | Both required |
| Free-text product names | Dropdown from the product list |

## Decided

- Wide entry sheets, kept in the clean files; long form only from code (2026-12-11).
- Collaborators use Excel: the generator writes `.xlsx` with data validation and dropdowns (2026-12-11).

## Open points

1. Corn trial means without plots (DI1): kept out of the plot-level clean workbooks, curated into `data/corn-foliar/trial-means/`, and exported as a separate `trial_means` table. Its exact columns are to be settled with the export.
