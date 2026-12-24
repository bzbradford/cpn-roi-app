<!--
  About and methods, adapted from the CPN documentation drafts (tmp/~reference/cpn-roi-tools/documents/
  cpn_roi_documentation.md) and rewritten for the refit (docs/decisions.md D16–D18): the meta-analytic model, pressure
  classes, the interval and the chance to break even. The per-crop facts come from the API's crop specs.
  Contributors, funding and contacts per crop are still to come: names go in case by case, once the
  project lead confirms the list (docs/questions.md, Q5).
-->
<script lang="ts">
  import { cropFacts } from '@/lib/about'
  import { accuracy } from '@/lib/accuracy'
  import { withinBand } from '@/lib/paying'
  import { PRICE_CHANGE } from '@/lib/products'
  import type { CropSpec } from '@/lib/catalog'

  import Loading from './Loading.svelte'
  import Outline from './Outline.svelte'

  let { specs }: { specs: Promise<CropSpec[]> } = $props()

  const link = 'font-semibold text-brand-700 underline hover:text-brand-800'
  // null while a spec can't be had: the crop facts below say so
  const band = $derived(
    specs.then(
      (all) => (all[0] ? withinBand(all[0].breakeven_band) : null),
      () => null,
    ),
  )
  const facts = $derived(specs.then((all) => all.map(cropFacts)))

  let text: HTMLElement | undefined = $state()

  const TRIAL_SUMMARIES = 'https://trials.cpn-tools.workers.dev/'
</script>

<!-- the card spans the page like the crop panels; the text keeps a readable line length, and on wide screens
     the outline floats in the space beside it -->
<article class="rounded-lg border border-line bg-surface-raised p-5 sm:p-8 xl:flex xl:gap-10">
  <div
    bind:this={text}
    class="min-w-0 flex-1 space-y-8 [&_h2]:scroll-mt-6 [&_h3]:scroll-mt-6 [&>section>dl]:max-w-4xl [&>section>ol]:max-w-4xl [&>section>p]:max-w-4xl [&>section>ul]:max-w-4xl"
  >
    <section class="space-y-3">
      <h2 class="text-2xl font-bold text-brand-700">About this calculator</h2>
      <p>
        The Fungicide ROI Calculator helps farmers, agronomists and other agricultural professionals explore
        the economic return of fungicide programs in corn, soybean (white mold, and foliar diseases) and
        alfalfa. It draws on multi-year, university-conducted fungicide trials across the U.S. and Ontario,
        Canada, and combines them with your yield, sale price, expected disease pressure and treatment costs.
      </p>
      <p>
        Its numbers are estimates from past trials, not predictions for your field. Use them alongside other
        information, such as disease scouting, weather, field history and hybrid or variety susceptibility.
      </p>
    </section>

    <section class="space-y-3">
      <h2 class="text-xl font-bold text-brand-700">How to use it</h2>
      <ol class="list-decimal space-y-1 pl-5">
        <li>Choose a crop from the tabs at the top.</li>
        <li>
          Enter your expected yield and sale price, and choose the disease pressure you expect: one of a few
          classes, or your own value.
        </li>
        <li>
          On the <em>Program costs</em> tab, set your application cost and the products’ prices to your local
          prices (they default to U.S. median prices). Each product has one price, shared by every crop tab:
          enter it once and every program that uses it, in every crop, is priced at its own rate. Type prices
          per application ($/acre at this crop’s rate) or per unit (per fl oz or oz) by the switch above the
          list, move every default price by up to {PRICE_CHANGE.max}% with the slider below it, and uncheck
          any products you don’t have: the programs that use them stay in the results, grayed out below the
          rest.
        </li>
        <li>
          Read the answer at the top of the results, then the views below it: <em>Compare programs</em> (every
          program with its uncertainty, in three groups: expected to pay, about break even and not expected to
          pay), <em>Cost vs. benefit</em>, <em>What if…</em> (how results change with disease pressure, price,
          yield or cost) and <em>Table</em> (every number, and a CSV download).
        </li>
      </ol>
    </section>

    <section class="space-y-3">
      <h2 class="text-xl font-bold text-brand-700">Reading the results</h2>
      <dl class="space-y-3">
        <div>
          <dt class="font-semibold">Expected net benefit ($/acre)</dt>
          <dd>
            The value of the yield a program is expected to preserve, less what it costs: yield × price ×
            proportional yield benefit − (product cost + application cost × applications). It is the average
            over fields and years like the one you describe.
          </dd>
        </div>
        <div>
          <dt class="font-semibold">Expected to pay, about break even, not expected to pay</dt>
          <dd>
            Programs are grouped by their expected net benefit. {#await band then within}{#if within}An
                expected return {within} of $0, either way, is about break even: the estimates can’t settle a difference
                that small. More than that is expected to pay; a larger loss is not.{/if}{/await}
            Within a group, the highest expected return is listed first.
          </dd>
          <dd class="mt-1">
            When any program is expected to pay, usually several are, and most of the differences among them
            are smaller than the uncertainty in each estimate. Treat them as a set of options, not a ranking,
            and choose based on the diseases you expect, the product label, local price and availability, and
            rotating modes of action.
          </dd>
        </div>
        <div>
          <dt class="font-semibold">80% and 95% intervals</dt>
          <dd>
            <em>Compare programs</em> shows two bands: the darker one is the range in which the program’s
            <em>average</em> net benefit lies with 80% probability, the lighter one with 95%. Both reflect the uncertainty
            in the estimate given the trials, including the uncertainty in how well the program controls the disease.
            They are about the average field with your inputs; any one field varies more than this, which the chance
            to break even accounts for.
          </dd>
          <dd class="mt-1">
            Their width depends mostly on how many trials tested the program and how consistently it did in
            them, and on disease pressure: under heavy disease, how well a program controls it and how much
            yield that saves both vary more from place to place, so intervals widen. Your yield and price
            scale them too, since they turn the benefit into dollars.
          </dd>
        </div>
        <div>
          <dt class="font-semibold">Chance to break even</dt>
          <dd>
            The chance that the program pays for itself in a field like yours. It includes both the
            uncertainty in the program’s estimate (including how well it controls the disease) and the
            field-to-field variation in how much a program helps, which is small without disease and grows
            with disease pressure, so a program whose average just pays still has a fair chance of losing
            money in a given field. For a disease-pressure class it is averaged over the trials in that class.
            It leaves out the plot-to-plot noise of the trials and any uncertainty in your own inputs (yield,
            price). Shown as a whole percent, and as “&lt;1%” or “&gt;99%” at the extremes.
          </dd>
        </div>
        <div>
          <dt class="font-semibold">Breakeven cost ($/acre)</dt>
          <dd>
            The total cost at which the expected net benefit is zero: the most a program can cost and still
            pay on average.
          </dd>
        </div>
        <div>
          <dt class="font-semibold">Caveats on a program</dt>
          <dd>
            <em>Few trials</em> (fewer than each crop’s threshold, listed below): the estimate rests on little
            data, so it is less certain and leans more on the other programs. <em>Outside trials</em>: one of
            your inputs, such as yield, lies outside the range of that program’s trials, so the estimate
            extrapolates. In
            <em>What if…</em>, a program’s line is dashed where it leaves its trials’ range, and shading marks
            values no trial covered.
          </dd>
        </div>
        <div>
          <dt class="font-semibold">When nothing pays</dt>
          <dd>
            At low disease pressure, fungicide yield responses in the trials are usually too small to cover a
            program’s cost, so the calculator often finds that no program is expected to pay. That is what the
            trials show, not a fault; the answer then says at which disease pressure programs would pay.
          </dd>
        </div>
      </dl>
    </section>

    <section class="space-y-3">
      <h2 class="text-xl font-bold text-brand-700">Methods</h2>
      <h3 class="text-lg font-bold">How were products selected?</h3>
      <p>
        For each crop, a coordinating working group develops annual testing protocols with university
        extension specialists. Products are chosen for availability and market share, and typically represent
        products available to and used by most farmers, with a focus on newer products where data are limited.
      </p>
      <h3 class="text-lg font-bold">How were treatment costs determined?</h3>
      <p>
        Each working group collects product and application prices from university extension specialists every
        year, by surveys or direct feedback from Extension, industry, farmers and other agricultural
        personnel. The defaults are U.S. medians; methods vary by state and year, so enter your own prices
        where you can.
      </p>
      <p>
        The calculator keeps one price per product and unit (per fl oz or oz), taken from the 2024–25 U.S.
        fungicide cost summary’s U.S. median where it has the product, else from the earlier calculator’s
        defaults, else (Domark) from the median of retailer quotes in the soybean program cost workbook
        (2025); a program’s product cost is its products’ prices at the rate most of its trials used. A few
        products have no default price, because the summary has no reliable price for them or, as for OxiDate
        2.0, the rate is per 100 gallons of spray rather than per acre: enter your own price to include the
        programs that use them. Each product’s note on the <em>Program costs</em> tab says where its default comes
        from.
      </p>
      <h3 class="text-lg font-bold">Where do the estimates come from?</h3>
      <p>
        From university fungicide trials: in each trial, plots treated with a program are compared with
        non-treated plots alongside them. A program’s yield benefit in a trial is the treated plots’ yield
        above the non-treated plots’, as a share of the non-treated yield. The calculator multiplies that
        share by your yield and price.
      </p>
      <p>
        The soybean foliar disease estimates come from the uniform soybean foliar fungicide trials of 2022 to
        2026, all run to one network’s protocol: 97 trials and 23 programs. Each trial’s products were checked
        against its protocol and product list. The disease pressure is the late-season severity of the main
        foliar disease in the non-treated plots: in these trials Septoria brown spot, frogeye leaf spot,
        Cercospora leaf blight or target spot. About a quarter of the trials had no foliar disease rated.
      </p>
      <h3 class="text-lg font-bold">How are the trials combined?</h3>
      <p>
        By a meta-analysis. Each trial is weighted by how precisely it measured the benefit, so trials with
        more plots and less plot-to-plot noise count for more. The precision is judged from the trial’s plot
        noise relative to its average yield, not from its own result, so a trial where disease cut the
        non-treated yield hard is not discounted for it. The model separates two kinds of variation: the noise
        among plots within a trial, which averages out, and real differences between fields and years in how
        much a program helps, which a grower meets in any one field. That field-to-field variation is
        estimated from the trials, grows with disease pressure (trials agree closely when there is little
        disease and differ widely under heavy disease), and goes into the chance to break even. Programs share
        information: one with few trials is pulled toward the others, rather than resting on its own few
        results.
      </p>
      <p>
        How the benefit depends on disease pressure was chosen for each crop among several candidates. First,
        a candidate had to be believable on its own terms: a smooth curve with no corners or jumps, rising
        (never falling) with disease for a program that controls it, small without disease, never above the
        largest benefit seen in the trials, and with uncertainty that never vanishes. Then its predictions had
        to agree with the trials’ average benefit in every disease-pressure class, and among those that did,
        the one that best predicted trials left out of the fit was kept. Alfalfa is the exception: no
        candidate agreed in every class, so treat its results as rough (see below).
      </p>
      <ul class="list-disc space-y-1 pl-5">
        <li>
          <strong>Corn:</strong> a small baseline plus a part that grows with the disease the program prevents (the
          non-treated severity on the ear leaf times the program’s disease control), measured on a scale where each
          point of severity costs less yield the more disease there already is, so the benefit rises with disease
          and levels off. A program’s control differs by disease: if you choose the main disease you expect, its
          control of that disease is used (estimated from the trials that rated it); otherwise its average control
          over the mix of diseases in the trials. Programs whose products are not labeled for the disease you choose
          are listed last, by the Crop Protection Network’s table of corn fungicides. How much yield a point of
          disease costs also differs from site to site and from year to year, so the ranges and the uncertainty
          in the chance to break even grow with the disease the program prevents.
        </li>
        <li>
          <strong>Soybean (white mold):</strong> a baseline plus a part that grows in a straight line with the white
          mold the program prevents. The yield saved for each point of white mold prevented is nearly the same for
          every program, because the trials can’t tell them apart on it; programs differ mainly in how much white
          mold they prevent. Only programs tested in at least 5 trials with white mold of 20 DIX or more are shown.
          Severity is the disease index (DIX, 0–100), capped at 40 because too few trials lie above it; a pressure
          class counts those trials as 40.
        </li>
        <li>
          <strong>Soybean (foliar diseases):</strong> corn’s form: a small baseline plus a part that grows with
          the foliar disease the program prevents, on a scale where each point of severity costs less yield the
          more disease there already is, so the benefit rises with disease and levels off. Severity is the percent
          of leaf area with the main foliar disease late in the season. There is one yield response for all these
          diseases: you can’t choose the main disease yet.
        </li>
        <li>
          <strong>Alfalfa:</strong> a baseline benefit, plus parts for the defoliation the program prevents and
          the cutting interval. Forage quality is not part of it: in the trials, fungicide changed relative forage
          quality by under 1%.
        </li>
      </ul>
      <p>
        The model was fitted in a Bayesian way, and the calculator uses a summary of it: each program’s
        average response with its uncertainty, and the field-to-field spread. From those, the intervals and
        the chance to break even are calculated exactly from the normal distribution, without simulation, so
        the same inputs always give the same answer. For corn and both soybean crops the model works on the
        ratio of treated to non-treated yield, on a log scale, which fits the trials better and predicts
        held-out years at least as well; the expected benefit shown is the average over that ratio’s
        uncertainty and over fields, not its middle value.
      </p>
      <h3 class="text-lg font-bold">What is the economic model based on?</h3>
      <p>
        The calculator follows the framework of two CPN working-group meta-analyses, for white mold of soybean
        (Willbur et al. 2019) and foliar diseases of corn (Wise et al. 2019): a program’s control is a share
        of the disease it removes, its yield benefit grows with the disease it prevents, and its value is the
        yield benefit times your yield and price, less its cost. From that come the expected return, the
        disease pressure at which a program pays, and the chance that it pays for itself, judged from the
        program’s average response and how much that response varies from field to field. The calculator
        refits that framework with later trials and methods: it allows for how trials at the same site and in
        the same year resemble each other, counts the uncertainty in the estimates as well as the
        field-to-field spread in the chance to break even, and lets that spread grow with disease pressure.
      </p>
      <h3 class="text-lg font-bold">What does the return leave out?</h3>
      <p>
        The return counts only the yield a program adds, at your price, less its product and application
        costs. Weigh these yourself:
      </p>
      <ul class="list-disc space-y-1 pl-5">
        <li>
          <strong>At harvest:</strong> grain drying costs, stalk strength and lodging, and harvest losses.
        </li>
        <li>
          <strong>Crop quality and other uses:</strong> mycotoxins, grain and forage quality, and corn grown for
          silage.
        </li>
        <li>
          <strong>Fungicide resistance:</strong> relying on one mode of action season after season raises the risk.
          The expected return gives no credit to programs that mix or rotate them.
        </li>
        <li>
          <strong>Later seasons:</strong> less white mold this year leaves fewer sclerotia in the soil for the next
          soybean crop.
        </li>
      </ul>
      <h3 class="text-lg font-bold">What are the disease-pressure classes?</h3>
      <p>
        Ranges of the disease in non-treated plots at the end of the season. Each class stands for the trials
        in it: its expected benefit is the average of the estimates at each of those trials’ non-treated
        disease, and its chance to break even the average of their chances. The classes and their cut points
        are provisional, pending review with the working groups. You can also enter your own value.
      </p>
      <h3 class="text-lg font-bold">How well does the model predict?</h3>
      <p>
        To test our accuracy, we refitted each crop’s model while holding out one year of trial data at a
        time, then compared its predictions with the year it had not seen. The shape of each model was chosen
        with every year in view, so this tests its estimates more than that choice. The ranges tested here are
        for a single trial’s result, noise among plots included. The ranges in the calculator are narrower:
        they are for a program’s average return.
      </p>
      <ul class="list-disc space-y-1 pl-5">
        <li>
          <strong>Corn:</strong> Expected yield benefits agreed with the held-out trials in every pressure
          class, the 95% ranges covered {accuracy.corn.cover95} of results, and the chance to break even was slightly
          more accurate than going by the past average for each class.
          {#if accuracy.corn.high}
            High chances may be optimistic: where the model gave a chance of {accuracy.corn.high.from} or more ({accuracy
              .corn.high.predicted} on average), programs paid {accuracy.corn.high.paid} of the time. That rests
            on {accuracy.corn.high.trials} trials, too few to be sure: a model with the right chances would miss
            by this much about
            {accuracy.corn.high.luck} of the time.
          {/if}
        </li>
        <li>
          <strong>Soybean: white mold:</strong> There were enough held-out trials to judge it only at little to
          no white mold, where expected yield benefits agreed with the trials. Too few trials had heavier white
          mold, the calculator’s starting point and where a fungicide pays, to test it there.
        </li>
        <li>
          <strong>Soybean: foliar diseases:</strong> Expected yield benefits agreed with the held-out trials
          in every pressure class, the 95% ranges covered {accuracy['soybean-foliar'].cover95} of results, and the
          chance to break even was slightly more accurate than going by the past average for each class. At low
          disease pressure the trials did better than predicted, though by no more than luck could explain.
        </li>
        <li>
          <strong>Alfalfa:</strong> Treat these results as rough. The model predicts too little benefit at moderate
          defoliation and too much at high, one year’s trials (2014) did far better than predicted, and programs
          given a 60–70% chance paid for themselves less often than that.
        </li>
      </ul>
      <p>
        For corn, white mold and alfalfa, the upcoming 2026 trial results will serve as our next real-world
        test using a locked version of these models. The soybean foliar trials already include 2026, so their
        next test is the 2027 season.
      </p>
      <h3 class="text-lg font-bold">References</h3>
      <ul class="space-y-2 pl-5 -indent-5">
        <li>
          Willbur, J. F., Mitchell, P. D., Fall, M. L., et al. 2019. Meta-analytic and economic approaches for
          evaluation of pesticide impact on Sclerotinia stem rot control and soybean yield in the North
          Central United States. <em>Phytopathology</em> 109:1157–1170.
          <a
            class={link}
            href="https://doi.org/10.1094/PHYTO-04-18-0124-R"
            target="_blank"
            rel="noopener noreferrer"
          >
            doi:10.1094/PHYTO-04-18-0124-R
          </a>
        </li>
        <li>
          Wise, K. A., Smith, D., Freije, A., et al. 2019. Meta-analysis of yield response of foliar
          fungicide-treated hybrid corn in the United States and Ontario, Canada. <em>PLoS ONE</em>
          14:e0217510.
          <a
            class={link}
            href="https://doi.org/10.1371/journal.pone.0217510"
            target="_blank"
            rel="noopener noreferrer"
          >
            doi:10.1371/journal.pone.0217510
          </a>
        </li>
      </ul>
      <h3 class="text-lg font-bold">The data behind each crop</h3>
      {#await facts}
        <Loading height={300} />
      {:then crops}
        <div class="grid gap-3 sm:grid-cols-2 2xl:grid-cols-4">
          {#each crops as c (c.name)}
            <section class="rounded-md border border-line p-3 text-sm" aria-label={c.name}>
              <h4 class="font-heading text-base font-bold text-brand-700">{c.name}</h4>
              <dl class="mt-1 space-y-1">
                {#if c.years}<div>
                    <dt class="inline font-semibold">Trial years:</dt>
                    <dd class="inline">{c.years}</dd>
                  </div>{/if}
                {#if c.trials !== null}<div>
                    <dt class="inline font-semibold">Trials:</dt>
                    <dd class="inline">
                      {c.trials}{c.comparisons !== null
                        ? `, with ${c.comparisons} treated-vs-non-treated comparisons`
                        : ''}
                    </dd>
                  </div>{/if}
                <div>
                  <dt class="inline font-semibold">Programs:</dt>
                  <dd class="inline">
                    {c.programs}, each from {c.programTrials[0]} to {c.programTrials[1]} trials{c.thin
                      ? `; ${c.thin} with few trials (under ${c.thinBelow})`
                      : ''}
                  </dd>
                </div>
                {#if c.scale}
                  <div>
                    <dt class="inline font-semibold">Pressure classes</dt>
                    <dd class="inline">
                      ({c.scale}): {c.classes}{c.classThinBelow !== null
                        ? `; a class with under ${c.classThinBelow} trials is marked as few`
                        : ''}
                    </dd>
                  </div>
                {/if}
                {#if c.fieldSd}
                  <div>
                    <dt class="inline font-semibold">Field-to-field spread:</dt>
                    <dd class="inline">{c.fieldSd} of yield (one standard deviation)</dd>
                  </div>
                {/if}
                <div>
                  <dt class="inline font-semibold">Parameters:</dt>
                  <dd class="inline tabular-nums">{c.version}</dd>
                </div>
                {#if c.caution}
                  <div>
                    <dt class="inline font-semibold">Caution:</dt>
                    <dd class="inline">{c.caution}</dd>
                  </div>
                {/if}
              </dl>
            </section>
          {/each}
        </div>
      {:catch}
        <p class="text-ink-muted">Couldn’t load the crops’ details.</p>
      {/await}
      <!-- The trial summaries (D16), their own site (D31: bin/publish-summaries deploys them); a new tab, so an
           embedded calculator stays where it is. -->
      <p class="pt-2">
        <a
          class="inline-flex items-center gap-1 rounded-md bg-brand-700 px-4 py-2 font-semibold text-white hover:bg-brand-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
          href={TRIAL_SUMMARIES}
          target="_blank"
          rel="noopener noreferrer"
        >
          Read the trial summaries <span aria-hidden="true">»</span>
          <span class="sr-only">(opens in a new tab)</span>
        </a>
      </p>
      <p class="text-sm text-ink-muted">
        What the trials behind each crop show: coverage, disease pressure, the yield response by program and
        pressure class, data quality and the list of trials.
      </p>
    </section>

    <section class="space-y-3">
      <h2 class="text-xl font-bold text-brand-700">Disclaimer</h2>
      <p>
        This information is only a guide, but it is based on multi-year research across multiple locations.
        Contributors and data managers assume no liability resulting from the use of these estimates.
        References to products are not intended as an endorsement to the exclusion of others that may be
        similar. Individuals using such products assume responsibility for their use in accordance with
        current directions of the manufacturer.
      </p>
      <p>
        Any opinions, findings, conclusions, or recommendations expressed in this publication are those of the
        author(s) and should not be construed to represent any official USDA or U.S. Government determination
        or policy. USDA is an equal opportunity provider, employer, and lender.
      </p>
    </section>

    <section class="space-y-3">
      <h2 class="text-xl font-bold text-brand-700">About the Crop Protection Network</h2>
      <p>
        The Crop Protection Network (CPN) is a multi-state and international collaboration of university and
        provincial extension specialists, and public and private professionals, who provide unbiased,
        research-based information to farmers and agricultural personnel. Find more resources at the
        <a class={link} href="https://cropprotectionnetwork.org/" target="_blank" rel="noopener noreferrer">
          Crop Protection Network
        </a>.
      </p>
    </section>
  </div>

  <aside class="hidden w-60 shrink-0 xl:block">
    <div class="sticky top-6 max-h-[calc(100vh-3rem)] overflow-y-auto">
      <Outline root={text} />
    </div>
  </aside>
</article>
