<script lang="ts">
  import logo from '@/assets/cpn-logo-2022.png'
</script>

<header>
  <div class="border-t-4 border-b border-t-brand-600 border-b-line bg-surface-raised">
    <div class="mx-auto flex max-w-7xl items-center justify-between gap-6 px-4 py-3 sm:px-6">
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
          class="block h-auto w-52 sm:w-64"
        />
      </a>
      <span class="text-right text-xs font-bold tracking-widest text-ink-muted uppercase">
        Decision tools
      </span>
    </div>
  </div>

  <div class="border-b-[6px] border-accent bg-brand-700 text-white">
    <div class="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8">
      <p class="flex items-center gap-2.5 text-xs font-bold tracking-[0.15em] text-yellow uppercase">
        <span class="h-1 w-6 rounded-full bg-yellow" aria-hidden="true"></span>
        Fungicide return on investment
      </p>
      <h1 class="mt-2 text-4xl font-bold sm:text-5xl">Fungicide ROI Calculator</h1>
      <p class="mt-3 max-w-3xl text-base/relaxed text-white/90">
        Explore the expected return of fungicide programs from multi-year university trials, using your yield,
        prices, disease pressure and treatment costs.
      </p>
    </div>
  </div>
</header>
