# 13. Splitting the long modules

**Status:** done 2026-12-24 (item 68 of [plan 12](12-app-review.md)): steps 1, 2 and 6, as suggested (the maintainer). White mold's, soybean foliar's and alfalfa's fits came out byte-identical with the old and the new code. Steps 3–5 weren't taken: worth it only if the adoption rules or the calibration are worked on.

A pure refactor: no number, message, output file or command changes. Length alone is not a reason to split.

| Module | Lines | Split? | Why |
| --- | --- | --- | --- |
| `fit/response.py` | 2,294 | **Yes** | Five separable jobs, whose dependencies form layers with no cycle |
| `publish.py` | 1,777 | **Its tables only** | About 370 lines are tables and wording; the rest is one job |
| `fit/corn.py` | 2,082 | No | The size is `run` and `_sections`, joined by `_sections(locals())`; moving text out fixes neither, and corn would stop matching the other crops' modules |
| `validate.py` | 1,779 | No | Long but coherent: small functions, in order |
| `summaries/book.py` | 1,760 | No | Nearly all one class, whose sections share its state |

## Choice

**Suggested: steps 1, 2 and 6.** `publish.py` becomes logic only, and `response.py` drops to about 1,800 lines with its most reused part separate. Steps 3–5 are worth it if the adoption rules or the calibration are to be worked on soon.

## Steps, one commit each

New files sit beside the old ones (`pipeline/fit/response_*.py`), each importing only the ones above it.

1. **`pipeline/publish_tables.py`** (about 370 lines): ids and names, notes and references, the severity inputs and defaults. Functions, thresholds, `PublishError`, `git_commit` and `BUILD` stay.
2. **`response_forms.py`** (500): `Form` and its builders, transforms, the step and knot fits, `Api`, `fit_curve`, the realism specification.
3. **`response_materiality.py`** (260): the materiality rule and its economics.
4. **`response_scores.py`** (400): leave-trial-out, calibration, plausibility.
5. **`response_adoption.py`** (450): the tiered rule, `Test`, the moderators. `response.py` keeps selection, the pressure classes and `study` (700).
6. **Docs:** `pipeline/README.md`'s module rows, the terminology test's file list, item 68.

**Old names are re-exported** (in `__all__`, or `ruff --fix` deletes them), not the importers changed: about 65 `response.X` names are in use, published parameter files quote `response.CALIBRATION_RULE`, and the exploratory scripts are records.

## What could break without an error

- **A path:** `response.published_econ` finds `params/` by its file's depth, so no `response/` package; one level deeper it would find nothing and return `None`.
- **Patching a re-exported name** changes the front module only. Tests patch `response.realism_spec`, `response.monotone_step` and `publish.BUILD`; exploratory scripts assign `corn.spec`. Their callers must keep reaching them through the module they are patched on.
- **`python -m` loads a module twice** if a new module imports the front one. None may.
- **`corn._ci` and `corn._f` are defined twice;** the later definitions win. Leave them, or merge them as an edit of its own.

## How to tell it is done

Each step:

- the syntax tree of every definition is the same as before, each present once, and every old name still resolves, including those the exploratory scripts use;
- each new module imports alone in a fresh process;
- `bin/ci` passes.

After the last code step, fit white mold, soybean foliar and alfalfa with the old and the new code in two worktrees: `fit.json` and `report.md` are the same but for the date. After step 5 also run corn's validation (about 5 minutes). Corn's fit (49 minutes) is not needed: `corn.py` doesn't change. No refit, republish or book redeploy.
