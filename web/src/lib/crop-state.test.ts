import { afterEach, describe, expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import foliar from '../test/fixtures/soybean-foliar-spec.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { CropSpec } from './catalog'
import { CropState, resetSharedFields, sharedField } from './crop-state.svelte'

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
    expect(included?.totalCost).toBeCloseTo(second!.default_cost! + 12 * second!.applications)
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
    s.costs[spec.programs[0]!.id] = spec.programs[0]!.default_cost
    expect(s.costsChanged).toBe(true) // the application cost alone counts: the cost tab's reset covers it
    s.resetCosts()
    expect(s.costsChanged).toBe(false)
    expect(s.values.application_cost).toBe(10)
    expect(s.values.yield).toBe(150)
  })
})

it('notices a changed field input, and resets the field without touching costs', () => {
  const s = new CropState(spec)
  expect(s.fieldChanged).toBe(false)
  s.values.application_cost = 20
  expect(s.fieldChanged).toBe(false) // a cost, not a field input
  s.values.severity = 20
  s.costs[spec.programs[0]!.id] = 99
  expect(s.fieldChanged).toBe(true)
  s.resetField()
  expect(s.fieldChanged).toBe(false)
  expect(s.values.severity).toBe(spec.inputs.severity!.default)
  expect(s.values.application_cost).toBe(20)
  expect(s.costs[spec.programs[0]!.id]).toBe(99)
})

it('treats a bad product cost as unusable until it is fixed or reset', () => {
  const s = new CropState(spec)
  const id = spec.programs[0]!.id
  s.costErrors[id] = 'Cost can’t be negative'
  expect(s.valid).toBe(false)
  expect(s.request).toBeNull()
  s.resetCosts()
  expect(s.valid).toBe(true)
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

describe('CropState selection', () => {
  it('starts with every program checked and asks for all of them', () => {
    const s = new CropState(spec)
    expect(s.selection).toBe('all')
    expect(s.request?.programs).toBeUndefined()
  })

  it('still asks for every program when some are unchecked, and reports the mixed state', () => {
    const s = new CropState(spec)
    const [a, b] = spec.programs
    s.selectAll(false)
    expect(s.selection).toBe('none')
    s.selected[a!.id] = true
    s.selected[b!.id] = true
    expect(s.selection).toBe('some')
    expect(s.request?.programs).toBeUndefined()
    expect(s.programs).toHaveLength(spec.programs.length)
    s.selectAll(true)
    expect(s.selection).toBe('all')
  })
})

describe('CropState disease pressure', () => {
  it('starts at the default class, sending the class instead of the severity', () => {
    const s = new CropState(spec)
    expect(s.pressureClass).toBe(spec.default_pressure_class)
    expect(s.request?.pressure_class).toBe('moderate')
    expect(s.request?.inputs).not.toHaveProperty('severity')
    expect(s.values.severity).toBe(9.6) // the class's severity, for the charts' marks
  })

  it('sets a class’s severity, and sends a custom value instead of a class', () => {
    const s = new CropState(spec)
    s.choosePressure('high')
    expect(s.values.severity).toBe(36.6)
    expect(s.fieldChanged).toBe(true)
    s.choosePressure('custom')
    expect(s.pressureClass).toBeNull()
    expect(s.values.severity).toBe(36.6) // the box opens at the last value
    s.values.severity = 3
    expect(s.request?.inputs.severity).toBe(3)
    expect(s.request).not.toHaveProperty('pressure_class')
    s.resetField()
    expect(s.pressureClass).toBe('moderate')
    expect(s.fieldChanged).toBe(false)
  })
})

it('keeps the main disease among the field choices and sends it with the request', () => {
  const s = new CropState(spec)
  expect(s.disease).toBeNull()
  expect(s.request).not.toHaveProperty('disease')
  s.chooseDisease('gray-leaf-spot')
  expect(s.request?.disease).toBe('gray-leaf-spot')
  expect(s.fieldChanged).toBe(true)
  s.chooseDisease('not-a-disease')
  expect(s.disease).toBeNull()
  s.chooseDisease('tar-spot')
  s.resetField()
  expect(s.disease).toBeNull()
  expect(s.request).not.toHaveProperty('disease')
})

it('never sends a stale disease for a crop without diseases', () => {
  const s = new CropState(soybean as CropSpec)
  s.disease = 'tar-spot'
  expect(s.request).not.toHaveProperty('disease')
})

describe('a field shared by the soybean crops', () => {
  afterEach(() => resetSharedFields())
  const whiteMold = soybean as CropSpec
  const foliarSpec = foliar as CropSpec
  const panel = (spec: CropSpec) => new CropState(spec, sharedField(spec))

  it('carries yield and price between them, and nothing else', () => {
    const a = panel(whiteMold)
    const b = panel(foliarSpec)
    a.values.yield = 70
    b.values.price = 11.5
    expect(b.values.yield).toBe(70)
    expect(a.values.price).toBe(11.5)
    a.values.application_cost = 14
    expect(b.values.application_cost).toBe(10)
    expect(a.values[whiteMold.severity_input]).not.toBe(b.values[foliarSpec.severity_input])
    expect(b.fieldChanged).toBe(true) // the shared change counts for both
    expect(b.request?.inputs).toMatchObject({ yield: 70, price: 11.5 })
  })

  it('keeps a shared value for a crop opened after it changed, and resets it for both', () => {
    const a = panel(whiteMold)
    a.values.yield = 70
    const b = panel(foliarSpec)
    expect(b.values.yield).toBe(70)
    b.resetField()
    expect(a.values.yield).toBe(whiteMold.inputs.yield!.default)
  })

  it('lists the shared names among a crop’s values', () => {
    const a = panel(whiteMold)
    expect(Object.keys(a.values)).toEqual(expect.arrayContaining(['yield', 'price', 'application_cost']))
    expect({ ...a.values }.yield).toBe(whiteMold.inputs.yield!.default)
  })

  it('leaves corn on its own', () => {
    expect(sharedField(spec)).toBeUndefined()
  })
})
