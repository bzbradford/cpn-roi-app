// The Cloudflare Worker in front of the calculator (docs/deploy.md). The web build is served as static
// assets without reaching this code; /api and /api/* come here and go to the API container unchanged (it
// runs with CPN_ROI_ROOT_PATH=/api, so FastAPI routes the prefix and its docs page uses it).
//
// The container is managed by a Durable Object under Cloudflare's `durable_object` scheduling policy (the
// `default` policy is deprecated and an app can't switch later). That policy has no @cloudflare/containers
// helper class, so starting the container, waiting for it to be healthy and its idle timeout are here.
import { DurableObject } from 'cloudflare:workers'

interface Env {
  ASSETS: Fetcher
  ROI_API: DurableObjectNamespace<RoiApi>
  /** The deployed host(s), comma-separated, for the MCP endpoint's DNS-rebinding check (exact names). */
  ALLOWED_HOSTS: string
}

const PORT = 8080
/** 1/4 vCPU, 1 GiB. The API uses about 65 MiB, but lite's 1/16 vCPU would slow the cold start. */
const INSTANCE = 'basic'
/** An idle container stops after this long; the next request waits for a cold start. */
const IDLE_MS = 15 * 60_000
/** How long a request waits for a starting container to answer /health. */
const START_TIMEOUT_MS = 60_000

export class RoiApi extends DurableObject<Env> {
  private ready: Promise<void> | null = null

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env)
    // A restarted Durable Object has no inactivity timeout on a container that is still running.
    if (ctx.container?.running) void ctx.container.setInactivityTimeout(IDLE_MS)
  }

  override async fetch(request: Request): Promise<Response> {
    const container = this.ctx.container
    if (!container) return unavailable('No container is attached to this Durable Object.')
    try {
      await this.started(container)
    } catch (error) {
      console.error('container did not start', error)
      return unavailable('The calculator is starting; try again in a moment.')
    }
    // Keep the URL's host, so the API sees the public Host header (the MCP endpoint checks it).
    const forwarded = new Request(request.url.replace(/^https:/, 'http:'), request)
    forwarded.headers.set('X-Forwarded-Proto', 'https')
    return container.getTcpPort(PORT).fetch(forwarded)
  }

  /** Start the container if it isn't running, and wait until it answers /health. */
  private started(container: Container): Promise<void> {
    if (!container.running) {
      const image = container.images.base
      if (!image) throw new Error('no "base" image in the container config')
      this.ready = null
      container.start({
        image,
        instance: INSTANCE,
        enableInternet: false, // the API calls nothing outside itself
        env: { CPN_ROI_ROOT_PATH: '/api', CPN_ROI_ALLOWED_HOSTS: this.env.ALLOWED_HOSTS },
      })
      container
        .monitor()
        .catch((error: unknown) => console.error('container exited with an error', error))
        .finally(() => (this.ready = null))
    }
    this.ready ??= this.waitHealthy(container).then(
      () => container.setInactivityTimeout(IDLE_MS),
      (error: unknown) => {
        this.ready = null
        throw error
      },
    )
    return this.ready
  }

  private async waitHealthy(container: Container): Promise<void> {
    const port = container.getTcpPort(PORT)
    const deadline = Date.now() + START_TIMEOUT_MS
    for (;;) {
      try {
        const response = await port.fetch('http://container/health')
        if (response.ok) return
      } catch {
        // not listening yet
      }
      if (Date.now() > deadline) throw new Error(`no answer on /health after ${START_TIMEOUT_MS} ms`)
      await new Promise((resolve) => setTimeout(resolve, 250))
    }
  }
}

function unavailable(detail: string): Response {
  return Response.json({ detail }, { status: 503, headers: { 'Retry-After': '5' } })
}

export default {
  async fetch(request, env): Promise<Response> {
    const { pathname } = new URL(request.url)
    if (pathname === '/api' || pathname.startsWith('/api/')) {
      // One named instance: the API is stateless and light.
      return env.ROI_API.getByName('main').fetch(request)
    }
    return env.ASSETS.fetch(request)
  },
} satisfies ExportedHandler<Env>
