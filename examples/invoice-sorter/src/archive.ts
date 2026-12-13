import { constants } from 'node:fs'
import { copyFile, mkdir } from 'node:fs/promises'
import { basename, extname, join } from 'node:path'
import { readRecords } from './records.ts'
import { dedupe } from './summarize.ts'

export async function archive(dir: string): Promise<{ copied: number }> {
  const records = dedupe((await readRecords(dir)).filter((r) => r.status === 'ok'))
  for (const r of records) {
    const target = join(dir, 'archive', r.month)
    await mkdir(target, { recursive: true })
    await copyWithoutOverwrite(join(dir, r.source), target, basename(r.source))
  }
  return { copied: records.length }
}

// 目标位置已有同名文件时不覆盖：在文件名后加 -2、-3
async function copyWithoutOverwrite(src: string, targetDir: string, name: string): Promise<void> {
  const ext = extname(name)
  const stem = basename(name, ext)
  for (let n = 1; ; n++) {
    const candidate = join(targetDir, n === 1 ? name : `${stem}-${n}${ext}`)
    try {
      await copyFile(src, candidate, constants.COPYFILE_EXCL)
      return
    } catch (err) {
      if ((err as NodeJS.ErrnoException).code !== 'EEXIST') throw err
    }
  }
}
