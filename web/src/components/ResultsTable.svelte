<script lang="ts">
  import type { ProgramResult, RoiResponse } from '@/lib/api/client'
  import type { CropSpec } from '@/lib/catalog'
  import { flagTags } from '@/lib/flags'
  import { formatDollars, formatNumber, formatProbability, formatSignedDollars } from '@/lib/format'

  import FlagTags from './FlagTags.svelte'
  import InfoTip from './InfoTip.svelte'

  // rows: checked programs first, then the unchecked (muted) ones
  let {
    result,
    spec,
    rows,
    muted,
  }: { result: RoiResponse; spec?: CropSpec; rows: ProgramResult[]; muted: ReadonlySet<number> } = $props()

  const firstMuted = $derived(rows.find((r) => muted.has(r.program_id))?.program_id)

  const pct = $derived(Math.round(result.level * 100))
  const innerPct = $derived(Math.round(result.inner_level * 100))
  const breakevenCostNote =
    'The total cost (product plus application) at which the expected net benefit is zero: the most the program can cost and still pay on average.'
</script>

{#snippet chance(p: number, off: boolean)}
  <span class="inline-flex items-center gap-2">
    <span class="hidden h-1.5 w-12 overflow-hidden rounded-full bg-line sm:block" aria-hidden="true">
      <span
        class={['block h-full rounded-full', off ? 'bg-control' : 'bg-brand-600']}
        style:width={`${p * 100}%`}
      ></span>
    </span>
    <span class="w-9 text-right font-semibold">{formatProbability(p)}</span>
  </span>
{/snippet}

<!-- Phone: one card per program -->
<ol
  class="space-y-2 sm:hidden"
  aria-label={`Programs ranked by expected net benefit, with ${innerPct}% and ${pct}% intervals`}
>
  {#each rows as r, i (r.program_id)}
    {@const off = muted.has(r.program_id)}
    {#if r.program_id === firstMuted && i > 0}
      <li class="pt-2 text-xs font-bold tracking-wide text-ink-muted uppercase" aria-hidden="true">
        Not checked
      </li>
    {/if}
    <li class={['rounded-lg border border-line p-3', off && 'bg-surface text-ink-muted']}>
      <div class="flex items-baseline justify-between gap-3">
        <p class="font-semibold">
          {#if !off}<span class="text-ink-muted">{i + 1}.</span>{/if}
          {r.program}{#if off}<span class="sr-only"> (not checked)</span>{/if}
          <span class="block text-xs font-normal text-ink-muted">{r.rate}</span>
          <FlagTags tags={flagTags(r, spec, result.disease)} />
        </p>
        <p
          class={[
            'text-lg font-bold whitespace-nowrap',
            off ? 'text-ink-muted' : r.net_benefit >= 0 ? 'text-gain' : 'text-loss',
          ]}
        >
          {formatSignedDollars(r.net_benefit)}
        </p>
      </div>
      <dl class="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
        <dt class="text-ink-muted">{innerPct}% interval</dt>
        <dd class="text-right tabular-nums">
          {formatDollars(r.net_benefit_inner_low)} to {formatDollars(r.net_benefit_inner_high)}
        </dd>
        <dt class="text-ink-muted">{pct}% interval</dt>
        <dd class="text-right tabular-nums">
          {formatDollars(r.net_benefit_low)} to {formatDollars(r.net_benefit_high)}
        </dd>
        <dt class="text-ink-muted">Chance to break even</dt>
        <dd class="text-right font-semibold">{formatProbability(r.breakeven_probability)}</dd>
        <dt class="text-ink-muted">Total cost</dt>
        <dd class="text-right tabular-nums">
          {formatDollars(r.total_cost)}{#if r.cost_source === 'user'}<span class="text-ink-muted">
              (yours)
            </span>{/if}
        </dd>
        <dt class="text-ink-muted">Breakeven cost</dt>
        <dd class="text-right tabular-nums">{formatDollars(r.breakeven_cost)}</dd>
        <dt class="text-ink-muted">Yield preserved</dt>
        <dd class="text-right tabular-nums">{formatNumber(r.yield_benefit)} {result.yield_units}</dd>
      </dl>
    </li>
  {/each}
</ol>

<!-- Wider screens: a table -->
<div class="hidden overflow-x-auto sm:block">
  <table class="w-full text-sm">
    <caption class="sr-only">
      Fungicide programs ranked by expected net benefit per acre, with {innerPct}% and {pct}% intervals
    </caption>
    <thead class="text-left text-xs text-ink-muted">
      <tr class="border-b border-line align-bottom">
        <th scope="col" class="py-2 pr-3 font-semibold">Program</th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">Total cost</th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">
          Yield preserved
          <span class="block font-normal">({result.yield_units})</span>
        </th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">
          Expected net benefit
          <span class="block font-normal">({innerPct}% and {pct}% intervals)</span>
        </th>
        <th scope="col" class="py-2 pr-3 text-right font-semibold">
          <span class="inline-flex items-center gap-1">
            Breakeven cost
            <InfoTip label="breakeven cost" text={breakevenCostNote} />
          </span>
        </th>
        <th scope="col" class="py-2 text-right font-semibold">
          <span class="inline-flex items-center gap-1">
            Chance to break even
            <InfoTip label="the chance to break even" text={result.probability_note} />
          </span>
        </th>
      </tr>
    </thead>
    <tbody>
      {#each rows as r, i (r.program_id)}
        {@const off = muted.has(r.program_id)}
        {#if r.program_id === firstMuted && i > 0}
          <tr>
            <th
              scope="rowgroup"
              colspan="6"
              class="pt-4 pb-1 text-left text-xs font-bold tracking-wide text-ink-muted uppercase"
            >
              Not checked
            </th>
          </tr>
        {/if}
        <tr class={['border-b border-line/60 hover:bg-brand-50/40', off && 'text-ink-muted']}>
          <th scope="row" class="py-2 pr-3 text-left font-normal">
            {r.program}{#if off}<span class="sr-only"> (not checked)</span>{/if}
            <span class="block text-xs text-ink-muted">{r.rate}</span>
            <FlagTags tags={flagTags(r, spec, result.disease)} />
          </th>
          <td class="py-2 pr-3 text-right tabular-nums">
            {formatDollars(r.total_cost)}
            {#if r.cost_source === 'user'}<span class="block text-xs text-ink-muted">your cost</span>{/if}
          </td>
          <td class="py-2 pr-3 text-right tabular-nums">
            {formatNumber(r.yield_benefit)}
            <span class="block text-xs whitespace-nowrap text-ink-muted">
              {formatNumber(r.yield_benefit_low)} to {formatNumber(r.yield_benefit_high)}
            </span>
          </td>
          <td class="py-2 pr-3 text-right tabular-nums">
            <span
              class={['font-bold', off ? 'text-ink-muted' : r.net_benefit >= 0 ? 'text-gain' : 'text-loss']}
            >
              {formatSignedDollars(r.net_benefit)}
            </span>
            <span class="block text-xs whitespace-nowrap text-ink-muted">
              {formatDollars(r.net_benefit_inner_low)} to {formatDollars(r.net_benefit_inner_high)}
            </span>
            <span class="block text-xs whitespace-nowrap text-ink-muted">
              {formatDollars(r.net_benefit_low)} to {formatDollars(r.net_benefit_high)}
            </span>
          </td>
          <td class="py-2 pr-3 text-right tabular-nums">{formatDollars(r.breakeven_cost)}</td>
          <td class="py-2 text-right tabular-nums">{@render chance(r.breakeven_probability, off)}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
