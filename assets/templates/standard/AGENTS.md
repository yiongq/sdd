# {{sdd:project}}

{{sdd:one_liner}}。先读本文件，它是 agent 的唯一规则来源。Claude Code 通过 CLAUDE.md 导入它，其他 agent 直接读。
spec 怎么写、怎么改、怎么评审，见 docs/spec-driven-dev.md。各阶段的先后、项目的目标和不做，见 docs/architecture/master-reference.md。
现在的架构和技术栈，见 docs/architecture/overview.md；owner 在 spec 之外拍的板，见 docs/decisions.md。

<!-- sdd-note: 下一行换成 assets/templates/core-block.md 的全文，整块原样放进来；只把标记里的 version、tier 填上，hash 留给 `spec-check --stamp` 重算。核心块不要改一个字。heavy 也用这份模板，只有标记里的 tier 不同。已有 AGENTS.md 的项目：把核心块并进去，不删项目原有内容；下面各节只在项目里还没有对应内容时才加。整个文件不超过 200 行，且不超过 24 KiB。 -->
{{sdd:core_block}}

## 硬规矩（不商量）
<!-- sdd-note: 三条硬规矩来自调研和用户的话，写这类项目最容易出事的边界；用户没给、调研也没有依据的，不要编，宁可只留后两条。 -->
<!-- sdd-note: 每条行末都写括注，只用核心细则第 6 条的两种写法：「（由 … 守）」，比如「（由 lint 的 no-restricted-imports 守）」，或「（没自动化，靠评审）」。写「由 X 守」之前，确认 X 真有这条检查，不要编。 -->
- {{sdd:hard_rule_1}}（{{sdd:guard_1}}）
- {{sdd:hard_rule_2}}（{{sdd:guard_2}}）
- {{sdd:hard_rule_3}}（{{sdd:guard_3}}）
- 密钥不进仓库，不进日志。（没自动化，靠评审）
- 不使用许可证不兼容或专有来源的代码。抄进来的第三方代码保留原文件头，并列进 `NOTICE`（第一次抄时新建）。（没自动化，靠评审）
- 删改或放宽这一节，或者流程文档里的「本项目补充」，要 owner 点名批准；提交说明写 `规则改动：哪条 · 为什么 · 「原话」`。（没自动化，靠评审）

### 线上操作
<!-- sdd-note: 这一小节只在 init 或 adopt 时 owner 答「有线上环境」才保留，答没有就整节删掉（连标题和这条说明）。措辞不要改写。会自动部署的分支，写进下面 Git 一节「合并就会发布或部署」那一行。 -->
- 部署、读写线上库、服务器上的配置和密钥、第三方后台、DNS：每次都要 owner 在当次会话里点名，或者 owner 自己做。只说「继续」「按推荐」不算授权。（没自动化，靠评审）
- 部署之前先备份。（没自动化，靠评审）
- 做完在 log.md 记一行 `线上操作：日期 · 做了什么 · 「原话」`。（没自动化，靠评审）

## 开发
- 包管理器：{{sdd:package_manager}}。运行时：{{sdd:runtime_floor}}。
<!-- sdd-note: 下面两行可删：用户没给目录布局、风格约定，就把对应的行整行删掉。多语言产品在风格那一行加一句「面向用户的文案走 i18n，默认语言 …」。 -->
- 目录布局：{{sdd:layout}}
- 风格：{{sdd:style_rules}}
<!-- sdd-note: 非 Node 项目把「commit-msg 跑 commitlint」改成「commit-msg 检查 Conventional Commits」。 -->
- 说做完之前跑：格式检查、lint、类型检查、最小的相关测试集，再跑 `python3 .sdd/spec-check.py`。大家共用的关卡是 git 钩子（lefthook：提交时跑 spec-check 和接入时测定的几项门禁，commit-msg 跑 commitlint）加 CI，对所有 agent 和人一视同仁。本地钩子能被跳过，CI 才是硬底线。Claude Code 的 `.claude/settings.json` 钩子是多加的一层，不是唯一的一层。不许绕过钩子（`--no-verify`、`LEFTHOOK=0`）。
- 测试是回归保护，不是脚手架。只提交长期有用的测试：用户看得见的行为、写进文档的契约、持久化与迁移、并发、恢复、安全边界。
- 做最小的正确改动；没有真实需要，不加抽象，不加依赖。
- 保留工作区里不相关的改动；不跑破坏性的 git 命令（`reset --hard`、`push --force`、删分支），除非被明确要求。
<!-- sdd-note: 下面「踩过的坑」这一条原样保留，它是给以后的会话看的规矩，不是占位。 -->
- 踩过的坑写在这一节：实施中发现、下个会话还要用的事实（工具的怪脾气、命令的顺序、密钥在钥匙串里叫什么），一条一行，写成能直接照做的话；不要只写在 log、交接或 auto memory 里。版本约束不写在这里，写进 docs/architecture/overview.md 技术栈表的「为什么选」一列。这个文件快到 200 行时，把踩过的坑拆到 docs/architecture/dev-notes.md，这里留一行链接。

## 多个 agent 一起干活
任何两个会话都互不记得对方：换了一个 agent，或者同一个 agent 开了新窗口。所以要紧的事都落在文件里。
- 工作区要么已提交，要么是干净、说得清的 diff。不要把跑不过的构建、临时探针、调试输出留给下一个 agent。
- 同一时间一个 worktree（同一个仓库另开的工作目录）只让一个 agent 干活。并行时用 `git worktree add` 开在不同分支上；不要让两个 agent 对着同一个检出目录干。
- 动手前读 plan.md 和 `git log -5`。已经打勾的步骤不重做；spec 里记下的决定不悄悄改。
- 不同意 spec 或上一个 agent 的做法，写进 plan.md 的 Open 然后停下，不要自己分叉出另一套架构。

## Git

- 自动合并默认关闭。推送、开 PR、合并和发布分别核对授权。
- 提交信息用 Conventional Commits：`type(scope): subject`，subject 不超过 50 字符。不加 AI 共同作者署名。
<!-- sdd-note: 单干线：pr_target 填 main，release_branch_rule 整个删掉（连同前面的空格）；dev + main 双分支：pr_target 填 dev，release_branch_rule 填「只有发版分支以 `main` 为目标。」 -->
- 常规 PR 的目标分支是 `{{sdd:pr_target}}`。{{sdd:release_branch_rule}}
- 改了门禁文件（`.github/workflows/**`、`lefthook.yml`、`.sdd/config.json`、`.sdd/spec-check.py`、`.claude/settings.json`、测试运行配置）的 PR 不开自动合并，等 owner 合。（没自动化，靠评审）
<!-- sdd-note: 下一行 release_paths 填本项目自己的：合并就会发布或部署的路径和分支（比如合并就发页面或发包的目录、合并就自动部署的分支），比如「`pages/**`、分支 `main`」；没有就把这一行整行删掉（连这条说明）。版本号、CHANGELOG、tag、打包和发布不归 sdd 管，归项目的 RELEASING.md 或 ship skill。 -->
- 合并就会发布或部署的路径和分支：{{sdd:release_paths}}；碰这些的 PR 也不开自动合并，等 owner 合。（没自动化，靠评审）
- 界面改动在 PR 里写一段简短的「改前 / 改后」说明。
