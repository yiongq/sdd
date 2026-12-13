# init：新项目搭起来

适用：空目录，或刚 `git init`、还没有提交的仓库。已有代码的仓库改走 adopt。已经有 sdd:core 标记的仓库不用 init，走 spec、status、check、upgrade。

`<skill 目录>` 指本 skill 所在的目录（比如 `~/.claude/skills/sdd`）。模板都在 `<skill 目录>/assets/templates/`，下文只写相对这个目录的路径。

## 步骤

### 1. 问 owner 几件事

一次问完，已经说过的不重复问。owner 答不上来、没说的，不替他编，整项留空。

- **项目做什么。** 触发时已经说了就直接用，没说才问一句。
- **目标和不做**：standard 起问四项，写成总参考「## 目标和不做」里的产品简报（不超过 30 行）：给谁用，两三个典型场景，怎样算成功，不做什么。lite 只问不做什么，写成 AGENTS.md 那句项目介绍后面的一行「不做：…」。
- **仓库会不会公开，有没有不能公开的内容。**
  - 准备公开的项目，无论哪一档、是否开私有笔记，都在 `.sdd/config.json` 顶层设 `"public_paths": true`。按 references/spec-check.md「公开路径保护」核对提交前检查和 PR 检查，首推前复核暂存内容、提交说明和 PR 文案。
  - 两个都是「是」，就打开私有笔记模块：
    - 先确认私有目录归属、真实路径和写入授权。路径、父目录或忽略文件涉及未确认的符号链接时停止。已有目录按 adopt 第 2 步合并原有忽略规则，已入 Git 的也要核对已跟踪内容，不覆盖旧文件。
    - 只在获准新建且确认空的 `../<项目>-notes/` 做 `git init`。`git init` 之后、第一次提交之前，把模板 `assets/templates/notes/gitignore` 装成那里的 `.gitignore`：`cp -n <skill 目录>/assets/templates/notes/gitignore ../<项目>-notes/.gitignore`，核对内容再继续。它挡住下载物、缓存和 `local-only/`，理由见 `references/modules/notes.md`「哪些东西不进笔记仓库」。沙箱写不了上级目录时，把这些命令交给 owner 跑。
    - 建私有远端、push 之前先问 owner，不自己动。
    - 在 `.sdd/config.json` 的 `modules` 里加上 `notes`，按「公开路径保护」把私有笔记的绝对路径登记到本机 `paths.notes`，不要写进项目。问 owner 可公开的敏感词表。词表会随 config 公开，只收公开了也无妨的通用词。
  - 答「会公开」，出一张许可证卡，标明「选错难退」，每个选项写清代价、标 ★。standard 起记成项目级的 R1（见 `references/modules/decisions.md`）；lite 没有这个文件，在对话里问，答案写进 README。owner 选定后建 `LICENSE`，用所选许可证的官方文本，不凭记忆写；版权人和年份问 owner。
  - 产品碰安全、沙箱、凭据的，再提议建 `SECURITY.md`，写怎么报告漏洞。
- **有没有线上环境**：已经有用户在用的服务、线上库、线上服务器。有，就保留 AGENTS.md 模板里的「线上操作」规矩；没有，整条删掉。
- **合并之后会不会自动发布或部署**，比如合进某个分支就发页面、发包、部署到服务器。有，问清路径和分支。standard 起填进 AGENTS.md「Git」一节「合并就会发布或部署」那一行；lite 补在本项目要点里讲自动合并的那一条后面。会自动部署的分支，也填进「线上操作」那条。
- **会不会部署到服务器。** 会，standard 起建 `docs/ops/runbook.md`（见第 3 步）。lite 没有架构与参考模块，会部署的话，告诉 owner，问要不要也建一份，写法照 `references/modules/architecture.md` 的「运维手册」。

### 2. 提议项目默认档，owner 确认

- 多模块、有 CI、或者要长期多会话开发，提议 standard；单模块的小工具，提议 lite。一般不把 heavy 设成项目默认，碰到高风险的 spec 单份升。
- 一次性交付（`references/project-presets.md` 最后一类），提议 lite。
- 附一句理由，比如「建议 standard：以后会有多个模块，要长期多会话开发」。owner 回一个字就行。

- 不默认开启低风险自动选档或默认回看。owner 点名选择时，按核心细则的「低风险默认规则」在受管区外记下每项的范围、生效日期、原话与出处。未选项仍逐次确认。

### 3. 装文件

**生成规矩**

- 模板里的占位 `{{sdd:名字}}` 一个不留。
- 说明注释生成时全部删掉：Markdown 里的 `<!-- sdd-note: … -->`，YAML 和 Makefile 里整行的 `# sdd-note:`。
- 标了「可删」的行或段，没有信息就整行删掉，不猜。剩下的占位和说明，`leftovers` 检查会拦。
- README 不写「做到哪了」，进度的出处只有 plan。要提，只放一个链接，指向入口页 `docs/README.md` 或 overview；lite 没有这两样，就不提。
- AGENTS.md 的硬规矩每条行末写括注，只用核心细则第 6 条的两种写法。
- 核心块的标记是 `<!-- sdd:core v= tier= hash= -->`。`v=` 填 `<skill 目录>/VERSION` 里的版本号，`tier=` 填 owner 确认的档位，`hash=` 先写 12 个 0，装完后的 `--stamp` 会重算并写回。

**每档都装**

| 装到项目里 | 用哪个模板 |
|---|---|
| `AGENTS.md` | lite 用 `lite/AGENTS.md`；standard、heavy 用 `standard/AGENTS.md`。把 `{{sdd:core_block}}` 换成 `core-block.md` 的全文，原样放进，一个字不改。lite 的 AGENTS.md 总共不超过 40 行（含核心块） |
| `CLAUDE.md` | `lite/CLAUDE.md`，只有一行 `@AGENTS.md` |
| `.sdd/spec-check.py` | `<skill 目录>/scripts/spec-check.py` 原样复制，不改 |
| `.gitignore` | 以 `toolchain/gitignore` 为底，加语言的忽略项（见 `references/toolchains.md`），再加 `lite/gitignore-snippet` 的内容（`.sdd/local/`）。项目已有 `.gitignore` 的，只补缺的 |
| 工具链 | 项目里还没有就搭，见下一段 |
| `.sdd/config.json` | 只写和默认不同的设置，比如 `modules`。一项都没有就不建 |

**工具链**（项目里还没有时）

- 先静默探测环境：操作系统、git、本机装了哪些运行时和包管理器（node、pnpm、python3、uv、go、cargo 等，取版本号）。
- 语言和栈：那句话点名了就用它，没点名就取该类项目的主流选择，并优先本机已装的运行时。可从 `references/project-presets.md` 取候选。
- 用 `toolchain/` 里的模板：Node 项目用 `package.json`、`commitlint.config.js`；其他语言用 `Makefile`；`CONTRIBUTING.md` 都有。
- 四个门禁（format:check、lint、typecheck、test）一律先写成占位 `echo "TODO: <工具名>"`，退出码 0，这样脚手架的提交不会被自己的钩子拦住。接真实工具是 00-foundation 的 plan 第 1 步。
- 每种语言的命令对照见 `references/toolchains.md`。

**standard 起再装**

| 装到项目里 | 用哪个模板 |
|---|---|
| `docs/spec-driven-dev.md` | `standard/spec-driven-dev.md`。`{{sdd:process_body}}` 换成受管区正文，拼法见下面 |
| `docs/architecture/master-reference.md` | `standard/master-reference.md`。「目标和不做」填第 1 步问来的答案；阶段表下面的「当前阶段的 spec」先列 00 这一份，owner 说了这个阶段还要做哪几份就一起列上；「以后再说」刚建时写「（暂无）」 |
| `docs/architecture/overview.md` | `standard/overview.md`。新项目还没有代码：技术栈表填已经选定的（语言、运行时、包管理器、门禁工具）；模块和边界、数据流、结构图三节写「（还没有，00-foundation 做完后补）」，不写计划中的东西；用不到的可选节整节删掉。把模块目录登记进 `.sdd/config.json` 的 `architecture_paths` |
| `docs/decisions.md` | `standard/project-decisions.md`。第 1 步已经定下的事（比如许可证）记成 R1、R2……，owner 原话记进末尾；一张都没有，就删掉 R1 的占位卡，只留标题和「## owner 原话」 |
| `docs/ops/runbook.md` | `standard/runbook.md`，只在会部署到服务器时装。新项目写不出来的节先写「（暂无）」，第一次部署前补全。把部署脚本、迁移、`.env.example` 的路径登记进 `ops_paths`，并在 overview 里留「运行在哪」那一行；不部署就不建，也删掉 overview 里那一行 |
| `docs/architecture/00-foundation/{spec,plan}.md` | `standard/00-foundation/`，见第 5 步 |
| `docs/README.md` | 不用模板，跑 `python3 .sdd/spec-check.py --index` 生成 |
| `lefthook.yml` | Node 项目用 `standard/lefthook.yml`；其他语言用 `toolchain/lefthook.make.yml`（写出时也叫 `lefthook.yml`）。模板里 pre-commit 的 sdd job 和四个门禁都已经写成经 `--run` 跑；第 4 步实测后，把测慢的门禁删掉 |
| `.github/workflows/ci.yml` | `standard/ci.yml`。占位的填法看文件头的说明；必需检查只设 `ci-ok` 一个，推送的节奏、以后 CI 慢了怎么调，见 `references/ci.md` |
| `.claude/settings.json` | `standard/claude-settings.json`（仅 Claude Code 项目选择启用时安装，Stop 钩子调 `--handoff`）。已有文件时合并，不覆盖别的键 |

**按需再建**

- `docs/reference/<名字>.md`：有参考的产品或依赖的厂商时，用 `standard/reference.md` 建，不预先建空的。长期有用的调研结论、厂商的实测结果写进这里（见 `references/research.md`）。
- `docs/later.md`：lite 项目的「以后再说」，有第一条要记的才建，用 `lite/later.md`。standard 起写在总参考里。
- `docs/ux/`：项目是 web 应用或桌面应用（见 `references/project-presets.md`）时，提议建，放设计令牌、组件清单、交互约定。owner 同意才建；路径登记进「本项目补充」（lite 写进 AGENTS.md 的项目要点），改法按 `references/modules/architecture.md` 的「现行文档」。

**受管区正文怎么拼**

- 受管区正文 = `references/core.md`，加上已开模块的 `references/modules/<id>.md`。
- 模块按 roadmap、architecture、index、decisions、evidence、critique、matrix、replace、notes 的顺序，只拼已开的。standard 开 roadmap、architecture、index、decisions；heavy 再加 evidence、critique、matrix；replace、notes 按 config 的 `modules`。
- 文件和文件之间空一行，原文一个字不改。
- 标记写成 `<!-- sdd:process v= tier= modules= hash= -->`。`modules=` 是逗号隔开的模块 id，比如 `roadmap,index,decisions`；`hash=` 同样先写 12 个 0。

**装完**

- 跑 `python3 .sdd/spec-check.py --stamp`：它重算三样受管内容（核心块、流程文档受管区、`.sdd/spec-check.py`）的 hash，写回各自的标记。agent 自己算不了 sha256。

lite 默认不装钩子和 CI。项目里已经有 lefthook 或 CI 时，才各加一行 spec-check。公开 lite 也写入 public_paths。没有钩子时，每次提交前手动执行 `python3 .sdd/spec-check.py --staged`，推前再跑常规检查，说明哪些环节没有自动执行。

可选的代码规范试用见 [代码规范](../code-health.md)。按语言和现有工具接入，保留原有门禁，并把处理方法写入项目 AGENTS.md。已有项目不自动开启。

### 4. 实测，owner 确认，写进 config

- 核对项目命令和本机负载限制。实测可能执行全量测试和写文件，只有项目允许且授权覆盖时才继续。否则跳过实测和根据实测调整配置的步骤，保留原有门禁。
- 获准后跑 `python3 .sdd/spec-check.py --measure`。它测三件事：快检查要多久，全量测试要多久，在 agent 的环境里能不能全过。
- 它给一行建议和一段可以直接写进 config 的 JSON，比如「全量测试 50 秒，有 4 条在沙箱里跑不了 → 提交时只跑快检查，测试交给 CI。确认吗？」把这行讲给 owner 听。
- owner 确认后，把 JSON 合并进 `.sdd/config.json`；装了钩子的，再改钩子里的门禁。单独一个提交。
- 门禁还是占位时不测，先默认带上全量测试。00-foundation 的 plan 第 1 步末尾已经写了「接上真实工具并获准后跑 `--measure`」。以后变慢了，`timing` 会提醒。
- lite 默认不装钩子：实测结果只用来建议要不要装、说做完前跑哪些。owner 说不装，就不写实测的门禁项。保留 public_paths 和模块配置。

### 5. 第一份 spec

- **standard 起**：用 `standard/00-foundation/spec.md` 和 `plan.md` 写 `00-foundation`（`Status: draft`）。动笔前的调研见 `references/research.md`，写法、决策卡、等 owner 批 ready，按 `references/modes/spec.md` 的步骤走。00-foundation 通常要定：目录和门禁、之后改不起的接口格式、硬规则；可从 `references/project-presets.md` 取候选。
- **lite**：不写 00。最后问 owner 要不要现在写第一份 features spec。

### 6. 提醒设必需检查（standard 起）

- 提醒 owner，把 ci-ok 设成 GitHub 上的必需检查（这是仓库设置）。
- owner 同意的话，由 agent 用 gh 设。没同意不自己设。

### 7. 提交，收尾

- 装完提交一次，提交说明 `chore(repo): scaffold sdd`。实测的结果另做一个提交。
- 建远程仓库、push、改仓库可见性，都先问 owner。
- **仓库要改成公开之前**（新仓库一开始就公开的除外，那时没有历史要查），先做三件事，结果交 owner 定：
  - 跑 `python3 .sdd/spec-check.py`，看 `notes` 检查有没有报敏感词。
  - 用敏感词和常见密钥的写法扫一遍 git 历史，不只扫当前的文件。比如 `git log --all -G'<词或正则>' --format='%h %s'`，只列命中的提交；密钥的写法有私钥文件头 `-----BEGIN … PRIVATE KEY-----`、`AKIA` 开头的云密钥、`sk-` 开头的 API key。命中的内容不要贴进对话，只报提交号和文件。
  - 开 GitHub 的 secret scanning（扫描密钥的设置）之前，先问 owner。
  - git 历史不改写。要不要改写，是 owner 另外的决定。
- 跑一遍 `python3 .sdd/spec-check.py` 和 `--fingerprint`：不应该有「拦」，三样受管内容都是 clean。
- 对 owner 报：装了哪些文件；spec 现在是 draft，请他读完「给你看的一页」后回一句带编号的话，比如「00 改 ready」；四个门禁现在是占位，plan 第 1 步接真实工具。
- 还要告诉 owner 一句：项目里装的是规则和检查脚本，模板、评审和测试的提示留在 skill 里。没装 skill 的 agent（别的机器、云端会话、其他 agent）只能照项目里的规则手写，做法在 `docs/spec-driven-dev.md`「术语」一节的「没装 skill 时」那一条（lite 项目只有 AGENTS.md 的核心块，会缺得更多）；需要时它会在 plan 的「需要你」里请 owner 装 skill。

## 不要做

- 不替 owner 发明架构：写进 spec 的每个决定，都要能指回 owner 的话、带来源的调研结论、owner 对决策卡的回答，或者记下的一行「自定」（decisions.md 的「agent 自定」，lite 是 spec 的「定下的事」）。指不回去的进「开放问题」。
- 不替 owner 填「目标和不做」、许可证这类要 owner 拍板的事：他没说的，留空或出卡。
- 不把 `draft` 改成 `ready`。owner 没点名地说过「改 ready」之前，不动。
- 不把本机路径、其他项目的私有资料写进模板产物。
