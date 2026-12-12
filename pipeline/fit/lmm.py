"""Linear mixed model by REML, with program-level random coefficients and crossed random intercepts.

    y = X β + Z_program u + Σ_g Z_g v_g + ε,   u_p ~ N(0, G),  v_g ~ N(0, σ_g² I),  ε ~ N(0, σ² / w)

The yield-response model of every crop (D14): fixed effects shared by all programs; for each program a
vector of deviations u_p on some of the fixed columns (partial pooling: a program's coefficients are
pulled toward the common ones unless its own data say otherwise); random intercepts for groups such as
the trial (repeated rows within a trial, L24). Fitted as lme4 does (Bates et al. 2015, J. Stat. Softw.
67(1)): the random effects are written u = Λ_θ w with w ~ N(0, σ² I), the penalised least-squares system
is solved by one dense Cholesky factor (the random effects number a few hundred), σ² is profiled out and
the REML criterion is minimised over θ. Checked against lme4 (`tests/fixtures/fit/`, written by
`pipeline/fit/oracle/lme4_fixture.R`).

A program's published coefficients are β plus its predicted deviation, b_p = β + u_p, with their
prediction-error covariance σ² C_p M⁻¹ C_pᵀ (Henderson): it includes the uncertainty in β, in u_p and
their covariance, given the variance components.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd
from scipy import optimize

Covariance = Literal["unstructured", "diagonal"]


@dataclass
class LmmFit:
    fixed: list[str]
    random: list[str]
    beta: pd.Series
    cov_beta: pd.DataFrame
    sigma2: float
    program_cov: pd.DataFrame  # G, between-program covariance of the random coefficients
    group_var: dict[str, float]  # σ_g² per random-intercept grouping
    programs: list[str]
    coefficients: pd.DataFrame  # program × fixed: β + u_p
    coefficient_cov: dict[str, pd.DataFrame]  # program → prediction-error covariance of its coefficients
    deviations: pd.DataFrame  # program × random: u_p
    deviation_cond_var: dict[str, pd.DataFrame]  # program → Var(u_p | y) given β, as lme4's condVar
    group_effects: dict[str, pd.Series]  # grouping → predicted intercepts
    reml: float  # REML criterion (−2 log restricted likelihood), as lme4 reports it
    n: int
    theta: np.ndarray
    converged: bool
    fitted: np.ndarray  # conditional fitted values (fixed + all random effects)
    residuals: np.ndarray  # y − fitted
    notes: list[str] = field(default_factory=list)

    @property
    def field_sd(self) -> float:
        """SD of a new field's response around its program's line: grouping and residual variance."""
        return float(np.sqrt(self.sigma2 + sum(self.group_var.values())))

    def predict(self, program: str, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Mean response and its SE (coefficient uncertainty only) for design rows `x` (k × fixed)."""
        x = np.atleast_2d(np.asarray(x, dtype=float))
        b = self.coefficients.loc[program].to_numpy()
        cov = self.coefficient_cov[program].to_numpy()
        return x @ b, np.sqrt(np.einsum("ij,jk,ik->i", x, cov, x))


class _Problem:
    """The fixed parts of the penalised least-squares system, and Λ_θ from θ."""

    def __init__(self, X, y, programs, random_idx, groups, weights, cov):
        sw = np.sqrt(weights)
        self.X = X * sw[:, None]
        self.y = y * sw
        self.log_w = float(np.log(weights).sum())
        self.n, self.p = X.shape
        self.q = len(random_idx)
        self.cov = cov
        self.prog_levels, prog_codes = np.unique(programs, return_inverse=True)
        self.P = len(self.prog_levels)
        blocks = []
        # program block: columns ordered program-major (p0: r0, r1, …; p1: …)
        Zp = np.zeros((self.n, self.P * self.q))
        for k, j in enumerate(random_idx):
            Zp[np.arange(self.n), prog_codes * self.q + k] = X[:, j]
        blocks.append(Zp)
        self.group_levels = {}
        for name, labels in groups.items():
            levels, codes = np.unique(labels, return_inverse=True)
            self.group_levels[name] = levels
            Zg = np.zeros((self.n, len(levels)))
            Zg[np.arange(self.n), codes] = 1.0
            blocks.append(Zg)
        self.Z = np.hstack(blocks) * sw[:, None]
        self.m = self.Z.shape[1]
        self.ZtZ = self.Z.T @ self.Z
        self.ZtX = self.Z.T @ self.X
        self.XtX = self.X.T @ self.X
        self.Zty = self.Z.T @ self.y
        self.Xty = self.X.T @ self.y
        if cov == "unstructured":
            self.tri = np.tril_indices(self.q)
        else:
            self.tri = (np.arange(self.q), np.arange(self.q))
        self.n_theta = len(self.tri[0]) + len(groups)
        lower = np.full(self.n_theta, -np.inf)
        lower[[i for i, (r, c) in enumerate(zip(*self.tri, strict=True)) if r == c]] = 0.0
        lower[len(self.tri[0]) :] = 0.0
        self.bounds = [(lo if np.isfinite(lo) else None, None) for lo in lower]
        self.theta0 = np.array(
            [1.0 if r == c else 0.0 for r, c in zip(*self.tri, strict=True)] + [1.0] * len(groups)
        )

    def canonical(self, theta):
        """The same model with non-negative SDs. The unbounded polish can end at a mirror image (a column
        of T, or a group's θ, negated), which leaves the criterion unchanged; clipping it to 0 instead
        would give a different, worse model."""
        theta = np.array(theta, dtype=float)
        k = len(self.tri[0])
        T = self.T(theta)
        for j in range(self.q):
            if T[j, j] < 0:
                T[:, j] = -T[:, j]
        theta[:k] = T[self.tri]
        theta[k:] = np.abs(theta[k:])
        return theta

    def T(self, theta):
        T = np.zeros((self.q, self.q))
        T[self.tri] = theta[: len(self.tri[0])]
        return T

    def Lambda_diag_blocks(self, theta):
        """Λ as a dense m × m matrix (block diagonal)."""
        Lam = np.zeros((self.m, self.m))
        T = self.T(theta)
        for p in range(self.P):
            s = slice(p * self.q, (p + 1) * self.q)
            Lam[s, s] = T
        start = self.P * self.q
        for g, levels in enumerate(self.group_levels.values()):
            idx = np.arange(start, start + len(levels))
            Lam[idx, idx] = theta[len(self.tri[0]) + g]
            start += len(levels)
        return Lam

    def solve(self, theta):
        Lam = self.Lambda_diag_blocks(theta)
        A = Lam.T @ self.ZtZ @ Lam + np.eye(self.m)
        B = Lam.T @ self.ZtX
        M = np.block([[A, B], [B.T, self.XtX]])
        L = np.linalg.cholesky(M)
        rhs = np.concatenate([Lam.T @ self.Zty, self.Xty])
        sol = _chol_solve(L, rhs)
        w, beta = sol[: self.m], sol[self.m :]
        resid = self.y - self.X @ beta - self.Z @ (Lam @ w)
        r2 = resid @ resid + w @ w
        logdet = 2.0 * np.log(np.diag(L)).sum()
        return Lam, A, M, L, w, beta, r2, logdet

    def reml(self, theta):
        try:
            *_, r2, logdet = self.solve(theta)
        except np.linalg.LinAlgError:
            return np.inf
        df = self.n - self.p
        return logdet + df * (1.0 + np.log(2.0 * np.pi * r2 / df)) - self.log_w


def _chol_solve(L, b):
    from scipy.linalg import solve_triangular

    z = solve_triangular(L, b, lower=True)
    return solve_triangular(L.T, z, lower=False)


def fit_lmm(
    design: pd.DataFrame,
    y: np.ndarray | pd.Series,
    programs: np.ndarray | pd.Series,
    random: list[str],
    groups: dict[str, np.ndarray | pd.Series] | None = None,
    weights: np.ndarray | pd.Series | None = None,
    cov: Covariance = "unstructured",
) -> LmmFit:
    """Fit the model. `design` holds the fixed-effect columns (an `intercept` column if wanted); `random`
    names the columns that vary by program; `groups` maps each random-intercept grouping to its labels;
    `weights` are inverse relative residual variances (default 1)."""
    groups = groups or {}
    fixed = list(design.columns)
    missing = set(random) - set(fixed)
    if missing:
        raise ValueError(f"random columns not in the design: {sorted(missing)}")
    X = design.to_numpy(dtype=float)
    yv = np.asarray(y, dtype=float)
    progs = np.asarray(programs).astype(str)
    w = np.ones(len(yv)) if weights is None else np.asarray(weights, dtype=float)
    if not (np.isfinite(X).all() and np.isfinite(yv).all() and np.isfinite(w).all() and (w > 0).all()):
        raise ValueError("design, response and weights must be finite (and weights positive)")
    gmap = {k: np.asarray(v).astype(str) for k, v in groups.items()}
    prob = _Problem(X, yv, progs, [fixed.index(c) for c in random], gmap, w, cov)

    # several starts (the relative SDs scaled), each polished; the best REML wins: a larger random
    # structure can otherwise stop at a worse optimum than the nested model it contains
    best = None
    for scale in (1.0, 0.1, 3.0, 0.01):
        res = optimize.minimize(prob.reml, prob.theta0 * scale, method="L-BFGS-B", bounds=prob.bounds)
        polish = optimize.minimize(
            prob.reml, res.x, method="Nelder-Mead", options={"xatol": 1e-8, "fatol": 1e-10, "maxiter": 20000}
        )
        cand = min((res, polish), key=lambda r: r.fun)
        if best is None or cand.fun < best[0].fun - 1e-9:
            best = (cand, res, polish)
    _, res, polish = best
    theta = prob.canonical(best[0].x)
    crit = prob.reml(theta)
    notes = []
    if not np.isclose(crit, best[0].fun, rtol=0, atol=1e-6):
        notes.append(f"canonical θ changed the REML criterion: {best[0].fun} → {crit}")
    if not (res.success or polish.success):
        notes.append(f"optimiser did not report convergence: {res.message}; {polish.message}")
    Lam, A, _M, L, wv, beta, r2, _ = prob.solve(theta)
    df = prob.n - prob.p
    sigma2 = r2 / df
    Minv = _chol_solve(L, np.eye(prob.m + prob.p))

    q, P = prob.q, prob.P
    T = prob.T(theta)
    G = sigma2 * T @ T.T
    ri = [fixed.index(c) for c in random]
    u_all = Lam @ wv
    levels = list(prob.prog_levels)
    coefs, coef_cov, devs, dev_cv = {}, {}, {}, {}
    Ainv = _chol_solve(np.linalg.cholesky(A), np.eye(prob.m))
    for pi, name in enumerate(levels):
        s = slice(pi * q, (pi + 1) * q)
        C = np.zeros((prob.p, prob.m + prob.p))
        C[:, prob.m :] = np.eye(prob.p)
        for k, j in enumerate(ri):
            C[j, : prob.m] = Lam[s.start + k, :]
        b = beta.copy()
        b[ri] += u_all[s]
        coefs[name] = b
        coef_cov[name] = pd.DataFrame(sigma2 * C @ Minv @ C.T, index=fixed, columns=fixed)
        devs[name] = u_all[s]
        Ls = Lam[s, :]
        dev_cv[name] = pd.DataFrame(sigma2 * Ls @ Ainv @ Ls.T, index=random, columns=random)

    group_var, group_effects = {}, {}
    start = P * q
    for g, (gname, glevels) in enumerate(prob.group_levels.items()):
        t = theta[len(prob.tri[0]) + g]
        group_var[gname] = float(sigma2 * t * t)
        group_effects[gname] = pd.Series(u_all[start : start + len(glevels)], index=glevels)
        start += len(glevels)

    # fitted values on the original (unweighted) scale
    Zraw = prob.Z / np.sqrt(w)[:, None]
    fitted = X @ beta + Zraw @ u_all
    return LmmFit(
        fixed=fixed,
        random=list(random),
        beta=pd.Series(beta, index=fixed),
        cov_beta=pd.DataFrame(sigma2 * Minv[prob.m :, prob.m :], index=fixed, columns=fixed),
        sigma2=float(sigma2),
        program_cov=pd.DataFrame(G, index=random, columns=random),
        group_var=group_var,
        programs=levels,
        coefficients=pd.DataFrame(coefs, index=fixed).T.loc[levels],
        coefficient_cov=coef_cov,
        deviations=pd.DataFrame(devs, index=random).T.loc[levels],
        deviation_cond_var=dev_cv,
        group_effects=group_effects,
        reml=float(crit),
        n=prob.n,
        theta=theta,
        converged=not notes,
        fitted=fitted,
        residuals=yv - fitted,
        notes=notes,
    )
