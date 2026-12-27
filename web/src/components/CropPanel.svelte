<script lang="ts">
  import { Tabs } from 'bits-ui'
  import { tick } from 'svelte'

  import type { CropId, CropSpec } from '@/lib/catalog'
  import { CropState, saveSharedField, sharedField } from '@/lib/crop-state.svelte'
  import { fieldInputs, tabMarker } from '@/lib/inputs'
  import { panelTabs, type InputsTab } from '@/lib/panel-tabs.svelte'
  import { RoiQuery } from '@/lib/roi-query.svelte'

  import ChoiceField from './ChoiceField.svelte'
  import CostTable from './CostTable.svelte'
  import DiseaseField from './DiseaseField.svelte'
  import NumberField from './NumberField.svelte'
  import PressureField from './PressureField.svelte'
  import Results from './Results.svelte'

  // open: whether this crop's tab is the one showing. A hidden panel keeps its state but asks for nothing;
  // reopened, it asks if what it would send has changed (a price or field input shared with another crop)
  let { spec, open = true }: { spec: CropSpec; open?: boolean } = $props()

  // The panel is keyed by crop in App, so the spec never changes under one state
  // svelte-ignore state_referenced_locally
  const shared = sharedField(spec)
  // svelte-ignore state_referenced_locally
  const crop = new CropState(spec, shared)
  crop.restore()
  $effect(() => crop.save())
  $effect(() => shared && saveSharedField(shared))
  // svelte-ignore state_referenced_locally
  const query = new RoiQuery(spec.crop as CropId)

  $effect(() => {
    if (open) query.update(crop.request)
  })
  $effect(() => () => query.dispose())

  // The inputs in two tabs, so the panel stays short: the field, and the programs and their costs. The tab
  // chosen is shared by every crop's panel (panelTabs), so switching crops doesn't flip it
  const markers = $derived({ field: tabMarker(crop.fieldIssues), costs: tabMarker(crop.costIssues) })

  // A reset remounts the tab's content, so a preset field leaves its Custom choice and typed costs clear. The
  // button goes away with the changes, so focus moves to the tab rather than falling to the page
  let resets = $state({ field: 0, costs: 0 })
  const triggers: Record<'field' | 'costs', HTMLElement | null> = $state({ field: null, costs: null })
  const changed = $derived(panelTabs.inputs === 'field' ? crop.fieldChanged : crop.costsChanged)
  async function reset() {
    const which = panelTabs.inputs
    if (which === 'field') crop.resetField()
    else crop.resetCosts()
    resets[which]++
    await tick()
    triggers[which]?.focus()
  }

  const trigger =
    'inline-flex items-center gap-1.5 border-b-2 border-transparent px-1 pb-2 text-base font-semibold whitespace-nowrap text-ink-muted hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600 data-[state=active]:border-brand-600 data-[state=active]:text-brand-700'
</script>

{#snippet marker(m: ReturnType<typeof tabMarker>)}
  {#if m}
    <span
      class={[
        'min-w-5 rounded-full px-1.5 text-center text-xs/5 font-bold tabular-nums',
        m.tone === 'error' ? 'bg-loss text-white' : 'bg-brand-50 text-brand-800 ring-1 ring-brand-600/40',
      ]}
      aria-hidden="true"
    >
      {m.count}
    </span>
    <span class="sr-only">({m.text})</span>
  {/if}
{/snippet}

<div
  class="grid items-start gap-5 lg:grid-cols-[20rem_minmax(0,1fr)] lg:gap-6 2xl:grid-cols-[22rem_minmax(0,1fr)]"
>
  <section class="rounded-lg border border-line bg-surface-raised p-4" aria-label="Your inputs">
    <Tabs.Root bind:value={() => panelTabs.inputs, (v) => (panelTabs.inputs = v as InputsTab)}>
      <div class="flex items-end justify-between gap-2 border-b border-line">
        <Tabs.List class="flex gap-5" aria-label="Inputs">
          <Tabs.Trigger value="field" class={trigger} bind:ref={triggers.field}>
            Your field{@render marker(markers.field)}
          </Tabs.Trigger>
          <Tabs.Trigger value="costs" class={trigger} bind:ref={triggers.costs}>
            Program costs{@render marker(markers.costs)}
          </Tabs.Trigger>
        </Tabs.List>
        {#if changed}
          <button
            type="button"
            class="mb-1 inline-flex size-8 shrink-0 items-center justify-center rounded-full text-ink-muted hover:bg-brand-50 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600"
            title={panelTabs.inputs === 'field'
              ? 'Reset to the defaults'
              : 'Reset to the defaults (product prices on every crop tab)'}
            aria-label={panelTabs.inputs === 'field'
              ? 'Reset your field to the defaults'
              : 'Reset prices and costs to the defaults, on every crop tab'}
            onclick={reset}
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

      <!-- Folded under the results' width (a phone, a narrow embed), the field inputs flow in two columns
           from sm, so the panel isn't one long strip of stretched controls -->
      <Tabs.Content value="field" class="pt-4">
        {#key resets.field}
          <div class="sm:max-lg:columns-2 sm:max-lg:gap-6">
            {#each fieldInputs(spec) as [name, input] (name)}
              {#if name === spec.severity_input && spec.diseases?.length}
                <div class="break-inside-avoid pb-4">
                  <DiseaseField {crop} id={`${spec.crop}-disease`} />
                </div>
              {/if}
              <div class="break-inside-avoid pb-4 last:pb-0">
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
              </div>
            {/each}
          </div>
        {/key}
      </Tabs.Content>

      <Tabs.Content value="costs" class="pt-4">
        {#key resets.costs}
          <CostTable {crop} />
        {/key}
      </Tabs.Content>
    </Tabs.Root>
  </section>

  <section
    class="flex min-w-0 flex-col rounded-lg border border-line bg-surface-raised p-4 sm:p-5"
    aria-labelledby={`${spec.crop}-results`}
  >
    <h2 id={`${spec.crop}-results`} class="sr-only">Results</h2>
    <Results {query} {crop} {open} />
  </section>
</div>
