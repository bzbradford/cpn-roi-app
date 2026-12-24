import { screen } from '@testing-library/svelte'
import { expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import { renderInApp } from '../test/render'
import type { RoiResponse } from '@/lib/api/client'
import { summarize } from '@/lib/summary'

import AnswerNotes from './AnswerNotes.svelte'

const result = roi as RoiResponse

it('says how sure the answer is, and that the programs expected to pay are options', () => {
  renderInApp(AnswerNotes, { result, selected: result.results })
  const s = summarize(result)!
  expect(screen.getByText(s.certainty)).toBeInTheDocument()
  expect(screen.getByText(s.options!)).toBeInTheDocument()
})

it('says nothing when no program is selected', () => {
  renderInApp(AnswerNotes, { result, selected: [] })
  expect(screen.queryByText(/interval/)).toBeNull()
})
