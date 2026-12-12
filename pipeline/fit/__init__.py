"""The yield-response and θ fits (D14, D16). See pipeline/README.md."""

import os

# The fits' matrices are small (a few hundred square): BLAS threads cost more than they gain (corn's D14
# fit ran 12 s on 20 threads, 7 s on one). Set before numpy loads, unless the caller chose.
for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_var, "1")
