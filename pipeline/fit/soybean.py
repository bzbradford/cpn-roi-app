"""Soybean (white mold) fit: published programs, the yield mixed model, θ, checks, sensitivity, parity.

    uv run python -m pipeline.fit.soybean

Reads the ingested table (`pipeline.ingest.load("soybean")`) and, for what the table does not carry, the
export it came from (pipeline/data/soybean-white-mold/: per-application notes, the original treatment
labels, plot notes, label rates). Writes pipeline/build/soybean/fit.json, report.md and fit_rows.csv.

Programs (docs/decisions.md D14): products × growth stage per application, rates within the label pooled.

- **Stages.** V5 and V4/V5 are one stage (V4/V5). An application without a growth stage enters only where
  the source names its timing: "timed by Sporecaster" (the white mold risk advisory) is its own stage,
  `Sporecaster`; "timing as written: AfterPlanting" is `after planting`. Other unknown stages ("SC or R3",
  "V2 + V4", none recorded) are left out.
- **Methods.** Drop-nozzle and 360 Undercover sprays are left out (D14). Seed treatments (Heads Up),
  in-furrow and banded applications are programs like any other, with the method in the name.
- **Rates.** Each product's rate is checked against its soybean label range (label-rates.csv; oz → lb and
  fl oz → pt converted): a treatment with any rate outside the range (with 1% tolerance for rounding) is left out. Rates not recorded, or
  in units the label range can't be compared with, are kept and counted.
- **Products.** Adjuvants (surfactants, crop oil) are dropped from the name: they pool with the product
  alone. Code names that are registered products (DI13: USF0728 = Delaro, F9654-1 = Lucento) keep the
  code name until a trial team confirms the pooling (S6). fluazinam (Omega 500F or Lektivar) is
  `fluazinam (Omega/Lektivar)` (S5).
- **Rows.** Rows without a white mold index (in either the treatment or its check) or a yield are left
  out; so are the 2022 IA Marcus treatments whose plots all say 'Cobra not applied' (S9).

Model (D16): the form `study` chooses (D16 step 2, revisited 2026-12-12: `response.RULE`, calibration by
pressure class first): the linear form b0 + b1 · disease_diff, intercept and its uncertainty kept (the form
through the origin, published before, is eligible only if it beats the linear form clearly). In the
meta-analytic model (`pipeline.fit.meta`): each row's known sampling covariance from its trial unit's
moderated MSE and plot counts at the unit's mean yield, rows of one unit sharing the check's error; program
random intercept and slope (unstructured G; at the boundary, diagonal), the design's random intercepts
(`prepare.random_groups`, D22) and residual heterogeneity by REML. The sensitivity fits use the linear form. D14's mixed model on unweighted rows is
kept as an alternative (fit.json `model.alternatives`, the Sensitivity section). DIX is 0–100, so
`disease_diff` is (check − treated) DIX / 100 and the app's benefit is b0 + b1 · (1 − θ) · DIX / 100.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit import checks, prepare, report, response, yield_model
from pipeline.fit import published as pm
from pipeline.fit.lmm import LmmFit
from pipeline.fit.prepare import Skip
from pipeline.fit.theta import ThetaFit, fit_theta

CROP = "soybean"
SYSTEM = "soybean-white-mold"
ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "pipeline" / "legacy" / "params" / "soybean.json"  # the legacy app's (pipeline.import_legacy)
# The legacy analysis dataset (gitignored reference, read-only); parity only, skipped when absent.
LEGACY_CSV = (
    ROOT / "tmp/meta-analysis-soybean-white-mold/manuscript/meta-analysis/Dataset/soybean_250401_clean.csv"
)

LEFT_OUT_METHODS = {"drop nozzle", "360 Undercover"}  # D14
# D16 step 2: pressure classes on non-treated DIX (Q6, provisional). The about-soybean bands (low 0–20,
# moderate 21–40, high 41–60) split at 20 and 40; the data have 12 trials below DIX 5 and 2 above 40 (both
# 2022–23 Michigan, beyond the D15 cap), so: none or trace below 5, low 5–20, moderate or high from 20.
CLASS_CUTS = [5.0, 20.0]
CLASS_LABELS = ["None or trace (DIX under 5)", "Low (DIX 5–20)", "Moderate or high (DIX 20 or more)"]
PLAIN_METHODS = {"", "ground", "aerial", "foliar", "chemigation"}  # broadcast sprays: not in the name
STAGE_ALIASES = {"V5": "V4/V5"}  # D14
NOTE_STAGES = {  # an unknown stage the source settles, by its application note
    "timed by Sporecaster": "Sporecaster",
    "timing as written: AfterPlanting": "after planting",
}
CODE_NAMES = {"USF0728": "Delaro", "F9654-1": "Lucento"}  # DI13, unconfirmed (S6): kept apart
SHORT_NAMES = {"fluazinam (Omega 500F or Lektivar)": "fluazinam (Omega/Lektivar)"}
UNIT_TO_LABEL = {("oz/A", "lb/A"): 1 / 16, ("fl oz/A", "pt/A"): 1 / 16}
NOT_APPLIED = "not applied"  # plot note (S9)
# D37 (2026-12-17): the log response ratio, adopted under D35's rules (`validate.py --compare-scales`): every
# fit row's `yield_benefit` is ln(treated / check), the proportional benefit kept as `benefit_proportion`
# (`prepare.on_scale`, after the negative-control screen); the parameter file's `form.scale`.
SCALE = "log"
RESPONSE = (
    "yield_benefit = ln(treated / check yield), the log response ratio (D37); benefit_proportion = "
    "(treated − check) / check beside it"
)
Z95 = checks.Z95


# ── annotation from the export ──


def _rate_status(product: str, rate: str, unit: str, labels: pd.DataFrame) -> tuple[str, str]:
    """('on', '') | ('off', why) | ('unknown', why) | ('unchecked', why) for one product's rate."""
    if product not in labels.index:
        return "unchecked", f"{product}: no soybean label range"
    lab = labels.loc[product]
    try:
        r = float(rate)
    except ValueError:
        return "unknown", f"{product}: rate not recorded"
    lo, hi, lunit = lab["rate_min"], lab["rate_max"], lab["rate_unit"]
    factor = 1.0 if unit == lunit else UNIT_TO_LABEL.get((unit, lunit))
    try:
        lo, hi = float(lo), float(hi)
    except ValueError:
        factor = None
    if factor is None:
        return "unchecked", f"{product}: {rate} {unit or '(no unit)'} vs label {lo}–{hi} {lunit}"
    v = r * factor
    if v < lo * 0.99 or v > hi * 1.01:
        return "off", f"{product} {rate} {unit} (label {lo:g}–{hi:g} {lunit})"
    return "on", ""


def annotate(df: pd.DataFrame, export: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Adds to the ingested rows what the classification needs from the export: `app_notes` (each
    application's notes, ' fb '-joined), `rate_status` (worst over the products: off > unknown >
    unchecked > on), `rate_note`, `code_names` (DI13 codes in the original label, ';'-joined) and
    `not_applied` (every plot of the treatment noted as not applied)."""
    tr = export["treatments"].fillna("").astype(str)
    labels = export["label-rates"]
    labels = labels[labels["crop"] == "soybean"].set_index("product")
    adjuvants = set(export["products"].query("type == 'adjuvant'")["product"])
    plots = export["plots"].fillna("").astype(str)

    out = {}
    order = {"off": 3, "unknown": 2, "unchecked": 1, "on": 0}
    for (trial, trt), g in tr.groupby(["trial_id", "trt"], sort=False):
        g = g[g["product"] != "Nontreated"]
        notes = (
            g.assign(app=pd.to_numeric(g["application"], errors="coerce"))
            .groupby("app", sort=True)["notes"]
            .agg(lambda s: "; ".join(sorted({x for x in s if x})))
            .tolist()
        )
        statuses = [
            _rate_status(p, r, u, labels)
            for p, r, u in zip(g["product"], g["rate"], g["rate_unit"], strict=True)
            if p not in adjuvants
        ]
        worst = max(statuses, key=lambda s: order[s[0]], default=("on", ""))
        label = " ".join(g["trt_label"].unique())
        out[(trial, trt)] = {
            "app_notes": " fb ".join(notes),
            "rate_status": worst[0],
            "rate_note": "; ".join(s[1] for s in statuses if s[0] == worst[0] and s[1]),
            "code_names": ";".join(c for c in CODE_NAMES if c in label),
        }
    pn = plots.assign(na=plots["notes"].str.contains(NOT_APPLIED, case=False, regex=False))
    pn = pn[pn["excluded"].str.strip() == ""]
    not_applied = pn.groupby(["trial_id", "trt"])["na"].all()

    ann = pd.DataFrame.from_dict(out, orient="index")
    ann.index = pd.MultiIndex.from_tuples(ann.index, names=["trial_id", "trt"])
    keys = pd.MultiIndex.from_frame(df[["trial_id", "trt"]].astype(str))
    a = ann.reindex(keys)
    return df.assign(
        app_notes=a["app_notes"].fillna("").to_numpy(),
        rate_status=a["rate_status"].fillna("on").to_numpy(),
        rate_note=a["rate_note"].fillna("").to_numpy(),
        code_names=a["code_names"].fillna("").to_numpy(),
        not_applied=not_applied.reindex(keys).fillna(False).astype(bool).to_numpy(),
        adjuvants=";".join(sorted(adjuvants)),
    )


# ── classification ──


def _split_stage(timing: str) -> tuple[str, str]:
    """'R3 [360 Undercover]' → ('R3', '360 Undercover')."""
    m = re.fullmatch(r"\s*(.*?)\s*(?:\[(.*)\])?\s*", timing)
    return (m.group(1), m.group(2) or "") if m else (timing.strip(), "")


def _products(app: str, adjuvants: set[str], codes: list[str]) -> str:
    parts = [p.strip() for p in app.split(" + ")]
    named = []
    for p in parts:
        if p in adjuvants:
            continue
        for code in codes:
            if CODE_NAMES[code] == p:
                p = code
        named.append(SHORT_NAMES.get(p, p))
    return " + ".join(named)


def classify(row: pd.Series) -> str | Skip:
    """The published program a row belongs to, or why it is left out (module docstring; D14)."""
    if pd.isna(row["yield_treated"]) or pd.isna(row["yield_check"]):
        return Skip("no yield")
    if pd.isna(row["severity_treated"]) or pd.isna(row["severity_check"]):
        return Skip("no white mold index in the trial (or for this treatment)")
    if row.get("not_applied", False):
        return Skip("treatment not applied as labelled ('Cobra not applied', S9)")
    timings = str(row["timing"]).split(" fb ")
    products = str(row["products"]).split(" fb ")
    methods = str(row["methods"] if pd.notna(row["methods"]) else "").split(" fb ")
    notes = str(row.get("app_notes", "") or "").split(" fb ")
    if len(products) != len(timings):
        return Skip("products and timings do not line up")
    methods += [""] * (len(timings) - len(methods))
    notes += [""] * (len(timings) - len(notes))
    stages, kinds = [], []
    for t, m, note in zip(timings, methods, notes, strict=True):
        stage, bracket = _split_stage(t)
        method = (bracket or m).strip()
        if method in LEFT_OUT_METHODS:
            return Skip("drop-nozzle or 360 Undercover spray (D14)")
        if stage == "?":
            settled = [v for k, v in NOTE_STAGES.items() if k in note]
            if not settled:
                return Skip(f"growth stage not recorded or not a stage ({note or 'no note'})")
            stage = settled[0]
        stages.append(STAGE_ALIASES.get(stage, stage))
        kinds.append("" if method in PLAIN_METHODS else method)
    if row.get("rate_status") == "off":
        return Skip("rate outside the soybean label range")
    adjuvants = set(filter(None, str(row.get("adjuvants", "") or "").split(";")))
    codes = list(filter(None, str(row.get("code_names", "") or "").split(";")))
    names = [_products(p, adjuvants, codes) for p in products]
    if not all(names):
        return Skip("adjuvant only")
    apps = [s + (f" ({k})" if k else "") for s, k in zip(stages, kinds, strict=True)]
    if len(set(names)) == 1:
        return f"{names[0]} @ {' fb '.join(apps)}"
    return " fb ".join(f"{n} @ {a}" for n, a in zip(names, apps, strict=True))


# ── the model's design ──


design_frame = yield_model.design_frame
make_design = yield_model.make_design
ols = yield_model.ols
within_trial_slopes = yield_model.within_trial_slopes
_ci = yield_model.ci
_f = yield_model.fmt


def _fit(
    rows: pd.DataFrame,
    cov: str = "unstructured",
    trial: bool = True,
    extra=None,
    model="meta",
    sampling=None,
    design: pd.DataFrame | None = None,
):
    X = design_frame(rows) if design is None else design
    if extra is not None:
        X = X.assign(**extra)
    return yield_model.fit(
        rows,
        X,
        ["intercept", "disease_diff"],
        prepare.random_groups(rows) if trial else None,
        cov,
        model,
        sampling,
    )


def _choose(
    rows: pd.DataFrame, model: str, notes: list[str] | None = None, design: pd.DataFrame | None = None
) -> tuple[LmmFit, str, LmmFit, LmmFit]:
    """Unstructured G, or diagonal when the unstructured fit is at the boundary or did not converge
    (`design`: the form's columns, default the linear form)."""
    un = _fit(rows, "unstructured", model=model, design=design)
    diag = _fit(rows, "diagonal", model=model, design=design)
    why = [w for w in yield_model.boundary(un) if w.startswith("program")]
    if why or not un.converged:
        if notes is not None:
            notes.append(
                f"Unstructured program covariance at the boundary ({'; '.join(why) or 'did not converge'}): "
                "published with a diagonal G (both reported)."
            )
        return diag, "diagonal", un, diag
    return un, "unstructured", un, diag


_beta_row = yield_model.beta_row


def fit_origin(rows: pd.DataFrame, sampling=None) -> LmmFit:
    """The published form (D16 step 2): b1 · disease_diff, program deviations on the slope, the design's
    groupings (`prepare.random_groups`), residual heterogeneity; returned with the intercept as an exact 0
    (`response.zero_terms`), so it reads as the linear form."""
    f = yield_model.fit(
        rows, design_frame(rows)[["disease_diff"]], ["disease_diff"], prepare.random_groups(rows), "diagonal",
        sampling=sampling,
    )  # fmt: skip
    return response.zero_terms(f, ["intercept"])


# Constant grids, stated before the fits (2026-12-12, the admissibility rule; as corn's)
SATURATIONS = (0.1, 0.2, 0.3, 0.5, 1.0, 2.0)  # disease difference (DIX / 100) where tanh levels off
LEVEL_KS = (1.0, 2.5, 5.0, 10.0, 20.0, 40.0)  # DIX of a smooth severity level's bend
DAMAGE_KS = (2.5, 5.0, 10.0, 20.0, 50.0, 100.0)  # DIX of the log damage scale's bend
RANGES = {"severity": (0.0, 40.0)}  # the published input range (params/soybean.json: capped at DIX 40, D15)
DEFAULTS = {"severity": 40.0, "yield": 40.0, "price": 12.0, "application_cost": 10.0}


def study(rows: pd.DataFrame, theta: pd.Series) -> response.Study:
    """Weights, the response form with its realism and calibration, moderators and pressure classes (D16
    step 2, revisited twice on 2026-12-12; `response.study`, `response.RULE`)."""
    S = prepare.benefit_sampling_cov(rows, variance="moderated")
    api = yield_model.api(theta)
    spec = response.realism_spec(rows, theta, RANGES, DEFAULTS)
    cl = response.pressure_classes(rows, CLASS_CUTS, CLASS_LABELS)
    reps = dict(zip(cl.labels, cl.representative, strict=True))
    notes = []
    _, cls, merged = response.monotone_step(rows, CLASS_CUTS, S)
    notes += [f"monotone step from {CLASS_CUTS}: {n}" for n in merged]
    pos = rows.loc[rows["disease_diff"] > 0, "disease_diff"]
    knots = np.round(np.quantile(pos, [0.5, 0.75, 0.9, 0.95, 0.99]), 3)
    prof = response.profile_knot(rows, knots, S)
    knot = float(prof.loc[prof["ml"].idxmin(), "knot"])
    notes.append(
        "hinge knot (inadmissible, a reference) by ML profile over "
        + ", ".join(f"{k:g} ({m:.1f})" for k, m in zip(prof["knot"], prof["ml"], strict=True))
        + f": {knot:g}"
    )
    smooth, snotes = response.smooth_forms(rows, S, spec, api, reps, SATURATIONS, LEVEL_KS, DAMAGE_KS, " DIX")
    notes += snotes
    forms = {
        "linear in disease_diff": (response.linear_form(), 0),
        "through the origin": (response.origin_form(), 0),
        **smooth,
        f"hinge: levels off at disease_diff {knot:g}": (response.hinge_form(knot), 1),
        f"step at DIX {', '.join(f'{c:g}' for c in cls)} (monotone)": (response.step_form(cls), 0),
        f"step at DIX {', '.join(f'{c:g}' for c in cls)} + disease_diff": (
            response.step_form(cls, plus="disease_diff"), 0),
    }  # fmt: skip
    ind = response.indicators
    ly = np.log(prepare.unit_mean_yield(rows) / 60.0)
    tests = {  # the tiered rule (D35): state partially pooled, at the site level's arbiter
        "state (intercept)": response.pooled(rows, "state", level="state"),
        "yield level (log of the unit's mean yield / 60 bu/A)": response.Test(
            {"log_yield": ly}, build=lambda r: {"log_yield": r["log_yield_level"].to_numpy(float)},
            values={"log_yield_level": ly}),
        "year (intercept, reported only)": response.Test(
            ind(rows["year"].astype(int).astype(str), "2017", "year: "), kind="reported", askable=False),
    }  # fmt: skip
    st = response.study(
        rows,
        forms,
        "linear in disease_diff",
        tests,
        CLASS_CUTS,
        CLASS_LABELS,
        api,
        spec=spec,
        econ=response.published_econ(CROP),
        scale=SCALE,
    )
    trial_sev = rows.groupby("trial_id")["severity_check"].transform("mean")
    st.leverage = response.leverage(
        rows, st.forms_by_name[st.chosen], st.form_fits[st.chosen],
        {"trials over DIX 40": (trial_sev > 40).to_numpy(), "trials over DIX 20": (trial_sev > 20).to_numpy()},
        {f"DIX {s:g}": s for s in (1, 12, 31.6, 40)},
    )  # fmt: skip
    st.notes = notes + st.notes
    return st


# ── parity helpers ──

LEGACY_APP = {  # the legacy parameters' name → published name here
    "Cobra @ R1": "Cobra @ R1",
    "Cobra @ V4/V5": "Cobra @ V4/V5",
    "Delaro Complete @ R3": "Delaro Complete @ R3",
    "Endura @ R1 fb R3": "Endura @ R1 fb R3",
    "Endura @ R3": "Endura @ R3",
    "Miravis Neo @ R3": "Miravis Neo @ R3",
    "Omega @ R1 fb Miravis Neo @ R3": "fluazinam (Omega/Lektivar) @ R1 fb Miravis Neo @ R3",
    "Omega @ R3": "fluazinam (Omega/Lektivar) @ R3",
}
# The June 2025 economic notebook's selection for its pooled OLS (n = 80): the programs it fitted θ for,
# after its relabelling (which merged the Cobra V4/V5 fb Domark R3, Oxidate 5.0 and Phostrol + Topsin rows).
LEGACY_OLS_PROGRAMS = [
    "Cobra-R1", "Cobra-V4/V5", "Cobra-V4/V5-Domark-R3", "Delaro Complete-R3", "Endura-R1-Endura-R3",
    "Endura-R3", "Endura-Sporecaster", "Miravis Neo-R3", "Lektivar/Omega-R1-Miravis Neo-R3",
    "Lektivar/Omega-R3", "Oxidate 2.0-R1-Oxidate 2.0-R3", "Oxidate 5.0-R1-Oxidate 5.0-R3-Oxidate 5.0-R4",
    "Phostrol + Topsin-R3",
]  # fmt: skip


def legacy_ols(path: Path = LEGACY_CSV) -> dict | None:
    """The notebook's pooled OLS on the legacy analysis dataset, reproduced (None without the file)."""
    if not path.is_file():
        return None
    d = pd.read_csv(path)
    d = d[d["program"].isin(LEGACY_OLS_PROGRAMS)]
    yb = d["yield_bu_ac_effect_size"] / d["yield_bu_ac_control"]
    dd = -d["disease_index_effect_size"] / 100
    ok = yb.notna() & dd.notna()
    res = ols(np.column_stack([np.ones(ok.sum()), dd[ok]]), yb[ok])
    res["environments"] = int(d.loc[ok, "environment"].nunique())
    res["environments_without_dix"] = sorted(d.loc[~ok, "location_id"].unique().tolist())
    return res


def legacy_beta_theta(rows: pd.DataFrame, by: str = "published", min_rows: int = 6) -> pd.DataFrame:
    """The legacy θ: per program, a beta likelihood for treated DIX with mean θ·check and SD τ·check
    (proportions), fitted as the June 2025 notebook did (Nelder–Mead from its starting values, programs
    with more than 5 rows). Rows need 0 < treated, check < 100 (the likelihood fails at 0)."""
    from scipy.optimize import minimize
    from scipy.special import betaln

    out = []
    for p, g in rows.groupby(by):
        g = g[(g["severity_check"] > 0) & (g["severity_treated"] > 0) & (g["severity_treated"] < 100)]
        if len(g) < min_rows:
            continue
        x, y = g["severity_check"].to_numpy() / 100, g["severity_treated"].to_numpy() / 100

        def nll(par, x=x, y=y):
            th, tau = par
            mu = np.clip(th * x, 1e-3, 1 - 1e-3)
            s2 = np.maximum((tau * x) ** 2, 1e-6)
            tmp = np.maximum(mu * (1 - mu) / s2 - 1, 1e-2)
            a, b = mu * tmp, (1 - mu) * tmp
            ll = np.sum((a - 1) * np.log(y) + (b - 1) * np.log(1 - y) - betaln(a, b))
            return -ll if np.isfinite(ll) else 1e8

        x0 = [y.mean() / x.mean(), y.std() / x.std() if x.std() > 0 else 0.2]
        r = minimize(nll, x0, method="Nelder-Mead", bounds=[(1e-3, 10), (1e-3, 10)])
        out.append(
            {"program": p, "rows": len(g), "theta_beta": r.x[0], "tau_beta": r.x[1], "ok": bool(r.success)}
        )
    return pd.DataFrame(out).set_index("program") if out else pd.DataFrame()


# ── the fit ──


NEGATIVE_REASON = (
    "negative-control screen: the trial's additive or nutrient treatments differ from its check by more "
    "than 3 SE (prepare.NEGATIVE_RULE, DI38)"
)
HEAVY = 20.0  # DIX: the moderate-or-high class, where white mold costs yield
PROGRAM_MIN_HEAVY = 5
PROGRAM_RULE = (
    "a soybean program is published only if at least 5 of its trials (D14's minimum) had white mold at DIX "
    "20 or more in the non-treated check (the moderate-or-high class, by the trial's mean non-treated DIX): in the "
    "API a soybean program differs from the others only through its yield response under white mold, which "
    "only those trials measure; the other programs stay in the fit (they inform the common response) but are "
    "not published. Set on 2026-12-12 (D21), after seeing review B's heavy-mold trial counts for five "
    "programs (Cobra @ R1 4, Miravis Neo @ R3 5, Cobra @ V4/V5 7, Endura @ R1 fb R3 9, Endura @ R2 2): "
    "D14's minimum, chosen for consistency rather than tuned (recorded as set after partial sight)."
)
# Programs that meet the rule and still aren't published, with why (D43, the maintainer, 2026-12-23, after
# seeing their results). By name, not by a rule: Miravis Neo @ R3 left as much white mold as the second (and
# both gained yield in all 5 trials). Heads Up's label does claim white mold, as a seed treatment.
_HEADS_UP = (
    "its trials show no control of white mold: at DIX 20 or more (5 trials) the treated plots had DIX 49.6 "
    "against 49.0 non-treated and gained 0.5 bu/acre, losing yield in 3 of the 5, but pooling lent it 8% control "
    "and the common response, so it was served as paying (D43)"
)
NOT_PUBLISHED = {
    "Heads Up @ planting (seed treatment)": _HEADS_UP,
    "Heads Up @ planting (seed treatment) fb Domark @ R3": (
        "with Heads Up; the pair cut white mold by about 5% in its 5 trials at DIX 20 or more (DIX 46.4 against "
        "49.0) (D43)"
    ),
}


def negative_controls(df: pd.DataFrame | None = None, export: dict | None = None) -> pd.DataFrame:
    """The negative-control screen (`prepare.NEGATIVE_RULE`, D21) over every ingested treatment."""
    df = ingest.load(CROP) if df is None else df
    export = ingest.read_export(SYSTEM)[0] if export is None else export
    types = dict(zip(export["products"]["product"], export["products"]["type"], strict=True))
    return prepare.negative_controls(df, types)


# The 2009–2016 white mold trials (trial-data DI53) are in the export, so the trial summaries show them;
# they stay out of the fit (D34; revisit with trial-data S15): the fit starts at FIRST_YEAR.
FIRST_YEAR = 2017
EARLY_REASON = "2009–2016 trial: not in the fit until it is decided whether those trials enter it (DI53)"


def load_rows() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(kept rows with `published`, left-out counts by reason); trials the negative-control screen flags are
    left out whole (D21), and trials before `FIRST_YEAR`."""
    df = ingest.load(CROP)
    export, _ = ingest.read_export(SYSTEM)
    nc = negative_controls(df, export)
    flagged = set(nc.loc[nc["flagged"], "trial_id"])

    def classify_screened(row: pd.Series) -> str | Skip:
        if int(row["year"]) < FIRST_YEAR:
            return Skip(EARLY_REASON)
        return Skip(NEGATIVE_REASON) if row["trial_id"] in flagged else classify(row)

    return prepare.assign(annotate(df, export), classify_screened)


def heavy_trials(rows: pd.DataFrame) -> pd.Series:
    """Per program, its trials with a mean non-treated DIX of `HEAVY` or more (`PROGRAM_RULE`)."""
    sev = rows.groupby("trial_id")["severity_check"].transform("mean")
    return (
        rows[sev >= HEAVY]
        .groupby("published")["trial_id"]
        .nunique()
        .reindex(sorted(rows["published"].unique()), fill_value=0)
    )


def spec(form: response.Form, scale: str = SCALE) -> pm.Spec:
    """Soybean's frozen rules for `pm.fit` (as corn's: θ from the rows, the API's covariate, `form`,
    program deviations on its random terms, diagonal G, the pressure classes, the rows' response `scale`)."""
    fb = yield_model.form_block(form, "DIX", "")
    return pm.Spec(
        CROP, lambda r: {"severity": fit_theta(r, program="published")}, yield_model.api_covariates,
        form.columns, yield_model.api_frame, list(form.random), fb["terms"], CLASS_CUTS, CLASS_LABELS,
        zero=fb["fixed_at_zero"], form=form, form_spec=response.form_spec(form), scale=scale,
    )  # fmt: skip


def fit_rows(scale: str = SCALE) -> pd.DataFrame:
    """The fit's rows: D14's published programs, the screen applied (observed severities as recorded), the
    response on `scale` (`prepare.on_scale`)."""
    kept, _ = load_rows()
    kept = prepare.responses(kept)
    data = prepare.describe(kept, inputs=("severity_check", "yield_check", "disease_diff", "yield_benefit"))
    rows = kept[kept["published"].isin(list(data.index[data["publish"]]))].reset_index(drop=True)
    return prepare.on_scale(rows, scale)


def published_model(
    rows: pd.DataFrame | None = None,
    form_spec: dict | None = None,
    gradients: bool = True,
    scale: str = SCALE,
) -> pm.Published:
    """The published model on `rows` (default every fit row, on `scale`), in fit.json's form unless given.
    `scale`: the response scale `rows` are on."""
    if form_spec is None:
        fj = json.loads((ROOT / "pipeline" / "build" / CROP / "fit.json").read_text())
        form_spec = fj["model"]["form"]["spec"]
    rows = fit_rows(scale) if rows is None else rows
    return pm.fit(spec(response.form_from_spec(form_spec), scale), rows, gradients=gradients)


def program_table(fit: LmmFit, theta: ThetaFit, data: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for p in fit.programs:
        b, c = fit.coefficients.loc[p], fit.coefficient_cov[p]
        se0, se1 = np.sqrt(c.loc["intercept", "intercept"]), np.sqrt(c.loc["disease_diff", "disease_diff"])
        th = theta.table.loc[p]
        rows.append(
            {
                "program": p,
                "trials": int(data.loc[p, "trials"]),
                "thin": bool(data.loc[p, "thin"]),
                "b0 [95%]": _ci(b["intercept"], se0) if se0 > 0 else "0 (fixed)",
                "b1 [95%]": _ci(b["disease_diff"], se1),
                "corr(b0,b1)": c.loc["intercept", "disease_diff"] / (se0 * se1) if se0 > 0 else np.nan,
                "theta [95%]": (
                    f"{th['theta']:.3f} [{np.exp(th['log_theta'] - Z95 * th['log_se']):.3f}, "
                    f"{np.exp(th['log_theta'] + Z95 * th['log_se']):.3f}]"
                ),
                "theta_raw": th["theta_raw"],
                "theta_rows": int(th["rows"]),
            }
        )
    return pd.DataFrame(rows)


def benefit_at(fit: LmmFit, theta: pd.Series, severities=(15, 30, 60), form=None) -> pd.DataFrame:
    design = make_design(theta, form, fit.fixed)
    out = []
    for p in fit.programs:
        r = {"program": p}
        for s in severities:
            m, se = fit.predict(p, design(p, {"severity": s}))
            r[f"DIX {s}"] = _ci(m[0], se[0])
        out.append(r)
    return pd.DataFrame(out)


def run() -> Path:
    notes: list[str] = []
    kept, left = load_rows()
    kept = prepare.responses(kept)
    inputs = ("severity_check", "yield_check", "disease_diff", "yield_benefit")
    data = prepare.describe(kept, inputs=inputs)
    published = list(data.index[data["publish"]])
    # the response on the crop's scale (D37), the proportional benefit kept as `benefit_proportion`
    rows = prepare.on_scale(kept[kept["published"].isin(published)].reset_index(drop=True), SCALE)
    members = {p: sorted(g["program"].unique()) for p, g in kept.groupby("published")}

    th = fit_theta(rows, program="published")
    theta = th.table["theta"]
    nc = negative_controls()
    # D21 fix 1: every row at the covariate the API evaluates, (1 − θ_p) · DIX (observed kept as *_obs)
    rows = yield_model.api_covariates(rows, theta)

    # the yield model (D16) in the form the revisited D16 step 2 chooses (`study`); the published model
    # (D21, `pm.fit`: diagonal G, heterogeneity a function of DIX, θ's uncertainty carried); the
    # linear form's unstructured and diagonal fits and D14's unweighted fit beside it
    st = study(rows, theta)
    form = st.forms_by_name[st.chosen]
    form_d = yield_model.form_block(form, "DIX (0–100, non-treated)", response.RULE, SCALE)
    lin, cov, fit_un, fit_diag = _choose(rows, "meta", notes)
    if yield_model.boundary(lin):
        notes.append(f"Linear form at a boundary: {'; '.join(yield_model.boundary(lin))}.")
    pub = pm.fit(spec(form, SCALE), rows)
    cov = "diagonal"
    fit = response.zero_terms(pub.fit, ["intercept"]) if form.kind == "origin" else pub.fit
    heavy = heavy_trials(rows)
    for p in data.index:
        if bool(data.loc[p, "publish"]) and heavy.get(p, 0) < PROGRAM_MIN_HEAVY:
            data.loc[p, "publish"] = False
            notes.append(
                f"{p}: {int(heavy.get(p, 0))} trials at DIX {HEAVY:g} or more (under {PROGRAM_MIN_HEAVY}): in the "
                "fit, not published (PROGRAM_RULE)."
            )
    too_few = [p for p in heavy.index if heavy[p] < PROGRAM_MIN_HEAVY]
    if missing := sorted(set(NOT_PUBLISHED) - set(heavy.index)):
        raise ValueError(f"NOT_PUBLISHED names programs not in the fit: {missing}")
    for p, why in NOT_PUBLISHED.items():
        data.loc[p, "publish"] = False
        notes.append(f"{p}: in the fit, not published: {why}.")
    data["heavy_trials"] = heavy.reindex(data.index).fillna(0).astype(int)
    d14, cov14, _, _ = _choose(rows, "lmm")
    design = make_design(theta, form, fit.fixed)
    cal = response.calibration(
        fit,
        rows,
        response.Api(yield_model.api_rows(theta)).design(form, rows),
        CLASS_CUTS,
        CLASS_LABELS,
        floor=response.crop_calibration_floor(CROP),
        scale=SCALE,
    )

    # checks
    params = json.loads(PARAMS.read_text())
    defaults = {"severity": float(params["inputs"]["severity"]["default"])}
    sev_max = float(rows["severity_check"].max())
    grid = {"severity": np.round(np.linspace(0, sev_max, 23), 2)}
    sw = checks.sweep(fit, design, grid, defaults)
    sg = checks.signs(fit, {"disease_diff": 1})
    flagged = sg[sg["against_common"] | sg["against_expected"]]
    lo = checks.losses(sw)
    rk = checks.ranks(sw)

    # sensitivity
    fit_ivw = _fit(rows, cov14, model="lmm_ivw")
    fit_pooled = _fit(rows, cov, sampling=prepare.benefit_sampling_cov(rows, pooled=True))
    fit_notrial = _fit(rows, cov, trial=False)
    rows_m = rows.assign(trial_mean_dd=rows.groupby("trial_id")["disease_diff"].transform("mean"))
    fit_mundlak = _fit(rows_m, cov, extra={"trial_mean_dd": rows_m["trial_mean_dd"].to_numpy()})
    diseased = rows[rows["severity_check"] > 1]
    fit_diseased = _fit(diseased, cov)
    upto40 = rows[rows["severity_check"] <= 40]
    fit_upto40 = _fit(upto40, cov)
    X = design_frame(rows).to_numpy()
    ols_all = ols(X, rows["yield_benefit"])
    ols_dis = ols(design_frame(diseased).to_numpy(), diseased["yield_benefit"])
    leg = legacy_ols()

    sens = pd.DataFrame(
        [
            _beta_row(f"main (D16, {st.chosen}, moderated V0)", fit),
            _beta_row("linear form (b0 + b1 · disease_diff), " + cov + " G", lin),
            _beta_row(
                "through the origin, V0 from each unit's own MSE",
                fit_origin(rows, prepare.benefit_sampling_cov(rows, variance="own")),
            ),
            _beta_row("unstructured G", fit_un),
            _beta_row("diagonal G", fit_diag),
            _beta_row(f"D14: rows unweighted, {cov14} G", d14),
            _beta_row("D14 with inverse-variance weights", fit_ivw),
            _beta_row("sampling variance from the pooled CV", fit_pooled),
            _beta_row("no trial intercept", fit_notrial),
            _beta_row("trials with check DIX > 1 only", fit_diseased),
            _beta_row("trials with check DIX ≤ 40 only", fit_upto40),
        ]
    )
    mund_se = np.sqrt(np.diag(fit_mundlak.cov_beta.to_numpy()))
    within, contrast = fit_mundlak.beta["disease_diff"], fit_mundlak.beta["trial_mean_dd"]
    cvec = np.array([0, 1, 1])
    between_se = float(np.sqrt(cvec @ fit_mundlak.cov_beta.to_numpy() @ cvec))
    bridge = [
        {"step": "legacy dataset, notebook selection, pooled OLS", **(leg or {})},
        {"step": "these rows, trials with check DIX > 1, pooled OLS", **ols_dis},
        {"step": "these rows, all trials, pooled OLS", **ols_all},
        {"step": "+ program random coefficients (no trial intercept)", **_ols_like(fit_notrial)},
        {"step": "+ trial random intercept (D14)", **_ols_like(d14)},
        {"step": "+ known sampling covariance, heterogeneity estimated (D16 step 1)", **_ols_like(lin)},
        {"step": f"{st.chosen} (D16 step 2 revisited, main)", **_ols_like(fit)},
    ]
    bridge_df = pd.DataFrame(bridge)[["step", "n", "b0", "b0_se", "b1", "b1_se"]]
    mundlak = {
        "within_slope": within,
        "within_se": mund_se[1],
        "between_slope": within + contrast,
        "between_se": between_se,
        "difference": contrast,
        "difference_se": mund_se[2],
        "intercept": fit_mundlak.beta["intercept"],
    }
    trial_means = (
        rows.groupby("trial_id")
        .agg(
            check_dix=("severity_check", "first"),
            rows=("trt", "size"),
            mean_disease_diff=("disease_diff", "mean"),
            mean_benefit=("yield_benefit", "mean"),
            trial_effect=("trial_id", lambda s: lin.group_effects["trial"][s.iloc[0]]),
        )
        .sort_values("check_dix")
        .reset_index()
    )
    trial_means["within_slope"] = trial_means["trial_id"].map(within_trial_slopes(rows))

    # parity
    legacy_progs = {p["name"]: p for p in params["programs"]}
    lb = legacy_beta_theta(rows)
    par = []
    for lname, mine in LEGACY_APP.items():
        lp = legacy_progs.get(lname, {})
        r = {"legacy": lname, "published": mine if mine in fit.programs else f"{mine} (not published)"}
        r.update({"legacy b0": lp.get("b0"), "legacy b1": lp.get("b1"), "legacy theta": lp.get("theta")})
        if mine in fit.programs:
            b = fit.coefficients.loc[mine]
            c = fit.coefficient_cov[mine]
            r.update(
                {
                    "b0": b["intercept"],
                    "b0_se": np.sqrt(c.loc["intercept", "intercept"]),
                    "b1": b["disease_diff"],
                    "b1_se": np.sqrt(c.loc["disease_diff", "disease_diff"]),
                    "theta": theta[mine],
                    "theta_raw": th.table.loc[mine, "theta_raw"],
                    "theta_beta (legacy method, these rows)": lb["theta_beta"].get(mine, np.nan)
                    if len(lb)
                    else np.nan,
                }
            )
        par.append(r)
    parity_df = pd.DataFrame(par)
    benefit_cmp = []
    for lname, mine in LEGACY_APP.items():
        lp = legacy_progs[lname]
        for s in (15, 30, 60):
            x = (1 - lp["theta"]) * s / 100
            r = {"program": mine, "DIX": s, "legacy": lp["b0"] + lp["b1"] * x}
            if mine in fit.programs:
                m, se = fit.predict(mine, design(mine, {"severity": s}))
                b_lo, b_hi = m[0] - Z95 * se[0], m[0] + Z95 * se[0]
                if SCALE == "log":  # the median benefit e^η − 1 and its interval (a monotone transform)
                    m, b_lo, b_hi = np.expm1(m), np.expm1(b_lo), np.expm1(b_hi)
                r.update({"refit": m[0], "refit_lo95": b_lo, "refit_hi95": b_hi})
            benefit_cmp.append(r)
    benefit_cmp = pd.DataFrame(benefit_cmp)

    # economics at the app's defaults and presets (legacy default costs), D16 fit and D14
    inp = params["inputs"]
    revenue = inp["yield"]["default"] * inp["price"]["default"]
    costs = {
        mine: legacy_progs[lname]["default_cost"]
        + legacy_progs[lname]["applications"] * inp["application_cost"]["default"]
        for lname, mine in LEGACY_APP.items()
    }
    points = {f"DIX {v:g}": {"severity": float(v)} for v in inp["severity"]["presets"].values()}
    econ = yield_model.economics(fit, design, costs, revenue, points, SCALE)
    econ14 = yield_model.economics(d14, design, costs, revenue, points, SCALE)
    econ = econ.merge(
        econ14[["program", "point", "net", "p_breakeven_field"]].rename(
            columns={"net": "net_d14", "p_breakeven_field": "p_breakeven_field_d14"}
        ),
        on=["program", "point"],
    )

    # pressure classes and observed ranges (D16 step 2)
    preds_full = pm.class_predictions(pub)
    class_econ = pm.class_economics(preds_full, costs, revenue, SCALE)
    preds = preds_full.drop(columns=["node_benefit", "node_sd"])
    diag = pm.diagnostics(pub, costs, revenue)
    plaus = response.plausibility(cal, class_econ, inp["yield"]["default"], revenue)
    econ_inputs = {
        "yield": inp["yield"]["default"], "price": inp["price"]["default"],
        "application_cost": inp["application_cost"]["default"],
        "costs": "the legacy default product cost + passes × application cost",
    }  # fmt: skip
    ranges = response.observed_ranges(rows, {"severity": "severity_check", "yield": "yield_check"})
    reps = dict(zip(st.classes.labels, st.classes.representative, strict=True))
    real = st.spec.check(fit, form, yield_model.api(theta), reps)
    study_model, study_top = report.study_blocks(st, form_d, preds, class_econ, econ_inputs, cal, plaus, real)

    # outputs
    sensitivity = {
        "fits": sens,
        "d14_program_coefficients": yield_model.program_coefs(d14).reset_index(names="program"),
        "bridge": bridge_df,
        "within_between": mundlak,
        "trial_means": trial_means,
        "ivw_program_coefficients": fit_ivw.coefficients.reset_index(names="program"),
    }
    parity = {
        "legacy_params": parity_df,
        "benefit": benefit_cmp,
        "legacy_ols_reproduced": leg,
        "published_fit": {
            "method": "WLS",
            "n": 69,
            "alpha": 0.082,
            "alpha_se": 0.031,
            "beta": 0.559,
            "beta_se": 0.216,
        },
        "legacy_beta_theta": lb,
        "economics_at_presets": econ,
    }
    checks_out = {"signs_flagged": flagged, "signs": sg, "losses": lo, "ranks": rk, "sweep": sw}
    excluded = left.reset_index()
    fj = report.payload(
        CROP, RESPONSE, fit, cov, th, data, members, excluded, checks_out, sensitivity, parity, notes,
        model_extra={"covariance_choice": cov, **study_model},
        program_extra={p: {"observed_ranges": ranges.get(p)} for p in fit.programs},
        extra=study_top,
        alternatives={
            f"meta, linear form, {cov} G": lin,
            "meta, unstructured G": fit_un,
            "meta, diagonal G": fit_diag,
            f"D14: rows unweighted, {cov14} G": d14,
            "D14 with inverse-variance weights": fit_ivw,
            "meta, sampling variance from the pooled CV": fit_pooled,
        },
    )  # fmt: skip

    pm.add_to_fit_json(fj, pub, diag, nc)
    fj["model"]["program_rule"] = {
        "rule": PROGRAM_RULE,
        "heavy_trials": {k: int(v) for k, v in heavy.items()},
        "too_few": too_few,
        "not_published": NOT_PUBLISHED,
    }
    sections = _sections(
        kept, left, rows, data, fit, fit_un, fit_diag, cov, th, flagged, lo, rk, sens, bridge_df, mundlak,
        trial_means, parity_df, benefit_cmp, leg, lb, notes, defaults, grid, d14, econ, revenue, lin, form_d,
        form,
    )  # fmt: skip
    sections = report.insert_after(
        sections, "The model", report.study_sections(st, _study_note(st, rows), report.class_table(class_econ),
                                                     unit="DIX", cal=cal, plaus=plaus, real=real),
    )  # fmt: skip
    sections = {
        "What D21 changed": pm.d21_section(pub, diag, nc)
        + "\n**5. Soybean programs.** "
        + PROGRAM_RULE
        + "\n\nLeft out by name (D43): "
        + "; ".join(f"{p}: {why}" for p, why in NOT_PUBLISHED.items())
        + ".\n\n"
        + report.md_table(data.reset_index()[["published", "trials", "heavy_trials", "publish"]]),
        **sections,
    }
    out = report.write(CROP, fj, sections)
    kept.assign(in_fit=kept["published"].isin(published)).to_csv(out / "fit_rows.csv", index=False)
    return out


def weight_shares(rows: pd.DataFrame) -> pd.DataFrame:
    """Per trial: check DIX, CV, and its approximate share of the weight under the units' own MSEs and the
    pooled CV (Σ over its rows of 1 / (sampling variance + field SD²), each fit's field SD, normalised)."""
    out = rows.groupby("trial_id").agg(check_dix=("severity_check", "mean"), rows=("trt", "size"))
    u = prepare.moderation(rows).units.groupby("trial_id")["s2"].mean()
    out["cv"] = np.sqrt(u.reindex(out.index))
    for v in ("own", "pooled", "moderated"):
        S = prepare.benefit_sampling_cov(rows, variance=v)
        f = fit_origin(rows, S)
        w = 1 / (S.var + f.field_sd**2)
        sh = pd.Series(w, index=rows["trial_id"]).groupby(level=0).sum()
        out[f"share_{v}"] = (sh / sh.sum()).reindex(out.index)
    return out.sort_values("check_dix").reset_index()


def _study_note(st: response.Study, rows: pd.DataFrame) -> str:
    """Soybean's findings: why the pooled CV steepens the slope, and the DIX 40 cap with the new weights."""
    w = weight_shares(rows)
    wt = st.weights.set_index("variance")
    r = float(np.corrcoef(w["check_dix"], np.log(w["cv"]))[0, 1])
    mi = w[w["check_dix"] > 40]
    ts = rows.groupby("trial_id")["severity_check"].mean()
    upto = rows[rows["trial_id"].map(ts) <= 40].reset_index(drop=True)
    f40, fall = fit_origin(upto), fit_origin(rows)
    lin40 = _fit(upto, "diagonal")
    se = lambda f: float(np.sqrt(f.cov_beta.loc["disease_diff", "disease_diff"]))  # noqa: E731
    return (
        "**Soybean: why the pooled CV steepens the slope** (0.94 with the units' own MSEs, 1.23 with the pooled "
        f"CV, linear form). The trials' CV rises with white mold (correlation of log CV with check DIX {r:.2f}): "
        "heavy white mold leaves low, patchy yields. The two Michigan trials above DIX 40 have CVs "
        f"{', '.join(f'{c:.2f}' for c in mi['cv'])} against a median {w['cv'].median():.2f}, so with their own "
        f"MSEs they carry {mi['share_own'].sum():.1%} of the weight, and with the pooled CV, which treats them "
        f"as precise as any trial, {mi['share_pooled'].sum():.1%}; they have the largest benefits, so the slope "
        "rises. Their own MSEs are right: the pooled-CV fit is worse by "
        f"{-wt.loc['pooled', 'loto_vs_own']:.0f} log-score units out of sample "
        f"and {wt.loc['pooled', 'aic_ml'] - wt.loc['own', 'aic_ml']:.0f} AIC units. The moderated MSEs change "
        f"little here (every unit has {int(st.moderation.units['df'].min())} or more error df); they "
        "score slightly below the own MSEs (about 2 SE out of sample, 3 AIC units), a difference in the slope "
        "of 0.006. Approximate weight shares (1 / (sampling variance + field SD²), summed over a trial's "
        "rows):\n\n"
        + report.md_table(w, 3)
        + "\n**The DIX 40 cap (D15, L28), with the new weights.** Through the origin the slope is "
        f"{fall.beta['disease_diff']:.3f} (SE {se(fall):.3f}) on every trial and {f40.beta['disease_diff']:.3f} "
        f"(SE {se(f40):.3f}) on the trials up to DIX 40 (linear form there: {lin40.beta['disease_diff']:.3f}, "
        f"intercept {lin40.beta['intercept']:.3f}). The two Michigan trials still pull it, by less than before "
        "(their own MSEs down-weight them), so the cap stays: the custom range near DIX 40, where the slope "
        "rests on more than two trials. The top class (DIX 20 or more) has its representative DIX at "
        f"{st.classes.representative[-1]:.1f} because those two trials are in it; its median trial is at "
        f"{st.classes.medians[-1]:.1f}.\n\n"
        "**Moderators.** Only state could be asked (all six states are in the north-central region): nothing. "
        "Year: nothing that would justify the user's input. None adopted.\n"
    )


def _ols_like(f: LmmFit) -> dict:
    se = dict(zip(f.fixed, np.sqrt(np.diag(f.cov_beta.to_numpy())), strict=True))
    return {"n": f.n, "b0": f.beta.get("intercept", 0.0), "b0_se": se.get("intercept", 0.0),
            "b1": f.beta["disease_diff"], "b1_se": se["disease_diff"]}  # fmt: skip


def _sections(
    kept, left, rows, data, fit, fit_un, fit_diag, cov, th, flagged, lo, rk, sens, bridge, mundlak,
    trial_means, parity_df, benefit_cmp, leg, lb, notes, defaults, grid, d14, econ, revenue, lin, form_d,
    form=None,
) -> dict:  # fmt: skip
    n_all = len(kept) + int(left["rows"].sum())
    rate = kept["rate_status"].value_counts()
    rs = kept[kept["rate_status"].isin(["unknown", "unchecked"])]
    data_tbl = data.reset_index()[
        ["published", "rows", "trials", "years", "first_year", "last_year", "states", "severity_check_p50",
         "severity_check_max", "yield_check_p50", "disease_diff_max", "publish", "thin"]
    ]  # fmt: skip
    pub = data_tbl[data_tbl["publish"]]
    unpub = data_tbl[~data_tbl["publish"]]
    s = {}
    s["Data and exclusions"] = (
        f"{n_all} rows (trial × treatment, non-treated checks excluded); "
        f"{len(kept)} rows from {kept['trial_id'].nunique()} trials assigned to a program, {int(left['rows'].sum())} left out. The fit uses the "
        f"{len(rows)} rows of the {rows['published'].nunique()} programs that meet the D14 thresholds "
        f"(≥5 trials, ≥2 years), from {rows['trial_id'].nunique()} trials, "
        f"{int(rows['year'].min())}–{int(rows['year'].max())}, {rows['state'].nunique()} states.\n\n"
        "Rules (module docstring): products × growth stage per application; V5 and V4/V5 pooled; a missing "
        "stage only where the application note names the timing (Sporecaster → `Sporecaster`, AfterPlanting "
        "→ `after planting`); drop-nozzle and 360 Undercover sprays out; rates within the soybean label "
        "pooled, rates outside it out; adjuvants dropped from the name; DI13 code names (USF0728, "
        "F9654-1) kept apart; seed treatments (Heads Up) are programs like any other.\n\n"
        f"Rates of the kept rows against the label: {rate.get('on', 0)} within, "
        f"{rate.get('unknown', 0)} with a rate not recorded, {rate.get('unchecked', 0)} not checkable "
        f"(no soybean label range or units the label can't be compared with: "
        f"{', '.join(sorted({n.split(':')[0] for v in rs['rate_note'] for n in v.split('; ') if n}))}). "
        "Kept, as nothing says they're off-label.\n\nLeft out:\n\n" + report._md_table(left.reset_index())
    )
    s["Programs"] = (
        "Published (≥5 trials and ≥2 years; `thin` under 10 trials):\n\n"
        + report._md_table(pub)
        + "\nNot published (in the data, below the thresholds):\n\n"
        + report._md_table(unpub)
        + "\nThe ingest programs pooled into each published one (rates, method labels) are `members` in "
        "fit.json and the rows are in fit_rows.csv.\n"
    )
    G = lin.program_cov
    se = np.sqrt(np.diag(lin.cov_beta.to_numpy()))
    fse = dict(zip(fit.fixed, np.sqrt(np.diag(fit.cov_beta.to_numpy())), strict=True))
    s["The model"] = (
        (
            "the log response ratio ln(treated / check) = ln(1 + benefit) (D37) "
            if SCALE == "log"
            else "yield_benefit = (treated − check) / check "
        )
        + f"in the chosen form, **{form_d['expression']}** "
        "(disease_diff = (check − treated) DIX / 100 in the fit; D16 step 2 revisited, chosen by the rule in "
        "Response form below), program random deviations on "
        f"{', '.join(fit.random)}, {prepare.RANDOM_WORDS}, residual heterogeneity, each row with its known "
        "sampling covariance (moderated MSEs at the unit's mean yield): the meta-analytic model "
        "(`pipeline.fit.meta`).\n\n"
        + "".join(f"- {n}\n" for n in notes)
        + "- β: "
        + ", ".join(f"{t} {_ci(fit.beta[t], fse[t])}" for t in fit.fixed if fse[t] > 0)
        + "; program SDs "
        + ", ".join(f"{t} {np.sqrt(fit.program_cov.loc[t, t]):.4f}" for t in fit.random)
        + ".\n"
        + report.model_text(fit, d14)
        + f"- n {fit.n}, REML criterion {fit.reml:.2f}.\n"
        f"- **The linear form** ({cov} G): intercept {_ci(lin.beta['intercept'], se[0])}, "
        f"disease_diff {_ci(lin.beta['disease_diff'], se[1])}; corr "
        f"{lin.cov_beta.iloc[0, 1] / (se[0] * se[1]):+.2f}; program SDs intercept {np.sqrt(G.iloc[0, 0]):.4f}, "
        f"slope {np.sqrt(G.iloc[1, 1]):.4f}; field SD {lin.field_sd:.4f}. The form through the origin "
        "(published until 2026-12-12) fixed the intercept at 0 with no variance, so the intervals at low DIX "
        "carried none of the intercept's uncertainty; it is eligible now only if it beats the linear form "
        "clearly (`response.RULE`).\n\n"
        f"**What changed from D14.** The slope falls from {d14.beta['disease_diff']:.2f} to "
        f"{fit.beta['disease_diff']:.2f} and the field SD from {d14.field_sd:.3f} to {fit.field_sd:.3f}. The "
        "unweighted fit gave every row the same weight, so the noisy rows (high CV, few plots) and the high-DIX "
        "Michigan trials pulled the slope; weighting each row by its known sampling error, and letting the "
        "rows of a unit share their check's error, moves weight to the precise trials. The D14 residual "
        f"({np.sqrt(d14.sigma2):.3f}) was mostly plot noise. With every MSE replaced by the pooled CV "
        f"(Sensitivity) the linear slope is "
        f"{sens.set_index('model').loc['sampling variance from the pooled CV', 'b1']:.2f}: see Weights.\n"
    )
    s["Per-program coefficients and θ"] = (
        "b0, b1: β + the program's predicted deviation, 95% intervals from their prediction-error "
        "covariance. θ: Σ treated / Σ check DIX over rows with check DIX > 0, trial-clustered SE, pooled "
        f"on the log scale (μ = {th.mu:.3f} ± {th.mu_se:.3f}, τ = {th.tau:.3f}); interval on the log "
        "scale. " + " ".join(th.notes) + " The ratio of sums weights rows by their check DIX, so the two "
        "Michigan environments at DIX 78–82 weigh heavily (Endura R3's θ there is 0.98): the legacy beta "
        "fit weighs rows more evenly and gives lower θ for the Endura programs (Parity).\n\n"
        + report._md_table(program_table(fit, th, data))
        + "\nPredicted yield benefit (proportion) at non-treated DIX 15, 30 and 60, 95% interval of the mean "
        "(coefficients only; θ taken as known):\n\n"
        + report._md_table(benefit_at(fit, th.table["theta"], form=form))
        + "\nθ details:\n\n"
        + report._md_table(th.table.reset_index())
    )
    s["Checks"] = (
        f"Sweep of non-treated DIX over 0–{grid['severity'].max():g} (the fit rows' range; default "
        f"{defaults['severity']:g} from the legacy parameters; no other input enters the yield benefit).\n\n"
        "Signs against the common fit or the expected positive disease slope:\n\n"
        + report._md_table(flagged)
        + "\nPredicted yield loss somewhere on the grid (`confident`: the whole interval below 0 somewhere):\n\n"
        + report._md_table(lo)
        + f"\nThe linear form's intercept is {_ci(lin.beta['intercept'], np.sqrt(lin.cov_beta.iloc[0, 0]))}: "
        "a predicted loss at low DIX is the intercept's (lactofen, in Cobra, is known to injure soybean).\n"
        + "\nRank changes of 3 or more places between DIX 0 and the maximum (at DIX 0 the ranks follow "
        "intercepts within ±0.01 of each other, so they mean little):\n\n" + report._md_table(rk)
    )
    s["Sensitivity"] = (
        "β, its SEs and the variance components under alternatives (prog_sd: program SD of intercept and "
        "slope):\n\n" + report._md_table(sens)
    )
    m = mundlak
    sens_i = sens.set_index("model")
    dis = sens_i.loc["trials with check DIX > 1 only"]
    u40 = sens_i.loc["trials with check DIX ≤ 40 only"]
    slopes = trial_means["within_slope"].dropna()
    zero = trial_means[trial_means["check_dix"] < 1]
    s["Why the intercept and slope differ from the legacy fit"] = (
        "The legacy app has b0 0.0733 (SE 0.029), b1 0.55 (SE 0.204) (L21); the linear form here has "
        f"b0 {lin.beta['intercept']:.3f}, b1 {lin.beta['disease_diff']:.3f} (published: {form_d['name']}, b1 "
        f"{fit.beta['disease_diff']:.3f}). Units are the same (the legacy "
        "notebook's yield_benefit = effect / control and DIX_effsize = −effect / 100, as here), and the "
        "legacy OLS reproduces exactly from the legacy dataset (first row). Step by step:\n\n"
        + report._md_table(bridge)
        + "\n1. **Programs and rows within the diseased trials** (row 1 → 2). The legacy selection pooled "
        "programs the refit keeps apart (Cobra V4/V5 fb Domark R3 into Cobra V4/V5; Oxidate 5.0 and "
        "Phostrol + Topsin into Oxidate 2.0, L21) and merged 360 Undercover sprays into Omega R3; the refit "
        "has its own programs, and an environment the legacy analysis left out (2020 MI Entrican, DI7, "
        "DI25; the other, 2017 WI Hancock 17247, has no published program).\n"
        f"2. **The zero-disease trials** (row 2 → 3). The legacy dataset has no disease index for "
        f"{len(leg['environments_without_dix']) if leg else 'several'} environments, so its fit used only "
        "diseased ones and b0 was an extrapolation down to DIX 0. The export has no index for five of them "
        "either (2019 IA Kanawha and Nashua, 2019 MN, 2021 IN Porter, 2023 IN Wanatah: left out here too), "
        "but rates the others plot by plot, mostly at exactly 0 (the Iowa trials 2020–2024, 2022 IN "
        f"Wanatah, 2024 ND Oakes and OH Wooster). Here {len(zero)} trials with check DIX < 1 enter with "
        f"disease_diff ≈ 0, and their mean benefit is {_f(zero['mean_benefit'].mean())} (2022 IA Marcus at "
        "−0.13). This is what moves the pooled intercept toward 0.\n"
        "3. **The trial random intercept** (rows 4 → 5) and **the known sampling covariance** (row 5 → 6, "
        "D16). The slope then comes mostly from contrasts within a "
        "trial, and the trial intercept absorbs what a trial's rows share (the check's yield and DIX errors, "
        "the environment's effect on the benefit). With the trial mean of disease_diff as an extra fixed "
        f"term: within-trial slope {_ci(m['within_slope'], m['within_se'])}, between-trial "
        f"{_ci(m['between_slope'], m['between_se'])}, difference {_ci(m['difference'], m['difference_se'])}. "
        "Pooled OLS mixes the two; the mixed models sit nearer the within-trial slope. The legacy 0.55–0.62 is "
        "close to the between-trial slope. Leaving out the zero-disease trials barely moves the model "
        f"(b0 {dis['b0']:.3f}, b1 {dis['b1']:.3f}), so with the trial intercept the slope is not an artefact "
        "of those rows.\n"
        "4. **The two high-DIX Michigan environments** (2022, 2023, check DIX 78–82, 24 rows). Without "
        f"trials above DIX 40 the slope is {u40['b1']:.3f} (SE {u40['b1_se']:.3f}) and both program SDs go "
        "to 0. The within-trial slopes per trial (below, trials with ≥4 rows and some spread in "
        f"disease_diff) run from {slopes.min():.2f} to {slopes.max():.2f}, median {slopes.median():.2f}; the "
        "Michigan 2022 trial's is the largest.\n\n"
        f"**Which to believe.** For the intercept, this fit: the zero-disease trials measure it directly, "
        f"and it is about 0 or a little below ({lin.beta['intercept']:.3f}), not 7% (L5). For the slope, the "
        f"meta-analytic {fit.beta['disease_diff']:.2f} (D14's unweighted fit: {d14.beta['disease_diff']:.2f}) "
        "answers the app's question (a program's gain over no spray in the same field), freed of the check "
        "noise that attenuates a pooled slope, but read it with two caveats: (a) the within- and "
        "between-trial slopes differ (above), so the model's assumption that trial effects are unrelated to "
        "disease_diff fails, and the user's input (the field's DIX) varies between fields, where the data "
        f"show a flatter response; (b) over the DIX range the presets use (≤ 40) the slope is {u40['b1']:.2f}. "
        "Keep the custom DIX range capped near 40 (L7, L12, D15), and ask the original analyst about a "
        "response that flattens at high DIX (the mechanistic yield–DIX curves). Trial means, effects and "
        "within-trial slopes:\n\n" + report._md_table(trial_means)
    )
    pv = econ.pivot(index="program", columns="point", values=["net", "p_breakeven_field", "net_d14",
                                                              "p_breakeven_field_d14"])  # fmt: skip
    pv.columns = [f"{a} ({b})" for a, b in pv.columns]
    s["Economics at the presets"] = (
        f"At the app's defaults ({revenue:g} $/A revenue: 40 bu/A × $12, $10 per pass) with the legacy default "
        "product costs, as `cpn_roi.roi.economics` computes it; the chance to break even with the field SD "
        f"(D8: coefficient uncertainty and a new field's deviation; {fit.field_sd:.3f} here, "
        f"{d14.field_sd:.3f} in D14, whose columns are `_d14`):\n\n" + report._md_table(pv.reset_index(), 3)
    )
    s["Parity"] = (
        "Against the legacy parameters (pipeline/legacy/params/soybean.json; legacy: one b0, b1 for all; θ from the June 2025 beta fit) and θ by "
        "the legacy beta method on these rows:\n\n"
        + report._md_table(parity_df)
        + "\nPredicted yield benefit (proportion), legacy vs refit:\n\n"
        + report._md_table(benefit_cmp)
        + "\nLegacy pooled OLS reproduced from the legacy dataset: "
        + (
            f"n {leg['n']}, {leg['environments']} environments, b0 {leg['b0']:.4f} (SE {leg['b0_se']:.3f}), "
            f"b1 {leg['b1']:.4f} (SE {leg['b1_se']:.3f}), cov {leg['cov01']:.6f}, residual SD "
            f"{leg['resid_sd']:.3f}."
            if leg
            else "the legacy file is absent."
        )
        + " The published fit (PhytoFrontiers): WLS, n 69, intercept 0.082 (SE 0.031), slope 0.559 (SE 0.216).\n\n"
        "Legacy-method θ (beta likelihood) on these rows:\n\n"
        + report._md_table(lb.reset_index() if len(lb) else lb)
    )
    s["Open questions"] = (
        "For the maintainer:\n\n"
        "1. Endura @ Sporecaster is published as its own program (timing by the advisory, 15 trials). "
        "Keep it, and how should the app describe its timing?\n"
        "2. The unstructured G is at the boundary: published with a diagonal G, in which the programs share "
        "the slope (its program variance is 0). Agree?\n"
        "3. The within- and between-trial slopes differ. Publish the D16 model as is with the custom DIX "
        "range capped (e.g. at 40), or model the response as nonlinear in DIX?\n"
        "4. The programs' intercepts are now about 0 or slightly negative (L5): the 7% intercept the app shows "
        "at 0 disease goes.\n"
        "5. The meta-analytic weights come from each trial's MSE, some on few error df; the pooled-CV "
        "sensitivity fit moves the slope noticeably. Keep the trials' own MSEs (the default)?\n\n"
        "For the original analyst:\n\n"
        "1. Why the legacy dataset has no disease index for the environments rated at 0 (or not rated), so "
        "the n = 80 fit left them out.\n"
        "2. Whether the program relabelling (Cobra V4/V5 fb Domark R3 → Cobra V4/V5; Oxidate 5.0, Phostrol + "
        "Topsin → Oxidate 2.0) was intended.\n"
        "3. Where b1 = 0.55 comes from (no saved fit gives it, L21), and how the published WLS weights were "
        "built.\n"
    )
    return s


if __name__ == "__main__":
    print(run())
