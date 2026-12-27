/**
 * The tabs chosen inside a crop's panel, one choice for every crop: switching crops keeps the inputs tab
 * (your field or program costs) and the results view, instead of each crop's panel remembering its own
 */
import { load, oneOf, save } from './saved'

const INPUTS = ['field', 'costs'] as const
const RESULTS = ['compare', 'cost', 'whatif', 'table'] as const
export type InputsTab = (typeof INPUTS)[number]
export type ResultsView = (typeof RESULTS)[number]

export const panelTabs: { inputs: InputsTab; results: ResultsView } = $state({
  inputs: 'field',
  results: 'compare',
})

/** Keep the tabs for the visit */
export function savePanelTabs() {
  save('panel', panelTabs)
}

/** The tabs kept from earlier in the visit */
export function restorePanelTabs() {
  const saved = load('panel')
  panelTabs.inputs = oneOf(INPUTS, saved.inputs) ?? panelTabs.inputs
  panelTabs.results = oneOf(RESULTS, saved.results) ?? panelTabs.results
}

/** Back to the first tabs (for tests: the choice outlives a panel) */
export function resetPanelTabs() {
  panelTabs.inputs = 'field'
  panelTabs.results = 'compare'
}
