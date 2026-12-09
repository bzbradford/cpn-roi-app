<script lang="ts">
  import type { RoiResponse } from '@/lib/api/client'
  import type { CropSpec } from '@/lib/catalog'

  let { result, spec, defaults }: { result: RoiResponse; spec: CropSpec; defaults: string[] } = $props()

  const p = $derived(spec.provenance)
</script>

<div class="mt-auto space-y-1.5 border-t border-line pt-3 text-xs/relaxed text-ink-muted">
  <p><strong class="text-ink">Chance to break even:</strong> {result.probability_note}</p>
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
      </a>{/if}.
  </p>
  <details class="group">
    <summary class="cursor-pointer font-semibold text-brand-700 hover:underline">
      About these estimates
    </summary>
    <dl class="mt-1.5 grid gap-x-4 gap-y-1 sm:grid-cols-[max-content_1fr]">
      {#if p.data_years}<dt class="font-semibold">Trial years</dt>
        <dd>{p.data_years}</dd>{/if}
      {#if p.cost_source}<dt class="font-semibold">Default costs</dt>
        <dd>{p.cost_source}</dd>{/if}
      <dt class="font-semibold">Parameters</dt>
      <dd>{result.parameters_version}</dd>
      {#if result.source.notes.length}
        <dt class="font-semibold">Notes</dt>
        <dd>
          <ul class="list-disc space-y-0.5 pl-4">
            {#each result.source.notes as note (note)}<li>{note}</li>{/each}
          </ul>
        </dd>
      {/if}
    </dl>
  </details>
</div>
