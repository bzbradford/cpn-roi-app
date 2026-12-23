/** The answer at the top of the results: which programs pay at these inputs, and how sure that is. */
import type { Disease, ProgramResult, RoiResponse } from './api/client'
import { APPLICATION_COST, type CropSpec } from './catalog'
import { isNotLabeled } from './flags'
import { formatProbability, formatSignedDollars, formatWithUnit } from './format'
import { describeClass } from './pressure'

export interface Summary {
  count: number
  /** Programs whose expected net benefit is positive, best first */
  paying: ProgramResult[]
  /** Highest expected net benefit */
  best: ProgramResult
  /** Highest chance to break even (may differ from `best`) */
  likeliest: ProgramResult
  /** Programs whose whole interval is above zero: expected to pay on average even at the interval's low end */
  clear: ProgramResult[]
  /** One sentence: how many programs are expected to pay */
  headline: string
  /** One sentence: how sure that is */
  certainty: string
}

/**
 * The answer for `selected` (the programs the user can use, by rank; default every result). Null when
 * there are none. With a disease named, only the programs labeled for it count (D45), and the headline says so
 * when that leaves any out.
 */
export function summarize(result: RoiResponse, selected: ProgramResult[] = result.results): Summary | null {
  const labeled = selected.filter((r) => !isNotLabeled(r))
  const results = labeled.length > 0 ? labeled : selected
  const best = results[0]
  if (!best) return null
  const disease = result.disease?.name.toLowerCase() ?? 'the disease named'
  const onlyLabeled = labeled.length < selected.length ? ` labeled for ${disease}` : ''
  const count = results.length
  const some = selected.length < result.results.length
  const paying = results.filter((r) => r.net_benefit > 0)
  const clear = results.filter((r) => r.net_benefit_low > 0)
  const likeliest = results.reduce((a, b) => (b.breakeven_probability > a.breakeven_probability ? b : a))
  const pct = Math.round(result.level * 100)
  const of =
    count === 1
      ? some
        ? `Your one selected program${onlyLabeled}`
        : `The program${onlyLabeled}`
      : `${paying.length} of ${count}${some ? ' selected' : ''} programs${onlyLabeled}`

  let headline: string
  if (labeled.length === 0)
    headline =
      count === 1
        ? `${some ? 'Your one selected program' : 'The program'} is not labeled for ${disease}.`
        : `None of the${some ? ' selected' : ''} programs is labeled for ${disease}.`
  else if (paying.length === 0)
    headline =
      count === 1
        ? `${some ? 'Your one selected program' : 'This program'}${onlyLabeled} isn’t expected to pay for itself at these inputs.`
        : `No${some ? ' selected' : ''} program${onlyLabeled} is expected to pay for itself at these inputs.`
  else if (count === 1)
    headline = `${of} is expected to pay for itself, by ${formatSignedDollars(best.net_benefit)}/acre.`
  else headline = `${of} are expected to pay for themselves at these inputs.`

  let certainty: string
  if (labeled.length === 0) certainty = 'The numbers below are for reference only.'
  else if (clear.length > 0)
    certainty =
      clear.length === 1
        ? `${clear[0]!.program} is expected to pay on average even at the low end of its ${pct}% interval.`
        : `${clear.length} are expected to pay on average even at the low end of their ${pct}% intervals.`
  else if (paying.length > 0)
    certainty =
      `Not a sure thing: every program’s ${pct}% interval for its average return includes a loss. ` +
      `The best chance to break even is ${formatProbability(likeliest.breakeven_probability)} (${likeliest.program}).`
  else
    certainty = `The best chance to break even is ${formatProbability(likeliest.breakeven_probability)} (${likeliest.program}).`

  return { count, paying, best, likeliest, clear, headline, certainty }
}

/**
 * The field inputs behind a result, for the line above the answer: "180 bu/acre · $5.00/bu · low disease
 * pressure (1–5%)", or with a custom severity "… · disease severity 3%". A named main disease goes just
 * before the severity, which is then that disease's: "… · main disease tar spot · low disease pressure (1–5%)"
 */
export function describeInputs(result: RoiResponse, spec: CropSpec): string {
  return Object.entries(result.inputs)
    .filter(([name]) => name !== APPLICATION_COST)
    .flatMap(([name, value]) => {
      const input = spec.inputs[name]
      if (!input) return [`${name} ${value}`]
      if (name === result.severity_input) {
        const severity = result.pressure_class
          ? describeClass(result.pressure_class)
          : `${input.label.toLowerCase()} ${formatWithUnit(value, input.unit)}`
        return result.disease ? [describeDisease(result.disease), severity] : [severity]
      }
      // yield and price read on their own; the rest need their name
      if (name === 'yield' || name === 'price') return [formatWithUnit(value, input.unit)]
      return [`${input.label.toLowerCase()} ${formatWithUnit(value, input.unit)}`]
    })
    .join(' · ')
}

/** The main disease named in a request, in a few words: "main disease tar spot" */
export function describeDisease(disease: Disease): string {
  return `main disease ${disease.name.toLowerCase()}`
}
