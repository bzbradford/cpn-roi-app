<script lang="ts">
  import type { CropSpec } from '@/lib/catalog'
  import { COST_BENEFIT_HEIGHT } from '@/lib/charts/costBenefit'
  import { programsHeight } from '@/lib/charts/netBenefit'
  import { WHAT_IF_HEIGHT } from '@/lib/charts/whatIf'
  import { PAY_GROUPS } from '@/lib/paying'
  import { panelTabs } from '@/lib/panel-tabs.svelte'

  import CoverageBox from './CoverageBox.svelte'
  import Loading from './Loading.svelte'

  // The results' outline before a crop's first answer: the headline, the two tiles, the programs left out for
  // want of a price, the views' tabs and the open view, each about the size it will have
  let { spec }: { spec: CropSpec } = $props()

  let width = $state(0)
  const height = $derived(
    {
      cost: COST_BENEFIT_HEIGHT,
      whatif: WHAT_IF_HEIGHT,
      compare: 0,
      table: 0,
    }[panelTabs.results] ||
      programsHeight(
        spec.programs.filter((p) => p.default_cost !== null).map((p) => p.name),
        width || 800,
        PAY_GROUPS.length,
      ),
  )
  const unpriced = $derived(spec.programs.filter((p) => p.default_cost === null).length)
  // a title and a line per program, two or three on a phone
  const leftOutHeight = $derived(38 + unpriced * ((width || 800) < 560 ? 48 : 22))
  const bar = 'rounded bg-line/70'
</script>

<div class="space-y-5" bind:clientWidth={width}>
  <div class="space-y-5" aria-hidden="true">
    <div class="space-y-2">
      <div class={['h-4 w-2/3', bar]}></div>
      <div class={['h-16 sm:h-14', bar]}></div>
    </div>
    <div class="grid grid-cols-2 gap-2 sm:gap-3">
      <div class={['h-34 sm:h-24', bar]}></div>
      <div class={['h-34 sm:h-24', bar]}></div>
    </div>
    {#if unpriced}<div class={bar} style:height={`${leftOutHeight}px`}></div>{/if}
  </div>
  <CoverageBox crop={spec.crop} />
  <div class="space-y-5" aria-hidden="true">
    <div class="h-8 border-b border-line"></div>
    <div class={['h-28 sm:h-7', bar]}></div>
  </div>
  <Loading label="Calculating…" {height} />
</div>
