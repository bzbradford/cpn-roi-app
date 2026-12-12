/** The facts the About page shows per crop, from its spec (GET /v1/crops/{crop}). */
import type { CropSpec } from './catalog'
import { formatPercent } from './format'
import { classRange, className, severityInput } from './pressure'

export interface CropFacts {
  name: string
  years: string | null
  programs: number
  /** Programs with few trials */
  thin: number
  /** The fewest and most trials behind one program */
  trials: [number, number]
  /** "None or trace: under 1% · Low: 1–5% · …" */
  classes: string
  /** The scale the classes are on: "disease severity, %" */
  scale: string | null
  /** A new field's spread around a program's mean benefit, as a share of yield: "3.4%" */
  fieldSd: string | null
  model: string
  version: string
}

export function cropFacts(spec: CropSpec): CropFacts {
  const counts = spec.programs.map((p) => p.trials)
  const input = severityInput(spec)
  return {
    name: spec.name,
    years: spec.provenance.data_years,
    programs: spec.programs.length,
    thin: spec.programs.filter((p) => p.thin).length,
    trials: [Math.min(...counts), Math.max(...counts)],
    classes: input
      ? spec.pressure_classes.map((c) => `${className(c)}: ${classRange(c, input.unit)}`).join(' · ')
      : '',
    scale: input ? `${input.label.toLowerCase()}, ${input.unit}` : null,
    fieldSd: spec.field_sd === null ? null : formatPercentFine(spec.field_sd),
    model: spec.model,
    version: spec.parameters_version,
  }
}

/** A small share to one decimal: 0.034 → "3.4%" */
function formatPercentFine(value: number): string {
  return value >= 0.1 ? formatPercent(value) : `${(Math.round(value * 1000) / 10).toFixed(1)}%`
}
