/**
 * A note's content (`Tip`): plain text, or lines, each a paragraph with an optional bold label
 * ("**Source:** 2024–25 U.S. fungicide cost summary"). Rendered with markup, never as HTML; the same note
 * flattened to one string for a screen-reader description ("Source: …. Programs: …").
 */

/** One line of a note: its label shown bold, then its text */
export interface TipLine {
  label?: string
  text: string
}

/** A note: a string (a line per "\n") or its lines */
export type TipText = string | readonly TipLine[]

/** A note's lines: a string's lines (unlabelled), or the lines as given; empty lines dropped */
export function tipLines(note: TipText): TipLine[] {
  const lines = typeof note === 'string' ? note.split('\n').map((text) => ({ text })) : [...note]
  return lines.filter((l) => l.text.trim() !== '')
}

/** A line as one sentence: "Source: …." (a period added when it ends without punctuation) */
function sentence({ label, text }: TipLine): string {
  const body = text.trim()
  const ended = /[.!?:…]$/.test(body) ? body : `${body}.`
  return label ? `${label}: ${ended}` : ended
}

/** A note as one string, for a screen-reader description: "Source: …. Programs: …." */
export function flattenTip(note: TipText): string {
  return tipLines(note).map(sentence).join(' ')
}
