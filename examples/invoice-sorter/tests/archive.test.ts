import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { archive } from '../src/archive.ts'
import { scan } from '../src/scan.ts'
import { invoice, makeDir, sha, tableProvider } from './helpers.ts'

const table = {
  'a.pdf': invoice('INV-0001', 100, '2026-03-05'),
  'b.pdf': invoice('INV-0002', 250.5, '2026-03-18'),
  'c.pdf': invoice('INV-0003', 80, '2026-04-02'),
}

// 目录里的文件名，排好序再比
const ls = async (path: string): Promise<string[]> => (await readdir(path)).sort()

describe('archive', () => {
  it('01 验收 5: 按月复制，原件前后哈希一致', async () => {
    const dir = await makeDir({ 'a.pdf': 'a', 'b.pdf': 'b', 'c.pdf': 'c' })
    await scan(dir, tableProvider(table))
    await archive(dir)
    expect(await ls(join(dir, 'archive', '2026-03'))).toEqual(['a.pdf', 'b.pdf'])
    expect(await ls(join(dir, 'archive', '2026-04'))).toEqual(['c.pdf'])
    expect(sha(await readFile(join(dir, 'a.pdf'), 'utf8')).slice(0, 8)).toBe('ca978112')
  })

  it('01 验收 6: 重复的那份原件不进归档', async () => {
    const dir = await makeDir({ 'a.pdf': 'a', 'a-again.pdf': 'a, scanned again' })
    await scan(dir, tableProvider({ 'a.pdf': table['a.pdf'], 'a-again.pdf': table['a.pdf'] }))
    const { copied } = await archive(dir)
    expect(copied).toBe(1)
    expect(await ls(join(dir, 'archive', '2026-03'))).toEqual(['a-again.pdf'])
  })

  it('01 验收 7: 目标位置已有同名文件时不覆盖，加序号', async () => {
    const dir = await makeDir({ 'a.pdf': 'a' })
    await scan(dir, tableProvider({ 'a.pdf': table['a.pdf'] }))
    await mkdir(join(dir, 'archive', '2026-03'), { recursive: true })
    await writeFile(join(dir, 'archive', '2026-03', 'a.pdf'), 'an older invoice')
    await archive(dir)
    expect(await ls(join(dir, 'archive', '2026-03'))).toEqual(['a-2.pdf', 'a.pdf'])
    expect(await readFile(join(dir, 'archive', '2026-03', 'a.pdf'), 'utf8')).toBe('an older invoice')
  })
})
