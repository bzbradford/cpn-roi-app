/**
 * The results as CSV, one row per program. Each row also carries the inputs (and the pressure class, when
 * one set the severity; the main disease by id, when one was named, blank for the trials' mix) and the
 * parameter version that produced it, the result's caveats, and its products with the prices used (and the
 * default-price adjustment and the catalog's version), so a downloaded file explains itself. The chance to
 * break even stays as the API gives it (4 decimals), not as a percent.
 */
import type { PartCost, ProgramResult, RoiResponse } from './api/client'
import { notLabeledHeading } from './compare'
import { isNotLabeled } from './flags'
import { PAY_LABELS } from './paying'
import { APPLICATION } from './products'

/**
 * A program's products with the prices used: "Delaro Complete: 2 × 8 fl oz at $2.9300/fl oz (default)",
 * "Heads Up: $6.00/application (yours)"; a part without a price says so
 */
export function partsText(parts: readonly PartCost[]): string {
  return parts
    .map((p) => {
      if (p.price === null) return `${p.name}: no price`
      const uses = p.uses === 1 ? '' : `${p.uses} × `
      const source = p.price_source === 'user' ? 'yours' : 'default'
      const price =
        p.unit === APPLICATION
          ? `${uses}$${p.price.toFixed(2)}/application`
          : `${uses}${p.rate} ${p.unit} at $${p.price.toFixed(4)}/${p.unit}`
      return `${p.name}: ${price} (${source})`
    })
    .join('; ')
}

/** A CSV field: quoted when it holds a comma, quote or line break */
export function csvField(value: string | number | null): string {
  if (value === null) return ''
  const text = String(value)
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text
}

/** `rows`: the results in display order (default the API's); `muted`: ids of the programs not selected */
export function resultsCsv(
  result: RoiResponse,
  rows: ProgramResult[] = result.results,
  muted: ReadonlySet<number> = new Set(),
): string {
  const units = result.yield_units
  const level = Math.round(result.level * 100)
  const inner = Math.round(result.inner_level * 100)
  const inputNames = Object.keys(result.inputs)
  const header = [
    'program',
    'selected',
    'group',
    'rate',
    'applications',
    'product_cost_usd_per_acre',
    'cost_source',
    'products',
    'application_cost_usd_per_acre',
    'total_cost_usd_per_acre',
    `yield_preserved_${units}`,
    `yield_preserved_low_${level}`,
    `yield_preserved_high_${level}`,
    'expected_net_benefit_usd_per_acre',
    `net_benefit_low_${level}`,
    `net_benefit_high_${level}`,
    `net_benefit_low_${inner}`,
    `net_benefit_high_${inner}`,
    'breakeven_cost_usd_per_acre',
    'breakeven_probability',
    'trials',
    'caveats',
    'crop',
    ...inputNames.map((n) => `input_${n}`),
    'pressure_class',
    'disease',
    'probability_basis',
    'default_price_change_percent',
    'products_version',
    'parameters_version',
  ]
  const lines = rows.map((r) => [
    r.program,
    muted.has(r.program_id) ? 'no' : 'yes',
    // the section it is under in the table; a program not selected keeps its group
    isNotLabeled(r) ? notLabeledHeading(result.disease) : PAY_LABELS[r.pay_group],
    r.rate,
    r.applications,
    r.product_cost,
    r.cost_source,
    r.product_cost_from === 'override' ? 'your cost for the program' : partsText(r.parts),
    r.application_cost,
    r.total_cost,
    r.yield_benefit,
    r.yield_benefit_low,
    r.yield_benefit_high,
    r.net_benefit,
    r.net_benefit_low,
    r.net_benefit_high,
    r.net_benefit_inner_low,
    r.net_benefit_inner_high,
    r.breakeven_cost,
    r.breakeven_probability,
    r.trials,
    r.flags.map((f) => f.message).join(' ') || null,
    result.crop,
    ...inputNames.map((n) => result.inputs[n] ?? null),
    result.pressure_class?.id ?? null,
    result.disease?.id ?? null,
    result.probability_basis,
    result.default_price_change,
    result.products_version,
    result.parameters_version,
  ])
  // the mark at the start tells Excel the file is UTF-8 ("×", "–"); other readers skip it
  return '\uFEFF' + [header, ...lines].map((row) => row.map(csvField).join(',')).join('\r\n') + '\r\n'
}

/** A file name for the download: cpn-roi-corn-2026-12-08.csv */
export function csvFileName(crop: string, date = new Date()): string {
  const day = [date.getFullYear(), date.getMonth() + 1, date.getDate()].map((n) => String(n).padStart(2, '0'))
  return `cpn-roi-${crop}-${day.join('-')}.csv`
}
