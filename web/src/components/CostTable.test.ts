// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { fireEvent, screen } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import soybean from '../test/fixtures/soybean-spec.json'
import { renderInApp } from '../test/render'
import type { CropSpec } from '@/lib/catalog'
import { CropState } from '@/lib/crop-state.svelte'
import { programNote } from '@/lib/flags'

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
  expect(box).toHaveAccessibleDescription(expect.stringMatching(/^Cost can’t be negative/))
  expect(crop.valid).toBe(false) // the results dim instead of quietly using the last cost
  await fireEvent.input(box, { target: { value: '' } })
  expect(crop.costs[first.id]).toBeNull() // a blank cost leaves the program out
  expect(box).toHaveAttribute('placeholder', '$/acre')
  expect(box).toHaveAccessibleDescription(expect.stringMatching(/^Enter a cost/))
  expect(screen.getByText(/1 needs a cost/)).toBeInTheDocument()
})

it('says a program has no default cost until one is entered, and counts it, checked or not', async () => {
  const soy = soybean as CropSpec
  const crop = new CropState(soy)
  renderInApp(CostTable, { crop })
  const none = soy.programs.filter((p) => p.default_cost === null)
  const n = none.length
  expect(screen.getAllByText('No default cost')).toHaveLength(n)
  await fireEvent.click(screen.getByRole('checkbox', { name: `Check ${none[0]!.name}` }))
  expect(screen.getByText(new RegExp(`${n} need${n === 1 ? 's' : ''} a cost`))).toBeInTheDocument()
  await fireEvent.input(screen.getByRole('textbox', { name: none[0]!.name }), { target: { value: '5' } })
  expect(screen.queryAllByText('No default cost')).toHaveLength(n - 1)
  expect(crop.costIssues.needCost).toBe(n - 1)
})

it('puts each program’s name beside its cost box, its rate on the row below', () => {
  const crop = new CropState(spec)
  renderInApp(CostTable, { crop })
  const long = spec.programs.find((p) => p.name.includes(' fb '))!
  const label = screen.getByText(long.name).closest('label')!
  const box = screen.getByRole('textbox', { name: long.name })
  expect(label.closest('tr')!.contains(box)).toBe(true)
  const rows = label.closest('tbody')!.querySelectorAll('tr')
  expect(rows).toHaveLength(2)
  expect(rows[1]!.textContent).toContain(long.rate)
  expect(rows[1]!.querySelector('input')).toBeNull()
})

it('reads a program’s cost note with its cost box, not behind an info button', () => {
  const crop = new CropState(soybean as CropSpec)
  renderInApp(CostTable, { crop })
  const none = (soybean as CropSpec).programs.find((p) => p.default_cost === null)!
  const box = screen.getByRole('textbox', { name: none.name })
  expect(box).toHaveAccessibleDescription(programNote(none, soybean as CropSpec)) // it says there is no default cost
  expect(screen.queryByRole('button', { name: `About ${none.name}’s cost` })).toBeNull()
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
