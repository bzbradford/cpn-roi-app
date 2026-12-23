/**
 * How each crop's model did on held-out years: the figures the About page quotes. `accuracy/<crop>.json` is
 * written by `pipeline.validate` (never by hand); tests/test_accuracy.py checks it against the published
 * parameters, and accuracy.test.ts checks what the page's sentences take for granted.
 */
import { formatPercent } from './format'
import alfalfa from './accuracy/alfalfa.json'
import corn from './accuracy/corn.json'
import soybeanFoliar from './accuracy/soybean-foliar.json'
import soybean from './accuracy/soybean.json'

export interface AccuracyFile {
  crop: string
  parameters_version: string
  years: number[]
  trials: number
  /** Share of held-out results inside their 95% range (a trial's result, plot noise included) */
  cover95: number
  /** The cases given a high chance, among those the calculator would give; null when there are none */
  high_chances: {
    from: number
    cases: number
    trials: number
    predicted: number
    paid: number
    /** How often a model with the right chances would miss by this much */
    null_p: number
  } | null
  /** The validation criteria (C1–C5) it fails */
  failed: string[]
  judged_classes: string[]
}

export interface Accuracy {
  cover95: string
  high: { from: string; predicted: string; paid: string; trials: number; luck: string } | null
}

export const ACCURACY_FILES: Record<'corn' | 'soybean' | 'soybean-foliar' | 'alfalfa', AccuracyFile> = {
  corn,
  soybean,
  'soybean-foliar': soybeanFoliar,
  alfalfa,
}

export function describe(f: AccuracyFile): Accuracy {
  const h = f.high_chances
  return {
    cover95: formatPercent(f.cover95),
    high: h && {
      from: formatPercent(h.from),
      predicted: formatPercent(h.predicted),
      paid: formatPercent(h.paid),
      trials: h.trials,
      luck: formatPercent(h.null_p),
    },
  }
}

export const accuracy = {
  corn: describe(corn),
  soybean: describe(soybean),
  'soybean-foliar': describe(soybeanFoliar),
  alfalfa: describe(alfalfa),
}
