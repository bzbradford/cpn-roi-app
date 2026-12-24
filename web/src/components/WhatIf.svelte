<script lang="ts">
  import { RadioGroup } from 'bits-ui'

  import {
    MAX_COMPARED,
    WHAT_IF_HEIGHT,
    classMarks,
    startLabel,
    whatIfNotes,
    whatIfOption,
    type WhatIfMetric,
  } from '@/lib/charts/whatIf'
  import type { CropState } from '@/lib/crop-state.svelte'
  import type { WhatIfState } from '@/lib/what-if.svelte'
  import { varyOptions } from '@/lib/what-if'

  import Chart from './Chart.svelte'
  import Loading from './Loading.svelte'
  import RequestError from './RequestError.svelte'

  // The state outlives the tab (choices are kept when the user looks elsewhere and comes back); the sweep is
  // only asked for while the tab is open, in the crop that is open
  let { crop, state, open }: { crop: CropState; state: WhatIfState; open: boolean } = $props()

  $effect(() => {
    if (open) state.query.update(state.request)
  })
  $effect(() => () => state.query.dispose())

  const sweep = $derived(state.query.result?.vary === state.vary ? state.query.result : null)
  const input = $derived(crop.spec.inputs[state.vary])
  // before the sweep comes, the programs it will compare, so the list over the chart is already in place
  const slots = $derived(sweep ? state.slots : state.expected)
  const compared = $derived(
    sweep
      ? sweep.series.filter((s) => slots.has(s.program_id))
      : crop.spec.programs.filter((p) => slots.has(p.id)).map((p) => ({ program_id: p.id, program: p.name })),
  )
  // the selected programs first, then the others
  const addable = $derived(
    sweep
      ? sweep.series
          .filter((s) => !slots.has(s.program_id))
          .sort((a, b) => Number(state.muted.has(a.program_id)) - Number(state.muted.has(b.program_id)))
      : [],
  )
  const marks = $derived(sweep ? classMarks(sweep, crop.spec.severity_input) : [])
  const notes = $derived(sweep ? whatIfNotes(sweep, slots, marks) : [])
  const metrics: [WhatIfMetric, string][] = [
    ['net_benefit', 'Net benefit'],
    ['breakeven_probability', 'Chance to break even'],
  ]

  const chip =
    'rounded-full border border-control px-3 py-1 text-sm hover:border-brand-600 focus-visible:outline-2 focus-visible:outline-brand-600 data-[state=checked]:border-brand-600 data-[state=checked]:bg-brand-700 data-[state=checked]:text-white'
</script>

<div class="space-y-4">
  <p class="text-sm text-ink-muted">
    How the results change as one input changes, everything else held at your values. Compare up to
    {MAX_COMPARED} programs; the rest stay in the background.
  </p>

  <div class="flex flex-wrap items-start gap-x-8 gap-y-3">
    <div class="space-y-1.5">
      <span
        id={`${crop.spec.crop}-vary`}
        class="block text-xs font-semibold tracking-wide text-ink-muted uppercase"
      >
        Vary
      </span>
      <RadioGroup.Root
        class="flex flex-wrap gap-1.5"
        aria-labelledby={`${crop.spec.crop}-vary`}
        orientation="horizontal"
        bind:value={state.vary}
      >
        {#each varyOptions(crop.spec) as [name, option] (name)}
          <RadioGroup.Item value={name} class={chip}>{option.label}</RadioGroup.Item>
        {/each}
      </RadioGroup.Root>
    </div>
    <div class="space-y-1.5">
      <span
        id={`${crop.spec.crop}-metric`}
        class="block text-xs font-semibold tracking-wide text-ink-muted uppercase"
      >
        Show
      </span>
      <RadioGroup.Root
        class="flex flex-wrap gap-1.5"
        aria-labelledby={`${crop.spec.crop}-metric`}
        orientation="horizontal"
        bind:value={() => state.metric, (v) => (state.metric = v as WhatIfMetric)}
      >
        {#each metrics as [value, label] (value)}
          <RadioGroup.Item {value} class={chip}>{label}</RadioGroup.Item>
        {/each}
      </RadioGroup.Root>
    </div>
  </div>

  {#if state.query.error}
    <RequestError message={state.query.error} retry={() => state.query.retry()} />
  {/if}

  {#if input && (sweep || state.query.loading)}
    <div
      class={[
        'space-y-3 transition-opacity',
        sweep && (state.query.loading || state.query.error || !crop.valid) && 'opacity-60',
      ]}
    >
      <ul class="flex flex-wrap items-center gap-2" aria-label="Programs compared">
        {#each compared as s (s.program_id)}
          <li
            class="inline-flex items-center gap-2 rounded-full border border-line bg-surface py-0.5 pr-1 pl-2.5 text-sm"
          >
            <span
              class="h-1 w-4 rounded-full"
              style:background-color={`var(--color-series-${(slots.get(s.program_id) ?? 0) + 1})`}
              aria-hidden="true"
            ></span>
            {s.program}
            <button
              type="button"
              class="inline-flex size-5 items-center justify-center rounded-full text-ink-muted hover:bg-line hover:text-ink focus-visible:outline-2 focus-visible:outline-brand-600"
              aria-label={`Stop comparing ${s.program}`}
              disabled={!sweep}
              onclick={() => state.remove(s.program_id)}
            >
              <svg viewBox="0 0 20 20" fill="currentColor" class="size-3.5" aria-hidden="true">
                <path
                  d="M6.28 5.22a.75.75 0 0 0-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 1 0 1.06 1.06L10 11.06l3.72 3.72a.75.75 0 1 0 1.06-1.06L11.06 10l3.72-3.72a.75.75 0 0 0-1.06-1.06L10 8.94 6.28 5.22Z"
                />
              </svg>
            </button>
          </li>
        {/each}
        {#if compared.length < MAX_COMPARED && (addable.length || !sweep)}
          <li>
            <label class="sr-only" for={`${crop.spec.crop}-compare-add`}>Compare another program</label>
            <select
              id={`${crop.spec.crop}-compare-add`}
              class="rounded-full border-control py-0.5 pr-8 pl-3 text-sm focus:border-brand-600 focus:ring-brand-600"
              value=""
              disabled={!sweep}
              onchange={(e) => {
                const id = Number(e.currentTarget.value)
                if (id) state.add(id)
                e.currentTarget.value = ''
              }}
            >
              <option value="" disabled>+ Compare…</option>
              {#each addable as s (s.program_id)}
                <option value={s.program_id}>
                  {s.program}{state.muted.has(s.program_id) ? ' (not selected)' : ''}{s.not_labeled
                    ? ' (not labeled)'
                    : ''}
                </option>
              {/each}
            </select>
          </li>
        {/if}
        {#if state.picked !== null}
          <li>
            <button
              type="button"
              class="text-sm font-semibold text-brand-700 hover:underline"
              onclick={() => state.followStart()}
            >
              {startLabel(state.start)}
            </button>
          </li>
        {/if}
      </ul>

      {#if sweep}
        <Chart
          label={`Chart: ${state.metric === 'net_benefit' ? 'expected net benefit' : 'chance to break even'} across ${input.label.toLowerCase()}`}
          height={WHAT_IF_HEIGHT}
          build={(palette, width) =>
            whatIfOption(
              {
                sweep,
                label: input.label,
                unit: input.unit,
                current: state.current,
                metric: state.metric,
                slots,
                marks,
              },
              palette,
              width,
            )}
        />
      {:else}
        <Loading label="Calculating…" height={WHAT_IF_HEIGHT} />
      {/if}
      {#if notes.length}
        <ul class="space-y-0.5 text-xs text-ink-muted">
          {#each notes as note (note)}<li>{note}</li>{/each}
        </ul>
      {/if}
    </div>
  {/if}
</div>
