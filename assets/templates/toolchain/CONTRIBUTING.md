# 参与贡献

先读 `AGENTS.md`，它对人也适用。

- 实质性的改动先写 spec（做什么、怎样算做完）：规则在 `AGENTS.md` 的 sdd 核心块里，细则见 `docs/spec-driven-dev.md`（没有这个文件的项目，只看核心块）。
- 常规 PR 的目标分支是 `{{sdd:pr_target}}`。提交用 Conventional Commits，不加 AI 共同作者署名。
- 开 PR 之前先跑格式检查、lint、类型检查和相关的测试，再跑 `python3 .sdd/spec-check.py`。
- 没有真实需要，不加依赖和抽象；不抄许可证不兼容或专有来源的代码。
- issue 和 PR 里中文、英文都可以。
