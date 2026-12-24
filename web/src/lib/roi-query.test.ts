import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import sweep from '../test/fixtures/corn-sweep.json'
import { fakeFetch } from '../test/fetch'
import { apiClient, type RoiRequest, type RoiResponse } from './api/client'
import { RoiQuery, SweepQuery } from './roi-query.svelte'

const request = (severity: number): RoiRequest => ({ inputs: { severity }, costs: {} })

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe('RoiQuery', () => {
  it('waits for input to pause, then sends only the latest request', async () => {
    const fetch = fakeFetch(() => [200, roi])
    const q = new RoiQuery('corn', 250, apiClient(fetch))
    q.update(request(1))
    q.update(request(2))
    q.update(request(5))
    expect(q.loading).toBe(true)
    await vi.advanceTimersByTimeAsync(300)
    expect(fetch.calls).toHaveLength(1)
    expect(fetch.calls[0]?.url).toMatch(/\/api\/v1\/roi\/corn$/)
    expect(fetch.calls[0]?.body).toEqual(request(5))
    expect(q.result).toEqual(roi as RoiResponse)
    expect(q.loading).toBe(false)
    expect(q.error).toBeNull()
  })

  it('shows the API’s message and keeps the last results on an error', async () => {
    let status = 200
    const fetch = fakeFetch(() =>
      status === 200
        ? [200, roi]
        : [422, { detail: [{ loc: ['body', 'inputs', 'severity'], msg: 'too high' }] }],
    )
    const q = new RoiQuery('corn', 0, apiClient(fetch))
    q.update(request(5))
    await vi.advanceTimersByTimeAsync(10)
    status = 422
    q.update(request(80))
    await vi.advanceTimersByTimeAsync(10)
    expect(q.error).toBe('inputs.severity: too high')
    expect(q.result).toEqual(roi as RoiResponse)
  })

  it('drops a response that was overtaken by a newer request', async () => {
    let release: (() => void) | undefined
    const fetch = fakeFetch(async (_url, body) => {
      if ((body as RoiRequest).inputs.severity === 1) await new Promise<void>((r) => (release = r))
      return [200, { ...roi, inputs: (body as RoiRequest).inputs }]
    })
    const q = new RoiQuery('corn', 0, apiClient(fetch))
    q.update(request(1))
    await vi.advanceTimersByTimeAsync(1)
    q.update(request(5))
    await vi.advanceTimersByTimeAsync(1)
    release?.()
    await vi.advanceTimersByTimeAsync(1)
    expect(q.result?.inputs).toEqual({ severity: 5 })
    expect(q.loading).toBe(false)
  })

  it('reports an unreachable API after trying again, and asks once more on retry', async () => {
    let up = false
    const fetch = fakeFetch(() => {
      if (up) return [200, roi]
      throw new TypeError('Failed to fetch')
    })
    const q = new RoiQuery('corn', 0, apiClient(fetch))
    q.update(request(5))
    await vi.advanceTimersByTimeAsync(1)
    expect(q.error).toBeNull() // still trying
    expect(q.loading).toBe(true)
    await vi.advanceTimersByTimeAsync(10_000)
    expect(fetch.calls).toHaveLength(4)
    expect(q.error).toMatch(/Couldn’t reach the calculator/)
    expect(q.loading).toBe(false)
    up = true
    q.retry()
    await vi.advanceTimersByTimeAsync(1)
    expect(q.error).toBeNull()
    expect(q.result).toEqual(roi as RoiResponse)
  })

  it('waits out a restarting API (503) without showing an error', async () => {
    let calls = 0
    const fetch = fakeFetch(() => (++calls < 3 ? [503, { detail: 'starting' }] : [200, roi]))
    const q = new RoiQuery('corn', 0, apiClient(fetch))
    q.update(request(5))
    await vi.advanceTimersByTimeAsync(5000)
    expect(q.error).toBeNull()
    expect(q.result).toEqual(roi as RoiResponse)
  })

  it('stops trying for a request that was overtaken', async () => {
    const fetch = fakeFetch((_url, body) =>
      (body as RoiRequest).inputs.severity === 1 ? [503, {}] : [200, roi],
    )
    const q = new RoiQuery('corn', 0, apiClient(fetch))
    q.update(request(1))
    await vi.advanceTimersByTimeAsync(1)
    q.update(request(5))
    await vi.advanceTimersByTimeAsync(12_000)
    expect(fetch.calls).toHaveLength(2)
    expect(q.error).toBeNull()
  })

  it('doesn’t ask again for the request it has answered, but does after an error or once disposed', async () => {
    let status = 200
    const fetch = fakeFetch(() => (status === 200 ? [200, roi] : [422, { detail: 'no' }]))
    const q = new RoiQuery('corn', 0, apiClient(fetch))
    const ask = async (severity: number) => {
      q.update(request(severity))
      await vi.advanceTimersByTimeAsync(1)
      return fetch.calls.length
    }
    expect(await ask(5)).toBe(1)
    expect(await ask(5)).toBe(1)
    expect(q.loading).toBe(false)
    status = 422
    expect(await ask(6)).toBe(2)
    status = 200
    expect(await ask(6)).toBe(3)
    expect(q.error).toBeNull()
    q.dispose()
    expect(await ask(6)).toBe(4)
  })

  it('cancels a pending request when the inputs become unusable', async () => {
    const fetch = fakeFetch(() => [200, roi])
    const q = new RoiQuery('corn', 250, apiClient(fetch))
    q.update(request(5))
    q.update(null)
    await vi.advanceTimersByTimeAsync(300)
    expect(fetch.calls).toHaveLength(0)
    expect(q.loading).toBe(false)
  })
})

describe('SweepQuery', () => {
  it('asks the crop’s sweep endpoint', async () => {
    const fetch = fakeFetch(() => [200, sweep])
    const q = new SweepQuery('corn', 0, apiClient(fetch))
    q.update({ ...request(5), vary: 'price' })
    await vi.advanceTimersByTimeAsync(1)
    expect(fetch.calls[0]?.url).toMatch(/\/api\/v1\/roi\/corn\/sweep$/)
    expect(fetch.calls[0]?.body).toEqual({ ...request(5), vary: 'price' })
    expect(q.result?.vary).toBe('severity')
  })
})
