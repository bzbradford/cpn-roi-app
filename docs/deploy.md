# Deploying to Cloudflare

How the calculator will run on Cloudflare (D2), and what the account needs. Checked against Cloudflare's docs on 2026-12-08; Containers is still labelled beta, so check the linked pages before relying on exact numbers.

## Shape

One Worker serves everything at one address:

- the static web build (`web/dist`) as **Workers static assets**;
- `/api` and `/api/*` go to the Worker's code first (`assets.run_worker_first`), which strips the `/api` prefix and forwards the request to the API **container** (this repo's `Dockerfile`, uvicorn on 8080). Cloudflare's [static frontend, container backend](https://developers.cloudflare.com/containers/examples/container-backend/) example is this pattern.

Because the web app and the API share an origin, the web build keeps `VITE_API_URL=/api` and needs no CORS. The CPN website embeds the page in an iframe, so it doesn't need the CPN domain to work: a `*.workers.dev` address is enough to start.

Sketch of the config (to be written with the production-routing item in `PLAN.md`):

```jsonc
// wrangler.jsonc
{
  "name": "cpn-roi",
  "main": "worker/index.ts",            // routes /api/* to the container, the rest to the assets
  "compatibility_date": "2026-12-01",
  "assets": { "directory": "web/dist", "binding": "ASSETS", "run_worker_first": ["/api", "/api/*"] },
  "containers": [{ "class_name": "RoiApi", "image": "./Dockerfile", "instance_type": "basic", "max_instances": 3 }],
  "durable_objects": { "bindings": [{ "name": "ROI_API", "class_name": "RoiApi" }] },
  "migrations": [{ "tag": "v1", "new_sqlite_classes": ["RoiApi"] }]
}
```

The container class (from `@cloudflare/containers`) sets `defaultPort = 8080` and a `sleepAfter` idle time; the container gets `CPN_ROI_ALLOWED_HOSTS` set to the deployed host(s) for the MCP endpoint.

## Account setup (the project lead and the maintainer)

1. **Create the account with a university email and password** (no shared CPN address exists yet), not with university SSO: Cloudflare's dashboard SSO ties logins to an email domain the account must control, which for `wisc.edu` is campus IT's to set up, and a login through it ends when its owner leaves. Turn on two-factor authentication. Invite the second person with their own login as a **Super Administrator**, so the account never depends on one person's email; add or hand over members as people come and go. Everything needed to redeploy is in the repo, so moving to another account later costs a deploy (and a DNS change, if a custom domain is in use by then). Check with campus IT whether paying for a cloud service with project funds needs their review first.
2. **Subscribe to Workers Paid** ($5/month; Containers needs it), with the project's payment method. Set a billing notification so overage is noticed.
3. **Pick the `workers.dev` subdomain** (Workers & Pages → the account's subdomain): the addresses become `cpn-roi.<subdomain>.workers.dev`.
4. **Deploys build the image with Docker**: `wrangler deploy` builds the `Dockerfile` locally and pushes it to Cloudflare's registry, so the machine running it (the maintainer's, or GitHub Actions) needs Docker.
5. **For CI deploys**, create an API token scoped to this account (start from the "Edit Cloudflare Workers" template; add the Containers permission if the deploy asks for it) and store it with the account id as GitHub secrets (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`).
6. **A CPN domain, later and optional**: a Worker custom domain needs the domain's zone on this Cloudflare account. If the CPN website's domain lives elsewhere, discuss with its team; the iframe works from `workers.dev` meanwhile.

## Cost

Workers Paid includes, per month, 25 GiB-hours of container memory, 375 vCPU-minutes and 200 GB-hours of disk; beyond that, memory is $0.0000025 per GiB-second and disk $0.00000007 per GB-second (provisioned, while the container runs), CPU $0.000020 per vCPU-second (active use only). See [Containers pricing](https://developers.cloudflare.com/containers/pricing/) and [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/).

Instance types ([limits](https://developers.cloudflare.com/containers/platform-details/limits/)): `lite` 1/16 vCPU, 256 MiB, 2 GB disk; `basic` 1/4 vCPU, 1 GiB, 4 GB disk; `standard-1` 1/2 vCPU, 4 GiB, 8 GB disk; up to `standard-4`. The API is small (FastAPI, pydantic, the MCP server; no numpy) and every calculation is closed-form, so `basic` should be plenty; try `lite` if memory allows.

Rough monthly cost of one instance running all month, on top of the $5:

| Instance | Memory | Disk | Total extra |
| --- | --- | --- | --- |
| `lite` | 180 GiB-h, 155 over: ~$1.40 | 1,440 GB-h, 1,240 over: ~$0.31 | ~$2 |
| `basic` | 720 GiB-h, 695 over: ~$6.26 | 2,880 GB-h, 2,680 over: ~$0.68 | ~$7 |

With `sleepAfter`, an idle container stops and costs nothing until the next request, at the price of a cold start of a few seconds for whoever comes first. A middle way is a short scheduled ping during the growing season.

## Alternatives kept open

- **Posit Connect** (campus) or any host that runs the Docker image, with the web build on any static host and `/api` routed to the API.
- **Python Workers** could in principle run this FastAPI app without a container (its dependencies are pure Python or have Pyodide builds); not tried.
