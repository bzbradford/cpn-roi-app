<script lang="ts">
  import type { ProgramResult, RoiResponse } from '@/lib/api/client'
  import type { CropSpec } from '@/lib/catalog'
  import { leadersCaution } from '@/lib/flags'
  import { formatProbability, formatSignedDollars } from '@/lib/format'
  import { classCaution } from '@/lib/pressure'
  import { describeInputs, summarize } from '@/lib/summary'

  import InfoTip from './InfoTip.svelte'

  // checked: the checked programs' results; empty when none is checked (noneChecked) or every checked one
  // is left out by a blank cost. The caution starts with the crop's own, when the API gives one (e.g.
  // nearly all the trials are from one site). classNote: where, at other disease pressure, programs would pay (shown
  // when none pays at the user's)
  let {
    result,
    spec,
    checked,
    noneChecked,
    classNote = null,
  }: {
    result: RoiResponse
    spec: CropSpec
    checked: ProgramResult[]
    noneChecked: boolean
    classNote?: string | null
  } = $props()

  const s = $derived(summarize(result, checked))
  const caution = $derived(
    s
      ? [
          result.source.caution,
          classCaution(result.pressure_class),
          leadersCaution([s.best, s.likeliest], spec, result.disease),
        ]
          .filter(Boolean)
          .join(' ') || null
      : null,
  )
</script>

{#if !s}
  <div>
    <p class="text-xs font-bold tracking-wider text-ink-muted uppercase">{describeInputs(result, spec)}</p>
    <p class="mt-1 font-heading text-xl/tight font-bold text-ink sm:text-[1.65rem]/tight" aria-live="polite">
      {noneChecked ? 'No programs checked.' : 'Every checked program is left out.'}
    </p>
    <p class="mt-1 text-ink-muted">
      {noneChecked
        ? 'Check the programs you can use under Programs and costs; every program is shown below, grayed out.'
        : 'Enter a product cost for at least one checked program under Programs and costs.'}
    </p>
  </div>
{:else}
  <div class="space-y-4">
    <div>
      <p class="text-xs font-bold tracking-wider text-ink-muted uppercase">{describeInputs(result, spec)}</p>
      <p
        class="mt-1 font-heading text-xl/tight font-bold text-ink sm:text-[1.65rem]/tight"
        aria-live="polite"
      >
        {s.headline}
      </p>
      {#if s.paying.length === 0 && classNote}
        <p class="mt-1 font-semibold text-ink">{classNote}</p>
      {/if}
      <p class="mt-1 text-ink-muted">{s.certainty}</p>
      {#if caution}
        <p class="mt-1.5 flex gap-1.5 text-sm text-ink-muted">
          <svg viewBox="0 0 20 20" fill="currentColor" class="mt-0.5 size-4 shrink-0" aria-hidden="true">
            <path
              fill-rule="evenodd"
              d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495ZM10 5a.75.75 0 0 1 .75.75v3.5a.75.75 0 0 1-1.5 0v-3.5A.75.75 0 0 1 10 5Zm0 9a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z"
              clip-rule="evenodd"
            />
          </svg>
          <span>Caution: {caution}</span>
        </p>
      {/if}
    </div>

    <dl class="grid grid-cols-2 gap-2 sm:grid-cols-3 sm:gap-3">
      <div class="rounded-lg border-l-4 border-brand-600 bg-brand-50/60 px-3 py-2.5 sm:px-4 sm:py-3">
        <dt class="flex min-h-5 items-center text-xs font-semibold tracking-wide text-ink-muted uppercase">
          Best expected return
        </dt>
        <dd class="mt-0.5">
          <span
            class={['text-xl font-bold sm:text-2xl', s.best.net_benefit >= 0 ? 'text-gain' : 'text-loss']}
          >
            {formatSignedDollars(s.best.net_benefit)}
          </span>
          <span class="text-sm text-ink-muted">/acre</span>
          <span class="block truncate text-sm font-semibold">{s.best.program}</span>
        </dd>
      </div>
      <div class="rounded-lg border-l-4 border-accent bg-brand-50/60 px-3 py-2.5 sm:px-4 sm:py-3">
        <dt
          class="flex min-h-5 items-center gap-1 text-xs font-semibold tracking-wide text-ink-muted uppercase"
        >
          Best chance to break even
          <InfoTip label="the chance to break even" text={result.probability_note} />
        </dt>
        <dd class="mt-0.5">
          <span class="text-xl font-bold sm:text-2xl">
            {formatProbability(s.likeliest.breakeven_probability)}
          </span>
          <span class="block truncate text-sm font-semibold">{s.likeliest.program}</span>
        </dd>
      </div>
      <div
        class="hidden rounded-lg border-l-4 border-control bg-surface px-3 py-2.5 sm:block sm:px-4 sm:py-3"
      >
        <dt class="flex min-h-5 items-center text-xs font-semibold tracking-wide text-ink-muted uppercase">
          Expected to pay
        </dt>
        <dd class="mt-0.5">
          <span class="text-xl font-bold sm:text-2xl">{s.paying.length}</span>
          <span class="text-sm text-ink-muted">of {s.count} programs</span>
          <span class="block text-sm text-ink-muted">
            {s.clear.length === 0
              ? 'no interval entirely above $0'
              : `${s.clear.length} with the whole interval above $0`}
          </span>
        </dd>
      </div>
    </dl>
  </div>
{/if}
