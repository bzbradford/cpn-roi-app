import { describe, expect, it } from 'vitest'

import alfalfa from '../test/fixtures/alfalfa-spec.json'
import corn from '../test/fixtures/corn-spec.json'
import cornRoi from '../test/fixtures/corn-roi.json'
import tarSpotRoi from '../test/fixtures/corn-tar-spot-roi.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { RoiResponse } from './api/client'
import type { CropSpec } from './catalog'
import {
  classCaution,
  classCount,
  classDetail,
  describeClass,
  findClass,
  otherClassesNote,
  payingByClass,
  scaleLine,
  severityFor,
  severityInput,
  type ClassPaying,
} from './pressure'

const cornSpec = corn as CropSpec
const soySpec = soybean as CropSpec
const alfSpec = alfalfa as CropSpec
const [none, low, moderate, high] = cornSpec.pressure_classes

describe('class labels', () => {
  it('says where a class is calculated and how many trials it holds', () => {
    expect(classDetail(low!, '%')).toBe(
      `Averages its ${low!.trials} trials · median ${low!.representative_severity}%`,
    )
    expect(describeClass(high!)).toBe('high disease pressure (20% or more)')
  })

  it('says what the severity measures', () => {
    expect(scaleLine(soySpec, severityInput(soySpec)!)).toBe(
      'White mold disease index (DIX, 0–100) in a non-treated field',
    )
    const unnamed = { ...alfSpec, severity_scale: null }
    expect(scaleLine(unnamed, severityInput(alfSpec)!)).toBe('Defoliation (%) in a non-treated field')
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
    expect(severityFor(cornSpec, 'high', 3)).toBe(36.6)
    expect(severityFor(cornSpec, 'custom', 3)).toBe(3)
  })
})

describe('results by class', () => {
  const roi = cornRoi as RoiResponse

  it('counts the checked programs expected to pay in each class', () => {
    const counts = payingByClass(roi, cornSpec.pressure_classes)
    expect(counts.map((c) => [c.klass.id, c.paying, c.count])).toEqual(
      roi.by_pressure_class.map((c) => [
        c.pressure_class,
        c.pay_group_counts.expected_to_pay,
        roi.results.length,
      ]),
    )
    const [first, second] = roi.by_pressure_class.at(-1)!.pay_groups.expected_to_pay
    const muted = new Set([first!, second!])
    const high = payingByClass(roi, cornSpec.pressure_classes, muted).at(-1)!
    expect([high.paying, high.count]).toEqual([
      roi.by_pressure_class.at(-1)!.pay_group_counts.expected_to_pay - 2,
      roi.results.length - 2,
    ])
  })

  it('says where programs would pay when none does at the user’s pressure', () => {
    const at = (paying: number[]): ClassPaying[] =>
      cornSpec.pressure_classes.map((klass, i) => ({ klass, paying: paying[i]!, count: 19 }))
    expect(otherClassesNote(at([0, 0, 0, 11]), 'low')).toBe(
      'Some are expected to pay at other disease pressure: 11 of 19 at high pressure (20% or more).',
    )
    expect(otherClassesNote(at([0, 0, 2, 11]), null)).toBe(
      'Some are expected to pay at other disease pressure: 2 of 19 at moderate pressure (5–20%) and 11 of 19 at high pressure (20% or more).',
    )
    expect(otherClassesNote(at([0, 0, 0, 0]), 'low')).toBe(
      'None is expected to pay in any disease-pressure class at these yields, prices and costs.',
    )
    expect(otherClassesNote([], 'low')).toBeNull()
    expect(none).toBeDefined()
  })
})

it('cautions when the chosen class holds few trials', () => {
  const [, soyLow] = soySpec.pressure_classes
  expect(classCaution(soyLow)).toBe(
    'Only 3 trials had low disease pressure (5–20 DIX), so the estimates there lean on the trials either side.',
  )
  expect(classCaution(low)).toBeNull()
  expect(classCaution(null)).toBeNull()
})

it('counts harvests, and the trials they come from, where a class counts those', () => {
  expect(classCount({ trials: 4, from_trials: 2 })).toBe('4 harvests from 2 trials')
  expect(classCount({ trials: 1, from_trials: 1 })).toBe('1 harvest from 1 trial')
  expect(classCount({ trials: 1, from_trials: null })).toBe('1 trial')
})

it('counts only the programs labeled for the disease named, as the API’s summary does', () => {
  const result = tarSpotRoi as RoiResponse
  for (const [i, c] of payingByClass(result, cornSpec.pressure_classes).entries()) {
    expect(c.count).toBe(result.by_pressure_class[i]!.programs)
    expect(c.paying).toBe(result.by_pressure_class[i]!.pay_group_counts.expected_to_pay)
  }
})
