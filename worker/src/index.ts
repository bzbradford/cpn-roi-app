// The Cloudflare Worker in front of the calculator (docs/deploy.md). The web build is served as static
// assets without reaching this code; /api and /api/* come here and go to the API container unchanged (it
// runs with CPN_ROI_ROOT_PATH=/api, so FastAPI routes the prefix and its docs page uses it).
//
// The container is managed by a Durable Object under Cloudflare's `durable_object` scheduling policy (the
// `default` policy is deprecated and an app can't switch later). That policy has no @cloudflare/containers
// helper class, so starting the container, waiting for it to be healthy and its idle stop are here.
//
// The idle stop is an alarm, as in that helper: IDLE_MS after the last request, the container gets SIGTERM.
// The runtime's inactivity timeout alone counts from when the Durable Object goes idle, which a pending
// monitor() call delays by up to 15 minutes, so the stop came anywhere from 15 to 30 minutes after the last
// request (seen on the first deploy). It stays as a backstop, a little longer than the alarm. Starts and
// stops are logged, so cold starts show in the Worker's logs.
//
// A deploy doesn't replace a running container: the restarted Durable Object kept forwarding to the
// container started from the previous deploy's image (2026-12-15: the new web build met the old API). So
// each container carries the image it was started from in a label, and the first request after the Durable
// Object starts checks it: a container on another image (or without the label) is stopped and restarted.
//
// That check missed a deploy that changed only the image (2026-12-16): the Worker's script was byte-identical,
// the Durable Object apparently kept running, and its once-per-start check had already passed. Two changes:
// the check now runs on every request (a string compare until the image changes), and `pnpm run deploy`
// stamps DEPLOY_ID into the script (`wrangler deploy --define`), so every deploy is a code change that
// restarts the Durable Object.
import { DurableObject } from 'cloudflare:workers'

/** When and from which commit this Worker was deployed: set by `pnpm run deploy`, 'dev' otherwise (wrangler.jsonc). */
declare const DEPLOY_ID: string

interface Env {
  ASSETS: Fetcher
  ROI_API: DurableObjectNamespace<RoiApi>
  /** The deployed host(s), comma-separated, for the MCP endpoint's DNS-rebinding check (exact names). */
  ALLOWED_HOSTS: string
}

const PORT = 8080
/** 1/4 vCPU, 1 GiB. The API uses about 65 MiB, but lite's 1/16 vCPU would slow the cold start. */
const INSTANCE = 'basic'
/** An idle container stops this long after the last request; the next request waits for a cold start. */
const IDLE_MS = 15 * 60_000
/** The runtime's inactivity timeout, a backstop should the alarm not run (it counts from the DO going idle). */
const BACKSTOP_MS = IDLE_MS + 5 * 60_000
const SIGTERM = 15
/** How long a request waits for a starting container to answer /health. */
const START_TIMEOUT_MS = 60_000
/** How long one /health check may hang before the next (a dying container can accept and never answer). */
const HEALTH_TIMEOUT_MS = 2_000
/** How long a request waits for a container that was told to stop to be gone, before it is killed. */
const STOP_TIMEOUT_MS = 10_000
/** The largest request body forwarded: a full request (every price, cost and program) is about 5 KB. */
const MAX_BODY = 100_000
/** The label naming the image a container was started from (`currentImage`): a hash, as labels hold 64 bytes. */
const IMAGE_LABEL = 'image'

/** A short hash of an image reference, for the label. */
async function imageTag(image: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(image))
  return [...new Uint8Array(digest).slice(0, 12)].map((b) => b.toString(16).padStart(2, '0')).join('')
}

export class RoiApi extends DurableObject<Env> {
  private ready: Promise<void> | null = null
  /** When the last request finished (or started, while one is in flight); in memory only. */
  private lastActive = 0
  private inFlight = 0
  private alarmSet = false
  /** Settles when the container told to stop (`alarm`) has exited; null while none is stopping. */
  private stopping: Promise<void> | null = null
  /** The image reference the running container was last checked against (a new one is checked again). */
  private imageCheck: { image: string; done: Promise<void> } | null = null

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env)
    console.log(`durable object started (deploy ${DEPLOY_ID})`)
    // A restarted Durable Object has no inactivity timeout on a container that is still running.
    if (ctx.container?.running) void ctx.container.setInactivityTimeout(BACKSTOP_MS)
  }

  override async fetch(request: Request): Promise<Response> {
    const container = this.ctx.container
    if (!container) return unavailable('No container is attached to this Durable Object.')
    this.inFlight++
    this.lastActive = Date.now()
    try {
      const body = await readBody(request)
      if (body === 'too large') return tooLarge()
      await this.idleAlarm()
      // Every call is stateless, so one that met a container going away (idle stop, crash) is safe to send again.
      for (let attempt = 1; ; attempt++) {
        try {
          await this.stopped(container)
          await this.currentImage(container)
          await this.started(container)
        } catch (error) {
          console.error('container did not start', error)
          return unavailable('The calculator is starting; try again in a moment.')
        }
        try {
          // Keep the URL's host, so the API sees the public Host header (the MCP endpoint checks it).
          const forwarded = new Request(request.url.replace(/^https:/, 'http:'), {
            method: request.method,
            headers: request.headers,
            body,
          })
          forwarded.headers.set('X-Forwarded-Proto', 'https')
          return await container.getTcpPort(PORT).fetch(forwarded)
        } catch (error) {
          console.error(`container did not answer (attempt ${attempt})`, error)
          this.ready = null // check its health again before the next request
          if (attempt === 2) return unavailable('The calculator is restarting; try again in a moment.')
        }
      }
    } finally {
      this.inFlight--
      this.lastActive = Date.now()
    }
  }

  /** Stop the container once IDLE_MS have passed since the last request; otherwise check again then. */
  override async alarm(): Promise<void> {
    this.alarmSet = false
    const container = this.ctx.container
    if (!container?.running) return
    // lastActive is 0 when the Durable Object was evicted since: no request has come since then either.
    const idleFor = Date.now() - this.lastActive
    if (this.inFlight === 0 && idleFor >= IDLE_MS) {
      console.log(
        `container stopping: idle ${this.lastActive ? Math.round(idleFor / 60_000) + ' min' : 'since the Durable Object restarted'}`,
      )
      // `running` stays true until it exits: a request arriving meanwhile must wait for that and start it again
      this.ready = null
      const stopping = container
        .monitor()
        .catch(() => undefined)
        .then(() => {
          if (this.stopping === stopping) this.stopping = null
        })
      this.stopping = stopping
      container.signal(SIGTERM)
      return
    }
    await this.idleAlarm(this.lastActive + IDLE_MS)
  }

  /** Wait for a container told to stop to be gone; one that doesn't go is killed. */
  private async stopped(container: Container): Promise<void> {
    if (!this.stopping) return
    const gone = await Promise.race([this.stopping.then(() => true), sleep(STOP_TIMEOUT_MS).then(() => false)])
    if (gone) return
    console.log(`container still running ${STOP_TIMEOUT_MS} ms after SIGTERM: killed`)
    this.stopping = null
    await container.destroy()
  }

  /** Make sure an alarm is pending (one storage write per idle period, not per request). */
  private async idleAlarm(at = Date.now() + IDLE_MS): Promise<void> {
    if (this.alarmSet) return
    await this.ctx.storage.setAlarm(at)
    this.alarmSet = true
  }

  /** Stop a running container started from another deploy's image, so `started` starts this one's. */
  private async currentImage(container: Container): Promise<void> {
    const image = container.images.base
    if (!image) return
    // One check per image reference, shared by the requests that arrive while it runs (a restart included).
    if (this.imageCheck?.image !== image) {
      const check = {
        image,
        done: this.restartIfStale(container, image).catch((error: unknown) => {
          if (this.imageCheck === check) this.imageCheck = null // a failed check runs again next request
          throw error
        }),
      }
      this.imageCheck = check
    }
    return this.imageCheck.done
  }

  private async restartIfStale(container: Container, image: string): Promise<void> {
    // No container running is fine: `started` labels what it starts with this image.
    if (!container.running) return
    const want = await imageTag(image)
    const running = (await container.inspect().catch(() => null))?.labels[IMAGE_LABEL]
    if (running === want) return
    console.log(
      `container restarting: it runs ${running ?? 'an unlabelled image'}, this deploy (${DEPLOY_ID}) ${want}`,
    )
    this.ready = null
    await container.destroy()
  }

  /** Start the container if it isn't running, and wait until it answers /health. */
  private async started(container: Container): Promise<void> {
    if (!container.running) {
      const image = container.images.base
      if (!image) throw new Error('no "base" image in the container config')
      const tag = await imageTag(image)
      if (container.running) return this.started(container)
      this.ready = null
      console.log('container starting (cold start)')
      container.start({
        image,
        instance: INSTANCE,
        labels: { [IMAGE_LABEL]: tag },
        enableInternet: false, // the API calls nothing outside itself
        env: {
          CPN_ROI_ROOT_PATH: '/api',
          CPN_ROI_ALLOWED_HOSTS: this.env.ALLOWED_HOSTS,
        },
      })
      container
        .monitor()
        .then(() => console.log('container stopped'))
        .catch((error: unknown) => console.error('container exited with an error', error))
        .finally(() => (this.ready = null))
    }
    const since = Date.now()
    this.ready ??= this.waitHealthy(container).then(
      () => {
        console.log(`container healthy after ${Date.now() - since} ms`)
        return container.setInactivityTimeout(BACKSTOP_MS)
      },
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
        const response = await port.fetch('http://container/health', {
          signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS),
        })
        if (response.ok) return
      } catch {
        // not listening yet, or not answering
      }
      if (Date.now() > deadline) throw new Error(`no answer on /health after ${START_TIMEOUT_MS} ms`)
      await sleep(250)
    }
  }
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

/** The request's body, held so it can be sent twice; null without one, 'too large' past `MAX_BODY`. */
async function readBody(request: Request): Promise<ArrayBuffer | null | 'too large'> {
  if (request.method === 'GET' || request.method === 'HEAD' || !request.body) return null
  const body = await request.arrayBuffer()
  return body.byteLength > MAX_BODY ? 'too large' : body
}

function tooLarge(): Response {
  return Response.json({ detail: 'The request is too large.' }, { status: 413 })
}

function unavailable(detail: string): Response {
  return Response.json({ detail }, { status: 503, headers: { 'Retry-After': '5' } })
}

export default {
  async fetch(request, env): Promise<Response> {
    const { pathname } = new URL(request.url)
    if (pathname === '/api' || pathname.startsWith('/api/')) {
      // A body that says it is too large is refused here, unread; one that doesn't say, by `readBody`.
      if (Number(request.headers.get('Content-Length') ?? 0) > MAX_BODY) return tooLarge()
      // One named instance: the API is stateless and light.
      return env.ROI_API.getByName('main').fetch(request)
    }
    return env.ASSETS.fetch(request)
  },
} satisfies ExportedHandler<Env>
