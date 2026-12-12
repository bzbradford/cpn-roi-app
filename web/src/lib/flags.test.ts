import { describe, expect, it } from 'vitest'

import soyRoi from '../test/fixtures/soybean-roi.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { ProgramResult, RoiResponse } from './api/client'
import type { CropSpec } from './catalog'
import {
  cautionSentence,
  costNote,
  flagLegend,
  flagMarks,
  flagTags,
  leadersCaution,
  leftOutLines,
} from './flags'

const roi = soyRoi as RoiResponse
const spec = soybean as CropSpec
const byName = (name: string) => roi.results.find((r) => r.program === name)!

// in the soybean fixture (default class: moderate or high, DIX 40): Cobra @ R1 is outside its trials' white mold
// and yields; Endura @ R2 has few trials; Endura @ R1 both
const outside = byName('Cobra @ R1')
const thin = byName('Endura @ R2')
const both = byName('Endura @ R1')
const plain: ProgramResult = { ...thin, flags: [], thin: false, trials: 30 }

describe('flags', () => {
  it('turns a result’s caveats into short tags with the whole message', () => {
    expect(flagTags(plain)).toEqual([])
    expect(flagTags(thin, spec)).toEqual([
      { kind: 'thin_data', short: '5 trials', message: thin.flags[0]!.message },
    ])
    expect(flagTags(both, spec).map((t) => t.short)).toEqual([
      '6 trials',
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
    expect(flagLegend(roi.results).map((l) => l[0])).toEqual(['*', '†'])
  })

  it('puts the leading programs’ caveats in a sentence', () => {
    expect(cautionSentence(plain, spec)).toBeNull()
    expect(cautionSentence(outside, spec)).toBe(
      'Cobra @ R1 extrapolates: your white mold severity is outside its trials (0 DIX to 33.3 DIX), and ' +
        'extrapolates: your yield is outside its trials (50.8 bu/acre to 76.6 bu/acre).',
    )
    expect(cautionSentence(both, spec)).toMatch(/^Endura @ R1 rests on only 6 trials, and extrapolates: /)
    expect(cautionSentence(thin, spec)).toBe('Endura @ R2 rests on only 5 trials.')
    expect(leadersCaution([plain, plain])).toBeNull()
    expect(leadersCaution([thin, thin], spec)).toBe('Endura @ R2 rests on only 5 trials.')
  })
})

describe('left out and costs', () => {
  it('groups the programs left out by why, with what to do', () => {
    expect(leftOutLines(roi.left_out)).toEqual([
      {
        reason: 'No default cost: enter one under Programs and costs to include',
        programs: roi.left_out.map((x) => x.program),
      },
    ])
    const cleared = { ...roi.left_out[0]!, reason: 'cost_null' as const }
    expect(leftOutLines([cleared]).map((l) => l.reason)).toEqual([
      'Cost cleared: enter one under Programs and costs to include',
    ])
    expect(leftOutLines([])).toEqual([])
  })

  it('says where a default cost comes from, or that there is none', () => {
    const p = (name: string) => spec.programs.find((x) => x.name === name)!
    expect(costNote(p('Heads Up @ planting (seed treatment)'))).toMatch(/^No default cost is published/)
    expect(costNote(p('Endura @ R1'))).toMatch(/^Default cost: derived from legacy defaults.*Endura @ R3\.$/)
  })
})
