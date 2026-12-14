"""Write the trial summaries' chapters and render the Quarto book.

Static sources (the book's config, preface, styles) live in reports/trial-summaries/; they are copied to
pipeline/build/summaries/src/ with the generated chapters and figures, and rendered to
pipeline/build/summaries/book/ (open index.html).
"""

from __future__ import annotations

import math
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
from pipeline.summaries import data as D
from pipeline.summaries import figures as F

SOURCES = D.REPO / "reports" / "trial-summaries"
OUT = ingest.BUILD / "summaries"
CHAPTERS = {"corn": "corn-foliar", "soybean": "soybean-white-mold", "alfalfa": "alfalfa-foliar"}


# ── markdown helpers ──


def num(x: Any, digits: int = 1) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)) or x is pd.NA:
        return "–"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    return f"{float(x):,.{digits}f}"


def pct(x: Any) -> str:
    return "–" if pd.isna(x) else f"{100 * float(x):.0f}%"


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


def figure(name: str, caption: str, alt: str) -> str:
    return f'![{caption}](figures/{name}){{fig-alt="{alt}"}}\n'


def listing(items: Iterable[str]) -> str:
    return "".join(f"- {i}\n" for i in items)


def clip_range(values: pd.Series, step: float = 10) -> tuple[float, float]:
    """An axis range holding 99% of the values, in whole steps: the rest are drawn at its edge."""
    v = values.dropna()
    lo = math.floor(min(v.quantile(0.005), 0) / step) * step
    hi = math.ceil(max(v.quantile(0.995), 0) / step) * step
    return lo, hi


# ── one chapter ──


class Chapter:
    def __init__(self, crop: str, src: Path):
        self.crop = crop
        self.sys = D.SYSTEMS[crop]
        self.c = ingest.CROPS[crop]
        self.slug = CHAPTERS[crop]
        self.figdir = src / "figures"
        self.d = D.rows(crop)
        self.u = D.units(self.d)
        self.tables, self.meta = D.export_tables(crop)
        self.info = D.provenance(crop)
        self.plots = D.plot_counts(self.d, self.tables)
        self.trials = self.d.groupby("trial_id").agg(
            year=("year", "first"),
            state=("state", "first"),
            trial_type=("trial_type", "first"),
            data_level=("data_level", "first"),
        )
        self.lines: list[str] = []

    def fig(self, stem: str) -> Path:
        return self.figdir / f"{self.slug}-{stem}.png"

    def add(self, *text: str) -> None:
        self.lines.extend(text)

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
        d, t = self.d, self.trials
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
                    f"**{len(self.u)} untreated checks** (a trial has one per hybrid or variety, side-by-side "
                    "experiment" + (", cutting interval and cut" if self.crop == "alfalfa" else "") + ")",
                    f"**{len(d)} comparisons** of a treatment with its untreated check",
                    f"**{d['program'].nunique()} distinct programs** (products, rates, growth stages and "
                    f"placement), {d['group'].nunique()} when grouped as in this report "
                    f"({self.group_words()})",
                    f"**{num(int(self.plots.reindex(t.index).sum()))} plots** with a yield",
                ]
            ),
        )
        self.add(
            figure(
                F.trials_by_year(t.reset_index(), self.fig("trials-by-year")),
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
        self.add("Trials by state and year:\n", table(["State", *map(str, years), "All"], rows))
        types = t["trial_type"].fillna("not recorded").value_counts()
        if len(types) > 1:
            self.add(
                "Trial type, as recorded: " + ", ".join(f"{k} {v}" for k, v in types.items()) + " trials.\n"
            )

    def pressure(self) -> None:
        u, s = self.u, self.sys
        rated = u.dropna(subset=["severity_check"])
        self.add(
            "## Disease pressure\n",
            f"Disease pressure is {s.severity}. Each dot below is one untreated check: its mean over the "
            f"check plots. {len(rated)} of the {len(u)} checks have a rating"
            + (
                f"; the other {len(u) - len(rated)} are listed under data quality."
                if len(rated) < len(u)
                else "."
            )
            + "\n",
        )
        q = rated["severity_check"].quantile([0.25, 0.5, 0.75])
        self.add(
            f"Half the checks had under {num(q[0.5])} and a quarter over {num(q[0.75])}; "
            + (f"a quarter under {num(q[0.25])}.\n" if q[0.25] >= 0.05 else "a quarter had next to none.\n")
        )
        cls = rated.groupby("pressure", observed=False).agg(
            checks=("unit", "size"), trials=("trial_id", "nunique")
        )
        self.add(
            f"Checks by pressure class ({s.unit}). {s.class_note} These classes are only "
            "for describing the data: the classes the ROI tool will offer are still to be decided.\n",
            table(
                ["Class", "Checks", "Trials", "Share of checks"],
                [[k, r.checks, r.trials, pct(r.checks / len(rated))] for k, r in cls.iterrows()],
            ),
        )
        kw = {"xlabel": s.severity_short, "cuts": s.cuts, "dot": "untreated check", "sqrt": True}
        years = sorted(rated["year"].unique())
        rated = rated.assign(year_label=rated["year"].astype(str))
        self.add(
            figure(
                F.strip(
                    rated,
                    "year_label",
                    "severity_check",
                    self.fig("pressure-by-year"),
                    order=[str(y) for y in years],
                    **kw,
                ),
                "Untreated disease pressure by year. Dashed lines: the pressure classes.",
                f"Strip chart of untreated severity per check, by year, {self.crop}",
            )
        )
        if rated["state"].nunique() > 1:
            order = list(rated.groupby("state")["trial_id"].nunique().sort_values(ascending=False).index)
            self.add(
                figure(
                    F.strip(
                        rated, "state", "severity_check", self.fig("pressure-by-state"), order=order, **kw
                    ),
                    "Untreated disease pressure by state, most trials first.",
                    f"Strip chart of untreated severity per check, by state, {self.crop}",
                )
            )
        else:
            self.add(f"All trials are in {rated['state'].iloc[0]}.\n")
        self.disease_figure(rated, kw)

    def disease_figure(self, rated: pd.DataFrame, kw: dict[str, Any]) -> None:
        if self.crop == "soybean":
            return
        dom = D.dominant_disease(self.crop, self.tables)
        if self.crop == "corn":
            key = rated["trial_id"]
            what = (
                "Each trial's main disease is the one most severe on its untreated plots at the last rating "
                "(total foliar ratings set aside). The trials known only from their means have no rating by "
                "disease."
            )
        else:
            key = rated["trial_id"] + "|" + rated["harvest"].astype(str)
            what = (
                "Each cut's main disease is the one with the highest severity on its untreated plots "
                "(diseases were rated by name at only some cuts; defoliation at most)."
            )
        r = rated.assign(disease=key.map(dom).fillna("not rated by disease"))
        if self.crop == "corn":
            r.loc[r["data_level"] == "means", "disease"] = "not rated by disease"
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
                F.strip(r, "disease", "severity_check", self.fig("pressure-by-disease"), order=order, **kw),
                "Untreated disease pressure by main disease.",
                f"Strip chart of untreated severity per check, by main disease, {self.crop}",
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
                        order=sorted(r["cut"].unique()),
                        **kw,
                    ),
                    "Untreated defoliation by cut.",
                    "Strip chart of untreated defoliation per check, by cut",
                )
            )

    def response(self) -> None:
        d, s = self.d, self.sys
        unit = self.c.yield_unit
        self.add(
            "## Yield response\n",
            "The yield benefit of a treatment in a trial is its mean yield minus the untreated check's, here "
            "as a percentage of the check's yield so trials with different yield levels compare. These are "
            "the raw differences the trials observed, before any model; one trial's difference mixes the "
            "treatment's real effect with chance plot-to-plot variation. The *sampling interval* shows how "
            "large that chance part is: from the trial's own error (the spread of plots around their "
            "treatment means), it is the 95% range of differences the trial could have shown by chance "
            "around the same true effect. A typical comparison's interval is "
            f"±{num(d['half_width_pct'].median())} percentage points; differences between trials smaller "
            "than that can be noise.\n",
        )
        self.add(*self.notes("response"))
        g = D.by_group(d, "group")
        big = g[g["trials"] >= D.MIN_TRIALS].sort_values("median")
        clip = clip_range(d["benefit_pct"])
        shown = d[d["group"].isin(big["group"])]
        self.add(
            "### By program\n",
            f"Programs grouped {self.group_words()}, with at least {D.MIN_TRIALS} trials. "
            "Each dot is one comparison (a trial can have several: hybrids, rates, timings"
            + (", cuts" if self.crop == "alfalfa" else "")
            + ").\n",
            figure(
                F.strip(
                    shown,
                    "group",
                    "benefit_pct",
                    self.fig("benefit-by-program"),
                    order=list(big["group"]),
                    xlabel="Yield benefit (% of untreated)",
                    clip=clip,
                    zero=True,
                ),
                "Observed yield benefit by program, lowest median first.",
                f"Strip chart of yield benefit per comparison, by program, {self.crop}",
            ),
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
        small = g[g["trials"] < D.MIN_TRIALS].sort_values(["trials", "group"], ascending=[False, True])
        if len(small):
            self.add(
                f"{len(small)} more programs have fewer than {D.MIN_TRIALS} trials "
                f"({int(small['comparisons'].sum())} comparisons): "
                + "; ".join(f"{r.group} ({r.trials})" for r in small.itertuples())
                + ".\n"
            )

        self.add(
            "### By disease pressure\n",
            f"All programs together, by the pressure class of the untreated check ({s.unit}). "
            "The classes are descriptive, chosen for this report (see Disease pressure above).\n",
        )
        rated = d.dropna(subset=["pressure"])
        order = D.class_labels(s.cuts)
        self.add(
            figure(
                F.strip(
                    rated,
                    "pressure",
                    "benefit_pct",
                    self.fig("benefit-by-pressure"),
                    order=order,
                    xlabel="Yield benefit (% of untreated)",
                    clip=clip,
                    zero=True,
                ),
                "Observed yield benefit by untreated disease pressure, all programs.",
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
            "The same comparisons against the untreated pressure itself, each with its sampling interval. "
            "The pressure axis is on a square-root scale, here and in the pressure charts above, so the many "
            "low-pressure checks spread out.\n",
            figure(
                F.benefit_vs_severity(
                    rated, self.fig("benefit-vs-pressure"), xlabel=s.severity_short, cuts=s.cuts, clip=clip
                ),
                "Observed yield benefit against untreated disease pressure, with each comparison's 95% "
                "sampling interval.",
                f"Scatter of yield benefit against untreated severity, {self.crop}",
            ),
        )
        missing = d["pressure"].isna().sum()
        if missing:
            self.add(f"{missing} comparisons have no untreated severity and are left out of this section.\n")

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
            "How much of each disease a program left, as a share of the untreated check: percent control "
            "is 100 × (1 − treated severity ÷ untreated severity), at the plots' last rating. It measures "
            "disease, not yield. The comparisons are the ones in the corn yield fit (label rates, the "
            "programs the ROI tool offers), each with every disease the trial rated by name on those plots "
            f"('total foliar' set aside). A disease counts in a trial only where its untreated check had "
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
                "trial; a negative value means more disease than on the untreated check.\n"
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
        d, t = self.d, self.trials
        self.add("## Data quality\n")
        x = D.excluded_plots(self.tables)
        if len(x):
            self.add(
                f"**Plots excluded** in the curated data ({int(x['plot'].str.count(',').sum() + len(x))}), "
                "left out of every mean:\n",
                table(
                    ["Trial", "Plots", "Why"],
                    [[r.trial_id, r.plot, r.exclusion_reason] for r in x.itertuples()],
                    "lll",
                ),
            )
        else:
            self.add("**Plots excluded** in the curated data: none.\n")
        dropped = {k: v for k, v in self.info["dropped"].items() if v and k != "excluded plots"}
        if dropped:
            self.add(
                "**What the pipeline set aside or changed** when it turned plots into comparisons:\n",
                listing(f"{k}: {v}" for k, v in dropped.items()),
            )
        export_trials = set(self.tables["trials"]["trial_id"])
        absent = sorted(export_trials - set(t.index))
        if absent:
            self.add(
                f"**Trials in the export without any comparison** ({len(absent)}: no untreated check or no "
                f"yield): {', '.join(absent)}.\n"
            )
        means = t[t["data_level"] == "means"]
        if len(means):
            yrs = ", ".join(f"{y} ({n})" for y, n in means["year"].value_counts().sort_index().items())
            self.add(
                f"**Trials known only from their means** ({len(means)}; {yrs}): the plot data have not been "
                "found (DI1). Their means, plot counts and error come from the coordinator's analysis "
                "workbook; their severity is foliar severity over all diseases.\n"
            )
        no_sev = d[d["severity_check"].isna()]
        if len(no_sev):
            self.add(
                f"**Comparisons without an untreated severity** ({len(no_sev)}, in "
                f"{no_sev['trial_id'].nunique()} trials): {', '.join(sorted(no_sev['trial_id'].unique()))}"
                + self.severity_gap_note()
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
                f"{unknown['trial_id'].nunique()} trials): {', '.join(sorted(unknown['trial_id'].unique()))}.\n"
            )
        self.extremes()
        p = D.problems(self.crop)
        open_ = p[p["status"] != "resolved"]
        self.add(
            "**Known problems** in the data and the original analyses, from the trial-data project's list "
            "(`trial-data/problems.md`, where each is described with what was done; the questions for the "
            f"trial teams are in `trial-data/questions.md`). {len(open_)} not resolved"
            + (f", {len(p) - len(open_)} resolved and not shown" if len(p) > len(open_) else "")
            + ":\n",
            table(
                ["ID", "Problem", "Kind", "Status", "Questions"],
                [[r.id, r.problem, r.kind, r.status, r.questions] for r in open_.itertuples()],
                "lllll",
            ),
        )

    def extremes(self, n: int = 6) -> None:
        d = self.d.dropna(subset=["benefit_pct"])
        ex = pd.concat([d.nsmallest(n, "benefit_pct"), d.nlargest(n, "benefit_pct")])
        digits = 2 if self.crop == "alfalfa" else 1
        cut = self.crop == "alfalfa"
        rows = [
            [
                r.trial_id,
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
                    f"Untreated ({self.c.yield_unit})",
                    f"Treated ({self.c.yield_unit})",
                    "Benefit (%)",
                    "Sampling interval (% points)",
                ],
                rows,
                "l" + ("r" if cut else "") + "lrrrr",
            ),
        )

    def trial_list(self) -> None:
        d, t = self.d, self.trials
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
                tid,
                r.year,
                r.state,
                "means" if r.data_level == "means" else "plots",
                r.checks,
                r.comparisons,
                num(r.plots) if pd.notna(r.plots) else "–",
                num(r.yld, digits),
                num(r.sev),
                num(r.med),
            ]
            for tid, r in t.sort_values(["year", "state"]).iterrows()
        ]
        self.add(
            "## Trial list\n",
            "Untreated yield and severity are means over the trial's checks; the benefit is the median over "
            "its comparisons.\n",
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
                    f"Untreated yield ({self.c.yield_unit})",
                    "Untreated severity",
                    "Median benefit (%)",
                ],
                rows,
                "lrlrrrrrrr",
            ),
            ":::\n",
        )

    # ── crop-specific words ──

    def yield_words(self) -> str:
        return {
            "corn": "grain yield in bu/A",
            "soybean": "grain yield in bu/A",
            "alfalfa": "dry matter yield per cut in T/A",
        }[self.crop]

    def group_words(self) -> str:
        return {
            "corn": "by product, rates and timings together",
            "soybean": "by product and the growth stage of each application, rates together",
            "alfalfa": "by the fungicide applied before the cut, rates together",
        }[self.crop]

    def severity_gap_note(self) -> str:
        return {
            "corn": " (no foliar disease rating in the data)",
            "soybean": " (no white mold rating in the data)",
            "alfalfa": " (cuts without a defoliation rating)",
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
            ("alfalfa", "intro"): (
                "All trials are in Wisconsin. A comparison is one cut: the yield of the treated plots at "
                "that cut against the untreated plots', and the program is the fungicide applied before it. "
                "Insecticides are treated as absent: an insecticide-only treatment counts as untreated, and "
                "a fungicide with an insecticide as the fungicide alone.\n"
            ),
            ("soybean", "response"): (
                "White mold trials often have low untreated yields, where a few bushels make a large "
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
    (src / "_provenance.md").write_text(provenance(chapters))
    for crop, slug in CHAPTERS.items():  # chapters not built this time: a placeholder, so the book renders
        if crop not in crops:
            (src / f"{slug}.qmd").write_text(f"# {D.SYSTEMS[crop].title}\n\nNot built this time.\n")
    if render:
        subprocess.run(["quarto", "render", str(src), "--quiet"], check=True)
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
