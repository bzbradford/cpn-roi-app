# 11. A Crop Protection Network tools site (2026-12-13)

**Status:** an idea under discussion, not decided. Moved here from `PLAN.md` on 2026-12-23.

A tools site split off from cropprotectionnetwork.org, so integrations and updates can move faster than the main site. It would gather this calculator, the seed-treatment database (`../whats-on-your-seed-v2`), a fungicide efficacy ranking from extension staff, a disease-reporting tool, the Crop Risk Tool (R Shiny for now) and more later.

The direction, as discussed:

- **Separate apps under a small parent site, not one app with every tool in it.** The tools are built differently (a static Svelte site, Svelte with a Python API in a container, R Shiny), release on their own schedules and may be owned by different teams. Each keeps its own repo and deploy, and a broken deploy breaks one tool, not the site.
- **One domain, one subdomain per tool** (e.g. `roi.`, `seed.`, `risk.`), the parent at the root. Each tool keeps its own origin and needs no path prefix (paths on one hostname work on Cloudflare too, but every app then has to know its prefix). Until a domain is arranged: `*.cpn-tools.workers.dev`; this app is the Worker `roi`.
- **The parent is a small static site:** a card per tool saying what it answers, linking out. Every tool carries the same thin header linking back. Link to the tools rather than framing them: opened directly, a tool keeps working links, the back button and phone layouts. Iframes stay for embedding single tools in cropprotectionnetwork.org pages (this app supports that; its resize message, `cpn-roi:resize`, could become one convention shared by every tool).
- **A shared look:** the CPN tokens and fonts already shared with the seed tool, as a small shared stylesheet and header (copied, or a tiny package).
- **Shiny as it is:** the Crop Risk Tool linked on Posit Connect, moved to its own subdomain whenever convenient.
- **Share data through APIs, not code:** this API already serves efficacy by disease, and the chat agent calls the tools' APIs.

To settle early:

- **The domain.** A Worker custom domain needs the domain's DNS zone on the Cloudflare account. If cropprotectionnetwork.org's DNS lives elsewhere, putting only a subdomain such as `tools.cropprotectionnetwork.org` on Cloudflare is (to check) an Enterprise-plan feature; a separate inexpensive domain held wholly on the account avoids that. Moving this app means a DNS change, the new host in `worker/wrangler.jsonc`'s `ALLOWED_HOSTS`, and a redeploy.
- **Two efficacy sources.** This API's efficacy by disease (D26) comes from trial data; the extension staff's ranking is expert judgement. If both appear on the tools site, label each with its source and link between them, so growers don't meet two tables that seem to disagree (with the check against the CPN corn efficacy table, in `PLAN.md`).
