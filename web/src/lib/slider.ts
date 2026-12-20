/**
 * The marks under a slider (`Slider.svelte`): tick values, and where a value sits along the thumb's travel.
 */

/** A label under a slider at a value */
export interface SliderLabel {
  value: number
  text: string
}

/** v without float noise (0.30000000000000004 → 0.3) */
function clean(v: number): number {
  return Number(v.toFixed(10))
}

/** Whether x is a whole multiple of step (to float noise) */
function multipleOf(x: number, step: number): boolean {
  const k = x / step
  return Math.abs(k - Math.round(k)) < 1e-9
}

/** Evenly spaced values from min to max, every `every`: −25, −20, …, 25 */
export function everyTick(min: number, max: number, every: number): number[] {
  const ticks: number[] = []
  for (let k = Math.ceil(clean(min / every)); clean(k * every) <= max; k++) ticks.push(clean(k * every))
  return ticks
}

/**
 * A few ticks over a slider's range: its ends, and the round values between them at the smallest "nice"
 * interval (1, 2 or 5 × a power of ten, a whole number of steps) that keeps to at most `intervals` intervals
 * (1–400 → 1, 100, 200, 300, 400; 0.01–10 → 0.01, 2, 4, …, 10). An inner tick crowding an end is dropped
 */
export function niceTicks(min: number, max: number, step: number, intervals = 5): number[] {
  if (!(max > min)) return [min]
  const span = max - min
  let every = span
  for (let p = Math.floor(Math.log10(span / intervals)) - 1; p <= Math.ceil(Math.log10(span)); p++) {
    const found = [1, 2, 5]
      .map((m) => m * 10 ** p)
      .find((n) => n >= step && multipleOf(n, step) && span / n <= intervals)
    if (found !== undefined) {
      every = found
      break
    }
  }
  const inner = everyTick(min, max, every).filter((v) => v - min >= 0.3 * every && max - v >= 0.3 * every)
  return [min, ...inner, max]
}

/** Where a value sits along the slider, 0 (min) to 1 (max), clamped */
export function sliderFraction(value: number, min: number, max: number): number {
  if (!(max > min)) return 0
  return Math.min(1, Math.max(0, (value - min) / (max - min)))
}
