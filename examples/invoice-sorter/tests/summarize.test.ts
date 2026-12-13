import { basename } from 'node:path'
import ExcelJS from 'exceljs'
import { describe, expect, it } from 'vitest'
import { readRecords } from '../src/records.ts'
import { scan } from '../src/scan.ts'
import { summarize } from '../src/summarize.ts'
import { invoice, makeDir, tableProvider } from './helpers.ts'

// 读回 Excel 第一张表的「发票号」列（跳过表头）
async function invoiceNos(file: string): Promise<string[]> {
  const workbook = new ExcelJS.Workbook()
  await workbook.xlsx.readFile(file)
  const out: string[] = []
  workbook.worksheets[0].eachRow((row, n) => {
    if (n > 1) out.push(String(row.getCell('A').value))
  })
  return out
}

describe('summarize', () => {
  it('01 验收 2: 每个月一个 Excel，只含该月的发票', async () => {
    const dir = await makeDir({ 'a.pdf': 'a', 'b.pdf': 'b', 'c.pdf': 'c' })
    await scan(
      dir,
      tableProvider({
        'a.pdf': invoice('INV-0001', 100, '2026-03-05'),
        'b.pdf': invoice('INV-0002', 250.5, '2026-03-18'),
        'c.pdf': invoice('INV-0003', 80, '2026-04-02'),
      }),
    )
    const { files } = await summarize(dir)
    expect(files.map((f) => basename(f))).toEqual(['2026-03.xlsx', '2026-04.xlsx'])
    expect(await invoiceNos(files[0])).toEqual(['INV-0001', 'INV-0002'])
    expect(await invoiceNos(files[1])).toEqual(['INV-0003'])
  })

  it('01 验收 3: 同一张发票放两次，Excel 里只有一行', async () => {
    const dir = await makeDir({ 'a.pdf': 'a', 'a-again.pdf': 'a, scanned again' })
    const same = invoice('INV-0001', 100, '2026-03-05')
    await scan(dir, tableProvider({ 'a.pdf': same, 'a-again.pdf': same }))
    const { files } = await summarize(dir)
    expect(await invoiceNos(files[0])).toEqual(['INV-0001'])
    expect(await readRecords(dir)).toHaveLength(2)
  })

  it('01 验收 4: 失败的记录不进 Excel，并说明跳过了几条', async () => {
    const dir = await makeDir({ 'a.pdf': 'a', 'broken.pdf': 'not a pdf' })
    await scan(dir, tableProvider({ 'a.pdf': invoice('INV-0001', 100, '2026-03-05'), 'broken.pdf': 'fail' }))
    const { files, skipped } = await summarize(dir)
    expect(skipped).toBe(1)
    expect(await invoiceNos(files[0])).toEqual(['INV-0001'])
  })
})
