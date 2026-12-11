# data/

Trial data and cost surveys for the ROI models. Everything here except this file and `manifest.csv` is gitignored and backed up outside git.

- `manifest.csv`: every file, with its size and SHA-256. Check a restored copy against it.
- `<crop>/raw/`: originals, untouched. `<crop>/clean/`: one workbook per trial in the data template. `<crop>/reference/`: legacy derived datasets, for parity checks only.

Written by `uv run python -m curation.collect` (raw) and the curation adapters (clean). See `docs/data-inventory.md`.
