# {{sdd:spec_name}} · plan
<!-- sdd-note: 这份 plan 三档通用。标题里的名字：docs/architecture/ 下写 `NN-目标`，docs/features/ 下写目标名。plan 只放这五节：当前 / 需要你、步骤、交接、Open，heavy 再加验收矩阵（assets/templates/heavy/plan-matrix-section.md，接在文件末尾）。多出来的 `## ` 标题会被 shape 报警；项目确实要多一节，登记进 .sdd/config.json 的 plan_extra_headings。不写「开 PR」「合并 PR」这类步骤；实施、验收、评审记录写进 log.md，不写在这里。 -->

## 当前 / 需要你
<!-- sdd-note: owner 给了只管这一份 spec、有期限的授权（比如「第 2、3 步做到底，CI 绿就合」），在「当前」里加一行 `授权：范围 · 到什么时候 · 「原话」`；到期或做完就删掉这一行。 -->
<!-- sdd-note: 评审里带证据的 blocker 处置写成「交 owner」时，评审不开自动合并；在「需要你」里写一行：是哪一条、等 owner 回什么。owner 回了再合并。 -->
当前：spec 还是 draft，等 owner 批。
需要你：批 ready。请回一句点名这份的话，比如「{{sdd:spec_id}} 改 ready」。

## 步骤
<!-- sdd-note: 每步是一块能交付的东西，按验收拆。每步里先写测试、看到它失败，再写实现；子步骤编成 1.1、1.2，不重新排号。步数不同就顺延编号；最后一步的字面保持不变，脚本靠「owner 验收 → 改 Status」判断是不是在等 owner。 -->
- [ ] 1. {{sdd:step_1}}
- [ ] 2. {{sdd:step_2}}
- [ ] 3. 跑项目的检查和 `python3 .sdd/spec-check.py`；新上下文里独立评审，带证据的问题按细则分类处置
- [ ] 4. owner 验收 → 改 Status

## 交接
（还没有。每次停下前重写，只留最新一条：日期、已完成、半成品（代码停在什么状态）、下一步。）

## Open
<!-- sdd-note: 把 spec 改成 implemented 之前，这里没了结的条目要么挪进以后再说（lite 是 docs/later.md，standard 起是总参考的「以后再说」一节），要么写明已经定了；改 implemented 时这里不是「（无）」，spec-check 会报警。 -->
（无）
