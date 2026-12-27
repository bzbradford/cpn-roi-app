<script lang="ts">
  import { Tabs, Tooltip } from 'bits-ui'
  import { onMount } from 'svelte'

  import About from './components/About.svelte'
  import AppHeader from './components/AppHeader.svelte'
  import CropPanel from './components/CropPanel.svelte'
  import Loading from './components/Loading.svelte'
  import { AppTabs, type View } from './lib/app-tabs.svelte'
  import { CROP_LABELS, CROPS } from './lib/catalog'
  import { failureMessage } from './lib/retry'
  import { isEmbedded, isFramed, postHeightToParent } from './lib/embed'
  import { restorePanelTabs, savePanelTabs } from './lib/panel-tabs.svelte'
  import { productPrices } from './lib/product-prices.svelte'

  const tabs = new AppTabs()
  restorePanelTabs()
  // Kept for the visit (lib/saved.ts); each crop's inputs are kept by its panel
  $effect(() => tabs.save())
  $effect(() => savePanelTabs())
  $effect(() => productPrices().save())

  const embedded = isEmbedded(location.search, isFramed())
  onMount(() => (embedded ? postHeightToParent() : undefined))

  // Four crop tabs and About, with labels that name the soybean disease, don't fit one row below md (they
  // need about 670 px at md's sizes, 580 px at the phone's): there they wrap as pills, each row of them a
  // set of buttons on the green band; from md they are folder tabs on the band's lime rule, scrolling only
  // if a narrow frame forces it
  const tab =
    'rounded-md px-3 py-1.5 font-heading text-base font-bold whitespace-nowrap focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-yellow md:rounded-b-none md:px-5 md:py-2 md:text-lg'
  const idle = 'ring-1 ring-white/25 ring-inset hover:bg-white/10 hover:text-white md:ring-0'
</script>

<Tooltip.Provider>
  <Tabs.Root bind:value={() => tabs.view, (v) => tabs.open(v as View)}>
    <AppHeader compact={embedded}>
      <Tabs.List
        class="flex flex-wrap gap-1.5 pb-3 md:-mb-px md:flex-nowrap md:gap-1 md:overflow-x-auto md:pb-0"
        aria-label="Crop"
      >
        {#each CROPS as id (id)}
          <Tabs.Trigger
            value={id}
            class={[
              tab,
              idle,
              'text-white/85 data-[state=active]:bg-accent data-[state=active]:text-brand-800 data-[state=active]:ring-0',
            ]}
          >
            {CROP_LABELS[id]}
          </Tabs.Trigger>
        {/each}
        <Tabs.Trigger
          value="about"
          class={[
            tab,
            idle,
            'font-normal text-white/75 data-[state=active]:bg-accent data-[state=active]:font-bold data-[state=active]:text-brand-800 data-[state=active]:ring-0 md:ml-auto',
          ]}
        >
          About
        </Tabs.Trigger>
      </Tabs.List>
    </AppHeader>

    <main class="mx-auto max-w-page px-3 py-5 sm:p-6">
      <!-- Every tab has its panel element, so each tab's aria-controls has a target; what's in it comes when
           the tab is first opened, and stays -->
      {#each CROPS as id (id)}
        <Tabs.Content value={id}>
          {#await tabs.crops[id]}
            <Loading height={600} />
          {:then spec}
            {#if spec}
              <CropPanel {spec} open={tabs.view === id} />
            {/if}
          {:catch error}
            <div class="space-y-2" role="alert">
              <p class="text-loss">Couldn’t load {CROP_LABELS[id]}. {failureMessage(error)}</p>
              <button
                type="button"
                class="rounded-md border border-control px-3 py-1 text-sm font-semibold text-brand-700 hover:border-brand-600"
                onclick={() => tabs.retry(id)}
              >
                Try again
              </button>
            </div>
          {/await}
        </Tabs.Content>
      {/each}
      <Tabs.Content value="about">
        {#if tabs.about}<About specs={tabs.about} />{/if}
      </Tabs.Content>
    </main>
  </Tabs.Root>
</Tooltip.Provider>
