# invoice-sorter · 架构总览

## 给你看的一页

invoice-sorter 是一个命令行小工具：你把当月收到的 PDF 发票放进一个文件夹，它帮你识别、汇总、归档。

它由五块组成，各管一件事：
- 识别：把一个 PDF 交给识别服务，拿回抬头、金额、日期、发票号。
- 记录：把每张发票存成一行，放在文件夹里的 `.invoice/records.jsonl`。这是唯一的真相，后面的 Excel 和归档都从它生成。
- 扫描：逐个看文件夹里的 PDF，没见过的才去识别，识别失败的也记一行，不拖累别的文件。
- 汇总：同一张发票只留一份，每个月生成一个 Excel。
- 归档：把原件按月份复制到 `archive/` 下，不覆盖已有的文件。

一次典型的使用：先扫描，文件夹里多出 `.invoice/records.jsonl`；再汇总，`.invoice/summary/` 里多出每月一个 Excel；最后归档，`archive/` 下多出按月份放好的副本。原件始终没动过。

Excel 和归档是随时可以删掉重建的，不用担心弄坏；记录文件才是要留好的。

## 模块和边界

| 模块 | 管什么 | 不管什么 | 代码在哪 |
|---|---|---|---|
| 识别（Provider） | 定义「把一个 PDF 变成抬头、金额、日期、发票号」的接口 | 怎么调模型、重试、限流（实现由调用方传进来） | `src/provider.ts` |
| 记录（records） | 一条记录的格式；`records.jsonl` 的读写；读老记录时补上缺的 `month` 和 `dedupKey` | 识别、判重、生成 Excel | `src/records.ts` |
| 扫描（scan） | 遍历目录里的 PDF，算 sha256，已经见过的跳过，调识别，追加记录，失败记一行，给出退出码 | 判重（这里只按文件内容跳过同一份文件）、汇总、归档 | `src/scan.ts` |
| 汇总（summarize） | 判重（`dedupe`：同一个 `dedupKey` 留最早的一条），按月生成 Excel | 改 `records.jsonl`；复制原件 | `src/summarize.ts` |
| 归档（archive） | 按月把原件复制到 `archive/YYYY-MM/`，重名加序号 | 改原件；生成 Excel | `src/archive.ts` |

命令行入口（读参数、挑识别实现）和调用 Claude 的识别实现，示例仓库里没有放，见 README。

## 数据流

扫描：
1. 读输入目录里扩展名是 `.pdf` 的文件，只看这一层，按文件名排序。
2. 每个文件算 sha256；`records.jsonl` 里已经有同一个 sha256 的就跳过，所以重扫不会重复识别。
3. 其余的交给识别，成功记 `status: ok`，抛错记 `status: failed` 并写下原因；每个文件追加一行。
4. 有失败时命令的退出码是 1，其余文件照常处理。

汇总和归档（两条命令互不依赖，都只读记录文件）：
1. `readRecords` 读 `records.jsonl`；01 之前扫出来的老记录没有 `month`、`dedupKey`，读的时候现算，不改文件。
2. 只留 `status: ok` 的记录，再判重：同一个 `dedupKey`（发票号加金额）只留 `extractedAt` 最早的一条。
3. 汇总写 `.invoice/summary/YYYY-MM.xlsx`；归档把原件复制到 `archive/YYYY-MM/<原文件名>`，目标已有同名文件时在名字后加 `-2`、`-3`。

## 结构图

```
 原件 *.pdf（只读）
    │ readFile：算 sha256，把字节交给识别
    ▼
 [scan] ──PDF 字节──► [Provider] ──► Claude 接口     ┆ 虚线右边的
    │      ◄──识别结果──┘                             ┆ 内容不可信
    │ appendRecord
    ▼
 .invoice/records.jsonl ◄──读写、补齐老记录── [records]
    │
    ├──► [summarize] 判重 ──► .invoice/summary/YYYY-MM.xlsx
    │
    └──► [archive]   判重 ──► archive/YYYY-MM/（从原件复制，不覆盖）
```

## 技术栈

| 技术 | 版本 | 为什么选 | 在哪定的 |
|---|---|---|---|
| TypeScript | ^5.9.0 | 识别结果和记录的格式用类型写在接口里，`tsc --noEmit` 当类型检查的门禁 | docs/decisions.md R1 |
| Node.js | 22.12 及以上 | init 时本机已有 Node 22；下限写在 `package.json` 的 `engines` | docs/decisions.md R1 |
| pnpm | 10.0.0 | `packageManager` 里固定了版本，CI 的 pnpm/action-setup 读它 | docs/decisions.md R1 |
| prettier、oxlint、vitest | ^3.0.0、^1.0.0、^4.0.0 | 格式检查、lint、测试三道门禁；vitest 在 CI 里输出 JSON 报告，给 spec-check 对验收和用例 | docs/decisions.md R1 |
| ExcelJS | ^4.4.0 | 能直接创建工作簿、写 `.xlsx`，用户不用装 Excel 就能生成；金额列用金额格式 | 01 §外部依据 |
| Claude 的 PDF 识别接口 | 接口没有版本号；单个请求最大 32 MB，加密或带密码的 PDF 不行 | 能直接收 PDF，不用自己解析版面 | docs/decisions.md R2；00 §外部依据 |

## 信任边界

- 原件（输入目录里的 PDF）：只读。代码对原件只有 `readFile` 和归档时的 `copyFile`，写只发生在 `.invoice/` 和 `archive/` 下。由 test 门禁里的「00 验收 5」「01 验收 5」守。
- PDF 里的内容和识别服务的返回：不可信。识别结果只当数据写进 `records.jsonl`，不当指令用，没有代码会按识别出的文字去做别的事；现在也没有校验字段的范围（比如金额是不是负数）。
- API key：只从环境变量 `ANTHROPIC_API_KEY` 读（`requireApiKey`），不进仓库，不进日志；`.gitignore` 挡住了 `.env`，其余靠评审。
- `records.jsonl`：本机文件，读的时候信任它。手改坏了一行，`JSON.parse` 会抛错，命令停下，不会悄悄跳过。

## 术语

| 词 | 意思 |
|---|---|
| 记录 | `records.jsonl` 里的一行，格式是 `InvoiceRecord`，一份识别出的发票加上来源文件、内容哈希、识别时间和状态 |
| 判重键（`dedupKey`） | `<发票号>\|<金额，两位小数>`；键相同就当成同一张发票 |
| Provider | 把一个 PDF 变成抬头、金额、日期、发票号的接口，换模型或换厂商只换它的实现 |
| 归档 | 把原件按发票月份复制到 `archive/YYYY-MM/`，是复制，不是移动 |

## 修订

- 2026-10-19 · 建立 · init 时先写技术栈表，其余各节等 00 做完再补 · 00-foundation
- 2026-10-23 · 补上模块和边界、数据流、结构图、信任边界、术语 · 00 验收通过，识别、记录、扫描三块有了 · 00-foundation
- 2026-10-30 · 加入汇总和归档两块 · 01 的实现完成，等 owner 验收 · 01-summary-archive
