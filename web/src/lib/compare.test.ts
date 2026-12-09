import { expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import type { RoiResponse } from './api/client'
import { arrange, uncheckedIds } from './compare'

const results = (roi as RoiResponse).results

it('ranks the checked programs first and keeps the unchecked ones, muted, below', () => {
  const [first, second, third] = results
  const a = arrange(results, { [first!.program_id]: false, [third!.program_id]: false })
  expect(a.rows).toHaveLength(results.length)
  expect(a.rows[0]).toBe(second)
  expect(a.rows.slice(-2)).toEqual([first, third])
  expect(a.checked).not.toContain(first)
  expect([...a.muted]).toEqual([first!.program_id, third!.program_id])
})

it('treats a program missing from the selection as checked', () => {
  expect(arrange(results, {}).muted.size).toBe(0)
})

it('lists the unchecked program ids', () => {
  expect([...uncheckedIds([{ id: 1 }, { id: 2 }, { id: 3 }], { 1: true, 2: false })]).toEqual([2])
})
