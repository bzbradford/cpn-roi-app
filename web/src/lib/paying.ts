/**
 * Whether programs pay, in the API's three groups (D50): the labels, colors and counts in words behind the
 * headline, the tiles, the sections of the chart and the table, the chart descriptions and the CSV. The rule
 * is the API's (`service.pay_group`): each result carries its `pay_group`, the response the band
 * (`breakeven_band`).
 */
import type { PayGroup, ProgramResult } from './api/client'
import { formatTickDollars } from './format'

/** In the order the sections show */
export const PAY_GROUPS: readonly PayGroup[] = ['expected_to_pay', 'about_breakeven', 'not_expected_to_pay']

/** A program's group in words, and its section's heading */
export const PAY_LABELS: Record<PayGroup, string> = {
  expected_to_pay: 'Expected to pay',
  about_breakeven: 'About break even',
  not_expected_to_pay: 'Not expected to pay',
}

/** Text colors: green and red for profit and loss, plain ink for about break even */
export const PAY_TEXT: Record<PayGroup, string> = {
  expected_to_pay: 'text-gain',
  about_breakeven: 'text-ink',
  not_expected_to_pay: 'text-loss',
}

/** The same as the bar at the left of a section's heading */
export const PAY_BORDER: Record<PayGroup, string> = {
  expected_to_pay: 'border-gain',
  about_breakeven: 'border-ink',
  not_expected_to_pay: 'border-loss',
}

/** The same in the charts, by palette color */
export const PAY_COLOR = {
  expected_to_pay: 'gain',
  about_breakeven: 'ink',
  not_expected_to_pay: 'loss',
} as const satisfies Record<PayGroup, string>

/** Results by the group the API gave each, in the order given */
export function byPayGroup(results: readonly ProgramResult[]): Record<PayGroup, ProgramResult[]> {
  const groups: Record<PayGroup, ProgramResult[]> = {
    expected_to_pay: [],
    about_breakeven: [],
    not_expected_to_pay: [],
  }
  for (const r of results) groups[r.pay_group].push(r)
  return groups
}

/** The band in words: "within $3/acre" */
export function withinBand(band: number): string {
  return `within ${formatTickDollars(band)}/acre`
}

const are = (n: number) => (n === 1 ? 'is' : 'are')

/**
 * How many programs are in each group, leaving out the empty ones; `of` names the programs ("selected
 * programs labeled for tar spot"), `band` says what about break even means: "4 of 19 programs are expected to
 * pay, 7 are about break even (within $3/acre) and 8 are not expected to pay"
 */
export function countGroups(
  results: readonly ProgramResult[],
  { of = 'programs', band }: { of?: string; band?: number } = {},
): string {
  const groups = byPayGroup(results)
  const [pays, even, loses] = PAY_GROUPS.map((g) => groups[g].length) as [number, number, number]
  const n = results.length
  const evenly = `about break even${band === undefined ? '' : ` (${withinBand(band)})`}`
  const all = n === 2 ? `Both ${of} are` : `All ${n} ${of} are`
  const none = n === 2 ? `Neither of the 2 ${of} is` : `None of the ${n} ${of} is`
  if (pays === n) return `${all} expected to pay`
  if (even === n) return `${all} ${evenly}`
  if (loses === n) return `${none} expected to pay`
  if (!pays) return `${none} expected to pay, but ${even} ${are(even)} ${evenly}`
  const first = `${pays} of ${n} ${of} ${are(pays)} expected to pay`
  if (!even) return `${first} and ${loses} ${are(loses)} not`
  const middle = `${even} ${are(even)} ${evenly}`
  return loses
    ? `${first}, ${middle} and ${loses} ${are(loses)} not expected to pay`
    : `${first} and ${middle}`
}
