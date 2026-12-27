<script lang="ts">
  import { TitleBand, Toolbar } from '@cpn/ui'
  import logo from '@cpn/ui/assets/cpn-logo.png'
  import type { Snippet } from 'svelte'

  import { showsToolbar } from '@/lib/tools-site'

  // The CPN tools' toolbar and title band (@cpn/ui), the band with the app's tabs. At this app's own address,
  // where the toolbar's links wouldn't work, a plain bar with the logo stands in.
  // compact: embedded in the CPN website, which has its own header; only the title and tabs remain
  let { compact = false, children }: { compact?: boolean; children: Snippet } = $props()
</script>

{#if !compact}
  {#if showsToolbar(location.pathname, import.meta.env.DEV)}
    <Toolbar current="roi" />
  {:else}
    <header class="border-t-4 border-b border-t-brand-600 border-b-line bg-surface-raised">
      <div class="mx-auto flex max-w-page items-center justify-between gap-6 p-3 sm:px-6">
        <a
          href="https://cropprotectionnetwork.org/"
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Crop Protection Network home (opens in a new tab)"
          class="shrink"
        >
          <img src={logo} width="640" height="232" alt="Crop Protection Network" class="block h-11 w-auto" />
        </a>
        <span class="text-right text-xs font-bold tracking-widest text-ink-muted uppercase">
          Decision tools
        </span>
      </div>
    </header>
  {/if}
{/if}

<section aria-label="Fungicide ROI Calculator">
  <TitleBand
    eyebrow="Fungicide return on investment"
    title="Fungicide ROI Calculator"
    intro={compact
      ? undefined
      : 'Which fungicide programs are likely to pay for themselves in your field? Estimates from multi-year university trials, for your yield, prices, disease pressure and costs.'}
  >
    {@render children()}
  </TitleBand>
</section>
