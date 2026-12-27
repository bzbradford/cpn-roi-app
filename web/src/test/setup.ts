import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/svelte'
import { afterEach } from 'vitest'

import { resetProductPrices } from '@/lib/product-prices.svelte'

afterEach(() => cleanup())
// what a visit keeps (lib/saved.ts)
afterEach(() => sessionStorage.clear())

// jsdom has no matchMedia: answer "doesn't match" (a narrow screen)
globalThis.matchMedia ??= ((query: string) => ({
  matches: false,
  media: query,
  onchange: null,
  addListener: () => {},
  removeListener: () => {},
  addEventListener: () => {},
  removeEventListener: () => {},
  dispatchEvent: () => false,
})) as typeof matchMedia

// the product prices every crop tab shares outlive a panel: start each test afresh
afterEach(() => resetProductPrices())
