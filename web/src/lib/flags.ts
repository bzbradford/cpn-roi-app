/**
 * Caveats on results, from the API: few trials behind a program's estimate (thin_data), or an input outside
 * the range of the program's trials (outside_observed_range: the estimate extrapolates, L12); programs left
 * out of the results, and why; where a program's default cost comes from.
 */
import type { LeftOut, ProgramResult, ResultFlag } from './api/client'
import type { CropSpec, ProgramSpec } from './catalog'
import { formatWithUnit } from './format'

export type FlagKind = ResultFlag['kind']

/** The footnote marks the ranking chart puts after a program's name */
export const FLAG_MARKS: Record<FlagKind, string> = { thin_data: '*', outside_observed_range: '†' }

export interface FlagTag {
  kind: FlagKind
  /** A few words for a tag: "5 trials", "yield outside trials" */
  short: string
  /** The whole caveat, for a tooltip and screen readers */
  message: string
}

function inputLabel(name: string | null | undefined, spec?: CropSpec): string {
  if (!name) return 'an input'
  return spec?.inputs[name]?.label.toLowerCase() ?? name
}

/** A result's caveats as tags, few trials first */
export function flagTags(r: ProgramResult, spec?: CropSpec): FlagTag[] {
  const order: FlagKind[] = ['thin_data', 'outside_observed_range']
  return [...r.flags]
    .sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind))
    .map((f) => ({
      kind: f.kind,
      short: f.kind === 'thin_data' ? `${r.trials} trials` : `${inputLabel(f.input, spec)} outside trials`,
      message: f.message,
    }))
}

/** The marks for a result's caveats: "", "*", "†", "*†" */
export function flagMarks(r: ProgramResult): string {
  const kinds = new Set(r.flags.map((f) => f.kind))
  return (['thin_data', 'outside_observed_range'] as const)
    .filter((k) => kinds.has(k))
    .map((k) => FLAG_MARKS[k])
    .join('')
}

/** The key to the marks used in these results */
export function flagLegend(results: ProgramResult[]): string[] {
  const kinds = new Set(results.flatMap((r) => r.flags.map((f) => f.kind)))
  const lines: string[] = []
  if (kinds.has('thin_data'))
    lines.push(`${FLAG_MARKS.thin_data} Few trials behind the estimate: less certain than the others.`)
  if (kinds.has('outside_observed_range'))
    lines.push(
      `${FLAG_MARKS.outside_observed_range} One of your inputs is outside the range of the program’s trials: the estimate extrapolates.`,
    )
  return lines
}

/**
 * One program's caveats in a sentence: "Endura @ R1 rests on only 6 trials, and extrapolates: your yield is
 * outside its trials (50.8 bu/acre to 76.6 bu/acre)."
 */
export function cautionSentence(r: ProgramResult, spec?: CropSpec): string | null {
  const parts: string[] = []
  if (r.flags.some((f) => f.kind === 'thin_data')) parts.push(`rests on only ${r.trials} trials`)
  for (const f of r.flags) {
    if (f.kind !== 'outside_observed_range') continue
    const unit = (f.input && spec?.inputs[f.input]?.unit) || ''
    const range =
      f.observed_min != null && f.observed_max != null
        ? ` (${formatWithUnit(round(f.observed_min), unit)} to ${formatWithUnit(round(f.observed_max), unit)})`
        : ''
    parts.push(`extrapolates: your ${inputLabel(f.input, spec)} is outside its trials${range}`)
  }
  if (parts.length === 0) return null
  return `${r.program} ${parts.join(', and ')}.`
}

/** Caveats on the leading programs (the best and the likeliest), for the answer; null when none */
export function leadersCaution(leaders: ProgramResult[], spec?: CropSpec): string | null {
  const seen = new Set<number>()
  const sentences = leaders.flatMap((r) => {
    if (seen.has(r.program_id)) return []
    seen.add(r.program_id)
    const s = cautionSentence(r, spec)
    return s ? [s] : []
  })
  return sentences.length ? sentences.join(' ') : null
}

/** Programs left out, grouped by why, with what to do: one line per reason */
export function leftOutLines(items: LeftOut[]): { reason: string; programs: string[] }[] {
  const why: Record<LeftOut['reason'], string> = {
    no_default_cost: 'No default cost: enter one under Programs and costs to include',
    cost_null: 'Cost cleared: enter one under Programs and costs to include',
  }
  return (['no_default_cost', 'cost_null'] as const).flatMap((reason) => {
    const programs = items.filter((x) => x.reason === reason).map((x) => x.program)
    return programs.length ? [{ reason: why[reason], programs }] : []
  })
}

export type CostBasis = 'default' | 'derived' | 'none'

/** Where a program's default cost comes from: a published default, derived from other defaults, or none */
export function costBasis(p: ProgramSpec): CostBasis {
  if (p.default_cost === null) return 'none'
  return p.default_cost_source?.toLowerCase().startsWith('derived') ? 'derived' : 'default'
}

/** The note for a program's cost: its source and the program's notes */
export function costNote(p: ProgramSpec): string {
  const source =
    p.default_cost === null
      ? 'No default cost is published for this program: enter your cost to include it.'
      : `Default cost: ${p.default_cost_source ?? 'source not recorded'}.`
  return [source, ...(p.notes ?? [])].join(' ')
}

function round(v: number): number {
  return Math.abs(v) >= 10 ? Math.round(v * 10) / 10 : Math.round(v * 100) / 100
}
