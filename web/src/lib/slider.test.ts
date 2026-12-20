import { describe, expect, it } from 'vitest'

import { everyTick, niceTicks, sliderFraction } from './slider'

describe('slider ticks', () => {
  it('marks every so often over a range', () => {
    expect(everyTick(-25, 25, 5)).toEqual([-25, -20, -15, -10, -5, 0, 5, 10, 15, 20, 25])
  })

  it('picks a few round ticks between the ends, a whole number of steps apart', () => {
    expect(niceTicks(1, 400, 1)).toEqual([1, 100, 200, 300, 400])
    expect(niceTicks(0.01, 10, 0.01)).toEqual([0.01, 2, 4, 6, 8, 10])
    expect(niceTicks(0, 50, 0.1)).toEqual([0, 10, 20, 30, 40, 50])
    expect(niceTicks(0.1, 2, 0.1)).toEqual([0.1, 0.5, 1, 1.5, 2])
    expect(niceTicks(100, 300, 1)).toEqual([100, 150, 200, 250, 300])
    expect(niceTicks(30, 40, 10)).toEqual([30, 40])
    expect(niceTicks(0, 40, 1)).toEqual([0, 10, 20, 30, 40])
    expect(niceTicks(5, 5, 1)).toEqual([5])
  })

  it('places a value along the thumb’s travel', () => {
    expect(sliderFraction(0, -25, 25)).toBe(0.5)
    expect(sliderFraction(-30, -25, 25)).toBe(0)
    expect(sliderFraction(400, 1, 400)).toBe(1)
  })
})
