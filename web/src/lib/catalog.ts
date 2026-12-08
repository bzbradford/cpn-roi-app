/** Each crop's inputs, programs and sources, from the API (GET /v1/crops/{crop}). */
import { ApiError, apiClient, errorMessage, type CropSpec } from './api/client'

export type { CropSpec, InputSpec, ProgramSpec } from './api/client'

export const CROPS = ['corn', 'soybean', 'alfalfa'] as const
export type CropId = (typeof CROPS)[number]

export const CROP_LABELS: Record<CropId, string> = { corn: 'Corn', soybean: 'Soybean', alfalfa: 'Alfalfa' }

/** The input every crop has that belongs with the costs rather than the field inputs */
export const APPLICATION_COST = 'application_cost'

export async function loadCrop(crop: CropId, client = apiClient()): Promise<CropSpec> {
  const { data, error, response } = await client.GET('/v1/crops/{crop}', { params: { path: { crop } } })
  if (!data) throw new ApiError(errorMessage(response.status, error), response.status)
  return data
}
