import type { RoiRequest } from './api/client'
import type { CropSpec, ProgramSpec } from './catalog'
import { APPLICATION_COST } from './catalog'
import { buildRoiRequest, defaultCosts, defaultValues, inputError, totalCost, type Costs } from './inputs'

export interface IncludedProgram {
  program: ProgramSpec
  productCost: number
  totalCost: number
}

/** One crop's inputs and cost choices, as the user edits them. Logic lives in inputs.ts; this is the glue. */
export class CropState {
  readonly spec: CropSpec
  /** Input values by name; null while the field is blank */
  values: Record<string, number | null> = $state({})
  /** Product cost by program id; null leaves the program out */
  costs: Costs = $state({})

  /** Why each input can't be used, by name (null when it can) */
  readonly errors: Record<string, string | null>
  readonly valid: boolean
  /** Programs with a cost, with their total cost; empty while the application cost is unusable */
  readonly programs: IncludedProgram[]
  /** True when any product cost differs from its default */
  readonly costsChanged: boolean
  /** The calculator request for the current choices; null while any input is unusable */
  readonly request: RoiRequest | null

  constructor(spec: CropSpec) {
    this.spec = spec
    this.reset()
    this.errors = $derived(
      Object.fromEntries(
        Object.entries(spec.inputs).map(([name, input]) => [
          name,
          inputError(this.values[name] ?? null, input),
        ]),
      ),
    )
    this.valid = $derived(Object.values(this.errors).every((e) => e === null))
    this.programs = $derived.by(() => {
      const appl = this.values[APPLICATION_COST]
      if (appl == null || this.errors[APPLICATION_COST]) return []
      return spec.programs.flatMap((p) => {
        const cost = this.costs[p.id]
        return cost == null ? [] : [{ program: p, productCost: cost, totalCost: totalCost(p, cost, appl) }]
      })
    })
    this.costsChanged = $derived(spec.programs.some((p) => this.costs[p.id] !== p.default_cost))
    this.request = $derived(this.valid ? buildRoiRequest(spec, this.values, this.costs) : null)
  }

  reset() {
    this.values = defaultValues(this.spec)
    this.costs = defaultCosts(this.spec.programs)
  }

  resetCosts() {
    this.costs = defaultCosts(this.spec.programs)
    this.values[APPLICATION_COST] = this.spec.inputs[APPLICATION_COST]?.default ?? null
  }
}
