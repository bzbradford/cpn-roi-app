import { expect, it } from 'vitest'

import { showsToolbar } from './tools-site'

it('shows the toolbar on the tools site and in development only', () => {
  expect(showsToolbar('/roi/')).toBe(true)
  expect(showsToolbar('/')).toBe(false)
  expect(showsToolbar('/roi-old/')).toBe(false)
  expect(showsToolbar('/', true)).toBe(true)
})
