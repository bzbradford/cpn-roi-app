import { describe, expect, it } from 'vitest'

import cornRoi from '../test/fixtures/corn-roi.json'
import corn from '../test/fixtures/corn-spec.json'
import tarSpotRoi from '../test/fixtures/corn-tar-spot-roi.json'
import soyRoi from '../test/fixtures/soybean-roi.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { LeftOut, ProgramResult, RoiResponse } from './api/client'
import type { CropSpec } from './catalog'
import {
  cautionSentence,
  selectedLeftOut,
  listNames,
  programNote,
  resultNote,
  flagLegend,
  flagMarks,
  flagTags,
  groupCaution,
  leftOutLines,
  fewTrials,
} from './flags'

const roi = soyRoi as RoiResponse
const spec = soybean as CropSpec
const byName = (name: string) => roi.results.find((r) => r.program === name)!

// in the soybean fixture (default class: moderate or high): Delaro Complete @ R3 has few trials; the
// extrapolation flags are built here (no program in the fixture is outside its trials at the defaults)
const thin = byName('Delaro Complete @ R3')
const severityFlag = {
  kind: 'outside_observed_range' as const,
  input: 'severity',
  value: 45,
  observed_min: 0,
  observed_max: 33.3,
  message:
    'White mold severity 45 DIX is outside this program’s trials (0–33.3 DIX): the estimate extrapolates.',
}
const yieldFlag = {
  kind: 'outside_observed_range' as const,
  input: 'yield',
  value: 40,
  observed_min: 50.8,
  observed_max: 76.6,
  message:
    'Yield 40 bu/acre is outside this program’s trials (50.8–76.6 bu/acre): the estimate extrapolates.',
}
const plain: ProgramResult = { ...thin, flags: [], thin: false, trials: 30 }
const outside: ProgramResult = { ...plain, program: 'Cobra @ V4/V5', flags: [severityFlag, yieldFlag] }
const both: ProgramResult = {
  ...thin,
  program: 'Miravis Neo @ R3',
  flags: [...thin.flags, severityFlag, yieldFlag],
}

describe('flags', () => {
  it('turns a result’s caveats into short tags with the whole message', () => {
    expect(flagTags(plain)).toEqual([])
    expect(flagTags(thin, spec)).toEqual([
      { kind: 'thin_data', short: '9 trials', message: thin.flags[0]!.message },
    ])
    expect(flagTags(both, spec).map((t) => t.short)).toEqual([
      '9 trials',
      'white mold severity outside trials',
      'yield outside trials',
    ])
  })

  it('marks flagged programs and keys the marks used', () => {
    expect(flagMarks(plain)).toBe('')
    expect(flagMarks(outside)).toBe('†')
    expect(flagMarks(both)).toBe('*†')
    expect(flagLegend([plain])).toEqual([])
    expect(flagLegend([thin, plain])).toHaveLength(1)
    expect(flagLegend([thin, outside]).map((l) => l[0])).toEqual(['*', '†'])
  })

  it('puts a program’s caveats in a sentence', () => {
    expect(cautionSentence(plain, 'It', spec)).toBeNull()
    expect(cautionSentence(outside, 'It', spec)).toBe(
      'It extrapolates: your white mold severity is outside its trials (0 DIX to 33.3 DIX), and ' +
        'extrapolates: your yield is outside its trials (50.8 bu/acre to 76.6 bu/acre).',
    )
    expect(cautionSentence(both, 'It', spec)).toMatch(/^It rests on only 9 trials, and extrapolates: /)
    expect(cautionSentence(thin, 'It', spec)).toBe('It rests on only 9 trials.')
  })
})

describe('which count is low', () => {
  const flag = (over: object) => ({ kind: 'thin_data' as const, message: 'm', ...over })

  it('gives the class’s count when only the class has few', () => {
    const f = flag({ class_trials: 1, pressure_class: 'low' })
    expect(fewTrials(f, spec)).toBe('1 trial at low pressure')
    const r = { ...plain, program: 'Cobra @ V4/V5', trials: 13, flags: [f] }
    expect(flagTags(r, spec)[0]!.short).toBe('1 trial at low pressure')
    expect(cautionSentence(r, 'It', spec)).toBe('It rests on only 1 trial at low pressure.')
  })

  it('gives the total, or both', () => {
    expect(fewTrials(flag({ program_trials: 9 }), spec)).toBe('9 trials')
    const both = flag({ program_trials: 5, class_trials: 0, pressure_class: 'low' })
    expect(fewTrials(both, spec)).toBe('5 trials, 0 at low pressure')
    expect(fewTrials(flag({}))).toBe('few trials') // an older response
  })

  it('counts harvests where the crop does', () => {
    const alfalfa = { ...spec, class_unit: 'harvest' }
    const f = flag({ program_trials: 5, class_trials: 4, pressure_class: 'low' })
    expect(fewTrials(f, alfalfa)).toBe('5 trials, 4 harvests at low pressure')
  })
})

describe('left out and costs', () => {
  const names: Record<string, string> = { domark: 'Domark', 'heads-up': 'Heads Up' }
  const name = (id: string) => names[id] ?? id

  // White mold prices every program since Domark's and Heads Up's retailer quotes (D41): left-out entries made here
  const out = (program_id: number, program: string, products: string[]): LeftOut => ({
    program_id,
    program,
    products,
    products_cleared: [],
    products_without_default: products,
    reason: 'no_default_cost',
    message: 'No default price for a product',
  })
  const leftOut = [
    out(9, 'Cobra @ V4/V5 fb Domark @ R3', ['domark']),
    out(13, 'Heads Up @ planting (seed treatment)', ['heads-up']),
    out(14, 'Heads Up @ planting (seed treatment) fb Domark @ R3', ['heads-up', 'domark']),
  ]

  it('groups the programs left out by why and which products, with what to do', () => {
    expect(leftOutLines(leftOut, name)).toEqual([
      {
        reason: 'No default price for Domark: enter one on the Program costs tab to include',
        programs: ['Cobra @ V4/V5 fb Domark @ R3'],
      },
      {
        reason: 'No default price for Heads Up: enter one on the Program costs tab to include',
        programs: ['Heads Up @ planting (seed treatment)'],
      },
      {
        reason: 'No default prices for Heads Up and Domark: enter them on the Program costs tab to include',
        programs: ['Heads Up @ planting (seed treatment) fb Domark @ R3'],
      },
    ])
    const cleared: LeftOut = {
      ...leftOut[0]!,
      reason: 'price_null',
      products_cleared: ['domark'],
      products_without_default: [],
    }
    expect(leftOutLines([cleared, cleared], name)).toEqual([
      {
        reason: 'Price of Domark cleared: enter one on the Program costs tab to include',
        programs: [cleared.program, cleared.program],
      },
    ])
    // cleared and without a default, named apart
    const mixed: LeftOut = {
      ...leftOut[2]!,
      reason: 'price_null',
      products: ['heads-up', 'cobra', 'domark'],
      products_cleared: ['heads-up', 'cobra'],
      products_without_default: ['domark'],
    }
    expect(leftOutLines([mixed], name).map((l) => l.reason)).toEqual([
      'Prices of Heads Up and cobra cleared; no default price for Domark: enter them on the Program costs tab to include',
    ])
    const override = {
      ...leftOut[0]!,
      reason: 'cost_null' as const,
      products: [],
      products_without_default: [],
    }
    expect(leftOutLines([override]).map((l) => l.reason)).toEqual([
      'Cost cleared: enter one on the Program costs tab to include',
    ])
    expect(leftOutLines([])).toEqual([])
  })

  it('names only the programs left out that the user has selected', () => {
    // Domark not selected: its programs are set aside on purpose, no "enter a price" for them
    const selected = { 9: false, 13: true, 14: false }
    expect(selectedLeftOut(leftOut, selected).map((x) => x.program_id)).toEqual([13])
    // a program the selection doesn't list counts as selected
    expect(selectedLeftOut(leftOut, {}).map((x) => x.program_id)).toEqual([9, 13, 14])
    expect(selectedLeftOut(leftOut).map((x) => x.program_id)).toEqual([9, 13, 14])
  })

  it('lists names in words', () => {
    expect(listNames([])).toBe('')
    expect(listNames(['A'])).toBe('A')
    expect(listNames(['A', 'B', 'C'])).toBe('A, B and C')
  })

  it('tells what a product cost is made of', () => {
    const r = byName('Endura @ R3')
    const cost = (x: ProgramResult) => resultNote(x).at(-1)
    expect(cost(r)).toEqual({ label: 'Product cost', text: '$35.72/acre: $35.72 Endura.' })
    const twice: ProgramResult = {
      ...r,
      product_cost: 46.88,
      parts: [
        { ...r.parts[0]!, name: 'Delaro Complete', uses: 2, application_cost: 23.44, price_source: 'user' },
      ],
    }
    expect(cost(twice)?.text).toBe('$46.88/acre: 2 × $23.44 Delaro Complete (your price).')
    expect(cost({ ...r, product_cost_from: 'override' })?.text).toBe(
      '$35.72/acre: your cost for the program.',
    )
    const corn2 = (cornRoi as RoiResponse).results.find((x) => x.parts.length === 2)!
    expect(cost(corn2)?.text).toMatch(/^\$[\d.]+\/acre: \$[\d.]+ Xyway LFR \+ \$[\d.]+ \w+/)
    const note = resultNote(corn2, corn as CropSpec)
    expect(note[0]?.label).toBe('Trials')
    expect(note.at(-1)?.label).toBe('Product cost')
    expect(note.at(-1)?.text).toMatch(/^\$[\d.]+\/acre: .*\. At planting \+ 1 sprayer pass\.$/)
  })

  it('tells a program’s trials, few when they are, and by disease for a crop with diseases', () => {
    const cobra = spec.programs.find((x) => x.name === 'Cobra @ V4/V5')!
    expect(programNote(cobra, spec)).toEqual([{ label: 'Trials', text: '13 over 4 years.' }])
    const cornSpec = corn as CropSpec
    const adastrio = cornSpec.programs.find((x) => x.name === 'Adastrio (foliar)')!
    expect(programNote(adastrio, cornSpec)).toEqual([
      { label: 'Trials', text: '56 over 4 years.' },
      {
        label: 'By disease',
        text: 'southern rust 15, gray leaf spot 11, northern corn leaf blight 6, tar spot 5, curvularia leaf spot 5.',
      },
      {
        label: 'Harvest restriction',
        text: 'Adastrio 30 days (CPN-2011-W, 02/2026; check the label).',
      },
    ])
    const thin = cornSpec.programs.find((x) => x.thin)!
    expect(programNote(thin, cornSpec)[0]?.text).toMatch(
      new RegExp(`^${thin.trials} over ${thin.years} years: few \\(under ${cornSpec.thin_below}\\)`),
    )
  })
})

describe('few trials of the disease named', () => {
  const cornSpec = corn as CropSpec
  const tarSpot = { id: 'tar-spot', name: 'Tar spot' }
  const base = (cornRoi as RoiResponse).results[0]!
  const n = cornSpec.programs.find((p) => p.id === base.program_id)!.disease_trials!['tar-spot']!
  const flagged: ProgramResult = {
    ...base,
    flags: [
      {
        kind: 'thin_disease_data',
        message: `${n} of its trials had Tar spot (under 5): its control of Tar spot leans on the other programs.`,
      },
    ],
  }

  it('tags it with the count of the disease’s trials, and its own mark and legend line', () => {
    expect(flagTags(flagged, cornSpec, tarSpot)).toEqual([
      { kind: 'thin_disease_data', short: `${n} tar spot trials`, message: flagged.flags[0]!.message },
    ])
    expect(flagTags(flagged)[0]!.short).toBe('few disease trials')
    expect(flagMarks(flagged)).toBe('‡')
    expect(flagLegend([flagged])).toEqual([
      '‡ Few of the program’s trials had the disease you named: its control of it is less certain.',
    ])
  })

  it('says so in the caution', () => {
    expect(cautionSentence(flagged, 'It', cornSpec, tarSpot)).toBe(
      `It has only ${n} trial${n === 1 ? '' : 's'} with tar spot.`,
    )
    expect(cautionSentence(flagged, 'It')).toBe('It has few trials with the disease named.')
  })
})

describe('products not labeled for the disease named', () => {
  const result = tarSpotRoi as RoiResponse
  const quadris = result.results.find((r) => r.program === 'Quadris (foliar)')!

  it('tags, marks and explains it first', () => {
    expect(flagTags(quadris, corn as CropSpec, result.disease)[0]).toMatchObject({
      kind: 'not_labeled',
      short: 'not labeled for tar spot',
    })
    expect(flagMarks(quadris)[0]).toBe('§')
    expect(flagLegend(result.results)[0]).toBe('§ Not labeled for the disease you named: listed last.')
    expect(cautionSentence(quadris, 'It', corn as CropSpec, result.disease)).toMatch(
      /^It is not labeled for tar spot/,
    )
  })

  it('a program’s note gives its harvest restrictions and their source', () => {
    const spec = corn as CropSpec
    const both = spec.programs.find((p) => p.name === 'Xyway LFR (at planting) fb Lucento (foliar)')!
    expect(programNote(both, spec).at(-1)).toEqual({
      label: 'Harvest restriction',
      text: 'Xyway LFR 7 days, Lucento 30 days (CPN-2011-W, 02/2026; check the label).',
    })
  })
})

describe('the caveats of the programs expected to pay', () => {
  const scope = 'the 3 programs expected to pay'

  it('are counted for the group, naming no program', () => {
    const far = { ...plain, flags: [yieldFlag] }
    expect(groupCaution([thin, plain, far], scope, spec)).toBe(
      'Of the 3 programs expected to pay, 1 rests on few trials and 1 extrapolates (your yield is outside its trials).',
    )
    expect(groupCaution([thin, thin, thin], scope, spec)).toBe(
      'Of the 3 programs expected to pay, all rest on few trials.',
    )
    expect(groupCaution([plain, plain], scope, spec)).toBeNull()
  })

  it('are spelled out for a group of one', () => {
    expect(groupCaution([thin], 'the one program expected to pay', spec)).toBe(
      'The one program expected to pay rests on only 9 trials.',
    )
  })
})
