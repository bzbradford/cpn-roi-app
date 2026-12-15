/** The About page's floating outline: heading ids and which section is being read. */

export type OutlineItem = { id: string; text: string; level: number }

/** An id for a heading's text: lower case, letters and digits joined by hyphens, unique among `taken` */
export function headingId(text: string, taken: ReadonlySet<string> = new Set()): string {
  const base =
    text
      .normalize('NFKD')
      .replace(/[̀-ͯ]/g, '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '') || 'section'
  let id = base
  for (let n = 2; taken.has(id); n++) id = `${base}-${n}`
  return id
}

/** The outline of a page's headings, in document order; a heading without an id gets one from its text */
export function outline(headings: readonly OutlineItem[]): OutlineItem[] {
  const taken = new Set(headings.map((h) => h.id).filter(Boolean))
  return headings.map((h) => {
    const id = h.id || headingId(h.text, taken)
    taken.add(id)
    return { ...h, id }
  })
}

/**
 * The heading being read: the last one whose top has scrolled to within `offset` px of the viewport's top
 * (the first heading if none has yet). At the bottom of the page, the last heading whose top is on screen,
 * so a short final section can still be reached. `tops` are viewport-relative, in document order.
 */
export function activeIndex(
  tops: readonly number[],
  { offset = 96, atBottom = false, viewport = Infinity } = {},
): number {
  if (tops.length === 0) return -1
  let active = 0
  tops.forEach((top, i) => {
    if (top <= offset || (atBottom && top < viewport)) active = i
  })
  return active
}
