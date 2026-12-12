"""Exploratory (2026-12-11), not on the pipeline's path: corn's yield benefit in a meta-analytic model.

    OMP_NUM_THREADS=8 uv run python -m pipeline.fit.explore.corn_meta   # a few minutes (dense n × n)

Each row's benefit carries its trial's known sampling error (`prepare.benefit_sampling_var`), and rows
compared with the same check share that check's error (off-diagonal covariance); the model estimates
the true heterogeneity on top: a trial random intercept and a residual. Programs are pooled (one common
response). Compares response shapes by ML AIC, and severity classes as categories. Findings: L30 in
docs/legacy-audit.md. To be replaced by the core's meta-analytic model (PLAN D16).
"""

import numpy as np
import pandas as pd
from scipy import optimize
from scipy.linalg import cho_factor, cho_solve

from pipeline.fit.prepare import benefit_sampling_var

d = pd.read_csv("pipeline/build/corn/fit_rows.csv")
d = d[d["in_fit"]].reset_index(drop=True)  # the published model's rows
n = len(d)
v = benefit_sampling_var(d).to_numpy()
unit = (
    d.trial_id.astype(str) + "|" + d.experiment.astype(str) + "|" + d.hybrid_variety.astype(str)
).to_numpy()
vc = (d.yield_mse / (d.yield_check_n * d.yield_check**2) * (d.yield_treated / d.yield_check) ** 2).to_numpy()
V0 = np.diag(v)
same = unit[:, None] == unit[None, :]
off = np.sqrt(np.outer(vc, vc)) * same
np.fill_diagonal(off, 0)
V0 += off  # shared check
T = (d.trial_id.to_numpy()[:, None] == d.trial_id.to_numpy()[None, :]).astype(float)
y = d.yield_benefit.to_numpy()
S = d.severity_check.to_numpy() / 100


def fit(X, names):
    def parts(lp):
        tt, tr = np.exp(lp)
        V = V0 + tt * T + tr * np.eye(n)
        c = cho_factor(V)
        Vi_X = cho_solve(c, X)
        XtViX = X.T @ Vi_X
        b = np.linalg.solve(XtViX, Vi_X.T @ y)
        r = y - X @ b
        return c, XtViX, b, r

    def reml(lp):
        c, XtViX, _b, r = parts(lp)
        return 2 * np.log(np.diag(c[0])).sum() + np.linalg.slogdet(XtViX)[1] + r @ cho_solve(c, r)

    res = optimize.minimize(
        reml, np.log([0.002, 0.0005]), method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-8}
    )
    _c, XtViX, b, _r = parts(res.x)
    cov = np.linalg.inv(XtViX)
    tt, tr = np.exp(res.x)
    return dict(zip(names, b, strict=True)), cov, np.sqrt(tt), np.sqrt(tr), res.fun


def ml_aic(X):
    # for comparing shapes: ML criterion
    def nll(lp):
        tt, tr = np.exp(lp)
        V = V0 + tt * T + tr * np.eye(n)
        c = cho_factor(V)
        b = np.linalg.solve(X.T @ cho_solve(c, X), X.T @ cho_solve(c, y))
        r = y - X @ b
        return 2 * np.log(np.diag(c[0])).sum() + r @ cho_solve(c, r)

    res = optimize.minimize(nll, np.log([0.002, 0.0005]), method="Nelder-Mead")
    return res.fun + 2 * (X.shape[1] + 2)


bins = [-0.001, 0.01, 0.05, 0.10, 0.20, 0.50, 1.0]
cat = pd.cut(S, bins).codes
tm = d.assign(c=cat).groupby(["trial_id", "c"]).yield_benefit.mean().groupby("c").agg(["size", "mean"])
print("trial-weighted mean benefit by class:\n", tm.round(4))
X = np.stack([(cat == k).astype(float) for k in range(len(bins) - 1)], 1)
b, cov, st, sr, _ = fit(X, [f"S<={bins[k + 1]}" for k in range(len(bins) - 1)])
for i, (k, v) in enumerate(b.items()):
    print(f"  {k}: {v:.4f} ± {np.sqrt(cov[i, i]):.4f}")
print(f"  trialSD {st:.4f} residSD {sr:.4f}")

one = np.ones(n)
dd = d.disease_diff.to_numpy()
models = {
    "linear in disease_diff (current form)": (np.c_[one, dd], ["b0", "b1"]),
    "through origin, disease_diff": (np.c_[dd], ["b1"]),
    "linear in check severity": (np.c_[one, S], ["b0", "bS"]),
    "through origin, check severity": (np.c_[S], ["bS"]),
    "saturating 1-exp(-S/0.05)": (np.c_[one, 1 - np.exp(-S / 0.05)], ["b0", "bsat"]),
    "saturating 1-exp(-S/0.05), origin": (np.c_[1 - np.exp(-S / 0.05)], ["bsat"]),
    "log(1+S/0.01)": (np.c_[one, np.log1p(S / 0.01)], ["b0", "blog"]),
    "log(1+S/0.01), origin": (np.c_[np.log1p(S / 0.01)], ["blog"]),
}
for name, (X, nm) in models.items():
    b, cov, st, sr, _ = fit(X, nm)
    terms = ", ".join(f"{k} {v:.4f}±{np.sqrt(cov[i, i]):.4f}" for i, (k, v) in enumerate(b.items()))
    print(f"{name:42s} AIC {ml_aic(X):9.1f}  {terms}  trialSD {st:.4f} residSD {sr:.4f}")
