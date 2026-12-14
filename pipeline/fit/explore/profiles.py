"""Exploratory (2026-12-14), not on the pipeline's path: what the data identify in each published yield model.

    uv run python -m pipeline.fit.explore.profiles [corn soybean alfalfa]   # corn about 10 min (parallel)

Two descriptive diagnostics of the published REML fit (`<crop>.published_model`, `meta.fit_meta`), from the
statistics ideas' item 4 (docs/plans/20261214-statistics-ideas.md):

(a) **Profile REML criterion** of each variance parameter: each grouping's SD, the program covariance's SDs,
the residual heterogeneity σ_r (all at the mean severity, z̄) and the heterogeneity's severity slope b
(D21). The parameter is held on a grid (0 to about 3× its estimate, plus the estimate) and the others are
re-optimised (bounded L-BFGS-B from the neighbouring grid point's solution, no polish, so a profile point
can sit slightly above the true profile). Δ = criterion − the fit's criterion. The 95% profile interval
holds Δ ≤ 3.84 (linear interpolation between grid points). At 0 an SD is on the boundary: the test of
"SD = 0" refers Δ(0) to a 50:50 mixture of χ²₀ and χ²₁ (reject at Δ > 2.71), so 0 is reported as inside
the interval when Δ(0) ≤ 2.71 even where Δ(0) > 2.71 would put it outside by the χ²₁ rule alone.

(b) **Multilevel I²** (Nakagawa & Santos 2012, the known-sampling-variance form used with metafor's
`rma.mv`): the typical sampling variance v̄ = (k − p) / tr(P), P = W − W X (Xᵀ W X)⁻¹ Xᵀ W, W = V₀⁻¹; then
each component's share σ²_c / (Σ σ² + v̄). Since D21 scales every grouping and the residual by
s = exp(b · (log(1 + S/k) − z̄)), the shares are evaluated at each pressure class's representative severity
(groupings and residual × s²; the program deviations are not scaled, and a program slope's variance is
G_jj times the mean of its column squared over the class's rows). Compared with `MetaFit.heterogeneity_share`
(field variance at z̄ / (field variance + mean V₀ᵢᵢ), program variance left out).

Writes `pipeline/build/<crop>/profiles.json`, `profiles.md` and `profiles.png`.
"""

from __future__ import annotations

import importlib
import json
import multiprocessing as mp
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import linalg, optimize, stats

from pipeline.fit import meta

ROOT = Path(__file__).resolve().parents[3]
CROPS = ("corn", "soybean", "alfalfa")
CHI2_95 = float(stats.chi2.ppf(0.95, 1))  # 3.84
MIX_95 = float(stats.chi2.ppf(0.90, 1))  # 2.71: the 50:50 χ²₀ : χ²₁ mixture's 5% point
GRID_POINTS = {"corn": 12, "soybean": 12, "alfalfa": 12}
EXTEND = {"corn": 3, "soybean": 3, "alfalfa": 3}  # times the upper grid may double to find Δ = 3.84
B_LABEL = "heterogeneity slope b on log(1 + S/k)"


# ── pure helpers (tested) ──


def typical_sampling_var(X: np.ndarray, blocks: list[np.ndarray], covs: list[np.ndarray]) -> float:
    """v̄ = (k − p) / tr(P), P = W − W X (XᵀWX)⁻¹ XᵀW, W = V₀⁻¹ with V₀ block-diagonal (`blocks[i]` row
    positions, `covs[i]` their covariance). The typical sampling variance of the multilevel I²."""
    X = np.asarray(X, float)
    k, p = X.shape
    WX = np.empty_like(X)
    trW = 0.0
    WW = np.zeros((p, p))  # Xᵀ W W X
    for b, c in zip(blocks, covs, strict=True):
        Wb = linalg.pinvh(np.asarray(c, float))
        trW += float(np.trace(Wb))
        WX[b] = Wb @ X[b]
    WW = WX.T @ WX
    XtWX = X.T @ WX
    tr_P = trW - float(np.trace(linalg.solve(XtWX, WW, assume_a="pos")))
    return float((k - p) / tr_P)


def i2_shares(variances: dict[str, float], v_typical: float) -> dict[str, float]:
    """Each component's share of the total variance Σ σ² + v̄ (multilevel I²), plus `total`, the share of
    all components together."""
    tot = sum(variances.values()) + v_typical
    out = {k: float(v / tot) for k, v in variances.items()}
    out["total"] = float(sum(variances.values()) / tot)
    return out


def profile_interval(values: np.ndarray, delta: np.ndarray, est: float, sd: bool) -> dict:
    """The 95% profile interval {Δ ≤ 3.84} from a grid (`values` sorted, Δ per value), linear interpolation
    between grid points, walking out from the estimate. `sd`: the parameter is an SD bounded at 0, so 0 is
    inside when Δ(0) ≤ 2.71 (mixture reference). A side whose grid never reaches 3.84 is open (None)."""
    values, delta = np.asarray(values, float), np.asarray(delta, float)
    i0 = int(np.argmin(np.abs(values - est)))

    def cross(rng):
        prev = i0
        for j in rng:
            if delta[j] > CHI2_95:
                d0, d1 = delta[prev], delta[j]
                return float(values[prev] + (CHI2_95 - d0) / (d1 - d0) * (values[j] - values[prev]))
            prev = j
        return None

    hi = cross(range(i0 + 1, len(values)))
    lo = cross(range(i0 - 1, -1, -1))
    d0, zero_in = None, None
    if sd and values[0] == 0.0:
        d0 = float(delta[0])
        zero_in = d0 <= MIX_95
        if (
            lo is None or zero_in
        ):  # Δ stays under 3.84 down to 0: every SD above 0 is inside, 0 itself by the mixture
            lo = 0.0
    return {"lo": lo, "hi": hi, "delta_at_0": d0, "zero_inside": zero_in}


# ── the problem ──


def problem(f: meta.MetaFit) -> meta._Problem:
    """The fit's REML problem, rebuilt from its pieces (as `meta.fit_meta` builds it)."""
    G = f.program_cov.to_numpy()
    cov = "unstructured" if np.abs(G - np.diag(np.diag(G))).max() > 0 else "diagonal"
    residual = f.components is not None and "residual" in set(f.components["component"])
    return meta._Problem(
        f.X, f.y, f.program_labels, [f.fixed.index(c) for c in f.random], f.group_labels, f.V0, cov,
        residual, f.method, het=f.het_b is not None,
    )  # fmt: skip


def parameters(prob: meta._Problem, random: list[str]) -> list[tuple[str, bool]]:
    """(name, is an SD) per θ entry; off-diagonal Cholesky entries (unstructured G) named but not profiled."""
    out = []
    for r, c in zip(*prob.tri, strict=True):
        out.append((f"program: {random[r]}" if r == c else f"program chol[{r},{c}]", r == c))
    out += [(g, True) for g in prob.group_levels]
    if prob.residual:
        out.append(("residual", True))
    if prob.het:
        out.append((B_LABEL, False))
    return out


_PROB: meta._Problem | None = None  # set before the pool forks


def _optimise_rest(prob, theta_start, i, value):
    free = [j for j in range(prob.n_theta) if j != i]
    full = np.array(theta_start, float)
    full[i] = value

    def f(x):
        t = full.copy()
        t[free] = x
        return prob.reml(t)

    x0 = np.clip(
        full[free],
        [prob.bounds[j][0] if prob.bounds[j][0] is not None else -np.inf for j in free],
        [prob.bounds[j][1] if prob.bounds[j][1] is not None else np.inf for j in free],
    )
    res = optimize.minimize(f, x0, method="L-BFGS-B", bounds=[prob.bounds[j] for j in free])
    t = full.copy()
    t[free] = res.x
    return float(res.fun), t, int(res.nfev)


def _profile_one(args):
    i, grid, theta_hat, crit_hat, extend, sd = args
    prob = _PROB
    t0 = time.time()
    unit = prob.scale if sd else 1.0
    est = float(theta_hat[i])
    points = {est: (crit_hat, theta_hat.copy(), 0)}
    up = sorted(v for v in grid if v > est)
    down = sorted((v for v in grid if v < est), reverse=True)
    nfev = 0
    for side in (up, down):
        start = theta_hat.copy()
        for v in side:
            c, start, n = _optimise_rest(prob, start, i, v)
            nfev += n
            points[v] = (c, start, n)
        # extend the upper side until Δ passes 3.84 (or the bound)
    hi_b = prob.bounds[i][1]
    for _ in range(extend):
        vmax = max(points)
        if points[vmax][0] - crit_hat > CHI2_95:
            break
        start = points[vmax][1]
        step = vmax - est if vmax > est else max(abs(est), 0.1)
        for v in (vmax + step, vmax + 2 * step):
            if hi_b is not None and v > hi_b:
                break
            c, start, n = _optimise_rest(prob, start, i, v)
            nfev += n
            points[v] = (c, start, n)
    vals = np.array(sorted(points))
    crit = np.array([points[v][0] for v in vals])
    return {
        "index": i,
        "theta": vals.tolist(),
        "value": (vals * unit).tolist(),
        "criterion": crit.tolist(),
        "delta": (crit - crit_hat).tolist(),
        "nfev": nfev,
        "seconds": time.time() - t0,
    }


def grid_for(i, sd, theta_hat, prob, n, post) -> list[float]:
    est = float(theta_hat[i])
    if sd:
        scale = prob.scale
        hi = 3 * est
        if post is not None:
            hi = max(hi, 1.5 * post["q97.5"] / scale)
        hi = max(hi, 0.25)  # in θ units: a quarter of the typical sampling SD
        return [float(v) for v in np.linspace(0.0, hi, n)]
    width = max(0.6, 4 * post["sd"]) if post is not None else 1.0
    lo, hi = meta.HET_BOUNDS
    grid = [float(v) for v in np.linspace(max(lo, est - width), min(hi, est + width), n)]
    if lo <= 0.0 <= hi and 0.0 not in grid:  # b = 0, one field SD for every severity (before D21)
        grid.append(0.0)
    return sorted(grid)


# ── I² ──


def i2_table(pub, prob, theta) -> tuple[pd.DataFrame, dict]:
    f = pub.fit
    X = f.X
    v_bar = typical_sampling_var(X, f.V0.blocks, f.V0.covs)
    v0 = f.V0.var
    G = f.program_cov.to_numpy()
    env = pub.rows.groupby(list(pub.spec.by), dropna=False)["severity_check"].transform("mean").to_numpy()
    code = pub.classes.code(env)
    b, zc, k = (f.het_b or 0.0), f.het_zc, f.het_k
    gv, rv = dict(f.group_var), f.sigma2
    rows = []
    cls = list(zip(pub.classes.labels, pub.classes.representative, strict=True))
    for j, (label, sev) in enumerate([*cls, ("at z̄ (mean severity, s = 1)", None)]):
        s2 = 1.0 if sev is None else float(np.exp(2 * b * (np.log1p(sev / k) - zc)))
        sel = (code == j) if sev is not None else np.ones(f.n, bool)
        var = {}
        for ti, term in enumerate(f.random):
            xj = X[sel, f.fixed.index(term)]
            var[f"program: {term}"] = float(G[ti, ti] * np.mean(xj**2))
        for g, v in gv.items():
            var[g] = float(v * s2)
        var["residual"] = float(rv * s2)
        sh = i2_shares(var, v_bar)
        v_cls = float(np.mean(v0[sel]))
        field = sum(v for kk, v in var.items() if not kk.startswith("program"))
        row = {
            "class": label,
            "severity": sev,
            "rows": int(sel.sum()),
            "s": float(np.sqrt(s2)),
            **{f"I2 {kk}": v for kk, v in sh.items()},
            "I2 field (groupings + residual)": field / (sum(var.values()) + v_bar),
            "v_class_mean": v_cls,
            "I2 total (class mean V0)": sum(var.values()) / (sum(var.values()) + v_cls),
            "field share (class mean V0, as heterogeneity_share)": field / (field + v_cls),
        }
        rows.append(row)
    summary = {
        "v_typical_P": v_bar,
        "sd_typical_P": float(np.sqrt(v_bar)),
        "v_mean_V0": float(np.mean(v0)),
        "v_median_V0": float(np.median(v0)),
        "heterogeneity_share": float(f.heterogeneity_share),
        "field share at z̄ with v̄ (P)": float(f.field_sd**2 / (f.field_sd**2 + v_bar)),
    }
    return pd.DataFrame(rows), summary


# ── a crop ──


def bayes_sds(crop: str) -> dict[str, dict]:
    p = ROOT / "pipeline" / "build" / crop / "bayes.json"
    if not p.exists():
        return {}
    return {r["component"]: r for r in json.loads(p.read_text())["sds"]}


def classify(name, sd, est_value, iv, tol) -> str:
    if iv["hi"] is None:
        return "flat (no upper bound on the grid)"
    if sd:
        if est_value < tol:
            return "boundary (estimate 0)"
        if iv["zero_inside"]:
            return "weak (0 inside)"
        if iv["delta_at_0"] is not None and iv["delta_at_0"] <= CHI2_95:
            return "identified, barely (0 excluded only by the mixture)"
        return "identified"
    if iv["lo"] is None:
        return "flat below"
    return "identified" if not (iv["lo"] <= 0.0 <= iv["hi"]) else "weak (0 inside)"


def run(crop: str, workers: int | None = None) -> dict:
    global _PROB
    t_all = time.time()
    mod = importlib.import_module(f"pipeline.fit.{crop}")
    t = time.time()
    pub = mod.published_model(gradients=False)
    t_fit = time.time() - t
    f = pub.fit
    prob = problem(f)
    theta_hat = np.asarray(f.theta, float)
    crit_hat = prob.reml(theta_hat)
    check = abs(crit_hat - f.reml)
    if check > 1e-6:
        raise RuntimeError(f"{crop}: rebuilt criterion {crit_hat} differs from the fit's {f.reml} by {check}")
    post = bayes_sds(crop)
    params = parameters(prob, list(f.random))
    jobs = []
    for i, (name, sd) in enumerate(params):
        if name.startswith("program chol"):
            continue
        g = grid_for(i, sd, theta_hat, prob, GRID_POINTS[crop], post.get(name))
        jobs.append((i, g, theta_hat, crit_hat, EXTEND[crop], sd))
    _PROB = prob
    t = time.time()
    ctx = mp.get_context("fork")
    with ProcessPoolExecutor(max_workers=workers or len(jobs), mp_context=ctx) as ex:
        results = list(ex.map(_profile_one, jobs))
    t_prof = time.time() - t
    tol = meta.BOUNDARY_TOL * prob.scale
    comps = []
    min_delta = 0.0
    for r in results:
        name, sd = params[r["index"]]
        est = float(theta_hat[r["index"]]) * (prob.scale if sd else 1.0)
        iv = profile_interval(np.array(r["value"]), np.array(r["delta"]), est, sd)
        pb = post.get(name)
        min_delta = min(min_delta, min(r["delta"]))
        delta_at = (
            {"0": iv["delta_at_0"], "p_mixture": 0.5 * float(stats.chi2.sf(iv["delta_at_0"], 1))}
            if iv["delta_at_0"] is not None
            else None
        )
        if not sd:  # b = 0 is interior: χ²₁
            d0 = (
                float(np.interp(0.0, r["value"], r["delta"]))
                if r["value"][0] <= 0 <= r["value"][-1]
                else None
            )
            delta_at = {"0": d0, "p_chi2_1": float(stats.chi2.sf(d0, 1)) if d0 is not None else None}
        comps.append(
            {
                "component": name,
                "sd": sd,
                "estimate": est,
                "interval": [iv["lo"], iv["hi"]],
                "zero_inside": iv["zero_inside"],
                "delta_at_0": delta_at,
                "status": classify(name, sd, est, iv, tol),
                "posterior": None if pb is None else {k: pb[k] for k in ("reml", "median", "q2.5", "q97.5")},
                "profile": {k: r[k] for k in ("value", "delta", "criterion", "nfev", "seconds")},
            }
        )
    i2, i2_summary = i2_table(pub, prob, theta_hat)
    out = {
        "crop": crop,
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "n": f.n,
        "fixed": list(f.fixed),
        "random": list(f.random),
        "groups": list(f.group_labels),
        "reml": f.reml,
        "rebuilt_reml_abs_diff": check,
        "min_profile_delta": min_delta,
        "scale_typical_sampling_sd": prob.scale,
        "het": {"b": f.het_b, "zc": f.het_zc, "k": f.het_k},
        "classes": {"labels": pub.classes.labels, "representative": pub.classes.representative},
        "components": comps,
        "i2": i2.to_dict(orient="records"),
        "i2_summary": i2_summary,
        "seconds": {"fit": t_fit, "profiles": t_prof, "total": time.time() - t_all},
        "settings": {"grid_points": GRID_POINTS[crop], "extend": EXTEND[crop], "workers": len(jobs)},
    }
    d = ROOT / "pipeline" / "build" / crop
    (d / "profiles.json").write_text(json.dumps(out, indent=1, default=float))
    (d / "profiles.md").write_text(markdown(out))
    plot(out, d / "profiles.png")
    return out


# ── output ──


def _f(x, nd=4):
    return "–" if x is None else f"{x:.{nd}f}"


def markdown(o: dict) -> str:
    L = [
        f"# {o['crop'].capitalize()}: profile REML and multilevel I² (exploratory)",
        "",
        f"Generated {o['generated']} by `pipeline/fit/explore/profiles.py` from `{o['crop']}.published_model`"
        f" ({o['n']} rows; fixed {', '.join(o['fixed'])}; program deviations on {', '.join(o['random'])};"
        f" groupings {', '.join(o['groups'])}). Descriptive, not on the pipeline's path.",
        "",
        f"- REML criterion {o['reml']:.4f}; the rebuilt problem reproduces it to {o['rebuilt_reml_abs_diff']:.1e}."
        f" Lowest profile Δ found: {o['min_profile_delta']:.2e} (negative: a point beat the published fit).",
        "- SDs on the benefit scale (proportion), at the mean severity z̄. Interval: Δ ≤ 3.84, linear between"
        " grid points; for an SD, 0 is inside when Δ(0) ≤ 2.71 (50:50 χ²₀ : χ²₁ mixture), and p(0) is that"
        " mixture's p-value. b's Δ(0) is referred to χ²₁. Profile points come from L-BFGS-B alone (warm-started"
        " from the neighbour), so each can sit slightly above the true profile: intervals are, if anything,"
        ' a little narrow. "–" for an end: Δ never reached 3.84 on the grid; "(0": Δ < 3.84 down to 0'
        " but Δ(0) > 2.71, so every positive SD near 0 is inside and 0 itself is not.",
        f"- Run: fit {o['seconds']['fit']:.0f} s, profiles {o['seconds']['profiles']:.0f} s"
        f" ({o['settings']['workers']} processes).",
        "",
        "## (a) Profile REML",
        "",
        "| component | REML | profile 95% | Δ(0) | p(0) | posterior median [95%] | reading |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for c in o["components"]:
        lo, hi = c["interval"]
        d0 = c["delta_at_0"] or {}
        p0 = d0.get("p_mixture", d0.get("p_chi2_1"))
        pb = c["posterior"]
        post = "–" if pb is None else f"{pb['median']:.4f} [{pb['q2.5']:.4f}, {pb['q97.5']:.4f}]"
        left = "(" if c.get("zero_inside") is False and lo == 0.0 else "["
        L.append(
            f"| {c['component']} | {c['estimate']:.4f} | {left}{_f(lo)}, {_f(hi)}] | {_f(d0.get('0'), 2)} |"
            f" {_f(p0, 3)} | {post} | {c['status']} |"
        )
    s = o["i2_summary"]
    L += [
        "",
        "## (b) Multilevel I² by pressure class",
        "",
        f"Typical sampling variance v̄ = (k − p)/tr(P) = {s['v_typical_P']:.3g} (SD {s['sd_typical_P']:.4f});"
        f" mean V₀ᵢᵢ {s['v_mean_V0']:.3g}, median {s['v_median_V0']:.3g}. `MetaFit.heterogeneity_share`"
        f" {s['heterogeneity_share']:.3f} (field variance at z̄ over field + mean V₀ᵢᵢ); the same with v̄:"
        f" {s['field share at z̄ with v̄ (P)']:.3f}.",
        "",
        "Shares of Σσ² + v̄ (percent). Groupings and residual scaled by s² at the class's representative"
        " severity; the program slope's variance is G_jj × mean x² over the class's rows. Last columns: the"
        " total with the class's own mean V₀ᵢᵢ instead of v̄, and the field-only share as"
        " `heterogeneity_share` defines it, by class.",
        "",
    ]
    df = pd.DataFrame(o["i2"])
    share_cols = [c for c in df.columns if c.startswith("I2 ") and c not in ("I2 total (class mean V0)",)]
    head = ["class", "S", "s", *[c[3:] for c in share_cols], "total (class V₀)", "field share (class V₀)"]
    L.append("| " + " | ".join(head) + " |")
    L.append("| " + " | ".join(["---"] * len(head)) + " |")
    for r in o["i2"]:
        sev = r["severity"]
        sev = "z̄" if sev is None or not np.isfinite(sev) else f"{sev:.1f}"
        cells = [r["class"], sev, f"{r['s']:.2f}"]
        cells += [f"{100 * r[c]:.1f}" for c in share_cols]
        cells += [
            f"{100 * r['I2 total (class mean V0)']:.1f}",
            f"{100 * r['field share (class mean V0, as heterogeneity_share)']:.1f}",
        ]
        L.append("| " + " | ".join(cells) + " |")
    L.append("")
    return "\n".join(L)


def plot(o: dict, path: Path) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    comps = o["components"]
    n = len(comps)
    ncol = 3
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(4 * ncol, 3 * nrow), squeeze=False)
    for ax, c in zip(axes.ravel(), comps, strict=False):
        p = c["profile"]
        ax.plot(p["value"], p["delta"], "o-", color="#1f5f3a", ms=3, lw=1.2)
        ax.axhline(CHI2_95, color="#888", lw=0.8, ls="--")
        if c["sd"]:
            ax.axhline(MIX_95, color="#bbb", lw=0.8, ls=":")
        ax.axvline(c["estimate"], color="#1f5f3a", lw=0.6)
        pb = c["posterior"]
        if pb is not None:
            ax.axvspan(pb["q2.5"], pb["q97.5"], color="#c8a400", alpha=0.15, lw=0)
        ax.set_ylim(-0.5, max(8.0, min(20.0, max(p["delta"]) * 1.05)))
        ax.set_title(c["component"].replace(B_LABEL, "heterogeneity slope b"), fontsize=9)
        ax.set_xlabel("b" if not c["sd"] else "SD (benefit, at z̄)", fontsize=8)
        ax.set_ylabel("Δ −2 log RL", fontsize=8)
        ax.tick_params(labelsize=7)
    for ax in axes.ravel()[n:]:
        ax.set_visible(False)
    fig.suptitle(f"{o['crop']}: profile REML (dashed 3.84, dotted 2.71; band: posterior 95%)", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main(argv: list[str]) -> None:
    crops = argv or list(CROPS)
    for crop in crops:
        o = run(crop)
        print(f"{crop}: {o['seconds']['total']:.0f} s → pipeline/build/{crop}/profiles.md")


if __name__ == "__main__":
    main(sys.argv[1:])
