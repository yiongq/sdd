# CI 与推送：怎么少等、又不漏查

本文给两种时刻的 agent 读：init / adopt 时搭 CI 的，和项目的 CI 等得太久、要调它的。平时写代码、推送的 agent 只读「推送的节奏」和「本地跑什么」两节。

默认模板 `assets/templates/standard/ci.yml` 每次都跑全部 job，一个都不许跳过，最稳。项目小、CI 快的时候不用动它。CI 慢到拖住进度了，再按本文调。CI 文件是门禁文件：改它的 PR 不开自动合并，由 owner 来合（核心细则第 8 条）。

涉及 GitHub 具体行为的句子，都是 2026-11-28 查官方文档得来的，句末标了（查证 2026-11-28）。GitHub 改了行为，这些句子就要重查。

## 并行重放

先看 `--mutants` 的重放统计。测试选择过宽时，在已有的 `related_gates` 门禁对象里增加 `by_test`（以 Vitest 单元测试为例）。让评审在突变块里登记实际检出错误的测试文件。旧记录、找不到文件的记录仍走原有规则。记录只给出文件名，命令由仓库控制。

重放仍慢时，使用 `assets/templates/standard/ci-replay.yml`。这是可选片段，默认模板和已接入项目不会自动改变。先核对仓库冻结的 CI 契约和 owner 批准范围。步骤如下。

1. 脚本先升到 2.9.0 或更高版本。把片段插入工作流的 `jobs` 下，填好工具链和安装步骤。两项直接从同一事件检出完整历史，与单元测试同时开始。用事件里的 base.sha 固定比较基线，避免分组之间目标分支前进导致漏跑。push 由脚本判断无需重放。
2. 从原 `spec-check` 移走两条重放命令，保留普通检查、完整历史、报告下载及其依赖。把 `red-on-base` 和 `mutants` 都加进 `ci-ok.needs`。用严格汇总，失败、取消或跳过均不可通过。只在迁移时改动工作流，门禁文件交 owner 合并。
3. 每组在独立 runner 上执行，用 [矩阵上下文](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts) 的实际下标和总数分配，保留单维矩阵。不要按组过滤，不能允许失败。重放要数据库时每组单独提供，资源无法隔离时维持串行。并发增加机器用量，先看项目额度。
4. 核对每组的总数、各组并集和串行结果，核对存活突变仍会拦截。用同一组历史记录比较耗时。回退先恢复串行步骤和依赖，再回退脚本。不要缓存上轮通过结果。

## 定向测试和报告

从 2.10.0 起，单个测试门禁可以配置 `red_on_base_by_test`，旧代码先跑一次完整门禁确认全绿，第二轮才按变更文件定向。下面以 Vitest 单元测试为例。把对应键合进项目现有配置，保留原有门禁、路径规则和其他报告。

```json
{
  "test_reports": { "test": "reports/vitest.json" },
  "red_on_base_by_test": {
    "test": "pnpm exec vitest run --project unit --reporter=default --reporter=json --outputFile.json=reports/vitest.json {tests}"
  },
  "related_gates": {
    "test": {
      "by_test": "pnpm exec vitest run --project unit --reporter=default --reporter=json --outputFile.json=reports/vitest.json {test}"
    }
  }
}
```

- 旧代码验证用复数 `{tests}`，传全部变更测试文件。突变用单数 `{test}`，取日志里实测有效的一个文件。占位符独立写，不加引号。多个门禁或缺少可靠的文件、报告配置时，旧代码第二轮仍走全量。
- 登记报告后，同一门禁的全量命令和各条相关命令（含 `rules`、`default`）都要在临时 worktree 里生成该路径的 JSON，项目和运行环境也要一致。每次执行前都会删除旧报告。全量基线必须实际跑过测试且通过。定向结果证据不足退回全量，完整门禁执行异常退出 2，超时和零测试都不能算检出。升级时先核对原有命令会写报告。

## 三条写法

1. **一个每次都触发的汇总检查，当唯一的必需检查。** 模板里叫 `ci-ok`。采用下文的草稿分流后，草稿运行另用 `draft-ok`。别的 job 都不设成必需检查，只列进它的 `needs`。
2. **重测试在 job 级按改动跳过。** 加一个很便宜的 `changes` job，判断这次改了什么；重的 job（全量测试、e2e）用 job 级的 `if` 决定跑不跑。
3. **汇总检查在改了代码时，要求重测试是「通过」，不是「跳过」。** 被 `if` 跳过的 job 在 GitHub 上报成功（查证 2026-11-28），所以汇总检查不能只看「没有失败」：判断出错把重测试跳过了，PR 会假绿。

heavy 的 `--mutants` 那一步，每个突变都要跑一遍登记的门禁，突变一多就是 CI 里最慢的一步。在 config 里配 `related_gates`，让它先跑相关测试、杀不死再跑全量（见 spec-check.md 的 `--mutants` 一节）。突变常打在测试读进来的非代码文件上（JSON 配置、`.md`、被子进程跑的脚本），`vitest related` 这类按 import 找测试的命令找不到它们，要按路径配（`rules`）；CI 日志里出现「一个测试都没跑」的警，就是缺这一条。不要靠撤销突变或换一个小门禁来省时间。

## 不要这样做

- **不在这个 workflow 上写 `paths` / `paths-ignore`，不用 `[skip ci]` 这类跳过 CI 的提交信息。** 整个 workflow 被跳过时，必需检查会一直停在等待，PR 合不了（查证 2026-11-28）。
- **汇总检查自己不能被跳过。** 它被跳过同样算成功。用 `if: ${{ always() }}`，在汇总中拒绝失败、取消和意外跳过。
- **`needs` 要列全，job 名字要稳。** 汇总检查只看得到直接依赖（查证 2026-11-28）。job 名字就是检查名，改名等于换了一个必需检查，仓库设置里要跟着改。
- **判断「改了什么」的那一步，出错要算失败。** `git diff` 的结果先存进变量再判断；写成 `git diff | grep` 一行，git 失败时会被当成「只改了文档」。这一条是按 shell 的行为推出来的，没有实跑过那个错误写法。
- **「算文档」的名单要保守。** 凡是被测试或检查读的文件都不算文档：spec-check 读 `docs/` 下的 spec，所以 spec-check 一直跑，不跳。锁文件、共享配置、生成的代码改了，走全量。
- **跳过只发生在 PR 阶段。** 推到目标分支（和合并队列）一律全量，名单判错了也有这一道兜住。

## 草稿检查

默认模板在草稿期也跑全套，无需分流。项目选择暂缓部分检查时，下面三项一起改，先核对项目的合并约定。

1. 让草稿、转为可评审（`ready_for_review`）、退回草稿和改目标分支都触发。仅真实草稿允许按草稿规则暂缓检查。转正式时重新计算测试范围。
2. 始终执行汇总。用[事件上下文决定检查名](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability)，草稿只报 `draft-ok`，正式运行才报 `ci-ok`。仓库必需检查只选 `ci-ok`。草稿显示它等待中是正常的。不要故意报失败，也不要[直接跳过同名必需检查](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)。
3. 列全依赖，逐项对照应跑的任务和实际结果。计划缺失、范围不符、必跑项失败或取消都得拦住。先在小 PR 验证草稿成功、真实失败和同一提交转正式。若同一提交以前跑过正式检查，合并前仍要核对本次转正式后的运行和目标分支。

## 推送的节奏

- 中间的推送用草稿 PR。采用草稿分流时，`draft-ok` 只说明草稿阶段通过。
- 推送攒成一批再推。配了并发组的 workflow（模板和下面的示例都配了），同一个 PR 上新的一次运行会取消或顶掉上一次，推得越勤，越拿不到一次完整结果。
- 按项目约定安排评审和转正式的顺序。合并前核对正式运行的结果。

## 本地跑什么

**2.12 的本机重任务排队**。所有参与的窗口共用同一 HOME。先核对是否允许执行，再把原前台命令放到 `--` 后，例如在目标仓库运行 `python3 .sdd/spec-check.py --local-heavy -- pnpm check`。旧仓库可从共享 skill 直接调用 `python3 <skill 目录>/scripts/spec-check.py --local-heavy -- pnpm check`，工作目录不变。参数逐个传，不能把整段命令当一个字符串。没有批准时不启动 Docker、渲染或付费任务。

- macOS 和 Linux 用 `~/.sdd/local-heavy.lock` 互斥，空闲立即运行，忙时等待，不保证先来先到。不删除锁文件。取消等待不启动任务。未识别的系统或无法取锁就报错。非空 CI 或 GITHUB_ACTIONS 环境按 CI 处理，不加本机锁。
- 只包装有限时长的前台任务。后台服务、脱离终端的应用或后台容器不能靠这把锁管理生命周期。子进程可能继承锁而延长占用。只排队，不复用旧结果，不接管未走入口的命令。
- 自愿配置 `"local_heavy_gates": ["test"]` 后，`python3 .sdd/spec-check.py --run test` 也排队。不要把轻量钩子、间接调用自己的门禁放进列表。不要重复包裹，嵌套执行会报错。空闲时可继续编辑、阅读和轻量检查。

GitHub Actions 已接管两项重放的项目，可在 2.10.0 起的 `.sdd/config.json` 顶层配置 `"ci_only_replay": true`。只认 `GITHUB_ACTIONS=true`，单设 `CI` 无效。它防止误跑，不能验证执行者身份。本机两项重放（包括单组）在建 worktree 和安装依赖前退出 2。只有 owner 明确要求本机重放时才在命令后完整写出 `--allow-local-replay`。未配置的项目仍可用旧命令。

- 先确认 PR 工作流实际覆盖哪项。它负责的 `--mutants` 和 `--red-on-base` 只在 CI 执行，本机不整批重放历史突变，也不把全套测试搬到旧代码上再跑。适用于作者、评审、子任务、收尾和重试。把分组全部放到同一台电脑仍是整批重放。
- 本机照常先跑能复现问题的单个测试，确认断言失败。评审逐个验证自己新出的突变，复审只核对上轮未解决的证据。相关测试不能判定存活时，按评审规则补足该突变的证据。不同全套测试不要在同一台机器上并发。
- 验收前查同一 PR 最新提交的 CI 日志。未出结果就记待核，基线错误、取消、缺组或不该跳过却跳过都不能算通过。有问题先从日志定位，优先单独复现失败项。没有对应 CI 的项目仍须完成缺少的检查。项目明确要求本机执行或 owner 点名要求时，按要求执行，分开跑。

- 提交时的钩子只放秒级的检查：格式、lint、类型检查、`spec-check --staged`。放哪些按接入时 `--measure` 的实测定，见核心细则第 7 条。
- 写代码的过程中，本地只跑和改动相关的测试。全量测试交给 CI。
- 「只跑受影响的测试」（测试工具的 related、changed 这类选项）只当预跑，拿快一点的反馈；它们是按依赖关系猜的，会漏。门禁仍然是 CI 里的全量。
- 说做完之前那一次，照核心细则第 7 条：本地跑快检查、相关测试和 spec-check，全量以 CI 的结果为准；没有 CI 的项目本地跑全量。

## 最小示例

这份示例来自 2026-11-28 的调研，原样带上它的两条提醒：

- **它没有在真的 GitHub 上跑过。** 只用 actionlint 查过语法，用本地 shell 试过判断逻辑。用之前，先在一个小 PR 上试：只改文档的、改了代码的、草稿的，各推一次，看 `ci-ok` 和重测试是不是照预期跑。
- **涉及 GitHub 行为的地方，查证日期是 2026-11-28。**

示例里的命令（`pnpm test`、`pnpm e2e`）、分支名和 action 的版本号只是举例，换成项目自己的；已有 `ci-ok` 的项目保留正式检查名，只把草稿汇总分开。

```yaml
name: ci
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review, converted_to_draft, edited]
  push:
    branches: [dev, main]
  merge_group:            # 只有开了 merge queue 才需要

concurrency:
  # PR 一组；push / merge_group 按 SHA 各自一组，避免排队的被替换、合并后的被取消
  group: ci-${{ github.event.pull_request.number || github.sha }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  changes:                                   # 永远运行，很便宜
    runs-on: ubuntu-latest
    outputs:
      scope: ${{ steps.d.outputs.scope }}
    steps:
      - uses: actions/checkout@v4            # 实际用时请钉到完整 SHA
        with: { fetch-depth: 0 }
      - id: d
        env:
          EVENT: ${{ github.event_name }}
          DRAFT: ${{ github.event.pull_request.draft }}
          BASE: ${{ github.event.pull_request.base.sha }}
          HEAD_SHA: ${{ github.event.pull_request.head.sha }}
        run: |
          scope=full
          if [ "$EVENT" = pull_request ]; then
            files=$(git diff --no-renames --name-only "$BASE"..."$HEAD_SHA" --)  # 失败则本步失败，汇总也失败
            if [ "$DRAFT" = true ]; then scope=draft
            elif [ "$files" = README.md ]; then scope=docs  # 仅在项目确认它不参与测试和构建时保留
            fi
          fi
          echo "scope=$scope" >> "$GITHUB_OUTPUT"

  spec-check:                                # 轻量检查，永远运行
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python3 .sdd/spec-check.py

  unit:
    needs: changes
    if: needs.changes.outputs.scope == 'full'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pnpm install --frozen-lockfile && pnpm test

  e2e:
    needs: [changes, unit]
    if: needs.changes.outputs.scope == 'full'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pnpm e2e

  ci-ok:
    name: ${{ github.event_name == 'pull_request' && github.event.pull_request.draft && 'draft-ok' || 'ci-ok' }}
    if: ${{ always() }}
    needs: [changes, spec-check, unit, e2e]  # 全部列出，needs 只含直接依赖
    runs-on: ubuntu-latest
    steps:
      - env:
          EVENT: ${{ github.event_name }}
          DRAFT: ${{ github.event.pull_request.draft }}
          SCOPE: ${{ needs.changes.outputs.scope }}
          PLAN: ${{ needs.changes.result }}
          SPEC: ${{ needs.spec-check.result }}
          UNIT: ${{ needs.unit.result }}
          E2E: ${{ needs.e2e.result }}
        run: |
          set -euo pipefail
          [ "$PLAN" = success ] && [ "$SPEC" = success ] || exit 1
          case "$EVENT:$DRAFT:$SCOPE" in
            pull_request:true:draft|pull_request:false:docs) expected=skipped ;;
            pull_request:false:full|push::full|merge_group::full) expected=success ;;
            *) exit 1 ;;
          esac
          [ "$UNIT" = "$expected" ] && [ "$E2E" = "$expected" ] || exit 1
```

这份示例和模板有三处不一样，照搬之前要补上：

- 模板里的 spec-check job 要拉全部历史、下载测试报告，还跑 `--red-on-base` 和 `--mutants`；示例里只留了一行。重测试被跳过的那次运行没有测试报告，spec-check 里靠报告的检查会怎么报，要在小 PR 上试过才知道。
- 示例里 spec-check 不等测试；模板里它排在测试后面。
- 示例把草稿也算成「跳过重测试」。草稿期也跑全套的项目沿用默认模板。
