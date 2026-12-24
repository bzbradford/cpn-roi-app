"""Meta-analytic mixed model by REML: each row's response carries a known sampling covariance (D16).

    y = X β + Z_program u + Σ_g Z_g v_g + e + ε,
    u_p ~ N(0, G),  v_g ~ N(0, σ_g² I),  e ~ N(0, σ_r² I),  ε ~ N(0, V₀) with V₀ known

The yield-response model of every crop (D16, replacing D14's unweighted rows). A row is one treatment's
yield benefit in one trial unit; ε is its sampling error, whose covariance V₀ comes from the trial's error
mean square and plot counts (`prepare.benefit_sampling_cov`): block-diagonal, rows compared with the same
check sharing the check's error. On top of it REML estimates the heterogeneity: the program-level
deviations on chosen terms (G, as in `lmm`), random intercepts per grouping (the design's: trial,
site-year, year, site, program × year, `prepare.random_groups`, D22), and e, the true
row-to-row heterogeneity left over (σ_r²). A program's coefficients are β + u_p, with their joint
prediction-error covariance (Henderson), as in `lmm`.

Random slopes on groupings (`slopes`; in force for corn's disease term by site, D30): a grouping's levels
may also carry an independent random slope on a fixed column, w_g,l · x (a site's response to disease
departs from its program's line). Its variance is reported in `slope_var`, not `group_var`, and is not in
`field_sd` (its contribution to a new field's variance is σ² · x², which depends on the row's covariate).
The slope effects are not scaled by the heterogeneity's severity function: x already grows with severity.

The field-level SD for the chance to break even (D8, D16) is √(Σ_g σ_g² + σ_r²): how far a new field's
true benefit falls from its program's line. It leaves out V₀: plot noise is the trials' measurement
error, not something a grower's field has.

Heterogeneity that grows with disease (D21, location-scale meta-analysis): with `SamplingCov.het_z` (per
row, z = log(1 + S/k) of its trial unit's non-treated severity S, `prepare.HET_K`), every heterogeneity
component is scaled by s = exp(b · (z − z̄)): the grouping effects enter as s · v_g and the residual as
σ_r² s², so the field SD at severity S is field_sd · exp(b · (log(1 + S/k) − z̄)), log-linear in z (a power
of 1 + S/k). b is estimated with the other variance parameters by REML; z̄ (the rows' mean z) only centres
it. s is constant within a trial unit (its rows share the check, so the non-treated severity), so the
eigen-rotation below still makes R diagonal. metafor's `rma(..., scale = ~ z)` is the oracle (log τ² =
α₀ + α₁ z, so α₁ = 2b).

Computation. R = V₀ + σ_r² I is block-diagonal by trial unit, so each block is rotated once by the
eigenvectors of its V₀ block (V₀_k = Q_k diag(λ_k) Q_kᵀ); in the rotated rows R is diagonal,
diag(λ + σ_r²), for every σ_r². The model is then a weighted mixed model whose weights depend on σ_r²,
solved by the lme4 method with no common scale to profile: random effects b = Λ_θ w, w ~ N(0, I), one
Cholesky factor of the (q + p)-square penalised system per evaluation (q: program terms × programs +
group levels, a few hundred), with the sparse Z products done sparse. REML criterion (−2 log restricted
likelihood, without the constant log|XᵀX|, as lme4 reports it):

    log|R| + log|ΛᵀZᵀR⁻¹ZΛ + I| + log|XᵀV⁻¹X| + rᵀV⁻¹r + (n − p) log 2π.

Checked against metafor's `rma.mv` with the same V₀ (`tests/fixtures/fit/metafor.json`, written by
`pipeline/fit/oracle/metafor_fixture.R`) and against the dense textbook formulas (tests/test_fit_meta.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd
from scipy import linalg, optimize, sparse

from pipeline.fit.lmm import Covariance, LmmFit

MODEL = "meta-analytic mixed model (known sampling covariance V0 + REML heterogeneity)"
VERSION = "pipeline.fit.meta 1"
BOUNDARY_TOL = 1e-4  # a component whose SD is below this share of the typical sampling SD is at 0
START_AGREE = 1e-4  # two optimiser starts within this of each other in the criterion: the rest are skipped
HET_BOUNDS = (-3.0, 3.0)  # the heterogeneity's slope b on z = log(1 + S/k): field SD ∝ (1 + S/k)^b


@dataclass
class SamplingCov:
    """Known sampling covariance V₀, block-diagonal: `blocks[k]` row positions, `covs[k]` their covariance."""

    blocks: list[np.ndarray]
    covs: list[np.ndarray]
    imputed: np.ndarray  # per row: its sampling variance was imputed (no MSE or plot counts)
    notes: list[str] = field(default_factory=list)
    # per row, z = log(1 + S / het_k) of its unit's non-treated severity: the heterogeneity's covariate (D21);
    # None: one field SD for every severity
    het_z: np.ndarray | None = None
    het_k: float = 1.0

    @property
    def n(self) -> int:
        return int(sum(len(b) for b in self.blocks))

    @property
    def var(self) -> np.ndarray:
        """The sampling variance of each row (V₀'s diagonal)."""
        v = np.empty(self.n)
        for b, c in zip(self.blocks, self.covs, strict=True):
            v[b] = np.diag(c)
        return v

    def dense(self) -> np.ndarray:
        V = np.zeros((self.n, self.n))
        for b, c in zip(self.blocks, self.covs, strict=True):
            V[np.ix_(b, b)] = c
        return V

    def subset(self, mask: np.ndarray) -> SamplingCov:
        """V₀ of the rows where `mask` holds, renumbered."""
        mask = np.asarray(mask, bool)
        pos = np.cumsum(mask) - 1
        blocks, covs = [], []
        for b, c in zip(self.blocks, self.covs, strict=True):
            keep = mask[b]
            if keep.any():
                blocks.append(pos[b[keep]])
                covs.append(c[np.ix_(keep, keep)])
        hz = None if self.het_z is None else np.asarray(self.het_z)[mask]
        return SamplingCov(blocks, covs, self.imputed[mask], list(self.notes), hz, self.het_k)

    def constant(self) -> SamplingCov:
        """The same V₀ without the heterogeneity's covariate: one field SD for every severity."""
        return SamplingCov(self.blocks, self.covs, self.imputed, list(self.notes), None, self.het_k)


@dataclass
class MetaFit(LmmFit):
    """An `LmmFit` whose `sigma2` is the residual heterogeneity σ_r² (not the rows' total residual
    variance) and whose `field_sd` is √(σ_r² + Σ group variances), without the sampling error."""

    model: str = MODEL
    version: str = VERSION
    components: pd.DataFrame | None = None  # name, variance, sd, boundary
    boundary: list[str] = field(default_factory=list)  # components at the boundary, in words
    sampling_sd: float = float("nan")  # median √V₀ᵢᵢ: a typical row's sampling SD
    sampling_sd_rms: float = float("nan")  # √(mean V₀ᵢᵢ)
    sampling_imputed: int = 0
    sampling_blocks: int = 0
    method: str = "REML"  # the criterion in `reml`: REML, or ML (−2 log likelihood)
    n_params: int = 0  # fixed effects + variance parameters (for AIC)
    # what `predictive` needs: the model's pieces at the estimate
    X: np.ndarray | None = None
    y: np.ndarray | None = None
    Z: sparse.csr_matrix | None = None
    Lam: np.ndarray | None = None
    V0: SamplingCov | None = None
    group_labels: dict[str, np.ndarray] = field(default_factory=dict)
    program_labels: np.ndarray | None = None
    # the heterogeneity's severity function (D21): field SD at severity S = field_sd · exp(het_b ·
    # (log(1 + S / het_k) − het_zc)); het_b None: constant
    het_b: float | None = None
    het_zc: float = 0.0
    het_k: float = 1.0
    row_scale: np.ndarray | None = None  # per row, exp(het_b · (z − het_zc)) (1 without the function)
    # random slopes on groupings (module docstring): name → variance, and name → (grouping's labels, column)
    slope_var: dict[str, float] = field(default_factory=dict)
    slope_labels: dict[str, tuple[np.ndarray, str]] = field(default_factory=dict)

    def field_sd_at(self, severity) -> np.ndarray:
        """The field SD at non-treated severity `severity` (array-like): `field_sd` when constant."""
        s = np.asarray(severity, float)
        if self.het_b is None:
            return np.full(s.shape, self.field_sd)
        return self.field_sd * np.exp(self.het_b * (np.log1p(s / self.het_k) - self.het_zc))

    def field_sd_x(self, severity, X: np.ndarray) -> np.ndarray:
        """A new field's SD at non-treated severity `severity` and design rows `X` (fit.fixed's order): the
        groupings' and residual's part (`field_sd_at`) and each random slope's, σ² · x² (D30)."""
        X = np.atleast_2d(np.asarray(X, float))
        # one value per design row, with or without random slopes
        v = np.broadcast_to(np.asarray(self.field_sd_at(severity), float) ** 2, (X.shape[0],))
        for g, (_, col) in self.slope_labels.items():
            v = v + self.slope_var[g] * X[:, self.fixed.index(col)] ** 2
        return np.sqrt(v)

    @property
    def field_sd_zero(self) -> float:
        """The field SD without disease (S = 0)."""
        return float(self.field_sd_at(0.0))

    @property
    def aic(self) -> float:
        """−2 log L + 2k: meaningful for ML fits (and for REML fits with the same fixed effects)."""
        return float(self.reml + 2 * self.n_params)

    def marginal_cov(self) -> np.ndarray:
        """V = Z Λ Λᵀ Zᵀ + V₀ + σ_r² I, the rows' marginal covariance (dense)."""
        ZL = np.asarray(self.Z @ self.Lam)
        rs = self.row_scale if self.row_scale is not None else np.ones(self.n)
        return ZL @ ZL.T + self.V0.dense() + self.sigma2 * np.diag(rs**2)

    @property
    def heterogeneity_share(self) -> float:
        """Share of a typical row's variance around its program's line that is true heterogeneity
        (field variance / (field variance + mean sampling variance)), an I²-like summary."""
        f2 = self.field_sd**2
        return float(f2 / (f2 + self.sampling_sd_rms**2))

    def coefficients_at(self, X: np.ndarray) -> pd.DataFrame:
        """Every program's coefficients (β + u_p) refitted by GLS and BLUP on design `X` (the fit's rows and
        columns, values changed), the variance components held at this fit's: how the coefficients move
        when the covariate moves (θ's gradient, D21). The program deviations act on X's random columns."""
        X = np.asarray(X, float)
        ri = [self.fixed.index(c) for c in self.random]
        levels, codes = np.unique(self.program_labels, return_inverse=True)
        P, q = len(levels), len(ri)
        G = self.program_cov.to_numpy()
        n = self.n
        Zp = np.zeros((n, P * q))
        for k, j in enumerate(ri):
            Zp[np.arange(n), codes * q + k] = X[:, j]
        Gb = np.kron(np.eye(P), G)
        rs = self.row_scale if self.row_scale is not None else np.ones(n)
        V = Zp @ Gb @ Zp.T + self.V0.dense() + self.sigma2 * np.diag(rs**2)
        for g, labels in self.group_labels.items():
            same = (labels[:, None] == labels[None, :]).astype(float)
            V += self.group_var[g] * np.outer(rs, rs) * same
        for g, (labels, col) in self.slope_labels.items():
            x = X[:, self.fixed.index(col)]
            V += self.slope_var[g] * np.outer(x, x) * (labels[:, None] == labels[None, :])
        cf = linalg.cho_factor(V, lower=True, check_finite=False)
        ViX = linalg.cho_solve(cf, X, check_finite=False)
        beta = linalg.solve(X.T @ ViX, ViX.T @ self.y, assume_a="pos")
        u = Gb @ Zp.T @ linalg.cho_solve(cf, self.y - X @ beta, check_finite=False)
        out = {}
        for pi, name in enumerate(levels):
            b = beta.copy()
            b[ri] += u[pi * q : (pi + 1) * q]
            out[name] = b
        return pd.DataFrame(out, index=self.fixed).T


class _Problem:
    def __init__(
        self, X, y, programs, random_idx, groups, sampling: SamplingCov, cov, residual, method="REML",
        het: bool = True, slopes: dict | None = None,
    ):  # fmt: skip
        self.n, self.p = X.shape
        self.method = method
        if sampling.n != self.n:
            raise ValueError(f"V0 has {sampling.n} rows, the data {self.n}")
        self.q = len(random_idx)
        self.cov = cov
        self.residual = residual
        self.prog_levels, prog_codes = np.unique(programs, return_inverse=True)
        self.P = len(self.prog_levels)
        rows, cols, vals = [], [], []
        for k, j in enumerate(random_idx):
            rows.append(np.arange(self.n))
            cols.append(prog_codes * self.q + k)
            vals.append(X[:, j])
        start = self.P * self.q
        self.group_levels = {}
        for name, labels in groups.items():
            levels, codes = np.unique(labels, return_inverse=True)
            self.group_levels[name] = levels
            rows.append(np.arange(self.n))
            cols.append(start + codes)
            vals.append(np.ones(self.n))
            start += len(levels)
        self.m_int = start  # program and intercept columns end here; the slope columns follow
        slopes = slopes or {}
        for name, (labels, x) in slopes.items():
            levels, codes = np.unique(labels, return_inverse=True)
            self.group_levels[name] = levels
            rows.append(np.arange(self.n))
            cols.append(start + codes)
            vals.append(np.asarray(x, float))
            start += len(levels)
        self.k_slope = len(slopes)
        self.m = start
        self.Z = (
            sparse.csr_matrix(
                (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(self.n, self.m)
            )
            if vals
            else sparse.csr_matrix((self.n, 0))
        )

        # rotate each V₀ block to its eigenvectors: R becomes diag(λ + σ_r²)
        lam = np.empty(self.n)
        r_rows, r_cols, r_vals = [], [], []
        for b, c in zip(sampling.blocks, sampling.covs, strict=True):
            ev, Q = linalg.eigh(c)
            lam[b] = np.clip(ev, 0.0, None)
            # rotated row b[i] = Σ_j Q[j, i] · row b[j]
            r_rows.append(np.repeat(b, len(b)))
            r_cols.append(np.tile(b, len(b)))
            r_vals.append(Q.T.ravel())
        Rot = sparse.csr_matrix(
            (np.concatenate(r_vals), (np.concatenate(r_rows), np.concatenate(r_cols))), shape=(self.n, self.n)
        )
        self.lam = lam
        self._cache = None
        self.Xr = Rot @ X
        self.yr = Rot @ y
        self.Zr = sparse.csr_matrix(Rot @ self.Z)
        k = self.P * self.q
        self.Zr_prog = sparse.csr_matrix(self.Zr[:, :k])
        self.Zr_grp = sparse.csr_matrix(self.Zr[:, k : self.m_int])
        self.Zr_slope = sparse.csr_matrix(self.Zr[:, self.m_int :])
        # the heterogeneity's severity function: s = exp(b (z − z̄)) per row, constant within a V₀ block, so
        # it commutes with the rotation
        self.het = bool(het and sampling.het_z is not None and (residual or groups))
        if self.het:
            z = np.asarray(sampling.het_z, float)
            for b in sampling.blocks:
                if np.ptp(z[b]) > 1e-12:
                    raise ValueError("the heterogeneity's covariate must be constant within a trial unit")
            self.zc = float(z.mean())
            self.hz = z - self.zc
            self.het_k = sampling.het_k
        v = sampling.var
        self.scale = float(np.sqrt(np.median(v))) if np.median(v) > 0 else float(np.std(y)) or 1.0
        if not residual and (lam <= 0).any():
            raise ValueError("a row without sampling variance needs the residual term")

        if cov == "unstructured":
            self.tri = np.tril_indices(self.q)
        else:
            self.tri = (np.arange(self.q), np.arange(self.q))
        self.k_T = len(self.tri[0])
        self.k_g = len(groups) + len(slopes)
        self.n_theta = self.k_T + self.k_g + int(residual) + int(self.het)
        diag = [r == c for r, c in zip(*self.tri, strict=True)]
        self.bounds = [(0.0, None) if d else (None, None) for d in diag] + [(0.0, None)] * (
            self.k_g + int(residual)
        )
        self.theta0 = np.array([1.0 if d else 0.0 for d in diag] + [1.0] * (self.k_g + int(residual)))
        if self.het:
            self.bounds.append(HET_BOUNDS)
            self.theta0 = np.append(self.theta0, 0.0)

    # θ → the model's pieces (all in the response's units)

    def T(self, theta):
        T = np.zeros((self.q, self.q))
        T[self.tri] = self.scale * np.asarray(theta[: self.k_T])
        return T

    def group_sd(self, theta):
        return self.scale * np.asarray(theta[self.k_T : self.k_T + self.k_g])

    def resid_var(self, theta):
        return (self.scale * theta[self.k_T + self.k_g]) ** 2 if self.residual else 0.0

    def het_b(self, theta) -> float:
        return float(theta[-1]) if self.het else 0.0

    def row_scale(self, theta) -> np.ndarray:
        return np.exp(self.het_b(theta) * self.hz) if self.het else np.ones(self.n)

    def Lambda(self, theta) -> sparse.csr_matrix:
        T = self.T(theta)
        blocks = [sparse.kron(sparse.identity(self.P), sparse.csr_matrix(T))]
        for sd, levels in zip(self.group_sd(theta), self.group_levels.values(), strict=True):
            blocks.append(sparse.identity(len(levels)) * sd)
        return sparse.csr_matrix(sparse.block_diag(blocks))

    def canonical(self, theta):
        theta = np.array(theta, dtype=float)
        T = np.zeros((self.q, self.q))
        T[self.tri] = theta[: self.k_T]
        for j in range(self.q):
            if T[j, j] < 0:
                T[:, j] = -T[:, j]
        theta[: self.k_T] = T[self.tri]
        end = self.n_theta - int(self.het)
        theta[self.k_T : end] = np.abs(theta[self.k_T : end])
        return theta

    def _system(self, theta):
        """The penalised system M = [[A, B], [Bᵀ, XᵀWX]] and its right-hand side, Λ applied by blocks
        (blockdiag(I_P ⊗ T, diag(group SDs))) rather than as an m × m product."""
        rv = self.resid_var(theta)
        hb = self.het_b(theta)
        # the weighted cross-products depend on σ_r² and the heterogeneity's slope only
        if self._cache is None or self._cache[0] != (rv, hb):
            if self.het:
                s = self.row_scale(theta)
                w = 1.0 / (self.lam + rv * s**2)
                Zr = sparse.hstack([self.Zr_prog, sparse.diags(s) @ self.Zr_grp, self.Zr_slope]).tocsr()
            else:
                w = 1.0 / (self.lam + rv)
                Zr = self.Zr
            ZtW = Zr.T.multiply(w).tocsr()  # m × n
            S = (ZtW @ Zr).toarray()
            ZtWX = np.asarray(ZtW @ self.Xr)
            ZtWy = np.asarray(ZtW @ self.yr).ravel()
            XtWX, XtWy = self.Xr.T @ (self.Xr * w[:, None]), self.Xr.T @ (w * self.yr)
            self._cache = ((rv, hb), w, S, ZtWX, ZtWy, XtWX, XtWy)
        _, w, S, ZtWX, ZtWy, XtWX, XtWy = self._cache
        k = self.P * self.q
        sds = zip(self.group_sd(theta), self.group_levels.values(), strict=True)
        dg = np.concatenate([np.full(len(lv), sd) for sd, lv in sds] or [np.zeros(0)])
        T = self.T(theta)
        if self.cov != "unstructured" or self.q <= 1:
            # Λ diagonal (diagonal G): A = S ∘ λλᵀ + I in one pass, M filled in place (D22: corn's
            # groupings made this the fit's inner loop)
            lam = np.concatenate([np.tile(np.diag(T), self.P), dg])
            m = len(lam)
            M = np.empty((m + self.p, m + self.p))
            A = M[:m, :m]
            np.multiply(S, np.outer(lam, lam), out=A)
            A[np.diag_indices(m)] += 1.0
            M[:m, m:] = ZtWX * lam[:, None]
            M[m:, :m] = M[:m, m:].T
            M[m:, m:] = XtWX
            rhs = np.concatenate([ZtWy * lam, XtWy])
            return A.copy(), M, rhs, w, rv
        Tb = np.kron(np.eye(self.P), T)
        A = np.empty_like(S)
        A[:k, :k] = Tb.T @ S[:k, :k] @ Tb
        A[:k, k:] = (Tb.T @ S[:k, k:]) * dg[None, :]
        A[k:, :k] = A[:k, k:].T
        A[k:, k:] = S[k:, k:] * np.outer(dg, dg)
        A[np.diag_indices_from(A)] += 1.0
        B = np.vstack([Tb.T @ ZtWX[:k], ZtWX[k:] * dg[:, None]])
        M = np.block([[A, B], [B.T, XtWX]])
        rhs = np.concatenate([Tb.T @ ZtWy[:k], ZtWy[k:] * dg, XtWy])
        return A, M, rhs, w, rv

    def solve(self, theta):
        A, M, rhs, w, _rv = self._system(theta)
        L = linalg.cholesky(M, lower=True, check_finite=False)
        sol = linalg.cho_solve((L, True), rhs, check_finite=False)
        pwrss = float(self.yr @ (w * self.yr) - rhs @ sol)
        logdet_R = float(-np.log(w).sum())
        logdet_M = 2.0 * float(np.log(np.diag(L)).sum())
        return A, M, L, sol, pwrss, logdet_R, logdet_M

    def reml(self, theta):
        """The criterion minimised: −2 log restricted likelihood (REML) or −2 log likelihood (ML)."""
        try:
            _A, _M, L, _sol, pwrss, logdet_R, logdet_M = self.solve(theta)
        except (np.linalg.LinAlgError, linalg.LinAlgError, ValueError):
            return np.inf
        if self.method == "ML":
            # log|A| is the random-effects block of the factor of M; β at its GLS value
            logdet_A = 2.0 * float(np.log(np.diag(L)[: self.m]).sum())
            return logdet_R + logdet_A + pwrss + self.n * np.log(2.0 * np.pi)
        return logdet_R + logdet_M + pwrss + (self.n - self.p) * np.log(2.0 * np.pi)


def fit_meta(
    design: pd.DataFrame,
    y: np.ndarray | pd.Series,
    programs: np.ndarray | pd.Series,
    random: list[str],
    sampling: SamplingCov,
    groups: dict[str, np.ndarray | pd.Series] | None = None,
    cov: Covariance = "unstructured",
    residual: bool = True,
    method: Literal["REML", "ML"] = "REML",
    het: bool = True,
    slopes: dict[str, tuple[np.ndarray | pd.Series, str]] | None = None,
) -> MetaFit:
    """Fit the model by REML (default) or ML (`method`; for comparing fixed effects by AIC: `reml` then
    holds −2 log likelihood and `n_params` counts β and the variance parameters). `design` holds the fixed-effect columns (an `intercept` column if wanted); `random`
    names the columns that vary by program; `sampling` is V₀ for the rows in order; `groups` maps each
    random-intercept grouping to its labels; `residual` adds the row-level heterogeneity σ_r². With
    `sampling.het_z` (and `het`), the heterogeneity grows or shrinks with severity (module docstring).
    `slopes` maps a name to (labels, fixed column): an independent random slope on that column per level
    (D30: corn's disease term by site; module docstring)."""
    groups = groups or {}
    fixed = list(design.columns)
    missing = set(random) - set(fixed)
    if missing:
        raise ValueError(f"random columns not in the design: {sorted(missing)}")
    X = design.to_numpy(dtype=float)
    yv = np.asarray(y, dtype=float)
    if not (np.isfinite(X).all() and np.isfinite(yv).all()):
        bad = [c for c in fixed if not np.isfinite(design[c].to_numpy(dtype=float)).all()]
        bad += [] if np.isfinite(yv).all() else ["the response"]
        n = int((~(np.isfinite(X).all(1) & np.isfinite(yv))).sum())
        raise ValueError(f"design and response must be finite: {', '.join(bad)} on {n} rows")
    if not all(np.isfinite(c).all() for c in sampling.covs):
        raise ValueError("the sampling covariance must be finite")
    progs = np.asarray(programs).astype(str)
    gmap = {k: np.asarray(v).astype(str) for k, v in groups.items()}
    slopes = slopes or {}
    for name, (_, col) in slopes.items():
        if col not in fixed:
            raise ValueError(f"slope {name!r}: column {col!r} not in the design")
        if name in gmap:
            raise ValueError(f"slope {name!r}: the name is a grouping's")
    smap = {k: (np.asarray(lab).astype(str), col) for k, (lab, col) in slopes.items()}
    prob = _Problem(
        X, yv, progs, [fixed.index(c) for c in random], gmap, sampling, cov, residual, method, het,
        {k: (lab, X[:, fixed.index(col)]) for k, (lab, col) in smap.items()},
    )  # fmt: skip

    # several starts (the SDs scaled), each a bounded quasi-Newton run; the best is polished by Nelder–Mead
    # (D22) once two starts reach the same criterion (within START_AGREE) the rest are skipped: the polish
    # refines the best, and the starts are there to catch a second optimum, which two agreeing starts rule out
    best, seen = None, []
    for scale in (1.0, 0.1, 3.0, 0.01):
        res = optimize.minimize(prob.reml, prob.theta0 * scale, method="L-BFGS-B", bounds=prob.bounds)
        if best is None or res.fun < best.fun - 1e-9:
            best = res
        if any(abs(res.fun - f) < START_AGREE for f in seen):
            break
        seen.append(res.fun)
    polish = optimize.minimize(
        prob.reml,
        best.x,
        method="Nelder-Mead",
        bounds=prob.bounds,
        options={"xatol": 1e-7, "fatol": 1e-9, "maxiter": 20000, "maxfev": 20000},
    )
    chosen = polish if polish.fun <= best.fun else best
    theta = prob.canonical(chosen.x)
    crit = prob.reml(theta)
    notes = []
    if not (best.success or polish.success):
        notes.append(f"optimiser did not report convergence: {best.message}; {polish.message}")

    A, _M, L, sol, _pwrss, _, _ = prob.solve(theta)
    Lam = prob.Lambda(theta)
    m, p, q, P = prob.m, prob.p, prob.q, prob.P
    wv, beta = sol[:m], sol[m:]
    Minv = linalg.cho_solve((L, True), np.eye(m + p))
    Ainv = linalg.cho_solve((linalg.cholesky(A, lower=True), True), np.eye(m))
    LamD = Lam.toarray()
    u_all = LamD @ wv
    T = prob.T(theta)
    G = T @ T.T
    ri = [fixed.index(c) for c in random]
    levels = list(prob.prog_levels)
    coefs, coef_cov, devs, dev_cv = {}, {}, {}, {}
    for pi, name in enumerate(levels):
        s = slice(pi * q, (pi + 1) * q)
        C = np.zeros((p, m + p))
        C[:, m:] = np.eye(p)
        for k, j in enumerate(ri):
            C[j, :m] = LamD[s.start + k, :]
        b = beta.copy()
        b[ri] += u_all[s]
        coefs[name] = b
        coef_cov[name] = pd.DataFrame(C @ Minv @ C.T, index=fixed, columns=fixed)
        devs[name] = u_all[s]
        Ls = LamD[s, :]
        dev_cv[name] = pd.DataFrame(Ls @ Ainv @ Ls.T, index=random, columns=random)

    group_var, group_effects, slope_var = {}, {}, {}
    start = P * q
    for sd, (gname, glevels) in zip(prob.group_sd(theta), prob.group_levels.items(), strict=True):
        (slope_var if gname in smap else group_var)[gname] = float(sd * sd)
        group_effects[gname] = pd.Series(u_all[start : start + len(glevels)], index=glevels)
        start += len(glevels)
    sigma2 = float(prob.resid_var(theta))

    # components and the boundary
    tol = BOUNDARY_TOL * prob.scale
    comp = []
    for i, c in enumerate(random):
        comp.append((f"program: {c}", G[i, i]))
    for g, v in group_var.items():
        comp.append((g, v))
    for g, v in slope_var.items():
        comp.append((f"{g} (slope on {smap[g][1]})", v))
    if residual:
        comp.append(("residual", sigma2))
    components = pd.DataFrame(comp, columns=["component", "variance"])
    components["sd"] = np.sqrt(np.clip(components["variance"], 0, None))
    components["boundary"] = components["sd"] < tol
    boundary = [f"{r.component} variance at 0" for r in components.itertuples() if r.boundary]
    sd = np.sqrt(np.clip(np.diag(G), 0, None))
    if cov == "unstructured" and q > 1:
        for i in range(q):
            for j in range(i):
                if sd[i] >= tol and sd[j] >= tol:
                    r = G[i, j] / (sd[i] * sd[j])
                    if abs(r) > 1 - 1e-3:
                        boundary.append(f"program correlation of {random[j]} and {random[i]} at {r:+.4f}")

    rs = prob.row_scale(theta)
    k = P * q
    Zs = sparse.hstack(
        [prob.Z[:, :k], sparse.diags(rs) @ prob.Z[:, k : prob.m_int], prob.Z[:, prob.m_int :]]
    ).tocsr()  # the grouping intercepts scaled by the severity function, the slopes not
    fitted = X @ beta + Zs @ u_all
    v0 = sampling.var
    n_params = p + prob.n_theta
    return MetaFit(
        fixed=fixed,
        random=list(random),
        beta=pd.Series(beta, index=fixed),
        cov_beta=pd.DataFrame(Minv[m:, m:], index=fixed, columns=fixed),
        sigma2=sigma2,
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
        notes=notes + list(sampling.notes),
        components=components,
        boundary=boundary,
        sampling_sd=float(np.sqrt(np.median(v0))),
        sampling_sd_rms=float(np.sqrt(np.mean(v0))),
        sampling_imputed=int(np.asarray(sampling.imputed).sum()),
        sampling_blocks=len(sampling.blocks),
        method=method,
        n_params=n_params,
        X=X,
        y=yv,
        Z=Zs,
        Lam=LamD,
        V0=sampling,
        group_labels=gmap,
        program_labels=progs,
        het_b=prob.het_b(theta) if prob.het else None,
        het_zc=prob.zc if prob.het else 0.0,
        het_k=prob.het_k if prob.het else 1.0,
        row_scale=rs,
        slope_var=slope_var,
        slope_labels=smap,
    )
