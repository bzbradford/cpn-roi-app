/**
 * The tabs chosen inside a crop's panel, one choice for every crop: switching crops keeps the inputs tab
 * (your field or program costs) and the results view, instead of each crop's panel remembering its own
 */
export type InputsTab = 'field' | 'costs'
export type ResultsView = 'compare' | 'cost' | 'whatif' | 'table'

export const panelTabs: { inputs: InputsTab; results: ResultsView } = $state({
  inputs: 'field',
  results: 'compare',
})

/** Back to the first tabs (for tests: the choice outlives a panel) */
export function resetPanelTabs() {
  panelTabs.inputs = 'field'
  panelTabs.results = 'compare'
}
