// What the app asks the API for as its tabs are opened: nothing for a crop until its tab is, nothing for a
// hidden one, each spec once
import { fireEvent, render, screen, within } from '@testing-library/svelte'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { fakeFetch } from './test/fetch'
import { stubResizeObserver } from './test/render'
import type { CropSpec } from './lib/catalog'
import { resetSharedFields } from './lib/crop-state.svelte'
import { resetPanelTabs } from './lib/panel-tabs.svelte'

import App from './App.svelte'
import sweep from './test/fixtures/corn-sweep.json'

const files = import.meta.glob<unknown>('./test/fixtures/*.json', { eager: true, import: 'default' })
const fixture = (name: string) => files[`./test/fixtures/${name}.json`]
const corn = fixture('corn-spec') as CropSpec

// past the debounce of a calculation (250 ms) and of a sweep (300 ms), twice: a spec's answer starts the first
async function settle() {
  for (let i = 0; i < 2; i++) await vi.advanceTimersByTimeAsync(400)
}

let fetch: ReturnType<typeof fakeFetch>
let failing: Set<string>

beforeEach(() => {
  vi.useFakeTimers()
  stubResizeObserver()
  failing = new Set()
  fetch = fakeFetch((url) => {
    const [, kind, crop, sub] = /\/v1\/(crops|roi)\/([\w-]+)(\/sweep)?$/.exec(url)!
    if (kind === 'crops')
      return failing.has(crop!) ? [500, { detail: 'broken' }] : [200, fixture(`${crop}-spec`)]
    return [200, sub ? sweep : fixture(`${crop}-roi`)]
  })
  vi.stubGlobal('fetch', fetch)
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  resetPanelTabs()
  resetSharedFields()
})

/** The calls since the last look, as "crops/corn", "roi/corn" */
let seen = 0
beforeEach(() => (seen = 0))
async function newCalls() {
  await settle()
  const calls = fetch.calls.slice(seen).map((c) => c.url.replace(/^.*\/v1\//, ''))
  seen = fetch.calls.length
  return calls.sort()
}

const open = (name: string) => fireEvent.click(screen.getByRole('tab', { name }))
const panel = (name: string) => within(screen.getByRole('tabpanel', { name }))
const yieldBox = (crop: string) => panel(crop).getByRole('textbox', { name: /^Yield/ })
const yieldBoxIn = (crop: string) => panel(crop).getByRole('textbox', { name: /yield/i })
const MOLD = 'Soybean: white mold'
const FOLIAR = 'Soybean: foliar diseases'

it('loads and calculates only the open crop on opening, and another on its first visit', async () => {
  render(App)
  expect(await newCalls()).toEqual(['crops/corn', 'roi/corn'])
  await open('Alfalfa')
  expect(await newCalls()).toEqual(['crops/alfalfa', 'roi/alfalfa'])
})

it('gives every tab a panel to control, opened or not', () => {
  render(App)
  const tabs = within(screen.getByRole('tablist', { name: 'Crop' })).getAllByRole('tab')
  expect(tabs).toHaveLength(5)
  for (const tab of tabs) {
    const controlled = document.getElementById(tab.getAttribute('aria-controls') ?? '')
    expect(controlled).toHaveAttribute('role', 'tabpanel')
    expect(controlled).toHaveAttribute('aria-labelledby', tab.id)
  }
})

it('comes back to the same tab and inputs after leaving the page', async () => {
  const page = render(App)
  await open('Alfalfa')
  await newCalls()
  const box = yieldBoxIn('Alfalfa')
  await fireEvent.input(box, { target: { value: '1.7' } })
  await settle()
  page.unmount()
  resetSharedFields()
  resetPanelTabs()
  render(App)
  await settle()
  expect(screen.getByRole('tab', { name: 'Alfalfa' })).toHaveAttribute('aria-selected', 'true')
  expect(yieldBoxIn('Alfalfa')).toHaveValue('1.7')
})

it('keeps a crop’s inputs on return, and asks for nothing when nothing changed', async () => {
  render(App)
  await newCalls()
  await fireEvent.input(yieldBox('Corn'), { target: { value: '210' } })
  expect(await newCalls()).toEqual(['roi/corn'])
  await open('Alfalfa')
  await newCalls()
  await open('Corn')
  expect(yieldBox('Corn')).toHaveValue('210')
  expect(await newCalls()).toEqual([])
})

it('recalculates only the open crop for a shared price, and the others when reopened', async () => {
  const alfalfa = fixture('alfalfa-spec') as CropSpec
  const shared = corn.products.find((p) => alfalfa.products.some((q) => q.id === p.id))!
  render(App)
  await newCalls()
  await open('Alfalfa')
  await newCalls()
  await open('Corn')
  await fireEvent.click(panel('Corn').getByRole('tab', { name: /^Program costs/ }))
  await fireEvent.input(panel('Corn').getByRole('textbox', { name: shared.name }), {
    target: { value: '99' },
  })
  expect(await newCalls()).toEqual(['roi/corn'])
  await open('Alfalfa')
  expect(await newCalls()).toEqual(['roi/alfalfa'])
  const { body } = fetch.calls.at(-1)!
  expect((body as { product_prices: object }).product_prices).toHaveProperty(shared.id)
})

it('brings a hidden soybean crop up to date with the yield the two share', async () => {
  render(App)
  await open(MOLD)
  await newCalls()
  await open(FOLIAR)
  await newCalls()
  await fireEvent.input(yieldBox(FOLIAR), { target: { value: '71' } })
  expect(await newCalls()).toEqual(['roi/soybean-foliar'])
  await open(MOLD)
  expect(yieldBox(MOLD)).toHaveValue('71')
  expect(await newCalls()).toEqual(['roi/soybean'])
  expect(fetch.calls.at(-1)!.body).toMatchObject({ inputs: { yield: 71 } })
})

it('asks for the what-if sweep of the open crop only', async () => {
  render(App)
  await newCalls()
  await open('Alfalfa')
  await newCalls()
  await fireEvent.click(panel('Alfalfa').getByRole('tab', { name: 'What if…' }))
  expect(await newCalls()).toEqual(['roi/alfalfa/sweep'])
  await open('Corn')
  expect(await newCalls()).toEqual(['roi/corn/sweep'])
})

it('loads for About only the specs no tab has, and none again after', async () => {
  render(App)
  await newCalls()
  await open('About')
  expect(await newCalls()).toEqual(['crops/alfalfa', 'crops/soybean', 'crops/soybean-foliar'])
  expect(screen.getByRole('region', { name: corn.name })).toBeInTheDocument()
  await open('Alfalfa')
  expect(await newCalls()).toEqual(['roi/alfalfa'])
  await open('About')
  expect(await newCalls()).toEqual([])
})

it('asks again for a spec that failed, from "Try again" and from About', async () => {
  failing.add('corn')
  render(App)
  expect(await newCalls()).toEqual(['crops/corn'])
  await open('About')
  expect(await newCalls()).toContain('crops/corn')
  expect(screen.getByText('Couldn’t load the crops’ details.')).toBeInTheDocument()
  await open('Corn')
  failing.clear()
  await fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await newCalls()).toEqual(['crops/corn', 'roi/corn'])
  expect(yieldBox('Corn')).toBeInTheDocument()
  // About, which has no button, tries again when reopened: every spec is there by now
  await open('About')
  expect(await newCalls()).toEqual([])
  expect(screen.getByRole('region', { name: corn.name })).toBeInTheDocument()
})
