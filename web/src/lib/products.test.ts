import { describe, expect, it } from 'vitest'

import {
  adjustedDefault,
  applicationCost,
  buildPriceRequest,
  checkProducts,
  clampChange,
  effectivePrice,
  enterPrice,
  formatChange,
  formatPrice,
  priceDecimals,
  fromApplication,
  ordered,
  priceIssues,
  priceLookup,
  priceSummary,
  priceUnit,
  productNote,
  quotesLabel,
  programList,
  productSelectionState,
  programCost,
  programCosts,
  programSelection,
  rateLabel,
  roundCents,
  shownPrice,
  toApplication,
  unpriced,
  type PricedProgram,
  type Product,
} from './products'

function product(over: Partial<Product> & Pick<Product, 'id' | 'name'>): Product {
  return {
    generic: null,
    active_ingredients: null,
    unit: 'fl oz',
    rate: 8,
    other_rates: [],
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

// Delaro Complete's survey price, $23.44 at 8 fl oz; Miravis Neo's, $23.71 at 13.7 fl oz
const delaro = product({
  id: 'delaro-complete',
  name: 'Delaro Complete',
  default_price: 23.44 / 8,
  default_price_basis: 'survey',
  programs: [1, 2, 3],
})
const neo = product({
  id: 'miravis-neo',
  name: 'Miravis Neo',
  rate: 16,
  default_price: 23.71 / 13.7,
  default_price_basis: 'survey',
  programs: [4],
})
const generic = product({
  id: 'azoxystrobin-propiconazole',
  name: 'Generic (azoxystrobin + propiconazole)',
  generic: 'azoxystrobin + propiconazole',
  rate: 14,
  default_price: 1,
  default_price_basis: 'survey',
  programs: [5],
})
const domark = product({ id: 'domark', name: 'Domark', rate: 5, programs: [6] })
const headsUp = product({ id: 'heads-up', name: 'Heads Up', unit: 'application', rate: 1, programs: [7] })
const products = [neo, generic, domark, delaro, headsUp]

const programs: PricedProgram[] = [
  { id: 1, name: 'Delaro Complete @ R3', parts: [{ product: 'delaro-complete', rate: 8, uses: 1 }] },
  { id: 3, name: 'Delaro Complete @ R3 fb R5', parts: [{ product: 'delaro-complete', rate: 8, uses: 2 }] },
  { id: 4, name: 'Miravis Neo @ R3', parts: [{ product: 'miravis-neo', rate: 16, uses: 1 }] },
  {
    id: 6,
    name: 'Miravis Neo @ R1 fb Domark @ R3',
    parts: [
      { product: 'miravis-neo', rate: 16, uses: 1 },
      { product: 'domark', rate: 5, uses: 1 },
    ],
  },
]

describe('roundCents: Python’s round(x, 2)', () => {
  it('rounds the exact binary value, ties to even', () => {
    expect(roundCents(0.125)).toBe(0.12) // an exact tie: to even (Math.round gives 0.13)
    expect(roundCents(0.375)).toBe(0.38)
    expect(roundCents(0.625)).toBe(0.62)
    expect(roundCents(2.675)).toBe(2.67) // 2.67499999…
    expect(roundCents(1.005)).toBe(1) // 1.00499999…
    expect(roundCents(23.44)).toBe(23.44)
    expect(roundCents(-0.125)).toBe(-0.12)
    expect(roundCents(0)).toBe(0)
    expect(roundCents(1234567.891)).toBe(1234567.89)
  })
})

describe('a program’s cost from its parts', () => {
  const priceOf = priceLookup(products, {}, 0)

  it('prices each application to the cent, then sums the uses (hand-computed)', () => {
    expect(delaro.default_price).toBeCloseTo(2.93, 12)
    expect(applicationCost(delaro.default_price!, 8)).toBe(23.44)
    expect(programCost(programs[0]!.parts, priceOf)).toBe(23.44)
    expect(programCost(programs[1]!.parts, priceOf)).toBe(46.88) // R3 fb R5: 2 × 23.44
    // 23.71 / 13.7 = 1.7306569…/fl oz; × 16 = 27.6905… → 27.69
    expect(programCost(programs[2]!.parts, priceOf)).toBe(27.69)
  })

  it('an application’s cost rounds half-up, as the API does', () => {
    expect(applicationCost(1.25, 0.5)).toBe(0.63) // half-up, as the API
    expect(applicationCost(26.385, 1)).toBe(26.39) // 26.38499… in binary: the nudge keeps the half cent
  })

  it('is null when any part has no price; the rest stay priced', () => {
    expect(programCost(programs[3]!.parts, priceOf)).toBeNull()
    expect(programCosts(programs, priceOf)).toEqual({ 1: 23.44, 3: 46.88, 4: 27.69, 6: null })
    expect(programCost(programs[3]!.parts, priceLookup(products, { domark: 2.5 }, 0))).toBe(27.69 + 12.5)
  })
})

describe('prices', () => {
  it('the user’s price wins, a cleared one is null, else the default moved by the adjustment', () => {
    expect(effectivePrice(delaro, {}, 0)).toBe(delaro.default_price)
    expect(effectivePrice(delaro, {}, 3)).toBe(delaro.default_price! * 1.03)
    expect(effectivePrice(delaro, { 'delaro-complete': 3.1 }, 3)).toBe(3.1) // taken as entered
    expect(effectivePrice(delaro, { 'delaro-complete': null }, 3)).toBeNull()
    expect(effectivePrice(domark, {}, 5)).toBeNull()
    expect(adjustedDefault(delaro, -10)).toBeCloseTo(2.637, 12)
  })

  it('keeps the adjustment to whole percents in −25 to 25', () => {
    expect(clampChange(3.4)).toBe(3)
    expect(clampChange(-30)).toBe(-25)
    expect(clampChange(26)).toBe(25)
    expect(clampChange(Number.NaN)).toBe(0)
  })

  it('converts per unit ↔ per application at the crop’s rate; per-application products are the same', () => {
    expect(toApplication(2.93, delaro)).toBeCloseTo(23.44, 12)
    expect(fromApplication(23.44, delaro)).toBeCloseTo(2.93, 12)
    expect(toApplication(12, headsUp)).toBe(12)
    expect(fromApplication(12, headsUp)).toBe(12)
  })

  it('shows prices per unit to 4 places, per application to the cent', () => {
    expect(shownPrice(neo.default_price, neo, 'unit')).toBe(1.7307)
    expect(shownPrice(2.7 / 8, delaro, 'unit')).toBe(0.3375) // Cobra's $2.70 at 8 fl oz
    expect(formatPrice(2.7 / 8, delaro, 'unit')).toBe('$0.3375/fl oz')
    expect(formatPrice(neo.default_price, neo, 'unit')).toBe('$1.7307/fl oz')
    expect(priceDecimals(delaro, 'unit')).toBe(4)
    expect(priceDecimals(delaro, 'application')).toBe(2)
    expect(priceDecimals(headsUp, 'unit')).toBe(2)
    expect(shownPrice(neo.default_price, neo, 'application')).toBe(27.69)
    expect(shownPrice(null, neo, 'unit')).toBeNull()
    expect(formatPrice(delaro.default_price, delaro, 'unit')).toBe('$2.93/fl oz')
    expect(formatPrice(delaro.default_price, delaro, 'application')).toBe('$23.44/acre')
    expect(formatPrice(12, headsUp, 'unit')).toBe('$12.00/acre')
    // a product priced per application shows its application cost (half-up) in both views
    expect(shownPrice(6.125, headsUp, 'unit')).toBe(6.13)
    expect(shownPrice(6.125, headsUp, 'application')).toBe(6.13)
    expect(formatPrice(6.125, headsUp, 'unit')).toBe('$6.13/acre')
    expect(formatPrice(null, delaro, 'unit')).toBe('')
    expect(priceUnit(delaro, 'unit')).toBe('$/fl oz')
    expect(priceUnit(headsUp, 'unit')).toBe('$/acre')
    expect(rateLabel(neo)).toBe('16 fl oz')
    expect(rateLabel(headsUp)).toBe('')
    expect(formatChange(3)).toBe('+3%')
    expect(formatChange(-5)).toBe('−5%')
    expect(formatChange(0)).toBe('0%')
  })

  it('takes a typed price per unit or per application, and keeps the default when its shown value is retyped', () => {
    expect(enterPrice({}, delaro, 3.1, 'unit', 0)).toEqual({ 'delaro-complete': 3.1 })
    expect(enterPrice({}, delaro, 24, 'application', 0)).toEqual({ 'delaro-complete': 3 })
    // the default shows as $1.7307/fl oz; retyping it keeps the full-precision default, not 1.7307
    expect(enterPrice({}, neo, 1.7307, 'unit', 0)).toEqual({})
    expect(enterPrice({}, neo, 1.73, 'unit', 0)).toEqual({ 'miravis-neo': 1.73 })
    expect(enterPrice({ 'miravis-neo': 2 }, neo, 27.69, 'application', 0)).toEqual({})
    // with the adjustment, the default's shown value is the moved one
    expect(enterPrice({}, delaro, 3.0179, 'unit', 3)).toEqual({}) // 2.93 × 1.03 = 3.0179
    expect(enterPrice({}, delaro, 2.93, 'unit', 3)).toEqual({ 'delaro-complete': 2.93 })
    // cleared: null where there was a default; nothing to keep where there wasn't
    expect(enterPrice({}, delaro, null, 'unit', 0)).toEqual({ 'delaro-complete': null })
    expect(enterPrice({ domark: 2 }, domark, null, 'unit', 0)).toEqual({})
    expect(enterPrice({}, headsUp, 12, 'application', 0)).toEqual({ 'heads-up': 12 })
    // a half-cent default priced per application: retyping its shown cost keeps it, in either view
    const halfCent = { ...headsUp, default_price: 6.125 }
    expect(enterPrice({}, halfCent, 6.13, 'unit', 0)).toEqual({})
    expect(enterPrice({}, halfCent, 6.13, 'application', 0)).toEqual({})
  })
})

describe('order and inclusion', () => {
  it('lists branded products A–Z, then generics A–Z, case ignored', () => {
    const lower = product({ id: 'a', name: 'aproach Prima' })
    const generic2 = product({ id: 'g', name: 'Generic (a)', generic: 'a' })
    expect(ordered([...products, lower, generic2]).map((p) => p.id)).toEqual([
      'a',
      'delaro-complete',
      'domark',
      'heads-up',
      'miravis-neo',
      'g',
      'azoxystrobin-propiconazole',
    ])
  })

  it('mutes every program that uses an unchecked product', () => {
    expect(programSelection(programs, {})).toEqual({ 1: true, 3: true, 4: true, 6: true })
    const checks = checkProducts({}, [domark], false)
    expect(programSelection(programs, checks)).toEqual({ 1: true, 3: true, 4: true, 6: false })
    expect(productSelectionState(products, checks)).toBe('some')
    expect(productSelectionState(products, checkProducts(checks, products, false))).toBe('none')
    expect(productSelectionState(products, checkProducts(checks, [domark], true))).toBe('all')
  })
})

describe('the cost tab', () => {
  it('summarises the crop’s products: checked, whose prices, how many need one', () => {
    expect(priceSummary(products, {}, {}, 0)).toBe(
      '5 of 5 products selected · default prices · 2 need a price',
    )
    expect(priceSummary(products, { domark: false }, {}, 3)).toBe(
      '4 of 5 products selected · default prices +3% · 2 need a price',
    )
    expect(priceSummary(products, {}, { domark: 2 }, -2)).toBe(
      '5 of 5 products selected · your prices, defaults −2% · 1 needs a price',
    )
    expect(priceSummary(products, {}, { domark: 2, 'heads-up': 9 }, 0)).toBe(
      '5 of 5 products selected · your prices',
    )
    expect(unpriced(products, {}, 0).map((p) => p.id)).toEqual(['domark', 'heads-up'])
  })

  it('counts unusable boxes and products without a price', () => {
    expect(
      priceIssues(products, {}, 0, { 'miravis-neo': null, 'delaro-complete': 'Not a number' }, null),
    ).toEqual({
      errors: 1,
      needCost: 2,
    })
    expect(priceIssues(products, { domark: 1, 'heads-up': 1 }, 0, {}, 'Enter a cost')).toEqual({
      errors: 1,
      needCost: 0,
    })
  })

  it('sends only the prices the user changed, and the adjustment when it isn’t 0', () => {
    expect(buildPriceRequest(products, {}, 0)).toEqual({ product_prices: {} })
    expect(buildPriceRequest(products, { 'delaro-complete': null, domark: 2.5, 'other-crop': 4 }, 3)).toEqual(
      { product_prices: { 'delaro-complete': null, domark: 2.5 }, default_price_change: 3 },
    )
    // a cleared price with no default changes nothing
    expect(buildPriceRequest(products, { domark: null }, 0)).toEqual({ product_prices: {} })
  })
})

describe('notes', () => {
  it('says a shared "<product> @" once in a list of programs', () => {
    expect(programList(['Delaro Complete @ R3', 'Delaro Complete @ R5', 'Delaro Complete @ R3 fb R5'])).toBe(
      'Delaro Complete @ R3, @ R5, @ R3 fb R5',
    )
    expect(programList(['Cobra @ V4/V5', 'Cobra @ V4/V5 fb Domark @ R3', 'Endura @ R3'])).toBe(
      'Cobra @ V4/V5, @ V4/V5 fb Domark @ R3, Endura @ R3',
    )
    expect(programList(['Adastrio (foliar)', 'Adastrio (foliar)'])).toBe(
      'Adastrio (foliar), Adastrio (foliar)',
    )
  })

  it('names the other rates a crop’s programs use the product at', () => {
    const xyway = product({ id: 'xyway-lfr', name: 'Xyway LFR', rate: 15.2, other_rates: [8.35, 10.5] })
    expect(productNote(xyway, [], 'unit')).toContainEqual({
      label: 'Rates',
      text: '15.2 fl oz alone; 8.35 or 10.5 fl oz in some programs, which are priced at that rate.',
    })
  })

  it('tells where a default price comes from and the programs that use the product', () => {
    const programs = [
      { id: 1, name: 'Domark @ R3' },
      { id: 2, name: 'Cobra @ V4/V5 fb Domark @ R3' },
    ]
    const priced = {
      ...product({
        id: 'x',
        name: 'X',
        default_price: 2.5,
        default_price_source: '2024–25 U.S. fungicide cost summary',
        notes: ['A water-dispersible granule.', 'The cost summary’s column says so.'],
        programs: [2, 1],
      }),
      default_price_quotes: { count: 9, low: 2.3, high: 3.875 },
    }
    expect(productNote(priced, programs, 'application')).toEqual([
      { label: 'Source', text: '2024–25 U.S. fungicide cost summary: 9 quotes, $18.40–$31.00 per acre' },
      { label: 'Programs', text: 'Cobra @ V4/V5 fb Domark @ R3, Domark @ R3' },
      { text: 'A water-dispersible granule.' },
    ])
    expect(productNote(priced, programs, 'unit')[0]?.text).toBe(
      '2024–25 U.S. fungicide cost summary: 9 quotes, $2.30–$3.875 per fl oz',
    )
    // before the API sends the quotes, the source as it is
    const legacy = product({ id: 'w', name: 'W', default_price: 2, default_price_source: 'a survey' })
    expect(productNote(legacy, programs, 'unit')).toEqual([{ label: 'Source', text: 'a survey' }])
    const none = product({
      id: 'y',
      name: 'Y',
      programs: [1],
      notes: ['No default price: not surveyed.'],
    })
    expect(productNote(none, programs, 'unit')).toEqual([
      { text: 'No default price. Enter your price to include the programs that use it.' },
      { label: 'Programs', text: 'Domark @ R3' },
    ])
  })

  it('shows one quote as one amount', () => {
    const one = { count: 1, low: 6, high: 6 }
    expect(quotesLabel(one, { unit: 'application', rate: 1 }, 'unit')).toBe('1 quote, $6.00 per acre')
  })
})
