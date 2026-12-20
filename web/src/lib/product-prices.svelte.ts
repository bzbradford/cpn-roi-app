/**
 * The product prices the user edits, shared by every crop tab (D41): one entry per product id, so a price
 * entered on one crop's tab reaches the programs of every crop that uses the product. Logic lives in
 * products.ts; this is the glue.
 */
import type { Costs, Selection, TabIssues } from './inputs'
import {
  buildPriceRequest,
  checkProducts,
  clampChange,
  effectivePrice,
  enterPrice,
  missingPrices,
  ordered,
  priceIssues,
  priceLookup,
  priceSummary,
  productChecked,
  productSelectionState,
  programCosts,
  programSelection,
  shownPrice,
  type PriceRequest,
  type PriceView,
  type PricedProgram,
  type Product,
  type ProductChecks,
  type UserPrices,
} from './products'

/** The prices, checks, view and adjustment every crop shares */
export class ProductPrices {
  /** The user's prices, $/unit, by product id; no entry: the (adjusted) default; null: cleared */
  prices: UserPrices = $state({})
  /** Which products the user has, by id; no entry: checked */
  checks: ProductChecks = $state({})
  /** Why a typed price can't be used, by product id; the last usable price stays in `prices` */
  priceErrors: Record<string, string | null> = $state({})
  /** Whether the boxes show and take prices per unit or per application */
  view: PriceView = $state('application')
  /** The default-price adjustment, percent (−10 to 10, whole) */
  #change = $state(0)

  get change(): number {
    return this.#change
  }

  set change(value: number) {
    this.#change = clampChange(value)
  }

  /** The price used for a product, $/unit */
  priceOf(product: Product): number | null {
    return effectivePrice(product, this.prices, this.change)
  }

  /** What a product's box shows in the current view, to the cent */
  shown(product: Product): number | null {
    return shownPrice(this.priceOf(product), product, this.view)
  }

  /** A price typed into a product's box in the current view (to the cent; null when cleared) */
  enter(product: Product, typed: number | null) {
    this.prices = enterPrice(this.prices, product, typed, this.view, this.change)
  }

  isChecked(id: string): boolean {
    return productChecked(id, this.checks)
  }

  /** Check or uncheck these products (one, or a crop's select-all) */
  check(products: readonly Pick<Product, 'id'>[], on: boolean) {
    this.checks = checkProducts(this.checks, products, on)
  }

  /** True when any price is the user's, the adjustment isn't 0, or a typed price is unusable */
  get changed(): boolean {
    return (
      Object.keys(this.prices).length > 0 ||
      this.change !== 0 ||
      Object.values(this.priceErrors).some((e) => e != null)
    )
  }

  /** Prices back to the defaults and the adjustment to 0; the checks and the view stay */
  reset() {
    this.prices = {}
    this.priceErrors = {}
    this.change = 0
  }
}

// the one instance the crop tabs share; made on first use, so tests can start afresh
let shared: ProductPrices | undefined

export function productPrices(): ProductPrices {
  shared ??= new ProductPrices()
  return shared
}

/** Forget the shared prices (tests: they outlive a panel) */
export function resetProductPrices() {
  shared = undefined
}

/** One crop's view of the shared prices: its products, in order, and what follows from them */
export class CropPrices {
  readonly store: ProductPrices
  /** The crop's products, branded A–Z then generics A–Z */
  readonly products: Product[]
  readonly programs: readonly PricedProgram[]
  /** Each program's product cost by id; null: some product has no price */
  readonly costs: Costs
  /** Each program checked (all its products are) or not, by id */
  readonly selected: Selection
  /** Whether every product of the crop is checked, none or some */
  readonly selection: 'all' | 'none' | 'some'
  /** The programs without a cost, and the products that cause it */
  readonly missing: { program: number; products: string[] }[]
  /** True when any of the crop's prices is the user's, the adjustment isn't 0, or a typed price is unusable */
  readonly changed: boolean
  /** The request's price fields */
  readonly request: PriceRequest

  constructor(products: readonly Product[], programs: readonly PricedProgram[], store = productPrices()) {
    this.store = store
    this.products = ordered(products)
    this.programs = programs
    const priceOf = $derived(priceLookup(this.products, store.prices, store.change))
    this.costs = $derived(programCosts(programs, priceOf))
    this.selected = $derived(programSelection(programs, store.checks))
    this.selection = $derived(productSelectionState(this.products, store.checks))
    this.missing = $derived(missingPrices(programs, priceOf))
    this.changed = $derived(
      store.change !== 0 ||
        this.products.some((p) => Object.hasOwn(store.prices, p.id) || store.priceErrors[p.id] != null),
    )
    this.request = $derived(buildPriceRequest(this.products, store.prices, store.change))
  }

  /** Check or uncheck every product of the crop */
  checkAll(on: boolean) {
    this.store.check(this.products, on)
  }

  /** The cost tab's summary line */
  summary(): string {
    return priceSummary(this.products, this.store.checks, this.store.prices, this.store.change)
  }

  /** The cost tab's issues, with the application cost's error */
  issues(applicationError: string | null): TabIssues {
    return priceIssues(
      this.products,
      this.store.prices,
      this.store.change,
      this.store.priceErrors,
      applicationError,
    )
  }
}
