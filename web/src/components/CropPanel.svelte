<script lang="ts">
  import type { CropId, CropSpec } from '@/lib/catalog'
  import { CropState } from '@/lib/crop-state.svelte'
  import { fieldInputs } from '@/lib/inputs'
  import { RoiQuery } from '@/lib/roi-query.svelte'

  import ChoiceField from './ChoiceField.svelte'
  import CostTable from './CostTable.svelte'
  import NumberField from './NumberField.svelte'
  import Results from './Results.svelte'

  let { spec }: { spec: CropSpec } = $props()

  // The panel is keyed by crop in App, so the spec never changes under one state
  // svelte-ignore state_referenced_locally
  const crop = new CropState(spec)
  // svelte-ignore state_referenced_locally
  const query = new RoiQuery(spec.crop as CropId)

  $effect(() => {
    query.update(crop.request)
  })
  $effect(() => () => query.dispose())
</script>

<div class="grid gap-6 lg:grid-cols-[22rem_1fr]">
  <div class="space-y-6">
    <section
      class="space-y-4 rounded-lg border border-line bg-surface-raised p-4"
      aria-labelledby={`${spec.crop}-field`}
    >
      <h2 id={`${spec.crop}-field`} class="text-xl font-bold text-brand-700">Your field</h2>
      {#each fieldInputs(spec) as [name, input] (name)}
        {#if input.choice_only}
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
    class="min-w-0 self-start rounded-lg border border-line bg-surface-raised p-4"
    aria-labelledby={`${spec.crop}-results`}
  >
    <h2 id={`${spec.crop}-results`} class="mb-3 text-xl font-bold text-brand-700">Results</h2>
    <Results {query} {spec} inputsValid={crop.valid} />
  </section>
</div>
