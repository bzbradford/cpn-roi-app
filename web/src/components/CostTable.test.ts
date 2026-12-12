// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { fireEvent, screen } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import { renderInApp } from '../test/render'
import type { CropSpec } from '@/lib/catalog'
import { CropState } from '@/lib/crop-state.svelte'

import CostTable from './CostTable.svelte'

const spec = corn as CropSpec

it('checks and unchecks programs, with a mixed select-all box', async () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const all = screen.getByRole('checkbox', { name: /Check all programs/ }) as HTMLInputElement
  expect(all.checked).toBe(true)
  const first = spec.programs[0]!
  await fireEvent.click(screen.getByRole('checkbox', { name: `Check ${first.name}` }))
  expect(crop.selected[first.id]).toBe(false)
  expect(all.indeterminate).toBe(true)
  expect(
    screen.getByText(
      `${spec.programs.length - 1} of ${spec.programs.length} programs checked · default costs`,
    ),
  ).toBeInTheDocument()
  await fireEvent.click(all)
  expect(crop.selection).toBe('all')
})

it('takes a typed cost, flags a bad one, and resets', async () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const first = spec.programs[0]!
  const name = new RegExp(first.name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const box = screen.getByRole('textbox', { name })
  await fireEvent.input(box, { target: { value: '12.5' } })
  expect(crop.costs[first.id]).toBe(12.5)
  await fireEvent.input(box, { target: { value: '-3' } })
  expect(box).toHaveAttribute('aria-invalid', 'true')
  expect(box).toHaveAccessibleDescription('Cost can’t be negative')
  expect(crop.valid).toBe(false) // the results dim instead of quietly using the last cost
  await fireEvent.input(box, { target: { value: '' } })
  expect(crop.costs[first.id]).toBeNull() // a blank cost leaves the program out
  await fireEvent.click(screen.getByRole('button', { name: 'Reset costs' }))
  expect(crop.costs[first.id]).toBe(first.default_cost)
})
