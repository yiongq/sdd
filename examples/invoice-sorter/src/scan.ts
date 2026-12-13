import { createHash } from 'node:crypto'
import { readdir, readFile } from 'node:fs/promises'
import { join } from 'node:path'
import type { Provider } from './provider.ts'
import { appendRecord, deriveFields, readRecords, type InvoiceRecord } from './records.ts'

export function requireApiKey(env: NodeJS.ProcessEnv): string {
  const key = env.ANTHROPIC_API_KEY
  if (!key) throw new Error('没有找到 ANTHROPIC_API_KEY：请先在环境变量里设置它，再运行 scan。')
  return key
}

export async function scan(
  dir: string,
  provider: Provider,
): Promise<{ added: number; failed: number; exitCode: number }> {
  const known = new Set((await readRecords(dir)).map((r) => r.sha256))
  const names = (await readdir(dir)).filter((n) => n.toLowerCase().endsWith('.pdf')).sort()
  let added = 0
  let failed = 0
  for (const name of names) {
    const bytes = await readFile(join(dir, name)) // 只读，不改原件
    const sha256 = createHash('sha256').update(bytes).digest('hex')
    if (known.has(sha256)) continue
    const base = { source: name, sha256, extractedAt: new Date().toISOString() }
    let record: InvoiceRecord
    try {
      const fields = await provider.extract(new Uint8Array(bytes), { filename: name })
      record = { ...fields, ...base, status: 'ok', ...deriveFields({ ...fields, status: 'ok' }) }
    } catch (err) {
      failed++
      const empty = { seller: '', amount: 0, date: '', invoiceNo: '', confidence: 0 }
      record = { ...empty, ...base, status: 'failed', error: String(err), month: '', dedupKey: '' }
    }
    await appendRecord(dir, record)
    known.add(sha256)
    added++
  }
  return { added, failed, exitCode: failed > 0 ? 1 : 0 }
}
