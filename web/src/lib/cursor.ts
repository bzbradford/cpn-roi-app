/**
 * The pointer's last position as a zero-size box: an anchor (Floating UI's virtual element) for tooltips
 * that follow the pointer instead of sitting over what's next to their trigger
 */
let x = 0
let y = 0
if (typeof window !== 'undefined') {
  window.addEventListener(
    'pointermove',
    (e) => {
      x = e.clientX
      y = e.clientY
    },
    { passive: true },
  )
}

export const cursor = {
  getBoundingClientRect: (): DOMRect =>
    ({ x, y, left: x, top: y, right: x, bottom: y, width: 0, height: 0, toJSON: () => ({}) }) as DOMRect,
}
