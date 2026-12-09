import {
  ApiError,
  apiClient,
  errorMessage,
  type RoiRequest,
  type RoiResponse,
  type SweepRequest,
  type SweepResponse,
} from './api/client'
import type { CropId } from './catalog'

type Client = ReturnType<typeof apiClient>
type Send<Req, Res> = (
  client: Client,
  request: Req,
  signal: AbortSignal,
) => Promise<{ data?: Res; error?: unknown; response: Response }>

/**
 * Asks the calculator for results as the inputs change: waits for typing to pause (debounce), cancels a
 * request that's been overtaken, and keeps showing the last results while the next ones load.
 */
export class ApiQuery<Req, Res> {
  result: Res | null = $state(null)
  error: string | null = $state(null)
  loading = $state(false)

  #timer: ReturnType<typeof setTimeout> | undefined
  #controller: AbortController | undefined
  #client: Client
  #send: Send<Req, Res>

  constructor(send: Send<Req, Res>, delayMs: number, client: Client) {
    this.#send = send
    this.delayMs = delayMs
    this.#client = client
  }

  readonly delayMs: number

  /** Ask for this request (after the delay); null clears nothing but cancels what's pending */
  update(request: Req | null) {
    clearTimeout(this.#timer)
    this.#controller?.abort()
    if (!request) {
      this.loading = false
      return
    }
    this.loading = true
    this.#timer = setTimeout(() => void this.#fetch(request), this.delayMs)
  }

  dispose() {
    clearTimeout(this.#timer)
    this.#controller?.abort()
  }

  async #fetch(request: Req) {
    const controller = new AbortController()
    this.#controller = controller
    try {
      const { data, error, response } = await this.#send(this.#client, request, controller.signal)
      if (controller.signal.aborted) return
      if (!data) throw new ApiError(errorMessage(response.status, error), response.status)
      this.result = data
      this.error = null
    } catch (e) {
      if (controller.signal.aborted) return
      this.error =
        e instanceof ApiError
          ? e.message
          : 'Couldn’t reach the calculator. Check your connection and try again.'
    } finally {
      if (!controller.signal.aborted) this.loading = false
    }
  }
}

/** Ranked results for the current inputs (POST /v1/roi/{crop}) */
export class RoiQuery extends ApiQuery<RoiRequest, RoiResponse> {
  constructor(
    readonly crop: CropId,
    delayMs = 250,
    client = apiClient(),
  ) {
    super(
      (c, request, signal) =>
        // Each crop's request type names its own inputs; RoiRequest is their common shape
        c.POST(`/v1/roi/${crop}`, { body: request as never, signal }),
      delayMs,
      client,
    )
  }
}

/** Results across values of one input (POST /v1/roi/{crop}/sweep), for the what-if chart */
export class SweepQuery extends ApiQuery<SweepRequest, SweepResponse> {
  constructor(
    readonly crop: CropId,
    delayMs = 300,
    client = apiClient(),
  ) {
    super(
      (c, request, signal) => c.POST(`/v1/roi/${crop}/sweep`, { body: request as never, signal }),
      delayMs,
      client,
    )
  }
}
