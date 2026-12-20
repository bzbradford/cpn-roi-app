import type { RoiRequest } from './api/client'
import type { CropSpec, ProgramSpec } from './catalog'
import { APPLICATION_COST, SHARED_FIELD, type CropId } from './catalog'
import {
  buildRoiRequest,
  costIssues,
  defaultCosts,
  defaultValues,
  fieldInputs,
  findDisease,
  inputError,
  selectAll,
  selectionState,
  totalCost,
  type Costs,
  type Selection,
  type TabIssues,
} from './inputs'
import { CUSTOM, findClass, severityFor } from './pressure'

export interface IncludedProgram {
  program: ProgramSpec
  productCost: number
  totalCost: number
}

/** Field inputs held in common by the crops of one group (SHARED_FIELD): the store, and which inputs */
export interface SharedField {
  values: Record<string, number | null>
  names: readonly string[]
}

// not reactive itself: the stores in it are
const stores: Record<string, Record<string, number | null>> = {}

/** The shared field for a crop's group, made at its defaults by the group's first crop; undefined for a crop without one */
export function sharedField(spec: CropSpec): SharedField | undefined {
  const share = SHARED_FIELD[spec.crop as CropId]
  if (!share) return undefined
  let values = stores[share.group]
  if (!values) {
    const fresh = $state(Object.fromEntries(share.inputs.map((n) => [n, spec.inputs[n]?.default ?? null])))
    stores[share.group] = fresh
    values = fresh
  }
  return { values, names: share.inputs }
}

/** Forget the shared stores (tests: they outlive a panel) */
export function resetSharedFields() {
  for (const group of Object.keys(stores)) delete stores[group]
}

/** A crop's values: the shared names go to the group's store, the rest to the crop's own */
function fieldValues(
  own: Record<string, number | null>,
  shared: SharedField | undefined,
): Record<string, number | null> {
  const store = (k: string | symbol) =>
    typeof k === 'string' && shared?.names.includes(k) ? shared.values : own
  return new Proxy({} as Record<string, number | null>, {
    get: (_, k) => Reflect.get(store(k), k),
    set: (_, k, v) => Reflect.set(store(k), k, v),
    has: (_, k) => Reflect.has(store(k), k),
    ownKeys: () => [...new Set([...Reflect.ownKeys(own), ...(shared?.names ?? [])])],
    getOwnPropertyDescriptor: (_, k) =>
      Reflect.has(store(k), k)
        ? { value: Reflect.get(store(k), k), writable: true, enumerable: true, configurable: true }
        : undefined,
  })
}

/** One crop's inputs and cost choices, as the user edits them. Logic lives in inputs.ts; this is the glue. */
export class CropState {
  readonly spec: CropSpec
  /**
   * Input values by name; null while the field is blank. The shared ones (`SharedField`: both soybean crops'
   * yield and price) read and write the store every crop of the group holds, the rest this crop's own
   */
  readonly values: Record<string, number | null>
  #own: Record<string, number | null> = $state({})
  /** Product cost by program id; null leaves the program out */
  costs: Costs = $state({})
  /** Programs the user can use; unchecked ones stay in the results, muted and listed last */
  selected: Selection = $state({})
  /** Why a typed product cost can't be used, by program id; the last usable cost stays in `costs` */
  costErrors: Record<number, string | null> = $state({})
  /**
   * The disease-pressure class chosen, by id; null for a custom value of the severity input (and for a
   * crop without classes). A class also sets the severity value, so charts can mark it.
   */
  pressureClass: string | null = $state(null)
  /**
   * The main disease chosen, by id; null for not sure or mixed (the trials' mix of diseases, the default).
   * Only a crop with diseases sends it.
   */
  disease: string | null = $state(null)

  /** Why each input can't be used, by name (null when it can) */
  readonly errors: Record<string, string | null>
  readonly valid: boolean
  /** Programs with a cost, with their total cost; empty while the application cost is unusable */
  readonly programs: IncludedProgram[]
  /** Whether every program, none or some are checked */
  readonly selection: 'all' | 'none' | 'some'
  /** True when any field input (every input but the application cost) differs from its default */
  readonly fieldChanged: boolean
  /** True when any product cost or the application cost differs from its default, or a typed cost is unusable */
  readonly costsChanged: boolean
  /** What needs attention among the field inputs (unusable entries), for the field tab's marker */
  readonly fieldIssues: TabIssues
  /** What needs attention among the costs (unusable entries, programs needing a cost), for the cost tab's marker */
  readonly costIssues: TabIssues
  /** The calculator request for the current choices; null while any input is unusable */
  readonly request: RoiRequest | null

  constructor(spec: CropSpec, shared?: SharedField) {
    this.spec = spec
    this.values = fieldValues(this.#own, shared)
    // a shared value already set (the other crop of the group, changed) stays
    for (const [name, value] of Object.entries(defaultValues(spec)))
      if (!shared?.names.includes(name)) this.#own[name] = value
    this.disease = null
    this.choosePressure(this.spec.default_pressure_class ?? CUSTOM)
    this.costs = defaultCosts(this.spec.programs)
    this.selected = selectAll(this.spec.programs)
    this.errors = $derived(
      Object.fromEntries(
        Object.entries(spec.inputs).map(([name, input]) => [
          name,
          inputError(this.values[name] ?? null, input),
        ]),
      ),
    )
    // a bad product cost makes the results stale too: they'd still use the last usable cost
    this.valid = $derived(
      Object.values(this.errors).every((e) => e === null) &&
        Object.values(this.costErrors).every((e) => e == null),
    )
    this.programs = $derived.by(() => {
      const appl = this.values[APPLICATION_COST]
      if (appl == null || this.errors[APPLICATION_COST]) return []
      return spec.programs.flatMap((p) => {
        const cost = this.costs[p.id]
        if (cost == null) return []
        return [{ program: p, productCost: cost, totalCost: totalCost(p, cost, appl) }]
      })
    })
    this.fieldChanged = $derived(
      this.pressureClass !== spec.default_pressure_class ||
        this.disease !== null ||
        fieldInputs(spec).some(([name, input]) => this.values[name] !== input.default),
    )
    this.costsChanged = $derived(
      spec.programs.some((p) => this.costs[p.id] !== p.default_cost) ||
        this.values[APPLICATION_COST] !== (spec.inputs[APPLICATION_COST]?.default ?? null) ||
        Object.values(this.costErrors).some((e) => e != null),
    )
    this.fieldIssues = $derived({
      errors: fieldInputs(spec).filter(([name]) => this.errors[name]).length,
      needCost: 0,
    })
    this.costIssues = $derived(
      costIssues(spec.programs, this.costs, this.costErrors, this.errors[APPLICATION_COST] ?? null),
    )
    this.selection = $derived(selectionState(spec.programs, this.selected))
    this.request = $derived(
      this.valid ? buildRoiRequest(spec, this.values, this.costs, this.pressureClass, this.disease) : null,
    )
  }

  /** Check or uncheck every program */
  selectAll(on: boolean) {
    this.selected = selectAll(this.spec.programs, on)
  }

  /** Field inputs back to their defaults; costs and selection untouched */
  resetField() {
    for (const [name, input] of fieldInputs(this.spec)) this.values[name] = input.default
    this.disease = null
    this.choosePressure(this.spec.default_pressure_class ?? CUSTOM)
  }

  /** A pressure class by id, or CUSTOM: a value of the severity input, starting from the current one */
  choosePressure(choice: string) {
    const klass = findClass(this.spec, choice)
    this.pressureClass = klass?.id ?? null
    const sev = this.spec.severity_input
    if (klass) this.values[sev] = severityFor(this.spec, klass.id, this.values[sev] ?? null)
  }

  /** A disease by id, or null (or any id the crop doesn't offer) for not sure or mixed */
  chooseDisease(id: string | null) {
    this.disease = findDisease(this.spec, id)?.id ?? null
  }

  resetCosts() {
    this.costs = defaultCosts(this.spec.programs)
    this.costErrors = {}
    this.values[APPLICATION_COST] = this.spec.inputs[APPLICATION_COST]?.default ?? null
  }
}
