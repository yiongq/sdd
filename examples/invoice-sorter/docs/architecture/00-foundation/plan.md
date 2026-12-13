# 00-foundation · plan

## 当前 / 需要你
当前：无，00 已验收（Status: implemented）。
需要你：无

## 步骤
- [x] 1. 安装依赖，`lefthook install`，把四个占位门禁（format:check、lint、typecheck、test）接上真实工具，提交 lockfile；接上真实工具后跑 `--measure`
  - [x] 1.1 跑 `python3 .sdd/spec-check.py --measure`，把它给的一行建议和 config 片段请 owner 确认
  - [x] 1.2 确认后写进 `.sdd/config.json`；装了钩子的再改钩子；单独一个提交
- [x] 2. 先写验收 3 到 6 的测试，看到它们红；再实现 `scan`：Provider 接口、records.jsonl 写入、sha256 去重、失败记录
- [x] 3. 跑项目的检查和 `python3 .sdd/spec-check.py`；新上下文里独立评审，带证据的问题修掉
- [x] 4. owner 验收 → 改 Status

## 交接
2026-10-23：00 全部完成，owner 已验收。下一份是 01（汇总与归档）。

## Open
（无）
