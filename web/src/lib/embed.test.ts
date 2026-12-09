import { expect, it, vi } from 'vitest'

import { RESIZE_MESSAGE, isEmbedded, postHeightToParent } from './embed'

it('embeds inside a frame unless told otherwise', () => {
  expect(isEmbedded('', false)).toBe(false)
  expect(isEmbedded('', true)).toBe(true)
  expect(isEmbedded('?embed=1', false)).toBe(true)
  expect(isEmbedded('?embed', false)).toBe(true)
  expect(isEmbedded('?embed=0', true)).toBe(false)
})

it('tells the parent page its height', () => {
  const observers: ResizeObserverCallback[] = []
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(cb: ResizeObserverCallback) {
        observers.push(cb)
      }
      observe() {}
      disconnect() {}
    },
  )
  let height = 1200
  const element = { getBoundingClientRect: () => ({ height }) } as Element
  const parent = { postMessage: vi.fn() }
  postHeightToParent(element, parent)
  expect(parent.postMessage).toHaveBeenLastCalledWith({ type: RESIZE_MESSAGE, height: 1200 }, '*')
  height = 1500.2
  observers[0]!([], {} as ResizeObserver)
  expect(parent.postMessage).toHaveBeenLastCalledWith({ type: RESIZE_MESSAGE, height: 1501 }, '*')
  observers[0]!([], {} as ResizeObserver)
  expect(parent.postMessage).toHaveBeenCalledTimes(2) // unchanged height isn't resent
  vi.unstubAllGlobals()
})
