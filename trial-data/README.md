# CPN trial data

Fungicide trial data for the Crop Protection Network's decision tools: collected from wherever it arrives, brought up to one data template, and exported per crop system for the tools that use it (the ROI calculator first; a trial database later).

This folder is self-contained so it can move out of the ROI repo into its own project once the design settles (e.g. code in its own git repo, data on a shared drive). It has its own `pyproject.toml` and environment, and nothing in it imports from the ROI repo. The only link is the export, copied into the ROI repo's `pipeline/data/`.

## Workflow

```
legacy files / collaborator workbooks
   │  curation/collect.py           copy originals into data/<system>/raw/, with checksums
   ▼
data/<system>/raw/
   │  curation/adapters/…           one per legacy format, run once per source (kept as the record)
   │  (new data: collaborators fill in the template; no adapter needed)
   ▼
data/<system>/clean/<trial>.xlsx    one workbook per trial in the data template, validated
   │  curation/export.py            wide → long, all trials of a system
   ▼
exports/<system>/                   the contract with consumers (CSV + export.json; plus <system>.xlsx, the same tables in one workbook)
   │  copied by the consumer (ROI: bin/import-trial-data)
   ▼
consumer (ROI pipeline, database, …)
```

- **Check against the protocol before writing an adapter.** When new data comes with a treatment protocol, or a protocol already exists for its year, cross-reference every trial's treatments against it (the cooperator's code → the protocol's product, rate and timing) to find substitutions, renumberings, name variants and slips before coding the adapter, and keep the check runnable (soybean foliar: `curation.checks.soybean_foliar_protocol`, report in `docs/soybean-foliar-protocol-check.md`; the classes and the rule in `curation/protocol.py`). The rule (DI55): where a cooperator recorded the protocol's code, a product written there with the protocol product's active ingredients is the protocol's product; other active ingredients are a substitution, kept as written; without a code, as written.
- **Curation** brings data up to the template. Adapters run once; afterwards the clean workbook is the source of truth and is fixed in place (with a provenance entry), not regenerated. Raw files never change.
- **Exports** are generated from the clean workbooks only, and can be rebuilt at any time.
- **Consumers** read exports only, never `data/`. Program names, aggregation to trial means and model fitting belong to them.

**Rebuilding from scratch** (only if a raw file or an adapter changes): `curation.collect`, then the adapters in this order: `corn_upload`, `corn_uniform_2022`, `corn_uniform_2019_2020`, `corn_uniform_2021_2022`, `corn_trial_means` (it skips trials that have plots), `soybean_environments`, `soybean_wm_2009_2016`, `soybean_foliar_uft`, `soybean_foliar_uft_2026`, `alfalfa_upload`; then `curation.export`. In the ROI repo, run `bin/import-trial-data` and then `uv run python -m pipeline.ingest`, and redeploy its trial summaries site (`bin/publish-summaries`: a separate deploy). With `--force`, the adapters overwrite clean workbooks. Once anyone has fixed a clean workbook by hand, stop rerunning the adapter for that source.

## Crop systems

A system is a crop and the pest problem its trials target; each has its own rating protocols and peculiarities, and its own export. Current: `corn-foliar`, `soybean-white-mold`, `soybean-foliar`, `alfalfa-foliar`. A new system is a new folder under `data/` and `exports/`, its protocols in `curation/schema/`, and adapters for its legacy sources.

## Layout

| Path | In git | Contents |
| --- | --- | --- |
| `curation/` | yes | `collect.py`; `schema.py` (the template's definition) with `schema/` (products, aliases, protocols, growth stages, lists); `template.py` (generator); `validate.py` (curated files, those with a Provenance sheet, get warnings for required values the source never had; county and nearest town checked against the Census gazetteers by `places.py`, warnings only); `protocol.py` (a plot's treatment against its protocol code, and the code rule); `adapters/` (one per legacy format); `checks/` (parity with legacy datasets; trials against their protocols); `export.py` (with `export_workbook.py`, the combined workbook) |
| `docs/data-template.md` | yes | The data template: the one-workbook-per-trial format (draft) |
| `problems.md` | yes | Every problem found in the data and the original analyses (DI#, never renumbered): what it affects, what we did, its status |
| `questions.md` | yes | Questions for trial coordinators and cooperators, to send around, each tied to its problem; answered ones kept under Answered |
| `docs/data-inventory.md` | yes | What we hold per system, coverage and curation status |
| `data/` | `manifest.csv`, `README.md` | `<system>/raw/`, `clean/`, `reference/` (legacy derived datasets, for parity checks only), `templates-legacy/`; `costs/` |
| `exports/<system>/` | `export.json` | The tables consumers read |
| `templates/` | yes | Blank Excel templates for collaborators (generated) |

## Exports

`uv run python -m curation.export [SYSTEM ...]` writes one folder per system from the clean workbooks (any workbook with validator errors stops it, and so do two trials that are copies of each other). Tidy tables in CSV (UTF-8, ISO dates, blank for missing, columns by id), keyed so they join without lookups:

| Table | One row per | Key |
| --- | --- | --- |
| `trials.csv` | trial: the Trial sheet's fields, `data_level` (`plots`, or `means` for legacy trials known only from their means) and `source_files` (the raw files the trial was curated from, paths under `data/` as in `data/manifest.csv`, `; `-separated, from its Provenance sheet) | `trial_id` |
| `treatments.csv` | trial × treatment × application × product | `trial_id`, `trt`, `application`, `product` |
| `plots.csv` | plot | `trial_id`, `plot` |
| `harvests.csv` | plot × harvest, a column per harvest measure | `trial_id`, `plot`, `harvest` |
| `ratings.csv` | plot × rating sheet × date × (cut) × subsample × (disease) × measure, long | `trial_id`, `plot`, `rating`, `date`, …, `measure` |
| `trial_means.csv` | trial × treatment × measure, for the `means` trials: mean, plots behind it, the trial's MSE and p-value | `trial_id`, `trt`, `measure` |
| `products.csv`, `ingredients.csv`, `label-rates.csv` | the product list the treatments name (copies of `curation/schema/`) | `product` |
| `export.json` | the export | system, yield basis, template version, export date, a data dictionary (every column's label, type, range and vocabulary; every rating measure), each table's rows and SHA-256, and the SHA-256 of every clean workbook it was built from |
| `<system>.xlsx` | the export, for people | every table above as a sheet (Trials, Treatments, Plots, Harvests, Ratings, Trial means, Products, Ingredients, Label rates), styled as the data template: its column labels in the green header (hover for the column id and description), real numbers and dates; a Readme sheet (the export's date, counts, withheld trials) and a Dictionary sheet. Not in `export.json`'s tables: the CSVs are the contract (`--no-xlsx` skips it) |

Treatment names (`trt_label`) are worded at export: the check is "non-treated" however the workbook spells it ("Untreated", "Nontreated", …; `export.non_treated`, the Crop Protection Network's term); the clean workbooks keep the names as recorded, and notes stay verbatim. Excluded plots stay in the tables with their flag: consumers decide. Whole trials known to be invalid are withheld from the export instead (`export.WITHHELD`, with the reason; `export.json` lists them; their clean workbooks stay): corn NC 2024–26 (DI52); single trials (`export.WITHHELD_TRIALS`), such as a copy of another trial (DI56); and trials whose severity scale curation couldn't establish (Severity scale 'unknown', `export.WITHHOLD_UNKNOWN_SCALE`, DI51). The export is reproducible: unchanged workbooks give byte-identical tables, and the date in `export.json` moves only when a table changes. Only `export.json` is committed, so a diff shows when an export changed.

Consumers record the export's date and checksums with whatever they derive from it (the ROI repo, in each parameter version's provenance).

## Commands

```bash
uv sync                                  # environment (from this folder)
uv run python -m curation.collect        # copy legacy files into data/ (CPN_LEGACY_DIR: the legacy folder, default ../tmp, and its ~ingested/ and ~reference/)
uv run python -m curation.template       # blank Excel templates → templates/<system>.xlsx
uv run python -m curation.validate FILE  # check a trial workbook against the template
uv run python -m curation.adapters.corn_upload   # corn upload-tool workbooks → data/corn-foliar/clean/ (--force to redo)
uv run python -m curation.checks.corn_upload_parity  # clean corn vs the legacy tool's summaries
uv run python -m curation.adapters.corn_uniform_2022  # corn 2022 uniform-trial workbook → data/corn-foliar/clean/
uv run python -m curation.checks.corn_uniform_2022_parity  # vs its compiled sheet and the legacy fit input
uv run python -m curation.adapters.corn_uniform_2019_2020  # corn 2019–20 uniform-trial plot workbooks → data/corn-foliar/clean/ (replaces their means-only workbooks)
uv run python -m curation.checks.corn_uniform_2019_2020_parity  # vs the ANOVA workbook (refitting its mixed model) and the legacy fit
uv run python -m curation.adapters.corn_uniform_2021_2022  # corn 2021 uniform and 2021–22 Xyway plot workbooks → data/corn-foliar/clean/ (replaces their means-only workbooks)
uv run python -m curation.checks.corn_uniform_2021_2022_parity  # vs the compiled sheets, the ANOVA workbook (refitting its model) and the legacy fit
uv run python -m curation.adapters.corn_trial_means  # corn trials without plot data, from the ANOVA means (none since 2026-12-14; run after the plot-level adapters)
uv run python -m curation.checks.corn_trial_means_parity
uv run python -m curation.adapters.alfalfa_upload # alfalfa upload-tool workbooks (full precision; the originals where they correct them) → data/alfalfa-foliar/clean/
uv run python -m curation.checks.alfalfa_upload_parity
uv run python -m curation.checks.alfalfa_originals_parity  # clean alfalfa yields vs the research station's own workbooks
uv run python -m curation.adapters.soybean_environments  # soybean environment files → data/soybean-white-mold/clean/
uv run python -m curation.checks.soybean_environments_parity
uv run python -m curation.adapters.soybean_wm_2009_2016  # soybean white mold 2009–16 compiled dataset → data/soybean-white-mold/clean/ (each trial's white mold columns read per DI53)
uv run python -m curation.checks.soybean_wm_2009_2016_parity  # vs the original analyst's version of the same plots
uv run python -m curation.adapters.soybean_foliar_uft    # soybean foliar 2022–25 uniform trials (one sheet, corrected from the cooperators' workbooks and the 2024–25 templates, DI54) → data/soybean-foliar/clean/ (trial IDs: write only those)
uv run python -m curation.adapters.soybean_foliar_uft_2026  # soybean foliar 2026 uniform trials (a sheet per trial) → data/soybean-foliar/clean/ (trial IDs: write only those)
uv run python -m curation.checks.soybean_foliar_protocol  # every 2024–26 plot's code against its year's protocol, and the cooperators' codes against the compiled sheet → docs/soybean-foliar-protocol-check.md (DI55)
uv run python -m curation.export         # clean workbooks → exports/<system>/: CSVs, export.json, <system>.xlsx (--no-xlsx skips it); then, in the ROI repo, bin/import-trial-data
uv run pytest                            # tests
uv run ruff format . && uv run ruff check --fix .
```

## Rules

- **Nothing lost.** Raw files stay byte for byte; clean workbooks record every change in `provenance` and keep unmapped source columns in `source_extras`.
- **Missing is blank, never 0.**
- **Names.** Data files may name cooperators; files in git do not (legacy paths that carry names live only in the gitignored `data/sources.csv`). Refer to people by role in code and docs.
- **Windows and shared drives** (for later): keep the git checkout and `.venv` outside synced folders, point the scripts at the data folder, skip Excel's `~$` lock files, keep paths short.
