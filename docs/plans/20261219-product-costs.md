# One cost per product (2026-12-19)

**Status:** planned, not started (D40). The maintainer chose the direction and the selection rule on
2026-12-19 and will schedule the work later.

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

## What changes

### 1. Parameter files (pipeline, `publish`)

Each crop's file gets a `products` list. Each program gets the products it is made of.

- **`products[]`:** `id`, `name`, `rate` (per application, as the trials applied it), `generic` (D38's
  grouping: a generic is named by its active ingredients), `default_cost` ($/acre per application, null when
  none), `default_cost_basis` (legacy, survey or null) and `default_cost_source`.
- **`programs[].products`:** `[{product, uses}]`. For example, Delaro Complete @ R3 fb R5 is
  `[{delaro-complete, 2}]`; Xyway LFR fb Lucento is `[{xyway-lfr, 1}, {lucento, 1}]`.
  - `uses` counts applications of the product. It is not the program's sprayer passes: `applications` stays
    on the program for the application cost. Heads Up as a seed treatment is one use and no pass.
- **A program's `default_cost`** becomes Σ uses × the product's default, rounded to the cent (L18), and null
  when any part has no default (missing is null, never 0). It stays in the file, so the API's per-program
  answer and the parity tests don't move.
  - Basis `derived` folds into this: every program is derived from its products.
  - The legacy per-program defaults become per-product defaults. Phase 1's first check is that every legacy
    multi-product or multi-pass default equals the sum of its parts. They do for every one checked so far:
    - Xyway LFR + Topguard EQ: 22.98 + 11.99 = 34.97;
    - Endura R1 fb R3: 2 × 41.32;
    - fluazinam fb Miravis Neo: 59.04 + 27.92.

    Any that doesn't goes to `docs/legacy-audit.md`.
- **Where the composition comes from:**
  - `pipeline/costs.py`'s `RULES` already price soybean foliar per product (`Priced`: one product, one survey
    column, times the applications). Extend a rule to a list of parts.
  - Publish's `cost_parts` already list the corn and white mold combinations.
  - The legacy programs need their parts written once (19 corn, 11 white mold, 4 alfalfa). Most are a single
    product.
  - The price request (`20261218-product-prices.md`, 35 products) is already per product, so the supplier's
    prices drop straight into `products[].default_cost`.
- **Product ids:** a slug of the name (`delaro-complete`). If one crop ever uses a product at two rates, the
  two are separate products, with the rate in the id (`xyway-lfr-15.2`). Publish stops if two products of a
  crop share an id.
- **Checks:**
  - Every program's parts are products of its crop.
  - Every product is used by a program.
  - A program's `rate` text agrees with its parts' rates.
  - A product named the same in two programs has one rate, or is two products on purpose (a note says why).
- **Republish all four crops** (from a clean commit, then `bin/types`). The models don't change, so this is a
  costs-only republish: the posteriors are identical, and only the products and the version move. Record it
  in the pipeline log.

### 2. API (`service.calculate` and `sweep`, REST, MCP)

- **The request takes `product_costs: {product_id: number | null}`.** Null leaves out every program that uses
  the product. Each program's product cost is Σ uses × the product's cost (the user's, else the default).
- **`costs` (per program) stays as an override.** It wins over the sum. It is for outside users and the chat
  agent ("my retailer quotes the R3 fb R5 program at $40"). The web app stops sending it.
  - Validation: unknown product ids, negative costs, and a product cost and a program cost both given for one
    program (allowed, the program's wins; say so in the response).
- **The response echoes `product_costs` used**, each marked default or the user's, beside the programs'
  product costs as now. A program's result lists its parts, so a client can show "2 × $23.44".
- `models.py` builds the request model's product fields from each crop's file (ids, names, rates, defaults in
  the OpenAPI schema), as it does for the inputs. MCP tools take the same field.
- **Tests:**
  - At the defaults, every program's product cost equals today's, so the parity fixtures don't move.
  - A product cost changes every program that uses it.
  - Null leaves those programs out with a `left_out` reason that names the product.
  - A program override wins.
- `tmp/cpn-agent`'s ROI port is to be replaced by this API anyway (CLAUDE.md): note the new field for that
  work.

### 3. Web (`CostTable`, the crop state, the results)

- **The cost list has one row per product.** Branded products A–Z, then generics A–Z (by `generic`). Each row
  shows:
  - the checkbox;
  - the name, with its rate below;
  - `CostInput` (the shared box: "$", shown to the cent, the yellow fill when empty);
  - "No default cost" or "Enter a cost" when the box is empty.
- **Checkbox per product (D40):** unchecking a product mutes every program that uses it. A program counts as
  checked only if all its products are. As now, unchecked programs stay in the results, grayed out below the
  rest. The summary line counts products ("19 of 19 products checked · default costs · 5 need a cost").
  - Ruling out a single timing (only R3) is not possible in this design. If that is wanted later, it belongs
    in the results (the earlier option 2), not on the cost tab.
- **Tooltips:**
  - A product's tooltip gives where its default cost comes from and the programs that use it ("Used in
    Delaro Complete @ R3, @ R5, @ R3 fb R5").
  - The trials note added on 2026-12-19 (`programNote`: trials, years, trials by disease) moves to the program
    names in the results, in the table's rows and the ranking's labels, where programs are still listed one
    by one.
- **Crop state:**
  - `costs` and `costErrors` are kept per product, and `selected` per product.
  - A program's product cost and inclusion are derived in `src/lib/` (pure TypeScript with tests), not in a
    component.
  - The request sends `product_costs` for the changed products only, as `costs` is sent today.
- **The CSV and the results table** keep a row per program: product cost, total cost, as now.
- **Alfalfa** has a product per program, so its list looks the same as today.

### 4. Records

- D40 in `docs/decisions.md` (written 2026-12-19, *planned*); its status updated as phases land.
- `pipeline/README.md` (publish's products) and `docs/source-data.md` (where each product's default comes
  from).
- `docs/legacy-audit.md` for any legacy default that isn't the sum of its parts.
- README's API example, and the About page's cost sentence.

## Order and size

1. Pipeline and parameter files, then republish (about half a session). The legacy parts are written once by
   hand in `publish` beside `cost_parts`. Soybean foliar's come from `costs.py`'s rules.
2. API and MCP, and `bin/types` (about half a session).
3. Web (about half a session): mostly `CostTable` and the crop state. `CostInput`, `Tip` and the summary line
   are already built.

This can go before or after the maintainer's price list. After it is simpler: the prices are per product, so
the republish takes them in one go.

## Open questions (for the maintainer, when this starts)

1. **Products at two rates in one crop:** none in today's published programs, as far as the rate text shows;
   phase 1's check confirms it. White mold's Endura is written "8 fl oz" in two programs and "8 oz" in the
   Sporecaster one. It is a dry product, so "8 oz" is right (`20261218-product-prices.md`), and one product
   row fixes the spelling. If one turns up, make it two rows, or one price per unit (e.g. $/fl oz) scaled
   by the rate? Two rows is simpler to read.
2. **Keep per-program `costs` in the API?** Recommended: yes, as an override for the agent and outside users.
   The web app won't use it.
3. **A tank mix's parts** (chlorothalonil 720 + Folicur + Topsin 4.5 FL): three products, each with a box.
   Topsin's box would then also price "Topsin 4.5 FL @ R3".
