import type { ProgramResult } from '../api/client'
import { formatDollars, formatProbability } from '../format'
import type { EChartsCoreOption } from './echarts'
import { withAlpha, type Palette } from './palette'

/** Pixels per program row, so the chart grows with the number of programs */
export const ROW_HEIGHT = 30
const GRID = { top: 36, bottom: 48, left: 8, right: 16 }

export function netBenefitHeight(count: number): number {
  return GRID.top + GRID.bottom + Math.max(count, 1) * ROW_HEIGHT
}

/** A round tick step (1, 2, 2.5 or 5 × a power of ten) giving about `ticks` intervals over `span` */
export function niceStep(span: number, ticks: number): number {
  const raw = span / Math.max(ticks, 1)
  const power = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].find((m) => m * power >= raw) ?? 10
  return step * power
}

/** The x-axis: every interval and zero, on round ticks, about `ticks` of them */
export function xAxisRange(results: ProgramResult[], ticks = 6): { min: number; max: number; step: number } {
  const min = Math.min(0, ...results.map((r) => r.net_benefit_low))
  const max = Math.max(0, ...results.map((r) => r.net_benefit_high))
  const step = niceStep(Math.max(max - min, 1), ticks)
  return { min: Math.floor(min / step) * step, max: Math.ceil(max / step) * step, step }
}

/**
 * Expected net benefit per program, highest at the top, with its confidence interval as a whisker; the
 * area left of zero is shaded "Not profitable". `level` is the interval's confidence level (0.95). `width`
 * (px) scales the labels and ticks to the chart, down to a phone.
 */
export function netBenefitOption(
  results: ProgramResult[],
  level: number,
  palette: Palette,
  width = 800,
): EChartsCoreOption {
  const ranked = [...results].reverse() // the category axis draws its first item at the bottom
  const names = ranked.map((r) => r.program)
  const narrow = width < 560
  const labelWidth = Math.round(Math.min(180, width * (narrow ? 0.34 : 0.28)))
  const ticks = Math.max(2, Math.min(8, Math.floor((width - labelWidth) / 90)))
  const { min, max, step } = xAxisRange(results, ticks)
  const pct = Math.round(level * 100)
  const fontSize = narrow ? 11 : 12

  return {
    animation: false,
    aria: { enabled: true, label: { description: describe(results, pct) } },
    grid: { ...GRID, containLabel: true },
    textStyle: { fontFamily: 'Arial, sans-serif', color: palette.ink, fontSize },
    tooltip: {
      trigger: 'item',
      confine: true,
      formatter: (p: { dataIndex: number }) => {
        const r = ranked[p.dataIndex]
        if (!r) return ''
        return [
          `<strong>${escapeHtml(r.program)}</strong>`,
          `Expected net benefit: ${formatDollars(r.net_benefit)}/acre`,
          `${pct}% interval: ${formatDollars(r.net_benefit_low)} to ${formatDollars(r.net_benefit_high)}`,
          `Breakeven probability: ${formatProbability(r.breakeven_probability)}`,
          `Total cost: ${formatDollars(r.total_cost)}/acre`,
        ].join('<br>')
      },
    },
    xAxis: {
      type: 'value',
      min,
      max,
      interval: step,
      name: narrow ? 'Net benefit ($/acre)' : `Expected net benefit ($/acre), with ${pct}% interval`,
      nameLocation: 'middle',
      nameGap: 30,
      axisLabel: { formatter: (v: number) => formatDollars(v).replace('.00', ''), fontSize },
      splitLine: { lineStyle: { color: palette.line } },
    },
    yAxis: {
      type: 'category',
      data: names,
      axisTick: { show: false },
      axisLine: { show: false },
      axisLabel: {
        color: palette.ink,
        width: labelWidth,
        overflow: 'break',
        lineHeight: fontSize + 2,
        fontSize,
      },
    },
    series: [
      {
        name: 'Interval',
        type: 'custom',
        silent: true,
        renderItem: (_params: unknown, api: CustomApi) => {
          const y = api.value(0)
          const low = api.coord([api.value(1), y])
          const high = api.coord([api.value(2), y])
          const cap = 5
          const style = { stroke: palette.muted, lineWidth: 1.5 }
          return {
            type: 'group',
            children: [
              { type: 'line', shape: { x1: low[0], y1: low[1], x2: high[0], y2: high[1] }, style },
              { type: 'line', shape: { x1: low[0], y1: low[1] - cap, x2: low[0], y2: low[1] + cap }, style },
              {
                type: 'line',
                shape: { x1: high[0], y1: high[1] - cap, x2: high[0], y2: high[1] + cap },
                style,
              },
            ],
          }
        },
        encode: { x: [1, 2], y: 0 },
        data: ranked.map((r, i) => [i, r.net_benefit_low, r.net_benefit_high]),
        z: 1,
      },
      {
        name: 'Expected net benefit',
        type: 'scatter',
        symbolSize: narrow ? 10 : 12,
        data: ranked.map((r, i) => ({
          value: [r.net_benefit, i],
          itemStyle: { color: r.net_benefit >= 0 ? palette.gain : palette.loss },
        })),
        z: 2,
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          lineStyle: { color: palette.ink, type: 'solid', width: 1 },
          data: [{ xAxis: 0 }],
        },
        // Region labels sit just above the plot, at its outer edges, so they never cover a program's row
        markArea: {
          silent: true,
          label: { fontWeight: 'bold', fontSize, offset: [0, -22] },
          data: [
            [
              {
                name: 'Not profitable',
                xAxis: min,
                itemStyle: { color: withAlpha(palette.loss, 0.07) },
                label: { color: palette.loss, position: 'insideTopLeft' },
              },
              { xAxis: 0 },
            ],
            [
              {
                name: 'Profitable',
                xAxis: 0,
                itemStyle: { color: withAlpha(palette.gain, 0.05) },
                label: { color: palette.gain, position: 'insideTopRight' },
              },
              { xAxis: max },
            ],
          ],
        },
      },
    ],
  }
}

/** The chart's text alternative for screen readers */
export function describe(results: ProgramResult[], pct: number): string {
  if (results.length === 0) return 'No programs to show.'
  const profitable = results.filter((r) => r.net_benefit >= 0).length
  const best = results[0]!
  return (
    `Expected net benefit per acre for ${results.length} fungicide programs, with ${pct}% intervals. ` +
    `${profitable} of ${results.length} have a positive expected net benefit. ` +
    `Highest: ${best.program}, ${formatDollars(best.net_benefit)} per acre.`
  )
}

function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
}

/** The parts of ECharts' custom-series API renderItem uses */
interface CustomApi {
  value: (dim: number) => number
  coord: (point: [number, number]) => [number, number]
}
