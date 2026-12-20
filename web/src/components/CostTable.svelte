<script lang="ts">
  import { RadioGroup } from 'bits-ui'

  import { APPLICATION_COST } from '@/lib/catalog'
  import type { CropState } from '@/lib/crop-state.svelte'
  import { halves } from '@/lib/inputs'
  import {
    PRICE_CHANGE,
    formatChange,
    formatPrice,
    priceDecimals,
    perApplication,
    priceEdited,
    productNote,
    rateLabel,
    type PriceView,
  } from '@/lib/products'
  import { everyTick } from '@/lib/slider'
  import { flattenTip } from '@/lib/tip'

  import CostInput from './CostInput.svelte'
  import Slider from './Slider.svelte'
  import Tip from './Tip.svelte'

  let { crop }: { crop: CropState } = $props()

  const appl = $derived(crop.spec.inputs[APPLICATION_COST])
  const prices = $derived(crop.prices)
  const store = $derived(crop.prices.store)
  const ids = $derived(`${crop.spec.crop}-products`)
  const applId = $derived(`${crop.spec.crop}-${APPLICATION_COST}`)

  // The application cost's typed-entry error ("Not a number"). An unusable entry clears the value, so the
  // crop's own check flags it too and the results wait instead of using the last usable cost
  let applTyped: string | null = $state(null)
  function typedApplError(error: string | null) {
    applTyped = error
    if (error) crop.values[APPLICATION_COST] = null
  }
  // On a medium-width screen (the panel above the results, sm to lg) the products run in two columns
  const columns = $derived(halves(prices.products))
  const checked = $derived(prices.products.filter((p) => store.isChecked(p.id)).length)
  const summary = $derived(prices.summary())
  const other: Record<PriceView, PriceView> = { application: 'unit', unit: 'application' }

  // The select-all box shows the mixed state when some products are checked
  let all: HTMLInputElement | undefined = $state()
  $effect(() => {
    if (all) all.indeterminate = prices.selection === 'some'
  })

  const listNote =
    'One price per product, shared by every crop tab: a price you enter reaches every program, on every tab, that uses the product, at that program’s rate. Prices default to U.S. median prices from cost surveys; change them to your local prices. Per application is one application at this crop’s rate ($/acre); per unit is per fl oz or oz. Uncheck the products you can’t use: the programs that use them stay in the results, grayed out below the rest. A program with a product without a price is left out of the results.'
  const changeNote = `Moves every default price up or down by up to ${PRICE_CHANGE.max}%, on every crop tab. Prices you typed stay as you typed them.`
  const changeTicks = everyTick(PRICE_CHANGE.min, PRICE_CHANGE.max, 5)
  const changeLabels = [PRICE_CHANGE.min, 0, PRICE_CHANGE.max].map((v) => ({
    value: v,
    text: formatChange(v),
  }))
  const viewItem =
    'px-2.5 py-0.5 text-sm first:rounded-l-full last:rounded-r-full hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600 data-[state=checked]:bg-brand-50 data-[state=checked]:font-semibold data-[state=checked]:text-brand-800'
</script>

<!-- The cost tab's content (CropPanel holds the tabs and the reset). The application cost on one line, its
     box at the right edge in line with the price boxes. Then the product prices: the per-application or
     per-unit switch, then one product a row pair: its name and its price box, the box in the same place on every row; then its rate in this crop and the price in the other
     view, with an empty box's note ("No default price", or "Enter a price" once a price is cleared) or the
     box's error right-aligned below the box (CostInput shades an empty box). A product's note (its
     default's source, the programs here that use it) follows the pointer over its name (dotted underline)
     and is read with its price box (an sr-only description), so the rows carry no info buttons. Between sm
     and lg (the panel above the results) the products run in two tables side by side, each half with its
     headings; elsewhere the second half's headings are only for screen readers, so the two read as one
     list. Last, the default-price adjustment, below every price it moves -->
<div class="space-y-4">
  {#if appl}
    {@const applError = applTyped ?? crop.errors[APPLICATION_COST] ?? null}
    <div>
      <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span class="font-semibold">
          <label for={applId}><Tip text={appl.description}>{appl.label}</Tip></label>
          ({appl.unit})
        </span>
        <CostInput
          id={applId}
          class="ml-auto"
          bind:value={crop.values[APPLICATION_COST]}
          bind:error={() => applTyped, (e) => typedApplError(e)}
          describedby={applError ? `${applId}-error` : undefined}
        />
      </div>
      {#if applError}
        <p id={`${applId}-error`} class="mt-1 text-sm text-loss">{applError}</p>
      {/if}
    </div>
  {/if}

  <div class="space-y-3">
    <div id={`${ids}-caption`} class="text-left">
      <span class="font-semibold"><Tip text={listNote}>Product prices</Tip></span>
      <span class="block text-xs font-normal text-ink-muted">{summary}</span>
    </div>

    <div class="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 text-sm">
      <span id={`${ids}-view`} class="text-ink-muted">Prices</span>
      <RadioGroup.Root
        class="flex rounded-full border border-control"
        aria-labelledby={`${ids}-view`}
        orientation="horizontal"
        bind:value={() => store.view, (v) => (store.view = v as PriceView)}
      >
        <RadioGroup.Item value="application" class={viewItem}>per application</RadioGroup.Item>
        <RadioGroup.Item value="unit" class={viewItem}>per unit</RadioGroup.Item>
      </RadioGroup.Root>
    </div>
  </div>

  <div class="sm:max-lg:grid sm:max-lg:grid-cols-2 sm:max-lg:gap-6">
    {#each columns as half, side (side)}
      <table class="w-full table-fixed text-sm" aria-labelledby={`${ids}-caption`}>
        <colgroup>
          <col class="w-7" />
          <col />
          <col class="w-20" />
        </colgroup>
        <thead class={['text-left text-xs text-ink-muted', side === 1 && 'sr-only sm:max-lg:not-sr-only']}>
          <tr class="border-b border-line">
            <th scope="col" class="w-7 py-1.5 font-normal">
              {#if side === 0}
                <input
                  bind:this={all}
                  id={`${ids}-all`}
                  type="checkbox"
                  class="size-4 rounded-sm border-control text-brand-600 focus:ring-brand-600"
                  checked={prices.selection === 'all'}
                  onchange={(e) => prices.checkAll(e.currentTarget.checked)}
                  aria-label={`Check all products (${checked} of ${prices.products.length} checked)`}
                />
              {:else}
                <span class="sr-only">Checked</span>
              {/if}
            </th>
            <th scope="col" class="py-1.5 pr-2 font-normal">Product</th>
            <th scope="col" class="w-20 py-1.5 text-right font-normal">
              {store.view === 'application' ? '$/acre' : '$/unit'}
            </th>
          </tr>
        </thead>
        {#each half as product (product.id)}
          {@const id = `${ids}-price-${product.id}`}
          {@const on = store.isChecked(product.id)}
          {@const error = store.priceErrors[product.id] ?? null}
          {@const price = store.priceOf(product)}
          {@const blank = price === null}
          {@const cleared = blank && priceEdited(product, store.prices)}
          {@const note = productNote(product, prices.programs, store.view)}
          {@const detail = perApplication(product)
            ? 'per application'
            : [rateLabel(product), formatPrice(price, product, other[store.view])]
                .filter(Boolean)
                .join(' · ')}
          <tbody class={['border-b border-line/60', !on && 'text-ink-muted']}>
            <tr>
              <td rowspan="2" class="pt-2 pr-2 align-top">
                <input
                  type="checkbox"
                  class="size-4 rounded-sm border-control text-brand-600 focus:ring-brand-600"
                  bind:checked={() => on, (v) => store.check([product], v)}
                  aria-label={`Check ${product.name}`}
                />
              </td>
              <th scope="rowgroup" class="pt-1.5 pr-2 text-left align-top font-normal">
                <label for={id} class="leading-tight">
                  <Tip text={note} focusable={false}>{product.name}</Tip>
                </label>
              </th>
              <td class="pt-1 text-right align-top">
                <CostInput
                  {id}
                  placeholder={store.view === 'application' || perApplication(product)
                    ? '$/acre'
                    : `$/${product.unit}`}
                  decimals={priceDecimals(product, store.view)}
                  bind:value={() => store.shown(product), (v) => store.enter(product, v ?? null)}
                  bind:error={() => error, (e) => (store.priceErrors[product.id] = e)}
                  describedby={[error ? `${id}-error` : blank ? `${id}-status` : '', `${id}-note`]
                    .filter(Boolean)
                    .join(' ')}
                />
                <span id={`${id}-note`} class="sr-only">{flattenTip(note)}</span>
              </td>
            </tr>
            <tr>
              <td colspan="2" class="pt-0.5 pb-2 text-xs/snug">
                <div class="flex flex-wrap justify-between gap-x-2">
                  <span class="text-ink-muted">{detail}</span>
                  {#if error}
                    <span id={`${id}-error`} class="ml-auto text-loss">{error}</span>
                  {:else if blank}
                    <span id={`${id}-status`} class="ml-auto font-semibold text-brand-700">
                      {cleared ? 'Enter a price' : 'No default price'}
                    </span>
                  {/if}
                </div>
              </td>
            </tr>
          </tbody>
        {/each}
      </table>
    {/each}
  </div>

  <div class="text-sm">
    <div class="flex items-baseline justify-between gap-2">
      <label for={`${ids}-change`} class="text-ink-muted">
        <Tip text={changeNote}>Default prices</Tip>
      </label>
      <span class="font-semibold tabular-nums" aria-hidden="true">{formatChange(store.change)}</span>
    </div>
    <Slider
      id={`${ids}-change`}
      class="mt-2"
      min={PRICE_CHANGE.min}
      max={PRICE_CHANGE.max}
      step={PRICE_CHANGE.step}
      value={store.change}
      ticks={changeTicks}
      labels={changeLabels}
      mark={0}
      markLabel="0%: the default prices as published"
      oninput={(v) => (store.change = v)}
      valuetext={`Default prices ${formatChange(store.change)}`}
    />
  </div>
</div>
