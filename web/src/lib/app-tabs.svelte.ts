/**
 * The app's tabs, one per crop and About, and the crop specs they need. Nothing is loaded for a tab until
 * it is first opened; its panel then stays, hidden, so its inputs are there on return. Each spec is asked
 * for once and shared by its crop's tab and About; one that failed is not kept, so the next ask is a new one.
 */
import { CROPS, loadCrop, type CropId, type CropSpec } from './catalog'
import { load, oneOf, save } from './saved'

export type View = CropId | 'about'

export class AppTabs {
  #view: View = $state('corn')
  /** The specs of the crops opened so far, by crop; a crop never opened has none, and no panel */
  readonly crops: Partial<Record<CropId, Promise<CropSpec>>> = $state({})
  /** Every crop's spec, for About; null until About is first opened */
  about: Promise<CropSpec[]> | null = $state.raw(null)

  // Specs loaded or loading, whichever tab asked. Not reactive: a failed one leaves without a tab asking again
  #loads: Partial<Record<CropId, Promise<CropSpec>>> = {}
  #aboutFailed = false

  constructor() {
    // the tab open earlier in the visit
    this.open(oneOf<View>([...CROPS, 'about'], load('tabs').view) ?? this.#view)
  }

  /** Keep the open tab for the visit */
  save() {
    save('tabs', { view: this.view })
  }

  get view(): View {
    return this.#view
  }

  /** Show a tab, loading what it needs the first time (About's again if it failed: it has no "Try again") */
  open(view: View) {
    this.#view = view
    if (view !== 'about') this.crops[view] ??= this.#spec(view)
    else if (!this.about || this.#aboutFailed) this.about = this.#loadAll()
  }

  /** Ask again for a crop whose spec failed to load */
  retry(crop: CropId) {
    this.crops[crop] = this.#spec(crop)
  }

  #spec(crop: CropId): Promise<CropSpec> {
    const known = this.#loads[crop]
    if (known) return known
    const load = loadCrop(crop)
    this.#loads[crop] = load
    load.catch(() => delete this.#loads[crop])
    return load
  }

  #loadAll(): Promise<CropSpec[]> {
    this.#aboutFailed = false
    const all = Promise.all(CROPS.map((crop) => this.#spec(crop)))
    all.catch(() => (this.#aboutFailed = true))
    return all
  }
}
