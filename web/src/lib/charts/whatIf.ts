import type { PayGroup, ProgramResult, SweepResponse, SweepSeries } from '../api/client'
import { isNotLabeled } from '../flags'
import { formatDollars, formatPercent, formatProbability, formatTickDollars, formatWithUnit } from '../format'
import { PAY_GROUPS, PAY_LABELS, byPayGroup } from '../paying'
import type { EChartsCoreOption } from './echarts'
import { escapeHtml, niceRange } from './netBenefit'
import { CHART_FONT, withAlpha, type Palette } from './palette'

export const WHAT_IF_HEIGHT = 380
/** Programs drawn in color at once: the palette's series colors, every pair distinct */
export const MAX_COMPARED = 4

export type WhatIfMetric = 'net_benefit' | 'breakeven_probability'

/**
 * Color slots that follow the program, not its place: a program keeps its slot while it stays compared,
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
 * The compared programs' color slots: the user's picks (or, with none, `start`: `startPrograms`), those in the
 * sweep, keeping each program's slot from `previous`
 */
export function compareSlots(
  previous: ReadonlyMap<number, number> | null,
  sweep: SweepResponse | null,
  picked: readonly number[] | null,
  start: readonly number[],
): ReadonlyMap<number, number> {
  if (!sweep) return previous ?? assignSlots(new Map(), [])
  const present = new Set(sweep.series.map((s) => s.program_id))
  return assignSlots(
    previous ?? new Map(),
    (picked ?? start).filter((id) => present.has(id)).slice(0, MAX_COMPARED),
  )
}

/** The slots to expect while a sweep is on its way: those of the last one, else those `ids` will get */
export function expectedSlots(
  last: ReadonlyMap<number, number>,
  ids: readonly number[],
): ReadonlyMap<number, number> {
  return last.size ? last : assignSlots(new Map(), ids.slice(0, MAX_COMPARED))
}

/** The programs compared until the user picks some, and the group they are (null: none to go by) */
export interface Start {
  ids: number[]
  group: PayGroup | null
}

/**
 * The programs to compare by default: up to `n` of those expected to pay in the results (`results`: the current
 * ones, highest expected net benefit first), of those about break even when none is, else of those not expected
 * to. The groups are the answer's own, so the chart starts with the programs the headline counts. Leaves out
 * `muted` (not selected) programs; those not labeled for the disease named only when nothing else is (D45).
 */
export function startPrograms(
  results: readonly ProgramResult[],
  muted: ReadonlySet<number> = new Set(),
  n = MAX_COMPARED,
): Start {
  const selected = results.filter((r) => !muted.has(r.program_id))
  const groups = byPayGroup(selected.filter((r) => !isNotLabeled(r)))
  const group = PAY_GROUPS.find((g) => groups[g].length > 0) ?? null
  const programs = group ? groups[group] : selected
  return { ids: programs.slice(0, n).map((r) => r.program_id), group }
}

/** The button back to them: "Show programs expected to pay" */
export function startLabel({ group }: Start): string {
  return group === 'expected_to_pay' || group === 'about_breakeven'
    ? `Show programs ${PAY_LABELS[group].toLowerCase()}`
    : 'Show the programs it started with'
}

/** A named point on the swept axis: a pressure class at its trials’ median severity */
export interface AxisMark {
  name: string
  value: number
}

/** The pressure classes' marks, when the sweep varies the severity input (`severityInput`) */
export function classMarks(sweep: SweepResponse, severityInput: string): AxisMark[] {
  if (sweep.vary !== severityInput) return []
  const lo = sweep.values[0] ?? 0
  const hi = sweep.values.at(-1) ?? 0
  return sweep.pressure_classes
    .filter((c) => c.representative_severity >= lo && c.representative_severity <= hi)
    .map((c) => ({ name: c.name, value: c.representative_severity }))
}

/** Whether a value lies inside a series' observed range (true when no range is known) */
export function observed(s: SweepSeries, x: number): boolean {
  if (s.observed_min == null || s.observed_max == null) return true
  return x >= s.observed_min && x <= s.observed_max
}

/**
 * The parts of the swept range beyond every program's trials, as [from, to] pairs: below the lowest
 * observed value of any series and above the highest. Empty when the trials cover it all.
 */
export function beyondTrials(sweep: SweepResponse): [number, number][] {
  const ranged = sweep.series.filter((s) => s.observed_min != null && s.observed_max != null)
  if (ranged.length === 0) return []
  const lo = Math.min(...ranged.map((s) => s.observed_min!))
  const hi = Math.max(...ranged.map((s) => s.observed_max!))
  const xMin = sweep.values[0] ?? 0
  const xMax = sweep.values.at(-1) ?? 0
  const out: [number, number][] = []
  if (lo > xMin) out.push([xMin, Math.min(lo, xMax)])
  if (hi < xMax) out.push([Math.max(hi, xMin), xMax])
  return out
}

/** The key under the chart: what the dashes, shading and dotted lines mean, for those drawn */
export function whatIfNotes(
  sweep: SweepResponse,
  slots: ReadonlyMap<number, number>,
  marks: AxisMark[] = [],
): string[] {
  const notes: string[] = []
  const compared = sweep.series.filter((s) => slots.has(s.program_id))
  const unlabeled = compared.filter((s) => s.not_labeled).map((s) => s.program)
  if (unlabeled.length)
    notes.push(
      `Not labeled for ${sweep.disease?.name.toLowerCase() ?? 'the disease named'}: ${unlabeled.join(', ')}.`,
    )
  if (compared.some((s) => sweep.values.some((x) => !observed(s, x))))
    notes.push('Dashed: outside the range of that program’s trials, so the estimate extrapolates.')
  if (beyondTrials(sweep).length) notes.push('Shaded: beyond the range of every program’s trials.')
  if (marks.length)
    notes.push(
      'Dotted lines: the disease-pressure classes, at their trials’ median severity (a class’s results average over its trials, so they can differ from the curve there).',
    )
  return notes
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
  /** Named points on the swept axis (the pressure classes, when varying the severity) */
  marks?: AxisMark[]
}

/**
 * How each program's expected net benefit (or chance to break even) changes as one input varies. The
 * compared programs are drawn in color and named at the line ends; the others stay as faint context.
 */
export function whatIfOption(input: WhatIfInput, palette: Palette, width = 800): EChartsCoreOption {
  const { sweep, label, unit, current, metric, slots, marks = [] } = input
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
  const plotWidth = width - (endLabels ? 132 : 16) - 90
  const beyond = beyondTrials(sweep)

  return {
    animation: false,
    aria: { enabled: true, label: { description: describeWhatIf(input) } },
    grid: { top: 24, bottom: 48, left: 30, right: endLabels ? 132 : 16, containLabel: true },
    textStyle: { fontFamily: CHART_FONT, color: palette.ink, fontSize },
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
        formatter: probability ? formatPercent : formatTickDollars, // 0% and 100%: ends of a scale, not chances
      },
      splitLine: { lineStyle: { color: palette.line } },
    },
    series: [
      ...others.map((s) => ({
        ...line(s, withAlpha(palette.muted, 0.28), 1, 1),
        silent: true,
        tooltip: { show: false },
      })),
      // a program's line is dashed where it runs outside its trials, solid inside them
      ...compared
        .filter((s) => sweep.values.some((x) => !observed(s, x)))
        .map((s) => {
          const color = palette.series[slots.get(s.program_id) ?? 0]!
          return {
            ...line(s, color, 2.5, 4),
            id: `${s.program_id}-observed`,
            data: sweep.values.map((x, i) => [x, observed(s, x) ? values(s)[i] : null]),
            connectNulls: false,
            silent: true,
            tooltip: { show: false },
            emphasis: { disabled: true },
          }
        }),
      ...compared.map((s, k) => {
        const color = palette.series[slots.get(s.program_id) ?? 0]!
        const outside = sweep.values.some((x) => !observed(s, x))
        const base = line(s, color, outside ? 1.75 : 2.5, 3)
        return {
          ...base,
          lineStyle: outside ? { ...base.lineStyle, type: [5, 4] } : base.lineStyle,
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
          ...(k === 0
            ? {
                markLine: referenceLines(current, probability, palette, fontSize, marks, {
                  xMin,
                  xMax,
                  plotWidth,
                }),
                ...(beyond.length ? { markArea: beyondArea(beyond, palette, fontSize) } : {}),
              }
            : {}),
        }
      }),
    ],
  }
}

/**
 * Which labels of vertical marks fit along the top of the plot: in the order given (most important first),
 * a label is dropped when it would overlap one already placed (its width estimated from its length).
 * `pxPerUnit` converts axis units to pixels from `xMin`. Returns the kept indices.
 */
export function placeLabels(
  marks: { name: string; value: number }[],
  xMin: number,
  pxPerUnit: number,
  fontSize: number,
): Set<number> {
  const charWidth = fontSize * 0.6
  const placed: { left: number; right: number }[] = []
  const kept = new Set<number>()
  marks.forEach((m, i) => {
    const x = (m.value - xMin) * pxPerUnit
    const half = (m.name.length * charWidth) / 2
    if (placed.some((p) => x - half < p.right + 4 && x + half > p.left - 4)) return
    placed.push({ left: x - half, right: x + half })
    kept.add(i)
  })
  return kept
}

function referenceLines(
  current: number | null,
  probability: boolean,
  palette: Palette,
  fontSize: number,
  marks: AxisMark[],
  axis: { xMin: number; xMax: number; plotWidth: number },
) {
  const data: object[] = [
    {
      yAxis: probability ? 0.5 : 0,
      lineStyle: { color: palette.ink, width: 1, type: 'solid' },
      label: { show: false },
    },
  ]
  // the user's value, merged with a class mark at the same point
  const at = marks.find((m) => current !== null && m.value === current)
  const lines = [
    ...marks.filter((m) => m !== at).map((m) => ({ ...m, yours: false })),
    ...(current !== null ? [{ name: at ? `${at.name} · yours` : 'Yours', value: current, yours: true }] : []),
  ]
  const pxPerUnit = axis.plotWidth / Math.max(axis.xMax - axis.xMin, 1e-9)
  // the user's mark keeps its label first; the classes' labels fill in where they fit
  const ordered = [...lines].sort((a, b) => Number(b.yours) - Number(a.yours))
  const kept = placeLabels(ordered, axis.xMin, pxPerUnit, fontSize - 1)
  ordered.forEach((l, i) => {
    data.push({
      xAxis: l.value,
      lineStyle: l.yours
        ? { color: palette.brand, width: 1.5, type: 'solid' }
        : { color: palette.muted, width: 1, type: 'dotted' },
      label: {
        show: kept.has(i),
        position: 'end',
        formatter: l.name,
        color: l.yours ? palette.brand : palette.muted,
        fontWeight: l.yours ? 'bold' : 'normal',
        fontSize: fontSize - 1,
      },
    })
  })
  return { silent: true, symbol: 'none', data }
}

/** Light shading over the parts of the axis beyond every program's trials */
function beyondArea(parts: [number, number][], palette: Palette, fontSize: number) {
  return {
    silent: true,
    itemStyle: { color: withAlpha(palette.muted, 0.1) },
    label: {
      show: true,
      position: 'insideBottom',
      formatter: 'Beyond the trials',
      color: palette.muted,
      fontSize: fontSize - 2,
    },
    data: parts.map(([from, to]) => [{ xAxis: from }, { xAxis: to }]),
  }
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
