import { expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import type { RoiResponse } from './api/client'
import { csvField, csvFileName, resultsCsv } from './csv'

const result = roi as RoiResponse

it('writes a header and one row per program, with the inputs on each row', () => {
  const lines = resultsCsv(result).trimEnd().split('\r\n')
  expect(lines).toHaveLength(result.results.length + 1)
  const header = lines[0]!.split(',')
  expect(header).toContain('yield_preserved_bu/acre')
  expect(header).toContain('input_severity')
  const first = lines[1]!.split(',')
  const r = result.results[0]!
  expect(first[0]).toBe(r.program)
  expect(first[header.indexOf('expected_net_benefit_usd_per_acre')]).toBe(String(r.net_benefit))
  expect(first[header.indexOf('input_yield')]).toBe('180')
  expect(first[header.indexOf('breakeven_probability')]).toBe(String(r.breakeven_probability))
  expect(first[header.indexOf('pressure_class')]).toBe('moderate')
  expect(first[header.indexOf('disease')]).toBe('')
  expect(first[header.indexOf('trials')]).toBe(String(r.trials))
  expect(first.at(-1)).toBe(result.parameters_version)
})

it('quotes fields that need it', () => {
  expect(csvField('Xyway LFR + Topguard EQ')).toBe('Xyway LFR + Topguard EQ')
  expect(csvField('a, "b"')).toBe('"a, ""b"""')
  expect(csvField(null)).toBe('')
})

it('names the file by crop and date', () => {
  expect(csvFileName('corn', new Date(2026, 11, 8))).toBe('cpn-roi-corn-2026-12-08.csv')
})

it('says which programs are checked, in display order', () => {
  const [a, b] = result.results
  const lines = resultsCsv(result, [b!, a!], new Set([a!.program_id])).split('\r\n')
  expect(lines[1]!.startsWith(`${b!.program},yes,`)).toBe(true)
  expect(lines[2]!.startsWith(`${a!.program},no,`)).toBe(true)
})

it('carries the main disease by id, when one was named', () => {
  const named: RoiResponse = { ...result, disease: { id: 'tar-spot', name: 'Tar spot' } }
  const [header, first] = resultsCsv(named)
    .trimEnd()
    .split('\r\n')
    .map((l) => l.split(','))
  expect(first![header!.indexOf('disease')]).toBe('tar-spot')
})
