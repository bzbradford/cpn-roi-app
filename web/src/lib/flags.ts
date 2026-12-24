/**
 * Caveats on results, from the API: products not labeled for the disease the user named (not_labeled: the
 * program is listed last; part_not_labeled: only some of its products, D45), few trials behind a program's estimate (thin_data), few of its trials
 * with the disease the user named (thin_disease_data, D27), or an input outside the range of the program's
 * trials (outside_observed_range: the estimate extrapolates, L12); programs left out of the results, and
 * why; what's behind a program's estimate and its product cost.
 */
import type { Disease, LeftOut, ProgramResult, ResultFlag } from './api/client'
import type { CropSpec, ProgramSpec } from './catalog'
import { formatDollars, formatWithUnit } from './format'
import { passesNote, type Selection } from './inputs'
import type { TipLine } from './tip'

export type FlagKind = ResultFlag['kind']

/** The footnote marks the chart puts after a program's name */
export const FLAG_MARKS: Record<FlagKind, string> = {
  not_labeled: '§',
  part_not_labeled: '¶',
  thin_data: '*',
  thin_disease_data: '‡',
  outside_observed_range: '†',
}

/** The order caveats show in: labels, few trials, few trials of the disease, then extrapolation */
const ORDER: FlagKind[] = [
  'not_labeled',
  'part_not_labeled',
  'thin_data',
  'thin_disease_data',
  'outside_observed_range',
]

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

/** None of its products is labeled for the disease named: listed last, and not counted in the answer */
export function isNotLabeled(r: ProgramResult): boolean {
  return r.flags.some((f) => f.kind === 'not_labeled')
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

/** The class a thin-data flag counts, by name: "low"; its id without the spec */
function flagClass(f: ResultFlag, spec?: CropSpec): string {
  const c = spec?.pressure_classes.find((k) => k.id === f.pressure_class)
  return (c?.name ?? f.pressure_class ?? '').toLowerCase()
}

/**
 * Which count is low, for a few-trials flag: "5 trials" in all, "1 trial at low pressure" in the class used
 * (few there, though not in all: the total would say nothing is wrong), or both. `spec`: the class's name and
 * unit (alfalfa counts harvests)
 */
export function fewTrials(f: ResultFlag, spec?: CropSpec): string {
  const plural = (n: number, noun: string) => `${n} ${noun}${n === 1 ? '' : 's'}`
  const unit = spec?.class_unit ?? 'trial'
  const parts: string[] = []
  if (f.program_trials != null) parts.push(plural(f.program_trials, 'trial'))
  if (f.class_trials != null) {
    const said = parts.length > 0 && unit === 'trial' ? `${f.class_trials}` : plural(f.class_trials, unit)
    parts.push(`${said} at ${flagClass(f, spec)} pressure`)
  }
  return parts.length ? parts.join(', ') : 'few trials'
}

/**
 * A result's caveats as tags, in `ORDER`. `disease`: the disease named in the request (the response's
 * `disease`), for the count on its tag.
 */
export function flagTags(r: ProgramResult, spec?: CropSpec, disease?: Disease | null): FlagTag[] {
  return [...r.flags]
    .sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind))
    .map((f) => ({
      kind: f.kind,
      short:
        f.kind === 'not_labeled'
          ? `not labeled for ${disease ? disease.name.toLowerCase() : 'the disease'}`
          : f.kind === 'part_not_labeled'
            ? 'part not labeled'
            : f.kind === 'thin_data'
              ? fewTrials(f, spec)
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
  if (kinds.has('not_labeled'))
    lines.push(`${FLAG_MARKS.not_labeled} Not labeled for the disease you named: listed last.`)
  if (kinds.has('part_not_labeled'))
    lines.push(`${FLAG_MARKS.part_not_labeled} One of its products is not labeled for the disease you named.`)
  if (kinds.has('thin_data'))
    lines.push(
      `${FLAG_MARKS.thin_data} Few trials behind the estimate, in all or at this disease pressure: less certain than the others.`,
    )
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
 * One program's caveats in a sentence, by `subject`, so that it needn't be named: "The one program expected to pay rests on only 6 trials, and extrapolates: your
 * yield is outside its trials (50.8 bu/acre to 76.6 bu/acre)."; with a disease named, "… has only 4 trials with
 * tar spot …"
 */
export function cautionSentence(
  r: ProgramResult,
  subject: string,
  spec?: CropSpec,
  disease?: Disease | null,
): string | null {
  const parts: string[] = []
  const named = disease ? disease.name.toLowerCase() : 'the disease named'
  if (isNotLabeled(r)) parts.push(`is not labeled for ${named}`)
  if (r.flags.some((f) => f.kind === 'part_not_labeled'))
    parts.push(`includes a product not labeled for ${named}`)
  const thin = r.flags.find((f) => f.kind === 'thin_data')
  if (thin) parts.push(`rests on only ${fewTrials(thin, spec)}`)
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
  return parts.length ? `${subject} ${parts.join(', and ')}.` : null
}

/**
 * The caveats of a group of programs (those the answer is about) in a sentence: how many have each, the group as
 * a whole, naming none (the marks and tags below say which): "Of the 7 programs expected to pay, 2 rest on few
 * trials and 3 have few trials with tar spot." `scope` names the group; a group of one has its own sentence.
 */
export function groupCaution(
  programs: readonly ProgramResult[],
  scope: string,
  spec?: CropSpec,
  disease?: Disease | null,
): string | null {
  if (programs.length === 1)
    return cautionSentence(programs[0]!, scope.charAt(0).toUpperCase() + scope.slice(1), spec, disease)
  const named = disease ? disease.name.toLowerCase() : 'the disease named'
  const clauses: string[] = []
  const say = (has: (f: ResultFlag) => boolean, one: string, more: string) => {
    const n = programs.filter((r) => r.flags.some(has)).length
    if (n > 0) clauses.push(`${n === programs.length ? 'all' : n} ${n === 1 ? one : more}`)
  }
  say(
    (f) => f.kind === 'part_not_labeled',
    `includes a product not labeled for ${named}`,
    `include a product not labeled for ${named}`,
  )
  say((f) => f.kind === 'thin_data', 'rests on few trials', 'rest on few trials')
  say((f) => f.kind === 'thin_disease_data', `has few trials with ${named}`, `have few trials with ${named}`)
  const inputs = programs.flatMap((r) =>
    r.flags.flatMap((f) => (f.kind === 'outside_observed_range' && f.input ? [f.input] : [])),
  )
  for (const input of new Set(inputs)) {
    const label = inputLabel(input, spec)
    say(
      (f) => f.kind === 'outside_observed_range' && f.input === input,
      `extrapolates (your ${label} is outside its trials)`,
      `extrapolate (your ${label} is outside their trials)`,
    )
  }
  return clauses.length ? `Of ${scope}, ${listNames(clauses)}.` : null
}

/** "Domark", "Domark and Heads Up", "A, B and C" */
export function listNames(names: readonly string[]): string {
  if (names.length <= 1) return names[0] ?? ''
  return `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`
}

/**
 * The programs left out that the results should name: those the user has selected (a program
 * with a product not selected is set aside on purpose, so it needs no "enter a price"); a program missing from
 * `selection` counts as selected
 */
export function selectedLeftOut(items: readonly LeftOut[], selection: Selection = {}): LeftOut[] {
  return items.filter((x) => selection[x.program_id] !== false)
}

/**
 * Programs left out, grouped by why, with what to do: one line per reason and products. The products whose
 * price the user cleared and those without a default price are named apart: "Price of Folicur cleared; no
 * default prices for Topsin 4.5 FL and Viatude: enter them on the Program costs tab to include".
 * `productName` names a product by id (the response's `prices`); an id it doesn't know stays as it is
 */
export function leftOutLines(
  items: readonly LeftOut[],
  productName: (id: string) => string = (id) => id,
): { reason: string; programs: string[] }[] {
  const lines = new Map<string, string[]>()
  for (const x of items) {
    const cleared = x.products_cleared
    const missing = x.products_without_default
    const n = cleared.length + missing.length
    const clauses: string[] = []
    if (cleared.length)
      clauses.push(
        `${cleared.length === 1 ? 'price' : 'prices'} of ${listNames(cleared.map(productName))} cleared`,
      )
    if (missing.length)
      clauses.push(
        `no default ${missing.length === 1 ? 'price' : 'prices'} for ${listNames(missing.map(productName))}`,
      )
    const said = clauses.join('; ')
    const reason =
      x.reason === 'cost_null' || n === 0
        ? 'Cost cleared: enter one on the Program costs tab to include'
        : `${said[0]!.toUpperCase()}${said.slice(1)}: enter ${n === 1 ? 'one' : 'them'} on the Program costs tab to include`
    lines.set(reason, [...(lines.get(reason) ?? []), x.program])
  }
  return [...lines].map(([reason, programs]) => ({ reason, programs }))
}

/**
 * A program's trials, for its note on its name in the results: how many (few, when they are) and, for a
 * crop with diseases, how many had each, most first. "**Trials:** 56 over 4 years", "**By disease:**
 * southern rust 15, gray leaf spot 11"
 */
export function programNote(p: ProgramSpec, spec: CropSpec): TipLine[] {
  const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
  const trials =
    `${p.trials} over ${plural(p.years, 'year')}` +
    (p.thin ? `: few (under ${spec.thin_below}), so its estimate is less certain.` : '.')
  const byDisease = (spec.diseases ?? [])
    .map((d) => ({ name: d.name.toLowerCase(), n: p.disease_trials?.[d.id] ?? 0 }))
    .filter((d) => d.n > 0)
    .sort((a, b) => b.n - a.n)
    .map((d) => `${d.name} ${d.n}`)
  const lines: TipLine[] = [{ label: 'Trials', text: trials }]
  if (byDisease.length) lines.push({ label: 'By disease', text: `${byDisease.join(', ')}.` })
  const harvest = p.parts.flatMap((part) => {
    const product = spec.products.find((x) => x.id === part.product)
    return product?.harvest_restriction ? [`${product.name} ${product.harvest_restriction}`] : []
  })
  if (harvest.length && spec.label_source)
    lines.push({
      label: 'Harvest restriction',
      text: `${harvest.join(', ')} (${spec.label_source.publication}, ${spec.label_source.revised}; check the label).`,
    })
  return lines
}

/**
 * What a result's product cost is made of, from its parts: "$46.88/acre: 2 × $23.44 Delaro Complete."; a
 * tank mix's products joined by "+"; "(your price)" after a part priced by the user. An override says so
 * instead
 */
function costMakeUp(r: ProgramResult): string {
  const total = `${formatDollars(r.product_cost)}/acre`
  if (r.product_cost_from === 'override' || r.parts.length === 0)
    return `${total}: your cost for the program.`
  const parts = r.parts.map((part) => {
    const each = part.application_cost === null ? 'no price' : formatDollars(part.application_cost)
    const uses = part.uses === 1 ? '' : `${part.uses} × `
    const yours = part.price_source === 'user' ? ' (your price)' : ''
    return `${uses}${each} ${part.name}${yours}`
  })
  return `${total}: ${parts.join(' + ')}.`
}

/**
 * A result's note on its name, a line each: the trials behind it, then its product cost's make-up and how it
 * goes on when that isn't one sprayer pass ("At planting, no sprayer pass.")
 */
export function resultNote(r: ProgramResult, spec?: CropSpec): TipLine[] {
  const p = spec?.programs.find((x) => x.id === r.program_id)
  const passes = p ? passesNote(p) : ''
  const cost = passes ? `${costMakeUp(r)} ${passes[0]!.toUpperCase()}${passes.slice(1)}.` : costMakeUp(r)
  return [...(p && spec ? programNote(p, spec) : []), { label: 'Product cost', text: cost }]
}

function round(v: number): number {
  return Math.abs(v) >= 10 ? Math.round(v * 10) / 10 : Math.round(v * 100) / 100
}
