import { describe, expect, it } from 'vitest'

import foliarPriced from '../test/fixtures/soybean-foliar-priced-roi.json'
import foliar from '../test/fixtures/soybean-foliar-spec.json'
import moldPriced from '../test/fixtures/soybean-priced-roi.json'
import mold from '../test/fixtures/soybean-spec.json'
import type { RoiResponse } from './api/client'
import type { CropSpec } from './catalog'
import {
  applicationCost,
  buildPriceRequest,
  effectivePrice,
  priceLookup,
  programCost,
  type UserPrices,
} from './products'

// The API's responses to a white mold and a soybean foliar request at prices off the defaults (bin/types): one
// typed per application (÷ its rate, so full precision), one per unit (soybean foliar's: per application), one
// cleared, the rest the defaults moved by −7%. The web's pricing must give the same cents from the same request
// and spec (one rule, two languages)
describe.each([
  { crop: 'white mold', spec: mold as CropSpec, priced: moldPriced },
  { crop: 'soybean foliar', spec: foliar as CropSpec, priced: foliarPriced },
])('pricing parity with the API at non-default prices: $crop', ({ spec, priced }) => {
  const request = priced.request as { product_prices: UserPrices; default_price_change: number }
  const response = priced.response as RoiResponse
  const user = request.product_prices
  const change = request.default_price_change

  it('the request is what the web would send for these prices', () => {
    expect(buildPriceRequest(spec.products, user, change)).toEqual(request)
  })

  it('each product’s price and application cost', () => {
    expect(response.prices).toHaveLength(spec.products.length)
    for (const x of response.prices) {
      const product = spec.products.find((p) => p.id === x.product)!
      const price = effectivePrice(product, user, change)
      expect(price, x.product).toBe(x.price)
      expect(price === null ? null : applicationCost(price, product.rate), x.product).toBe(x.application_cost)
    }
  })

  it('each result’s product cost and each part’s application cost; the programs left out have no cost', () => {
    const priceOf = priceLookup(spec.products, user, change)
    expect(response.results.length).toBeGreaterThan(0)
    expect(response.results.some((r) => r.parts.some((part) => part.uses > 1))).toBe(true)
    for (const r of response.results) {
      for (const part of r.parts)
        expect(applicationCost(priceOf(part.product)!, part.rate), `${r.program}: ${part.product}`).toBe(
          part.application_cost,
        )
      const program = spec.programs.find((p) => p.id === r.program_id)!
      expect(programCost(program.parts, priceOf), r.program).toBe(r.product_cost)
    }
    expect(response.left_out.length).toBeGreaterThan(0)
    for (const x of response.left_out) {
      const program = spec.programs.find((p) => p.id === x.program_id)!
      expect(programCost(program.parts, priceOf), x.program).toBeNull()
    }
  })
})
