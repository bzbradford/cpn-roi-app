<script lang="ts">
  import { onMount } from 'svelte'

  import type { ECharts } from 'echarts/core'

  import type { EChartsCoreOption } from '@/lib/charts/echarts'
  import { CHART_FONT, readPalette, type Palette } from '@/lib/charts/palette'

  import Loading from './Loading.svelte'

  // build turns the palette and the chart's width (px, to the nearest 20) into its option; it's rerun when
  // the data it reads or the width changes. height may follow the width too (labels that wrap on a phone)
  let {
    build,
    height,
    label,
  }: {
    build: (palette: Palette, width: number) => EChartsCoreOption
    height: number | ((width: number) => number)
    label: string
  } = $props()

  let element: HTMLDivElement
  let chart: ECharts | undefined = $state()
  let width = $state(0)
  const pixels = $derived(typeof height === 'function' ? height(width || 800) : height)

  onMount(() => {
    let disposed = false
    let starting = false
    // Starts once the chart has a size (a chart in a hidden tab has none), then follows its width.
    // ECharts is loaded on demand: it's most of the bundle, and the inputs don't need it
    const observer = new ResizeObserver(() => {
      if (element.clientWidth === 0) return
      const rounded = Math.round(element.clientWidth / 20) * 20
      if (rounded !== width) width = rounded
      if (chart) chart.resize()
      else if (!starting) {
        starting = true
        // A canvas isn't redrawn when a font arrives, so wait for it too (without it, the fallback is used)
        const fonts = ['', 'bold '].map((weight) => document.fonts?.load(`${weight}13px ${CHART_FONT}`))
        const load = import('@/lib/charts/echarts')
        void Promise.allSettled(fonts).then(async () => {
          const { echarts } = await load
          if (!disposed) chart = echarts.init(element, undefined, { renderer: 'canvas' })
        })
      }
    })
    observer.observe(element)
    return () => {
      disposed = true
      observer.disconnect()
      chart?.dispose()
    }
  })

  $effect(() => {
    if (chart && width) chart.setOption(build(readPalette(element), width), { notMerge: true })
  })

  $effect(() => {
    void pixels
    chart?.resize()
  })
</script>

<!-- ECharts empties its element, so what shows while it loads lies over it -->
<div class="relative">
  <div bind:this={element} role="img" aria-label={label} style:height={`${pixels}px`} class="w-full"></div>
  {#if !chart}
    <div class="absolute inset-0"><Loading height={pixels} /></div>
  {/if}
</div>
