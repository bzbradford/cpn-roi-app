<script lang="ts">
  import { untrack } from 'svelte'

  import { formatCost, parseCost } from '@/lib/inputs'

  // A dollar cost box. While typing, the text stays as typed ("12.", "12.345"); a usable entry sets `value`
  // (rounded to the cent), an unusable one sets `error` and leaves `value` at the last usable cost. On leaving
  // the box a usable entry shows to the cent ("12.50"). A "$" sits inside the box's left edge once it holds a
  // cost (the placeholder says the unit while it's empty), and an empty box takes the `fill` background
  let {
    id,
    value = $bindable(),
    error = $bindable(null),
    placeholder = '$/acre',
    fill = 'bg-yellow/20',
    describedby,
    class: extra,
  }: {
    id: string
    value: number | null | undefined
    error?: string | null
    placeholder?: string
    /** Background classes for the box while it's empty */
    fill?: string
    /** Ids of what describes the box (its error, notes), outside it */
    describedby?: string
    /** Classes for the box's wrapper, to place it */
    class?: string
  } = $props()

  // Follows value when something else sets it (a reset), but not while the typed text already means it
  let text = $state(formatCost(value ?? null))
  $effect(() => {
    const v = value ?? null
    untrack(() => {
      if (parseCost(text).value !== v) {
        text = formatCost(v)
        error = null
      }
    })
  })

  function input(typed: string) {
    text = typed
    const parsed = parseCost(typed)
    error = parsed.error
    if (!parsed.error) value = parsed.value
  }

  function blur() {
    if (!error) text = formatCost(value ?? null)
  }
</script>

<span class={['relative inline-block', extra]}>
  <input
    {id}
    type="text"
    inputmode="decimal"
    autocomplete="off"
    {placeholder}
    class={[
      'peer h-7 w-20 rounded-md border-control py-0 pr-1.5 pl-4 text-right text-sm/none tabular-nums shadow-sm focus:border-brand-600 focus:ring-brand-600 aria-invalid:border-loss',
      text === '' && fill,
    ]}
    value={text}
    oninput={(e) => input(e.currentTarget.value)}
    onblur={blur}
    aria-invalid={!!error}
    aria-describedby={describedby || undefined}
  />
  <span
    class="pointer-events-none absolute inset-y-0 left-1.5 flex items-center text-sm/none text-ink-muted peer-placeholder-shown:hidden"
    aria-hidden="true"
  >
    $
  </span>
</span>
