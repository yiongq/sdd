# {{sdd:project}}

{{sdd:one_liner}}。先读本文件，它是 agent 的唯一规则来源。Claude Code 通过 CLAUDE.md 导入它，其他 agent 直接读。
<!-- sdd-note: 下一行是项目永远不做什么，init 第 1 步顺带问 owner 的答案，写成一句；owner 没说就整行删掉，不替他编。改这一行要有 owner 的原话。新 spec 的「不做」和它冲突时，在对话里问 owner。 -->
不做：{{sdd:not_doing}}

<!-- sdd-note: 下一行换成 assets/templates/core-block.md 的全文，整块原样放进来；只把标记里的 version、tier 填上，hash 留给 `spec-check --stamp` 重算。核心块不要改一个字。 -->
{{sdd:core_block}}

## 本项目要点
<!-- sdd-note: 整个 AGENTS.md（含核心块）不超过 40 行，超了 `shape` 会警；核心块 19 行，之外大约剩 20 行，「待回流 skill」一节也占这个数。已有 AGENTS.md 的项目：把核心块并进去，不删项目原有内容，超出的部分请 owner 定要不要精简。owner 给的指令如果改变了 agent 做事的方式，也写在这一节。 -->
<!-- sdd-note: 这一节里的硬规矩（不能商量的禁令），每条行末写括注，只用核心细则第 6 条的两种写法：「（由 … 守）」或「（没自动化，靠评审）」。删改或放宽这些规矩要 owner 点名批准，提交说明写 `规则改动：哪条 · 为什么 · 「原话」`。 -->
- 运行时与包管理器：{{sdd:runtime}}
- 说做完之前跑：{{sdd:gates}}，再跑 `python3 .sdd/spec-check.py`
- 自动合并默认关闭。推送、开 PR、合并和发布分别核对授权。
- 常规 PR 的目标分支是 `{{sdd:pr_target}}`；提交用 Conventional Commits，不加 AI 共同作者署名；改了门禁文件（CI、钩子、`.sdd/` 下的配置和脚本、`.claude/settings.json`、测试运行配置）的 PR 不开自动合并，等 owner 合（没自动化，靠评审）
<!-- sdd-note: 下面这行可删：没有别的项目要点就整行删掉。 -->
- {{sdd:extra_note}}
<!-- sdd-note: 下面这条线上操作的规矩只在 init 或 adopt 时 owner 答「有线上环境」才保留，答没有就整行删掉（连这条说明）。措辞不要改写；「会自动部署的分支」填本项目的分支名，没有自动部署就把那半句删掉。 -->
- 线上操作（部署、读写线上库、服务器上的配置和密钥、第三方后台、DNS）每次都要 owner 在当次会话里点名，或者 owner 自己做，只说「继续」「按推荐」不算授权；部署之前先备份；做完在 log.md 记一行 `线上操作：日期 · 做了什么 · 「原话」`；合并就会自动部署的分支（{{sdd:deploy_branches}}），碰它的 PR 不开自动合并（没自动化，靠评审）
<!-- sdd-note: 以后想改 skill 的通用规则时，在本文件末尾加一节 `### 待回流 skill`，每条一行、以 `- ` 开头（核心细则第 6 条）。现在不用建，这条说明生成时照例删掉。 -->
