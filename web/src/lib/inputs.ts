import type { Disease, RoiRequest } from './api/client'
import { APPLICATION_COST, type CropSpec, type InputSpec, type ProgramSpec } from './catalog'

/** Every input's default value, by input name */
export function defaultValues(spec: CropSpec): Record<string, number> {
  return Object.fromEntries(Object.entries(spec.inputs).map(([name, input]) => [name, input.default]))
}

/** The field inputs (yield, price, severity, ...) in the parameter file's order: every input but the application cost */
export function fieldInputs(spec: CropSpec): [string, InputSpec][] {
  return Object.entries(spec.inputs).filter(([name]) => name !== APPLICATION_COST)
}

/** What the user typed, as a number; null when blank or not a number. Accepts thousands separators. */
export function parseNumber(text: string): number | null {
  const cleaned = text.replaceAll(',', '').trim()
  if (cleaned === '') return null
  const value = Number(cleaned)
  return Number.isFinite(value) ? value : null
}

/** Why a value can't be used, or null when it can */
export function inputError(value: number | null, input: InputSpec): string | null {
  if (value === null) return `Enter a ${input.label.toLowerCase()}`
  if (value < input.min || value > input.max) return `Between ${input.min} and ${input.max} ${input.unit}`
  return null
}

/** Product cost per program id; null means the program is left out */
export type Costs = Record<number, number | null>

export function defaultCosts(programs: ProgramSpec[]): Costs {
  return Object.fromEntries(programs.map((p) => [p.id, p.default_cost]))
}

/** A program's total cost per acre: its product cost plus the application cost for each sprayer pass */
export function totalCost(program: ProgramSpec, productCost: number, applicationCost: number): number {
  return productCost + applicationCost * program.applications
}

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
 * A cost the user typed, rounded to the cent (a dollar sign allowed): null when blank; an error when
 * negative or not a number
 */
export function parseCost(text: string): { value: number | null; error: string | null } {
  if (text.trim() === '') return { value: null, error: null }
  const value = parseNumber(text.replace('$', ''))
  if (value === null) return { value: null, error: 'Not a number' }
  if (value < 0) return { value: null, error: 'Cost can’t be negative' }
  return { value: Math.round(value * 100) / 100, error: null }
}

/** A cost as its box shows it, always to the cent (L18): 12.5 → "12.50"; "" for none */
export function formatCost(value: number | null): string {
  return value === null ? '' : value.toFixed(2)
}

/** Which programs the user can use (checked), by program id; the rest show muted in the results */
export type Selection = Record<number, boolean>

/** The programs in two halves, the first the longer when the count is odd: the cost list's two columns */
export function halves<T>(items: readonly T[]): [T[], T[]] {
  const cut = Math.ceil(items.length / 2)
  return [items.slice(0, cut), items.slice(cut)]
}

export function selectAll(programs: ProgramSpec[], on = true): Selection {
  return Object.fromEntries(programs.map((p) => [p.id, on]))
}

/** For a select-all checkbox: every program checked, none, or some (its mixed state) */
export function selectionState(programs: ProgramSpec[], selected: Selection): 'all' | 'none' | 'some' {
  const n = programs.filter((p) => selected[p.id]).length
  return n === programs.length ? 'all' : n === 0 ? 'none' : 'some'
}

/**
 * The calculator request for these choices: every input, and cost overrides only where the user changed a
 * default (so the API reports which costs are the user's); null leaves a program out. Unchecked programs
 * are still calculated: the results show them muted, below the checked ones. With a pressure class, the
 * request names the class instead of sending the severity input's value (the API takes one or the other).
 * With a main disease chosen, the request names it, but only for a crop that offers it (the other crops'
 * requests forbid the key); no disease (not sure, mixed) sends nothing.
 */
export function buildRoiRequest(
  spec: CropSpec,
  values: Record<string, number | null>,
  costs: Costs,
  pressureClass: string | null = null,
  disease: string | null = null,
): RoiRequest {
  const inputs: Record<string, number> = {}
  for (const name of Object.keys(spec.inputs)) {
    if (pressureClass !== null && name === spec.severity_input) continue
    const value = values[name]
    if (value != null) inputs[name] = value
  }
  const overrides: Record<string, number | null> = {}
  for (const p of spec.programs) {
    const cost = costs[p.id]
    if (cost === undefined || cost === p.default_cost) continue
    overrides[String(p.id)] = cost
  }
  const request: RoiRequest = { inputs, costs: overrides }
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

/** What needs the user's attention on an inputs tab: unusable entries, and checked programs still needing a cost */
export interface TabIssues {
  errors: number
  needCost: number
}

/**
 * The cost tab's issues: product costs and the application cost that can't be used, and programs with no
 * cost, checked or not (no default and none entered, or cleared): they stay out of the results until the
 * user enters one. Unchecking, not clearing, is how to set a program aside, so a blank cost always counts
 */
export function costIssues(
  programs: ProgramSpec[],
  costs: Costs,
  costErrors: Record<number, string | null>,
  applicationError: string | null,
): TabIssues {
  return {
    errors: programs.filter((p) => costErrors[p.id] != null).length + (applicationError ? 1 : 0),
    needCost: programs.filter((p) => costs[p.id] == null).length,
  }
}

/** The line under the product costs heading: how many programs are checked, whose costs, and how many need one */
export function costSummary(
  programs: ProgramSpec[],
  selected: Selection,
  costs: Costs,
  changed: boolean,
): string {
  const checked = programs.filter((p) => selected[p.id]).length
  const { needCost } = costIssues(programs, costs, {}, null)
  return [
    `${checked} of ${programs.length} programs checked`,
    changed ? 'your costs' : 'default costs',
    needCost ? `${needCost} need${needCost === 1 ? 's' : ''} a cost` : '',
  ]
    .filter(Boolean)
    .join(' · ')
}

/**
 * The marker on a tab's label, so what's on a hidden tab can't be missed: errors first (they stop the
 * results updating), then programs needing a cost; null when nothing needs attention. `text` is for screen
 * readers, beside the visible count.
 */
export function tabMarker(issues: TabIssues): { count: number; tone: 'error' | 'note'; text: string } | null {
  const { errors, needCost } = issues
  if (errors) return { count: errors, tone: 'error', text: `${errors} to fix` }
  if (needCost)
    return { count: needCost, tone: 'note', text: `${needCost} need${needCost === 1 ? 's' : ''} a cost` }
  return null
}
