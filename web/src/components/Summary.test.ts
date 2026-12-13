// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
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

it('answers for the checked programs, with the inputs behind the answer', () => {
  renderInApp(Summary, { result, spec, checked: result.results, noneChecked: false })
  const s = summarize(result)!
  expect(screen.getByText(s.headline)).toBeInTheDocument()
  expect(screen.getByText('180 bu/acre · $5.00/bu · moderate disease pressure (5–20%)')).toBeInTheDocument()
  expect(screen.getByText(formatSignedDollars(s.best.net_benefit))).toBeInTheDocument()
})

it('shows the crop’s caution with the answer, when the API gives one', () => {
  const r = alfalfaRoi as RoiResponse
  expect(r.source.caution).toMatch(/one research station/)
  renderInApp(Summary, { result: r, spec: alfalfa as CropSpec, checked: r.results, noneChecked: false })
  expect(
    screen.getByText(/Caution: Nearly all of these trials are from one research station/),
  ).toBeInTheDocument()
})

it('has no crop caution where the API gives none', () => {
  expect(result.source.caution).toBeNull()
  renderInApp(Summary, { result, spec, checked: result.results, noneChecked: false })
  expect(screen.queryByText(/one research station/)).not.toBeInTheDocument()
})

it('asks for a selection when nothing is checked', () => {
  renderInApp(Summary, { result, spec, checked: [], noneChecked: true })
  expect(screen.getByText('No programs checked.')).toBeInTheDocument()
})

it('says so when every checked program is left out by a blank cost', () => {
  renderInApp(Summary, { result, spec, checked: [], noneChecked: false })
  expect(screen.getByText('Every checked program is left out.')).toBeInTheDocument()
})
