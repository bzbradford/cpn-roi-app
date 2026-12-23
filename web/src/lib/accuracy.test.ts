import { expect, it } from 'vitest'

import { ACCURACY_FILES, describe as describeAccuracy, type AccuracyFile } from './accuracy'

const file: AccuracyFile = {
  crop: 'corn',
  parameters_version: 'v',
  years: [2019, 2025],
  trials: 220,
  cover95: 0.9421,
  high_chances: { from: 0.7, cases: 139, trials: 24, predicted: 0.7333, paid: 0.482, null_p: 0.0585 },
  failed: [],
  judged_classes: [],
}

it('words the figures as whole percents', () => {
  expect(describeAccuracy(file)).toEqual({
    cover95: '94%',
    high: { from: '70%', predicted: '73%', paid: '48%', trials: 24, luck: '6%' },
  })
  expect(describeAccuracy({ ...file, high_chances: null }).high).toBeNull()
})

// The About page's sentences ("How well does the model predict?") are written for these results. When one
// changes after a new validation, reread the sentence, then change it here.
it('still finds what the About page says', () => {
  const failed = Object.fromEntries(Object.entries(ACCURACY_FILES).map(([c, f]) => [c, f.failed]))
  expect(failed).toEqual({ corn: [], soybean: [], 'soybean-foliar': [], alfalfa: ['C3', 'C5'] })
  expect(ACCURACY_FILES.corn.judged_classes).toHaveLength(4)
  expect(ACCURACY_FILES['soybean-foliar'].judged_classes).toHaveLength(4)
  expect(ACCURACY_FILES.soybean.judged_classes).toEqual(['None or trace (DIX under 5)'])
  // corn: high chances paid less often than given, but not beyond doubt
  const high = ACCURACY_FILES.corn.high_chances!
  expect(high.paid).toBeLessThan(high.predicted)
  expect(high.null_p).toBeGreaterThan(0.05)
})
