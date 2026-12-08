<script lang="ts">
  import { untrack } from 'svelte'

  import type { InputSpec } from '@/lib/catalog'
  import { parseNumber } from '@/lib/inputs'

  import InfoTip from './InfoTip.svelte'

  let {
    id,
    input,
    value = $bindable(),
    error,
    slider = true,
  }: {
    id: string
    input: InputSpec
    value: number | null | undefined
    error: string | null
    slider?: boolean
  } = $props()

  // What's in the box. Follows value when something else sets it (slider, preset, reset), but not while the
  // typed text already means that value ("5." stays "5." while typing)
  let text = $state('')
  $effect(() => {
    const v = value ?? null
    untrack(() => {
      if (parseNumber(text) !== v) text = v === null ? '' : String(v)
    })
  })

  const presets = $derived(Object.entries(input.presets ?? {}))
  const errorId = $derived(`${id}-error`)
</script>

<div class="space-y-1.5">
  <div class="flex items-center gap-1">
    <label for={id} class="font-semibold">{input.label}</label>
    <span class="text-sm text-ink-muted">({input.unit})</span>
    <InfoTip text={input.description} label={input.label} />
  </div>

  {#if presets.length}
    <div class="flex flex-wrap gap-1.5" role="group" aria-label={`${input.label} presets`}>
      {#each presets as [name, preset] (name)}
        <button
          type="button"
          class="rounded-full border border-control px-3 py-0.5 text-sm hover:border-brand-600 aria-pressed:border-brand-600 aria-pressed:bg-brand-50 aria-pressed:text-brand-800"
          aria-pressed={value === preset}
          onclick={() => (value = preset)}
        >
          {name} ({preset}{input.unit === '%' ? '%' : ` ${input.unit}`})
        </button>
      {/each}
    </div>
  {/if}

  <div class="flex items-center gap-3">
    <input
      {id}
      type="text"
      inputmode="decimal"
      autocomplete="off"
      class="w-28 rounded-md border-control text-right shadow-sm focus:border-brand-600 focus:ring-brand-600 aria-invalid:border-loss"
      bind:value={() => text, (t) => ((text = t), (value = parseNumber(t)))}
      aria-invalid={error !== null}
      aria-describedby={error ? errorId : undefined}
    />
    {#if slider}
      <input
        type="range"
        class="min-w-0 flex-1 accent-brand-600"
        min={input.min}
        max={input.max}
        step={input.step}
        value={value ?? input.default}
        oninput={(e) => (value = Number(e.currentTarget.value))}
        aria-label={`${input.label} slider`}
        tabindex="-1"
      />
    {/if}
  </div>
  {#if error}
    <p id={errorId} class="text-sm text-loss">{error}</p>
  {/if}
</div>
