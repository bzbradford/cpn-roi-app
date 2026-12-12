import { describe, expect, it } from 'vitest'

import alfalfa from '../test/fixtures/alfalfa-spec.json'
import corn from '../test/fixtures/corn-spec.json'
import sweepFixture from '../test/fixtures/corn-sweep.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { RoiRequest, SweepResponse } from './api/client'
import type { CropSpec } from './catalog'
import {
  classCaution,
  classDetail,
  className,
  classRange,
  classSweepRequest,
  describeClass,
  findClass,
  otherClassesNote,
  payingByClass,
  severityFor,
  severityInput,
  type ClassPaying,
} from './pressure'

const cornSpec = corn as CropSpec
const soySpec = soybean as CropSpec
const alfSpec = alfalfa as CropSpec
const [none, low, moderate, high] = cornSpec.pressure_classes

describe('class labels', () => {
  it('names a class without the range in its label', () => {
    expect(cornSpec.pressure_classes.map(className)).toEqual(['None or trace', 'Low', 'Moderate', 'High'])
    expect(soySpec.pressure_classes.map(className)).toEqual(['None or trace', 'Low', 'Moderate or high'])
  })

  it('gives each class’s range on the crop’s scale', () => {
    expect(cornSpec.pressure_classes.map((c) => classRange(c, '%'))).toEqual([
      'under 1%',
      '1–5%',
      '5–20%',
      '20% or more',
    ])
    expect(soySpec.pressure_classes.map((c) => classRange(c, 'DIX'))).toEqual([
      'under 5 DIX',
      '5–20 DIX',
      '20 DIX or more',
    ])
    expect(alfSpec.pressure_classes.map((c) => classRange(c, '%'))).toEqual([
      'under 5%',
      '5–15%',
      '15% or more',
    ])
  })

  it('says where a class is calculated and how many trials it holds', () => {
    expect(classDetail(low!, '%')).toBe('Calculated at 2.7% · 62 trials')
    expect(describeClass(high!, '%')).toBe('high disease pressure (20% or more)')
  })
})

describe('choosing a class', () => {
  it('finds the severity input and a class by id', () => {
    expect(severityInput(cornSpec)?.label).toBe('Disease severity')
    expect(severityInput(alfSpec)?.label).toBe('Defoliation')
    expect(severityInput({ ...cornSpec, pressure_classes: [] })).toBeNull()
    expect(findClass(cornSpec, 'moderate')).toBe(moderate)
    expect(findClass(cornSpec, 'custom')).toBeNull()
  })

  it('sets the class’s severity, or keeps a custom value', () => {
    expect(severityFor(cornSpec, 'high', 3)).toBe(41.5)
    expect(severityFor(cornSpec, 'custom', 3)).toBe(3)
  })
})

describe('results by class', () => {
  const request: RoiRequest = {
    inputs: { yield: 180, price: 5, application_cost: 10 },
    pressure_class: 'low',
    costs: { '1': 25 },
  }

  it('sweeps the classes’ severities, everything else as asked', () => {
    expect(classSweepRequest(request, cornSpec)).toEqual({
      inputs: { yield: 180, price: 5, application_cost: 10 },
      costs: { '1': 25 },
      vary: 'severity',
      values: [0.4, 2.7, 10.7, 41.5],
    })
    const custom = { ...request, pressure_class: undefined, inputs: { ...request.inputs, severity: 3 } }
    expect(classSweepRequest(custom, cornSpec)?.inputs).not.toHaveProperty('severity')
    expect(classSweepRequest(null, cornSpec)).toBeNull()
  })

  it('counts the checked programs expected to pay in each class', () => {
    const sweep: SweepResponse = { ...(sweepFixture as SweepResponse), values: [0.4, 2.7, 10.7, 41.5] }
    sweep.series = sweep.series.slice(0, 3).map((s, k) => ({ ...s, net_benefit: [-5, -2, k - 1, 4 + k] }))
    const counts = payingByClass(sweep, cornSpec.pressure_classes)
    expect(counts.map((c) => [c.klass.id, c.paying, c.count])).toEqual([
      ['none-or-trace', 0, 3],
      ['low', 0, 3],
      ['moderate', 1, 3],
      ['high', 3, 3],
    ])
    const muted = new Set([sweep.series[2]!.program_id])
    expect(payingByClass(sweep, cornSpec.pressure_classes, muted).map((c) => c.paying)).toEqual([0, 0, 0, 2])
  })

  it('says where programs would pay when none does at the user’s pressure', () => {
    const at = (paying: number[]): ClassPaying[] =>
      cornSpec.pressure_classes.map((klass, i) => ({ klass, paying: paying[i]!, count: 19 }))
    expect(otherClassesNote(at([0, 0, 0, 11]), 'low', '%')).toBe(
      'Expected to pay at other disease pressure: 11 of 19 at high pressure (20% or more).',
    )
    expect(otherClassesNote(at([0, 0, 2, 11]), null, '%')).toBe(
      'Expected to pay at other disease pressure: 2 of 19 at moderate pressure (5–20%) and 11 of 19 at high pressure (20% or more).',
    )
    expect(otherClassesNote(at([0, 0, 0, 0]), 'low', '%')).toBe(
      'None is expected to pay in any disease-pressure class at these yields, prices and costs.',
    )
    expect(otherClassesNote([], 'low', '%')).toBeNull()
    expect(none).toBeDefined()
  })
})

it('cautions when the chosen class holds few trials', () => {
  const [, soyLow] = soySpec.pressure_classes
  expect(classCaution(soyLow, 'DIX')).toBe(
    'Only 3 trials had low disease pressure (5–20 DIX), so the estimates there lean on the trials either side.',
  )
  expect(classCaution(low, '%')).toBeNull()
  expect(classCaution(null, '%')).toBeNull()
})
