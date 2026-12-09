import { describe, expect, it } from 'vitest'

import sweepFixture from '../../test/fixtures/corn-sweep.json'
import type { SweepResponse } from '../api/client'
import { DEFAULT_PALETTE } from './palette'
import { assignSlots, compareSlots, describeWhatIf, nearestIndex, topPrograms, whatIfOption } from './whatIf'

const sweep = sweepFixture as SweepResponse

describe('assignSlots', () => {
  it('keeps a program’s color while it stays compared, and gives newcomers the free ones', () => {
    const first = assignSlots(new Map(), [10, 20, 30])
    expect([...first]).toEqual([
      [10, 0],
      [20, 1],
      [30, 2],
    ])
    const next = assignSlots(first, [30, 40, 10])
    expect(next.get(30)).toBe(2)
    expect(next.get(10)).toBe(0)
    expect(next.get(40)).toBe(1)
  })

  it('compares no more programs than there are colors', () => {
    expect(assignSlots(new Map(), [1, 2, 3, 4, 5, 6]).size).toBe(4)
  })
})

describe('topPrograms', () => {
  it('picks the best by expected net benefit at the nearest value', () => {
    const i = nearestIndex(sweep.values, 12)
    expect(sweep.values[i]).toBe(10)
    const best = Math.max(...sweep.series.map((s) => s.net_benefit[i]!))
    const top = topPrograms(sweep, 12)
    expect(top).toHaveLength(4)
    expect(sweep.series.find((s) => s.program_id === top[0])!.net_benefit[i]).toBe(best)
  })
})

it('picks the best among checked programs only', () => {
  const top = topPrograms(sweep, 1)
  const muted = new Set([top[0]!])
  expect(topPrograms(sweep, 1, 4, muted)).not.toContain(top[0])
  expect(compareSlots(null, sweep, null, 1, muted).has(top[0]!)).toBe(false)
})

it('follows the user’s picks over the best few, keeping colors', () => {
  const ids = sweep.series.map((s) => s.program_id)
  const auto = compareSlots(null, sweep, null, 1)
  expect(auto.size).toBe(4)
  const picked = compareSlots(auto, sweep, [ids[0]!, ids[1]!], 1)
  expect([...picked.keys()]).toEqual([ids[0], ids[1]])
  expect(compareSlots(picked, null, null, null)).toBe(picked)
})

describe('whatIfOption', () => {
  const slots = compareSlots(null, sweep, null, 1)
  const build = (metric: 'net_benefit' | 'breakeven_probability', width = 800) =>
    whatIfOption(
      { sweep, label: 'Disease severity', unit: '%', current: 1, metric, slots },
      DEFAULT_PALETTE,
      width,
    ) as {
      yAxis: { min: number; max: number; name: string }
      xAxis: { min: number; max: number; name: string }
      series: {
        id: string
        data: [number, number][]
        lineStyle: { color: string }
        endLabel?: { show: boolean }
      }[]
    }

  it('draws a line per program, the compared ones in their colors', () => {
    const option = build('net_benefit')
    expect(option.series).toHaveLength(sweep.series.length)
    for (const [id, slot] of slots) {
      const line = option.series.find((s) => s.id === String(id))!
      expect(line.lineStyle.color).toBe(DEFAULT_PALETTE.series[slot])
    }
    const s0 = sweep.series[0]!
    const line0 = option.series.find((s) => s.id === String(s0.program_id))!
    expect(line0.data[0]).toEqual([sweep.values[0], s0.net_benefit[0]])
    expect(option.xAxis).toMatchObject({ min: 0, max: 50, name: 'Disease severity (%)' })
  })

  it('shows the chance to break even on a 0–100% axis', () => {
    expect(build('breakeven_probability').yAxis).toMatchObject({
      min: 0,
      max: 1,
      name: 'Chance to break even',
    })
  })

  it('names lines at their ends on a wide chart only', () => {
    const compared = (o: ReturnType<typeof build>) => o.series.find((s) => s.endLabel)!.endLabel!.show
    expect(compared(build('net_benefit', 800))).toBe(true)
    expect(compared(build('net_benefit', 360))).toBe(false)
  })

  it('describes the chart for screen readers', () => {
    const text = describeWhatIf({
      sweep,
      label: 'Disease severity',
      unit: '%',
      current: 1,
      metric: 'net_benefit',
      slots,
    })
    expect(text).toMatch(
      /^How the expected net benefit per acre changes as disease severity goes from 0% to 50%\./,
    )
  })
})
