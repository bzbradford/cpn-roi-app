import { describe, expect, it } from 'vitest'

import corn from '../test/fixtures/corn-spec.json'
import soybean from '../test/fixtures/soybean-spec.json'
import type { CropSpec, InputSpec, ProgramSpec } from './catalog'
import {
  diseaseHint,
  diseaseOptions,
  findDisease,
  MIXED,
  defaultValues,
  fieldInputs,
  inputError,
  parseCost,
  parseNumber,
  presetLabel,
  presetName,
  buildRoiRequest,
  formatCost,
  halves,
  tabMarker,
  passesNote,
} from './inputs'

const input = (over: Partial<InputSpec> = {}): InputSpec => ({
  choice_only: false,
  label: 'Yield',
  unit: 'bu/acre',
  default: 180,
  min: 1,
  max: 400,
  step: 1,
  description: '',
  ...over,
})

const program = (over: Partial<ProgramSpec> = {}): ProgramSpec => ({
  id: 1,
  name: 'A',
  rate: '1 fl oz',
  applications: 1,
  at_planting: false,
  default_cost: 20.23,
  parts: [],
  trials: 20,
  years: 3,
  thin: false,
  observed_ranges: {},
  ...over,
})

const spec: CropSpec = {
  crop: 'corn',
  name: 'Corn',
  parameters_version: 'test',
  class_unit: 'trial',
  breakeven_band: 3,
  yield_units: 'bu/acre',
  probability_basis: 'field',
  probability_note: '',
  response_scale: 'proportion',
  field_sd: null,
  field_sd_basis: '',
  model: '',
  provenance: {
    source: '',
    data_years: null,
    citation: null,
    doi: null,
    notes: [],
    caution: null,
    trials: null,
    rows: null,
    model: null,
    data_export: null,
    pipeline_commit: null,
    checks: [],
  },
  severity_input: 'severity',
  severity_scale: null,
  pressure_classes: [],
  default_pressure_class: null,
  thin_below: 10,
  class_thin_below: null,
  inputs: {
    yield: input(),
    price: input({ label: 'Price', default: 5 }),
    application_cost: input({ label: 'Application cost', default: 10 }),
  },
  programs: [program(), program({ id: 2, applications: 2, default_cost: 3.23 })],
  products: [],
  products_version: 'test',
  default_price_change_limit: 10,
}

describe('defaults', () => {
  it('takes every input default', () => {
    expect(defaultValues(spec)).toEqual({ yield: 180, price: 5, application_cost: 10 })
  })

  it('lists field inputs in order, without the application cost', () => {
    expect(fieldInputs(spec).map(([name]) => name)).toEqual(['yield', 'price'])
  })
})

describe('parseNumber', () => {
  it.each([
    ['180', 180],
    [' 5.25 ', 5.25],
    ['1,200', 1200],
    ['', null],
    ['  ', null],
    ['abc', null],
    ['5.', 5],
    ['.5', 0.5],
    ['1,234,567.5', 1234567.5],
    // a decimal comma is refused, never read as another number
    ['0,5', null],
    ['4,50', null],
    ['12,50', null],
    ['1,2345', null],
    ['0x10', null],
    ['1e3', null],
    ['.', null],
    ['-', null],
  ])('%j → %j', (text, expected) => {
    expect(parseNumber(text)).toBe(expected)
  })
})

describe('inputError', () => {
  it('asks for a missing value with the right article', () => {
    expect(inputError(null, input())).toBe('Enter a yield')
    expect(inputError(null, input({ label: 'Application cost' }))).toBe('Enter an application cost')
  })

  it('accepts values in range, ends included', () => {
    expect(inputError(1, input())).toBeNull()
    expect(inputError(400, input())).toBeNull()
  })

  it('names the range when outside it', () => {
    expect(inputError(0, input())).toBe('Between 1 and 400 bu/acre')
  })

  it('asks for a value when blank', () => {
    expect(inputError(null, input())).toBe('Enter a yield')
  })
})

describe('costs', () => {
  it('says how a program goes on when it isn’t one sprayer pass', () => {
    expect(passesNote(program())).toBe('')
    expect(passesNote(program({ applications: 2 }))).toBe('2 sprayer passes')
    expect(passesNote(program({ applications: 0, at_planting: true }))).toBe('at planting, no sprayer pass')
    expect(passesNote(program({ at_planting: true }))).toBe('at planting + 1 sprayer pass')
    expect(passesNote(program({ applications: 2, at_planting: true }))).toBe('at planting + 2 sprayer passes')
  })

  it('treats a blank cost as leaving the program out', () => {
    expect(parseCost('')).toEqual({ value: null, error: null })
  })

  it('rejects negative and non-numeric costs', () => {
    expect(parseCost('-1').error).toMatch(/negative/)
    expect(parseCost('x').error).toBe('Not a number')
    expect(parseCost('12.50')).toEqual({ value: 12.5, error: null })
  })

  it('rounds a cost to the cent and shows it to the cent', () => {
    expect(parseCost('12.345').value).toBe(12.35)
    expect(parseCost('$8').value).toBe(8)
    expect(formatCost(12.5)).toBe('12.50')
    expect(formatCost(0)).toBe('0.00')
    expect(formatCost(null)).toBe('')
    // to more places (a price per unit): at least the cent, trailing zeros past it dropped
    expect(parseCost('0.33754', 4).value).toBe(0.3375)
    expect(parseCost('1.73065', 4).value).toBe(1.7307)
    expect(formatCost(0.3375, 4)).toBe('0.3375')
    expect(formatCost(2.93, 4)).toBe('2.93')
    expect(formatCost(1.7307, 4)).toBe('1.7307')
    expect(formatCost(1.5, 4)).toBe('1.50')
    expect(formatCost(3, 4)).toBe('3.00')
    expect(formatCost(0.123, 4)).toBe('0.123')
  })
})

describe('buildRoiRequest', () => {
  it('sends every input and the price fields', () => {
    const prices = { product_prices: { domark: 1.9 }, default_price_change: 3 }
    expect(buildRoiRequest(spec, defaultValues(spec), prices)).toEqual({
      inputs: { yield: 180, price: 5, application_cost: 10 },
      product_prices: { domark: 1.9 },
      default_price_change: 3,
    })
  })

  it('sends no adjustment when there is none, and leaves out blank inputs', () => {
    const values = { ...defaultValues(spec), price: null }
    const req = buildRoiRequest(spec, values, { product_prices: { domark: null } })
    expect(req).toEqual({ inputs: { yield: 180, application_cost: 10 }, product_prices: { domark: null } })
    expect(req).not.toHaveProperty('costs')
  })
})

it('sends a pressure class instead of the severity value, never both', () => {
  const withSeverity = {
    ...spec,
    inputs: { ...spec.inputs, severity: input({ label: 'Severity', unit: '%' }) },
  }
  const values = { ...defaultValues(spec), severity: 2.7 }
  const req = buildRoiRequest(withSeverity, values, undefined, 'low')
  expect(req.pressure_class).toBe('low')
  expect(req.inputs).not.toHaveProperty('severity')
  const custom = buildRoiRequest(withSeverity, values)
  expect(custom).not.toHaveProperty('pressure_class')
  expect(custom.inputs.severity).toBe(2.7)
})

describe('the main disease', () => {
  const cornSpec = corn as CropSpec
  const soySpec = soybean as CropSpec
  const values = (sp: CropSpec) => defaultValues(sp)

  it('sends no disease when none is chosen (not sure or mixed)', () => {
    const req = buildRoiRequest(cornSpec, values(cornSpec), undefined, 'moderate', null)
    expect(req).not.toHaveProperty('disease')
    expect(buildRoiRequest(cornSpec, values(cornSpec), undefined, 'moderate')).not.toHaveProperty('disease')
  })

  it('sends the chosen disease by id, beside the pressure class', () => {
    const req = buildRoiRequest(cornSpec, values(cornSpec), undefined, 'moderate', 'tar-spot')
    expect(req.disease).toBe('tar-spot')
    expect(req.pressure_class).toBe('moderate')
  })

  it('never sends a disease for a crop without diseases, or one the crop doesn’t offer', () => {
    expect(soySpec.diseases ?? []).toEqual([])
    expect(buildRoiRequest(soySpec, values(soySpec), undefined, null, 'tar-spot')).not.toHaveProperty(
      'disease',
    )
    expect(buildRoiRequest(cornSpec, values(cornSpec), undefined, null, 'white-mold')).not.toHaveProperty(
      'disease',
    )
  })

  it('offers Not sure / mixed first, then each disease by name; nothing without diseases', () => {
    const options = diseaseOptions(cornSpec)
    expect(options[0]).toEqual({ value: MIXED, label: 'Not sure / mixed' })
    expect(options.slice(1).map((o) => o.label)).toEqual(cornSpec.diseases!.map((d) => d.name))
    expect(diseaseOptions(soySpec)).toEqual([])
  })

  it('finds a disease by id and says what the pressure then means', () => {
    expect(findDisease(cornSpec, 'southern-rust')?.name).toBe('Southern rust')
    expect(findDisease(cornSpec, null)).toBeNull()
    expect(diseaseHint(cornSpec, 'tar-spot')).toBe('Disease pressure below is tar spot severity.')
    expect(diseaseHint(cornSpec, null)).toBeNull()
  })
})

describe('presets', () => {
  const severity = input({ label: 'Severity', unit: '%', presets: { Low: 1, High: 5 } })

  it('names the preset a value matches, or null for a custom value', () => {
    expect(presetName(5, severity)).toBe('High')
    expect(presetName(3, severity)).toBeNull()
    expect(presetName(null, severity)).toBeNull()
  })

  it('labels a preset with its value and unit', () => {
    expect(presetLabel('Low', 1, '%')).toBe('Low (1%)')
    expect(presetLabel('Low', 15, 'DIX')).toBe('Low (15 DIX)')
  })
})

describe('tab markers', () => {
  it('marks errors first, then products needing a price, else nothing', () => {
    expect(tabMarker({ errors: 0, needCost: 0 })).toBeNull()
    expect(tabMarker({ errors: 0, needCost: 1 })).toEqual({ count: 1, tone: 'note', text: '1 needs a price' })
    expect(tabMarker({ errors: 2, needCost: 3 })).toEqual({ count: 2, tone: 'error', text: '2 to fix' })
  })
})

describe('halves', () => {
  it('splits a list in two, the first half the longer', () => {
    expect(halves([1, 2, 3, 4, 5])).toEqual([
      [1, 2, 3],
      [4, 5],
    ])
    expect(halves([1, 2])).toEqual([[1], [2]])
    expect(halves([])).toEqual([[], []])
  })
})
