<script lang="ts">
  import { Tabs, Tooltip } from 'bits-ui'
  import { onMount } from 'svelte'

  import About from './components/About.svelte'
  import AppHeader from './components/AppHeader.svelte'
  import CropPanel from './components/CropPanel.svelte'
  import { CROP_LABELS, CROPS, loadCrop, type CropId } from './lib/catalog'
  import { isEmbedded, isFramed, postHeightToParent } from './lib/embed'

  type View = CropId | 'about'
  let view: View = $state('corn')

  const embedded = isEmbedded(location.search, isFramed())
  onMount(() => (embedded ? postHeightToParent() : undefined))

  const tab =
    'rounded-t-md px-4 py-2 font-heading text-base font-bold whitespace-nowrap focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-yellow sm:px-5 sm:text-lg'
</script>

<Tooltip.Provider>
  <Tabs.Root bind:value={() => view, (v) => (view = v as View)}>
    <AppHeader compact={embedded}>
      <Tabs.List class="-mb-px flex gap-1 overflow-x-auto" aria-label="Crop">
        {#each CROPS as id (id)}
          <Tabs.Trigger
            value={id}
            class={[
              tab,
              'text-white/85 hover:bg-white/10 hover:text-white data-[state=active]:bg-accent data-[state=active]:text-brand-800',
            ]}
          >
            {CROP_LABELS[id]}
          </Tabs.Trigger>
        {/each}
        <Tabs.Trigger
          value="about"
          class={[
            tab,
            'ml-auto font-normal text-white/75 hover:bg-white/10 hover:text-white data-[state=active]:bg-accent data-[state=active]:font-bold data-[state=active]:text-brand-800',
          ]}
        >
          About
        </Tabs.Trigger>
      </Tabs.List>
    </AppHeader>

    <main class="mx-auto max-w-page px-3 py-5 sm:p-6">
      {#each CROPS as id (id)}
        <Tabs.Content value={id}>
          {#await loadCrop(id)}
            <p class="text-ink-muted">Loading…</p>
          {:then spec}
            {#key spec.crop}
              <CropPanel {spec} />
            {/key}
          {:catch error}
            <p class="text-loss">Couldn’t load {CROP_LABELS[id]}: {error.message}</p>
          {/await}
        </Tabs.Content>
      {/each}
      <Tabs.Content value="about">
        <About />
      </Tabs.Content>
    </main>
  </Tabs.Root>
</Tooltip.Provider>
