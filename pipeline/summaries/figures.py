"""The trial summaries' figures (matplotlib, static PNG). Colors are the web app's tokens (web/src/app.css)."""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager

BRAND = "#0b6623"
INK = "#233b2d"
MUTED = "#566359"
LINE = "#dce2d7"
MEANS = "#c86a12"  # series-2: means-only trials, set apart from plot-level ones

_installed = {f.name for f in font_manager.fontManager.ttflist}
FONTS = [f for f in ("Arial", "Liberation Sans", "DejaVu Sans") if f in _installed] or ["sans-serif"]

plt.rcParams.update(
    {
        "font.family": FONTS,
        "font.size": 9,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": LINE,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "axes.grid.axis": "x",
        "grid.color": LINE,
        "grid.linewidth": 0.8,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "legend.frameon": False,
        "savefig.dpi": 160,
        "savefig.bbox": "tight",
    }
)

WIDTH = 7.5
RNG_SEED = 20261212  # jitter only: the points' positions along the value axis are the data


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def save(fig: plt.Figure, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
    return path.name


def trials_by_year(trials: pd.DataFrame, path: Path) -> str:
    """Bars: trials per year, plot-level and means-only stacked."""
    t = trials.groupby(["year", "data_level"]).size().unstack(fill_value=0)
    years = list(range(int(t.index.min()), int(t.index.max()) + 1))
    t = t.reindex(years, fill_value=0)
    fig, ax = plt.subplots(figsize=(WIDTH, 2.4))
    bottom = np.zeros(len(t))
    for level, color, label in (("plots", BRAND, "plot data"), ("means", MEANS, "trial means only")):
        if level not in t:
            continue
        ax.bar(t.index, t[level], bottom=bottom, color=color, width=0.7, label=label, edgecolor="white")
        bottom += t[level].to_numpy()
    for x, n in zip(t.index, bottom, strict=True):
        if n:
            ax.text(x, n, f"{int(n)}", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks(years)
    ax.set_ylabel("Trials")
    ax.grid(axis="x", visible=False)
    ax.grid(axis="y", visible=True)
    if "means" in t:
        ax.legend(loc="upper left")
    ax.set_ylim(0, bottom.max() * 1.15)
    return save(fig, path)


def sqrt_axis(ax: plt.Axes, xmax: float) -> None:
    """A square-root x scale for severities (0 to 100): most trials sit at low severity, and a square
    root spreads them out while keeping 0 on the axis (a log scale can't). Ticks at round values."""
    ax.set_xscale("function", functions=(lambda v: np.sqrt(np.clip(v, 0, None)), np.square))
    top = max(xmax, 1) * 1.05
    ticks = [t for t in (0, 1, 2, 5, 10, 20, 30, 50, 75, 100) if t <= top]
    ax.set_xticks(ticks, [f"{t:g}" for t in ticks])
    ax.set_xlim(0, top)


def withalpha(color: str, alpha: float) -> tuple[float, float, float, float]:
    r, g, b, _ = matplotlib.colors.to_rgba(color)
    return (r, g, b, alpha)


def box_stats(v: np.ndarray, fwd, back) -> dict[str, float]:
    """Box-plot statistics of `v` computed on the scale `fwd` and returned on the original scale `back`:
    quartiles, median, whiskers to the furthest value within 1.5 × IQR of the box, and the mean."""
    t = fwd(v[~np.isnan(v)])
    q1, med, q3 = np.percentile(t, [25, 50, 75])
    iqr = q3 - q1
    lo = t[t >= q1 - 1.5 * iqr].min()
    hi = t[t <= q3 + 1.5 * iqr].max()
    return {
        "q1": float(back(q1)),
        "med": float(back(med)),
        "q3": float(back(q3)),
        "whislo": float(back(lo)),
        "whishi": float(back(hi)),
        "mean": float(back(t.mean())),
        "fliers": [],
    }


def strip(
    df: pd.DataFrame,
    cat: str,
    value: str,
    path: Path,
    *,
    order: list[str] | None = None,
    xlabel: str,
    cuts: tuple[float, ...] = (),
    clip: tuple[float, float] | None = None,
    zero: bool = False,
    count: str = "trial_id",
    count_label: str = "trial",
    dot: str = "comparison",
    sqrt: bool = False,
) -> str:
    """One row per category: a box plot (quartiles, median, whiskers, × at the mean) with every value
    as a dot on top (jittered vertically). Values outside `clip` are drawn at its edge as open circles. Dashed lines at `cuts`. `sqrt`: the
    x axis on a square-root scale (`sqrt_axis`, for severities)."""
    df = df.dropna(subset=[value])
    if order is None:
        order = list(df.groupby(cat, observed=True)[value].median().sort_values().index)
    order = [o for o in order if (df[cat] == o).any()]
    rng = np.random.default_rng(RNG_SEED)
    fig, ax = plt.subplots(figsize=(WIDTH, 0.8 + 0.32 * max(len(order), 3)))
    # The box, whiskers and mean are computed on the axis's own scale (square root for severities) and
    # back-transformed, so they describe the shape the reader sees; medians and quartiles are the same on
    # either scale, the whiskers (1.5 × IQR) and the mean are not.
    fwd, back = (np.sqrt, np.square) if sqrt else (lambda a: a, lambda a: a)
    outside = 0
    for i, c in enumerate(order):
        v = df.loc[df[cat] == c, value].to_numpy(float)
        stats = box_stats(v, fwd, back)
        ax.bxp(
            [stats],
            positions=[i],
            orientation="horizontal",
            widths=0.62,
            showfliers=False,
            showmeans=True,
            meanline=False,
            patch_artist=True,
            boxprops={"facecolor": withalpha(LINE, 0.9), "edgecolor": MUTED, "linewidth": 0.9},
            medianprops={"color": INK, "linewidth": 2.2, "solid_capstyle": "butt"},
            whiskerprops={"color": MUTED, "linewidth": 0.9},
            capprops={"color": MUTED, "linewidth": 0.9},
            meanprops={"marker": "x", "markeredgecolor": INK, "markersize": 7, "markeredgewidth": 1.6},
            zorder=2,
        )
        y = i + rng.uniform(-0.25, 0.25, len(v))
        if clip:
            lo, hi = clip
            out = (v < lo) | (v > hi)
            outside += int(out.sum())
            ax.scatter(
                np.clip(v[out], lo, hi),
                y[out],
                s=14,
                facecolors="none",
                edgecolors=BRAND,
                linewidths=0.8,
                zorder=3,
            )
            v, y = v[~out], y[~out]
        ax.scatter(v, y, s=12, color=BRAND, alpha=0.45, linewidths=0, zorder=3)
    labels = [f"{c}  ({plural(df.loc[df[cat] == c, count].nunique(), count_label)})" for c in order]
    ax.set_yticks(range(len(order)), labels)
    ax.set_ylim(len(order) - 0.5, -0.5)
    for x in cuts:
        ax.axvline(x, color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)))
    if zero:
        ax.axvline(0, color=INK, linewidth=0.8)
    if clip:
        ax.set_xlim(clip[0] - 0.03 * (clip[1] - clip[0]), clip[1] + 0.03 * (clip[1] - clip[0]))
    if sqrt:
        sqrt_axis(ax, float(df[value].max()))
    ax.set_xlabel(xlabel)
    ax.tick_params(axis="y", length=0)
    mean = "mean on the square-root scale, squared back" if sqrt else "mean"
    note = (
        f"Dots: one per {dot}. Box: middle half, dark line: median, whiskers: to 1.5 × the box's width"
        f"{' (on the square-root scale)' if sqrt else ''}; ×: {mean}."
    )
    if outside:
        note += f" {outside} beyond the axis drawn at its edge as open circles."
    ax.set_title(note, loc="left", fontsize=8, color=MUTED)
    return save(fig, path)


def benefit_vs_severity(
    d: pd.DataFrame, path: Path, *, xlabel: str, cuts: tuple[float, ...], clip: tuple[float, float]
) -> str:
    """Every comparison's benefit (% of untreated yield) against the untreated severity, with its 95%
    sampling interval (vertical line). x on a square-root scale (`sqrt_axis`)."""
    d = d.dropna(subset=["benefit_pct", "severity_check"])
    lo, hi = clip
    fig, ax = plt.subplots(figsize=(WIDTH, 3.8))
    y = d["benefit_pct"].to_numpy(float)
    x = d["severity_check"].to_numpy(float)
    hw = d["half_width_pct"].to_numpy(float)
    has = ~np.isnan(hw)
    ax.vlines(
        x[has],
        np.clip(y[has] - hw[has], lo, hi),
        np.clip(y[has] + hw[has], lo, hi),
        color=BRAND,
        alpha=0.12,
        linewidth=0.8,
    )
    inside = (y >= lo) & (y <= hi)
    ax.scatter(x[inside], y[inside], s=10, color=BRAND, alpha=0.55, linewidths=0, zorder=3)
    ax.scatter(
        x[~inside],
        np.clip(y[~inside], lo, hi),
        s=14,
        facecolors="none",
        edgecolors=BRAND,
        linewidths=0.8,
        zorder=3,
    )
    ax.axhline(0, color=INK, linewidth=0.8)
    for c in cuts:
        ax.axvline(c, color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)))
    sqrt_axis(ax, float(x.max()))
    ax.set_ylim(lo - 0.03 * (hi - lo), hi + 0.03 * (hi - lo))
    ax.grid(axis="y", visible=True)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Yield benefit (% of untreated)")
    note = "Dots: one treatment compared with its untreated check; lines: its 95% sampling interval."
    if (~inside).any():
        note += f" {int((~inside).sum())} beyond the axis drawn at its edge as open circles."
    ax.set_title(note, loc="left", fontsize=8, color=MUTED)
    return save(fig, path)


def control_forest(
    cells: pd.DataFrame,
    path: Path,
    *,
    disease: str,
    mean: float | None,
    xlim: tuple[float, float] = (-100, 100),
    thin_below: int = 5,
) -> str:
    """One disease's percent control by program (`data.control_cells`), best first: the estimate as a
    dot (hollow when thin), its 95% interval on the mean as a thick bar and the 95% prediction interval
    for a new trial as a thin line. Intervals beyond `xlim` stop at its edge with an arrowhead. Lines at
    0 and at the disease's mean control over programs."""
    c = cells[cells["disease"] == disease].sort_values("control", ascending=False)
    n = len(c)
    lo, hi = xlim
    fig, ax = plt.subplots(figsize=(WIDTH, 0.9 + 0.27 * max(n, 3)))
    y = np.arange(n)
    pl, ph = c["pi_lo"].to_numpy(float), c["pi_hi"].to_numpy(float)
    ax.hlines(y, np.clip(pl, lo, hi), np.clip(ph, lo, hi), color=MUTED, linewidth=0.9, zorder=2)
    for edge, beyond, mk in ((lo, pl < lo, "<"), (hi, ph > hi, ">")):
        if beyond.any():
            ax.scatter(np.full(beyond.sum(), edge), y[beyond], marker=mk, s=14, color=MUTED, zorder=2)
    ax.hlines(
        y,
        np.clip(c["lo"].to_numpy(float), lo, hi),
        np.clip(c["hi"].to_numpy(float), lo, hi),
        color=withalpha(BRAND, 0.45),
        linewidth=5,
        zorder=3,
    )
    thin = c["thin"].to_numpy(bool)
    est = c["control"].to_numpy(float)
    ax.scatter(est[~thin], y[~thin], s=30, color=BRAND, edgecolors="white", linewidths=0.6, zorder=4)
    ax.scatter(est[thin], y[thin], s=30, facecolors="white", edgecolors=BRAND, linewidths=1.4, zorder=4)
    ax.axvline(0, color=INK, linewidth=0.8, zorder=1)
    if mean is not None:
        ax.axvline(mean, color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)), zorder=1)
        ax.text(mean, -0.75, f" disease mean {mean:.0f}%", fontsize=7.5, color=MUTED, va="bottom", ha="left")
    labels = [
        f"{p}  ({plural(int(t), 'trial')}{', thin' if th else ''})"
        for p, t, th in zip(c["program"], c["trials"], thin, strict=True)
    ]
    ax.set_yticks(y, labels)
    ax.set_ylim(n - 0.5, -1.1)
    ax.set_xlim(lo - 0.02 * (hi - lo), hi + 0.02 * (hi - lo))
    ax.set_xticks(np.arange(lo, hi + 1, 25))
    ax.set_xlabel(f"Percent control of {disease} (disease severity, % less than the untreated check)")
    ax.tick_params(axis="y", length=0)
    note = (
        "Dot: estimate; thick bar: 95% interval on the program's mean; thin line: 95% range for a new trial. "
        f"Hollow dot: thin (under {thin_below} trials)."
    )
    if (pl < lo).any() or (ph > hi).any():
        note += " Arrowheads: the range goes past the axis."
    ax.set_title(note, loc="left", fontsize=8, color=MUTED, wrap=True)
    return save(fig, path)


def check_scatter(
    u: pd.DataFrame,
    x: str,
    path: Path,
    *,
    xlabel: str,
    clip: tuple[float, float],
    cuts: tuple[float, ...] = (),
    sqrt: bool = False,
) -> str:
    """One dot per untreated check (`data.unit_benefit`): its mean benefit over its comparisons against `x`,
    the dot's area growing with the number of comparisons. With `cuts`, the median of the checks in each
    class drawn as a step across the class (dashed lines at the cuts)."""
    u = u.dropna(subset=[x, "benefit_pct"])
    lo, hi = clip
    xs, y = u[x].to_numpy(float), u["benefit_pct"].to_numpy(float)
    n = u["comparisons"].to_numpy(float)
    fig, ax = plt.subplots(figsize=(WIDTH, 3.6))
    inside = (y >= lo) & (y <= hi)
    size = 8 + 4 * n
    ax.scatter(xs[inside], y[inside], s=size[inside], color=BRAND, alpha=0.45, linewidths=0, zorder=3)
    ax.scatter(
        xs[~inside],
        np.clip(y[~inside], lo, hi),
        s=size[~inside],
        facecolors="none",
        edgecolors=BRAND,
        linewidths=0.8,
        zorder=3,
    )
    ax.axhline(0, color=INK, linewidth=0.8)
    if cuts:
        edges = [0.0, *cuts, max(float(xs.max()), cuts[-1]) * 1.05]
        for a, b in pairwise(edges):
            sel = (xs >= a) & (xs < b) if b != edges[-1] else xs >= a
            if sel.sum() >= 3:
                m = float(np.median(y[sel]))
                ax.hlines(m, a, b, color=INK, linewidth=2.2, zorder=4)
                mid = ((np.sqrt(a) + np.sqrt(b)) / 2) ** 2 if sqrt else (a + b) / 2
                ax.text(
                    mid,
                    m,
                    f"{m:.1f}",
                    fontsize=7.5,
                    color=INK,
                    va="bottom",
                    ha="center",
                    zorder=5,
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1},
                )
        for c in cuts:
            ax.axvline(c, color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)))
    if sqrt:
        sqrt_axis(ax, float(xs.max()))
    ax.set_ylim(lo - 0.03 * (hi - lo), hi + 0.03 * (hi - lo))
    ax.grid(axis="y", visible=True)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Mean yield benefit (% of untreated)")
    note = (
        "Dots: one per untreated check, its mean over the treatments compared with it (larger: more of them)."
    )
    if cuts:
        note += " Dark steps: the median check in each class."
    if (~inside).any():
        note += f" {int((~inside).sum())} beyond the axis at its edge."
    ax.set_title(note, loc="left", fontsize=8, color=MUTED, wrap=True)
    return save(fig, path)
