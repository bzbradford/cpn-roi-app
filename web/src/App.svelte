<script lang="ts">
  import { Tabs, Tooltip } from 'bits-ui'

  import AppHeader from './components/AppHeader.svelte'
  import CropPanel from './components/CropPanel.svelte'
  import { CROPS, loadCrop, type CropId } from './lib/catalog'

  const LABELS: Record<CropId, string> = { corn: 'Corn', soybean: 'Soybean', alfalfa: 'Alfalfa' }

  let crop: CropId = $state('corn')
</script>

<Tooltip.Provider>
  <AppHeader />

  <main class="mx-auto max-w-7xl px-4 py-6 sm:px-6">
    <Tabs.Root bind:value={() => crop, (v) => (crop = v as CropId)}>
      <Tabs.List class="mb-6 flex gap-2 overflow-x-auto border-b border-line pb-4" aria-label="Crop">
        {#each CROPS as id (id)}
          <Tabs.Trigger
            value={id}
            class="rounded-md px-5 py-2 font-heading text-lg font-bold whitespace-nowrap text-ink-muted hover:bg-brand-50 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 data-[state=active]:bg-brand-700 data-[state=active]:text-white"
          >
            {LABELS[id]}
          </Tabs.Trigger>
        {/each}
      </Tabs.List>
      {#each CROPS as id (id)}
        <Tabs.Content value={id}>
          {#await loadCrop(id)}
            <p class="text-ink-muted">Loading…</p>
          {:then spec}
            {#key spec.crop}
              <CropPanel {spec} />
            {/key}
          {:catch error}
            <p class="text-loss">Couldn’t load {LABELS[id]}: {error.message}</p>
          {/await}
        </Tabs.Content>
      {/each}
    </Tabs.Root>
  </main>
</Tooltip.Provider>
