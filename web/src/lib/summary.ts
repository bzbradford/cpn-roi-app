/** The answer at the top of the results: which programs pay at these inputs, and how sure that is. */
import type { Disease, PayGroup, ProgramResult, RoiResponse } from './api/client'
import { APPLICATION_COST, type CropSpec } from './catalog'
import { groupCaution, isNotLabeled } from './flags'
import { formatDollarRange, formatProbabilityRange, formatWithUnit } from './format'
import { PAY_GROUPS, PAY_LABELS, byPayGroup, countGroups } from './paying'
import { classCaution, describeClass } from './pressure'

/** The programs the tiles sum up: those expected to pay; when none is, those about break even; else all */
export type SummaryBasis = PayGroup | 'not_labeled'

export interface Summary {
  count: number
  paying: ProgramResult[]
  even: ProgramResult[]
  losing: ProgramResult[]
  /** The programs the tiles and the caution are about */
  shown: ProgramResult[]
  basis: SummaryBasis
  /** Which programs those are, in words: "the 4 programs expected to pay" */
  scope: string
  /** Lowest to highest expected net benefit of `shown`: "+$3.41 to +$5.54" */
  returns: string
  /** Lowest to highest chance to break even of `shown`: "51–56%" */
  chances: string
  /** One sentence: how many programs are expected to pay, are about break even, and aren't */
  headline: string
  /** One sentence: how sure that is */
  certainty: string
  /** When two or more are expected to pay: they are options to choose from, not a ranking; else null */
  options: string | null
}

/**
 * The answer for `selected` (the programs the user can use; default every result). Null when there are none. It
 * names no program: there is usually a menu of them, and singling one out reads as an endorsement (D50). With a
 * disease named, only the programs labeled for it count (D45), and the headline says so when that leaves any out.
 */
export function summarize(result: RoiResponse, selected: ProgramResult[] = result.results): Summary | null {
  const labeled = selected.filter((r) => !isNotLabeled(r))
  const results = labeled.length > 0 ? labeled : selected
  if (results.length === 0) return null
  const disease = result.disease?.name.toLowerCase() ?? 'the disease named'
  const onlyLabeled = labeled.length < selected.length ? ` labeled for ${disease}` : ''
  const count = results.length
  const some = selected.length < result.results.length
  const groups = byPayGroup(results)
  const { expected_to_pay: paying, about_breakeven: even, not_expected_to_pay: losing } = groups
  const pct = Math.round(result.level * 100)

  const basis: SummaryBasis =
    labeled.length === 0 ? 'not_labeled' : PAY_GROUPS.find((g) => groups[g].length > 0)!
  const shown = basis === 'not_labeled' ? results : groups[basis]
  const returns = formatDollarRange(shown.map((r) => r.net_benefit))
  const chances = formatProbabilityRange(shown.map((r) => r.breakeven_probability))
  const scope = describeScope(basis, shown.length, count, disease)

  const one = `${some ? 'Your one selected program' : 'The program'}${labeled.length ? onlyLabeled : ''}`
  const of = `${some ? 'selected ' : ''}programs${onlyLabeled}`
  let headline: string
  if (basis === 'not_labeled')
    headline =
      count === 1
        ? `${one} is not labeled for ${disease}.`
        : `None of the${some ? ' selected' : ''} programs is labeled for ${disease}.`
  else if (count === 1)
    headline = {
      expected_to_pay: `${one} is expected to pay for itself, by ${returns}/acre.`,
      about_breakeven: `${one} is about break even: ${returns}/acre expected.`,
      not_expected_to_pay: `${one} isn’t expected to pay for itself at these inputs.`,
    }[basis]
  else headline = `${countGroups(results, { of, band: result.breakeven_band })}.`

  return {
    count,
    paying,
    even,
    losing,
    shown,
    basis,
    scope,
    returns,
    chances,
    headline,
    certainty:
      basis === 'not_labeled'
        ? 'The numbers below are for reference only.'
        : basis === 'expected_to_pay'
          ? payingCertainty(paying, pct)
          : count === 1
            ? `It can still pay in a single field: the chance to break even is ${chances}.`
            : `A program can still pay in a single field: the chance to break even is ${chances}${basis === 'about_breakeven' ? ` for ${scope}` : ''}.`,
    options: optionsNote(paying),
  }
}

function describeScope(basis: SummaryBasis, n: number, count: number, disease: string): string {
  if (count === 1) return 'the one program compared'
  const programs = n === 1 ? 'the one program' : `the ${n} programs`
  if (basis === 'not_labeled') return `${programs}, not labeled for ${disease}`
  if (basis === 'not_expected_to_pay') return `${programs}, none expected to pay`
  return `${programs} ${PAY_LABELS[basis].toLowerCase()}`
}

/** How sure "expected to pay" is: whether the interval of the average return stays above $0 */
function payingCertainty(paying: readonly ProgramResult[], pct: number): string {
  const n = paying.length
  const clear = paying.filter((r) => r.net_benefit_low > 0).length
  if (n === 1)
    return clear
      ? `Even the low end of its ${pct}% interval for the average return is above $0.`
      : `Not a sure thing: the ${pct}% interval for its average return includes a loss.`
  if (clear === n)
    return `For ${n === 2 ? 'both' : `all ${n}`} expected to pay, even the low end of the ${pct}% interval for the average return is above $0.`
  if (clear > 0)
    return `For ${clear} of the ${n} expected to pay, even the low end of the ${pct}% interval for the average return is above $0; for the rest it includes a loss.`
  return `Not a sure thing: even for those expected to pay, the ${pct}% interval for the average return includes a loss.`
}

const CHOOSE =
  'the diseases you expect, the product label, local price and availability, and rotating modes of action'

/**
 * How the differences in expected return among some programs compare with the uncertainty in each estimate, taken
 * as the smallest margin of theirs (half the interval's width: the ± around the estimate): `all` of the pairs
 * differ by less, `most` do, or neither. Not a test of the differences, which the API doesn't give.
 */
export function differences(programs: readonly ProgramResult[]): 'all' | 'most' | 'few' {
  const margin = Math.min(...programs.map((r) => (r.net_benefit_high - r.net_benefit_low) / 2))
  const gaps = programs.flatMap((a, i) =>
    programs.slice(i + 1).map((b) => Math.abs(a.net_benefit - b.net_benefit)),
  )
  const within = gaps.filter((gap) => gap < margin).length
  if (within === gaps.length) return 'all'
  return within > gaps.length / 2 ? 'most' : 'few'
}

/** The programs expected to pay as a set of options, said no more strongly than `differences` allows */
export function optionsNote(paying: readonly ProgramResult[]): string | null {
  const n = paying.length
  if (n < 2) return null
  const programs = `the ${n} programs expected to pay`
  const how = differences(paying)
  if (how === 'few')
    return (
      `The expected returns of ${programs} differ by more than the uncertainty in some of the estimates, ` +
      `but return is not the only thing to weigh. Consider also ${CHOOSE}.`
    )
  const said =
    how === 'most'
      ? `Most of the differences among ${programs} are`
      : n === 2
        ? `The difference between ${programs} is`
        : `The differences among ${programs} are`
  return (
    `${said} smaller than the uncertainty in each estimate, so treat them as a set of options, ` +
    `not a ranking. Choose based on ${CHOOSE}.`
  )
}

/**
 * The cautions on the answer: the crop's own, when the API gives one (nearly all the trials from one site), the
 * pressure class's few trials, and the caveats of the programs it is about, as a group. When none is expected to
 * pay or about break even, there is nothing to choose, so the programs' caveats stay with their marks and tags.
 */
export function answerCaution(s: Summary, result: RoiResponse, spec: CropSpec): string | null {
  const choosing = s.basis === 'expected_to_pay' || s.basis === 'about_breakeven' || s.count === 1
  const parts = [
    result.source.caution,
    classCaution(result.pressure_class),
    choosing ? groupCaution(s.shown, s.scope, spec, result.disease) : null,
  ]
  return parts.filter(Boolean).join(' ') || null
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
