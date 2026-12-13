# adopt：已有项目接入

适用：已有代码的仓库，第一次接入 sdd。仓库里没有 sdd:core 标记，但已经有 `docs/spec-driven-dev.md`，或者有带 `Status:` 的 spec，走本文最后的「已有 SDD」变体。

`<skill 目录>` 指本 skill 所在的目录（比如 `~/.claude/skills/sdd`）。模板都在 `<skill 目录>/assets/templates/`，下文只写相对这个目录的路径。接入完成之前，项目里还没有 `.sdd/spec-check.py`，所以在目标项目根目录调用  `<skill 目录>/scripts/spec-check.py` 跑。

## 步骤

### 1. 只读盘点

- 语言、已有的检查命令、钩子、CI、已有文档、别处依赖的格式。这一步不改任何文件。
- 仓库里已有的规则文件，给哪个工具看的都算（清单见 `references/modes/spec.md` 第 1 步），子目录里的也找。登记下来；里面的硬规则和 AGENTS.md 对不上、或者没收进来的，列给 owner 定，不替他合并。
- 还要留意这些线索，第 2 步问 owner 时用得上：
  - 有没有线上环境、会不会部署到服务器：部署脚本、compose 文件、CI 里的部署任务、讲服务器配置的文档；合进某个分支就自动发布或部署的工作流。
  - 仓库现在公开还是私有，有没有 `LICENSE`、`SECURITY.md`，README 里有没有写「做到哪了」。
  - 已有的 `docs/adr`（项目级拍板的登记处）、架构文档、参考产品的笔记、设计系统和评测协议这类一直有效的文档、评测目录。
  - 散在 README、代码注释和文档里的 TODO、遗留事项、上线清单。
  - 已有公开项目由 owner 决定是否启用 `public_paths`，先按 references/spec-check.md「公开路径保护」建本机映射，再迁移公开配置。不要批量改历史。
  - 项目已有笔记目录（比如 `../<项目>-notes/`）、但它还不是 git 仓库：只读盘点这个目录，在目录里跑下面这些命令，不改任何文件。
    - 总大小：`du -sh .`。按目录看大小：`du -sh */ | sort -h`，再往下看几层。很多小文件组成的目录（`venv`、`node_modules`）单个文件都不大，只查大文件会漏。
    - 超过 50 MB 的文件：`find . -size +50M`。
    - 像下载物的目录：工具、安装包、缓存、`node_modules`、Python 的 `venv`（里面有 `site-packages`）。找法：`find . -type d \( -name node_modules -o -name venv -o -name .venv -o -name site-packages \) -prune`。
    - 像受限原件的目录（拆别人产品得来、只许在本机读），顺便数一数里面有多少 `.md`：`find <目录> -name '*.md' | wc -l`。
    - 嵌套的 git 仓库：`find . -name .git -not -path ./.git`。探针工作区常有很多个。

只要求只读盘点时，在这里汇报并停下。不要安装依赖、执行项目命令、运行 `--measure` 或更改配置。

### 2. 提议档位，并问几件事，owner 确认

- 提议项目默认档，判法和理由的写法同 `references/modes/init.md` 第 2 步。
- README 里写了「做到哪了」的，建议改成只留一个链接，指向入口页或 overview（lite 没有这两样，就去掉那段）；进度的出处只有 plan。列给 owner 看，同意再改，不替他删。
- 再问 `references/modes/init.md` 第 1 步那几件事：目标和不做、会不会公开（许可证卡、`SECURITY.md`）、有没有线上环境、合并之后会不会自动发布或部署、会不会部署到服务器。区别是已有项目不从头问：先用第 1 步的线索和 README 摘出草稿，请 owner 改；已经有 `LICENSE` 的，不再出许可证卡。owner 没说的，不替他编。
- 仅在授权范围内核对笔记目录归属和实际路径，不跟随未确认的符号链接。若已有 .gitignore，先保留原文与顺序，再拟合并草稿。已入 Git 的目录还要核对已跟踪文件和忽略结果，未经确认不写入。
- 第 1 步盘点到笔记目录还不是 git 仓库的：先拟 `.gitignore`，再试跑，再给 owner 看，他看过才 `git init`。
  - 拟草稿：把 `assets/templates/notes/gitignore` 合并到保留旧规则的草稿里，再把盘点到的下载物和受限原件的目录逐条加进去。草稿放在笔记目录之外（比如 `$TMPDIR/notes.gitignore`）。目录不挪位置（别处的文档引用了这些路径）。
  - 每个嵌套的 git 仓库都要有去处。探针工作区这类能重跑出来的，目录逐条加进草稿。要留作证据的（比如 README 写着「当时的实操与分析材料」的 demo），不替 owner 定：列给他，讲清两种做法的代价，去掉里面的 `.git` 当普通文件提交（历史没了，内容进仓库），或者忽略（内容不进仓库）。没有提交的嵌套仓库会让 `git add` 直接报错；有提交的只存成一个指针，内容进不了笔记仓库。
  - 试跑：用一个临时的 git 目录，笔记目录里不留任何东西。每条 `git ls-files` 都带 `-z`，再用 `tr` 换成一行一个路径：git 默认把含中文的路径加引号再转义，不加的话 `grep` 匹配不上，中文名的嵌套仓库和 `.md` 会悄悄漏掉。

    ```
    (
      cd <笔记目录>
      export GIT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/notes-dry.XXXXXX") GIT_WORK_TREE=$PWD
      git init -q && git config core.excludesFile <草稿路径>
      git ls-files -o --exclude-standard -z | xargs -0 ls -ld | awk '{n++; s+=$5} END {printf "%d 个文件，%.0f MB\n", n, s/1048576}'   # 会提交多少
      git ls-files -o --exclude-standard -z | tr '\0' '\n' | cut -d/ -f1-4 | sort | uniq -c | sort -n | tail   # 文件最多的目录
      git ls-files -co --exclude-standard -z | xargs -0 sh -c 'find "$@" -maxdepth 0 -size +50M' sh   # 会提交的大文件
      git ls-files -o --exclude-standard -z | tr '\0' '\n' | grep '/$'   # 没被挡住的嵌套仓库
      git ls-files -o -i --exclude-standard -z | tr '\0' '\n' | grep '\.md$' | cut -d/ -f1-4 | sort | uniq -c | sort -n | tail   # 被挡住的 .md
      git check-ignore -v <扫描脚本路径>   # 私有扫描脚本，没有输出才是没被挡住
      rm -rf "$GIT_DIR"
    )
    ```

  - 给 owner 看：总大小，会提交的文件数和大小，文件最多的目录（多半是还没挡住的 `venv` 或缓存，加进草稿再试跑），会提交的大文件和没被挡住的嵌套仓库（都该为空），被挡住的 `.md` 按目录的数量，扫描脚本有没有被挡住。`node_modules`、`venv` 里自带的 `.md` 不用管；受限原件目录里的 `.md` 常混着自己写的结论和报告，这些能不能提交由 owner 定，不替他挡也不替他放行。
  - owner 看过再 `git init`、装上这份 `.gitignore`、做第一次提交。沙箱写不了上级目录时，把命令交给 owner 跑。规矩见 `references/modules/notes.md`「哪些东西不进笔记仓库」。

### 3. 跑 `--all --report`

- `python3 <skill 目录>/scripts/spec-check.py --all --report --tier <档>`。它做全量体检，不区分新旧内容，只打印，退出码恒为 0。
- 把已有文档的不合规之处讲给 owner 听，让他知道接入后会看到什么。

### 3.1 获准后实测

先核对具体命令和项目的本机负载限制。`--measure` 会执行项目命令，可能运行全量测试和写入文件。只有在项目允许且授权覆盖这些操作时，才在目标项目根目录运行 `python3 <skill 目录>/scripts/spec-check.py --measure --tier <档>`。保存建议和 JSON 供第 4 步确认。未获准时跳过，说明未实测，保留现有门禁。

### 4. 安装

1. **AGENTS.md**：
   - 已有 AGENTS.md：把 `core-block.md` 的全文原样并进去，插在 H1 和第一段之后，一个字不改。不删项目原有的内容。`standard/AGENTS.md` 里的硬规矩、开发、多 agent、Git 各节，只在项目里还没有对应内容时才加。
   - 没有 AGENTS.md：lite 用 `lite/AGENTS.md`，standard、heavy 用 `standard/AGENTS.md`，把 `{{sdd:core_block}}` 换成 `core-block.md` 的全文。
   - 核心块标记里，`v=` 填 `<skill 目录>/VERSION` 的版本号，`tier=` 填 owner 确认的档位，`hash=` 先写 12 个 0，第 8 项的 `--stamp` 会重算。
   - 整个文件的体量上限：lite 不超过 40 行；standard、heavy 不超过 200 行且不超过 24 KiB。已有内容超出的部分，请 owner 定要不要精简。
   - 有线上环境的，保留模板里的「线上操作」规矩，项目里已有类似规矩的不重复加，对一下措辞，有差异问 owner。合并就会发布或部署的路径和分支，填进 Git 一节那一行。
   - 项目已有的硬规矩，逐条核对有没有门禁守着，给每条补上行末的「（由 … 守）」或「（没自动化，靠评审）」。只加括号，不改规矩本身，先列给 owner 看，同意再改。
2. **`.sdd/spec-check.py`**：从 `<skill 目录>/scripts/spec-check.py` 原样复制。
3. **CLAUDE.md**：已经有的，在里面加一行 `@AGENTS.md`；没有的，用 `lite/CLAUDE.md`，只放这一行。
4. **钩子和 CI**：项目已有钩子或 CI 的，各加一行 spec-check。
   - 已有 lefthook.yml 的：追加一个 `sdd` job，`python3 .sdd/spec-check.py --staged`，并把选进提交时跑的门禁改成 `python3 .sdd/spec-check.py --run <门禁名>`。可参考 `standard/lefthook.yml`。
   - 已有 CI 的：不整体替换，只加 `standard/ci.yml` 里的 spec-check job（需要完整历史），并把它和项目原来的 job 一起加进汇总检查 ci-ok 的 needs；没有 ci-ok 就加一个。项目的 CI 用了 workflow 级的路径过滤或跳过 CI 的提交信息，或者一次要等很久的，照 `references/ci.md` 列给 owner 看，改不改由 owner 定。
   - 提交时跑哪些门禁，按第 3.1 步实测、owner 确认过的建议定，写进 `.sdd/config.json`。未实测时不替换原有门禁，不填虚构的测量值。
5. **测试报告**：项目的测试命令要改成产出 JSON 报告，`trace` 才查得了「点名的用例真跑了」。这件事做成一张卡给 owner 定，标 ★。
6. **standard 起**再装：流程文档 `docs/spec-driven-dev.md`（用 `standard/spec-driven-dev.md`，受管区怎么拼见 `init.md` 第 3 步「受管区正文怎么拼」）；总参考 `standard/master-reference.md`，阶段 0 那一行目录写 `00-baseline`；入口页（跑 `--index`）。仅在 Claude Code 项目明确选择启用时安装 Stop 钩子（`standard/claude-settings.json`，合并进已有的 `.claude/settings.json`，不覆盖别的键）。
   再装架构与参考模块的文件，模板和填法见 `init.md` 第 3 步的表，已有项目的区别是：
   - **overview**：已有架构文档的不重写。问 owner，是整理成 `standard/overview.md` 的格式，还是把它的路径登记进「本项目补充」当 overview。没有的，用模板写一份现状总览：技术栈表用探测到的真实版本，模块和边界、数据流、结构图从代码里读出来，写完请 owner 读「给你看的一页」。它不是 spec，不走 `Approved:`。模块目录登记进 `architecture_paths`。
   - **项目级拍板**：已有 `docs/adr` 的，就把它当登记处，不装 `docs/decisions.md`。没有的，装 `standard/project-decisions.md`，再把盘点时看到的散落决定（代码注释里的「owner 决定」、README 里的范围声明）列给 owner，他认可的才记成 R 卡，原话不替他补。
   - **总参考的几处**：「目标和不做」用第 2 步摘出的草稿；「当前阶段的 spec」列 00-baseline，加上项目里已有的 draft、ready 的 spec；「以后再说」只收 owner 认可的遗留事项，不替他定哪些算。
   - **运维手册**：会部署到服务器的才装。已有部署文档（README 的部署一节、deploy 目录里的说明）的，问 owner 是整理成 `docs/ops/runbook.md`，还是只把路径登记进 `ops_paths`，不重写别人写好的步骤。
   - **现行文档**：已有的 `docs/ux/`、评测协议这类，路径登记进「本项目补充」，不挪位置。项目是 web 或桌面应用、还没有 `docs/ux/` 的，同 `init.md` 第 3 步，提议建，owner 同意才建。
7. `.gitignore` 加 `lite/gitignore-snippet` 的内容（`.sdd/local/`）。
8. **算指纹**：`python3 .sdd/spec-check.py --stamp`，写回核心块、受管区、spec-check.py 三处标记里的 hash。
9. **登记已知不合规**：`python3 .sdd/spec-check.py --all --report --save`。它把已有文档的不合规之处记进 config 的 `known`，以后只拦新出现的；同时把当前 HEAD 记成 `baseline_commit`，格式类检查只查它之后新增的行。

可选的代码规范试用见 [代码规范](../code-health.md)。按语言和现有工具接入，保留原有门禁，并把处理方法写入项目 AGENTS.md。已有项目不自动开启。

### 5. 写 00-baseline（standard 起）

- 用 `standard/00-baseline/spec.md` 和 `plan.md`，写 `docs/architecture/00-baseline/`（`Status: draft`）。
- 它只记两样：已经被别处依赖的格式，和代码里读不出来的事实（为什么这么定、哪里有坑、哪些东西对外说过不变）。不提新设计。
- 写得短。模块怎么分、数据怎么流归 overview，代码里一眼能读出来的东西（函数清单、目录结构）不抄进来：这类内容一提交就开始过期，agent 读代码比读它准。
- 不为这份 spec 写新测试。验收只点名已有的测试；没有测试守着的标（人工），缺口记进「开放问题」。
- owner 批了之后，它的评审只核对写的和代码对不对得上，一遍，不出突变，见 `review.md`「基线只核对准不准」。其余步骤照常走（见 `spec.md`）。

### 6. 提醒设必需检查（standard 起）

- 提醒 owner 把 ci-ok 设成必需检查；owner 同意的话，由 agent 用 gh 设。

### 7. 提交，收尾

- 提交说明 `chore(repo): adopt sdd`。push、建远程、改可见性都先问 owner。
- 仓库要从私有改成公开之前，先扫一遍 git 历史，做法同 `init.md` 第 7 步，结果交 owner 定。
- 跑 `python3 .sdd/spec-check.py` 和 `--fingerprint`：不应该有「拦」，三样受管内容都是 clean。
- 对 owner 报：装了什么；已知不合规几项；00-baseline 在等他读「给你看的一页」；下一步。
- 还要告诉 owner 一句：项目里装的是规则和检查脚本，模板、评审和测试的提示留在 skill 里。没装 skill 的 agent（别的机器、云端会话、其他 agent）只能照项目里的规则手写，做法在 `docs/spec-driven-dev.md`「术语」一节的「没装 skill 时」那一条；lite 项目只有 AGENTS.md 的核心块，会缺得更多。

## 「已有 SDD」变体

适用：项目已经手工搬过旧规则（比如有自己的 `docs/spec-driven-dev.md`，spec 带 `Status:`）。上面第 1、2 步照做；第 3 步以后换成下面这些。

1. **可选实测**：同第 3.1 步，先核对授权。
2. **逐条对比**：把项目现有的流程文档和 v2 的核心块、细则逐条对比。每一处差异做成一张卡，标 ★ 给 owner 定。
   - 比如项目里有「部分取代」的写法，对应逐条替换模块，范围设成任意条款。
   - 项目自己的硬规则、git 规矩、多 agent 约定，不在差异卡里，原样留在 AGENTS.md 核心块外面。
   - 也对比 v2 多出来的几样：overview、项目级拍板的登记处、总参考的「目标和不做」「以后再说」、运维手册、线上操作规矩。项目已有的就登记路径，缺的做成卡，不一股脑装。
3. **owner 定了再装**：装法同第 4 步。项目原有的流程文档，owner 定了保留的部分，挪进 `docs/spec-driven-dev.md` 的「## 本项目补充」；模板里的 `{{sdd:process_body}}` 换成受管区正文。
4. **登记别名**，免得检查误报，写进 `.sdd/config.json`：
   - `header_aliases`：页头别名。比如 `Supersedes in part` 等同于 `Changes（替换）`。`Amends / Amended by` 默认就认，不用登记。
   - `spec_roots`：spec 不在默认的 `docs/architecture/*/` 和 `docs/features/*/` 时登记。
   - `line_ref_aliases`：项目已有会被写成「别名:数字」的文档别名。`plan_extra_headings`：plan 里项目固定有的额外 `## ` 标题。`seam_vars`：项目有意留给测试切换行为的环境变量。
   - `helper_globs`：项目里的评测脚本、测试支持代码目录（如 `apps/desktop/evals/**`、`packages/kernel/src/testing/**`）；它们不算生产代码，也不因此算测试。
5. **旧的 spec 和 plan 都不动。** 从下一份 spec 起，plan 和 log 分开。
6. **登记已知不合规**：同第 4 步第 9 项，`--all --report --save`。
7. **另有一张可选卡**：还没 implemented 的 plan 里的实施记录，可以挪进 log.md。plan 不受冻结限制，可以动。

其余（提醒设必需检查、提交、收尾）同上。
