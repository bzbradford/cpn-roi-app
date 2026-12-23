<script lang="ts">
  // A request that failed for good (retry.ts has tried again already), with a button to ask once more
  let { message, retry }: { message: string; retry: () => void } = $props()
</script>

<div
  class="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-md border border-loss/40 bg-loss/5 p-3 text-sm text-loss"
  role="alert"
>
  <p>{message}</p>
  <button
    type="button"
    class="rounded-md border border-control bg-surface-raised px-3 py-1 font-semibold text-brand-700 hover:border-brand-600"
    onclick={retry}
  >
    Try again
  </button>
</div>
