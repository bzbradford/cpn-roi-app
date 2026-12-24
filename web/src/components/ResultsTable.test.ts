// Component tests document the general behaviour; extend them once the design settles (Q4)
import { screen, within } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import { renderInApp } from '../test/render'
import type { RoiResponse } from '@/lib/api/client'
import { arrange } from '@/lib/compare'

import ResultsTable from './ResultsTable.svelte'

const result = roi as RoiResponse

it('lists the selected programs first and the others under "Not selected"', () => {
  const top = result.results[0]!
  const { rows, muted, headings } = arrange(result.results, { [top.program_id]: false })
  renderInApp(ResultsTable, { result, rows, muted, headings })
  const table = screen.getByRole('table')
  const headers = within(table)
    .getAllByRole('rowheader')
    .map((h) => h.textContent?.trim())
  expect(headers[0]).toBe(headings.get(rows[0]!.program_id)!.text)
  expect(headers[1]).toContain(result.results[1]!.program)
  expect(headers.at(-1)).toContain(top.program)
  expect(headers.at(-1)).toContain('(not selected)')
  expect(within(table).getByRole('rowheader', { name: 'Not selected' })).toBeInTheDocument()
  expect(within(table).getByRole('columnheader', { name: /Chance to break even/ })).toBeInTheDocument()
})
