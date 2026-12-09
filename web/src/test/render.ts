import { render } from '@testing-library/svelte'
import type { Component } from 'svelte'

import Harness from './Harness.svelte'

/** Render a component as the app does, inside its providers */
export function renderInApp<P extends Record<string, unknown>>(component: Component<P>, props: P) {
  return render(Harness, { props: { component: component as never, props } })
}

/** jsdom has no ResizeObserver; charts and embed mode only need it to exist */
export function stubResizeObserver() {
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver
}
