# Deploying to Cloudflare

How the calculator runs on Cloudflare (D2), and what the account needs. How the tools are served together, and moving to AWS, are in `../cpn-tools-site/docs/deploy.md`. The trial summaries are a second, separate deploy ([below](#the-trial-summaries-site), D31). Checked against Cloudflare's docs on 2026-12-08 (the scheduling policy on 2026-12-13); Containers is still labelled beta, so check the linked pages before relying on exact numbers.

## Shape

One Worker serves everything at one address:

- the static web build (`web/dist`) as **Workers static assets**;
- `/api` and `/api/*` go to the Worker's code first (`assets.run_worker_first`), which forwards the request **unchanged** to the API **container** (this repo's `Dockerfile`, uvicorn on 8080). The container runs with `CPN_ROI_ROOT_PATH=/api`, so FastAPI routes the prefix and the docs page (`/api/docs`) points at `/api/openapi.json`. (Stripping the prefix *and* setting a root path breaks the mounted MCP app; the Vite dev server strips and sets none.)

Because the web app and the API share an origin, the web build calls `/api` beside it (`/fungicide-roi/api` on the CPN tools site, `web/src/lib/tools-site.ts`) and needs no CORS. The CPN website embeds the page in an iframe, so it doesn't need the CPN domain to work: a `*.workers.dev` address is enough to start.

The files, in `worker/` (its own pnpm package):

- `wrangler.jsonc`: the Worker `roi` (named for the address: the account subdomain already says CPN), the assets, one container `roi-api` built from `../Dockerfile`, the Durable Object `RoiApi` that runs it, and `ALLOWED_HOSTS` (the deployed host, passed to the container as `CPN_ROI_ALLOWED_HOSTS` for the MCP endpoint's DNS-rebinding check; exact names, no wildcards).
- `src/index.ts`: the Worker and the `RoiApi` Durable Object. One named instance (`main`) serves every request; it starts the container on demand (instance type `basic`, no internet access), waits until `/health` answers (up to 60 s; a 503 with `Retry-After` otherwise), forwards with the public `Host` header kept, and stops the container (SIGTERM) 15 minutes after the last request, by a Durable Object alarm. It logs `durable object started (deploy …)`, `container starting (cold start)`, `container healthy after … ms`, `container stopping: idle … min` and `container stopped`, so cold starts and stops show in the Worker's logs (Observability).
- `.github/workflows/deploy.yml`: run by hand (Actions → Deploy → Run workflow; `main` only): every check (`bin/ci`), then `pnpm run deploy`, which refuses uncommitted changes (`bin/require-clean`).

**Scheduling policy.** The container uses Cloudflare's `durable_object` scheduling policy (public beta in December 2026). The older `default` policy is deprecated, and the policy can't be changed on an existing app (moving means a replacement app), so a new app starts on the new one. That policy has no `@cloudflare/containers` helper class: starting, the health wait and the idle stop are written out in `src/index.ts` on `ctx.container`, and the instance type is set there (`start({ instance })`), not in `wrangler.jsonc`. It has no `max_instances`; one named instance is the cap.

**Checked locally (2026-12-13)** with `pnpm dev` in `worker/` (wrangler dev runs the container in Docker): the page, `/api/v1/crops`, `/api/docs`, `/api/mcp/` and a corn ROI call; first API call 3.8 s with the container cold, then about 13 ms. The image is 239 MB and uses about 65 MiB of memory; uvicorn is ready about 1.4 s after start on a full core. (Rechecked 2026-12-14 with the alarm-based idle stop and `IDLE_MS` cut to 20 s: the container stopped 20 s after the last request and the next call restarted it, 4.6 s cold.)

**On Cloudflare (first deploy 2026-12-14, from the `trial-summaries` branch).** A cold start on `basic` takes **2.4 s** to the first answer (`/api/v1/crops`, measured from Chicago; the Durable Object's wall time 2.3 s), then about 0.1 s. Two things learned:

- The first deploy stopped the container only through the runtime's inactivity timeout, which counts from when the Durable Object goes idle; the Worker's pending `monitor()` call holds it awake for up to 15 minutes, so the container stopped 15 to 30 minutes after the last request. The alarm-based stop (above) replaces it, with the inactivity timeout kept as a backstop at 20 minutes.
- `wrangler containers instances` shows the instance as `inactive` even while it answers requests; don't read that column as asleep. Its `CREATED` time is the last start, so it tells when the latest cold start was. The Worker's logs (the lines above, once deployed) are the reliable record.
- **A deploy doesn't replace a running container** (2026-12-15): the deploy restarts the Durable Object, which found the container still running and kept forwarding to it, so the new web build met the old API (no 80% interval fields; the tooltips read "NaN to NaN") until the container stopped. The Worker now starts each container with its image in a label and, on the first request after the Durable Object starts, restarts a container on another image (`container restarting: …` in the logs). The label holds a hash of the image reference (label values are capped at 64 bytes; the full reference failed every start, a few minutes' outage on its first deploy). Deployed 2026-12-15: the old container was replaced, and a redeploy of the same image kept the running one. **But not when only the image changes** (2026-12-16): a deploy with new parameters and the Worker's code unchanged left the old container serving for about 15 minutes, with no `container restarting` line, until the idle alarm stopped it; the next start used the new image. The two Worker versions had byte-identical scripts (same etag) and differed only in the image digest in their container metadata, so the Durable Object apparently kept running and its once-per-start check had already passed. **Fixed:** the check now runs on every request, comparing `container.images.base` with the image it last checked (a string compare until that changes; requests arriving during a restart wait for it), and `pnpm run deploy` stamps the deploy's time and commit into the script as `DEPLOY_ID` (`wrangler deploy --define`; `'dev'` from `wrangler.jsonc` otherwise), so every deploy changes the script and restarts the Durable Object. The Worker logs `durable object started (deploy …)` on each start, and the restart line names the deploy. After the next deploy that changes the image, confirm in the logs that `container restarting` appears and that `/api/v1/crops`' `parameters_version` changes on the first request. *It didn't on 2026-12-24:* the new Worker answered, but the old container kept serving for at least four minutes, with no restart line in a short tail of the logs. Left without requests for 16 minutes, it was replaced. The next deploy, an hour and a half later, switched within 20 seconds (the container then running had been started by a Worker with the current code). The cause isn't known: after a deploy, check that the API is the new one (`parameters_version`, or a field that changed), and if it is old, send nothing for 15 minutes.

**A container going away (2026-12-23, plan 12 item 35; deployed 2026-12-24).** The idle stop left the container `running` until it exited, so a request arriving in that moment was sent to a server shutting down and got Cloudflare's own error page. The Worker now remembers that it told the container to stop, makes a new request wait for the exit (at most 10 s, then it is killed) and starts it again; a request the container fails to answer is sent once more (every call is stateless), then answered with the 503 JSON; one `/health` check can hang for 2 s at most; and a request body over 100 KB is refused (413). Checked with `wrangler dev` and `IDLE_MS` at 20 s: requests sent as the container was told to stop, and after `docker kill`, were answered in 2 to 2.5 s.

**What a request costs (measured locally, 2026-12-23).** A corn ROI answer took about 180 ms of CPU, nearly all of it averaging each program over each pressure class's trials, and a 51-point price sweep 2.2 s. The API now keeps those averages (they don't depend on yield, prices or costs): about 8 ms and 90 ms once a class has been calculated.

Invocations in the dashboard count an API request twice (the Worker and the Durable Object); static files are served without running the Worker. A link shared in Teams brought requests from other regions (likely link scanners): only those under `/api` wake the container.

## Deploying

From `worker/` with Docker running: `pnpm install`, then `npx wrangler login` once (a browser login to the CPN account), then `pnpm run deploy` (builds `web/dist`, builds and pushes the image, deploys the Worker). Or from GitHub: the Deploy workflow, with the secrets from step 5 below.

The image bakes in all of `params/`, the product catalog (`params/products.json`) included, so a catalog-only publish (new prices, D41) still needs a redeploy: the running API serves the catalog it was built with.

## The trial summaries site

The trial summaries (D16), a Quarto book, are their own site at **https://trials.cpn-tools.workers.dev** (D31): a static-assets-only Worker `trials` (`worker/trials.wrangler.jsonc`, in the same pnpm package as the calculator's Worker) serving `pipeline/build/summaries/book/`. The calculator's About page links to it.

**It is a separate deploy, and nothing else runs it.** The book is rendered from the gitignored trial data with Quarto, so neither the Deploy workflow nor `pnpm run deploy` builds or ships it, and none of it is committed. Redeploy it from the maintainer's machine whenever what it shows changes:

- new trial-data exports: `bin/import-trial-data`, `uv run python -m pipeline.ingest`, then publish (also after any refit that changes the trial IDs or exclusions the book shows);
- corn's efficacy refit (`pipeline.fit.efficacy`: its section reads `build/corn/efficacy.json`);
- the summaries' code or sources (`pipeline/summaries/`, `reports/trial-summaries/`), once committed.

```bash
bin/publish-summaries             # render (~1 min), list the exports it used, ask, deploy
bin/publish-summaries --preview   # render, then serve it as deployed on http://localhost:8788
bin/publish-summaries --no-render # deploy the book already built
```

The top of every page is the CPN tools' toolbar and title band, `reports/trial-summaries/_header.html`: generated, never edited here. When the shared look or the list of tools changes, export it again from `../cpn-tools-site` (and copy the font files if they changed; the figures use both, their colors set at the top of `pipeline/summaries/figures.py`), then publish:

```bash
pnpm export:toolbar trials ../cpn-roi-app/reports/trial-summaries/_header.html "What the fungicide trials show" \
  "Trial summaries" "Where the university trials behind the Fungicide ROI Calculator ran, how much disease they had, and how yields responded."
```

It refuses uncommitted changes in `pipeline/` or `reports/trial-summaries/` (`--allow-dirty` overrides; the page then says `-dirty`), because the book's front page names the exports and the commit it was built from: that line is how to tell what the live site shows. Same login as the calculator (`npx wrangler login` once, from `worker/`); no Docker needed. Cost: static assets are served without running the Worker, so nothing beyond the plan.

## Account setup (the project lead and the maintainer)

1. **Create the account with a university email and password** (no shared CPN address exists yet), not with university SSO: Cloudflare's dashboard SSO ties logins to an email domain the account must control, which for `wisc.edu` is campus IT's to set up, and a login through it ends when its owner leaves. Turn on two-factor authentication. Invite the second person with their own login as a **Super Administrator**, so the account never depends on one person's email; add or hand over members as people come and go. Everything needed to redeploy is in the repo, so moving to another account later costs a deploy (and a DNS change, if a custom domain is in use by then). Check with campus IT whether paying for a cloud service with project funds needs their review first.
2. **Subscribe to Workers Paid** ($5/month; Containers needs it), with the project's payment method. Set a billing notification so overage is noticed. *Done (2026-12-13): two Super Administrators; the subscription paid by the second, who is setting the billing notification.*
3. **Pick the `workers.dev` subdomain** (Workers & Pages → the account's subdomain): it is `cpn-tools`, so the calculator is at `https://roi.cpn-tools.workers.dev`. The account id is in `worker/wrangler.jsonc`.
4. **Deploys build the image with Docker**: `wrangler deploy` builds the `Dockerfile` locally and pushes it to Cloudflare's registry, so the machine running it (the maintainer's, or GitHub Actions) needs Docker.
5. **For CI deploys**, create an API token scoped to this account (start from the "Edit Cloudflare Workers" template; add the Containers permission if the deploy asks for it) and store it as the GitHub secret `CLOUDFLARE_API_TOKEN` (the account id is in `wrangler.jsonc`).
6. **A CPN domain, later and optional**: a Worker custom domain needs the domain's zone on this Cloudflare account. If the CPN website's domain lives elsewhere, discuss with its team; the iframe works from `workers.dev` meanwhile.

## Cost

Workers Paid includes, per month, 25 GiB-hours of container memory, 375 vCPU-minutes and 200 GB-hours of disk; beyond that, memory is $0.0000025 per GiB-second and disk $0.00000007 per GB-second (provisioned, while the container runs), CPU $0.000020 per vCPU-second (active use only). See [Containers pricing](https://developers.cloudflare.com/containers/pricing/) and [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/).

Instance types ([limits](https://developers.cloudflare.com/containers/platform-details/limits/)): `lite` 1/16 vCPU, 256 MiB, 2 GB disk; `basic` 1/4 vCPU, 1 GiB, 4 GB disk; `standard-1` 1/2 vCPU, 4 GiB, 8 GB disk; up to `standard-4`. The API is small (FastAPI, pydantic, the MCP server; no numpy) and every calculation is closed-form, so `basic` should be plenty. Memory would fit `lite` (about 65 MiB used), but at 1/16 vCPU the cold start (Python importing FastAPI, pydantic and the MCP server) would be about four times `basic`'s; try it once `basic`'s is measured.

Rough monthly cost of one instance running all month, on top of the $5:

| Instance | Memory | Disk | Total extra |
| --- | --- | --- | --- |
| `lite` | 180 GiB-h, 155 over: ~$1.40 | 1,440 GB-h, 1,240 over: ~$0.31 | ~$2 |
| `basic` | 720 GiB-h, 695 over: ~$6.26 | 2,880 GB-h, 2,680 over: ~$0.68 | ~$7 |

With the idle stop (15 minutes after the last request, `IDLE_MS` in `worker/src/index.ts`), an idle container stops and costs nothing until the next request, at the price of a cold start (2.4 s measured) for whoever comes first. A middle way is a short scheduled ping during the growing season.

## Alternatives kept open

- **Posit Connect** (campus) or any host that runs the Docker image, with the web build on any static host and `/api` routed to the API.
- **Python Workers** could in principle run this FastAPI app without a container (its dependencies are pure Python or have Pyodide builds); not tried.
