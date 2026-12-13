/** The facts the About page shows per crop, from its spec (GET /v1/crops/{crop}). */
import type { CropSpec } from './catalog'
import { formatPercent } from './format'

export interface CropFacts {
  name: string
  years: string | null
  /** Trials and treated-vs-check comparisons in the fit; null when not published */
  trials: number | null
  comparisons: number | null
  programs: number
  /** Programs with few trials, and the threshold: fewer than `thinBelow` */
  thin: number
  thinBelow: number
  /** The fewest and most trials behind one program */
  programTrials: [number, number]
  /** "None or trace: under 1% · Low: 1–5% · …" */
  classes: string
  /** The scale the classes are on: "% of ear-leaf area with disease" */
  scale: string | null
  /** A class with fewer trials than this is marked as having few trials */
  classThinBelow: number | null
  /** A new field's spread around a program's mean benefit, as a share of yield, which grows with disease:
   * "±0.9% without disease to ±6.8% at high pressure" */
  fieldSd: string | null
  model: string
  version: string
  /** A caution on the crop's evidence as a whole (nearly all the trials from one site); null when none */
  caution: string | null
}

export function cropFacts(spec: CropSpec): CropFacts {
  const counts = spec.programs.map((p) => p.trials)
  const classes = spec.pressure_classes
  return {
    name: spec.name,
    years: spec.provenance.data_years,
    trials: spec.provenance.trials,
    comparisons: spec.provenance.rows,
    programs: spec.programs.length,
    thin: spec.programs.filter((p) => p.thin).length,
    thinBelow: spec.thin_below,
    programTrials: [Math.min(...counts), Math.max(...counts)],
    classes: classes.map((c) => `${c.name}: ${c.range}`).join(' · '),
    scale: classes.length ? spec.severity_scale : null,
    classThinBelow: spec.class_thin_below,
    fieldSd: spread(spec),
    model: spec.model,
    version: spec.parameters_version,
    caution: spec.provenance.caution,
  }
}

/** The field-to-field spread, from no disease to the highest pressure class */
function spread(spec: CropSpec): string | null {
  const f = spec.field_sd
  if (f === null) return null
  const top = spec.pressure_classes.at(-1)
  const high = top ? f.by_class[top.id] : undefined
  const zero = `±${formatPercentFine(f.at_zero)}`
  return high === undefined
    ? zero
    : `${zero} without disease to ±${formatPercentFine(high)} at ${top!.name.toLowerCase()} pressure`
}

/** A small share to one decimal: 0.034 → "3.4%" */
function formatPercentFine(value: number): string {
  return value >= 0.1 ? formatPercent(value) : `${(Math.round(value * 1000) / 10).toFixed(1)}%`
}
