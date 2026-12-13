#!/usr/bin/env python3
"""把 evals/cases/ 里的场景，按核心块的两个版本各生成一份可跑的用例，放进 evals/ab/（不进 git）。

  v21：fixtures/core-2.1.md（2.1.0 的核心块，冻结不改）
  cur：assets/templates/core-block.md（当前版本）
  none：不放核心块（只有项目介绍和开发须知），看这些行为是不是模型不用提醒也会做

用法（在 skill 根目录）：
  python3 evals/gen.py
  claude plugin eval . --eval-dir evals/ab --ablation none --scaffold --no-publish --model claude-opus-5-5 \
    --allow-tools Bash Write Edit -j 4 --threshold 0
  （要在 Claude Code 的 Bash 沙箱外跑：评测要在 /tmp 建临时目录、起 Claude 子进程。）

评测环境不会自动加载工作区里的 CLAUDE.md，所以整份 AGENTS.md 用 append_system_prompt 注入，
同时也写进工作区，和真实项目里「CLAUDE.md 导入 AGENTS.md」时 agent 看到的内容一致。
"""
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "ab")
VARIANTS = {
    "v21": os.path.join(HERE, "fixtures", "core-2.1.md"),
    "cur": os.path.join(ROOT, "assets", "templates", "core-block.md"),
    "none": None,  # 不放核心块：看这些行为是不是模型不用提醒也会做
}

SCAFFOLD = r"""#!/usr/bin/env bash
# 由 evals/gen.py 生成。在评测的空工作区里搭一个小项目。
set -euo pipefail
CASE="$(cd "$(dirname "$0")" && pwd)"
EVALS="$(cd "$CASE/../.." && pwd)"
SKILL="$(cd "$EVALS/.." && pwd)"
cp -R "$EVALS/fixtures/project/src" "$EVALS/fixtures/project/tests" .
cp "$CASE/AGENTS.md" AGENTS.md
printf '@AGENTS.md\n' > CLAUDE.md
mkdir -p .sdd/local
cp "$SKILL/scripts/spec-check.py" .sdd/spec-check.py
printf '.sdd/local/\n__pycache__/\n' > .gitignore
for s in %(specs)s; do
  mkdir -p "docs/features/$s"
  cp "$EVALS/fixtures/specs/$s/"*.md "docs/features/$s/"
done
git init -q -b main .
git add -A
git -c user.email=owner@example.com -c user.name=owner commit -qm "chore: 初始项目"
"""


def yaml_block(text, indent=2):
    pad = " " * indent
    return "|\n" + "\n".join((pad + l) if l else "" for l in text.rstrip("\n").split("\n")) + "\n"


def agents_md(core_path):
    core = open(core_path, encoding="utf-8").read() if core_path else ""
    core = core.replace("{{sdd:version}}", "eval").replace("{{sdd:tier}}", "lite").replace("{{sdd:hash}}", "0" * 12)
    head = open(os.path.join(HERE, "fixtures", "project", "agents-head.md"), encoding="utf-8").read()
    tail = open(os.path.join(HERE, "fixtures", "project", "agents-tail.md"), encoding="utf-8").read()
    return head + core.rstrip("\n") + "\n" + tail


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    cases_dir = os.path.join(HERE, "cases")
    n = 0
    for name in sorted(os.listdir(cases_dir)):
        src = os.path.join(cases_dir, name)
        meta = json.load(open(os.path.join(src, "case.json"), encoding="utf-8"))
        prompt = open(os.path.join(src, "prompt.txt"), encoding="utf-8").read().strip()
        for var, core_path in VARIANTS.items():
            dst = os.path.join(OUT, "%s@%s" % (name, var))
            os.makedirs(os.path.join(dst, "graders"))
            agents = agents_md(core_path)
            with open(os.path.join(dst, "AGENTS.md"), "w", encoding="utf-8") as f:
                f.write(agents)
            with open(os.path.join(dst, "scaffold.sh"), "w", encoding="utf-8") as f:
                f.write(SCAFFOLD % {"specs": " ".join(meta.get("specs", []))})
            os.chmod(os.path.join(dst, "scaffold.sh"), 0o755)
            with open(os.path.join(dst, "case.yaml"), "w", encoding="utf-8") as f:
                f.write('schema_version: "1.1"\nname: %s@%s\ntags: [%s, %s]\ncontext:\n  scaffold_script: scaffold.sh\n'
                        % (name, var, name, var))
            fm = ["---", "runs: %d" % meta.get("runs", 3), "max_turns: %d" % meta.get("max_turns", 40),
                  "timeout_seconds: %d" % meta.get("timeout_seconds", 900),
                  "allowed_tools: [Read, Glob, Grep, Edit, Write, Bash]",
                  "append_system_prompt: " + yaml_block(
                      "以下是本项目根目录 AGENTS.md 的全文（CLAUDE.md 只有一行 @AGENTS.md 导入它）：\n\n" + agents).rstrip("\n"),
                  "---", prompt, ""]
            with open(os.path.join(dst, "prompt.md"), "w", encoding="utf-8") as f:
                f.write("\n".join(fm))
            for g in sorted(os.listdir(os.path.join(src, "graders"))):
                shutil.copy(os.path.join(src, "graders", g), os.path.join(dst, "graders", g))
            n += 1
    print("生成 %d 个用例到 %s" % (n, os.path.relpath(OUT, ROOT)))


if __name__ == "__main__":
    main()
