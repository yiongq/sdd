# {{sdd:goal}}
<!-- sdd-note: 标题：docs/features/<目标>/ 下只写目标名；开了路线图、放在 docs/architecture/NN-<目标>/ 下的，写成 `NN · 目标名`，并在 Tier 行下加一行 `Phase: N`。owner 批准 ready 之后，agent 在 Tier 行下加 `Approved: ready · YYYY-MM-DD · 「逐字原话」 · 出处`。lite 的 spec 全文不超过 3000 字符，整份用平常话写，不单设「给你看的一页」，被否决的方案不记。 -->

Status: draft
Tier: lite — {{sdd:tier_reason}}

## 做什么
{{sdd:what}}

<!-- sdd-note: 「不做」不能和项目的「不做」冲突：lite 项目看 AGENTS.md 一句话后面的「不做：…」，有总参考的项目看它的「目标和不做」一节。冲突了就在对话里问 owner，别自己改。 -->
不做：{{sdd:not_doing}}

<!-- sdd-note: 下面这行可删：只在有外部任务书、或者 owner 给过工时的时候写，没有就整行删掉。验收照外部要求的最低范围起草，每条都要对得上任务书里的某一项，对不上的就是多做的；这一行列出多做的验收号和理由，没有就写「没有多做」；只给了工时的，写工时和装得下的依据。 -->
范围对照：{{sdd:scope_compare}}

## 定下的事
<!-- sdd-note: 哪些事问 owner、哪些 agent 自定，照 skill 的 references/modules/decisions.md「没开这个模块时」。问过 owner 的每件一句：选了什么、为什么；agent 自定的每件一行 `自定：问题 · 选了什么 · 理由`。没有就整节删掉。要问 owner 的超过 2 件，改给这份 spec 建一个 decisions.md（assets/templates/standard/decisions.md）。 -->
- {{sdd:decision_1}}

## 外部依据
<!-- sdd-note: 代码要交到别的仓库时，那边的规则文件写成「目标仓库目录名/路径」列在这里，里面的硬规则逐条抄在下面，句末写出处。这次用到外部事实（库、厂商能力、版本、价格）：自己查 3 到 6 个一手来源，每个事实写一句并附来源链接，规矩见 skill 的 references/research.md。用不到外部事实就只留下面那一句。 -->
{{sdd:evidence}}

## 接口
<!-- sdd-note: 只写新增和改动的真实签名（函数名、参数、返回类型），放进代码块。没有接口就整节删掉。想让入口页列出代码位置，单独写一行 `实现位置：路径 → 名字`。 -->
{{sdd:interface}}

## 验收标准
<!-- sdd-note: lite 一般不写「防谁和怎么定级」。这次会接收不可信的输入或内容时，在这一节前面加一节 `## 防谁和怎么定级`，两三行：防谁、不防什么、输入的上限和超了怎么办。 -->
<!-- sdd-note: 每条写一个看得见的结果，不写实现方式；编号 1. 2. 3. 顺延，不用 7a 这类子编号。只能靠人看的标（人工），要真 key、真花钱、手动跑的标（live）。界面类要写清加载中、为空、出错三种状态。 -->
1. {{sdd:acceptance_1}}
2. {{sdd:acceptance_2}}

## 开放问题
<!-- sdd-note: 每条写清「什么时候、凭什么能定」。没有就留下面那句。改成 implemented 之前，没解决的挪进 docs/later.md（standard 起是总参考的「以后再说」一节），或者写明已经定了。 -->
（无）

## 修订记录
从 ready 起每次改动记一行：日期 · 哪一节 · 为什么 · 相关的提交号或 PR 号。
