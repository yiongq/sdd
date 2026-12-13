# 00 · 地基：扫描发票，识别成记录

Status: implemented
Tier: lite — 单个模块里的新功能，识别结果的文件目前只有 scan 这一条命令自己读
Phase: 0
Changed by: 01（§落盘格式）
Approved: ready · 2026-10-20 · 「00 改 ready」· 对话
Approved: implemented · 2026-10-23 · 「00 的验收我都走过了，00 改 implemented」· 对话

## 做什么
`invoice-sorter scan <dir>`：把目录里每个 PDF 发票识别成一条记录（抬头、金额、日期、发票号），追加写到 `<dir>/.invoice/records.jsonl`。识别走可替换的 Provider 接口，第一个实现用 Claude 的 PDF 识别。

不做：不去重（同一张发票扫两次先不管）、不生成 Excel、不归档、不监听文件夹。这些留给后面的阶段。

## 定下的事
- 识别走 Provider 接口，不写死一种实现：以后换模型、换厂商只换实现。
- 结果先落 JSONL，原件只读：Excel 和归档以后都从记录生成，随时能重建。

## 外部依据
- Claude API 能直接收 PDF：用 `document` 内容块，base64 发送；整个请求最大 32 MB，加密或带密码的 PDF 不行。来源：https://platform.claude.com/docs/en/build-with-claude/pdf-support

## 接口
```ts
export interface Provider {
  extract(pdf: Uint8Array, hint: { filename: string }): Promise<Fields>
}
export interface Fields {
  seller: string
  amount: number
  date: string // YYYY-MM-DD
  invoiceNo: string
  confidence: number // 0 到 1
}
```

### 落盘格式
`records.jsonl` 每行一条 `InvoiceRecord`：识别出的 `Fields`，加上 `source`（相对输入目录的路径）、`sha256`（原件内容的哈希）、`extractedAt`、`status`（`ok` 或 `failed`）。同一个 `sha256` 只记一条。识别失败的文件也记一条，`status` 是 `failed`，`error` 里写原因。

```ts
export interface InvoiceRecord extends Fields {
  source: string
  sha256: string
  extractedAt: string
  status: 'ok' | 'failed'
  error?: string
}
```

实现位置：src/records.ts → InvoiceRecord

## 验收标准
1. 四个门禁（format:check、lint、typecheck、test）都接上了真实工具，在干净的检出上全部通过，不再是占位输出（人工）
2. 放 3 张真实发票跑 scan，records.jsonl 有 3 行，字段和发票上一致（live）
3. 再跑一次，仍是 3 行
4. 放一张损坏的 PDF，其余文件照常识别，损坏的那条标 failed，命令的退出码不是 0
5. 扫描前后，目录里每个 PDF 的哈希完全一致
6. 没有设置 API key 时，报一句看得懂的话，不崩出调用栈

## 开放问题
（无）

## 修订记录
从 ready 起每次改动记一行：日期 · 哪一节 · 为什么 · 相关的提交号或 PR 号。
- 2026-10-21 · 验收标准 4 · 收紧：补上「退出码不是 0」（原来只写了标 failed）· PR #2
