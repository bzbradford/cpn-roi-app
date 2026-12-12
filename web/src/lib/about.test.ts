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
    programs: 19,
    thin: 1,
    scale: 'disease severity, %',
    fieldSd: '3.4%',
    version: (corn as CropSpec).parameters_version,
  })
  expect(c.trials[0]).toBeLessThan(c.trials[1])
  expect(c.classes).toBe('None or trace: under 1% · Low: 1–5% · Moderate: 5–20% · High: 20% or more')
  expect(cropFacts(soybean as CropSpec).scale).toBe('white mold severity, DIX')
})
