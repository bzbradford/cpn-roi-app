<script lang="ts">
  import { RadioGroup } from 'bits-ui'
  import { untrack } from 'svelte'

  import type { InputSpec } from '@/lib/catalog'
  import { formatNumber, formatWithUnit } from '@/lib/format'
  import { parseNumber, presetLabel, presetName } from '@/lib/inputs'
  import { niceTicks } from '@/lib/slider'

  import Slider from './Slider.svelte'
  import Tip from './Tip.svelte'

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
  const ticks = $derived(niceTicks(input.min, input.max, input.step))
  const ends = $derived([
    { value: input.min, text: formatNumber(input.min) },
    { value: input.max, text: formatNumber(input.max) },
  ])
  const chip =
    'rounded-full border border-control px-3 py-0.5 text-sm hover:border-brand-600 focus-visible:outline-2 focus-visible:outline-brand-600 data-[state=checked]:border-brand-600 data-[state=checked]:bg-brand-50 data-[state=checked]:font-semibold data-[state=checked]:text-brand-800'

  // With presets, the box and slider show only for a custom value: picking "Custom" opens them at the
  // current value; a typed or slid value that happens to equal a preset stays custom until a preset is picked
  // svelte-ignore state_referenced_locally
  let custom = $state(presets.length > 0 && presetName(value, input) === null)
  const choice = $derived(custom ? 'custom' : (presetName(value, input) ?? 'custom'))
  const showBox = $derived(presets.length === 0 || choice === 'custom')

  function choose(name: string) {
    if (name === 'custom') {
      custom = true
      return
    }
    custom = false
    const preset = input.presets?.[name]
    if (preset !== undefined) value = preset
  }
</script>

<div class="space-y-1.5">
  <div class="flex items-center gap-1">
    <label id={`${id}-label`} for={id} class="font-semibold">
      <Tip text={input.description}>{input.label}</Tip>
    </label>
    <span class="text-sm text-ink-muted">({input.unit})</span>
  </div>

  {#if presets.length}
    <RadioGroup.Root
      class="flex flex-wrap gap-1.5"
      aria-labelledby={`${id}-label`}
      orientation="horizontal"
      value={choice}
      onValueChange={choose}
    >
      {#each presets as [name, preset] (name)}
        <RadioGroup.Item value={name} class={chip}>{presetLabel(name, preset, input.unit)}</RadioGroup.Item>
      {/each}
      <RadioGroup.Item value="custom" class={chip}>Custom</RadioGroup.Item>
    </RadioGroup.Root>
  {/if}

  <div class={['flex items-start gap-3', !showBox && 'hidden']}>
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
      <Slider
        class="min-w-0 flex-1 pt-2"
        min={input.min}
        max={input.max}
        step={input.step}
        value={value ?? input.default}
        {ticks}
        labels={ends}
        mark={input.default}
        markLabel={`Default: ${formatWithUnit(input.default, input.unit)}`}
        oninput={(v) => (value = v)}
        label={`${input.label} slider`}
        focusable={false}
      />
    {/if}
  </div>
  {#if error}
    <p id={errorId} class="text-sm text-loss">{error}</p>
  {/if}
</div>
