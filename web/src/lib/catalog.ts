/** Each crop's inputs, programs and sources, from the API (GET /v1/crops/{crop}). */
import { ApiError, apiClient, errorMessage, type CropSpec } from './api/client'
import { withRetry } from './retry'

export type { CropSpec, InputSpec, ProgramSpec } from './api/client'

export const CROPS = ['corn', 'soybean', 'soybean-foliar', 'alfalfa'] as const
export type CropId = (typeof CROPS)[number]

/** The crop tabs' labels. The two soybean crops name their disease; white mold keeps the id `soybean` (D39) */
export const CROP_LABELS: Record<CropId, string> = {
  corn: 'Corn',
  soybean: 'Soybean: white mold',
  'soybean-foliar': 'Soybean: foliar diseases',
  alfalfa: 'Alfalfa',
}

/**
 * Crops of one commodity share its field inputs, so a field's numbers carry between them: both soybean crops
 * (white mold and foliar diseases) take one yield and sale price, published the same (`SOYBEAN_INPUTS` in the
 * pipeline's publish step)
 */
export const SHARED_FIELD: Partial<Record<CropId, { group: string; inputs: readonly string[] }>> = {
  soybean: { group: 'soybean', inputs: ['yield', 'price'] },
  'soybean-foliar': { group: 'soybean', inputs: ['yield', 'price'] },
}

/** The input every crop has that belongs with the costs rather than the field inputs */
export const APPLICATION_COST = 'application_cost'

/** A crop's spec, tried again a few times when the calculator can't be reached (retry.ts) */
export function loadCrop(crop: CropId, client = apiClient()): Promise<CropSpec> {
  return withRetry(async () => {
    const { data, error, response } = await client.GET('/v1/crops/{crop}', { params: { path: { crop } } })
    if (!data) throw new ApiError(errorMessage(response.status, error), response.status)
    return data
  })
}
