<script lang="ts">
  import type { Snippet } from 'svelte'

  import logo from '@/assets/cpn-logo-2022.png'

  // compact: embedded in the CPN website, which has its own header; only the title band and tabs remain
  let { compact = false, children }: { compact?: boolean; children: Snippet } = $props()
</script>

<header>
  {#if !compact}
    <div class="border-t-4 border-b border-t-brand-600 border-b-line bg-surface-raised">
      <div class="mx-auto flex max-w-page items-center justify-between gap-6 px-3 py-2.5 sm:px-6">
        <a
          href="https://cropprotectionnetwork.org/"
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Crop Protection Network home (opens in a new tab)"
          class="shrink"
        >
          <img
            src={logo}
            width="678"
            height="272"
            alt="Crop Protection Network — A Product of Land Grant Universities"
            class="block h-auto w-40 sm:w-52"
          />
        </a>
        <span class="text-right text-xs font-bold tracking-widest text-ink-muted uppercase">
          Decision tools
        </span>
      </div>
    </div>
  {/if}

  <div class="border-b-[6px] border-accent bg-brand-700 text-white">
    <div class="mx-auto max-w-page px-3 sm:px-6">
      <div class={compact ? 'pt-4 pb-3' : 'pt-5 pb-4 sm:pt-7 sm:pb-5'}>
        <p class="flex items-center gap-2.5 text-xs font-bold tracking-[0.15em] text-yellow uppercase">
          <span class="h-1 w-6 rounded-full bg-yellow" aria-hidden="true"></span>
          Fungicide return on investment
        </p>
        <h1 class={['mt-1.5 font-bold', compact ? 'text-2xl sm:text-3xl' : 'text-3xl sm:text-4xl']}>
          Fungicide ROI Calculator
        </h1>
        {#if !compact}
          <p class="mt-2 hidden max-w-3xl text-base/relaxed text-white/85 sm:block">
            Which fungicide programs are likely to pay for themselves in your field? Estimates from multi-year
            university trials, for your yield, prices, disease pressure and costs.
          </p>
        {/if}
      </div>
      {@render children()}
    </div>
  </div>
</header>
