import type { RoiRequest } from './api/client'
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

/** A cost the user typed: null (left out) when blank; an error when negative or not a number */
export function parseCost(text: string): { value: number | null; error: string | null } {
  if (text.trim() === '') return { value: null, error: null }
  const value = parseNumber(text)
  if (value === null) return { value: null, error: 'Not a number' }
  if (value < 0) return { value: null, error: 'Cost can’t be negative' }
  return { value, error: null }
}

/**
 * The calculator request for these choices: every input, and cost overrides only where the user changed a
 * default (so the API reports which costs are the user's); null leaves a program out.
 */
export function buildRoiRequest(
  spec: CropSpec,
  values: Record<string, number | null>,
  costs: Costs,
): RoiRequest {
  const inputs: Record<string, number> = {}
  for (const name of Object.keys(spec.inputs)) {
    const value = values[name]
    if (value != null) inputs[name] = value
  }
  const overrides: Record<string, number | null> = {}
  for (const p of spec.programs) {
    const cost = costs[p.id]
    if (cost === undefined || cost === p.default_cost) continue
    overrides[String(p.id)] = cost
  }
  return { inputs, costs: overrides }
}
