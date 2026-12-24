import type { ProgramResult } from './api/client'
import type { CropId } from './catalog'
import { unselectedIds } from './compare'
import {
  compareSlots,
  expectedSlots,
  MAX_COMPARED,
  startPrograms,
  type Start,
  type WhatIfMetric,
} from './charts/whatIf'
import type { CropState } from './crop-state.svelte'
import { SweepQuery } from './roi-query.svelte'
import { defaultVary, sweepRequest } from './what-if'

/** The what-if view's state: the input varied, the measure shown, the programs compared. */
export class WhatIfState {
  vary: string = $state('')
  metric: WhatIfMetric = $state('net_benefit')
  /** Programs the user chose to compare; null follows `start` */
  picked: number[] | null = $state(null)
  readonly query: SweepQuery

  #slots: ReadonlyMap<number, number> = compareSlots(null, null, null, [])

  /** `results`: the current results of the crop's own request, which say what pays */
  constructor(
    readonly crop: CropState,
    readonly results: () => readonly ProgramResult[],
  ) {
    this.vary = defaultVary(crop.spec)
    this.query = new SweepQuery(crop.spec.crop as CropId)
  }

  get request() {
    return sweepRequest(this.crop.request, this.vary, this.crop.spec.severity_input)
  }

  /** The user's current value of the varied input */
  get current(): number | null {
    return this.crop.values[this.vary] ?? null
  }

  /** Programs not selected: not compared by default, listed last to add */
  get muted(): ReadonlySet<number> {
    return unselectedIds(this.crop.spec.programs, this.crop.selected)
  }

  /** The programs compared until the user picks some: those expected to pay at the current inputs */
  get start(): Start {
    return startPrograms(this.results(), this.muted)
  }

  /** The compared programs, in their color slots (stable while each stays compared) */
  get slots(): ReadonlyMap<number, number> {
    const sweep = this.query.result
    if (!sweep || sweep.vary !== this.vary) return this.#slots
    this.#slots = compareSlots(this.#slots, sweep, this.picked, this.start.ids)
    return this.#slots
  }

  /** The slots to expect before the sweep comes: those of the last one, else of the programs to start with */
  get expected(): ReadonlyMap<number, number> {
    return expectedSlots(this.#slots, this.picked ?? this.start.ids)
  }

  add(id: number) {
    const ids = [...this.slots.keys()]
    if (ids.includes(id) || ids.length >= MAX_COMPARED) return
    this.picked = [...ids, id]
  }

  remove(id: number) {
    this.picked = [...this.slots.keys()].filter((x) => x !== id)
  }

  /** Back to `start` */
  followStart() {
    this.picked = null
  }
}
