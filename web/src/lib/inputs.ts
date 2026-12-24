import type { Disease, RoiRequest } from './api/client'
import { APPLICATION_COST, type CropSpec, type InputSpec, type ProgramSpec } from './catalog'
import type { PriceRequest } from './products'

/** Every input's default value, by input name */
export function defaultValues(spec: CropSpec): Record<string, number> {
  return Object.fromEntries(Object.entries(spec.inputs).map(([name, input]) => [name, input.default]))
}

/** The field inputs (yield, price, severity, ...) in the parameter file's order: every input but the application cost */
export function fieldInputs(spec: CropSpec): [string, InputSpec][] {
  return Object.entries(spec.inputs).filter(([name]) => name !== APPLICATION_COST)
}

/** Plain digits with an optional sign and decimal point, or thousands grouped in threes by commas */
const NUMBER = /^[-+]?(?:\d+|\d{1,3}(?:,\d{3})+)?(?:\.\d*)?$/

/**
 * What the user typed, as a number; null when blank or not a number. A comma only separates thousands: "1,250"
 * is 1250, but "0,5" and "4,50" (a decimal comma) are refused rather than read as 5 and 450
 */
export function parseNumber(text: string): number | null {
  const typed = text.trim()
  if (!NUMBER.test(typed) || !/\d/.test(typed)) return null
  const value = Number(typed.replaceAll(',', ''))
  return Number.isFinite(value) ? value : null
}

/** "an application cost", "a yield" */
function article(noun: string): 'a' | 'an' {
  return /^[aeiou]/i.test(noun) ? 'an' : 'a'
}

/** Why a value can't be used, or null when it can */
export function inputError(value: number | null, input: InputSpec): string | null {
  if (value === null) return `Enter ${article(input.label)} ${input.label.toLowerCase()}`
  if (value < input.min || value > input.max) return `Between ${input.min} and ${input.max} ${input.unit}`
  return null
}

/** Product cost per program id; null: some product of it has no price, so the program is left out */
export type Costs = Record<number, number | null>

/**
 * How a program goes on, beside its rate, when it isn't one sprayer pass: "at planting, no sprayer pass",
 * "at planting + 1 sprayer pass", "2 sprayer passes"; "" for a single pass
 */
export function passesNote(program: ProgramSpec): string {
  const n = program.applications
  const passes = n === 0 ? 'no sprayer pass' : `${n} sprayer pass${n === 1 ? '' : 'es'}`
  if (program.at_planting) return n === 0 ? `at planting, ${passes}` : `at planting + ${passes}`
  return n === 1 ? '' : passes
}

/**
 * A cost the user typed, rounded to the cent (or to `decimals` places: a price per unit), a dollar sign
 * allowed: null when blank; an error when negative or not a number
 */
export function parseCost(text: string, decimals = 2): { value: number | null; error: string | null } {
  if (text.trim() === '') return { value: null, error: null }
  const value = parseNumber(text.replace('$', ''))
  if (value === null) return { value: null, error: 'Not a number' }
  if (value < 0) return { value: null, error: 'Can’t be negative' }
  return { value: roundTo(value, decimals), error: null }
}

/** x rounded to `decimals` places, as a typed cost is (`parseCost`) */
export function roundTo(x: number, decimals: number): number {
  const scale = 10 ** decimals
  return Math.round(x * scale) / scale
}

/**
 * A cost as its box shows it: to the cent (L18): 12.5 → "12.50"; with more `decimals` (a price per unit), at
 * least to the cent and up to that many places, trailing zeros past the cent dropped: 0.3375 → "0.3375",
 * 2.93 → "2.93"; "" for none
 */
export function formatCost(value: number | null, decimals = 2): string {
  if (value === null) return ''
  const text = value.toFixed(Math.max(decimals, 2))
  return decimals > 2 ? text.replace(/(\.\d\d\d*?)0+$/, '$1') : text
}

/** Which programs the user can use (selected), by program id; the rest show muted in the results */
export type Selection = Record<number, boolean>

/** A list in two halves, the first the longer when the count is odd: the price list's two columns */
export function halves<T>(items: readonly T[]): [T[], T[]] {
  const cut = Math.ceil(items.length / 2)
  return [items.slice(0, cut), items.slice(cut)]
}

/**
 * The calculator request for these choices: every input, and the price fields (`PriceRequest`: the prices
 * the user changed for the crop's products, the default-price adjustment when it isn't 0), so the API
 * reports which prices are the user's. Products not selected send nothing: their programs are still
 * calculated, and the results show them muted, below the selected ones. With a pressure class, the request
 * names the class instead of sending the severity input's value (the API takes one or the other). With a
 * main disease chosen, the request names it, but only for a crop that offers it (the other crops' requests
 * forbid the key); no disease (not sure, mixed) sends nothing.
 */
export function buildRoiRequest(
  spec: CropSpec,
  values: Record<string, number | null>,
  prices: PriceRequest = { product_prices: {} },
  pressureClass: string | null = null,
  disease: string | null = null,
): RoiRequest {
  const inputs: Record<string, number> = {}
  for (const name of Object.keys(spec.inputs)) {
    if (pressureClass !== null && name === spec.severity_input) continue
    const value = values[name]
    if (value != null) inputs[name] = value
  }
  const request: RoiRequest = { inputs, product_prices: { ...prices.product_prices } }
  if (prices.default_price_change !== undefined) request.default_price_change = prices.default_price_change
  if (pressureClass !== null) request.pressure_class = pressureClass
  const named = findDisease(spec, disease)
  if (named) request.disease = named.id
  return request
}

/** The crop's disease with this id; null for none, an unknown id, or a crop without diseases */
export function findDisease(spec: CropSpec, id: string | null | undefined): Disease | null {
  if (!id) return null
  return spec.diseases?.find((d) => d.id === id) ?? null
}

/** The preset a value matches, by name; null for a custom value */
export function presetName(value: number | null | undefined, input: InputSpec): string | null {
  if (value == null) return null
  return Object.entries(input.presets ?? {}).find(([, v]) => v === value)?.[0] ?? null
}

/** A preset's button label: "Low (1%)", "High (30 RFQ)" */
export function presetLabel(name: string, value: number, unit: string): string {
  return `${name} (${value}${unit === '%' ? '%' : ` ${unit}`})`
}

/** The main-disease choice's value for not sure or mixed (the trials' mix of diseases): sends no disease */
export const MIXED = ''

/** The main-disease choices, "Not sure / mixed" first; empty for a crop without diseases */
export function diseaseOptions(spec: CropSpec): { value: string; label: string }[] {
  const diseases = spec.diseases ?? []
  if (diseases.length === 0) return []
  return [
    { value: MIXED, label: 'Not sure / mixed' },
    ...diseases.map((d) => ({ value: d.id, label: d.name })),
  ]
}

/** What naming the main disease does, in plain words, for the choice's help */
export const DISEASE_HELP =
  'Pick the disease you expect to do the most damage. Each program’s control of that disease, from the ' +
  'trials, is used in place of its control of the mix of diseases its trials had, and disease pressure means ' +
  'that disease’s severity. Not sure, or more than one disease: leave it on Not sure / mixed.'

/** The line under the choice: what the disease pressure now means; null for not sure or mixed */
export function diseaseHint(spec: CropSpec, id: string | null): string | null {
  const d = findDisease(spec, id)
  return d ? `Disease pressure below is ${d.name.toLowerCase()} severity.` : null
}

/** What needs the user's attention on an inputs tab: unusable entries, and products still needing a price */
export interface TabIssues {
  errors: number
  needCost: number
}

/**
 * The marker on a tab's label, so what's on a hidden tab can't be missed: errors first (they stop the
 * results updating), then products needing a price; null when nothing needs attention. `text` is for screen
 * readers, beside the visible count.
 */
export function tabMarker(issues: TabIssues): { count: number; tone: 'error' | 'note'; text: string } | null {
  const { errors, needCost } = issues
  if (errors) return { count: errors, tone: 'error', text: `${errors} to fix` }
  if (needCost)
    return { count: needCost, tone: 'note', text: `${needCost} need${needCost === 1 ? 's' : ''} a price` }
  return null
}
