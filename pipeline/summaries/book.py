"""Write the trial summaries' chapters and render the Quarto book.

Static sources (the book's config, preface, styles) live in reports/trial-summaries/; they are copied to
pipeline/build/summaries/src/ with the generated chapters and figures, and rendered to
pipeline/build/summaries/book/ (open index.html).
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Iterable, Sequence
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit.corn import SOUTH
from pipeline.summaries import components as C
from pipeline.summaries import data as D
from pipeline.summaries import figures as F
from pipeline.summaries import geo, wording
from pipeline.summaries.text import left_out_note, listing

SOURCES = D.REPO / "reports" / "trial-summaries"
OUT = ingest.BUILD / "summaries"
CHAPTERS = {
    "corn": "corn-foliar",
    "soybean": "soybean-white-mold",
    "soybean-foliar": "soybean-foliar",
    "alfalfa": "alfalfa-foliar",
}
# The tabs over every page, in the order of _quarto.yml's chapters; crops named as on the calculator's tabs
TABS = {
    "index": "About",
    "corn-foliar": "Corn",
    "soybean-white-mold": "Soybean: white mold",
    "soybean-foliar": "Soybean: foliar diseases",
    "alfalfa-foliar": "Alfalfa",
}


# ── markdown helpers ──


def num(x: Any, digits: int = 1) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)) or x is pd.NA:
        return "–"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    return f"{float(x):,.{digits}f}"


def pct(x: Any) -> str:
    return "–" if pd.isna(x) else f"{100 * float(x):.0f}%"


SCREENED = "‡"  # marks a trial left out of the averages (`data.screened_trials`) wherever trials are listed
INOCULATED_MIN = 3  # inoculated trials needed to show them apart (`Chapter.by_inoculation`)


def table(header: Sequence[str], rows: Iterable[Sequence[Any]], align: str = "") -> str:
    """A pipe table; `align` one character per column (l, r), default left for the first, right after."""
    header = list(header)
    align = align or "l" + "r" * (len(header) - 1)
    rule = ["---:" if a == "r" else ":---" for a in align]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(rule) + " |"]
    for r in rows:
        cells = [str(c).replace("|", "\\|").replace("\n", " ") for c in r]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def figure(fig: F.Fig, caption: str, alt: str) -> str:
    """A numbered figure (cross-ref label `fig-<file stem>`, unique across the book) with its caption, the
    figure's note on its marks after it."""
    text = f"{caption} {fig.note}" if fig.note else caption
    return f'![{text}](figures/{fig.name}){{#fig-{Path(fig.name).stem} fig-alt="{alt}"}}\n'


def clip_range(values: pd.Series, step: float = 10) -> tuple[float, float]:
    """An axis range holding 98% of the values, in whole steps: the rest are drawn at its edge."""
    v = values.dropna()
    lo = math.floor(min(v.quantile(0.01), 0) / step) * step
    hi = math.ceil(max(v.quantile(0.99), 0) / step) * step
    return lo, hi


# ── one chapter ──


# Per crop, where the components section's generic wording doesn't fit (docs/plans/4-program-components.md).
COMPONENT_TEXT: dict[str, dict[str, str]] = {
    "corn": {
        "parts": "the growth stage of each spray and, at planting, the placement (in-furrow or beside the row)",
        "program": "its products, whatever the timing: what its parts don't explain, such as rate and "
        "formulation",
        "timing_note": "VT, VT/R1 and R1 count as one timing: the trials' protocols wrote the tasseling–silking "
        "window three ways. V5–V8 and V9–V15 are kept apart (a spray with the herbicide pass, a pre-tassel "
        "spray).",
        "after_parts": "Every trial tested a DMI: its effect is that of adding one to a QoI (and the QoI's that "
        "of adding one to a DMI), a second mode of action rather than a triazole on its own.",
    },
    "soybean-foliar": {
        "after_parts": "Almost every program here is one spray at R3, most of them premixes of the same groups "
        "(a DMI, a QoI and often an SDHI), so this is mostly a comparison of chemistry. Chlorothalonil came "
        "almost only in the mix with tebuconazole and thiophanate-methyl: its effect is that mix against "
        "thiophanate-methyl alone. The trials with disease are those whose main disease reached 5 on the "
        "non-treated plots as recorded, across different diseases and, in some trials, rating scales: a rough "
        "cut. Percentages of the non-treated yield magnify trials with low non-treated yields.",
    },
    "alfalfa": {
        "intro": "Alfalfa's programs are a few fungicides sprayed before one or more cuts, and each comparison "
        "is one cut. A cut's yield is coded on the spray before that cut: its fungicides' FRAC groups (a "
        "QoI, an SDHI, or both) and the cut it was applied before. Earlier sprays are not counted: few "
        "comparisons separate them from the spray before the cut.",
        "confounding": "Priaxor pairs a QoI with an SDHI, the SDHIs came only from 2013, and the biologicals "
        "and experimental codes only in a few trials",
        "after_parts": "The SDHI's effect rests on one premix: against the same checks, Priaxor (a QoI with an SDHI) did "
        "better than Headline (the QoI alone), while Fontelis added little to Aproach.",
        "timing": "Cut: each comparison is one cut, so cuts are compared with the most common, {ref}. The cut "
        "belongs to the non-treated check, so this compares checks rather than programs within a check, and it "
        "carries everything else that differs between cuts: the season's diseases and the sprays before "
        "earlier cuts.",
    },
}


class Chapter:
    """One crop's chapter. `every` holds all its comparisons and `trials` all its trials: what was run (the
    coverage, the lists of single trials). `d` and `u` leave out the trials the negative-control screen flags
    (`screened`): everything averaged, counted by result or drawn is made from those."""

    def __init__(self, crop: str, src: Path):
        self.crop = crop
        self.sys = D.SYSTEMS[crop]
        self.c = ingest.CROPS[crop]
        self.slug = CHAPTERS[crop]
        self.figdir = src / "figures"
        self.tables = D.export_tables(crop)
        self.withheld = D.withheld_trials(crop)
        self.info = D.provenance(crop)
        self.every = D.rows(crop)
        self.screened = D.screened_trials(crop, self.tables)
        self.d = self.every[~self.every["trial_id"].isin(self.screened)]
        self.u = D.units(self.d)
        self.plots = D.plot_counts(self.every, self.tables)
        self.trials = self.every.groupby("trial_id").agg(
            year=("year", "first"),
            state=("state", "first"),
            trial_type=("trial_type", "first"),
            data_level=("data_level", "first"),
        )
        self.lines: list[str] = []
        self.unreviewed: list[
            str
        ] = []  # notes shown with a neutral default (`wording`), for the build to name
        self.figure_min_trials = (
            D.MIN_TRIALS
        )  # the program figures' cut (response(): raised where they'd be too tall)

    def fig(self, stem: str) -> Path:
        return self.figdir / f"{self.slug}-{stem}.png"

    def head(self, title: str, key: str = "", *, of: pd.DataFrame | None) -> F.Head:
        """A figure's title, and its subtitle: the crop system, the trials and years of `of` (the rows drawn),
        then `key` (what a mark is). `of` None: `key` says what the figure rests on."""
        parts = [self.sys.title]
        if of is not None:
            n, years = of["trial_id"].nunique(), of["year"]
            span = f"{years.min()}–{years.max()}" if years.min() < years.max() else f"{years.min()}"
            parts.append(f"{F.plural(n, 'trial')}, {span}")
        if key:
            parts.append(key)
        return F.Head(title, " · ".join(parts))

    def add(self, *text: str) -> None:
        self.lines.extend(text)

    def mark(self, trial: str) -> str:
        """A trial's ID as the lists of single trials show it: marked when it is left out of the averages."""
        return f"{trial} {SCREENED}" if trial in self.screened else trial

    def mark_note(self, listed: Iterable[str]) -> None:
        """What the mark means, after a list that has it."""
        found = [t for t in self.screened if t in set(listed)]
        if found:
            self.add(
                f"{SCREENED} Left out of every average and chart of results in this chapter: "
                + "; ".join(f"{t} ({self.screened[t]})" for t in found)
                + ".\n"
            )

    def warn_screened(self, where: str) -> None:
        """Name the screened trials at the head of a section that leaves them out, with why."""
        if self.screened:
            self.add(left_out_note(where, sorted(self.screened), len(self.trials), self.screened))

    def warn_left_out(
        self, where: str, used: Iterable[str], why: str | dict[str, str], among: Iterable[str] | None = None
    ) -> None:
        """Warn, by name, of the trials (of `among`, default every trial averaged) that have nothing in `used`,
        the trial ids behind a figure or table."""
        universe = list(self.d["trial_id"] if among is None else among)
        note = left_out_note(where, D.left_out(universe, used), len(set(universe)), why)
        if note:
            self.add(note)

    def within_reasons(self) -> dict[str, str]:
        """Why a trial has no point in the within-trials figure."""
        d = self.d.dropna(subset=["benefit_pct"])
        most = d.groupby("unit").size().groupby(d.groupby("unit")["trial_id"].first()).max()
        return {
            t: "fewer than 3 treatments against any of its checks"
            if n < 3
            else f"only programs tested in fewer than {self.figure_min_trials} trials"
            for t, n in most.items()
        }

    def severity_reasons(self) -> dict[str, str]:
        no = self.every.loc[self.every["severity_check"].isna(), "trial_id"].unique()
        return D.severity_gaps(self.crop, sorted(no), self.tables)

    def write(self) -> str:
        self.intro()
        self.coverage()
        self.pressure()
        self.response()
        if self.crop == "corn":
            self.efficacy()
        self.quality()
        self.trial_list()
        return "\n".join(self.lines)

    # ── sections ──

    def intro(self) -> None:
        exp = self.info["export"]
        self.add(
            f"# {self.sys.title} {{#sec-{self.crop}}}\n",
            f"From the `{exp['system']}` trial-data export of {exp['exported']}. Yield is "
            f"{self.yield_words()}; disease pressure is {self.sys.severity}.\n",
        )
        self.add(*self.notes("intro"))

    def coverage(self) -> None:
        d, t = self.every, self.trials
        years = sorted(t["year"].unique())
        means = t[t["data_level"] == "means"]
        self.add(
            "## Coverage\n",
            listing(
                [
                    f"**{len(t)} trials** in {len(years)} years ({years[0]}–{years[-1]}) and "
                    + (
                        f"{t['state'].nunique()} states or provinces"
                        if t["state"].nunique() > 1
                        else f"one state ({t['state'].iloc[0]})"
                    )
                    + (f"; {len(means)} of them known only from their treatment means" if len(means) else ""),
                    f"**{len(D.units(d))} non-treated checks** (a trial has one per hybrid or variety, side-by-side "
                    "experiment" + (", cutting interval and cut" if self.crop == "alfalfa" else "") + ")",
                    f"**{len(d)} comparisons** of a treatment with its non-treated check",
                    f"**{d['program'].nunique()} distinct programs** (products, rates, growth stages and "
                    f"placement), {d['group'].nunique()} when grouped as in this report "
                    f"({self.group_words()})",
                    f"**{num(int(self.plots.reindex(t.index).sum()))} plots** with a yield",
                ]
            ),
        )
        if self.screened:
            n = len(self.screened)
            self.add(
                f"This section counts every trial. {F.plural(n, 'trial')} ({', '.join(sorted(self.screened))}, "
                f"marked {SCREENED} where single trials are listed) {'is' if n == 1 else 'are'} left out of "
                "every average and chart from the next section on, which says why.\n"
            )
        self.add(
            figure(
                F.trials_by_year(
                    t.reset_index(),
                    self.fig("trials-by-year"),
                    head=self.head("Trials per year", of=t.reset_index()),
                ),
                "Trials per year.",
                f"Bar chart of {self.crop} trials per year",
            )
        )
        by = t.groupby(["state", "year"]).size().unstack(fill_value=0).reindex(columns=years, fill_value=0)
        by = by.loc[by.sum(axis=1).sort_values(ascending=False).index]
        rows = [
            [s, *(n or "" for n in r), int(sum(r))]
            for s, r in zip(by.index, by.to_numpy().tolist(), strict=True)
        ]
        rows.append(["**All**", *(f"**{n}**" for n in by.sum().tolist()), f"**{len(t)}**"])
        absent = D.left_out(self.tables["trials"]["trial_id"], t.index)
        if absent:
            self.add(
                left_out_note(
                    "the whole chapter",
                    absent,
                    self.tables["trials"]["trial_id"].nunique(),
                    D.absent_reasons(absent, self.tables, self.c.yield_column),
                )
            )
        self.site_map()
        self.add("Trials by state and year:\n", table(["State", *map(str, years), "All"], rows))
        types = t["trial_type"].fillna("not recorded").value_counts()
        if len(types) > 1:
            self.add(
                "Trial type, as recorded: " + ", ".join(f"{k} {v}" for k, v in types.items()) + " trials.\n"
            )

    def site_map(self) -> None:
        exp = self.tables["trials"]
        exp = exp[exp["trial_id"].isin(self.trials.index)]
        loc = geo.locate(exp)
        found = loc.dropna(subset=["lat"])
        if found.empty:
            return
        sites = found.groupby(["lat", "lon"]).size().rename("trials").reset_index()
        missing = sorted(loc.loc[loc["lat"].isna(), "trial_id"])
        loose = (found["how"] != "place").sum()
        self.add(
            figure(
                F.site_map(
                    sites,
                    geo.outlines(),
                    self.fig("map"),
                    head=self.head(
                        "Where the trials were",
                        "one dot per town or county; states and provinces with trials shaded",
                        of=self.trials.loc[found["trial_id"]].reset_index(),
                    ),
                    states=set(self.trials["state"]),
                ),
                "Where the trials were. States and provinces with trials shaded.",
                f"Map of {len(sites)} {self.crop} trial sites",
            ),
            "The exports carry no coordinates, so each trial is placed at its town, or where the data name only "
            f"a county, the county's centre (Census gazetteers; {loose} of {len(found)} trials by county).\n",
        )
        self.add(
            left_out_note("the map", missing, len(loc), "neither town nor county found in the gazetteers")
        )

    def pressure(self) -> None:
        u, s = self.u, self.sys
        rated = u.dropna(subset=["severity_check"])
        self.add(
            "## Disease pressure\n",
            f"Disease pressure is {s.severity}. Each dot below is one non-treated check: its mean over the "
            f"check plots. {len(rated)} of the {len(u)} checks have a rating.\n",
        )
        self.warn_screened("every disease pressure figure and table")
        self.warn_left_out(
            "the disease pressure figures and tables (no non-treated severity)",
            rated["trial_id"],
            self.severity_reasons(),
        )
        q = rated["severity_check"].quantile([0.25, 0.5, 0.75])
        self.add(
            f"Over these {rated['trial_id'].nunique()} trials, half the checks had under {num(q[0.5])} and a quarter over {num(q[0.75])}; "
            + (f"a quarter under {num(q[0.25])}.\n" if q[0.25] >= 0.05 else "a quarter had next to none.\n")
        )
        cls = rated.groupby("pressure", observed=False).agg(
            checks=("unit", "size"), trials=("trial_id", "nunique")
        )
        self.add(
            f"Checks by pressure class ({s.unit}). {s.class_note} These classes are only "
            "for describing the data: the calculator's own classes are cut at other severities.\n",
            table(
                ["Class", "Checks", "Trials", "Share of checks"],
                [[k, r.checks, r.trials, pct(r.checks / len(rated))] for k, r in cls.iterrows()],
            ),
        )
        kw = {"xlabel": s.severity_short, "cuts": s.cuts, "dot": "non-treated check", "sqrt": True}
        years = sorted(rated["year"].unique())
        rated = rated.assign(year_label=rated["year"].astype(str))
        self.add(
            figure(
                F.strip(
                    rated,
                    "year_label",
                    "severity_check",
                    self.fig("pressure-by-year"),
                    head=self.head(
                        "Non-treated disease pressure by year",
                        "one dot per non-treated check; dashed lines: pressure classes",
                        of=rated,
                    ),
                    order=[str(y) for y in years],
                    **kw,
                ),
                "Non-treated disease pressure by year. Dashed lines: the pressure classes.",
                f"Strip chart of non-treated severity per check, by year, {self.crop}",
            )
        )
        if rated["state"].nunique() > 1:
            order = list(rated.groupby("state")["trial_id"].nunique().sort_values(ascending=False).index)
            self.add(
                figure(
                    F.strip(
                        rated,
                        "state",
                        "severity_check",
                        self.fig("pressure-by-state"),
                        head=self.head(
                            "Non-treated disease pressure by state",
                            "one dot per non-treated check; most trials first",
                            of=rated,
                        ),
                        order=order,
                        **kw,
                    ),
                    "Non-treated disease pressure by state, most trials first.",
                    f"Strip chart of non-treated severity per check, by state, {self.crop}",
                )
            )
        else:
            self.add(f"All trials are in {rated['state'].iloc[0]}.\n")
        self.disease_figure(rated, kw)

    def main_disease(self, df: pd.DataFrame) -> pd.Series:
        """Each row's main disease (its trial's, or for alfalfa its trial and cut's), aligned to `df`;
        'not rated by disease' where there is none. Soybean (white mold) has none."""
        none = "not rated by disease"
        if self.crop == "soybean":
            return pd.Series(none, index=df.index)
        if self.crop == "soybean-foliar":
            src = self.d.groupby("trial_id")["severity_source"].first()
            return df["trial_id"].map(src).fillna(none)
        dom = D.dominant_disease(self.crop, self.tables)
        key = df["trial_id"] if self.crop == "corn" else df["trial_id"] + "|" + df["harvest"].astype(str)
        out = key.map(dom).fillna(none)
        if self.crop == "corn" and "data_level" in df:
            out[df["data_level"] == "means"] = none
        return out

    def disease_figure(self, rated: pd.DataFrame, kw: dict[str, Any]) -> None:
        if self.crop == "soybean":
            return
        if self.crop == "soybean-foliar":
            r = rated.assign(disease=self.main_disease(rated))
            order = list(r.groupby("disease")["trial_id"].nunique().sort_values(ascending=False).index)
            self.add(
                "Each trial's main disease is the rated foliar disease with the highest mean on its non-treated "
                "plots; sudden death syndrome, a root disease, is set aside. The diseases are rated on different "
                "parts of the canopy at times the data don't record, so one axis across them mixes scales.\n",
                figure(
                    F.strip(
                        r,
                        "disease",
                        "severity_check",
                        self.fig("pressure-by-disease"),
                        head=self.head(
                            "Non-treated disease pressure by main disease",
                            "one dot per non-treated check",
                            of=r,
                        ),
                        order=order,
                        **kw,
                    ),
                    "Non-treated disease pressure by main disease.",
                    "Strip chart of non-treated severity per check, by main disease, soybean foliar",
                ),
            )
            return
        if self.crop == "corn":
            what = (
                "Each trial's main disease is the one most severe on its non-treated plots at the last rating "
                "(total foliar ratings set aside). The trials known only from their means have no rating by "
                "disease."
            )
        else:
            what = (
                "Each cut's main disease is the one with the highest severity on its non-treated plots "
                "(diseases were rated by name at only some cuts; defoliation at most)."
            )
        r = rated.assign(disease=self.main_disease(rated))
        if self.crop == "corn":
            src = self.d.groupby("trial_id")["severity_source"].first()
            tf = int((src == "total foliar").sum())
            what += (
                f" {tf} trials rated total foliar severity, which is the pressure used here; the others "
                "rated diseases one by one, and their pressure is the main disease's severity."
            )
        order = list(r.groupby("disease")["trial_id"].nunique().sort_values(ascending=False).index)
        order = [o for o in order if o != "not rated by disease"] + ["not rated by disease"]
        self.add(
            what + "\n",
            figure(
                F.strip(
                    r,
                    "disease",
                    "severity_check",
                    self.fig("pressure-by-disease"),
                    head=self.head(
                        "Non-treated disease pressure by main disease", "one dot per non-treated check", of=r
                    ),
                    order=order,
                    **kw,
                ),
                "Non-treated disease pressure by main disease.",
                f"Strip chart of non-treated severity per check, by main disease, {self.crop}",
            ),
        )
        if self.crop == "alfalfa":
            r["cut"] = "cut " + r["harvest"].astype(str)
            self.add(
                figure(
                    F.strip(
                        r,
                        "cut",
                        "severity_check",
                        self.fig("pressure-by-cut"),
                        head=self.head(
                            "Non-treated defoliation by cut", "one dot per non-treated check", of=r
                        ),
                        order=sorted(r["cut"].unique()),
                        **kw,
                    ),
                    "Non-treated defoliation by cut.",
                    "Strip chart of non-treated defoliation per check, by cut",
                )
            )

    def response(self) -> None:
        d, s = self.d, self.sys
        unit = self.c.yield_unit
        self.add(
            "## Yield response\n",
            "The yield benefit of a treatment in a trial is its mean yield minus the non-treated check's, here "
            "as a percentage of the check's yield so trials with different yield levels compare. These are "
            "the raw differences the trials observed, before any model; one trial's difference mixes the "
            "treatment's real effect with chance plot-to-plot variation. The *sampling interval* shows how "
            "large that chance part is: from the trial's own error (the spread of plots around their "
            "treatment means), it is the 95% range of differences the trial could have shown by chance "
            "around the same true effect. A typical comparison's interval is "
            f"±{num(d['half_width_pct'].median())} percentage points (the median over "
            f"{d.dropna(subset=['half_width_pct'])['trial_id'].nunique()} trials); differences between trials "
            "smaller than that can be noise.\n",
        )
        self.warn_screened("every yield response figure and table")
        self.add(*self.notes("response"))
        self.warn_left_out(
            "every yield response figure (no yield benefit: yields missing on the treated or non-treated plots)",
            d.dropna(subset=["benefit_pct"])["trial_id"],
            "no comparison with a yield",
        )
        g = D.by_group(d, "group")
        big = g[g["trials"] >= D.MIN_TRIALS].sort_values("median")
        clip = clip_range(d["benefit_pct"])
        shown = d[d["group"].isin(big["group"])]
        # The figure takes as many programs as fit its height: where more have MIN_TRIALS trials, the cut rises
        # for the figure (the table below still lists them all).
        k = D.MIN_TRIALS
        while True:
            plotted = big[big["trials"] >= k]
            drawn = d[d["group"].isin(plotted["group"])].dropna(subset=["benefit_pct"])
            try:
                fig = F.strip(
                    drawn,
                    "group",
                    "benefit_pct",
                    self.fig("benefit-by-program"),
                    head=self.head(
                        "Yield benefit by program",
                        f"one dot per comparison; programs with {k}+ trials, lowest median first",
                        of=drawn,
                    ),
                    order=list(plotted["group"]),
                    xlabel="Yield benefit (% of non-treated)",
                    clip=clip,
                    zero=True,
                )
                break
            except F.FigureTooTall:
                k += 1
        self.figure_min_trials = k
        more = (
            f" The figure shows the {len(plotted)} with at least {k} trials, as many as it has room for; the "
            f"table lists all {len(big)}."
            if k > D.MIN_TRIALS
            else ""
        )
        self.add(
            "### By program\n",
            f"Programs grouped {self.group_words()}, with at least {D.MIN_TRIALS} trials.{more} "
            "Each dot is one comparison (a trial can have several: hybrids, rates, timings"
            + (", cuts" if self.crop == "alfalfa" else "")
            + ").\n",
            figure(
                fig,
                "Observed yield benefit by program, lowest median first.",
                f"Strip chart of yield benefit per comparison, by program, {self.crop}",
            ),
        )
        self.warn_left_out(
            "the by-program figure and table and the program charts below"
            if k == D.MIN_TRIALS
            else "the by-program table",
            shown.dropna(subset=["benefit_pct"])["trial_id"],
            f"only programs tested in fewer than {D.MIN_TRIALS} trials",
            d.dropna(subset=["benefit_pct"])["trial_id"],
        )
        if k > D.MIN_TRIALS:
            self.warn_left_out(
                "the by-program figure and the program charts below",
                drawn["trial_id"],
                f"only programs tested in fewer than {k} trials",
                d.dropna(subset=["benefit_pct"])["trial_id"],
            )
        rows = [
            [
                r.group,
                r.trials,
                r.comparisons,
                num(r.median),
                num(r.mean),
                pct(r.positive),
                f"±{num(r.half_width)}",
                num(r.mean_abs, 2 if self.crop == "alfalfa" else 1),
            ]
            for r in big.sort_values("trials", ascending=False).itertuples()
        ]
        self.add(
            table(
                [
                    "Program",
                    "Trials",
                    "Comparisons",
                    "Median (%)",
                    "Mean (%)",
                    "Above 0",
                    "Typical sampling interval (% points)",
                    f"Mean ({unit})",
                ],
                rows,
            )
        )
        small = g[g["trials"] < D.MIN_TRIALS]
        if len(small):
            self.add(self.thin_programs(small))
        if self.crop in C.CODINGS:
            self.components_section()
        self.within_trials(plotted)
        self.program_years(plotted)
        self.by_year(clip)
        self.by_conditions(clip)
        self.by_inoculation(clip)
        self.by_disease(clip)

        self.add(
            "### By disease pressure\n",
            f"All programs together, by the pressure class of the non-treated check ({s.unit}). "
            "The classes are descriptive, chosen for this report (see Disease pressure above).\n",
        )
        rated = d.dropna(subset=["pressure"])
        self.warn_left_out(
            "the yield response by disease pressure (this subsection: no non-treated severity)",
            rated.dropna(subset=["benefit_pct"])["trial_id"],
            self.severity_reasons(),
            d.dropna(subset=["benefit_pct"])["trial_id"],
        )
        order = D.class_labels(s.cuts)
        seen = rated.dropna(subset=["benefit_pct"])
        self.add(
            figure(
                F.strip(
                    rated,
                    "pressure",
                    "benefit_pct",
                    self.fig("benefit-by-pressure"),
                    head=self.head(
                        "Yield benefit by non-treated disease pressure",
                        "one dot per comparison, all programs",
                        of=seen,
                    ),
                    order=order,
                    xlabel="Yield benefit (% of non-treated)",
                    clip=clip,
                    zero=True,
                ),
                "Observed yield benefit by non-treated disease pressure, all programs.",
                f"Strip chart of yield benefit per comparison, by pressure class, {self.crop}",
            )
        )
        c = D.by_group(rated, "pressure")
        self.add(
            table(
                [
                    "Pressure class",
                    "Trials",
                    "Comparisons",
                    "Median (%)",
                    "Mean (%)",
                    "Above 0",
                    "Typical sampling interval (% points)",
                ],
                [
                    [
                        r.pressure,
                        r.trials,
                        r.comparisons,
                        num(r.median),
                        num(r.mean),
                        pct(r.positive),
                        f"±{num(r.half_width)}",
                    ]
                    for r in c.itertuples()
                ],
            ),
            "The same comparisons against the non-treated pressure itself, each with its sampling interval. "
            "The pressure axis is on a square-root scale, here and in the pressure charts above, so the many "
            "low-pressure checks spread out.\n",
            figure(
                F.benefit_vs_severity(
                    rated,
                    self.fig("benefit-vs-pressure"),
                    head=self.head(
                        "Yield benefit against non-treated disease pressure",
                        "one dot per comparison, with its 95% sampling interval",
                        of=seen,
                    ),
                    xlabel=s.severity_short,
                    cuts=s.cuts,
                    clip=clip,
                ),
                "Observed yield benefit against non-treated disease pressure, with each comparison's 95% "
                "sampling interval.",
                f"Scatter of yield benefit against non-treated severity, {self.crop}",
            ),
        )
        u = D.unit_benefit(rated)
        self.add(
            "The same, one dot per non-treated check: the mean of the treatments compared with it, so a trial "
            "with many programs counts once per check rather than once per program, and the trial-to-trial "
            "spread shows apart from the spread between programs.\n",
            figure(
                F.check_scatter(
                    u,
                    "severity_check",
                    self.fig("check-benefit-vs-pressure"),
                    head=self.head(
                        "Mean yield benefit per non-treated check against disease pressure",
                        "dark steps: the median check in each pressure class",
                        of=u,
                    ),
                    xlabel=s.severity_short,
                    clip=clip_range(u["benefit_pct"]),
                    cuts=s.cuts,
                    sqrt=True,
                ),
                "Mean yield benefit per non-treated check against its disease pressure, with the median check in "
                "each pressure class.",
                f"Scatter of mean yield benefit per non-treated check against non-treated severity, {self.crop}",
            ),
        )
        self.prevented(clip)
        self.by_yield()

    def program_years(self, big: pd.DataFrame) -> None:
        d = self.d
        if d["year"].nunique() < 2:
            return
        order = list(big.sort_values("trials", ascending=False)["group"])
        t = D.program_year(d, order)
        self.add(
            "### Programs by year\n",
            "Each program's median benefit in each year it was tested: whether a program's showing rests on "
            "one good season, and where a protocol change ended or started a program's run.\n",
            figure(
                F.program_year_grid(
                    t,
                    self.fig("program-by-year"),
                    head=self.head(
                        "Median yield benefit by program and year",
                        "% of non-treated; small number: trials; most-tested programs first",
                        of=d[d["group"].isin(order)].dropna(subset=["benefit_pct"]),
                    ),
                ),
                "Median yield benefit by program and year, most-tested programs first.",
                f"Grid of median yield benefit by program and year, {self.crop}",
            ),
        )

    def by_conditions(self, clip: tuple[float, float]) -> None:
        d = self.d.dropna(subset=["benefit_pct"])
        c = D.conditions(d, self.tables["trials"], SOUTH)
        if c.nunique() < 2:
            return
        d = d.assign(condition=c)
        g = D.by_group(d, "condition")
        order = list(g["condition"])
        two = " ".join(order).count("South") > 0
        self.add(
            "### By region and irrigation\n" if two else "### By irrigation\n",
            (
                f"All programs together, by region (South: {', '.join(sorted(SOUTH & set(d['state'])))}, the "
                "corn fit's split; the rest North) and whether the trial was irrigated. "
                if two
                else "All programs together, by whether the trial was irrigated. "
            )
            + "Region and irrigation travel with other differences (diseases, hybrids or varieties, yield "
            "level), so these are descriptions, not effects.\n",
            figure(
                F.strip(
                    d,
                    "condition",
                    "benefit_pct",
                    self.fig("benefit-by-conditions"),
                    head=self.head(
                        "Yield benefit by region and irrigation" if two else "Yield benefit by irrigation",
                        "one dot per comparison, all programs",
                        of=d,
                    ),
                    order=order,
                    xlabel="Yield benefit (% of non-treated)",
                    clip=clip,
                    zero=True,
                ),
                "Observed yield benefit by region and irrigation, all programs."
                if two
                else "Observed yield benefit by irrigation, all programs.",
                f"Strip chart of yield benefit per comparison, by region and irrigation, {self.crop}",
            ),
            table(
                [
                    "Region and irrigation" if two else "Irrigation",
                    "Trials",
                    "Comparisons",
                    "Median (%)",
                    "Mean (%)",
                    "Above 0",
                ],
                [
                    [r.condition, r.trials, r.comparisons, num(r.median), num(r.mean), pct(r.positive)]
                    for r in g.itertuples()
                ],
            ),
        )

    def by_inoculation(self, clip: tuple[float, float]) -> None:
        """Inoculated against naturally infected trials, within each pressure class (shown where at least
        `INOCULATED_MIN` trials were inoculated)."""
        d = self.d.dropna(subset=["benefit_pct", "severity_check"])
        d = d.assign(inoc=D.inoculation(d, self.tables["trials"])).dropna(subset=["inoc"])
        if d.loc[d["inoc"] == "inoculated", "trial_id"].nunique() < INOCULATED_MIN:
            return
        s = self.sys
        d = d.assign(pclass=D.pressure_class(d["severity_check"], s.cuts).astype(str))
        classes = D.class_labels(s.cuts)
        d["row"] = d["pclass"] + " · " + d["inoc"]
        order = [f"{c} · {i}" for c in classes for i in ("natural infection", "inoculated")]
        t = D.inoculation_by_class(d)
        n_inoc = d.loc[d["inoc"] == "inoculated", "trial_id"].nunique()
        n_all = d["trial_id"].nunique()
        model = D.inoculation_note(self.crop) if self.crop == "corn" else ""
        self.add(
            "### Inoculated and naturally infected trials\n",
            f"{n_inoc} of {n_all} trials were inoculated: the trial team put the pathogen on the plants rather "
            "than wait for natural infection. Each pressure class is split in two, so inoculated trials are "
            f"compared with naturally infected ones at about the same non-treated severity ({s.unit}). "
            "Inoculated trials differ in other ways too (where, which disease, which hybrids), so this is a "
            "description, not an effect." + model + "\n",
            figure(
                F.strip(
                    d,
                    "row",
                    "benefit_pct",
                    self.fig("benefit-by-inoculation"),
                    head=self.head(
                        "Yield benefit, inoculated and naturally infected trials",
                        f"by pressure class ({s.unit}); one dot per comparison, all programs",
                        of=d,
                    ),
                    order=order,
                    xlabel="Yield benefit (% of non-treated)",
                    clip=clip,
                    zero=True,
                    accent={o for o in order if o.endswith("inoculated")},
                    accent_label="inoculated trials",
                ),
                "Observed yield benefit in inoculated and naturally infected trials, by pressure class, all "
                "programs.",
                f"Strip chart of yield benefit per comparison, inoculated against naturally infected trials by "
                f"pressure class, {self.crop}",
            ),
            table(
                [
                    "Pressure class",
                    "Infection",
                    "Trials",
                    "Comparisons",
                    "Median (%)",
                    "Mean (%)",
                    "Above 0",
                    "Inoculated − natural, medians (points)",
                ],
                [
                    [
                        r.pclass,
                        r.inoc,
                        r.trials,
                        r.comparisons,
                        num(r.median),
                        num(r.mean),
                        pct(r.positive),
                        num(r.difference) if r.inoc == "inoculated" and "difference" in t else "",
                    ]
                    for r in t.assign(_o=t["pclass"].map({c: i for i, c in enumerate(classes)}))
                    .sort_values(["_o", "inoc"], ascending=[True, False])
                    .itertuples()
                ],
            ),
        )

    def prevented(self, clip: tuple[float, float]) -> None:
        d = self.d.dropna(subset=["benefit_pct", "prevented"])
        if len(d) < 20:
            return
        why = self.severity_reasons()
        why |= {
            t: "no severity on the treated plots"
            for t in self.d.loc[self.d["severity_treated"].isna(), "trial_id"]
            if t not in why
        }
        s = self.sys
        edges = (0.0, *s.cuts)
        self.add(
            "### Against the disease prevented\n",
            "Each comparison's benefit against how much less disease its treated plots had than the non-treated "
            f"check ({s.unit}: non-treated minus treated, in points; below 0, the treated plots had more). "
            "The calculator's models don't use this observed difference: they use the disease each program is "
            "expected to prevent, from its control over all its trials. Bands at "
            f"{', '.join(f'{c:g}' for c in edges)} points; the axis is on a square-root scale either side "
            "of zero.\n",
            figure(
                F.benefit_vs_prevented(
                    d,
                    self.fig("benefit-vs-prevented"),
                    head=self.head(
                        "Yield benefit against the disease prevented",
                        "one dot per comparison; dark steps: the median in each band",
                        of=d,
                    ),
                    xlabel=f"Disease prevented: non-treated − treated ({s.unit}, points)",
                    clip=clip,
                    edges=edges,
                ),
                "Observed yield benefit against the disease the treatment prevented, with the median in each "
                "band.",
                f"Scatter of yield benefit against disease prevented, {self.crop}",
            ),
        )
        self.warn_left_out(
            "the disease-prevented figure",
            d["trial_id"],
            why,
            self.d.dropna(subset=["benefit_pct"])["trial_id"],
        )

    def thin_programs(self, small: pd.DataFrame) -> str:
        """The programs with fewer than MIN_TRIALS trials, as a table in a collapsed panel: their FRAC groups
        first (the same chemistry at other rates or timings together), then trials."""
        types, groups = C.product_parts(self.tables)
        first = self.d.drop_duplicates("group").set_index("group")
        small = small.assign(chemistry=[C.chemistry(first.loc[gr], types, groups) for gr in small["group"]])
        small = small.assign(_k=small["chemistry"].map(C.chemistry_key)).sort_values(
            ["_k", "trials", "group"], ascending=[True, False, True]
        )
        rows = [
            [r.chemistry or "–", r.group, r.trials, r.comparisons, num(r.median)] for r in small.itertuples()
        ]
        body = (
            f"{len(small)} programs ({int(small['comparisons'].sum())} comparisons) have fewer than "
            f"{D.MIN_TRIALS} trials: too few to plot one by one. Sorted by their fungicides' FRAC groups "
            "(1 MBC, 3 DMI, 7 SDHI, 11 QoI, 29 fluazinam, M01 copper, M05 chlorothalonil; 'other': a product "
            "without a FRAC group), so the same chemistry at another rate or timing sits together."
            + (
                " The section below looks at them by their ingredients and timings."
                if self.crop in C.CODINGS
                else ""
            )
            + "\n\n"
            + table(["FRAC groups", "Program", "Trials", "Comparisons", "Median (%)"], rows, "llrrr")
        )
        return (
            f'::: {{.callout-note collapse="true"}}\n## {len(small)} more programs with fewer than '
            f"{D.MIN_TRIALS} trials\n\n{body}\n:::\n"
        )

    def components_section(self) -> None:
        """The program components' model (`components.fit`) on all trials and on trials with disease."""
        d = self.d
        cut = self.sys.cuts[1]
        sick = d[d["severity_check"] >= cut]
        a = C.fit(d, self.crop, self.tables)
        b = C.fit(sick, self.crop, self.tables)
        text = COMPONENT_TEXT.get(self.crop, {})
        explained = (
            max(0.0, 1 - (a.program_sd / a.program_sd_null) ** 2) if a.program_sd_null >= 0.1 else None
        )
        spread = (
            f"The parts account for {pct(explained)} of the variance between programs (their SD "
            f"{num(a.program_sd)} percentage points with the parts, {num(a.program_sd_null)} without).\n"
            if explained is not None
            else "The programs differ no more than the comparisons' own noise: even without the parts the "
            "model finds no variance between programs, so there is none for the parts to account for, and "
            "their effects are differences too small to show one program at a time.\n"
        )
        self.add(
            "### By ingredient and timing\n",
            text.get(
                "intro",
                "Most programs are tested in a handful of trials, but they are made of a few parts that recur: "
                "their fungicides' FRAC groups (the mode of action: a QoI, a DMI, an SDHI …), other products "
                f"sprayed with them, {text.get('parts', 'the growth stage of each spray and the nozzles')}.",
            )
            + " Fitting every comparison's benefit on those parts lets every program count, the thin ones "
            "included. The model: benefit (% of the non-treated yield) = a sum of the program's parts + a random "
            "effect for the non-treated check (so the parts are compared mostly within trials, where site and "
            "season are shared) + a random effect for the program "
            f"({text.get('program', "what its parts don't explain: rate, formulation")}), fitted by REML. Each "
            "part's effect is the added benefit of a program having it, the other parts held equal, with an "
            "approximate 95% interval (method: the project's `docs/plans/4-program-components.md`).\n",
            "These trials were not designed as factorial experiments: "
            + text.get(
                "confounding",
                "premixes pair a QoI with a DMI, and some products come only at some timings or in some years",
            )
            + ". Parts always found together can't be separated and are named below rather than estimated; "
            "each effect is an average over the trials the part was tested in, so the fit is repeated on the "
            f"trials with disease (non-treated {self.sys.unit.split(',')[0]} {num(cut, 0)} or more: {b.trials} "
            f"of {a.trials} trials). A negative effect means programs with the part gained less than otherwise "
            "similar programs without it, not that the part cut yield. " + spread,
        )
        rows = []
        for t in a.table.itertuples():
            m = b.table[b.table["component"] == t.component]
            rows.append(
                {
                    "label": t.component,
                    "estimate": t.estimate,
                    "lo": t.lo,
                    "hi": t.hi,
                    **(
                        {
                            "estimate_2": m["estimate"].iloc[0],
                            "lo_2": m["lo"].iloc[0],
                            "hi_2": m["hi"].iloc[0],
                        }
                        if len(m)
                        else {"estimate_2": np.nan, "lo_2": np.nan, "hi_2": np.nan}
                    ),
                    "trials": t.trials,
                    "kind": t.kind,
                }
            )
        parts = pd.DataFrame(rows)
        parts = parts[parts["kind"] != "timing"]
        parts = parts.assign(
            label=[f"{lab} ({n} trials)" for lab, n in zip(parts["label"], parts["trials"], strict=True)]
        )
        self.add(
            figure(
                F.effect_forest(
                    parts,
                    self.fig("component-parts"),
                    xlabel="Added benefit (% points of the non-treated yield)",
                    head=self.head(
                        "Yield benefit by program part",
                        f"{a.trials} trials, {b.trials} of them with disease; added benefit, other parts equal",
                        of=None,
                    ),
                ),
                "The added yield benefit of a program having each part, the other parts (and timing) held "
                "equal: all trials and the trials with disease.",
                f"Effect estimates with intervals for each program part, {self.crop}",
            )
        )
        ref_phrase = (C.CODINGS[self.crop].pattern_label or C.stage_label)((a.reference,))
        if "after_parts" in text:
            self.add(text["after_parts"] + "\n")
        pats = a.patterns.merge(
            b.patterns[["pattern", "estimate", "lo", "hi"]], on="pattern", how="left", suffixes=("", "_2")
        )
        if len(pats):
            pats = pats.assign(
                label=[f"{p} ({n} trials)" for p, n in zip(pats["pattern"], pats["trials"], strict=True)]
            )
            self.add(
                text.get(
                    "timing",
                    f"Timing: every program has one, so timings are compared with the most common, {ref_phrase}. "
                    "A program spraying at two timings is the sum of its timings' effects plus a term for "
                    "spraying twice; the figure shows the patterns tested in at least "
                    f"{C.MIN_TRIALS} trials.",
                ).format(ref=ref_phrase)
                + (f" {text['timing_note']}" if "timing_note" in text else "")
                + "\n",
                figure(
                    F.effect_forest(
                        pats,
                        self.fig("component-timing"),
                        xlabel=f"Benefit compared with {ref_phrase} (% points of the non-treated yield)",
                        head=self.head(
                            "Yield benefit by spray timing",
                            f"{a.trials} trials, {b.trials} of them with disease; compared with {ref_phrase}",
                            of=None,
                        ),
                    ),
                    f"Yield benefit of each timing pattern compared with {ref_phrase}, the products held "
                    "equal: all trials and the trials with disease.",
                    f"Effect estimates with intervals for timing patterns, {self.crop}",
                ),
            )
        table_rows = [
            [
                t.component,
                t.trials,
                t.comparisons,
                f"{num(t.estimate)} ({num(t.lo)} to {num(t.hi)})",
                (
                    f"{num(m.estimate.iloc[0])} ({num(m.lo.iloc[0])} to {num(m.hi.iloc[0])})"
                    if len(m := b.table[b.table["component"] == t.component])
                    else "–"
                ),
            ]
            for t in a.table.itertuples()
        ]
        left = "; ".join(f"{c} ({why})" for c, why in a.left_out.items())
        clear = [
            t
            for t in a.table.itertuples()
            if t.kind != "timing"
            and len(m := b.table[b.table["component"] == t.component])
            and (t.lo > 0 or t.hi < 0)
            and (m["lo"].iloc[0] > 0 or m["hi"].iloc[0] < 0)
            and (t.estimate > 0) == (m["estimate"].iloc[0] > 0)
        ]
        pclear = (
            [
                p
                for p in pats.itertuples()
                if (p.lo > 0 or p.hi < 0) and pd.notna(p.lo_2) and (p.lo_2 > 0 or p.hi_2 < 0)
            ]
            if len(pats)
            else []
        )
        found = [
            f"{t.component} ({num(t.estimate, 1)} points in all trials, {num(float(m), 1)} with disease)"
            for t in clear
            for m in [b.table.loc[b.table["component"] == t.component, "estimate"].iloc[0]]
        ] + [f"{p.pattern} ({num(p.estimate, 1)}, {num(p.estimate_2, 1)})" for p in pclear]
        if found:
            self.add(
                "Effects whose 95% intervals stay on one side of zero in both fits: "
                + "; ".join(found)
                + ". "
                "With this many parts, an interval or two clear of zero is expected by chance alone; read "
                "them as leads to check against the programs behind them, not as findings.\n"
            )
        self.add(
            f'::: {{.callout-note collapse="true"}}\n## The fitted parts\n\n'
            f"Every part's coefficient (timings against {ref_phrase}), all trials ({a.rows} comparisons, "
            f"{a.trials} trials) and trials with disease ({b.rows}, {b.trials}).\n\n"
            + table(
                ["Part", "Trials", "Comparisons", "All trials (95% interval)", "With disease (95% interval)"],
                table_rows,
                "lrrrr",
            )
            + (f"\nNot estimated, too few trials: {left}.\n" if left else "")
            + (
                "\nComparisons timed only at timings with too few trials are left out ("
                + ", ".join(
                    f"{n} in the fit {w}"
                    for n, w in ((a.dropped, "on all trials"), (b.dropped, "with disease"))
                    if n
                )
                + ").\n"
                if a.dropped or b.dropped
                else ""
            )
            + "\n:::\n"
        )

    def within_trials(self, big: pd.DataFrame) -> None:
        """Each program's benefit relative to the other treatments against the same check."""
        r = D.relative_benefit(self.d)
        r = r[r["group"].isin(big["group"])]
        if r.empty:
            return
        order = list(r.groupby("group")["relative"].median().sort_values().index)
        self.add(
            "### Within trials\n",
            "Most of the spread above is between trials: a trial where fungicides paid lifts every program "
            "in it. Taking each check's mean benefit over its treatments away from each comparison leaves "
            "how a program did against the other programs in the same trial (checks with at least 3 "
            "treatments). Programs tested in different sets of trials (a protocol changing between years) "
            "are compared with different company, so small differences here don't rank programs.\n",
            figure(
                F.strip(
                    r,
                    "group",
                    "relative",
                    self.fig("benefit-within-trials"),
                    head=self.head(
                        "Yield benefit within trials, by program",
                        "benefit minus the mean of its check's treatments; lowest median first",
                        of=r,
                    ),
                    order=order,
                    xlabel="Benefit minus the mean of its check's treatments (% points)",
                    clip=clip_range(r["relative"], 5),
                    zero=True,
                ),
                "Yield benefit relative to the other treatments in the same trial, by program, lowest median "
                "first.",
                f"Strip chart of within-trial relative yield benefit by program, {self.crop}",
            ),
        )
        self.warn_left_out(
            "the within-trials figure",
            r["trial_id"],
            self.within_reasons(),
            self.d.dropna(subset=["benefit_pct"])["trial_id"],
        )

    def by_year(self, clip: tuple[float, float]) -> None:
        d = self.d.dropna(subset=["benefit_pct"])
        years = sorted(d["year"].unique())
        if len(years) < 2:
            return
        d = d.assign(year_label=d["year"].astype(str))
        g = D.by_group(d, "year_label")
        self.add(
            "### By year\n",
            "All programs together, by year: how much the response moves with the season.\n",
            figure(
                F.strip(
                    d,
                    "year_label",
                    "benefit_pct",
                    self.fig("benefit-by-year"),
                    head=self.head("Yield benefit by year", "one dot per comparison, all programs", of=d),
                    order=[str(y) for y in years],
                    xlabel="Yield benefit (% of non-treated)",
                    clip=clip,
                    zero=True,
                ),
                "Observed yield benefit by year, all programs.",
                f"Strip chart of yield benefit per comparison, by year, {self.crop}",
            ),
            table(
                ["Year", "Trials", "Comparisons", "Median (%)", "Mean (%)", "Above 0"],
                [
                    [r.year_label, r.trials, r.comparisons, num(r.median), num(r.mean), pct(r.positive)]
                    for r in g.itertuples()
                ],
            ),
        )

    def by_disease(self, clip: tuple[float, float]) -> None:
        if self.crop not in ("corn", "soybean-foliar"):
            return
        d = self.d.dropna(subset=["benefit_pct"])
        d = d.assign(disease=self.main_disease(d))
        g = D.by_group(d, "disease")
        order = list(g.sort_values("trials", ascending=False)["disease"])
        order = [o for o in order if o != "not rated by disease"] + ["not rated by disease"]
        g = g.set_index("disease").reindex([o for o in order if o in set(g["disease"])])
        self.add(
            "### By main disease\n",
            "All programs together, by the trial's main disease (as under Disease pressure). The diseases "
            "differ in pressure too, so this mixes the disease with how much of it there was.\n",
            figure(
                F.strip(
                    d,
                    "disease",
                    "benefit_pct",
                    self.fig("benefit-by-disease"),
                    head=self.head(
                        "Yield benefit by main disease", "one dot per comparison, all programs", of=d
                    ),
                    order=order,
                    xlabel="Yield benefit (% of non-treated)",
                    clip=clip,
                    zero=True,
                ),
                "Observed yield benefit by the trial's main disease, all programs.",
                f"Strip chart of yield benefit per comparison, by main disease, {self.crop}",
            ),
            table(
                ["Main disease", "Trials", "Comparisons", "Median (%)", "Mean (%)", "Above 0"],
                [
                    [k, int(r.trials), int(r.comparisons), num(r["median"]), num(r["mean"]), pct(r.positive)]
                    for k, r in g.iterrows()
                ],
            ),
        )

    def by_yield(self) -> None:
        u = D.unit_benefit(self.d)
        unit = self.c.yield_unit
        self.add(
            "### By non-treated yield\n",
            "The mean benefit per non-treated check against the check's own yield. The same bushels are a "
            "larger percentage of a low yield, so low-yield checks spread wider in percent.\n",
            figure(
                F.check_scatter(
                    u,
                    "yield_check",
                    self.fig("check-benefit-vs-yield"),
                    head=self.head(
                        "Mean yield benefit per non-treated check against non-treated yield",
                        "one dot per non-treated check",
                        of=u,
                    ),
                    xlabel=f"Non-treated yield ({unit})",
                    clip=clip_range(u["benefit_pct"]),
                ),
                "Mean yield benefit per non-treated check against its non-treated yield.",
                f"Scatter of mean yield benefit per non-treated check against non-treated yield, {self.crop}",
            ),
        )

    def efficacy(self) -> None:
        """Disease control by disease, from the efficacy fit (`pipeline/fit/efficacy.py`), if it has run."""
        self.add("## Disease control by disease {#sec-corn-efficacy}\n")
        eff = D.efficacy()
        if eff is None:
            self.add(
                "Not available: the efficacy fit has not been run "
                "(`uv run python -m pipeline.fit.efficacy`).\n"
            )
            return
        rules, data, model = eff["rules"], eff["data"], eff["model"]
        cells = D.control_cells(eff)
        dis = D.control_diseases(eff)
        level = round(100 * eff.get("level", 0.95))
        pooled = (
            "toward the disease's mean and toward the same program's results on the other diseases (a "
            "program that controls one disease well tends to control the others well)"
            if model.get("covariance") != "diagonal"
            else "toward the disease's mean over programs"
        )
        self.add(
            "How much of each disease a program left, as a share of the non-treated check: percent control "
            "is 100 × (1 − treated severity ÷ non-treated severity), at the plots' last rating. It measures "
            "disease, not yield. The comparisons are the ones in the corn yield fit (label rates, the "
            "programs the ROI tool offers), each with every disease the trial rated by name on those plots "
            f"('total foliar' set aside). A disease counts in a trial only where its non-treated check had "
            f"at least {num(rules['check_min'], 0)}% severity: below that the ratio is mostly rating noise. "
            f"That leaves {num(data['rows'])} comparisons from {data['trials']} trials "
            f"({data['first_year']}–{data['last_year']}, {data['states']} states).\n",
            "These are model estimates, not raw averages: each is the control in a typical trial (the median over "
            "trials; the model averages the log of the disease left, and the mean over trials is lower because "
            "control varies widely between trials). Rates and timings of a product are pooled. "
            f"A program with few trials for a disease is pulled {pooled}, so its estimate is less extreme "
            f"than its raw average. Programs with fewer than {rules['report_min']} trials for a disease "
            f"are not shown; under {rules['thin_below']} they are marked thin.\n",
        )
        if dis.empty:
            self.add("No disease had enough trials to fit.\n")
            return
        self.add(
            "### Diseases\n",
            "Control in a typical trial (the median over trials) for a typical program, with its 95% interval.\n"
            if level == 95
            else f"Control in a typical trial (the median over trials) for a typical program, with its {level}% "
            "interval.\n",
            table(
                ["Disease", "Trials", "Comparisons", "Programs", "Control (%)", f"{level}% interval"],
                [
                    [
                        r.disease,
                        r.trials,
                        r.rows,
                        r.programs,
                        num(r.control, 0),
                        f"{num(r.lo, 0)} to {num(r.hi, 0)}",
                    ]
                    for r in dis.itertuples()
                ],
            ),
        )
        flat = [
            d["name"] for d in eff["diseases"] if d.get("program_sd") is not None and d["program_sd"] < 1e-6
        ]
        if flat:
            self.add(
                f"For {', '.join(flat)} the model found no difference between programs beyond chance: "
                "every program gets the disease's mean.\n"
            )
        nd = data.get("diseases_not_fitted") or {}
        if nd:
            self.add(
                f"Not fitted, with fewer than {rules['min_disease_trials']} trials at the "
                f"{num(rules['check_min'], 0)}% threshold (trials in brackets): "
                + ", ".join(f"{k} ({v})" for k, v in nd.items())
                + ".\n"
            )

        self.add("### By program\n")
        means = dict(zip(dis["disease"], dis["control"], strict=True))
        trials = dict(zip(dis["disease"], dis["trials"], strict=True))
        for d in dis["disease"]:
            sub = cells[cells["disease"] == d]
            if sub.empty:
                continue
            slug = d.lower().replace(" ", "-")
            self.add(
                figure(
                    F.control_forest(
                        cells,
                        self.fig(f"control-{slug}"),
                        head=self.head(
                            f"Percent control of {d} by program",
                            f"efficacy fit, {trials[d]} trials, {len(sub)} programs; dot: estimate, bars: 95% intervals",
                            of=None,
                        ),
                        disease=d,
                        mean=means.get(d),
                        thin_below=rules["thin_below"],
                    ),
                    f"Percent control of {d} by program, best first. Dashed line: the disease's mean over "
                    "programs.",
                    f"Forest plot of percent control of {d} for {len(sub)} corn fungicide programs, with 95% "
                    "intervals on the typical trial's control and for a new trial",
                )
            )
        sd = model.get("new_trial_sd")
        if sd is not None:
            k = math.exp(NormalDist().inv_cdf(0.5 + level / 200) * sd)
            t0 = 0.4  # a program at 60% control
            self.add(
                "The thin lines are wide because control varies a lot from trial to trial, beyond the plot "
                f"error: in a single trial, the disease left on treated plots varies roughly ×{k:.1f} either "
                f"way around the program's typical value ({level}% of trials). A program at 60% control in a typical "
                "trial could show "
                f"anything from about {num(100 * (1 - t0 * k), 0)}% to {num(100 * (1 - t0 / k), 0)}% in one "
                "trial; a negative value means more disease than on the non-treated check.\n"
            )
        if len(cells):
            progs = sorted(cells["program"].unique())
            order = [d for d in dis["disease"] if d in set(cells["disease"])]
            key = {(r.program, r.disease): r for r in cells.itertuples()}

            def cell(p: str, d: str) -> str:
                r = key.get((p, d))
                if r is None:
                    return ""
                return f"{num(r.control, 0)} [{num(r.lo, 0)} to {num(r.hi, 0)}] ({r.trials})" + (
                    " †" if r.thin else ""
                )

            self.add(
                f"All programs: percent control in a typical trial [{level}% interval] (trials). † thin, under "
                f"{rules['thin_below']} trials. Blank: fewer than {rules['report_min']} trials for that "
                "disease.\n",
                table(
                    ["Program", *order],
                    [[p, *(cell(p, d) for d in order)] for p in progs],
                    "l" + "r" * len(order),
                ),
            )
        sens = eff.get("sensitivity") or []
        if sens:
            self.add(
                "**Sensitivity.** The fit repeated with other choices, compared with the estimates above "
                "(shifts in points of control):\n",
                table(
                    [
                        "Variant",
                        "Cells",
                        "Median shift",
                        "Largest shift",
                        "Moved beyond half their interval",
                        "Largest at",
                    ],
                    [
                        [
                            s["variant"],
                            s["cells"],
                            num(s["median_shift_points"]),
                            num(s["max_shift_points"]),
                            s["beyond_half_ci"],
                            s.get("largest") or "–",
                        ]
                        for s in sens
                    ],
                    "lrrrrl",
                ),
            )
        self.add(
            f"From `pipeline/fit/efficacy.py` (fitted {eff.get('fitted', '–')}; its rules are in the module's "
            "docstring), served by the API at `/v1/efficacy/corn`.\n"
        )

    def quality(self) -> None:
        d, t = self.every, self.trials
        self.add("## Data quality\n")
        self.precision()
        x = D.excluded_plots(self.tables)
        if len(x):
            self.add(
                f"**Plots excluded** in the curated data ({int(x['plot'].str.count(',').sum() + len(x))}), "
                "left out of every mean:\n",
                table(
                    ["Trial", "Plots", "Why"],
                    [[self.mark(r.trial_id), r.plot, r.why] for r in x.itertuples()],
                    "lll",
                ),
            )
            self.unreviewed += [
                f"{self.crop}: why plots {r.plot} of {r.trial_id} are excluded (key {r.waiting})"
                for r in x[x["waiting"] != ""].itertuples()
            ]
        else:
            self.add("**Plots excluded** in the curated data: none.\n")
        dropped = {k: v for k, v in self.info["dropped"].items() if v and k != "excluded plots"}
        if dropped:
            self.add(
                "**What the pipeline set aside or changed** when it turned plots into comparisons:\n",
                listing(f"{wording.rows(k)}: {v}" for k, v in dropped.items()),
            )
        export_trials = set(self.tables["trials"]["trial_id"])
        absent = sorted(export_trials - set(t.index))
        if absent:
            self.add(
                f"**Trials in the export without any comparison** ({len(absent)}: no non-treated check or no "
                f"yield): {', '.join(absent)}.\n"
            )
        means = t[t["data_level"] == "means"]
        if len(means):
            yrs = ", ".join(f"{y} ({n})" for y, n in means["year"].value_counts().sort_index().items())
            self.add(
                f"**Trials known only from their means** ({len(means)}; {yrs}): the plot data have not been "
                "found (DI1). Their means, plot counts and error come from an earlier analysis's "
                "table of means; their severity is foliar severity over all diseases.\n"
            )
        no_sev = d[d["severity_check"].isna()]
        if len(no_sev):
            self.add(
                f"**Comparisons without a non-treated severity** ({len(no_sev)}, in "
                f"{no_sev['trial_id'].nunique()} trials): "
                + "; ".join(f"{self.mark(k)} ({v})" for k, v in self.severity_reasons().items())
                + ".\n"
            )
        no_err = d[d["half_width"].isna() & d["benefit"].notna()]
        if len(no_err):
            self.add(
                f"**Comparisons without an error estimate** ({len(no_err)}, in {no_err['trial_id'].nunique()} "
                "trials: a single plot per treatment, or no error reported).\n"
            )
        unknown = d[d["timing"].astype(str).str.contains(r"\?", regex=True)]
        if len(unknown):
            self.add(
                f"**Comparisons with an application of unknown growth stage** ({len(unknown)}, in "
                f"{unknown['trial_id'].nunique()} trials): "
                f"{', '.join(self.mark(i) for i in sorted(unknown['trial_id'].unique()))}.\n"
            )
        suspect = [t for t in ingest.SCALE_SUSPECT.get(self.crop, ()) if t in self.trials.index]
        if suspect:
            self.add(
                f"**Severities whose scale is in doubt** ({len(suspect)} trials, DI44): "
                f"{', '.join(map(self.mark, suspect))}. "
                "Their values read as scores or heights rather than % leaf area; they are shown as recorded.\n"
            )
        self.extremes()
        p = D.problems(self.crop)
        open_ = p[p["status"] != "resolved"]
        self.add(
            "**Known problems** in the data and in earlier analyses of them, each in short with what was done. "
            "The IDs are those of the trial-data project's own records, and the questions those it has for the "
            f"trial teams. {len(open_)} not resolved"
            + (f", {len(p) - len(open_)} resolved and not shown" if len(p) > len(open_) else "")
            + ":\n",
            table(
                ["ID", "Problem", "Kind", "Status", "Questions"],
                [[r.id, r.problem, r.kind, r.status, r.questions] for r in open_.itertuples()],
                "lllll",
            ),
        )
        self.unreviewed += [f"{r.id} (key {r.waiting})" for r in open_[open_["waiting"] != ""].itertuples()]

    def precision(self) -> None:
        p = D.precision(self.d)
        if p.empty:
            return
        years = sorted(p["year"].unique())
        p = p.assign(year_label=p["year"].astype(str))
        every = D.precision(self.every)
        high = every[every["cv"] > 20].sort_values("cv", ascending=False)
        n = float(self.d["yield_check_n"].median())
        k = 1.96 * math.sqrt(2 / n)
        self.add(
            "**Trial precision.** Each non-treated check's trial coefficient of variation (CV) for yield: the "
            "plot-to-plot spread within a treatment (√MSE) as a percentage of the check's yield. With the "
            f"typical {num(n, 0)} plots a treatment, a CV of c% gives one comparison a sampling interval of "
            f"about ±{k:.1f} × c percentage points. Over {p['trial_id'].nunique()} trials, half the checks had a "
            f"CV under {num(p['cv'].median())}%"
            + (
                f"; over 20%: {', '.join(f'{self.mark(r.trial_id)} ({r.cv:.0f}%)' for r in high.itertuples())}.\n"
                if len(high)
                else ".\n"
            ),
        )
        self.mark_note(high["trial_id"])
        self.add(
            figure(
                F.strip(
                    p,
                    "year_label",
                    "cv",
                    self.fig("precision-by-year"),
                    head=self.head("Trial CV for yield by year", "one dot per non-treated check", of=p),
                    order=[str(y) for y in years],
                    xlabel="Trial CV for yield (%)",
                    dot="non-treated check",
                ),
                "Trial coefficient of variation for yield, by year.",
                f"Strip chart of trial CV for yield per check, by year, {self.crop}",
            ),
        )
        self.warn_left_out(
            "the trial CV figure",
            p["trial_id"],
            "no error estimate (a single plot per treatment, or no error reported)",
        )

    def extremes(self, n: int = 6) -> None:
        d = self.every.dropna(subset=["benefit_pct"])
        ex = pd.concat([d.nsmallest(n, "benefit_pct"), d.nlargest(n, "benefit_pct")])
        digits = 2 if self.crop == "alfalfa" else 1
        cut = self.crop == "alfalfa"
        rows = [
            [
                self.mark(r.trial_id),
                *([r.harvest] if cut else []),
                r.program,
                num(r.yield_check, digits),
                num(r.yield_treated, digits),
                num(r.benefit_pct),
                f"±{num(r.half_width_pct)}" if pd.notna(r.half_width_pct) else "–",
            ]
            for r in ex.itertuples()
        ]
        self.add(
            f"**The largest observed losses and gains** ({n} each), worth checking against the trial "
            "records: a check or treatment mean far from its neighbours often points to an entry error or "
            "a damaged plot.\n",
            table(
                [
                    "Trial",
                    *(["Cut"] if cut else []),
                    "Program",
                    f"Non-treated ({self.c.yield_unit})",
                    f"Treated ({self.c.yield_unit})",
                    "Benefit (%)",
                    "Sampling interval (% points)",
                ],
                rows,
                "l" + ("r" if cut else "") + "lrrrr",
            ),
        )
        self.mark_note(ex["trial_id"])

    def trial_list(self) -> None:
        d, t = self.every, self.trials
        per = d.groupby("trial_id").agg(
            checks=("unit", "nunique"),
            comparisons=("trt", "size"),
            yld=("yield_check", "mean"),
            sev=("severity_check", "mean"),
            med=("benefit_pct", "median"),
        )
        t = t.join(per)
        t["plots"] = self.plots.reindex(t.index)
        digits = 2 if self.crop == "alfalfa" else 0
        rows = [
            [
                self.mark(tid),
                r.year,
                r.state,
                "means" if r.data_level == "means" else "plots",
                r.checks,
                r.comparisons,
                num(int(r.plots)) if pd.notna(r.plots) else "–",
                num(r.yld, digits),
                num(r.sev),
                num(r.med),
            ]
            for tid, r in t.sort_values(["year", "state"]).iterrows()
        ]
        self.add(
            "## Trial list\n",
            "Non-treated yield and severity are means over the trial's checks; the benefit is the median over "
            "its comparisons.\n",
        )
        n = len(self.withheld)
        if n:
            self.add(
                f"Not in this list: {F.plural(n, 'trial')} left out when {'its' if n == 1 else 'their'} data were "
                f"checked, named under [Trials not included](#not-included-{self.crop}) after it.\n"
            )
        self.mark_note(t.index)
        self.add(
            "::: {.trial-list}\n",
            table(
                [
                    "Trial",
                    "Year",
                    "State",
                    "Data",
                    "Checks",
                    "Comparisons",
                    "Plots",
                    f"Non-treated yield ({self.c.yield_unit})",
                    "Non-treated severity",
                    "Median benefit (%)",
                ],
                rows,
                "lrlrrrrrrr",
            ),
            ":::\n",
        )
        self.not_included()

    def not_included(self) -> None:
        """The trials curation withholds from the export, by name, with why."""
        w = self.withheld
        if w.empty:
            return
        counted = sorted(
            set(w["trial_id"]) & (set(self.trials.index) | set(self.tables["trials"]["trial_id"]))
        )
        if counted:
            raise ValueError(f"{self.crop}: withheld trials among those summarised: {', '.join(counted)}")
        self.add(
            f"### Trials not included {{#not-included-{self.crop}}}\n",
            f"{F.plural(len(w), 'trial')} {'was' if len(w) == 1 else 'were'} left out when "
            f"{'its' if len(w) == 1 else 'their'} data were checked, and {'is' if len(w) == 1 else 'are'} in no "
            "count, figure or average in this report.\n",
            table(
                ["Trial", "Year", "State", "Why"],
                [[r.trial_id, r.year, r.state, r.why] for r in w.itertuples()],
                "lrll",
            ),
        )
        self.unreviewed += [
            f"{self.crop}: why {r.trial_id} is withheld (key {r.waiting})"
            for r in w[w["waiting"] != ""].itertuples()
        ]

    # ── crop-specific words ──

    def yield_words(self) -> str:
        return {
            "corn": "grain yield in bu/A",
            "soybean": "grain yield in bu/A",
            "soybean-foliar": "grain yield in bu/A",
            "alfalfa": "dry matter yield per cut in T/A",
        }[self.crop]

    def group_words(self) -> str:
        return {
            "corn": "by product, rates and timings together",
            "soybean": "by product and the growth stage of each application, rates together",
            "soybean-foliar": "by product and the growth stage of each application, rates together",
            "alfalfa": "by the fungicide applied before the cut, rates together",
        }[self.crop]

    def notes(self, where: str) -> list[str]:
        n = {
            ("corn", "intro"): (
                "Most trials sprayed once between V10 and R3; a few applied at planting (in-furrow or 2x2) "
                "or twice. The 2025 trials include tank mixes, additives and generic products that the ROI "
                "tool does not offer; they are summarised here with the rest.\n"
            ),
            ("soybean", "intro"): (
                "A soybean trial is one environment of the white mold uniform trials. Programs are one to "
                "three applications at set growth stages. '[360 Undercover]' marks a drop-nozzle spray and "
                "'[seed treatment]' a seed treatment; '?' an application whose growth stage the source does "
                "not give.\n"
            ),
            ("soybean-foliar", "intro"): (
                "The 2022–26 uniform soybean foliar fungicide trials: 2022–25 mainly from one "
                "compiled sheet (DI41), 2026 from each trial's own data file (DI48). Most programs are one "
                "spray at R3; 2025 added sprays at R5 and R3 followed by R5, and 2026 two new products "
                "(Zorina, Maxentis). One 2026 trial (NY Geneva) "
                "rated white mold, not summarised here.\n"
            ),
            ("alfalfa", "intro"): (
                "All trials are in Wisconsin. A comparison is one cut: the yield of the treated plots at "
                "that cut against the non-treated plots', and the program is the fungicide applied before it. "
                "Insecticides are treated as absent: an insecticide-only treatment counts as non-treated, and "
                "a fungicide with an insecticide as the fungicide alone.\n"
            ),
            ("soybean", "response"): (
                "White mold trials often have low non-treated yields, where a few bushels make a large "
                "percentage: the mean percentage then runs well above the median, which is the better "
                "summary here.\n"
            ),
        }.get((self.crop, where))
        return [n] if n else []


# ── the book ──


def provenance(chapters: list[Chapter]) -> str:
    rows = [
        [
            ch.sys.title,
            f"`{ch.info['export']['system']}`",
            ch.info["export"]["exported"],
            ch.info["trials"],
            ch.info["rows"],
            f"`{ch.info['sha256'][:12]}`",
        ]
        for ch in chapters
    ]
    return table(
        ["Chapter", "Export", "Exported", "Trials", "Comparisons", "Per-trial table (SHA-256)"],
        rows,
        "lllrrl",
    )


def edition() -> str:
    """When and from which commit the book was built: it is deployed on its own (bin/publish-summaries), so
    the page says what it shows. `-dirty` when the pipeline or the book's sources had uncommitted changes."""

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=D.REPO, capture_output=True, text=True).stdout.strip()

    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    if git("status", "--porcelain", "--", "pipeline", "reports/trial-summaries"):
        commit += "-dirty"
    return f"Built on {time.strftime('%Y-%m-%d')} from commit `{commit}`."


# On narrow screens the menu opens over the text, and Quarto leaves it open when a section is picked
CLOSE_MENU = """<script>
document.addEventListener('click', (event) => {
  if (event.target.closest('#quarto-sidebar.show #TOC a')) document.querySelector('.quarto-btn-toggle').click()
})
</script>"""


def chapter_tabs(current: str) -> str:
    """The chapters as tabs at the foot of the title band: plain links, the page being read marked."""
    links = "".join(
        f'<li><a href="./{slug}.html"{' aria-current="page"' if slug == current else ""}>{label}</a></li>'
        for slug, label in TABS.items()
    )
    return f'<nav class="chapter-tabs" aria-label="Chapters"><ul>{links}</ul></nav>'


def add_header(book: Path, header: str) -> None:
    """The CPN tools' toolbar and title band at the top of every page, then the chapters' tabs. Quarto's own
    include-before-body puts it in the text column, beside the menu. The link that skips to the text stays
    first."""
    for page in sorted(book.glob("*.html")):
        text = page.read_text()
        body = re.search(r'<body[^>]*>(<a id="quarto-skip-link".*?</a>)?', text)
        if body is None:
            raise ValueError(f"{page}: no <body> to put the header in")
        page.write_text(
            text[: body.end()] + "\n" + header + chapter_tabs(page.stem) + CLOSE_MENU + text[body.end() :]
        )


def build(crops: list[str], out: Path = OUT, render: bool = True) -> Path:
    src = out / "src"
    if src.exists():
        shutil.rmtree(src)
    shutil.copytree(SOURCES, src)
    chapters = []
    for crop in crops:
        ch = Chapter(crop, src)
        (src / f"{ch.slug}.qmd").write_text(ch.write())
        chapters.append(ch)
    (src / "_provenance.md").write_text(f"{provenance(chapters)}\n\n{edition()}\n")
    for crop, slug in CHAPTERS.items():  # chapters not built this time: a placeholder, so the book renders
        if crop not in crops:
            (src / f"{slug}.qmd").write_text(f"# {D.SYSTEMS[crop].title}\n\nNot built this time.\n")
    waiting = sorted({n for ch in chapters for n in ch.unreviewed})
    if waiting:
        print(
            "notes without a reviewed wording, shown with a neutral default (pipeline/summaries/wording.py):\n"
            + "".join(f"  {n}\n" for n in waiting),
            end="",
        )
    if render:
        subprocess.run(["quarto", "render", str(src), "--quiet"], check=True)
        add_header(out / "book", (SOURCES / "_header.html").read_text())
    return out / "book"


def main(argv: list[str]) -> int:
    start = time.monotonic()
    crops = argv or list(CHAPTERS)
    for c in crops:
        if c not in CHAPTERS:
            print(f"unknown crop {c}: one of {', '.join(CHAPTERS)}")
            return 2
        if not (ingest.BUILD / c / "trials.csv").is_file():
            print(f"{c}: no pipeline/build/{c}/trials.csv (run uv run python -m pipeline.ingest)")
            return 1
    book = build(crops)
    print(f"trial summaries → {book.relative_to(D.REPO)}/index.html ({time.monotonic() - start:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
