import { describe, expect, it } from 'vitest'

import { activeIndex, headingId, outline } from './outline'

describe('headingId', () => {
  it('makes a readable id from the heading', () => {
    expect(headingId('How were products selected?')).toBe('how-were-products-selected')
    expect(headingId('Soybean (white mold) — café')).toBe('soybean-white-mold-cafe')
  })

  it('keeps ids unique', () => {
    expect(headingId('Methods', new Set(['methods', 'methods-2']))).toBe('methods-3')
  })

  it('never returns an empty id', () => {
    expect(headingId('…')).toBe('section')
  })
})

describe('outline', () => {
  it('keeps given ids and fills in the rest without clashes', () => {
    expect(
      outline([
        { id: 'methods', text: 'About', level: 2 },
        { id: '', text: 'Methods', level: 2 },
        { id: '', text: 'How?', level: 3 },
      ]).map((h) => h.id),
    ).toEqual(['methods', 'methods-2', 'how'])
  })
})

describe('activeIndex', () => {
  it('picks the last heading scrolled past the offset', () => {
    expect(activeIndex([-400, -20, 90, 600], { offset: 96 })).toBe(2)
    expect(activeIndex([-400, -20, 300, 600], { offset: 96 })).toBe(1)
  })

  it('starts on the first heading', () => {
    expect(activeIndex([200, 600])).toBe(0)
  })

  it('reaches the last headings at the bottom of the page', () => {
    expect(activeIndex([-400, 300, 600], { atBottom: true, viewport: 800 })).toBe(2)
    expect(activeIndex([-400, 300, 900], { atBottom: true, viewport: 800 })).toBe(1)
  })

  it('has nothing to pick without headings', () => {
    expect(activeIndex([])).toBe(-1)
  })
})
