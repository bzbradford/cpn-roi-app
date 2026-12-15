<!--
  A page outline built from the h2 and h3 headings inside `root` (ids added where missing), with the section
  being read marked. Sticky beside the text; the caller decides when it shows (the About page: wide screens).
-->
<script lang="ts">
  import { onMount } from 'svelte'

  import { activeIndex, outline, type OutlineItem } from '@/lib/outline'

  let { root, label = 'On this page' }: { root: HTMLElement | undefined; label?: string } = $props()

  let items: OutlineItem[] = $state([])
  let active = $state(-1)
  let headings: HTMLElement[] = []

  $effect(() => {
    if (!root) return
    headings = [...root.querySelectorAll<HTMLElement>('h2, h3')]
    const found = outline(
      headings.map((h) => ({
        id: h.id,
        text: h.textContent?.trim() ?? '',
        level: h.tagName === 'H2' ? 2 : 3,
      })),
    )
    found.forEach((item, i) => headings[i]?.setAttribute('id', item.id))
    items = found
    update()
  })

  function update() {
    const doc = document.documentElement
    active = activeIndex(
      headings.map((h) => h.getBoundingClientRect().top),
      {
        atBottom: window.scrollY > 0 && window.innerHeight + window.scrollY >= doc.scrollHeight - 4,
        viewport: window.innerHeight,
      },
    )
  }

  onMount(() => {
    let frame = 0
    const onScroll = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(update)
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    // the page's height changes after mount (the crops' details load)
    const resized = new ResizeObserver(onScroll)
    if (root) resized.observe(root)
    return () => {
      resized.disconnect()
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  })

  // Scroll without touching the URL's hash (the page may be embedded), and move focus to the heading
  function go(event: MouseEvent, i: number) {
    const h = headings[i]
    if (!h) return
    event.preventDefault()
    const smooth = !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    h.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'start' })
    h.setAttribute('tabindex', '-1')
    h.focus({ preventScroll: true })
  }
</script>

{#if items.length > 0}
  <nav aria-label={label} class="text-sm">
    <p class="mb-2 font-heading text-xs font-bold tracking-wide text-ink-muted uppercase">{label}</p>
    <ol class="space-y-0.5 border-l border-line">
      {#each items as item, i (item.id)}
        <li>
          <a
            href={`#${item.id}`}
            onclick={(e) => go(e, i)}
            aria-current={i === active ? 'location' : undefined}
            class={[
              '-ml-px block border-l-2 py-1 pr-2 leading-snug hover:text-brand-700 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-600',
              item.level === 2 ? 'pl-3 font-semibold' : 'pl-6',
              i === active ? 'border-brand-600 text-brand-700' : 'border-transparent text-ink-muted',
            ]}
          >
            {item.text}
          </a>
        </li>
      {/each}
    </ol>
  </nav>
{/if}
