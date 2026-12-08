<script lang="ts">
  import { APPLICATION_COST } from '@/lib/catalog'
  import type { CropState } from '@/lib/crop-state.svelte'
  import { formatDollars } from '@/lib/format'
  import { parseCost, totalCost } from '@/lib/inputs'

  import InfoTip from './InfoTip.svelte'
  import NumberField from './NumberField.svelte'

  let { crop }: { crop: CropState } = $props()

  const appl = $derived(crop.spec.inputs[APPLICATION_COST])
  // Per-row text and error, so a bad entry stays visible instead of snapping back
  let typed: Record<number, string> = $state({})
  let rowErrors: Record<number, string | null> = $state({})

  function shown(id: number): string {
    if (id in typed) return typed[id] ?? ''
    const cost = crop.costs[id]
    return cost == null ? '' : cost.toFixed(2)
  }

  function edit(id: number, text: string) {
    typed[id] = text
    const { value, error } = parseCost(text)
    rowErrors[id] = error
    if (!error) crop.costs[id] = value
  }

  function reset() {
    typed = {}
    rowErrors = {}
    crop.resetCosts()
  }
</script>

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

  <table class="w-full text-sm">
    <caption class="mb-2 text-left">
      <span class="flex items-center gap-1 font-semibold">
        Product cost ($/acre)
        <InfoTip
          label="product costs"
          text="All product costs default to current U.S. market median prices; change them to reflect local pricing. Clear a cost to leave that program out."
        />
      </span>
    </caption>
    <thead class="text-left text-ink-muted">
      <tr class="border-b border-line">
        <th scope="col" class="py-1 pr-2 font-normal">Program</th>
        <th scope="col" class="py-1 pr-2 text-right font-normal">Product</th>
        <th scope="col" class="py-1 text-right font-normal">Total</th>
      </tr>
    </thead>
    <tbody>
      {#each crop.spec.programs as program (program.id)}
        {@const cost = crop.costs[program.id]}
        {@const id = `${crop.spec.crop}-cost-${program.id}`}
        <tr class="border-b border-line/60 align-top">
          <th scope="row" class="py-1.5 pr-2 text-left font-normal">
            <label for={id}>
              {program.name}
              <span class="block text-xs text-ink-muted">
                {program.rate} · {program.applications}
                {program.applications === 1 ? 'application' : 'applications'}
              </span>
            </label>
          </th>
          <td class="py-1.5 pr-2 text-right">
            <input
              {id}
              type="text"
              inputmode="decimal"
              autocomplete="off"
              placeholder="Left out"
              class="w-24 rounded-md border-control py-1 text-right text-sm shadow-sm focus:border-brand-600 focus:ring-brand-600 aria-invalid:border-loss"
              value={shown(program.id)}
              oninput={(e) => edit(program.id, e.currentTarget.value)}
              aria-invalid={!!rowErrors[program.id]}
            />
            {#if rowErrors[program.id]}
              <p class="mt-0.5 text-xs text-loss">{rowErrors[program.id]}</p>
            {/if}
          </td>
          <td class="py-1.5 text-right tabular-nums">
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
