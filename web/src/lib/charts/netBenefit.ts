import type { ProgramResult } from '../api/client'
import type { Heading } from '../compare'
import { flagMarks, isNotLabeled } from '../flags'
import {
  formatDollarRange,
  formatDollars,
  formatProbability,
  formatProbabilityRange,
  formatSignedDollars,
  formatTickDollars,
} from '../format'
import { PAY_COLOR, PAY_GROUPS, byPayGroup, countGroups } from '../paying'
import type { EChartsCoreOption } from './echarts'
import { CHART_FONT, withAlpha, type Palette } from './palette'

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

/** Lines a label takes when wrapped at words into `width` px (the chart font averages about 0.5 em a character) */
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

/** The chart's height: a row per program and per section heading, tall enough for the label that wraps most */
export function netBenefitHeight(
  results: readonly ProgramResult[],
  width = 800,
  headings: ReadonlyMap<number, Heading> = new Map(),
): number {
  return programsHeight(results.map(labelOf), width, headings.size)
}

/** The same from the programs' labels alone, to hold the chart's place before there are results */
export function programsHeight(names: readonly string[], width: number, headings: number): number {
  const l = labels(width)
  const most = Math.max(1, ...names.map((name) => wrappedLines(name, l.width, l.fontSize)))
  const row = Math.max(ROW_HEIGHT, most * l.lineHeight + 6)
  return GRID.top + GRID.bottom + Math.max(names.length + headings, 1) * row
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
    `<strong>${escapeHtml(r.program)}</strong> <span style="opacity:.7">${escapeHtml(r.rate)}${muted ? ' · not selected' : ''}</span>`,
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
 * Programs in sections by whether they are expected to pay, each by expected net benefit. Each row shows two intervals as bands, red
 * where they're a loss and green where they're a gain (so the share past zero reads at a glance): the
 * inner one (`innerLevel`, 0.8) darker and taller, inside the outer one (`level`, 0.95), lighter and
 * thinner. The expected value is a dot (green expected to
 * pay, dark about break even, red not), and the chance to break even a number on the right. `width` (px)
 * scales the labels and ticks, down to a phone.
 *
 * Rows are drawn in the order given (`compare.arrange`). `headings` (by the program id of a section's first
 * row) each take a row of their own above it, on a band across the chart as in the table, with a bar in the group's
 * color, so the groups read as groups and no interval runs through the words. Programs not
 * labeled for the disease named are drawn hollow: outlined bands and an open dot. `muted` programs (not in the
 * user's selection) are drawn in gray.
 */
export function netBenefitOption(
  results: ProgramResult[],
  level: number,
  palette: Palette,
  width = 800,
  muted: ReadonlySet<number> = new Set(),
  innerLevel = 0.8,
  headings: ReadonlyMap<number, Heading> = new Map(),
): EChartsCoreOption {
  // a row per heading and program, bottom first: the category axis draws its first item at the bottom
  const rows = results
    .flatMap((r): (ProgramResult | Heading)[] => {
      const heading = headings.get(r.program_id)
      return heading === undefined ? [r] : [heading, r]
    })
    .reverse()
  const at = (i: number): ProgramResult | null => {
    const row = rows[i]
    return row === undefined || isHeading(row) ? null : row
  }
  const isMuted = (i: number) => muted.has(at(i)?.program_id ?? -1)
  const names = rows.map((r) => (isHeading(r) ? '' : labelOf(r))) // the marks' key is under the chart
  const narrow = width < 560
  const { width: labelWidth, fontSize, lineHeight } = labels(width)
  const ticks = Math.max(2, Math.min(8, Math.floor((width - labelWidth - 80) / 90)))
  const { min, max, step } = xAxisRange(results, ticks)
  const pct = Math.round(level * 100)
  const innerPct = Math.round(innerLevel * 100)
  // a section's heading, on a band of its own across the chart: the table's, drawn (ResultsTable.svelte)
  const headingRow = (heading: Heading, row: number, api: CustomApi) => {
    const middle = api.coord([0, row])[1]
    const height = Math.min(api.size([0, 1])[1] - 8, 26)
    const y = middle - height / 2
    return {
      type: 'group',
      silent: true,
      children: [
        {
          type: 'rect',
          shape: { x: 0, y, width: api.getWidth(), height },
          style: { fill: palette.band },
        },
        {
          type: 'rect',
          shape: { x: 0, y, width: 4, height },
          style: { fill: heading.group ? palette[PAY_COLOR[heading.group]] : palette.muted },
        },
        {
          type: 'text',
          x: 14,
          y: middle,
          style: {
            text: heading.text,
            fill: palette.ink,
            font: `bold ${narrow ? 12 : 13}px ${CHART_FONT}`,
            verticalAlign: 'middle',
          },
        },
      ],
    }
  }
  const headingStyle = { color: palette.muted, fontSize: narrow ? 10 : 11, fontWeight: 'bold' as const }

  return {
    animation: false,
    aria: { enabled: true, label: { description: describe(results, pct, innerPct, muted) } },
    grid: { ...GRID, containLabel: true },
    textStyle: { fontFamily: CHART_FONT, color: palette.ink, fontSize },
    tooltip: {
      trigger: 'item',
      confine: true,
      borderColor: palette.line,
      textStyle: { color: palette.ink, fontSize: 12 },
      extraCssText: 'box-shadow: 0 4px 14px rgba(0,0,0,.12); border-radius: 6px;',
      formatter: (p: { dataIndex: number }) => {
        const r = at(p.dataIndex)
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
          formatter: (_: string, i: number) => {
            const r = at(i)
            return r ? formatProbability(r.breakeven_probability) : ''
          },
        },
      },
    ],
    series: [
      {
        name: 'Expected net benefit',
        type: 'custom',
        renderItem: (params: { coordSys: { x: number; width: number } }, api: CustomApi) => {
          const row = api.value(0)
          if (at(row) === null) return null // a heading's row
          const net = api.value(1)
          const low = api.value(2)
          const high = api.value(3)
          const innerLow = api.value(4)
          const innerHigh = api.value(5)
          const off = api.value(6) === 1
          const hollow = api.value(7) === 1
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
                style: hollow
                  ? {
                      fill: withAlpha(color, 0.05),
                      stroke: withAlpha(color, alpha[side] + 0.15),
                      lineWidth: 1,
                    }
                  : { fill: withAlpha(color, off ? alpha[side] * 0.6 : alpha[side]) },
              }
            })
          }
          const band = [
            ...bandOf(low, high, narrow ? 6 : 8, { gain: 0.22, loss: 0.18 }),
            ...bandOf(innerLow, innerHigh, narrow ? 10 : 12, { gain: 0.5, loss: 0.42 }),
          ]
          const [cx] = api.coord([net, row])
          const half = api.size([0, 1])[1] / 2
          const dot = off ? withAlpha(palette.muted, 0.7) : palette[PAY_COLOR[at(row)!.pay_group]]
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
                style: hollow
                  ? { fill: palette.surface, stroke: dot, lineWidth: 2 }
                  : { fill: dot, stroke: palette.surface, lineWidth: 2 },
              },
            ],
          }
        },
        encode: { x: [1, 2, 3, 4, 5], y: 0, tooltip: [1] },
        data: rows.map((r, i) =>
          isHeading(r)
            ? [i, 0, 0, 0, 0, 0, 0, 0]
            : [
                i,
                r.net_benefit,
                r.net_benefit_low,
                r.net_benefit_high,
                r.net_benefit_inner_low,
                r.net_benefit_inner_high,
                muted.has(r.program_id) ? 1 : 0,
                isNotLabeled(r) ? 1 : 0,
              ],
        ),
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
      {
        // the section headings, over the zero line (a markLine, z 5)
        name: 'Sections',
        type: 'custom',
        silent: true,
        z: 6,
        renderItem: (_: unknown, api: CustomApi) => {
          const row = api.value(1)
          const heading = rows[row]
          return heading && isHeading(heading) ? headingRow(heading, row, api) : null
        },
        encode: { x: 0, y: 1 },
        data: rows.flatMap((r, i) => (isHeading(r) ? [[0, i]] : [])),
      },
    ],
  }
}

function isHeading(row: ProgramResult | Heading): row is Heading {
  return 'text' in row
}

/** The chart's text alternative for screen readers */
export function describe(
  all: ProgramResult[],
  pct: number,
  innerPct = 80,
  muted: ReadonlySet<number> = new Set(),
): string {
  // the selected programs, as the headline counts them
  const results = all.filter((r) => !muted.has(r.program_id))
  if (results.length === 0) return 'No programs to show.'
  const labeled = results.filter((r) => !isNotLabeled(r)) // the ones the headline counts
  const flagged = results.filter((r) => r.flags.length > 0).length
  const groups = byPayGroup(labeled)
  const top = PAY_GROUPS.find((g) => groups[g].length > 0)
  const shown = top ? groups[top] : results
  const unlabeled = results.filter(isNotLabeled).length
  return (
    `Expected net benefit per acre for ${results.length} fungicide programs, with ${innerPct}% and ${pct}% intervals. ` +
    (labeled.length > 1
      ? `${countGroups(labeled, { of: unlabeled ? 'programs labeled for the disease named' : undefined })}. `
      : '') +
    `${top === 'expected_to_pay' ? 'Those expected to pay' : top === 'about_breakeven' ? 'Those about break even' : 'All'}: ` +
    `${formatDollarRange(shown.map((r) => r.net_benefit))} per acre, ` +
    `${formatProbabilityRange(shown.map((r) => r.breakeven_probability))} chance to break even. ` +
    'The Table view lists every program’s numbers.' +
    (flagged
      ? ` ${flagged} of ${results.length} carry a caveat (labels, few trials, or inputs outside their trials).`
      : '') +
    (unlabeled ? ` ${unlabeled} not labeled for the disease named, in a section of their own.` : '') +
    (muted.size ? ` ${all.length - results.length} not selected, grayed out below.` : '')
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
  getWidth: () => number
}
