import { describe, expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import corn from '../test/fixtures/corn-spec.json'
import tarSpot from '../test/fixtures/corn-tar-spot-roi.json'
import type { ProgramResult, RoiResponse } from './api/client'
import type { CropSpec } from './catalog'
import { isNotLabeled } from './flags'
import { answerCaution, describeInputs, differences, summarize } from './summary'

const base = roi as RoiResponse
/** A result with its group as the API gives it ($3.00 band) */
const row = (program: string, net: number, low: number, high: number, p: number): ProgramResult => ({
  ...base.results[0]!,
  program,
  net_benefit: net,
  net_benefit_low: low,
  net_benefit_high: high,
  breakeven_probability: p,
  pay_group: net > 3 ? 'expected_to_pay' : net < -3 ? 'not_expected_to_pay' : 'about_breakeven',
  flags: [],
})
const withResults = (results: ProgramResult[]): RoiResponse => ({ ...base, results })
const answer = (...results: ProgramResult[]) => summarize(withResults(results))!

describe('summarize', () => {
  it('sums up the programs expected to pay as ranges', () => {
    const s = answer(
      row('A', 10, -5, 25, 0.8),
      row('B', 6, -9, 13, 0.6),
      row('C', 2, -9, 13, 0.55),
      row('D', -4, -12, 4, 0.2),
    )
    expect(s.headline).toBe(
      '2 of 4 programs are expected to pay, 1 is about break even (within $3/acre) and 1 is not expected to pay.',
    )
    expect([s.returns, s.chances, s.scope]).toEqual([
      '+$6.00 to +$10.00',
      '60–80%',
      'the 2 programs expected to pay',
    ])
    expect(s.certainty).toBe(
      'Not a sure thing: even for those expected to pay, the 95% interval for the average return includes a loss.',
    )
  })

  it('falls back on those about break even, then on all of them', () => {
    const even = answer(row('A', 2, -9, 13, 0.52), row('B', -1, -9, 8, 0.48), row('C', -8, -20, 4, 0.3))
    expect([even.basis, even.returns, even.scope]).toEqual([
      'about_breakeven',
      '−$1.00 to +$2.00',
      'the 2 programs about break even',
    ])
    expect(even.certainty).toBe(
      'A program can still pay in a single field: the chance to break even is 48–52% for the 2 programs about break even.',
    )
    const none = answer(row('A', -4, -9, 1, 0.3), row('B', -6, -9, 2, 0.2))
    expect([none.headline, none.scope, none.options]).toEqual([
      'Neither of the 2 programs is expected to pay.',
      'the 2 programs, none expected to pay',
      null,
    ])
  })

  it('says how many pay on average even at the low end of the interval', () => {
    const [a, b, c] = [row('A', 10, 2, 18, 0.99), row('B', 6, 1, 11, 0.95), row('C', 4, -3, 11, 0.6)]
    expect(answer(a, b, c).certainty).toBe(
      'For 2 of the 3 expected to pay, even the low end of the 95% interval for the average return is above $0; for the rest it includes a loss.',
    )
    expect(answer(a, b).certainty).toMatch(/^For both expected to pay, /)
    expect(answer(a).certainty).toBe(
      'Even the low end of its 95% interval for the average return is above $0.',
    )
  })

  it('handles one program, and none', () => {
    expect(answer(row('A', 4, -1, 9, 0.7)).headline).toBe(
      'The program is expected to pay for itself, by +$4.00/acre.',
    )
    expect(answer(row('A', 1.2, -4, 6, 0.6)).headline).toBe(
      'The program is about break even: +$1.20/acre expected.',
    )
    expect(summarize(withResults([]))).toBeNull()
  })

  it('names no program, in any fixture', () => {
    for (const r of [base, tarSpot as RoiResponse]) {
      const s = summarize(r)!
      const text = [s.headline, s.certainty, s.options, s.scope, answerCaution(s, r, corn as CropSpec)].join(
        ' ',
      )
      for (const { program } of r.results) expect(text).not.toContain(program)
    }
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
    expect(s.shown.some(isNotLabeled)).toBe(false)
    expect(s.headline).toMatch(/programs labeled for tar spot (is|are) /)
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
  expect(s.shown.map((r) => r.program)).toEqual(['B'])
  expect(s.headline).toBe(
    'Neither of the 2 selected programs is expected to pay, but 1 is about break even (within $3/acre).',
  )
  expect(summarize(all, [])).toBeNull()
  expect(summarize(all, [all.results[2]!])!.headline).toBe(
    'Your one selected program isn’t expected to pay for itself at these inputs.',
  )
})

describe('the programs expected to pay as options', () => {
  const choose =
    'Choose based on the diseases you expect, the product label, local price and availability, and rotating modes of action.'

  it('are a set, not a ranking, where they differ by less than each one’s margin', () => {
    const [a, b, c] = [row('A', 10, -5, 25, 0.8), row('B', 7.5, -7, 22, 0.7), row('C', 4, -11, 19, 0.6)]
    expect(answer(a, b, c).options).toBe(
      'The differences among the 3 programs expected to pay are smaller than the uncertainty in each estimate, ' +
        `so treat them as a set of options, not a ranking. ${choose}`,
    )
    expect(answer(a, b).options).toMatch(/^The difference between the 2 programs expected to pay is smaller /)
  })

  it('are said to differ less only as far as it is true', () => {
    const [a, b, c] = [row('A', 30, 20, 40, 1), row('B', 24, 14, 34, 1), row('C', 16, 6, 26, 0.9)]
    expect(differences([a, b, c])).toBe('most')
    expect(answer(a, b, c).options).toMatch(
      /^Most of the differences among the 3 programs expected to pay are /,
    )
    expect(answer(a, c).options).toBe(
      'The expected returns of the 2 programs expected to pay differ by more than the uncertainty in some of the ' +
        'estimates, but return is not the only thing to weigh. Consider also the diseases you expect, the product ' +
        'label, local price and availability, and rotating modes of action.',
    )
  })

  it('get no sentence when fewer than two are expected to pay', () => {
    expect(answer(row('A', 9, -20, 24, 0.5), row('B', 1, -21, 23, 0.5)).options).toBeNull()
  })
})
