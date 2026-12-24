import { expect, it } from 'vitest'

import roi from '../test/fixtures/corn-roi.json'
import tarSpotRoi from '../test/fixtures/corn-tar-spot-roi.json'
import type { RoiResponse } from './api/client'
import { csvField, csvFileName, partsText, resultsCsv } from './csv'
import { PAY_LABELS } from './paying'

const result = roi as RoiResponse

it('writes a header and one row per program, with the inputs on each row', () => {
  const lines = resultsCsv(result).replace('\uFEFF', '').trimEnd().split('\r\n')
  expect(lines).toHaveLength(result.results.length + 1)
  const header = lines[0]!.split(',')
  expect(header).toContain('yield_preserved_bu/acre')
  expect(header).toContain('input_severity')
  const first = lines[1]!.split(',')
  const r = result.results[0]!
  expect(first[0]).toBe(r.program)
  expect(first[header.indexOf('expected_net_benefit_usd_per_acre')]).toBe(String(r.net_benefit))
  expect(first[header.indexOf('group')]).toBe(PAY_LABELS[r.pay_group])
  expect(first[header.indexOf('input_yield')]).toBe('180')
  expect(first[header.indexOf('breakeven_probability')]).toBe(String(r.breakeven_probability))
  expect(first[header.indexOf('pressure_class')]).toBe('moderate')
  expect(first[header.indexOf('disease')]).toBe('')
  expect(first[header.indexOf('trials')]).toBe(String(r.trials))
  expect(first.at(-1)).toBe(result.parameters_version)
})

it('puts a program not labeled for the disease named in that group, whatever its return', () => {
  const tarSpot = tarSpotRoi as RoiResponse
  const last = resultsCsv(tarSpot).trimEnd().split('\r\n').at(-1)!
  expect(last.split(',').slice(1, 3)).toEqual(['yes', 'Not labeled for tar spot'])
})

it('quotes fields that need it', () => {
  expect(csvField('Xyway LFR + Topguard EQ')).toBe('Xyway LFR + Topguard EQ')
  expect(csvField('a, "b"')).toBe('"a, ""b"""')
  expect(csvField(null)).toBe('')
})

it('names the file by crop and date', () => {
  expect(csvFileName('corn', new Date(2026, 11, 8))).toBe('cpn-roi-corn-2026-12-08.csv')
})

it('says which programs are selected, in display order', () => {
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

it('lists a program’s products with the prices used', () => {
  const r = result.results.find((x) => x.parts.length === 2)!
  expect(partsText(r.parts)).toMatch(/^Xyway LFR: 10\.5 fl oz at \$1\.5118\/fl oz \(default\); /)
  const part = r.parts[0]!
  expect(partsText([{ ...part, uses: 2, price_source: 'user' }])).toMatch(
    /: 2 × 10\.5 fl oz at .* \(yours\)$/,
  )
  expect(partsText([{ ...part, unit: 'application', rate: 1, price: 6 }])).toBe(
    'Xyway LFR: $6.00/application (default)',
  )
  expect(partsText([{ ...part, price: null }])).toBe('Xyway LFR: no price')
  const [header, first] = resultsCsv(result)
    .trimEnd()
    .split('\r\n')
    .map((l) => l.split(','))
  expect(header).toEqual(
    expect.arrayContaining(['products', 'default_price_change_percent', 'products_version']),
  )
  expect(first![header!.indexOf('products_version')]).toBe(result.products_version)
})

it('starts with the mark that tells Excel it is UTF-8', () => {
  const csv = resultsCsv(result)
  expect(csv.startsWith('\uFEFFprogram,')).toBe(true)
  expect(csv.lastIndexOf('\uFEFF')).toBe(0)
})
