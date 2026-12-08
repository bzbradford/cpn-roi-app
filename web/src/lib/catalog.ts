/**
 * Each crop's inputs and programs: what the calculator offers and its defaults.
 *
 * TEMPORARY: read straight from the published parameter files (../params/*.json) until the API serves
 * them (PLAN.md Phase 2). The types mirror the subset of the parameter schema the UI needs
 * (src/cpn_roi/params.py); they'll be replaced by types generated from the API's OpenAPI schema.
 */

export const CROPS = ['corn', 'soybean', 'alfalfa'] as const
export type CropId = (typeof CROPS)[number]

export interface InputSpec {
  label: string
  unit: string
  default: number
  min: number
  max: number
  step: number
  description: string
  presets?: Record<string, number>
}

export interface ProgramSpec {
  id: number
  name: string
  rate: string
  applications: number
  default_cost: number
  notes?: string[]
}

export interface Provenance {
  source: string
  data_years: string | null
  cost_source: string | null
  citation: string | null
  doi: string | null
  notes: string[]
}

export interface CropSpec {
  crop: CropId
  name: string
  version: string
  provenance: Provenance
  inputs: Record<string, InputSpec>
  programs: ProgramSpec[]
}

/** The input every crop has that belongs with the costs rather than the field inputs */
export const APPLICATION_COST = 'application_cost'

const files = import.meta.glob<CropSpec>('../../../params/*.json', { import: 'default' })

export async function loadCrop(crop: CropId): Promise<CropSpec> {
  const load = files[`../../../params/${crop}.json`]
  if (!load) throw new Error(`No parameters for ${crop}`)
  return load()
}
