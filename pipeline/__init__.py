"""The ROI pipeline. See pipeline/README.md."""

import os

# The fits' matrices are small (a few hundred square): BLAS threads cost more than they gain (corn's D14
# fit ran 12 s on 20 threads, 7 s on one), and a fit must give the same numbers whichever entry point runs
# it (publish's REML check failed at 0.002 SE when `pipeline.publish` loaded numpy threaded). Set here,
# before any pipeline module loads numpy, unless the caller chose.
for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_var, "1")
