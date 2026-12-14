"""Clean 2019–2020 uniform corn trials vs the coordinator's ANOVA workbook and the legacy fit.

    uv run python -m curation.checks.corn_uniform_2019_2020_parity [TRIAL_ID ...]

The coordinator analysed each trial in SAS (`PROC GLIMMIX`, yield = trt, random rep: the 2019 O'Brien
program in raw/coordinator/2019_IA-OBrien_anova-sas-with-plots.zip) and copied the LS-means, the check's
LS-mean, the residual variance (MSE) and the rep count into the ANOVA workbook, from which the legacy fit
was built. Where every plot has a yield the LS-means are the plot means; where some are missing they are
the mixed model's, which this check refits (REML, random rep, no bound on the variance, as `nobound`).
Some 2021–22 trials' MSE is instead a rep-fixed ANOVA's: an MSE matching either counts.

1. Each ANOVA workbook row (and its check) is matched to the clean treatments: 'exact' if a treatment's
   plot mean or mixed-model LS-mean is within 0.011 bu/A (the workbook rounds to 0.01), or a pool of
   treatments with the same product, rate and timing (the workbook pools treatments the plots keep apart,
   DI28, DI29); 'close' within 1 bu/A; else 'differs'. Plot counts and MSE are compared alongside.
   Foliar severity likewise: the workbook's 'disease severity (all)' against the plots' total foliar
   severity (counts only; several sheets have no total, and the workbook's comes from its own sums).
2. Each legacy fit row (reference/corn_2019-2024_fit-input.csv) is matched the same way.
Every disagreement has its explanation in EXPLAINED (and in problems.md).
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from itertools import combinations

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from curation.adapters.common import DATA, treatment
from curation.adapters.corn_trial_means import legacy_id, read
from curation.adapters.corn_uniform_2019_2020 import TRIALS

CORN = DATA / "corn-foliar"
EXACT = 0.011
CLOSE = 1.0

# Why a trial's workbook means differ from its plots (the problems.md entry gives the detail).
EXPLAINED = {
    "19_AL_1": "the workbook covers only the March planting; the May planting is 2019_AL_Baldwin_2 (DI26)",
    "19_IA_1": "the workbook's Veltyma means (233.6 at VT, 233.4 at R3) are not the plots' (233.16 at R1, "
    "233.88 at R3), which the coordinator's own SAS program for the trial also has: slips in the workbook (DI30)",
    "19_IA_3": "the workbook's analysis left out the second untreated check ('None 2'): without it the MSE "
    "is the workbook's 67.43 (DI29)",
    "19_IL_3": "the workbook's analysis left out the second untreated plot of each rep ('None (second)'): "
    "without it the MSE is the workbook's 156.52 (DI29)",
    "19_IL_4": "Trivapro R1 and Delaro 8 R1 appear twice per rep and cannot be told apart: the workbook lists "
    "each twice with a mean of all eight plots (Delaro's is the plots'; Trivapro's, 228.95, is not, and lies "
    "0.05 from Miravis Neo R1's), so its "
    "model, and with it the other LS-means and the MSE, differ slightly (DI29)",
    "20_AR_1": "the workbook names one treatment 'XywayLFR' at 8.35, timing 'IF + VT/R1' (a second, foliar "
    "application without its product): curated as the protocol's trt 11, Xyway LFR in furrow fb Lucento "
    "(DI30, C21); its mean is that treatment's exactly",
    "19_IL_5": "28 entries, several repeated (Trivapro VT and Miravis Neo VT three times, four checks): the "
    "workbook lists 19 rows, two of them twice, from an analysis of a subset of the entries (DI29)",
    "19_MO_1": "Delaro 8 R1 is listed twice (two runs of plots): the workbook pools them into one mean, so "
    "its MSE is not the plots' with the two apart (DI29)",
    "19_ON_1": "the workbook gives Headline the Delaro row's numbers (both 168.87; the plots give Headline "
    "158.8) and an MSE (126.66) not reproduced from the plots; the sheet's 'Replicate' column holds the "
    "treatment numbers (DI30)",
    "19_SD_1": "the workbook's 'Headline' mean is 0.10 bu/A off the plots' (DI30)",
    "20_IA_3": "Revytek VT/R1: the plots' mean is 176.645, the workbook's 176.66 (a rounding slip)",
    "20_MO_1": "plots with missing yields (the LS-means are within 0.2 bu/A of the workbook's, as from a "
    "slightly different set of plots), and the workbook's Veltyma R3 and Xyway LFR fb Lucento rows both "
    "carry about Trivapro R3's value (117.21; the plots give 94.05 and 134.12, Trivapro R3 117.12) (DI30)",
    "20_MS_1": "the workbook's check mean and MSE need a yield of about 236.8 for plot 101 (rep 1), blank in "
    "the plot sheet: with it, the check is the workbook's 230.73 (DI30)",
}


def reml(y: np.ndarray, trt: np.ndarray, rep: np.ndarray) -> tuple[dict, float]:
    """LS-means of yield = trt + random rep (REML; the rep variance may go negative), and the residual
    variance. With every plot present the LS-means are the plot means."""
    trts, ti = np.unique(trt, return_inverse=True)
    _, ri = np.unique(rep, return_inverse=True)
    n, p = len(y), len(trts)
    X = np.zeros((n, p))
    X[np.arange(n), ti] = 1
    Z = np.zeros((n, ri.max() + 1))
    Z[np.arange(n), ri] = 1
    ZZ = Z @ Z.T

    def fit(g: float) -> tuple[float, np.ndarray, float]:
        V = np.eye(n) + g * ZZ
        Vi = np.linalg.inv(V)
        XtViX = X.T @ Vi @ X
        beta = np.linalg.solve(XtViX, X.T @ Vi @ y)
        r = y - X @ beta
        s2 = float(r @ Vi @ r) / (n - p)
        if s2 <= 0:  # a perfect fit (severities all zero)
            return -np.inf, beta, 0.0
        ll = -0.5 * ((n - p) * np.log(s2) + np.linalg.slogdet(V)[1] + np.linalg.slogdet(XtViX)[1])
        return ll, beta, s2

    if n <= p:
        return {}, float("nan")
    lo = -1 / Z.sum(axis=0).max() + 1e-6
    grid = np.concatenate([np.linspace(lo, 0, 40), np.geomspace(1e-4, 100, 120)])
    best = max(grid, key=lambda g: fit(g)[0])
    a, b = max(lo, best - 0.2 * (abs(best) + 0.05)), best + 0.2 * (abs(best) + 0.05)
    for _ in range(60):  # golden section around the best grid point
        c, d = b - 0.618 * (b - a), a + 0.618 * (b - a)
        if fit(c)[0] > fit(d)[0]:
            b = d
        else:
            a = c
    _, beta, s2 = fit((a + b) / 2)
    return dict(zip(trts.tolist(), beta.tolist(), strict=True)), s2


def fixed_mse(y: np.ndarray, trt: np.ndarray, rep: np.ndarray) -> float:
    """The residual variance of yield = trt + rep, rep fixed (a GLM ANOVA): with plots missing it differs
    from the mixed model's, and the workbook has it for some 2021–22 trials."""
    cols = [(trt == t).astype(float) for t in np.unique(trt)] + [
        (rep == r).astype(float) for r in np.unique(rep)[1:]
    ]
    X = np.column_stack(cols)
    beta, _, rank, _ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    return float(e @ e) / (len(y) - rank) if len(y) > rank else float("nan")


def _sheet(wb, name: str) -> pd.DataFrame:
    rows = list(wb[name].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=[str(c).removesuffix(" *") for c in rows[0]])


def candidates(
    path, measure: str = "yield", drop: frozenset[int] = frozenset()
) -> tuple[list[dict], tuple[float, float], dict]:
    """Treatments (and pools of same-labelled ones) with their plot mean, LS-mean, plots; the trial's MSE,
    as the mixed model's and the rep-fixed model's.
    measure: 'yield', or 'severity' (total foliar, whole plot; the last rating where there are several).
    drop: treatments the workbook's analysis left out (their plots are not in the model)."""
    wb = load_workbook(path, read_only=True)
    plots, harv, trts = _sheet(wb, "Plots"), _sheet(wb, "Harvests"), _sheet(wb, "Treatments")
    if measure == "severity":
        f = _sheet(wb, "Foliar disease") if "Foliar disease" in wb.sheetnames else pd.DataFrame()
        f = f[(f.get("Disease") == "total foliar")] if not f.empty else f
        harv = (
            f.dropna(subset=["Whole plot (%)"])
            .groupby("Plot", as_index=False)
            .last()[["Plot", "Whole plot (%)"]]
            .rename(columns={"Whole plot (%)": "Yield (bu/A)"})
            if not f.empty
            else pd.DataFrame(columns=["Plot", "Yield (bu/A)"])
        )
    wb.close()
    if "Excluded" in plots:
        plots = plots[plots["Excluded"] != "Yes"]
    plots = plots[~plots["Trt"].astype(int).isin(drop)]
    h = harv.merge(plots[["Plot", "Rep", "Trt"]], on="Plot").dropna(subset=["Yield (bu/A)"])
    if h.empty:
        return [], (float("nan"), float("nan")), {}
    y = h["Yield (bu/A)"].astype(float).to_numpy()
    trt, rep = h["Trt"].astype(int).to_numpy(), h["Rep"].astype(int).to_numpy()
    ls, mse = reml(y, trt, rep)
    label = {}
    for t, g in trts.groupby("Trt"):
        prods = " fb ".join(g["Product"].astype(str))
        rate = ",".join(str(r) for r in g["Rate"] if r is not None and r == r)
        stage = ",".join(str(s) for s in g["Growth stage"] if s is not None and s == s)
        label[int(t)] = (prods, rate, stage)
    groups = {int(t): g["Yield (bu/A)"].astype(float).to_numpy() for t, g in h.groupby("Trt")}
    total = plots.groupby("Trt").size().to_dict()
    out = [
        {
            "trts": (t,),
            "mean": v.mean(),
            "ls": ls.get(t),
            "n": len(v),
            "plots": total.get(t, 0),
            "label": label[t],
        }
        for t, v in groups.items()
    ]
    by_label = defaultdict(list)
    for t in groups:
        by_label[label[t]].append(t)
    for ts in by_label.values():
        for k in range(2, len(ts) + 1):
            for combo in combinations(ts, k):
                v = np.concatenate([groups[t] for t in combo])
                out.append(
                    {
                        "trts": combo,
                        "mean": v.mean(),
                        "ls": None,
                        "n": len(v),
                        "plots": len(v),
                        "label": label[combo[0]],
                    }
                )
    return out, (mse, fixed_mse(y, trt, rep)), label


def products(label: str) -> frozenset[str]:
    """The products a workbook row or a treatment names, through the product aliases."""
    apps, _ = treatment(str(label))
    return frozenset(p for a in apps for p in a)


def label_products(label: str) -> frozenset[str]:
    """The products of a clean treatment's label (applications joined by ' fb ')."""
    return frozenset().union(*(products(part) for part in label.split(" fb ")))


def match(
    value: float | None, cands: list[dict], want: frozenset[str] | None = None
) -> tuple[str, dict | None, float | None]:
    """The nearest treatment by plot mean or LS-mean. With `want` (the row's products), treatments with
    those products come first; a match only to another product's plots is reported as such, so a swap
    in the adapter's product mapping can't pass as exact."""
    if value is None or value != value:
        return "no mean", None, None

    def nearest(cs: list[dict]) -> tuple[dict | None, float]:
        best, dist = None, float("inf")
        for c in cs:
            for v in (c["mean"], c["ls"]):
                if v is not None and abs(v - value) < dist:
                    best, dist = c, abs(v - value)
        return best, dist

    def kind(d: float) -> str:
        return "exact" if d <= EXACT else "close" if d <= CLOSE else "differs"

    known = frozenset().union(*(label_products(c["label"][0]) for c in cands)) if cands else None
    if want and known is not None and not want <= known:
        want = None  # a name the aliases can't parse ('AproachTilt'): no product to prefer
    if want:
        same = [c for c in cands if label_products(c["label"][0]) == want]
        best, dist = nearest(same)
        if best is not None and dist <= CLOSE:
            return kind(dist), best, dist
    best, dist = nearest(cands)
    if want and best is not None and dist <= CLOSE:
        return f"{kind(dist)} (other product)", best, dist
    return kind(dist), best, dist


def num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main(argv: list[str]) -> int:
    return run(TRIALS, EXPLAINED, argv)


def run(
    trials: list,
    explained: dict[str, str],
    argv: list[str],
    clean=None,
    drop: dict[str, frozenset[int]] | None = None,
) -> int:
    """Each trial's clean workbook (in `clean`, default data/corn-foliar/clean) vs the ANOVA workbook and
    the legacy fit; `trials` have trial_id and legacy_id; `drop`: by legacy ID, treatments the workbook's
    analysis left out."""
    drop = drop or {}
    clean = clean or CORN / "clean"
    workbook: dict[str, list[dict]] = defaultdict(list)
    for r in read():
        workbook[legacy_id(r)[0]].append(r)
    fit = pd.read_csv(CORN / "reference/corn_2019-2024_fit-input.csv")
    totals: Counter[str] = Counter()
    by_trial: Counter[str] = Counter()
    for spec in trials:
        if argv and spec.trial_id not in argv:
            continue
        path = clean / f"{spec.trial_id}.xlsx"
        lid = spec.legacy_id
        cands, (mse, fmse), _ = candidates(path, drop=drop.get(lid, frozenset()))
        rows = workbook.get(lid, []) if lid else []
        if not rows:
            print(
                f"{spec.trial_id}: not in the ANOVA workbook ({len(cands)} treatment groups, MSE {mse:.2f})"
            )
            by_trial["not in the workbook"] += 1
            continue
        lines, kinds = [], Counter()
        check = num(rows[0]["check yield"])
        for label, value, n, want in [("check", check, num(rows[0]["rep"]), None)] + [
            (
                f"{r['fungicide']} {r.get('rate (floz/a)') or ''} {r['timing']}",
                num(r["yield"]),
                num(r["rep"]),
                products(r["fungicide"]),
            )
            for r in rows
        ]:
            kind, c, _ = match(value, cands, want)
            kinds[kind] += 1
            totals[f"workbook rows: {kind}"] += 1
            if c is not None and kind == "exact" and n is not None and c["n"] != n:
                totals["workbook rows: exact, plot count differs"] += 1
                lines.append(f"    {label}: {value} = trt {c['trts']} but {c['n']} plots, workbook {n:g}")
            elif kind != "exact":
                lines.append(
                    f"    {label}: {value} {kind}"
                    + (
                        f" (nearest: trt {c['trts']} {c['label'][0]} mean {c['mean']:.2f}, LS {c['ls'] or float('nan'):.2f}, {c['n']} plots)"
                        if c
                        else ""
                    )
                )
        wmse = num(rows[0]["yield mse"])
        mse_ok = wmse is not None and abs(mse - wmse) <= max(0.02, 0.002 * wmse)
        if wmse is not None and not mse_ok and abs(fmse - wmse) <= max(0.02, 0.002 * wmse):
            mse_ok, mse = True, fmse
            totals["MSE matches the rep-fixed model's"] += 1
        totals[f"MSE {'matches' if mse_ok else 'differs'}"] += 1
        scands, _, _ = candidates(path, "severity", drop.get(lid, frozenset()))
        sk = Counter(
            match(num(v), scands)[0] if scands else "no total in the plots"
            for v in [rows[0].get("check disease")] + [r.get("disease severity (all)") for r in rows]
            if num(v) is not None
        )
        for k, n in sk.items():
            totals[f"severity rows: {k}"] += n
        f = fit[fit["trial"] == lid]
        fk = Counter()
        for r in f.itertuples():
            kind, c, _ = match(r.treatment_imperial_yield, cands)
            ck, _, _ = match(r.control_imperial_yield, cands)
            k = kind if ck == "exact" else f"{kind}, check {ck}"
            fk[k] += 1
            totals[f"legacy fit rows: {k}"] += 1
        status = (
            "exact"
            if kinds["exact"] == sum(kinds.values()) and mse_ok
            else "exact means"
            if kinds["exact"] == sum(kinds.values())
            else "close"
            if not kinds["differs"]
            else "differs"
        )
        by_trial[status] += 1
        print(
            f"{spec.trial_id} ({lid}): {status}; workbook rows {dict(kinds)}; MSE {mse:.2f} vs {wmse}; "
            f"legacy fit rows {dict(fk)}; severity rows {dict(sk)}"
        )
        for line in lines:
            print(line)
        if status != "exact":
            print(f"    why: {explained.get(lid, 'UNEXPLAINED')}")
            if lid not in explained and status != "exact means":
                totals["UNEXPLAINED trials"] += 1
    print("trials:", dict(by_trial))
    print("rows:", dict(sorted(totals.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
