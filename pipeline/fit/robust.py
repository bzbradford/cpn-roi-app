"""Cluster-robust (CR2) covariances of a GLS fit's fixed effects: Pustejovsky & Tipton's (2018) bias-reduced
sandwich with the model's own marginal covariance V as the working model, as clubSandwich does for `rma.mv`,
written for a V that is not block-diagonal by cluster. A diagnostic (D28, D30), never a gate: the fits report
the disease term's CR2 / model SE by trial, year and site (`clusters`); the estimator, its df and what the
comparison means are in `pipeline/fit/explore/robust.py`'s docstring, which uses it for every crop. Moved here
from that script on 2026-12-18 so a fit module can use it (fit modules don't import from explore/); matched to
clubSandwich by `tests/test_fit_robust.py`."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import linalg

from pipeline.fit import prepare


def _inv_sqrt_psd(G: np.ndarray, rtol: float = 1e-10) -> np.ndarray:
    """Symmetric G^(−1/2), a generalised inverse on G's null space (as clubSandwich's matrix_power)."""
    w, U = linalg.eigh((G + G.T) / 2)
    keep = w > rtol * max(w.max(), 0.0)
    s = np.zeros_like(w)
    s[keep] = 1 / np.sqrt(w[keep])
    return (U * s) @ U.T


@dataclass
class Robust:
    """A GLS fit's model-based and cluster-robust covariances of β (module docstring)."""

    beta: np.ndarray
    cov_model: np.ndarray  # M = (XᵀV⁻¹X)⁻¹
    cov_indep: np.ndarray  # M Σ_c (WX)_cᵀ V_cc (WX)_c M: the model with the clusters independent
    cov_cr0: np.ndarray
    cov_cr1: np.ndarray
    cov_cr2: np.ndarray
    clusters: int
    S: np.ndarray  # (J, p, J, p): Q_cᵀ V Q_c', for the Satterthwaite df of any contrast

    def df(self, a: np.ndarray) -> float:
        """Satterthwaite df of the CR2 variance of contrast a·β (working model V)."""
        a = np.asarray(a, float)
        P = np.einsum("ipjq,p,q->ij", self.S, a, a)
        return float(np.trace(P) ** 2 / np.sum(P * P))

    def dfs(self) -> np.ndarray:
        return np.array([self.df(e) for e in np.eye(len(self.beta))])


def cr2(X: np.ndarray, y: np.ndarray, V: np.ndarray, clusters: np.ndarray) -> Robust:
    """The GLS fit of y on X with covariance V, and its CR0/CR1/CR2 covariances by `clusters` (labels per
    row) with V as the working model (module docstring). V need not be block-diagonal by cluster."""
    X, y, V = np.asarray(X, float), np.asarray(y, float), np.asarray(V, float)
    n, p = X.shape
    cf = linalg.cho_factor(V, lower=True, check_finite=False)
    WX = linalg.cho_solve(cf, X, check_finite=False)
    M = linalg.inv(X.T @ WX)
    M = (M + M.T) / 2
    beta = M @ (WX.T @ y)
    e = y - X @ beta
    WXM = WX @ M  # n × p: β̂ = (WXM)ᵀ y
    codes, levels = pd.factorize(pd.Series(np.asarray(clusters).astype(str)))
    J = len(levels)
    meat0, meat2, indep = (np.zeros((p, p)) for _ in range(3))
    Q = np.zeros((n, J, p))  # q_c for each unit contrast, the columns of Q[:, c, :]
    for c in range(J):
        idx = np.flatnonzero(codes == c)
        Vcc = V[np.ix_(idx, idx)]
        D = linalg.cholesky(Vcc, lower=False)  # Vcc = Dᵀ D
        B = Vcc - X[idx] @ M @ X[idx].T
        A = D.T @ _inv_sqrt_psd(D @ B @ D.T) @ D
        Ec = WXM[idx]  # n_c × p: the cluster's rows of β̂'s weights
        g0 = Ec.T @ e[idx]
        g2 = Ec.T @ (A @ e[idx])
        meat0 += np.outer(g0, g0)
        meat2 += np.outer(g2, g2)
        indep += Ec.T @ Vcc @ Ec
        # q_c = (I − H)_cᵀ r, r = A (WX)_c M (n_c × p); (I − H)ᵀ restricted to columns c = I[:, c] − WXM X_cᵀ
        R = A @ Ec
        Q[idx, c, :] += R
        Q[:, c, :] -= WXM @ (X[idx].T @ R)
    VQ = (V @ Q.reshape(n, J * p)).reshape(n, J, p)
    S = np.tensordot(Q, VQ, axes=([0], [0]))  # (J, p, J, p)
    return Robust(beta, M, indep, meat0, meat0 * J / (J - 1), meat2, J, S)


def clusters(rows: pd.DataFrame) -> dict[str, np.ndarray]:
    """Each row's trial, year and site (`prepare.site`): the clusterings the fits report."""
    return {
        "trial": rows["trial_id"].astype(str).to_numpy(),
        "year": rows["year"].astype(int).astype(str).to_numpy(),
        "site": prepare.site(rows).to_numpy(),
    }
