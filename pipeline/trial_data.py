"""Where the trial-data project is: its own repo, cloned beside this one (`../cpn-trial-data`), or wherever
$CPN_TRIAL_DATA says (a worktree of this repo, for one, has it elsewhere).

What comes from it is the exports, copied into `pipeline/data/` by `bin/import-trial-data`. A few steps also read
files that aren't in them: the ingredient list (`products.py`), the cost surveys and their manifest (`costs.py`),
its record of problems (`summaries/data.py`) and the legacy datasets for alfalfa's parity check. The API and the
web app need none of it.
"""

import os
from pathlib import Path

TRIAL_DATA = Path(os.environ.get("CPN_TRIAL_DATA") or Path(__file__).resolve().parents[2] / "cpn-trial-data")
