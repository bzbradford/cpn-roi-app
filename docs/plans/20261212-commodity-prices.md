# Default crop prices from USDA

*Plan, not started (2026-12-12). Waiting on the maintainer's decisions in `PLAN.md` Q11; tracked there under* Next *and Phase 4. Prices and release dates below are as of the research date: recheck them when the work starts.*

Can the sale-price default (now fixed: corn $5/bu, soybean $12/bu, alfalfa hay $150/ton, from the legacy app) follow the market instead? Researched 2026-12-12. Every call below was actually made on that date, without an API key, unless marked otherwise. Fungicide product costs are out of scope; they stay with the cost surveys.

## Recommendation

Yes. Do it in the pipeline, not at request time, using two keyless USDA releases found through ESMIS's public JSON API:

| Crop | Default price | Source (keyless) | Updated | What it is |
|---|---|---|---|---|
| Corn | WASDE season-average farm price, current marketing year | WASDE (WAOB/OCE), `wasde` on ESMIS | monthly, around the 10th | national, forward-looking projection of the marketing-year average price received (Sep–Aug) |
| Soybean | WASDE season-average farm price | same | same | same, national |
| Alfalfa | NASS price received for alfalfa hay, latest month, by state (US as fallback) | NASS *Agricultural Prices*, `AgriPric` on ESMIS | monthly, last business day, for the previous month | as-fed, baled, all qualities mixed |

- **Why WASDE for grain.** A fungicide decision is made in July–August for a crop sold at or after harvest, so the right price is the *expected* price for the new crop. The WASDE projection of the marketing-year average is exactly that, at national level, from May (first projection of the new crop year) through the season. NASS's latest monthly price in July is June's price for the *old* crop; it lags by a month and is the wrong crop year. Futures minus local basis is what a grower would use themselves, but futures data can't be redistributed freely (see below).
- **Why NASS for hay.** No one forecasts hay prices (WASDE and ERS don't). NASS's monthly alfalfa price is the only free, regular, state-level series. Hay is also local and quality-driven, so state matters more than for grain.
- **State selector: later, and only if wanted.** NASS has monthly state prices for corn and soybeans (18 states each) and alfalfa (27 states, plus premium/supreme alfalfa for 8 dairy states). For grain, the in-state vs national difference is a basis of roughly −$0.30 to +$0.50/bu (Oct 2026: Wisconsin corn $4.31 vs US $4.47), small next to the uncertainty in the yield benefit. For alfalfa it is large (Oct 2026: North Dakota $98, Wisconsin $161, Pennsylvania $280/ton), so a state selector is worth it for hay first. A state grain default would be the WASDE national price plus the state's average historical gap to the US marketing-year average (from the NASS MYA tables in the same release): traceable, but a modelled number, labelled as such.
- **Mechanics (fits D2, D3).** A pipeline step `pipeline/prices.py` (stdlib HTTP, no key) reads the ESMIS API for the latest WASDE and Agricultural Prices releases, downloads the text/CSV files, parses the few rows needed, checks them (table title found, unit matches, value inside the input's range, release newer than the last), and writes `params/prices.json`: per crop the value, unit, basis (e.g. `$/ton as fed`), series name, reference period, release date, release URL and the file's SHA-256. A monthly GitHub Actions workflow (cron on the 12th and the 1st, plus manual dispatch) runs it and opens a PR (or commits) when something changed; the API image is rebuilt and redeployed as for any params change. The API stays stateless and offline; `service.calculate` takes the price default from that file instead of the crop file, lists `price` in `defaults_applied` as now, and the response's echo carries the price's source block. Tests run the parser on committed copies of the two releases (no network). No Cloudflare cron Worker or KV store: it would add runtime state for a number that changes monthly.
- **What the grower sees.** Next to the price input: "Default $4.60/bu: USDA WASDE projected 2026/27 season-average farm price (US), Dec 10, 2026. Use your own expected price if you have one (e.g. a forward contract)." For alfalfa: "Default $161/ton as fed ($183/ton dry matter at 88% DM): USDA NASS price received for alfalfa hay, Wisconsin, October 2026. Prices vary a lot with hay quality." Keep the override; it is the right price for anyone who has contracted or knows their basis.
- **Alfalfa basis must be settled first.** The model works on dry tons and the input says $/ton without a basis (L13; yield is "dry ton/acre"). NASS hay prices are per as-fed (baled) ton, typically 85–90% DM. Either convert (price per dry ton = as-fed price ÷ DM fraction, with a stated DM such as 0.88) or relabel both inputs as as-fed; don't mix them. Also: the fixed alfalfa price range (100–300) excludes current state prices (North Dakota $98 as fed; premium New York $335, Pennsylvania $360), so the range needs widening if state defaults come in.
- **NASS API key: optional, not needed.** The Quick Stats API is the tidy way to get long state histories (e.g. for the state basis adjustment), but it needs a free key by email. The release files cover the defaults without one. If a key is obtained later, it goes in a GitHub Actions secret, never in the repo.
- **Show the NASS-required notice if Quick Stats is used** ("This product uses the NASS API but is not endorsed or certified by NASS."). The ESMIS files are public-domain USDA releases; cite them.

Effort: about a day for the pipeline step, parser tests and workflow; half a day for the API (price source in the response, model fields) and the web label; plus the maintainer's decisions on the alfalfa basis, the hay range and whether to add states (`PLAN.md` Q11).

## Evidence

### ESMIS public API (Cornell Mann Library for USDA): the keyless way in

ESMIS hosts every NASS, WAOB, ERS release and (until 2025) AMS reports. Its OpenAPI spec is at `https://esmis.nal.usda.gov/sites/default/files/esmis_public_api.yaml`; no key, no stated rate limit.

```
$ curl -s https://esmis.nal.usda.gov/api/v1/release/findByIdentifier/AgriPric
{"pager":{...,"total_results":793}, "results":[{"id":"796170",
 "files":[".../release-files/796170/agpr1126.pdf",".../796170/agpr1126.txt",".../796170/agpr1126.zip"],
 "title":"Agricultural Prices","release_datetime":"2026-11-30T12:00:00+0000","identifier":["AgriPric"],"agency_acronym":"NASS",...}]}

$ curl -s https://esmis.nal.usda.gov/api/v1/release/findByIdentifier/wasde
{"results":[{"id":"796182","files":[".../796182/wasde1226.pdf",".../wasde1226.txt",".../wasde1226.xls",".../wasde1226.xml"],
 "title":"World Agricultural Supply and Demand Estimates","release_datetime":"2026-12-10T12:00:00+0000","identifier":["wasde"],"agency_acronym":"WAOB",...}]}
```

(The `publication/findByIdentifier/agpr` and `release/findByIdentifier/agpr` forms return nothing; the identifier is `AgriPric`.)

### WASDE season-average farm price (corn, soybean)

- What: USDA's projection of the national marketing-year average price received by farmers (corn Sep–Aug, soybeans Sep–Aug), for the current and, from May, the new crop year. A point estimate (no range since the 2010s). Revised monthly, published around the 10th–12th.
- Format: `wasde1226.txt` (fixed-width), `.xml` (2 MB, Excel-export XML), `.xls`. The text tables are easiest; the line is `Avg.FarmPrice ($/bu)`.
- December 2026 release, `wasde1226.txt`:

```
                               2024/25  2025/26 Est. 2026/27 Proj. 2026/27 Proj.
Item                                                           Nov           Dec
CORN ...
Avg.FarmPrice ($/bu)  4/          4.24          4.16          4.60          4.60
SOYBEANS ...
Avg.FarmPrice ($/bu)  2/         10.00         10.50         12.10         12.10
```

- Terms: US government work, public domain. Lag: none in the usual sense (it is a forecast), but it is national and moves only monthly.
- No hay or alfalfa price in WASDE. The ERS data API (`api.ers.usda.gov`, `DEMO_KEY` works) currently serves ARMS farm-finance data only, not price forecasts; ERS's Feed Grains and Oil Crops outlooks repeat the WASDE numbers.

### NASS Agricultural Prices (prices received; corn, soybean, hay)

- What: monthly average price received by farmers, by state and US, for the previous month (Oct 2026 prices released Nov 30, 2026: about a one-month lag), plus marketing-year averages by state. Cash prices actually received, old crop until harvest.
- Format: `agprMMYY.txt` and `agprMMYY.zip` with one CSV per table (rows tagged `t` title, `h` header, `u` unit, `d` data). Tables used: corn by state (`t606`), soybeans by state (`t607`), hay by type by state (`t617`), premium/supreme alfalfa (in the same page), corn MYA by state (`t276`). Parse by table title rather than number, and fail if not found.
- From `agpr1126.zip`, `agpr_p13a_t606.csv`:

```
606,"t","Prices Received for Corn – States and United States: October 2026 with Comparisons"
606,"h","State","October 2025","September 2026","October 2026"
606,"u","","(dollars per bushel)","(dollars per bushel)","(dollars per bushel)"
606,"d","Colorado",4.18,5.39,4.87
606,"d","Illinois",3.97,4.78,4.52
```

- October 2026 values (from `agpr1126.txt`):

| | US | Wisconsin | Iowa | Minnesota | Illinois | Michigan | Pennsylvania |
|---|---|---|---|---|---|---|---|
| Corn $/bu | 4.47 | 4.31 | 4.49 | 4.21 | 4.52 | 4.42 | 4.79 |
| Soybeans $/bu | 11.80 | 11.60 | 11.60 | 11.60 | 11.90 | 12.20 | — |
| Alfalfa hay $/ton (as fed) | 208 | 161 | 152 | 162 | 175 | 190 | 280 |
| Premium/supreme alfalfa $/ton | — | 241 | — | 222 | — | 220 | 360 |

  Coverage: corn 18 states, soybeans 18, hay 27, premium/supreme alfalfa 8 (CA, ID, MI, MN, NY, PA, TX, WI). Values can be withheld `(D)` or missing `(S)`: treat as null and fall back to US.
- Terms: public domain. NASS asks for attribution.

### NASS Quick Stats API (same numbers, queryable; key required)

- `https://quickstats.nass.usda.gov/api/api_GET/?key=…` — without a key or with `DEMO_KEY`: `HTTP 401 {"error":["unauthorized"]}` (verified). Key is free, by email after accepting the terms; no published rate limit, 50,000 records per call; NASS may block abuse. Display "This product uses the NASS API but is not endorsed or certified by NASS." Not tried with a key; the series names below are from NASS's naming scheme and should be checked with `get_param_values` once a key exists:

```
source_desc=SURVEY & statisticcat_desc=PRICE RECEIVED & freq_desc=MONTHLY (or MARKETING YEAR) & agg_level_desc=STATE (or NATIONAL)
short_desc=CORN, GRAIN - PRICE RECEIVED, MEASURED IN $ / BU
short_desc=SOYBEANS - PRICE RECEIVED, MEASURED IN $ / BU
short_desc=HAY, ALFALFA - PRICE RECEIVED, MEASURED IN $ / TON
& year__GE=2015 & state_alpha=WI & format=JSON
```

- Bulk files (`qs.crops_YYYYMMDD.txt.gz`, about 1 GB) exist but the `nass.usda.gov/datasets/` page returned 404 on this date; not a practical source anyway.
- Useful later for the state basis adjustment (10 years of state MYA prices in one call).

### USDA AMS Market News (MyMarketNews / MARS API): cash bids and hay reports (key required)

- `https://marsapi.ams.usda.gov/services/v1.2/reports` without a key: `HTTP 403 "Access is denied"` (verified). Free account; the key goes as the HTTP basic-auth username. The official FAQ says no query limits. The public site (`mymarketnews.ams.usda.gov`) timed out or reset the connection from this machine.
- What: daily cash grain bids by location (e.g. Iowa Daily Cash Grain Bids, AMS_2850; North Carolina, AMS_3156; coverage is a handful of states, not Wisconsin), and hay auction and direct hay reports by state or auction (e.g. Iowa Direct Hay AMS_2807, Missouri, Kansas, Colorado, Pennsylvania auctions), priced by AMS quality grade (supreme RFV >185, premium 170–185, good 150–170, fair 130–150, utility <130; as fed, by bale type).
- ESMIS mirrors AMS reports as PDFs, but the newest mirrored releases are from September 2025 (`release/findByIdentifier/AMS_2850` → `2025-09-30`, `AMS_2807` → `2025-09-26`): the mirror appears to have stopped, so current AMS data needs the MARS key.
- Verdict: richer (spot, local, quality-graded) but patchy coverage across CPN states, reports come and go, and quality-graded hay prices need a quality input the app doesn't have (alfalfa's RFQ input could map to a grade later). Not for the default; possibly for an "alfalfa price by quality" helper later.

### Futures (CME corn and soybean; Barchart, DTN, Nasdaq Data Link)

- New-crop futures (Dec corn, Nov soybeans) minus local basis is the textbook expected harvest price, and what crop insurance uses (projected price = Feb average of Dec/Nov futures).
- Licensing: CME market data, even delayed or end-of-day settlements, is licensed; showing it on a public website needs a CME distributor licence with a per-site "Public Website (Delayed Only)" fee (about $110/month in the 2023–2024 fee lists) or a vendor (Barchart, DTN) who sublicenses it under their terms, typically paid and with display restrictions. CME's own site now hides settlements from signed-out visitors until the next morning. Nasdaq Data Link's free continuous futures (CHRIS) was a community dataset of uncertain status; not a sound basis for a public tool.
- Verdict: no free, redistributable source. Not worth a licence for a default the user can override. The WASDE projection already embeds the futures market's information, at national level.

### Others

- University extension series: the Upper Midwest hay market report from UW–Madison Extension (auction prices by RFV/RFQ class, as fed, twice monthly) is regional and useful context, but published as web posts/PDFs without an API, and its latest found issues are from 2023. farmdoc (Illinois) and other extension price pages republish USDA or futures data.
- USDA RMA projected and harvest prices (crop insurance) are futures-based, published once a year (Feb/Oct), and only for insured crops; alfalfa has none. A possible alternative to WASDE for grain if a "spring price" is ever wanted.

## Which price a grower should use

- The decision is made in season for a crop sold later, so the correct price is the grower's expected selling price for this crop: a forward contract if they have one, otherwise new-crop futures plus their local basis. The app cannot know either, so it should default to the best public estimate of that and say what it is.
- WASDE's season-average farm price is that estimate at national level: forward-looking, for the right crop year, free, and stable (monthly). It averages over the whole marketing year, including sales after harvest, which is what a grower who stores grain receives.
- NASS monthly prices received are backward-looking (last month, old crop in summer) but local. Good for hay, where there is no forecast and where the market is local and less seasonal; not for grain.
- Grain prices matter less to the answer than they seem: the net benefit is linear in price, and ±$0.50/bu moves a 5 bu/A benefit by ±$2.50/A. The what-if view already sweeps price.

## Alfalfa specifics

- Hay prices depend strongly on quality (premium/supreme Wisconsin $241 vs all alfalfa $161/ton) and on region (North Dakota $98, Pennsylvania $280). A national default ($208) is wrong for most users; a state default is much better; a quality-graded default needs the AMS key and a mapping from the app's RFQ input to a grade.
- Many growers feed their hay rather than sell it; the right price is then its replacement value, which the market price approximates.
- Price and yield must be on the same basis. NASS and AMS prices are per as-fed ton (baled, around 10–15% moisture); the app's yield is dry tons. Convert with a stated dry-matter fraction (0.88 is a common hay standard) and show both in the label, or switch both inputs to as fed.
- Even at today's higher prices, L26 (no alfalfa program pays at the default yield) is unlikely to change much: the legacy $150 vs $161 in Wisconsin, though $208 nationally or $183/dry ton for Wisconsin moves programs closer to break-even.

## Sources

- ESMIS public API: https://esmis.nal.usda.gov/node/795654 and the OpenAPI spec linked there.
- NASS Agricultural Prices: https://esmis.nal.usda.gov/publication/agricultural-prices
- WASDE: https://esmis.nal.usda.gov/publication/world-agricultural-supply-and-demand-estimates
- NASS Quick Stats API and terms: https://quickstats.nass.usda.gov/api
- MyMarketNews API: https://mymarketnews.ams.usda.gov/mars-api
- AMS hay quality guidelines: https://www.ams.usda.gov/sites/default/files/media/HayQualityGuidelines.pdf
- CME market data fee lists and policy: https://www.cmegroup.com/market-data/files/december-2026-market-data-fee-list.pdf, https://www.cmegroup.com/articles/2026/update-to-our-market-data-online-access-policy.html
- UW–Madison Extension hay market reports: https://cropsandsoils.extension.wisc.edu/
