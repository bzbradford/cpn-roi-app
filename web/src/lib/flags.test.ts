import { describe, expect, it } from 'vitest'

import cornRoi from '../test/fixtures/corn-roi.json'
import corn from '../test/fixtures/corn-spec.json'
import foliar from '../test/fixtures/soybean-foliar-spec.json'
import soyRoi from '../test/fixtures/soybean-roi.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { ProgramResult, RoiResponse } from './api/client'
import type { CropSpec } from './catalog'
import {
  cautionSentence,
  costNote,
  programNote,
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
  it('groups the programs left out by why, with what to do', () => {
    expect(leftOutLines(roi.left_out)).toEqual([
      {
        reason: 'No default cost: enter one on the Program costs tab to include',
        programs: roi.left_out.map((x) => x.program),
      },
    ])
    const cleared = { ...roi.left_out[0]!, reason: 'cost_null' as const }
    expect(leftOutLines([cleared]).map((l) => l.reason)).toEqual([
      'Cost cleared: enter one on the Program costs tab to include',
    ])
    expect(leftOutLines([])).toEqual([])
  })

  it('says where a default cost comes from, or that there is none', () => {
    const p = (name: string) => spec.programs.find((x) => x.name === name)!
    expect(costNote(p('Heads Up @ planting (seed treatment)'))).toMatch(/^No default cost is published/)
    expect(costNote(p('Endura @ Sporecaster'))).toMatch(
      /^Default cost: derived from legacy defaults.*Endura @ R3\.$/,
    )
    const f = (name: string) => (foliar as CropSpec).programs.find((x) => x.name === name)!
    expect(costNote(f('OxiDate 2.0 @ R3'))).toMatch(
      /^No default cost: its rate is per 100 gal.*Enter your cost to include it\.$/,
    )
    expect(costNote(f('OxiDate 2.0 @ R3'))).not.toMatch(/No default cost is published/)
    expect(costNote(f('Quadris @ R3'))).toMatch(/^Default cost: 2024–25 U\.S\. fungicide cost summary/)
    expect(costNote(p('Cobra @ V4/V5'))).toBe(
      'Default cost: the earlier calculator’s, from its cost surveys.',
    )
  })

  it('tells a program’s trials, few when they are, and by disease for a crop with diseases', () => {
    const cobra = spec.programs.find((x) => x.name === 'Cobra @ V4/V5')!
    expect(programNote(cobra, spec)).toBe(
      'Tested in 13 trials over 4 years.\nDefault cost: the earlier calculator’s, from its cost surveys.',
    )
    const cornSpec = corn as CropSpec
    const adastrio = cornSpec.programs.find((x) => x.name === 'Adastrio (foliar)')!
    expect(programNote(adastrio, cornSpec).split('\n')[0]).toBe(
      'Tested in 56 trials over 4 years. Trials by disease: southern rust 15, gray leaf spot 11, ' +
        'northern corn leaf blight 6, tar spot 5, curvularia leaf spot 5.',
    )
    const thin = cornSpec.programs.find((x) => x.thin)!
    expect(programNote(thin, cornSpec)).toMatch(
      new RegExp(
        `^Tested in ${thin.trials} trials over ${thin.years} years: few trials \\(under ${cornSpec.thin_below}\\)`,
      ),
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
