# upgrade：升级项目里的受管内容

适用：项目里已经有 sdd:core 标记，skill 出了新版本，或者项目要整体升档、降档。项目里没有标记、是 v1 搭的，不走 upgrade，走 adopt 的「已有 SDD」变体。

`<skill 目录>` 指本 skill 所在的目录（比如 `~/.claude/skills/sdd`）。有发布标签时按 `v<版本号>` 核对。压缩包安装没有 Git 历史，须从可信的旧版副本核对原文。

## skill 只管三样东西

其余都归项目自己。每一样都带版本号和内容指纹（hash）。

| 受管内容 | 在项目里的位置 | 新版原文来自 |
|---|---|---|
| spec-check 脚本 | `.sdd/spec-check.py`，第二行写 `# sdd:spec-check v=<版本号> hash=…` | `<skill 目录>/scripts/spec-check.py` |
| 核心块 | AGENTS.md 里 `<!-- sdd:core … -->` 到 `<!-- /sdd:core -->` 中间那一块 | `assets/templates/core-block.md` |
| 流程文档受管区（standard 起） | `docs/spec-driven-dev.md` 里 `<!-- sdd:process … -->` 到 `<!-- /sdd:process -->` 那一块；下面接着「## 本项目补充」和其中的「### 待回流 skill」，那些归项目 | `references/core.md` 加上已开模块的 `references/modules/<id>.md`，拼法见 `init.md` |

## 步骤

### 1. 准备

- 升到 2.11.0 或更高版本时，明确告知异步回看只对采用该规则后新建且符合条件的规格开放。保留现有规格和项目更严格的要求，不代填范围授权。

- 看项目现在的版本（三处标记里的 `v=`）和 `<skill 目录>/VERSION`。一样，而且 `tier=`、`modules=` 也没变，就告诉 owner 没有可升的，停下。
- 工作区里有别的未提交改动，先请 owner 处理。升级要单独成一个提交。

- 2.12 的两项低风险默认规则均不随升级启用。跨窗口排队也不改写旧门禁。不要代改项目补充或历史批准记录。

- 2.13 升级本身不启用公开路径保护。另行启用时，先按 references/spec-check.md「公开路径保护」登记每个克隆的本机映射，检查原有 `modules.notes.path` 与映射一致，再在独立改动中去掉公开路径，设置 `public_paths`。本项目补充按仓库授权另改。保留历史、旧规格与来源限制。

### 2. 看指纹

- 跑 `python3 .sdd/spec-check.py --fingerprint`。它对三样受管内容各报一个状态：
  - clean：和记下的指纹一致，没人改过；
  - modified：被改过；
  - missing：不在。

### 3. 逐样处理

**clean**：直接换成新版，再跑 `--stamp`。

- spec-check：整份换成 `<skill 目录>/scripts/spec-check.py`。
- 核心块：换成 `core-block.md` 里两个标记之间的内容。标记里 `v=` 改成新版本号，`tier=` 保持项目现在的值，`hash=` 先写 12 个 0。
- 受管区：按当前的 `tier=` 和 `modules=`，重新拼出正文，换掉两个标记之间的内容。标记里的 `v=`、`tier=`、`modules=` 更新，`hash=` 先写 12 个 0。
- 三样都换完，跑一次 `python3 .sdd/spec-check.py --stamp`，把三处 hash 写回标记。agent 自己算不了 sha256。

**modified**：停下，什么都不写。

- 用旧版本 tag 的原文和项目里的现状比，给 owner 看差异。旧版原文取法：`git -C <skill 目录> show v<旧版本号>:<上表里的路径>`。受管区的旧版原文，要把旧 tag 下的 `references/core.md` 和旧 `modules=` 里各模块的文件拼起来。
- 旧版没有 tag 时，在 skill 主线历史中用 `git log -- VERSION` 定位候选提交，核对该提交的 VERSION 和发布记录。按旧版规则在临时目录还原对应的受管内容，保留原档位和模块，验算指纹。仅当原文与项目标记保存的旧指纹一致时，才可用该提交替代 tag 进行对比。找不到可信原文或有歧义就停下并说明，不能用当前最新版推测或覆盖。
- 让 owner 决定：把这处改动挪进「本项目补充」（lite 是 AGENTS.md 核心块外面），还是放弃它。
- owner 定了、改动处理完，这一样再按 clean 处理。

**missing**：告诉 owner 缺了哪一样，问是不是误删。要补回，按新版装一份。

### 4. 整体升档或降档

- owner 想升档或降档时，先改 AGENTS.md 核心块标记里的 `tier=`，再跑 upgrade。
- 升档（比如 lite → standard）：补上新档多出来的文件，清单见 `init.md` 第 3 步的「standard 起再装」，已有的文件不动。写不写 00-foundation 或 00-baseline，问 owner。
- 升到 heavy：受管区多拼上先核实、挑刺评审、验收矩阵三个模块的条文，`modules=` 跟着更新。
- 降档：重新拼受管区，不再开的模块条文去掉；已有的文件不删，问 owner 要不要清理。
- 每份 spec 页头都有自己的 `Tier:`，所以已有的 spec 不受影响，只有新写的 spec 按新档走。
- 额外开关模块（replace、notes）：改 `.sdd/config.json` 的 `modules`，再跑 upgrade，受管区的 `modules=` 和正文跟着换。
- 新版本给当前档位多开了一个默认模块（比如 standard 起多了「架构与参考」）：受管区按新的模块表重拼，`modules=` 跟着更新；再按 `init.md` 第 3 步的表补装它的文件，每样先问 owner 要不要现在装。已有的架构文档、部署文档不重写，登记路径就行，做法见 `adopt.md` 第 4 步第 6 项。

### 5. 提交，收尾

- 升级单独成一个提交，提交说明 `chore(sdd): upgrade to v<新版本号>`。想回退就用 `git revert`。
- 升级完，把 `<skill 目录>/CHANGELOG.md` 里两个版本之间的条目列给 owner 看。
- 告诉 owner：新规则只管新写的 spec，已有的 spec 不动。
- 跑 `python3 .sdd/spec-check.py` 和 `--fingerprint`：不应该有「拦」，三样都是 clean。
- 升级不往总参考里写内容。standard 起再跑一次 `python3 .sdd/spec-check.py --all --report`，有 `roadmap` 的警（缺产品简报、缺当前阶段的 spec 清单）就转告 owner 一次：由这个项目自己的会话问过 owner 再补，不补不拦。

### 6. 待回流 skill 的条目

- 「本项目补充」里的「### 待回流 skill」是项目想改通用规则时记的条目，每条一行，以 `- ` 开头。lite 项目没有流程文档，这一节在 AGENTS.md 末尾。
- 升级时把这些条目列给 owner。`python3 .sdd/spec-check.py --status` 也会一直列。
- 提醒 owner：要改通用规则，去 skill 仓库里改，升版本号，再回到项目里 upgrade。新版吸收了的条目，问 owner 之后从列表里删掉。

## 不要做

- 受管内容被改过时，不覆盖，不合并，不替 owner 选。
- 不改「本项目补充」里 owner 写的内容。
- 不改 `Tier:` 已定的旧 spec。
