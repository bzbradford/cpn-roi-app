/**
 * Embedding in another site's page (the CPN website shows the calculator in a cross-origin iframe).
 *
 * Embedded, the app drops its own CPN header (the host page has one) and tells the parent page its height
 * whenever it changes, so the host can size the iframe to fit without a scrollbar:
 *
 *   window.addEventListener('message', (e) => {
 *     if (e.source === iframe.contentWindow && e.data?.type === 'cpn-roi:resize')
 *       iframe.style.height = `${e.data.height}px`
 *   })
 *
 * `?embed=1` forces embed mode and `?embed=0` turns it off; otherwise it's on inside any iframe.
 */
export const RESIZE_MESSAGE = 'cpn-roi:resize'

export function isEmbedded(search: string, framed: boolean): boolean {
  const flag = new URLSearchParams(search).get('embed')
  if (flag === '0' || flag === 'false') return false
  if (flag !== null) return true
  return framed
}

export function isFramed(win: Window = window): boolean {
  try {
    return win.self !== win.top
  } catch {
    return true // a cross-origin parent can't be compared: we're framed
  }
}

/** Posts the document's height to the parent on every change; returns a function that stops it */
export function postHeightToParent(
  element: Element = document.documentElement,
  parent: Pick<Window, 'postMessage'> = window.parent,
): () => void {
  let last = 0
  const send = () => {
    const height = Math.ceil(element.getBoundingClientRect().height)
    if (height === last) return
    last = height
    // The height is all that's sent, so any origin may have it
    parent.postMessage({ type: RESIZE_MESSAGE, height }, '*')
  }
  const observer = new ResizeObserver(send)
  observer.observe(element)
  send()
  return () => observer.disconnect()
}
