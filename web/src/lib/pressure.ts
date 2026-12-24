/**
 * Disease pressure: a few named classes on the crop's severity scale (provisional, Q6), or a custom
 * value of the severity input. A class stands for its trials: the API averages its results over their
 * non-treated severities, and its representative severity (their median) is its mark on the scale; the request
 * sends the class id or the value, never both.
 */
import type { PressureClass, RoiRequest, RoiResponse } from './api/client'
import type { CropSpec, InputSpec } from './catalog'
import { isNotLabeled } from './flags'
import { formatWithUnit } from './format'

export type { PressureClass } from './api/client'

/** The request without its pressure class (for a sweep that varies the severity itself) */
export function withoutClass(request: RoiRequest): RoiRequest {
  const copy = { ...request }
  delete copy.pressure_class
  return copy
}

/** The pressure choice that opens the number box instead of a class */
export const CUSTOM = 'custom'

/** The crop's severity input (the one a class sets), when it has classes */
export function severityInput(spec: CropSpec): InputSpec | null {
  if (spec.pressure_classes.length === 0) return null
  return spec.inputs[spec.severity_input] ?? null
}

/** What the severity is measured as, for the line under "Disease pressure": "% defoliation in a non-treated field" */
export function scaleLine(spec: CropSpec, input: InputSpec): string {
  const scale = spec.severity_scale ?? `${input.label.toLowerCase()} (${input.unit})`
  return `${scale.charAt(0).toUpperCase()}${scale.slice(1)} in a non-treated field`
}

/** A value on the severity scale: "2.7%", "12 DIX" */
export function formatSeverity(value: number, unit: string): string {
  return formatWithUnit(value, unit)
}

/**
 * What a class counts: "58 trials", "1 trial"; where its unit is a harvest (alfalfa: a trial's cuts), the trials
 * they come from too: "31 harvests from 12 trials"
 */
export function classCount(c: Pick<PressureClass, 'trials' | 'from_trials'>): string {
  const plural = (n: number, noun: string) => `${n} ${noun}${n === 1 ? '' : 's'}`
  return c.from_trials == null
    ? plural(c.trials, 'trial')
    : `${plural(c.trials, 'harvest')} from ${plural(c.from_trials, 'trial')}`
}

/** The class's second line: its results average over its trials (D21); how many, and their median severity */
export function classDetail(c: PressureClass, unit: string): string {
  return `Averages its ${classCount(c)} · median ${formatSeverity(c.representative_severity, unit)}`
}

/** The class in a sentence: "low disease pressure (1–5%)" */
export function describeClass(c: PressureClass): string {
  return `${c.name.toLowerCase()} disease pressure (${c.range})`
}

/** The class a choice names; null for a custom value or an unknown id */
export function findClass(spec: CropSpec, id: string | null): PressureClass | null {
  return spec.pressure_classes.find((c) => c.id === id) ?? null
}

/**
 * The severity value a pressure choice sets: the class's representative severity, or (custom) the value
 * already there
 */
export function severityFor(spec: CropSpec, choice: string | null, current: number | null): number | null {
  return findClass(spec, choice)?.representative_severity ?? current
}

export interface ClassPaying {
  klass: PressureClass
  /** Selected programs expected to pay in this class */
  paying: number
  /** Selected programs compared */
  count: number
}

/**
 * For each class, how many of the selected programs (all but `muted`, and those not labeled for the disease
 * named, which the API's summary leaves out, D45) are expected to pay, from the
 * response's per-class summary (`by_pressure_class`: the calculation at each class's severity)
 */
export function payingByClass(
  result: RoiResponse,
  classes: PressureClass[],
  muted: ReadonlySet<number> = new Set(),
): ClassPaying[] {
  const count = result.results.filter((r) => !muted.has(r.program_id) && !isNotLabeled(r)).length
  return result.by_pressure_class.flatMap((c) => {
    const klass = classes.find((k) => k.id === c.pressure_class)
    if (!klass) return []
    const paying = c.pay_groups.expected_to_pay.filter((id) => !muted.has(id)).length
    return [{ klass, paying, count }]
  })
}

/**
 * The sentence that follows when no program is expected to pay: where, among the other classes, some are.
 * `current` is the class the user chose (null for a custom value).
 */
export function otherClassesNote(byClass: ClassPaying[], current: string | null): string | null {
  if (byClass.length === 0) return null
  const others = byClass.filter((c) => c.klass.id !== current && c.paying > 0)
  if (others.length === 0)
    return byClass.every((c) => c.paying === 0)
      ? 'None is expected to pay in any disease-pressure class at these yields, prices and costs.'
      : null
  const parts = others.map(
    (c) => `${c.paying} of ${c.count} at ${c.klass.name.toLowerCase()} pressure (${c.klass.range})`,
  )
  const list = parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0]
  return `Some are expected to pay at other disease pressure: ${list}.`
}

/** A caveat when the class the results are for holds few trials */
export function classCaution(c: PressureClass | null | undefined): string | null {
  if (!c?.thin) return null
  return `Only ${classCount(c)} had ${describeClass(c)}, so the estimates there lean on the trials either side.`
}
