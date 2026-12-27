import type { RoiRequest } from './api/client'
import type { CropSpec } from './catalog'
import { APPLICATION_COST, SHARED_FIELD, type CropId } from './catalog'
import {
  buildRoiRequest,
  defaultValues,
  fieldInputs,
  findDisease,
  inputError,
  type Costs,
  type Selection,
  type TabIssues,
} from './inputs'
import { CropPrices, productPrices, type ProductPrices } from './product-prices.svelte'
import { CUSTOM, findClass, severityFor } from './pressure'
import { asRecord, load, save } from './saved'

/** Field inputs held in common by the crops of one group (SHARED_FIELD): the store, and which inputs */
export interface SharedField {
  group: string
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
    const saved = usable(spec, load(`field:${share.group}`))
    const fresh = $state(
      Object.fromEntries(share.inputs.map((n) => [n, saved[n] ?? spec.inputs[n]?.default ?? null])),
    )
    stores[share.group] = fresh
    values = fresh
  }
  return { group: share.group, values, names: share.inputs }
}

/** Keep a shared field for the visit */
export function saveSharedField({ group, values }: SharedField) {
  save(`field:${group}`, values)
}

/** The saved values this crop still takes: a known input, a number, in its range */
function usable(spec: CropSpec, saved: Record<string, unknown>): Record<string, number> {
  return Object.fromEntries(
    Object.entries(saved).filter((entry): entry is [string, number] => {
      const input = Object.hasOwn(spec.inputs, entry[0]) ? spec.inputs[entry[0]] : undefined
      return input !== undefined && typeof entry[1] === 'number' && inputError(entry[1], input) === null
    }),
  )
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

/**
 * One crop's inputs and cost choices, as the user edits them. The product prices, the product checks, the
 * price view and the default-price adjustment are shared by every crop (`productPrices`, D41): `prices` is
 * this crop's view of them, from which each program's product cost and inclusion follow. The application
 * cost is the crop's own. Logic lives in inputs.ts and products.ts; this is the glue.
 */
export class CropState {
  readonly spec: CropSpec
  /**
   * Input values by name; null while the field is blank. The shared ones (`SharedField`: both soybean crops'
   * yield and price) read and write the store every crop of the group holds, the rest this crop's own
   */
  readonly values: Record<string, number | null>
  #own: Record<string, number | null> = $state({})
  /** This crop's products and their prices, checks and costs, from the prices every crop shares */
  readonly prices: CropPrices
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
  /** True when any field input (every input but the application cost) differs from its default */
  readonly fieldChanged: boolean
  /**
   * True when any of the crop's product prices is the user's, the default-price adjustment isn't 0, the
   * application cost differs from its default, or a typed price or cost is unusable
   */
  readonly costsChanged: boolean
  /** What needs attention among the field inputs (unusable entries), for the field tab's marker */
  readonly fieldIssues: TabIssues
  /** What needs attention among the costs (unusable entries, products needing a price), for the cost tab's marker */
  readonly costIssues: TabIssues
  /** The calculator request for the current choices; null while any input is unusable */
  readonly request: RoiRequest | null

  constructor(spec: CropSpec, shared?: SharedField, store: ProductPrices = productPrices()) {
    this.spec = spec
    this.prices = new CropPrices(spec.products, spec.programs, store)
    this.values = fieldValues(this.#own, shared)
    // a shared value already set (the other crop of the group, changed) stays
    for (const [name, value] of Object.entries(defaultValues(spec)))
      if (!shared?.names.includes(name)) this.#own[name] = value
    this.disease = null
    this.choosePressure(this.spec.default_pressure_class ?? CUSTOM)
    this.errors = $derived(
      Object.fromEntries(
        Object.entries(spec.inputs).map(([name, input]) => [
          name,
          inputError(this.values[name] ?? null, input),
        ]),
      ),
    )
    // a bad price for one of the crop's products makes the results stale too: they'd still use the last
    // usable price
    this.valid = $derived(
      Object.values(this.errors).every((e) => e === null) &&
        this.prices.products.every((p) => this.prices.errors[p.id] == null),
    )
    this.fieldChanged = $derived(
      this.pressureClass !== spec.default_pressure_class ||
        this.disease !== null ||
        fieldInputs(spec).some(([name, input]) => this.values[name] !== input.default),
    )
    this.costsChanged = $derived(
      this.prices.changed ||
        this.values[APPLICATION_COST] !== (spec.inputs[APPLICATION_COST]?.default ?? null),
    )
    this.fieldIssues = $derived({
      errors: fieldInputs(spec).filter(([name]) => this.errors[name]).length,
      needCost: 0,
    })
    this.costIssues = $derived(this.prices.issues(this.errors[APPLICATION_COST] ?? null))
    this.request = $derived(
      this.valid
        ? buildRoiRequest(spec, this.values, this.prices.request, this.pressureClass, this.disease)
        : null,
    )
  }

  /** Each program's product cost by id, from its products' prices; null: some product has no price */
  get costs(): Costs {
    return this.prices.costs
  }

  /** Each program checked (all its products are) or not, by id; unchecked ones stay in the results, muted and listed last */
  get selected(): Selection {
    return this.prices.selected
  }

  /** Whether every program counts as checked, none or some */
  get programSelection(): 'all' | 'none' | 'some' {
    const n = this.spec.programs.filter((p) => this.selected[p.id]).length
    return n === this.spec.programs.length ? 'all' : n === 0 ? 'none' : 'some'
  }

  /** Keep the crop's own inputs for the visit; the shared field and the prices are kept by theirs */
  save() {
    const { pressureClass, disease } = this
    save(`crop:${this.spec.crop}`, { values: this.#own, pressureClass, disease })
  }

  /** The inputs kept from earlier in the visit; what is missing or no longer fits stays at its default */
  restore() {
    const saved = load(`crop:${this.spec.crop}`)
    const values = usable(this.spec, asRecord(saved.values))
    for (const [name, value] of Object.entries(values))
      if (Object.hasOwn(this.#own, name)) this.#own[name] = value
    if (typeof saved.disease === 'string') this.chooseDisease(saved.disease)
    if (typeof saved.pressureClass === 'string' && findClass(this.spec, saved.pressureClass))
      this.choosePressure(saved.pressureClass)
    // a custom severity: only with its value, or a class's would be taken for the user's own
    else if (saved.pressureClass === null && Object.hasOwn(values, this.spec.severity_input))
      this.choosePressure(CUSTOM)
  }

  /** Field inputs back to their defaults; prices, costs and checks untouched */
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

  /**
   * The application cost back to its default, and the shared product prices and adjustment back to the
   * defaults: on every crop tab, not only this one. The product checks and the price view stay
   */
  resetCosts() {
    this.prices.reset()
    this.values[APPLICATION_COST] = this.spec.inputs[APPLICATION_COST]?.default ?? null
  }
}
