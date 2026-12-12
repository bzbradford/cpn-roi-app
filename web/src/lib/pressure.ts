/**
 * Disease pressure: a few named classes on the crop's severity scale (provisional, PLAN Q6), or a custom
 * value of the severity input. A class stands for its representative severity, the mean untreated severity
 * of its trials; the request sends the class id or the value, never both.
 */
import type { PressureClass, RoiRequest, SweepRequest, SweepResponse } from './api/client'
import type { CropSpec, InputSpec } from './catalog'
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

/** A class's name without the range the API puts in its label: "Low (1–5%)" → "Low" */
export function className(c: PressureClass): string {
  return c.label.replace(/\s*\([^)]*\)\s*$/, '') || c.label
}

/** A value on the severity scale: "2.7%", "12 DIX" */
export function formatSeverity(value: number, unit: string): string {
  return formatWithUnit(value, unit)
}

/** A class's range on the severity scale: "under 1%", "1–5%", "20% or more"; "5–20 DIX" */
export function classRange(c: PressureClass, unit: string): string {
  const pct = unit === '%'
  const num = (v: number) => formatSeverity(v, unit).replace(pct ? /%$/ : ` ${unit}`, '')
  const withUnit = (text: string) => (pct ? `${text}%` : `${text} ${unit}`)
  if (c.upper === null) return `${withUnit(num(c.lower))} or more`
  if (c.lower === 0) return `under ${withUnit(num(c.upper))}`
  return withUnit(`${num(c.lower)}–${num(c.upper)}`)
}

/** The class's second line: where its results are calculated, and how many trials it holds */
export function classDetail(c: PressureClass, unit: string): string {
  return `Calculated at ${formatSeverity(c.representative_severity, unit)} · ${c.trials} trials`
}

/** The class in a sentence: "low disease pressure (1–5%)" */
export function describeClass(c: PressureClass, unit: string): string {
  return `${className(c).toLowerCase()} disease pressure (${classRange(c, unit)})`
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

/**
 * A sweep across the classes' representative severities, everything else as in `request`: how many
 * programs pay in each class, for the answer when none pays at the user's pressure
 */
export function classSweepRequest(request: RoiRequest | null, spec: CropSpec): SweepRequest | null {
  if (!request || spec.pressure_classes.length === 0) return null
  const sev = spec.severity_input
  const inputs = Object.fromEntries(Object.entries(request.inputs).filter(([name]) => name !== sev))
  return {
    ...withoutClass(request),
    inputs,
    vary: sev,
    values: spec.pressure_classes.map((c) => c.representative_severity),
  }
}

export interface ClassPaying {
  klass: PressureClass
  /** Checked programs expected to pay in this class */
  paying: number
  /** Checked programs compared */
  count: number
}

/** For each class, how many of the checked programs (all but `muted`) are expected to pay */
export function payingByClass(
  sweep: SweepResponse,
  classes: PressureClass[],
  muted: ReadonlySet<number> = new Set(),
): ClassPaying[] {
  const series = sweep.series.filter((s) => !muted.has(s.program_id))
  return classes.flatMap((klass) => {
    const i = sweep.values.indexOf(klass.representative_severity)
    if (i < 0) return []
    const paying = series.filter((s) => (s.net_benefit[i] ?? 0) > 0).length
    return [{ klass, paying, count: series.length }]
  })
}

/**
 * The sentence that follows "no program is expected to pay": where, among the other classes, some would.
 * `current` is the class the user chose (null for a custom value).
 */
export function otherClassesNote(
  byClass: ClassPaying[],
  current: string | null,
  unit: string,
): string | null {
  if (byClass.length === 0) return null
  const others = byClass.filter((c) => c.klass.id !== current && c.paying > 0)
  if (others.length === 0)
    return byClass.every((c) => c.paying === 0)
      ? 'None is expected to pay in any disease-pressure class at these yields, prices and costs.'
      : null
  const parts = others.map(
    (c) =>
      `${c.paying} of ${c.count} at ${className(c.klass).toLowerCase()} pressure (${classRange(c.klass, unit)})`,
  )
  const list = parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0]
  return `Expected to pay at other disease pressure: ${list}.`
}

/** A caveat when the class the results are for holds few trials */
export function classCaution(c: PressureClass | null | undefined, unit: string): string | null {
  if (!c?.thin) return null
  return `Only ${c.trials} trials had ${describeClass(c, unit)}, so the estimates there lean on the trials either side.`
}
