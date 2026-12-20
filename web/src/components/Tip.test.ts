import { screen } from '@testing-library/svelte'
import { createRawSnippet } from 'svelte'
import { expect, it } from 'vitest'

import { renderInApp } from '../test/render'

import Tip from './Tip.svelte'

const children = createRawSnippet(() => ({ render: () => '<span>Breakeven cost</span>' }))

it('underlines its text, a tab stop unless told otherwise', () => {
  renderInApp(Tip, { text: 'The cost at which…', children })
  const trigger = screen.getByText('Breakeven cost').parentElement!
  expect(trigger).toHaveClass('decoration-dotted')
  expect(trigger).toHaveAttribute('tabindex', '0')
})

it('leaves the tab order alone when not focusable', () => {
  renderInApp(Tip, { text: 'The cost at which…', focusable: false, children })
  expect(screen.getByText('Breakeven cost').parentElement).toHaveAttribute('tabindex', '-1')
})
