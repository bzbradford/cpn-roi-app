/**
 * What a crop's results don't show, and why. White mold: soybean.PROGRAM_RULE (D21). Counts from the fit of
 * 2026-12-23 (pipeline/build/soybean/report.md); the timing is note 6 of CPN's table (CPN-1019-W, 02/2026).
 * A draft kept in the web; at white mold's next publish it could move to the parameter file, for every client.
 */
export interface CoverageNote {
  title: string
  text: string
}

const NOTES: Partial<Record<string, CoverageNote>> = {
  soybean: {
    title: 'Not in this comparison:',
    text:
      'single fungicide sprays at R1 or R2, and any program with Aproach or Propulse. ' +
      'That means too few trials, not that they don’t work: a program is listed only if at least 5 of its ' +
      '2017–2024 trials had heavy white mold (DIX 20 or more). ' +
      'CPN’s soybean fungicide table rates white mold control for sprays at R1–R2, and notes less control from R3 on.',
  },
}

export function coverageNote(crop: string): CoverageNote | null {
  return NOTES[crop] ?? null
}
