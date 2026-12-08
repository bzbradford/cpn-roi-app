import { APPLICATION_COST, type CropSpec, type InputSpec, type ProgramSpec } from './catalog'

/** Every input's default value, by input name */
export function defaultValues(spec: CropSpec): Record<string, number> {
  return Object.fromEntries(Object.entries(spec.inputs).map(([name, input]) => [name, input.default]))
}

/** The field inputs (yield, price, severity, ...) in the parameter file's order: every input but the application cost */
export function fieldInputs(spec: CropSpec): [string, InputSpec][] {
  return Object.entries(spec.inputs).filter(([name]) => name !== APPLICATION_COST)
}

/** True when the presets are the only values the input allows (e.g. a 30- or 40-day cutting interval) */
export function isChoiceOnly(input: InputSpec): boolean {
  const presets = Object.values(input.presets ?? {})
  if (presets.length === 0) return false
  const allowed = Math.round((input.max - input.min) / input.step) + 1
  return allowed === presets.length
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

/** A cost the user typed: null (left out) when blank; an error when negative or not a number */
export function parseCost(text: string): { value: number | null; error: string | null } {
  if (text.trim() === '') return { value: null, error: null }
  const value = parseNumber(text)
  if (value === null) return { value: null, error: 'Not a number' }
  if (value < 0) return { value: null, error: 'Cost can’t be negative' }
  return { value, error: null }
}
