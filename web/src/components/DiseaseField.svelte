<script lang="ts">
  import type { CropState } from '@/lib/crop-state.svelte'
  import { DISEASE_HELP, MIXED, diseaseHint, diseaseOptions } from '@/lib/inputs'

  import InfoTip from './InfoTip.svelte'

  // The main disease (D27), for a crop with diseases: it sets which control each program is credited with,
  // and what the disease pressure below measures
  let { crop, id }: { crop: CropState; id: string } = $props()

  const options = $derived(diseaseOptions(crop.spec))
  const hint = $derived(diseaseHint(crop.spec, crop.disease))
</script>

{#if options.length}
  <div class="space-y-1.5">
    <div class="flex items-center gap-1">
      <label for={id} class="font-semibold">Main disease</label>
      <InfoTip text={DISEASE_HELP} label="the main disease" />
    </div>
    <select
      {id}
      class="w-full rounded-md border-control shadow-sm focus:border-brand-600 focus:ring-brand-600"
      value={crop.disease ?? MIXED}
      onchange={(e) => crop.chooseDisease(e.currentTarget.value || null)}
      aria-describedby={hint ? `${id}-hint` : undefined}
    >
      {#each options as o (o.value)}
        <option value={o.value}>{o.label}</option>
      {/each}
    </select>
    {#if hint}
      <p id={`${id}-hint`} class="text-sm text-ink-muted">{hint}</p>
    {/if}
  </div>
{/if}
