import type { ProgramResult } from '../api/client'
import { isNotLabeled } from '../flags'
import { formatDollars, formatTickDollars } from '../format'
import { PAY_COLOR, countGroups } from '../paying'
import type { EChartsCoreOption } from './echarts'
import { niceRange, programTooltip, type CustomApi } from './netBenefit'
import { CHART_FONT, withAlpha, type Palette } from './palette'

export const COST_BENEFIT_HEIGHT = 420

/**
 * What each program costs against what the yield it preserves is worth, both $/acre. The diagonal is
 * breakeven: programs above it pay for themselves, by their height above it (the expected net benefit).
 * The vertical whisker is the interval of the yield's value. Programs not labeled for the disease named are
 * open points; `muted` programs (not selected) are small gray points without labels, under the rest.
 */
export function costBenefitOption(
  results: ProgramResult[],
  level: number,
  palette: Palette,
  width = 800,
  muted: ReadonlySet<number> = new Set(),
): EChartsCoreOption {
  const narrow = width < 560
  const tone = (r: ProgramResult) => palette[PAY_COLOR[r.pay_group]]
  const fontSize = narrow ? 11 : 12
  const pct = Math.round(level * 100)
  // value of the yield preserved = breakeven cost; its interval = net benefit interval + total cost
  const points = results.map((r) => ({
    r,
    cost: r.total_cost,
    value: r.breakeven_cost,
    low: r.net_benefit_low + r.total_cost,
    high: r.net_benefit_high + r.total_cost,
  }))
  const ticks = narrow ? 4 : 6
  const x = niceRange(0, Math.max(1, ...points.map((p) => p.cost)), ticks)
  const y = niceRange(Math.min(...points.map((p) => p.low)), Math.max(...points.map((p) => p.high)), ticks)
  // the breakeven diagonal (value = cost) across the plot, and a span beyond it for the region fills
  const from = Math.max(x.min, y.min)
  const to = Math.min(x.max, y.max)
  const lo = Math.min(x.min, y.min)
  const hi = Math.max(x.max, y.max)
  const axis = (range: { min: number; max: number; step: number }, name: string) => ({
    type: 'value',
    min: range.min,
    max: range.max,
    interval: range.step,
    name,
    nameLocation: 'middle',
    nameGap: 34,
    nameTextStyle: { color: palette.muted, fontSize },
    axisLabel: { formatter: formatTickDollars, fontSize, color: palette.muted },
    axisLine: { show: false },
    axisTick: { show: false },
    splitLine: { lineStyle: { color: palette.line } },
  })

  return {
    animation: false,
    aria: { enabled: true, label: { description: describeCostBenefit(results, muted) } },
    grid: { top: 24, bottom: 48, left: 16, right: narrow ? 12 : 24, containLabel: true },
    textStyle: { fontFamily: CHART_FONT, color: palette.ink, fontSize },
    tooltip: {
      trigger: 'item',
      confine: true,
      borderColor: palette.line,
      textStyle: { color: palette.ink, fontSize: 12 },
      extraCssText: 'box-shadow: 0 4px 14px rgba(0,0,0,.12); border-radius: 6px;',
      formatter: (p: { data: { r?: ProgramResult; muted?: boolean } }) =>
        p.data.r ? programTooltip(p.data.r, pct, p.data.muted) : '',
    },
    xAxis: axis(x, 'Total cost ($/acre)'),
    yAxis: axis(y, narrow ? 'Yield preserved ($/acre)' : 'Value of yield preserved ($/acre)'),
    series: [
      {
        // the two regions and the breakeven diagonal, drawn under the points
        name: 'Breakeven',
        type: 'custom',
        silent: true,
        clip: true,
        z: 0,
        data: [[lo, hi]],
        renderItem: (_: unknown, api: CustomApi) => {
          const at = (x: number, y: number) => api.coord([x, y])
          const [x0, y0] = at(from, from)
          const [x1, y1] = at(to, to)
          return {
            type: 'group',
            children: [
              {
                type: 'polygon',
                shape: { points: [at(lo, lo), at(lo, hi), at(hi, hi)] },
                style: { fill: withAlpha(palette.gain, 0.06) },
              },
              {
                type: 'polygon',
                shape: { points: [at(lo, lo), at(hi, lo), at(hi, hi)] },
                style: { fill: withAlpha(palette.loss, 0.05) },
              },
              {
                type: 'line',
                shape: { x1: x0, y1: y0, x2: x1, y2: y1 },
                style: { stroke: palette.ink, lineWidth: 1 },
              },
              {
                type: 'text',
                x: at(x.min, y.max)[0] + 8,
                y: at(x.min, y.max)[1] + 8,
                style: {
                  text: 'Pays on average ▴',
                  fill: palette.gain,
                  font: `bold ${fontSize}px ${CHART_FONT}`,
                },
              },
              {
                type: 'text',
                x: at(x.max, y.min)[0] - 8,
                y: at(x.max, y.min)[1] - 8,
                style: {
                  text: '▾ Not profitable',
                  fill: palette.loss,
                  font: `bold ${fontSize}px ${CHART_FONT}`,
                  align: 'right',
                  verticalAlign: 'bottom',
                },
              },
              {
                type: 'text',
                x: x1 - 6,
                y: y1 + 6,
                rotation: Math.atan2(y0 - y1, x1 - x0),
                style: {
                  text: 'Breakeven',
                  fill: palette.muted,
                  font: `${fontSize - 1}px ${CHART_FONT}`,
                  align: 'right',
                  verticalAlign: 'top',
                },
              },
            ],
          }
        },
      },
      {
        name: 'Interval',
        type: 'custom',
        silent: true,
        z: 1,
        data: points.map((p) => [p.cost, p.low, p.high, muted.has(p.r.program_id) ? 1 : 0]),
        renderItem: (_: unknown, api: CustomApi) => {
          const lo = api.coord([api.value(0), api.value(1)])
          const hi = api.coord([api.value(0), api.value(2)])
          const off = api.value(3) === 1
          return {
            type: 'line',
            shape: { x1: lo[0], y1: lo[1], x2: hi[0], y2: hi[1] },
            style: { stroke: withAlpha(palette.muted, off ? 0.2 : 0.45), lineWidth: off ? 1 : 1.5 },
          }
        },
      },
      {
        name: 'Not selected',
        type: 'scatter',
        z: 2,
        symbolSize: narrow ? 7 : 8,
        data: points
          .filter((p) => muted.has(p.r.program_id))
          .map((p) => ({
            value: [p.cost, p.value],
            r: p.r,
            muted: true,
            name: p.r.program,
            itemStyle: {
              color: withAlpha(palette.muted, 0.55),
              borderColor: palette.surface,
              borderWidth: 1.5,
            },
          })),
        emphasis: { scale: 1.4 },
      },
      {
        name: 'Programs',
        type: 'scatter',
        z: 3,
        symbolSize: narrow ? 10 : 12,
        data: points
          .filter((p) => !muted.has(p.r.program_id))
          .map((p) => ({
            value: [p.cost, p.value],
            r: p.r,
            name: p.r.program,
            // labels near the right edge go left of their point, so they stay in the chart
            label: { position: p.cost > x.min + (x.max - x.min) * 0.7 ? 'left' : 'right' },
            itemStyle: isNotLabeled(p.r)
              ? { color: palette.surface, borderColor: tone(p.r), borderWidth: 2 }
              : { color: tone(p.r), borderColor: palette.surface, borderWidth: 2 },
          })),
        label: {
          show: true,
          formatter: (p: { name: string }) => p.name,
          position: 'right',
          distance: 6,
          color: palette.ink,
          fontSize: narrow ? 10 : 11,
        },
        labelLayout: { hideOverlap: true },
        emphasis: { scale: 1.4, label: { fontWeight: 'bold' } },
      },
    ],
  }
}

export function describeCostBenefit(all: ProgramResult[], muted: ReadonlySet<number> = new Set()): string {
  const results = all.filter((r) => !muted.has(r.program_id)) // the selected ones, as the headline counts
  if (results.length === 0) return 'No programs to show.'
  const labeled = results.filter((r) => !isNotLabeled(r)) // the ones the headline counts
  const of = labeled.length < results.length ? 'programs labeled for the disease named' : undefined
  const costs = results.map((r) => r.total_cost)
  return (
    `Total cost against the value of the yield preserved for ${results.length} programs. ` +
    (labeled.length > 1 ? `${countGroups(labeled, { of })}. ` : '') +
    `Total costs run from ${formatDollars(Math.min(...costs))} to ${formatDollars(Math.max(...costs))} per acre.`
  )
}
