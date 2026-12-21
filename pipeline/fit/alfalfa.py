"""Alfalfa foliar-disease yield response (D14).

    uv run python -m pipeline.fit.alfalfa

Reads pipeline/build/alfalfa/trials.csv (the ingest, insecticides already treated as absent) and writes
pipeline/build/alfalfa/fit.json and report.md.

- **Rows.** One row per trial × unit (cutting interval, class, variety) × cut × treatment. Its program is
  the fungicide applied before that cut (the maintainer's rule, D14): a season of "Headline fb Headline fb
  Headline" gives each cut's row the program "Headline", taken from the application whose timing is
  "before cut N" for the row's cut N (the ingest reads it from the treatment notes). Rows are left out,
  and counted by reason, when no application preceded the cut, the products before it include a
  biological, experimental or unlisted product (DI22), a rate with a unit lies outside the label range,
  yield or defoliation is missing, RFQ is missing (`REQUIRE_RFQ`, below), or the unit holds a value we take
  for an entry error (`SUSPECT_UNITS`, pending the trial team). Label rates are pooled (as the legacy did,
  DI10); rates recorded without a unit are kept and counted (A2).
- **Response and terms.** Treated / check − 1 on an intercept, `duration_40` (the 40-day cutting interval)
  and `defoliation` (check − treated, percent). Only three trials label their cutting interval; the others
  enter with a nuisance indicator `interval_unlabelled`, so the intercept stays the labelled 30-day
  cutting's and the app's three terms keep their meaning (evaluate the nuisance at 0). The sensitivity
  section codes them as 30-day instead.
- **No RFQ term (D24, 2026-12-13; review C, R6).** The legacy model and the published form until then had
  a fourth term, `rfq` (treated − check RFQ; in the app (θ_rfq − 1) · RFQ). Fungicide changes RFQ by under
  1% (θ_rfq about 1.007 for every program), so the term was a coefficient (0.005 ± 0.034) times almost
  nothing, nearly a multiple of the intercept: it more than doubled the intercept's SE and moved no
  conclusion. The sensitivity section keeps the fit with it, and the parity section the legacy model's.
  Rows without RFQ are still left out (`REQUIRE_RFQ`): they are 48 rows of three 2014–2015 Arlington
  trials that gained about 10% on average, well above the rest, so letting them in changes the evidence
  and waits on the maintainer (Q16); the sensitivity section has the fit with them.
- **Model** (D16). `pipeline.fit.meta`, the meta-analytic model: each row's known sampling covariance from
  its unit's MSE and plot counts (rows of one unit, a trial × interval × class × variety × cut, share the
  check's error), and by REML the four columns as fixed effects (intercept, `duration_40`, `defoliation`,
  `interval_unlabelled`), program random coefficients on the intercept and the defoliation slope (diagonal
  G; the alternatives tried are in the report), the design's random intercepts (`prepare.random_groups`,
  D22, D32: trial, site-year, year, program × year and the harvest event, trial × cut × cutting interval;
  the 3 sites are too few for a site term) and residual heterogeneity, all scaled by a function of the
  non-treated defoliation (D21). The cuts of one trial are the same plots, harvested again; their sampling
  errors are taken as independent across cuts (the harvest event's intercept carries what one cutting's
  rows share, the trial, site-year and year intercepts what a trial's cuts share). The sensitivity fits
  have trial × cut in its place (D32's alternative: it merges a trial's 30- and 40-day cuttings with one
  cut number, different plots on different days) and the fit without the strip studies (`STRIP_STUDIES`). D14's mixed model on unweighted rows is kept as an alternative. Every registered-fungicide
  program enters the fit; only those meeting D14 publish. V₀'s MSEs are moderated (`prepare.moderation`).
  D16 step 2 (`study`): the linear defoliation term against a form through the origin, smooth saturating
  and levelling forms, a hinge and monotone steps in non-treated defoliation (the linear form stays; no
  admissible form calibrates, and it is published by override, Q9, D32), cut and year as moderators (none adopted),
  pressure classes per trial × cut × interval (`CLASS_CUTS`).
- **θ.** Defoliation: `fit_theta` (Σ treated / Σ check, trial-clustered SE, log-scale pooling), from every
  row of the program with the measure, not only the yield-fit rows. The same estimator on RFQ is reported
  (the evidence that fungicide hardly changes RFQ) and feeds the sensitivity fit with the RFQ term; it is
  not published.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit import checks, prepare, report, response, yield_model
from pipeline.fit import published as pm
from pipeline.fit.lmm import LmmFit
from pipeline.fit.meta import MetaFit
from pipeline.fit.prepare import Skip
from pipeline.fit.theta import ThetaFit, fit_theta

CROP = "alfalfa"
ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "pipeline" / "legacy" / "params" / "alfalfa.json"  # the legacy app's (pipeline.import_legacy)
LEGACY_ROWS = ROOT / "trial-data" / "data" / "alfalfa-foliar" / "reference" / "alfalfa_250109_pipeline.csv"

TERMS = ["intercept", "duration_40", "defoliation"]  # the published form's terms (params/alfalfa.json)
LEGACY_TERMS = [*TERMS, "rfq"]  # the legacy model's, and the published form's before D24
# Rows without RFQ stay out of the fit although no term needs it since D24 (module docstring; Q16)
REQUIRE_RFQ = True
RFQ_DEFAULT = 150.0  # the legacy app's default RFQ, for the sensitivity fit with the RFQ term
WITH_RFQ = "with the RFQ term (the form before D24)"  # sensitivity fits' names
WITH_ROWS = "rows without RFQ let in"
RANDOM = ["intercept", "defoliation"]
COV = "diagonal"
# Expected signs. Defoliation prevented means leaves kept, which are yield; a 40-day cutting gives disease
# longer to act, so more to prevent.
EXPECTED = {"duration_40": 1, "defoliation": 1}
FIT_PRODUCT_TYPES = {"fungicide"}  # biologicals and experimental codes are left out (DI22)
# Units left out for a value we take for an entry error, pending the trial team:
# (trial, cut, cutting interval, variety) → reason
SUSPECT_UNITS = {
    ("2016_WI_Arlington", 3, 30.0, "DKA40-51RR"): (
        "suspect check plot (2016 Arlington cut 3, 30-day, DKA40-51RR, rep 2: 4.50 T/A among 0.5–0.9)"
    ),
}
# The 2017 and 2018 Arlington Priaxor strip studies: one plot per program per variety, so no MSE (V₀ gives
# them the crop's pooled CV); a sensitivity fit leaves them out (D32)
STRIP_STUDIES = ("2017_WI_Arlington_5", "2018_WI_Arlington_2")
Z95 = checks.Z95
LEGACY_NAMES = {"Aproach fb Fontelis": "Aproach + Fontelis"}  # legacy label → the data's (a tank mix)
# D16 step 2: pressure classes on non-treated defoliation (%), per cut (Q6, provisional). An environment is a
# trial × cut × cutting interval: each cut is its own disease pressure.
CLASS_CUTS = [5.0, 15.0]
CLASS_LABELS = ["Low (under 5% defoliation)", "Moderate (5–15%)", "High (15% or more)"]
ENVIRONMENT = ("trial_id", "harvest", "cutting_interval_days")
FORM = {  # fit.json `model.form` (report.py docstring)
    "name": "alfalfa_linear",
    "expression": "benefit = b0 + b_40 · [interval = 40] + b_def · (1 − θ) · defoliation (non-treated defoliation"
    " in %; interval_unlabelled evaluated at 0)",
    "terms": TERMS,
    "nuisance": ["interval_unlabelled"],
    "fixed_at_zero": [],
    "severity_input": "defoliation",
    "severity_unit": "% defoliation (non-treated, on the day of cutting)",
}


# ── rows → programs ──


def cut_application(row: pd.Series) -> tuple[str, str] | Skip:
    """The products and rates of the application that preceded this row's cut."""
    timing = str(row["timing"]).split(" fb ")
    want = f"before cut {int(row['harvest'])}"
    if want not in timing:
        if any(not t.startswith("before cut") for t in timing):
            return Skip("application timing unknown")
        return Skip("no application before this cut")
    if timing.count(want) > 1:
        return Skip("two applications before one cut")
    i = timing.index(want)
    return str(row["products"]).split(" fb ")[i], str(row["rates"]).split(" fb ")[i]


def parse_rate(text: str) -> tuple[float | None, str | None]:
    """'6 fl oz/A' → (6, 'fl oz/A'); '1.5' → (1.5, None); 'rate ?' → (None, None)."""
    m = re.fullmatch(r"\s*([0-9.]+)\s*(.*?)\s*", text)
    return (float(m[1]), m[2] or None) if m else (None, None)


def program_of(row: pd.Series, kinds: dict[str, str], labels: pd.DataFrame) -> str | Skip:
    """The published program of a row (the fungicide applied before its cut), or why it is left out."""
    app = cut_application(row)
    if isinstance(app, Skip):
        return app
    names, rates = app[0].split(" + "), app[1].split(" + ")
    for name, rate in zip(names, rates, strict=True):
        kind = kinds.get(name)
        if kind is None:
            return Skip("product not in the product list")
        if kind not in FIT_PRODUCT_TYPES:
            return Skip(f"{kind} product (DI22)")
        value, unit = parse_rate(rate)
        if value is not None and unit is not None and name in labels.index:
            lab = labels.loc[name]
            if unit == lab["rate_unit"] and not lab["rate_min"] <= value <= lab["rate_max"]:
                return Skip("rate outside the label range")
    return " + ".join(names)


def classify(
    row: pd.Series, kinds: dict[str, str], labels: pd.DataFrame, rfq: bool = REQUIRE_RFQ
) -> str | Skip:
    """`program_of`, then the unit's values usable and the model's terms present; with `rfq`, RFQ too
    (`REQUIRE_RFQ`)."""
    p = program_of(row, kinds, labels)
    if isinstance(p, Skip):
        return p
    unit = (row["trial_id"], int(row["harvest"]), row["cutting_interval_days"], row["hybrid_variety"])
    if unit in SUSPECT_UNITS:
        return Skip(SUSPECT_UNITS[unit])
    need = [("yield", "yield"), ("severity", "defoliation")] + ([("rfq", "RFQ")] if rfq else [])
    for col, what in need:
        if pd.isna(row[f"{col}_treated"]) or pd.isna(row[f"{col}_check"]):
            return Skip(f"no {what}")
    if row["yield_check"] <= 0:
        return Skip("check yield not positive")
    return p


def rate_unit_unknown(row: pd.Series) -> bool:
    app = cut_application(row)
    return not isinstance(app, Skip) and any(parse_rate(r)[1] is None for r in app[1].split(" + "))


def model_frame(df: pd.DataFrame) -> pd.DataFrame:
    """The response and terms (legacy definitions; percent and index points, as the app passes them);
    `rfq_diff` is the legacy model's fourth term, not in ours (D24)."""
    interval = df["cutting_interval_days"]
    return df.assign(
        yield_benefit=df["yield_treated"] / df["yield_check"] - 1,
        defoliation_diff=df["severity_check"] - df["severity_treated"],
        rfq_diff=df["rfq_treated"] - df["rfq_check"],
        duration_40=(interval == 40).astype(float),
        interval_unlabelled=interval.isna().astype(float),
    )


def design_matrix(m: pd.DataFrame, nuisance: bool = True, rfq: bool = False) -> pd.DataFrame:
    """The fixed columns; `rfq` adds the legacy model's RFQ term (`LEGACY_TERMS`)."""
    x = pd.DataFrame(
        {"intercept": 1.0, "duration_40": m["duration_40"], "defoliation": m["defoliation_diff"]},
        index=m.index,
    )
    if rfq:
        x["rfq"] = m["rfq_diff"]
    if nuisance:
        x["interval_unlabelled"] = m["interval_unlabelled"]
    return x


def design(theta_defoliation: float, inputs: dict[str, float], nuisance: bool = True) -> np.ndarray:
    """The model's terms for the app's inputs, as the published form's terms evaluate them
    (`cpn_roi.roi.terms`) (non-treated defoliation in percent, cutting interval 30 or 40 days), the nuisance
    indicator at 0."""
    x = [
        1.0,
        1.0 if inputs["cutting_interval"] == 40 else 0.0,
        (1 - theta_defoliation) * inputs["defoliation"],
    ]
    return np.array([x + [0.0] * nuisance])


# ── inputs ──


def product_tables(data: Path = ingest.DATA) -> tuple[dict[str, str], pd.DataFrame]:
    """Product types and alfalfa label rates from the export the ingest read."""
    tables, _ = ingest.read_export(ingest.CROPS[CROP].system, data)
    kinds = dict(zip(tables["products"]["product"], tables["products"]["type"], strict=True))
    lab = tables["label-rates"]
    lab = lab[lab["crop"] == "alfalfa"].set_index("product")
    return kinds, lab.assign(rate_min=ingest.num(lab["rate_min"]), rate_max=ingest.num(lab["rate_max"]))


# ── fits ──


def fit(
    m: pd.DataFrame,
    random=RANDOM,
    cov=COV,
    groups=True,
    nuisance=True,
    model: yield_model.Model = "meta",
    extra=None,
    rfq: bool = False,
) -> LmmFit:
    """The yield model on the model frame `m`; `groups`: the design's groupings
    (`prepare.random_groups`, D22) (and `extra` groupings); `rfq`: with the legacy RFQ term."""
    g = (prepare.random_groups(m) if groups else {}) | (extra or {})
    return yield_model.fit(m, design_matrix(m, nuisance, rfq), list(random), g or None, cov, model)


ols = yield_model.ols


def api(th_def: pd.Series) -> response.Api:
    """How the API evaluates alfalfa's rows (`response.Api`): the defoliation difference (1 − θ) ·
    defoliation from each program's θ and the row's non-treated value, the 40-day indicator and the
    unlabelled-interval term at the row's values (the API evaluates the nuisance at 0, the labelled
    interval; for calibration it describes the trial, not a grower's field)."""

    def rows(r: pd.DataFrame) -> pd.DataFrame:
        td = r["published"].map(th_def).to_numpy(float)
        return r.assign(defoliation_diff=(1 - td) * r["severity_check"].to_numpy(float))

    def extra(r: pd.DataFrame) -> dict[str, np.ndarray]:
        return {
            "duration_40": r["duration_40"].to_numpy(float),
            "interval_unlabelled": r["interval_unlabelled"].to_numpy(float),
        }

    def frame(program: str, inputs: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "published": program,
                "severity_check": inputs["defoliation"].to_numpy(float),
                "duration_40": (inputs["cutting_interval"] == 40).to_numpy(float),
                "interval_unlabelled": 0.0,
            }
        )

    return response.Api(rows, extra, frame)


# Realism (the admissibility rule, 2026-12-12): the published ranges and defaults (params/alfalfa.json)
RANGES = {"defoliation": (0.0, 50.0)}
DEFAULTS = {"defoliation": 7.0, "cutting_interval": 30.0, "yield": 1.0, "price": 150.0,
            "application_cost": 10.0}  # fmt: skip
SATURATIONS = (2.5, 5.0, 10.0, 20.0, 40.0)  # defoliation difference (% points) where tanh levels off
LEVEL_KS = (1.0, 2.5, 5.0, 10.0, 20.0)  # non-treated defoliation (%) of a smooth severity level's bend


def study(m: pd.DataFrame, th_def: pd.Series, published: list[str] | None = None) -> response.Study:
    """Weights, the response form with its calibration, moderators and pressure classes (D16 step 2,
    revisited 2026-12-12; `response.study`): the forms vary the defoliation term; duration_40 and the
    nuisance indicator stay in every one."""
    extra = {c: m[c].to_numpy(float) for c in ("duration_40", "interval_unlabelled")}
    S = prepare.benefit_sampling_cov(m, variance="moderated")
    notes = []
    _, cls, merged = response.monotone_step(m, CLASS_CUTS, S, extra=extra)
    notes += [f"monotone step from {CLASS_CUTS}: {n}" for n in merged]
    pos = m.loc[m["defoliation_diff"] > 0, "defoliation_diff"]
    knots = np.round(np.quantile(pos, [0.5, 0.75, 0.9, 0.95]), 2)
    prof = response.profile_knot(m, knots, S, dd="defoliation_diff", term="defoliation", extra=extra)
    knot = float(prof.loc[prof["ml"].idxmin(), "knot"])
    notes.append(
        "hinge knot by ML profile over "
        + ", ".join(f"{k:g} ({v:.1f})" for k, v in zip(prof["knot"], prof["ml"], strict=True))
        + f": {knot:g}"
    )
    lab = ", ".join(f"{c:g}" for c in cls) or "none"
    api_ = api(th_def)
    published = published if published is not None else sorted(m["published"].unique())
    spec = response.realism_spec(
        m[m["published"].isin(published)], th_def, RANGES, DEFAULTS, "defoliation", published,
        {"cutting_interval": [30.0, 40.0]}, {"defoliation": "severity_check"},
    )  # fmt: skip
    cl = response.pressure_classes(m, CLASS_CUTS, CLASS_LABELS, by=ENVIRONMENT)
    reps = dict(zip(cl.labels, cl.representative, strict=True))

    def screen(fit, form):
        return spec.check(fit, form, api_, reps).gated

    fam = {"defoliation saturating": [(c, response.saturating_form(c, "defoliation_diff", "defoliation"))
                                      for c in SATURATIONS]}  # fmt: skip
    for shape, g in (("exp", "1 − exp(−S/k)"), ("hyperbolic", "S/(S + k)")):
        fam[f"severity level {g} + defoliation"] = [
            (k, response.level_form(k, dd="defoliation_diff", term="defoliation", shape=shape))
            for k in LEVEL_KS
        ]
    prof = response.profile_smooth(m, S, fam, screen, extra=extra)
    smooth = {}
    for form, note, _ in prof.values():
        notes.append(note)
        if form is not None:
            smooth[form.name] = (form, 1)
    forms = {
        "linear in defoliation": (response.linear_form("defoliation_diff", "defoliation"), 0),
        **smooth,
        "through the origin": (response.origin_form("defoliation_diff", "defoliation"), 0),
        f"hinge: levels off at defoliation {knot:g}": (response.hinge_form(knot, "defoliation_diff", "defoliation"), 1),
        f"step at {lab}% (monotone)": (response.step_form(cls), 0),
        f"step at {lab}% + defoliation": (response.step_form(cls, plus="defoliation_diff"), 0),
    }  # fmt: skip
    ind = response.indicators
    tests = {  # the tiered rule (D35): the cut partially pooled
        "cut (intercept)": response.pooled(m.assign(cut=m["harvest"].astype(int).astype(str)), "cut"),
        "year (intercept, reported only)": response.Test(
            ind(m["year"].astype(int).astype(str), "2015", "year: "),
            kind="reported",
            askable=False,
        ),
    }
    st = response.study(m, forms, "linear in defoliation", tests, CLASS_CUTS, CLASS_LABELS,
                        api_, extra=extra, by=ENVIRONMENT, program="published",
                        random=None, spec=spec, econ=response.published_econ(CROP))  # fmt: skip
    st.notes = notes + st.notes
    return st


def theta_for(df: pd.DataFrame, measure: str) -> ThetaFit:
    d = pd.DataFrame(
        {
            "published": df["published"],
            "trial_id": df["trial_id"],
            "severity_treated": df[f"{measure}_treated"],
            "severity_check": df[f"{measure}_check"],
        }
    ).dropna()
    return fit_theta(d, program="published")


def coef_table(f: LmmFit, programs: list[str]) -> pd.DataFrame:
    rows = []
    for p in programs:
        b, c = f.coefficients.loc[p], f.coefficient_cov[p]
        for t in TERMS:
            se = float(np.sqrt(c.loc[t, t]))
            rows.append(
                {
                    "program": p,
                    "term": t,
                    "coef": b[t],
                    "se": se,
                    "lo95": b[t] - Z95 * se,
                    "hi95": b[t] + Z95 * se,
                }
            )
    return pd.DataFrame(rows)


# ── the published model on given rows (D21: callable on any subset, for validation) ──


def covariates(r: pd.DataFrame, theta: dict[str, pd.Series]) -> pd.DataFrame:
    """The rows at the API's covariate (D21 fix 1): (1 − θ) · defoliation from each program's θ and the
    row's non-treated value; the observed difference kept once as `defoliation_diff_obs`."""
    out = r.copy()
    if "defoliation_diff_obs" not in out and "defoliation_diff" in out:
        out["defoliation_diff_obs"] = out["defoliation_diff"]
    td = out["published"].map(theta["defoliation"]).to_numpy(float)
    out["defoliation_diff"] = (1 - td) * out["severity_check"].to_numpy(float)
    return out


def spec() -> pm.Spec:
    """Alfalfa's frozen rules for `pm.fit`: θ for defoliation per program (from every row of the program
    with the measure), the API's covariate, the four fixed columns (the unlabelled-interval term evaluated
    at 0), program deviations on the intercept and defoliation (diagonal G), classes per trial × cut ×
    interval."""
    api_ = api(pd.Series(dtype=float))
    return pm.Spec(
        CROP, lambda r: {"defoliation": theta_for(r, "severity")}, covariates,
        design_matrix, api_.frame, list(RANDOM), list(TERMS), CLASS_CUTS, CLASS_LABELS, by=ENVIRONMENT,
        nuisance=["interval_unlabelled"], severity_input="defoliation",
        defaults={"cutting_interval": DEFAULTS["cutting_interval"]},
    )  # fmt: skip


def fit_rows() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(the fit's rows, the rows θ comes from: every row with a fungicide program before its cut)."""
    raw = ingest.load(CROP)
    kinds, labels = product_tables()
    rows, _ = prepare.assign(raw, lambda r: classify(r, kinds, labels))
    by_program, _ = prepare.assign(raw, lambda r: program_of(r, kinds, labels))
    return model_frame(rows).reset_index(drop=True), by_program


def published_model(
    rows: pd.DataFrame | None = None, theta_rows: pd.DataFrame | None = None, gradients: bool = True
) -> pm.Published:
    """The published model on `rows` with θ from `theta_rows` (defaults: every row, `fit_rows`)."""
    if rows is None or theta_rows is None:
        r, t = fit_rows()
        rows = r if rows is None else rows
        theta_rows = t if theta_rows is None else theta_rows
    return pm.fit(spec(), rows, theta_rows, gradients=gradients)


def negative_controls() -> pd.DataFrame:
    tables, _ = ingest.read_export(ingest.CROPS[CROP].system)
    types = dict(zip(tables["products"]["product"], tables["products"]["type"], strict=True))
    return prepare.negative_controls(ingest.load(CROP), types)


# ── the run ──


def run() -> dict:
    raw = ingest.load(CROP)
    kinds, labels = product_tables()
    rows, left = prepare.assign(raw, lambda r: classify(r, kinds, labels))
    m = model_frame(rows)
    by_program, _ = prepare.assign(raw, lambda r: program_of(r, kinds, labels))
    params = json.loads(PARAMS.read_text())
    legacy = {p["name"]: p for p in params["programs"]}
    app_inputs = {k: v["default"] for k, v in params["inputs"].items()}

    data = prepare.describe(m, inputs=("severity_check", "yield_check"))
    interval = m.groupby("published")["cutting_interval_days"]
    data["rows_30d"] = interval.apply(lambda s: int((s == 30).sum()))
    data["rows_40d"] = interval.apply(lambda s: int((s == 40).sum()))
    data["rows_unlabelled"] = interval.apply(lambda s: int(s.isna().sum()))
    data["rows_rate_unit_unknown"] = m.groupby("published").apply(
        lambda g: int(g.apply(rate_unit_unknown, axis=1).sum()), include_groups=False
    )
    members = m.groupby("published")["program"].apply(lambda s: sorted(s.unique())).to_dict()
    rate = pd.Series([cut_application(r)[1] for _, r in m.iterrows()], index=m.index)
    rates = {p: {k: int(v) for k, v in g.value_counts().items()} for p, g in rate.groupby(m["published"])}

    th_def = theta_for(by_program, "severity")
    th_rfq = theta_for(by_program, "rfq")
    # D21 fix 1: the rows at the API's covariates (programs without a θ can't be evaluated: left out)
    pub = pm.fit(spec(), m, by_program)
    dropped = sorted(set(m["published"]) - set(pub.rows["published"]))
    m = pub.rows
    tried = structures(m)
    lmm = pub.fit
    published = [p for p in lmm.programs if bool(data.loc[p, "publish"])]

    # ── checks ──
    grid = {
        "defoliation": np.linspace(0, float(m["severity_check"].max()), 9),
        "cutting_interval": np.array([30.0, 40.0]),
    }
    defaults = {k: app_inputs[k] for k in ("defoliation", "cutting_interval")}

    def dsg(p: str, inputs: dict[str, float]) -> np.ndarray:
        return design(th_def.table.loc[p, "theta"], inputs)

    def dsg_rfq(p: str, inputs: dict[str, float]) -> np.ndarray:
        """`dsg` for the sensitivity fit with the RFQ term (`design_matrix(rfq=True)`'s columns), at the
        legacy app's default RFQ."""
        x = design(th_def.table.loc[p, "theta"], inputs, nuisance=False)[0]
        return np.array([[*x, (th_rfq.table.loc[p, "theta"] - 1) * RFQ_DEFAULT, 0.0]])

    # D16 step 2: weights, the response form, moderators, pressure classes, observed ranges
    st = study(m, th_def.table["theta"], published)
    if st.chosen != "linear in defoliation":
        st.notes.append(
            f"The rule chose `{st.chosen}`; the published fit is still the linear form: alfalfa's pipeline "
            "publishes a fixed design (`design_matrix`, the Bayesian fit's and the publish step's alfalfa terms), "
            "the chosen form passes calibration only narrowly with no likelihood gain, and no program pays in "
            "any class under either form (a decision for the maintainer, Q9). The linear form's calibration "
            "fails narrowly (Calibration below), so it is published by override (`--allow-miscalibration`)."
        )
    a = api(th_def.table["theta"])
    am = a.rows(m)
    X_api = design_matrix(am).assign(**a.extra(am))
    cal = response.calibration(lmm, m, X_api, CLASS_CUTS, CLASS_LABELS, by=ENVIRONMENT,
                               floor=response.crop_calibration_floor(CROP))  # fmt: skip
    preds = response.class_predictions(
        lmm, dsg, st.classes, programs=published, inputs=defaults, severity_input="defoliation"
    )
    costs = {}
    for p in published:
        lp = legacy.get(p) or legacy.get({v: k for k, v in LEGACY_NAMES.items()}.get(p, ""))
        if lp:
            costs[p] = lp["default_cost"] + lp["applications"] * app_inputs["application_cost"]
    preds_full = pm.class_predictions(pub, published, inputs=defaults)
    class_econ = pm.class_economics(preds_full, costs, app_inputs["yield"] * app_inputs["price"])
    class_econ_2t = pm.class_economics(preds_full, costs, 600.0)
    preds = preds_full.drop(columns=["node_benefit", "node_sd"])
    diag = pm.diagnostics(pub, costs, app_inputs["yield"] * app_inputs["price"])
    plaus = response.plausibility(
        cal, class_econ, app_inputs["yield"], app_inputs["yield"] * app_inputs["price"], unit="t/A"
    )
    econ_inputs = {k: app_inputs[k] for k in ("yield", "price", "application_cost", "cutting_interval")}
    econ_inputs["costs"] = "the legacy default product cost + the application cost"
    ranges = response.observed_ranges(m, {"defoliation": "severity_check", "yield": "yield_check"})
    reps = dict(zip(st.classes.labels, st.classes.representative, strict=True))
    real = st.spec.check(lmm, response.linear_form("defoliation_diff", "defoliation"), a, reps)
    study_model, study_top = report.study_blocks(st, FORM, preds, class_econ, econ_inputs, cal, plaus, real)

    sg = checks.signs(lmm, EXPECTED)
    sg = sg[sg["term"].isin(TERMS)]
    sw = checks.sweep(lmm, dsg, grid, defaults, programs=published)
    loss = checks.losses(sw)
    rk = checks.ranks(sw, min_change=2)
    best = {"defoliation": float(m["severity_check"].max()), "cutting_interval": 40.0}
    econ = economics(lmm, dsg, published, legacy, app_inputs, defaults, best)

    # ── sensitivity ──
    d14 = fit(m, model="lmm")
    # The form before D24: the RFQ term at the API's covariate, (θ_rfq − 1) · non-treated RFQ
    m_rfq = m.assign(rfq_diff=(m["published"].map(th_rfq.table["theta"]) - 1) * m["rfq_check"])
    m_rfq = m_rfq.dropna(subset=["rfq_diff"]).reset_index(drop=True)
    # The rows RFQ keeps out (`REQUIRE_RFQ`, Q16), for the programs in the fit
    every = model_frame(prepare.assign(raw, lambda r: classify(r, kinds, labels, rfq=False))[0])
    every = covariates(every[every["published"].isin(m["published"].unique())], pub.theta)
    every = every.reset_index(drop=True)
    sens = {
        "D14: rows unweighted": d14,
        "D14 with inverse-variance weights": fit(m, model="lmm_ivw"),
        "sampling variance from the pooled CV": yield_model.fit(
            m,
            design_matrix(m),
            RANDOM,
            prepare.random_groups(m),
            COV,
            sampling=prepare.benefit_sampling_cov(m, pooled=True),
        ),
        "no trial intercept": fit(m, groups=False),
        "unlabelled interval as 30-day": fit(m, nuisance=False),
        "trial × cut in place of the harvest event": yield_model.fit(
            m,
            design_matrix(m),
            RANDOM,
            {k: v for k, v in prepare.random_groups(m).items() if k != "harvest"}
            | {"trial_cut": (m["trial_id"] + "/" + m["harvest"].astype(str)).to_numpy()},
            COV,
        ),
        "strip studies left out": fit(m[~m["trial_id"].isin(STRIP_STUDIES)].reset_index(drop=True)),
        WITH_RFQ: fit(m_rfq, rfq=True),
        WITH_ROWS: fit(every),
        "published programs only": fit(m[m["published"].isin(published)]),
        "suspect unit kept": fit(
            (lambda r: r[r["published"].isin(m["published"].unique())].reset_index(drop=True))(
                covariates(model_frame(with_suspect(raw, kinds, labels)), pub.theta)
            )
        ),
    }
    fits = {"main": lmm, **sens}
    sens_beta = pd.DataFrame(
        [
            {"fit": k, "model": yield_model.kind(f), "n": f.n}
            | {t: f.beta[t] for t in TERMS}
            | {
                "rfq": f.beta.get("rfq", np.nan),
                "intercept_se": float(np.sqrt(f.cov_beta.loc["intercept", "intercept"])),
                "resid_sd": np.sqrt(f.sigma2),
                "trial_sd": np.sqrt(f.group_var.get("trial", 0.0)),
                "program_intercept_sd": np.sqrt(f.program_cov.loc["intercept", "intercept"]),
                "field_sd": f.field_sd,
                "reml": f.reml,
            }
            for k, f in fits.items()
        ]
    )
    sens_prog = pd.DataFrame(
        [
            {"fit": k, "program": p} | {t: f.coefficients.loc[p, t] for t in TERMS}
            for k, f in fits.items()
            for p in published
        ]
    )
    sens_econ = pd.DataFrame(
        [
            {"fit": k}
            | economics(f, dsg_rfq if k == WITH_RFQ else dsg, published, legacy, app_inputs, defaults)
            .set_index("program")["net"]
            .to_dict()
            for k, f in fits.items()
        ]
    )
    legacy_ours = per_program_ols(pm.observed_rows(m), published, legacy)

    par = parity(pm.observed_rows(m), model_frame(by_program), lmm, th_def, th_rfq, legacy, legacy_ours)

    fit_json = report.payload(
        CROP,
        "yield_treated / yield_check − 1 (per cut)",
        lmm,
        COV,
        th_def,
        data,
        members,
        left.reset_index(),
        {
            "signs": sg[sg["against_common"] | sg["against_expected"]],
            "losses": loss,
            "ranks": rk,
            "economics": econ,
        },
        sensitivity={
            "beta": sens_beta,
            "programs": sens_prog,
            "net_at_defaults": sens_econ,
            "legacy_ols_on_our_rows": legacy_ours,
        },
        parity=par,
        model_extra=study_model,
        extra=study_top,
        alternatives={
            "D14: rows unweighted": d14,
            "D14 with inverse-variance weights": sens["D14 with inverse-variance weights"],
            "meta, sampling variance from the pooled CV": sens["sampling variance from the pooled CV"],
            "meta, trial × cut in place of the harvest event": sens[
                "trial × cut in place of the harvest event"
            ],
        },
        notes=[
            "Program: the fungicide applied before each cut; insecticides ignored (ingest, D14).",
            "interval_unlabelled is a nuisance fixed effect for trials that do not label their cutting"
            " interval; the published terms are the other three (evaluate it at 0).",
            "field_sd = sqrt(the groupings' variances + residual heterogeneity): a new field's deviation from its"
            " program's line, the trials' sampling error left out (D16).",
            "theta is defoliation θ. theta_rfq (treated / non-treated RFQ) is reported only: the model has no RFQ"
            " term (D24); `rfq_term` is that term's coefficient in the sensitivity fit with it.",
        ],
    )
    fit_json["theta_rfq"] = {"mu": th_rfq.mu, "mu_se": th_rfq.mu_se, "tau": th_rfq.tau, "notes": th_rfq.notes}
    sb = sens_beta.set_index("fit")
    fit_json["rfq_term"] = {
        "coefficient": _f(sens[WITH_RFQ].beta["rfq"]),
        "se": _f(np.sqrt(sens[WITH_RFQ].cov_beta.loc["rfq", "rfq"])),
        "intercept_se_with": _f(sb.loc[WITH_RFQ, "intercept_se"]),
        "intercept_se_without": _f(sb.loc["main", "intercept_se"]),
    }
    fit_json["rows_without_rfq"] = {
        "required": REQUIRE_RFQ,
        "rows": int(left["rows"].get("no RFQ", 0)),
        "trials": int(left["trials"].get("no RFQ", 0)),
        "rows_in_sensitivity_fit": int(len(every) - len(m)),  # those of programs with a θ
        "mean_benefit": _f(every.loc[every["rfq_check"].isna(), "yield_benefit"].mean()),
        "mean_benefit_fit_rows": _f(m["yield_benefit"].mean()),
    }
    site = m["trial_id"].str.replace(r"^\d+_", "", regex=True).str.replace(r"_\d+$", "", regex=True)
    fit_json["sites"] = [
        {"site": k, "trials": int(g["trial_id"].nunique()), "rows": len(g)}
        for k, g in sorted(m.groupby(site), key=lambda kv: -len(kv[1]))
    ]
    for prog in fit_json["programs"]:
        p = prog["name"]
        prog["published_terms"] = TERMS
        prog["published_covariance"] = lmm.coefficient_cov[p].loc[TERMS, TERMS].to_numpy().tolist()
        prog["rates"] = rates.get(p, {})
        prog["observed_ranges"] = ranges.get(p)
    fit_json["excluded_units"] = [[*k, v] for k, v in SUSPECT_UNITS.items()]
    nc = negative_controls()
    pm.add_to_fit_json(fit_json, pub, diag, nc)
    fit_json["model"]["programs_without_theta"] = dropped

    sections = build_report(
        d14,
        best,
        raw,
        m,
        left,
        data,
        rates,
        tried,
        lmm,
        th_def,
        th_rfq,
        sg,
        sw,
        loss,
        rk,
        econ,
        sens_beta,
        sens_prog,
        sens_econ,
        legacy_ours,
        par,
        published,
        fit_json["rows_without_rfq"],
    )
    note = (
        "**Alfalfa.** At the defaults (1 t/A × $150) no program pays in any class; at 2 t/A × $300, net $/A "
        "(chance to break even):\n\n" + report.md_table(report.class_table(class_econ_2t), 3)
    )
    sections = report.insert_after(
        sections,
        "Model",
        report.study_sections(
            st,
            note,
            report.class_table(class_econ),
            unit="% defoliation",
            cal=cal,
            plaus=plaus,
            yield_unit="t/A",
            real=real,
        ),
    )
    sections = {
        "What D21 changed": pm.d21_section(pub, diag, nc)
        + (
            f"\nPrograms without a θ (fewer than 2 trials with the measure), left out of the fit: {', '.join(dropped)}.\n"
            if dropped
            else ""
        ),
        **sections,
    }
    out = report.write(CROP, fit_json, sections)
    return {"out": out, "fit": lmm, "published": published, "econ": econ}


def _f(v) -> float | None:
    return None if v is None or not np.isfinite(v) else float(v)


def with_suspect(raw: pd.DataFrame, kinds, labels) -> pd.DataFrame:
    saved = dict(SUSPECT_UNITS)
    SUSPECT_UNITS.clear()
    try:
        rows, _ = prepare.assign(raw, lambda r: classify(r, kinds, labels))
    finally:
        SUSPECT_UNITS.update(saved)
    return rows


def structures(m: pd.DataFrame) -> pd.DataFrame:
    """The program-level random structures tried, by REML criterion (same fixed effects: comparable)."""
    out = []
    for random, cov in (
        (["intercept"], "diagonal"),
        (["intercept", "defoliation"], "diagonal"),
        (["intercept", "defoliation"], "unstructured"),
        (["intercept", "duration_40", "defoliation"], "diagonal"),
        (["intercept", "duration_40", "defoliation"], "unstructured"),
    ):
        f = fit(m, random, cov)
        k = len(f.theta) + (0 if isinstance(f, MetaFit) else 1)  # lmm profiles σ² out of θ
        G = f.program_cov.to_numpy()
        out.append(
            {
                "program random": " + ".join(random),
                "G": cov,
                "variance params": k,
                "REML crit": f.reml,
                "AIC": f.reml + 2 * k,
                "program SDs": ", ".join(f"{c} {np.sqrt(G[i, i]):.2g}" for i, c in enumerate(random)),
                "at zero": "; ".join(yield_model.boundary(f)),
                "trial SD": np.sqrt(f.group_var["trial"]),
                "residual SD": np.sqrt(f.sigma2),
                "converged": f.converged,
            }
        )
    return pd.DataFrame(out)


def economics(f: LmmFit, dsg, published, legacy, app_inputs, defaults, best=None) -> pd.DataFrame:
    """Expected net benefit at the app's defaults, as `cpn_roi.roi.economics` computes it: revenue ·
    benefit − (product cost + application cost); breakeven probability with field_sd (D8). With `best`
    (the most favourable observed inputs), the benefit there and its net at the defaults and at 2 t × $300."""
    revenue = app_inputs["yield"] * app_inputs["price"]
    out = []
    for p in published:
        lp = legacy.get(p) or legacy.get({v: k for k, v in LEGACY_NAMES.items()}.get(p, ""))
        cost = (lp["default_cost"] if lp else np.nan) + app_inputs["application_cost"]
        mean, se = f.predict(p, dsg(p, defaults)[:, : len(f.fixed)])  # without the nuisance column if absent
        fsd = float(f.field_sd_at(defaults["defoliation"])) if hasattr(f, "field_sd_at") else f.field_sd
        sd = float(np.sqrt(se[0] ** 2 + fsd**2))
        prob = 1 - NormalDist().cdf((cost / revenue - mean[0]) / sd) if np.isfinite(cost) else np.nan
        out.append(
            {
                "program": p,
                "cost": cost,
                "benefit_%": 100 * mean[0],
                "lo95_%": 100 * (mean[0] - Z95 * se[0]),
                "hi95_%": 100 * (mean[0] + Z95 * se[0]),
                "net": revenue * mean[0] - cost,
                "net_lo95": revenue * (mean[0] - Z95 * se[0]) - cost,
                "net_hi95": revenue * (mean[0] + Z95 * se[0]) - cost,
                "p_breakeven": prob,
                "breakeven_revenue": cost / mean[0] if mean[0] > 0 else np.nan,
            }
        )
        if best is not None:
            top = f.predict(p, dsg(p, best)[:, : len(f.fixed)])[0][0]
            out[-1] |= {
                "best_benefit_%": 100 * top,
                "best_net": revenue * top - cost,
                "best_net_2t_300": 600 * top - cost,
            }
    return pd.DataFrame(out)


def per_program_ols(m: pd.DataFrame, published: list[str], legacy: dict) -> pd.DataFrame:
    """The legacy model (per-program OLS, legacy terms) on our rows: labelled-interval rows only (the
    legacy's missing duration dropped the rest), and all rows with the nuisance indicator."""
    out = []
    names = set(published) | {LEGACY_NAMES.get(n, n) for n in legacy}
    for scope, sub, nuis in (
        ("labelled interval", m[m["interval_unlabelled"] == 0], False),
        ("all rows", m, True),
    ):
        for p, g in sub.groupby("published"):
            if p not in names:
                continue
            o = ols(design_matrix(g, nuis, rfq=True), g["yield_benefit"])
            r = {"rows": scope, "program": p, "n": o["n"], "trials": g["trial_id"].nunique()}
            if o["estimable"]:
                r |= {t: o["coef"][t] for t in LEGACY_TERMS}
                r |= {"se_intercept": float(np.sqrt(o["cov"].loc["intercept", "intercept"]))}
                r |= {"resid_sd_ddof1": o["resid_sd_ddof1"], "sigma": o["sigma"]}
            out.append(r)
    return pd.DataFrame(out)


def legacy_row_status(keep: pd.DataFrame, every: pd.DataFrame, fitted: pd.DataFrame) -> pd.DataFrame:
    """Each legacy fit row against ours: the same unit (trial, cut, interval, variety or class) and
    program, then the treated and check means."""
    ids = pd.read_csv(ingest.DATA / "alfalfa-foliar" / "trials.csv", dtype=str).set_index("trial_id")
    legacy_id = ids["legacy_id"].str.replace(r" \(trial .*\)$", "", regex=True)
    ev = every.assign(legacy=every["trial_id"].map(legacy_id), fitted=every.index.isin(fitted.index))
    out = []
    for r in keep.to_dict("records"):
        mt = re.match(r"(.+)_cut(\d) Duration (\d+) (.*)", str(r["trial"]))
        if not mt:
            out.append({"trial": r["trial"], "fungicide": r["fungicide"], "status": "legacy unit not parsed"})
            continue
        lid, cut, dur, var = mt[1], int(mt[2]), float(mt[3]), mt[4]
        unit = ev[
            (ev["legacy"] == lid)
            & (ev["harvest"] == cut)
            & (ev["cutting_interval_days"] == dur)
            & (ev["hybrid_variety"].fillna("").str.startswith(var) | (ev["alfalfa_class"] == var))
        ]
        cand = unit[unit["published"] == r["fungicide"].replace("+", " + ")]
        hit = cand[np.isclose(cand["yield_treated"], r["imperial_yield_treatment"], atol=1e-3)]
        if len(hit) == 1:
            h = hit.iloc[0]
            same_check = np.isclose(h["yield_check"], r["imperial_yield_control"], atol=1e-3)
            status = "same means" if same_check else "check mean differs"
            status = f"in both, {status}" if h["fitted"] else "left out here (suspect unit)"
        elif len(cand) > 1:
            pooled = (cand["yield_treated"] * cand["yield_treated_n"]).sum() / cand["yield_treated_n"].sum()
            same = np.isclose(pooled, r["imperial_yield_treatment"], atol=1e-3)
            status = "legacy pooled rates we keep apart (DI10)" if same else "several of ours, none matches"
        else:
            status = "no row of ours with this program and mean"
        out.append({"trial": r["trial"], "fungicide": r["fungicide"], "status": status})
    return pd.DataFrame(out)


def parity(m, every, lmm, th_def, th_rfq, legacy, legacy_ours) -> dict:
    """Legacy parameters vs ours, with the legacy fit reproduced on its own rows, the legacy model on our
    rows (the data change) and our model on our rows (the model change)."""
    out: dict = {}
    rows = []
    for name, lp in legacy.items():
        ours = LEGACY_NAMES.get(name, name)
        has = ours in lmm.programs
        lo = legacy_ours[(legacy_ours["rows"] == "labelled interval") & (legacy_ours["program"] == ours)]
        for i, t in enumerate(LEGACY_TERMS):
            mine = has and t in TERMS  # our model has no RFQ term (D24)
            rows.append(
                {
                    "program": name,
                    "term": t,
                    "legacy": lp["coefficients"][t],
                    "legacy_se": float(np.sqrt(lp["covariance"][i][i])),
                    "legacy model, our rows": float(lo[t].iloc[0]) if len(lo) and t in lo else np.nan,
                    "ours": lmm.coefficients.loc[ours, t] if mine else np.nan,
                    "ours_se": float(np.sqrt(lmm.coefficient_cov[ours].loc[t, t])) if mine else np.nan,
                }
            )
    out["coefficients"] = pd.DataFrame(rows)
    out["theta"] = pd.DataFrame(
        [
            {
                "program": name,
                "defoliation θ legacy": lp["defoliation_theta"],
                "defoliation θ ours": _get(th_def.table, LEGACY_NAMES.get(name, name), "theta"),
                "defoliation θ ours raw": _get(th_def.table, LEGACY_NAMES.get(name, name), "theta_raw"),
                "RFQ θ legacy": lp["rfq_theta"],
                "RFQ θ ours": _get(th_rfq.table, LEGACY_NAMES.get(name, name), "theta"),
                "RFQ θ ours raw": _get(th_rfq.table, LEGACY_NAMES.get(name, name), "theta_raw"),
                "residual SD legacy": lp["residual_sd"],
                "field SD ours": lmm.field_sd,
            }
            for name, lp in legacy.items()
        ]
    )
    if not LEGACY_ROWS.is_file():
        out["legacy_rows"] = "legacy per-trial dataset not found (trial-data/data/…/reference/)"
        return out
    ref = pd.read_csv(LEGACY_ROWS, na_values=["MISSING_VALUE"])
    keep = ref.groupby("fungicide").filter(lambda x: len(x) >= 4)
    terms = ["duration", "defoliation_treatment", "defoliation_control", "rfq_treatment", "rfq_control"]
    labelled = keep[keep["imperial_yield_control"].notna() & keep["duration"].notna()]
    no_defol = labelled[labelled["defoliation_treatment"].isna()]
    usable = labelled.dropna(subset=terms)
    keep = usable[usable["disease_severity_treatment"].notna()]
    nd = legacy_row_status(no_defol, every, m)["status"]
    out["legacy_without_defoliation"] = {
        "rows": len(no_defol),
        "in our fit": int(nd.str.startswith("in both").sum()),
        "rates kept apart here": int(nd.str.contains("DI10").sum()),
    }
    repro = []
    for f, g in keep.groupby("fungicide"):
        name = "Aproach fb Fontelis" if f == "Aproach+Fontelis" else f
        if name not in legacy:
            continue
        x = pd.DataFrame(
            {
                "intercept": 1.0,
                "duration_40": (g["duration"] == 40).astype(float),
                "defoliation": g["defoliation_control"] - g["defoliation_treatment"],
                "rfq": g["rfq_treatment"] - g["rfq_control"],
            }
        )
        o = ols(x, g["imperial_yield_treatment"] / g["imperial_yield_control"] - 1)
        lp = legacy[name]
        repro.append(
            {"program": name, "n": o["n"]}
            | {
                "max |coef − params|": max(abs(o["coef"][t] - lp["coefficients"][t]) for t in LEGACY_TERMS),
                "residual SD (ddof 1)": o["resid_sd_ddof1"],
                "params residual_sd": lp["residual_sd"],
                "OLS sigma": o["sigma"],
            }
        )
    out["legacy_reproduced"] = pd.DataFrame(repro)
    out["legacy_row_status"] = legacy_row_status(keep, every, m)
    status = out["legacy_row_status"]["status"]
    out["legacy_rows"] = (
        pd.Series(status).value_counts().rename_axis("legacy fit row").reset_index(name="rows")
    )
    out["legacy_fit"] = {
        "rows_without_severity_filter": len(usable),
        "rows": len(keep),
        "trials": int(keep["trial"].str.extract(r"^(\d+)_")[0].nunique()),
        "units": int(keep["trial"].nunique()),
    }
    return out


def _get(t: pd.DataFrame, p: str, c: str) -> float:
    return float(t.loc[p, c]) if p in t.index else np.nan


# ── the report ──


def build_report(
    d14,
    best,
    raw,
    m,
    left,
    data,
    rates,
    tried,
    lmm,
    th_def,
    th_rfq,
    sg,
    sw,
    loss,
    rk,
    econ,
    sens_beta,
    sens_prog,
    sens_econ,
    legacy_ours,
    par,
    published,
    rows_without_rfq,
) -> dict:
    info = json.loads((ingest.BUILD / CROP / "ingest.json").read_text())
    s: dict = {}
    s["Data and exclusions"] = (
        f"Ingest: {info['rows']} rows, {info['trials']} trials, {info['programs']} ingest programs. Insecticides"
        " are treated as absent (D14): "
        + "; ".join(f"{k}: {v}" for k, v in info["dropped"].items() if "insecticide" in k)
        + ". Every row's program is the fungicide applied before its cut (all rows have an application"
        " timed 'before cut N' for their cut).\n\n"
        f"Fit rows: {len(m)} rows, {m['trial_id'].nunique()} trials, {m['year'].nunique()} years"
        f" ({int(m['year'].min())}–{int(m['year'].max())}), {m['state'].nunique()} state (WI;"
        f" {m['trial_id'].str.contains('Arlington').mean():.0%} of rows at Arlington). Rows by cutting interval:"
        f" 30-day {int((m['cutting_interval_days'] == 30).sum())}, 40-day"
        f" {int((m['cutting_interval_days'] == 40).sum())}, unlabelled {int(m['interval_unlabelled'].sum())}"
        " (the labelled ones are three trials: 2015 Arlington 2, 2016 Arlington, 2017 Arlington 2).\n\n"
        "Rows left out, by reason:\n"
    )
    s["Data and exclusions"] += report._md_table(left.reset_index())
    s["Programs"] = (
        "Per program (the published name is the fungicide before the cut), with D14's flags: publish at"
        " ≥ 5 trials and ≥ 2 years, thin under 10 trials. Ranges are the non-treated (check) values.\n\n"
        + report._md_table(
            data.reset_index()[
                [
                    "published",
                    "rows",
                    "trials",
                    "years",
                    "first_year",
                    "last_year",
                    "rows_30d",
                    "rows_40d",
                    "rows_unlabelled",
                    "rows_rate_unit_unknown",
                    "severity_check_min",
                    "severity_check_max",
                    "yield_check_min",
                    "yield_check_max",
                    "publish",
                    "thin",
                ]
            ]
        )
        + "\nRates pooled per program (rows by rate; no unit = not recorded, A2):\n\n"
        + "\n".join(f"- {p}: {r}" for p, r in rates.items())
        + "\n"
    )
    beta = pd.DataFrame(
        {
            "beta": lmm.beta,
            "se": np.sqrt(np.diag(lmm.cov_beta)),
        }
    ).assign(lo95=lambda d: d["beta"] - Z95 * d["se"], hi95=lambda d: d["beta"] + Z95 * d["se"])
    G = lmm.program_cov
    s["Model"] = (
        "Response: treated / check − 1 per cut. Fixed: intercept (labelled 30-day cutting), duration_40,"
        " defoliation ((1 − θ) · non-treated defoliation, %), interval_unlabelled (nuisance). No RFQ term since"
        " D24 (the sensitivity section has the fit with it)."
        f" Program random coefficients, {prepare.RANDOM_WORDS} and residual heterogeneity, each row with its"
        " known sampling covariance (the meta-analytic model, D16), REML.\n\n"
        "Program-level structures tried (same fixed effects, so the REML criteria compare; AIC = criterion +"
        " 2 × variance parameters):\n\n"
        + report._md_table(tried)
        + "\nChosen: intercept + defoliation, diagonal (D14's random intercept and slope). The defoliation-slope"
        " variance is estimated at zero, so programs share the slope and the fit equals the random-intercept"
        " one; an unstructured 2×2 G or more random terms do not improve the criterion enough to count (AIC).\n\n"
        "β (common coefficients):\n\n"
        + report._md_table(beta.reset_index(names="term"), 4)
        + "\nG (program covariance): "
        + ", ".join(f"Var({c}) = {G.loc[c, c]:.3g} (SD {np.sqrt(G.loc[c, c]):.3g})" for c in G.index)
        + ".\n\n"
        + report.model_text(lmm, d14)
        + f"- n = {lmm.n}, REML criterion {lmm.reml:.3f}, converged: {lmm.converged}.\n"
    )
    ct = coef_table(lmm, lmm.programs)
    th = (
        th_def.table[["rows", "trials", "theta_raw", "se_raw", "theta", "se"]]
        .add_prefix("defol_")
        .join(th_rfq.table[["rows", "trials", "theta_raw", "theta", "se"]].add_prefix("rfq_"), how="outer")
    )
    th["defol_lo95"] = np.exp(th_def.table["log_theta"] - Z95 * th_def.table["log_se"])
    th["defol_hi95"] = np.exp(th_def.table["log_theta"] + Z95 * th_def.table["log_se"])
    th["rfq_lo95"] = np.exp(th_rfq.table["log_theta"] - Z95 * th_rfq.table["log_se"])
    th["rfq_hi95"] = np.exp(th_rfq.table["log_theta"] + Z95 * th_rfq.table["log_se"])
    s["Coefficients and θ"] = (
        "Per program: β + its predicted deviation, 95% intervals from the prediction-error covariance"
        " (published programs first; the rest were in the fit but do not meet D14).\n\n"
        + report._md_table(
            ct.assign(published=ct["program"].isin(published)).sort_values(
                ["published", "program"], ascending=[False, True]
            ),
            4,
        )
        + f"\nθ: defoliation (treated / non-treated defoliation; pooled on the log scale, μ = {np.exp(th_def.mu):.3f},"
        f" τ = {th_def.tau:.3f}) and RFQ (treated / non-treated RFQ; μ = {np.exp(th_rfq.mu):.4f}, τ = {th_rfq.tau:.4f})."
        f" From every row of the program with the measure. 95% intervals on the log scale. RFQ's θ is reported"
        " only: fungicide changes RFQ by under 1%, which is why the model has no RFQ term (D24).\n\n"
        + report._md_table(th.reset_index(names="program"), 4)
        + "\n"
        + "\n".join(f"- {n}" for n in th_def.notes + th_rfq.notes)
        + "\n"
    )
    sweep_tab = sw.pivot_table(index=["input", "value"], columns="program", values="benefit").reset_index()
    s["Checks"] = (
        "Signs against the common fit or the expectation (duration_40 +, defoliation +), 95%"
        " intervals:\n\n"
        + report._md_table(sg[sg["against_common"] | sg["against_expected"]], 4)
        + "\nSweeps of each input over its observed range with the app's defaults otherwise (defoliation 5%,"
        " 30-day), published programs, proportional benefit:\n\n"
        + report._md_table(sweep_tab, 3)
        + "\nPredicted yield loss (L19):\n\n"
        + report._md_table(loss, 4)
        + "\nRank changes of 2 or more places across an input (L25):\n\n"
        + report._md_table(rk)
        + "\nAt the app's defaults (1 dry t/A, $150/t, $10 application, defoliation 5%, 30-day;"
        " product costs from the legacy parameters), as `cpn_roi.roi.economics` computes it (L26). `best_*`:"
        f" at the most favourable observed inputs ({best['defoliation']:g}% non-treated defoliation, 40-day),"
        " at the default revenue and at 2 t/A × $300/t:\n\n" + report._md_table(econ, 4)
    )
    s["Sensitivity"] = (
        f"`{WITH_RFQ}`: the published form until D24, with the term (θ_rfq − 1) · non-treated RFQ (its coefficient"
        " in the `rfq` column; net benefits at RFQ 150): compare `intercept_se` with the main fit's."
        f" `{WITH_ROWS}`: the rows that have yield and defoliation but no RFQ, which the main fit still leaves"
        " out (`REQUIRE_RFQ`, Q16).\n\n"
        "Common coefficients and variance components:\n\n"
        + report._md_table(sens_beta, 4)
        + "\nPublished programs' coefficients:\n\n"
        + report._md_table(sens_prog, 4)
        + "\nExpected net benefit at the app's defaults ($/acre):\n\n"
        + report._md_table(sens_econ, 3)
        + "\nThe legacy model (per-program OLS) on our rows:\n\n"
        + report._md_table(legacy_ours, 4)
    )
    p = par
    parity_txt = ""
    if isinstance(p.get("legacy_rows"), pd.DataFrame):
        lf = p["legacy_fit"]
        parity_txt += (
            f"Legacy fit rows: {lf['rows']} rows from {lf['trials']} trials ({lf['units']} trial × cut × interval"
            f" × variety units; without the accidental disease-severity filter, {lf['rows_without_severity_filter']}"
            " rows of the legacy dataset had every model term). Reproduced from the legacy per-trial dataset"
            " with the legacy filters:\n\n"
            + report._md_table(p["legacy_reproduced"], 4)
            + "\nThe legacy fit rows against ours:\n\n"
            + report._md_table(p["legacy_rows"])
            + f"\nRows now in that the legacy could not use: {p['legacy_without_defoliation']['rows']} rows of the"
            " three labelled trials have no defoliation in the legacy dataset (mostly 30-day cuttings with"
            " little disease); the clean data have it, and"
            f" {p['legacy_without_defoliation']['in our fit']} of them are in our fit"
            f" ({p['legacy_without_defoliation']['rates kept apart here']} more are Aproach rates we keep"
            f" apart). Our fit adds the {m.loc[m['interval_unlabelled'] == 1, 'trial_id'].nunique()} trials"
            f" that do not label a cutting interval ({int(m['interval_unlabelled'].sum())} rows).\n"
        )
    else:
        parity_txt += str(p.get("legacy_rows")) + "\n"
    parity_txt += (
        "\nCoefficients: legacy params, the legacy model on our labelled-interval rows (the data change), and"
        " our model (the model change):\n\n"
        + report._md_table(p["coefficients"], 4)
        + "\nθ and residual SD:\n\n"
        + report._md_table(p["theta"], 4)
    )
    s["Parity"] = parity_txt
    sb = sens_beta.set_index("fit")
    s["Open questions"] = OPEN_QUESTIONS.format(
        rfq_n=rows_without_rfq["rows"],
        rfq_rows=rows_without_rfq["mean_benefit"],
        fit_rows=rows_without_rfq["mean_benefit_fit_rows"],
        rfq_shift=sb.loc[WITH_ROWS, "intercept"] - sb.loc["main", "intercept"],
        shift=sb.loc["suspect unit kept", "intercept"] - sb.loc["main", "intercept"],
        field=sb.loc["main", "field_sd"],
        field_kept=sb.loc["suspect unit kept", "field_sd"],
    )
    return s


OPEN_QUESTIONS = """\
- **The rows without RFQ** (Q16). {rfq_n} rows of two trials (2014 Arlington, 2015 Arlington) have
  yield and defoliation but no RFQ. They were left out because the model had an RFQ term; it no longer
  has (D24), and they are still out (`REQUIRE_RFQ`) because they would change the evidence: their mean
  benefit is {rfq_rows:+.1%} against {fit_rows:+.1%} for the fit's rows, at little defoliation, and none
  labels its cutting interval. Let in, the common intercept moves by {rfq_shift:+.3f} (sensitivity). The
  third trial these rows came from, "2014 Arlington 2", turned out to be a copy of three of 2014
  Arlington's treatments, plot for plot, and is no longer curated (trial-data DI49).
- **The 30/40-day labels.** Only three trials (2015–2017) label a cutting interval, and their harvest dates
  do not show 30 vs 40 days between cuts: both regimes have the same days since the last harvest (≈ 41 in
  2015–16, 36 in 2017); the 40-day plots are cut 8–11 days later at every cut. What does the label measure
  (regrowth age at the first cut? days from application?), and should the other trials count as 30-day
  (the sensitivity fit) or stay apart (the main fit)? This decides the app's 30-day intercept.
- **The suspect check plot** (2016 Arlington cut 3, 30-day, DKA40-51RR, rep 2: 4.50 T/A among 0.5–0.9)
  makes its unit's 7 rows read −50% benefit. It is in the legacy dataset (check mean 1.638) but not in the
  legacy fit, which had no defoliation for that unit; ours has, so it would enter. Kept, it moves the
  intercept by {shift:+.3f} and the field SD from {field:.3f} to {field_kept:.3f} (sensitivity): the plot
  inflates its unit's MSE, so the meta-analytic model gives the unit little weight (under D14's unweighted
  rows it lowered every intercept by about 0.035 and raised σ from 0.081 to 0.115). The station's own
  workbook records the plot's wet weight as 80 lb among 9–15 lb (an 8.0?), so the value is the field
  record's, not a copying error (trial-data DI49); still to the trial team.
- **"Aproach fb Fontelis"** in the app is a tank mix (Aproach 6 + Fontelis 14 fl oz/A in one pass before
  each cut, by the 2015–16 protocol; 2018's is Aproach 6 + Fontelis 6), not a sequence: one application per
  cut, not two.
- **Rates.** Aproach 6, 9 and 12 fl oz/A pooled (label 6–12); Fontelis 1.5 is pt/A by the protocol (24 fl
  oz/A), 1.0 (2013) still without a unit (A2); the app labels Fontelis 16 fl oz/A. 2018's Fontelis 6 fl oz/A
  is below the label, so that trial's Aproach + Fontelis rows leave the fit.
- **Trials.** All but four trials are at Arlington; "Arlington" and "Arlington 2" in one year are separate
  experiments at one site-year, so the trial counts overstate the independent environments.
"""


def main(argv: list[str]) -> int:
    res = run()
    print(f"alfalfa: {res['fit'].n} rows; published {res['published']} → {res['out']}")
    print(res["econ"].round(3).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
