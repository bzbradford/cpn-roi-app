// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { fireEvent, screen } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import { renderInApp } from '../test/render'
import type { CropSpec } from '@/lib/catalog'
import { CropState } from '@/lib/crop-state.svelte'

import PressureField from './PressureField.svelte'

const spec = corn as CropSpec

it('offers the pressure classes and a custom value, starting at the default class', async () => {
  const crop = new CropState(spec)
  renderInApp(PressureField, { crop, id: 'corn-severity' })
  const group = screen.getByRole('radiogroup', { name: 'Disease pressure' })
  expect(group).toBeInTheDocument()
  expect(screen.getByRole('radio', { name: /^Moderate 5–20%/ })).toHaveAttribute('aria-checked', 'true')
  expect(screen.queryByRole('textbox')).toBeNull()

  await fireEvent.click(screen.getByRole('radio', { name: /^High 20% or more/ }))
  expect(crop.pressureClass).toBe('high')
  expect(crop.request?.pressure_class).toBe('high')

  await fireEvent.click(screen.getByRole('radio', { name: /^Custom value/ }))
  expect(crop.pressureClass).toBeNull()
  const box = screen.getByRole('textbox', { name: /Disease severity/ })
  expect(box).toHaveValue('37.2')
  await fireEvent.input(box, { target: { value: '3' } })
  expect(crop.request?.inputs.severity).toBe(3)
})
