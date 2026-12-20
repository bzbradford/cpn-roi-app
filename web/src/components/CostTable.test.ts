// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { fireEvent, screen } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import foliar from '../test/fixtures/soybean-foliar-spec.json'
import { renderInApp } from '../test/render'
import type { CropSpec } from '@/lib/catalog'
import { CropState } from '@/lib/crop-state.svelte'
import { productNote } from '@/lib/products'
import { flattenTip } from '@/lib/tip'

import CostTable from './CostTable.svelte'

const spec = corn as CropSpec

it('lists one row per product of the crop, branded A–Z then generics', () => {
  const crop = new CropState(foliar as CropSpec)
  renderInApp(CostTable, { crop })
  const boxes = crop.prices.products.map((p) => screen.getByRole('textbox', { name: p.name }))
  expect(boxes).toHaveLength((foliar as CropSpec).products.length)
  expect(crop.prices.products.at(-1)!.generic).not.toBeNull()
})

it('checks and unchecks products, with a mixed select-all box', async () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const all = screen.getByRole('checkbox', { name: /Check all products/ }) as HTMLInputElement
  expect(all.checked).toBe(true)
  const first = crop.prices.products[0]!
  await fireEvent.click(screen.getByRole('checkbox', { name: `Check ${first.name}` }))
  expect(crop.prices.store.isChecked(first.id)).toBe(false)
  for (const id of first.programs) expect(crop.selected[id]).toBe(false)
  expect(all.indeterminate).toBe(true)
  const n = spec.products.length
  expect(screen.getByText(`${n - 1} of ${n} products checked · default prices`)).toBeInTheDocument()
  await fireEvent.click(all)
  expect(crop.prices.selection).toBe('all')
})

it('shows prices per application by default, and per unit by the switch', async () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const delaro = crop.prices.products.find((p) => p.id === 'delaro-complete')!
  const box = () => screen.getByRole('textbox', { name: delaro.name })
  expect(box()).toHaveValue('23.44')
  await fireEvent.click(screen.getByRole('radio', { name: 'per unit' }))
  expect(box()).toHaveValue('2.93')
  await fireEvent.input(box(), { target: { value: '3' } })
  expect(crop.prices.store.priceOf(delaro)).toBe(3)
  await fireEvent.click(screen.getByRole('radio', { name: 'per application' }))
  expect(box()).toHaveValue('24.00')
})

it('takes a typed price, flags a bad one, and leaves its programs out when cleared', async () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const first = crop.prices.products[0]!
  const box = screen.getByRole('textbox', { name: first.name })
  await fireEvent.input(box, { target: { value: '-3' } })
  expect(box).toHaveAttribute('aria-invalid', 'true')
  expect(box).toHaveAccessibleDescription(expect.stringMatching(/^Can’t be negative/))
  expect(crop.valid).toBe(false) // the results dim instead of quietly using the last price
  await fireEvent.input(box, { target: { value: '' } })
  expect(crop.prices.store.priceOf(first)).toBeNull()
  for (const id of first.programs) expect(crop.costs[id]).toBeNull()
  expect(box).toHaveAccessibleDescription(expect.stringMatching(/^Enter a price/))
  expect(screen.getByText(/1 needs a price/)).toBeInTheDocument()
})

it('says a product has no default price until one is entered, and counts it, checked or not', async () => {
  const soy = foliar as CropSpec // white mold prices every product since D41's retailer quotes
  const crop = new CropState(soy)
  renderInApp(CostTable, { crop })
  const none = crop.prices.products.filter((p) => p.default_price === null)
  const n = none.length
  expect(screen.getAllByText('No default price')).toHaveLength(n)
  await fireEvent.click(screen.getByRole('checkbox', { name: `Check ${none[0]!.name}` }))
  expect(screen.getByText(new RegExp(`${n} need${n === 1 ? 's' : ''} a price`))).toBeInTheDocument()
  await fireEvent.input(screen.getByRole('textbox', { name: none[0]!.name }), {
    target: { value: '5' },
  })
  expect(screen.queryAllByText('No default price')).toHaveLength(n - 1)
  expect(crop.costIssues.needCost).toBe(n - 1)
})

it('reads a product’s note (its default, the programs using it) with its price box', () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const delaro = crop.prices.products.find((p) => p.id === 'delaro-complete')!
  const box = screen.getByRole('textbox', { name: delaro.name })
  const note = flattenTip(productNote(delaro, spec.programs, crop.prices.store.view))
  expect(note).toMatch(/Programs: Delaro Complete/)
  expect(box).toHaveAccessibleDescription(note)
})

it('moves the default prices by the adjustment slider', async () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const slider = screen.getByRole('slider', { name: /Default prices/ })
  await fireEvent.input(slider, { target: { value: '10' } })
  expect(crop.prices.store.change).toBe(10)
  expect(slider).toHaveAttribute('aria-valuetext', 'Default prices +10%')
  const delaro = crop.prices.products.find((p) => p.id === 'delaro-complete')!
  expect(screen.getByRole('textbox', { name: delaro.name })).toHaveValue('25.78')
})

it('puts the application cost beside its label, and an unusable entry holds the results', async () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const box = screen.getByRole('textbox', { name: 'Application cost' })
  expect(box).toHaveValue('10.00')
  await fireEvent.input(box, { target: { value: 'x' } })
  expect(box).toHaveAccessibleDescription('Not a number')
  expect(crop.values['application_cost']).toBeNull() // not the last usable cost, quietly
  expect(crop.valid).toBe(false)
  await fireEvent.input(box, { target: { value: '12.5' } })
  expect(crop.values['application_cost']).toBe(12.5)
  expect(box).not.toHaveAccessibleDescription()
})
