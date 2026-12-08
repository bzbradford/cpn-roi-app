const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

/** $1,234.50: costs are shown to the cent, never rounded to a coarser step (legacy audit L18) */
export function formatDollars(value: number): string {
  return dollars.format(value)
}
