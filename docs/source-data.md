# Source data and analyses

What we have of the trial data and the original analyses behind each crop's parameters, where each legacy parameter comes from, and what is missing. Surveyed 2026-12-08 (second pass, after the corn and soybean material arrived). Findings that need a decision or an answer are in `docs/legacy-audit.md` (L20 onward); this file is the map.

All of it is gitignored reference material under `tmp/`, one folder per crop. Several analysts worked on these at different times, so a crop's folder can hold overlapping or partial copies from different efforts; more shares are expected. File new shares under the crop they belong to and note here what each adds.

| Folder | Contents |
| --- | --- |
| `tmp/~ingested/meta-analysis-corn-fungicides/` | Corn: trial data 2019–2025, cleaning notebooks, SAS network meta-analysis (NMA), the economic analysis (R), manuscript. |
| `tmp/~ingested/meta-analysis-soybean-white-mold/` | Soybean white mold: the analysis dataset, standardised plot-level files, SAS NMA output, the economic notebooks (Python, Colab), the published manuscript and reviews. Plus two folders that arrived with the corn share and were moved here: `White Mold Meta-Analysis Project/` (plot-level Uniform White Mold Fungicide Trial workbooks 2019–2024 and a master file) and `White Mold Forecast/` (a draft statement of work only). |
| `tmp/~reference/meta-analysis-alfalfa-main/` | Alfalfa: the original analysis repo (raw trial workbooks, upstream-pipeline output, cleaning, reports, the analyst's app). |
| `tmp/~reference/cpn-roi-tools/` | The legacy CPN app and the original per-crop apps and APIs. |

`tmp/~ingested/meta-analysis-corn-fungicides/Corn Fungicide WI/automation/` contains a cloud service-account key file and the readmes contain the trial-upload tool's password. Never copy either into the repo.

## The shared shape

All three crops use the same two-stage economic model (the method of PHYTO-04-18-0124-R, in `Corn Fungicide WI/Materials/references/`), not the NMA:

1. **Disease control, θ and τ.** Per program, treated severity is modelled given non-treated severity: mean θ·x_nt, SD τ·x_nt (beta likelihood for corn and soybean, normal for alfalfa). θ is the proportion of disease *remaining*; τ is a separately fitted spread, not a copy of θ.
2. **Yield response, b0 and b1.** OLS of the proportional yield benefit, (treated − non-treated) / non-treated, on the disease difference, (non-treated − treated severity) / 100 (alfalfa adds RFQ and cutting duration). Expected benefit = P·Y·[b0 + b1·(1 − θ)·x_nt] − cost.

The per-trial input is one row per trial × program with treated and non-treated means (yield, severity) and the trial's MSE. The NMA (SAS PROC GLIMMIX) produces the efficacy tables in the papers; the ROI parameters don't use it, so SAS is not on the ROI's path.

## Corn

**Legacy parameters: a 2019–2025 refit, reproduced.** Appending the 2025 trial rows (`New Corn Fungicide/automation/database/*.parquet`) to `Corn Fungicide WI/NMA-oldcorn-v2-2025/datasets/processed/corn2023_pipeline1_newcorn.csv` (2019–2024) and fitting OLS `yield_bft ~ dis_diff` per program (as in `NMA-results/EconAnalysis/pre_made_sampling/monte_carlo_calcs.R`) reproduces b0, b1 and both SEs to 7 decimals for 9 of the 17 programs (Adastrio after dropping one row, `22_LA_Xyway1`); the other 8 are close (e.g. Veltyma b0 0.026016 vs 0.026041), consistent with different product-name standardisation. About 1,560 rows, 212 trials. The exact merged file and the script run are not in the folder.

Programs rest on very different data: Adastrio, Aproach Prima, Proline, Quadris and Tilt only on 2023–2025 trials (29–50 rows); Delaro and Quilt Xcel only on 2019–2020; Veltyma and Trivapro on 200+ rows across all years.

Earlier parameter generations, for reference: the published 2019–2022 fit (manuscript Table 10; `Econ-2025/parameters-inference.xlsx` sheet `params_2023v`), and a 2019–2022 "2025v" fit (sheet `params_2025v`, identical to `files/fung_models_df.rds` in the original corn v2 app under `tmp/~reference/cpn-roi-tools/`; 12 programs, 1,058 rows).

**Lineage.**

1. Plot data → per-trial ANOVA (treatment and check means, MSE). 2019–2022: SAS, done by the trial coordinator (`Materials/from …/230707/META_Corn fungicide trials_ANOVAs_…xlsx`). 2023 onward: the upload tool (`y ~ treatment + (1|rep)`), with a self-contained Python port in `New Corn Fungicide/processing_tx_tankmix_2025_fixed_v2.ipynb`.
2. Upload tool: a Google Sheets template per trial (`New Corn Fungicide/automation/readme v2.docx`), validated and pushed to one parquet per trial on Google Drive (`automation/database/`: 669 rows 2023–2025; `Corn Fungicide WI/automation/database_backup/`: 2019–2022 stakeholder trials). Its export adds effect sizes, variances and weights. The tool's code is in external repos (`UW-Madison-DSI/meta-automation`, `meta-dashboard`), not here.
3. Merge and clean: `NMA-results/NMA-final-results/0224/1_DataCleaning/codefor_sources_unification.ipynb` (2019–2022 → `0224_revised_.csv`, 1,154 rows), then `NMA-oldcorn-v2-2025/sanitycheck.ipynb` (→ `corn2023_pipeline1_newcorn.csv`, 2019–2024). The 2025 merge is missing.
4. Economic fit: `monte_carlo_calcs.R` (θ/τ by ML on a beta, then per-program OLS). Its input `data/joined_1102_nma_v3_ref.csv` is missing.

**Default costs:** the manuscript used `Materials/from …/230929/Treatment costs in corn.xlsx` (product + aerial application). The legacy defaults (Delaro 18.91, Headline AMP 14.52, …) are in neither; they turned out to be the 2024–25 U.S. fungicide cost summary's medians (L34; Quilt Xcel's $10.50 is its rate). Since D41 every crop's defaults come from one product catalog (below, *Product prices*).

## Soybean (white mold)

**Analysis dataset:** `manuscript/meta-analysis/Dataset/soybean_250401_clean.csv`: 256 rows, one per program × environment, 30 environments, 2017–2024, 8 states. Cleaned from `from_pipeline/soybean_250401.xlsx` (316 rows, the upstream pipeline's output); the cleaning code is missing. Standardised plot data: `manuscript/mechanistic/raw_data/Environment_*.xlsx` (1,638 plots). Original yearly workbooks: `White Mold Meta-Analysis Project/Raw Data/` (2019–2024; its master file covers 2019–2023 only).

**Where the legacy parameters come from** (all from Colab notebooks reading Google Drive):

- θ: per-program beta ML of treated on non-treated disease index (DIX), printed exactly in the June 2025 economic notebook (`manuscript/Econ-analysis/manuscript/econmodel-…approach.ipynb`, not the `final-` one). The final notebook (Nov 2025) and the published paper give different values (Cobra V4/V5: app 0.823, final notebook 0.859, paper 0.74).
- τ: fitted alongside θ (0.22–0.37); the legacy app's τ = θ is a copy error.
- b0 = 0.0733, SEs 0.029 / 0.204: one pooled OLS, n = 80 (reproduced exactly from the clean dataset; slope 0.616).
- b1 = 0.55: no saved fit produces it. The final notebook hard-codes 0.0737 / 0.5526.
- The published model (PhytoFrontiers proof, `manuscript/revisions/PHYTOFR-07-25-0068-R_Proof_hi-2.pdf`) is a WLS fit on n = 69: α = 0.082 (SE 0.031), β = 0.559 (SE 0.216).

The NMA ran in SAS (`results-metanalysis.html`, `Results.xlsx`); its `.sas` script is missing, and not needed for the ROI. `mechanistic/mechanistic-yieldisease.ipynb` (nonlinear yield–DIX curves) feeds the paper's yield-loss tables, not the app.

**Defects in the notebooks:** program relabelling merges distinct programs (Cobra V4/V5 fb Domark R3 into Cobra V4/V5; Oxidate 5.0 and Phostrol + Topsin into Oxidate 2.0; mislabels Procidic and NanoStress); no random seeds (the paper says 42); the original app's breakeven simulation applies θ twice and uses historical, not user, disease.

## Soybean (foliar diseases)

New on 2026-12-14, not a legacy crop: the 2022–2025 uniform fungicide trials for foliar diseases (frogeye leaf spot, Septoria brown spot, Cercospora leaf blight; 91 trials), as the original analyst's pipeline input (`tmp/soybean-foliar/`), curated as `trial-data/` system `soybean-foliar` (problems DI41–DI46). The legacy app has no foliar soybean model, and we have no analysis of these trials, no protocol and no cooperators' files; how the crop enters the calculator is `PLAN.md` Q17. The 2026 trials (19, received 2026-12-15) came as the cooperators' own sheets gathered into one workbook with the protocol's treatment codes (`tmp/soybean-uft-2026/`, DI48).

## Alfalfa

**Legacy parameters: reproduced exactly** from `1_data/from_pipeline/alfalfa_250109.csv` (312 rows, 105 trials; output of an upstream pipeline whose code is not here). The source is a deprecated Colab notebook (`3_analysis/deprecated/profitability/econ_alfalfa.ipynb`) whose final cells were not saved: per program, `statsmodels` OLS of `yield_ratio − 1 ~ C(duration) + defoliation_difference + rfq_effect_size`, on rows with yield and disease severity present (the severity filter looks accidental: 312 → 201 rows) and programs with ≥ 4 rows. `residuals_sd` is the SD of the residuals (ddof 1), not the regression σ; the covariance matrices are classical OLS `cov_params()`. RFQ and defoliation θ/τ by normal ML (defoliation θ within 1e-5, flat likelihood). Fit on 78 rows from 3 trials (17 trial × cut × interval × variety units), Arlington WI, 2015–2017 (L22). `2_processing/cleaning.R` and the `3_analysis/FinalReports_v2` reports are the meta-analysis, not on the parameters' path.

Raw data: `1_data/raw_data/` (105 workbooks, one per trial × cut × variety, 2011–2020, 2,098 plot rows). The upstream aggregation pools application rates (e.g. Aproach 6 and 12 fl oz into one row), and raw rates disagree with the app's labels (Fontelis "1.5" vs "16 fl oz/a").

## What a reproducible pipeline needed, and where it stands

*As surveyed on 2026-12-08:*

| Step | Corn | Soybean | Alfalfa |
| --- | --- | --- | --- |
| Raw plot data | yes (workbooks, parquet) | yes (yearly workbooks, `Environment_*.xlsx`) | yes (workbooks) |
| Plot → per-trial means and MSE | SAS (2019–22, outputs only); upload tool (external repo); Python port in a notebook | missing (upstream pipeline, external repo `UW-Madison-DSI/whitemold-meta-analysis`) | missing (checked by hand against raw means: straightforward) |
| Merge, name standardisation, cleaning | notebooks to 2024; 2025 merge missing | missing (316 → 256 rows) | notebook (Colab) |
| θ/τ and yield-response fits | R script (input file missing; Monte Carlo bug) | notebooks; b1 = 0.55 unexplained | notebook cells unsaved; reproduced |
| Default costs | source of the legacy values unknown | cost xlsx in `tmp/~reference/cpn-roi-tools/documents/` | 2025 cost survey in `4_materials/` |

*Where it stands (2026-12-14).* The rebuild no longer depends on the missing pieces: every step from the plots on is done in this repo.

| Step | Now |
| --- | --- |
| Raw plot data | Collected per crop system into `trial-data/` (`trial-data/docs/data-inventory.md`): corn from the upload-tool workbooks and the coordinator's plot workbooks (every corn trial from its plots since 2026-12-14, DI1), soybean white mold from the standardised environment files, alfalfa from the 135 upload-tool workbooks at full precision, checked against the research station's own workbooks (trial-data DI49), soybean foliar from the original analyst's pipeline input. |
| Merge, name standardisation, cleaning | `trial-data/curation/` adapters into one workbook per trial, with the product list and every problem found recorded (`trial-data/problems.md`, DI#). |
| Plot → per-trial means and MSE | `pipeline/ingest.py` (arithmetic means, MSE from `value ~ treatment + rep`). Checked against the coordinator's 2019–2022 corn ANOVAs (`trial-data/curation/checks/`: the parity checks for each source; the exceptions are explained in `trial-data/problems.md`, e.g. DI39) and against the legacy per-trial datasets (`pipeline/legacy/compare_ingest.py`). |
| Fits | Refitted from those tables (`pipeline/fit/`, `docs/methods.md`); the legacy fits are reproduced only for the parity tests (`pipeline/import_legacy.py`). |
| Default costs | One product catalog for every crop (D41, 2026-12-20; `pipeline/products.py` → `params/products.json`): a price per product and unit, the 2024–25 U.S. cost summary's where it prices the product (`pipeline/costs.py` reads it); below, *Product prices*. |

So the original analysts' missing code (the upload tool's repos, the soybean cleaning code, the corn merged file and fit script) would now only explain the legacy numbers, not feed ours; the questions about them stay open in `docs/legacy-audit.md` for that purpose.

## Product prices (D41, since 2026-12-20)

Every crop's default product costs come from one catalog, `params/products.json`, written by `pipeline/products.py` (its docstring has the rules). A product has one default price per unit for every crop; each program is priced from its parts (product, rate in that crop, uses). Sources:

- **The 2024–25 U.S. fungicide cost summary** (`trial-data/data/costs/raw/2024-25_fungicide-costs_US_all.xlsx`, created 2025-04-01, gitignored, SHA-256 in `trial-data/data/manifest.csv`; read by `pipeline/costs.py`): one column per product, priced per acre at the rate in its heading at 22 locations; the "U.S.Median" row ÷ the heading's rate is the price per unit.
- **The legacy calculator's default costs** (`pipeline/legacy/params/`), ÷ the legacy rate, where a legacy program is the product alone and the summary does not price it.
- **The soybean program cost workbook's retailer quotes** (`trial-data/data/costs/raw/soybean-program-costs.xlsx`, created 2025-04-25, white mold's legacy source; read by `pipeline/costs.py`, `read_retailer`): their median, where neither of the above prices the product (Domark, Heads Up; the maintainer, 2026-12-20). Its Topsin and OxiDate 2.0 quotes are noted on those products, not used.
- Unused: the 2025 alfalfa cost survey (alfalfa's legacy source).

Each product carries a short source for users (`default_price_source`), the full provenance (`default_price_detail`) and the number and range of its quotes in $ per unit where known (`default_price_quotes`). The rate a crop prices a product at is the pricing sheet's "Rate to price at" (`docs/plans/9-product-prices.csv`), for now.

| Product | Unit | Default price | From |
| --- | --- | --- | --- |
| Adastrio | fl oz | $2.5000 | summary, 8 fl oz: $20.00 |
| Affiance | fl oz | $0.8243 | summary, 15 fl oz: $12.365 (2 quotes) |
| Aproach | fl oz | $1.7050 | summary, 8 fl oz: $13.64 |
| Aproach Prima | fl oz | $2.2647 | summary, 6.8 fl oz: $15.40 |
| Badge SC | fl oz | none | not in the summary (label rate 1.5 pt = 24 fl oz) |
| Cobra | fl oz | $0.3375 | legacy: white mold's Cobra @ V4/V5, $2.70 at 8 fl oz (the retailer workbook's 3 quotes, $2.65–$9.61) |
| Delaro | fl oz | $2.3638 | legacy: corn's Delaro, $18.91 at 8 fl oz (the summary's column gives no rate; its median, $18.905 over 6 quotes, read at 8 fl oz) |
| Delaro Complete | fl oz | $2.9300 | summary, 8 fl oz: $23.44 |
| Domark | fl oz | $1.9053 | retailer quotes, 5 fl oz: $9.53 (2 quotes, $243.75 and $244.00/gal) |
| Endura | oz | $4.4650 | summary, 8 oz: $35.72, the median of its 4 quotes with MW10's $4.48 read as a price per oz ($35.84/acre; `costs.QUOTE_FIX`; the summary's own median $33.425) |
| Folicur | fl oz | none | not in the summary (its generic tebuconazole column is a proxy, D39) |
| Headline | fl oz | $1.6017 | legacy: alfalfa's Headline, $9.61 at 6 fl oz (the summary prices Headline SC; the trials used the EC) |
| Headline AMP | fl oz | $1.4520 | summary, 10 fl oz: $14.52 |
| Heads Up | application | $6.00 | retailer quote: $12.00/oz at the workbook's 0.5 oz/acre (1 quote); a seed treatment, its rate not recorded in the trials |
| Lucento | fl oz | $3.7100 | summary, 5 fl oz: $18.55 |
| Miravis Neo | fl oz | $1.7307 | summary, 13.7 fl oz: $23.71 |
| Miravis Top | fl oz | $1.4599 | summary, 13.7 fl oz: $20.00 |
| OxiDate 2.0 | application | none | rate per 100 gal of spray, no per-acre rate; not in the summary |
| Priaxor | fl oz | $3.8200 | summary, 5 fl oz: $19.10 |
| Proline | fl oz | $4.6289 | summary, 5.7 fl oz: $26.385 |
| Quadris | fl oz | $1.2000 | summary, 6 fl oz: $7.20 |
| Quilt Xcel | fl oz | $1.3590 | summary, 10.5 fl oz: $14.27 |
| Revytek | fl oz | $2.9250 | summary, 8 fl oz: $23.40 |
| Tilt | fl oz | $0.8075 | summary, 4 fl oz: $3.23 |
| Topguard EQ | fl oz | $2.3980 | summary, 5 fl oz: $11.99 |
| Topsin 4.5 FL | fl oz | none | the summary's 'Topsin M 20 fl oz' (a wettable powder; 3 quotes, $1.94–$19.90) is unreliable |
| Trivapro | fl oz | $1.4766 | summary, '13.7 oz' (read as fl oz): $20.23 |
| Veltyma | fl oz | $3.2429 | summary, 7 fl oz: $22.70 |
| Viatude | fl oz | none | not in the summary |
| Xyway LFR | fl oz | $1.5118 | summary, 15.2 fl oz: $22.98 |
| Generic (azoxystrobin + propiconazole) | fl oz | $0.7305 | summary's 'Generic azox+propi', 10.5 fl oz: $7.67 |
| chlorothalonil 720 (Echo/Equus) | fl oz | none | no chlorothalonil column in the summary |
| fluazinam (Omega/Lektivar) | fl oz | $3.6719 | summary's Omega 500F, 16 fl oz: $58.75 (3 quotes) |

The prices are interim: the maintainer's price request (`docs/plans/9-product-prices.md`) will replace them with a catalog publish (basis `supplier`).
