import { expect, it } from 'vitest'

import { formatDollars, formatNumber, formatProbability } from './format'

it('formats dollars to the cent', () => {
  expect(formatDollars(3.23)).toBe('$3.23')
  expect(formatDollars(-13.72)).toBe('-$13.72')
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
