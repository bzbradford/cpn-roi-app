import { expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import tarSpotRoi from '../test/fixtures/corn-tar-spot-roi.json'
import type { RoiResponse } from './api/client'
import { NOT_SELECTED, arrange, unselectedIds } from './compare'
import { isNotLabeled } from './flags'
import { PAY_GROUPS, PAY_LABELS, byPayGroup } from './paying'

const results = (roi as RoiResponse).results
const tarSpot = tarSpotRoi as RoiResponse

it('lists the selected programs first and keeps the others, muted, below', () => {
  const [first, second, third] = results
  const a = arrange(results, { [first!.program_id]: false, [third!.program_id]: false })
  expect(a.rows).toHaveLength(results.length)
  expect(a.rows[0]).toBe(second)
  expect(a.rows.slice(-2)).toEqual([first, third])
  expect(a.selected).not.toContain(first)
  expect([...a.muted]).toEqual([first!.program_id, third!.program_id])
  expect([...a.headings].at(-1)).toEqual([first!.program_id, { text: NOT_SELECTED }])
})

it('puts the selected programs not labeled for the disease named in a section of their own', () => {
  const unlabeled = tarSpot.results.filter(isNotLabeled)
  const [a, b] = unlabeled
  const off = { [tarSpot.results[0]!.program_id]: false, [a!.program_id]: false }
  const got = arrange(tarSpot.results, off, tarSpot.disease)
  // one not labeled and not selected is with the others not selected
  expect(got.rows.slice(-unlabeled.length - 1)).toEqual([...unlabeled.slice(1), tarSpot.results[0], a])
  expect([...got.headings].slice(-2)).toEqual([
    [b!.program_id, { text: 'Not labeled for tar spot' }],
    [tarSpot.results[0]!.program_id, { text: NOT_SELECTED }],
  ])
})

it('treats a program missing from the selection as selected', () => {
  const a = arrange(results, {})
  expect(a.muted.size).toBe(0)
  expect(a.rows).toEqual(results)
})

it('heads each group that has programs, over its first one', () => {
  const groups = byPayGroup(results)
  expect([...arrange(results, {}).headings]).toEqual(
    PAY_GROUPS.filter((g) => groups[g].length).map((g) => [
      groups[g][0]!.program_id,
      { text: PAY_LABELS[g], group: g },
    ]),
  )
  const top = results[0]!
  expect([...arrange([top], {}).headings.values()]).toEqual([
    { text: PAY_LABELS[top.pay_group], group: top.pay_group },
  ])
})

it('lists the ids of the programs not selected', () => {
  expect([...unselectedIds([{ id: 1 }, { id: 2 }, { id: 3 }], { 1: true, 2: false })]).toEqual([2])
})
