"""第三轮评审里存活的突变对应的测试：门禁文件的改名 / 删除 / 清单里的文件名、known 与 gate-files、
tamper_files 里的文件改名、docs-sync、later、小节怎么取、评审包里的被删改的规矩、trace 认的用例名、
评审之后还允许改的两处收紧、owner 回复怎么才算回了。每条断言都是字面量，并且看发现行、级别和退出码，
不只断言「某行没出现」。"""
import json
import os
import unittest

from helpers import (L05, P05, PLAN_DONE, READY, S05, SRC, SRC_JS, TEST_JS, TST, PrCase, core_block, load_module, plan_text, review_text)

GATE_TAIL = "：这类 PR 不开自动合并，由 owner 来合；评审包（--review-pack）会列出这处改动"


def gate(word, label):
    return "%s门禁文件（%s）%s" % (word, label, GATE_TAIL)


def gate_lines(res):
    return res.lines_of("gate-files")


# ---------------------------------------------------------------------------
# gate-files：改名、删除（G1 / R04、R05、R08）
# ---------------------------------------------------------------------------

class GateFileRenameAndDelete(PrCase):
    def move(self, files, moves, extra=None):
        """base 上放好 files；feat 上按 moves（旧 → 新）git mv，再提交，返回跑一遍的结果。"""
        r = self.make(dict(files))
        for old, new in moves:
            d = os.path.dirname(r.path(new))
            if not os.path.isdir(d):
                os.makedirs(d)
            r.git("mv", old, new)
        for p, t in (extra or {}).items():
            r.write(p, t)
        r.commit("move")
        return r.run()

    def test_moving_a_fixed_path_gate_file_away_is_listed_under_its_new_name(self):
        # 门禁文件挪到一个不再是门禁文件的名字，等于把它停掉；按旧路径也要认出来（G1 / R04）
        cases = [(".github/workflows/ci.yml", ".github/ci.yml.off", "CI 流程"), ("lefthook.yml", "lefthook.off", "提交钩子"),
                 (".claude/settings.json", ".claude/settings.off", "agent 的设置和钩子")]
        for old, new, label in cases:
            with self.subTest(old=old):
                self.setUp()
                res = self.move({old: "name: x\n", "README.md": "# x\n"}, [(old, new)])
                self.assertEqual(["警 gate-files %s: %s" % (new, gate("改名了", label))], gate_lines(res), res.dump())
                self.assertEqual(0, res.code, res.dump())

    def test_renaming_a_runner_config_to_a_name_that_is_no_longer_a_config_is_listed(self):
        # 只看改名之后的文件名会漏掉：vitest.config.ts → vitest-off.ts（R05）
        cases = [("vitest.config.ts", "vitest-off.ts", "export default {};\n"), ("playwright.config.ts", "playwright-off.ts", "export default {};\n"),
                 ("jest.config.js", "jest-off.js", "module.exports = {};\n"), ("pytest.ini", "pytest.off", "[pytest]\nminversion = 7\n")]
        for old, new, content in cases:
            with self.subTest(old=old):
                self.setUp()
                res = self.move({old: content, "README.md": "# x\n"}, [(old, new)])
                self.assertIn("警 gate-files %s: %s" % (new, gate("改名了", "测试运行配置")), gate_lines(res), res.dump())
                self.assertEqual(1, len(gate_lines(res)), res.dump())

    def test_deleting_a_runner_config_is_listed(self):
        # 删掉的测试运行配置也算改动（R08）
        cases = [("vitest.config.ts", "export default {};\n"), ("playwright.config.ts", "export default {};\n"),
                 ("jest.config.js", "module.exports = {};\n"), ("pytest.ini", "[pytest]\nminversion = 7\n")]
        for path, content in cases:
            with self.subTest(path=path):
                self.setUp()
                r = self.make({path: content, "README.md": "# x\n"})
                r.git("rm", "-q", path)
                r.commit("delete")
                res = r.run()
                self.assertIn("警 gate-files %s: %s" % (path, gate("删掉了", "测试运行配置")), gate_lines(res), res.dump())
                self.assertEqual(1, len(gate_lines(res)), res.dump())
                self.assertEqual([], [l for l in res.blocks() if " gate-files " in l], res.dump())

    def test_an_untouched_runner_config_next_to_a_rename_is_not_listed(self):
        r = self.make({"vitest.config.ts": "export default {};\n", "docs/a.md": "# a\n"})
        r.git("mv", "docs/a.md", "docs/b.md")
        r.commit("move")
        res = r.run()
        self.assertEqual([], gate_lines(res), res.dump())
        self.assertEqual(0, res.code, res.dump())


# ---------------------------------------------------------------------------
# gate-files：清单里的文件名（G3 / R02、G4 / R01、R03、R06）
# ---------------------------------------------------------------------------

class GateFileNames(PrCase):
    def test_every_lefthook_spelling_is_a_commit_hook(self):
        for path in (".lefthook.yml", "lefthook-local.yml", "lefthook.yaml"):
            with self.subTest(path=path):
                self.setUp()
                res = self.weaken(path, "pre-commit:\n  jobs: []\n", "pre-commit:\n  jobs:\n    - run: echo hi\n", spec=False)
                self.assertEqual(["警 gate-files %s: %s" % (path, gate("改了", "提交钩子"))], gate_lines(res), res.dump())
                self.assertEqual(0, res.code, res.dump())

    def test_a_jest_config_in_any_extension_is_a_runner_config(self):
        for path in ("jest.config.js", "jest.config.ts", "jest.config.mjs", "jest.config.json"):
            with self.subTest(path=path):
                self.setUp()
                res = self.weaken(path, "module.exports = { verbose: false };\n", "module.exports = { verbose: true };\n", spec=False)
                self.assertEqual(["警 gate-files %s: %s" % (path, gate("改了", "测试运行配置"))], gate_lines(res), res.dump())
                self.assertEqual(0, res.code, res.dump())

    def test_a_pytest_section_in_setup_cfg_is_a_runner_config_and_other_sections_are_not(self):
        before = "[metadata]\nname = a\n\n[tool:pytest]\nminversion = 7\n"
        res = self.weaken("setup.cfg", before, before.replace("minversion = 7", "minversion = 8"), spec=False)
        self.assertEqual(["警 gate-files setup.cfg: " + gate("改了", "测试运行配置 setup.cfg 里 pytest 的段落")], gate_lines(res), res.dump())
        self.assertEqual(0, res.code, res.dump())
        self.setUp()
        res = self.weaken("setup.cfg", before, before.replace("name = a", "name = b"), spec=False)
        self.assertEqual([], gate_lines(res), res.dump())
        self.assertEqual(0, res.code, res.dump())


# ---------------------------------------------------------------------------
# gate-files 和 known（R07、G7、G6、R09）
# ---------------------------------------------------------------------------

class GateFilesAndKnown(PrCase):
    CI_MSG = "改了门禁文件（CI 流程）" + GATE_TAIL
    HOOK_MSG = "改了门禁文件（提交钩子）" + GATE_TAIL

    def test_a_known_entry_with_the_exact_message_does_not_silence_a_gate_file(self):
        cfg = {"known": [{"check": "gate-files", "file": ".github/workflows/ci.yml", "message": self.CI_MSG},
                         {"check": "gate-files", "file": "lefthook.yml", "message": self.HOOK_MSG}]}
        r = self.make({".github/workflows/ci.yml": "name: ci\n", "lefthook.yml": "a: 1\n"}, config=cfg)
        self.feat(r, {".github/workflows/ci.yml": "name: ci2\n", "lefthook.yml": "a: 2\n"})
        res = r.run()
        self.assertEqual(["警 gate-files .github/workflows/ci.yml: " + self.CI_MSG, "警 gate-files lefthook.yml: " + self.HOOK_MSG], gate_lines(res), res.dump())
        self.assertNotIn("已知不合规", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_a_known_entry_with_a_message_still_silences_the_other_checks(self):
        # 对照：别的检查照旧可以用带 message 的 known 登记；只有 gate-files 不行
        todo = "不建 tasks.md / TODO.md；待办只放 plan.md（要放行就加进 config 的 todo_allow）"
        cfg = {"known": [{"check": "gate-files", "file": ".github/workflows/ci.yml", "message": self.CI_MSG},
                         {"check": "todo-files", "file": "TODO.md", "message": todo}]}
        r = self.make({".github/workflows/ci.yml": "name: ci\n", "TODO.md": "# 待办\n"}, config=cfg)
        self.feat(r, {".github/workflows/ci.yml": "name: ci2\n"})
        res = r.run()
        self.assertEqual(["警 gate-files .github/workflows/ci.yml: " + self.CI_MSG], gate_lines(res), res.dump())
        self.assertEqual([], res.lines_of("todo-files"), res.dump())
        self.assertIn("已知不合规 1 条已跳过", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_a_known_message_that_is_not_a_string_counts_as_no_message(self):
        # message 写成数字或 null，等于通配，要报（G7）
        for bad in (1, None, ["x"], True):
            with self.subTest(message=bad):
                self.setUp()
                after = json.dumps({"known": [{"check": "tamper", "file": "src/a.test.ts", "message": bad}]})
                res = self.weaken(".sdd/config.json", "{}\n", after, spec=False)
                self.assertIn("警 gate-files .sdd/config.json: known 里新增了不带 message 的条目（tamper · src/a.test.ts）：它会放过这个文件里这一类的全部发现，"
                              "包括以后新冒出来的；要登记就跑 --all --report --save 生成带 message 的条目，并请 owner 看过", res.out)
                self.assertEqual(2, len(gate_lines(res)), res.dump())  # 改了 sdd 的配置 + 这一条

    def test_the_same_entry_twice_is_reported_once(self):
        # 重复的无 message 条目只报一次（G6）
        after = json.dumps({"known": [{"check": "tamper", "file": "x.ts"}, {"check": "tamper", "file": "x.ts"}, {"check": "trace", "file": "x.ts"}]})
        res = self.weaken(".sdd/config.json", "{}\n", after, spec=False)
        known = [l for l in gate_lines(res) if "known 里新增了" in l]
        self.assertEqual(["警 gate-files .sdd/config.json: known 里新增了不带 message 的条目（tamper · x.ts）", "警 gate-files .sdd/config.json: known 里新增了不带 message 的条目（trace · x.ts）"],
                         [l.split("：它会放过")[0] for l in known], res.dump())

    def test_a_config_created_in_this_pr_is_checked_too(self):
        # PR 新建的 .sdd/config.json 里没有 message 的条目也要报（R09）
        r = self.make({"README.md": "# x\n"})
        self.feat(r, {".sdd/config.json": json.dumps({"known": [{"check": "trace", "file": "src/a.ts"}]})})
        res = r.run()
        self.assertIn("警 gate-files .sdd/config.json: " + gate("新加了", "sdd 的配置"), res.out)
        self.assertIn("警 gate-files .sdd/config.json: known 里新增了不带 message 的条目（trace · src/a.ts）：", res.out)
        self.assertEqual(2, len(gate_lines(res)), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_deleting_the_config_does_not_crash_the_known_check(self):
        r = self.make({".sdd/config.json": json.dumps({"known": [{"check": "trace", "file": "src/a.ts"}]}), "README.md": "# x\n"})
        r.git("rm", "-q", ".sdd/config.json")
        r.commit("drop config")
        res = r.run()
        self.assertEqual(["警 gate-files .sdd/config.json: " + gate("删掉了", "sdd 的配置")], gate_lines(res), res.dump())
        self.assertEqual(0, res.code, res.dump())


# ---------------------------------------------------------------------------
# tamper_files 里登记的文件改名成运行器不收的名字（TT4 / R32）
# ---------------------------------------------------------------------------

JUDGE = "def judge(a):\n    return a > 0.8\n"


class TamperFilesRename(PrCase):
    def rename(self, cfg, old, new, message="rename"):
        r = self.make({old: JUDGE, SRC: SRC_JS}, config=cfg)
        d = os.path.dirname(r.path(new))
        if not os.path.isdir(d):
            os.makedirs(d)
        r.git("mv", old, new)
        r.commit(message)
        return r.run()

    def blocked(self, old, new):
        return ("拦 tamper %s: 定下的测试文件被改名成测试运行器不收的名字（%s → %s），等于删掉了它；"
                "没写理由（log.md 或提交说明里加一行「测试改动：%s · 用例 · 为什么」）" % (new, old, new, new))

    def test_a_registered_file_renamed_to_a_name_the_runner_ignores_blocks(self):
        res = self.rename({"tamper_files": ["eval/judge.py"]}, "eval/judge.py", "eval/judge.py.off")
        self.assertEqual([self.blocked("eval/judge.py", "eval/judge.py.off")], res.lines_of("tamper"), res.dump())
        self.assertEqual(1, res.code, res.dump())

    def test_a_file_matched_by_a_registered_glob_blocks_too(self):
        res = self.rename({"tamper_files": ["evals/judge_*.py"]}, "evals/judge_main.py", "evals/old_judge.py")
        self.assertEqual([self.blocked("evals/judge_main.py", "evals/old_judge.py")], res.lines_of("tamper"), res.dump())
        self.assertEqual(1, res.code, res.dump())

    def test_a_written_reason_turns_it_into_a_warning(self):
        res = self.rename({"tamper_files": ["eval/judge.py"]}, "eval/judge.py", "eval/judge.py.off",
                          message="test: 先停用\n\n测试改动：eval/judge.py.off · 全部 · 换成新的判分脚本\n")
        self.assertEqual(["警 tamper eval/judge.py.off: 定下的测试文件被改名成测试运行器不收的名字（eval/judge.py → eval/judge.py.off），"
                          "等于删掉了它；已写理由，列给评审和 owner：测试改动：eval/judge.py.off · 全部 · 换成新的判分脚本"], res.lines_of("tamper"), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_renaming_to_another_name_the_registration_still_covers_is_not_a_block(self):
        res = self.rename({"tamper_files": ["eval/judge*.py"]}, "eval/judge.py", "eval/judge_v2.py")
        self.assertEqual([], res.lines_of("tamper"), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_an_unregistered_file_renamed_to_an_ignored_name_is_nobodys_business(self):
        res = self.rename({"tamper_files": ["eval/other.py"]}, "eval/judge.py", "eval/judge.py.off")
        self.assertEqual([], res.lines_of("tamper"), res.dump())
        self.assertEqual(0, res.code, res.dump())


# ---------------------------------------------------------------------------
# docs-sync（R37、R11、R10 / D1、R39）
# ---------------------------------------------------------------------------

OVERVIEW = "docs/architecture/overview.md"
RUNBOOK = "docs/ops/runbook.md"
SYNC_OVERVIEW = ("却没动 docs/architecture/overview.md；它写的是现在的样子，该跟着改就在同一个 PR 里改"
                 "（spec 还没做完的话，等改成 implemented 的那个 PR 也行），不用改就在评审里说一句")
SYNC_RUNBOOK = "却没动 docs/ops/runbook.md；改了部署脚本、迁移或环境变量，同一个 PR 里更新运维手册和 .env.example"
WITH_SCAN = READY.replace("## 接口\n无", "## 接口\n- scan(dir): Record[]")


class DocsSyncGaps(PrCase):
    def test_changing_one_signature_into_another_asks_for_the_overview(self):
        # 「接口」一节从有内容改成另一份有内容，也要提醒（R37）
        r = self.make({S05: WITH_SCAN, P05: plan_text(), OVERVIEW: "# overview\n"})
        self.feat(r, {S05: WITH_SCAN.replace("- scan(dir): Record[]", "- scan(dir, opts): Promise<Record[]>")})
        res = r.run()
        self.assertEqual(["警 docs-sync docs/architecture/overview.md: 本 PR 改了 spec 的「接口」一节（05），" + SYNC_OVERVIEW], res.lines_of("docs-sync"), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_an_interface_section_with_subsections_counts_as_one_section(self):
        # 「接口」底下的 ### 小节算在这一节里（R21）
        before = READY.replace("## 接口\n无", "## 接口\n对外只有两个函数。\n\n### 扫描\n- scan(dir): Record[]\n")
        r = self.make({S05: before, P05: plan_text(), OVERVIEW: "# overview\n"})
        self.feat(r, {S05: before.replace("scan(dir): Record[]", "scan(dir, opts): Record[]")})
        res = r.run()
        self.assertEqual(["警 docs-sync docs/architecture/overview.md: 本 PR 改了 spec 的「接口」一节（05），" + SYNC_OVERVIEW], res.lines_of("docs-sync"), res.dump())

    def test_a_runbook_that_already_exists_is_still_asked_for_when_ops_paths_change(self):
        # 仓库里已经有运维手册，改了运维路径而没动它，照样提醒（R11）
        r = self.make({"deploy/up.sh": "echo 1\n", RUNBOOK: "# 运维手册\n"}, config={"ops_paths": ["deploy/**"]})
        self.feat(r, {"deploy/up.sh": "echo 2\n"})
        res = r.run()
        self.assertEqual(["警 docs-sync docs/ops/runbook.md: 本 PR 动了运维路径（deploy/up.sh），" + SYNC_RUNBOOK], res.lines_of("docs-sync"), res.dump())
        self.assertEqual(0, res.code, res.dump())
        self.feat(r, {RUNBOOK: "# 运维手册\n新加了 up.sh 的步骤\n"})
        self.assertEqual([], r.run().lines_of("docs-sync"))

    def test_changing_ops_paths_does_not_ask_for_the_overview(self):
        # 只动运维路径：只提醒运维手册，不顺带要求动 overview（R39）
        r = self.make({"deploy/up.sh": "echo 1\n", OVERVIEW: "# overview\n", RUNBOOK: "# 运维手册\n"}, config={"ops_paths": ["deploy/**"]})
        self.feat(r, {"deploy/up.sh": "echo 2\n"})
        res = r.run()
        self.assertEqual(["警 docs-sync docs/ops/runbook.md: 本 PR 动了运维路径（deploy/up.sh），" + SYNC_RUNBOOK], res.lines_of("docs-sync"), res.dump())

    def test_moving_a_file_out_of_a_registered_path_is_still_a_change_to_that_path(self):
        # 改名只看新路径会漏掉「挪出登记路径」（R10 / D1）
        cfg = {"architecture_paths": ["src/core/**"], "ops_paths": ["deploy/**"]}
        r = self.make({"src/core/a.ts": "export const a = 1;\n", "deploy/up.sh": "echo 1\n"}, config=cfg)
        os.makedirs(r.path("src/legacy"))
        os.makedirs(r.path("scripts"))
        r.git("mv", "src/core/a.ts", "src/legacy/a.ts")
        r.git("mv", "deploy/up.sh", "scripts/up.sh")
        r.commit("move")
        res = r.run()
        self.assertEqual(["警 docs-sync docs/architecture/overview.md: 本 PR 改了 架构路径（src/legacy/a.ts），" + SYNC_OVERVIEW,
                          "警 docs-sync docs/ops/runbook.md: 本 PR 动了运维路径（scripts/up.sh），" + SYNC_RUNBOOK], res.lines_of("docs-sync"), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_moving_a_file_into_a_registered_path_counts_too(self):
        r = self.make({"src/a.ts": "export const a = 1;\n"}, config={"architecture_paths": ["src/core/**"]})
        os.makedirs(r.path("src/core"))
        r.git("mv", "src/a.ts", "src/core/a.ts")
        r.commit("move")
        self.assertEqual(["警 docs-sync docs/architecture/overview.md: 本 PR 改了 架构路径（src/core/a.ts），" + SYNC_OVERVIEW], r.run().lines_of("docs-sync"))


# ---------------------------------------------------------------------------
# later（R12、R21）
# ---------------------------------------------------------------------------

MASTER_REF = "docs/architecture/master-reference.md"
LATER_PARAGRAPH = "这一节记说好以后回来做的事，每条一行，格式是：什么事 · 谁做 · 什么时候做或挡着什么 · 出处。\n"
MASTER = ("# 示例 总参考\n\n一句话：示例\n\n## 阶段表\n\n| 阶段 | 目录 | 一句话 | 状态 | 关键决策 |\n|---|---|---|---|---|\n"
          "| 5 | `05-demo` | 同一张发票扫两次只算一次 | ready | 无 |\n\n## 以后再说\n" + LATER_PARAGRAPH + "\n%s\n")


class LaterGaps(PrCase):
    def status(self, entries):
        return self.make({MASTER_REF: MASTER % entries}).run("--status")

    def test_only_a_third_segment_that_starts_with_the_blocking_word_blocks_release(self):
        # 「不挡上线」「没有挡着」不算挡上线；以「挡」开头才算（R12）
        res = self.status("- 换默认模型 · agent · 下个月，不挡上线 · 05 plan\n- 清理旧脚本 · agent · 没有挡着谁 · 04 plan\n"
                          "- 补 PIA 影响评估 · owner · 挡上线：接第一个真客户之前 · 06 plan\n")
        self.assertIn("以后再说：共 3 条（docs/architecture/master-reference.md），其中挡上线 1 条：\n"
                      "  - 补 PIA 影响评估 · owner · 挡上线：接第一个真客户之前 · 06 plan\n", res.out)
        self.assertIn("要你做的（1 条）：\n  - 挡上线的「以后再说」：补 PIA 影响评估 · owner · 挡上线：接第一个真客户之前 · 06 plan\n", res.out)
        self.assertNotIn("不挡上线", res.out.split("其中挡上线")[1])
        self.assertNotIn("没有挡着谁", res.out.split("其中挡上线")[1])
        self.assertEqual(0, res.code, res.dump())

    def test_an_entry_that_only_says_it_does_not_block_is_just_counted(self):
        res = self.status("- 换默认模型 · agent · 下个月，不挡上线 · 05 plan\n")
        self.assertIn("以后再说：共 1 条（docs/architecture/master-reference.md）\n", res.out)
        self.assertNotIn("其中挡上线", res.out)
        self.assertNotIn("要你做的", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_entries_under_a_subsection_of_the_later_section_are_counted(self):
        # 「以后再说」底下的 ### 小节算在这一节里（R21）
        res = self.status("- 补文档 · agent · 下个月 · 05 plan\n\n### 近期\n- 重跑一次 live · owner · 挡 04 验收 · 03 plan\n")
        self.assertIn("以后再说：共 2 条（docs/architecture/master-reference.md），其中挡上线 1 条：\n  - 重跑一次 live · owner · 挡 04 验收 · 03 plan\n", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_the_section_ends_at_the_next_heading_of_the_same_or_higher_level(self):
        res = self.status("- 补文档 · agent · 下个月 · 05 plan\n\n## 别的\n- 不是以后再说 · 谁 · 挡上线 · 出处\n")
        self.assertIn("以后再说：共 1 条（docs/architecture/master-reference.md）\n", res.out)
        self.assertNotIn("其中挡上线", res.out)


# ---------------------------------------------------------------------------
# 被删改的规矩：### 小节、评审包（R21、R22）
# ---------------------------------------------------------------------------

AGENTS_SUB = ("# 测试项目\n\n" + core_block("standard") + "\n## 硬规矩（不商量）\n- 密钥不进仓库。（没自动化，靠评审）\n\n### 线上\n- 不碰线上库。（没自动化，靠评审）\n"
              "\n## 开发\n- 包管理器：pnpm。\n")
RULE_LINE = "警 tamper AGENTS.md: 「硬规矩」里有 1 行被删或改掉了：「- 不碰线上库。（没自动化，靠评审）」；删改或放宽这类规矩要 owner 点名批准，提交说明写 `规则改动：哪条 · 为什么 · 「原话」`"


class RuleSubsections(PrCase):
    def test_a_rule_under_a_subsection_of_the_hard_rules_is_watched(self):
        # 「硬规矩」底下的 ### 小节算在这一节里（R21）
        r = self.make({"AGENTS.md": AGENTS_SUB})
        self.feat(r, {"AGENTS.md": AGENTS_SUB.replace("- 不碰线上库。（没自动化，靠评审）\n", "")})
        res = r.run()
        self.assertEqual([RULE_LINE], res.lines_of("tamper"), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_the_review_pack_lists_the_edited_rules(self):
        # 评审包的「门禁文件的改动、该同步没同步的文档、被删改的规矩」一节要列出被删改的规矩（R22）
        r = self.make({"AGENTS.md": AGENTS_SUB, S05: READY, P05: plan_text()})
        self.feat(r, {"AGENTS.md": AGENTS_SUB.replace("- 不碰线上库。（没自动化，靠评审）\n", ""), P05: PLAN_DONE})
        pack = r.read(r.run("--review-pack").out.strip().splitlines()[-1])
        head = "## 门禁文件的改动、该同步没同步的文档、被删改的规矩（只报警，评审要逐条核对）"
        self.assertIn(head, pack)
        section = pack.split(head)[1].split("\n## ")[0]
        self.assertEqual(["- " + RULE_LINE], [l for l in section.splitlines() if l.strip()], section)

    def test_the_review_pack_section_says_none_when_nothing_was_edited(self):
        r = self.make({"AGENTS.md": AGENTS_SUB, S05: READY, P05: plan_text()})
        self.feat(r, {P05: PLAN_DONE})
        pack = r.read(r.run("--review-pack").out.strip().splitlines()[-1])
        head = "## 门禁文件的改动、该同步没同步的文档、被删改的规矩（只报警，评审要逐条核对）"
        section = pack.split(head)[1].split("\n## ")[0]
        self.assertEqual(["（没有）"], [l for l in section.splitlines() if l.strip()], section)


# ---------------------------------------------------------------------------
# trace 认的用例名（TL1 / R26、TL2 / R28、TL3、TL4 / R30、TL6、R27、R29、R31）
# ---------------------------------------------------------------------------

class TitleForms(unittest.TestCase):
    def titles(self, path, text):
        return sorted(load_module().test_titles(path, text))

    def test_go_methods_with_a_receiver_are_tests(self):
        # testify 的 suite：func (s *InvSuite) Test…（TL1 / R26）
        text = ("package inv\n\ntype InvSuite struct{ suite.Suite }\n\n"
                "func (s *InvSuite) Test_05_验收_1() {}\n"
                "func (InvSuite) Test_05_验收_2() {}\n"
                "func (s InvSuite) helper_05_验收_7() {}\n"
                "func Test_05_验收_3(t *testing.T) {}\n")
        self.assertEqual(["Test_05_验收_1", "Test_05_验收_2", "Test_05_验收_3"], self.titles("pkg/inv_test.go", text))

    def test_swift_testing_suite_titles(self):
        # @Suite("…") 和 @Test("…") 一样是标题（TL2 / R28）
        text = '@Suite("05 验收 3: 套件")\nstruct InvTests {\n  @Test("05 验收 1: s") func a() {}\n}\n'
        self.assertEqual(["05 验收 1: s", "05 验收 3: 套件", "a"], self.titles("Tests/InvTests.swift", text))

    def test_rspec_forms(self):
        # RSpec.describe、specify / example / scenario / feature、带括号的 it("…")（TL3、TL4 / R30、R29）
        cases = [('RSpec.describe "05 验收 1: 去重" do\nend\n', ["05 验收 1: 去重"]),
                 ('RSpec.describe("05 验收 1: 去重") do\nend\n', ["05 验收 1: 去重"]),
                 ('describe "x" do\n  specify "05 验收 2: 分表" do\n  end\nend\n', ["05 验收 2: 分表", "x"]),
                 ("describe 'x' do\n  example '05 验收 3: 例子' do\n  end\nend\n", ["05 验收 3: 例子", "x"]),
                 ('feature "05 验收 1: 去重" do\n  scenario "05 验收 2: 分表" do\n  end\nend\n', ["05 验收 1: 去重", "05 验收 2: 分表"]),
                 ('describe "x" do\n  it("05 验收 4: 括号") do\n  end\nend\n', ["05 验收 4: 括号", "x"]),
                 ('describe "x" do\n  context("05 验收 5: 上下文") do\n  end\nend\n', ["05 验收 5: 上下文", "x"])]
        for text, want in cases:
            with self.subTest(text=text):
                self.assertEqual(want, self.titles("spec/inv_spec.rb", text))

    def test_rspec_comments_and_calls_that_only_look_like_it_are_not_titles(self):
        text = '# it "05 验收 9" do\n  # RSpec.describe "05 验收 8" do\nlet(:x) { 1 }\nfeature_flag "05 验收 7"\n'
        self.assertEqual([], self.titles("spec/inv_spec.rb", text))

    def test_rust_test_attributes(self):
        # #[test(...)] 带参数、#[test] 后面是 pub fn / pub async fn（TL6、R27）
        text = ("#[test(tokio::test)]\nfn test_05_验收_1() {}\n\n"
                "#[test]\npub fn test_05_验收_2() {}\n\n"
                "#[test]\npub async fn test_05_验收_3() {}\n\n"
                "#[tokio::test(flavor = \"multi_thread\")]\n#[should_panic]\npub async fn test_05_验收_4() {}\n\n"
                "pub fn helper_05_验收_7() {}\n")
        self.assertEqual(["test_05_验收_1", "test_05_验收_2", "test_05_验收_3", "test_05_验收_4"], self.titles("tests/inv.rs", text))

    def test_block_comments_are_removed_in_every_c_style_language(self):
        # .php、.c、.cc、.cpp、.h、.hpp 也要先去掉块注释，再找函数名（R31）
        text = ("/*\nfunction test_05_验收_9() {}\nvoid test_05_验收_8(void) {}\n*/\n"
                "// function test_05_验收_7() {}\n"
                "function test_05_验收_1() {}\nvoid test_05_验收_2(void) {}\n")
        for ext in (".php", ".c", ".cc", ".cpp", ".h", ".hpp"):
            with self.subTest(ext=ext):
                self.assertEqual(["test_05_验收_1", "test_05_验收_2"], self.titles("tests/inv" + ext, text))


NO_REPORTS = "警 trace .sdd/config.json: 没配 test_reports（测试结果报告），「点名的用例有没有真跑」只能报警"


class TitleFormsAtTheTransition(PrCase):
    """上面那些写法，在「改成 implemented」那一次要真的认得出来，不然这种语言的项目会被误拦。"""
    FILES = [("pkg/inv_test.go", "package inv\n\ntype InvSuite struct{ suite.Suite }\n\nfunc (s *InvSuite) Test_05_验收_1() {}\nfunc (s *InvSuite) Test_05_验收_2() {}\n"),
             ("Tests/InvTests.swift", '@Suite("05 验收 1: a")\nstruct A {}\n@Suite("05 验收 2: b")\nstruct B {}\n'),
             ("spec/inv_spec.rb", 'RSpec.describe "05 验收 1: a" do\n  specify "05 验收 2: b" do\n  end\nend\n'),
             ("tests/inv.rs", "#[test(tokio::test)]\nfn test_05_验收_1() {}\n#[test]\npub fn test_05_验收_2() {}\n"),
             ("tests/InvTest.php", "<?php\nfunction test_05_验收_1() {}\nfunction test_05_验收_2() {}\n")]

    def test_each_form_names_the_acceptances(self):
        for path, text in self.FILES:
            with self.subTest(path=path):
                self.setUp()
                res = self.to_implemented(text, test_path=path)
                self.assertEqual([NO_REPORTS], res.lines_of("trace"), res.dump())  # 只有「没配测试报告」这一条警，没有「没有用例点名」的拦
                self.assertEqual(0, res.code, res.dump())

    def test_a_title_that_only_sits_in_a_php_block_comment_does_not_name_the_acceptance(self):
        text = "<?php\nfunction test_05_验收_1() {}\n/*\nfunction test_05_验收_2() {}\n*/\n"
        res = self.to_implemented(text, test_path="tests/InvTest.php")
        self.assertEqual(["拦 trace docs/architecture/05-demo/spec.md: 05 验收 2 没有用例点名，也没标（人工）/（live）；改成 implemented 前必须补上"],
                         [l for l in res.lines_of("trace") if l.startswith("拦")], res.dump())
        self.assertEqual(1, res.code, res.dump())



# ---------------------------------------------------------------------------
# 评审之后还允许改的两处收紧（A1 / R20、A3），以及 ### 小节（R21）
# ---------------------------------------------------------------------------

ALLOWED = "只许改 log.md、plan.md、spec 页头的 Status / Approved、总参考的状态列和「以后再说」、重新生成的 docs/README.md"
INDEX_HEAD = "由 spec-check --index 生成，勿手改"


class AfterReviewTightened(PrCase):
    def reviewed(self, extra=None, master=None):
        files = {S05: READY, P05: plan_text(), SRC: SRC_JS, TST: TEST_JS, MASTER_REF: master or MASTER % "（暂无）"}
        files.update(extra or {})
        r = self.make(files)
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.feat(r, {L05: review_text(c1[:7])}, "docs: 评审记录")
        return r, c1

    def after_review_blocks(self, res):
        return [l for l in res.lines_of("review") if l.startswith("拦 ")]

    def test_overwriting_a_hand_written_readme_with_the_generated_index_needs_a_new_review(self):
        # 只有「生成的入口页重新生成」放行；手写的 docs/README.md 被 --index 换掉，等于改了文档（A1 / R20）
        r, c1 = self.reviewed(extra={"docs/README.md": "手写的入口页\n"})
        self.assertEqual(0, r.run("--index").code)
        self.assertEqual(INDEX_HEAD, r.read("docs/README.md").splitlines()[0])
        c2 = r.commit("docs: 换成生成的入口页")
        res = r.run()
        self.assertEqual(["拦 review docs/architecture/05-demo/log.md: 审过 %s 之后，提交 %s 又改了 docs/README.md（%s）" % (c1[:7], c2[:7], ALLOWED)],
                         self.after_review_blocks(res), res.dump())
        self.assertEqual(1, res.code, res.dump())

    def test_regenerating_a_generated_index_after_review_is_still_allowed(self):
        # 对照：改之前就是生成的入口页，评审之后重新生成（内容跟着 Status 变）放行
        r, c1 = self.reviewed()
        r.run("--index")
        r.commit("docs: 入口页")
        r.write(S05, READY.replace("Status: ready", "Status: implemented"))
        self.assertEqual(0, r.run("--index").code)
        r.commit("docs: 改 Status，重新生成入口页")
        res = r.run()
        self.assertEqual([], self.after_review_blocks(res), res.dump())

    def test_only_the_later_file_at_the_fixed_place_is_let_through(self):
        # 放行的是规定位置的 docs/later.md；别的目录下叫 later.md 的文件照样要复审（A3）
        for path in ("docs/guide/later.md", "later.md", "docs/architecture/later.md"):
            with self.subTest(path=path):
                self.setUp()
                r, c1 = self.reviewed(extra={path: "# 指南\n"})
                r.write(path, "# 指南\n评审之后改了\n")
                c2 = r.commit("docs: 改了 " + path)
                res = r.run()
                self.assertEqual(["拦 review docs/architecture/05-demo/log.md: 审过 %s 之后，提交 %s 又改了 %s（%s）" % (c1[:7], c2[:7], path, ALLOWED)],
                                 self.after_review_blocks(res), res.dump())
                self.assertEqual(1, res.code, res.dump())

    def test_the_lite_later_file_at_the_fixed_place_is_let_through(self):
        r, c1 = self.reviewed(extra={"docs/later.md": "# 以后再说\n"})
        r.write("docs/later.md", "# 以后再说\n- 补文档 · agent · 下个月 · 05 plan\n")
        r.commit("docs: 记一条")
        res = r.run()
        self.assertEqual([], self.after_review_blocks(res), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_editing_an_entry_under_a_subsection_of_the_later_section_is_let_through(self):
        # 总参考「以后再说」底下的 ### 小节也是那一节的一部分，评审之后可以改（R21）
        master = MASTER % "- 补文档 · agent · 下个月 · 05 plan\n\n### 近期\n- 重跑一次 live · owner · 挡 04 验收 · 03 plan\n"
        r, c1 = self.reviewed(master=master)
        r.write(MASTER_REF, master.replace("重跑一次 live · owner · 挡 04 验收", "重跑一次 live · owner · 下个月"))
        r.commit("docs: 近期那条不挡了")
        res = r.run()
        self.assertEqual([], self.after_review_blocks(res), res.dump())
        self.assertEqual(0, res.code, res.dump())
        r.write(MASTER_REF, master.replace("一句话：示例", "一句话：改了定位"))
        r.commit("docs: 改定位")
        self.assertEqual(1, len(self.after_review_blocks(r.run())), r.run().dump())



# ---------------------------------------------------------------------------
# owner 回复怎么才算回了（O1 / R17、O2、O3、R19）
# 规则：回复这一行里要有「发现描述去掉标点后的前 8 个字」；「全部」要是回复对象本身
# ---------------------------------------------------------------------------

DESC_A = "越权读取用户目录里的原始文件"   # 去掉标点后的前 8 个字：越权读取用户目录
DESC_B = "命名混乱导致同名文件相互覆盖"   # 去掉标点后的前 8 个字：命名混乱导致同名
FINDINGS = ["- [blocker] %s · 证据：复现步骤 · 交 owner" % DESC_A, "- [blocker] %s · 证据：复现步骤 · 交 owner" % DESC_B]
PENDING_A = "- 交 owner 还没回（05）：[blocker] " + DESC_A
PENDING_B = "- 交 owner 还没回（05）：[blocker] " + DESC_B


class OwnerReplyMatching(PrCase):
    def pending(self, reply):
        """log.md 里一条评审记录（两个交 owner 的 blocker）加上 reply 之后，--status 还列着哪几条。"""
        r = self.make({S05: READY, P05: plan_text(), L05: review_text("0000000", FINDINGS) + reply})
        res = r.run("--status")
        self.assertEqual(0, res.code, res.dump())
        return [l.strip() for l in res.out.splitlines() if "交 owner 还没回" in l]

    def test_no_reply_leaves_both_listed(self):
        self.assertEqual([PENDING_A, PENDING_B], self.pending(""))

    def test_the_first_eight_characters_of_the_description_answer_it(self):
        # 不用写整段描述（O1 / R17）；标点和空格不算
        for reply in ("owner 回复：越权读取用户目录 · 「先合」\n", "owner 回复：越权读取、用户 目录\n", "- owner 回复：「越权读取用户目录」先合\n",
                      "owner 回复：越权读取用户目录里的原始文件 · 「放行」\n"):
            with self.subTest(reply=reply):
                self.setUp()
                self.assertEqual([PENDING_B], self.pending(reply))

    def test_fewer_characters_than_that_do_not_answer_it(self):
        # 只写了开头两个字、七个字，都不算回过（O2）
        for reply in ("owner 回复：越权 · 「先合」\n", "owner 回复：越权读取用户目 · 「先合」\n", "owner 回复：命名混乱导致同 · 「先合」\n"):
            with self.subTest(reply=reply):
                self.setUp()
                self.assertEqual([PENDING_A, PENDING_B], self.pending(reply))

    def test_the_words_in_the_quoted_part_do_not_count_as_the_reply(self):
        # 只看「 · 」之前的回复对象；描述只出现在「原话」里不算（O3，第三轮细化）
        reply = "owner 回复：好 · 「越权读取用户目录里的原始文件这条先合」\n"
        self.assertEqual([PENDING_A, PENDING_B], self.pending(reply))

    def test_one_reply_answers_only_the_finding_it_names(self):
        self.assertEqual([PENDING_A], self.pending("owner 回复：命名混乱导致同名文件 · 「改一下」\n"))
        self.assertEqual([], self.pending("owner 回复：越权读取用户目录 · 「先合」\nowner 回复：命名混乱导致同名 · 「改」\n"))

    def test_the_word_all_only_counts_when_it_is_what_the_reply_is_about(self):
        # 「全部」出现在原话里不算；要在回复对象的位置（R19）
        for reply in ("owner 回复：命名混乱导致同名文件 · 「全部改成英文」\n", "owner 回复：好 · 「全部放行」\n"):
            with self.subTest(reply=reply):
                self.setUp()
                want = [PENDING_A] if "命名" in reply else [PENDING_A, PENDING_B]
                self.assertEqual(want, self.pending(reply))

    def test_the_word_all_answers_every_finding_of_the_record(self):
        for reply in ("owner 回复：全部 · 「都放行」\n", "- owner 回复：「全部」\n", "owner 回复: 全部\n"):
            with self.subTest(reply=reply):
                self.setUp()
                self.assertEqual([], self.pending(reply))

    def test_the_word_all_has_to_be_the_whole_reply_target(self):
        # 回复对象去掉标点后要正好是「全部」；「全部放行」不算，免得描述以「全部」开头的发现被误当成全部回过
        for reply in ("- owner 回复：全部放行\n", "owner 回复：「全部」放行\n"):
            with self.subTest(reply=reply):
                self.setUp()
                self.assertEqual([PENDING_A, PENDING_B], self.pending(reply))

    def test_a_reply_written_before_the_record_does_not_count(self):
        reply_first = "owner 回复：全部 · 「上一轮的」\n\n"
        r = self.make({S05: READY, P05: plan_text(), L05: reply_first + review_text("0000000", FINDINGS)})
        out = r.run("--status").out
        self.assertEqual([PENDING_A, PENDING_B], [l.strip() for l in out.splitlines() if "交 owner 还没回" in l])


class OwnerReplyAndTheReviewCheck(PrCase):
    """同一条规则，从 review 检查这头看：回过的不再警，没回过的警一行。"""
    WARN = ("警 review docs/architecture/05-demo/log.md: [blocker]「%s」带着证据，处置是交 owner：结论照写，但不要开自动合并；"
            "把它写进 plan 的「需要你」，owner 回了（log.md 里加一行「owner 回复：…」）再合；现在 plan 的「需要你」是空的" % DESC_A)

    def reviewed(self, reply):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.feat(r, {L05: review_text(c1[:7], FINDINGS[:1])}, "docs: 评审记录")
        if reply:
            self.feat(r, {L05: review_text(c1[:7], FINDINGS[:1]) + reply}, "docs: owner 回复")
        return r.run()

    def test_eight_characters_answer_and_fewer_do_not(self):
        res = self.reviewed("owner 回复：越权读取用户目录 · 「先合」\n")
        self.assertEqual([], [l for l in res.lines_of("review") if "交 owner" in l], res.dump())
        self.assertEqual(0, res.code, res.dump())
        self.setUp()
        res = self.reviewed("owner 回复：越权 · 「先合」\n")
        self.assertEqual([self.WARN], [l for l in res.lines_of("review") if "交 owner" in l], res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_the_word_all_in_the_quote_does_not_answer(self):
        res = self.reviewed("owner 回复：好 · 「全部放行」\n")
        self.assertEqual([self.WARN], [l for l in res.lines_of("review") if "交 owner" in l], res.dump())

    def test_the_quoted_words_do_not_answer(self):
        res = self.reviewed("owner 回复：好 · 「越权读取用户目录里的原始文件这条先合」\n")
        self.assertEqual([self.WARN], [l for l in res.lines_of("review") if "交 owner" in l], res.dump())



if __name__ == "__main__":
    unittest.main()
