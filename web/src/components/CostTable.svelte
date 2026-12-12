<script lang="ts">
  import { onMount } from 'svelte'

  import { APPLICATION_COST } from '@/lib/catalog'
  import type { CropState } from '@/lib/crop-state.svelte'
  import { costBasis, costNote } from '@/lib/flags'
  import { formatDollars } from '@/lib/format'
  import { parseCost, totalCost } from '@/lib/inputs'

  import InfoTip from './InfoTip.svelte'
  import NumberField from './NumberField.svelte'

  let { crop }: { crop: CropState } = $props()

  const appl = $derived(crop.spec.inputs[APPLICATION_COST])
  const ids = $derived(`${crop.spec.crop}-programs`)
  // Per-row text, so a bad entry stays visible instead of snapping back; its error lives in the crop state
  let typed: Record<number, string> = $state({})

  // Open beside the results on a wide screen; folded on a phone, where the results come next
  let open = $state(true)
  onMount(() => {
    open = window.matchMedia('(min-width: 1024px)').matches
  })

  const checked = $derived(crop.spec.programs.filter((p) => crop.selected[p.id]).length)
  // checked programs without a default cost that still need one
  const needCost = $derived(
    crop.spec.programs.filter(
      (p) => p.default_cost === null && crop.selected[p.id] && crop.costs[p.id] == null,
    ).length,
  )
  const summary = $derived(
    `${checked} of ${crop.spec.programs.length} programs checked` +
      (crop.costsChanged || crop.values[APPLICATION_COST] !== appl?.default
        ? ' · your costs'
        : ' · default costs') +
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

  function reset() {
    typed = {}
    crop.resetCosts()
  }

  // The select-all box shows the mixed state when some programs are checked
  let all: HTMLInputElement | undefined = $state()
  $effect(() => {
    if (all) all.indeterminate = crop.selection === 'some'
  })
</script>

<details class="group rounded-lg border border-line bg-surface-raised" bind:open>
  <summary
    class="flex cursor-pointer list-none items-center justify-between gap-3 rounded-lg p-4 hover:bg-brand-50/50 focus-visible:outline-2 focus-visible:outline-brand-600 [&::-webkit-details-marker]:hidden"
  >
    <span>
      <span class="block font-heading text-xl font-bold text-brand-700">Programs and costs</span>
      <span class="block text-sm text-ink-muted">{summary}</span>
    </span>
    <svg
      viewBox="0 0 20 20"
      fill="currentColor"
      class="size-5 shrink-0 text-ink-muted transition-transform group-open:rotate-180"
      aria-hidden="true"
    >
      <path
        fill-rule="evenodd"
        d="M5.22 8.22a.75.75 0 0 1 1.06 0L10 11.94l3.72-3.72a.75.75 0 1 1 1.06 1.06l-4.25 4.25a.75.75 0 0 1-1.06 0L5.22 9.28a.75.75 0 0 1 0-1.06Z"
        clip-rule="evenodd"
      />
    </svg>
  </summary>

  <div class="space-y-4 px-4 pb-4">
    {#if appl}
      <NumberField
        id={`${crop.spec.crop}-${APPLICATION_COST}`}
        input={appl}
        bind:value={crop.values[APPLICATION_COST]}
        error={crop.errors[APPLICATION_COST] ?? null}
        slider={false}
      />
    {/if}

    <table class="w-full text-sm">
      <caption class="mb-1 text-left">
        <span class="flex items-center gap-1 font-semibold">
          Product cost ($/acre)
          <InfoTip
            label="product costs"
            text="Product costs default to U.S. median prices from the calculator’s cost surveys; change them to reflect local pricing. A few programs have no default cost: enter yours to include them. Uncheck the programs you can’t use: they stay in the results, grayed out below the rest. Clear a cost to leave a program out entirely."
          />
        </span>
      </caption>
      <thead class="text-left text-xs text-ink-muted">
        <tr class="border-b border-line">
          <th scope="col" class="w-7 py-1.5 font-normal">
            <input
              bind:this={all}
              id={`${ids}-all`}
              type="checkbox"
              class="size-4 rounded-sm border-control text-brand-600 focus:ring-brand-600"
              checked={crop.selection === 'all'}
              onchange={(e) => crop.selectAll(e.currentTarget.checked)}
              aria-label={`Check all programs (${checked} of ${crop.spec.programs.length} checked)`}
            />
          </th>
          <th scope="col" class="py-1.5 pr-2 font-normal">Program</th>
          <th scope="col" class="py-1.5 pr-2 text-right font-normal">Product</th>
          <th scope="col" class="py-1.5 text-right font-normal">Total</th>
        </tr>
      </thead>
      <tbody>
        {#each crop.spec.programs as program (program.id)}
          {@const cost = crop.costs[program.id]}
          {@const id = `${ids}-cost-${program.id}`}
          {@const on = !!crop.selected[program.id]}
          {@const errorId = `${id}-error`}
          {@const basis = costBasis(program)}
          <tr class={['border-b border-line/60', !on && 'text-ink-muted']}>
            <td class="py-1.5 pr-2 align-middle">
              <input
                type="checkbox"
                class="size-4 rounded-sm border-control text-brand-600 focus:ring-brand-600"
                bind:checked={() => on, (v) => (crop.selected[program.id] = v)}
                aria-label={`Check ${program.name}`}
              />
            </td>
            <th scope="row" class="py-1.5 pr-2 text-left align-middle font-normal">
              <label for={id} class="block leading-tight">{program.name}</label>
              <span class="text-xs text-ink-muted">
                {program.rate}{program.applications === 1
                  ? ''
                  : ` · ${program.applications} applications`}{basis === 'derived' ? ' · derived cost' : ''}
              </span>
              {#if basis !== 'default' || program.notes?.length}
                <InfoTip label={`${program.name}’s cost`} text={costNote(program)} />
              {/if}
              {#if basis === 'none'}
                <span id={`${id}-none`} class="block text-xs font-semibold text-brand-700">
                  No default cost: enter yours
                </span>
              {/if}
            </th>
            <td class="py-1.5 pr-2 text-right align-middle">
              <input
                {id}
                type="text"
                inputmode="decimal"
                autocomplete="off"
                placeholder={program.default_cost === null ? '$/acre' : 'Left out'}
                class="w-20 rounded-md border-control px-2 py-1 text-right text-sm tabular-nums shadow-sm focus:border-brand-600 focus:ring-brand-600 disabled:bg-surface aria-invalid:border-loss"
                value={shown(program.id)}
                oninput={(e) => edit(program.id, e.currentTarget.value)}
                aria-invalid={!!crop.costErrors[program.id]}
                aria-describedby={[
                  crop.costErrors[program.id] ? errorId : '',
                  basis === 'none' ? `${id}-none` : '',
                ]
                  .filter(Boolean)
                  .join(' ') || undefined}
              />
              {#if crop.costErrors[program.id]}
                <p id={errorId} class="mt-0.5 text-xs text-loss">{crop.costErrors[program.id]}</p>
              {/if}
            </td>
            <td class="py-1.5 text-right align-middle whitespace-nowrap tabular-nums">
              {#if cost == null || crop.values[APPLICATION_COST] == null}
                <span class="text-ink-muted">–</span>
              {:else}
                {formatDollars(totalCost(program, cost, crop.values[APPLICATION_COST]))}
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>

    <button
      type="button"
      class="rounded-md border border-control px-3 py-1 text-sm font-semibold text-brand-700 hover:border-brand-600 disabled:opacity-50"
      onclick={reset}
      disabled={!crop.costsChanged && crop.values[APPLICATION_COST] === appl?.default}
    >
      Reset costs
    </button>
  </div>
</details>
