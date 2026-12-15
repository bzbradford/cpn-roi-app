/**
 * The results as CSV, one row per program. Each row also carries the inputs (and the pressure class, when
 * one set the severity; the main disease by id, when one was named, blank for the trials' mix) and the
 * parameter version that produced it, and the result's caveats, so a downloaded file explains itself. The
 * chance to break even stays as the API gives it (4 decimals), not as a percent.
 */
import type { ProgramResult, RoiResponse } from './api/client'

/** A CSV field: quoted when it holds a comma, quote or line break */
export function csvField(value: string | number | null): string {
  if (value === null) return ''
  const text = String(value)
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text
}

/** `rows`: the results in display order (default as ranked); `muted`: ids of unchecked programs */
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
    'checked',
    'rate',
    'applications',
    'product_cost_usd_per_acre',
    'cost_source',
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
    'parameters_version',
  ]
  const lines = rows.map((r) => [
    r.program,
    muted.has(r.program_id) ? 'no' : 'yes',
    r.rate,
    r.applications,
    r.product_cost,
    r.cost_source,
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
    result.parameters_version,
  ])
  return [header, ...lines].map((row) => row.map(csvField).join(',')).join('\r\n') + '\r\n'
}

/** A file name for the download: cpn-roi-corn-2026-12-08.csv */
export function csvFileName(crop: string, date = new Date()): string {
  const day = [date.getFullYear(), date.getMonth() + 1, date.getDate()].map((n) => String(n).padStart(2, '0'))
  return `cpn-roi-${crop}-${day.join('-')}.csv`
}
