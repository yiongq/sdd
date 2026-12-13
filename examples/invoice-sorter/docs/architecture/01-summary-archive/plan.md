# 01-summary-archive · plan

## 当前 / 需要你
当前：实现和独立评审都做完了（评审记录在 log.md），只剩 owner 验收。
需要你：验收。请照 spec 开头「怎么算做完」在真应用上走一遍，尤其是（人工）的验收 8 和（live）的验收 9；走完回一句点名这份的话，比如「01 验收通过，改 implemented」。

## 步骤
- [x] 1. 先写验收 1 到 7 的测试，跑一次全红，单独提交
- [x] 2. `scan` 加上 `month` 和 `dedupKey`（验收 1）；`summarize`：按月分文件、判重、跳过失败记录（验收 2 到 4）
- [x] 3. `archive`：按月复制、重复的不归、重名不覆盖（验收 5 到 7）
- [x] 4. 跑项目的检查和 `python3 .sdd/spec-check.py`；新上下文里独立评审，写评审记录，带证据的问题修掉
- [ ] 5. owner 验收 → 改 Status

## 交接
2026-10-30：1 到 4 已完成，评审通过（log.md 里有记录）。下一步是第 5 步，等 owner 验收。验收通过后：把 spec 的 Status 改成 implemented 并加 Approved 行，同时改总参考里这一阶段的状态，再用 `--index` 重新生成 docs/README.md。

## Open
（无）
