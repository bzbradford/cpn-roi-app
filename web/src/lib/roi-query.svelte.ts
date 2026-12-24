import { untrack } from 'svelte'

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
import { failureMessage, withRetry } from './retry'

type Client = ReturnType<typeof apiClient>
type Send<Req, Res> = (
  client: Client,
  request: Req,
  signal: AbortSignal,
) => Promise<{ data?: Res; error?: unknown; response: Response }>

/**
 * Asks the calculator for results as the inputs change: waits for typing to pause (debounce), cancels a
 * request that's been overtaken, and keeps showing the last results while the next ones load. A dropped
 * connection or a restarting API is tried again a few times (retry.ts) before `error` says so; `retry` asks
 * once more.
 */
export class ApiQuery<Req, Res> {
  result: Res | null = $state(null)
  error: string | null = $state(null)
  loading = $state(false)

  #timer: ReturnType<typeof setTimeout> | undefined
  #controller: AbortController | undefined
  #last: Req | null = null
  #client: Client
  #send: Send<Req, Res>

  constructor(send: Send<Req, Res>, delayMs: number, client: Client) {
    this.#send = send
    this.delayMs = delayMs
    this.#client = client
  }

  readonly delayMs: number

  /**
   * Ask for this request (after the delay), unless it's the one already answered or on its way (a crop's tab
   * reopened with nothing changed); null clears nothing but cancels what's pending
   */
  update(request: Req | null) {
    const same = request !== null && JSON.stringify(request) === JSON.stringify(this.#last)
    if (same && untrack(() => this.loading || this.error === null)) return
    clearTimeout(this.#timer)
    this.#controller?.abort()
    this.#last = request
    if (!request) {
      this.loading = false
      return
    }
    this.loading = true
    this.#timer = setTimeout(() => void this.#fetch(request), this.delayMs)
  }

  /** Ask for the last request again, now (after an error) */
  retry() {
    if (!this.#last) return
    clearTimeout(this.#timer)
    this.#controller?.abort()
    this.loading = true
    void this.#fetch(this.#last)
  }

  /** Stop asking; the next `update` asks afresh */
  dispose() {
    clearTimeout(this.#timer)
    this.#controller?.abort()
    this.#last = null
  }

  async #fetch(request: Req) {
    const controller = new AbortController()
    this.#controller = controller
    try {
      const data = await withRetry(async () => {
        const { data, error, response } = await this.#send(this.#client, request, controller.signal)
        if (!data) throw new ApiError(errorMessage(response.status, error), response.status)
        return data
      }, controller.signal)
      if (controller.signal.aborted) return
      this.result = data
      this.error = null
    } catch (e) {
      if (controller.signal.aborted) return
      this.error = failureMessage(e)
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
