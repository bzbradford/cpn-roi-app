<script lang="ts">
  import { RadioGroup } from 'bits-ui'

  import type { CropState } from '@/lib/crop-state.svelte'
  import { CUSTOM, classDetail, className, classRange, severityInput } from '@/lib/pressure'

  import InfoTip from './InfoTip.svelte'
  import NumberField from './NumberField.svelte'

  // The disease pressure: a class (provisional, PLAN Q6), or a custom value of the crop's severity input
  let { crop, id }: { crop: CropState; id: string } = $props()

  const spec = $derived(crop.spec)
  const input = $derived(severityInput(spec))
  // the number box for a custom value, without the presets the API derives from the classes
  const plain = $derived(input ? { ...input, presets: {} } : null)
  const choice = $derived(crop.pressureClass ?? CUSTOM)
  const about = $derived(
    `${input?.description ?? ''} Each class’s results are calculated at the average untreated severity of its trials. The classes are provisional.`,
  )

  const item =
    'group flex w-full items-start gap-2.5 rounded-md border border-line px-3 py-2 text-left hover:border-brand-600 focus-visible:outline-2 focus-visible:outline-brand-600 data-[state=checked]:border-brand-600 data-[state=checked]:bg-brand-50'
</script>

{#snippet dot()}
  <span
    class="mt-1 flex size-4 shrink-0 items-center justify-center rounded-full border border-control group-data-[state=checked]:border-brand-600"
    aria-hidden="true"
  >
    <span class="size-2 rounded-full bg-brand-600 opacity-0 group-data-[state=checked]:opacity-100"></span>
  </span>
{/snippet}

{#if input && plain}
  <div class="space-y-1.5">
    <div>
      <div class="flex items-center gap-1">
        <span id={`${id}-label`} class="font-semibold">Disease pressure</span>
        <InfoTip text={about} label="disease pressure" />
      </div>
      <p id={`${id}-scale`} class="text-sm text-ink-muted">
        {input.label} ({input.unit}) in an untreated field
      </p>
    </div>
    <RadioGroup.Root
      class="space-y-1.5"
      aria-labelledby={`${id}-label`}
      aria-describedby={`${id}-scale`}
      value={choice}
      onValueChange={(v) => crop.choosePressure(v)}
    >
      {#each spec.pressure_classes as c (c.id)}
        <RadioGroup.Item value={c.id} class={item}>
          {@render dot()}
          <span class="min-w-0 flex-1">
            <span class="flex flex-wrap items-baseline justify-between gap-x-2">
              <span class="font-semibold">{className(c)}</span>
              <span class="text-sm tabular-nums">{classRange(c, input.unit)}</span>
            </span>
            <span class="flex flex-wrap items-center gap-x-2 text-xs text-ink-muted">
              {classDetail(c, input.unit)}
              {#if c.thin}
                <span class="rounded-sm border border-control px-1 font-semibold">few trials</span>
              {/if}
            </span>
          </span>
        </RadioGroup.Item>
      {/each}
      <RadioGroup.Item value={CUSTOM} class={item}>
        {@render dot()}
        <span class="min-w-0 flex-1">
          <span class="font-semibold">Custom value</span>
          <span class="block text-xs text-ink-muted">
            Your own {input.label.toLowerCase()}, {input.min}–{input.max}
            {input.unit}
          </span>
        </span>
      </RadioGroup.Item>
    </RadioGroup.Root>
    {#if choice === CUSTOM}
      <div class="pt-1">
        <NumberField
          {id}
          input={plain}
          bind:value={crop.values[spec.severity_input]}
          error={crop.errors[spec.severity_input] ?? null}
        />
      </div>
    {/if}
  </div>
{/if}
