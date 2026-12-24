"""What corn's random disease slopes stand for (plan 12, item 13), exploratory.

    CPN_FIT_WORKERS=6 OMP_NUM_THREADS=1 uv run python -m pipeline.fit.explore.corn_slope_split
    … corn_slope_split simulate [data sets per truth, default 100]   # then rerun the first for the report

The published slopes (D30 by site, D46 by year) are on the whole disease term x = g(S) − g(θS): a site where
a point of disease costs more yield. A reviewer split x in two and found the site's variation on one part:

- **severity**, x_A: the term an average program would have in that trial (the mean over the 19 published
  programs of their x at the trial's severity and disease mix), the same for every row of a trial;
- **departure**, x_D = x − x_A: how much more or less disease this program averts than the average one.

Each variant puts independent site and year slopes on x (`whole`, as published), on either part or on both;
the fixed effects (intercept, x, inoculated), the program deviations, groupings and severity function are
the published ones, so the REML criteria compare. `whole + departure` nests both `whole` and `departure`.
`meta.fit_meta` takes slopes on fixed columns only, so the fits here use its `_Problem` directly (`fit_split`);
`whole` must reproduce the published fit (checked).

Reported: criteria; component SDs; leave-trial-out; CR2 / model SE of the disease slope; each variant's field
SD and served answer at moderate and high (its variance put on the part it belongs to, `cpn_roi.roi.economics`
over the class's severities, REML); the trials' raw patterns: the spread of trial means beside each variant's,
and each trial's own slope on x_D, for its yield and for its rated disease.

`simulate` draws data sets from the fitted `whole` and `departure` models on the trials' own design and fits
the variants to each: how often a true whole-term slope looks like the reviewer's finding, and the reverse.

Not on the pipeline's path: nothing is published from it. Writes pipeline/build/corn/slope_split.md and .json
(and slope_split_sim.json).
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import linalg, optimize

from cpn_roi import roi, service
from cpn_roi.params import load_params
from cpn_roi.products import load_products
from pipeline import ingest
from pipeline.fit import corn, pool, prepare, response
from pipeline.fit.explore import robust
from pipeline.fit.explore.corn_damage_k import PUBLISHED_K, as_params, fit_rows, form, optimise, serve
from pipeline.fit.meta import _Problem
from pipeline.fit.report import md_table

OUT = ingest.BUILD / "corn"
TERM = "disease_diff"
W, A, D = "whole", "severity", "departure"
VARIANTS: dict[str, tuple[tuple[str, str], ...]] = {
    "whole (published)": (("site", W), ("year", W)),
    "none": (),
    "severity": (("site", A), ("year", A)),
    "departure": (("site", D), ("year", D)),
    "severity + departure": (("site", A), ("site", D), ("year", A), ("year", D)),
    "whole + departure": (("site", W), ("site", D), ("year", W), ("year", D)),
    "site departure, year whole": (("site", D), ("year", W)),
    "site departure, year severity": (("site", D), ("year", A)),
    "site whole, year departure": (("site", W), ("year", D)),
}
SIM_VARIANTS = ("whole (published)", "departure", "severity + departure")
SIM_TRUTHS = ("whole (published)", "departure")
SEED = 20261224
CLASSES = ("moderate", "high")


@dataclass
class Data:
    rows: pd.DataFrame
    X: pd.DataFrame
    parts: dict[str, np.ndarray]
    S: object
    groups: dict[str, np.ndarray]
    labels: dict[str, np.ndarray]


@dataclass
class SplitFit:
    """What `response.loto`, `robust.cr2` and the predictions below read, for one variant."""

    slopes: tuple[tuple[str, str], ...]
    reml: float
    theta: np.ndarray
    fixed: list[str]
    beta: np.ndarray
    cov: np.ndarray
    X: np.ndarray
    y: np.ndarray
    V: np.ndarray
    group_sd: dict[str, float]
    slope_sd: dict[tuple[str, str], float]
    program_sd: np.ndarray
    residual_sd: float
    het_b: float
    zc: float
    coef: dict[str, np.ndarray]
    coef_cov: dict[str, np.ndarray]
    group_labels: dict[str, np.ndarray] = field(default_factory=dict)

    def marginal_cov(self) -> np.ndarray:
        return self.V

    def sigma(self, severity) -> np.ndarray:
        """The groupings' and residual's field SD at a severity (without the slopes)."""
        v = sum(s**2 for s in self.group_sd.values()) + self.residual_sd**2
        return np.sqrt(v) * np.exp(self.het_b * (np.log1p(severity) - self.zc))

    def slope_var(self, part: str) -> float:
        return sum(s**2 for (_, p), s in self.slope_sd.items() if p == part)


def load(constant_average: bool = False) -> Data:
    """The published rows and design, with the term split. `constant_average`: the severity part at one
    average θ for every trial (the programs' mean over the trials' mix) instead of at the trial's mix."""
    rows, nuisance = fit_rows()
    spec = corn.spec(form(PUBLISHED_K), nuisance)
    X = spec.design(rows)
    theta = {k: t.table["theta"].dropna() for k, t in spec.thetas(rows).items()}
    programs = sorted(rows["published"].unique())
    if constant_average:
        s = rows["severity_check"].to_numpy(float)
        th = float(theta[corn.MIX][programs].mean())
        a = (response.transform(s, "log", PUBLISHED_K) - response.transform(th * s, "log", PUBLISHED_K)) / 100
    else:
        a = np.mean(
            [spec.design(spec.covariates(rows.assign(published=p), theta))[TERM] for p in programs], axis=0
        )
    x = X[TERM].to_numpy(float)
    return Data(
        rows, X, {W: x, A: np.asarray(a), D: x - a},
        prepare.benefit_sampling_cov(rows, variance="moderated"),
        {k: np.asarray(v).astype(str) for k, v in prepare.random_groups(rows).items()},
        {k: np.asarray(v).astype(str) for k, v in prepare.random_groups(rows, drop=False).items()},
    )  # fmt: skip


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x**2)))


def slope_sds(prob: _Problem, th: np.ndarray, d: Data, slopes: tuple[tuple[str, str], ...]) -> list[float]:
    """The slopes' SDs on the disease term's scale (`problem` scales their columns)."""
    raw = prob.group_sd(th)[len(d.groups) :]
    return [float(s) / rms(d.parts[p]) for (_, p), s in zip(slopes, raw, strict=True)]


def problem(d: Data, slopes: tuple[tuple[str, str], ...], split_fixed: bool = False) -> _Problem:
    """The slopes' columns are scaled to a root mean square of 1, so that every SD searched is of one size:
    unscaled, the quasi-Newton search stops at its start on the severity part. The criterion is the same."""
    X = d.X.assign(**{D: d.parts[D]}) if split_fixed else d.X
    return _Problem(
        X.to_numpy(float), d.rows["yield_benefit"].to_numpy(float), d.rows["published"].to_numpy(str),
        [0, list(X.columns).index(TERM)], d.groups, d.S, "diagonal", True,
        slopes={f"{g} × {p}": (d.labels[g], d.parts[p] / rms(d.parts[p])) for g, p in slopes},
    )  # fmt: skip


def fit_split(d: Data, slopes: tuple[tuple[str, str], ...], split_fixed: bool = False) -> SplitFit:
    prob = problem(d, slopes, split_fixed)
    th, crit = optimise(prob, full=slopes == VARIANTS["whole (published)"])
    sds, rs, ssd = prob.group_sd(th), prob.row_scale(th), slope_sds(prob, th, d, slopes)
    rv, psd = prob.resid_var(th), np.diag(prob.T(th))
    X = (d.X.assign(**{D: d.parts[D]}) if split_fixed else d.X).to_numpy(float)
    y, n = d.rows["yield_benefit"].to_numpy(float), len(d.rows)
    prog = d.rows["published"].to_numpy(str)
    ri = [0, list(d.X.columns).index(TERM)]
    G = np.diag(psd**2)
    V = d.S.dense() + rv * np.diag(rs**2)
    same = prog[:, None] == prog[None, :]
    for j, k in enumerate(ri):
        V += psd[j] ** 2 * np.outer(X[:, k], X[:, k]) * same
    names = list(d.groups)
    for g, sd in zip(names, sds, strict=False):
        V += sd**2 * np.outer(rs, rs) * (d.groups[g][:, None] == d.groups[g][None, :])
    for (g, p), sd in zip(slopes, ssd, strict=True):
        V += sd**2 * np.outer(d.parts[p], d.parts[p]) * (d.labels[g][:, None] == d.labels[g][None, :])
    cf = linalg.cho_factor(V, lower=True)
    ViX = linalg.cho_solve(cf, X)
    Phi = linalg.inv(X.T @ ViX)
    beta = Phi @ (ViX.T @ y)
    r = linalg.cho_solve(cf, y - X @ beta)
    coef, ccov = {}, {}
    for p in np.unique(prog):
        Z = np.zeros((n, X.shape[1]))
        Z[np.ix_(prog == p, ri)] = X[np.ix_(prog == p, ri)]
        Gp = np.zeros((X.shape[1], X.shape[1]))
        Gp[np.ix_(ri, ri)] = G
        K = Gp @ Z.T
        M = np.eye(X.shape[1]) - K @ ViX
        coef[p] = beta + K @ r
        ccov[p] = M @ Phi @ M.T + Gp - K @ linalg.cho_solve(cf, K.T)
    return SplitFit(
        slopes, crit, th, [*d.X.columns, *([D] if split_fixed else [])], beta, Phi, X, y, V,
        dict(zip(names, map(float, sds), strict=False)),
        dict(zip(slopes, ssd, strict=True)),
        psd, float(np.sqrt(rv)), prob.het_b(th), prob.zc, coef, ccov, d.groups,
    )  # fmt: skip


# ── what a variant would serve ──


def served(f: SplitFit) -> dict[str, pd.DataFrame]:
    """Per class, each program's net and chance at the default inputs with each slope's variance on its own
    part of the term, over the class's severities; REML's coefficients, θ's gradient left out."""
    pa = load_params("corn")
    values = {k: v.default for k, v in pa.inputs.items()}
    pr = service.pricing(catalog=load_products())
    th = {p.name: p.theta["severity"] for p in pa.programs}
    g = lambda v: PUBLISHED_K * np.log1p(v / PUBLISHED_K) / 100  # noqa: E731
    out = {}
    for c in CLASSES:
        s = np.asarray(pa.pressure_class(c).severities, float)
        xs = {p: g(s) - g(t * s) for p, t in th.items()}
        xa = np.mean(list(xs.values()), axis=0)
        recs = []
        for p in pa.programs:
            x = xs[p.name]
            b, C = f.coef[p.name][:2], f.coef_cov[p.name][:2, :2]
            dx = -s / (1 + th[p.name] * s / PUBLISHED_K) / 100 * b[1] * p.theta_se["severity"]
            Xp = np.column_stack([np.ones(len(s)), x])
            se2 = np.einsum("ij,jk,ik->i", Xp, C, Xp) + dx**2
            slope = f.slope_var(W) * x**2 + f.slope_var(A) * xa**2 + f.slope_var(D) * (x - xa) ** 2
            F2 = f.sigma(s) ** 2 + slope
            nodes = tuple(
                roi.Benefit(mean=float(m), se=float(np.sqrt(v)), field_sd=float(np.sqrt(w)), scale="log")
                for m, v, w in zip(Xp @ b, se2, F2, strict=True)
            )
            xm = Xp.mean(0)
            cost = service.program_cost(p.parts, pr.prices) + values["application_cost"] * p.applications
            e = roi.economics(
                roi.Benefit(
                    mean=float(xm @ b), se=float(np.sqrt(xm @ C @ xm + dx.mean() ** 2)),
                    field_sd=float(np.sqrt(F2.mean())), nodes=nodes, scale="log",
                ),
                crop_yield=values["yield"], price=values["price"], total_cost=cost,
            )  # fmt: skip
            recs.append(
                {
                    "program": p.name, "net": e.net_benefit, "lo": e.net_benefit_low, "hi": e.net_benefit_high,
                    "chance": e.breakeven_probability, "field_sd": float(np.sqrt(F2.mean())),
                    "slope_sd": float(np.sqrt(slope.mean())),
                }
            )  # fmt: skip
        out[c] = pd.DataFrame(recs)
    return out


# ── the trials' raw patterns ──


def trial_spread(d: Data, f: SplitFit) -> list[dict]:
    """By pressure class, the naturally infected trials' mean residuals (observed less x · β, no program or
    environment effect) against the variant's own SD for them, both with the plots' sampling error in."""
    r = f.y - f.X @ f.beta
    t = d.rows["trial_id"].to_numpy(str)
    natural = d.rows["inoculated"].to_numpy(float) == 0
    recs = []
    for lab in np.unique(t[natural]):
        i = np.flatnonzero(t == lab)
        recs.append(
            (d.rows["severity_check"].to_numpy(float)[i].mean(), r[i].mean(), f.V[np.ix_(i, i)].mean())
        )
    a = np.array(recs)
    code = response.class_codes(a[:, 0], corn.CLASS_CUTS)
    return [
        {
            "class": lab.split(" (")[0],
            "trials": int((code == j).sum()),
            "observed": float(np.sqrt(np.mean(a[code == j, 1] ** 2))),
            "model": float(np.sqrt(np.mean(a[code == j, 2]))),
        }
        for j, lab in enumerate(corn.CLASS_LABELS)
    ]


def trial_slopes(d: Data) -> tuple[pd.DataFrame, dict]:
    """Each trial's own slope of benefit on x_D (its rows' V₀ known, its mean free: only comparisons between
    programs inside the trial), and of the disease its plots showed averted, g(S) − g(S treated), on x_D."""
    V0 = d.S.dense()
    g = lambda v: response.transform(np.asarray(v, float), "log", PUBLISHED_K) / 100  # noqa: E731
    seen = g(d.rows["severity_check"]) - g(d.rows["severity_treated_obs"])
    t, xd, y = d.rows["trial_id"].to_numpy(str), d.parts[D], d.rows["yield_benefit"].to_numpy(float)
    x, inoc = d.parts[W], d.rows["inoculated"].to_numpy(float)
    recs = []
    for lab in np.unique(t):
        i = np.flatnonzero(t == lab)
        if len(i) < 4 or np.ptp(xd[i]) < 0.005:
            continue
        Vi = linalg.inv(V0[np.ix_(i, i)] + 0.010**2 * np.eye(len(i)))  # the published residual SD
        X = np.column_stack([np.ones(len(i)), xd[i]])
        C = linalg.inv(X.T @ Vi @ X)
        b = C @ X.T @ Vi @ y[i]
        # the trial's level where its error is independent of its slope's: the precision-weighted mean row
        w1 = Vi.sum(0) / Vi.sum()
        ok = np.isfinite(seen[i]).all()
        lam = np.polyfit(xd[i], seen[i], 1)[0] if ok else np.nan
        recs.append(
            {
                "trial": lab, "site": d.labels["site"][i[0]], "year": d.labels["year"][i[0]],
                "severity": float(d.rows["severity_check"].to_numpy(float)[i].mean()),
                "slope": b[1], "se": float(np.sqrt(C[1, 1])), "seen": float(lam),
                "level": float(w1 @ y[i]), "level_var": float(1 / Vi.sum()), "x": float(w1 @ x[i]),
                "inoculated": float(inoc[i][0]),
            }
        )  # fmt: skip
    s = pd.DataFrame(recs)
    w = 1 / s["se"] ** 2
    mean = float((w * s["slope"]).sum() / w.sum())
    Q = float((w * (s["slope"] - mean) ** 2).sum())
    tau2 = max(0.0, (Q - len(s) + 1) / float(w.sum() - (w**2).sum() / w.sum()))
    # does the spread belong to the site? Q between sites on weights with the trials' own spread in
    ws = 1 / (s["se"] ** 2 + tau2)
    m2 = float((ws * s["slope"]).sum() / ws.sum())
    by = {}
    for g_ in ("site", "year"):
        gs = pd.DataFrame({"g": s[g_], "w": ws, "wy": ws * s["slope"]}).groupby("g").sum()
        qb = float((gs["w"] * (gs["wy"] / gs["w"] - m2) ** 2).sum())
        by[g_] = {"Q": qb, "df": len(gs) - 1}
    # where better control pays more than usual, is the trial's whole benefit larger too? Yes if a point of
    # disease costs more there (`whole`), no if only the departure varies: the level on x and on the trial's
    # own slope (shrunk to its reliability) times x; the coefficient is near 1 if the slope is all shared
    own = tau2 / (tau2 + s["se"] ** 2) * (s["slope"] - m2) if tau2 > 0 else 0 * s["slope"]
    Zl = np.column_stack([np.ones(len(s)), s["inoculated"], s["x"], own * s["x"]])
    wl = 1 / (s["level_var"].to_numpy() + 0.03**2)
    Cl = np.linalg.pinv(Zl.T @ (Zl * wl[:, None]))
    bl = Cl @ Zl.T @ (wl * s["level"].to_numpy())
    e = (s["level"].to_numpy() - Zl @ bl) * wl
    vl = Cl @ (Zl.T * e**2) @ Zl @ Cl  # robust to the trials' unequal spread
    k = s["seen"].notna()
    # the yield slope on the disease slope seen, weighted: does better-separated control pay more there?
    Z = np.column_stack([np.ones(int(k.sum())), s.loc[k, "seen"]])
    wk = ws[k].to_numpy()
    C = linalg.inv(Z.T @ (Z * wk[:, None]))
    b = C @ Z.T @ (wk * s.loc[k, "slope"].to_numpy())
    return s, {
        "trials": len(s), "mean": m2, "mean_se": float(np.sqrt(1 / ws.sum())), "Q": Q, "tau": float(np.sqrt(tau2)),
        "between": by, "shared": [float(bl[3]), float(np.sqrt(vl[3, 3]))], "seen_median": float(s["seen"].median()),
        "seen_quartiles": [float(v) for v in s["seen"].quantile([0.25, 0.75])],
        "on_seen": [float(b[1]), float(np.sqrt(C[1, 1]))],
    }  # fmt: skip


# ── the simulation ──


def _sim(args: tuple) -> dict:
    d, truth, mean, L, seed = args
    rng = np.random.default_rng(seed)
    y = mean + L @ rng.standard_normal(len(mean))
    sim = Data(d.rows.assign(yield_benefit=y), d.X, d.parts, d.S, d.groups, d.labels)
    raw = trial_slopes(sim)[1]
    out = {"truth": truth, "seed": seed}
    out["raw"] = {"shared": raw["shared"][0], "site_Q": raw["between"]["site"]["Q"], "tau": raw["tau"]}
    for v in SIM_VARIANTS:
        prob = problem(sim, VARIANTS[v])
        fit = optimize.minimize(
            prob.reml, prob.theta0 * 0.25, method="L-BFGS-B", bounds=prob.bounds, options={"ftol": 1e-9}
        )
        th, crit = prob.canonical(fit.x), float(fit.fun)
        sds = slope_sds(prob, th, sim, VARIANTS[v])
        out[v] = {
            "reml": crit,
            **{f"{g} {p}": float(s) for (g, p), s in zip(VARIANTS[v], sds, strict=True)},
        }
    return out


def simulate(n: int) -> None:
    t0 = time.time()
    d = load()
    fits = dict(zip(SIM_TRUTHS, pool.each(lambda v: fit_split(d, VARIANTS[v]), SIM_TRUTHS), strict=True))
    jobs = []
    for j, (v, f) in enumerate(fits.items()):
        L = linalg.cholesky(f.V, lower=True)
        jobs += [(d, v, f.X @ f.beta, L, [SEED, j, i]) for i in range(n)]
    done = pool.each(_sim, jobs)
    (OUT / "slope_split_sim.json").write_text(json.dumps(done, indent=1, default=float))
    print(OUT / "slope_split_sim.json", f"{time.time() - t0:.0f} s")


def sim_table(sims: list[dict], obs: dict[str, dict]) -> pd.DataFrame:
    """The simulated data sets beside the trials' own fits: criterion differences and the split's SDs."""
    wh, dep, both = SIM_VARIANTS

    def stats(r: dict) -> dict:
        return {
            "whole − departure (REML)": r[wh]["reml"] - r[dep]["reml"],
            "whole − both parts": r[wh]["reml"] - r[both]["reml"],
            "site SD, severity part": r[both]["site severity"],
            "site SD, departure part": r[both]["site departure"],
            "year SD, severity part": r[both]["year severity"],
            "year SD, departure part": r[both]["year departure"],
            "raw: level on the trial's own slope": r["raw"]["shared"],
            "raw: Q between sites of the trials' slopes": r["raw"]["site_Q"],
        }

    o = stats(obs)
    rows = []
    for k in o:
        row = {"statistic": k, "the trials": f"{o[k]:.2f}"}
        for t in SIM_TRUTHS:
            v = np.array([stats(r)[k] for r in sims if r["truth"] == t])
            lo, med, hi = np.quantile(v, [0.05, 0.5, 0.95])
            row[f"true: {t}"] = (
                f"{med:.2f} ({lo:.2f} to {hi:.2f}); at or below the trials' {np.mean(v <= o[k] + 0.005):.0%}"
            )
        rows.append(row)
    for t in SIM_TRUTHS:
        s = [stats(r) for r in sims if r["truth"] == t]
        rows.append(
            {
                "statistic": f"n, true {t}: site SD on severity under 0.05 and on departure over 0.4",
                "the trials": "",
                f"true: {t}": f"{np.mean([x['site SD, severity part'] < 0.05 and x['site SD, departure part'] > 0.4 for x in s]):.0%} of {len(s)}",
            }
        )
    return pd.DataFrame(rows).fillna("")


# ── the report ──


def _one(job: tuple[str, str]) -> dict:
    name, kind = job
    d = load(constant_average=kind == "constant")
    f = fit_split(d, VARIANTS[name], split_fixed=kind == "split fixed")
    i = f.fixed.index(TERM)
    out = {
        "variant": name, "kind": kind, "reml": f.reml, "het_b": f.het_b, "residual": f.residual_sd,
        "beta": dict(zip(f.fixed, map(float, f.beta), strict=True)),
        "se": dict(zip(f.fixed, map(float, np.sqrt(np.diag(f.cov))), strict=True)),
        "groups": f.group_sd, "slopes": {f"{g} {p}": s for (g, p), s in f.slope_sd.items()},
        "sigma": {str(s): float(f.sigma(s)) for s in (0.0, 9.65, 36.625)},
    }  # fmt: skip
    if kind == "main":
        out["loto"] = response.loto(f).per_trial.set_index("trial")["log_score"].to_dict()
        cr = {}
        for g in ("trial", "site", "year"):
            r = robust.cr2(f.X, f.y, f.V, d.labels[g])
            cr[g] = float(np.sqrt(r.cov_cr2[i, i] / r.cov_model[i, i]))
        out |= {"cr2": cr, "spread": trial_spread(d, f)}
        out["served"] = {c: t.to_dict("records") for c, t in served(f).items()}
    return out


def markdown(res: dict) -> str:
    main = [r for r in res["fits"] if r["kind"] == "main"]
    pub = main[0]
    base = pd.Series(pub["loto"])
    t1, t2, t3 = [], [], []
    for r in main:
        dl = (pd.Series(r["loto"]) - base).dropna()
        sl = r["slopes"]
        t1.append(
            {
                "slopes on": r["variant"],
                "REML vs published": f"{r['reml'] - pub['reml']:+.1f}",
                "variances": len(sl),
                "site SD": ", ".join(f"{k.split()[1]} {v:.2f}" for k, v in sl.items() if k.startswith("site")),
                "year SD": ", ".join(f"{k.split()[1]} {v:.2f}" for k, v in sl.items() if k.startswith("year")),
                "trial SD": f"{r['groups']['trial']:.4f}",
                "b": f"{r['het_b']:.2f}",
                "disease slope": f"{r['beta'][TERM]:.3f} ± {r['se'][TERM]:.3f}",
                "CR2 / model SE by trial, site, year": " / ".join(f"{r['cr2'][g]:.2f}" for g in ("trial", "site", "year")),
                "leave-trial-out vs published": "" if r is pub else f"{dl.sum():+.1f} ± {np.sqrt(len(dl)) * dl.std(ddof=1):.1f}",
            }
        )  # fmt: skip
        row = {"slopes on": r["variant"]}
        for c in CLASSES:
            s = pd.DataFrame(r["served"][c]).sort_values("net", ascending=False)
            p0 = pd.DataFrame(pub["served"][c]).set_index("program")
            dn = s.set_index("program")["net"] - p0["net"]
            dc = s.set_index("program")["chance"] - p0["chance"]
            row |= {
                f"{c}: field SD, median (range)": f"{s['field_sd'].median():.4f} ({s['field_sd'].min():.4f}–{s['field_sd'].max():.4f})",
                f"{c}: chance, median (range)": f"{s['chance'].median():.2f} ({s['chance'].min():.2f}–{s['chance'].max():.2f})",
                f"{c}: chance moves": f"{dc.min():+.3f} to {dc.max():+.3f}",
                f"{c}: net moves": f"{dn.min():+.2f} to {dn.max():+.2f}",
                f"{c}: median ± ($)": f"{((s['hi'] - s['lo']) / 2).median():.1f}",
                f"{c}: pay": int((s["net"] > 0).sum()),
            }  # fmt: skip
        t2.append(row)
        t3.append(
            {"slopes on": r["variant"]}
            | {f"{q['class']} ({q['trials']})": f"{100 * q['observed']:.1f} / {100 * q['model']:.1f}" for q in r["spread"]}
        )  # fmt: skip
    other = [
        {
            "fit": {"constant": "one average θ for every trial", "split fixed": "fixed slopes for x and x_D"}[r["kind"]],
            "slopes on": r["variant"],
            "REML": f"{r['reml']:.1f}",
            "slope SDs": ", ".join(f"{k} {v:.2f}" for k, v in r["slopes"].items()),
            "fixed slope, departure less severity": f"{r['beta'][D]:+.2f} ± {r['se'][D]:.2f}" if D in r["beta"] else "",
        }
        for r in res["fits"]
        if r["kind"] != "main"
    ]  # fmt: skip
    raw = res["trial_slopes"]
    lines = [
        "# Corn: what the random disease slopes stand for (exploratory)",
        "",
        "Module docstring: `pipeline/fit/explore/corn_slope_split.py`. REML; same rows and fixed effects.",
        "",
        "## Fits",
        "",
        f"Published structure: REML {pub['reml']:.3f} (`published._fit`: {res['published_reml']:.3f}); its served "
        f"nets here and through the service differ by at most ${res['served_check']:.3f}.",
        "",
        md_table(pd.DataFrame(t1)),
        "## What each would serve (REML, $/acre at the defaults)",
        "",
        *[
            f"**{c.capitalize()}**\n\n"
            + md_table(
                pd.DataFrame(t2)[["slopes on", *[k for k in t2[0] if k.startswith(c)]]].rename(
                    columns=lambda k, c=c: k.removeprefix(f"{c}: ")
                )
            )
            for c in CLASSES
        ],
        "## Trial means about the common line, observed SD / the variant's (points; sampling error in both)",
        "",
        md_table(pd.DataFrame(t3)),
        "## Each trial's own slope on the departure (between programs inside a trial)",
        "",
        f"{raw['trials']} trials; mean {raw['mean']:.2f} ± {raw['mean_se']:.2f}; Q {raw['Q']:.0f}, SD between "
        f"trials {raw['tau']:.2f}. Between sites Q {raw['between']['site']['Q']:.0f} on "
        f"{raw['between']['site']['df']} df, between years {raw['between']['year']['Q']:.1f} on "
        f"{raw['between']['year']['df']}. The disease the plots showed averted, on the same departure: median slope "
        f"{raw['seen_median']:.2f} (quartiles {raw['seen_quartiles'][0]:.2f} to {raw['seen_quartiles'][1]:.2f}; 1 if "
        f"the pooled θ held in each trial); the yield slope rises by {raw['on_seen'][0]:+.2f} ± {raw['on_seen'][1]:.2f} "
        "per unit of it. A trial's whole benefit on its own slope (near 1: a point of disease costs more there; 0: "
        f"only the departure varies): {raw['shared'][0]:.2f} ± {raw['shared'][1]:.2f}.",
        "",
        "## Other splits",
        "",
        md_table(pd.DataFrame(other)),
    ]
    if res.get("simulation"):
        lines += ["## Simulated data sets: median (5% to 95%)", "", md_table(pd.DataFrame(res["simulation"]))]
    return "\n".join(lines)


def main() -> None:
    t0 = time.time()
    jobs = [(v, "main") for v in VARIANTS]
    jobs += [(v, "constant") for v in ("severity", "departure", "severity + departure")]
    jobs += [(v, "split fixed") for v in ("whole (published)", "departure", "severity + departure")]
    fits = pool.each(_job, [*jobs, None])
    check = fits.pop()
    a = pd.DataFrame(fits[0]["served"]["high"]).set_index("program")["net"]
    res = {
        "fits": fits, "published_reml": check["reml"], "trial_slopes": check["trial_slopes"],
        "served_check": float((a - pd.Series(check["net"])).abs().max()),
    }  # fmt: skip
    sim = OUT / "slope_split_sim.json"
    if sim.exists():
        obs = {r["variant"]: {"reml": r["reml"], **r["slopes"]} for r in fits if r["kind"] == "main"}
        raw = check["trial_slopes"]
        obs["raw"] = {"shared": raw["shared"][0], "site_Q": raw["between"]["site"]["Q"]}
        res["simulation"] = sim_table(json.loads(sim.read_text()), obs).to_dict("records")
    (OUT / "slope_split.json").write_text(json.dumps(res, indent=1, default=float))
    (OUT / "slope_split.md").write_text(markdown(res))
    print(OUT / "slope_split.md", f"{time.time() - t0:.0f} s")


def _job(job: tuple[str, str] | None) -> dict:
    """One fit, or (None) the published fit through the pipeline's own code and the raw trial slopes."""
    if job is not None:
        return _one(job)
    from pipeline.fit import published as pm

    rows, nuisance = fit_rows()
    f = pm._fit(corn.spec(form(PUBLISHED_K), nuisance), rows)
    t = serve(as_params(f, PUBLISHED_K, load_params("corn")))["high"]
    return {
        "reml": float(f.reml), "net": dict(zip(t["program"], t["net"], strict=True)),
        "trial_slopes": trial_slopes(load())[1],
    }  # fmt: skip


if __name__ == "__main__":
    if sys.argv[1:2] == ["simulate"]:
        simulate(int(sys.argv[2]) if len(sys.argv) > 2 else 100)
    else:
        main()
