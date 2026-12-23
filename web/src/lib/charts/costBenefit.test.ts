import { expect, it } from 'vitest'

import roi from '../../test/fixtures/corn-roi.json'
import type { RoiResponse } from '../api/client'
import { costBenefitOption, describeCostBenefit } from './costBenefit'
import { DEFAULT_PALETTE } from './palette'

const results = (roi as RoiResponse).results
type Axis = { min: number; max: number }
const option = costBenefitOption(results, 0.95, DEFAULT_PALETTE) as {
  xAxis: Axis
  yAxis: Axis
  series: { name: string; data: unknown[] }[]
}
const series = (name: string) => option.series.find((s) => s.name === name)!

it('places each program at its total cost and the value of the yield it preserves', () => {
  const points = series('Programs').data as { value: [number, number]; name: string }[]
  const r = results[0]!
  expect(points[0]).toMatchObject({ value: [r.total_cost, r.breakeven_cost], name: r.program })
  // above the diagonal exactly when the expected net benefit is positive
  for (const [i, p] of points.entries()) expect(p.value[1] > p.value[0]).toBe(results[i]!.net_benefit > 0)
})

it('draws the value interval from the net benefit interval', () => {
  const r = results[0]!
  expect(series('Interval').data[0]).toEqual([
    r.total_cost,
    r.net_benefit_low + r.total_cost,
    r.net_benefit_high + r.total_cost,
    0,
  ])
})

it('starts the cost axis at zero and covers every interval', () => {
  expect(option.xAxis.min).toBe(0)
  expect(option.yAxis.min).toBeLessThanOrEqual(
    Math.min(...results.map((r) => r.net_benefit_low + r.total_cost)),
  )
  expect(option.yAxis.max).toBeGreaterThanOrEqual(
    Math.max(...results.map((r) => r.net_benefit_high + r.total_cost)),
  )
})

it('describes the chart for screen readers', () => {
  expect(describeCostBenefit(results)).toContain(`${results.length} programs`)
  expect(describeCostBenefit([])).toBe('No programs to show.')
})

it('draws programs not selected as small gray points without labels', () => {
  const muted = new Set([results[0]!.program_id])
  const o = costBenefitOption(results, 0.95, DEFAULT_PALETTE, 800, muted) as typeof option
  const names = (name: string) =>
    (o.series.find((s) => s.name === name)!.data as { name: string }[]).map((d) => d.name)
  expect(names('Not selected')).toEqual([results[0]!.program])
  expect(names('Programs')).not.toContain(results[0]!.program)
})
