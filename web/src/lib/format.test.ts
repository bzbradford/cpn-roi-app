import { expect, it } from 'vitest'

import {
  formatDollarRange,
  formatDollars,
  formatNumber,
  formatProbability,
  formatProbabilityRange,
  formatSignedDollars,
  formatTickDollars,
  formatWithUnit,
} from './format'

it('formats dollars to the cent', () => {
  expect(formatDollars(3.23)).toBe('$3.23')
  expect(formatDollars(-13.72)).toBe('−$13.72')
})

it('never rounds a probability to certainty', () => {
  expect(formatProbability(0.8187)).toBe('82%')
  expect(formatProbability(0.996)).toBe('>99%')
  expect(formatProbability(0.004)).toBe('<1%')
})

it('formats yields to two decimals at most', () => {
  expect(formatNumber(3.937)).toBe('3.94')
  expect(formatNumber(9)).toBe('9')
  expect(formatNumber(0.0683)).toBe('0.068')
})

it('signs gains and losses', () => {
  expect(formatSignedDollars(12.594)).toBe('+$12.59')
  expect(formatSignedDollars(-3.18)).toBe('−$3.18')
  expect(formatSignedDollars(0.001)).toBe('$0.00')
})

it('drops whole cents on axis ticks only', () => {
  expect(formatTickDollars(20)).toBe('$20')
  expect(formatTickDollars(-2.5)).toBe('−$2.50')
})

it('writes a value with its unit', () => {
  expect(formatWithUnit(5, '%')).toBe('5%')
  expect(formatWithUnit(180, 'bu/acre')).toBe('180 bu/acre')
  expect(formatWithUnit(5, '$/bu')).toBe('$5.00/bu')
  expect(formatWithUnit(150, 'RFQ')).toBe('150 RFQ')
})

it('writes every negative with a true minus sign', () => {
  expect(formatNumber(-0.028)).toBe('−0.028')
  expect(formatNumber(-12.5)).toBe('−12.5')
  expect(formatDollars(-3)).toBe('−$3.00')
})

it('gives a range as the list shows its ends, or one value when they read the same', () => {
  expect(formatDollarRange([5.54, 3.41, 4])).toBe('+$3.41 to +$5.54')
  expect(formatDollarRange([-2.9, 1])).toBe('−$2.90 to +$1.00')
  expect(formatDollarRange([4.121, 4.119])).toBe('+$4.12')
  expect(formatProbabilityRange([0.56, 0.514])).toBe('51–56%')
  expect(formatProbabilityRange([0.512, 0.514])).toBe('51%')
  expect(formatProbabilityRange([0.001, 0.04])).toBe('<1% to 4%')
})
