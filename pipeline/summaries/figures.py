"""The trial summaries' figures (matplotlib, static PNG). The colors and fonts are the CPN tools'
shared look (@cpn/ui): the tokens in reports/trial-summaries/_header.html (a test checks they agree) and the
book's own font files, so the figures come out the same on any machine.

Every figure is the same fixed width, `WIDTH` × `DPI` = 1400 px, shown at the book's ~700 px column: twice
the display resolution, so text set in points reads at about 1.4 px per point (9.5 pt body ≈ 13 px, 8.5 pt
ticks ≈ 12 px). The layout is constrained within that size (no tight bounding box that grows the image), long
category labels wrap, and no figure is taller than `MAX_HEIGHT` (1.5 × its width): charts with a row per
category fit their rows to it (`rows`), and `start` refuses a figure that would still be taller, so new data
fails the build rather than shipping an unreadable figure.

Each figure carries a short title and a muted subtitle (`Head`: the crop and data scope, a reading key) in a
band above the plot, left-aligned, so a saved image stands alone. The longer explanation of the marks goes in
the caption below the figure: each function returns a `Fig`, its file name and that note, and `book.figure`
adds the note to the caption."""

from __future__ import annotations

import tempfile
import textwrap
from collections.abc import Collection
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from matplotlib import font_manager

GREEN = "#347a3e"  # --color-brand-600: the marks
BRAND = "#00572f"  # --color-brand-700: titles, and fills that carry white text
INK = "#233b2d"
MUTED = "#566359"
LINE = "#dce2d7"
MEANS = "#c86a12"  # series-2: means-only trials, set apart from plot-level ones

SOURCES = Path(__file__).resolve().parents[2] / "reports" / "trial-summaries"
_fonts = tempfile.TemporaryDirectory(prefix="cpn-figure-fonts-")  # removed when Python exits


def _add_font(file: str, family: str, weight: int, style: str = "Regular") -> str:
    """One weight of the book's variable web fonts, as the plain TrueType file matplotlib reads."""
    font = instancer.instantiateVariableFont(TTFont(SOURCES / file), {"wght": weight})
    font.flavor = None
    for name_id, text in ((1, family), (2, style), (4, f"{family} {style}")):
        font["name"].setName(text, name_id, 3, 1, 0x409)
    path = Path(_fonts.name) / f"{Path(file).stem}-{weight}.ttf"
    font.save(path)
    font_manager.fontManager.addfont(path)
    return family


SANS = _add_font("red-hat-text.woff2", "Red Hat Text", 400)
_add_font("red-hat-text-italic.woff2", "Red Hat Text", 400, "Italic")
HEADING = _add_font("roboto-condensed.woff2", "Roboto Condensed", 700, "Bold")
FONTS = [SANS, "DejaVu Sans"]  # the second, which matplotlib brings, for a sign the first doesn't have

plt.rcParams.update(
    {
        "font.family": FONTS,
        "font.size": 9.5,
        "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8.5,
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
        "figure.dpi": 200,
        "savefig.dpi": 200,
        "figure.constrained_layout.use": True,
        "figure.constrained_layout.h_pad": 0.04,
        "figure.constrained_layout.w_pad": 0.04,
    }
)

WIDTH = 7.0  # inches: 1400 px at DPI, shown at ~700 px
MAX_HEIGHT = 1.5 * WIDTH  # inches, title band included
DPI = 200
LABEL_WRAP = 44  # characters: longer category labels wrap onto a second line
NBSP = "\u00a0"  # textwrap breaks only at ASCII whitespace
RNG_SEED = 20261212  # jitter only: the points' positions along the value axis are the data


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


class Head(NamedTuple):
    """A figure's title (one line) and subtitle (at most two lines)."""

    title: str
    subtitle: str = ""


TITLE_SIZE, SUBTITLE_SIZE = 10.5, 9
TITLE_CHARS, SUBTITLE_CHARS = 80, 118  # what fits across WIDTH at those sizes
PAD = 0.06  # inches: the title band's margins


class FigureTooTall(ValueError):
    pass


def _band(head: Head) -> tuple[float, list[str]]:
    """The title band's height (inches) and the subtitle's lines."""
    if len(head.title) > TITLE_CHARS:
        raise ValueError(f"figure title longer than one line: {head.title!r}")
    sub = textwrap.wrap(head.subtitle, SUBTITLE_CHARS) if head.subtitle else []
    if len(sub) > 2:
        raise ValueError(f"figure subtitle longer than two lines: {head.subtitle!r}")
    h = 2 * PAD + TITLE_SIZE * 1.25 / 72 + len(sub) * SUBTITLE_SIZE * 1.3 / 72
    return h, sub


def band_height(head: Head) -> float:
    return _band(head)[0]


def start(height: float, head: Head, *, layout: bool = True) -> tuple[plt.Figure, plt.Axes]:
    """A figure `height` inches tall below its title band: the title and subtitle at the top left, the plot
    laid out (constrained) in the rest."""
    band, sub = _band(head)
    total = height + band
    if total > MAX_HEIGHT + 1e-6:
        raise FigureTooTall(f"{head.title!r}: {total:.2f} in tall, over the {MAX_HEIGHT:g} in cap")
    fig, ax = plt.subplots(figsize=(WIDTH, total), layout="constrained" if layout else "none")
    if layout:
        fig.get_layout_engine().set(rect=(0, 0, 1, 1 - band / total))
    else:
        fig.subplots_adjust(0, 0, 1, 1 - band / total)
    x, y = PAD / WIDTH, 1 - PAD / total
    fig.text(
        x, y, head.title, ha="left", va="top", fontsize=TITLE_SIZE, family=HEADING, weight="bold", color=BRAND
    )
    if sub:
        y -= TITLE_SIZE * 1.3 / 72 / total
        fig.text(
            x, y, "\n".join(sub), ha="left", va="top", fontsize=SUBTITLE_SIZE, color=MUTED, linespacing=1.3
        )
    return fig, ax


class Rows(NamedTuple):
    """Category rows laid out in inches down the y axis: each row's centre and height, the whole span, and
    `unit`, a one-line row's height (marks scale with it)."""

    centers: np.ndarray
    heights: np.ndarray
    span: float
    unit: float


def rows(
    labels: list[str],
    budget: float,
    *,
    single: float = 0.25,
    extra: float = 0.09,
    floor_line: float = 0.14,
    floor_pad: float = 0.04,
) -> Rows:
    """Rows for `labels`: `single` inches for a one-line label, `extra` more per wrapped line. Over `budget`
    inches, every row shrinks toward its floor (its label's lines at `floor_line` plus `floor_pad`, so labels
    never overlap) in the same proportion; under the floors, `FigureTooTall`."""
    lines = np.array([label.count("\n") + 1 for label in labels], float)
    want = single + extra * (lines - 1)
    floor = floor_line * lines + floor_pad
    f = 0.0
    if want.sum() > budget:
        f = (want.sum() - budget) / (want.sum() - floor.sum())
        if f > 1:
            raise FigureTooTall(f"{len(labels)} rows need {floor.sum():.2f} in, the cap leaves {budget:.2f}")
    h = want - f * (want - floor)
    edges = np.concatenate([[0.0], np.cumsum(h)])
    unit = single - f * (single - floor_line - floor_pad)
    return Rows(edges[:-1] + h / 2, h, float(edges[-1]), float(unit))


def row_axis(ax: plt.Axes, r: Rows, labels: list[str], *, top: float = 0.0, least: int = 3) -> None:
    """The y axis for `rows`: a label at each row's centre, the first row at the top. Under `least` rows,
    the rows sit in the middle of `least` rows' space. `top`: extra room above the first row (inches)."""
    ax.set_yticks(r.centers, labels)
    for t in ax.get_yticklabels():
        t.set_linespacing(1.0)
    margin = max(0.0, least * r.unit - r.span) / 2
    ax.set_ylim(r.span + margin, -margin - top)
    ax.tick_params(axis="y", length=0)


def row_plot_height(r: Rows, least: int = 3) -> float:
    return max(r.span, least * r.unit)


class Fig(NamedTuple):
    """A saved figure: its file name and the note explaining its marks, for the caption."""

    name: str
    note: str = ""


def save(fig: plt.Figure, path: Path, note: str = "") -> Fig:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return Fig(path.name, note)


def wrap(name: str, count: str = "", width: int = LABEL_WRAP) -> str:
    """A category label, wrapped at `width` characters; `count` (e.g. "(12 trials)") is kept whole."""
    label = f"{name}  {count.replace(' ', NBSP)}" if count else name
    return textwrap.fill(label, width, break_long_words=False)


def trials_by_year(trials: pd.DataFrame, path: Path, *, head: Head) -> Fig:
    """Bars: trials per year, plot-level and means-only stacked."""
    t = trials.groupby(["year", "data_level"]).size().unstack(fill_value=0)
    years = list(range(int(t.index.min()), int(t.index.max()) + 1))
    t = t.reindex(years, fill_value=0)
    fig, ax = start(2.6, head)
    bottom = np.zeros(len(t))
    for level, color, label in (("plots", GREEN, "plot data"), ("means", MEANS, "trial means only")):
        if level not in t:
            continue
        ax.bar(t.index, t[level], bottom=bottom, color=color, width=0.7, label=label, edgecolor="white")
        bottom += t[level].to_numpy()
    for x, n in zip(t.index, bottom, strict=True):
        if n:
            ax.text(x, n, f"{int(n)}", ha="center", va="bottom", fontsize=8.5, color=INK)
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
    accent: Collection[str] = (),
    accent_label: str = "",
    head: Head,
) -> Fig:
    """`accent`: categories drawn in the second series color (`MEANS`), named `accent_label` in the note.
    One row per category: a box plot (quartiles, median, whiskers, × at the mean) with every value
    as a dot on top (jittered vertically). Values outside `clip` are drawn at its edge as open circles. Dashed lines at `cuts`. `sqrt`: the
    x axis on a square-root scale (`sqrt_axis`, for severities)."""
    df = df.dropna(subset=[value])
    if order is None:
        order = list(df.groupby(cat, observed=True)[value].median().sort_values().index)
    order = [o for o in order if (df[cat] == o).any()]
    rng = np.random.default_rng(RNG_SEED)
    labels = [wrap(c, f"({plural(df.loc[df[cat] == c, count].nunique(), count_label)})") for c in order]
    fixed = 0.75  # the x axis, its label and the margins
    r = rows(labels, MAX_HEIGHT - band_height(head) - fixed)
    fig, ax = start(fixed + row_plot_height(r), head)
    # The box, whiskers and mean are computed on the axis's own scale (square root for severities) and
    # back-transformed, so they describe the shape the reader sees; medians and quartiles are the same on
    # either scale, the whiskers (1.5 × IQR) and the mean are not.
    fwd, back = (np.sqrt, np.square) if sqrt else (lambda a: a, lambda a: a)
    outside = 0
    for i, c in enumerate(order):
        v = df.loc[df[cat] == c, value].to_numpy(float)
        col = MEANS if c in accent else GREEN
        stats = box_stats(v, fwd, back)
        ax.bxp(
            [stats],
            positions=[r.centers[i]],
            orientation="horizontal",
            widths=0.62 * r.unit,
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
        y = r.centers[i] + rng.uniform(-0.25, 0.25, len(v)) * r.unit
        if clip:
            lo, hi = clip
            out = (v < lo) | (v > hi)
            outside += int(out.sum())
            ax.scatter(
                np.clip(v[out], lo, hi),
                y[out],
                s=14,
                facecolors="none",
                edgecolors=col,
                linewidths=0.8,
                zorder=3,
            )
            v, y = v[~out], y[~out]
        ax.scatter(v, y, s=12, color=col, alpha=0.45, linewidths=0, zorder=3)
    row_axis(ax, r, labels)
    for x in cuts:
        ax.axvline(x, color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)))
    if zero:
        ax.axvline(0, color=INK, linewidth=0.8)
    if clip:
        ax.set_xlim(clip[0] - 0.03 * (clip[1] - clip[0]), clip[1] + 0.03 * (clip[1] - clip[0]))
    if sqrt:
        sqrt_axis(ax, float(df[value].max()))
    ax.set_xlabel(xlabel)
    mean = "mean on the square-root scale, squared back" if sqrt else "mean"
    note = (
        f"Dots: one per {dot}. Box: middle half, dark line: median, whiskers: to 1.5 × the box's width"
        f"{' (on the square-root scale)' if sqrt else ''}; ×: {mean}."
    )
    if accent and accent_label:
        note += f" Orange dots: {accent_label}."
    if outside:
        note += f" {outside} beyond the axis drawn at its edge as open circles."
    return save(fig, path, note)


def benefit_vs_severity(
    d: pd.DataFrame,
    path: Path,
    *,
    xlabel: str,
    cuts: tuple[float, ...],
    clip: tuple[float, float],
    head: Head,
) -> Fig:
    """Every comparison's benefit (% of non-treated yield) against the non-treated severity, with its 95%
    sampling interval (vertical line). x on a square-root scale (`sqrt_axis`)."""
    d = d.dropna(subset=["benefit_pct", "severity_check"])
    lo, hi = clip
    fig, ax = start(3.9, head)
    y = d["benefit_pct"].to_numpy(float)
    x = d["severity_check"].to_numpy(float)
    hw = d["half_width_pct"].to_numpy(float)
    has = ~np.isnan(hw)
    ax.vlines(
        x[has],
        np.clip(y[has] - hw[has], lo, hi),
        np.clip(y[has] + hw[has], lo, hi),
        color=GREEN,
        alpha=0.12,
        linewidth=0.8,
    )
    inside = (y >= lo) & (y <= hi)
    ax.scatter(x[inside], y[inside], s=10, color=GREEN, alpha=0.55, linewidths=0, zorder=3)
    ax.scatter(
        x[~inside],
        np.clip(y[~inside], lo, hi),
        s=14,
        facecolors="none",
        edgecolors=GREEN,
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
    ax.set_ylabel("Yield benefit (% of non-treated)")
    note = "Dots: one treatment compared with its non-treated check; lines: its 95% sampling interval."
    if (~inside).any():
        note += f" {int((~inside).sum())} beyond the axis drawn at its edge as open circles."
    return save(fig, path, note)


def control_forest(
    cells: pd.DataFrame,
    path: Path,
    *,
    disease: str,
    mean: float | None,
    xlim: tuple[float, float] = (-100, 100),
    thin_below: int = 5,
    head: Head,
) -> Fig:
    """One disease's percent control by program (`data.control_cells`), best first: the estimate as a
    dot (hollow when thin), its 95% interval on the mean as a thick bar and the 95% prediction interval
    for a new trial as a thin line. Intervals beyond `xlim` stop at its edge with an arrowhead. Lines at
    0 and at the disease's mean control over programs."""
    c = cells[cells["disease"] == disease].sort_values("control", ascending=False)
    lo, hi = xlim
    labels = [
        wrap(p, f"({plural(int(t), 'trial')}{', thin' if th else ''})")
        for p, t, th in zip(c["program"], c["trials"], c["thin"].to_numpy(bool), strict=True)
    ]
    fixed, top = 0.75, 0.25  # the x axis and margins; room above the rows for the mean's label
    r = rows(labels, MAX_HEIGHT - band_height(head) - fixed - top)
    fig, ax = start(fixed + top + row_plot_height(r), head)
    y = r.centers
    pl, ph = c["pi_lo"].to_numpy(float), c["pi_hi"].to_numpy(float)
    ax.hlines(y, np.clip(pl, lo, hi), np.clip(ph, lo, hi), color=MUTED, linewidth=0.9, zorder=2)
    for edge, beyond, mk in ((lo, pl < lo, "<"), (hi, ph > hi, ">")):
        if beyond.any():
            ax.scatter(np.full(beyond.sum(), edge), y[beyond], marker=mk, s=14, color=MUTED, zorder=2)
    ax.hlines(
        y,
        np.clip(c["lo"].to_numpy(float), lo, hi),
        np.clip(c["hi"].to_numpy(float), lo, hi),
        color=withalpha(GREEN, 0.45),
        linewidth=5,
        zorder=3,
    )
    thin = c["thin"].to_numpy(bool)
    est = c["control"].to_numpy(float)
    ax.scatter(est[~thin], y[~thin], s=30, color=GREEN, edgecolors="white", linewidths=0.6, zorder=4)
    ax.scatter(est[thin], y[thin], s=30, facecolors="white", edgecolors=GREEN, linewidths=1.4, zorder=4)
    ax.axvline(0, color=INK, linewidth=0.8, zorder=1)
    if mean is not None:
        ax.axvline(mean, color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)), zorder=1)
        right = mean > (lo + hi) / 2 + 0.25 * (hi - lo)  # near the right edge: the label to the line's left
        label = f"disease mean {mean:.0f}% " if right else f" disease mean {mean:.0f}%"
        ax.text(mean, -0.08, label, fontsize=8.5, color=MUTED, va="bottom", ha="right" if right else "left")
    row_axis(ax, r, labels, top=top)
    ax.set_xlim(lo - 0.02 * (hi - lo), hi + 0.02 * (hi - lo))
    ax.set_xticks(np.arange(lo, hi + 1, 25))
    ax.set_xlabel(f"Percent control of {disease} (% less severity than the non-treated check)")
    note = (
        "Dot: estimate; thick bar: 95% interval on the program's mean; thin line: 95% range for a new trial. "
        f"Hollow dot: thin (under {thin_below} trials)."
    )
    if (pl < lo).any() or (ph > hi).any():
        note += " Arrowheads: the range goes past the axis."
    return save(fig, path, note)


def check_scatter(
    u: pd.DataFrame,
    x: str,
    path: Path,
    *,
    xlabel: str,
    clip: tuple[float, float],
    cuts: tuple[float, ...] = (),
    sqrt: bool = False,
    head: Head,
) -> Fig:
    """One dot per non-treated check (`data.unit_benefit`): its mean benefit over its comparisons against `x`,
    the dot's area growing with the number of comparisons. With `cuts`, the median of the checks in each
    class drawn as a step across the class (dashed lines at the cuts)."""
    u = u.dropna(subset=[x, "benefit_pct"])
    lo, hi = clip
    xs, y = u[x].to_numpy(float), u["benefit_pct"].to_numpy(float)
    n = u["comparisons"].to_numpy(float)
    fig, ax = start(3.9, head)
    inside = (y >= lo) & (y <= hi)
    size = 8 + 4 * n
    ax.scatter(xs[inside], y[inside], s=size[inside], color=GREEN, alpha=0.45, linewidths=0, zorder=3)
    ax.scatter(
        xs[~inside],
        np.clip(y[~inside], lo, hi),
        s=size[~inside],
        facecolors="none",
        edgecolors=GREEN,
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
                    fontsize=8.5,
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
    ax.set_ylabel("Mean yield benefit (% of non-treated)")
    note = "Dots: one per non-treated check, its mean over the treatments compared with it (larger: more of them)."
    if cuts:
        note += " Dark steps: the median check in each class."
    if (~inside).any():
        note += f" {int((~inside).sum())} beyond the axis at its edge."
    return save(fig, path, note)


LOSS = "#9c4239"  # --color-loss: below zero in the program × year grid


def site_map(sites: pd.DataFrame, shapes: list[dict], path: Path, *, states: set[str], head: Head) -> Fig:
    """Trial sites on an Albers map (`geo.albers`): one dot per site, its area growing with the trials there,
    the states and provinces with trials shaded. `sites`: lat, lon, trials."""
    from pipeline.summaries.geo import albers

    x, y = albers(sites["lon"].to_numpy(float), sites["lat"].to_numpy(float))
    pad = 0.035
    x0, x1, y0, y1 = x.min() - pad, x.max() + pad, y.min() - pad, y.max() + pad
    span = max(x1 - x0, (y1 - y0) * 1.6)  # at least a few states wide, landscape
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    x0, x1, y0, y1 = cx - span / 2, cx + span / 2, cy - span / 3.2, cy + span / 3.2
    fig, ax = start(WIDTH / 1.6, head, layout=False)
    for s in shapes:
        face = withalpha(GREEN, 0.10) if s["code"] in states else "white"
        for ring in s["rings"]:
            a = np.asarray(ring)
            rx, ry = albers(a[:, 0], a[:, 1])
            if rx.max() < x0 or rx.min() > x1 or ry.max() < y0 or ry.min() > y1:
                continue
            ax.fill(rx, ry, facecolor=face, edgecolor=MUTED, linewidth=0.5, zorder=1)
    n = sites["trials"].to_numpy(float)
    ax.scatter(x, y, s=14 + 10 * n, color=GREEN, alpha=0.7, edgecolors="white", linewidths=0.6, zorder=3)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.axis("off")
    for k in sorted({1, int(np.median(n)), int(n.max())}):
        ax.scatter(
            [], [], s=14 + 10 * k, color=GREEN, alpha=0.7, edgecolors="white", label=plural(k, "trial")
        )
    ax.legend(
        loc="lower left",
        labelspacing=1.2,
        borderpad=0.8,
        frameon=True,
        facecolor="white",
        edgecolor=LINE,
    )
    return save(fig, path)


def program_year_grid(t: pd.DataFrame, path: Path, *, thin: int = 3, limit: float = 10.0, head: Head) -> Fig:
    """Programs × years: the median benefit (% of non-treated) in each cell, its trials beside it, the color
    green above zero and red below, saturating at ±`limit`. Cells under `thin` trials in gray text.
    `t`: group, year, median, trials, in the row order wanted."""
    groups = list(dict.fromkeys(t["group"]))
    years = sorted(t["year"].unique())
    labels = [wrap(g) for g in groups]
    fixed = 0.4  # the year labels and margins
    rw = rows(labels, MAX_HEIGHT - band_height(head) - fixed, single=0.27, extra=0.08, floor_pad=0.08)
    fig, ax = start(fixed + row_plot_height(rw, least=1), head)
    for _, r in t.iterrows():
        i, j = groups.index(r["group"]), years.index(r["year"])
        yc, h = rw.centers[i], rw.heights[i]
        v = float(r["median"])
        weak = r["trials"] < thin
        a = min(abs(v) / limit, 1.0) * (0.25 if weak else 0.75)  # pale under thin trials, so gray text reads
        ax.add_patch(
            plt.Rectangle(
                (j - 0.5, yc - h / 2),
                1,
                h,
                facecolor=withalpha(BRAND if v >= 0 else LOSS, a),
                edgecolor="white",
                linewidth=1.5,
            )
        )
        ink = MUTED if weak else ("white" if a > 0.65 else INK)  # whichever reads better on the cell
        ax.text(
            j,
            yc,
            f"{v:.1f}",
            ha="center",
            va="center",
            fontsize=8.5,
            color=ink,
            style="italic" if weak else "normal",
        )
        ax.text(
            j + 0.46, yc + h / 2 - 0.02, f"{int(r['trials'])}", ha="right", va="bottom", fontsize=7, color=ink
        )
    ax.set_xlim(-0.5, len(years) - 0.5)
    ax.set_xticks(range(len(years)), [str(y) for y in years])
    row_axis(ax, rw, labels, least=1)
    ax.xaxis.tick_top()
    ax.grid(False)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    note = (
        f"Each cell: the median yield benefit (% of non-treated); small number: trials. Gray italic: under {thin} "
        f"trials. Color saturates at ±{limit:g}%."
    )
    return save(fig, path, note)


def _signed_sqrt_axis(ax: plt.Axes, lo: float, hi: float) -> None:
    f = lambda v: np.sign(v) * np.sqrt(np.abs(v))  # noqa: E731
    g = lambda v: np.sign(v) * np.square(v)  # noqa: E731
    ax.set_xscale("function", functions=(f, g))
    ticks = [t for t in (-50, -20, -10, -5, -1, 0, 1, 5, 10, 20, 30, 50, 75) if lo <= t <= hi]
    ax.set_xticks(ticks, [f"{t:g}" for t in ticks])
    ax.set_xlim(lo, hi)


def benefit_vs_prevented(
    d: pd.DataFrame,
    path: Path,
    *,
    xlabel: str,
    clip: tuple[float, float],
    edges: tuple[float, ...],
    head: Head,
) -> Fig:
    """Every rated comparison's benefit (% of non-treated) against the disease it prevented (non-treated −
    treated severity, points; negative: more disease on the treated plots), x on a signed square-root scale.
    Dark steps: the median comparison between successive `edges`."""
    d = d.dropna(subset=["benefit_pct", "prevented"])
    lo, hi = clip
    x, y = d["prevented"].to_numpy(float), d["benefit_pct"].to_numpy(float)
    fig, ax = start(3.9, head)
    inside = (y >= lo) & (y <= hi)
    ax.scatter(x[inside], y[inside], s=10, color=GREEN, alpha=0.4, linewidths=0, zorder=3)
    ax.scatter(
        x[~inside],
        np.clip(y[~inside], lo, hi),
        s=14,
        facecolors="none",
        edgecolors=GREEN,
        linewidths=0.8,
        zorder=3,
    )
    ax.axhline(0, color=INK, linewidth=0.8)
    xlo = min(float(x.min()), -1.0) * 1.05
    xhi = float(x.max()) * 1.05
    bounds = [xlo, *edges, xhi]
    sq = lambda v: np.sign(v) * np.sqrt(np.abs(v))  # noqa: E731
    for a, b in pairwise(bounds):
        sel = (x >= a) & (x < b)
        if sel.sum() >= 5:
            m = float(np.median(y[sel]))
            ax.hlines(m, a, b, color=INK, linewidth=2.2, zorder=4)
            mid = (sq(a) + sq(b)) / 2
            ax.text(
                np.sign(mid) * mid**2,
                m,
                f"{m:.1f}\n({int(sel.sum())})",
                fontsize=8.5,
                linespacing=1.0,
                color=INK,
                va="bottom",
                ha="center",
                zorder=5,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1},
            )
    for e in edges:
        ax.axvline(e, color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)))
    _signed_sqrt_axis(ax, xlo, xhi)
    ax.set_ylim(lo - 0.03 * (hi - lo), hi + 0.03 * (hi - lo))
    ax.grid(axis="y", visible=True)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Yield benefit (% of non-treated)")
    note = (
        "Dots: one per comparison. Dark steps: the median comparison in each band (comparisons in brackets)."
    )
    if (~inside).any():
        note += f" {int((~inside).sum())} beyond the axis at its edge."
    return save(fig, path, note)


def effect_forest(
    t: pd.DataFrame,
    path: Path,
    *,
    xlabel: str,
    series: tuple[str, str] = ("all trials", "trials with disease"),
    head: Head,
) -> Fig:
    """Effects with 95% intervals, one row per `t['label']`, in `t`'s order: the first series (`estimate`,
    `lo`, `hi`) as a filled dot on a thick bar, the second (`estimate_2`, `lo_2`, `hi_2`; missing where it
    wasn't estimated) as a hollow dot on a thin line just below it. A line at 0."""
    labels = [wrap(str(x)) for x in t["label"]]
    fixed = 0.95  # the x axis and the key
    r = rows(labels, MAX_HEIGHT - band_height(head) - fixed, single=0.34)
    fig, ax = start(fixed + row_plot_height(r), head)
    y = r.centers
    off = 0.11 * r.unit / 0.25
    est, lo, hi = (t[c].to_numpy(float) for c in ("estimate", "lo", "hi"))
    ax.hlines(y - off / 2, lo, hi, color=withalpha(GREEN, 0.45), linewidth=5, zorder=3)
    ax.scatter(
        est, y - off / 2, s=30, color=GREEN, edgecolors="white", linewidths=0.6, zorder=4, label=series[0]
    )
    if "estimate_2" in t:
        e2, l2, h2 = (t[c].to_numpy(float) for c in ("estimate_2", "lo_2", "hi_2"))
        ok = np.isfinite(e2)
        ax.hlines(y[ok] + off / 2, l2[ok], h2[ok], color=MEANS, linewidth=1.2, zorder=3)
        ax.scatter(
            e2[ok],
            y[ok] + off / 2,
            s=30,
            facecolors="white",
            edgecolors=MEANS,
            linewidths=1.4,
            zorder=4,
            label=series[1],
        )
    ax.axvline(0, color=INK, linewidth=0.8, zorder=1)
    row_axis(ax, r, labels)
    ax.set_xlabel(xlabel)
    if "estimate_2" in t:
        fig.legend(loc="outside lower center", ncol=2, frameon=False)
    return save(fig, path, "Dot: estimate; bar or line: its 95% interval.")
