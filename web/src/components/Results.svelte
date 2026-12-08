<script lang="ts">
  import type { CropSpec } from '@/lib/catalog'
  import { netBenefitHeight, netBenefitOption } from '@/lib/charts/netBenefit'
  import type { RoiQuery } from '@/lib/roi-query.svelte'

  import Chart from './Chart.svelte'
  import ResultsTable from './ResultsTable.svelte'

  let { query, spec, inputsValid }: { query: RoiQuery; spec: CropSpec; inputsValid: boolean } = $props()

  const result = $derived(query.result)
  const defaults = $derived(
    result?.defaults_applied
      .filter((name) => name !== 'application_cost')
      .map((name) => spec.inputs[name]?.label.toLowerCase() ?? name) ?? [],
  )
</script>

<div class="space-y-4" aria-busy={query.loading}>
  {#if !inputsValid}
    <p class="rounded-md border border-loss/40 bg-loss/5 p-3 text-sm text-loss" role="status">
      Fix the highlighted inputs to update the results.
    </p>
  {/if}
  {#if query.error}
    <p class="rounded-md border border-loss/40 bg-loss/5 p-3 text-sm text-loss" role="alert">{query.error}</p>
  {/if}

  {#if result}
    {#if result.results.length === 0}
      <p class="text-ink-muted">No programs included: enter a product cost for at least one program.</p>
    {:else}
      <div class={['space-y-4 transition-opacity', (query.loading || !inputsValid) && 'opacity-60']}>
        <Chart
          label={`Chart: expected net benefit per acre for ${result.results.length} programs`}
          height={netBenefitHeight(result.results.length)}
          build={(palette, width) => netBenefitOption(result.results, result.level, palette, width)}
        />
        <ResultsTable {result} />
      </div>
    {/if}

    <div class="space-y-1 border-t border-line pt-3 text-xs text-ink-muted">
      <p>{result.probability_note}</p>
      {#if defaults.length}
        <p>Using default values for: {defaults.join(', ')}.</p>
      {/if}
      <p>
        Estimates from university fungicide trials, not predictions.
        {#if result.source.citation}{result.source.citation}{/if}
        {#if result.source.doi}
          <a
            class="underline hover:text-brand-700"
            href={`https://doi.org/${result.source.doi}`}
            target="_blank"
            rel="noopener noreferrer"
          >
            doi:{result.source.doi}
          </a>{/if}. Parameters {result.parameters_version}.
      </p>
    </div>
  {:else if query.loading}
    <p class="text-ink-muted" role="status">Calculating…</p>
  {/if}
</div>
