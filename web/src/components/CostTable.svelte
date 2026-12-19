<script lang="ts">
  import { APPLICATION_COST } from '@/lib/catalog'
  import type { CropState } from '@/lib/crop-state.svelte'
  import { costNote } from '@/lib/flags'
  import { formatDollars } from '@/lib/format'
  import { halves, parseCost, passesNote, totalCost } from '@/lib/inputs'

  import InfoTip from './InfoTip.svelte'
  import NumberField from './NumberField.svelte'

  let { crop }: { crop: CropState } = $props()

  const appl = $derived(crop.spec.inputs[APPLICATION_COST])
  const ids = $derived(`${crop.spec.crop}-programs`)
  // Per-row text, so a bad entry stays visible instead of snapping back; its error lives in the crop state
  let typed: Record<number, string> = $state({})

  // On a medium-width screen (the panel above the results, sm to lg) the programs run in two columns
  const columns = $derived(halves(crop.spec.programs))
  const checked = $derived(crop.spec.programs.filter((p) => crop.selected[p.id]).length)
  // checked programs without a default cost that still need one
  const needCost = $derived(crop.costIssues.needCost)
  const summary = $derived(
    `${checked} of ${crop.spec.programs.length} programs checked` +
      (crop.costsChanged ? ' · your costs' : ' · default costs') +
      (needCost ? ` · ${needCost} need${needCost === 1 ? 's' : ''} a cost` : ''),
  )

  function shown(id: number): string {
    if (id in typed) return typed[id] ?? ''
    const cost = crop.costs[id]
    return cost == null ? '' : cost.toFixed(2)
  }

  function edit(id: number, text: string) {
    typed[id] = text
    const { value, error } = parseCost(text)
    crop.costErrors[id] = error
    if (!error) crop.costs[id] = value
  }

  // The select-all box shows the mixed state when some programs are checked
  let all: HTMLInputElement | undefined = $state()
  $effect(() => {
    if (all) all.indeterminate = crop.selection === 'some'
  })
</script>

<!-- The cost tab's content (CropPanel holds the tabs and the reset). Each program takes three rows: its
     name across the full width (long combination names fit), its rate and notes across the full width (a
     missing default cost says so on the same line), then its cost box and total under the column
     headings, so text and boxes never share a row. Between sm and lg (the panel above the results) the
     programs run in two tables side by side, each half with its headings; elsewhere the second half's
     headings are only for screen readers, so the two read as one list -->
<div class="space-y-4">
  {#if appl}
    <NumberField
      id={`${crop.spec.crop}-${APPLICATION_COST}`}
      input={appl}
      bind:value={crop.values[APPLICATION_COST]}
      error={crop.errors[APPLICATION_COST] ?? null}
      slider={false}
    />
  {/if}

  <div id={`${ids}-caption`} class="mb-1 text-left text-sm">
    <span class="flex items-center gap-1 font-semibold">
      Product cost ($/acre)
      <InfoTip
        label="product costs"
        text="Product costs default to U.S. median prices from the calculator’s cost surveys; change them to reflect local pricing. A few programs have no default cost: enter yours to include them. Uncheck the programs you can’t use: they stay in the results, grayed out below the rest. Clear a cost to leave a program out entirely."
      />
    </span>
    <span class="block text-xs font-normal text-ink-muted">{summary}</span>
  </div>
  <div class="sm:max-lg:grid sm:max-lg:grid-cols-2 sm:max-lg:gap-6">
    {#each columns as half, side (side)}
      <table class="w-full table-fixed text-sm" aria-labelledby={`${ids}-caption`}>
        <colgroup>
          <col class="w-7" />
          <col />
          <col class="w-24" />
          <col class="w-16" />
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
            <th scope="col" class="w-24 py-1.5 pr-2 text-right font-normal">Product</th>
            <th scope="col" class="w-16 py-1.5 text-right font-normal">Total</th>
          </tr>
        </thead>
        {#each half as program (program.id)}
          {@const cost = crop.costs[program.id]}
          {@const id = `${ids}-cost-${program.id}`}
          {@const on = !!crop.selected[program.id]}
          {@const errorId = `${id}-error`}
          {@const basis = program.default_cost_basis}
          {@const passes = passesNote(program)}
          {@const detail = [program.rate, passes, basis === 'derived' ? 'derived cost' : '']
            .filter(Boolean)
            .join(' · ')}
          <tbody class={['border-b border-line/60', !on && 'text-ink-muted']}>
            <tr>
              <td rowspan="3" class="pt-2 pr-2 align-top">
                <input
                  type="checkbox"
                  class="size-4 rounded-sm border-control text-brand-600 focus:ring-brand-600"
                  bind:checked={() => on, (v) => (crop.selected[program.id] = v)}
                  aria-label={`Check ${program.name}`}
                />
              </td>
              <th scope="rowgroup" colspan="3" class="pt-1.5 text-left font-normal">
                <label for={id} class="leading-tight">{program.name}</label>
                {#if basis !== 'legacy' || program.notes?.length}
                  <InfoTip label={`${program.name}’s cost`} text={costNote(program)} />
                {/if}
              </th>
            </tr>
            <tr>
              <td colspan="3" class="pb-1 text-xs/snug text-ink-muted">
                {detail}{#if basis === null}
                  · <span id={`${id}-none`} class="font-semibold text-brand-700">
                    No default cost: enter yours
                  </span>
                {/if}
              </td>
            </tr>
            <tr>
              <td class="pb-2"></td>
              <td class="pr-2 pb-2 text-right align-top">
                <input
                  {id}
                  type="text"
                  inputmode="decimal"
                  autocomplete="off"
                  placeholder={program.default_cost === null ? '$/acre' : 'Left out'}
                  class="w-20 rounded-md border-control px-2 py-0.5 text-right text-sm tabular-nums shadow-sm focus:border-brand-600 focus:ring-brand-600 aria-invalid:border-loss"
                  value={shown(program.id)}
                  oninput={(e) => edit(program.id, e.currentTarget.value)}
                  aria-invalid={!!crop.costErrors[program.id]}
                  aria-describedby={[
                    crop.costErrors[program.id] ? errorId : '',
                    basis === null ? `${id}-none` : '',
                  ]
                    .filter(Boolean)
                    .join(' ') || undefined}
                />
                {#if crop.costErrors[program.id]}
                  <p id={errorId} class="mt-0.5 text-xs text-loss">{crop.costErrors[program.id]}</p>
                {/if}
              </td>
              <td class="pt-1 pb-2 text-right align-top whitespace-nowrap tabular-nums">
                {#if cost == null || crop.values[APPLICATION_COST] == null || crop.errors[APPLICATION_COST]}
                  <span class="text-ink-muted">–</span>
                {:else}
                  {formatDollars(totalCost(program, cost, crop.values[APPLICATION_COST]))}
                {/if}
              </td>
            </tr>
          </tbody>
        {/each}
      </table>
    {/each}
  </div>
</div>
