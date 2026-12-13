由 spec-check --index 生成，勿手改

# 入口页

## 规格一览

- [00](architecture/00-foundation/spec.md) · implemented · 00 · 地基：扫描发票，识别成记录 · 需要你：无
- [01](architecture/01-summary-archive/spec.md) · ready · 同一张发票扫两次只算一次；每月汇总成一个 Excel；原件按月复制归档 · 需要你：验收。请照 spec 开头「怎么算做完」在真应用上走一遍，尤其是（人工）的验收 8 和（live）的验收 9；走完回一…

## 被改过的节

- 00 §落盘格式 ← 01
  实现位置：src/records.ts → InvoiceRecord
