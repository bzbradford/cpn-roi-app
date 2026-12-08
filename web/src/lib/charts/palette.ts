/** Chart colors, read from the design tokens in app.css so charts match the page */
export interface Palette {
  ink: string
  muted: string
  line: string
  brand: string
  gain: string
  loss: string
  surface: string
}

const TOKENS: Record<keyof Palette, string> = {
  ink: '--color-ink',
  muted: '--color-ink-muted',
  line: '--color-line',
  brand: '--color-brand-700',
  gain: '--color-gain',
  loss: '--color-loss',
  surface: '--color-surface-raised',
}

/** Fallbacks for tests and for a stylesheet that hasn't loaded */
export const DEFAULT_PALETTE: Palette = {
  ink: '#233b2d',
  muted: '#566359',
  line: '#dce2d7',
  brand: '#084d1a',
  gain: '#0b6623',
  loss: '#9c4239',
  surface: '#ffffff',
}

export function readPalette(element: Element = document.documentElement): Palette {
  const style = getComputedStyle(element)
  const entries = Object.entries(TOKENS).map(([key, token]) => {
    const value = style.getPropertyValue(token).trim()
    return [key, value || DEFAULT_PALETTE[key as keyof Palette]]
  })
  return Object.fromEntries(entries) as Palette
}

/** A hex color at an alpha, for fills: #9c4239 → rgba(156, 66, 57, 0.08) */
export function withAlpha(hex: string, alpha: number): string {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex)
  if (!m) return hex
  const [r, g, b] = m.slice(1).map((x) => parseInt(x, 16))
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}
