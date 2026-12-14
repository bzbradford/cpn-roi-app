<script lang="ts">
  import { tick } from 'svelte'

  import type { CropId, CropSpec } from '@/lib/catalog'
  import { CropState } from '@/lib/crop-state.svelte'
  import { fieldInputs } from '@/lib/inputs'
  import { RoiQuery } from '@/lib/roi-query.svelte'

  import ChoiceField from './ChoiceField.svelte'
  import CostTable from './CostTable.svelte'
  import DiseaseField from './DiseaseField.svelte'
  import NumberField from './NumberField.svelte'
  import PressureField from './PressureField.svelte'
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

  // Remounts the fields on reset, so a preset field leaves its Custom choice too. The button goes away with
  // the changes, so focus moves to the card's heading rather than falling to the page
  let resets = $state(0)
  let heading: HTMLHeadingElement | undefined = $state()
  async function resetField() {
    crop.resetField()
    resets++
    await tick()
    heading?.focus()
  }
</script>

<div class="grid gap-5 lg:grid-cols-[20rem_minmax(0,1fr)] lg:gap-6">
  <div class="space-y-5">
    <section
      class="space-y-4 rounded-lg border border-line bg-surface-raised p-4"
      aria-labelledby={`${spec.crop}-field`}
    >
      <div class="flex items-center justify-between gap-2">
        <h2
          bind:this={heading}
          id={`${spec.crop}-field`}
          tabindex="-1"
          class="text-xl font-bold text-brand-700 focus:outline-none"
        >
          Your field
        </h2>
        {#if crop.fieldChanged}
          <button
            type="button"
            class="-m-1 inline-flex size-8 items-center justify-center rounded-full text-ink-muted hover:bg-brand-50 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600"
            title="Reset to the defaults"
            aria-label="Reset your field to the defaults"
            onclick={resetField}
          >
            <!-- a counterclockwise circular arrow -->
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              class="size-5"
              aria-hidden="true"
            >
              <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
              <path d="M3 3v5h5" />
            </svg>
          </button>
        {/if}
      </div>
      {#key resets}
        {#each fieldInputs(spec) as [name, input] (name)}
          {#if name === spec.severity_input && spec.diseases?.length}
            <DiseaseField {crop} id={`${spec.crop}-disease`} />
          {/if}
          {#if name === spec.severity_input && spec.pressure_classes.length}
            <PressureField {crop} id={`${spec.crop}-${name}`} />
          {:else if input.choice_only}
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
      {/key}
    </section>

    <CostTable {crop} />
  </div>

  <section
    class="flex min-w-0 flex-col rounded-lg border border-line bg-surface-raised p-4 sm:p-5"
    aria-labelledby={`${spec.crop}-results`}
  >
    <h2 id={`${spec.crop}-results`} class="sr-only">Results</h2>
    <Results {query} {crop} />
  </section>
</div>
