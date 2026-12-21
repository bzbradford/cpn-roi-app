"""D27's tests, exploratory: corn's yield model with each row's θ from its trial unit's disease mix.

    uv run python -m pipeline.fit.explore.corn_disease_mix

Compares the published form fitted with the pooled θ_p (as published) and with the mix θ_row (D27 (1)):
coefficients, calibration, leave-trial-out log score (D27 (2)), and the main fitted disease × the disease
term as a moderator on the mix fit (D27 (3)). Writes pipeline/build/corn/disease_mix.md and .json.
Not on the pipeline's path: the rules it applies are D27's, the outcome decides what the pipeline does.
"""

from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from pipeline import ingest
from pipeline.fit import corn, prepare, response
from pipeline.fit import published as pm
from pipeline.fit.efficacy import _key
from pipeline.fit.report import md_table
from pipeline.fit.theta import ThetaFit

OUT = ingest.BUILD / "corn"


def efficacy_thetas(
    shares: dict[str, float] | None = None,
) -> tuple[dict[str, ThetaFit], list[str], dict[str, str]]:
    """θ by fitted disease from the efficacy fit, and (with `shares`, the fit rows' mean share of each fitted
    disease) `severity:mix`, the program's θ over that mix on the same scale: exp(Σ_d s_d log θ_p,d), its SE
    by the delta method with the diseases' estimates taken as independent (an approximation)."""
    ej = json.loads((OUT / "efficacy.json").read_text())
    names = {d["id"]: d["name"] for d in ej["diseases"]}
    cells = pd.DataFrame(ej["cells"])
    out = {}
    logs, ses = {}, {}
    for did in names:
        c = cells[cells["disease_id"] == did].set_index("program")
        table = pd.DataFrame({"theta": c["theta"], "se": c["theta"] * c["log_se"], "trials": c["trials"]})
        out[f"severity:{did}"] = ThetaFit(table, float("nan"), float("nan"), float("nan"), [])
        logs[did], ses[did] = c["log_theta"], c["log_se"]
    if shares:
        tot = sum(shares.values())
        lm = sum(shares[d] / tot * logs[d] for d in names)
        ls = np.sqrt(sum((shares[d] / tot * ses[d]) ** 2 for d in names))
        table = pd.DataFrame({"theta": np.exp(lm), "se": np.exp(lm) * ls})
        out["severity:mix"] = ThetaFit(table, float("nan"), float("nan"), float("nan"), [])
    return out, list(names), names


def mix_weights(rows: pd.DataFrame, fitted: dict[str, str]) -> pd.DataFrame:
    """Per row: w:<id> for each fitted disease and w:other, from its unit's non-treated named severities."""
    dz = ingest.load_diseases("corn")
    dz = dz[dz["disease"] != "total foliar"]
    keys = ["trial_id", *ingest.UNIT[1:]]
    for k in keys:
        dz[k] = _key(dz[k])
    dz["unit"] = dz[keys].agg("|".join, axis=1)
    chk = dz.groupby(["unit", "disease"])["severity_check"].first().unstack(fill_value=0.0).clip(lower=0)
    by_name = {v: k for k, v in fitted.items()}
    w = pd.DataFrame(index=chk.index)
    total = chk.sum(axis=1)
    for name in chk.columns:
        col = f"w:{by_name[name]}" if name in by_name else "w:other"
        w[col] = w.get(col, 0.0) + chk[name]
    w = w.div(total.where(total > 0), axis=0)
    r = rows.copy()
    unit = r[keys].apply(_key).agg("|".join, axis=1)
    cols = [f"w:{k}" for k in fitted] + ["w:other"]
    for c in cols:
        r[c] = unit.map(w[c]) if c in w else 0.0
    has = r[cols].notna().any(axis=1) & (r[cols].fillna(0).sum(axis=1) > 0)
    r.loc[~has, cols] = 0.0
    r.loc[~has, "w:other"] = 1.0
    r[cols] = r[cols].fillna(0.0)
    return r


def mix_covariates(ids: list[str]):
    def covariates(rows: pd.DataFrame, theta: dict[str, pd.Series]) -> pd.DataFrame:
        out = rows.copy()
        for c in ("severity_treated", "disease_diff"):
            if f"{c}_obs" not in out and c in out:
                out[f"{c}_obs"] = out[c]
        pooled = out["published"].map(theta["severity:mix"]).to_numpy(float)
        t = out["w:other"].to_numpy(float) * pooled
        for i in ids:
            th = out["published"].map(theta[f"severity:{i}"]).to_numpy(float)
            th = np.where(np.isfinite(th), th, pooled)
            t = t + out[f"w:{i}"].to_numpy(float) * th
        s = out["severity_check"].to_numpy(float)
        out["severity_treated"] = t * s
        out["disease_diff"] = (1.0 - t) * s / 100
        out["theta_row"] = t
        return out

    return covariates


def main(argv: list[str]) -> int:
    kept, _, _ = corn.load_rows()
    kept = prepare.responses(kept)
    data = prepare.describe(kept, inputs=("severity_check", "yield_check", "disease_diff", "yield_benefit"))
    rows = kept[kept["published"].isin(list(data.index[data["publish"]]))].reset_index(drop=True)
    rows = corn.add_moderators(rows, ingest.read_export(corn.SYSTEM)[0])
    fj = json.loads((OUT / "fit.json").read_text())
    form = response.form_from_spec(fj["model"]["form"]["spec"])
    _, ids, names = efficacy_thetas()
    rows = mix_weights(rows, names)
    shares = {i: float(rows[f"w:{i}"].mean()) for i in ids}
    eff, _, _ = efficacy_thetas(shares)

    base = corn.spec(form)
    pub0 = pm.fit(base, rows, gradients=False)
    mix = pm.Spec(
        **{**base.__dict__, "thetas": lambda r: {**base.thetas(r), **eff}, "covariates": mix_covariates(ids)}
    )
    pub1 = pm.fit(mix, rows, gradients=False)

    out: dict = {"rows": len(pub1.rows), "trials": int(pub1.rows["trial_id"].nunique())}
    w = pub1.rows[[f"w:{i}" for i in ids] + ["w:other"]]
    out["weight_share"] = {c: float(w[c].mean()) for c in w.columns}
    out["rows_all_other"] = int((w["w:other"] == 1).sum())
    tr = pub1.rows
    out["theta_row_vs_pooled"] = {
        "corr": float(np.corrcoef(tr["theta_row"], tr["published"].map(pub0.theta["severity"]))[0, 1]),
        "mean_abs_diff": float((tr["theta_row"] - tr["published"].map(pub0.theta["severity"])).abs().mean()),
    }

    S = prepare.benefit_sampling_cov(pub1.rows, variance="moderated")
    cmp_rows = []
    fits = {}
    for name, pub in (("pooled θ", pub0), ("mix θ", pub1)):
        f = pub.fit
        ml = response.fit_form(pub.rows, form, S, method="ML")
        lo = response.loto(f)
        X = base.design(pub.rows).reindex(columns=f.fixed)
        cal = response.calibration(f, pub.rows, X, corn.CLASS_CUTS, corn.CLASS_LABELS)
        fits[name] = (f, lo)
        cmp_rows.append(
            {
                "covariate": name,
                "b0": float(f.beta["intercept"]),
                "b1": float(f.beta["disease_diff"]),
                "b1_se": float(np.sqrt(f.cov_beta.loc["disease_diff", "disease_diff"])),
                "field_sd": float(f.field_sd),
                "ml_aic": float(ml.aic),
                "loto_log_score": float(lo.log_score),
                "calibration_p": float(cal.p),
                "calibration_passed": bool(cal.passed),
                "failures": "; ".join(cal.failures),
            }
        )
    cmp = pd.DataFrame(cmp_rows)
    # the API's default (disease unknown): every row at the program's mix θ
    unk = pub1.rows.copy()
    for i in ids:
        unk[f"w:{i}"] = 0.0
    unk["w:other"] = 1.0
    unk = mix.covariates(unk, pub1.theta)
    Xu = base.design(unk).reindex(columns=pub1.fit.fixed)
    cal_u = response.calibration(pub1.fit, unk, Xu, corn.CLASS_CUTS, corn.CLASS_LABELS)
    out["calibration_unknown"] = {
        "p": float(cal_u.p),
        "passed": bool(cal_u.passed),
        "failures": cal_u.failures,
    }
    out["calibration_unknown_classes"] = (
        cal_u.classes[["class", "environments", "observed", "predicted", "gap", "z"]].to_dict("records")
        if "environments" in cal_u.classes
        else cal_u.classes.to_dict("records")
    )
    gain, gain_se, unscored = fits["mix θ"][1].diff(fits["pooled θ"][1])
    out["comparison"] = cmp.to_dict("records")
    out["loto_mix_minus_pooled"] = {"gain": gain, "se": gain_se, "unscored": unscored}
    out["adopt_mix"] = bool(cmp.loc[1, "calibration_passed"] and gain > -2 * gain_se)

    # D27 (3): the main fitted disease × the disease term, on the mix fit
    main_d = np.where(
        w[[f"w:{i}" for i in ids]].max(axis=1) > 0,
        w[[f"w:{i}" for i in ids]].idxmax(axis=1).str[2:],
        "other",
    )
    ref = ids[0]
    dd = form.columns(pub1.rows)["disease_diff"].to_numpy()
    terms = {
        f"{lvl} × dd": (main_d == lvl).astype(float) * dd
        for lvl in [*ids, "other"]
        if lvl != ref and (main_d == lvl).any()
    }
    mt = response.moderator_test(pub1.rows, form, S, terms)
    passes = mt["d_aic"] <= -4 and mt["loto_gain"] >= 2 * mt["loto_gain_se"]
    out["disease_slope"] = {k: v for k, v in mt.items() if k != "fit"} | {
        "reference": ref,
        "adopted": bool(passes),
    }
    out["disease_slope"]["main_disease_rows"] = pd.Series(main_d).value_counts().to_dict()

    # per program: published-style coefficients side by side, θ_p vs the efficacy θ by disease
    coef = pd.DataFrame(
        {
            "b1 pooled": pub0.fit.coefficients["disease_diff"],
            "b1 mix": pub1.fit.coefficients["disease_diff"],
            "θ pooled": pub0.theta["severity"],
            "θ mix": eff["severity:mix"].table["theta"],
            **{f"θ {i}": eff[f"severity:{i}"].table["theta"] for i in ids},
        }
    ).round(3)

    (OUT / "disease_mix.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    lines = [
        "# Corn: the yield model with each row's θ from its disease mix (D27, exploratory)\n",
        f"{out['rows']} rows, {out['trials']} trials; mean weight per disease {json.dumps({k: round(v, 3) for k, v in out['weight_share'].items()})}; "
        f"{out['rows_all_other']} rows without ratings by disease (pooled θ). θ_row vs pooled θ: corr "
        f"{out['theta_row_vs_pooled']['corr']:.3f}, mean |diff| {out['theta_row_vs_pooled']['mean_abs_diff']:.3f}.\n",
        "## Pooled vs mix (D27 (2))\n",
        md_table(cmp),
        f"\nLeave-trial-out log score, mix minus pooled: {gain:+.2f} (paired SE {gain_se:.2f}, {unscored} unscored). "
        f"Adopt the mix covariate: **{out['adopt_mix']}** (calibration passes and not worse by 2 SE).\n",
        f"Calibration with the disease unknown (every row at the program's mix θ): p {cal_u.p:.3f}, passed {cal_u.passed}.\n",
        "## Disease-specific slope on the mix fit (D27 (3))\n",
        f"Reference {ref}; rows by main fitted disease {out['disease_slope']['main_disease_rows']}. ΔAIC "
        f"{mt['d_aic']:+.2f}, leave-trial-out gain {mt['loto_gain']:+.2f} ± {mt['loto_gain_se']:.2f}, p "
        f"{mt['p']:.3f}. Adopted: **{passes}**.\n",
        "\n".join(f"- {k}: {v[0]:+.3f} ({v[1]:.3f})" for k, v in mt["estimates"].items()) + "\n",
        "## Programs\n",
        md_table(coef.reset_index(names="program")),
    ]
    (OUT / "disease_mix.md").write_text("\n".join(lines))
    print("\n".join(lines[:9]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
