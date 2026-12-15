# schema/

Reference lists the data template, the validator and the adapters share. One source of truth: the blank templates' dropdowns and the validator are generated from these files.

## Products

- `products.csv`: one row per product, under its **label name** (`Headline AMP`, not `HeadlineAMP` or `Headline_AMP`). `type`: fungicide, insecticide, herbicide, biological, adjuvant, nutrient, other, experimental, check (`Nontreated`). Generic products whose brand wasn't recorded are named for their active ingredients, `(generic)`. `status`: `draft` (from the legacy data and general knowledge, unchecked) or `verified` (registrant, registration, ingredients and concentrations checked against the label in `source`; 2026-12-11). Copies of the labels read are in `data/labels/` (by EPA registration number), since label URLs change.
- `ingredients.csv`: one row per product × active ingredient, with its mode-of-action group (`moa_scheme` FRAC, IRAC or HRAC; `moa_group`) and concentration (% by weight, from the label).
- `label-rates.csv`: label use rates per product × crop: min and max per application, `rate_unit` (fl oz/A, oz/A, lb/A, pt/A, qt/A, gal/A, L/ha, % v/v, fl oz/100 gal, dilution, g/cwt seed), maximum per season in the same unit, notes, and the label as source. Soybean rows give the white mold rate where the label has one. A min and max can span timings (e.g. a lower early-season rate).
- `aliases.csv`: every product name as written in the legacy data, mapped to a treatment in clean names. `+` joins products applied together (tank mix, adjuvant); ` fb ` ("followed by") joins sequential applications. Adapters use it; the validator rejects names that are neither a product nor an alias. An empty treatment means the legacy value is not a product (e.g. a header row read as data).

Code names on a product's label (Lucento is F9654-1 on its label; Delaro is USF 0728) are aliases of that product, not products of their own.

Rules: product names never contain ` + ` or ` fb `. A name that the legacy data uses for two different things gets a note, not a guess.

## Places

- `places/counties.csv.gz`, `places/places.csv.gz`: the US Census Bureau's 2023 Gazetteer files for counties and places (public domain): state, name without its legal suffix, internal point rounded to 0.01°. The validator checks each trial's County and Nearest town against them (`curation/places.py`, which says where they were downloaded). No Canadian provinces.
