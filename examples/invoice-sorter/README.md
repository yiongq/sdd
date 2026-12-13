# invoice-sorter：一份等待验收的示例

这是 sdd v2 自带的示例项目（虚构的小命令行工具）。读完这页，你就知道一个项目怎么从一句话走到现在这个样子，每一步留下了哪些文件。代码只放了核心的几个文件（命令行入口和调用 Claude 的识别实现没放），没有跑过；重点在 `docs/` 和根目录的规则文件。

需求只有一句：**「我每月收到几十张 PDF 发票，想扔进一个文件夹就自动识别抬头、金额、日期、发票号，汇总成 Excel，按月归档，重复的只算一次。」**

## 整条路

```
一句话需求
  │  sdd init：提议默认档 standard，owner 回「好」
  ▼
骨架（AGENTS.md、流程文档、总参考、钩子、CI）
  │  00 起草（lite）
  ▼
owner「00 改 ready」─► 先写测试看红 ─► 写代码到绿 ─► 检查 + 评审 ─► owner 验收「00 改 implemented」
                                                                          │ 00 的正文从此不再改
  ┌───────────────────────────────────────────────────────────────────────┘
  │  新需求：汇总、判重、归档（读 00 的记录文件，所以升到 standard）
  ▼
01 起草：「给你看的一页」+ 3 张决策卡
  │  owner「D1 到 D3 按推荐，D1=A」，再「01 改 ready」
  ▼
增补 00（两边页头连起来）─► 写测试 ─► 写代码 ─► 检查 + 评审 ─► ■ 现在停在这里：等 owner 验收
```

## 目录

```
AGENTS.md  CLAUDE.md          规则的唯一来源；CLAUDE.md 只有一行 @AGENTS.md
.sdd/config.json              只写和默认不同的设置
docs/README.md                入口页，spec-check --index 生成
docs/spec-driven-dev.md       流程细则（受管区）+「本项目补充」
docs/decisions.md             项目级拍板：owner 在 spec 之外定的事（R 卡）
docs/architecture/
  overview.md                 现行架构总览：模块、数据流、技术栈、一张图
  master-reference.md         总参考：目标和不做、阶段表、以后再说
  00-foundation/              spec.md  plan.md  log.md
  01-summary-archive/         spec.md  plan.md  log.md  decisions.md
src/  tests/  reports/        代码、测试、CI 测试报告的样本
lefthook.yml  .github/workflows/ci.yml  .claude/settings.json  package.json ...
```

`.sdd/spec-check.py` 没放进来：它是 skill 里 `scripts/spec-check.py` 的原样复制，init 会装进项目；这里不放，免得两份脚本慢慢漂开。

## 第 1 步：init

agent 一次问完几件事：项目做什么；目标和不做；仓库会不会公开；有没有线上环境；合并之后会不会自动发布；会不会部署到服务器。这个项目的答案是：目标和不做按 owner 的话写进总参考；仓库不公开，所以没有许可证卡；没有线上环境，所以 AGENTS.md 里没有「线上操作」那一段；合并不会自动发布；不部署，所以没有运维手册 `docs/ops/runbook.md`（示例不是要部署的项目，装了也是空的）。然后它按多模块、有 CI、要长期多会话开发，提议默认档 **standard**。owner 确认后，它从模板生成文件：

- `AGENTS.md`：8 条核心规则原样放进去，后面是项目自己的硬规矩（原件只读、结果先落 JSONL、单个失败不影响其余）。每条硬规矩行末写明谁来守：有测试用例守的写出是哪个用例，没有自动检查的写「没自动化，靠评审」。
- `docs/spec-driven-dev.md`：流程细则。`sdd:process` 标记之间是 skill 管的，下面的「本项目补充」归项目。standard 默认开路线图、架构与参考、入口页、决策卡四个模块，标记里的 `modules=` 就是这四个。
- `docs/architecture/master-reference.md`：总参考，三块：目标和不做、阶段表（每个阶段一行）、以后再说。
- `docs/architecture/overview.md`：现行架构总览。新项目还没有代码，init 时只写了技术栈表；其余各节在 00 做完后补上（文末「修订」里能看到）。
- `docs/decisions.md`：项目级拍板。init 当天定下的两件事（用什么语言和门禁工具；发票内容能不能发给识别接口）记成 R1、R2，owner 的原话记在末尾。
- `lefthook.yml`、`ci.yml`、`.claude/settings.json`：提交时、CI 里、Claude 停下时各挂一道检查。

装完跑 `--stamp`，给标记写上内容指纹（`AGENTS.md` 和 `docs/spec-driven-dev.md` 的标记行里能看到），以后 `sdd upgrade` 靠它判断有没有人改过。门禁一开始是占位，所以 `--measure` 要等 00 的 plan 第 1 步接上真实工具后才测；测完的结果写进 `.sdd/config.json`（`commit_gates`、`measured` 这几项，数字是示意的）。`architecture_paths` 也在这个文件里：登记了 `src/**`，以后哪个 PR 改了源码、却没动 overview，spec-check 会提醒评审问一句 overview 还对不对。

## 第 2 步：00，lite

先看 `docs/architecture/00-foundation/spec.md`。

- 页头 `Tier: lite — …` 写了理由：一个模块里的新功能，那时还没有别的命令读记录文件。
- lite 的 spec 整份用平常话写，没有「给你看的一页」。验收 1 标（人工），验收 2 标（live），3 到 6 有测试。
- owner 回「00 改 ready」，agent 才在页头加 `Approved: ready · … · 「00 改 ready」· 对话`。只说「好」「继续」不算，`approval` 检查会拦。
- 实现：先写测试、看红，再写代码。测试在 `tests/scan.test.ts`，用例名是 `00 验收 3: …` 这样，对得上验收号。
- 评审（lite）：新会话按轻量模板查正确性和验收；记录在 `00-foundation/log.md` 的「实施」。
- 验收：owner 带着 agent 走一遍，记在 log.md 的「验收」。owner 说「00 改 implemented」，页头加第二行 `Approved`，正文冻结。

## 第 3 步：01，standard，增补 00

新需求要读 00 的 `records.jsonl`，这个格式从此有人依赖，所以 01 用 `Tier: standard`。看 `docs/architecture/01-summary-archive/`：

- `spec.md`：第一节「给你看的一页」是 owner 唯一必读的，「怎么算做完」每条标了验收号。
- `decisions.md`：3 张决策卡，每张都有 ★ 推荐、各选项的代价、选错难不难退。D1（重复怎么判）选错难退。owner 的原话逐字记在末尾。
- 增补：01 页头写 `Changes: 00 §落盘格式（增补）`，正文 `## 对 00 的增补` 写全文；00 页头多一行 `Changed by: 01（§落盘格式）`，正文一个字没动。两边对得上，`pairs` 才过。`docs/README.md` 的「被改过的节」里能看到 `00 §落盘格式 ← 01`，后面是代码位置。
- 实施和评审在 `01-summary-archive/log.md`：一行「测试改动」（放宽了 00 的一条测试，写了理由）；一条评审记录（结论、突变个数、发现，每条发现带证据和处置）。评审发现的那个 major 是真 bug，修了才通过。
- 现在 plan 只剩「owner 验收 → 改 Status」，agent 停下。

## 三份长期文档：在哪，什么时候看

spec 写的是「这一次要做什么」，做完就冻结。下面这些写的是「现在是什么样」和「说好以后做什么」，一直有效，可以原地改。

| 文件 | 里面有什么 | 什么时候看 |
|---|---|---|
| `docs/architecture/overview.md` | 现在有哪几块、数据怎么流、用了哪些技术（含版本和为什么选）、一张图、信任边界 | 新会话接手时先看；写 spec 的「接口」之前看；评审碰到安全问题时先读「信任边界」。改了模块、数据流或技术栈的 PR，同一个 PR 里更新它，并在文末「修订」记一行 |
| `docs/decisions.md` | owner 在 spec 之外拍的板（R 卡）：为什么用 TypeScript，发票内容能不能发给识别接口，以及什么情况下改判 | 想推翻或绕开一个全局做法之前；代码注释里看到「见 docs/decisions.md R2」时 |
| 总参考的「以后再说」 | 说好以后回来做、现在还没有 spec 的事，每条写谁做、什么时候做或挡着什么、出自哪里 | 写新 spec 之前扫一眼，免得重复；`--status` 会数条数，挡上线的（第三栏写「挡上线」）单独列出来，发版前要清掉；把 spec 改成 implemented 时，没解决的开放问题要挪进这里（01 的两条就是这样挪进来的，见 01 的修订记录） |

「以后再说」不是工作队列：agent 说「继续」时不会从这里挑活，要做哪一条，先为它写 spec。总参考的「目标和不做」写 spec 之前也要先读，新 spec 和它冲突时，出一张决策卡让 owner 定。

## 谁在什么时候出场

```
owner     定卡 ───── 批 ready ──────────────────────────────── 验收
            │          │                                         ▲
agent    决策卡 ─► spec ─┴─► 测试(红) → 代码(绿) → 检查 → 评审 ───┘
                                       └─ 机器判红绿，owner 不用看 ─┘
```

## 自己跑一遍

在 SDD 仓库根目录运行 `python3 scripts/demo.py`。它把示例和同版检查脚本复制到临时仓库，验证三个指纹和完整体检，显示待验收的 01，再验证缺少批准时确实会被拦截。脚本结束后清理临时副本，不会改动这个目录。

几处示意的东西：owner 说的话、日期、PR 号都是编的；`log.md` 里的提交号（`a1b2c3d` 之类）不是真提交，真项目里 `review` 检查会去仓库里查它；`reports/test.json` 是 CI 测试报告的样本（真项目里它是 CI 生成并上传的构件，不提交），放在这里是为了离线也能看 `trace` 怎么对照验收和用例。
