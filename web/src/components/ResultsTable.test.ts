// Component tests document the general behaviour; extend them once the design settles (PLAN.md)
import { screen, within } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import { renderInApp } from '../test/render'
import type { RoiResponse } from '@/lib/api/client'
import { arrange } from '@/lib/compare'

import ResultsTable from './ResultsTable.svelte'

const result = roi as RoiResponse

it('lists checked programs first and the unchecked ones under "Not checked"', () => {
  const top = result.results[0]!
  const { rows, muted } = arrange(result.results, { [top.program_id]: false })
  renderInApp(ResultsTable, { result, rows, muted })
  const table = screen.getByRole('table')
  const headers = within(table)
    .getAllByRole('rowheader')
    .map((h) => h.textContent?.trim())
  expect(headers[0]).toContain(result.results[1]!.program)
  expect(headers.at(-1)).toContain(top.program)
  expect(headers.at(-1)).toContain('(not checked)')
  expect(within(table).getByRole('columnheader', { name: /Chance to break even/ })).toBeInTheDocument()
})
