# 00 · foundation
<!-- sdd-note: 新项目的第一份 spec（sdd init 写它，Status 先是 draft）。动笔前先做调研：要选的技术、要接的外部服务，各查一手来源，结论写进「外部依据」。只定「之后改不起的东西」（接口、存盘格式、目录结构、安全边界），别的留给后面的阶段。这份 spec 的写法同 spec.md，heavy 项目的 Tier 写 heavy；这里写的是 00 特有的起点。 -->

Status: draft
Tier: {{sdd:tier}} — {{sdd:tier_reason}}
Phase: 0

## 给你看的一页
<!-- sdd-note: 整节不超过 40 行，全用平常话，不出现代号（「要你定的」那一行除外）；「怎么算做完」每条标（验收 N）。 -->
做什么：只定之后改不起的东西：{{sdd:foundation_items}}
你会看到：{{sdd:you_will_see}}
不做：{{sdd:not_doing}}，这些留给后面的阶段
代价和已知限制：{{sdd:costs}}
要你定的：{{sdd:cards}}
怎么算做完：
1. 四个门禁（format:check、lint、typecheck、test）都接上了真实工具，在干净的检出上全部通过，不再是占位输出（验收 1）
2. {{sdd:done_2}}（验收 2）

## 外部依据
<!-- sdd-note: 调研的结论，每条带一手来源的链接，规矩见 skill 的 references/research.md。heavy 的项目改成指向 evidence.md 里的 E 编号条目。 -->
{{sdd:evidence}}

## 接口
<!-- sdd-note: 真实签名，放进代码块，只写之后改不起的部分。 -->
{{sdd:interface}}

## 一直要成立的规矩
- {{sdd:invariant_1}}

## 验收标准
<!-- sdd-note: 编号 1. 2. 3. 顺延。第 1 条固定，因为 plan 第 1 步就是接上真实工具；其余按上面的「怎么算做完」展开。只能人看的标（人工），要真 key、真花钱的标（live）。 -->
1. 四个门禁（format:check、lint、typecheck、test）都接上了真实工具，在干净的检出上全部通过，不再是占位输出（人工）
2. {{sdd:acceptance_2}}

## 开放问题
（无）

## 修订记录
从 ready 起每次改动记一行：日期 · 哪一节 · 为什么 · 相关的提交号或 PR 号。
