"""Cluster-robust (CR2) standard errors for the yield model's fixed effects, exploratory (statistics ideas 1 and 2,
docs/plans/20261214-statistics-ideas.md).

    uv run python -m pipeline.fit.explore.robust [crop ...]

For each crop's published model, fitted by REML (`<crop>.published_model(gradients=False)`; the published
numbers come from the Bayesian posterior, `publish.py`, but REML is what is checked here), it sets the
model-based SEs of β beside the cluster-robust ones, clustered by trial, by year and by site, and the
intervals on t beside the normal ones. Writes `pipeline/build/<crop>/robust.md` and `.json`. Not on the
pipeline's path: a diagnostic (D28), not a gate.

**The estimator.** β = (XᵀWX)⁻¹XᵀWy with W = V⁻¹, V the model's marginal covariance (`MetaFit.marginal_cov`).
CR2 is Pustejovsky & Tipton's (2018) bias-reduced sandwich with the working model Φ = V, as clubSandwich does
for `rma.mv`: per cluster c, A_c = D_cᵀ (D_c B_c D_cᵀ)^(−1/2) D_c with V_cc = D_cᵀD_c (upper Cholesky) and
B_c = [(I − H) V (I − H)ᵀ]_cc = V_cc − X_c M X_cᵀ (M = (XᵀWX)⁻¹, H = X M XᵀW), and
Var_CR2 = Σ_c M (WX)_cᵀ A_c e_c e_cᵀ A_c (WX)_c M. Written for a V that is not block-diagonal by cluster
(sites cross years, programs cross everything), the general form: (WX)_c are the rows of V⁻¹X, not
V_cc⁻¹X_c. CR0 is the same with A_c = I; CR1 is CR0 · J/(J − 1). Satterthwaite df per contrast a: with
q_c = (I − H)_cᵀ A_c (WX)_c M a, the CR2 variance is Σ_c (q_cᵀy)², whose mean and variance under the working
model give df = (Σ_c q_cᵀVq_c)² / Σ_cc' (q_cᵀVq_c')² (clubSandwich's).

**What the comparison means.** A robust SE treats the clusters as independent. Where the model's own V links
rows across clusters (a site's intercept across its years, a program's deviation everywhere), even a correct
model's β variance is not what a robust SE estimates: under the model, E[Var_CR2] = M Σ_c (WX)_cᵀ V_cc (WX)_c M,
the model's variance with the cross-cluster covariance dropped (here "model, clusters independent"). So the
clean check is CR2 against that; CR2 against the full model SE mixes in the cross-cluster terms. Ratios near 1
say the random effects carry the clusters' dependence; well above 1 by year or site flags missing structure.
With few clusters (years, sites) the df are small and the robust SEs noisy: a ratio of 1.5 on 3 df is not
evidence of anything.

**Model-based t (idea 2).** A containment-style df per coefficient: among the model's groupings (trial,
site-year, year, site, program × year; the program for the columns with program deviations), those within
whose levels the column is constant; df = the coarsest such grouping's levels minus the number of fixed
columns constant within it (metafor's `dfs = "contain"` in spirit, not its exact rule); a column that varies
within every grouping gets n − p.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import linalg, stats

from pipeline import ingest
from pipeline.fit import prepare
from pipeline.fit.report import md_table

CROPS = ("corn", "soybean", "alfalfa")
CLUSTERINGS = ("trial", "year", "site")
Z95 = stats.norm.ppf(0.975)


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


def containment_df(X: np.ndarray, groups: dict[str, np.ndarray], random_cols: list[int]) -> np.ndarray:
    """Per column of X, the containment-style df (module docstring); `groups` the groupings' labels per row,
    `random_cols` the columns with program deviations (their containing grouping is the program)."""
    n, p = X.shape
    contained: dict[str, tuple[int, list[int]]] = {}
    for g, lab in groups.items():
        codes, lev = pd.factorize(pd.Series(np.asarray(lab).astype(str)))
        cols = []
        for j in range(p):
            s = pd.Series(X[:, j]).groupby(codes)
            if (s.max() - s.min()).abs().max() < 1e-12:
                cols.append(j)
        contained[g] = (len(lev), cols)
    out = np.full(p, float(n - p))
    for j in range(p):
        cands = [(k, cols) for g, (k, cols) in contained.items() if j in cols and g != "program"]
        if j in random_cols and "program" in contained:
            k, _ = contained["program"]
            cands.append((k, random_cols))
        if cands:
            k, cols = min(cands, key=lambda t: t[0])
            out[j] = max(k - len(cols), 1)
    return out


# ── the report ──


def _clusters(rows: pd.DataFrame) -> dict[str, np.ndarray]:
    return {
        "trial": rows["trial_id"].astype(str).to_numpy(),
        "year": rows["year"].astype(int).astype(str).to_numpy(),
        "site": prepare.site(rows).to_numpy(),
    }


def class_contrasts(pub) -> dict[str, np.ndarray]:
    """Per pressure class, x̄: the class's average design over its environments' severities, averaged over the
    programs (the API's other inputs at their defaults): the fixed part of what the app shows."""
    out = {}
    sev_in = pub.spec.severity_input
    for lab, sev in zip(pub.classes.labels, pub.classes.severities, strict=True):
        sev = np.asarray(sev, float)
        frame = pd.DataFrame({**{k: np.full(len(sev), v) for k, v in pub.spec.defaults.items()}, sev_in: sev})
        out[lab] = np.mean([pub.design_at(p, frame).mean(0) for p in pub.programs], axis=0)
    return out


def _row(name, a, est, rb: Robust, df_contain) -> dict:
    se_m = float(np.sqrt(a @ rb.cov_model @ a))
    se_i = float(np.sqrt(a @ rb.cov_indep @ a))
    se1 = float(np.sqrt(a @ rb.cov_cr1 @ a))
    se2 = float(np.sqrt(a @ rb.cov_cr2 @ a))
    df = rb.df(a)
    tq = stats.t.ppf(0.975, df)
    tm = stats.t.ppf(0.975, df_contain)
    return {
        "term": name,
        "estimate": est,
        "se_model": se_m,
        "se_model_indep": se_i,
        "se_cr1": se1,
        "se_cr2": se2,
        "ratio_model": se2 / se_m,
        "ratio_indep": se2 / se_i,
        "df_cr2": df,
        "df_contain": float(df_contain),
        "ci_normal": [est - Z95 * se_m, est + Z95 * se_m],
        "ci_model_t": [est - tm * se_m, est + tm * se_m],
        "ci_cr2_t": [est - tq * se2, est + tq * se2],
    }


def study(crop: str) -> dict:
    import importlib

    mod = importlib.import_module(f"pipeline.fit.{crop}")
    pub = mod.published_model(gradients=False)
    f = pub.fit
    X, y, V = f.X, f.y, f.marginal_cov()
    rows = pub.rows
    clusters = _clusters(rows)
    groups = dict(f.group_labels)
    groups["program"] = f.program_labels
    ri = [f.fixed.index(c) for c in f.random]
    dfc = containment_df(X, groups, ri)
    contrasts = class_contrasts(pub)
    # the class contrasts' containment df: the smallest of the columns they use
    used = {k: np.abs(a) > 1e-12 for k, a in contrasts.items()}
    out = {
        "crop": crop,
        "n": int(f.n),
        "p": len(f.fixed),
        "groupings": {g: int(pd.Series(v).nunique()) for g, v in groups.items()},
        "components": f.components.to_dict("records"),
        "beta_check": None,
        "by": {},
    }
    for cl in CLUSTERINGS:
        rb = cr2(X, y, V, clusters[cl])
        if cl == "trial":  # the GLS here is the fit's own: β and its covariance should agree
            out["beta_check"] = {
                "max_abs_beta": float(np.max(np.abs(rb.beta - f.beta.to_numpy()))),
                "max_rel_cov": float(
                    np.max(np.abs(rb.cov_model - f.cov_beta.to_numpy()) / np.abs(f.cov_beta.to_numpy()).max())
                ),
            }
        coefs = [
            _row(t, e, float(rb.beta[j]), rb, dfc[j])
            for j, (t, e) in enumerate(zip(f.fixed, np.eye(len(f.fixed)), strict=True))
        ]
        classes = [
            _row(k, a, float(a @ rb.beta), rb, float(dfc[used[k]].min()) if used[k].any() else float(f.n))
            for k, a in contrasts.items()
        ]
        out["by"][cl] = {"clusters": rb.clusters, "coefficients": coefs, "classes": classes}
    return out


def _fmt_ci(ci) -> str:
    return f"[{ci[0]:.4g}, {ci[1]:.4g}]"


def markdown(res: dict) -> str:
    crop = res["crop"]
    lines = [
        f"# {crop}: cluster-robust (CR2) SEs of the yield model's fixed effects",
        "",
        "Exploratory (`pipeline/fit/explore/robust.py`; statistics ideas 1–2). The REML fit of the published "
        "model (the published numbers are the Bayesian posterior's; REML is what is checked). A diagnostic, "
        "not a gate.",
        "",
        f"Rows {res['n']}, fixed effects {res['p']}. Groupings (levels): "
        + ", ".join(f"{g} {k}" for g, k in res["groupings"].items())
        + ".",
        "",
        f"GLS check against the fit: max |Δβ| {res['beta_check']['max_abs_beta']:.2e}, "
        f"max relative Δ cov(β) {res['beta_check']['max_rel_cov']:.2e}.",
        "",
        "Columns: `se_model` the model's (XᵀV⁻¹X)⁻¹; `se_indep` the model's with the clusters taken as "
        "independent (what CR2 estimates if the model is right; module docstring); `se_cr1`, `se_cr2` the "
        "robust SEs; `cr2/model`, `cr2/indep` their ratios; `df` CR2's Satterthwaite df; `df_cont` the "
        "containment-style df for the model-based t. Intervals 95%: model normal, model t (df_cont), CR2 t (df).",
        "",
    ]
    for cl, r in res["by"].items():
        for what in ("coefficients", "classes"):
            title = "fixed effects" if what == "coefficients" else "class predictions (fixed part, x̄·β)"
            lines += [f"## By {cl} ({r['clusters']} clusters): {title}", ""]
            df = pd.DataFrame(r[what])
            t = pd.DataFrame(
                {
                    "term": df["term"],
                    "estimate": df["estimate"],
                    "se_model": df["se_model"],
                    "se_indep": df["se_model_indep"],
                    "se_cr1": df["se_cr1"],
                    "se_cr2": df["se_cr2"],
                    "cr2/model": df["ratio_model"],
                    "cr2/indep": df["ratio_indep"],
                    "df": df["df_cr2"],
                    "df_cont": df["df_contain"],
                    "95% normal": df["ci_normal"].map(_fmt_ci),
                    "95% model t": df["ci_model_t"].map(_fmt_ci),
                    "95% CR2 t": df["ci_cr2_t"].map(_fmt_ci),
                }
            )
            lines += [md_table(t, 3), ""]
    return "\n".join(lines)


def summary(results: list[dict]) -> pd.DataFrame:
    out = []
    for res in results:
        for cl, r in res["by"].items():
            for what in ("coefficients", "classes"):
                d = pd.DataFrame(r[what])
                out.append(
                    {
                        "crop": res["crop"],
                        "by": cl,
                        "of": what,
                        "J": r["clusters"],
                        "cr2/model median": d["ratio_model"].median(),
                        "cr2/model max": d["ratio_model"].max(),
                        "cr2/indep median": d["ratio_indep"].median(),
                        "cr2/indep max": d["ratio_indep"].max(),
                        "df min": d["df_cr2"].min(),
                        "df median": d["df_cr2"].median(),
                    }
                )
    return pd.DataFrame(out)


def main(argv: list[str]) -> None:
    crops = argv or list(CROPS)
    results = []
    for crop in crops:
        res = study(crop)
        out = ingest.BUILD / crop
        out.mkdir(parents=True, exist_ok=True)
        (out / "robust.json").write_text(json.dumps(res, indent=1, default=float))
        (out / "robust.md").write_text(markdown(res))
        print(f"{crop}: wrote {out / 'robust.md'}")
        results.append(res)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(summary(results).round(3).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:])
