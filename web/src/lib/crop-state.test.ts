import { describe, expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import type { CropSpec } from './catalog'
import { CropState } from './crop-state.svelte'

const spec = corn as CropSpec

describe('CropState', () => {
  it('starts at the defaults with every program included', () => {
    const s = new CropState(spec)
    expect(s.valid).toBe(true)
    expect(s.programs).toHaveLength(spec.programs.length)
    expect(s.costsChanged).toBe(false)
  })

  it('leaves out a program whose cost is cleared, and totals the rest', () => {
    const s = new CropState(spec)
    const [first, second] = spec.programs
    s.costs[first!.id] = null
    s.values.application_cost = 12
    expect(s.programs.map((p) => p.program.id)).not.toContain(first!.id)
    const included = s.programs.find((p) => p.program.id === second!.id)
    expect(included?.totalCost).toBeCloseTo(second!.default_cost + 12 * second!.applications)
    expect(s.costsChanged).toBe(true)
  })

  it('reports invalid inputs, and includes no programs without an application cost', () => {
    const s = new CropState(spec)
    s.values.yield = null
    s.values.application_cost = null
    expect(s.valid).toBe(false)
    expect(s.errors.yield).toBe('Enter a yield')
    expect(s.programs).toEqual([])
  })

  it('resets costs and the application cost to their defaults', () => {
    const s = new CropState(spec)
    s.costs[spec.programs[0]!.id] = 99
    s.values.application_cost = 25
    s.values.yield = 150
    s.resetCosts()
    expect(s.costsChanged).toBe(false)
    expect(s.values.application_cost).toBe(10)
    expect(s.values.yield).toBe(150)
  })
})

describe('CropState.request', () => {
  it('is the calculator request while inputs are usable, and null otherwise', () => {
    const s = new CropState(spec)
    expect(s.request?.inputs.yield).toBe(180)
    expect(s.request?.costs).toEqual({})
    s.values.yield = 0
    expect(s.request).toBeNull()
  })
})
