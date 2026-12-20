/**
 * Caveats on results, from the API: few trials behind a program's estimate (thin_data), few of its trials
 * with the disease the user named (thin_disease_data, D27), or an input outside the range of the program's
 * trials (outside_observed_range: the estimate extrapolates, L12); programs left out of the results, and
 * why; where a program's default cost comes from.
 */
import type { Disease, LeftOut, ProgramResult, ResultFlag } from './api/client'
import type { CropSpec, ProgramSpec } from './catalog'
import { formatWithUnit } from './format'

export type FlagKind = ResultFlag['kind']

/** The footnote marks the ranking chart puts after a program's name */
export const FLAG_MARKS: Record<FlagKind, string> = {
  thin_data: '*',
  thin_disease_data: '‡',
  outside_observed_range: '†',
}

/** The order caveats show in: few trials, few trials of the disease, then extrapolation */
const ORDER: FlagKind[] = ['thin_data', 'thin_disease_data', 'outside_observed_range']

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

/** How many of a program's trials had the named disease, from the crop spec; null when unknown */
export function diseaseTrials(r: ProgramResult, disease?: Disease | null, spec?: CropSpec): number | null {
  if (!disease) return null
  const p = spec?.programs.find((x) => x.id === r.program_id)
  return p?.disease_trials?.[disease.id] ?? null
}

/** "4 tar spot trials"; "few disease trials" without the disease or its count */
function diseaseShort(r: ProgramResult, disease?: Disease | null, spec?: CropSpec): string {
  const n = diseaseTrials(r, disease, spec)
  return disease && n !== null ? `${n} ${disease.name.toLowerCase()} trials` : 'few disease trials'
}

/**
 * A result's caveats as tags, few trials first. `disease`: the disease named in the request (the response's
 * `disease`), for the count on its tag.
 */
export function flagTags(r: ProgramResult, spec?: CropSpec, disease?: Disease | null): FlagTag[] {
  return [...r.flags]
    .sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind))
    .map((f) => ({
      kind: f.kind,
      short:
        f.kind === 'thin_data'
          ? `${r.trials} trials`
          : f.kind === 'thin_disease_data'
            ? diseaseShort(r, disease, spec)
            : `${inputLabel(f.input, spec)} outside trials`,
      message: f.message,
    }))
}

/** The marks for a result's caveats: "", "*", "‡", "†", "*‡†" */
export function flagMarks(r: ProgramResult): string {
  const kinds = new Set(r.flags.map((f) => f.kind))
  return ORDER.filter((k) => kinds.has(k))
    .map((k) => FLAG_MARKS[k])
    .join('')
}

/** The key to the marks used in these results */
export function flagLegend(results: ProgramResult[]): string[] {
  const kinds = new Set(results.flatMap((r) => r.flags.map((f) => f.kind)))
  const lines: string[] = []
  if (kinds.has('thin_data'))
    lines.push(`${FLAG_MARKS.thin_data} Few trials behind the estimate: less certain than the others.`)
  if (kinds.has('thin_disease_data'))
    lines.push(
      `${FLAG_MARKS.thin_disease_data} Few of the program’s trials had the disease you named: its control of it is less certain.`,
    )
  if (kinds.has('outside_observed_range'))
    lines.push(
      `${FLAG_MARKS.outside_observed_range} One of your inputs is outside the range of the program’s trials: the estimate extrapolates.`,
    )
  return lines
}

/**
 * One program's caveats in a sentence: "Endura @ R1 rests on only 6 trials, and extrapolates: your yield is
 * outside its trials (50.8 bu/acre to 76.6 bu/acre)."; with a disease named, "… has only 4 trials with tar
 * spot …"
 */
export function cautionSentence(r: ProgramResult, spec?: CropSpec, disease?: Disease | null): string | null {
  const parts: string[] = []
  if (r.flags.some((f) => f.kind === 'thin_data')) parts.push(`rests on only ${r.trials} trials`)
  if (r.flags.some((f) => f.kind === 'thin_disease_data')) {
    const n = diseaseTrials(r, disease, spec)
    parts.push(
      disease && n !== null
        ? `has only ${n} trial${n === 1 ? '' : 's'} with ${disease.name.toLowerCase()}`
        : 'has few trials with the disease named',
    )
  }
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
export function leadersCaution(
  leaders: ProgramResult[],
  spec?: CropSpec,
  disease?: Disease | null,
): string | null {
  const seen = new Set<number>()
  const sentences = leaders.flatMap((r) => {
    if (seen.has(r.program_id)) return []
    seen.add(r.program_id)
    const s = cautionSentence(r, spec, disease)
    return s ? [s] : []
  })
  return sentences.length ? sentences.join(' ') : null
}

/** Programs left out, grouped by why, with what to do: one line per reason */
export function leftOutLines(items: LeftOut[]): { reason: string; programs: string[] }[] {
  const why: Record<LeftOut['reason'], string> = {
    no_default_cost: 'No default cost: enter one on the Program costs tab to include',
    cost_null: 'Cost cleared: enter one on the Program costs tab to include',
  }
  return (['no_default_cost', 'cost_null'] as const).flatMap((reason) => {
    const programs = items.filter((x) => x.reason === reason).map((x) => x.program)
    return programs.length ? [{ reason: why[reason], programs }] : []
  })
}

/**
 * A program's note in the cost list: the trials behind it (few, when they are; for a crop with diseases, how
 * many had each, most first), then where its default cost comes from, a line each
 */
export function programNote(p: ProgramSpec, spec: CropSpec): string {
  const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
  const tested =
    `Tested in ${plural(p.trials, 'trial')} over ${plural(p.years, 'year')}` +
    (p.thin ? `: few trials (under ${spec.thin_below}), so its estimate is less certain.` : '.')
  const byDisease = (spec.diseases ?? [])
    .map((d) => ({ name: d.name.toLowerCase(), n: p.disease_trials?.[d.id] ?? 0 }))
    .filter((d) => d.n > 0)
    .sort((a, b) => b.n - a.n)
    .map((d) => `${d.name} ${d.n}`)
  const trials = byDisease.length ? `${tested} Trials by disease: ${byDisease.join(', ')}.` : tested
  return `${trials}\n${costNote(p)}`
}

/** The note for a program's cost: its source and the program's notes. A program without a default cost
 * whose notes already say why ("No default cost: …") gets what to do after them, not a second "no default" */
export function costNote(p: ProgramSpec): string {
  const notes = p.notes ?? []
  if (p.default_cost === null && notes.some((n) => n.startsWith('No default cost'))) {
    return [...notes, 'Enter your cost to include it.'].join(' ')
  }
  const source =
    p.default_cost === null
      ? 'No default cost is published for this program: enter your cost to include it.'
      : p.default_cost_basis === 'legacy'
        ? 'Default cost: the earlier calculator’s, from its cost surveys.'
        : `Default cost: ${p.default_cost_source ?? 'source not recorded'}.`
  return [source, ...notes].join(' ')
}

function round(v: number): number {
  return Math.abs(v) >= 10 ? Math.round(v * 10) / 10 : Math.round(v * 100) / 100
}
