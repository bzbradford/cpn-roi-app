import type { ProgramResult } from '../api/client'
import { flagMarks, isNotLabeled } from '../flags'
import { formatDollars, formatProbability, formatSignedDollars, formatTickDollars } from '../format'
import type { EChartsCoreOption } from './echarts'
import { withAlpha, type Palette } from './palette'

/** Pixels per program row at least, so the chart grows with the number of programs */
export const ROW_HEIGHT = 34
const GRID = { top: 58, bottom: 52, left: 8, right: 8 }

/** The program labels' column and type size at a chart width (px) */
function labels(width: number): { width: number; fontSize: number; lineHeight: number } {
  const narrow = width < 560
  const fontSize = narrow ? 11 : 12
  return {
    width: Math.round(Math.min(170, width * (narrow ? 0.3 : 0.24))),
    fontSize,
    lineHeight: fontSize + 2,
  }
}

/** Lines a label takes when wrapped at words into `width` px (Arial averages about 0.5 em a character) */
export function wrappedLines(text: string, width: number, fontSize: number): number {
  const room = Math.max(1, Math.floor(width / (fontSize * 0.5)))
  let lines = 1
  let used = 0
  for (const word of text.split(' ')) {
    if (used && used + 1 + word.length > room) {
      lines++
      used = 0
    }
    used += (used ? 1 : 0) + word.length
  }
  return lines
}

/** The chart's height: a row per program, tall enough for the label that wraps most */
export function netBenefitHeight(results: readonly ProgramResult[], width = 800): number {
  const l = labels(width)
  const most = Math.max(1, ...results.map((r) => wrappedLines(labelOf(r), l.width, l.fontSize)))
  const row = Math.max(ROW_HEIGHT, most * l.lineHeight + 6)
  return GRID.top + GRID.bottom + Math.max(results.length, 1) * row
}

/** A program's label: its name, and a footnote mark when it's flagged (few trials, inputs outside its trials) */
function labelOf(r: ProgramResult): string {
  const marks = flagMarks(r)
  return marks ? `${r.program} ${marks}` : r.program
}

/** A round tick step (1, 2, 2.5 or 5 × a power of ten) giving about `ticks` intervals over `span` */
export function niceStep(span: number, ticks: number): number {
  const raw = span / Math.max(ticks, 1)
  const power = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].find((m) => m * power >= raw) ?? 10
  return step * power
}

/** A value axis covering `low`..`high` and zero, on round ticks, about `ticks` of them */
export function niceRange(low: number, high: number, ticks = 6): { min: number; max: number; step: number } {
  const min = Math.min(0, low)
  const max = Math.max(0, high)
  const step = niceStep(Math.max(max - min, 1), ticks)
  return { min: Math.floor(min / step) * step, max: Math.ceil(max / step) * step, step }
}

/**
 * The x-axis: every interval and zero, on round ticks, about `ticks` of them, with at least one tick
 * either side of zero (room for the "Not profitable" and "Profitable" labels)
 */
export function xAxisRange(results: ProgramResult[], ticks = 6): { min: number; max: number; step: number } {
  const range = niceRange(
    Math.min(...results.map((r) => r.net_benefit_low)),
    Math.max(...results.map((r) => r.net_benefit_high)),
    ticks,
  )
  if (range.max === 0) range.max = range.step
  if (range.min === 0) range.min = -range.step
  return range
}

/** The interval's parts left and right of zero, for the two-tone band: [from, to, side] */
export function bandSegments(low: number, high: number): [number, number, 'loss' | 'gain'][] {
  if (high <= 0) return [[low, high, 'loss']]
  if (low >= 0) return [[low, high, 'gain']]
  return [
    [low, 0, 'loss'],
    [0, high, 'gain'],
  ]
}

/** The tooltip for a program, shared by the charts: both intervals, the inner (`innerPct`) first */
export function programTooltip(r: ProgramResult, pct: number, muted = false, innerPct = 80): string {
  return [
    `<strong>${escapeHtml(r.program)}</strong> <span style="opacity:.7">${escapeHtml(r.rate)}${muted ? ' · not checked' : ''}</span>`,
    `Expected net benefit: <strong>${formatSignedDollars(r.net_benefit)}</strong>/acre`,
    `${innerPct}% interval: ${formatDollars(r.net_benefit_inner_low)} to ${formatDollars(r.net_benefit_inner_high)}`,
    `${pct}% interval: ${formatDollars(r.net_benefit_low)} to ${formatDollars(r.net_benefit_high)}`,
    `Chance to break even: <strong>${formatProbability(r.breakeven_probability)}</strong>`,
    `Total cost: ${formatDollars(r.total_cost)}/acre · breakeven cost ${formatDollars(r.breakeven_cost)}`,
    ...r.flags.map(
      (f) =>
        `<span style="display:inline-block;max-width:280px;white-space:normal">⚠ ${escapeHtml(f.message)}</span>`,
    ),
  ].join('<br>')
}

/**
 * Programs ranked by expected net benefit, best at the top. Each row shows two intervals as bands, red
 * where they're a loss and green where they're a gain (so the share past zero reads at a glance): the
 * inner one (`innerLevel`, 0.8) darker and taller, inside the outer one (`level`, 0.95), lighter and
 * thinner. The expected value is a dot, and the chance to break even a number on the right. `width` (px)
 * scales the labels and ticks, down to a phone.
 *
 * Rows are drawn in the order given. `muted` programs (unchecked: not in the user's selection) are drawn
 * in gray, and a rule marks where they start; the caller lists them last.
 */
export function netBenefitOption(
  results: ProgramResult[],
  level: number,
  palette: Palette,
  width = 800,
  muted: ReadonlySet<number> = new Set(),
  innerLevel = 0.8,
): EChartsCoreOption {
  const ranked = [...results].reverse() // the category axis draws its first item at the bottom
  const isMuted = (i: number) => muted.has(ranked[i]?.program_id ?? -1)
  // the top-most muted row, when muted rows follow checked ones: the rule goes above it
  const firstMutedRow = ranked.findLastIndex((r) => muted.has(r.program_id))
  const rule = firstMutedRow >= 0 && firstMutedRow < ranked.length - 1 ? firstMutedRow : -1
  const names = ranked.map(labelOf) // the marks' key is under the chart
  const narrow = width < 560
  const { width: labelWidth, fontSize, lineHeight } = labels(width)
  const ticks = Math.max(2, Math.min(8, Math.floor((width - labelWidth - 80) / 90)))
  const { min, max, step } = xAxisRange(results, ticks)
  const pct = Math.round(level * 100)
  const innerPct = Math.round(innerLevel * 100)
  const headingStyle = { color: palette.muted, fontSize: narrow ? 10 : 11, fontWeight: 'bold' as const }

  return {
    animation: false,
    aria: { enabled: true, label: { description: describe(results, pct, innerPct) } },
    grid: { ...GRID, containLabel: true },
    textStyle: { fontFamily: 'Arial, sans-serif', color: palette.ink, fontSize },
    tooltip: {
      trigger: 'item',
      confine: true,
      borderColor: palette.line,
      textStyle: { color: palette.ink, fontSize: 12 },
      extraCssText: 'box-shadow: 0 4px 14px rgba(0,0,0,.12); border-radius: 6px;',
      formatter: (p: { dataIndex: number }) => {
        const r = ranked[p.dataIndex]
        return r ? programTooltip(r, pct, isMuted(p.dataIndex), innerPct) : ''
      },
    },
    xAxis: {
      type: 'value',
      min,
      max,
      interval: step,
      name: narrow
        ? `Net benefit ($/acre), ${innerPct}% and ${pct}% intervals`
        : `Expected net benefit ($/acre), with ${innerPct}% (darker) and ${pct}% intervals`,
      nameLocation: 'middle',
      nameGap: 32,
      nameTextStyle: { color: palette.muted, fontSize },
      axisLabel: { formatter: formatTickDollars, fontSize, color: palette.muted },
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: palette.line } },
    },
    yAxis: [
      {
        type: 'category',
        data: names,
        axisTick: { show: false },
        axisLine: { show: false },
        axisLabel: {
          color: (_: string, i: number) => (isMuted(i) ? palette.muted : palette.ink),
          width: labelWidth,
          overflow: 'break',
          interval: 0, // every program named: ECharts would drop labels it thinks too tall
          lineHeight,
          fontSize,
        },
      },
      {
        type: 'category',
        data: names,
        position: 'right',
        name: narrow ? 'Chance' : 'Chance to\nbreak even',
        nameLocation: 'end',
        nameGap: 30, // above the "Profitable" label
        nameTextStyle: { ...headingStyle, align: 'right', lineHeight: 13 },
        axisTick: { show: false },
        axisLine: { show: false },
        axisLabel: {
          interval: 0,
          fontSize,
          fontWeight: 'bold',
          color: (_: string, i: number) => (isMuted(i) ? palette.muted : palette.ink),
          formatter: (_: string, i: number) => formatProbability(ranked[i]?.breakeven_probability ?? 0),
        },
      },
    ],
    series: [
      {
        name: 'Expected net benefit',
        type: 'custom',
        renderItem: (params: { coordSys: { x: number; width: number } }, api: CustomApi) => {
          const row = api.value(0)
          const net = api.value(1)
          const low = api.value(2)
          const high = api.value(3)
          const innerLow = api.value(4)
          const innerHigh = api.value(5)
          const off = api.value(6) === 1
          const [, y] = api.coord([0, row])
          // the outer (95%) band light and thin, the inner (80%) band darker and taller over it
          const bandOf = (
            from: number,
            to: number,
            height: number,
            alpha: { gain: number; loss: number },
          ) => {
            const r = height / 2
            const segments = bandSegments(from, to)
            return segments.map(([a, b, side], i) => {
              const [x1] = api.coord([a, row])
              const [x2] = api.coord([b, row])
              const color = off ? palette.muted : side === 'gain' ? palette.gain : palette.loss
              // round the band's two outer ends only
              const radius = segments.length === 1 ? r : i === 0 ? [r, 0, 0, r] : [0, r, r, 0]
              return {
                type: 'rect',
                shape: { x: x1, y: y - r, width: Math.max(x2 - x1, 1), height, r: radius },
                style: { fill: withAlpha(color, off ? alpha[side] * 0.6 : alpha[side]) },
              }
            })
          }
          const band = [
            ...bandOf(low, high, narrow ? 6 : 8, { gain: 0.22, loss: 0.18 }),
            ...bandOf(innerLow, innerHigh, narrow ? 10 : 12, { gain: 0.5, loss: 0.42 }),
          ]
          const [cx] = api.coord([net, row])
          const half = api.size([0, 1])[1] / 2
          return {
            type: 'group',
            children: [
              // the whole row is the hover target, tinted on hover
              {
                type: 'rect',
                shape: { x: params.coordSys.x, y: y - half, width: params.coordSys.width, height: half * 2 },
                style: { fill: 'transparent' },
                emphasis: { style: { fill: withAlpha(palette.brand, 0.05) } },
              },
              ...band,
              {
                type: 'circle',
                shape: { cx, cy: y, r: off ? (narrow ? 4 : 5) : narrow ? 5 : 6 },
                style: {
                  fill: off ? withAlpha(palette.muted, 0.7) : net >= 0 ? palette.gain : palette.loss,
                  stroke: palette.surface,
                  lineWidth: 2,
                },
              },
              ...(row === rule
                ? [
                    {
                      type: 'line',
                      shape: {
                        x1: params.coordSys.x,
                        y1: y - half,
                        x2: params.coordSys.x + params.coordSys.width,
                        y2: y - half,
                      },
                      style: { stroke: palette.muted, lineWidth: 1 },
                    },
                    {
                      type: 'text',
                      x: params.coordSys.x + 4,
                      y: y - half + 3,
                      style: {
                        text: 'Not checked',
                        fill: palette.muted,
                        font: `bold ${narrow ? 10 : 11}px Arial`,
                        verticalAlign: 'top',
                      },
                    },
                  ]
                : []),
            ],
          }
        },
        encode: { x: [1, 2, 3, 4, 5], y: 0, tooltip: [1] },
        data: ranked.map((r, i) => [
          i,
          r.net_benefit,
          r.net_benefit_low,
          r.net_benefit_high,
          r.net_benefit_inner_low,
          r.net_benefit_inner_high,
          muted.has(r.program_id) ? 1 : 0,
        ]),
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: palette.ink, type: 'solid', width: 1 },
          label: { show: false },
          data: [{ xAxis: 0 }],
        },
        // "Not profitable" and "Profitable" sit just above the plot, either side of zero
        markArea: {
          silent: true,
          itemStyle: { color: 'transparent' },
          label: { fontWeight: 'bold', fontSize: narrow ? 10 : 11, offset: [0, -20] },
          data: [
            [
              {
                name: '◂ Not profitable',
                xAxis: min,
                label: { color: palette.loss, position: 'insideTopRight' },
              },
              { xAxis: 0 },
            ],
            [
              { name: 'Profitable ▸', xAxis: 0, label: { color: palette.gain, position: 'insideTopLeft' } },
              { xAxis: max },
            ],
          ],
        },
      },
    ],
  }
}

/** The chart's text alternative for screen readers */
export function describe(results: ProgramResult[], pct: number, innerPct = 80): string {
  if (results.length === 0) return 'No programs to show.'
  const profitable = results.filter((r) => r.net_benefit > 0).length
  const flagged = results.filter((r) => r.flags.length > 0).length
  const best = results[0]!
  const unlabeled = results.filter(isNotLabeled).length
  return (
    `Expected net benefit per acre for ${results.length} fungicide programs, with ${innerPct}% and ${pct}% intervals. ` +
    `${profitable} of ${results.length} have a positive expected net benefit. ` +
    `Highest: ${best.program}, ${formatDollars(best.net_benefit)} per acre, ` +
    `${formatProbability(best.breakeven_probability)} chance to break even.` +
    (flagged
      ? ` ${flagged} of ${results.length} carry a caveat (labels, few trials, or inputs outside their trials).`
      : '') +
    (unlabeled ? ` ${unlabeled} not labeled for the disease named, listed last.` : '')
  )
}

export function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
}

/** The parts of ECharts' custom-series API renderItem uses */
export interface CustomApi {
  value: (dim: number) => number
  coord: (point: [number, number]) => [number, number]
  size: (dataSize: [number, number]) => [number, number]
}
