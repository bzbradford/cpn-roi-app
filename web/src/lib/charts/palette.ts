/** Chart colors, read from the design tokens in app.css so charts match the page */
export interface Palette {
  ink: string
  muted: string
  line: string
  brand: string
  accent: string
  gain: string
  loss: string
  surface: string
  /** Behind a section's heading, as in the table */
  band: string
  /** Categorical colors for compared programs, in fixed order */
  series: [string, string, string, string]
}

type Single = Exclude<keyof Palette, 'series'>

const TOKENS: Record<Single, string> = {
  ink: '--color-ink',
  muted: '--color-ink-muted',
  line: '--color-line',
  brand: '--color-brand-700',
  accent: '--color-accent',
  gain: '--color-gain',
  loss: '--color-loss',
  surface: '--color-surface-raised',
  band: '--color-brand-50',
}
const SERIES_TOKENS = ['--color-series-1', '--color-series-2', '--color-series-3', '--color-series-4']

/** The charts' font: the page's (--font-sans). Drawn on a canvas, so Chart.svelte loads it before the first draw */
export const CHART_FONT = "'Red Hat Text', sans-serif"

/** Fallbacks for tests and for a stylesheet that hasn't loaded */
export const DEFAULT_PALETTE: Palette = {
  ink: '#233b2d',
  muted: '#566359',
  line: '#dce2d7',
  brand: '#00572f',
  accent: '#6ba041',
  gain: '#0b6623',
  loss: '#9c4239',
  surface: '#ffffff',
  band: '#edf3df',
  series: ['#2a6fb8', '#c86a12', '#20a396', '#b8397a'],
}

export function readPalette(element: Element = document.documentElement): Palette {
  const style = getComputedStyle(element)
  const read = (token: string, fallback: string) => style.getPropertyValue(token).trim() || fallback
  const singles = Object.fromEntries(
    (Object.entries(TOKENS) as [Single, string][]).map(([key, token]) => [
      key,
      read(token, DEFAULT_PALETTE[key]),
    ]),
  ) as Record<Single, string>
  const series = SERIES_TOKENS.map((t, i) => read(t, DEFAULT_PALETTE.series[i]!)) as Palette['series']
  return { ...singles, series }
}

/** A hex color at an alpha, for fills: #9c4239 → rgba(156, 66, 57, 0.08) */
export function withAlpha(hex: string, alpha: number): string {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex)
  if (!m) return hex
  const [r, g, b] = m.slice(1).map((x) => parseInt(x, 16))
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}
