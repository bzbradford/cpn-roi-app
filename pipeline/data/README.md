# pipeline/data/

The ROI pipeline's input: per-system exports from `../cpn-trial-data/` (its `README.md`, "Exports"), copied here, one folder per system. Gitignored except this file. The pipeline reads only this folder, never `../cpn-trial-data/data/`; each parameter version records the `export.json` date and checksums it was fitted from. Update it with `bin/import-trial-data` (all systems, or name them; `--from DIR` or `$CPN_TRIAL_EXPORTS` when the exports live elsewhere): it checks every table against `export.json` and replaces a system's folder whole.
