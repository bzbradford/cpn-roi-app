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

  it('leaves out a program whose product price is cleared, and totals the rest', () => {
    const s = new CropState(spec)
    const first = spec.programs[0]!
    const product = s.prices.products.find((p) => p.id === first.parts[0]!.product)!
    s.prices.store.enter(product, null)
    s.values.application_cost = 12
    expect(s.programs.map((p) => p.program.id)).not.toContain(first.id)
    const second = spec.programs.find((p) => p.parts.every((part) => part.product !== product.id))!
    const included = s.programs.find((p) => p.program.id === second.id)
    expect(included?.totalCost).toBeCloseTo(second.default_cost! + 12 * second.applications)
    expect(s.costsChanged).toBe(true)
    expect(s.request?.product_prices).toEqual({ [product.id]: null })
  })

  it('reports invalid inputs, and includes no programs without an application cost', () => {
    const s = new CropState(spec)
    s.values.yield = null
    s.values.application_cost = null
    expect(s.valid).toBe(false)
    expect(s.errors.yield).toBe('Enter a yield')
    expect(s.programs).toEqual([])
  })

  it('prices programs from their products at the defaults', () => {
    const s = new CropState(spec)
    for (const p of spec.programs) expect(s.costs[p.id]).toBe(p.default_cost)
  })

  it('resets the prices, the adjustment and the application cost to their defaults', () => {
    const s = new CropState(spec)
    const product = s.prices.products[0]!
    s.prices.store.enter(product, 99)
    s.prices.store.change = 5
    s.values.application_cost = 25
    s.values.yield = 150
    expect(s.costsChanged).toBe(true)
    s.resetCosts()
    expect(s.costsChanged).toBe(false)
    expect(s.values.application_cost).toBe(10)
    expect(s.values.yield).toBe(150)
    expect(s.prices.store.change).toBe(0)
  })

  it('counts the application cost alone as a cost change', () => {
    const s = new CropState(spec)
    s.values.application_cost = 25
    expect(s.costsChanged).toBe(true)
  })
})

it('notices a changed field input, and resets the field without touching prices', () => {
  const s = new CropState(spec)
  expect(s.fieldChanged).toBe(false)
  s.values.application_cost = 20
  expect(s.fieldChanged).toBe(false) // a cost, not a field input
  s.values.severity = 20
  const product = s.prices.products[0]!
  s.prices.store.view = 'unit'
  s.prices.store.enter(product, 9)
  expect(s.fieldChanged).toBe(true)
  s.resetField()
  expect(s.fieldChanged).toBe(false)
  expect(s.values.severity).toBe(spec.inputs.severity!.default)
  expect(s.values.application_cost).toBe(20)
  expect(s.prices.store.priceOf(product)).toBe(9)
})

it('treats a bad price for one of its products as unusable until it is fixed or reset', () => {
  const s = new CropState(spec)
  s.prices.store.priceErrors[s.prices.products[0]!.id] = 'Can’t be negative'
  expect(s.valid).toBe(false)
  expect(s.request).toBeNull()
  s.resetCosts()
  expect(s.valid).toBe(true)
  s.prices.store.priceErrors['not-a-corn-product'] = 'Not a number'
  expect(s.valid).toBe(true) // another crop's product
})

describe('CropState.request', () => {
  it('is the calculator request while inputs are usable, and null otherwise', () => {
    const s = new CropState(spec)
    expect(s.request?.inputs.yield).toBe(180)
    expect(s.request?.product_prices).toEqual({})
    expect(s.request).not.toHaveProperty('costs')
    expect(s.request).not.toHaveProperty('default_price_change')
    s.prices.store.change = -4
    expect(s.request?.default_price_change).toBe(-4)
    s.values.yield = 0
    expect(s.request).toBeNull()
  })
})

describe('CropState checks', () => {
  it('starts with every program checked and asks for all of them', () => {
    const s = new CropState(spec)
    expect(s.programSelection).toBe('all')
    expect(s.request?.programs).toBeUndefined()
  })

  it('unchecks the programs that use an unchecked product, still asking for every program', () => {
    const s = new CropState(spec)
    s.prices.checkAll(false)
    expect(s.programSelection).toBe('none')
    const product = s.prices.products.find((p) => p.programs.length === 1)!
    s.prices.store.check([product], true)
    expect(s.selected[product.programs[0]!]).toBe(true)
    expect(s.programSelection).toBe('some')
    expect(s.request?.programs).toBeUndefined()
    expect(s.programs).toHaveLength(spec.programs.length)
    s.prices.checkAll(true)
    expect(s.programSelection).toBe('all')
  })
})

describe('prices shared by every crop', () => {
  it('carries a product’s price to another crop’s programs that use it, at their rate', () => {
    const a = new CropState(spec)
    const b = new CropState(foliar as CropSpec)
    const delaro = a.prices.products.find((p) => p.id === 'delaro-complete')!
    a.prices.store.view = 'unit'
    a.prices.store.enter(delaro, 3)
    const program = (foliar as CropSpec).programs.find(
      (p) => p.parts.length === 1 && p.parts[0]!.product === 'delaro-complete' && p.parts[0]!.uses === 1,
    )!
    expect(b.costs[program.id]).toBe(24) // 3 × 8 fl oz
    expect(b.request?.product_prices).toEqual({ 'delaro-complete': 3 })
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
