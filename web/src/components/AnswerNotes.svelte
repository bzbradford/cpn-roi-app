<script lang="ts">
  import type { ProgramResult, RoiResponse } from '@/lib/api/client'
  import { summarize } from '@/lib/summary'

  // How to read the answer: how sure it is, and that the programs expected to pay are options. Under the
  // results' views, so the headline, the tiles and the chart come first
  let { result, selected }: { result: RoiResponse; selected: ProgramResult[] } = $props()

  const s = $derived(summarize(result, selected))
</script>

{#if s}
  <div class="space-y-1 text-sm text-ink-muted">
    <p>{s.certainty}</p>
    {#if s.options}<p>{s.options}</p>{/if}
  </div>
{/if}
