import { describe, expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import corn from '../test/fixtures/corn-spec.json'
import tarSpot from '../test/fixtures/corn-tar-spot-roi.json'
import type { ProgramResult, RoiResponse } from './api/client'
import type { CropSpec } from './catalog'
import { isNotLabeled } from './flags'
import { describeInputs, summarize } from './summary'

const base = roi as RoiResponse
const row = (program: string, net: number, low: number, high: number, p: number): ProgramResult => ({
  ...base.results[0]!,
  program,
  net_benefit: net,
  net_benefit_low: low,
  net_benefit_high: high,
  breakeven_probability: p,
})
const withResults = (results: ProgramResult[]): RoiResponse => ({ ...base, results })

describe('summarize', () => {
  it('counts programs expected to pay and names the best', () => {
    const s = summarize(
      withResults([row('A', 10, -5, 25, 0.8), row('B', 2, -9, 13, 0.6), row('C', -4, -12, 4, 0.2)]),
    )!
    expect(s.paying.map((r) => r.program)).toEqual(['A', 'B'])
    expect(s.best.program).toBe('A')
    expect(s.headline).toBe('2 of 3 programs are expected to pay for themselves at these inputs.')
    expect(s.certainty).toMatch(
      /^Not a sure thing: every program’s 95% interval for its average return includes a loss\. .*80% \(A\)/,
    )
  })

  it('says which pay on average even at the low end of the interval', () => {
    const s = summarize(
      withResults([row('A', 10, 2, 18, 0.99), row('B', 6, 1, 11, 0.95), row('C', 1, -3, 5, 0.6)]),
    )!
    expect(s.clear).toHaveLength(2)
    expect(s.certainty).toBe('2 are expected to pay on average even at the low end of their 95% intervals.')
  })

  it('finds the likeliest separately from the best', () => {
    const s = summarize(withResults([row('A', 10, -20, 40, 0.7), row('B', 8, -2, 18, 0.9)]))!
    expect(s.likeliest.program).toBe('B')
  })

  it('says so when nothing pays, and handles one program', () => {
    expect(summarize(withResults([row('A', -1, -5, 3, 0.3), row('B', -2, -6, 2, 0.2)]))!.headline).toBe(
      'No program is expected to pay for itself at these inputs.',
    )
    expect(summarize(withResults([row('A', 4, -1, 9, 0.7)]))!.headline).toBe(
      'The program is expected to pay for itself, by +$4.00/acre.',
    )
    expect(summarize(withResults([]))).toBeNull()
  })
})

describe('with a disease named, programs not labeled for it', () => {
  const real = tarSpot as RoiResponse
  const unlabeled = real.results.filter(isNotLabeled)

  it('are not counted in the answer, though their returns are the highest', () => {
    expect(unlabeled.map((r) => r.program)).toContain('Quadris (foliar)')
    expect(unlabeled[0]!.net_benefit).toBeGreaterThan(0)
    const s = summarize(real)!
    expect(s.count).toBe(real.results.length - unlabeled.length)
    expect(isNotLabeled(s.best) || isNotLabeled(s.likeliest)).toBe(false)
    expect(s.headline).toBe('No program labeled for tar spot is expected to pay for itself at these inputs.')
  })

  it('are named as such when nothing else is selected', () => {
    expect(summarize(real, unlabeled)!.headline).toBe(
      'None of the selected programs is labeled for tar spot.',
    )
    expect(summarize(real, unlabeled.slice(0, 1))!.headline).toBe(
      'Your one selected program is not labeled for tar spot.',
    )
  })
})

it('describes the inputs behind a result, the disease pressure by its class', () => {
  expect(describeInputs(base, corn as CropSpec)).toBe(
    '180 bu/acre · $5.00/bu · moderate disease pressure (5–20%)',
  )
  const custom: RoiResponse = {
    ...base,
    severity_given_as: 'value',
    pressure_class: null,
    inputs: { ...base.inputs, severity: 3 },
  }
  expect(describeInputs(custom, corn as CropSpec)).toBe('180 bu/acre · $5.00/bu · disease severity 3%')
})

it('names the main disease, when one was named, just before the pressure', () => {
  const named: RoiResponse = { ...base, disease: { id: 'tar-spot', name: 'Tar spot' } }
  expect(describeInputs(named, corn as CropSpec)).toBe(
    '180 bu/acre · $5.00/bu · main disease tar spot · moderate disease pressure (5–20%)',
  )
  expect(describeInputs({ ...base, disease: null }, corn as CropSpec)).not.toMatch(/main disease/)
})

it('answers for the selected programs only', () => {
  const all = withResults([row('A', 10, -5, 25, 0.8), row('B', 2, -9, 13, 0.6), row('C', -4, -12, 4, 0.2)])
  const selected = all.results.slice(1)
  const s = summarize(all, selected)!
  expect(s.best.program).toBe('B')
  expect(s.headline).toBe('1 of 2 selected programs are expected to pay for themselves at these inputs.')
  expect(summarize(all, [])).toBeNull()
  expect(summarize(all, [all.results[2]!])!.headline).toBe(
    'Your one selected program isn’t expected to pay for itself at these inputs.',
  )
})
