import { describe, expect, it } from 'vitest'

import sweepFixture from '../../test/fixtures/corn-sweep.json'
import type { SweepResponse } from '../api/client'
import { DEFAULT_PALETTE } from './palette'
import {
  assignSlots,
  beyondTrials,
  classMarks,
  compareSlots,
  describeWhatIf,
  nearestIndex,
  observed,
  placeLabels,
  topPrograms,
  whatIfNotes,
  whatIfOption,
} from './whatIf'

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
    const i = nearestIndex(sweep.values, 11)
    expect(sweep.values[i]).toBe(10)
    const best = Math.max(...sweep.series.map((s) => s.net_benefit[i]!))
    const top = topPrograms(sweep, 11)
    expect(top).toHaveLength(4)
    expect(sweep.series.find((s) => s.program_id === top[0])!.net_benefit[i]).toBe(best)
  })
})

it('compares a program not labeled for the disease named only when picked, and says so', () => {
  const [best] = topPrograms(sweep, 1)
  const named = {
    ...sweep,
    disease: { id: 'tar-spot', name: 'Tar spot' },
    series: sweep.series.map((s) => ({ ...s, not_labeled: s.program_id === best })),
  }
  expect(topPrograms(named, 1)).not.toContain(best)
  const name = sweep.series.find((s) => s.program_id === best)!.program
  expect(whatIfNotes(named, new Map([[best!, 0]]))[0]).toBe(`Not labeled for tar spot: ${name}.`)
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
    // and a solid overlay for each compared program that runs outside its trials somewhere
    const outside = sweep.series.filter(
      (s) => slots.has(s.program_id) && sweep.values.some((x) => !observed(s, x)),
    )
    expect(option.series).toHaveLength(sweep.series.length + outside.length)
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

// A two-program sweep with known observed ranges, for the out-of-range marks
const ranged: SweepResponse = {
  ...sweep,
  values: [0, 10, 20, 30, 40, 50],
  series: [0, 1].map((k) => ({
    ...sweep.series[k]!,
    program_id: k + 1,
    program: `P${k + 1}`,
    observed_min: k === 0 ? 0 : 5,
    observed_max: k === 0 ? 38.75 : 30,
    net_benefit: [1, 2, 3, 4, 5, 6],
    net_benefit_low: [0, 1, 2, 3, 4, 5],
    net_benefit_high: [2, 3, 4, 5, 6, 7],
    breakeven_probability: [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
    yield_benefit: [1, 1, 1, 1, 1, 1],
  })),
}

describe('outside the trials', () => {
  it('knows which values lie inside a program’s trials', () => {
    const [a, b] = ranged.series
    expect(observed(a!, 38.75)).toBe(true)
    expect(observed(a!, 40)).toBe(false)
    expect(observed(b!, 0)).toBe(false)
    expect(observed({ ...a!, observed_min: null, observed_max: null }, 1e6)).toBe(true)
  })

  it('finds the parts of the axis beyond every program’s trials', () => {
    expect(beyondTrials(ranged)).toEqual([[38.75, 50]])
    expect(beyondTrials({ ...ranged, values: [0, 10, 20] })).toEqual([])
    const noRanges = ranged.series.map((s) => ({ ...s, observed_min: null, observed_max: null }))
    expect(beyondTrials({ ...ranged, series: noRanges })).toEqual([])
  })

  it('dashes a compared line outside its trials, over a solid line inside them, and shades beyond all', () => {
    const slots = new Map([
      [1, 0],
      [2, 1],
    ])
    const option = whatIfOption(
      { sweep: ranged, label: 'Defoliation', unit: '%', current: 7, metric: 'net_benefit', slots },
      DEFAULT_PALETTE,
    ) as {
      series: {
        id: string
        data: [number, number | null][]
        lineStyle: { type?: unknown }
        markArea?: { data: { xAxis: number }[][] }
      }[]
    }
    const solid = option.series.find((s) => s.id === '2-observed')!
    expect(solid.data.map(([, y]) => y)).toEqual([null, 2, 3, 4, null, null])
    expect(option.series.find((s) => s.id === '2')!.lineStyle.type).toEqual([5, 4])
    const area = option.series.find((s) => s.markArea)!.markArea!
    expect(area.data).toEqual([[{ xAxis: 38.75 }, { xAxis: 50 }]])
    expect(whatIfNotes(ranged, slots)).toHaveLength(2)
    expect(whatIfNotes(ranged, new Map())).toEqual(['Shaded: beyond the range of every program’s trials.'])
  })
})

describe('pressure-class marks', () => {
  it('marks the classes on the severity axis only', () => {
    const marks = classMarks(sweep, 'severity')
    expect(marks.map((m) => m.name)).toEqual(['None or trace', 'Low', 'Moderate', 'High'])
    expect(marks.map((m) => m.value)).toEqual(sweep.pressure_classes.map((c) => c.representative_severity))
    expect(classMarks({ ...sweep, vary: 'price' }, 'severity')).toEqual([])
  })

  it('drops labels that would overlap one already placed', () => {
    const marks = [
      { name: 'Yours', value: 2.7 },
      { name: 'None or trace', value: 0.4 },
      { name: 'Moderate', value: 10.7 },
    ]
    // 10 px per unit: "None or trace" at 4 px overlaps "Yours" at 27 px; "Moderate" at 107 px fits
    expect([...placeLabels(marks, 0, 10, 11)]).toEqual([0, 2])
    expect([...placeLabels(marks, 0, 100, 11)]).toEqual([0, 1, 2])
  })

  it('merges the user’s mark with a class at the same value', () => {
    const marks = classMarks(sweep, 'severity')
    const option = whatIfOption(
      {
        sweep,
        label: 'Disease severity',
        unit: '%',
        current: 2.6,
        metric: 'net_benefit',
        slots: compareSlots(null, sweep, null, 2.6),
        marks,
      },
      DEFAULT_PALETTE,
    ) as { series: { markLine?: { data: { xAxis?: number; label: { formatter: string } }[] } }[] }
    const lines = option.series.find((s) => s.markLine)!.markLine!.data.filter((d) => d.xAxis !== undefined)
    expect(lines.map((d) => d.label.formatter).sort()).toEqual(
      ['High', 'Low · yours', 'Moderate', 'None or trace'].sort(),
    )
  })
})
