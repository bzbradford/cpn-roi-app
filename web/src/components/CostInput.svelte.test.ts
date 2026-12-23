import { fireEvent, render, screen } from '@testing-library/svelte'
import { flushSync } from 'svelte'
import { describe, expect, it } from 'vitest'

import CostInput from './CostInput.svelte'

// A stand-in for the bound props: the component writes value and error back through these
function setup(props: {
  value: number | null
  placeholder?: string
  fill?: string
  describedby?: string
  decimals?: number
}) {
  const bound = $state({ value: props.value, error: null as string | null })
  render(CostInput, {
    props: {
      id: 'cost',
      get value() {
        return bound.value
      },
      set value(v) {
        bound.value = v ?? null
      },
      get error() {
        return bound.error
      },
      set error(e) {
        bound.error = e ?? null
      },
      placeholder: props.placeholder,
      fill: props.fill,
      describedby: props.describedby,
      decimals: props.decimals,
    },
  })
  return { box: screen.getByRole('textbox') as HTMLInputElement, bound }
}

describe('CostInput', () => {
  it('shows a cost to the cent, with a dollar sign', () => {
    const { box } = setup({ value: 12.5 })
    expect(box.value).toBe('12.50')
    expect(screen.getByText('$')).toHaveAttribute('aria-hidden', 'true')
  })

  it('keeps the typed text while typing, rounds the value to the cent, and shows it to the cent on leaving', async () => {
    const { box, bound } = setup({ value: 10 })
    await fireEvent.input(box, { target: { value: '12.345' } })
    expect(box.value).toBe('12.345')
    expect(bound.value).toBe(12.35)
    await fireEvent.blur(box)
    expect(box.value).toBe('12.35')
    await fireEvent.input(box, { target: { value: '8.' } })
    expect(bound.value).toBe(8)
    expect(box.value).toBe('8.')
    await fireEvent.blur(box)
    expect(box.value).toBe('8.00')
  })

  it('with more decimals (a price per unit), keeps and shows up to that many places, at least the cent', async () => {
    const { box, bound } = setup({ value: 0.3375, decimals: 4 })
    expect(box.value).toBe('0.3375')
    await fireEvent.input(box, { target: { value: '1.73065' } })
    expect(bound.value).toBe(1.7307)
    await fireEvent.blur(box)
    expect(box.value).toBe('1.7307')
    await fireEvent.input(box, { target: { value: '2.9' } })
    await fireEvent.blur(box)
    expect(box.value).toBe('2.90')
  })

  it('takes a typed dollar sign', async () => {
    const { box, bound } = setup({ value: null })
    await fireEvent.input(box, { target: { value: '$7' } })
    expect(bound.value).toBe(7)
  })

  it('flags an unusable entry, keeps it in the box and the last usable cost in value', async () => {
    const { box, bound } = setup({ value: 10, describedby: 'cost-error' })
    await fireEvent.input(box, { target: { value: '-3' } })
    expect(bound.error).toBe('Can’t be negative')
    expect(bound.value).toBe(10)
    expect(box).toHaveAttribute('aria-invalid', 'true')
    expect(box).toHaveAttribute('aria-describedby', 'cost-error')
    await fireEvent.blur(box)
    expect(box.value).toBe('-3') // not snapped back
    await fireEvent.input(box, { target: { value: '4' } })
    expect(bound.error).toBeNull()
    expect(box).toHaveAttribute('aria-invalid', 'false')
  })

  it('clears to null, with the placeholder and the fill while empty', async () => {
    const { box, bound } = setup({ value: 10, placeholder: 'Cost', fill: 'bg-loss' })
    expect(box).not.toHaveClass('bg-loss')
    await fireEvent.input(box, { target: { value: '' } })
    expect(bound.value).toBeNull()
    expect(box).toHaveAttribute('placeholder', 'Cost')
    expect(box).toHaveClass('bg-loss')
  })

  it('defaults to a $/acre placeholder and a yellow fill', () => {
    const { box } = setup({ value: null })
    expect(box).toHaveAttribute('placeholder', '$/acre')
    expect(box).toHaveClass('bg-yellow/20')
  })

  it('follows a value set from outside (a reset)', async () => {
    const { box, bound } = setup({ value: 10 })
    await fireEvent.input(box, { target: { value: 'x' } })
    expect(bound.error).toBe('Not a number')
    bound.value = 23.44
    flushSync()
    expect(box.value).toBe('23.44')
    expect(bound.error).toBeNull()
  })

  it('drops unusable text when its error is cleared from outside, though the value never moved', async () => {
    const { box, bound } = setup({ value: 7.2 })
    await fireEvent.input(box, { target: { value: 'abc' } })
    expect(box.value).toBe('abc')
    expect(bound.error).toBe('Not a number')
    expect(bound.value).toBe(7.2)
    bound.error = null // a reset that leaves the value at the default it already had
    flushSync()
    expect(box.value).toBe('7.20')
  })

  it('keeps the text being typed when an unusable entry clears the value', async () => {
    const { box, bound } = setup({ value: 10 })
    await fireEvent.input(box, { target: { value: 'abc' } })
    bound.value = null // as the application cost does
    flushSync()
    expect(box.value).toBe('abc')
  })
})
