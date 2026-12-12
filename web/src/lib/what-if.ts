/** The what-if view's choices: which input to vary, and the sweep request for it. */
import type { RoiRequest, SweepRequest } from './api/client'
import type { CropSpec, InputSpec } from './catalog'
import { withoutClass } from './pressure'

/** Inputs worth varying: any with a range (not a two-way choice such as alfalfa's cutting interval) */
export function varyOptions(spec: CropSpec): [string, InputSpec][] {
  return Object.entries(spec.inputs).filter(([, input]) => !input.choice_only)
}

/** The disease-pressure inputs, varied first when a crop has one */
const DISEASE_INPUTS = ['severity', 'defoliation']

/** Vary disease pressure first, else the first input */
export function defaultVary(spec: CropSpec): string {
  const options = varyOptions(spec)
  return (options.find(([name]) => DISEASE_INPUTS.includes(name)) ?? options[0])?.[0] ?? 'price'
}

/**
 * The sweep for the current request, varying one input over the API's default values. The varied input's
 * own value is left out (the API replaces it anyway), so moving it doesn't ask for the same sweep again;
 * so is the pressure class when the severity input (`severityInput`) is the one varied.
 */
export function sweepRequest(
  request: RoiRequest | null,
  vary: string,
  severityInput: string | null = null,
): SweepRequest | null {
  if (!request) return null
  const inputs = Object.fromEntries(Object.entries(request.inputs).filter(([name]) => name !== vary))
  if (vary === severityInput) {
    // varying the severity replaces the pressure class too
    return { ...withoutClass(request), inputs, vary }
  }
  return { ...request, inputs, vary }
}
