<script lang="ts">
  // What stands in for something still loading: a spinner in a box of the size it will have, so the page
  // doesn't move when it comes. In the middle, but near the top of a tall one, to be on the screen
  let { label = 'Loading…', height }: { label?: string; height: number } = $props()
</script>

<div
  class="flex w-full items-start justify-center gap-2.5 rounded-md bg-brand-50/50 text-sm text-ink-muted"
  style:height={`${height}px`}
  style:padding-top={`${Math.max(0, Math.min(height / 2, 180) - 10)}px`}
  role="status"
>
  <svg
    viewBox="0 0 24 24"
    fill="none"
    class="size-5 text-brand-600 motion-safe:animate-spin"
    aria-hidden="true"
  >
    <circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="3" class="opacity-25" />
    <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" stroke-width="3" stroke-linecap="round" />
  </svg>
  {label}
</div>
