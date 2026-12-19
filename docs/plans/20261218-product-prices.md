# Product prices wanted (2026-12-18)

**What it is:** the list of products whose prices we need, for the maintainer to send to whoever can supply current fungicide prices. It is phase 0, item 4 of `20261218-soybean-foliar-crop.md` (the price source for that note's choice 6). It covers every crop, so one request covers everything.

**Files:**
- `20261218-product-prices.xlsx`: the one to send. Sheet *Products* (frozen header and product column, filters, the two yellow columns for the supplier) and sheet *About* (what it is for, what to fill in, the units).
- `20261218-product-prices.csv`: the same table, for the pipeline and for diffs.

## How it was built

One row per product, 35 in all; no product needed two price units.

- **Soybean foliar.** The programs come from the per-trial table (`pipeline/build/soybean-foliar/trials.csv`, ingested from the 2026-12-18 export after the product renames). They are grouped by products × growth stage, with D14's minimum of 5 trials over 2 years. The phase 0 identities are applied: 'Topguard' is Topguard EQ; 'Echo'/'Equus' 36 is a chlorothalonil 720 SC, priced as a generic with Echo 720 and Equus 720 as examples; 'Topsin' 20 is Topsin 4.5 FL; 'Badge' is Badge SC. The rates are what each trial applied, counted by trial.
- **Corn, white mold, alfalfa.** These are the products of every published program in `params/{corn,soybean,alfalfa}.json`. Every default there is `legacy`, `derived` or null, so every product is listed. Their rates come from the published programs' member treatments (`pipeline/build/<crop>/fit.json`, `trials.csv`).
- **The 2024–25 U.S. fungicide cost summary** (`trial-data/data/costs/raw/2024-25_fungicide-costs_US_all.xlsx`). The value used is its "U.S.Median" row, $/acre at the rate in each column heading; its Sheet2 holds the same numbers. The number of quotes counts the filled cells among its 22 locations (MW1–12, NE, S1–9). The file was created 2025-04-01. "$ per unit" is that median divided by the rate.
- **Product details.** Active ingredients, formulation, registrant and EPA number come from `trial-data/curation/schema/products.csv` and `ingredients.csv`. The registrant and EPA number are shown only for verified rows. Blank cells are unknown.
- **Other prices on file**, noted where they exist but are unused: `soybean-program-costs.xlsx`, the white mold retailer quotes (dated April 2025, year not stated), and the 2025 alfalfa survey.

## Counts

| Group | Products |
| --- | --- |
| Soybean foliar: enough trials to publish (D14) | 16 |
| Soybean foliar: near miss (Badge SC; the generic azoxystrobin + propiconazole) | 2 |
| Soybean foliar: not yet (Zorina, Maxentis: 2026 only; OxiDate 2.0: no per-acre rate) | 3 |
| Corn, white mold or alfalfa only | 14 |

By crop (a product can be in several): soybean foliar 21, corn 16, white mold 7, alfalfa 4.

## What the 2024–25 cost summary already covers

- **Same product, same rate (18):** Adastrio, Aproach Prima, Delaro Complete, Lucento, Miravis Neo, Miravis Top, Quadris, Revytek, Topguard EQ, Trivapro, Veltyma, Headline AMP, Proline, Quilt Xcel, Tilt, Xyway LFR, Endura, Omega 500F (fluazinam). Delaro is in it too, but its column gives no rate.
- **Same product, other rate (3):** Affiance (15 fl oz against the trials' 14), Aproach (8 against alfalfa's 6), Priaxor (5 against alfalfa's 4). The price per fl oz carries over.
- **Proxies (4):**
  - Folicur: generic tebuconazole 4 fl oz. Folicur's latest label is from 2013, so a generic price may be the right one anyway.
  - The generic azoxystrobin + propiconazole: priced at 10.5 fl oz against 12.
  - Headline: the summary prices Headline SC, but the alfalfa trials used Headline EC.
  - Topsin 4.5 FL: the column is headed "Topsin M 20 fl oz", a wettable powder in a liquid unit. Its 3 quotes run $1.94–19.90/acre, so treat it as unreliable.
- **Not in it (9):** Viatude, chlorothalonil 720 SC, Badge SC, Zorina, Maxentis, OxiDate 2.0, Cobra, Domark, Heads Up.

**No price anywhere** (no default, not in the cost summary, not in any workbook): Viatude, chlorothalonil 720 SC, Badge SC, Zorina, Maxentis. Three more have only an unused workbook price:
- Domark: $9.53/acre at 5 fl oz;
- Heads Up: $6/acre;
- OxiDate 2.0: $27/gal, but with no per-acre rate.

## Found on the way (for `docs/legacy-audit.md`, not edited here)

- **L11, corn's default costs:** they are this cost summary's U.S. medians. 15 of the 16 single-product programs match to the cent, with Delaro's no-rate column read as 8 fl oz. The exception is **Quilt Xcel: $10.50, which is its rate (10.5 fl oz), not a price.** The summary's median is $14.27. The derived Xyway combinations inherit these prices.
- **White mold:** the legacy defaults are the medians of one to three retailer quotes in `soybean-program-costs.xlsx`. The parameter file has three problems:
  - It writes Endura's rate as "8 fl oz"; Endura is a dry product in oz.
  - It prices Miravis Neo at 16 fl oz, but most of its trials applied 13.7 (15 trials, against 8 at 16).
  - The summary's Delaro Complete is $23.44, against white mold's $27.03.
- **Alfalfa:** the defaults are the 2025 alfalfa survey's median $/gal × the rate.

## Uncertain

- **Product identities.** The renames come from the 2022–23 workbooks (F5) and are still asked for 2024–26. 2024 NC's 'Equus' is now recorded as Equus 720 SST; the list prices a generic chlorothalonil 720, which covers it.
- **Badge SC** is draft in the product list, with no registrant or EPA number. 2025's 'Badge' is taken to be the same product (F10). 1.5 pt = 24 fl oz, so one price unit ($/pt) covers both spellings.
- **The generic Quilt** *(settled 2026-12-18)*: a generic of Quilt Xcel (the maintainer: Tigris Azoxyprop, the 2026 protocol's named generic, is one), at 12 fl oz/A by the 2025 protocol; every generic azoxystrobin + propiconazole is grouped as one program, 'Generic (azoxystrobin + propiconazole)', which meets D14 (38 trials at R3, 36 at R5). Badge is Badge SC in both years. The group counts above were written before these answers: both are now in the publishable group (their rows say so).
- **Aproach Prima** meets D14 with 6 trials (2022–24), the fewest of any program. It is grouped as publishable, and the note says it is just over the minimum.
- **Zorina, Maxentis.** They have no active ingredients or registrant yet, and only one season of trials. They are listed so the request covers them, and can be dropped before sending.
- **OxiDate 2.0.** '128' is fl oz per 100 gal of spray, both years. Without a spray volume there is no per-acre cost, so a price alone won't give a default.
- **Heads Up** is a seed treatment whose rate isn't recorded. It is asked in $/oz, or per acre of seed treated.
- **Left out on purpose:** single-trial or substitute products in the soybean foliar trials (Stratego YLD 4 trials, Quilt Xcel 8 as a substitute, Priaxor 3, Fortuna, Revylok, SYG-1001). Quilt Xcel and Priaxor are on the list for corn and alfalfa anyway.
- **Rebuilding the list.** It was built by a one-off script from the files above, and the script is not kept. If the export changes the program counts, the counts and rates need redoing.
