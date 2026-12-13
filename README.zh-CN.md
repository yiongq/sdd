# SDD · 规格驱动开发

[English](README.md) · 简体中文 · [Apache-2.0](LICENSE) · 2.14.0

SDD 是一套给编程助手使用的工作流程和本地检查工具。功能做到一半换了窗口，新会话可以从仓库里找到做什么、做到哪一步、还有哪些验收没通过。

每个目标一个目录。规格写清完成条件，计划只保留当前进度，实施和评审证据追加到记录。检查脚本能查出缺失的批准记录，最终是否接受功能仍由项目负责人决定。

## 一分钟看懂

准备 Python 3.9 或更高版本和支持 `git init -b` 的 Git。解压后在含有本文件的目录运行以下命令。

```sh
python3 scripts/demo.py
```

演示只在临时目录里创建一个本地 Git 仓库。它不安装依赖、不调用模型、不需要网络或密钥。退出时清理临时副本。

1. 核对三个受管文件，确认示例没有阻断项或警告。
2. 打开[发票归档示例](examples/invoice-sorter/README.md)。检查器选中第 01 份规格，下一步是等待负责人验收。
3. 模拟把状态改成已完成却没写批准记录。暂存检查会拦下这次变更。

演示验证的是开发流程。发票数据、批准记录和测试报告都是虚构样本，示例没有提供真实的发票识别服务。

同一个整理标签的小功能有 [Python](examples/python/README.md) 和 [TypeScript](examples/typescript/README.md) 两种实现。每份都包含规格、计划和三条可运行的测试。

## 怎么装

任选一条命令为当前用户安装。先核对来源，备份已有的同名目录或软链接。第三方 [Skills CLI](https://github.com/vercel-labs/skills) 需要 Node.js。升级时把标签换成已核对的新版本再执行，已接入的项目单独升级。

```sh
DISABLE_TELEMETRY=1 npx skills add https://github.com/yiongq/sdd/tree/v2.14.0 -g -a codex claude-code
# 或使用 pnpm
DISABLE_TELEMETRY=1 pnpm dlx skills add https://github.com/yiongq/sdd/tree/v2.14.0 -g -a codex claude-code
```

没有 Node.js 时，下载并核对[源码压缩包](https://github.com/yiongq/sdd/archive/refs/tags/v2.14.0.zip)，解压后将根目录改名为 `sdd`。按照[宿主说明](references/hosts.md)选择一个位置，复制整个目录并命名为 `sdd`。下表给出了用户级安装后的入口。已有同名目录时先备份，避免混合版本。

| 工具 | 文件位置 |
| --- | --- |
| Codex | `~/.agents/skills/sdd/SKILL.md` |
| Claude Code | `~/.claude/skills/sdd/SKILL.md` |

重新打开助手，在业务仓库里发送下列任一请求。这里的 `sdd` 是技能名，终端检查用 Python 运行。

- 新项目可以说「用 sdd init 初始化一个本地命令行项目。先说明会创建哪些文件。」
- 已有项目可以说「用 sdd adopt 做只读盘点。先汇报现有规则和冲突，别改文件。」
- 已接入的项目可以说「用 sdd spec 规划 CSV 导出。先列验收条件，等我确认再实现。」

## 需要写多少

| 档位 | 适用情况 | 核心产物 |
| --- | --- | --- |
| lite | 局部行为改动 | 目标、验收条件、计划 |
| standard | 跨模块、公开接口、数据格式 | 增加决策依据、依赖和独立评审记录 |
| heavy | 权限、资金、不可恢复的数据 | 增加风险分析、验收矩阵和可重放的验证证据 |

能直接明确处理的小改动可以不另写规格。档位、负责人批准和授权细则见[核心规则](references/core.md)。

## 在已接入项目中复查

```sh
python3 .sdd/spec-check.py --status
python3 .sdd/spec-check.py --staged
python3 .sdd/spec-check.py
```

依次查看进度、暂存内容和分支变更。常规检查退出码 0 表示没有阻断，1 表示存在阻断，2 表示用法或环境错误。全量体检的 `--report` 只报告，须查看汇总。检查记录不能替代人工验收。

- [安装、升级和停用](references/hosts.md) · [检查器与配置](references/spec-check.md)
- [独立评审](references/review.md) · [CI 与本机负载](references/ci.md) · [可选代码规范提醒](references/code-health.md)
- [安全边界](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [变更摘要](CHANGELOG.md)

仅在可信项目中执行配置里的命令。自动合并默认关闭。私有路径保护无法识别所有敏感信息，首次公开前还要检查提交历史、附件和运行日志。
