import { afterEach, describe, expect, it } from 'vitest'

import { CropPrices, ProductPrices, productPrices, resetProductPrices } from './product-prices.svelte'
import type { PricedProgram, Product } from './products'

function product(over: Partial<Product> & Pick<Product, 'id' | 'name'>): Product {
  return {
    generic: null,
    active_ingredients: null,
    unit: 'fl oz',
    rate: 8,
    default_price: null,
    default_price_basis: null,
    default_price_source: null,
    default_price_detail: null,
    default_price_quotes: null,
    default_application_cost: null,
    programs: [],
    notes: [],
    ...over,
  }
}

// Miravis Neo at 13.7 fl oz in white mold and 16 fl oz in a foliar crop: one product, one price
const neoMold = product({
  id: 'miravis-neo',
  name: 'Miravis Neo',
  rate: 13.7,
  default_price: 23.71 / 13.7,
  default_price_basis: 'survey',
})
const neoFoliar = { ...neoMold, rate: 16 }
const domark = product({ id: 'domark', name: 'Domark', rate: 5 })

const mold: PricedProgram[] = [
  { id: 1, name: 'Miravis Neo @ R3', parts: [{ product: 'miravis-neo', rate: 13.7, uses: 1 }] },
  {
    id: 2,
    name: 'Miravis Neo fb Domark',
    parts: [
      { product: 'miravis-neo', rate: 13.7, uses: 1 },
      { product: 'domark', rate: 5, uses: 1 },
    ],
  },
]
const foliar: PricedProgram[] = [
  { id: 7, name: 'Miravis Neo @ R3 fb R5', parts: [{ product: 'miravis-neo', rate: 16, uses: 2 }] },
]

afterEach(resetProductPrices)

describe('ProductPrices, shared across the crops', () => {
  it('one instance until reset', () => {
    const a = productPrices()
    expect(productPrices()).toBe(a)
    resetProductPrices()
    expect(productPrices()).not.toBe(a)
  })

  it('a price entered on one crop’s tab prices the other crop’s programs at their rate', () => {
    const store = new ProductPrices()
    const m = new CropPrices([neoMold, domark], mold, store)
    const f = new CropPrices([neoFoliar], foliar, store)
    expect(m.costs).toEqual({ 1: 23.71, 2: null })
    expect(f.costs).toEqual({ 7: 55.38 }) // 2 × round(27.6905…, 2)
    expect(m.missing).toEqual([{ program: 2, products: ['domark'] }])

    store.view = 'application'
    store.enter(neoMold, 27.4) // per application at 13.7 fl oz: $2/fl oz
    expect(store.prices['miravis-neo']).toBeCloseTo(2, 12)
    expect(store.shown(neoFoliar)).toBe(32)
    expect(f.costs).toEqual({ 7: 64 })
    expect(f.changed).toBe(true)
    expect(f.request).toEqual({ product_prices: { 'miravis-neo': store.prices['miravis-neo'] } })

    store.view = 'unit'
    store.enter(domark, 3)
    expect(m.costs).toEqual({ 1: 27.4, 2: 42.4 })
    expect(m.missing).toEqual([])
  })

  it('the adjustment moves the defaults, not the user’s prices, and stays in range', () => {
    const store = new ProductPrices()
    const m = new CropPrices([neoMold, domark], mold, store)
    store.change = 4.6
    expect(store.change).toBe(5)
    store.change = 40
    expect(store.change).toBe(25)
    store.change = 10
    expect(m.costs[1]).toBe(26.08) // 23.71 × 1.1 = 26.081
    expect(store.view).toBe('application') // growers know $/acre
    store.view = 'unit'
    store.enter(domark, 3)
    expect(m.costs[2]).toBe(26.08 + 15)
    expect(m.request).toEqual({ product_prices: { domark: 3 }, default_price_change: 10 })
    expect(m.summary()).toBe('2 of 2 products checked · your prices, defaults +10%')
  })

  it('unchecking a product mutes its programs in every crop', () => {
    const store = new ProductPrices()
    const m = new CropPrices([neoMold, domark], mold, store)
    const f = new CropPrices([neoFoliar], foliar, store)
    store.check([domark], false)
    expect(m.selected).toEqual({ 1: true, 2: false })
    expect(m.selection).toBe('some')
    expect(f.selection).toBe('all')
    m.checkAll(false)
    expect(f.selected).toEqual({ 7: false })
    expect(m.summary()).toBe('0 of 2 products checked · default prices · 1 needs a price')
  })

  it('reset brings back the default prices and no adjustment, and keeps the checks and view', () => {
    const store = new ProductPrices()
    const m = new CropPrices([neoMold, domark], mold, store)
    store.enter(domark, 3)
    store.priceErrors.domark = 'Not a number'
    store.change = -3
    store.check([domark], false)
    store.view = 'application'
    expect(store.changed).toBe(true)
    expect(m.issues(null)).toEqual({ errors: 1, needCost: 0 })
    store.reset()
    expect(store.changed).toBe(false)
    expect(m.changed).toBe(false)
    expect(m.costs).toEqual({ 1: 23.71, 2: null })
    expect(m.issues('Enter a cost')).toEqual({ errors: 1, needCost: 1 })
    expect(store.isChecked('domark')).toBe(false)
    expect(store.view).toBe('application')
  })
})
