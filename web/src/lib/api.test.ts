import { describe, expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import { fakeFetch } from '../test/fetch'
import { apiBase, apiClient, errorMessage } from './api/client'
import { loadCrop } from './catalog'

describe('errorMessage', () => {
  it('joins the API’s validation details, without the "body" prefix', () => {
    const body = {
      detail: [
        { loc: ['body', 'inputs', 'severity'], msg: 'must be between 0 and 50 %' },
        { loc: ['body', 'costs', '999'], msg: 'unknown program id' },
      ],
    }
    expect(errorMessage(422, body)).toBe(
      'inputs.severity: must be between 0 and 50 %; costs.999: unknown program id',
    )
  })

  it('uses a string detail, or falls back to the status', () => {
    expect(errorMessage(404, { detail: "Unknown crop 'wheat'" })).toBe("Unknown crop 'wheat'")
    expect(errorMessage(500, undefined)).toBe('The calculator returned an error (500)')
  })
})

describe('loadCrop', () => {
  it('gets the crop spec from the API', async () => {
    const fetch = fakeFetch(() => [200, corn])
    const spec = await loadCrop('corn', apiClient(fetch))
    expect(spec.parameters_version).toBe(corn.parameters_version)
    expect(fetch.calls[0]?.url).toMatch(/\/api\/v1\/crops\/corn$/)
  })

  it('throws the API’s message on failure', async () => {
    const fetch = fakeFetch(() => [404, { detail: 'Unknown crop' }])
    await expect(loadCrop('corn', apiClient(fetch))).rejects.toThrow('Unknown crop')
  })
})

describe('apiBase', () => {
  it('resolves the API path against the page, so an iframe on any path reaches the same API', () => {
    expect(apiBase('https://roi.example.org/')).toBe('https://roi.example.org/api')
    expect(apiBase('https://roi.example.org/embed/corn?x=1')).toBe('https://roi.example.org/api')
  })

  it('is beside the app on the tools site', () => {
    expect(apiBase('https://tools.example.org/fungicide-roi/?x=1')).toBe(
      'https://tools.example.org/fungicide-roi/api',
    )
  })
})
