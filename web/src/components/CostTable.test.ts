// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { fireEvent, screen } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import soybean from '../test/fixtures/soybean-spec.json'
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

it('takes a typed cost, flags a bad one, and leaves a program out when cleared', async () => {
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
})

it('puts each program’s name and its rate on rows of their own, above its cost box and total', () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const long = spec.programs.find((p) => p.name.includes(' fb '))!
  const label = screen.getByText(long.name, { selector: 'label' })
  const nameCell = label.closest('th')!
  expect(nameCell).toHaveAttribute('colspan', '3') // the full width beside the checkbox
  const box = screen.getByRole('textbox', { name: long.name })
  expect(nameCell.closest('tr')!.contains(box)).toBe(false)
  expect(nameCell.closest('tbody')!.contains(box)).toBe(true)
  const rows = nameCell.closest('tbody')!.querySelectorAll('tr')
  expect(rows).toHaveLength(3)
  expect(rows[1]!.textContent).toContain(long.rate) // the rate's row holds no box
  expect(rows[1]!.querySelector('input')).toBeNull()
  expect(rows[2]!.contains(box)).toBe(true)
})

it('ties the no-default-cost note to its cost box', () => {
  const crop = new CropState(soybean as CropSpec)
  renderInApp(CostTable, { crop })
  const none = (soybean as CropSpec).programs.find((p) => p.default_cost === null)!
  const box = screen.getByRole('textbox', { name: none.name })
  expect(box).toHaveAccessibleDescription('No default cost: enter yours')
})
