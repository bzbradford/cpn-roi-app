<script lang="ts">
  import type { CropSpec } from '@/lib/catalog'
  import { CropState } from '@/lib/crop-state.svelte'
  import { fieldInputs, isChoiceOnly } from '@/lib/inputs'

  import ChoiceField from './ChoiceField.svelte'
  import CostTable from './CostTable.svelte'
  import NumberField from './NumberField.svelte'

  let { spec }: { spec: CropSpec } = $props()

  // The panel is keyed by crop in App, so the spec never changes under one state
  // svelte-ignore state_referenced_locally
  const crop = new CropState(spec)
</script>

<div class="grid gap-6 lg:grid-cols-[22rem_1fr]">
  <div class="space-y-6">
    <section
      class="space-y-4 rounded-lg border border-line bg-surface-raised p-4"
      aria-labelledby={`${spec.crop}-field`}
    >
      <h2 id={`${spec.crop}-field`} class="text-xl font-bold text-brand-700">Your field</h2>
      {#each fieldInputs(spec) as [name, input] (name)}
        {#if isChoiceOnly(input)}
          <ChoiceField id={`${spec.crop}-${name}`} {input} bind:value={crop.values[name]} />
        {:else}
          <NumberField
            id={`${spec.crop}-${name}`}
            {input}
            bind:value={crop.values[name]}
            error={crop.errors[name] ?? null}
          />
        {/if}
      {/each}
    </section>

    <section
      class="rounded-lg border border-line bg-surface-raised p-4"
      aria-labelledby={`${spec.crop}-costs`}
    >
      <h2 id={`${spec.crop}-costs`} class="mb-4 text-xl font-bold text-brand-700">Treatment costs</h2>
      <CostTable {crop} />
    </section>
  </div>

  <section
    class="rounded-lg border border-line bg-surface-raised p-4"
    aria-labelledby={`${spec.crop}-results`}
  >
    <h2 id={`${spec.crop}-results`} class="text-xl font-bold text-brand-700">Results</h2>
    <p class="mt-2 text-ink-muted">
      Results will appear here once the API is connected: {crop.programs.length} of {spec.programs.length}
      programs included{crop.valid ? '' : '; fix the highlighted inputs first'}.
    </p>
  </section>
</div>
