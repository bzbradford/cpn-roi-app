const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 0 })
const decimal = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })
const smallDecimal = new Intl.NumberFormat('en-US', { maximumFractionDigits: 3 })

/** $1,234.50, −$3.00: costs are shown to the cent, never rounded to a coarser step (legacy audit L18) */
export function formatDollars(value: number): string {
  return dollars.format(value)
}

/** 0.8187 → 82% */
export function formatPercent(value: number): string {
  return percent.format(value)
}

/** 9.06 → "9.06", 3.937 → "3.94"; below 1, three decimals (alfalfa's tons): 0.068 → "0.068" */
export function formatNumber(value: number): string {
  return Math.abs(value) < 1 ? smallDecimal.format(value) : decimal.format(value)
}

/** A probability as a whole percent, never claiming certainty it doesn't have: 0.996 → ">99%", 0.003 → "<1%" */
export function formatProbability(value: number): string {
  if (value > 0.99) return '>99%'
  if (value < 0.01) return '<1%'
  return percent.format(value)
}
