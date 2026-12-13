import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'
import ExcelJS from 'exceljs'
import { readRecords, type InvoiceRecord } from './records.ts'

// 同一个 dedupKey 只留 extractedAt 最早的一条
export function dedupe(records: InvoiceRecord[]): InvoiceRecord[] {
  const first = new Map<string, InvoiceRecord>()
  for (const r of records) {
    const prev = first.get(r.dedupKey)
    if (!prev || r.extractedAt < prev.extractedAt) first.set(r.dedupKey, r)
  }
  return records.filter((r) => first.get(r.dedupKey) === r)
}

export async function summarize(dir: string): Promise<{ files: string[]; skipped: number }> {
  const all = await readRecords(dir)
  const ok = all.filter((r) => r.status === 'ok')
  const byMonth = new Map<string, InvoiceRecord[]>()
  for (const r of dedupe(ok)) byMonth.set(r.month, [...(byMonth.get(r.month) ?? []), r])

  const outDir = join(dir, '.invoice', 'summary')
  await mkdir(outDir, { recursive: true })
  const files: string[] = []
  for (const month of [...byMonth.keys()].sort()) {
    const workbook = new ExcelJS.Workbook()
    const sheet = workbook.addWorksheet(month)
    sheet.columns = [
      { header: '发票号', key: 'invoiceNo', width: 16 },
      { header: '抬头', key: 'seller', width: 28 },
      { header: '金额', key: 'amount', width: 14, style: { numFmt: '#,##0.00' } },
      { header: '日期', key: 'date', width: 12 },
      { header: '来源文件', key: 'source', width: 30 },
    ]
    for (const r of byMonth.get(month) ?? []) sheet.addRow(r)
    const file = join(outDir, `${month}.xlsx`)
    await workbook.xlsx.writeFile(file)
    files.push(file)
  }
  return { files, skipped: all.length - ok.length }
}
