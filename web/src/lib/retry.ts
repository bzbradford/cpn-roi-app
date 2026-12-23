/**
 * Asking again when the calculator can't be reached: a dropped connection, or the host saying the API is
 * starting or restarting (502, 503, 504). Any other error is the answer, and is passed on at once.
 */
import { ApiError } from './api/client'

/** The waits between tries, ms: about 10 seconds in all, longer than an ordinary cold start */
export const RETRY_DELAYS = [1000, 3000, 6000]

export function isTransient(e: unknown): boolean {
  return e instanceof ApiError ? [502, 503, 504].includes(e.status ?? 0) : e instanceof TypeError
}

/** What to tell the user about a failed request */
export function failureMessage(e: unknown): string {
  return e instanceof ApiError && !isTransient(e)
    ? e.message
    : 'Couldn’t reach the calculator. Check your connection and try again.'
}

/** Runs `ask`, again after each delay while it fails for want of a connection; stops when `signal` aborts */
export async function withRetry<T>(
  ask: () => Promise<T>,
  signal?: AbortSignal,
  delays: readonly number[] = RETRY_DELAYS,
): Promise<T> {
  for (let i = 0; ; i++) {
    try {
      return await ask()
    } catch (e) {
      const wait = delays[i]
      if (signal?.aborted || wait === undefined || !isTransient(e)) throw e
      await new Promise((r) => setTimeout(r, wait))
      if (signal?.aborted) throw e
    }
  }
}
