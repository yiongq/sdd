# 各语言的门禁对照

起步的门禁有四个：format:check、lint、typecheck、test。钩子、CI 和 spec-check 只调这些通用名，不关心背后是什么工具。项目有更多检查时，再加 test:unit、test:integration、test:e2e、test:mutation。Node 项目用 `package.json` 脚本（`format:check / lint / typecheck / test`），其他语言用 `Makefile` 目标（`format-check / lint / typecheck / test`）。

spec-check 在 `.sdd/config.json` 的 `gates` 里找通用名对应的命令。没写时的默认：`package.json` 里有同名脚本，就用「包管理器 run 名字」，包管理器按锁文件判断；`Makefile` 里有 `format-check` 这类目标，就用 make；都没有就算未配置，用到时报警。

新项目的四个门禁先写成占位 `echo "TODO: <工具名>"`（退出码 0），接真实工具是 00-foundation 的 plan 第 1 步。接上之后，核对本机负载限制和全部检查的执行授权，获准后跑 `python3 .sdd/spec-check.py --measure`，实测提交时跑哪些。

下面是联网调研的对照与兜底；版本和工具以调研到的当下主流为准，这里只保证「不联网也能给出合理默认」。

| 语言 | 格式检查 | lint | 类型 / 静态检查 | 测试 | 安装依赖 | lockfile | CI 装环境 |
|---|---|---|---|---|---|---|---|
| TypeScript（Node） | `oxfmt --check .` 或 `prettier --check .` 或 `biome format .` | `oxlint .` 或 `eslint .` 或 `biome lint .` | `tsc --noEmit` | `vitest run` | `pnpm install --frozen-lockfile` | `pnpm-lock.yaml` | `pnpm/action-setup` + `actions/setup-node`（`cache: pnpm`） |
| Python | `ruff format --check .` | `ruff check .` | `pyright` 或 `mypy .` | `pytest` | `uv sync --frozen` | `uv.lock` | `astral-sh/setup-uv` |
| Go | `test -z "$(gofmt -l .)"` | `golangci-lint run` | `go vet ./...` | `go test ./...` | `go mod download` | `go.sum` | `actions/setup-go` |
| Rust | `cargo fmt --check` | `cargo clippy -- -D warnings` | `cargo check` | `cargo test` | `cargo fetch --locked` | `Cargo.lock` | `dtolnay/rust-toolchain` |
| Java / Kotlin（Gradle） | `./gradlew spotlessCheck` | `./gradlew detekt` 或 `checkstyleMain` | `./gradlew compileJava compileKotlin` | `./gradlew test` | 由 Gradle 处理 | `gradle.lockfile`（开启依赖锁定时） | `actions/setup-java` + `gradle/actions/setup-gradle` |
| Swift | `swift format lint -r .` | `swiftlint` | `swift build` | `swift test` | `swift package resolve` | `Package.resolved` | macOS runner 自带 |

## 测试报告

spec-check 的 `trace` 和 `timing` 要读测试的 JSON 报告，才查得出「点名的用例真跑了，没被跳过」。

- 让测试命令产出 JSON 报告。具体参数查所用测试工具的文档，不凭记忆写。
- 把每个门禁的报告路径登记到 `.sdd/config.json` 的 `test_reports`；CI 里把报告上传成构件，spec-check job 下载它。
- 目前有解析器的报告是 vitest、Playwright、pytest（要装一个产出 JSON 的插件）三种。别的语言没有解析器，`trace` 里「跑没跑」那一条只报警。

## 钉住对外的接口

想让「对外导出了什么」一变就看得见，用生成报告的工具，不手写测试去数导出：工具用编译器列出全部导出和签名，写成一份文本报告提交进仓库，接口一变报告的 diff 就变，CI 里发现报告和代码对不上就报错。手写的检查（正则、自己数个数）认不全各种写法，补一种漏一种。

- TypeScript：API Extractor 的 api report（`*.api.md`）。包的发布形态另用 publint、are-the-types-wrong 查，它们不看导出内容。
- 别的语言查各自的同类工具（比如 .NET 的 PublicApiGenerator、Rust 的 cargo-public-api），用法查文档，不凭记忆写。
- 改接口的 PR 里报告跟着变，由评审看它的 diff。

## lefthook 怎么装

lefthook 是一个 Go 二进制，不依赖 Node。任选其一，并写进 plan 第 1 步（lite 只在项目已经装了 lefthook 时才加钩子）：`brew install lefthook`、`go install github.com/evilmartians/lefthook@latest`、`pip install lefthook` / `uv tool install lefthook`、`npm i -D lefthook`（Node 项目，模板已带）。装完跑一次 `lefthook install`。

## `.gitignore` 补充项

- Node：`node_modules/ dist/ coverage/`
- Python：`.venv/ __pycache__/ .pytest_cache/ .ruff_cache/ .mypy_cache/ dist/ *.egg-info/`
- Go：`bin/ *.test *.out`
- Rust：`target/`
- Java / Kotlin：`build/ .gradle/ out/`
- Swift：`.build/ .swiftpm/`

lockfile 一律提交，不要忽略。

## 没有列到的语言

调研该语言的四类主流工具，照同样的形状填 `Makefile`。查不到独立的类型检查器时，`typecheck` 目标写成该语言的编译或静态检查命令；确实没有就写 `@true` 并在 plan 第 1 步注明原因。
