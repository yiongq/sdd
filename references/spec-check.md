# spec-check：每个检查、模式和 config 键

`.sdd/spec-check.py` 是装进项目的检查脚本。规则有没有守住，由它在提交时和 CI 里判，不靠 agent 自觉。它只用 Python 标准库，兼容 Python 3.9，单个文件，不联网（只在查 CI 结果时可选地调 `gh`）。本文以脚本的实际行为为准，`python3 .sdd/spec-check.py --help` 能看到全部参数。

## 它怎么工作

**一个 PR 属于哪份 spec**

- 看这个 PR 动了哪个 spec 文件夹里的文件（spec.md、plan.md、log.md、decisions.md 等任何一个），就按那份 spec 页头的 `Tier:`；页头没写就按项目默认档。动了两份，取高的那份。
- 例外：一份 implemented 的老 spec，如果这次只有它的 spec.md 一个文件被改（比如只加了一行 `Changed by`，或把 Status 改成 `superseded by`），它不算这个 PR 的归属。只有被动到的全是这种老 spec 时，才把它们算进去。
- 一份都没动，按「不写 spec」处理：lite 列里的检查照跑（`todo-files`、`line-refs` 这些也跑，不只完整性类）；按档位才跑的 `trace`、`special-case`、`review`、`--red-on-base`、`--mutants` 不跑；`tamper` 例外，它另有一条取档规则（见 tamper 一节：取本 PR 碰到的 spec 里最高的档和项目默认档中更高的那个，所以没动 spec 的 PR 也按项目默认档跑）；项目原有的门禁照跑。汇总行写「lite（没动 spec，按 lite 列检查；项目默认 …）」，tamper 跑了的话后面接「· tamper 按 … 档」。
- 只改文档的 PR（改动的文件全是 .md）：不跑 `review`、`tamper`（它的「规矩被删改」那一项除外，见 tamper 一节）、`special-case`、`--red-on-base`、`--mutants`，这样 standard 的 spec 起草 PR 不会被 `review` 拦住。但这次把 Status 改成 implemented 时，`trace` 照样拦；只报警的 `gate-files`、`docs-sync`、`later` 照跑。`tamper` 有一个例外：这个 PR 改了 `tamper_files` 里登记的文件（比如登记成 .md 的评测基线）时，它照跑，不然整份换掉基线也没人知道。

**旧内容和新内容**

- 完整性类检查（`status`、`approval`、`pairs`、`frozen`）对所有文档生效，包括老文档。`todo-files`、`numbering` 看的是整个仓库现在的样子。
- 格式类检查（`line-refs`、`leftovers`、`shape`、`codes`）只查新增的行；`shape` 量 overview、运维手册、总参考的行数时，量的是本次改过的那份文件的全文。
- 「新写的 spec」是本次检查范围内新增的 spec.md，或在 config 的 `baseline_commit` 之后新增的。`--all --report` 不区分新旧，所有 spec 都当新写的，`baseline_commit` 在它那里不起作用。
- 接入已有项目时，`--all --report --save` 把当前会拦的发现按条写进 `known`：每条是 `{check, file, message}`，message 是归一化后的提示原文（提交号换成 `<sha>`，数字换成 `#`，空白合并）。警告不记。以后只跳过和清单里完全对上的那一条，同一个文件里新冒出的同类问题照样会拦。汇总行末尾写「已知不合规 N 条已跳过」。手写的条目不带 message 时，按「这个检查在这个文件里的发现全部跳过」处理。`gate-files` 的发现例外，`known` 放不过它：不然改裁判的 PR 能先把提醒登记掉。

**退出码**

| 退出码 | 意思 |
|---|---|
| 0 | 没有拦（可以有警）。`--status`、`--index`、`--measure`、`--review-pack`、`--fingerprint`、`--stamp`、`--version` 成功时也是 0 |
| 1 | 有拦 |
| 2 | 用法或环境错误：没接入、config 不是合法 JSON、档位不合法、门禁没配、`--red-on-base` 和 `--mutants` 的基线不绿、参数组合不对、脚本自己出了内部错误 |

- `--run <门禁>` 原样传出子进程的退出码；子进程被信号杀死时是 128 加信号编号。门禁没配、没接入、不在 git 仓库里，退出 2。
- `--all --report` 恒为 0，但环境错误（config 不是合法 JSON 之类）仍是 2。
- `--red-on-base`、`--mutants`：有拦退出 1（`--red-on-base` 只报警，不会退出 1）；项目限制本机重放、旧代码或基线上的门禁不是绿的、建不了临时 worktree、全量执行异常或报告无效，退出 2。
- `--review-pack` 在这次改动没动任何 spec 文件夹时退出 2。
- `--handoff` 例外，见「模式」一节：2 在这里表示「拦停下一次」，环境错误和内部错误则退出 0。
- 参数组合不对也退出 2：一次只能选一个模式；`--all` 和 `--report` 要一起用；`--save` 要和 `--all --report` 一起用。

**输出**

- 每条发现一行：`拦|警 <检查名> <文件>: 说明`，中文，拦在前、警在后。没有具体文件时文件写 `-`。
- 最后一行汇总：`spec-check 汇总 · 档位 <档> · tamper 按 <档> 档 · 拦 N 条 · 警 M 条`，有被 `known` 跳过的就在后面加「；已知不合规 K 条已跳过」。「tamper 按 … 档」只在 tamper 实际跑了的时候有，写的是它真正用的档位（可以和前面的档位不同，见 tamper 一节）；没动 spec 时前面写「lite（没动 spec，按 lite 列检查；项目默认 …）」。`--red-on-base` 和 `--mutants` 各有自己的汇总行。
- 环境错误写到标准错误输出：`spec-check 环境错误：…`；脚本自己的毛病写 `spec-check 内部错误（脚本的毛病，不是你的文档有问题）…`，两者都退出 2。
- 暂时没有 JSON 输出。

**对比的基线**

优先级从高到低：`--base <分支>`（先试本地分支，再试 `origin/<分支>`）；CI 的 `GITHUB_BASE_REF`（先试 `origin/<分支>`）；`GITHUB_EVENT_NAME` 是 push 时直接用 `HEAD~1`；config 的 `target_branch`；`origin/HEAD`；`main`；`origin/main`。取第一个存在的引用和 HEAD 的分叉点。

- CI 模式：环境变量 `GITHUB_ACTIONS` 或 `CI` 有值就算。CI 里只比 `基线..HEAD` 的提交，不看工作区。本地不带模式跑时，没提交的改动和没跟踪的新文件也算进去。
- 找不到分叉点时，完整性检查照跑，格式类只查工作区相对 HEAD 的改动，并报一条警（检查名 `base`，文件写 `-`）。仓库还没有任何提交时，所有文件都当新增，也报这条警。
- CI 的 pull_request 事件默认取出的是 GitHub 合成的合并提交。`review` 检查把它的第二个父提交当作 PR 头，其余检查看合并提交本身。

**没接入时**

- 找不到核心块标记（AGENTS.md 里的 `<!-- sdd:core …`），退出 2。
- `--all --report` 和 `--measure` 例外：它们可以在接入前从 skill 路径跑，用 `--tier <档>` 指定档位，也可以不在 git 仓库里（这时以当前目录为根）。`--fingerprint` 和 `--stamp` 也不要求在 git 仓库里。
- 接入以后，`--tier` 在所有模式里都会盖过标记里的 `tier=`。标记里的档位不是 lite / standard / heavy（比如还是占位）退出 2；标记里没写 `tier=` 按 lite。

**哪些模块开着**

档位默认的模块，加 config `modules` 里开的，再加 `docs/spec-driven-dev.md` 里 `sdd:process` 标记的 `modules=` 列的，合起来就是开着的模块。脚本只认 8 个模块 id（roadmap、index、decisions、evidence、critique、matrix、replace、notes）。路线图决定 `numbering`、`roadmap` 跑不跑、`--status` 怎么挑 spec；入口页决定 `index` 跑不跑；replace 决定（替换）能不能用；notes 决定 `notes` 跑不跑。

**spec 去哪找**

- 默认 `docs/architecture/*/spec.md` 和 `docs/features/*/spec.md`；config 的 `spec_roots` 可以改（写法见「config 键」）。
- spec 的 id：路径里有 `architecture` 且目录名以两位编号开头的，id 是这两位编号；其余（features 和自定义目录）id 是目录名。引用时两位编号、目录名、指向 spec.md 的 markdown 链接都认。

**环境变量**

`CI` / `GITHUB_ACTIONS`（CI 模式）、`GITHUB_BASE_REF`、`GITHUB_EVENT_NAME`（push 或 pull_request）、`GITHUB_RUN_ATTEMPT`（重跑提醒）、`SDD_SCENARIO`（`--run` 记耗时时的场景）、`SDD_NO_GH`（有值就不去调 `gh` 查 CI 结果）、`GIT_INDEX_FILE`（有值说明在 git 钩子里）。

**只有 CI 是硬底线**

- 本地钩子可以用 `LEFTHOOK=0` 或 `--no-verify` 跳过。
- standard 起用一个汇总检查当必需检查：CI 里每一项任务都成功才算过，被跳过也算失败。

## 检查一览

「拦」= 脚本以失败退出，钩子和 CI 不放行；lite 没装钩子和 CI 时，意思是 agent 不能说做完。「警」= 只报告。「—」= 不跑。输出里的检查名就是下表第一列（`--red-on-base` 和 `--mutants` 在输出里写成 `red-on-base`、`mutants`）。

启用 public_paths 时三档都检查新增路径。其余规则中，lite 只看前 8 行（都拦）和 `shape`、`codes`、`index`、`notes`、`delivery`、`handoff`、`timing`、`gate-files`、`docs-sync`、`later`（只报警）。`spec-scope` 按项目默认档判断。`trace`、`tamper`、`special-case`、`review` 这些往下的 lite 都不跑（`tamper` 里「规矩被删改」那一项除外，lite 也报警）。

| 检查 | 查什么 | lite | standard | heavy |
|---|---|---|---|---|
| `status` | Status 值合法；`superseded by` 指的 spec 存在；新写的 spec 有 `Tier:` 行；ready 的 spec 旁边有 plan.md | 拦 | 拦 | 拦 |
| `approval` | 改成 ready 或 implemented 的那次改动，同时加了合格的 `Approved:` 行 | 拦 | 拦 | 拦 |
| `pairs` | 增补、替换、取代的页头成对出现 | 拦 | 拦 | 拦 |
| `frozen` | implemented 的 spec 正文没被改动 | 拦 | 拦 | 拦 |
| `line-refs` | 新增的行里没有行号引用 | 拦 | 拦 | 拦 |
| `todo-files` | git 跟踪的文件里没有 tasks.md、TODO.md | 拦 | 拦 | 拦 |
| `leftovers` | 没有没填的模板占位 | 拦 | 拦 | 拦 |
| `numbering` | 开了路线图时，architecture 下编号不重复 | 拦 | 拦 | 拦 |
| `shape` | 体量（含 overview、运维手册、总参考）、长行、plan 里的大段记录、「给你看的一页」的形状 | 警 | 警 | 警 |
| `codes` | 正文用到的代号（D、E、P、M、R）在本仓库有定义 | 警 | 警 | 警 |
| `index` | 开了入口页时：入口页没过期，引用的节和实现位置都存在 | 警 | 警 | 警 |
| `public-paths` | 开启公开路径保护时检查新增文本及新增或改名的文件名，疑似用户路径只警 | 拦 | 拦 | 拦 |
| `notes` | 开了私有笔记时：笔记目录是 git 仓库；公开文档没有敏感词 | 警 | 警 | 警 |
| `delivery` | 配了 `delivery_repo` 时：本次改过 spec.md 的 spec，「外部依据」写到了目标仓库里的规则文件 | 警 | 警 | 警 |
| `spec-scope` | 已登记路径变更但缺少 standard 或 heavy 归属，按项目档位提醒 | — | 警 | 警 |
| `handoff` | 有代码改动时 plan.md 也动了 | 警 | 警 | 警 |
| `timing` | 提交时的检查没变慢；没有本机老是失败而 CI 通过的情况 | 警 | 警 | 警 |
| `gate-files` | 改了门禁文件（CI 流程、提交钩子、sdd 的配置和脚本、agent 的设置、测试运行配置）：这类 PR 不开自动合并；`known` 里新增不带 message 的条目 | 警 | 警 | 警 |
| `docs-sync` | 改了 spec 的「接口」一节或登记的架构路径，却没动 overview；动了登记的运维路径，却没动运维手册 | 警 | 警 | 警 |
| `roadmap` | 开了路线图时：draft、ready 的 spec 在总参考「当前阶段的 spec」清单里；清单里手写了状态的条目找得到 spec；`--all --report` 另外提醒缺产品简报、缺清单 | — | 警 | 警 |
| `later` | 把 spec 改成 implemented 时，plan 的 Open、spec 的「开放问题」还有内容 | 警 | 警 | 警 |
| `trace` | 验收和测试一一对应，点名的用例在 CI 里真跑了 | — | 点名了不存在的验收号：拦。报告里点名的用例有被跳过的、一条都没通过：拦（（平台）验收只警）。有验收没测试：平时警，改成 implemented 时拦。改成 implemented 且配了测试报告时，每条验收都要有通过的用例点名它：拦。有的通过、有的跳过：警。其余见下文 | 同左 |
| `tamper` | 定下的测试被削弱：删断言、删或改名文件、加跳过、加 `.only`、改运行配置或测试脚本；顺带列出被删改的规矩 | — | 有阻断信号又没写理由：拦。写了理由：警，列给评审和 owner。没有阻断信号但改了定下的测试、运行配置或测试脚本，或新加了运行配置文件：警。按「本 PR 的档位和项目默认档里更高的那个」跑；规矩被删改只警 | 同左 |
| `special-case` | 生产代码里有嗅探测试环境的写法 | — | 警，列给评审 | 同左 |
| `review` | 本次改动里有评审记录、绑了提交号、结论是通过、那之后只改了允许的内容；带证据的 blocker 写「交 owner」：警 | — | 拦（交 owner 的提醒是警） | 同左 |
| `--red-on-base` | 新测试在旧代码上是红的 | — | — | 警 |
| `--mutants` | 登记的突变重跑全红 | — | — | 拦 |
| `rerun`（重跑提醒） | CI 里 `GITHUB_RUN_ATTEMPT` 大于 1：报「这是重跑，请登记偶发」 | — | 警 | 警 |

## 每个检查怎么判

### status

- 页头没有 `Status:` 行，拦。取值只认 `draft`、`ready`、`implemented`、`superseded by <ref>`，别的拦。
- `<ref>` 要能解析到一份存在的 spec。`<ref>` 可以是两位编号、目录名，或指向那份 spec.md 的 markdown 链接。
- `Tier:` 行的值要以 lite / standard / heavy 开头，不然拦（新旧 spec 都查）。「新写的 spec」缺 `Tier:` 行也拦。
- Status 为 ready 的 spec 文件夹里要有 plan.md。

### approval

- 范围内 Status 变成 ready 或 implemented 的 spec，必须同时新增至少一行合格的 `Approved:`。「新增」是和基线版本相比多出来的行。`--all --report` 里没有基线，所以每份 ready 或 implemented 的 spec 都要有合格的行。
- 合格 = 格式是 `Approved: 状态 · YYYY-MM-DD · 「逐字原话」 · 出处`；状态要和这次改成的状态一致（改成 implemented，就要有 `Approved: implemented …` 那一行，只有 ready 那行不行）；日期合法；出处不空。
- 原话去掉标点、符号和空白后，等于下面任一个，或者是空的，就拦：继续、开工、好、好的、可以、行、ok、都按推荐、按推荐、全部按推荐。
- 原话没点名这份 spec 也拦。点名的意思是，原话里有它的两位编号、目录名、标题正文，或标题括号里的别名（比如 M6）。长度不到 2 个字符的名字不算；纯数字的编号要前后都不是数字才算。
- 它验证不了 owner 是不是真这么说过（所有 agent 用同一个 GitHub 账号，PR 评论也分不出是谁写的），只保证有原话可查。

### pairs

- spec X 的每条 `Changes: Y §节（增补|替换）`，Y 的页头要有 `Changed by: X（§节）`；反过来也一样。节名只比较「去掉空白后相等，或一边是另一边的前缀」；任何一边没写节名就算对得上。
- `Changes: Y（取代）` 对应 Y 的 `Status: superseded by X`；反过来 Y 标了 `superseded by X`，X 的页头就要有 `Changes: Y（取代）`。
- `Changes` 或 `Changed by` 指向不存在的 spec，拦。
- 老写法 `Amends / Amended by` 和 config 里登记的页头别名照认；老写法里夹着的说明文字（解析不到 spec 的）忽略。
- 写了（替换）但没开 replace 模块，就拦。

### frozen

- 只管 spec.md。
- 基线版本里 Status 是 implemented 的 spec：删掉它或改正文都会拦。页头只许新增 `Changed by` 行、按 [核心细则 §改动两条路](core.md) 迁移已有回链，或把 Status 改成 `superseded by`。比较时每行先去掉行尾空白。
- decisions.md、evidence.md、plan.md 不冻结。

### line-refs

- 只查 AGENTS.md，和 spec、plan、decisions 里新增的行。log.md 不查，那里的验收证据写「路径 + 用例名」。
- 拦这几种：带扩展名的路径后面跟冒号和数字（比如 `spec.md:47`，扩展名像 com、org、io、dev 这类域名后缀的除外）；两位数字加冒号加三位以上数字（`02:983`）；两位数字加冒号加数字范围（`02:30-45`）；config 里登记的别名后面跟冒号和数字。
- 放行：7 位以上十六进制提交号加路径加行、网址里的内容（含端口号）、`07:02` 这样的时间、围栏代码块。行内的反引号不豁免。
- 已知漏洞：`02:30` 会被当成时间放过去，接受这一点。

### todo-files

- git 跟踪的文件里有名叫 tasks.md、TODO.md 的（不分大小写）就拦。`todo_allow` 里的通配模式可放行。

### leftovers

- 范围内的文件（`.sdd/` 和 `.git/` 除外）新增的行里出现模板占位 `{{sdd:…}}`，或模板里的生成说明，就拦。生成说明在 Markdown 里是 `<!-- sdd-note …`，在其他文件里是以 `# sdd-note` 开头的行。
- Markdown 里只有围栏代码块可以豁免；行内反引号里留着的占位也算没填。

### numbering

- 开了路线图时，`docs/architecture/` 下两个目录的两位编号相同就拦。

### shape

- 字符上限按 Unicode 字符数算；AGENTS.md 的 24 KiB 按字节算。上限见 `limits`，是起步值，只报警，不拦。
- AGENTS.md 本次改过时：行数和字节数按项目默认档的上限查。
- overview（`docs/architecture/overview.md`）、运维手册（`docs/ops/runbook.md`）、总参考（`docs/architecture/master-reference.md`）本次改过时，按全文行数查：超过 200、300、80 行就报警（`limits` 的 `overview_lines`、`runbook_lines`、`master_lines`，每档一个数，不分档位）。恰好等于上限不报。
- 本次改过的 spec 和 plan：全文字符数按这份 spec 自己的 `Tier:` 的上限查。
- 本次改过的 standard 起的 spec，还查「给你看的一页」：是不是第一个 `## ` 节、有没有超过 `intro_lines`（默认 40）行、里面有没有代号（「要你定的」那一行和注释行除外）、引的验收号存不存在。「是不是第一节」只查新写的 spec（定义见核心细则的「页头」；没有 `baseline_commit` 的项目是 init 起步的，全部算新写的；`--all --report` 查全部）：接入前的老 spec 没有这一节，改了也不报，其余三项也就不查；已经有这一节的，其余三项照查。
- 本次改过的 heavy 的 spec，`Status: draft`、又是新写的（判法同上一条），正文里没有标题以「防谁」开头的一节，报警：缺「防谁和怎么定级」。只在起草时提醒；批过 ready 的和已经冻结的不报，`--all --report` 也一样。
- 本次把 heavy 的新 spec 改成 `Status: ready`（改之前不是 ready），它的 log.md 里没有以 `## 可测性试译` 开头的标题行，报警：批 ready 之前要做一次可测性试译。只在改成 ready 的那次改动里提醒；`--all` 不报；只看标题在不在，不看清单处置完没有。
- plan 里新增的 `## ` 标题不在规定的几个（当前 / 需要你、步骤、交接、Open、验收矩阵）和 `plan_extra_headings` 里，或者有不止一个 `## 交接`，报「大段记录」，建议挪进 log.md。
- log.md 被删或被改掉了行，报警（它只许追加）。
- 新增的行超过 `line_chars`（默认 600）字符，报警。不查围栏代码块、以 `|` 开头的表格行、log.md 和 research/ 下的文件。

### codes

- 这份 spec 旁边有 decisions.md，或它自己的 Tier 是 standard 以上时，本次改过的 spec.md 和 plan.md 里新增的行（围栏代码块和以 `<!--` 开头的行除外）如果出现「登记前缀 + 数字」的词，而这个词在本仓库的定义处都找不到，就报警。
- 定义只认标题：每份 spec 旁边的 decisions.md、evidence.md、log.md 的标题，项目级的 `docs/decisions.md` 的标题（R1、R2…，项目级拍板的卡），以及已经有 `docs/adr/` 的项目里 `docs/adr/*.md` 的标题。正文里顺口提到的不算定义。
- 前缀默认 D、E、P、M、R（R 是项目级拍板的卡），项目可以用 `code_prefixes` 追加。前缀要登记，免得把 ES2022、H1 误当成代号。

### index

- 在内存里重新生成入口页，和 `docs/README.md` 逐行比（忽略行尾空白），不一样就报「过期」；文件不存在也报警。
- `Changes` 指的节名在旧 spec 里不存在，报警；只在涉及的 spec 本次动过时报：写 `Changes` 的任一份，或者被指的旧 spec 本身（`--all --report` 照报）。都没动就不报，免得每个 PR 都报一遍改不了的老问题。旧 spec 那一节里写的「实现位置」，文件不存在，或文件里找不到那个名字（按子串找），也报警。只查被 `Changes` 指到的节。
- 内容和代码是否一致，脚本查不了，靠评审。
- 入口页的格式见下文「入口页长什么样」。

### 公开路径保护

公开项目在 `.sdd/config.json` 顶层设 `"public_paths": true`，独立于 notes。已有项目不自动开启。不要把本机路径写入公开配置。启用后，不从文档或公开配置探测本机资料。

- 在仓库根目录执行 `git rev-parse --git-common-dir`。在返回的目录下建可选的 `sdd-private.json`，只给本人读写（0600）。每个克隆独立登记，多个 worktree 共用。只使用本人确认的映射。示例仅说明结构，真实值不放进仓库。
  ```json
  {"paths":{"notes":"/absolute/private-directory"},"terms":["example-internal-label"]}
  ```
- `paths` 是资料别名到绝对路径的映射，`terms` 是额外拦截的非空字符串数组。别存密码和密钥。证据编号在私有索引里查。找不到必要资料就停下该项，不能从其他目录猜测。已配置的笔记继续检查 Git 目录。
- 提交前装好并执行 `--staged`，PR 跑常规检查。检查新增文本及新增或改名的文件名，拦截以 -notes、-uxkit、-design 结尾的目录段和上级私有目录引用，普通 release-notes/ 目录除外。本机另拦路径末段、当前用户主目录及私有词表，CI 只用通用规则。其他用户主目录仅提醒，避免误拦测试样本。`--all --report` 对历史存量只提醒。该项不接受 known 豁免。
- 不回显命中原文。不能代替密钥扫描或人工检查。提交消息、PR 文案、二进制、超出工作区文本读取上限的文件和被后续提交删掉的内容需要另查。首次公开前检查完整历史。推送后的 CI 无法撤回已公开的内容。

### notes

- 未开启公开路径保护时，笔记目录是 config 里 `modules.notes.path`；没写就是 `../<项目目录名>-notes`；文档里写到的 `../xxx-notes` 路径也一并查。目录存在却不是 git 仓库（没有 `.git`），就报警；目录不存在就跳过（CI 里本来就没有）。
- git 跟踪的 .md 文件（含 research/）里出现 `modules.notes.sensitive` 里的词（不分大小写），报警。只看本次新增的行：`--staged` 看这次暂存的，不带模式看这个分支新增的；`--all --report` 看全文。老文档里早就有的词不每个 PR 都报。

### delivery

- 只在 config 里写了 `delivery_repo`（字符串）时跑。它是代码要交去的那个仓库的目录，相对项目根，也可以写绝对路径或 `~` 开头的路径。
- 查的是 spec.md 本身在本次改动里、而且还没冻结（没有 Status、draft、ready）的 spec。只改了 plan.md 或代码的不查。`--staged` 和 `--all --report` 也跑；`--status` 不跑。
- 去目标仓库里找规则文件，文件名按磁盘上的大小写认：
  - `AGENTS.md`、`CLAUDE.md`、`CONTRIBUTING.md`：仓库根找一遍；写了 `delivery_path`（代码放在目标仓库的哪个目录）时，从根到那个目录的每一层都找，别的子目录不找。`delivery_path` 先规整掉 `.` 和中间的 `..`，反斜杠当斜杠看；规整后跑出仓库的、绝对路径、不是字符串的，都只看仓库根。
  - 只在仓库根找的：`.cursorrules`、`.cursor/rules`、`.claude/rules`、`.github/copilot-instructions.md`、`.github/CONTRIBUTING.md`、`.github/pull_request_template.md`、`.github/PULL_REQUEST_TEMPLATE.md`。
  - 只有一行导入的 `CLAUDE.md`（比如 `@AGENTS.md`）不算，规则在被导入的那个文件里。
- 找到的每个规则文件，spec 的「外部依据」一节要写到它，写成「目标仓库目录名/路径」，比如目标仓库的目录叫 `upstream` 就写 `upstream/AGENTS.md`。前面可以接 `./` 或 `../`；前面接别的目录名的不算（包括绝对路径），那可能是另一个地方的同名目录；只写文件名不算，因为项目自己也有同名文件；写在别的节里不算。
- 一份 spec 没写到的文件合成一条警，列出每个文件该怎么写。
- `delivery_repo` 指的不是一个存在的目录：在本机报一条警（记在 `.sdd/config.json` 上）；CI 里不报，那里通常没有检出目标仓库；这次没动 spec 也不报。
- 它只查「写没写到」。读没读、硬规则抄没抄进 spec，靠评审。lint 和格式化配置不在查的名单里，照样要读。

### gate-files

- 只在不带模式的完整检查里跑，push 事件、`--staged`、`--all --report` 里不跑。永远只报警，`known` 放不过它。
- 门禁文件 = CI 跑的是 PR 自己改过的、能让检查闭嘴的文件：`.github/workflows/` 下的任何文件、`lefthook.yml`（含 `.yaml`、`.lefthook.yml`、`lefthook-local.yml`）、`.sdd/config.json`、`.sdd/spec-check.py`、`.claude/settings.json`，和测试运行配置（`vitest.config.*`、`playwright.config.*`、`jest.config.*`、`pytest.ini`、任何目录下的 `conftest.py`；`pyproject.toml` 和 `setup.cfg` 只看 pytest 的段落；package.json 只看 `scripts.test*`）。和 tamper 一节的「测试运行配置」是同一份清单。新加、改、删、改名都算，每个文件报一条：`改了门禁文件（CI 流程）：这类 PR 不开自动合并，由 owner 来合；评审包（--review-pack）会列出这处改动`。
- 脚本拦不住这类改动（同一个 PR 能把脚本一起改掉），所以底线是「由 owner 来合」：看到这条警，评审不开自动合并。
- `.sdd/config.json` 的 `known` 里这次新增了不带 `message` 的条目（它会放过这个文件里这一类的全部发现，包括以后新冒出来的），再报一条，写明是哪个检查、哪个文件。老条目不重复报；带 `message` 的（`--all --report --save` 生成的）不报。
- `--review-pack` 把这些发现单列一节，和 `docs-sync`、规矩被删改的提醒放在一起。

### spec-scope

standard 或 heavy 项目的普通范围检查中，改到 `architecture_paths` 或 `ops_paths`，但没有关联规格或只关联 lite 时，合并提示一次，改名看新旧路径。即使同步了文档也提示。push、暂存和全库报告不提示。提醒评审对照实际改动核实归属，不自动升档、不阻断、不发起重放。关联了 standard 或 heavy 也要人工核对是否关联正确。

### docs-sync

- 只在不带模式的完整检查里跑，push 事件里不跑，只报警，列给评审。
- overview：本 PR 改了某份 spec 的「接口」一节（新加的 spec 里这一节有实际内容也算；内容是「无」不算），而且项目里有 `docs/architecture/overview.md`；或者改了 config 的 `architecture_paths` 登记的路径；这两种情况下 overview 本 PR 没动，就报警。overview 写的是现在的样子，spec 还没做完的话，等改成 implemented 的那个 PR 一起改也行，所以它只是请评审问一句。
- 运维手册：本 PR 动了 config 的 `ops_paths` 登记的路径（部署脚本、迁移、`.env.example` 这类），`docs/ops/runbook.md` 本 PR 没动，就报警。项目不部署就不登记 `ops_paths`，这一项不会出现。
- 两个路径键都是通配模式（`*`、`**`、`?`）数组；改名的文件新旧路径任一个匹配就算。

### roadmap

- 开了路线图、项目里有总参考才跑；`--staged` 不跑。只警。清单只是计划，开工规则（`--status` 怎么挑 spec）不看它。
- 清单 = 总参考里标题 `### 当前阶段的 spec` 下面的表，每行第一格是 spec，第二格是依赖；表头行和写「待定」「（暂无）」的行不算。第一格认两位编号、目录名、`features/x` 或 `docs/features/x` 这样的路径、指向 spec.md 的 markdown 链接。
- 有清单时，Status 是 draft 或 ready 的 spec 不在清单里，每份报一条。平时只看本次动过的 spec，`--all --report` 看全部。implemented、superseded 的不看：以前阶段做完的 spec 不用留在清单里。
- 清单不写状态。哪一行多写了第三格、写的又不是「没开始」「待定」，而这一行找不到对应的 spec，报一条（多半是名字和目录名对不上）。本次改过总参考或 `--all --report` 时才查。
- 只在 `--all --report` 里提醒的两条：「目标和不做」一节里没有「典型场景」和「怎样算成功」（缺产品简报）；没有 `### 当前阶段的 spec` 这个标题（缺清单）。平时的 PR 不报，免得每个 PR 都响；`sdd upgrade` 收尾时跑一次，转告 owner。

### later

- 只在不带模式的完整检查里跑，push 事件里不跑，只报警。
- 本 PR 把某份 spec 的 Status 从别的值改成 implemented（本来就是 implemented 的不算）时，plan 的 `## Open` 一节、spec 的 `## 开放问题` 一节只要不是「无」「（无）」「没有」「（暂无）」（去掉空行、注释、标点之后），就报警：没了结的挪进总参考的「## 以后再说」（lite 是 `docs/later.md`），已经定了的把这一节改成（无）。
- 「以后再说」的格式和 `--status` 怎么读它，见「模式」一节的 `--status`。

### handoff

- 工作区或这个分支自分叉点以来，有 .md 以外的改动（`.sdd/local/` 除外），仓库里也有 plan.md，却一份 plan.md 都没动，就报警。
- CI 里不报：它提醒的是停下前的会话重写 plan，CI 里没人能照做。本地不带模式跑和 `--handoff`（Stop 钩子）照报。

### timing

`--run` 会把每次门禁的耗时记到本机的 `.sdd/local/timing.jsonl`（不进 git）。每行是一个 JSON 对象，字段 `ts`（时间）、`gate`（门禁）、`seconds`、`exit`（退出码）、`scenario`（pre-commit / stop / manual）、`tree`、`failed`（失败用例名，门禁退出码非 0 且配了报告时才有）。`tree` 是 `git write-tree` 的结果：同一次提交里各个 job 拿到的值相同，用来把一次提交的耗时加总。`--staged` 自己也记一行，门禁名是 `staged`。

- 情况 1：最近 3 次提交（按 pre-commit 场景的 tree 分组），每次加总都超过上限。上限取 `commit_time_limit_s`；没写就取「30 秒」和「`measured.seconds` 里提交时门禁耗时合计 × 1.5」中较大的那个。
- 情况 2：同一个门禁在本机最近 3 次都失败（三次的失败用例名有交集时，说的是那条用例），而 HEAD 的 CI 通过了。有 `gh` 就由脚本查 CI 结果；没有 `gh` 或设了 `SDD_NO_GH`，只报「本机连续失败」，由 agent 对照这次 PR 的 CI 结果确认。
- 出现任一种，`timing` 报警，`--status` 也提示「建议重新实测（`--measure`）」。owner 回一句才改，不回就照旧；脚本不自己改配置或钩子。
- `timing` 只在不带模式的完整检查里跑。

### trace

- 只查 Tier 是 standard 以上的 spec。不带模式时查这个 PR 归属的 spec；`--all --report` 查所有这样的 spec。
- 用例名匹配：拿这份 spec 的编号、目录名逐个找 `<名字>[ _]验收[ _]?(\d+)`，后面允许跟 `(标签)`，比如 `03 验收 40 (routes):`。名字里的 `-` 和 `_` 等价，所以 Python 写 `test_custom_vendors_验收_3` 也算。一条用例点名多条时写 `04 验收 7、8`。
- 两处来源：一是测试源码里的用例名，二是测试报告里的用例（先看用例自己的标题，标题里没有才看带外层 describe 的全名）。只数用例名：注释里、普通字符串里、生产代码里写的「验收 3」都不算点名。源码里认这些写法（只看测试文件，见 tamper 一节的默认清单）：
  - JS / TS（`.js .jsx .mjs .cjs .ts .tsx .vue .svelte`）：`it`、`test`、`describe` 的标题字符串，带 `.each`、`.skip` 这类修饰也行；
  - Python：`test` 开头的函数名（含 `async def`）和 `Test` 开头的类名；
  - Go：`t.Run("…")` 的标题和 `func Test…`；
  - Rust：`#[test]`（含 `#[tokio::test]`）后面的 `fn` 名；
  - Kotlin：反引号函数名和 `fun` 名；Java：`@DisplayName("…")` 和方法名；C#：`DisplayName("…")`、`DisplayName = "…"` 和方法名（含 `Task` 方法）；Swift：`@Test("…")`、`@Suite("…")` 和 `func` 名；
  - Ruby（RSpec）：`it "…"`、`describe "…"`、`context "…"` 的标题；
  - 其他语言：`def`、`fn`、`func`、`function`、`void` 后面的函数名。
  这些语言的注释（行注释、块注释，Ruby 和 shell 的 `#` 行）里的都不算。Go、Rust、Java 这些没有报告解析器的语言，只有源码这一路。
- 报告：config 的 `test_reports` 给出每个门禁的报告路径。目前有三种报告的解析器：vitest（jest 格式）、Playwright、pytest 的 pytest-json-report 插件。统一成「用例 → passed / failed / skipped」：vitest 里除了 passed 和 failed 的都算 skipped（含 todo）；同一文件里同名用例有多次结果时取最后一次。
- 「改成 implemented」= 这个 PR 里这份 spec 的 Status 从别的值变成 implemented（本来就是 implemented 的不算）；push 事件（不经 PR）里没有这个动作。
- 判定：
  1. 点名了 spec 里不存在的验收号：拦（`--staged` 里只做这一项，只看暂存的测试文件）。
  2. 有验收既没有用例点名，又没标（人工）/（live）：警；这次改动把这份 spec 改成 implemented 时，拦。
  3. 点名某条验收的用例，在报告里出现了、但一条都没通过：只要有被跳过的（不管有没有失败的）：拦，任何时候。全是失败的：平时不重复报（失败的用例由测试 job 自己拦），改成 implemented 的那一次按 3a 拦。有通过的、另有被跳过的（通过和跳过混在一起）：只警，列出被跳过的。
  3a. 这次把 spec 改成 implemented，而且配了测试报告时：每条验收（标了（人工）/（live）的除外）都要有至少一条点名它、并且在报告里是通过的用例，否则拦。点名了但报告里没有（缺席），或只有失败的，都算没通过。
  3b. 标了（平台）的验收（写成「（平台）」或「（平台：macOS）」）：只能在某些平台上跑，别的平台的 CI 上点名的用例都被跳过是正常的，所以第 3 条在这里降成警，并提醒请 owner 或在那个平台上的会话确认。它还是要有用例点名（没有照第 2 条），失败了、缺席了照第 3a 条拦。
  4. 点名的用例在报告里找不到（缺席）：平时只警（源码里有用例点名这条验收，报告里却一条都没有，没跑？）。只有改成 implemented 的那一刻、而且配了报告，才按 3a 拦。
  5. 测试报告读不了或不存在：每个警一条；一份报告都没读到、而源码里有点名时，再警「没配 test_reports」，「跑没跑」这一条就只能报警。
  6. spec 里找不到 `## 验收标准` 下的编号条目：ready 或 implemented 时警。
- （人工）（live）的条目不要求有用例点名，也不要求出现在 CI 报告里；它们和（平台）的条目一起列进验收清单（`--status`）。

### tamper

- 只在不带模式的完整检查里跑（`--staged` 和 `--all --report` 不跑），push 事件里不跑。只改文档的 PR 也不跑，除非它改了 `tamper_files` 里登记的文件：这样登记成 .md 的基线被整份换掉，照样查得到。
- 按哪一档跑：取「本 PR 碰到的 spec 里最高的档」和「项目默认档」中更高的那个，是 standard 以上才跑。所以没动任何 spec 的 PR 按项目默认档跑，PR 顺手改一份 lite spec 的 plan 也不会让它停跑；汇总行写明实际用的档位（「· tamper 按 standard 档」）。
- 「定下的测试」= 分叉点上已有的测试文件和测试运行配置（本 PR 里状态是「新增」的不算）；heavy 再加上 log.md 里 `测试作者提交：<提交号>` 那次提交里、本 PR 新增的测试文件。
- 默认算测试的文件：`*.test.*`、`*.spec.*`、`__tests__/`、`test_*.py`、`*_test.py`、`*_test.go`、`*Test.kt`、`*Test.java`、`*Tests.swift`、`*_spec.rb`、`tests/`、`e2e/`、`__snapshots__/`（快照：测试存下来的一份期望输出）、`fixtures/`（测试数据）、`mocks/`（伪对象）。`test_globs` 整个替换这份默认清单，`tamper_files` 往里追加。
- 「运行器会收的名字」= 是代码文件、而且文件名（不看所在目录）匹配上面前十项（`tests/`、`e2e/`、`__snapshots__/`、`fixtures/`、`mocks/` 这些目录不算，因为放在 `tests/` 里的 `disabled_a.py` 照样不会被收）；配了 `test_globs` 就按它，`tamper_files` 也算。
- 默认算测试运行配置的：`vitest.config.*`、`playwright.config.*`、`jest.config.*`、`pytest.ini`、`pyproject.toml`、`setup.cfg`、任何目录下的 `conftest.py`、package.json（只看 `scripts.test*` 的改动）。`pyproject.toml` 和 `setup.cfg` 只看 pytest 的段落（段落名里有 pytest 的，如 `[tool.pytest.ini_options]`、`[tool:pytest]`），别的段落（项目名、依赖）的改动不理；其余运行配置整个文件都看。
- 四种阻断信号：
  1. 同一个文件里删掉的断言比新加的多（断言认 `expect(`、`assert`、`self.assert`、`.should`）；或者删掉一个定下的测试文件（不管里面有没有断言）；或者把定下的测试文件改名成运行器不收的名字（等于删掉了它，比如 `tests/test_a.py` 改成 `tests/disabled_a.py`、`src/a.test.ts` 改成 `src/a.test.ts.bak`；改名成另一个运行器会收的名字不算）；
  2. 新加了跳过。认这些写法：`.skip(`；`describe`、`it`、`test`、`suite` 后面的 `.skip` 或 `.fixme`（不带括号被引用也算，如 `const d = c ? describe : describe.skip`）；`.runIf(`；`skipIf(`、`skipUnless(`（含 `from unittest import skipIf` 之后直接写的 `@skipIf(`）；`@skip(`；`xit(`、`xdescribe(`、`xtest(`；`.todo(`；`unittest.skip`、`unittest.skipIf`、`unittest.skipUnless`、`self.skipTest(`、`raise unittest.SkipTest`；`pytest.mark.skip`（含 `skipif`）、`pytest.skip(`。按环境变量整组跳过的写法也算；
  3. 新加了只跑一条（`.only(`、`fit(`、`fdescribe(`）；
  4. 改了运行配置里的 include、exclude、retry、retries、testMatch、testIgnore、testpaths、addopts、reruns（不分大小写；新增的行和被删掉的行一样判：删掉 `addopts` 那行也拦）；package.json 里 `scripts.test*` 被删掉，或改动前后的命令里带这些词（改动前有、改完去掉了，也算），也算。
- 运行配置、package.json 的 `scripts.test*` 有任何改动，不管改的是不是上面那几个词，都至少列给评审（警）；PR 新加的运行配置文件（没有旧版本可比）也列给评审，写明里面有哪几个关键词，请评审核对它没有把定下的测试排除在外（`pyproject.toml`、`setup.cfg`、package.json 新加时，没有 pytest 段落或 `scripts.test*` 就不列）。
- 其余改动（调大超时、快照整份重生成、改了断言那一行）只警，列给评审。
- 「写了理由」= 本 PR 在 log.md 里新增的行，或基线到 HEAD 之间的提交说明里，有一行 `测试改动：<文件> · 用例 · 为什么`，文件路径和被标出的文件相同（一边是另一边的路径后缀也算）。改名的情形写新名字。
- 规矩被删改（只报警，不分档位，不理会「只改文档」，lite 也报；push 事件里不跑）：AGENTS.md 的「硬规矩」一节、`docs/spec-driven-dev.md` 的「本项目补充」一节（含小节）里，被删掉或改掉的行，列给评审。lite 的 AGENTS.md 没有「硬规矩」这一节，硬规矩写在「## 本项目要点」里，这一节也算。删改或放宽这两节要 owner 点名批准，提交说明写 `规则改动：哪条 · 为什么 · 「原话」`；提交说明里有这一行，警里会带上它。只新增行不报；这两个文件本次新建不报；整节被删，每一行都算被删。

### special-case

- 生产代码（扩展名是代码、不匹配测试 glob、不匹配 `helper_globs`、不在 `.sdd/`、`.claude/`、`.github/` 下的文件）新增的行里，出现下面这些，就报警：`process.env.VITEST`、`JEST_WORKER_ID`、`NODE_ENV === 'test'`（`==` 也算）、`import.meta.vitest`、`PYTEST_CURRENT_TEST`、`"pytest" in sys.modules`；或者注释部分有 for the test、hardcode、hard-code、为了测试、测试专用。
- 登记过的测试接缝变量（项目有意留给测试切换行为的环境变量，见 `seam_vars`）出现在同一行就放行。
- 不带模式时 standard 以上的 PR 才跑，`--all --report` 也跑，`--staged` 不跑。

### review

- 只在不带模式的完整检查里跑，不是只改文档的 PR。对 PR 归属的每份 standard 以上的 spec：
  - 没有 log.md，拦。
  - 本次改动里没有新增评审记录（`## 评审 · …` 的标题行不在新增的行里），拦。也就是说每个 PR 要有自己的一条记录。有多条新增记录时取最后一条。
  - 记录的格式见 `references/review.md`：标题要有 `审过 <7 到 40 位十六进制提交号>` 且这个提交在仓库里；有 `结论：通过`（不通过或缺结论，拦）；有 `突变：` 这一行；每条发现行 `- [blocker|major|建议] … · <处置>` 的最后一段要以 `已修 <提交号>`、`不修：` 或 `交 owner` 开头。[blocker] 的处置只能是 `已修 <提交号>` 或 `交 owner`，写 `不修：` 的 blocker，拦（`证据：` 全角半角冒号都认）。blocker 或 major 没写 `证据：`，只警，说明只算建议。
- 带证据的 blocker 写 `交 owner`：结论照写，但不要开自动合并。`review` 对这样的 blocker 报一条警：把它写进 plan 的「需要你」（plan 的「需要你」是空的时，警里会补一句），owner 回了再合。owner 的回复写成 log.md 里的一行 `owner 回复：<发现描述的前 8 个字> · 「原话」`，写在这条评审记录之后。标点不算，描述不到 8 个字就整段照抄。`owner 回复：全部 · 「原话」` 覆盖它之前所有评审记录里的「交 owner」。回过了，警就消失。这两处（`review` 的警和 `--status`）都看这份 spec 所有的评审记录，不只最新一条：前面的记录里还没回的「交 owner」，后来又追加了新记录也不会掉。`--status` 把还没回的（任何级别）列在「要你做的」里，log.md 里记下对上的回复之前，一直列着。
- 「审过之后只改了允许的内容」：对 `git rev-list --first-parent <审过>..<PR 头>` 里的每个提交，如果是合并提交、而且第二个父提交已经在目标分支上，就跳过（那是从目标分支合进来的）；其余提交改的只能是：log.md、plan.md；spec.md 里 `Status:`、`Approved:` 开头的行；总参考（`docs/architecture/master-reference.md`）阶段表的「状态」列和「## 以后再说」一节（其余列、其余行、其余小节动了都要复审）；lite 的 `docs/later.md`；以及 `--index` 重新生成的 `docs/README.md`（首行是「由 spec-check --index 生成，勿手改」；脚本只认首行，内容对不对由 `index` 检查比）。本地跑时，工作区里没提交的改动也按这个标准查。
- 单点核对：评审记录之后、本次新增的行 `单点核对：<提交号> · <看了什么> · 通过`，放行从「审过」到这个提交之间对文档（`.md`）和测试文件（`test_globs`、`tamper_files` 认的）的改动。不放行的：生产代码；门禁文件（`gate-files` 的那几类路径、`vitest.config.*` 这类测试运行配置、`package.json`、`pyproject.toml`、`setup.cfg`）；`AGENTS.md`、`CLAUDE.md`。这个提交之后的改动照上一条查。最后一段不以「通过」开头，拦；格式不对、提交号找不到、或者不在「审过」和 PR 头之间，拦。写在评审记录前面的、不是本次新增的，不算。它不是 `## 评审 · …` 记录，不计入轮数。
- `git merge-base --is-ancestor <审过> <PR 头>` 不成立（比如 rebase 过，提交号变了），要求复审。
- 本次改动里新增的评审记录超过三条，报一条警：超过三轮，停下来交 owner。只数这次新增的，目标分支上已有的记录不算。临时加的评审只要记成 `## 评审 · …` 就算一轮；`## 挑刺评审 · …` 不算；多个视角由汇总评审写成一条记录，算一轮。owner 说继续之后这条警还会在，可以登记进 `known`。
- 拦还是警跟这份 spec 的档位走（standard、heavy 都是拦）。

### 两项重放共用的规则

- 从 2.10.0 起，配置 `"ci_only_replay": true` 的项目只在 `GITHUB_ACTIONS=true` 时直接放行这两个入口，通用的 `CI` 环境变量无效。本机即使只跑一组也在创建 worktree 和执行门禁前退出 2。仅 owner 明确要求时使用 `--allow-local-replay`，不改变检查内容。未配置时沿用原入口。
- 基线必须全绿。超时、没跑测试、启动失败、异常退出和无法判定的全量结果退出 2。定向命令遇到这些情况回退全量。每次执行前删除该门禁的旧报告。
- 门禁在 `test_reports` 登记了报告，就要求本次新生成、可解析、有实际用例，结果与退出码一致。突变要有用例级失败和错误消息，测试工具、钩子、超时、导入和文件级错误不算。核对 Vitest、Jest 报告的用例总数（含跳过和 todo）和失败数，排除钩子栈、pytest 的准备和清理错误、Playwright 的超时和中断。旧代码验证还要有断言证据，如 `AssertionError` 或 `expect(...).`。自定义异常没有断言标识时，定向验证退回全量，全量结果也不会把它记为断言失败。无报告的旧门禁沿用退出码 0 通过、1 失败的约定，结合输出排除已知异常。旧门禁以 1 静默退出时，脚本仍按原约定判红，分不清工具错误和真实失败，建议登记报告。示例见 ci.md「定向测试和报告」。

### --red-on-base

项目的 PR 工作流已经执行这项检查时，只读当前提交的 CI 结果。本地先跑单个复现测试，不额外跑旧代码全量验证。例外见 ci.md「本地跑什么」。

- 只对 heavy 的 PR 跑；不是 heavy、只改文档、没有新增或改过的测试，都打印原因并退出 0。
- 在分叉点开一个临时 worktree，跑 install 门禁（配了的话）；再跑一遍 `test:unit`、`test:integration`（配了的），都没配就用 `test`，确认基线是绿的，不绿就退出 2。
- 再把本 PR 新加或改过的测试文件拷进去，默认整组重跑。按仓库相对路径筛出这些文件的结果。
- 可选 `red_on_base_by_test` 只加速第二轮。仅当上述测试门禁只有一个、命令可由 `gates` 或项目脚本确定、报告已登记，所有变更测试都是已跟踪、符合命名规则、可安全传参的普通文件时，才试定向命令。模板必须恰好有一个独立的 `{tests}`，脚本转义各路径并一次传入全部文件。报告必须覆盖每个变更文件且有实际执行的用例，至少一个变更文件出现断言失败。新增的「复现」用例按文件和完整标题匹配，pytest 可带参数后缀。全绿、缺用例、导入失败或其他证据不足时丢弃这轮结果，重新跑完整门禁。
- 导入失败 = 报告里文件级或套件级的错误，以及消息里有 `Cannot find module`、`ImportError`、`ModuleNotFoundError`、`is not a function`、`is not defined`、`Failed to resolve import`、`Failed to load url`。新功能在旧代码上导入失败仍按下条报警。
- 至少一条用例是断言失败，才算红。一条都没有时报警：全是导入失败（新功能的测试多半如此）、或者没有一条是红的。
- 新增行里用例名带「复现」的修 bug 测试（`it(` 或 `test(` 的名字，或 `def test_…复现…`），在旧代码上不是断言失败的红（绿的，或者是导入失败、被跳过、没出结果），每条报一条警。只报警不拦：同一个 PR 里先引入、后修好的 bug，在旧代码上本来就复现不出来；这种情况在评审记录里说明。评审看到这条警，要核对那条测试是不是真的复现了 bug。

### --mutants

项目的 PR 工作流已经执行这项检查时，整批重放只在 CI 跑。本机单独验证新突变和所修问题。例外见 ci.md「本地跑什么」。

- `--mutants --shard I/N` 只跑第 I 组。I 和 N 都是从 1 起的十进制正整数，I 不能大于 N。参数错误退出 2。按 spec 路径排序，每份按日志顺序，排除撤销项后轮流分配。空组不安装依赖，退出 0。不带参数仍跑全部。CI 必须用同一提交、事件基线提交号和组数，所有组全部成功才允许合并。两个重放模式显式指定空基线或找不到分叉点时退出 2（push 仍不重放）。接线见 ci.md「并行重放」。
- 每个实际运行的突变输出编号、测试选择方式、回退原因和执行秒数（不含安装和基线）。统计行给出回退个数、全量命令执行次数（含基线）、最慢突变。Vitest 输出能识别出已跟踪的文件名和毫秒数时，还列出最慢测试文件。统计按组计算，不输出命令或原始测试日志。
- 在「文件」和「原文」之间可以另写一行 `测试：tests/core/example.test.ts`。配置 `related_gates.test.by_test` 后优先选该文件。只接受仓库内被跟踪且符合测试命名的普通文件，不接受链接、选项、通配符或命令。无法使用就报警并按原有路径规则选择。没有这一行或未配置模板时照旧。
- `by_test` 示例见 ci.md「定向测试和报告」。占位符是单独一个参数。只能用同一门禁、同一项目的测试子集。基线不可用、未跑测试、相关命令超时或全绿都回退全量。只有变红的相关测试可以省掉全量。

- 只对 heavy 的 PR 跑；不是 heavy、只改文档、log.md 里没有可跑的突变，都打印原因并退出 0。
- 在 HEAD 的临时 worktree 里跑。范围是这份 spec 的 log.md 里所有没撤销的突变，不只本 PR 新登记的。先跑 install，再把用到的每个门禁在没改动的代码上跑一遍，不绿就退出 2（配了 `related_gates` 的门禁见下面）。
- 突变块的格式：标题 `### 突变 M3 · 04 验收 7 · 门禁 test`，下面一行 `文件：路径`，再是 `原文：` 和 `改成：`，各跟一个围栏代码块。撤销写一行 `撤销突变 M3：理由`。
- 块不完整、文件不存在、原文片段一次都找不到（突变过期）、原文片段出现多次，都拦。
- 打上突变后跑登记的门禁。确认测试失败才算杀死，仍然全绿算存活，拦。超时或全量结果无法判定退出 2。每个突变的超时是该门禁基线耗时的 3 倍，最少 5 秒。每个突变跑完立即还原。
- 配了 `related_gates` 的门禁，每个突变先跑相关测试，杀不死再跑全量，判定标准不变：
  - 先挑相关命令。写成字符串的，就是那个 `{file}` 模板。写成对象的，先用有效的 `by_test` 和「测试」行，否则按突变的「文件：」路径从上往下对 `rules`，第一条 `paths` 里有 glob 匹配上的生效；都没匹配上用 `default`（`{file}` 模板）；也没写 `default` 的，这个突变直接跑全量，不报警。glob 从项目根算起：`*` 不跨目录，`**` 跨目录，`NOTICE` 只匹配根目录那个；开头的 `./` 可写可不写。`cmd` 只能是跑测试的命令（跑一个测试目录、一个测试项目），不能是 `jq`、`grep`、lint 这类校验：它变红就算杀死，而全量门禁未必测得到这一处。
  - 先在没打突变的代码上跑一次相关命令当基线，同一个门禁的同一条命令只跑一次（按路径配的命令常被几个文件共用）。基线不绿或超时，用这条命令的文件的突变直接跑全量，每个文件报一条警。
  - 基线输出说一个测试都没跑（vitest 的 `No affected test files found`、`No test files found`，jest 的 `No tests found`，pytest 的 `no tests ran`，unittest 的 `Ran 0 tests`），不管退出码是几，都直接跑全量，每个文件报一条「一个测试都没跑」的警，点名文件：用的是 `{file}` 模板的，提示按路径给它配相关测试；用的是 `rules` 的，提示核对那条 `cmd`。同一份输出里另有跑过测试的汇总（`Test Files  3 passed`、`Tests: 4 passed`、`12 passed`，多包命令里别的包跑了）就不算。只认这几句，宁可漏判也不误判；别的测试工具没跑测试时只要退出非 0，就按上一条「基线不绿」处理。
  - 基线绿，就打上突变跑相关命令。只有确定杀死才省去全量。全绿、零测试、缺少已登记的报告、异常或超时都退回全量门禁。它的超时是相关基线耗时的 3 倍，最少 5 秒。
  - 相关命令和全量门禁用同一套环境变量，工作目录都是临时 worktree。相关命令跑的必须是全量门禁里那些测试的一部分，「子集红了全量一定红」才成立。按路径配的命令是人手写的映射，更要核对：它跑的目录在全量门禁的范围里，用的是同一个测试项目和同一套配置。
  - 这类门禁的全量基线用到时才跑：有突变要退回全量时跑一次，不绿仍然退出 2。没配 `related_gates` 的门禁和以前一样，一开始就跑基线。
  - 汇总行末尾多一段「其中相关测试杀死 N 个」；这一轮全量门禁一次都没跑时，再注明「（全量门禁这一轮没跑）」。
  - `related_gates` 写得不对的条目（字符串不带 `{file}`；对象里有 `rules`、`default`、`by_test` 以外的键，`rules` 不是数组、某条缺 `paths` 或 `cmd`，`default` 不带 `{file}`，三种选择方式都没写或 `by_test` 缺独立的 `{test}` 参数；门禁名没配）报一条警并忽略，那个门禁的突变照旧跑全量。

## 模式

| 模式 | 做什么 |
|---|---|
| 不带模式 | CI 用。按整个 PR 的范围跑全部检查，和目标分支的分叉点比（`origin/<目标分支>...HEAD`）。这样别人后来合进目标分支的改动，不会算到这个 PR 头上。直接推到分支（push 事件，不经 PR）时，改用上一个提交来比，而且只管 PR 的检查跳过：`review`、`tamper`、`gate-files`、`docs-sync`、`later`、`--red-on-base`、`--mutants`，以及 `trace` 里「改成 implemented」的那部分判断，不跑；其余检查（含 `status`、`approval`、`pairs`、`frozen` 这些完整性类，`trace` 的其余部分和 `special-case`）照跑。所以合并到目标分支之后，CI 里的 spec-check 仍然是绿的 |
| `--staged` | 提交时用。只看暂存的文件，跑 status、approval（HEAD 到暂存区）、pairs、frozen（以 HEAD 时的状态为准）、line-refs、todo-files、leftovers、numbering、shape、codes、notes、delivery，再加 `trace` 里「点名的验收号存在」这一项（被点名的 spec 是 standard 以上时）。不跑 index、handoff、timing、tamper、special-case、review，重跑提醒也不跑。跑完往 `.sdd/local/timing.jsonl` 记一行。目标：中等规模的项目在 2 秒以内 |
| `--local-heavy -- 命令 [参数...]` | 明确把本机前台命令排队，原目录直接执行，返回命令退出码，信号退出为 128 加信号编号。详见 references/ci.md「本地跑什么」 |
| `--run <门禁名>` | 按 config 的 `gates` 找到项目命令并执行（输出直通终端，工作目录是项目根），退出码原样传出；同时把这次花了多久、过没过追加到本机的 `.sdd/local/timing.jsonl`。钩子里的门禁一律经它来跑，`timing` 靠这份记录判断 |
| `--measure` | 实测：快检查要多久；全量测试要多久；在 agent 的环境里能不能全过。然后给一行建议和一段可以直接写进 config 的 JSON。它不自动改配置，但会实际执行项目命令，可能写文件或运行全量测试。须先核对项目限制和执行授权 |
| `--status` | 打印开工规则选中了哪份 spec、哪一步；在「等 owner 验收」时，列出（人工）（live）（平台）条目和这份 spec 放宽过的测试及理由（从 log.md 读）；接着是「以后再说」的条数和挡上线的条目，和一节「要你做的」；最后列出待回流 skill 的条目、已知偶发清单，以及 `timing` 的「建议重新实测」 |
| `--index` | 重新生成入口页 `docs/README.md`，被引用的节或实现位置有问题时先打印几行警 |
| `--review-pack` | 生成评审包，写到 `.sdd/local/` 下的一个文件，打印路径（内容见下文） |
| `--red-on-base` | 把本 PR 新加的测试，放到目标分支的旧代码上跑，只跑单元和集成测试。至少一条用例是断言失败，才算红 |
| `--mutants` | 把 log.md 里登记的突变逐个打上、跑登记的门禁、确认变红、再还原 |
| `--all --report` | 全量体检，不区分新旧内容，只打印，退出码恒为 0。接入已有项目时用。跑 status、approval、pairs、frozen、line-refs、todo-files、leftovers、numbering、shape、codes、notes、delivery、index、trace、special-case；不跑 handoff、timing、tamper、review、重跑提醒 |
| `--all --report --save` | 同上，并把会拦的发现按条写进 config 的 `known`（只记拦的，已在清单里的不重复），把 `baseline_commit` 记为当前 HEAD |
| `--handoff` | Stop 钩子用，跑 `handoff` 检查，只报警 |
| `--fingerprint` | 列出三样受管内容各自的状态：clean（和记下的指纹一致）、modified（被改过）或 missing（文件或标记不在） |
| `--stamp` | 重算三样受管内容的指纹，写回各自的标记。init 和 upgrade 写完内容后用 |
| `--version` | 打印 `spec-check <版本号>` |

**参数**

- `--base <分支>`：对比的目标分支，优先级最高。不带模式、`--review-pack`、`--red-on-base`、`--mutants`、`--handoff` 都用得上。
- `--tier <lite|standard|heavy>`：指定档位。接入前跑 `--all --report`、`--measure` 时用，`--stamp` 也用它填 `tier=`；接入后它会盖过核心块标记里的档位。
- `--scenario <pre-commit|stop|manual>`：`--run` 和 `--staged` 记耗时时写的场景。不写就看环境变量 `SDD_SCENARIO`，再看是不是在 git 钩子里（有 `GIT_INDEX_FILE` 就是 pre-commit），都不是就记 manual。

**`--measure` 怎么测、怎么建议**

- 依次在当前环境（也就是 agent 的环境）里跑 format:check、lint、typecheck 和 test 各一次，每个最多 900 秒；没配的门禁标「未配置」。一个门禁都没配，退出 2。
- 快检查 = format:check、lint、typecheck 这些 test 系以外的门禁；全量 = test。输出恰好是一行以 TODO 开头的门禁算「占位输出」。
- 门禁还是占位时不测，建议先把用到的门禁都带上（含全量测试），接上真实工具后再跑。00-foundation 的 plan 第 1 步末尾已经写了这件事。
- 否则：全量测试通过、快检查没有失败、快检查和全量测试合计在 30 秒以内，建议提交时带上全量测试；超过了、或在这里没全过，建议提交时只跑快检查（或只跑受改动影响的测试），全量交给 CI。没配全量测试门禁，就只跑快检查。不管哪种，CI 都跑全量，合并前必须全绿。
- 给出的 JSON 有三个键：`commit_gates`（建议提交时跑的门禁）、`commit_time_limit_s`（提交时检查耗时上限，取 30 和「这些门禁耗时合计 × 1.5」中较大的那个，取整）、`measured`（`date`、`seconds`、`agent_env_pass`，门禁名到秒数、到是否通过）。
- owner 确认后，agent 把结果写进 `.sdd/config.json`；装了钩子的再改钩子；单独成一个提交。

**`--status` 怎么挑 spec**

- 只挑 Status 是 ready 而且 plan 里还有没勾步骤的 spec。开了路线图时先挑 architecture 下编号最小的一份；没有，再看 features 下的，多于一份就列出来请 owner 指定。没开路线图时，有几份就列几份。
- 打印当前 spec、plan 进度（已勾步骤数 / 总数）、第一个没勾的步骤、plan 里的「需要你」。
- 只剩最后一步「owner 验收 → 改 Status」没勾时，打印「在等 owner 验收」，再列这份 spec 里标（人工）（live）（平台）的验收（owner 亲自看、在场，或由在那个平台上的会话确认），和它的 log.md 里所有 `测试改动：文件 · 用例 · 为什么` 行。
- 开了路线图、总参考里有「当前阶段的 spec」清单时，打印 `当前阶段的 spec（总参考的清单，共 N 条；只是计划，开工仍只认 Status: ready）：`，每条一行 `名字 · 状态 · 依赖：…`。状态是那份 spec 页头的 Status 原文；找不到对应 spec 的（还没建文件夹）写「没开始」。
- 接着是「以后再说」：读总参考（`docs/architecture/master-reference.md`）的 `## 以后再说` 一节，和 lite 的 `docs/later.md` 整份。条目 = 列表项（`- `、`* `、`+ ` 或 `1. ` 开头，可带 `[ ]` 复选框），格式 `什么事 · 谁做 · 什么时候做或挡着什么 · 出处`，注释、围栏代码块和不是列表项的说明文字不算。第三段以「挡」开头的条目算挡上线。打印 `以后再说：共 N 条（路径）`，有挡上线的接上 `，其中挡上线 K 条：` 并把它们逐条列出来。有这一节或这个文件才打印。
- 再是「要你做的」，有内容才打印：`要你做的（N 条）：`，按顺序列三样：所有 plan 的「需要你」不为空的 spec（不管什么状态，「无」「—」不算）；上面那些挡上线的「以后再说」；还没回的「交 owner」（这份 spec 所有评审记录里处置是交 owner 的发现，只要它所在的记录之后，log.md 里还没有 `owner 回复：` 答它，就一直列着）。
- 最后列出 docs/spec-driven-dev.md 和 AGENTS.md 里 `### 待回流 skill` 小节下以 `- ` 开头的条目、config 的 `flaky` 清单，以及 `timing` 给出的「建议重新实测」。

**`--review-pack` 里有什么**

写到 `.sdd/local/review-pack-<spec 编号>-<HEAD 前 7 位>.md`，内容依次是：每份归属 spec 的全文；本 PR 的 diff（去掉 log.md 和 plan.md）；本 PR 新增或改动的测试，和点名了这些 spec 验收的测试文件；`tamper` 的输出（含作者写的理由）；一节「门禁文件的改动、该同步没同步的文档、被删改的规矩」，是 `gate-files`、`docs-sync` 和 tamper 里规矩被删改的那几条警，评审要逐条核对；heavy 再加 plan 里的 `## 验收矩阵`（到下一个 `## ` 小节为止，作者写的交接不在里面）。这次改动没动任何 spec 文件夹时退出 2。

**`--handoff` 怎么阻止停下**

- 它从标准输入读钩子传来的 JSON（读不到或不是对象就当空的）。有警告时，把警告写到标准错误输出、以 2 退出，阻止停下一次，让模型看到。
- 输入里 `stop_hook_active` 为真时（已经被拦过一次）把警告打印到标准输出、以 0 退出，防止死循环。
- 遇到环境错误（比如没接入）或脚本内部错误，也只打印一句、以 0 退出，不阻止停下。
- 这个通道已在 2026-10-16 构建时对照 Claude Code 的 hooks 文档核对过。

### 指纹怎么算

skill 管三样东西，各带一个版本号和内容指纹：

- AGENTS.md 里 `<!-- sdd:core v=<版本> tier=<档> hash=<指纹> -->` 到 `<!-- /sdd:core -->` 之间的核心块。
- docs/spec-driven-dev.md 里 `<!-- sdd:process v=<版本> tier=<档> modules=<模块,逗号隔开> hash=<指纹> -->` 到 `<!-- /sdd:process -->` 之间的受管区。
- `.sdd/spec-check.py` 的第二行 `# sdd:spec-check v=<版本> hash=<指纹>`。

找标记时，围栏代码块里的行不算；标记各自单独占一行。指纹这样算：

- 核心块和受管区：取开标记和关标记之间的所有行（标记行本身不算，所以改 `tier=` 不会破坏指纹）。先把换行统一成 `\n`，再把每一行去掉行尾空白、末尾补一个 `\n`，依次拼起来，按 UTF-8 算 sha256，取十六进制的前 12 位。
- spec-check.py：除第二行以外的所有行，其余做法同上（文件末尾那个空行不算一行）。

`--fingerprint` 每样输出一行 `<名称> <路径>: <状态>（v=… tier=… 记下 … 现算 …）`，名称依次是 `core`、`process`、`spec-check`。spec-check 那一项说的是正在运行的这份脚本，所以要在项目里用 `.sdd/spec-check.py` 跑才有意义。

`--stamp` 先算后写：档位取 `--tier`，没给就取标记里已有的合法档位；都没有而又有标记要写，退出 2；把 `v=` 写成脚本的版本号，`tier=` 写成档位，`hash=` 写成新指纹；受管区标记的 `modules=` 按档位默认的模块加 config `modules` 里开的重算，按 roadmap、architecture、index、decisions、evidence、critique、matrix、replace、notes 的顺序用逗号连起来，没有就写 `none`；再把正在运行的这份脚本的第二行改成新的 `v=`、`hash=`。重写的文件里换行统一成 `\n`。

### 入口页长什么样

`docs/README.md` 整份由 `--index` 生成，`index` 检查拿同样的算法在内存里再生成一份来比。格式：

```
由 spec-check --index 生成，勿手改

# 入口页

## 规格一览

- [00](architecture/00-foundation/spec.md) · implemented · 00 · 地基：扫描发票，识别成记录 · 需要你：无
- [01](architecture/01-summary-archive/spec.md) · ready · 同一张发票扫两次只算一次；… · 需要你：验收。请照 spec 开头…

## 被改过的节

- 00 §落盘格式 ← 01
  实现位置：src/records.ts → InvoiceRecord
```

- 第一行是固定的「由 spec-check --index 生成，勿手改」，空一行后是 `# 入口页`，再是 `## 规格一览` 和 `## 被改过的节` 两节，文件以换行结尾。
- 规格一览：每份 spec 一行 `- [<id>](<相对 docs/ 的路径>) · <Status 原文> · <做什么> · 需要你：<…>`。先排 architecture（按编号），再排 features（按目录名），最后是其他目录。
- 「做什么」取 spec 里围栏代码块以外第一行 `做什么：…`（行首可以带 `- `）；没有就用 H1 标题，没有标题就用目录名。空白压成一个空格，超过 80 个字符就截断加 `…`。
- 「需要你」取 plan.md 里第一行 `需要你：…`，超过 60 个字符截断加 `…`；没有 plan 或没有这一行写 `—`。Status 行缺失时 Status 位置写「（无 Status）」。
- 被改过的节：按（被改的旧 spec，节）分组，一组一行 `- <旧 id> §<节> ← <新 id> ← <新 id>`。同一节被多份 spec 改过时，按各自最早的合格 `Approved:` 日期排先后，没有合格日期的排最后，日期相同按 spec 顺序。`Changes: Y（取代）` 或没写节名的，写成 `<旧 id>（整份）`。
- 一组后面，旧 spec 那一节里每个 `实现位置：<路径> → <名字>` 另起一行，缩进两个空格原样列出。
- 没有任何 `Changes` 时这一节写「（没有）」。

## 钩子和 CI

```
git commit ─► lefthook ─► spec-check --staged
                        └► spec-check --run <门禁>（记耗时，给 timing 用）
Claude 停下 ─► Stop 钩子 ─► spec-check --handoff（只报警）
开 PR ──────► CI ─► 测试 job（产出 JSON 报告）
                  └► spec-check job：不带模式（PR 和 push 都跑）
                      + --red-on-base + --mutants（只在 PR 里跑）
                  └► 汇总检查 ci-ok = 必需检查，硬底线
```

**lefthook**

- pre-commit 加一项 job，`python3 .sdd/spec-check.py --staged`。不加文件过滤，每次都跑，由脚本自己挑要查的文件。
- 接入时实测选进来的门禁，各一个 job，一律写成 `python3 .sdd/spec-check.py --run <门禁名>`。
- 项目已有 lefthook.yml 的，追加一个 `sdd` job，并把选进提交时跑的门禁改成经 `--run`。
- lite 只在项目已经装了 lefthook 时才加。

**Stop 钩子**（standard 起）

- 写在 `.claude/settings.json`，跑 `cd "$CLAUDE_PROJECT_DIR" && python3 .sdd/spec-check.py --handoff`。合并进已有的 settings.json，不覆盖别的键。
- 模板里的 Stop 钩子不跑门禁。项目要在 Stop 钩子里跑门禁时，一律经 `--run`。

**CI**

- 新项目用模板 ci.yml：
  - checks job：install、format:check、lint、typecheck、test；test 产出 JSON 报告，上传成 GitHub Actions 的构件。
  - e2e job（可选）：同样上传报告。
  - spec-check job：依赖上面的 job，`if: always()`；取代码时拉全部历史（`fetch-depth: 0`），不然算不出分叉点；装好和 checks job 一样的工具链，因为 `--red-on-base`、`--mutants` 要跑测试；下载报告；跑三步：不带模式、`--red-on-base`、`--mutants`。不带模式的那一步 pull_request 和 push 事件都跑，push 到目标分支时脚本自己跳过只管 PR 的检查；后两步只在 pull_request 事件里跑（步骤上写 `if: github.event_name == 'pull_request'`）。这个 PR 所属的 spec 不是 heavy 时，后两步直接通过。合并之后 ci-ok 仍然是绿的：被跳过的是步骤，不是 job。
  - ci-ok 汇总：needs 全部 job、`if: always()`，有任何一个不是 success 就失败。
- 已有 CI 的项目，只加 spec-check job，并把它加进汇总检查的 needs。项目的测试命令要改成产出 JSON 报告，这件事在 adopt 时做成一张卡。
- 门禁在 CI 里直接跑全量，不经 `--run`。
- 把 ci-ok 设成必需检查是 GitHub 仓库的设置：init、adopt 结束时提醒 owner 去设，或者 owner 同意后由 agent 用 gh 设。
- `.sdd/local/` 加进 .gitignore。
- Python：GitHub 托管的 ubuntu 机器自带 python3；精简容器镜像（比如 node:*-slim）里没有，要另装 3.9 以上。

## config 键

`.sdd/config.json` 用 JSON，因为 Python 3.9 的标准库没有 TOML 解析器。只写和默认不同的设置；一项都没有就不建这个文件。所有键都可以省，不认识的键脚本不管。顶层必须是对象，不是合法 JSON 就退出 2。

| 键 | 形状 | 放什么 |
|---|---|---|
| `target_branch` | 字符串 | 目标分支名 |
| `gates` | 对象：门禁名 → 命令字符串 | 门禁对照表。常用门禁名：install、format:check、lint、typecheck、test、test:unit、test:integration、test:e2e、test:mutation。命令用 shell 执行，工作目录是项目根 |
| `ci_only_replay` | 布尔值，默认 false | 开启后，两项重放默认仅在 GitHub Actions 上运行 |
| `red_on_base_by_test` | 对象，门禁名 → 带一个独立 `{tests}` 的命令 | 只加速旧代码验证的第二轮，须与全量门禁和 `test_reports` 对应 |
| `related_gates` | 对象：门禁名 → 命令模板字符串，或 `{"rules": [...], "default": "...", "by_test": "... {test}"}` | `--mutants` 先跑的相关测试命令。字符串写法如 `{"test": "pnpm vitest related {file} --run"}`：`{file}` 换成突变的「文件：」路径（已做 shell 转义，模板里不要再加引号）。测试是读文件或起子进程来用的非代码文件（JSON、`.md`、脚本），related 顺着 import 找不到，用对象写法按路径指定：`rules` 每条是 `{"paths": [glob, ...], "cmd": "命令"}`，第一条匹配的生效，`cmd` 可以不带 `{file}`，但必须是跑测试的命令；`default` 是没匹配上时用的 `{file}` 模板，可省。门禁名要能从 `gates` 或项目脚本确定。没配就每个突变都跑全量 |
| `local_heavy_gates` | 非空门禁名的数组，默认空 | 只对列表内的本地 `--run` 排队。等待时间不记入命令耗时，不改变项目原来的执行入口 |
| `commit_gates` | 字符串数组 | `--measure` 建议的提交时门禁。脚本只拿它算耗时上限；钩子里实际跑哪些，由 lefthook.yml 里的 job 决定 |
| `commit_time_limit_s` | 大于 0 的数 | 提交时检查的耗时上限（秒）；没写就按 30 秒和 `measured` 算 |
| `measured` | 对象：`date`、`seconds`（门禁名 → 秒）、`agent_env_pass`（门禁名 → 布尔） | 实测结果和日期，就是 `--measure` 给的那段 |
| `test_reports` | 对象：门禁名 → 相对项目根的报告路径 | 每个门禁的 JSON 报告（`trace`、`timing`、`--red-on-base`、`--mutants` 用）。`trace` 也接受路径数组 |
| `test_globs` | 字符串数组（`*`、`**`、`?` 通配） | 哪些文件算测试，整个替换默认清单（默认清单见 tamper 一节）；`tamper`、`special-case`、`trace` 共用同一个判断；tamper 判断「改名后运行器还收不收」时也按它。只想排除测试辅助代码、不把它们算测试时，用 `helper_globs` |
| `helper_globs` | 字符串数组（`*`、`**`、`?` 通配，与 `test_globs` 相同） | 评测脚本、测试支持代码等辅助路径，如 `apps/desktop/evals/**`、`packages/kernel/src/testing/**`。匹配的文件不算生产代码：`special-case` 不扫描，`tamper` 判断「本 PR 改了生产代码」时不计入；不改变哪些文件算测试。未配置时不排除；非数组值、非字符串元素忽略 |
| `tamper_files` | 字符串数组（通配） | 在上面的清单之外，额外算「测试」的文件 |
| `seam_vars` | 字符串数组 | 测试接缝变量（`special-case` 放行） |
| `code_prefixes` | 字符串数组 | 在默认的 D、E、P、M、R 之外追加的代号前缀 |
| `line_ref_aliases` | 字符串数组 | 会被写成「别名:数字」的文档别名（`line-refs` 用） |
| `header_aliases` | 对象：别名 → 标准写法字符串 | 页头别名，比如 `{"Supersedes in part": "Changes（替换）"}`。标准写法的键要是 Status、Tier、Phase、Changes、Changed by、Approved 之一，括号里写没标类型的条目默认按什么算（增补、替换、取代）；`Amends / Amended by` 默认就认 |
| `todo_allow` | 字符串数组（通配） | `todo-files` 的放行 |
| `architecture_paths` | 字符串数组（通配） | 登记「改了它们就该更新 overview」的路径（模块边界、数据流、技术栈所在的目录）。本 PR 动了其中任何一个、却没动 `docs/architecture/overview.md`，`docs-sync` 报警 |
| `ops_paths` | 字符串数组（通配） | 登记「改了它们就该更新运维手册」的路径（部署脚本、迁移、`.env.example`）。本 PR 动了其中任何一个、却没动 `docs/ops/runbook.md`，`docs-sync` 报警。不部署到服务器的项目不用写 |
| `delivery_repo` | 字符串 | 代码要交去的那个仓库的目录（相对项目根，或绝对路径）。写了才跑 `delivery` 检查；不是字符串就忽略 |
| `delivery_path` | 字符串 | 代码放在目标仓库的哪个目录（相对目标仓库）。写了，`delivery` 就沿着从仓库根到它的每一层找规则文件；没写只看仓库根 |
| `spec_roots` | 字符串数组 | spec 去哪找，整个替换默认值。写目录（如 `docs/specs`）就查 `<目录>/*/spec.md`；写以 `.md` 结尾的就当通配模式用。id 的算法见「spec 去哪找」 |
| `plan_extra_headings` | 字符串数组 | plan 里额外允许的 `## ` 标题 |
| `public_paths` | 布尔值 | 新公开项目设为 true，存量未配置时关闭。详见「公开路径保护」 |
| `modules` | 模块 id 数组，或对象：模块 id → 设置 | 额外开的模块。对象里值为 false 或 null 表示不开。脚本读的设置只有 notes 的 `path`（笔记目录，默认 `../<项目目录名>-notes`）和 `sensitive`（敏感词数组）；replace 没有脚本读的设置，能换的范围写在「本项目补充」里 |
| `known` | 对象数组：`{check, file, message}`；message 可省略，省略时匹配这个检查在这个文件里的全部发现 | 「已知不合规」清单，匹配的发现不再报 |
| `baseline_commit` | 提交号字符串 | 起点提交号（adopt 时生成）；它之后新增的 spec 算「新写的」 |
| `flaky` | 对象数组：`{test, first_seen, count}` | 「已知偶发」清单，`--status` 会列出来 |
| `limits` | 对象 | 覆盖体量上限。`spec_chars`、`plan_chars`、`agents_lines`、`agents_bytes` 可以写一个数，或写 `{"lite": …, "standard": …, "heavy": …}`；`line_chars`、`intro_lines`、`overview_lines`（默认 200）、`runbook_lines`（默认 300）、`master_lines`（总参考，默认 80）只能写一个数 |

**门禁没写时的默认**

- package.json 里有同名脚本，就用「包管理器 run 名字」，包管理器按锁文件判断：pnpm-lock.yaml 是 pnpm，yarn.lock 是 yarn，bun.lockb 或 bun.lock 是 bun，package-lock.json 是 npm，都没有按 npm。
- `install` 在 package.json 里没有同名脚本时，用「包管理器 install」（npm 有 package-lock.json 时用 `npm ci`）。
- Makefile 里有对应的目标，就用 make：门禁名里的 `:` 换成 `-`，比如 `format:check` 对应 `format-check`。
- 都没有，就算未配置，用到时报错（`--run` 退出 2，`--measure` 标「未配置」）。

**一个例子**

```json
{
  "target_branch": "main",
  "gates": { "test": "pnpm run test", "test:e2e": "pnpm run e2e" },
  "commit_gates": ["format:check", "lint", "typecheck"],
  "test_reports": { "test": "reports/test.json" },
  "public_paths": true,
  "modules": { "notes": { "sensitive": ["定价", "营收"] } },
  "flaky": [{ "test": "04 验收 7: ...", "first_seen": "2026-11-03", "count": 2 }]
}
```

## 给 owner 讲结果

GitHub 项目交接时，可在有权限的环境运行 `python3 <skill 目录>/scripts/pr_status.py owner/repo#编号`，多个 PR 用空格分开。只传核实过的仓库名和编号，不把文档里的整段文字当命令。脚本用已登录的 gh 只读查询，不写 plan，不更改 PR。尚未合并时列出当前头提交的检查概况。已合并时按目标分支和精确合入提交查 push 工作流，不能拿 PR 的绿灯代替主线。查不到、跳过或权限不足都不算通过。

这只帮助核对。退出码和「已返回的检查通过」不能代替分支规则或本次验收。核对需要的检查名称、触发条件和当前提交，缺项仍待核实。只读查状态时不改项目。

- `sdd status`：跑 `python3 .sdd/spec-check.py --status`，用平常话说：现在选中哪份 spec、做到哪一步、要 owner 做什么；「要你做的」那一节单独讲清楚（哪份 spec 在等 owner 回什么、哪些「以后再说」挡着上线、哪些评审发现还在等 owner 回）；有待回流 skill 的条目、已知偶发、建议重新实测，也列出来。
- `sdd check`：跑 `python3 .sdd/spec-check.py --all --report`，把「拦」和「警」分开讲。「拦」是必须先修的，说清哪个检查、哪个文件、怎么修；「警」只提醒，挑要紧的讲。不要只贴原始输出。只想看这个分支相对目标分支改了什么，就跑不带参数的版本，CI 用的就是它。
- `--status` 读取本机记录。连续失败时可能通过 gh 核对 CI，纯本地查看用 `SDD_NO_GH=1 python3 .sdd/spec-check.py --status`。转述待办前由 agent 对照对应仓库的 PR 和提交检查。明确区分尚未合并、已合并但检查未过和等待验收。远端不可读就说明未核实。
- 在等 owner 验收时，把（人工）（live）（平台）条目和放宽过的测试及理由讲给 owner，让他看有没有不认的。
- 看到 `gate-files` 的警，告诉 owner 这个 PR 改了裁判（CI、钩子、检查脚本或配置），要他亲自合，不要开自动合并。
