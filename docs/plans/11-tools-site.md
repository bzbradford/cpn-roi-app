# 11. A Crop Protection Network tools site (2026-12-13)

**Status:** building. Direction decided 2026-12-27 (D52); steps 1 and 2 are built in `../cpn-tools-site`; step 3 is done for the seed tool and this app on their `tools-toolbar` branches. Nothing is deployed. Rewritten 2026-12-27; the first version, with one subdomain per tool, is in git history.

One site for the Crop Protection Network's decision tools, split off from cropprotectionnetwork.org so they can move faster than the main site: one address, one look, and a toolbar on every page to switch between tools. Its code is in `../cpn-tools-site`.

## Decided

- **Separate apps under a small parent site.** Each tool keeps its own repo, release schedule and deploy, so a broken deploy breaks one tool, not the site.
- **One hostname, one path per tool,** not a subdomain each: a new tool needs no new DNS name or certificate.
- **Links, not iframes.** Each app carries the toolbar itself and switching tools is a normal page load, so links, the Back button and phone layouts keep working. Iframes stay for embedding a single tool in another site.
- **Header:** a slim white toolbar with the logos, above the dark green title band this app has now. The colors are CPN's 2026 brand colors, on trial: the tools' own stay commented in `@cpn/ui`'s `tokens.css`. Every tool's band is set up as this app's is: a yellow label for the kind of tool, the title, a sentence, then any tabs. Text is in Red Hat Text (UW–Madison's web font), headings in Roboto Condensed, with CPN's new logo.
- **Trial summaries are a top-level toolbar item.**
- **Hosting:** Cloudflare (`*.workers.dev`) now, a UW–Madison AWS account later. The likely address is `agtools.cals.wisc.edu`, with CPN and UW–Madison branding side by side.

| Path | Serves | Source |
| --- | --- | --- |
| `/` | Home: a card per tool, saying what it answers | `cpn-tools-site` |
| `/roi/`, `/roi/api/` | This calculator and its API | `web/`, `src/` |
| `/trials/` | Trial summaries (D31) | `reports/trial-summaries/` |
| `/seed/` | Seed treatment database | `whats-on-your-seed-v2` |
| `/risk/` | About the Crop Risk Tool, linking to it on Posit Connect | `cpn-tools-site` |
| `/data/` (name open) | Trial data repository, if built ([below](#later-a-trial-data-repository)) | not started |

## How it fits together

**On Cloudflare:** a Worker, `tools`, serves the home and risk pages and forwards each tool's paths to that tool's Worker over a service binding. It strips the prefix on the way in and puts it back on redirects.

**On AWS:** CloudFront routes the same paths, with the static files in S3 and this repo's Docker image on a container service. `worker/src/index.ts` (starting and stopping the container) is replaced, not ported. CloudFront passes paths through unchanged, so the files go under matching S3 prefixes, and the redirects the Workers do today (`/roi` to `/roi/`, `corn-foliar.html` to `corn-foliar`) need a CloudFront Function.

**The site** is SvelteKit with the static adapter: plain HTML pages, no scripts.

**The shared package, `cpn-ui`** (`@cpn/ui`, in `../cpn-tools-site/packages/`): versioned, installed by each app at build time.

1. Color, type and spacing tokens, the font, logos and favicon. The colors the two apps both define are already identical.
2. The tool list and the toolbar, one Svelte component; a script exports it as plain HTML for the trial summaries, which are a Quarto book.
3. The title band and footer.
4. Later: buttons, cards and badges, from the seed tool's `src/components/ui/`.

## Tested locally (2026-12-27)

`wrangler dev` with the three existing Workers behind the router, in Chromium: every page, script, image and API call loaded with no failed requests, including the calculator's charts, the seed tool's tabs and Back button, and a trial summaries chapter with all its figures. Service bindings to the two static-only Workers work locally; that is still to be confirmed on Cloudflare itself. The seed tool and the trial summaries needed no changes. This app needs three:

- **The web build's API address:** done on the branch: the app finds its API beside itself, so one build works at `/` and under `/roi/`.
- **The API docs page** still loads its schema from `/api/openapi.json`, which is outside `/roi/`, so it fails there. The API needs `CPN_ROI_ROOT_PATH=/roi/api`, and the router and the Worker must then pass `/roi/api/...` through unstripped (stripping and setting a root path breaks the MCP app).
- **MCP refuses unknown hosts** (421 for the future hostname): add each new hostname to `ALLOWED_HOSTS` (done on the branch for `tools.cpn-tools.workers.dev`).

## Steps

1. **Routing test.** Done locally.
2. **`cpn-ui`,** first version: tokens, logos, toolbar, title band, footer. Then the real home and risk pages. Built locally; for the maintainer to look at.
3. **The toolbar in each app:** seed, then this one, then the trial summaries. Left out of embedded, printed and offline versions. It scrolls away rather than pinning, because the seed tool's tab bar pins to the top.
4. **This app's changes** above, and keep the calculator's inputs for the visit: today they are lost on leaving the page, which matters once switching tools is one click.
5. **Deploy `tools`** beside the existing addresses, check it, then redirect the old ones. Keep the seed tool's old `data/` address answering, since downloaded offline copies check it for updates; retire its GitHub Pages copy.
6. **Move to AWS** once the account and hostname exist.

Done when every tool is reached at one address with the same toolbar, and the old addresses redirect.

## Open

- **Is `agtools` for CPN tools only?** If other UW–Madison agricultural tools may share the hostname, the CPN tools may belong under `/cpn/`. Settle it before the addresses are published.
- **The hostname and the AWS account:** who grants a `cals.wisc.edu` name, and who owns and pays for the account.
- **Logos:** UW–Madison's rules for its logo beside a partner's, and CPN's agreement. CPN is a multi-university network, so its partners may have a view on one university's logo.
- **Two efficacy sources.** This API's efficacy by disease (D26) comes from trial data; an extension staff ranking would be expert judgement. If both appear, label each with its source and link between them.

## Later: a trial data repository

An app to browse and download the curated trial data in `trial-data/`. To take up after the tools site. A data science team at another university may build it; a simple version of our own could come first.

- **Move `trial-data/` to its own repo first.** It was designed for that: its own environment, no imports from this repo, and `export.json` as the contract. What still reaches into it from here: `bin/ci`; the default path in `bin/import-trial-data` (`$CPN_TRIAL_EXPORTS` overrides it); `pipeline/products.py` (the ingredients list); `pipeline/costs.py` (cost surveys and `manifest.csv`); `pipeline/summaries/data.py` (`problems.md`); and the fits' parity checks (`data/<system>/reference/`). Most of its 449 MB is gitignored data that has to be moved by hand.
- **A simple first version:** a static site over the exports, one page per crop system, with filters and CSV or Excel downloads, no database. It would fit the site as another path.
- **The exports are a good handoff** if the other team builds it: tidy tables with a data dictionary and checksums.
- **Before anything is public:** the trial teams' permission to publish plot-level data, and which trials to hold back. The public trial summaries already leave some out (D51).
