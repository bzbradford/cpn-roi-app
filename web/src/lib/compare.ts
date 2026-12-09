/**
 * Checked and unchecked programs in the results. A grower may only have some products to hand: the checked
 * ones are the answer, ranked first; the unchecked ones stay visible for reference, muted, below them.
 */
import type { ProgramResult } from './api/client'
import type { Selection } from './inputs'

export interface Arranged {
  /** Every result: checked ones by rank, then unchecked ones by rank */
  rows: ProgramResult[]
  /** The checked results, by rank */
  checked: ProgramResult[]
  /** Ids of the unchecked results */
  muted: ReadonlySet<number>
}

export function arrange(results: ProgramResult[], selected: Selection): Arranged {
  const checked = results.filter((r) => selected[r.program_id] !== false)
  const unchecked = results.filter((r) => selected[r.program_id] === false)
  return { rows: [...checked, ...unchecked], checked, muted: new Set(unchecked.map((r) => r.program_id)) }
}

/** Ids of the unchecked programs */
export function uncheckedIds(programs: { id: number }[], selected: Selection): ReadonlySet<number> {
  return new Set(programs.filter((p) => selected[p.id] === false).map((p) => p.id))
}
