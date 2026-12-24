<script lang="ts">
  import type { ProgramResult, RoiResponse } from '@/lib/api/client'
  import type { CropSpec } from '@/lib/catalog'
  import { flagTags, isNotLabeled, resultNote } from '@/lib/flags'
  import { formatDollars, formatNumber, formatProbability, formatSignedDollars } from '@/lib/format'
  import type { Heading } from '@/lib/compare'
  import { PAY_BORDER, PAY_LABELS, PAY_TEXT } from '@/lib/paying'

  import FlagTags from './FlagTags.svelte'
  import Tip from './Tip.svelte'

  // rows: section by section (compare.arrange), with the heading above each section's first row; muted: the
  // programs not selected
  let {
    result,
    spec,
    rows,
    muted,
    headings = new Map(),
  }: {
    result: RoiResponse
    spec?: CropSpec
    rows: ProgramResult[]
    muted: ReadonlySet<number>
    headings?: ReadonlyMap<number, Heading>
  } = $props()

  // a table body per section, so each heading (scope="rowgroup") names only its own rows
  const sections = $derived.by(() => {
    const out: { heading?: Heading; rows: ProgramResult[] }[] = []
    for (const r of rows) {
      const heading = headings.get(r.program_id)
      if (heading !== undefined || out.length === 0) out.push({ heading, rows: [] })
      out.at(-1)!.rows.push(r)
    }
    return out
  })
  // a section's heading: a faint band, with a bar in its group's color (as in the chart, netBenefit.ts)
  const headingClass = (h: Heading) => [
    'border-l-4 bg-brand-50 text-left text-[0.8125rem] font-bold text-ink',
    h.group ? PAY_BORDER[h.group] : 'border-ink-muted',
  ]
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
  aria-label={`Programs grouped by whether they are expected to pay, with ${innerPct}% and ${pct}% intervals`}
>
  {#each rows as r (r.program_id)}
    {@const off = muted.has(r.program_id)}
    {@const heading = headings.get(r.program_id)}
    {#if heading}
      <li class={['mt-4 px-3 py-1.5 first:mt-0', headingClass(heading)]} aria-hidden="true">
        {heading.text}
      </li>
    {/if}
    <li class={['rounded-lg border border-line p-3', off && 'bg-surface text-ink-muted']}>
      <div class="flex items-baseline justify-between gap-3">
        <p class="font-semibold">
          <Tip text={resultNote(r, spec)}>{r.program}</Tip>{#if off}<span class="sr-only">
              (not selected)
            </span>{:else if !isNotLabeled(r)}<span class="sr-only">
              ({PAY_LABELS[r.pay_group].toLowerCase()})
            </span>{/if}
          <span class="block text-xs font-normal text-ink-muted">{r.rate}</span>
          <FlagTags tags={flagTags(r, spec, result.disease)} />
        </p>
        <p class={['text-lg font-bold whitespace-nowrap', off ? 'text-ink-muted' : PAY_TEXT[r.pay_group]]}>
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
              (your prices)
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
      Fungicide programs grouped by whether they are expected to pay: expected net benefit per acre, with {innerPct}%
      and {pct}% intervals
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
          <Tip text={breakevenCostNote}>Breakeven cost</Tip>
        </th>
        <th scope="col" class="py-2 text-right font-semibold">
          <Tip text={result.probability_note}>Chance to break even</Tip>
        </th>
      </tr>
    </thead>
    {#each sections as section, s (section.rows[0]!.program_id)}
      <tbody>
        {#if section.heading}
          <!-- a gap above the section, but not under the column headings -->
          {#if s > 0}<tr aria-hidden="true"><td colspan="6" class="h-4"></td></tr>{/if}
          <tr>
            <th scope="rowgroup" colspan="6" class={['px-2.5 py-1.5', headingClass(section.heading)]}>
              {section.heading.text}
            </th>
          </tr>
        {/if}
        {#each section.rows as r (r.program_id)}
          {@const off = muted.has(r.program_id)}
          <tr class={['border-b border-line/60 hover:bg-brand-50/40', off && 'text-ink-muted']}>
            <th scope="row" class="py-2 pr-3 text-left font-normal">
              <Tip text={resultNote(r, spec)}>{r.program}</Tip>{#if off}<span class="sr-only">
                  (not selected)
                </span>{/if}
              <span class="block text-xs text-ink-muted">{r.rate}</span>
              <FlagTags tags={flagTags(r, spec, result.disease)} />
            </th>
            <td class="py-2 pr-3 text-right tabular-nums">
              {formatDollars(r.total_cost)}
              {#if r.cost_source === 'user'}<span class="block text-xs text-ink-muted">your prices</span>{/if}
            </td>
            <td class="py-2 pr-3 text-right tabular-nums">
              {formatNumber(r.yield_benefit)}
              <span class="block text-xs whitespace-nowrap text-ink-muted">
                {formatNumber(r.yield_benefit_low)} to {formatNumber(r.yield_benefit_high)}
              </span>
            </td>
            <td class="py-2 pr-3 text-right tabular-nums">
              <span class={['font-bold', off ? 'text-ink-muted' : PAY_TEXT[r.pay_group]]}>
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
    {/each}
  </table>
</div>
