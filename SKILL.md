---
name: sdd
description: Spec-driven development for coding agents. Use for sdd init, adopt, spec, status, check and upgrade. 规格驱动开发，按风险选档，编写规格、计划、验收和独立评审。适用于新项目初始化、现有项目接入、需求变更、检查与交接。只说「继续」时先按仓库规则恢复。
---

# sdd v2

每件事一份 `spec.md`（做什么、怎样算做完）和一份 `plan.md`（唯一的进度表），规则装在项目的 AGENTS.md 核心块里，由 `.sdd/spec-check.py` 在提交时和 CI 里判。机器能判的全交给机器；模型负责找漏洞，每条发现要有证据。

## 权限与宿主

- 先读项目规则。不要默认推送、开 PR、合并、发布、调用付费服务或修改托管设置。分别核对 owner 的授权。自动合并默认关闭，另见 references/review.md。
- 按当前工具实际能力执行。不要把某个客户端的专用命令当成通用依赖。没有独立上下文时请独立人员复核，不能代签。见 references/hosts.md。

## 先判断用哪个模式

- 项目里有 `<!-- sdd:core` 标记 → 按用户说的做 spec / status / check / upgrade。
- 没有标记，但有 `docs/spec-driven-dev.md` 或带 `Status:` 的 spec → adopt 的「已有 SDD」变体。
- 有代码、没有 SDD → adopt。
- 空目录或刚 `git init` → init。

项目还没接入 v2，而 owner 只是问进度、要接着干活或要写一份 spec：先按项目自己的 AGENTS.md 和 plan 做，不要一上来就提议接入；接入等 owner 提，或者做完再问一句。

## 六个模式

| 模式 | 做什么 | 细则 |
|---|---|---|
| init | 问清项目做什么、目标和不做、会不会公开（要公开就出许可证卡）、有没有线上环境、会不会部署到服务器；提议默认档；装核心块、CLAUDE.md（一行 `@AGENTS.md`）、spec-check、`.sdd/local/` 忽略；获准运行 `--measure` 后给一行建议；standard 起写 00-foundation，并装 overview、项目级拍板、总参考，要部署的再装运维手册 | references/modes/init.md |
| adopt | 只读盘点，获准后实测；提议档位，并问 init 的那几件事；`--all --report` 给 owner 看现状；合并核心块，不删项目内容，已有的架构文档、部署文档只登记不重写；不合规之处记进「已知」清单；standard 起写 00-baseline | references/modes/adopt.md |
| spec | 新开一份 spec：先读「目标和不做」，冲突就出卡；按下面的「选档」提议档位；要查外部事实就按档调研；起草，第一节是「给你看的一页」；只有该 owner 定的事才出卡，其余自定并记一行；owner 点名批准才改 ready。修 bug、依赖升级各有走法，也在这个文件里 | references/modes/spec.md |
| status | 跑 `python3 .sdd/spec-check.py --status`，用平常话讲：挑中了哪份、哪一步，有哪些提醒，再单独讲「要你做的」 | references/spec-check.md「给 owner 讲结果」 |
| check | 跑 `python3 .sdd/spec-check.py --all --report`，把结果讲给 owner，只报不改 | references/spec-check.md「给 owner 讲结果」 |
| upgrade | 按指纹换掉 skill 管的三块；发现本地改过就停下、给 owner 看差异；单独一个提交 | references/modes/upgrade.md |

只读盘点不运行检查器。接入时确认档位后，在目标项目根目录跑 `python3 <skill 目录>/scripts/spec-check.py --all --report --tier <档>`。

公开项目不写私有路径，见 references/spec-check.md「公开路径保护」。

## 本机与 CI

项目的 PR 工作流已接管的检查，历史突变整批重放（`--mutants`）和旧代码全量验证（`--red-on-base`）只在 CI 跑。开发、评审、交接和派活时都用当前提交的 CI 证据，本机只针对新突变和本次修复验证。项目可在配置中启用 `ci_only_replay` 拦住本机误跑，分组也受限。没有对应 CI、项目另有硬要求或 owner 明确要求时，见 references/ci.md「本地跑什么」。

## 交付与交接

先读项目规则。按本次交付选择产品或原型的验收重点，见 references/modes/spec.md「先定交付」。不改变选档、评审或授权。恢复会话时先核对当前分支、提交、PR 和对应 CI，再把 plan 里的待办交给 owner。GitHub 可用本 skill 的 `python3 scripts/pr_status.py owner/repo#编号` 只读核对，见 references/spec-check.md「给 owner 讲结果」。无法核对时标明未核实。

同一台 Mac 或 Linux 上的多窗口重测试、前台构建或渲染，经共享脚本 `python3 <skill 目录>/scripts/spec-check.py --local-heavy -- 命令 参数` 串行执行。已排队的门禁不套第二层。先核授权，项目要求优先，见 references/ci.md「本地跑什么」。

## 选档

按这次改动碰到了什么判，碰到几条取最高的那档，并给 owner 一句理由，比如「建议 standard：改了导出文件格式」：

- 不用做设计决定就能写（样式、文案、只归一处的局部逻辑）→ 不写 spec。
- 碰安全、权限、沙箱、凭据、钱、删了找不回的数据，或要先实测第三方的行为 → heavy。
- 改了别处要依赖的格式（接口、进程间消息、数据结构、配置、存盘格式）、跨模块、迁移数据 → standard。
- 其余 → lite。
- 例外：一次性交付（面试题、演示、单次外包），没有别处依赖它的格式 → 不因为定了格式升 standard，走 lite；heavy 的条件照常适用。
- 一件事装了好几块功能时，先拆成几份 spec 再各自选档，别让其中一小块把整包拉成 heavy；怎么拆见 references/modes/spec.md 第 4 步。

修 bug 和依赖升级也照这几条判，见 references/modes/spec.md 第 2 步。档位管把关多严，不管做多少。范围怎么定、代码交到别的仓库前先读什么，见 references/modes/spec.md 第 1、7 步。

档位、模块、体量上限见 references/core.md 和 references/modules/。standard 起默认开「架构与参考」模块（overview、参考笔记和厂商现状、现行文档、运维手册），见 references/modules/architecture.md。

## 不归 v2 管

- 发版本身：版本号、CHANGELOG、tag、打包、签名，以及破坏性变更的迁移说明，归项目发布流程。v2 只管一条：合并就会发布或部署的路径，PR 不开自动合并。
- 监控、告警、值班：归项目自己的 ops 文档。v2 只在运维手册里给「告警怎么处理」留一个位置。
- 行为准则、issue / PR 模板、dependabot 配置这类仓库门面文件：归项目自己。

## 四条共用规则

1. **批准。** 只有 owner 能把 spec 改成 ready 或 implemented，而且要点名是哪份，比如「05 改 ready」；记法见核心块第 3 条。
2. **选档要说一句理由**，默认经 owner 确认。只有项目点名启用了 2.12 低风险自动选档，才按 references/modes/spec.md 第 4 步自选。
3. **决策卡。** 哪些出卡给 owner、哪些 agent 自定，卡怎么写，见 references/modules/decisions.md。
4. **付费评审**由 owner 自行启动。

## 写 spec、写代码、评审时去读

- 测试作者和实现者的提示模板、修复交回时要带什么：references/testing.md
- 独立评审：references/review.md（新上下文、只给评审包、发现要证据、按 spec 的定级表定级、评审不改代码）；lite 用 references/review-lite.md
- 请 owner 验收之前：references/walkthrough.md（默认现场，已获准的场景可异步回看，逐项确认）
- 搭 CI、CI 等得太久、定推送节奏：references/ci.md
- 写 spec 前的调研：references/research.md（heavy 并行派子 agent 分头查，开跑前先告诉 owner 规模和用量）
- 在 Claude Desktop 里：references/desktop.md（有 Desktop 工具就用，没有就照普通做法）
- 工具链和项目预设：references/toolchains.md、references/project-presets.md
- 可运行的流程示例：examples/invoice-sorter/
