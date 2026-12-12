// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { fireEvent, screen } from '@testing-library/svelte'
import { describe, expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import { renderInApp } from '../test/render'
import type { CropSpec } from '@/lib/catalog'
import { presetLabel } from '@/lib/inputs'

import NumberField from './NumberField.svelte'

const spec = corn as CropSpec
const severity = spec.inputs.severity!
const props = (value: number) => ({ id: 'corn-severity', input: severity, value, error: null })
// the presets are the pressure classes' representative severities (the API's crop spec)
const [presetName, presetValue] = Object.entries(severity.presets!)[1]!

describe('NumberField with presets', () => {
  it('shows the presets and hides the box while a preset is chosen', () => {
    renderInApp(NumberField, props(presetValue))
    const preset = presetLabel(presetName, presetValue, severity.unit)
    expect(screen.getByRole('radio', { name: preset })).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByRole('radio', { name: 'Custom' })).toHaveAttribute('aria-checked', 'false')
    // the box stays in the page (its label points at it), hidden
    expect(screen.getByRole('textbox').parentElement).toHaveClass('hidden')
  })

  it('opens the box at the current value when Custom is picked', async () => {
    renderInApp(NumberField, props(5))
    await fireEvent.click(screen.getByRole('radio', { name: 'Custom' }))
    const box = screen.getByRole('textbox')
    expect(box.parentElement).not.toHaveClass('hidden')
    expect(box).toHaveValue('5')
  })

  it('starts on Custom for a value that matches no preset', () => {
    renderInApp(NumberField, props(12))
    expect(screen.getByRole('radio', { name: 'Custom' })).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByRole('textbox')).toHaveValue('12')
  })
})

it('shows a plain box and slider for an input without presets', () => {
  renderInApp(NumberField, { id: 'corn-yield', input: spec.inputs.yield!, value: 180, error: 'Too high' })
  const box = screen.getByRole('textbox', { name: /Yield/ })
  expect(box).toHaveValue('180')
  expect(box).toHaveAccessibleDescription('Too high')
  expect(screen.queryByRole('radio')).toBeNull()
})
