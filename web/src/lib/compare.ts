/**
 * The results in sections, one order for the chart, the table and the CSV. A grower may only have some products to
 * hand: the selected programs are the answer, by rank. With a main disease named, the selected ones not labeled
 * for it come next, under a heading of their own (D45); the programs not selected stay visible for reference,
 * muted, at the bottom.
 */
import type { Disease, ProgramResult } from './api/client'
import { isNotLabeled } from './flags'
import type { Selection } from './inputs'

export const NOT_SELECTED = 'Not selected'

export interface Arranged {
  /** Every result, section by section, each by rank */
  rows: ProgramResult[]
  /** The selected results (labeled or not), by rank */
  selected: ProgramResult[]
  /** Ids of the results not selected */
  muted: ReadonlySet<number>
  /** The heading above a section's first row, by that row's program id; the first section has none */
  headings: ReadonlyMap<number, string>
}

export function arrange(results: ProgramResult[], selection: Selection, disease?: Disease | null): Arranged {
  const selected = results.filter((r) => selection[r.program_id] !== false)
  const labeled = selected.filter((r) => !isNotLabeled(r))
  const notLabeled = selected.filter(isNotLabeled)
  const rest = results.filter((r) => selection[r.program_id] === false)
  const headings = new Map<number, string>()
  if (notLabeled[0]) headings.set(notLabeled[0].program_id, notLabeledHeading(disease))
  if (rest[0]) headings.set(rest[0].program_id, NOT_SELECTED)
  return {
    rows: [...labeled, ...notLabeled, ...rest],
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
