<script lang="ts">
  import { coverageNote } from '@/lib/coverage'

  // What the crop's comparison doesn't show, and why; nothing for a crop without such a note
  let { crop }: { crop: string } = $props()

  const note = $derived(coverageNote(crop))
</script>

{#if note}
  <p class="rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink-muted">
    <strong class="text-ink">{note.title}</strong>
    {note.text}
  </p>
{/if}
