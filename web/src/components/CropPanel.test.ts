// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { fireEvent, screen, waitFor } from '@testing-library/svelte'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import corn from '../test/fixtures/corn-spec.json'
import { fakeFetch } from '../test/fetch'
import { renderInApp, stubResizeObserver } from '../test/render'
import type { CropSpec } from '@/lib/catalog'
import { summarize } from '@/lib/summary'
import type { RoiResponse } from '@/lib/api/client'

import CropPanel from './CropPanel.svelte'

const spec = corn as CropSpec
let fetch: ReturnType<typeof fakeFetch>

beforeEach(() => {
  stubResizeObserver()
  fetch = fakeFetch(() => [200, roi])
  vi.stubGlobal('fetch', fetch)
})
afterEach(() => vi.unstubAllGlobals())

it('asks the calculator and shows the answer above the result views', async () => {
  renderInApp(CropPanel, { spec })
  const headline = summarize(roi as RoiResponse)!.headline
  await waitFor(() => expect(screen.getByText(headline)).toBeInTheDocument())
  expect(fetch.calls[0]?.url).toMatch(/\/v1\/roi\/corn$/)
  for (const name of ['Ranking', 'Cost vs. benefit', 'What if…', 'Table'])
    expect(screen.getByRole('tab', { name })).toBeInTheDocument()
})

it('offers a reset once a field input changes, and resets only the field', async () => {
  renderInApp(CropPanel, { spec })
  const reset = () => screen.queryByRole('button', { name: 'Reset your field to the defaults' })
  expect(reset()).toBeNull()
  const yieldBox = screen.getByRole('textbox', { name: /^Yield/ })
  await fireEvent.input(yieldBox, { target: { value: '210' } })
  expect(reset()).not.toBeNull()
  await fireEvent.click(reset()!)
  expect(screen.getByRole('textbox', { name: /^Yield/ })).toHaveValue('180')
  expect(reset()).toBeNull()
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Your field' })).toHaveFocus())
})

it('asks the user to fix an unusable input instead of calculating', async () => {
  renderInApp(CropPanel, { spec })
  await waitFor(() => expect(fetch.calls).toHaveLength(1))
  await fireEvent.input(screen.getByRole('textbox', { name: /^Yield/ }), { target: { value: '' } })
  expect(screen.getByText('Fix the highlighted inputs to update the results.')).toBeInTheDocument()
  expect(screen.getByText('Enter a yield')).toBeInTheDocument()
})
