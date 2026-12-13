# {{sdd:project}} · 项目级拍板
<!-- sdd-note: 装到项目里叫 docs/decisions.md（standard 起默认有）。这里记 owner 在任何一份 spec 之外拍的板：产品范围、许可证、评测协议、流程这类跨 spec 的决定；只属于某一份 spec 的决定，记在那份 spec 的 decisions.md 里。已经有 docs/adr 的项目不装这份，把 docs/adr 当登记处。 -->
<!-- sdd-note: 代号 R1、R2…，顺延，不重用（spec 的决策卡用 D，探针用 P，不要混）。owner 拍板当天就记进来，owner 的原话同时记进末尾的「## owner 原话」。代码注释里只写「见 docs/decisions.md R3」，不抄理由。 -->
<!-- sdd-note: 这个文件不冻结，可以改。新卡推翻旧卡时，在旧卡「结果：」那一行后面补一句「被 <spec 编号> <卡号> 推翻」，比如「被 05 D2 推翻」，旧卡的其余内容不删；项目级的新卡推翻旧卡，就写「被 R5 推翻」。 -->
<!-- sdd-note: 每张卡都给 owner 看，每张都标 ★ 推荐项，不替 owner 默认，也不挑着问。下面的 R1 复制成多张，编号顺延。「什么情况改判」写出能推翻这个决定的具体条件，比如「某依赖出了官方支持」「用户量过千」，不写「以后再看」。 -->

这里记 owner 在 spec 之外拍的板。每张卡写明：编号、问题、每个选项的代价、★ 推荐、选错了难不难退、什么情况改判。owner 整批按推荐时要写明是哪几张，不能只说「都按推荐」；选错难退的卡每张另写一行，比如「R1=A」。

### R1 · {{sdd:question}}
- A ★ {{sdd:option_a}} — 代价：{{sdd:cost_a}}
- B {{sdd:option_b}} — 代价：{{sdd:cost_b}}

选错难退吗：{{sdd:hard_to_undo}}
什么情况改判：{{sdd:revisit_when}}
结果：（owner 定了之后填：选了哪项 · 日期。）

## owner 原话
（owner 的原话逐字记在这里，每条附出处：对话、PR 号或文件路径。）
