import { describe, expect, it } from 'vitest'

import type { CropSpec, InputSpec, ProgramSpec } from './catalog'
import {
  defaultCosts,
  defaultValues,
  fieldInputs,
  inputError,
  isChoiceOnly,
  parseCost,
  parseNumber,
  totalCost,
} from './inputs'

const input = (over: Partial<InputSpec> = {}): InputSpec => ({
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
  default_cost: 20.23,
  ...over,
})

const spec: CropSpec = {
  crop: 'corn',
  name: 'Corn',
  version: 'test',
  provenance: { source: '', data_years: null, cost_source: null, citation: null, doi: null, notes: [] },
  inputs: {
    yield: input(),
    price: input({ label: 'Price', default: 5 }),
    application_cost: input({ label: 'Application cost', default: 10 }),
  },
  programs: [program(), program({ id: 2, applications: 2, default_cost: 3.23 })],
}

describe('defaults', () => {
  it('takes every input default', () => {
    expect(defaultValues(spec)).toEqual({ yield: 180, price: 5, application_cost: 10 })
  })

  it('keeps default costs to the cent (legacy audit L18)', () => {
    expect(defaultCosts(spec.programs)).toEqual({ 1: 20.23, 2: 3.23 })
  })

  it('lists field inputs in order, without the application cost', () => {
    expect(fieldInputs(spec).map(([name]) => name)).toEqual(['yield', 'price'])
  })
})

describe('isChoiceOnly', () => {
  it('is true when the presets are every allowed value', () => {
    const interval = input({
      min: 30,
      max: 40,
      step: 10,
      default: 30,
      presets: { '30 days': 30, '40 days': 40 },
    })
    expect(isChoiceOnly(interval)).toBe(true)
  })

  it('is false for a range with presets', () => {
    expect(isChoiceOnly(input({ min: 0, max: 50, presets: { Low: 1, High: 5 } }))).toBe(false)
  })

  it('is false without presets', () => {
    expect(isChoiceOnly(input())).toBe(false)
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
  ])('%j → %j', (text, expected) => {
    expect(parseNumber(text)).toBe(expected)
  })
})

describe('inputError', () => {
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
  it('adds the application cost once per sprayer pass', () => {
    expect(totalCost(program({ applications: 2 }), 40, 10)).toBe(60)
    expect(totalCost(program({ applications: 0 }), 22.98, 10)).toBe(22.98)
  })

  it('treats a blank cost as leaving the program out', () => {
    expect(parseCost('')).toEqual({ value: null, error: null })
  })

  it('rejects negative and non-numeric costs', () => {
    expect(parseCost('-1').error).toMatch(/negative/)
    expect(parseCost('x').error).toBe('Not a number')
    expect(parseCost('12.50')).toEqual({ value: 12.5, error: null })
  })
})
