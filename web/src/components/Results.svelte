<script lang="ts">
  import { Tabs } from 'bits-ui'

  import { COST_BENEFIT_HEIGHT, costBenefitOption } from '@/lib/charts/costBenefit'
  import { netBenefitHeight, netBenefitOption } from '@/lib/charts/netBenefit'
  import type { CropState } from '@/lib/crop-state.svelte'
  import { arrange, notLabeledHeading, unselectedIds } from '@/lib/compare'
  import { coverageNote } from '@/lib/coverage'
  import { csvFileName, resultsCsv } from '@/lib/csv'
  import { flagLegend, isNotLabeled, leftOutLines, selectedLeftOut } from '@/lib/flags'
  import { withinBand } from '@/lib/paying'
  import { otherClassesNote, payingByClass } from '@/lib/pressure'
  import { panelTabs, type ResultsView } from '@/lib/panel-tabs.svelte'
  import type { RoiQuery } from '@/lib/roi-query.svelte'
  import { WhatIfState } from '@/lib/what-if.svelte'

  import AnswerNotes from './AnswerNotes.svelte'
  import Chart from './Chart.svelte'
  import Tip from './Tip.svelte'
  import RequestError from './RequestError.svelte'
  import ResultsTable from './ResultsTable.svelte'
  import Sources from './Sources.svelte'
  import Summary from './Summary.svelte'
  import WhatIf from './WhatIf.svelte'

  let { query, crop, open }: { query: RoiQuery; crop: CropState; open: boolean } = $props()

  const spec = $derived(crop.spec)
  const result = $derived(query.result)
  // old results stay on screen, dimmed, while new ones load, while an input is unusable and after a failed request
  const stale = $derived(query.loading || !crop.valid || query.error !== null)
  // svelte-ignore state_referenced_locally
  const whatIf = new WhatIfState(crop, () => query.result?.results ?? [])
  // the selected programs first, those not labeled for the disease named under them, then the rest, muted
  const arranged = $derived(result ? arrange(result.results, crop.selected, result.disease) : null)
  // what the open dots mean, when some selected program is not labeled for the disease named
  const openMarks = $derived(
    result && arranged?.selected.some(isNotLabeled)
      ? `Open dots: ${notLabeledHeading(result.disease).toLowerCase()}.`
      : null,
  )
  const notShown = $derived(coverageNote(spec.crop))
  const legend = $derived(result ? flagLegend(result.results) : [])
  const productNames = $derived(new Map(result?.prices.map((p) => [p.product, p.name]) ?? []))
  // programs left out for want of a price, but not those the user unselected (set aside on purpose)
  const leftOut = $derived(result ? selectedLeftOut(result.left_out, crop.selected) : [])

  // Where programs would pay at other disease pressure (the response's per-class summary), for the answer
  // when nothing pays at the user's pressure
  const classNote = $derived.by(() => {
    if (!result) return null
    const counts = payingByClass(result, spec.pressure_classes, unselectedIds(spec.programs, crop.selected))
    return otherClassesNote(counts, result.pressure_class?.id ?? null)
  })

  function download() {
    if (!result) return
    const url = URL.createObjectURL(
      new Blob([resultsCsv(result, arranged?.rows, arranged?.muted)], { type: 'text/csv;charset=utf-8' }),
    )
    const a = Object.assign(document.createElement('a'), { href: url, download: csvFileName(spec.crop) })
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 0)
  }

  const tab =
    'border-b-2 border-transparent px-1 pb-2 text-sm font-semibold whitespace-nowrap text-ink-muted hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600 data-[state=active]:border-brand-600 data-[state=active]:text-brand-700 sm:text-base'
</script>

<div class="flex flex-1 flex-col gap-5" aria-busy={query.loading}>
  {#if !crop.valid}
    <p class="rounded-md border border-loss/40 bg-loss/5 p-3 text-sm text-loss" role="status">
      Fix the highlighted inputs to update the results.
    </p>
  {/if}
  {#if query.error}
    <RequestError message={query.error} retry={() => query.retry()} />
  {/if}

  {#if result}
    {#if result.results.length === 0 || !arranged}
      <p class="text-ink-muted">
        No programs to compare: enter prices for the products of at least one program on the Program costs
        tab.
      </p>
    {:else}
      <div class={['space-y-5 transition-opacity', stale && 'opacity-60']}>
        <Summary
          {result}
          {spec}
          selected={arranged.selected}
          noneSelected={crop.programSelection === 'none'}
          {classNote}
        />

        {#if leftOut.length}
          <div class="rounded-md border border-line bg-surface px-3 py-2 text-sm">
            <p class="font-semibold">
              {leftOut.length === 1 ? '1 program is' : `${leftOut.length} programs are`} not in the results
            </p>
            {#each leftOutLines(leftOut, (id) => productNames.get(id) ?? id) as line (line.reason)}
              <p class="mt-0.5 text-ink-muted">{line.reason}: {line.programs.join('; ')}.</p>
            {/each}
          </div>
        {/if}

        {#if notShown}
          <p class="rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink-muted">
            <strong class="text-ink">{notShown.title}</strong>
            {notShown.text}
          </p>
        {/if}

        <Tabs.Root bind:value={() => panelTabs.results, (v) => (panelTabs.results = v as ResultsView)}>
          <div class="flex items-end justify-between gap-4 border-b border-line">
            <Tabs.List
              class="flex gap-4 overflow-x-auto overflow-y-hidden sm:gap-6"
              aria-label="Results view"
            >
              <Tabs.Trigger value="compare" class={tab}>Compare programs</Tabs.Trigger>
              <Tabs.Trigger value="cost" class={tab}>Cost vs. benefit</Tabs.Trigger>
              <Tabs.Trigger value="whatif" class={tab}>What if…</Tabs.Trigger>
              <Tabs.Trigger value="table" class={tab}>Table</Tabs.Trigger>
            </Tabs.List>
            <button
              type="button"
              class="mb-1.5 hidden shrink-0 items-center gap-1.5 rounded-md px-2 py-1 text-sm font-semibold text-brand-700 hover:bg-brand-50 focus-visible:outline-2 focus-visible:outline-brand-600 sm:inline-flex"
              onclick={download}
            >
              <svg viewBox="0 0 20 20" fill="currentColor" class="size-4" aria-hidden="true">
                <path
                  d="M10.75 2.75a.75.75 0 0 0-1.5 0v8.614L6.295 8.235a.75.75 0 1 0-1.09 1.03l4.25 4.5a.75.75 0 0 0 1.09 0l4.25-4.5a.75.75 0 0 0-1.09-1.03l-2.955 3.129V2.75Z"
                />
                <path
                  d="M3.5 12.75a.75.75 0 0 0-1.5 0v2.5A2.75 2.75 0 0 0 4.75 18h10.5A2.75 2.75 0 0 0 18 15.25v-2.5a.75.75 0 0 0-1.5 0v2.5c0 .69-.56 1.25-1.25 1.25H4.75c-.69 0-1.25-.56-1.25-1.25v-2.5Z"
                />
              </svg>
              Download CSV
            </button>
          </div>

          <Tabs.Content value="compare" class="pt-4">
            <p class="mb-2 text-sm text-ink-muted">
              The bands are the {Math.round(result.inner_level * 100)}% (darker) and {Math.round(
                result.level * 100,
              )}% intervals for a program’s expected net benefit; the dot is the estimate (green: expected to
              pay; dark: about break even, {withinBand(result.breakeven_band)} of $0; red: not expected to pay).
              The number on the right is the
              <Tip text={result.probability_note}>chance to break even</Tip>.{#if arranged.muted.size}{' '}
                Programs you haven’t selected are grayed out at the bottom.{/if}{#if openMarks}{' '}{openMarks}{/if}
            </p>
            <Chart
              label={`Chart: expected net benefit per acre for ${result.results.length} programs`}
              height={(width) => netBenefitHeight(arranged.rows, width, arranged.headings)}
              build={(palette, width) =>
                netBenefitOption(
                  arranged.rows,
                  result.level,
                  palette,
                  width,
                  arranged.muted,
                  result.inner_level,
                  arranged.headings,
                )}
            />
            {#if legend.length}
              <ul class="mt-1 space-y-0.5 text-xs text-ink-muted">
                {#each legend as line (line)}<li>{line}</li>{/each}
              </ul>
            {/if}
          </Tabs.Content>

          <Tabs.Content value="cost" class="pt-4">
            <p class="mb-2 text-sm text-ink-muted">
              What each program costs against what the yield it preserves is worth at your price. Programs
              above the diagonal return more than they cost on average, the higher the more; those {withinBand(
                result.breakeven_band,
              )} of it (dark dots) are about break even. Whiskers show the
              {Math.round(result.level * 100)}% interval.{#if openMarks}{' '}{openMarks}{/if}
            </p>
            <Chart
              label={`Chart: total cost against the value of the yield preserved for ${result.results.length} programs`}
              height={COST_BENEFIT_HEIGHT}
              build={(palette, width) =>
                costBenefitOption(arranged.rows, result.level, palette, width, arranged.muted)}
            />
          </Tabs.Content>

          <Tabs.Content value="whatif" class="pt-4">
            {#if panelTabs.results === 'whatif'}
              <WhatIf {crop} state={whatIf} {open} />
            {/if}
          </Tabs.Content>

          <Tabs.Content value="table" class="pt-4">
            <ResultsTable
              {result}
              {spec}
              rows={arranged.rows}
              muted={arranged.muted}
              headings={arranged.headings}
            />
            <button
              type="button"
              class="mt-3 inline-flex items-center gap-1.5 rounded-md border border-control px-3 py-1 text-sm font-semibold text-brand-700 hover:border-brand-600 sm:hidden"
              onclick={download}
            >
              Download CSV
            </button>
          </Tabs.Content>
        </Tabs.Root>

        <AnswerNotes {result} selected={arranged.selected} />
      </div>
    {/if}

    <p class="text-sm text-ink-muted">
      <strong class="text-ink">Read the label.</strong>
      {result.label_note}
    </p>

    <Sources {result} {spec} />
  {:else if query.loading}
    <p class="text-ink-muted" role="status">Calculating…</p>
  {/if}
</div>
