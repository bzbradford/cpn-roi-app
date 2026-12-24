/**
 * Product prices (D40, D41): one price per product per unit ($/fl oz, $/oz), shared by every crop, and the
 * one rule that turns prices into a program's product cost. A program names its parts (a product, the rate
 * it was applied at in that crop's trials, and how many times); its product cost is Σ uses × one
 * application's cost, each application (price × rate) to the cent, half-up (L18), the sum then to the cent;
 * null when any part has no price. This is the API's `products.program_cost`, float for float, so the web's
 * numbers match the API's.
 *
 * A price the user entered is used as entered; a default price is moved by the default-price adjustment
 * (−25% to +25%). Prices are kept per unit at full precision; the cost tab shows them per unit (to 4 places:
 * catalog prices per unit have fractions of a cent) or per application (price × this crop's rate, that of the
 * product alone; a program is priced at its own rate, D48), to the cent,
 * and a price typed per application is stored as price ÷ rate.
 * Products with the unit "application" (no per-acre rate: a seed treatment, a rate per 100 gal of spray)
 * are priced per application, rate 1, so the two views agree.
 *
 * Unchecking a product mutes every program that uses it; a program counts as checked only when all its
 * products are. Muted programs are still calculated: the results show them grayed out below the rest
 * (`compare.arrange` with `programSelection`'s Selection).
 */
import type { components } from './api/schema'
import { formatDollars, formatNumber } from './format'
import { formatCost, roundTo, type Costs, type Selection, type TabIssues } from './inputs'
import type { TipLine } from './tip'

type Schemas = components['schemas']

/** A product as a crop's spec lists it: the catalog's fields, with the rate it's applied at in this crop */
export type Product = Schemas['CropProductOut']

/** One product of a program, as pricing needs it: the product's id, its rate per application (in the
 * product's unit), its uses */
export type Part = Pick<Schemas['PartOut'], 'product' | 'rate' | 'uses'>

/** What pricing needs of a program */
export interface PricedProgram {
  id: number
  name: string
  parts: readonly Part[]
}

/** The unit of a product priced per application ($/acre) */
export const APPLICATION = 'application'

/** The default-price adjustment's range and step, in percent */
export const PRICE_CHANGE = { min: -25, max: 25, step: 1 } as const

/** How the cost tab shows and takes prices: per unit of product, or per application (per acre) */
export type PriceView = 'unit' | 'application'

/**
 * The user's prices, $/unit, by product id: only the products the user entered. A null entry is a price the
 * user cleared (the product has no price); no entry means the (adjusted) default
 */
export type UserPrices = Record<string, number | null>

/** Which products the user has, by id; a product without an entry is checked */
export type ProductChecks = Record<string, boolean>

// --- arithmetic ---------------------------------------------------------------------------------------------

/** x as m × 2^e exactly (m an integer) */
function binary(x: number): [bigint, bigint] {
  const view = new DataView(new ArrayBuffer(8))
  view.setFloat64(0, x)
  const bits = view.getBigUint64(0)
  const sign = bits >> 63n ? -1n : 1n
  const exp = Number((bits >> 52n) & 0x7ffn)
  const frac = bits & 0xfffffffffffffn
  if (exp === 0) return [sign * frac, -1074n] // subnormal (and zero)
  return [sign * (frac | (1n << 52n)), BigInt(exp - 1075)]
}

/** The sign of x − n/d, exactly (d > 0) */
function compareExact(x: number, n: bigint, d: bigint): number {
  const [m, e] = binary(x)
  const left = e >= 0n ? m * d * (1n << e) : m * d
  const right = e >= 0n ? n : n * (1n << -e)
  return left === right ? 0 : left > right ? 1 : -1
}

/**
 * x rounded to the cent as Python's round(x, 2) does it: on x's exact binary value, ties to even (0.125 →
 * 0.12). Math.round(x * 100) / 100 differs at ties and where x * 100 itself rounds across a half cent
 */
export function roundCents(x: number): number {
  if (!Number.isFinite(x)) return x
  let k = BigInt(Math.floor(x * 100))
  while (compareExact(x, k, 100n) < 0) k -= 1n
  while (compareExact(x, k + 1n, 100n) >= 0) k += 1n
  // now k/100 ≤ x < (k + 1)/100
  const half = compareExact(x, 2n * k + 1n, 200n)
  if (half > 0 || (half === 0 && k % 2n !== 0n)) k += 1n
  return Number(k) / 100
}

/**
 * One application's cost, $/acre, to the cent (L18), half-up: the API's `products.application_cost`, the same
 * expression in the same order, so the same doubles give the same cents. The nudge (a millionth of a cent)
 * absorbs representation error: a survey's $26.385 median (26.38499…) is $26.39
 */
export function applicationCost(price: number, rate: number): number {
  return Math.floor(price * rate * 100 + 0.5 + 1e-6) / 100
}

/** A program's product cost, $/acre: Σ uses × one application's cost; null when any part has no price */
export function programCost(parts: readonly Part[], priceOf: (id: string) => number | null): number | null {
  let total = 0
  for (const part of parts) {
    const price = priceOf(part.product)
    if (price === null) return null
    total += part.uses * applicationCost(price, part.rate)
  }
  return roundCents(total)
}

/** Each program's product cost by id (null: some product has no price), the shape CropState's `costs` has */
export function programCosts(
  programs: readonly PricedProgram[],
  priceOf: (id: string) => number | null,
): Costs {
  return Object.fromEntries(programs.map((p) => [p.id, programCost(p.parts, priceOf)]))
}

// --- prices -------------------------------------------------------------------------------------------------

/** An adjustment as the slider can take it: a whole percent in −25 to 25 (0 for a non-number) */
export function clampChange(change: number): number {
  if (!Number.isFinite(change)) return 0
  return Math.min(PRICE_CHANGE.max, Math.max(PRICE_CHANGE.min, Math.round(change)))
}

/** A default price moved by the adjustment (percent); null stays null. The API's `default_prices`, float for float */
export function adjustedDefault(product: Pick<Product, 'default_price'>, change: number): number | null {
  return product.default_price === null ? null : product.default_price * (1 + change / 100)
}

/** The price used, $/unit: the user's if entered (null when cleared), else the adjusted default, else null */
export function effectivePrice(product: Product, user: UserPrices, change: number): number | null {
  return Object.hasOwn(user, product.id) ? (user[product.id] ?? null) : adjustedDefault(product, change)
}

/** A price lookup by product id over a crop's products (an id it doesn't list has no price) */
export function priceLookup(
  products: readonly Product[],
  user: UserPrices,
  change: number,
): (id: string) => number | null {
  const byId = new Map(products.map((p) => [p.id, p]))
  return (id) => {
    const product = byId.get(id)
    return product ? effectivePrice(product, user, change) : null
  }
}

/** Whether a product is priced per application (no per-acre rate): the same in either view */
export function perApplication(product: Pick<Product, 'unit'>): boolean {
  return product.unit === APPLICATION
}

/** A price per unit as one application at this crop's rate, $/acre, full precision */
export function toApplication(price: number, product: Pick<Product, 'unit' | 'rate'>): number {
  return perApplication(product) ? price : price * product.rate
}

/** A price per application at this crop's rate as a price per unit, full precision */
export function fromApplication(price: number, product: Pick<Product, 'unit' | 'rate'>): number {
  return perApplication(product) ? price : price / product.rate
}

/** Places a price per unit shows and takes: catalog prices have fractions of a cent ($0.3375/fl oz) */
export const UNIT_DECIMALS = 4

/**
 * The places a product's box shows and takes in a view: to the cent per application (L18, costs per acre)
 * and for a product priced per application; `UNIT_DECIMALS` per unit
 */
export function priceDecimals(product: Pick<Product, 'unit'>, view: PriceView): number {
  return view === 'application' || perApplication(product) ? 2 : UNIT_DECIMALS
}

/**
 * A price as the box shows it in a view: per application, one application's cost (the amount a program is
 * charged per use), to the cent; per unit, the price to `UNIT_DECIMALS` places. A product priced per
 * application shows its application cost in both views. Null stays null
 */
export function shownPrice(price: number | null, product: Product, view: PriceView): number | null {
  if (price === null) return null
  if (perApplication(product)) return applicationCost(price, 1)
  return view === 'application' ? applicationCost(price, product.rate) : roundTo(price, UNIT_DECIMALS)
}

/**
 * The user's prices after typing `typed` (at the view's places, `priceDecimals`) into a product's box in a
 * view. Typing what the box shows for the default (adjusted) keeps the default, at full precision and still
 * moved by the adjustment; clearing a product without a default keeps it as it is; anything else is the
 * user's price, per unit
 */
export function enterPrice(
  user: UserPrices,
  product: Product,
  typed: number | null,
  view: PriceView,
  change: number,
): UserPrices {
  const rest = Object.fromEntries(Object.entries(user).filter(([id]) => id !== product.id))
  const fallback = adjustedDefault(product, change)
  if (typed === shownPrice(fallback, product, view)) return rest
  if (typed === null) return { ...rest, [product.id]: null }
  return { ...rest, [product.id]: view === 'application' ? fromApplication(typed, product) : typed }
}

/** Whether the price used is the user's (entered or cleared) rather than the default */
export function priceEdited(product: Pick<Product, 'id'>, user: UserPrices): boolean {
  return Object.hasOwn(user, product.id)
}

/** "fl oz" → "$/fl oz"; a product priced per application → "$/acre": the unit a box takes in a view */
export function priceUnit(product: Pick<Product, 'unit'>, view: PriceView): string {
  return view === 'application' || perApplication(product) ? '$/acre' : `$/${product.unit}`
}

/** A price in a view with its unit, as the box shows it: "$2.93/fl oz", "$0.3375/fl oz", "$23.44/acre"; "" for none */
export function formatPrice(price: number | null, product: Product, view: PriceView): string {
  const shown = shownPrice(price, product, view)
  if (shown === null) return ''
  return `${dollarsTo(shown, priceDecimals(product, view))}/${priceUnit(product, view).slice(2)}`
}

/** "$1,234.50" to the cent; with more places, as a price box shows it: "$0.3375" */
function dollarsTo(x: number, decimals: number): string {
  return decimals > 2 ? `$${formatCost(x, decimals)}` : formatDollars(x)
}

/** A product's rate in this crop: "8 fl oz", "13.7 fl oz"; "" for a product priced per application */
export function rateLabel(product: Pick<Product, 'unit' | 'rate'>): string {
  return perApplication(product) ? '' : `${formatNumber(product.rate)} ${product.unit}`
}

/** "8.35", "8.35 or 10.5" */
function listRates(rates: readonly number[]): string {
  return rates.map((r) => formatNumber(r)).join(' or ')
}

/** "+3%", "−5%" (a true minus sign), "0%" */
export function formatChange(change: number): string {
  return change > 0 ? `+${change}%` : change < 0 ? `−${-change}%` : '0%'
}

// --- notes -------------------------------------------------------------------------------------------------

/**
 * Program names with a shared "<product> @" said once: "Delaro Complete @ R3, @ R5, @ R3 fb R5"; a name
 * without " @ " stays whole
 */
export function programList(names: readonly string[]): string {
  let previous: string | null = null
  return names
    .map((name) => {
      const at = name.indexOf(' @ ')
      const head = at >= 0 ? name.slice(0, at) : null
      const shown = head !== null && head === previous ? name.slice(at + 1) : name
      previous = head
      return shown
    })
    .join(', ')
}

/** The quotes behind a default price: how many, and the lowest and highest, in $ per the product's unit */
export type PriceQuotes = NonNullable<Product['default_price_quotes']>

/** What a product's note needs; `default_price_source` is the short, grower-facing name of the default's source */
export type NoteProduct = Pick<
  Product,
  | 'default_price'
  | 'default_price_source'
  | 'default_price_quotes'
  | 'notes'
  | 'programs'
  | 'unit'
  | 'rate'
  | 'other_rates'
>

/** Notes longer than this stay out of the tooltip (the rest are about the data, not for growers) */
const NOTE_MAX = 100

/**
 * Whether a product note is for the tooltip: short, and about the product, not about where its price came
 * from (the cost summary, a workbook, the legacy calculator, a survey column: the source line says that)
 */
function growerNote(note: string): boolean {
  return (
    note.length <= NOTE_MAX &&
    !note.startsWith('No default price') &&
    !/cost summary|workbook|legacy|column|\(D\d+\)/i.test(note)
  )
}

/**
 * The quotes behind a default in the view's unit: "9 quotes, $18.40–$31.00 per acre" (per application: ×
 * this crop's rate) or "… per fl oz"; one quote, or all alike, one amount
 */
export function quotesLabel(
  quotes: PriceQuotes,
  product: Pick<Product, 'unit' | 'rate'>,
  view: PriceView,
): string {
  const asApplication = view === 'application' || perApplication(product)
  const shown = (x: number) =>
    asApplication
      ? formatDollars(applicationCost(x, perApplication(product) ? 1 : product.rate))
      : dollarsTo(roundTo(x, UNIT_DECIMALS), UNIT_DECIMALS)
  const low = shown(quotes.low)
  const high = shown(quotes.high)
  const range = low === high ? low : `${low}–${high}`
  const unit = asApplication ? 'acre' : product.unit
  return `${quotes.count} quote${quotes.count === 1 ? '' : 's'}, ${range} per ${unit}`
}

/**
 * A product's note in the price list, a line each: where its default price comes from, with the range of
 * quotes in the view's unit when known (or that it has none, and what to do); the crop's programs that use
 * it; its short notes for growers. Not the survey's column or sheet, nor the per-unit arithmetic: the page
 * shows the price
 */
export function productNote(
  product: NoteProduct,
  programs: readonly Pick<PricedProgram, 'id' | 'name'>[],
  view: PriceView,
): TipLine[] {
  const lines: TipLine[] = []
  if (product.default_price === null) {
    lines.push({ text: 'No default price. Enter your price to include the programs that use it.' })
  } else {
    const source = product.default_price_source ?? 'not recorded'
    const quotes = product.default_price_quotes
    lines.push({
      label: 'Source',
      text: quotes ? `${source}: ${quotesLabel(quotes, product, view)}` : source,
    })
  }
  const byId = new Map(programs.map((p) => [p.id, p.name]))
  const names = product.programs.flatMap((id) => byId.get(id) ?? [])
  if (names.length) lines.push({ label: 'Programs', text: programList(names) })
  if (product.other_rates.length)
    lines.push({
      label: 'Rates',
      text: `${rateLabel(product)} alone; ${listRates(product.other_rates)} ${product.unit} in some programs, which are priced at that rate.`,
    })
  for (const note of product.notes ?? []) if (growerNote(note)) lines.push({ text: note })
  return lines
}

// --- order and inclusion ------------------------------------------------------------------------------------

/** Branded products A–Z, then generics A–Z, case ignored (D40; the API's `products.ordered`) */
export function ordered<T extends Pick<Product, 'name' | 'generic'>>(products: readonly T[]): T[] {
  const key = (p: T) => p.name.toLowerCase()
  return [...products].sort((a, b) => {
    const ga = a.generic !== null
    const gb = b.generic !== null
    if (ga !== gb) return ga ? 1 : -1
    const ka = key(a)
    const kb = key(b)
    return ka < kb ? -1 : ka > kb ? 1 : 0
  })
}

/** Whether a product is checked (a product without an entry is) */
export function productChecked(id: string, checks: ProductChecks): boolean {
  return checks[id] !== false
}

/** Whether a program counts as checked: all its products are */
export function programChecked(program: Pick<PricedProgram, 'parts'>, checks: ProductChecks): boolean {
  return program.parts.every((part) => productChecked(part.product, checks))
}

/** Every program checked or not, by id: the Selection the results arrange by (`compare.arrange`) */
export function programSelection(programs: readonly PricedProgram[], checks: ProductChecks): Selection {
  return Object.fromEntries(programs.map((p) => [p.id, programChecked(p, checks)]))
}

/** For a select-all box over a crop's products: every one checked, none, or some (its mixed state) */
export function productSelectionState(
  products: readonly Pick<Product, 'id'>[],
  checks: ProductChecks,
): 'all' | 'none' | 'some' {
  const n = products.filter((p) => productChecked(p.id, checks)).length
  return n === products.length ? 'all' : n === 0 ? 'none' : 'some'
}

/** The checks with these products set on or off (the others as they were) */
export function checkProducts(
  checks: ProductChecks,
  products: readonly Pick<Product, 'id'>[],
  on: boolean,
): ProductChecks {
  return { ...checks, ...Object.fromEntries(products.map((p) => [p.id, on])) }
}

/** The products without a price, among these, in their order */
export function unpriced<T extends Product>(products: readonly T[], user: UserPrices, change: number): T[] {
  return products.filter((p) => effectivePrice(p, user, change) === null)
}

// --- the cost tab ---------------------------------------------------------------------------------------------

/**
 * The cost tab's issues: price boxes and the application cost that can't be used, and the crop's products
 * without a price (checked or not: unchecking, not clearing, is how to set a product aside). `needCost`
 * counts products here, not programs
 */
export function priceIssues(
  products: readonly Product[],
  user: UserPrices,
  change: number,
  priceErrors: Record<string, string | null>,
  applicationError: string | null,
): TabIssues {
  return {
    errors: products.filter((p) => priceErrors[p.id] != null).length + (applicationError ? 1 : 0),
    needCost: unpriced(products, user, change).length,
  }
}

/**
 * The line under the product prices heading, for one crop: its products checked, whose prices (default,
 * the defaults moved, the user's), and how many need a price. "17 of 19 products selected · default prices
 * +3% · 5 need a price"
 */
export function priceSummary(
  products: readonly Product[],
  checks: ProductChecks,
  user: UserPrices,
  change: number,
): string {
  const checked = products.filter((p) => productChecked(p.id, checks)).length
  const edited = products.some((p) => priceEdited(p, user))
  const defaulted = products.some((p) => !priceEdited(p, user) && p.default_price !== null)
  const moved = change !== 0 && defaulted ? ` ${formatChange(change)}` : ''
  const prices = edited ? `your prices${moved ? `, defaults${moved}` : ''}` : `default prices${moved}`
  const need = unpriced(products, user, change).length
  return [
    `${checked} of ${products.length} product${products.length === 1 ? '' : 's'} selected`,
    prices,
    need ? `${need} need${need === 1 ? 's' : ''} a price` : '',
  ]
    .filter(Boolean)
    .join(' · ')
}

/** The request's price fields (D41) */
export interface PriceRequest {
  /** $/unit by product id, only for the products the user entered or cleared (null: no price) */
  product_prices: Record<string, number | null>
  /** The default-price adjustment, percent; only when not 0 */
  default_price_change?: number
}

/**
 * The calculator request's price fields for a crop: the user's prices for this crop's products only (so the
 * API reports which prices are the user's, and a crop's request names only its own products), null for a
 * cleared price that had a default; the adjustment when it isn't 0. Like the per-program costs before them,
 * unchecked products send nothing: their programs are still calculated, and the results show them muted
 */
export function buildPriceRequest(
  products: readonly Product[],
  user: UserPrices,
  change: number,
): PriceRequest {
  const prices: Record<string, number | null> = {}
  for (const p of products) {
    if (!priceEdited(p, user)) continue
    const price = user[p.id] ?? null
    if (price === null && p.default_price === null) continue // no default, none entered: nothing changed
    prices[p.id] = price
  }
  const request: PriceRequest = { product_prices: prices }
  if (change !== 0) request.default_price_change = change
  return request
}
