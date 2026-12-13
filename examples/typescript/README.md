# Tags · 整理标签

Node.js 22.18+ · [Draft spec / 规格草稿](docs/features/tags/spec.md) · [Plan / 计划](docs/features/tags/plan.md)

From the package root, run the example and its three tests. The draft documents existing behavior.

在发布包根目录运行示例和三条测试。草稿记录已有行为，重复的标签只保留第一次。

```sh
(
  cd examples/typescript &&
  node --input-type=module -e 'import { splitTags } from "./tags.ts"; console.log(splitTags("red, 蓝, red"))' &&
  node --test tags.test.ts
)
```

Review the example’s `.sdd/config.json` before running the checker. From the package root, use Python 3.9+, Git and a POSIX shell.

接入前先看示例的 `.sdd/config.json`。准备好 Python 3.9+ 和 Git 后，从发布包根目录执行以下命令，在临时副本里运行测试。

```sh
demo=$(mktemp -d) &&
cp -R examples/typescript/. "$demo/" &&
cp scripts/spec-check.py "$demo/.sdd/" &&
cd "$demo" &&
git init -q &&
python3 .sdd/spec-check.py --run test
```
