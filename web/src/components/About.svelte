<!--
  About and methods, adapted from the CPN documentation drafts (tmp/cpn-roi-tools/documents/
  cpn_roi_documentation.md). The methods describe this calculator (exact calculations, not simulations).
  Contributors, funding and contacts per crop are still to come from the project lead: the repository
  keeps no personal names, so they need a home outside it (see PLAN.md).
-->
<script lang="ts">
  const link = 'font-semibold text-brand-700 underline hover:text-brand-800'
</script>

<article class="mx-auto max-w-3xl space-y-8 rounded-lg border border-line bg-surface-raised p-5 sm:p-8">
  <section class="space-y-3">
    <h2 class="text-2xl font-bold text-brand-700">About this calculator</h2>
    <p>
      The Fungicide ROI Calculator helps farmers, agronomists and other agricultural professionals explore the
      economic return of fungicide programs in corn, soybean (white mold) and alfalfa. It draws on multi-year,
      university-conducted fungicide trials across the U.S. and Ontario, Canada, and combines them with your
      yield, sale price, expected disease pressure and treatment costs.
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
      <li>Enter your expected yield and sale price, and the disease pressure you expect.</li>
      <li>
        Under <em>Programs and costs</em>, set product and application costs to your local prices (they
        default to U.S. median prices), and uncheck any programs you don’t want to compare.
      </li>
      <li>
        Read the answer at the top of the results, then the views below it: <em>Ranking</em> (every program,
        best first, with its uncertainty), <em>Cost vs. benefit</em>, <em>What if…</em> (how results change
        with disease pressure, price, yield or cost) and <em>Table</em> (every number, and a CSV download).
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
          proportional yield benefit − (product cost + application cost × applications). Positive means the
          program is expected to pay for itself.
        </dd>
      </div>
      <div>
        <dt class="font-semibold">95% interval</dt>
        <dd>
          The range of expected net benefits consistent with the trial data: a 95% confidence interval for the
          average response, from the uncertainty in the trial estimates. Individual fields vary more than
          this.
        </dd>
      </div>
      <div>
        <dt class="font-semibold">Chance to break even</dt>
        <dd>
          The probability that the program’s yield benefit pays for its total cost. Where the trials give an
          estimate of field-to-field variation (alfalfa so far), it is the chance in a field like yours; where
          they don’t yet (corn and soybean), it covers the uncertainty in the trial estimates only, so the
          chance in any one field is more uncertain than it suggests. Each result says which.
        </dd>
      </div>
      <div>
        <dt class="font-semibold">Breakeven cost ($/acre)</dt>
        <dd>
          The total cost at which the expected net benefit is zero: the most a program can cost and still pay
          on average.
        </dd>
      </div>
    </dl>
  </section>

  <section class="space-y-3">
    <h2 class="text-xl font-bold text-brand-700">Methods</h2>
    <h3 class="text-lg font-bold">How were products selected?</h3>
    <p>
      For each crop, a coordinating working group develops annual testing protocols with university extension
      specialists. Products are chosen for availability and market share, and typically represent products
      available to and used by most farmers, with a focus on newer products where data are limited.
    </p>
    <h3 class="text-lg font-bold">How were treatment costs determined?</h3>
    <p>
      Each working group collects product and application prices from university extension specialists every
      year, by surveys or direct feedback from Extension, industry, farmers and other agricultural personnel.
      The defaults are U.S. medians; methods vary by state and year, so enter your own prices where you can.
    </p>
    <h3 class="text-lg font-bold">How are the estimates calculated?</h3>
    <p>
      A meta-analysis of the trials estimates each program’s proportional yield benefit (treated against
      untreated plots): for corn and soybean as a function of disease severity, and for alfalfa of
      defoliation, relative forage quality and cutting interval. The calculator combines that benefit and its
      uncertainty with your inputs. Because the models are linear in their estimates, the intervals and
      probabilities are calculated exactly from the normal distribution, without simulation, so the same
      inputs always give the same answer.
    </p>
  </section>

  <section class="space-y-3">
    <h2 class="text-xl font-bold text-brand-700">Disclaimer</h2>
    <p>
      This information is only a guide, but it is based on multi-year research across multiple locations.
      Contributors and data managers assume no liability resulting from the use of these estimates. References
      to products are not intended as an endorsement to the exclusion of others that may be similar.
      Individuals using such products assume responsibility for their use in accordance with current
      directions of the manufacturer.
    </p>
    <p>
      Any opinions, findings, conclusions, or recommendations expressed in this publication are those of the
      author(s) and should not be construed to represent any official USDA or U.S. Government determination or
      policy. USDA is an equal opportunity provider, employer, and lender.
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
</article>
