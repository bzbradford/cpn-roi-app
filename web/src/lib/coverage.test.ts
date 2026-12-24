import { expect, it } from 'vitest'

import soybean from '../test/fixtures/soybean-spec.json'
import { coverageNote } from './coverage'

it('says what the white mold ranking leaves out, and why', () => {
  expect(coverageNote('soybean')!.text).toMatch(/too few trials, not that they don’t work/)
  expect(coverageNote('corn')).toBeNull()
})

it('is still true of the programs published', () => {
  for (const { name } of soybean.programs) {
    expect(name).not.toMatch(/Aproach|Propulse/)
    expect(name).not.toMatch(/^[^@]*@ R[12]$/) // a single spray at R1 or R2
  }
})
