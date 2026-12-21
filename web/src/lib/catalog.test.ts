import { describe, expect, it } from 'vitest'

import { cropFacts } from './about'
import type { RoiResponse } from './api/client'
import { CROP_LABELS, CROPS, type CropSpec } from './catalog'
import { CropState } from './crop-state.svelte'
import { resultsCsv } from './csv'
import { scaleLine, severityInput } from './pressure'
import { describeInputs, summarize } from './summary'
import { defaultVary, sweepRequest } from './what-if'

// Every crop's fixtures from bin/types: a crop added to CROPS without them fails here
const specs = import.meta.glob<CropSpec>('../test/fixtures/*-spec.json', { eager: true, import: 'default' })
const rois = import.meta.glob<RoiResponse>('../test/fixtures/*-roi.json', { eager: true, import: 'default' })
const fixture = <T>(files: Record<string, T>, crop: string, kind: string): T | undefined =>
  files[`../test/fixtures/${crop}-${kind}.json`]

describe.each(CROPS.map((crop) => [crop]))('%s', (crop) => {
  const spec = fixture(specs, crop, 'spec')!
  const roi = fixture(rois, crop, 'roi')!

  it('has its spec and results fixtures, and a label', () => {
    expect(spec?.crop).toBe(crop)
    expect(roi?.crop).toBe(crop)
    expect(CROP_LABELS[crop]).toBeTruthy()
  })

  it('starts valid at the defaults, with a request and a sweep', () => {
    const s = new CropState(spec)
    expect(s.valid).toBe(true)
    expect(s.request).not.toBeNull()
    expect(sweepRequest(s.request, defaultVary(spec), spec.severity_input)).not.toBeNull()
  })

  it('describes its pressure, results and data', () => {
    const input = severityInput(spec)
    if (input) expect(scaleLine(spec, input)).toMatch(/ in a non-treated field$/)
    expect(describeInputs(roi, spec)).not.toBe('')
    expect(summarize(roi)).not.toBeUndefined()
    expect(resultsCsv(roi).split('\n').length).toBeGreaterThan(1)
    expect(cropFacts(spec).programs).toBe(spec.programs.length)
  })
})

describe('the two soybean crops', () => {
  it('name their disease, and foliar diseases don’t carry white mold’s wording', () => {
    expect(CROP_LABELS.soybean).toBe('Soybean: white mold')
    expect(CROP_LABELS['soybean-foliar']).toBe('Soybean: foliar diseases')
    const foliar = fixture(specs, 'soybean-foliar', 'spec')!
    const text = JSON.stringify([foliar.severity_scale, foliar.inputs, foliar.pressure_classes])
    expect(text).not.toMatch(/white mold|DIX/i)
  })
})
