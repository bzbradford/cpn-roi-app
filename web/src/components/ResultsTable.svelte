<script lang="ts">
  import type { RoiResponse } from '@/lib/api/client'
  import { formatDollars, formatNumber, formatProbability } from '@/lib/format'

  import InfoTip from './InfoTip.svelte'

  let { result }: { result: RoiResponse } = $props()

  const pct = $derived(Math.round(result.level * 100))
</script>

<div class="overflow-x-auto">
  <table class="w-full min-w-176 text-sm">
    <caption class="sr-only">
      Fungicide programs ranked by expected net benefit per acre, with {pct}% intervals
    </caption>
    <thead class="text-left text-ink-muted">
      <tr class="border-b border-line align-bottom">
        <th scope="col" class="py-2 pr-3 font-semibold">Program</th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">Total cost</th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">
          Yield preserved
          <span class="block font-normal">({result.yield_units})</span>
        </th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">Expected net benefit</th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">{pct}% interval</th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">
          <span class="inline-flex items-center gap-1">
            Breakeven cost
            <InfoTip
              label="breakeven cost"
              text="The total cost (product plus application) at which the expected net benefit is zero."
            />
          </span>
        </th>
        <th scope="col" class="py-2 text-right font-semibold">
          <span class="inline-flex items-center gap-1">
            Breakeven probability
            <InfoTip label="breakeven probability" text={result.probability_note} />
          </span>
        </th>
      </tr>
    </thead>
    <tbody>
      {#each result.results as r (r.program_id)}
        <tr class="border-b border-line/60">
          <th scope="row" class="py-2 pr-3 text-left font-normal">
            {r.program}
            <span class="block text-xs text-ink-muted">{r.rate}</span>
          </th>
          <td class="py-2 pr-3 text-right tabular-nums">
            {formatDollars(r.total_cost)}
            {#if r.cost_source === 'user'}<span class="block text-xs text-ink-muted">your cost</span>{/if}
          </td>
          <td class="py-2 pr-3 text-right tabular-nums">{formatNumber(r.yield_benefit)}</td>
          <td
            class={[
              'py-2 pr-3 text-right font-semibold tabular-nums',
              r.net_benefit >= 0 ? 'text-gain' : 'text-loss',
            ]}
          >
            {formatDollars(r.net_benefit)}
          </td>
          <td class="py-2 pr-3 text-right whitespace-nowrap text-ink-muted tabular-nums">
            {formatDollars(r.net_benefit_low)} to {formatDollars(r.net_benefit_high)}
          </td>
          <td class="py-2 pr-3 text-right tabular-nums">{formatDollars(r.breakeven_cost)}</td>
          <td class="py-2 text-right tabular-nums">{formatProbability(r.breakeven_probability)}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
