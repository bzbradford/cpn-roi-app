const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 0 })
const decimal = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })
const smallDecimal = new Intl.NumberFormat('en-US', { maximumFractionDigits: 3 })

/** $1,234.50, −$3.00: costs are shown to the cent, never rounded to a coarser step (legacy audit L18) */
export function formatDollars(value: number): string {
  return dollars.format(value).replace('-', '−') // a true minus sign, as `formatSignedDollars`
}

/** 0.8187 → 82% */
export function formatPercent(value: number): string {
  return percent.format(value)
}

/** 9.06 → "9.06", 3.937 → "3.94"; below 1, three decimals (alfalfa's tons): 0.068 → "0.068" */
export function formatNumber(value: number): string {
  return (Math.abs(value) < 1 ? smallDecimal : decimal).format(value).replace('-', '−')
}

/** A probability as a whole percent, never claiming certainty it doesn't have: 0.996 → ">99%", 0.003 → "<1%" */
export function formatProbability(value: number): string {
  if (value > 0.99) return '>99%'
  if (value < 0.01) return '<1%'
  return percent.format(value)
}

/** A gain or loss with its sign: +$12.59, −$3.18 (a true minus sign) */
export function formatSignedDollars(value: number): string {
  const text = dollars.format(Math.abs(value))
  if (Math.round(value * 100) === 0) return text
  return value > 0 ? `+${text}` : `−${text}`
}

/** An axis tick in dollars, without cents when it's whole: 20 → "$20", −2.5 → "−$2.50" */
export function formatTickDollars(value: number): string {
  return formatDollars(value).replace(/\.00$/, '')
}

/** An input's value with its unit: 5 % → "5%", 180 bu/acre → "180 bu/acre", 5 $/bu → "$5.00/bu" */
export function formatWithUnit(value: number, unit: string): string {
  if (unit === '%') return `${decimal.format(value)}%`
  const money = /^\$\/(.+)$/.exec(unit)
  if (money) return `${dollars.format(value)}/${money[1]}`
  return `${decimal.format(value)} ${unit}`
}

/** The lowest to the highest of some gains or losses, to the cent as the table lists them: "+$3.41 to +$5.54" */
export function formatDollarRange(values: readonly number[]): string {
  const [low, high] = [Math.min(...values), Math.max(...values)].map(formatSignedDollars)
  return low === high ? low! : `${low} to ${high}`
}

/** The lowest to the highest of some probabilities, rounded as the table lists them: "51–56%", "<1% to 4%" */
export function formatProbabilityRange(values: readonly number[]): string {
  const [low, high] = [Math.min(...values), Math.max(...values)].map(formatProbability) as [string, string]
  if (low === high) return low
  return /[<>]/.test(low + high) ? `${low} to ${high}` : `${low.replace('%', '')}–${high}`
}
