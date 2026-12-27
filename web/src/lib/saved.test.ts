// What a visit keeps: written by one instance of the state, read by the next (as after a page load)
import { afterEach, expect, it, vi } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import foliar from '../test/fixtures/soybean-foliar-spec.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { CropSpec } from './catalog'
import { CropState, resetSharedFields, saveSharedField, sharedField } from './crop-state.svelte'
import { panelTabs, resetPanelTabs, restorePanelTabs, savePanelTabs } from './panel-tabs.svelte'
import { ProductPrices } from './product-prices.svelte'
import { save } from './saved'

const spec = corn as CropSpec
const SEVERITY = spec.severity_input

afterEach(() => {
  vi.unstubAllGlobals()
  resetSharedFields()
  resetPanelTabs()
})

function reopened(crop: CropSpec = spec): CropState {
  const state = new CropState(crop, sharedField(crop))
  state.restore()
  return state
}

it('keeps a crop’s inputs, class and disease', () => {
  const before = reopened()
  before.values.yield = 222
  before.values.application_cost = 9.5
  before.chooseDisease(spec.diseases![0]!.id)
  before.choosePressure(spec.pressure_classes![0]!.id)
  before.save()
  const after = reopened()
  expect(after.request).toEqual(before.request)
  expect(after.values.yield).toBe(222)
  expect(after.pressureClass).toBe(spec.pressure_classes![0]!.id)
})

it('keeps a custom severity', () => {
  const before = reopened()
  before.choosePressure('custom')
  before.values[SEVERITY] = 13
  before.save()
  expect(reopened().pressureClass).toBeNull()
  expect(reopened().values[SEVERITY]).toBe(13)
})

it('takes the default for what is blank, out of range, unknown or not a number', () => {
  const fresh = new CropState(spec)
  save('crop:corn', {
    values: { yield: 1e9, application_cost: null, sale_price: 'x', gone: 3, constructor: 4 },
    pressureClass: 'gone',
    disease: 'gone',
  })
  expect(reopened().request).toEqual(fresh.request)
  for (const broken of ['{', '[]', '"x"', 'null']) {
    sessionStorage.setItem('cpn-roi:crop:corn', broken)
    expect(reopened().request).toEqual(fresh.request)
  }
})

it('keeps the field both soybean crops share once, so neither brings back an older value', () => {
  const mold = reopened(soybean as CropSpec)
  mold.values.yield = 61
  mold.save()
  saveSharedField(sharedField(soybean as CropSpec)!)
  const other = reopened(foliar as CropSpec)
  other.values.yield = 72
  other.save()
  saveSharedField(sharedField(foliar as CropSpec)!)
  resetSharedFields()
  expect(reopened(soybean as CropSpec).values.yield).toBe(72)
})

it('keeps the prices, checks, view and adjustment', () => {
  const before = new ProductPrices()
  before.prices = { a: 12.5, b: null }
  before.checks = { c: false }
  before.view = 'unit'
  before.change = -10
  before.save()
  const after = new ProductPrices()
  after.restore()
  const { prices, checks, view, change } = after
  expect({ prices, checks, view, change }).toEqual({
    prices: { a: 12.5, b: null },
    checks: { c: false },
    view: 'unit',
    change: -10,
  })
})

it('keeps the open tabs, and ignores unknown ones', () => {
  panelTabs.results = 'table'
  savePanelTabs()
  resetPanelTabs()
  restorePanelTabs()
  expect(panelTabs.results).toBe('table')
  save('panel', { inputs: 'gone', results: 3 })
  restorePanelTabs()
  expect(panelTabs).toEqual({ inputs: 'field', results: 'table' })
})

it('works without storage', () => {
  vi.stubGlobal('sessionStorage', {
    getItem() {
      throw new Error('blocked')
    },
    setItem() {
      throw new Error('blocked')
    },
  })
  const state = reopened()
  state.save()
  expect(state.valid).toBe(true)
  vi.unstubAllGlobals()
})
