import { readdir, readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { readRecords } from '../src/records.ts'
import { requireApiKey, scan } from '../src/scan.ts'
import { invoice, makeDir, sha, tableProvider } from './helpers.ts'

const three = { 'a.pdf': 'a', 'b.pdf': 'b', 'c.pdf': 'c' }
const table = {
  'a.pdf': invoice('INV-0001', 100, '2026-03-05'),
  'b.pdf': invoice('INV-0002', 250.5, '2026-03-18'),
  'c.pdf': invoice('INV-0003', 80, '2026-04-02'),
}

describe('scan', () => {
  it('00 验收 3: 再扫一遍仍是 3 行', async () => {
    const dir = await makeDir(three)
    await scan(dir, tableProvider(table))
    await scan(dir, tableProvider(table))
    const rows = await readRecords(dir)
    expect(rows.map((r) => [r.source, r.sha256.slice(0, 8)])).toEqual([
      ['a.pdf', 'ca978112'],
      ['b.pdf', '3e23e816'],
      ['c.pdf', '2e7d2c03'],
    ])
  })

  it('00 验收 4: 损坏的 PDF 标 failed，其余照常识别，退出码不是 0', async () => {
    const dir = await makeDir({ 'a.pdf': 'a', 'broken.pdf': 'not a pdf' })
    const result = await scan(dir, tableProvider({ 'a.pdf': table['a.pdf'], 'broken.pdf': 'fail' }))
    const rows = await readRecords(dir)
    expect(rows.map((r) => [r.source, r.status])).toEqual([
      ['a.pdf', 'ok'],
      ['broken.pdf', 'failed'],
    ])
    expect(result.exitCode).toBe(1)
  })

  it('00 验收 5: 扫描前后目录里每个 PDF 的哈希不变', async () => {
    const dir = await makeDir(three)
    await scan(dir, tableProvider(table))
    const names = (await readdir(dir)).filter((n) => n.endsWith('.pdf')).sort()
    expect(names).toEqual(['a.pdf', 'b.pdf', 'c.pdf'])
    const hashes = await Promise.all(names.map(async (n) => sha(await readFile(join(dir, n), 'utf8'))))
    expect(hashes.map((h) => h.slice(0, 8))).toEqual(['ca978112', '3e23e816', '2e7d2c03'])
  })

  it('00 验收 6: 没有 API key 时报一句看得懂的话', () => {
    expect(() => requireApiKey({})).toThrow('ANTHROPIC_API_KEY')
  })

  it('01 验收 1: 新记录带 month 和 dedupKey，00 的字段不变', async () => {
    const dir = await makeDir({ 'a.pdf': 'a' })
    await scan(dir, tableProvider({ 'a.pdf': table['a.pdf'] }))
    const [row] = await readRecords(dir)
    expect(row).toMatchObject({
      seller: '示例公司',
      amount: 100,
      date: '2026-03-05',
      invoiceNo: 'INV-0001',
      confidence: 0.99,
      source: 'a.pdf',
      status: 'ok',
      month: '2026-03',
      dedupKey: 'INV-0001|100.00',
    })
  })
})
