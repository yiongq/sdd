# SDD · Spec-driven development

English · [简体中文](README.zh-CN.md) · [Apache-2.0](LICENSE) · 2.14.0

SDD gives coding agents a shared record of what to build, what changed and what still needs approval. When you open a new session, it can pick up from the repository without the previous chat.

Each feature has a `spec.md` for acceptance criteria and a `plan.md` for current work. Add an append-only `log.md` when there is evidence to record. A Python checker catches missing approvals and other inconsistencies. The project owner decides whether to accept the work.

## Try it offline

Use Python 3.9+ and Git with support for `git init -b`. From the unpacked directory run

```sh
python3 scripts/demo.py
```

The demo creates a disposable local repository, verifies a clean baseline and finds a feature awaiting acceptance. It then stages a change to mark the feature complete without the required approval. The checker blocks it. No model, account, network or package installation is needed.

Run the same tag-cleaning task in [Python](examples/python/README.md) or [TypeScript](examples/typescript/README.md). Each includes a spec, a plan and three tests.

The [invoice example](examples/invoice-sorter/README.md) uses fictional records and synthetic test reports. It demonstrates the workflow. It does not process real invoices.

## Install and start

Run one of the commands below to install for your user. The third-party [Skills CLI](https://github.com/vercel-labs/skills) uses Node.js. Review the source and back up any existing installation or symlinks first. To update, choose a reviewed release tag and rerun the command with that tag. Upgrading the skill leaves existing projects unchanged.

```sh
DISABLE_TELEMETRY=1 npx skills add https://github.com/yiongq/sdd/tree/v2.14.0 -g -a codex claude-code
# Or use pnpm
DISABLE_TELEMETRY=1 pnpm dlx skills add https://github.com/yiongq/sdd/tree/v2.14.0 -g -a codex claude-code
```

For an offline install without Node.js, extract the [source ZIP](https://github.com/yiongq/sdd/archive/refs/tags/v2.14.0.zip) and rename the extracted folder to `sdd`. Copy the entire `sdd` directory into one of the user skill locations below. Keep an existing installation separate to avoid mixing versions. Start a new session in your project.

| Host | Entry point |
| --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `~/.agents/skills/sdd/SKILL.md` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/sdd/SKILL.md` |

Use one of these prompts in the coding assistant. The skill name is not a shell command.

- **New repository** — “Use sdd init for a local CLI. Show me the proposed files first.”
- **Existing repository** — “Use sdd adopt for a read-only inventory. Report conflicting rules before editing.”
- **Next feature** — “Use sdd spec to define CSV export. Show the acceptance criteria before implementation.”

The rules, templates and many diagnostics are currently in Chinese. The skill can also be read directly via [SKILL.md](SKILL.md). Host features such as subagents or hooks depend on the client. To update, verify a new copy first and switch the skill directory. To disable it, move your installed copy out of the search path. Existing project hooks and CI remain in place. Upgrade projects separately after checking their managed files.

## Choose the scope

| Tier | Typical change | Evidence |
| --- | --- | --- |
| lite | Local behavior | Goal, acceptance criteria and plan |
| standard | Shared interfaces, formats or cross-module work | Decisions, dependencies and independent review |
| heavy | Permissions, money or irreversible changes | Risk analysis, acceptance matrix and replayable checks |

Small mechanical edits can skip a new spec. The owner retains approval of status changes. Auto-merge is off by default.

## Check an adopted project

```sh
python3 .sdd/spec-check.py --status
python3 .sdd/spec-check.py --staged
python3 .sdd/spec-check.py
```

These show the next step, check the index and check the branch. The normal check returns 0 for no blockers, 1 for blockers and 2 for a usage or environment error. In report-only mode, inspect the summary directly.

Review [security boundaries](SECURITY.md) before running commands configured by another project. See [contributing](CONTRIBUTING.md), [changes](CHANGELOG.md) and [the license](LICENSE). More detail in Chinese covers [host setup](references/hosts.md), [the checker](references/spec-check.md), [CI](references/ci.md) and [optional code health reports](references/code-health.md).
