import { describe, expect, it } from 'vitest'

import { flattenTip, tipLines } from './tip'

describe('tip notes', () => {
  it('reads a string as unlabelled lines', () => {
    expect(tipLines('One.\nTwo.')).toEqual([{ text: 'One.' }, { text: 'Two.' }])
    expect(tipLines('')).toEqual([])
  })

  it('flattens labelled lines for a screen reader, one sentence each', () => {
    const note = [
      { label: 'Source', text: 'a survey: 9 quotes, $1.00–$2.00 per acre' },
      { label: 'Programs', text: 'A @ R3, @ R5.' },
      { text: 'A note' },
    ]
    expect(flattenTip(note)).toBe(
      'Source: a survey: 9 quotes, $1.00–$2.00 per acre. Programs: A @ R3, @ R5. A note.',
    )
    expect(flattenTip('One.\nTwo')).toBe('One. Two.')
  })
})
