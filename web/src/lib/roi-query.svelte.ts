import { ApiError, apiClient, errorMessage, type RoiRequest, type RoiResponse } from './api/client'
import type { CropId } from './catalog'

/**
 * Asks the calculator for results as the inputs change: waits for typing to pause (debounce), cancels a
 * request that's been overtaken, and keeps showing the last results while the next ones load.
 */
export class RoiQuery {
  result: RoiResponse | null = $state(null)
  error: string | null = $state(null)
  loading = $state(false)

  #timer: ReturnType<typeof setTimeout> | undefined
  #controller: AbortController | undefined
  #client: ReturnType<typeof apiClient>

  constructor(
    readonly crop: CropId,
    readonly delayMs = 250,
    client = apiClient(),
  ) {
    this.#client = client
  }

  /** Ask for this request (after the delay); null clears nothing but cancels what's pending */
  update(request: RoiRequest | null) {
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

  async #fetch(request: RoiRequest) {
    const controller = new AbortController()
    this.#controller = controller
    try {
      const { data, error, response } = await this.#client.POST(`/v1/roi/${this.crop}`, {
        // Each crop's request type names its own inputs; RoiRequest is their common shape
        body: request as never,
        signal: controller.signal,
      })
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
