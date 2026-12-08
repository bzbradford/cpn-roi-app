<script lang="ts">
  import { RadioGroup } from 'bits-ui'

  import type { InputSpec } from '@/lib/catalog'

  import InfoTip from './InfoTip.svelte'

  let {
    id,
    input,
    value = $bindable(),
  }: { id: string; input: InputSpec; value: number | null | undefined } = $props()

  const presets = $derived(Object.entries(input.presets ?? {}))
</script>

<div class="space-y-1.5">
  <div class="flex items-center gap-1">
    <span id={`${id}-label`} class="font-semibold">{input.label}</span>
    <InfoTip text={input.description} label={input.label} />
  </div>
  <RadioGroup.Root
    class="flex gap-2"
    aria-labelledby={`${id}-label`}
    orientation="horizontal"
    bind:value={() => String(value ?? ''), (v) => (value = Number(v))}
  >
    {#each presets as [name, preset] (name)}
      <RadioGroup.Item
        value={String(preset)}
        class="rounded-full border border-control px-3 py-0.5 text-sm hover:border-brand-600 focus-visible:outline-2 focus-visible:outline-brand-600 data-[state=checked]:border-brand-600 data-[state=checked]:bg-brand-50 data-[state=checked]:text-brand-800"
      >
        {name}
      </RadioGroup.Item>
    {/each}
  </RadioGroup.Root>
</div>
