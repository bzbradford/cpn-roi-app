import { expect, it } from 'vitest'

import alfalfa from '../test/fixtures/alfalfa-spec.json'
import corn from '../test/fixtures/corn-spec.json'
import type { CropSpec } from './catalog'
import { defaultVary, sweepRequest, varyOptions } from './what-if'

it('varies disease pressure by default, and never a two-way choice', () => {
  expect(defaultVary(corn as CropSpec)).toBe('severity')
  expect(defaultVary(alfalfa as CropSpec)).toBe('defoliation')
  expect(varyOptions(alfalfa as CropSpec).map(([name]) => name)).not.toContain('cutting_interval')
})

it('asks for the sweep with the current request', () => {
  const request = { inputs: { severity: 5 }, costs: { '1': 3 }, programs: [1, 2] }
  expect(sweepRequest(request, 'price')).toEqual({ ...request, vary: 'price' })
  // the varied input's own value is left out, so moving it doesn't change the request
  expect(sweepRequest(request, 'severity')).toEqual({ ...request, inputs: {}, vary: 'severity' })
  expect(sweepRequest(null, 'price')).toBeNull()
})

it('drops the pressure class when the severity itself is varied', () => {
  const request = { inputs: { yield: 180 }, pressure_class: 'low', costs: {} }
  expect(sweepRequest(request, 'severity', 'severity')).toEqual({
    inputs: { yield: 180 },
    costs: {},
    vary: 'severity',
  })
  expect(sweepRequest(request, 'price', 'severity')).toEqual({ ...request, vary: 'price' })
})

it('keeps the main disease in the sweep, whichever input is varied', () => {
  const request = { inputs: { yield: 180 }, pressure_class: 'low', disease: 'tar-spot', costs: {} }
  expect(sweepRequest(request, 'price', 'severity')?.disease).toBe('tar-spot')
  expect(sweepRequest(request, 'severity', 'severity')).toEqual({
    inputs: { yield: 180 },
    disease: 'tar-spot',
    costs: {},
    vary: 'severity',
  })
})
