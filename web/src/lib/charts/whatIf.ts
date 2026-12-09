import type { SweepResponse, SweepSeries } from '../api/client'
import { formatDollars, formatProbability, formatTickDollars, formatWithUnit } from '../format'
import type { EChartsCoreOption } from './echarts'
import { escapeHtml, niceRange } from './netBenefit'
import { withAlpha, type Palette } from './palette'

export const WHAT_IF_HEIGHT = 380
/** Programs drawn in color at once: the palette's series colors, every pair distinct */
export const MAX_COMPARED = 4

export type WhatIfMetric = 'net_benefit' | 'breakeven_probability'

/**
 * Color slots that follow the program, not its rank: a program keeps its slot while it stays compared,
 * and a newly compared one takes the lowest free slot.
 */
export function assignSlots(previous: ReadonlyMap<number, number>, ids: number[], slots = MAX_COMPARED) {
  const next = new Map<number, number>()
  for (const id of ids) {
    const slot = previous.get(id)
    if (slot !== undefined && slot < slots) next.set(id, slot)
  }
  const taken = new Set(next.values())
  for (const id of ids) {
    if (next.has(id)) continue
    const free = [...Array(slots).keys()].find((s) => !taken.has(s))
    if (free === undefined) break
    next.set(id, free)
    taken.add(free)
  }
  return next
}

/**
 * The compared programs' color slots: the user's picks (or, with none, the best few checked programs at
 * `current`), keeping each program's slot from `previous`
 */
export function compareSlots(
  previous: ReadonlyMap<number, number> | null,
  sweep: SweepResponse | null,
  picked: number[] | null,
  current: number | null,
  muted: ReadonlySet<number> = new Set(),
): ReadonlyMap<number, number> {
  if (!sweep) return previous ?? assignSlots(new Map(), [])
  const present = new Set(sweep.series.map((s) => s.program_id))
  const ids = picked ?? topPrograms(sweep, current ?? sweep.values[0] ?? 0, MAX_COMPARED, muted)
  return assignSlots(
    previous ?? new Map(),
    ids.filter((id) => present.has(id)),
  )
}

/**
 * The programs to compare by default: the best `n` by expected net benefit at the value nearest `at`,
 * leaving out `muted` (unchecked) ones
 */
export function topPrograms(
  sweep: SweepResponse,
  at: number,
  n = MAX_COMPARED,
  muted: ReadonlySet<number> = new Set(),
): number[] {
  const i = nearestIndex(sweep.values, at)
  return sweep.series
    .filter((s) => !muted.has(s.program_id))
    .sort((a, b) => (b.net_benefit[i] ?? 0) - (a.net_benefit[i] ?? 0))
    .slice(0, n)
    .map((s) => s.program_id)
}

export function nearestIndex(values: number[], at: number): number {
  let best = 0
  values.forEach((v, i) => {
    if (Math.abs(v - at) < Math.abs((values[best] ?? 0) - at)) best = i
  })
  return best
}

export interface WhatIfInput {
  sweep: SweepResponse
  /** The varied input's label and unit, for the axis */
  label: string
  unit: string
  /** The user's current value of the varied input, marked on the chart */
  current: number | null
  metric: WhatIfMetric
  /** Compared programs, by id, with their color slot */
  slots: ReadonlyMap<number, number>
}

/**
 * How each program's expected net benefit (or chance to break even) changes as one input varies. The
 * compared programs are drawn in color and named at the line ends; the others stay as faint context.
 */
export function whatIfOption(input: WhatIfInput, palette: Palette, width = 800): EChartsCoreOption {
  const { sweep, label, unit, current, metric, slots } = input
  const narrow = width < 560
  const fontSize = narrow ? 11 : 12
  const probability = metric === 'breakeven_probability'
  const compared = sweep.series.filter((s) => slots.has(s.program_id))
  const others = sweep.series.filter((s) => !slots.has(s.program_id))
  const values = (s: SweepSeries) => s[metric]
  const all = sweep.series.flatMap(values)
  const range = probability
    ? { min: 0, max: 1, step: 0.25 }
    : niceRange(Math.min(...all), Math.max(...all), 5)
  const xMin = sweep.values[0] ?? 0
  const xMax = sweep.values.at(-1) ?? 1
  const endLabels = !narrow
  const fmt = (v: number) => (probability ? formatProbability(v) : formatDollars(v))
  const line = (s: SweepSeries, color: string, width: number, z: number) => ({
    name: s.program,
    id: String(s.program_id),
    type: 'line',
    data: sweep.values.map((x, i) => [x, values(s)[i]]),
    showSymbol: false,
    symbolSize: 7,
    lineStyle: { color, width },
    itemStyle: { color },
    z,
  })

  return {
    animation: false,
    aria: { enabled: true, label: { description: describeWhatIf(input) } },
    grid: { top: 24, bottom: 48, left: 30, right: endLabels ? 132 : 16, containLabel: true },
    textStyle: { fontFamily: 'Arial, sans-serif', color: palette.ink, fontSize },
    tooltip: {
      trigger: 'axis',
      confine: true,
      borderColor: palette.line,
      textStyle: { color: palette.ink, fontSize: 12 },
      extraCssText: 'box-shadow: 0 4px 14px rgba(0,0,0,.12); border-radius: 6px;',
      axisPointer: { type: 'line', lineStyle: { color: palette.muted, width: 1 } },
      formatter: (params: { dataIndex: number; seriesId: string }[]) => {
        const i = params[0]?.dataIndex ?? 0
        const x = sweep.values[i]
        const rows = compared
          .map((s) => ({ s, v: values(s)[i] ?? 0 }))
          .sort((a, b) => b.v - a.v)
          .map(({ s, v }) => {
            const color = palette.series[slots.get(s.program_id) ?? 0]
            return `<span style="display:inline-block;width:10px;height:3px;margin:0 6px 3px 0;background:${color}"></span>${escapeHtml(s.program)}: <strong>${fmt(v)}</strong>`
          })
        const head =
          x === undefined ? '' : `<strong>${escapeHtml(label)}: ${formatWithUnit(x, unit)}</strong>`
        return [head, ...rows].join('<br>')
      },
    },
    xAxis: {
      type: 'value',
      min: xMin,
      max: xMax,
      name: `${label} (${unit})`,
      nameLocation: 'middle',
      nameGap: 32,
      nameTextStyle: { color: palette.muted, fontSize },
      axisLabel: {
        fontSize,
        color: palette.muted,
        formatter: (v: number) => (unit.startsWith('$') ? formatTickDollars(v) : `${v}`),
      },
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      min: range.min,
      max: range.max,
      interval: range.step,
      name: probability
        ? 'Chance to break even'
        : narrow
          ? 'Net benefit ($/acre)'
          : 'Expected net benefit ($/acre)',
      nameLocation: 'middle',
      nameGap: probability ? 44 : 52,
      nameTextStyle: { color: palette.muted, fontSize },
      axisLabel: {
        fontSize,
        color: palette.muted,
        formatter: probability ? formatProbability : formatTickDollars,
      },
      splitLine: { lineStyle: { color: palette.line } },
    },
    series: [
      ...others.map((s) => ({
        ...line(s, withAlpha(palette.muted, 0.28), 1, 1),
        silent: true,
        tooltip: { show: false },
      })),
      ...compared.map((s, k) => {
        const color = palette.series[slots.get(s.program_id) ?? 0]!
        return {
          ...line(s, color, 2.5, 3),
          // no hover highlight: with the axis tooltip it fades the other lines in and out as the pointer moves
          emphasis: { disabled: true },
          endLabel: {
            show: endLabels,
            formatter: s.program,
            color: palette.ink,
            fontSize,
            width: 120,
            overflow: 'truncate',
            distance: 6,
          },
          labelLayout: { moveOverlap: 'shiftY' },
          // the reference lines ride on the first compared series
          ...(k === 0 ? { markLine: referenceLines(current, probability, label, palette, fontSize) } : {}),
        }
      }),
    ],
  }
}

function referenceLines(
  current: number | null,
  probability: boolean,
  label: string,
  palette: Palette,
  fontSize: number,
) {
  const data: object[] = [
    {
      yAxis: probability ? 0.5 : 0,
      lineStyle: { color: palette.ink, width: 1, type: 'solid' },
      label: { show: false },
    },
  ]
  if (current !== null)
    data.push({
      xAxis: current,
      lineStyle: { color: palette.brand, width: 1.5, type: 'solid' },
      label: {
        show: true,
        position: 'end',
        formatter: `Yours`,
        color: palette.brand,
        fontWeight: 'bold',
        fontSize: fontSize - 1,
      },
    })
  return { silent: true, symbol: 'none', data }
}

export function describeWhatIf({ sweep, label, unit, metric, slots }: WhatIfInput): string {
  const compared = sweep.series.filter((s) => slots.has(s.program_id))
  const from = formatWithUnit(sweep.values[0] ?? 0, unit)
  const to = formatWithUnit(sweep.values.at(-1) ?? 0, unit)
  const what = metric === 'net_benefit' ? 'expected net benefit per acre' : 'chance to break even'
  const fmt = (v: number) => (metric === 'net_benefit' ? formatDollars(v) : formatProbability(v))
  const parts = compared.map((s) => {
    const v = s[metric]
    return `${s.program} from ${fmt(v[0] ?? 0)} to ${fmt(v.at(-1) ?? 0)}`
  })
  return `How the ${what} changes as ${label.toLowerCase()} goes from ${from} to ${to}. ${parts.join('; ')}.`
}
