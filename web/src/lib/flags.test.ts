import { describe, expect, it } from 'vitest'

import cornRoi from '../test/fixtures/corn-roi.json'
import corn from '../test/fixtures/corn-spec.json'
import soyRoi from '../test/fixtures/soybean-roi.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { LeftOut, ProgramResult, RoiResponse } from './api/client'
import type { CropSpec } from './catalog'
import {
  cautionSentence,
  listNames,
  productCostNote,
  programNote,
  resultNote,
  flagLegend,
  flagMarks,
  flagTags,
  leadersCaution,
  leftOutLines,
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

  it('puts the leading programs’ caveats in a sentence', () => {
    expect(cautionSentence(plain, spec)).toBeNull()
    expect(cautionSentence(outside, spec)).toBe(
      'Cobra @ V4/V5 extrapolates: your white mold severity is outside its trials (0 DIX to 33.3 DIX), and ' +
        'extrapolates: your yield is outside its trials (50.8 bu/acre to 76.6 bu/acre).',
    )
    expect(cautionSentence(both, spec)).toMatch(
      /^Miravis Neo @ R3 rests on only 9 trials, and extrapolates: /,
    )
    expect(cautionSentence(thin, spec)).toBe('Delaro Complete @ R3 rests on only 9 trials.')
    expect(leadersCaution([plain, plain])).toBeNull()
    expect(leadersCaution([thin, thin], spec)).toBe('Delaro Complete @ R3 rests on only 9 trials.')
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
        reason: 'No price for Domark (no default price): enter one on the Program costs tab to include',
        programs: ['Cobra @ V4/V5 fb Domark @ R3'],
      },
      {
        reason: 'No price for Heads Up (no default price): enter one on the Program costs tab to include',
        programs: ['Heads Up @ planting (seed treatment)'],
      },
      {
        reason:
          'No price for Heads Up and Domark (no default prices): enter them on the Program costs tab to include',
        programs: ['Heads Up @ planting (seed treatment) fb Domark @ R3'],
      },
    ])
    const cleared = { ...leftOut[0]!, reason: 'price_null' as const }
    expect(leftOutLines([cleared, cleared], name)).toEqual([
      {
        reason: 'No price for Domark (cleared): enter one on the Program costs tab to include',
        programs: [cleared.program, cleared.program],
      },
    ])
    const override = { ...leftOut[0]!, reason: 'cost_null' as const, products: [] }
    expect(leftOutLines([override]).map((l) => l.reason)).toEqual([
      'Cost cleared: enter one on the Program costs tab to include',
    ])
    expect(leftOutLines([])).toEqual([])
  })

  it('lists names in words', () => {
    expect(listNames([])).toBe('')
    expect(listNames(['A'])).toBe('A')
    expect(listNames(['A', 'B', 'C'])).toBe('A, B and C')
  })

  it('tells what a product cost is made of', () => {
    const r = byName('Endura @ R3')
    expect(productCostNote(r)).toBe('Product cost $35.72/acre: $35.72 Endura.')
    const twice: ProgramResult = {
      ...r,
      product_cost: 46.88,
      parts: [
        { ...r.parts[0]!, name: 'Delaro Complete', uses: 2, application_cost: 23.44, price_source: 'user' },
      ],
    }
    expect(productCostNote(twice)).toBe('Product cost $46.88/acre: 2 × $23.44 Delaro Complete (your price).')
    expect(productCostNote({ ...r, product_cost_from: 'override' })).toBe(
      'Product cost $35.72/acre: your cost for the program.',
    )
    const corn2 = (cornRoi as RoiResponse).results.find((x) => x.parts.length === 2)!
    expect(productCostNote(corn2)).toMatch(/^Product cost \$[\d.]+\/acre: \$[\d.]+ Xyway LFR \+ \$[\d.]+ \w+/)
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
    expect(cautionSentence(flagged, cornSpec, tarSpot)).toBe(
      `${base.program} has only ${n} trial${n === 1 ? '' : 's'} with tar spot.`,
    )
    expect(cautionSentence(flagged)).toBe(`${base.program} has few trials with the disease named.`)
  })
})
