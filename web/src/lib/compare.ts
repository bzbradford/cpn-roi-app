/**
 * The results in sections, one order for the chart, the table and the CSV. A grower may only have some products to
 * hand: the selected programs are the answer, in three sections: expected to pay, about break even, not
 * expected to pay (paying.ts), each by expected net benefit, highest first. With a main disease named, the selected ones not labeled
 * for it come next, under a heading of their own (D45); the programs not selected stay visible for reference,
 * muted, at the bottom.
 */
import type { Disease, PayGroup, ProgramResult } from './api/client'
import { isNotLabeled } from './flags'
import type { Selection } from './inputs'
import { PAY_GROUPS, PAY_LABELS, byPayGroup } from './paying'

export const NOT_SELECTED = 'Not selected'

/** A section's heading, and its group when it is one (the others: not labeled, not selected) */
export interface Heading {
  text: string
  group?: PayGroup
}

export interface Arranged {
  /** Every result, section by section, each by expected net benefit */
  rows: ProgramResult[]
  /** The selected results (labeled or not), by expected net benefit */
  selected: ProgramResult[]
  /** Ids of the results not selected */
  muted: ReadonlySet<number>
  /** The heading above a section's first row, by that row's program id */
  headings: ReadonlyMap<number, Heading>
}

export function arrange(results: ProgramResult[], selection: Selection, disease?: Disease | null): Arranged {
  const selected = results.filter((r) => selection[r.program_id] !== false)
  const labeled = selected.filter((r) => !isNotLabeled(r))
  const notLabeled = selected.filter(isNotLabeled)
  const rest = results.filter((r) => selection[r.program_id] === false)
  const headings = new Map<number, Heading>()
  const groups = byPayGroup(labeled)
  for (const g of PAY_GROUPS) {
    const first = groups[g][0]
    if (first) headings.set(first.program_id, { text: PAY_LABELS[g], group: g })
  }
  if (notLabeled[0]) headings.set(notLabeled[0].program_id, { text: notLabeledHeading(disease) })
  if (rest[0]) headings.set(rest[0].program_id, { text: NOT_SELECTED })
  return {
    rows: [...PAY_GROUPS.flatMap((g) => groups[g]), ...notLabeled, ...rest],
    selected,
    muted: new Set(rest.map((r) => r.program_id)),
    headings,
  }
}

/** "Not labeled for tar spot" */
export function notLabeledHeading(disease?: Disease | null): string {
  return `Not labeled for ${disease ? disease.name.toLowerCase() : 'the disease named'}`
}

/** Ids of the programs not selected */
export function unselectedIds(programs: { id: number }[], selection: Selection): ReadonlySet<number> {
  return new Set(programs.filter((p) => selection[p.id] === false).map((p) => p.id))
}
