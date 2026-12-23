# Review: api (calculation service, REST/MCP, Worker, deploy)

Scripts and output: `(scratch, not kept) api/` (`calc.py` independent re-derivation, `attack.py`/`attack.out` interface, `follow.py`, `soy.py`).

## Findings

**1. White mold's default result averages over two trials at DIX 78 and 82, twice the input's maximum of 40** | high | M | reproduced | `params/soybean.json` pressure class `moderate-or-high`; `service.program_benefit` (service.py), `roi.class_benefit`
D15 caps the severity input at DIX 40 because the slope above it rests on two Michigan trials. The class result uses those trials anyway: severities 22.6-37.2 (8 trials), 77.6 and 82.4; mean 40, median 32. This class is the default, so it is what a user sees first, shown as "DIX 32". On the log scale the benefit is exponential in severity, so the two trials dominate. Net $/acre at the defaults, served / the two capped at 40 / severity 32 typed:
- Endura @ R1 fb R3: 77.8 / 36.8 / 36.0
- Endura @ R3: 85.2 / 54.2 / 53.7
- Miravis Neo @ R3: 16.3 / 5.3 / 5.1
- Cobra @ V4/V5: 62.5 / 46.0 / 45.7
Mean over 11 programs: +$20 against DIX 32, up to +$42. The top program is the same either way, but choosing "custom" at the same displayed severity halves some answers. No flag says so; only a parameter-file note does. The other crops' differences are at most $1.24, although corn's high class also has 16 of 58 severities above its input max of 50 (to 87.9) and soybean foliar's 2 of 18; their log-damage form levels off.
Affects: every white mold user who keeps the default or picks the top class; the chat agent.
Fix: cap class severities at the input's maximum when publishing (or in `class_benefit`), and check in `params._problems` that they lie in range. **Maintainer's choice** (cap, drop the two, or keep and say it prominently).

**2. MCP tools silently ignore unknown or misplaced arguments and answer with the defaults** | high | S | reproduced | `src/cpn_roi/api/mcp.py` `calculate_roi`, `sweep_roi`
`calculate_roi(crop="corn", severity=30, price=9, yield=250)` returns success at yield 180, price 5, severity 9.6 with `notes: []`. `product_price` (a typo) is ignored too. REST returns 422 for the same mistake (`extra="forbid"`). Putting `severity` at the top level is a likely model mistake; only `defaults_applied` reveals it.
Affects: chat-agent users, who get confident numbers for someone else's field.
Fix: forbid extra arguments in the tools' argument models (and so `additionalProperties: false`), with a parity test. No choice needed.

**3. NaN and very large numbers: a wrong answer in one case, HTTP 500 in the others** | medium | S | reproduced | `service.py` (`calculate`'s cost check, `price_problems`), `roi.economics`, `models.py` (`costs`, `level`)
- `{"costs":{"1":NaN}}` returns 200: program 1 is ranked **first**, `net_benefit: null` (the schema says number), `breakeven_probability: 1.0`. (`cost < 0` is false for NaN, and the log branch's `threshold > -1` test falls through to -inf.) Same over MCP. `Infinity` is accepted as well.
- 500: NaN in `product_prices`, any input, `level` or `default_price_change`, and Infinity in an input (the 422 body echoes the bad value and can't be serialised); a price of 1e306 (`math.floor(inf)`); `level` 0.9999999999999999 (`inv_cdf(1.0)`).
- An infinite price is told "must not be negative".
Affects: API clients only (standard JSON encoders don't emit NaN; Python's does).
Fix: `allow_inf_nan=False` on every number, finite checks in the service (MCP uses it directly), an upper bound on prices and costs, `level` <= 0.999, and a validation-error handler that drops non-finite `input`. Tests for each.

**4. Corn's ROI recomputes the whole model on every request: about 0.3 CPU-seconds each, 3.5 for a 51-point sweep** | medium | M | reproduced locally (on a busy machine); the effect on Cloudflare unconfirmed | `service._class_summary`, `service.sweep`, `roi.class_benefit`
CPU time per call: corn 270-300 ms (68 ms without the class summaries, 1 ms at a severity value); a default 21-value price sweep 1.4 s; 51 values 3.5 s. Cause: 221 class severities x 19 programs, with `theta_slopes` run twice per node. The one container has 1/4 vCPU, so expect very roughly 1 s per corn request and over 10 s per large sweep, and a few concurrent sweeps can hold up everyone. `docs/deploy.md`'s "about 13 ms" and "about 0.1 s" don't describe this (the 0.1 s was `/v1/crops`).
A benefit does not depend on yield, price or costs, so a price, yield or cost sweep repeats identical work.
Fix: cache `Benefit` by (crop, program, disease, class or severity, other form inputs); class results then cost almost nothing. Do it before trying the `lite` instance. Rate limiting is already on the roadmap and matters more until then.

**5. The MCP help and OpenAPI say class results are "calculated at the class's representative severity"; they are averages over its trials** | medium | S | reproduced | `mcp.py:74,85`, `models.py:868` (`by_pressure_class`), docstrings `service.py:231,335,342`
False since D21, and contradicted by the REST field's own description. With finding 1 the difference reaches $42/acre. A related trap: sending the echoed `inputs` back does not reproduce a default or class result (corn's top program $7.01 -> $6.92; white mold up to $42), because the class is lost.
Fix: correct the four texts; say in `inputs`' description that a class result is reproduced with `pressure_class`, not the echoed severity.

**6. The interval fields don't say what the interval is for** | medium | S | reproduced | `models.py` `ProgramResultOut`, `RoiResponse.level`, `mcp.py` `calculate_roi`
`yield_benefit_low/high` and `net_benefit_low/high` have no description; `level` says only "Confidence level", MCP "with a confidence interval". They are intervals on the **average** benefit over fields and years, not one field's outcome. That is stated only inside `source.notes`, a long list of developer notes. An agent will tell a grower "95% sure your net is between...". Also unexplained: a program can have a positive expected net and a chance under 50% (corn moderate: 2 of the 10 "expected to pay"), because the mean of a lognormal is above its median.
Fix: describe the fields; add an `interval_note` beside `probability_note`; add a line to the MCP help.

**7. Corn's chance to break even is known to be too high at low pressure, and the API doesn't say so** | medium | S | traced | `params/corn.json` `provenance.caution` is null; `docs/methods.md:386,401`
Leave-one-year-out validation: 0.33 published against 0.13 implied in the low class (gap 0.20, 95% 0.00-0.32; run on a slightly earlier fit). It is listed under "Known limits" but appears in no corn note, caution or `probability_note`. PLAN has the equivalent note planned for soybean foliar only.
Fix: a caution or class-level note in the parameter file. **Maintainer's choice** of wording, and whether to wait for the 2026 test (D25).

**8. A request that meets a dying container gets Cloudflare's error page, not the 503 JSON** | medium | S | traced, not run | `worker/src/index.ts` `RoiApi.fetch`, `alarm`, `waitHealthy`
Only starting is inside the inner `try`; `getTcpPort(PORT).fetch(forwarded)` is not, so a crash or a refused connection throws out of the Worker. The idle alarm opens such a window: it sends SIGTERM but leaves `ready` resolved, and `running` stays true until exit, so a request arriving then is forwarded to a server shutting down. Also, the `/health` fetch has no timeout of its own, so a connection that hangs defeats the 60 s deadline.
Fix: on SIGTERM mark the container as stopping and make new requests wait for exit and restart; catch forwarding errors and return `unavailable`; `AbortSignal.timeout` on health checks. Retrying once is safe (every call is stateless).

**9. The deploy can ship untested or uncommitted code** | medium | S | traced | `.github/workflows/deploy.yml`, `worker/package.json` `deploy`
- The workflow runs five test files and leaves out `test_products.py` (the pricing rule), `test_legacy_parity.py`, `test_terminology.py`, lint and `bin/types --check` (web types against the API). There is no other CI (on the roadmap).
- It is described as "on main" but nothing enforces the branch.
- `pnpm run deploy` from a dirty tree is allowed and `DEPLOY_ID` doesn't show it; `bin/publish-summaries` refuses the same.
Fix: run `bin/ci` in the workflow, restrict the job to `main`, refuse a dirty tree or stamp `-dirty`.

**10. A severity sweep's `thin` is the first value's, applied to the whole series** | low | S | reproduced | `models.py` `sweep_response` (`thin=rows[0].thin`)
`thin` depends on the class the severity falls in. Over the default sweeps it is wrong for part of the range for 3 corn, 5 white mold, 3 soybean foliar and 1 alfalfa program (white mold's Endura @ R3: false, though 7 of 21 values are thin). The web app doesn't appear to read it. The description of `thin` in results ("fewer trials than the crop's threshold") also omits the class rule. Fix: a list per value, or only the overall flag.

**11. Error responses grow with the request, and request lists have no limit** | low | S | reproduced | `service.calculate`, `models._request_model`
200,000 unknown program ids give a 16.9 MB error in 1.5 s; a million repeated ids are accepted. Fix: `max_length` on `programs` and `costs`, cap the problems listed, and a body limit (about 100 KB) in the Worker.

**12. MCP answers are large for an agent** | low | M | reproduced | `mcp.py`
`calculate_roi` for corn is 60 KB on the wire (33,000 characters of text plus the same as structured content), `get_crop` 90 KB, and the tool definitions about 65 KB. Much is class severity lists, developer notes with D#/L# ids and part details. Fix: a compact result by default (top N, short notes), with a `detail` option. **Maintainer's choice.**

**13. Smaller items** | low | S each
- `net_benefit` differs by a cent from `breakeven_cost - total_cost` as shown in 9% of results (1,411 of 15,569), since each is rounded separately. Round total cost and break-even cost first, or say so.
- Base images and tools float (`python:3.13-slim`, `uv:0.13`, actions by tag); Python packages and wrangler are locked. Pin by digest if reproducible images matter.
- `.dockerignore` omits `trial-data/` (449 MB), `worker/`, `reports/`. Nothing of it is copied into the image, but it is in the build context.
- `/mcp` answers 307 to `/mcp/`, and the API description says `/mcp` where the deployed address is `/api/mcp/`. Document the full URL.
- `docs/deploy.md` still says "Not yet deployed" twice, of changes PLAN describes as live.

## Checked and sound
- **The calculation.** Re-derived from `params/*.json` in separate numpy/scipy code (numerical theta derivatives, scipy normal tails, decimal rounding of costs): 1,500 random requests, 15,569 program results over the four crops, with inputs at their ends, classes, corn's diseases, levels 0.5-0.99, null, zero and $1,000 prices, +/-25% changes and cost overrides up to $5,000. Yield benefit, both intervals, net, break-even cost, chance, total cost and field SD all agree to the published rounding.
- **Consistency.** Ranking always in net order; null prices leave out exactly the right programs; `default_price_change` never moves a typed price; an override beats product prices. 300 single-value sweeps equal the single calculation.
- **REST/MCP parity** on valid requests (existing tests compare whole responses). Unknown ids, both class and severity, out-of-range values, wrong types and extra REST fields give clear 422s.
- **Exposure.** Host and Origin allow-list works (421, 403); CORS is open without credentials, right for a public read-only API; no secrets found in the files reviewed; the container runs as a non-root user without internet access; 500s leak no details.
- **Caching and deploys.** API responses carry no validators or cache headers and the Worker adds no cache, so nothing stale is served across deploys from there. The image-label restart logic reads correctly and `tsc` passes. No header blocks embedding in an iframe, as intended.
- **Tests** cover the core well (simulation checks, exact tails, class averaging). Gaps: non-finite numbers, unknown MCP arguments, class severities outside the input range, the Worker (none).

Not checked: the live site, a container run, real 1/4 vCPU timings, memory under very large bodies.
