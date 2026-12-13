# 00-foundation · plan
<!-- sdd-note: plan 的固定结构见 lite/plan.md 的说明。第 1 步和最后一步的字面保持不变；中间的步骤按 spec 拆，步数不同就顺延编号。 -->

## 当前 / 需要你
当前：spec 还是 draft，等 owner 批。
需要你：批 ready。请回一句点名这份的话，比如「00 改 ready」。

## 步骤
- [ ] 1. 安装依赖，`lefthook install`，把四个占位门禁（format:check、lint、typecheck、test）接上真实工具，提交 lockfile；接上真实工具并获准后跑 `--measure`
  - [ ] 1.1 确认允许在本机执行全部项目检查和测试后，再跑 `python3 .sdd/spec-check.py --measure`，把它给的一行建议和 config 片段请 owner 确认
  - [ ] 1.2 确认后写进 `.sdd/config.json`；装了钩子的再改钩子；单独一个提交
- [ ] 2. {{sdd:step_2}}
- [ ] 3. 跑项目的检查和 `python3 .sdd/spec-check.py`；新上下文里独立评审，写评审记录，带证据的问题按细则分类处置
- [ ] 4. owner 验收 → 改 Status

## 交接
（还没有。每次停下前重写，只留最新一条：日期、已完成、半成品（代码停在什么状态）、下一步。）

## Open
（无）
