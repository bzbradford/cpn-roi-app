"""A Bayesian hierarchical model beside the REML meta-analytic model (D16 steps 3 and 5). Its posterior
summaries are what `pipeline/publish.py` publishes (per program the posterior mean and covariance of
β + u_p, and the field SD as the posterior root mean square, `posterior_summary`); the sampler never runs
in the API, which evaluates those summaries in closed form (D9).

    uv run --group bayes python -m pipeline.fit.bayes corn          # or soybean, soybean-foliar, alfalfa, all
    → pipeline/build/<crop>/bayes.json, bayes.md (the comparison with REML, prior sensitivity, Student-t)

The model is exactly the published one (`load`, from fit.json: its fixed terms less those fixed at 0
(soybean's form through the origin), its program deviations, diagonal G), `meta.py`'s with priors: the
same rows, programs, trial groups and known sampling covariance V₀ (`yield_model.SAMPLING`, moderated),

    y = X β + Σ_terms X_j u_{p,j} + Σ_g s · v_g + Σ_l w_l x_j + e + ε,   ε ~ N(0, V₀),  e ~ N(0, σ_r² s² I),
    u_{p,j} ~ N(0, τ_j²) (diagonal G, as every crop's committed fit),  v_g ~ N(0, σ_g²),  w_l ~ N(0, σ_s²)
    (a random slope on term j by a grouping, D30: corn's disease term by site; none for the other crops),

with the likelihood in the rotated form `meta` uses (each V₀ block turned to its eigenvectors, so the
rows are independent with variance λ + σ_r²: exact, not an approximation). Random effects are
non-centred. Sampled by NUTS (NumPyro), 4 chains, seeded.

The heterogeneity grows with severity as in `meta` (D21): with z = log(1 + S/k) per row (its unit's
non-treated severity), the trial effects enter as s · v and the residual as σ_r² s², s = exp(b · (z − z̄)),
b ~ N(0, 1) (a field SD that changes by a factor e per unit of z is one prior SD; the REML estimates are
about 0.4 for corn and 1 for soybean). The rows' covariates are the API's, from `<crop>.published_model`
(the published model on the fit's rows), so this is exactly the published model: (1 − θ_p) · S with the
program's pooled θ for soybean and alfalfa; for corn the disease averted on the log damage scale,
k · [log(1 + S/k) − log(1 + θS/k)] / 100, with each row's θ from its unit's disease mix (D27), capped at 1
(D29).

Priors (weakly informative, on the benefit scale; r_j = the 95th percentile of |x_j| over the rows, 1 for
the intercept and indicator columns):
  - fixed effects: N(0, 0.1) for the intercept and indicators, N(0, 0.5 / r_j) for a continuous term
    (a 50% benefit at the observed range's end is one prior SD);
  - program SD on term j: half-normal(0.05 / r_j) (programs differing by 5 points at the range's end);
  - the groupings (trial, site-year, year, site, program × year, D22): one prior on their total,
    sd_total ~ half-normal(0.1) (the SD of everything the groupings contribute together, at the mean
    severity), split among them by shares ~ Dirichlet(0.5, …, 0.5): σ_g = sd_total · √share_g. A grouping the
    data cannot estimate then adds no variance: the groupings divide one total instead of each bringing its
    own prior (review C, R1; a concentration under 1 favours a few groupings carrying most of the variance,
    which is what REML finds);
  - the residual heterogeneity SD: half-normal(0.1), on its own (every crop's data identify it);
  - a random slope on a term by a grouping (D30: corn's disease term by site), w_l · x_j with w_l ~ N(0, σ_s²),
    independent of the intercepts and not scaled by the severity function (x_j already grows with
    severity): σ_s ~ half-normal(0.1 / r_j), a field's benefit at the range's end departing by 10 points as
    one prior SD, scaled with the heterogeneity priors in the sensitivity fits. The parameter file carries
    its posterior mean variance, E[σ_s²], so x·C·x + E[σ²(S)] + E[σ_s²] x_j² is the posterior predictive
    variance.
The prior on the total replaced one half-normal(0.1) per grouping on 2026-12-13: with D22's four or five
groupings, each one the data could not estimate kept a variance of its own prior's size (0.1² on average,
ten points of benefit), and the published field SD came out 1.5 to 3.5 × REML's for soybean and alfalfa
(`docs/reviews/2026-12-13-statistical-review-c.md`, R1). The variant (the total over the groupings, the
residual apart, concentration 0.5) was chosen after seeing four variants' results, all within about 20% of
REML away from zero severity; for corn, whose field SD did not depend on the prior's scale, it shortens
the year SD's upper tail and lowers the field SD by 8 to 10%. `default_priors(per_component=True)` gives the
earlier priors, for the comparison in `bayes.md` only.
The report refits with every SD prior's scale halved and doubled (fixed-effect priors unchanged), and
once with the earlier per-grouping priors.

What is compared, per crop (`bayes.md`): REML β and posterior β; the heterogeneity SDs (REML point vs
posterior median and 95% interval, the ones REML puts at 0 especially); the programs' coefficients; and at
the crop's preset inputs with the app's default yield, price and costs, for each program, the API's
closed form (D8, D9: delta-method interval of the mean, the chance to break even as a normal tail with
√(se² + field SD²)) against the posterior: the mean's credible interval, the posterior predictive of a
new field's net return (a new trial effect and residual; the program's own deviation kept) and its
chance to break even, Σ_draws Φ((m_s − c / R) / f_s) / S (exact given the draws), and a normal matched
to the predictive's first two moments (to split the shape error from the scale error). θ (disease
control) is held at its point estimate in both, as the API does.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import linalg, optimize
from scipy.special import ndtr
from scipy.stats import kurtosis, norm

from pipeline.fit.meta import MetaFit, SamplingCov, fit_meta

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "pipeline" / "build"
Z95 = float(norm.ppf(0.975))
VERSION = (
    "pipeline.fit.bayes 3"  # 2: one prior on the groupings' total SD (review C, R1); 3: random slopes (D30)
)
CROPS = ("corn", "soybean", "soybean-foliar", "alfalfa")

# prior scales (see the docstring)
FIXED_LEVEL = 0.1
FIXED_RANGE = 0.5
PROGRAM_SD = 0.05
HETEROGENEITY_SD = 0.1  # half-normal scale of the groupings' total SD, and of the residual SD
SHARE_CONCENTRATION = 0.5  # Dirichlet over the groupings' shares of the total's variance
SLOPE_SD = 0.1  # half-normal scale (at the term's range r_j: 0.1 / r_j) of a random slope's SD (D30)
HET_SLOPE_SD = 1.0  # N(0, 1) on b, the heterogeneity's slope on z = log(1 + S/k)
NU_PRIOR = (2.0, 0.1)  # Gamma(2, rate 0.1) on the Student-t degrees of freedom (Juárez and Steel 2010)
T_GRID = 128  # quantile points of the t's mixing distribution in the predictive


# ── the data the model sees ──


@dataclass
class Problem:
    """One crop's rows, as `fit_meta` takes them."""

    design: pd.DataFrame  # fixed-effect columns
    y: np.ndarray
    programs: np.ndarray  # labels per row
    random: list[str]  # columns with program deviations (diagonal G)
    groups: dict[str, np.ndarray]  # random-intercept groupings
    sampling: SamplingCov  # with `het_z`: the heterogeneity a function of severity (D21)
    # random slopes (D30): name → (a grouping's labels per row, the fixed column the slope is on)
    slopes: dict[str, tuple[np.ndarray, str]] = field(default_factory=dict)

    @property
    def fixed(self) -> list[str]:
        return list(self.design.columns)


def range_of(x: np.ndarray) -> float:
    """r_j: 1 for a constant or 0/1 column, else the 95th percentile of |x|."""
    x = np.asarray(x, float)
    if np.all(np.isin(x, (0.0, 1.0))):
        return 1.0
    return float(np.percentile(np.abs(x), 95)) or 1.0


@dataclass
class Priors:
    beta: np.ndarray  # SD per fixed column
    program: np.ndarray  # half-normal scale per random term
    total: float  # half-normal scale of the groupings' total SD, √Σ σ_g²
    resid: float  # half-normal scale of the residual heterogeneity SD
    concentration: float = SHARE_CONCENTRATION  # Dirichlet over the groupings' shares of the total's variance
    nu: tuple[float, float] | None = None  # Gamma(shape, rate) for Student-t group effects; None: normal
    # the priors before review C (R1), for comparison: a half-normal scale per grouping instead of the total
    groups: np.ndarray | None = None
    slopes: np.ndarray = field(default_factory=lambda: np.zeros(0))  # half-normal scale per random slope

    def to_dict(self, prob: Problem) -> dict:
        """The priors as the reports and the parameter file's provenance record them."""
        out = {
            "group_effects": "normal"
            if self.nu is None
            else f"Student-t, nu ~ Gamma({self.nu[0]:g}, rate {self.nu[1]:g})",
            "beta_normal_sd": dict(zip(prob.fixed, self.beta.tolist(), strict=True)),
            "program_sd_halfnormal": dict(zip(prob.random, self.program.tolist(), strict=True)),
        }
        if self.groups is None:
            out["groups"] = list(prob.groups)
            out["groups_total_sd_halfnormal"] = self.total
            out["groups_share_dirichlet"] = self.concentration
            out["groups_prior_chosen"] = PRIOR_CHOSEN
        else:
            out["group_sd_halfnormal"] = dict(zip(prob.groups, self.groups.tolist(), strict=True))
        out["residual_sd_halfnormal"] = self.resid
        if prob.slopes:
            out["slope_sd_halfnormal"] = dict(zip(prob.slopes, self.slopes.tolist(), strict=True))
        return out


PRIOR_CHOSEN = (
    "one prior on the groupings' total SD, split by a Dirichlet, the residual apart: chosen 2026-12-13 after "
    "seeing four variants' results (review C, R1); it replaced one half-normal(0.1) per grouping"
)


def default_priors(
    prob: Problem,
    sd_scale: float = 1.0,
    robust: bool = False,
    *,
    het_scale: float = 1.0,
    program_scale: float = 1.0,
    per_component: bool = False,
) -> Priors:
    """The priors of the module docstring. `sd_scale` multiplies every SD prior's scale (the program SDs,
    the groupings' total and the residual); `het_scale` only the heterogeneity's (total and residual) and
    `program_scale` only the program SDs' (the sensitivity fits). `per_component`: the priors before review
    C, a half-normal(0.1) per grouping."""
    r = {c: range_of(prob.design[c].to_numpy()) for c in prob.fixed}
    level = {c: r[c] == 1.0 for c in prob.fixed}
    beta = np.array([FIXED_LEVEL if level[c] else FIXED_RANGE / r[c] for c in prob.fixed])
    program = np.array([sd_scale * program_scale * PROGRAM_SD / r[c] for c in prob.random])
    het = sd_scale * het_scale * HETEROGENEITY_SD
    slopes = np.array([sd_scale * het_scale * SLOPE_SD / r[col] for _, col in prob.slopes.values()])
    return Priors(
        beta,
        program,
        total=het,
        resid=het,
        nu=NU_PRIOR if robust else None,
        groups=np.full(len(prob.groups), het) if per_component else None,
        slopes=slopes,
    )


@dataclass
class Arrays:
    """The model's inputs as arrays: V₀ blocks padded to one size and rotated to their eigenvectors."""

    X: np.ndarray
    prog: np.ndarray
    prog_levels: list[str]
    ri: np.ndarray
    group_codes: list[np.ndarray]
    group_levels: list[np.ndarray]
    idx: np.ndarray  # blocks × width: row positions (n = padding)
    Qt: np.ndarray  # blocks × width × width: Qᵀ of each block
    yr: np.ndarray  # rotated responses
    lam: np.ndarray  # eigenvalues (1 in padding)
    mask: np.ndarray  # real entries
    hz: np.ndarray | None = None  # per row z − z̄ (the heterogeneity's covariate), None: constant
    hz_block: np.ndarray | None = None  # blocks × width: the same per rotated entry (0 in padding)
    zc: float = 0.0
    het_k: float = 1.0
    slope_codes: list[np.ndarray] = field(default_factory=list)  # per random slope: level code per row
    slope_levels: list[np.ndarray] = field(default_factory=list)
    slope_x: list[np.ndarray] = field(default_factory=list)  # per random slope: its column's values


def arrays(prob: Problem) -> Arrays:
    n = len(prob.y)
    levels, prog = np.unique(np.asarray(prob.programs).astype(str), return_inverse=True)
    gcodes, glevels = [], []
    for labels in prob.groups.values():
        lv, codes = np.unique(np.asarray(labels).astype(str), return_inverse=True)
        gcodes.append(codes)
        glevels.append(lv)
    blocks, covs = prob.sampling.blocks, prob.sampling.covs
    width = max(len(b) for b in blocks)
    B = len(blocks)
    idx = np.full((B, width), n)
    Qt = np.zeros((B, width, width))
    yr = np.zeros((B, width))
    lam = np.ones((B, width))
    mask = np.zeros((B, width), bool)
    for k, (b, c) in enumerate(zip(blocks, covs, strict=True)):
        ev, Q = linalg.eigh(c)
        m = len(b)
        idx[k, :m] = b
        Qt[k, :m, :m] = Q.T
        yr[k, :m] = Q.T @ prob.y[b]
        lam[k, :m] = np.clip(ev, 1e-14, None)
        mask[k, :m] = True
    X = prob.design.to_numpy(float)
    ri = np.array([prob.fixed.index(c) for c in prob.random], int)
    hz = hzb = None
    zc = 0.0
    if prob.sampling.het_z is not None:
        z = np.asarray(prob.sampling.het_z, float)
        zc = float(z.mean())
        hz = z - zc
        hzb = np.zeros((B, width))
        for k, b in enumerate(blocks):
            hzb[k, : len(b)] = hz[b]
    scodes, slevels, sx = [], [], []
    for labels, col in prob.slopes.values():
        lv, codes = np.unique(np.asarray(labels).astype(str), return_inverse=True)
        scodes.append(codes)
        slevels.append(lv)
        sx.append(X[:, prob.fixed.index(col)])
    return Arrays(X, prog, list(levels), ri, gcodes, glevels, idx, Qt, yr, lam, mask, hz, hzb, zc,
                  prob.sampling.het_k, scodes, slevels, sx)  # fmt: skip


# ── the model and the sampler ──


def _model(a: Arrays, pri: Priors):
    import jax.numpy as jnp
    import numpyro
    import numpyro.distributions as dist

    P, q = len(a.prog_levels), len(a.ri)
    X = jnp.asarray(a.X)
    if a.hz is not None:
        b_het = numpyro.sample("het_b", dist.Normal(0.0, HET_SLOPE_SD))
        s_row = jnp.exp(b_het * jnp.asarray(a.hz))
        s_blk = jnp.exp(b_het * jnp.asarray(a.hz_block))
    else:
        s_row, s_blk = 1.0, 1.0
    beta = numpyro.sample("beta", dist.Normal(0.0, jnp.asarray(pri.beta)))
    mu = X @ beta
    if q:
        sd_prog = numpyro.sample("sd_program", dist.HalfNormal(jnp.asarray(pri.program)))
        z_u = numpyro.sample("z_program", dist.Normal(0.0, 1.0).expand([P, q]).to_event(2))
        u = z_u * sd_prog
        numpyro.deterministic("u_program", u)
        mu = mu + jnp.sum(X[:, a.ri] * u[a.prog], axis=1)
    n_groups = len(a.group_codes)
    if n_groups and pri.groups is None:
        # one prior on the groupings' total SD, split among them: σ_g = total · √share_g (review C, R1)
        total = numpyro.sample("sd_total", dist.HalfNormal(float(pri.total)))
        shares = (
            numpyro.sample("shares", dist.Dirichlet(float(pri.concentration) * jnp.ones(n_groups)))
            if n_groups > 1
            else jnp.ones(1)
        )
    for g, (codes, levels) in enumerate(zip(a.group_codes, a.group_levels, strict=True)):
        if pri.groups is None:
            sd_g = numpyro.deterministic(f"sd_group_{g}", total * jnp.sqrt(shares[g]))
        else:
            sd_g = numpyro.sample(f"sd_group_{g}", dist.HalfNormal(float(pri.groups[g])))
        if pri.nu is None:
            base = dist.Normal(0.0, 1.0)
        else:
            nu = numpyro.sample(f"nu_group_{g}", dist.Gamma(pri.nu[0], pri.nu[1]))
            base = dist.StudentT(nu, 0.0, 1.0)
        z_g = numpyro.sample(f"z_group_{g}", base.expand([len(levels)]).to_event(1))
        v_g = numpyro.deterministic(f"v_group_{g}", sd_g * z_g)
        mu = mu + v_g[codes] * s_row
    for j, (codes, levels, x) in enumerate(zip(a.slope_codes, a.slope_levels, a.slope_x, strict=True)):
        sd_s = numpyro.sample(f"sd_slope_{j}", dist.HalfNormal(float(pri.slopes[j])))
        z_s = numpyro.sample(f"z_slope_{j}", dist.Normal(0.0, 1.0).expand([len(levels)]).to_event(1))
        w_s = numpyro.deterministic(f"w_slope_{j}", sd_s * z_s)
        mu = mu + w_s[codes] * jnp.asarray(x)
    sd_r = numpyro.sample("sd_resid", dist.HalfNormal(pri.resid))
    mu_pad = jnp.concatenate([mu, jnp.zeros(1)])
    mr = jnp.einsum("bij,bj->bi", jnp.asarray(a.Qt), mu_pad[a.idx])
    sd = jnp.sqrt(jnp.asarray(a.lam) + sd_r**2 * s_blk**2)
    with numpyro.handlers.mask(mask=jnp.asarray(a.mask)):
        numpyro.sample("y", dist.Normal(mr, sd), obs=jnp.asarray(a.yr))


@dataclass
class Posterior:
    """Draws by chain (chains × draws × …) of the quantities reported, and the run's facts."""

    beta: np.ndarray
    sd_program: np.ndarray
    u_program: np.ndarray  # chains × draws × programs × terms
    sd_groups: np.ndarray  # chains × draws × groupings
    sd_resid: np.ndarray
    group_effects: list[np.ndarray]  # per grouping: chains × draws × levels
    divergences: int
    seconds: float
    settings: dict = field(default_factory=dict)
    nu: np.ndarray | None = None  # chains × draws × groupings: Student-t degrees of freedom
    het_b: np.ndarray | None = None  # chains × draws: the heterogeneity's slope on z (D21)
    het_zc: float = 0.0
    het_k: float = 1.0
    sd_slopes: np.ndarray | None = None  # chains × draws × random slopes (D30)
    slope_effects: list[np.ndarray] = field(default_factory=list)  # per random slope: chains × draws × levels

    def slope_var_at(self, x: np.ndarray) -> np.ndarray:
        """Per flattened draw, the random slopes' variance at slope covariates `x` (one per slope)."""
        if self.sd_slopes is None or not self.sd_slopes.shape[-1]:
            return np.zeros(self.beta.shape[0] * self.beta.shape[1])
        return (self.flat(self.sd_slopes) ** 2 * np.asarray(x, float) ** 2).sum(-1)

    @property
    def field_sd(self) -> np.ndarray:
        """√(Σ σ_g² + σ_r²): the scale of a new field's deviation (its SD when the effects are normal), at
        z = z̄ when the heterogeneity varies with severity (`field_sd_at`)."""
        return np.sqrt((self.sd_groups**2).sum(-1) + self.sd_resid**2)

    def scale_at(self, severity: float) -> np.ndarray:
        """Per draw (chains × draws), the heterogeneity's factor exp(b (log(1 + S/k) − z̄)) at `severity`."""
        if self.het_b is None:
            return np.ones(self.sd_resid.shape)
        return np.exp(self.het_b * (np.log1p(severity / self.het_k) - self.het_zc))

    def field_sd_at(self, severity: float) -> np.ndarray:
        return self.field_sd * self.scale_at(severity)

    def field_sds(self, severity: float | None = None) -> np.ndarray:
        """Per flattened draw, the SDs of the normal components whose equal mixture is a new field's
        deviation at `severity` (None: z̄): one (the field SD) when the effects are normal; with Student-t
        group effects (scale mixtures of normals, σ²/W, W ~ Gamma(nu/2, rate nu/2)), `T_GRID` midpoint
        quantiles of each W."""
        sc = self.flat(self.scale_at(severity)) if severity is not None else 1.0
        sg2, sr2 = self.flat(self.sd_groups) ** 2, self.flat(self.sd_resid) ** 2
        if self.nu is None:
            return (np.sqrt(sg2.sum(-1) + sr2) * sc)[:, None]
        from scipy.stats import gamma

        nu = self.flat(self.nu)
        u = (np.arange(T_GRID) + 0.5) / T_GRID
        var = np.repeat(sr2[:, None], T_GRID, 1)
        for g in range(nu.shape[1]):
            # the groupings' W at the same quantiles: exact for one grouping (every crop has the trial only)
            w = gamma.ppf(u[None, :], nu[:, g : g + 1] / 2, scale=2 / nu[:, g : g + 1])
            var = var + sg2[:, g : g + 1] / w
        return np.sqrt(var) * (sc[:, None] if np.ndim(sc) else sc)

    def flat(self, x: np.ndarray) -> np.ndarray:
        return x.reshape(-1, *x.shape[2:])


def sample(
    prob: Problem,
    pri: Priors,
    seed: int = 20261212,
    chains: int = 4,
    warmup: int = 1000,
    draws: int = 1000,
    target_accept: float = 0.99,  # 0.9 before D21: with the heterogeneity slope alfalfa had 2 divergences at 0.9, 1 at 0.95
    progress: bool = False,
) -> Posterior:
    import jax
    from numpyro.infer import MCMC, NUTS

    jax.config.update("jax_enable_x64", True)
    a = arrays(prob)
    method = "parallel" if jax.local_device_count() >= chains else "sequential"
    mcmc = MCMC(
        NUTS(_model, target_accept_prob=target_accept),
        num_warmup=warmup,
        num_samples=draws,
        num_chains=chains,
        chain_method=method,
        progress_bar=progress,
    )
    t0 = time.perf_counter()
    mcmc.run(jax.random.PRNGKey(seed), a, pri, extra_fields=("diverging",))
    secs = time.perf_counter() - t0
    s = {k: np.asarray(v) for k, v in mcmc.get_samples(group_by_chain=True).items()}
    div = int(np.asarray(mcmc.get_extra_fields()["diverging"]).sum())
    C, D = s["beta"].shape[:2]
    q, P = len(a.ri), len(a.prog_levels)
    g = len(a.group_codes)
    k = len(a.slope_codes)
    return Posterior(
        sd_slopes=np.stack([s[f"sd_slope_{i}"] for i in range(k)], -1) if k else None,
        slope_effects=[s[f"w_slope_{i}"] for i in range(k)],
        het_b=s.get("het_b"),
        het_zc=a.zc,
        het_k=a.het_k,
        beta=s["beta"],
        sd_program=s["sd_program"] if q else np.zeros((C, D, 0)),
        u_program=s["u_program"] if q else np.zeros((C, D, P, 0)),
        sd_groups=np.stack([s[f"sd_group_{i}"] for i in range(g)], -1) if g else np.zeros((C, D, 0)),
        sd_resid=s["sd_resid"],
        group_effects=[s[f"v_group_{i}"] for i in range(g)],
        nu=np.stack([s[f"nu_group_{i}"] for i in range(g)], -1) if pri.nu is not None and g else None,
        divergences=div,
        seconds=secs,
        settings={
            "seed": seed,
            "chains": chains,
            "warmup": warmup,
            "draws": draws,
            "target_accept": target_accept,
            "chain_method": method,
        },
    )


def coefficients(post: Posterior, prob: Problem, program: str) -> np.ndarray:
    """Draws (chains × draws × fixed) of a program's coefficients, β + u_p on the random terms."""
    levels = sorted(set(np.asarray(prob.programs).astype(str)))
    i = levels.index(program)
    b = post.beta.copy()
    ri = [prob.fixed.index(c) for c in prob.random]
    b[..., ri] += post.u_program[..., i, :]
    return b


def diagnostics(named: dict[str, np.ndarray]) -> pd.DataFrame:
    """Split R-hat and effective sample size per scalar (each array chains × draws × …)."""
    from numpyro.diagnostics import effective_sample_size, split_gelman_rubin

    out = []
    for name, x in named.items():
        x = np.asarray(x, float)
        flat = x.reshape(x.shape[0], x.shape[1], -1)
        for j in range(flat.shape[-1]):
            v = flat[:, :, j]
            if np.ptp(v) == 0:
                continue
            label = name if flat.shape[-1] == 1 else f"{name}[{j}]"
            out.append(
                {
                    "quantity": label,
                    "rhat": float(split_gelman_rubin(v)),
                    "ess": float(effective_sample_size(v)),
                }
            )
    return pd.DataFrame(out)


# ── the predictive and the closed form ──


def mixture_quantile(p: float, means: np.ndarray, sds: np.ndarray) -> float:
    """The p-quantile of the equal-weight mixture of N(means_s, sds_s²): exact given the draws."""
    means, sds = np.asarray(means, float), np.asarray(sds, float)
    lo = float((means - 12 * sds).min())
    hi = float((means + 12 * sds).max())
    return float(optimize.brentq(lambda t: ndtr((t - means) / sds).mean() - p, lo, hi, xtol=1e-9))


def predictive(means: np.ndarray, sds: np.ndarray, threshold: float) -> dict:
    """A new field's benefit, given draws of its program's mean and field SD: mean, SD, 95% interval and
    P(benefit ≥ threshold), each exact for the mixture; and the moment-matched normal's P. `sds` is one
    SD per draw, or draws × components (`Posterior.field_sds`), equal weights within a draw."""
    means, sds = np.asarray(means, float), np.asarray(sds, float)
    if sds.ndim == 2:
        means, sds = np.broadcast_to(means[:, None], sds.shape).ravel(), sds.ravel()
    m = float(means.mean())
    v = float(means.var() + (sds**2).mean())
    return {
        "mean": m,
        "sd": float(np.sqrt(v)),
        "lo95": mixture_quantile(0.025, means, sds),
        "hi95": mixture_quantile(0.975, means, sds),
        "p": float(norm.sf((threshold - means) / sds).mean()),
        "p_normal": float(norm.sf(threshold, m, np.sqrt(v))),
    }


def closed_form(fit: MetaFit, program: str, x: np.ndarray, threshold: float, severity: float = 0.0) -> dict:
    """The API's numbers (D8, D9) from the REML fit: mean, its delta-method SE, the predictive SD
    √(se² + field SD²) (the field SD at `severity`), its 95% interval and the normal tail above the
    threshold (θ held at its point estimate in both, as the comparison is of the yield model's posterior)."""
    m, se = fit.predict(program, x)
    m, se = float(m[0]), float(se[0])
    sd = float(np.sqrt(se**2 + float(fit.field_sd_x(severity, np.asarray(x, float)[None, :])[0]) ** 2))
    return {
        "mean": m,
        "se": se,
        "sd": sd,
        "lo95": m - Z95 * sd,
        "hi95": m + Z95 * sd,
        "p": float(norm.sf(threshold, m, sd)),
    }


# ── the crops ──


@dataclass
class Crop:
    name: str
    prob: Problem
    terms: list[str]  # the published form's terms (fit.json `model.form.terms`), in order
    design: dict  # program → callable(program, inputs) → x (the problem's fixed columns)
    costs: dict[str, float]  # program → total cost per acre
    revenue: float  # yield × price at the defaults
    points: dict[str, dict[str, float]]  # named input sets
    notes: list[str] = field(default_factory=list)
    variance: str = "moderated"  # the MSE behind V₀
    severity_input: str = "severity"
    severity_max: float = (
        100.0  # the largest non-treated severity in the rows (the field-variance grid's end)
    )
    scale: str = "proportion"  # the response scale of the rows (fit.json `model.form.scale`, D37)


def fit_json(crop: str) -> dict:
    path = BUILD / crop / "fit.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run `uv run python -m pipeline.fit.{crop}` first")
    return json.loads(path.read_text())


def _published_model(fj: dict) -> tuple[list[str], list[str], list[str]]:
    """(the problem's fixed columns, its random columns, the published terms) from fit.json: every fixed
    term but those fixed at 0 (soybean's intercept, through the origin); the published terms are the
    form's (alfalfa's nuisance term left out)."""
    model, form = fj["model"], fj["model"]["form"]
    if model["program_covariance"] != "diagonal":
        raise ValueError(
            f"{fj['crop']}: the Bayesian model takes a diagonal G, fit.json has {model['program_covariance']}"
        )
    zero = set(form.get("fixed_at_zero", []))
    fixed = [t for t in model["fixed"] if t not in zero]
    return fixed, list(model["random"]), list(form["terms"])


def _points(fj: dict, base: dict[str, float], severity: str, unit: str) -> dict[str, dict[str, float]]:
    """The pressure classes' representative severities (fit.json), other inputs at `base`."""
    return {
        f"{c['label']} ({severity} {c['representative_severity']:.3g} {unit})": {
            **base,
            severity: float(c["representative_severity"]),
        }
        for c in fj["pressure_classes"]["classes"]
    }


def _linear_crop(name: str, module, variance: str) -> Crop:
    from pipeline import import_legacy
    from pipeline.fit import prepare

    fj = fit_json(name)
    scale = fj["model"]["form"].get("scale", "proportion")
    pub = module.published_model(gradients=False, scale=scale)
    rows = pub.rows
    fixed, random, terms = _published_model(fj)
    full = pub.spec.design(rows).reset_index(drop=True)
    prob = Problem(
        design=full[fixed],
        y=rows["yield_benefit"].to_numpy(float),
        programs=rows["published"].to_numpy(),
        random=random,
        groups=prepare.random_groups(rows),
        sampling=_sampling(rows, variance),
        slopes=dict(pub.fit.slope_labels),
    )
    if module.LEGACY_APP:
        params = import_legacy.load(name)
        inp = params["inputs"]
        defaults = {k: float(inp[k]["default"]) for k in ("yield", "price", "application_cost")}
        legacy = {p["name"]: p for p in params["programs"]}
        costs = {
            mine: legacy[lname]["default_cost"] + legacy[lname]["applications"] * defaults["application_cost"]
            for lname, mine in module.LEGACY_APP.items()
            if mine in set(prob.programs)
        }
        unit = inp["severity"]["unit"]
        cost_note = (
            "the legacy default product cost + passes × application cost (programs without one left out)"
        )
    else:  # no legacy app (soybean foliar, D39): the defaults the crop publishes, the catalog's prices (D41)
        from cpn_roi.products import default_prices, load_products, program_cost
        from pipeline import products as catalog_build

        defaults = {k: float(v) for k, v in module.DEFAULTS_ECON.items()}
        published = [p for p in fj["programs"] if (p.get("data") or {}).get("publish")]
        prices = default_prices(load_products())
        costs = {}
        for p in published:
            parts = catalog_build.as_parts(catalog_build.parts(name, p["name"]))
            c = program_cost(parts, prices)
            if c is not None and p["name"] in set(prob.programs):
                costs[p["name"]] = c + int(p["applications"]) * defaults["application_cost"]
        unit = "%"
        cost_note = (
            "the product catalog's default prices (params/products.json) priced over each program's parts "
            "(pipeline/products.py) + passes × application cost (programs with a product without a default "
            "price left out: missing is null, never 0)"
        )

    def design(p: str, inputs: dict[str, float]) -> np.ndarray:
        x = pub.design_at(p, pd.DataFrame({k: [float(v)] for k, v in inputs.items()}))[0]
        return np.array([x[list(pub.fit.fixed).index(c)] for c in fixed])

    return Crop(
        name,
        prob,
        terms,
        dict.fromkeys(costs, design),
        costs,
        defaults["yield"] * defaults["price"],
        _points(fj, {}, "severity", unit),
        notes=[
            "θ from the published model (point estimates; the API adds θ's uncertainty by the delta method, "
            f"outside this comparison); costs: {cost_note}; points: the pressure classes' representative "
            "severities."
        ],
        severity_max=float(rows["severity_check"].max()),
        scale=scale,
    )


def _alfalfa(variance: str) -> Crop:
    from pipeline import import_legacy
    from pipeline.fit import alfalfa, prepare

    fj = fit_json("alfalfa")
    pub = alfalfa.published_model(gradients=False)
    m = pub.rows
    data = prepare.describe(m, inputs=("severity_check", "yield_check"))
    fixed, random, terms = _published_model(fj)
    prob = Problem(
        design=alfalfa.design_matrix(m)[fixed],
        y=m["yield_benefit"].to_numpy(float),
        programs=m["published"].to_numpy(),
        random=random,
        groups=prepare.random_groups(m),
        sampling=_sampling(m, variance),
    )
    params = import_legacy.load("alfalfa")
    app = {k: v["default"] for k, v in params["inputs"].items()}
    legacy = {p["name"]: p for p in params["programs"]}
    back = {v: k for k, v in alfalfa.LEGACY_NAMES.items()}
    published = [p for p in sorted(set(prob.programs)) if bool(data.loc[p, "publish"])]
    costs = {}
    for p in published:
        lp = legacy.get(p) or legacy.get(back.get(p, ""))
        if lp is not None:
            costs[p] = lp["default_cost"] + app["application_cost"]
    defaults = {k: float(app[k]) for k in ("defoliation", "cutting_interval")}
    best = {"defoliation": float(m["severity_check"].max()), "cutting_interval": 40.0}
    points = _points(fj, defaults, "defoliation", "%")
    points[f"most favourable observed (defoliation {best['defoliation']:g}%, 40-day)"] = best

    def design(p: str, inputs: dict[str, float]) -> np.ndarray:
        x = pub.design_at(p, pd.DataFrame({k: [float(v)] for k, v in inputs.items()}))[0]
        return np.array([x[list(pub.fit.fixed).index(c)] for c in fixed])

    return Crop(
        "alfalfa",
        prob,
        terms,
        dict.fromkeys(costs, design),
        costs,
        app["yield"] * app["price"],
        points,
        notes=[
            "θ (defoliation) from fit.json (point estimates); costs: the legacy default product cost + one "
            "application; points: the pressure classes at the 30-day cutting, and the most "
            "favourable observed inputs."
        ],
        severity_input="defoliation",
        severity_max=float(m["severity_check"].max()),
    )


def _sampling(rows: pd.DataFrame, variance: str) -> SamplingCov:
    """V₀ as the crop fits build it: `yield_model.SAMPLING` (moderated) by default, as the published fits;
    `own` and `pooled` are the sensitivity fits."""
    from pipeline.fit import prepare

    return prepare.benefit_sampling_cov(rows, variance=variance)


def load(crop: str, variance: str | None = None) -> Crop:
    """A crop's published model (fit.json: its terms, random terms, terms fixed at 0, diagonal G) on the
    same rows, trial groups and V₀ (`yield_model.SAMPLING` unless `variance` says otherwise)."""
    from pipeline.fit import yield_model

    variance = variance or yield_model.SAMPLING
    if crop == "corn":
        from pipeline.fit import corn

        out = _linear_crop("corn", corn, variance)
    elif crop == "soybean":
        from pipeline.fit import soybean

        out = _linear_crop("soybean", soybean, variance)
    elif crop == "soybean-foliar":
        from pipeline.fit import soybean_foliar

        out = _linear_crop("soybean-foliar", soybean_foliar, variance)
    elif crop == "alfalfa":
        out = _alfalfa(variance)
    else:
        raise ValueError(f"unknown crop {crop!r}")
    out.variance = variance
    return out


def reml(prob: Problem) -> MetaFit:
    return fit_meta(
        prob.design, prob.y, prob.programs, prob.random, prob.sampling, prob.groups, cov="diagonal",
        slopes=prob.slopes,
    )  # fmt: skip


# ── what the publish step takes ──


def term_draws(post: Posterior, prob: Problem, program: str, terms: list[str]) -> np.ndarray:
    """Flattened draws × terms of a program's coefficients in the published terms' order: the problem's
    columns where it has them, an exact 0 for a term fixed at 0 (soybean's intercept)."""
    draws = post.flat(coefficients(post, prob, program))
    out = np.zeros((draws.shape[0], len(terms)))
    for j, t in enumerate(terms):
        if t in prob.fixed:
            out[:, j] = draws[:, prob.fixed.index(t)]
    return out


def posterior_summary(crop: Crop, post: Posterior, programs: list[str]) -> dict:
    """The posterior summaries a parameter file carries (D16 step 5): per program the posterior mean and
    covariance of β + u_p in the published terms, and the field SD as the posterior root mean square of
    √(Σ σ_g² + σ_r²), so that x·C·x + field_sd² is the posterior predictive variance of a new field's
    benefit at x (the law of total variance). With convergence diagnostics over the published quantities."""
    named = {"beta": post.beta, "sd_resid": post.sd_resid, "field_sd": post.field_sd}
    if crop.prob.random:
        named["sd_program"] = post.sd_program
    if crop.prob.groups:
        named["sd_groups"] = post.sd_groups
    progs = {}
    for p in programs:
        d = term_draws(post, crop.prob, p, crop.terms)
        named[f"coef: {p}"] = coefficients(post, crop.prob, p)
        cov = np.atleast_2d(np.cov(d, rowvar=False))
        progs[p] = {"mean": d.mean(0), "covariance": (cov + cov.T) / 2}
    if post.het_b is not None:
        named["het_b"] = post.het_b
    if post.sd_slopes is not None:
        named["sd_slopes"] = post.sd_slopes
    diag = diagnostics(named)
    return {
        "terms": crop.terms,
        # D30: per term with random slopes, E[Σ σ_s²] (a new field's variance gains it × the term's value²)
        "slope_variance": {
            col: float(
                sum(
                    (post.sd_slopes[..., j] ** 2).mean()
                    for j, (_, c) in enumerate(crop.prob.slopes.values())
                    if c == col
                )
            )
            for _, col in crop.prob.slopes.values()
        },
        "programs": progs,
        "field_variance": field_variance(post, crop.severity_max),
        "field_sd": float(np.sqrt((post.field_sd**2).mean())),
        "field_sd_median": float(np.median(post.field_sd)),
        "field_sd_q": [float(q) for q in np.quantile(post.field_sd, [0.025, 0.975])],
        "max_rhat": float(diag["rhat"].max()),
        "min_ess": float(diag["ess"].min()),
        "divergences": post.divergences,
        "draws": int(post.beta.shape[0] * post.beta.shape[1]),
        "settings": post.settings,
        "variance": crop.variance,
    }


FIELD_GRID = 41  # points of z = log(1 + S/k) from 0 to the rows' largest severity


def field_variance(post: Posterior, severity_max: float) -> dict:
    """The posterior mean of a new field's variance as a function of severity, in closed form for the API:
    log E[σ²(S)] = c₀ + c₁ z + c₂ z², z = log(1 + S/k). With the heterogeneity log-linear in z and (log σ², b)
    about normal in the posterior, E[σ²] is exactly the exponential of a quadratic in z (a lognormal's
    mean); the quadratic is fitted by least squares to the draws' E[σ²(z)] on `FIELD_GRID` points from S = 0 to
    the data's largest severity, and its largest relative error there is recorded (the check that the
    closed form is the posterior's). x·C·x + E[σ²(S)] is then the posterior predictive variance at S."""
    k = post.het_k
    z = np.linspace(0.0, np.log1p(severity_max / k), FIELD_GRID)
    f2 = post.flat(post.field_sd) ** 2
    b = post.flat(post.het_b) if post.het_b is not None else np.zeros_like(f2)
    ev = np.array([(f2 * np.exp(2 * b * (zz - post.het_zc))).mean() for zz in z])
    A = np.column_stack([np.ones_like(z), z, z**2])
    c, *_ = np.linalg.lstsq(A, np.log(ev), rcond=None)
    rel = np.exp(A @ c) / ev - 1
    return {
        "k": k,
        "log_variance": [float(v) for v in c],
        "max_relative_error": float(np.abs(rel).max()),
        "severity_max": float(severity_max),
        "sd_at": {
            f"{s:g}": float(np.sqrt(np.exp(c @ [1, np.log1p(s / k), np.log1p(s / k) ** 2])))
            for s in (0, 1, 5, 20, 40)
        },
    }


def rms_field_sd(post: Posterior, severity: float) -> float:
    """√E[σ²(S)] over the draws: the field SD the parameter file carries, at `severity`."""
    return float(np.sqrt((post.flat(post.field_sd_at(severity)) ** 2).mean()))


def field_components(prob: Problem, fit: MetaFit, post: Posterior) -> pd.DataFrame:
    """Each part of the field variance at the mean severity (the groupings, the residual, their sum): its
    levels, REML's SD beside the posterior's (root mean square, the published summary; median and 95%
    interval), and its share of the field variance in each. A grouping REML puts at 0 with a large
    posterior share is variance the prior supplied (review C, R1)."""
    sg2 = post.flat(post.sd_groups) ** 2
    sr2 = post.flat(post.sd_resid) ** 2
    parts = [
        (g, len(set(np.asarray(labels).astype(str))), float(fit.group_var[g]), sg2[:, j])
        for j, (g, labels) in enumerate(prob.groups.items())
    ]
    parts.append(("residual", len(prob.y), float(max(fit.sigma2, 0.0)), sr2))
    total_reml = sum(v for _, _, v, _ in parts)
    total_post = float(sum(d.mean() for *_, d in parts))
    parts.append(("field SD", None, total_reml, sg2.sum(-1) + sr2))
    out = []
    for name, levels, v, d in parts:
        sd = np.sqrt(d)
        out.append(
            {
                "component": name,
                "levels": levels,
                "reml_sd": float(np.sqrt(v)),
                "posterior_rms": float(np.sqrt(d.mean())),
                "posterior_median": float(np.median(sd)),
                "q2.5": float(np.quantile(sd, 0.025)),
                "q97.5": float(np.quantile(sd, 0.975)),
                "reml_share": v / total_reml if total_reml > 0 else np.nan,
                "posterior_share": float(d.mean()) / total_post if total_post > 0 else np.nan,
            }
        )
    return pd.DataFrame(out)


def field_sd_table(severities: dict[str, float], fit: MetaFit, posts: dict[str, Posterior]) -> pd.DataFrame:
    """Per named severity: REML's field SD, and each posterior's (root mean square) with its ratio to REML."""
    out = []
    for label, s in severities.items():
        r = float(fit.field_sd_at(s))
        row = {"at": label, "severity": float(s), "reml": r}
        for name, post in posts.items():
            v = rms_field_sd(post, s)
            row[name] = v
            row[f"{name} / reml"] = v / r if r > 0 else np.nan
        out.append(row)
    return pd.DataFrame(out)


def fit_stamp(crop: str) -> dict:
    """What identifies the fit a report describes: fit.json's date and checksum, and this model's version.
    `publish` compares it, so a report from before a refit or a change of the model is not read as current
    (review C, R2: the reports of 2026-12-12 predated D22 and went on being read)."""
    import hashlib

    path = BUILD / crop / "fit.json"
    raw = path.read_bytes()
    return {
        "fitted": json.loads(raw)["fitted"],
        "sha256": hashlib.sha256(raw).hexdigest(),
        "version": VERSION,
    }


# ── the comparison ──


def _q(x: np.ndarray) -> dict:
    x = np.asarray(x, float).ravel()
    return {
        "mean": float(x.mean()),
        "sd": float(x.std()),
        "q2.5": float(np.quantile(x, 0.025)),
        "median": float(np.median(x)),
        "q97.5": float(np.quantile(x, 0.975)),
    }


def compare(crop: Crop, fit: MetaFit, post: Posterior) -> dict:
    prob = crop.prob
    fixed = pd.DataFrame(
        [
            {
                "term": t,
                "reml": fit.beta[t],
                "reml_se": float(np.sqrt(fit.cov_beta.loc[t, t])),
                **_q(post.beta[..., j]),
            }
            for j, t in enumerate(prob.fixed)
        ]
    )
    sds = []
    G = fit.program_cov.to_numpy()
    for j, t in enumerate(prob.random):
        sds.append(
            {
                "component": f"program: {t}",
                "reml": float(np.sqrt(max(G[j, j], 0))),
                **_q(post.sd_program[..., j]),
            }
        )
    for j, g in enumerate(prob.groups):
        sds.append({"component": g, "reml": float(np.sqrt(fit.group_var[g])), **_q(post.sd_groups[..., j])})
    sds.append({"component": "residual", "reml": float(np.sqrt(max(fit.sigma2, 0))), **_q(post.sd_resid)})
    for j, g in enumerate(prob.slopes):
        sds.append({"component": f"random slope: {g}", "reml": float(np.sqrt(fit.slope_var[g])),
                    **_q(post.sd_slopes[..., j])})  # fmt: skip
    sds.append({"component": "field SD (at z̄)", "reml": fit.field_sd, **_q(post.field_sd)})
    if post.het_b is not None:
        sds.append(
            {"component": "heterogeneity slope b on log(1 + S/k)", "reml": fit.het_b, **_q(post.het_b)}
        )
    if post.nu is not None:
        for j, g in enumerate(prob.groups):
            sds.append({"component": f"{g}: t degrees of freedom nu", "reml": np.nan, **_q(post.nu[..., j])})
    sds = pd.DataFrame(sds)
    sds["reml_at_boundary"] = sds["reml"] < 1e-4 * fit.sampling_sd

    coefs = []
    for p in fit.programs:
        draws = coefficients(post, prob, p)
        for j, t in enumerate(prob.fixed):
            if t not in prob.random:
                continue
            coefs.append(
                {
                    "program": p,
                    "term": t,
                    "reml": float(fit.coefficients.loc[p, t]),
                    "reml_se": float(np.sqrt(fit.coefficient_cov[p].loc[t, t])),
                    "post_mean": float(draws[..., j].mean()),
                    "post_sd": float(draws[..., j].std()),
                }
            )
    coefs = pd.DataFrame(coefs)

    from pipeline.fit.response import on_scale
    from pipeline.fit.yield_model import priced

    econ, means_named = [], {}
    R = crop.revenue
    log = crop.scale == "log"
    for p, cost in crop.costs.items():
        draws = post.flat(coefficients(post, prob, p))
        for label, inputs in crop.points.items():
            x = crop.design[p](p, inputs)
            thr = float(on_scale(cost / R, crop.scale))  # the break-even on the model's scale
            sev = float(inputs[crop.severity_input])
            fsd = post.field_sds(sev)
            if prob.slopes:  # D30: each draw's random slopes at the point's covariate
                xs = [x[prob.fixed.index(col)] for _, col in prob.slopes.values()]
                fsd = np.sqrt(fsd**2 + post.slope_var_at(xs)[:, None])
            cf = closed_form(fit, p, x, thr, sev)
            ms = draws @ x
            means_named[f"mean benefit: {p} @ {label}"] = (coefficients(post, prob, p) @ x)[..., None]
            pr = predictive(ms, fsd, thr)
            if log:  # D37: the expected benefit is the lognormal mean; a field's quantiles transform exactly
                fs = np.asarray(fsd, float).reshape(len(ms), -1)
                # each draw's field-averaged benefit (under the Student-t variant's heavy mixing tails the
                # lognormal mean does not exist: those draws are inf and the means NaN, reported as such)
                with np.errstate(over="ignore", invalid="ignore"):
                    fa = np.exp(ms) * np.exp(fs**2 / 2).mean(1) - 1
                fa = np.where(np.isfinite(fa), fa, np.nan)
                pe = priced(cf["mean"], cf["se"], float(np.sqrt(max(cf["sd"] ** 2 - cf["se"] ** 2, 0.0))),
                            cost, R, "log")  # fmt: skip
                fr = (pe["net"], pe["net_lo95"], pe["net_hi95"], R * np.expm1(cf["lo95"]) - cost,
                        R * np.expm1(cf["hi95"]) - cost)  # fmt: skip
                bay = (R * float(fa.mean()) - cost, R * float(np.quantile(fa, 0.025)) - cost,
                       R * float(np.quantile(fa, 0.975)) - cost, R * float(np.expm1(pr["lo95"])) - cost,
                       R * float(np.expm1(pr["hi95"])) - cost)  # fmt: skip
            else:
                fr = (R * cf["mean"] - cost, R * (cf["mean"] - Z95 * cf["se"]) - cost,
                        R * (cf["mean"] + Z95 * cf["se"]) - cost, R * cf["lo95"] - cost, R * cf["hi95"] - cost)  # fmt: skip
                bay = (R * float(ms.mean()) - cost, R * float(np.quantile(ms, 0.025)) - cost,
                       R * float(np.quantile(ms, 0.975)) - cost, R * pr["lo95"] - cost, R * pr["hi95"] - cost)  # fmt: skip
            econ.append(
                {
                    "program": p,
                    "point": label,
                    "cost": cost,
                    "reml_net": fr[0],
                    "reml_net_lo95": fr[1],
                    "reml_net_hi95": fr[2],
                    "reml_field_lo95": fr[3],
                    "reml_field_hi95": fr[4],
                    "reml_p": cf["p"],
                    "bayes_net": bay[0],
                    "bayes_net_lo95": bay[1],
                    "bayes_net_hi95": bay[2],
                    "bayes_field_lo95": bay[3],
                    "bayes_field_hi95": bay[4],
                    "bayes_p": pr["p"],
                    "bayes_p_normal": pr["p_normal"],
                    # the REML mean with the posterior predictive's variance: a closed form the publish step
                    # could use (REML β + u_p, posterior Var(x·coef) + E[field SD²])
                    "hybrid_p": float(norm.sf(thr, cf["mean"], pr["sd"])),
                    "reml_pred_sd": R * cf["sd"],
                    "bayes_pred_sd": R * pr["sd"],
                }
            )
    econ = pd.DataFrame(econ)

    named = {"beta": post.beta, "sd_resid": post.sd_resid, "field_sd": post.field_sd}
    if prob.random:
        named["sd_program"] = post.sd_program
    if prob.groups:
        named["sd_groups"] = post.sd_groups
    if post.nu is not None:
        named["nu"] = post.nu
    for p in fit.programs:
        named[f"coef: {p}"] = coefficients(post, prob, p)
    named.update(means_named)
    diag = diagnostics(named)

    # pointers to the tails the normal model can't see: excess kurtosis of the rotated rows' residuals
    # (given the posterior-mean effects, standardized by √(λ + σ_r²)) and of the trial effects' posterior means
    a = arrays(prob)
    mu = a.X @ post.flat(post.beta).mean(0)
    u = post.flat(post.u_program).mean(0)
    if len(a.ri):
        mu = mu + (a.X[:, a.ri] * u[a.prog]).sum(1)
    for codes, eff in zip(a.group_codes, post.group_effects, strict=True):
        mu = mu + post.flat(eff).mean(0)[codes]
    for codes, x, eff in zip(a.slope_codes, a.slope_x, post.slope_effects, strict=True):
        mu = mu + post.flat(eff).mean(0)[codes] * x
    sr2 = float((post.flat(post.sd_resid) ** 2).mean())
    resid = a.yr - np.einsum("bij,bj->bi", a.Qt, np.r_[mu, 0.0][a.idx])
    std = (resid / np.sqrt(a.lam + sr2))[a.mask]
    tails = {"rows": float(kurtosis(std))}
    for g, eff in zip(prob.groups, post.group_effects, strict=True):
        tails[f"{g} effects"] = float(kurtosis(post.flat(eff).mean(0)))
    return {
        "fixed": fixed,
        "sds": sds,
        "coefficients": coefs,
        "economics": econ,
        "diagnostics": diag,
        "excess_kurtosis": tails,
    }


def summary_text(crop: Crop, fit: MetaFit, cmp: dict, post: Posterior) -> dict:
    e = cmp["economics"]
    d = cmp["diagnostics"]
    return {
        "max_rhat": float(d["rhat"].max()),
        "min_ess": float(d["ess"].min()),
        "divergences": post.divergences,
        "draws": int(post.beta.shape[0] * post.beta.shape[1]),
        "seconds": post.seconds,
        "max_abs_dp": float((e["bayes_p"] - e["reml_p"]).abs().max()) if len(e) else None,
        "mean_abs_dp": float((e["bayes_p"] - e["reml_p"]).abs().mean()) if len(e) else None,
        "max_abs_dp_shape": float((e["bayes_p"] - e["bayes_p_normal"]).abs().max()) if len(e) else None,
        "max_abs_dp_hybrid": float((e["bayes_p"] - e["hybrid_p"]).abs().max()) if len(e) else None,
        "pred_sd_ratio_median": float((e["bayes_pred_sd"] / e["reml_pred_sd"]).median()) if len(e) else None,
        "field_sd_reml": fit.field_sd,
        "field_sd_posterior_median": float(np.median(post.field_sd)),
        "field_sd_posterior_rms": float(np.sqrt((post.field_sd**2).mean())),
    }


# ── the run ──


def run(
    crop_name: str,
    sensitivity: bool = True,
    seed: int = 20261212,
    warmup: int = 1000,
    draws: int = 1000,
    variance: str | None = None,
) -> Path:
    from pipeline.fit.report import _clean, md_table

    t0 = time.perf_counter()
    crop = load(crop_name, variance)
    prob = crop.prob
    fit = reml(prob)
    pri = default_priors(prob)
    post = sample(prob, pri, seed=seed, warmup=warmup, draws=draws)
    cmp = compare(crop, fit, post)
    summ = summary_text(crop, fit, cmp, post)

    sens = {}
    if sensitivity:
        for k in (0.5, 2.0):
            ps = sample(prob, default_priors(prob, k), seed=seed + int(10 * k), warmup=warmup, draws=draws)
            c = compare(crop, fit, ps)
            sens[f"SD priors × {k:g}"] = {
                "sds": c["sds"],
                "economics": c["economics"],
                "summary": summary_text(crop, fit, c, ps),
                "post": ps,
            }
    # heavier tails: Student-t trial effects (nu estimated), same priors otherwise
    pr = default_priors(prob, robust=True)
    pt = sample(prob, pr, seed=seed + 1, warmup=warmup, draws=2 * draws)  # nu mixes slower: twice the draws
    ct = compare(crop, fit, pt)
    robust = {
        "priors": pr.to_dict(prob),
        "sds": ct["sds"],
        "economics": ct["economics"],
        "summary": summary_text(crop, fit, ct, pt),
    }
    # the priors before review C (a half-normal per grouping), to show what the prior on the total changed
    posts = {"posterior": post} | {
        k.replace("SD priors", "SD priors' scale"): v["post"] for k, v in sens.items()
    }
    if sensitivity:
        posts["a prior per grouping (before R1)"] = sample(
            prob, default_priors(prob, per_component=True), seed=seed + 2, warmup=warmup, draws=draws
        )
    severities = {label: float(inputs[crop.severity_input]) for label, inputs in crop.points.items()}
    field = {
        "components": field_components(prob, fit, post),
        "by_severity": field_sd_table({"no disease": 0.0, **severities}, fit, posts),
    }
    if "a prior per grouping (before R1)" in posts:
        field["components_per_grouping_prior"] = field_components(
            prob, fit, posts["a prior per grouping (before R1)"]
        )
    stamp = fit_stamp(crop_name)
    secs = time.perf_counter() - t0

    out = BUILD / crop_name
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "crop": crop_name,
        "fitted": date.today().isoformat(),
        "version": VERSION,
        "fit": stamp,
        "field_sd": field,
        "purpose": "comparison with the REML meta-analytic fit (D16 step 3); not published",
        "model": {
            "likelihood": "meta.py's: rows with known sampling covariance V0 (eigen-rotated per trial unit) + residual heterogeneity",
            "fixed": prob.fixed,
            "random": prob.random,
            "program_covariance": "diagonal",
            "groups": list(prob.groups),
            "n": len(prob.y),
            "sampling_variance": crop.variance,
            "sampling_notes": list(prob.sampling.notes),
            "programs": len(set(prob.programs)),
            "priors": pri.to_dict(prob),
        },
        "sampler": {**post.settings, "seconds": post.seconds, "divergences": post.divergences},
        "summary": summ,
        "run_seconds": secs,
        "fixed": cmp["fixed"],
        "sds": cmp["sds"],
        "coefficients": cmp["coefficients"],
        "economics": cmp["economics"],
        "economics_inputs": {"revenue": crop.revenue, "points": crop.points},
        "diagnostics": cmp["diagnostics"],
        "excess_kurtosis": cmp["excess_kurtosis"],
        "sensitivity": {
            k: {"sds": v["sds"], "summary": v["summary"], "economics": v["economics"]}
            for k, v in sens.items()
        },
        "student_t": robust,
        "notes": crop.notes,
    }
    (out / "bayes.json").write_text(json.dumps(_clean(payload), indent=1, allow_nan=False) + "\n")
    (out / "bayes.md").write_text(
        markdown(crop, fit, cmp, post, pri, summ, sens, robust, secs, md_table, field, stamp)
    )
    return out


def markdown(crop, fit, cmp, post, pri, summ, sens, robust, secs, md_table, field, stamp) -> str:
    prob = crop.prob
    e = cmp["economics"]
    parts = [
        f"# {crop.name.capitalize()}: Bayesian hierarchical model vs REML, {date.today().isoformat()}\n",
        f"Describes `fit.json` fitted {stamp['fitted']} (sha256 {stamp['sha256'][:12]}), model `{stamp['version']}`. "
        "`pipeline.publish` says in `publish.md` when this report is older than the fit or the model it publishes.\n",
        "The Bayesian hierarchical model beside the REML meta-analytic fit (`pipeline/fit/bayes.py`, D16 steps 3 "
        "and 5). It fits the published model exactly (fit.json: the same rows, form, terms fixed at 0, program "
        "deviations, trial groups and V₀; diagonal G), refitted here on the same data so the two sides match. "
        "`pipeline/publish.py` publishes its posterior summaries (seeded, the main model only), with REML as the "
        "check; the API evaluates them in closed form.\n",
        f"- V₀ from each unit's {'own MSE' if crop.variance == 'own' else crop.variance + ' MSE'}"
        + "".join(f"; {n}" for n in prob.sampling.notes)
        + ".\n",
        f"- Rows {len(prob.y)}, programs {len(set(prob.programs))}, fixed terms {', '.join(prob.fixed)}; "
        f"program deviations on {', '.join(prob.random)}.\n"
        f"- NUTS: {post.settings['chains']} chains × {post.settings['draws']} draws ({post.settings['warmup']} warm-up), "
        f"seed {post.settings['seed']}, target acceptance {post.settings['target_accept']}; {post.seconds:.0f} s sampling, "
        f"{secs:.0f} s for the whole run with the sensitivity fits.\n"
        f"- Convergence over {len(cmp['diagnostics'])} reported scalars: max split R-hat {summ['max_rhat']:.4f}, "
        f"min ESS {summ['min_ess']:.0f}, divergences {post.divergences}.\n",
        "## Priors\n",
        md_table(
            pd.DataFrame(
                [
                    {"parameter": f"β {t}", "prior": f"N(0, {s:.3g})"}
                    for t, s in zip(prob.fixed, pri.beta, strict=True)
                ]
                + [
                    {"parameter": f"program SD {t}", "prior": f"half-normal({s:.3g})"}
                    for t, s in zip(prob.random, pri.program, strict=True)
                ]
                + [
                    {
                        "parameter": f"the groupings' total SD ({', '.join(prob.groups)})",
                        "prior": f"half-normal({pri.total:.3g}), split by shares ~ Dirichlet({pri.concentration:g})",
                    },
                    {"parameter": "residual SD", "prior": f"half-normal({pri.resid:.3g})"},
                ]
            )
        ),
        f"The groupings' prior: {PRIOR_CHOSEN}.\n",
        "## The field SD: the posterior beside REML\n",
        "The published field SD is the posterior root mean square. Its parts at the mean severity (`reml_share`, "
        "`posterior_share`: of the field variance). A grouping REML puts near 0 that holds a large posterior share "
        "is variance from the prior, not the data:\n",
        md_table(field["components"]),
        "By severity (no disease and the pressure classes' representative severities): REML, the posterior, the "
        "posterior with every SD prior's scale halved and doubled (the direct test that the data, not the prior, "
        "set the number), and with the earlier prior per grouping:\n",
        md_table(field["by_severity"]),
        *(
            [
                "The parts under the earlier prior per grouping (half-normal(0.1) each), for comparison:\n",
                md_table(field["components_per_grouping_prior"]),
            ]
            if "components_per_grouping_prior" in field
            else []
        ),
        "## Fixed effects\n",
        md_table(cmp["fixed"]),
        "## Heterogeneity SDs\n",
        "REML point estimate vs the posterior (`reml_at_boundary`: REML puts the component at 0). The field SD is "
        "√(Σ groupings² + residual²), the SD the chance to break even uses.\n",
        md_table(cmp["sds"]),
        "### Prior sensitivity (SD priors' scales halved and doubled)\n",
    ]
    wide = cmp["sds"][["component", "reml"]].copy()
    for name, v in [("SD priors × 1", {"sds": cmp["sds"]}), *sens.items()]:
        k = name.removeprefix("SD priors ")
        s = v["sds"].set_index("component")
        wide[f"{k} median"] = wide["component"].map(s["median"])
        wide[f"{k} 95% interval"] = wide["component"].map(
            lambda c, s=s: f"{s.loc[c, 'q2.5']:.4f}–{s.loc[c, 'q97.5']:.4f}"
        )
    parts.append(md_table(wide))
    for name, v in sens.items():
        s = v["summary"]
        parts.append(
            f"- {name}: max |Δ chance to break even| vs REML {s['max_abs_dp']:.3f}; R-hat ≤ {s['max_rhat']:.4f}, "
            f"ESS ≥ {s['min_ess']:.0f}, divergences {s['divergences']}.\n"
        )
    c = cmp["coefficients"]
    parts += [
        "## Program coefficients (β + u_p)\n",
        md_table(c),
        "## Economics: the API's closed form vs the posterior\n",
        f"Net return per acre at the default yield × price (revenue ${crop.revenue:g}/acre) and each program's default "
        "cost. `reml_net_lo95/hi95`: the API's 95% interval of the mean (delta method); `reml_field_lo95/hi95`: a new "
        "field's normal interval, mean ± 1.96 √(se² + field SD²); `reml_p`: the API's chance to break even. "
        "`bayes_*`: the posterior mean, credible interval of the mean, the posterior predictive interval for a new "
        "field (exact mixture quantiles), its chance to break even, and `bayes_p_normal` a normal with the "
        "predictive's mean and SD; `hybrid_p` the REML mean with that SD (a closed form a publish step could use).\n",
        md_table(
            e[
                [
                    "program",
                    "point",
                    "cost",
                    "reml_net",
                    "bayes_net",
                    "reml_net_lo95",
                    "bayes_net_lo95",
                    "reml_net_hi95",
                    "bayes_net_hi95",
                    "reml_field_lo95",
                    "bayes_field_lo95",
                    "reml_field_hi95",
                    "bayes_field_hi95",
                    "reml_p",
                    "bayes_p",
                    "bayes_p_normal",
                    "hybrid_p",
                ]
            ],
            digits=3,
        ),
        f"- Chance to break even, posterior predictive − closed form: max |Δ| {summ['max_abs_dp']:.3f}, mean |Δ| "
        f"{summ['mean_abs_dp']:.3f}; the moment-matched normal vs the exact mixture: max |Δ| {summ['max_abs_dp_shape']:.3f}; "
        f"the hybrid vs the exact mixture: max |Δ| {summ['max_abs_dp_hybrid']:.3f}.\n"
        f"- Predictive SD, posterior / closed form (median over programs and points): {summ['pred_sd_ratio_median']:.3f}. "
        f"Field SD: REML {summ['field_sd_reml']:.4f}, posterior median {summ['field_sd_posterior_median']:.4f}, "
        f"posterior RMS {summ['field_sd_posterior_rms']:.4f}.\n"
        "- Excess kurtosis (0 for normal tails), a rough pointer since the model itself is normal: "
        + "; ".join(f"{k} {v:.2f}" for k, v in cmp["excess_kurtosis"].items())
        + " (rows: rotated residuals given the posterior-mean effects, standardized by √(λ + σ_r²); trial: the "
        "trial effects' posterior means, which are shrunk).\n",
        "## Heavier tails: Student-t trial effects\n",
        "The same model with the trial effects Student-t, nu ~ Gamma(2, rate 0.1) (prior median ≈ 17), to see what "
        "the normal model's tails hide. `field SD` here is the scale √(σ_t² + σ_r²), not an SD. The predictive "
        "integrates the t exactly as a scale mixture of normals (midpoint quantiles of its mixing distribution).\n",
        md_table(robust["sds"]),
        md_table(
            robust["economics"][
                [
                    "program",
                    "point",
                    "reml_p",
                    "bayes_p",
                    "reml_field_lo95",
                    "bayes_field_lo95",
                    "reml_field_hi95",
                    "bayes_field_hi95",
                ]
            ]
            .rename(
                columns={
                    "bayes_p": "t_p",
                    "bayes_field_lo95": "t_field_lo95",
                    "bayes_field_hi95": "t_field_hi95",
                }
            )
            .assign(normal_p=e["bayes_p"].to_numpy()),
            digits=3,
        ),
        f"- Chance to break even, t predictive − closed form: max |Δ| {robust['summary']['max_abs_dp']:.3f}, mean |Δ| "
        f"{robust['summary']['mean_abs_dp']:.3f}; R-hat ≤ {robust['summary']['max_rhat']:.4f}, ESS ≥ "
        f"{robust['summary']['min_ess']:.0f}, divergences {robust['summary']['divergences']}.\n",
        "## Notes\n",
        "".join(f"- {n}\n" for n in crop.notes),
    ]
    return "\n".join(parts)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.fit.bayes", description=__doc__.splitlines()[0])
    ap.add_argument("crop", choices=[*CROPS, "all"])
    ap.add_argument("--no-sensitivity", action="store_true", help="skip the prior-sensitivity fits")
    ap.add_argument("--seed", type=int, default=20261212)
    ap.add_argument("--warmup", type=int, default=1000)
    ap.add_argument("--draws", type=int, default=1000)
    ap.add_argument(
        "--variance",
        choices=["own", "pooled", "moderated"],
        default=None,
        help="the MSE behind V0 (prepare; default yield_model.SAMPLING, the published fits')",
    )
    args = ap.parse_args(argv)
    import numpyro

    numpyro.set_host_device_count(4)
    for c in CROPS if args.crop == "all" else (args.crop,):
        t0 = time.perf_counter()
        out = run(c, not args.no_sensitivity, args.seed, args.warmup, args.draws, args.variance)
        print(f"{c}: {out / 'bayes.md'} ({time.perf_counter() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
