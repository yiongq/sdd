import { appendFile, mkdir, readFile } from 'node:fs/promises'
import { join } from 'node:path'
import type { Fields } from './provider.ts'

export interface InvoiceRecord extends Fields {
  source: string // 相对输入目录的路径
  sha256: string
  extractedAt: string
  status: 'ok' | 'failed'
  error?: string
  // 01 增补的两个字段：老记录里没有，读取时补齐
  month: string
  dedupKey: string
}

export const recordsPath = (dir: string): string => join(dir, '.invoice', 'records.jsonl')

export function deriveFields(r: Pick<InvoiceRecord, 'status' | 'date' | 'invoiceNo' | 'amount'>) {
  if (r.status === 'failed') return { month: '', dedupKey: '' }
  return { month: r.date.slice(0, 7), dedupKey: `${r.invoiceNo}|${r.amount.toFixed(2)}` }
}

export async function readRecords(dir: string): Promise<InvoiceRecord[]> {
  let text: string
  try {
    text = await readFile(recordsPath(dir), 'utf8')
  } catch {
    return []
  }
  return text
    .split('\n')
    .filter(Boolean)
    .map((line) => {
      const r = JSON.parse(line) as InvoiceRecord
      return r.month === undefined ? { ...r, ...deriveFields(r) } : r
    })
}

export async function appendRecord(dir: string, record: InvoiceRecord): Promise<void> {
  await mkdir(join(dir, '.invoice'), { recursive: true })
  await appendFile(recordsPath(dir), JSON.stringify(record) + '\n')
}
