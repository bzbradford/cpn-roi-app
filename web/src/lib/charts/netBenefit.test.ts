import { describe, expect, it } from 'vitest'

import roi from '../../test/fixtures/corn-roi.json'
import type { ProgramResult, RoiResponse } from '../api/client'
import {
  describe as describeChart,
  netBenefitHeight,
  netBenefitOption,
  niceStep,
  xAxisRange,
} from './netBenefit'
import { DEFAULT_PALETTE, withAlpha } from './palette'

const results = (roi as RoiResponse).results
type Series = { type: string; data: unknown[]; markArea?: { data: { name?: string; xAxis: number }[][] } }

describe('netBenefitOption', () => {
  const option = netBenefitOption(results, 0.95, DEFAULT_PALETTE) as {
    yAxis: { data: string[] }
    xAxis: { min: number; max: number; name: string }
    series: Series[]
  }

  it('puts the highest expected net benefit at the top', () => {
    // the category axis draws its first item at the bottom
    expect(option.yAxis.data.at(-1)).toBe(results[0]!.program)
    expect(option.yAxis.data[0]).toBe(results.at(-1)!.program)
  })

  it('draws each interval and point from the results', () => {
    const [intervals, points] = option.series
    const last = results.length - 1
    expect(intervals!.data[last]).toEqual([last, results[0]!.net_benefit_low, results[0]!.net_benefit_high])
    expect((points!.data[last] as { value: number[] }).value).toEqual([results[0]!.net_benefit, last])
  })

  it('colors points by profit or loss', () => {
    const points = option.series[1]!.data as { value: number[]; itemStyle: { color: string } }[]
    for (const p of points) {
      expect(p.itemStyle.color).toBe(p.value[0]! >= 0 ? DEFAULT_PALETTE.gain : DEFAULT_PALETTE.loss)
    }
  })

  it('shades "Not profitable" left of zero and "Profitable" right of it', () => {
    const areas = option.series[1]!.markArea!.data
    expect(areas.map((a) => [a[0]!.name, a[0]!.xAxis, a[1]!.xAxis])).toEqual([
      ['Not profitable', option.xAxis.min, 0],
      ['Profitable', 0, option.xAxis.max],
    ])
  })

  it('names the interval level on the axis', () => {
    expect(option.xAxis.name).toContain('95% interval')
  })
})

describe('xAxisRange', () => {
  const r = (low: number, high: number) => ({ net_benefit_low: low, net_benefit_high: high }) as ProgramResult

  it('covers every interval and zero, ending on round ticks', () => {
    const { min, max, step } = xAxisRange([r(-12, 3), r(-4, 18)])
    expect(min).toBeLessThanOrEqual(-12)
    expect(max).toBeGreaterThanOrEqual(18)
    expect(Math.abs(min % step)).toBe(0)
    expect(Math.abs(max % step)).toBe(0)
  })

  it('includes zero when every interval is positive', () => {
    expect(xAxisRange([r(4, 10)]).min).toBe(0)
  })

  it('uses fewer, wider ticks when asked for fewer', () => {
    expect(xAxisRange([r(-100, 80)], 2).step).toBeGreaterThan(xAxisRange([r(-100, 80)], 8).step)
  })
})

describe('niceStep', () => {
  it.each([
    [180, 6, 50],
    [45, 6, 10],
    [9, 4, 2.5],
    [1, 5, 0.2],
  ])('span %d in about %d ticks → %d', (span, ticks, step) => {
    expect(niceStep(span, ticks)).toBe(step)
  })
})

it('shortens the axis title and narrows the labels on a phone', () => {
  const wide = netBenefitOption(results, 0.95, DEFAULT_PALETTE, 900) as { xAxis: { name: string } }
  const phone = netBenefitOption(results, 0.95, DEFAULT_PALETTE, 340) as {
    xAxis: { name: string }
    yAxis: { axisLabel: { width: number; overflow: string } }
  }
  expect(wide.xAxis.name).toContain('95% interval')
  expect(phone.xAxis.name).toBe('Net benefit ($/acre)')
  expect(phone.yAxis.axisLabel.overflow).toBe('break')
  expect(phone.yAxis.axisLabel.width).toBeLessThan(130)
})

it('grows with the number of programs', () => {
  expect(netBenefitHeight(10)).toBeGreaterThan(netBenefitHeight(2))
})

it('describes the chart for screen readers', () => {
  const text = describeChart(results, 95)
  expect(text).toContain(`${results.length} fungicide programs`)
  expect(text).toContain(results[0]!.program)
  expect(describeChart([], 95)).toBe('No programs to show.')
})

it('turns a hex color into rgba', () => {
  expect(withAlpha('#9c4239', 0.1)).toBe('rgba(156, 66, 57, 0.1)')
})
