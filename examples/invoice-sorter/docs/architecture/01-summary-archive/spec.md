# 01 · 汇总与归档

Status: ready
Tier: standard — 改了识别结果 JSON 的格式，Excel 和归档都依赖它
Phase: 1
Changes: 00 §落盘格式（增补）
Approved: ready · 2026-10-27 · 「一页我看完了，01 改 ready」· 对话

## 给你看的一页
做什么：同一张发票扫两次只算一次；每月汇总成一个 Excel；原件按月复制归档
你会看到：
- 扫描出的每条记录多两个字段：发票所属的月份，和用来判重的键。老字段一个不变。
- 新命令 `invoice-sorter summarize <dir>`：每个月一个 Excel，放在 `<dir>/.invoice/summary/` 下，文件名像 `2026-03.xlsx`。
- 新命令 `invoice-sorter archive <dir>`：把原件复制到 `<dir>/archive/2026-03/` 这样的月份目录里。
不做：不监听文件夹（阶段 2）；不删除、不移动任何原件；不处理外币。
代价和已知限制：
- 判重靠「发票号 + 金额」，识别把其中一个读错一位就会漏判：结果是 Excel 里多一行，不会少发票。
- 老记录没有新字段，汇总时现算，不回写。
- 重复运行 `archive` 会多出 `-2` 这样的副本，本期不处理。
要你定的：3 张卡，都标了推荐；有 1 张选错难退（重复怎么判）
怎么算做完：
1. 新扫描出来的记录都带月份和判重键（验收 1）
2. 三月和四月的发票各放几张，得到两个 Excel，各自只含自己那个月（验收 2）
3. 同一张发票换个文件名放两次，Excel 里只有一行（验收 3）
4. 扫不出来的文件不进 Excel，命令会说跳过了几个（验收 4）
5. 归档后原目录里的 PDF 一个没少、一个没变，归档目录里有按月份放好的副本（验收 5）
6. 重复的那份不进归档（验收 6）
7. 归档遇到重名文件时不覆盖，在文件名后加序号（验收 7）
8. 打开 Excel，金额列是金额格式，选中能直接求和（验收 8）
9. 用真发票和真 key 走一遍 scan、summarize、archive，和手工记的账一致（验收 9）

## 对 00 的增补
对 00 的「落盘格式」只加不减：每条 `InvoiceRecord` 另有两个字段，00 定下的字段名、含义、类型都不变。

- `month: string`：发票日期所在的月份，写成 `YYYY-MM`，取 `date` 的前 7 个字符。
- `dedupKey: string`：判重用的键，写成 `<发票号>|<金额，两位小数>`，比如 `INV-0042|1200.00`。
- 失败的记录（`status` 是 `failed`）这两个字段写空字符串。
- 老记录（01 之前扫出来的）没有这两个字段：读取时按上面的规则现算，不改写 `records.jsonl`。

## 外部依据
- ExcelJS 能创建工作簿、加工作表和行，并用 `workbook.xlsx.writeFile(文件名)` 写成 .xlsx 文件。来源：https://github.com/exceljs/exceljs
- Node 的 `fs.copyFile` 加上 `COPYFILE_EXCL` 标志后，目标文件已存在就会失败，而不是覆盖。来源：https://nodejs.org/api/fs.html（`fs.copyFile` 一节）

## 接口
```ts
// src/summarize.ts
export function dedupe(records: InvoiceRecord[]): InvoiceRecord[]
export function summarize(dir: string): Promise<{ files: string[]; skipped: number }>

// src/archive.ts
export function archive(dir: string): Promise<{ copied: number }>

// src/records.ts（改动）：读取时补齐老记录缺的字段
export function readRecords(dir: string): Promise<InvoiceRecord[]>
```

## 一直要成立的规矩
- `summarize` 和 `archive` 只读 `records.jsonl` 和原件，不改它们。
- 同一个 `dedupKey` 的多条记录里，只有 `extractedAt` 最早的一条进 Excel 和归档。
- 删掉 `.invoice/summary/` 和 `archive/` 再重跑，Excel 里的行和归档里的文件都和原来一样。
- 归档遇到已有的同名文件，不覆盖。

## 验收标准
1. `scan` 写出的每条记录都带 `month` 和 `dedupKey`，00 的字段不变
2. `summarize` 每个月生成一个 `YYYY-MM.xlsx`，只含该月的发票
3. 发票号和金额都相同的两条记录（文件名不同），Excel 里只有一行，两条记录在 `records.jsonl` 里都还在
4. `status` 是 `failed` 的记录不进 Excel，命令的输出里写明跳过了几条
5. `archive` 把原件复制到 `archive/YYYY-MM/`，输入目录里每个 PDF 的哈希前后一致
6. 重复的那份原件不进归档，只归 `extractedAt` 最早的一份
7. 目标位置已有同名文件时不覆盖，在文件名后加 `-2`、`-3`
8. 打开生成的 Excel，金额列是金额格式，选中能直接求和（人工）
9. 用真发票和真 key 走一遍 `scan`、`summarize`、`archive`，Excel 和手工记的账一致（live）

## 开放问题
（无）

## 修订记录
从 ready 起每次改动记一行：日期 · 哪一节 · 为什么 · 相关的提交号或 PR 号。
- 2026-10-30 · 验收标准 7 · 澄清：写明重名时在文件名后加 `-2`、`-3`（原来只写了「不覆盖」）· PR #4
- 2026-10-30 · 开放问题 · 外币发票、重复运行 `archive` 这两件要等 01 验收之后才有依据，不属于这份 spec 要解决的，挪进总参考的「以后再说」，这里不再留 · PR #4
