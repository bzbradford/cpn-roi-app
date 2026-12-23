# Agronomy and economics review

Run in-process against the published parameters (corn bf474e5, soybean 8ccc680, soybean-foliar d730e4c, alfalfa 3f5a2af, products 809fe39). Scripts: (scratch, not kept) agronomy/ (s.py scenarios, cal.py, raw.py, t.py, f.py). "Raw" means simple means of the rows in the fit, unweighted.

Sources: [CORN] CPN-2011-W corn foliar efficacy table, 02/2026 (cropprotectionnetwork.s3.amazonaws.com/corn-foliar-efficacy-guide-2026.pdf). [SOY] CPN-1019-W soybean foliar table, 02/2026 (same host, soybean-foliar-efficacy-guide-2026.pdf). [WM] CPN-5001, 02/2026 (cropprotectionnetwork.org/publications/pesticide-impact-on-white-mold-sclerotinia-stem-rot-and-soybean-yield), read through a page summariser: check its figures before quoting them. [ISU] 2026 Iowa custom rate survey, A3-10. [UNL] 2026 Nebraska corn budget #024. I read the PDFs of CORN, SOY, ISU and UNL directly.

## Findings

**1. With tar spot named, the top-ranked products are not labeled for tar spot** | high | M | reproduced | src/cpn_roi/service.py (ranking), params/corn.json `disease_theta`, web/src/components/DiseaseField.svelte, api/mcp.py
- [CORN] rates Quadris, Tilt and Proline NL (not labeled) for tar spot. With `disease=tar-spot`, high class, other inputs default, Quadris is 1st (+$10.4, 58%) and Tilt 4th (+$8.6). At moderate, 210 bu and $4.20, they are 1st and 2nd and the only two programs above $0.
- Their tar spot control (33% and 28%) rests on 3 trials each, all with 8.4% tar spot or less, applied to a class averaging 42%. The thin-disease flag says "3 trials"; nothing says "not labeled". They win on cost ($17.20 and $13.23 against about $33).
- Same gap elsewhere: Xyway is NL for southern rust, Quadris NL for soybean target spot. No label, preharvest-interval or resistance wording exists in the app components, web lib, API or MCP text (searched). [CORN] and [SOY] list harvest restrictions of 7–36 days, or growth-stage limits.
- Affects: growers with tar spot, and any agent asked "best fungicide for tar spot".
- Fix: a sourced label status per program × disease; flag NL programs or drop them from the ranking when that disease is named; carry the CPN harvest restriction; add one "read the label" line to the app and MCP instructions. Choice needed: hide or flag.

**2. Heads Up is shown as paying under white mold; its own trials and CPN's publication say it does nothing** | high | M | reproduced | params/soybean.json programs 13 and 14; the program-publishing rule (`soybean.PROGRAM_RULE`)
- Served, default class: +3.2 bu, +$32.4/acre, 61% chance. At low it is one of only two programs expected to pay (+$6.0); at none it is named the best program (−$2.7).
- Raw, its 5 trials at DIX 20 or more: DIX 49.6 treated against 49.0 non-treated, +0.5 bu (worth about its $6 cost). One trial (2023 MI Entrican, +10.5 bu) carries that; three of the other four lost yield. At zero disease: 0.0 bu.
- [WM] reports −0.27 bu/acre and DIX +1.95 for Heads Up.
- Cause: pooling pulls its θ to 0.916 (8% control) and gives it nearly the common slope and a positive intercept. The lognormal mean adds about 0.47 bu ($5.6) to every program in this class whatever its control.
- It is flagged thin (8 trials), but the flag does not say its own data show no effect.
- Fix: do not publish (or mark "no control shown") a program whose own disease control is not distinguishable from zero. Check program 14 (Heads Up fb Domark) too: raw +3.5 bu in heavy trials, −3.4 at zero disease. Choice needed.

**3. The same white mold field gets $85 or $54 depending on how pressure is entered, and the API text says they are the same calculation** | high | S for the text, M for the cap | reproduced | src/cpn_roi/api/mcp.py:74,85; api/models.py:868; web/src/components/PressureField.svelte:19
- Endura @ R3: class "moderate-or-high" gives +10.9 bu, +$85.2. The response echoes `severity: 32`; sending severity 32 gives +8.3 bu, +$53.7. Fluazinam: −$2.2 against −$17.2. DIX 40, the input's maximum, gives $80.3, so no allowed entry reproduces the class.
- The class averages 10 trials, two at DIX 78 and 82, beyond the cap set because those trials drive the slope (D15).
- The MCP and by_pressure_class text say results are "at the class's representative severity"; the app note says "at the average non-treated severity". Both are wrong: it is the average of the results over the trials.
- Affects: agents that re-send the echoed inputs, and what-if against the ranking.
- Fix: correct the three texts; echo severity as null, or label it a median, when a class is used; decide whether class nodes should respect the DIX 40 cap. Choice needed on the cap.

**4. The headline assumes the disease happens; the grower decides before knowing** | medium | L | reproduced | default classes, `summary.ts`, Summary.svelte
- The input is described as end-of-season non-treated severity, so it is disclosed, but nothing helps a grower estimate it or shows the cost of being wrong. Q8a and Q12 cover the default and an "unsure" option; these numbers show the stake.
- Chance of the high class needed to break even, if the alternative is none-or-trace: Endura @ R3 31% (+$85 or −$39); Veltyma on corn 46% (+$28 or −$24); Topguard EQ on soybean foliar 38%. If the best a corn grower expects is the default moderate class, Veltyma needs 91% and Quadris 54%.
- White mold opens on moderate-or-high, where 9 of 11 programs pay; at none, 0 of 11 do.
- Fix: show the loss if disease stays low beside the headline (by_pressure_class already has it), or let the user weight the classes. Choice needed.

**5. The corn ranking is mostly a price ranking, but reads as a product ranking** | medium | M | reproduced | summary.ts, ResultsTable.svelte, mcp.py INSTRUCTIONS
- At the defaults, rank correlation of net benefit with cost is −0.70, with yield benefit 0.03. The top 10 span $7.0 to $1.0; each 95% interval is about $23 to $27 wide.
- First and second are Quadris and Tilt, single-mode products (groups 11 and 3), with no resistance note.
- In trials with both, Veltyma beat Quadris by 2.3 points of yield (SE 0.8, 34 trials) and Tilt by 3.7 (SE 1.3, 35 trials): about $20 and $34 at the defaults, more than the $15.50 and $19.50 cost gaps. The tool ranks Veltyma 7th. This is a raw comparison, not a refit.
- No response gives the uncertainty of a difference between two programs, which is what an agent comparing products needs.
- Fix: say when the leading programs are not distinguishable; add a paired difference with its interval; have the statistics reviewer check the head-to-head gap against the pooled model.

**6. Miravis Neo @ R3 (white mold) is priced at a rate most of its trials did not use** | medium | S | reproduced | pipeline/products.py:366; docs/legacy-audit.md:208
- 7 of its 9 trials in the fit used 16 fl oz, 2 used 13.7. It is priced at 13.7 ($23.71). At 16 fl oz it costs $27.69 and net falls from +$16.3 to +$12.3.
- The audit's reason ("most of its trials applied 13.7") is wrong for this program; it holds for the fluazinam fb Miravis Neo program.
- Related, already open as Q8d: that program's fluazinam is priced at 16 fl oz, but all 12 of its trials used 12. At 12 its net moves from −$18.6 to −$3.9.
- Fix: price the tested rate, or show both rates. Choice needed (with Q8d).

**7. Default prices make corn look better than late 2026 does** | medium | S | reproduced; price sources partly from search excerpts | params/corn.json inputs, params/products.json
- Corn defaults to $5.00; the December 2026 WASDE season average is $4.60 (DTN and RFD-TV reports, not checked in the USDA table). Programs that pay at moderate: 10 of 19 at $5.00, 6 at $4.60, 3 at $4.20.
- Application is $10 for every crop. [ISU] averages: tall-crop ground $11.15, aerial $12.00, drone $12.50. At $4.60 and $12, 3 of 19 pay.
- [UNL] lists Revytek at $489/gal ($3.82/fl oz) against the default $2.93; at that price Revytek goes from +$4.5 to −$2.6 (12th). UNL uses list prices, so this is an upper guide.
- Soybean's $12.00 agrees with the reported $12.10.
- Fix: Q11 for the crop price; a corn-specific application default near $12.

**8. White mold shows only R3 and Sporecaster-timed sprays, against CPN's timing advice, without saying so** | medium | S for a note | traced | `soybean.PROGRAM_RULE`; About.svelte
- [SOY] note 6: white mold ratings are for R1–R2, with lower efficacy at R3 or later. The tool has no single R1 or R2 fungicide spray (Endura @ R1 and R2 fail the 5-heavy-trial rule), so its best program is "Endura @ R3". [WM] does list R3 sprays among the most effective, so the evidence is mixed.
- Aproach and Propulse, both rated G, are absent: the fit data hold only 1 to 4 trials per program.
- Fix: name the unpublished programs and why on the white mold tab, and state the timing advice. Choice needed on wording.

**9. One corn yield response for all diseases may undersell southern rust at moderate pressure** | medium | L | reproduced, not conclusive | D27, params/corn.json `disease_note`
- Trials at 5–20% severity where southern rust was over 60% of the rated disease: observed gain 7.8%, tool 3.7% (16 trials, gap 4.1, SE 1.8). At 20% or more: 7.2 against 6.4 (16 trials). Gray leaf spot leans the other way over both classes (2.8 against 4.0, 25 trials, SE 0.9).
- Of 8 disease × class cells, only this one passes 2 SE, so chance is possible. At 190 bu and $4.40 the gap is about $34/acre.
- Fix: retest with the 2026 trials beside Q7. No change now.

**10. Cobra's default price is a generic's** | low | S | reproduced | params/products.json `cobra`
- $0.3375/fl oz ($2.70/acre) is the median of quotes from $0.33 to $1.20. A generic lactofen is listed at $47.59/gal ($0.37/fl oz). At $1.20, Cobra at low pressure falls from +$12.6 to +$5.7 and Heads Up becomes the top program (see 2).
- Cobra is a herbicide that can burn leaves and abort flowers [WM]; the app does not say so.
- Fix: label the price as generic lactofen; add the injury note.

## Corn efficacy against the CPN table (PLAN.md open item)

Spearman correlation of percent control with the rating (P=1 to E=5, ranges averaged, NL and U left out):

| Disease | Programs | Correlation | Mean control by rating |
| --- | --- | --- | --- |
| Southern rust | 15 | 0.73 | E 85, VG 68, G-VG 66, G 57, F 36 |
| Tar spot | 11 | 0.68 | VG 48, G-VG 42, G 39, P 20 |
| Northern corn leaf blight | 15 | 0.57 | VG-E 67, G-VG 59, VG 35, G 25 |
| Gray leaf spot | 15 | −0.08 | VG-E 71, VG 66, E 61, G 53 |

- Agrees: Trivapro best and Tilt worst on southern rust; Xyway none on southern rust (NL) and poor on tar spot; Veltyma and Revytek best on northern corn leaf blight; Revytek and Delaro Complete near the top on tar spot.
- Disagrees: northern corn leaf blight, where products rated VG show only 22–39% control (Delaro 22, Proline 28, Aproach Prima 30, Delaro Complete and Headline AMP 32, Quilt Xcel 36, Trivapro 39), level with G-rated Tilt (30). Gray leaf spot, where Quadris is rated E but shows 55%, level with G-rated Tilt (54), while Revytek and Veltyma (VG-E) lead at about 75%.
- Not comparable: Quadris, Tilt and Proline on tar spot (NL), Proline on gray leaf spot (U), Adastrio on northern corn leaf blight (U).
- The CPN ratings are categories without published cut points, so this tests order, not level. The order is safe to quote for southern rust and tar spot; settle the northern corn leaf blight gap with the corn working group first.

## Left out of the economics (not stated in the app)

Drying, standability and harvest loss, silage and mycotoxins, resistance stewardship, carryover of white mold sclerotia. A short "not included" list on the About page would do (low, S).

## Checked and sound

- Corn's size and shape: at the defaults no program pays at none or low; raw trial means of 1.5, 2.0, 3.9 and 5.8% by class rise as the tool's do. Tar spot at 5–20% matches its trials (2.0 against 2.1).
- Mississippi southern rust, high: Trivapro first (+$45, 74%), Xyway alone last. Matches CPN.
- Soybean foliar: about 1% gain without disease and 4% at moderate, around the 2.7% mean of the 240-trial synthesis (search excerpt). Quadris falls to 15th of 18 at high pressure, consistent with its P rating on frogeye; two-pass programs never pay.
- White mold: nothing pays without disease. Endura has the best control, as CPN rates it (VG); Miravis Neo is weak (CPN: P).
- Alfalfa: no program pays in any class; chances of 3–10% at moderate fit Wisconsin's published 10–20% or less for 30-day cuttings (search excerpts). Yield is clearly labelled as the next cutting, dry.
- At-planting products carry no sprayer cost; two-pass programs carry two (one for Xyway or Heads Up fb a spray).
- Yield, price, severity and application-cost scenarios behaved sensibly, with out-of-range flags where expected.

Not checked: current registrations beyond the CPN 2026 tables, Willbur 2019 and Wise 2019 in full text, the Cobra label, and organic production (no program is identified as organic).
