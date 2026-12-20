# One cost per product (2026-12-19)

**Status:** built (branch `d40-product-costs`, 2026-12-20), as amended by D41; waiting on the maintainer's dev-server review. The maintainer chose
the direction and the selection rule on 2026-12-19, and the shared per-unit catalog on 2026-12-20.

## Why

The cost tab asks for one product cost per *program*. A program is a product (or a few) at a timing, so one
product shows up several times:

- **Soybean foliar:** Delaro Complete @ R3, @ R5 and @ R3 fb R5; the same for Miravis Top; the generic
  azoxystrobin + propiconazole @ R3 and @ R5.
- **Corn:** Xyway LFR at planting, alone and before Topguard EQ, Lucento and Trivapro. The three foliar
  products also appear on their own.
- **White mold:** Endura (R1 fb R3, R3, Sporecaster), Cobra (2 programs), Domark (2, no default), fluazinam
  (2), Miravis Neo (2), Heads Up (2, no default).

The user has to type the same price into several boxes, and the defaults can disagree. Today they agree only
because `pipeline/costs.py` and `publish`'s `cost_parts` happen to give the same rule to each copy. Programs
without a default make it worse: entering Domark's price once doesn't price "Cobra @ V4/V5 fb Domark @ R3".

The legacy Shiny app did not do this either. Its `build_costs_ui` (`global.R`) has one input per program,
like ours.

**Decided (the maintainer, D40):** ask for each product's cost once, and compute each program's product cost
from its products, two-pass programs included. A checkbox per product, not per program: not having access to
a product is the likeliest reason to leave programs out. List the generics after the branded products.

## Amended (D41, the maintainer, 2026-12-20)

**One product catalog for every crop, priced per unit, shared across the tabs.** 57 programs over the four
crops use 33 products (corn 16, soybean foliar 19, white mold 7, alfalfa 4; Adastrio, Aproach Prima,
Delaro Complete, Lucento, Miravis Neo, Quadris, Revytek, Topguard EQ, Trivapro and Veltyma in more than one).
A product has one price per unit; each program's parts carry the rate, so a price entered once reaches every
program in every crop. A switch shows the prices per unit or per application; a default-price adjustment
(−10% to +10%, widened to ±25% the same day, below) moves every default at once. Checks done before starting: every legacy default made of
several products or passes is the sum of its parts (Xyway LFR + Topguard EQ, + Lucento 41.53, + Trivapro
43.21; Endura 2 × 41.32; fluazinam + Miravis Neo 86.96), and no crop applies a product at two rates.

## Amended again (the maintainer, 2026-12-20, after the first review)

- **The default-price adjustment is ±25%** (`PRICE_CHANGE_LIMIT`), and still moves only the prices the user
  didn't type.
- **Rates per the pricing sheet** (`docs/plans/20261218-product-prices.csv`, "Rate to price at"), for now:
  white mold's Miravis Neo at 13.7 fl oz (was 16), alfalfa's Quadris at 6 (was 9). Every other part's rate
  matches the sheet. The rate basis is for the maintainer to settle (they are asking).
- **Domark and Heads Up are priced** from the soybean program cost workbook's retailer quotes (a new basis,
  `retailer`): Domark $9.53 at 5 fl oz (2 quotes), Heads Up $6.00 per application (1 quote, 0.5 oz/acre).
- **Sources for users, with the quotes:** `default_price_source` is short ("2024–25 U.S. fungicide cost
  summary", "Retailer quotes (soybean program costs, 2025)"); `default_price_detail` keeps the full
  provenance; `default_price_quotes` (`{count, low, high}`, $ per unit) gives the quotes' range where known.
  The tooltip shows the source and the range, not the column or the per-unit arithmetic.
- Built: catalog `2026-12-20-95cb92e`, white mold `2026-12-19-86a29f6`, alfalfa `2026-12-17-1f092e4`
  (costs only; `docs/history/pipeline-log.md`). The web's use of the new fields (the tooltip, the slider's
  range and ticks) is separate work.

## What changes

### 1. The product catalog and the crop files (pipeline)

- **`params/products.json`** (new; schema `src/cpn_roi/products.py`, written by `pipeline/products.py`):
  `version`, `provenance`, `products[]`: `id` (slug of the name; generics of their active ingredients),
  `name`, `generic` (active ingredients, null when branded), `active_ingredients`, `unit` (`fl oz`, `oz`, …;
  `application` for a product with no per-acre rate: Heads Up, OxiDate 2.0), `default_price` ($/unit, full
  precision), `default_price_basis` (`survey`, `legacy`, `retailer`, `supplier` or null), `default_price_source`,
  `default_price_detail`, `default_price_quotes`, `notes`.
- **The default price, one per product:** the 2024–25 cost summary's U.S. median per unit where it prices the
  product, as `costs.py`'s rules match it now (same product, or a generic of the same active ingredients);
  else the legacy default ÷ the legacy rate, where a legacy program is that product alone; else null. No
  proxies (D39): Topsin stays null (its column is unreliable), Headline (EC) keeps its legacy price (the
  summary priced Headline SC), Folicur stays null. Defaults that move are listed in the pipeline log
  (expected: corn's Quilt Xcel $10.50 → $14.27, L34; white mold's Delaro Complete and Miravis Neo, and some
  of alfalfa's, from their legacy per-crop prices to the summary's).
- **`programs[].parts`** in each crop file: `[{product, rate, uses}]`, the rate per application in the
  product's unit (1 for `application` products). `rate` (text) and `applications` (sprayer passes) stay.
  `default_cost`, `default_cost_basis` and `default_cost_source` leave the crop files: a program's default is
  priced from the catalog when served (`products.program_cost`: Σ uses × each application, price × rate, to the cent, half-up), so new
  prices are a catalog publish, not four crop republishes. `provenance.cost_source` goes the same way.
- **Checks (publish):** every part a catalog product; one rate per product within a crop
  (`products.part_problems`); each program's `rate` text agrees with its parts; `uses` agrees with the
  passes where every use is sprayed; every catalog product used by some program; at the current defaults,
  every program's cost equals today's except the listed moves.
- **Republish all four crops** (costs-only: the posteriors are identical), with the waiting fixes: soybean
  foliar's pressure text without ", late in the season"; Endura's rate "8 oz" (a dry product). Then
  `bin/types`. Record in the pipeline log.

### 2. API (`service.calculate` and `sweep`, REST, MCP)

- **`product_prices: {product_id: $/unit | null}`.** Null leaves out every program that uses the product
  (`left_out` names the product). **`default_price_change`** (percent, −25 to 25, default 0) moves the
  default prices only; a given price is used as given.
- **`costs` (per program, $/acre)** stays as an override for outside users and the chat agent; it wins over
  the products' sum (said so in the response when both apply).
- **The response echoes** the prices used (each `default` or `user`, the adjustment applied) and the catalog
  version beside the crop's; each program's result lists its parts (product, rate, uses, cost per
  application), so a client can show "2 × $23.44". The crop spec (`get_crop`) lists the crop's products
  (catalog order: branded, then generics) and each program's parts and default cost.
- `models.py` builds the price fields from the catalog (ids in the schema); MCP tools take the same fields.
- **Tests:** a price changes every program that uses it, in every crop; null leaves those out; the
  adjustment moves defaults and not given prices; the override wins; parity fixtures pass the costs they
  were made with.

### 3. Web

- **Shared state across the crop tabs:** product prices ($/unit), product checkboxes, the per-unit or
  per-application switch, the adjustment. The application cost stays per crop.
- **The cost list, per crop tab, one row per product of that crop:** branded A–Z, then generics A–Z. The
  checkbox; the name with its rate in this crop; the price box (`CostInput`), per unit or per application by
  the switch (per application = price × this crop's rate; `application` products are the same either way);
  "No default price" / "Enter a price" when empty. The adjustment as a slider (−25% to +25%, steps of 1%)
  above the list.
- **Checkbox per product (D40):** unchecking a product mutes every program that uses it, in every crop. A
  program counts as checked only if all its products are. Unchecked programs stay in the results, grayed out
  below the rest. The summary line counts the crop's products.
- **Tooltips:** a product's default source and the programs that use it here; the program notes
  (`programNote`) move to the program names in the results.
- **Pure TypeScript in `src/lib/`** (tests): unit conversions, a program's cost from its parts (the same rule
  as `program_cost`), inclusion by product, the ordering, the request (`product_prices` for changed products
  only, the adjustment when not 0).
- **The CSV and the results table** keep a row per program.

### 4. Records

D40/D41 in `docs/decisions.md`; `pipeline/README.md` (the catalog step), `docs/source-data.md` (each
product's default), `docs/legacy-audit.md` (L34 resolved; the per-crop legacy prices replaced), README's API
example, the About page's cost sentence, and a note for the agent prototype (`tmp/cpn-agent`'s port is to be
replaced by the API).

## Order (2026-12-20)

1. The schema (`products.py`, `params.Part`), then the pipeline and republish (an agent), with the web's pure
   TypeScript alongside (an agent).
2. API and MCP, `bin/types` (an agent).
3. The cost tab and crop state; the maintainer reviews it in the dev server.

## Open questions (answered 2026-12-20)

1. **Products at two rates in one crop:** none (checked). Across crops it is the rule (Miravis Neo 13.7 and
   16 fl oz, Quadris 6 and 9): D41 prices per unit, so it needs nothing. Within a crop, if it ever happens,
   publish stops; the per-application view is then ambiguous for that product.
2. **Keep per-program `costs` in the API:** yes, as an override for the agent and outside users.
3. **The tank mix:** three products (chlorothalonil 720, Folicur, Topsin 4.5 FL). Topsin's price also prices
   "Topsin 4.5 FL @ R3", and unchecking it mutes both.
