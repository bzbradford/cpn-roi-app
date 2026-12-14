<script lang="ts">
  import { Tooltip } from 'bits-ui'

  import type { FlagTag } from '@/lib/flags'

  // A result's caveats as small tags; each tag's tooltip (and accessible name) is the whole caveat
  let { tags }: { tags: FlagTag[] } = $props()
</script>

{#if tags.length}
  <span class="mt-0.5 flex flex-wrap gap-1">
    {#each tags as tag (`${tag.kind}:${tag.short}`)}
      <Tooltip.Root delayDuration={150}>
        <Tooltip.Trigger
          class="inline-flex items-center gap-1 rounded-sm border border-control px-1 text-xs/tight font-normal whitespace-nowrap text-ink-muted hover:border-brand-600 hover:text-ink focus-visible:outline-2 focus-visible:outline-brand-600"
          aria-label={`${tag.short}: ${tag.message}`}
        >
          <svg viewBox="0 0 20 20" fill="currentColor" class="size-3" aria-hidden="true">
            {#if tag.kind === 'thin_data' || tag.kind === 'thin_disease_data'}
              <path
                d="M15.5 2A1.5 1.5 0 0 0 14 3.5v13a1.5 1.5 0 0 0 1.5 1.5h1a1.5 1.5 0 0 0 1.5-1.5v-13A1.5 1.5 0 0 0 16.5 2h-1ZM9.5 6A1.5 1.5 0 0 0 8 7.5v9A1.5 1.5 0 0 0 9.5 18h1a1.5 1.5 0 0 0 1.5-1.5v-9A1.5 1.5 0 0 0 10.5 6h-1ZM3.5 10A1.5 1.5 0 0 0 2 11.5v5A1.5 1.5 0 0 0 3.5 18h1A1.5 1.5 0 0 0 6 16.5v-5A1.5 1.5 0 0 0 4.5 10h-1Z"
              />
            {:else}
              <path
                fill-rule="evenodd"
                d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495ZM10 5a.75.75 0 0 1 .75.75v3.5a.75.75 0 0 1-1.5 0v-3.5A.75.75 0 0 1 10 5Zm0 9a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z"
                clip-rule="evenodd"
              />
            {/if}
          </svg>
          {tag.short}
        </Tooltip.Trigger>
        <Tooltip.Portal>
          <Tooltip.Content
            sideOffset={6}
            class="z-50 max-w-xs rounded-md bg-ink px-3 py-2 text-sm text-surface-raised shadow-lg"
          >
            {tag.message}
          </Tooltip.Content>
        </Tooltip.Portal>
      </Tooltip.Root>
    {/each}
  </span>
{/if}
