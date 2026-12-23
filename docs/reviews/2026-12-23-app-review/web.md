# Web review (area `web`)

Method: read all of web/src except generated types, fixtures and most test files. Ran the app (own ports, headless Chromium, desktop, iPhone 13 viewport and iframe) against the current parameters. Existing checks: 230 Vitest tests pass, svelte-check 0 errors. Scripts and screenshots not kept.

## Findings

### 1. White mold's default answer rests on two trials beyond the severity cap the app tells users it applies
high | M | reproduced | needs a maintainer choice
Where: `params/soybean.json` class `moderate-or-high` (severities), `src/cpn_roi/service.py` `program_benefit`; shown by `Summary.svelte`, `WhatIf.svelte`, `PressureField.svelte`; claim at `About.svelte:211-212`.
- About says severity is "capped at 40 because too few trials lie above it", and the custom input stops at 40. The class, which is the default view, averages the straight line over its 10 trials' DIX, including 77.6 and 82.4.
- Endura @ R3 shows +$85.25/acre in the class. Custom value at the class's own median (32) gives +$53.69; at the cap (40), +$80.30. Averaging only the 8 trials at or under 40 gives +$47.73; clipping the two to 40 gives +$54.24.
- Endura @ R1 fb R3: $77.82 in the class, $36.04 at 32, $28.38 over the 8 trials.
- Two programs have "the whole interval above $0" in the class; none does at 32.
- On one screen the headline says $85.25 while the What-if line crosses "Moderate or high · yours" at about $54. The only explanation is a footnote that the class "can differ from the curve there".
- The other crops' class and point results differ by at most $1.24.
- Affects everyone opening the white mold tab. D21 chose class averaging and D15 the cap; I found no record of the two conflicting.
Fix: apply the cap to class severities (clip or leave out), or keep them and say so in the class text and About.

### 2. The disease-pressure note describes the wrong calculation
medium | S | traced | no choice
Where: `PressureField.svelte:19`.
"Each class's results are calculated at the average non-treated severity of its trials." They are not: results are averaged over the trials' severities, and the marked value is the median (methods section 8.6; the line below each class says "Averages its N trials · median"). D21 replaced the single-severity method. In white mold the mean is 40.1 and the median 32.
Fix: "Each class's results are averaged over its trials' severities."

### 3. About's methods and accuracy claims do not match the current models
high (misleading statements about accuracy) | S (one page) | traced against methods.md, the parameter files and `pipeline/build/*/validation.md` | wording is the maintainer's
- **Alfalfa calibration** (`About.svelte:193-195`): says every crop's curve "had to reproduce the trials' average benefit in every disease-pressure class". Alfalfa fails that check (p 0.022; moderate class under by 4.7 points) and is published by override. The alfalfa bullet (279) says benefits "held up well". The failure appears only in the collapsed "About these estimates" notes, as failing "narrowly".
- **Selection rule** (190-195): "never above the largest benefit seen in the trials" and "small without disease" are now diagnostics, not requirements (D28), and corn's form was kept by the maintainer's choice.
- **Corn accuracy** (264-266): "70–80% chance paid in about 55%" is from before D37. The current report has 74% predicted against 65% observed, within its error. The low-class "32% against 16%" is now 32% against 12%.
- **Log scale** (231-232): "predicted held-out years better" for corn and both soybean crops. For soybean foliar it tied (−7.0 ± 12.9).
- **Soybean foliar coverage** (274): "the 95% intervals covered 94% of held-out trials". Those are predictive intervals for trial rows, plot noise included. The app's 95% intervals are for the average return, and the same page says a single field varies more. Readers will take it as coverage of the bands they see.
Fix: rewrite these sentences; take the validation numbers from a generated file so a refit cannot leave them stale.

### 4. "Rests on only 56 trials": a class shortage is reported as the program's total
medium | S | reproduced | no choice
Where: `flags.ts:61-62` (tag), `flags.ts:102` (caution), `flags.ts:83` (legend).
The API raises `thin_data` for under 10 trials overall or under 5 in the chosen class. The web always prints the overall count. White mold, Low: the headline caution reads "Cobra @ V4/V5 rests on only 13 trials"; the real reason is 1 trial at low pressure. Endura @ R3 is tagged "21 trials" (1 in the class), Endura @ R1 fb R3 "17 trials" (0 in the class). Also corn none-or-trace (Quilt Xcel "35 trials", 3 in the class; Topguard EQ "43 trials", 4) and foliar high (Delaro Complete @ R5 "32 trials", 0 in the class).
Programs flagged only for the class, of those the fit publishes: corn 4/1/1/1 by class, white mold 0/5/0, foliar 1/1/1/3, alfalfa 0/0/1.
Fix: have the API send the class count, or a separate flag kind, and word the tag "1 trial at low pressure".

### 5. An unusable price survives a tab change as an error on a box that looks valid, and blocks other crops
medium | S | reproduced | no choice
Where: `CostInput.svelte:36-45`, `product-prices.svelte.ts` `priceErrors`, `crop-state.svelte.ts:126-129`.
Type "abc" in Quadris' price on Corn, then open Soybean: foliar diseases. Its Quadris box shows 7.20, marked invalid with "Not a number", and its results are stuck on "Fix the highlighted inputs". Focus and blur do not clear it; the user must retype or reset. The error is shared but the bad text is local to one box.
Fix: keep the error in the box that has the bad text, or store the text with it.

### 6. A failed request is a dead end: no retry
medium | S | reproduced | no choice
Where: `App.svelte:61-71` (`{#await loadCrop(id)}`), `roi-query.svelte.ts:58-75`, `About.svelte:16`.
- Crop spec: with one 503 (the Worker's own "The calculator is starting; try again in a moment."), the tab shows "Couldn't load Corn…" permanently. Switching tabs after the API recovered did not help; only a page reload did. A network failure shows the raw "Failed to fetch".
- Results: after a 503 and recovery, the error and dimmed results were still there 8 s later, with no button. Changing an input is the only way out.
- The Worker sends `Retry-After: 5`, which nothing reads. It waits up to 60 s for a start, so an ordinary cold start should only be slow; this needs a failed start or a dropped connection, which is common on field phones.
Fix: retry 503 and network errors a few times with backoff, then show "Try again".

### 7. Notes do not open on touch screens
medium | M | reproduced (iPhone 13 emulation; hover works on desktop) | small design choice
Where: `Tip.svelte`, `FlagTags.svelte`; Bits UI's tooltip ignores touch by design.
Tapping Yield, Disease pressure, Best chance to break even or a program name opened nothing, although each has a dotted underline. Lost on phones: input definitions (yield is "without a fungicide"), what Main disease does, a price's source and quote range, a program's trials and cost make-up, breakeven cost, and the full caveat behind a tag. The chance note is repeated under the results.
Fix: open on tap (a popover for touch), in one shared component.

### 8. On a phone, corn's last-ranked program has no name in the ranking chart
medium | S | reproduced at 390 px | no choice
Where: `netBenefit.ts:148-154`.
The row at 24% (Xyway LFR fb Lucento) has no label, nor its `*` mark. The two rows above it overlap. PLAN.md lists only the overlap; the missing name is worse. The Table view names it.
Fix: `interval: 0` on both category axes, and row height from the wrapped line count.

### 9. Alfalfa's "trials" are cuttings
medium | S | reproduced | wording choice
Where: `pressure.ts:42,110`, `About.svelte:350-353`; the API's class `trials` field and description say the same.
The classes read "Averages its 31 / 15 / 4 trials", 50 in all; alfalfa has 15 trials (About says so on the same card). They are trial × cut × interval. "Only 4 trials had high disease pressure" is 4 harvests from 2 trials (validation.md), so the evidence looks twice as broad as it is.
Fix: carry the unit ("harvests from 2 trials") in the parameter file.

### 10. A decimal comma is silently read as a different number
low | S | reproduced | no choice
Where: `inputs.ts:16-21`. All commas are stripped, so "0,5" for price becomes 5 (default $5.00, no error) and "4,50" becomes 450 (caught only by the range). Product prices have no upper limit, so "12,50" becomes $1,250. "0x10" is accepted as 16.
Fix: accept commas only as thousands separators; otherwise an error.

### 11. The CSV has no byte-order mark, so Excel can garble it
low | S | file bytes reproduced, Excel not tested | no choice
Where: `csv.ts:109`, `Results.svelte:54-56`. Soybean foliar's file has `×` and `–` ("Miravis Top: 2 × 13.7 fl oz"). Excel on Windows usually opens such a file in the local code page.
Fix: prefix `\uFEFF`, or write "x" and "-".

### 12. Every crop loads and recalculates whether or not it is open
low | M | reproduced | no choice
Bits UI renders inactive tabs, so opening the page makes 12 API calls: 4 specs, the same 4 again for About, 4 calculations. By the code, a shared-price or slider change recalculates all four crops. This is also why finding 6 breaks tabs the user has not opened.
Fix: mount a crop on first visit, and cache `loadCrop`.

### 13. Small wording and dead code
low | S each | traced or seen
- `Results.svelte:133`: "Each band is the 95% interval", but two bands are drawn (80% and 95%). `inner_level` is already there.
- `whatIf.ts:245`: the probability axis is labelled "<1%" at 0 and ">99%" at 1; an axis should read 0% and 100%.
- `inputs.ts:25`: "Enter a application cost".
- `netBenefit.ts` `describe`, `costBenefit.ts` `describeCostBenefit`: the charts' text alternatives count unchecked programs, so they can disagree with the headline.
- `Results.svelte:46-50`, `Sources.svelte:13-15`: "Using default values for…" cannot appear, because the web sends every input (or the class) in each request.
- Negative dollars mix "−$3.18" and "-$3.18" (`format.ts`).

## Checked and sound
- **Requests:** an overtaken request is aborted and cannot overwrite a newer one. Old results are dimmed, and their input line comes from the response, so old numbers never carry new inputs.
- **Numbers:** the table, cards, charts and CSV print the API's fields; the only arithmetic is interval + cost in the cost chart, which is right. Blank stays null, never 0.
- **Prices:** the web's pricing rule follows the API's, and its parity tests pass. By reading: typing the shown default keeps the default; reset, checks and the view switch behave as documented.
- **Summary sentence:** none pay, none checked, all left out and one program are handled; ties go to the higher-ranked program.
- **Embed:** in a cross-origin iframe the height settled at once and shrank again on leaving About; no loop. Only the height is posted, so `*` is fine.
- **CSV injection:** no user text reaches the file.
- **Accessibility:** inputs have labels and tied errors, the table has headers and a caption, charts expose a real description, chart animation is off. No sideways scroll at 320, 360, 390 or 768 px. I did not run axe or measure contrast.
- **About:** 97 trials, 23 programs, the DIX 20 rule, the price sources, the interval and chance definitions and the soybean foliar low-class numbers match.
- **Design:** logic sits in tested TypeScript, components are thin, ECharts loads on demand. Bundle size not measured (no build).

Unconfirmed, for the pipeline reviewer: the app shows white mold's trial years as 2019–2024 (`provenance.data_years`); methods.md's table says 2017–2024.
