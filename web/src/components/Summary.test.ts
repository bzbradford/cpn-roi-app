// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { screen } from '@testing-library/svelte'
import { expect, it } from 'vitest'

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
  const severity = spec.inputs.severity!.default
  expect(screen.getByText(`180 bu/acre · $5.00/bu · disease severity ${severity}%`)).toBeInTheDocument()
  expect(screen.getByText(formatSignedDollars(s.best.net_benefit))).toBeInTheDocument()
})

it('asks for a selection when nothing is checked', () => {
  renderInApp(Summary, { result, spec, checked: [], noneChecked: true })
  expect(screen.getByText('No programs checked.')).toBeInTheDocument()
})

it('says so when every checked program is left out by a blank cost', () => {
  renderInApp(Summary, { result, spec, checked: [], noneChecked: false })
  expect(screen.getByText('Every checked program is left out.')).toBeInTheDocument()
})
