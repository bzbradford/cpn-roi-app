<script lang="ts">
  import { APPLICATION_COST } from '@/lib/catalog'
  import type { CropState } from '@/lib/crop-state.svelte'
  import { programNote } from '@/lib/flags'
  import { costSummary, halves, passesNote } from '@/lib/inputs'

  import CostInput from './CostInput.svelte'
  import Tip from './Tip.svelte'

  let { crop }: { crop: CropState } = $props()

  const appl = $derived(crop.spec.inputs[APPLICATION_COST])
  const ids = $derived(`${crop.spec.crop}-programs`)
  const applId = $derived(`${crop.spec.crop}-${APPLICATION_COST}`)

  // The application cost's typed-entry error ("Not a number"). An unusable entry clears the value, so the
  // crop's own check flags it too and the results wait instead of using the last usable cost
  let applTyped: string | null = $state(null)
  function typedApplError(error: string | null) {
    applTyped = error
    if (error) crop.values[APPLICATION_COST] = null
  }
  // On a medium-width screen (the panel above the results, sm to lg) the programs run in two columns
  const columns = $derived(halves(crop.spec.programs))
  const checked = $derived(crop.spec.programs.filter((p) => crop.selected[p.id]).length)
  const summary = $derived(costSummary(crop.spec.programs, crop.selected, crop.costs, crop.costsChanged))

  // The select-all box shows the mixed state when some programs are checked
  let all: HTMLInputElement | undefined = $state()
  $effect(() => {
    if (all) all.indeterminate = crop.selection === 'some'
  })
</script>

<!-- The cost tab's content (CropPanel holds the tabs and the reset). The application cost on one line,
     its box at the right edge in line with the product costs' boxes. Each program takes two rows: its
     name and its cost box, the box in the same place on every row; then its rate and notes, with a
     blank cost's note ("No default cost", or "Enter a cost" once a default is cleared) or the box's
     error right-aligned below the box (CostInput shades an empty box). A program's cost note follows the pointer over its name (dotted
     underline) and is read with its cost box (an sr-only description), so the rows carry no info
     buttons. Between sm and lg (the panel above the results)
     the programs run in two tables side by side, each half with its headings; elsewhere the second
     half's headings are only for screen readers, so the two read as one list -->
<div class="space-y-4">
  {#if appl}
    {@const applError = applTyped ?? crop.errors[APPLICATION_COST] ?? null}
    <div>
      <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span class="font-semibold">
          <label for={applId}><Tip text={appl.description}>{appl.label}</Tip></label>
          ({appl.unit})
        </span>
        <CostInput
          id={applId}
          class="ml-auto"
          bind:value={crop.values[APPLICATION_COST]}
          bind:error={() => applTyped, (e) => typedApplError(e)}
          describedby={applError ? `${applId}-error` : undefined}
        />
      </div>
      {#if applError}
        <p id={`${applId}-error`} class="mt-1 text-sm text-loss">{applError}</p>
      {/if}
    </div>
  {/if}

  <div id={`${ids}-caption`} class="mb-1 text-left">
    <span class="font-semibold">
      <Tip
        text="Product costs default to U.S. median prices from the calculator’s cost surveys; change them to reflect local pricing. A few programs have no default cost: enter yours to include them. Uncheck the programs you can’t use: they stay in the results, grayed out below the rest. A program without a cost is left out of the results."
      >
        Product cost
      </Tip>
      ($/acre)
    </span>
    <span class="block text-xs font-normal text-ink-muted">{summary}</span>
  </div>
  <div class="sm:max-lg:grid sm:max-lg:grid-cols-2 sm:max-lg:gap-6">
    {#each columns as half, side (side)}
      <table class="w-full table-fixed text-sm" aria-labelledby={`${ids}-caption`}>
        <colgroup>
          <col class="w-7" />
          <col />
          <col class="w-20" />
        </colgroup>
        <thead class={['text-left text-xs text-ink-muted', side === 1 && 'sr-only sm:max-lg:not-sr-only']}>
          <tr class="border-b border-line">
            <th scope="col" class="w-7 py-1.5 font-normal">
              {#if side === 0}
                <input
                  bind:this={all}
                  id={`${ids}-all`}
                  type="checkbox"
                  class="size-4 rounded-sm border-control text-brand-600 focus:ring-brand-600"
                  checked={crop.selection === 'all'}
                  onchange={(e) => crop.selectAll(e.currentTarget.checked)}
                  aria-label={`Check all programs (${checked} of ${crop.spec.programs.length} checked)`}
                />
              {:else}
                <span class="sr-only">Checked</span>
              {/if}
            </th>
            <th scope="col" class="py-1.5 pr-2 font-normal">Program</th>
            <th scope="col" class="w-20 py-1.5 text-right font-normal">$/acre</th>
          </tr>
        </thead>
        {#each half as program (program.id)}
          {@const id = `${ids}-cost-${program.id}`}
          {@const on = !!crop.selected[program.id]}
          {@const error = crop.costErrors[program.id]}
          {@const blank = crop.costs[program.id] == null}
          {@const cleared = blank && program.default_cost !== null}
          {@const basis = program.default_cost_basis}
          {@const note = programNote(program, crop.spec)}
          {@const passes = passesNote(program)}
          {@const detail = [program.rate, passes, basis === 'derived' ? 'derived cost' : '']
            .filter(Boolean)
            .join(' · ')}
          <tbody class={['border-b border-line/60', !on && 'text-ink-muted']}>
            <tr>
              <td rowspan="2" class="pt-2 pr-2 align-top">
                <input
                  type="checkbox"
                  class="size-4 rounded-sm border-control text-brand-600 focus:ring-brand-600"
                  bind:checked={() => on, (v) => (crop.selected[program.id] = v)}
                  aria-label={`Check ${program.name}`}
                />
              </td>
              <th scope="rowgroup" class="pt-1.5 pr-2 text-left align-top font-normal">
                <label for={id} class="leading-tight">
                  {#if note}<Tip text={note} focusable={false}>{program.name}</Tip>{:else}{program.name}{/if}
                </label>
              </th>
              <td class="pt-1 text-right align-top">
                <CostInput
                  {id}
                  bind:value={() => crop.costs[program.id] ?? null, (v) => (crop.costs[program.id] = v)}
                  bind:error={
                    () => crop.costErrors[program.id] ?? null, (e) => (crop.costErrors[program.id] = e)
                  }
                  describedby={[
                    error ? `${id}-error` : cleared ? `${id}-status` : '',
                    note ? `${id}-note` : '',
                  ]
                    .filter(Boolean)
                    .join(' ')}
                />
                {#if note}<span id={`${id}-note`} class="sr-only">{note}</span>{/if}
              </td>
            </tr>
            <tr>
              <td colspan="2" class="pt-0.5 pb-2 text-xs/snug">
                <div class="flex flex-wrap justify-between gap-x-2">
                  <span class="text-ink-muted">{detail}</span>
                  {#if error}
                    <span id={`${id}-error`} class="ml-auto text-loss">{error}</span>
                  {:else if blank}
                    <span id={`${id}-status`} class="ml-auto font-semibold text-brand-700">
                      {cleared ? 'Enter a cost' : 'No default cost'}
                    </span>
                  {/if}
                </div>
              </td>
            </tr>
          </tbody>
        {/each}
      </table>
    {/each}
  </div>
</div>
