<script lang="ts">
  import { Tooltip } from 'bits-ui'
  import type { Snippet } from 'svelte'

  import { cursor } from '@/lib/cursor'
  import { tipLines, type TipText } from '@/lib/tip'

  // Text with a note: dotted underline and a pointing cursor, the note in a tooltip that follows the pointer (below and right of
  // it, so it never covers what's just above). Focusable by default, so the note opens from the keyboard too
  // (then beside the text); `focusable={false}` where a long list would add a tab stop per row, and the
  // caller ties the note to its control another way (an sr-only description, `flattenTip`). The note is
  // plain text (a paragraph per line) or lines with bold labels (`TipLine`)
  let {
    text,
    focusable = true,
    children,
  }: { text: TipText; focusable?: boolean; children: Snippet } = $props()

  const lines = $derived(tipLines(text))

  // Opened by keyboard focus, the note sits by the text; by the pointer, it follows the pointer
  let byKeyboard = $state(false)
</script>

<Tooltip.Root delayDuration={150} disableHoverableContent>
  <Tooltip.Trigger tabindex={focusable ? 0 : -1}>
    {#snippet child({ props })}
      <span
        {...props}
        class="cursor-pointer underline decoration-ink-muted decoration-dotted underline-offset-2 focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-brand-600"
        onpointerenter={(e) => {
          byKeyboard = false
          ;(props.onpointerenter as ((e: PointerEvent) => void) | undefined)?.(e)
        }}
        onfocus={(e) => {
          byKeyboard = e.currentTarget.matches(':focus-visible')
          ;(props.onfocus as ((e: FocusEvent) => void) | undefined)?.(e)
        }}
      >
        {@render children()}
      </span>
    {/snippet}
  </Tooltip.Trigger>
  <Tooltip.Portal>
    <Tooltip.Content
      customAnchor={byKeyboard ? null : cursor}
      updatePositionStrategy={byKeyboard ? 'optimized' : 'always'}
      side="bottom"
      align="start"
      sideOffset={byKeyboard ? 6 : 18}
      alignOffset={byKeyboard ? 0 : 8}
      class="z-50 max-w-xs space-y-1 rounded-md bg-ink px-3 py-2 text-sm font-normal tracking-normal text-surface-raised normal-case shadow-lg"
    >
      {#each lines as line, i (i)}
        <p>
          {#if line.label}<span class="font-bold">{line.label}:</span>{' '}{/if}{line.text}
        </p>
      {/each}
    </Tooltip.Content>
  </Tooltip.Portal>
</Tooltip.Root>
