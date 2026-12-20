<script lang="ts">
  import type { ClassValue } from 'svelte/elements'

  import { sliderFraction, type SliderLabel } from '@/lib/slider'

  // A range slider with tick marks and labels beneath (the ends' values, and any between). A native
  // <input type="range">, so the keyboard, the screen reader (aria-valuetext) and a value the slider can't
  // show (off its steps, out of its range, typed in a box beside it) all behave as the browser does: the
  // slider shows it at the nearest step and never writes it back. The thumb (1rem, app.css `.slider`) travels
  // from half a thumb in from each end, so the ticks and labels sit in that span, under the thumb's centre
  let {
    id,
    value,
    min,
    max,
    step,
    ticks = [],
    labels = [],
    oninput,
    valuetext,
    label,
    mark,
    markLabel,
    focusable = true,
    class: classes,
  }: {
    id?: string
    value: number
    min: number
    max: number
    step: number
    /** Values to mark under the track */
    ticks?: readonly number[]
    /** Text under the track at a value (the ends left- and right-aligned) */
    labels?: readonly SliderLabel[]
    oninput: (value: number) => void
    valuetext?: string
    /** An aria-label, when no <label for> names it */
    label?: string
    /** A value to mark above the track (the default), with a small downward triangle */
    mark?: number
    /** The mark's hover text ('Default: 55 bu/acre') */
    markLabel?: string
    /** false: out of the tab order (a box beside it takes the keyboard) */
    focusable?: boolean
    class?: ClassValue
  } = $props()

  // the thumb's centre at a fraction of the track: half a thumb (0.5rem) in from each end
  const at = (f: number) => `calc(0.5rem + (100% - 1rem) * ${f})`
  const fill = $derived(at(sliderFraction(value, min, max)))
</script>

<div class={classes}>
  <div class="relative">
    {#if mark !== undefined && mark >= min && mark <= max}
      <!-- above the track, its point just clear of the thumb's top edge; ticks are below -->
      <span
        class="absolute -top-1.5 size-0 -translate-x-1/2 border-x-[5px] border-t-[6px] border-x-transparent border-t-ink-muted"
        style:left={at(sliderFraction(mark, min, max))}
        title={markLabel}
        aria-hidden="true"
      ></span>
    {/if}
    <input
      {id}
      type="range"
      class="slider block w-full"
      style:--fill={fill}
      {min}
      {max}
      {step}
      {value}
      oninput={(e) => oninput(Number(e.currentTarget.value))}
      aria-valuetext={valuetext}
      aria-label={label}
      tabindex={focusable ? undefined : -1}
    />
  </div>
  {#if ticks.length || labels.length}
    <div class="relative" aria-hidden="true">
      <div class="relative h-1.5">
        {#each ticks as tick (tick)}
          <span
            class="absolute top-0 h-1.5 w-px -translate-x-1/2 bg-control"
            style:left={at(sliderFraction(tick, min, max))}
          ></span>
        {/each}
      </div>
      <div class="relative h-4 text-xs/4 text-ink-muted tabular-nums">
        {#each labels as l (l.value)}
          {@const f = sliderFraction(l.value, min, max)}
          <span
            class={['absolute top-0 whitespace-nowrap', f > 0 && f < 1 && '-translate-x-1/2']}
            style:left={f === 1 ? undefined : f === 0 ? '0' : at(f)}
            style:right={f === 1 ? '0' : undefined}
          >
            {l.text}
          </span>
        {/each}
      </div>
    </div>
  {/if}
</div>
