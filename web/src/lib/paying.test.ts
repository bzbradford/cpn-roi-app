import { expect, it } from 'vitest'

import tarSpotRoi from '../test/fixtures/corn-tar-spot-roi.json'
import type { PayGroup, ProgramResult, RoiResponse } from './api/client'
import { isNotLabeled } from './flags'
import { PAY_GROUPS, byPayGroup, countGroups } from './paying'

/** p, e, n: a program expected to pay, about break even, not expected to pay */
const GROUP: Record<string, PayGroup> = {
  p: 'expected_to_pay',
  e: 'about_breakeven',
  n: 'not_expected_to_pay',
}
const programs = (groups: string) => [...groups].map((g) => ({ pay_group: GROUP[g] }) as ProgramResult)

it('groups results as the API counts them: its rule, not one of the web’s', () => {
  const result = tarSpotRoi as RoiResponse
  const groups = byPayGroup(result.results.filter((r) => !isNotLabeled(r)))
  for (const g of PAY_GROUPS) expect(groups[g]).toHaveLength(result.pay_group_counts[g])
})

it.each([
  [
    'ppen',
    '2 of 4 programs are expected to pay, 1 is about break even (within $3/acre) and 1 is not expected to pay',
  ],
  [
    'penn',
    '1 of 4 programs is expected to pay, 1 is about break even (within $3/acre) and 2 are not expected to pay',
  ],
  ['ppn', '2 of 3 programs are expected to pay and 1 is not'],
  ['ppe', '2 of 3 programs are expected to pay and 1 is about break even (within $3/acre)'],
  ['een', 'None of the 3 programs is expected to pay, but 2 are about break even (within $3/acre)'],
  ['en', 'Neither of the 2 programs is expected to pay, but 1 is about break even (within $3/acre)'],
  ['ppp', 'All 3 programs are expected to pay'],
  ['pp', 'Both programs are expected to pay'],
  ['eee', 'All 3 programs are about break even (within $3/acre)'],
  ['nnn', 'None of the 3 programs is expected to pay'],
])('counts %s', (groups, text) => {
  expect(countGroups(programs(groups), { band: 3 })).toBe(text)
})
