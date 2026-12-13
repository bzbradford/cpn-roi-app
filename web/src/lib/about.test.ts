import { expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import soybean from '../test/fixtures/soybean-spec.json'
import { cropFacts } from './about'
import type { CropSpec } from './catalog'

it('sums up each crop’s data for the About page', () => {
  const c = cropFacts(corn as CropSpec)
  expect(c).toMatchObject({
    name: 'Corn',
    years: '2019–2025',
    trials: 214,
    comparisons: 1655,
    programs: 19,
    thin: 1,
    thinBelow: 10,
    classThinBelow: 5,
    scale: '% of ear-leaf area with disease',
    fieldSd: '±1.1% without disease to ±7.4% at high pressure',
    version: (corn as CropSpec).parameters_version,
  })
  expect(c.programTrials[0]).toBeLessThan(c.programTrials[1])
  expect(c.classes).toBe('None or trace: under 1% · Low: 1–5% · Moderate: 5–20% · High: 20% or more')
  expect(cropFacts(soybean as CropSpec).scale).toBe('white mold disease index (DIX, 0–100)')
})
