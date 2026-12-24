// Component tests document the general behaviour; extend them once the design settles (Q4)
import { fireEvent, screen, waitFor } from '@testing-library/svelte'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import corn from '../test/fixtures/corn-spec.json'
import foliar from '../test/fixtures/soybean-foliar-spec.json'
import { fakeFetch } from '../test/fetch'
import { renderInApp, stubResizeObserver } from '../test/render'
import type { CropSpec } from '@/lib/catalog'
import { resetSharedFields } from '@/lib/crop-state.svelte'
import { resetPanelTabs } from '@/lib/panel-tabs.svelte'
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
afterEach(() => {
  vi.unstubAllGlobals()
  resetPanelTabs()
  resetSharedFields()
})

it('asks the calculator and shows the answer above the result views', async () => {
  renderInApp(CropPanel, { spec })
  const headline = summarize(roi as RoiResponse)!.headline
  await waitFor(() => expect(screen.getByText(headline)).toBeInTheDocument())
  expect(fetch.calls[0]?.url).toMatch(/\/v1\/roi\/corn$/)
  for (const name of ['Compare programs', 'Cost vs. benefit', 'What if…', 'Table'])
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
  await waitFor(() => expect(screen.getByRole('tab', { name: 'Your field' })).toHaveFocus())
})

it('keeps the inputs in two tabs, and resets the costs from theirs', async () => {
  renderInApp(CropPanel, { spec })
  const field = screen.getByRole('tab', { name: 'Your field' })
  const costs = screen.getByRole('tab', { name: 'Program costs' })
  expect(field).toHaveAttribute('aria-selected', 'true')
  expect(screen.getByRole('tabpanel', { name: 'Your field' })).toBeVisible()
  await fireEvent.click(costs)
  expect(costs).toHaveAttribute('aria-selected', 'true')
  const first = spec.products.find((p) => p.id === 'delaro-complete')!
  const box = screen.getByRole('textbox', { name: first.name })
  await fireEvent.input(box, { target: { value: '99' } })
  // the field tab's reset doesn't show for a price change; the cost tab's does
  expect(screen.queryByRole('button', { name: 'Reset your field to the defaults' })).toBeNull()
  await fireEvent.click(
    screen.getByRole('button', { name: 'Reset prices and costs to the defaults, on every crop tab' }),
  )
  expect(screen.getByRole('textbox', { name: first.name })).toHaveValue(
    first.default_application_cost!.toFixed(2),
  )
  await waitFor(() => expect(costs).toHaveFocus())
})

it('marks the cost tab when a cost on it needs fixing, so it can’t hide', async () => {
  renderInApp(CropPanel, { spec })
  expect(screen.getByRole('tab', { name: 'Program costs' })).toBeInTheDocument() // no marker
  await fireEvent.click(screen.getByRole('tab', { name: 'Program costs' }))
  await fireEvent.input(screen.getByRole('textbox', { name: spec.products[0]!.name }), {
    target: { value: '-1' },
  })
  await fireEvent.click(screen.getByRole('tab', { name: 'Your field' }))
  expect(screen.getByRole('tab', { name: 'Program costs (1 to fix)' })).toBeInTheDocument()
})

it('marks the cost tab when products have no default price', () => {
  const soy = foliar as CropSpec // white mold prices every product since D41's retailer quotes
  const n = soy.products.filter((p) => p.default_price === null).length
  renderInApp(CropPanel, { spec: soy })
  expect(screen.getByRole('tab', { name: `Program costs (${n} need a price)` })).toBeInTheDocument()
})

it('asks the user to fix an unusable input instead of calculating', async () => {
  renderInApp(CropPanel, { spec })
  await waitFor(() => expect(fetch.calls).toHaveLength(1))
  await fireEvent.input(screen.getByRole('textbox', { name: /^Yield/ }), { target: { value: '' } })
  expect(screen.getByText('Fix the highlighted inputs to update the results.')).toBeInTheDocument()
  expect(screen.getByText('Enter a yield')).toBeInTheDocument()
})

it('keeps the inputs tab and the results view when the crop changes', async () => {
  const first = renderInApp(CropPanel, { spec })
  await fireEvent.click(screen.getByRole('tab', { name: 'Program costs' }))
  await fireEvent.click(await screen.findByRole('tab', { name: 'Table' }))
  first.unmount()
  // a new panel (another crop's, or this one's again) opens on the same tabs
  renderInApp(CropPanel, { spec })
  expect(screen.getByRole('tab', { name: /^Program costs/ })).toHaveAttribute('aria-selected', 'true')
  expect(await screen.findByRole('tab', { name: 'Table' })).toHaveAttribute('aria-selected', 'true')
})
