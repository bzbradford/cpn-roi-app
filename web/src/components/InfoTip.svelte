<script lang="ts">
  import { Tooltip } from 'bits-ui'

  let { text, label }: { text: string; label: string } = $props()
</script>

<Tooltip.Root delayDuration={150}>
  <Tooltip.Trigger
    class="inline-flex size-5 items-center justify-center rounded-full text-ink-muted hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600"
    aria-label={`About ${label}`}
  >
    <svg viewBox="0 0 20 20" fill="currentColor" class="size-4" aria-hidden="true">
      <path
        fill-rule="evenodd"
        d="M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0Zm-7-4a1 1 0 1 1-2 0 1 1 0 0 1 2 0ZM9 9a.75.75 0 0 0 0 1.5h.25v2.75a.75.75 0 0 0 1.5 0V9.75A.75.75 0 0 0 10 9H9Z"
        clip-rule="evenodd"
      />
    </svg>
  </Tooltip.Trigger>
  <Tooltip.Portal>
    <Tooltip.Content
      sideOffset={6}
      class="z-50 max-w-xs rounded-md bg-ink px-3 py-2 text-sm text-surface-raised shadow-lg"
    >
      {text}
    </Tooltip.Content>
  </Tooltip.Portal>
</Tooltip.Root>
