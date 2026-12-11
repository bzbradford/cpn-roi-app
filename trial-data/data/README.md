# data/

Trial data and cost surveys. Everything here except this file and `manifest.csv` is gitignored and backed up outside git.

- `manifest.csv`: every file, with its size and SHA-256. Check a restored copy against it.
- `<system>/raw/`: originals, untouched. `<system>/clean/`: one workbook per trial in the data template. `<system>/reference/`: legacy derived datasets, for parity checks only. `costs/`: cost surveys.
- `sources.csv`: the legacy path of each file (names of people included, so not in git).

Written by `uv run python -m curation.collect` (raw) and the curation adapters (clean). See `../README.md` and `../docs/data-inventory.md`.
