import { createHash } from 'node:crypto'
import { mkdtemp, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import type { Fields, Provider } from '../src/provider.ts'

export async function makeDir(files: Record<string, string>): Promise<string> {
  const dir = await mkdtemp(join(tmpdir(), 'invoice-'))
  for (const [name, content] of Object.entries(files)) await writeFile(join(dir, name), content)
  return dir
}

export const sha = (content: string): string => createHash('sha256').update(content).digest('hex')

export function invoice(invoiceNo: string, amount: number, date: string): Fields {
  return { seller: '示例公司', amount, date, invoiceNo, confidence: 0.99 }
}

// 按文件名返回事先写好的识别结果；值是 'fail' 的文件抛错，模拟损坏的 PDF
export function tableProvider(table: Record<string, Fields | 'fail'>): Provider {
  return {
    async extract(_pdf, hint) {
      const hit = table[hint.filename]
      if (hit === undefined || hit === 'fail') throw new Error(`无法识别 ${hint.filename}`)
      return hit
    },
  }
}
