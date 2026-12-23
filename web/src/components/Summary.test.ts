// Component tests document the general behaviour; extend them once the design settles (Q4)
import { screen } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import alfalfaRoi from '../test/fixtures/alfalfa-roi.json'
import alfalfa from '../test/fixtures/alfalfa-spec.json'
import roi from '../test/fixtures/corn-roi.json'
import corn from '../test/fixtures/corn-spec.json'
import { renderInApp } from '../test/render'
import type { RoiResponse } from '@/lib/api/client'
import type { CropSpec } from '@/lib/catalog'
import { formatSignedDollars } from '@/lib/format'
import { summarize } from '@/lib/summary'

import Summary from './Summary.svelte'

const result = roi as RoiResponse
const spec = corn as CropSpec

it('answers for the selected programs, with the inputs behind the answer', () => {
  renderInApp(Summary, { result, spec, selected: result.results, noneSelected: false })
  const s = summarize(result)!
  expect(screen.getByText(s.headline)).toBeInTheDocument()
  expect(screen.getByText('180 bu/acre · $5.00/bu · moderate disease pressure (5–20%)')).toBeInTheDocument()
  expect(screen.getByText(formatSignedDollars(s.best.net_benefit))).toBeInTheDocument()
})

it('shows the crop’s caution with the answer, when the API gives one', () => {
  const r = alfalfaRoi as RoiResponse
  expect(r.source.caution).toMatch(/one research station/)
  renderInApp(Summary, { result: r, spec: alfalfa as CropSpec, selected: r.results, noneSelected: false })
  expect(
    screen.getByText(/Caution: Nearly all of these trials are from one research station/),
  ).toBeInTheDocument()
})

it('has no crop caution where the API gives none', () => {
  expect(result.source.caution).toBeNull()
  renderInApp(Summary, { result, spec, selected: result.results, noneSelected: false })
  expect(screen.queryByText(/one research station/)).not.toBeInTheDocument()
})

it('asks for a selection when nothing is selected', () => {
  renderInApp(Summary, { result, spec, selected: [], noneSelected: true })
  expect(screen.getByText('No programs selected.')).toBeInTheDocument()
})

it('says so when every selected program is left out by a blank cost', () => {
  renderInApp(Summary, { result, spec, selected: [], noneSelected: false })
  expect(screen.getByText('Every selected program is left out.')).toBeInTheDocument()
})
