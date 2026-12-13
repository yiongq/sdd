# {{sdd:spec_title}}
<!-- sdd-note: 标题：docs/architecture/NN-<目标>/ 下写 `NN · 目标名`；docs/features/<目标>/ 下只写目标名。heavy 的 spec 也用这份骨架，Tier 行写 heavy，体量上限见 spec-driven-dev.md。页头的键每个占一行，写成 `键: 值`。需要时再加这几行：`Changes:`（这份 spec 增补、替换、取代别的 spec）、`Changed by:`（别的 spec 改了这份）、`Approved:`（owner 批准后由 agent 加，格式 `Approved: ready · YYYY-MM-DD · 「逐字原话」 · 对话|PR #n|路径`）。 -->

Status: draft
Tier: {{sdd:tier}} — {{sdd:tier_reason}}
<!-- sdd-note: 开了路线图、放在 docs/architecture/ 下的 spec 才写 Phase 行，值是总参考阶段表里的阶段号；docs/features/ 下的 spec 把下面这行整行删掉。 -->
Phase: {{sdd:phase}}

## 给你看的一页
<!-- sdd-note: 「不做」不能和总参考「目标和不做」一节冲突；冲突了就出一张决策卡问 owner，别自己改。 -->
<!-- sdd-note: 这一节是 owner 批 ready 时唯一必读的，也是测试的来源。整节不超过 40 行，全用平常话，不出现 D1、E1 这类代号（「要你定的」那一行除外）。「怎么算做完」每条都标上对应的验收号，写成（验收 N），N 必须在下面「验收标准」里存在。「要你定的」怎么写，见 skill 的 references/modules/decisions.md（含 agent 自定了几项）。 -->
做什么：{{sdd:what}}
你会看到：{{sdd:you_will_see}}
不做：{{sdd:not_doing}}
代价和已知限制：{{sdd:costs}}
要你定的：{{sdd:cards}}
<!-- sdd-note: 下面这行可删：只在有外部任务书、或者 owner 给过工时的时候写，没有就整行删掉。每条验收都要对得上任务书里的某一项，对不上的就是多做的；这一行列出多做的验收号和理由，没有就写「没有多做」；只给了工时的，写工时和装得下的依据。用平常话，不写代号。 -->
范围对照：{{sdd:scope_compare}}
怎么算做完：
1. {{sdd:done_1}}（验收 1）
2. {{sdd:done_2}}（验收 2）

## 外部依据
<!-- sdd-note: 这次用到外部事实（库、厂商能力、版本、价格）：调研的结论写在这里，每条带一手来源的链接，规矩见 skill 的 references/research.md。heavy 的 spec 改成指向 evidence.md 里的 E 编号条目。用不到外部事实就只留下面那一句。 -->
{{sdd:evidence}}

## 接口
<!-- sdd-note: 真实签名（函数名、参数、返回类型），放进代码块，只写新增和改动的部分，不写成伪代码。想让入口页列出代码位置，在对应小节里单独写一行 `实现位置：路径 → 名字`，不写行号。 -->
<!-- sdd-note: 改了存盘格式、迁移、配置或环境变量时，在这一节末尾再写一小段「迁移和回退」：是不是只扩不改、旧版本能不能读新数据、回滚的步骤、回不去的那个点；要部署的项目再写一句「上线算不算完成条件」。没改这些就不写。 -->
{{sdd:interface}}

## 一直要成立的规矩
<!-- sdd-note: 每条一句，写得能直接变成测试里的一条检查。代码要交到别的仓库时，那边规则文件里的硬规则也抄在这里，句末写出处（哪个文件、哪一节）。 -->
- {{sdd:invariant_1}}

## 防谁和怎么定级
<!-- sdd-note: 读者是评审：定级只照这一节，不自己补前提。heavy 必写，不超过 25 行；standard 在接收不可信输入或内容时只留后三项（不防什么、资源预算、定级表），否则整节删掉。每项一两行，写法见 spec-driven-dev.md「spec 的节」。「不防什么」的每一条，也用平常话写进上面「给你看的一页」的「代价和已知限制」。 -->
- 保护什么：{{sdd:assets}}
- 边界：{{sdd:boundary}}
- 防谁：{{sdd:attacker}}
- 不防什么：{{sdd:non_goals}}
- 资源预算：{{sdd:budget}}
- 定级表：
  - blocker：{{sdd:bar_blocker}}
  - major：{{sdd:bar_major}}
  - 建议：{{sdd:bar_suggest}}

## 验收标准
<!-- sdd-note: 每条写一个看得见的结果，不写实现方式（好：「重启后没回答的权限弹窗还在」；坏：「权限状态存进 SQLite」）。编号 1. 2. 3. 顺延，不用 7a 这类子编号。只能人看的标（人工），要真 key、真花钱、手动跑的标（live）。界面类要写清加载中、为空、出错三种状态。测试的用例名带「spec 编号或名字 + 验收号」，比如 `04 验收 7: …`。 -->
1. {{sdd:acceptance_1}}
2. {{sdd:acceptance_2}}

## 开放问题
<!-- sdd-note: 每条写清「什么时候、凭什么能定」，不要留白。没有就留下面那句。改成 implemented 之前，没解决的挪进总参考的「以后再说」一节，或者写明已经定了。 -->
（无）

## 修订记录
从 ready 起每次改动记一行：日期 · 哪一节 · 为什么 · 相关的提交号或 PR 号。
