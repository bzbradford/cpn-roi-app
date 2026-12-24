import { describe, expect, it } from 'vitest'

import roi from '../../test/fixtures/corn-roi.json'
import tarSpotRoi from '../../test/fixtures/corn-tar-spot-roi.json'
import type { ProgramResult, RoiResponse } from '../api/client'
import { arrange } from '../compare'
import { formatProbability } from '../format'
import {
  ROW_HEIGHT,
  bandSegments,
  describe as describeChart,
  netBenefitHeight,
  programsHeight,
  wrappedLines,
  netBenefitOption,
  niceStep,
  xAxisRange,
} from './netBenefit'
import { DEFAULT_PALETTE, withAlpha } from './palette'

const results = (roi as RoiResponse).results
type Series = { type: string; data: unknown[]; markArea?: { data: { name?: string; xAxis: number }[][] } }

describe('netBenefitOption', () => {
  const option = netBenefitOption(results, 0.95, DEFAULT_PALETTE) as {
    yAxis: { data: string[]; axisLabel: { formatter?: (v: string, i: number) => string } }[]
    xAxis: { min: number; max: number; name: string }
    series: Series[]
  }
  const series = option.series[0]!

  it('puts the highest expected net benefit at the top', () => {
    // the category axis draws its first item at the bottom
    expect(option.yAxis[0]!.data.at(-1)!.startsWith(results[0]!.program)).toBe(true)
    expect(option.yAxis[0]!.data[0]!.startsWith(results.at(-1)!.program)).toBe(true)
  })

  it('draws each estimate and interval from the results', () => {
    const last = results.length - 1
    const r = results[0]!
    expect(series.data[last]).toEqual([
      last,
      r.net_benefit,
      r.net_benefit_low,
      r.net_benefit_high,
      r.net_benefit_inner_low,
      r.net_benefit_inner_high,
      0, // selected
      0, // labeled
    ])
    // the inner (80%) interval lies inside the outer (95%) one
    expect(r.net_benefit_low).toBeLessThan(r.net_benefit_inner_low)
    expect(r.net_benefit_inner_high).toBeLessThan(r.net_benefit_high)
  })

  it('shows each program’s chance to break even on the right', () => {
    const right = option.yAxis[1]!
    const last = results.length - 1
    expect(right.axisLabel.formatter!('', last)).toBe(formatProbability(results[0]!.breakeven_probability))
  })

  it('labels "Not profitable" left of zero and "Profitable" right of it', () => {
    const areas = series.markArea!.data
    expect(areas.map((a) => [a[0]!.name, a[0]!.xAxis, a[1]!.xAxis])).toEqual([
      ['◂ Not profitable', option.xAxis.min, 0],
      ['Profitable ▸', 0, option.xAxis.max],
    ])
  })

  it('names the interval level on the axis', () => {
    expect(option.xAxis.name).toContain('80% (darker) and 95% intervals')
  })
})

describe('bandSegments', () => {
  it('splits an interval at zero into its loss and gain parts', () => {
    expect(bandSegments(-5, 8)).toEqual([
      [-5, 0, 'loss'],
      [0, 8, 'gain'],
    ])
    expect(bandSegments(2, 8)).toEqual([[2, 8, 'gain']])
    expect(bandSegments(-9, -1)).toEqual([[-9, -1, 'loss']])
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

  it('keeps a tick either side of zero when every interval is on one side', () => {
    const positive = xAxisRange([r(4, 10)])
    expect(positive.min).toBe(-positive.step)
    const negative = xAxisRange([r(-10, -4)])
    expect(negative.max).toBe(negative.step)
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
    yAxis: { axisLabel: { width: number; overflow: string } }[]
  }
  expect(wide.xAxis.name).toBe('Expected net benefit ($/acre), with 80% (darker) and 95% intervals')
  expect(phone.xAxis.name).toBe('Net benefit ($/acre), 80% and 95% intervals')
  expect(phone.yAxis[0]!.axisLabel.overflow).toBe('break')
  expect(phone.yAxis[0]!.axisLabel.width).toBeLessThan(130)
})

it('grows with the number of programs, and with labels that wrap on a phone', () => {
  expect(netBenefitHeight(results)).toBeGreaterThan(netBenefitHeight(results.slice(0, 2)))
  expect(netBenefitHeight(results, 340)).toBeGreaterThan(netBenefitHeight(results, 900))
})

it('names every program: no label is dropped for want of room', () => {
  const phone = netBenefitOption(results, 0.95, DEFAULT_PALETTE, 340) as {
    yAxis: { data: string[]; axisLabel: { interval: number } }[]
  }
  expect(phone.yAxis.map((a) => a.axisLabel.interval)).toEqual([0, 0])
  expect(phone.yAxis[0]!.data).toHaveLength(results.length)
})

it.each([
  ['Tilt', 100, 1],
  ['Xyway LFR (at planting) fb Lucento (foliar) *', 102, 3],
])('wraps %s into %d px on %d lines', (text, width, lines) => {
  expect(wrappedLines(text, width, 11)).toBe(lines)
})

it('describes the chart for screen readers', () => {
  const text = describeChart(results, 95)
  expect(text).toContain(`${results.length} fungicide programs`)
  for (const r of results) expect(text).not.toContain(r.program) // none singled out
  expect(describeChart([], 95)).toBe('No programs to show.')
})

it('turns a hex color into rgba', () => {
  expect(withAlpha('#9c4239', 0.1)).toBe('rgba(156, 66, 57, 0.1)')
})

it('grays out the programs not selected', () => {
  const muted = new Set([results[0]!.program_id])
  const order = [...results.slice(1), results[0]!]
  const option = netBenefitOption(order, 0.95, DEFAULT_PALETTE, 800, muted) as {
    yAxis: { data: string[]; axisLabel: { color: (v: string, i: number) => string } }[]
    series: { data: number[][] }[]
  }
  // the bottom row (first in the category axis) is the program not selected
  expect(option.yAxis[0]!.data[0]).toBe(results[0]!.program)
  expect(option.series[0]!.data[0]![6]).toBe(1)
  expect(option.yAxis[0]!.axisLabel.color('', 0)).toBe(DEFAULT_PALETTE.muted)
  expect(option.yAxis[0]!.axisLabel.color('', 1)).toBe(DEFAULT_PALETTE.ink)
})

it('gives each section heading a row of its own, and marks the programs not labeled', () => {
  const tarSpot = tarSpotRoi as RoiResponse
  const [first] = tarSpot.results
  const { rows, muted, headings } = arrange(tarSpot.results, { [first!.program_id]: false }, tarSpot.disease)
  const option = netBenefitOption(rows, 0.95, DEFAULT_PALETTE, 800, muted, 0.8, headings) as {
    yAxis: { data: string[]; axisLabel: { formatter?: (v: string, i: number) => string } }[]
    tooltip: { formatter: (p: { dataIndex: number }) => string }
    series: {
      data: number[][]
      renderItem: (p: unknown, api: unknown) => { silent?: boolean; children: { style: { text?: string } }[] }
    }[]
  }
  const { data } = option.series[0]!
  const sections = option.series[1]!
  expect(data).toHaveLength(rows.length + headings.size)
  expect(netBenefitHeight(rows, 800, headings)).toBe(netBenefitHeight(rows) + headings.size * ROW_HEIGHT)
  // bottom first: the program not selected, its heading, the three not labeled, theirs, the rest
  expect(option.yAxis[0]!.data[0]).toContain(first!.program)
  expect([1, 5].map((i) => option.yAxis[0]!.data[i])).toEqual(['', ''])
  expect(data.map((d) => d[7]).slice(0, 7)).toEqual([0, 0, 1, 1, 1, 0, 0])
  // a heading has no chance to break even and no tooltip
  expect(option.yAxis[1]!.axisLabel.formatter!('', 1)).toBe('')
  expect(option.tooltip.formatter({ dataIndex: 1 })).toBe('')
  expect(sections.data.slice(0, 2)).toEqual([
    [0, 1],
    [0, 5],
  ])
  const drawn = sections.data.map((row) =>
    sections.renderItem(
      {},
      { value: (d: number) => row[d]!, coord: () => [0, 100], size: () => [0, 34], getWidth: () => 800 },
    ),
  )
  expect(drawn.map((g) => g.children[2]!.style.text)).toEqual(
    [...headings.values()].map((h) => h.text).reverse(),
  )
})

it('holds the chart’s place from the program names alone, at the height it will have', () => {
  const rows = (roi as RoiResponse).results
  for (const width of [340, 800])
    expect(
      programsHeight(
        rows.map((r) => r.program),
        width,
        0,
      ),
    ).toBe(netBenefitHeight(rows, width))
})
