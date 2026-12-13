# {{sdd:spec_name}} · 决策卡
<!-- sdd-note: 哪些事出卡给 owner、哪些 agent 自定，照 skill 的 references/modules/decisions.md「哪些出卡给 owner」。出了的卡每张都给 owner 看，每张都标 ★ 推荐项。下面的 D1 复制成多张，编号顺延。没开决策卡模块的项目，要问 owner 的超过 2 件时也给这份 spec 建本文件。 -->

每张卡写明：编号、问题、每个选项的代价、★ 推荐、选错了难不难退。owner 整批按推荐时要写明是哪份，比如「{{sdd:spec_id}} 的卡都按推荐」；选错难退的卡每张另写一行，比如「D1=A」。agent 自定的选择列在「agent 自定」一节，owner 批 ready 时一并看，可以推翻。

### D1 · {{sdd:question}}
- A ★ {{sdd:option_a}} — 代价：{{sdd:cost_a}}
- B {{sdd:option_b}} — 代价：{{sdd:cost_b}}

选错难退吗：{{sdd:hard_to_undo}}
结果：（owner 定了之后填：选了哪项 · 日期。）

## agent 自定
<!-- sdd-note: 每件一行，复制下面那行；没有自定的就整节删掉（连这条说明）。 -->
- 自定：{{sdd:self_question}} · {{sdd:self_choice}} · {{sdd:self_reason}}

## owner 原话
（owner 的原话逐字记在这里，每条附出处：对话、PR 号或文件路径。）
