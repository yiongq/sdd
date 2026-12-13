"""突变评审发现的测试缺口（heavy 才跑的模式）：RB1–RB5、MU1–MU2。

用 test_heavy.py 里的玩具运行器：除了 unittest，它还能读 tests/*.test.js 里的 it('用例名', '结果')，
所以能造出 JS 风格的用例名，和「用例级」的导入失败（不是整个文件加载失败）。"""
import json
import sys
import unittest

from test_heavy import BUGGY_APP, CHECK, FIXED_APP, GREEN_TEST, POLICY, RUNNER, mutant, repro_test

from helpers import RepoCase, approved, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
L05 = "docs/architecture/05-demo/log.md"
HEAVY = spec_text(tier="heavy — 沙箱", status="ready", header_extra=approved())
DONE = plan_text(["- [x] 1. a"])


def js(*cases):
    return "\n".join("it('%s', '%s')" % c for c in cases) + "\n"


class RedGaps(RepoCase):
    def start(self, with_report=True):
        gates = {"install": "true", "test": "%s runner.py" % sys.executable}
        cfg = {"gates": gates}
        if with_report:
            cfg["test_reports"] = {"test": "reports/unit.json"}
        self.repo = self.new_repo(config=cfg)
        files = {S05: HEAVY, P05: plan_text(), "app.py": BUGGY_APP, "runner.py": RUNNER, "tests/__init__.py": "",
                 "tests/test_basic.py": GREEN_TEST}
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.write(".gitignore", ".sdd/local/\nreports/\n__pycache__/\n")
        self.repo.commit("base")
        self.repo.branch("feat")

    def feat(self, files):
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("work")

    # -- RB1：JS 风格的 it('复现 …') ----------------------------------------------------
    def test_js_repro_case_that_is_green_on_old_code_warns(self):  # RB1
        self.start()
        self.feat({"tests/new.test.js": js(("复现 加法算错", "pass")), P05: DONE})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("警 red-on-base tests/new.test.js: 「复现 加法算错」在旧代码上是绿的，说明它没有复现目标分支上的 bug", res.out)

    def test_js_repro_case_that_fails_by_assertion_on_old_code_is_fine(self):  # RB1 对照
        self.start()
        self.feat({"tests/new.test.js": js(("复现 加法算错", "fail")), P05: DONE})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("新测试文件 1 个 · 旧代码上断言失败的用例 1 条 · 拦 0 条 · 警 0 条", res.out)

    # -- RB2：用例级的导入失败不是「红」 ------------------------------------------------
    def test_case_level_import_failures_do_not_count_as_red_for_a_repro_test(self):  # RB2
        for outcome in ("importfail", "nofunc"):
            with self.subTest(outcome=outcome):
                self.start()
                self.feat({"tests/new.test.js": js(("复现 加法算错", outcome)), P05: DONE})
                res = self.repo.run("--red-on-base")
                self.assertEqual(0, res.code, res.dump())
                self.assertIn("警 red-on-base tests/new.test.js: 「复现 加法算错」在旧代码上不是断言失败的红（导入失败、被跳过或没跑出结果）", res.out)

    def test_all_case_level_import_failures_only_warn_for_ordinary_new_tests(self):  # RB2
        self.start()
        self.feat({"tests/new.test.js": js(("加法 A", "nofunc"), ("加法 B", "importfail")), P05: DONE})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("警 red-on-base tests/new.test.js: 新测试在旧代码上全是导入失败（新功能的测试多半如此），不算断言失败的红", res.out)
        self.assertIn("旧代码上断言失败的用例 0 条", res.out)

    def test_one_assertion_failure_among_import_failures_counts_as_red(self):  # RB2 对照
        self.start()
        self.feat({"tests/new.test.js": js(("加法 A", "nofunc"), ("加法 B", "fail")), P05: DONE})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("旧代码上断言失败的用例 1 条 · 拦 0 条 · 警 0 条", res.out)

    # -- RB3：没配报告时按输出判断 -------------------------------------------------------
    def test_without_a_report_an_assertion_failure_in_the_output_counts_as_red(self):  # RB3
        self.start(with_report=False)
        self.feat({"tests/test_new.py": repro_test(name="test_add_works"), "app.py": FIXED_APP, P05: DONE})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertNotIn("red-on-base", res.out.replace("--red-on-base", ""))
        self.assertIn("旧代码上断言失败的用例 1 条 · 拦 0 条 · 警 0 条", res.out)

    def test_without_a_report_an_import_error_in_the_output_is_not_red(self):  # RB3
        self.start(with_report=False)
        self.feat({"tests/test_new.py": "import unittest\nimport newmod\n\n\nclass N(unittest.TestCase):\n    def test_x(self):\n        self.assertEqual(newmod.x, 1)\n",
                   "newmod.py": "x = 1\n", P05: DONE})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("警 red-on-base tests/test_new.py: 新测试在旧代码上全是导入失败", res.out)

    # -- RB4：被跳过不算红 ---------------------------------------------------------------
    def test_a_skipped_repro_case_is_not_red(self):  # RB4
        self.start()
        self.feat({"tests/new.test.js": js(("复现 加法算错", "skip")), P05: DONE})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("警 red-on-base tests/new.test.js: 「复现 加法算错」在旧代码上不是断言失败的红", res.out)

    # -- RB5：改过的测试文件也要拷进去 -----------------------------------------------------
    def test_a_modified_existing_test_file_is_copied_into_the_old_code_worktree(self):  # RB5
        self.start()
        modified = GREEN_TEST + "\n    def test_复现_加法算错(self):\n        self.assertEqual(app.add(2, 3), 5)\n"
        self.feat({"tests/test_basic.py": modified, "app.py": FIXED_APP, P05: DONE})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("新测试文件 1 个 · 旧代码上断言失败的用例 1 条 · 拦 0 条 · 警 0 条", res.out)
        self.assertNotIn("没有新增或改动的测试", res.out)


class MutantGaps(RepoCase):
    HEAVY = HEAVY
    KILL = mutant("M1", "    if host.startswith('10.'):", "    if False:")

    def prepare(self, log, policy=POLICY):
        gates = {"install": "true", "test": "%s check.py" % sys.executable}
        self.repo = self.new_repo(config={"gates": gates})
        for p, t in {S05: self.HEAVY, P05: plan_text(), "src/policy.py": policy, "check.py": CHECK, L05: log}.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write(P05, DONE)
        self.repo.write("src/extra.py", "# 这个 PR 也改了代码\n")
        self.repo.commit("work")

    def test_a_multi_line_snippet_matches_a_crlf_file(self):  # MU1
        original = "    if host.startswith('10.'):\n        return True"
        replacement = "    if False:\n        return True"
        self.prepare(mutant("M1", original, replacement), policy=POLICY.replace("\n", "\r\n"))
        with open(self.repo.path("src/policy.py"), "rb") as f:
            self.assertIn(b"\r\n", f.read(), "场景要求文件真的是 CRLF")
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("共 1 个 · 变红（杀死）1 · 存活 0 · 过期或不合格 0 · 拦 0 条", res.out)

    def test_a_mutant_example_inside_a_code_fence_is_not_registered(self):  # MU2
        example = ("## 格式说明\n\n````\n" + mutant("M9", "    return 'nope'", "    return 'never'", path="src/none.py") + "````\n\n")
        self.prepare("## 评审 · 2026-10-21 · 审过 abc1234\n" + example + self.KILL)
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("共 1 个 · 变红（杀死）1 · 存活 0 · 过期或不合格 0 · 拦 0 条", res.out)
        self.assertNotIn("M9", res.out)

    def test_the_same_block_outside_a_fence_is_registered(self):  # MU2 对照
        self.prepare(mutant("M9", "    return 'nope'", "    return 'never'", path="src/none.py"))
        res = self.repo.run("--mutants")
        self.assertEqual(1, res.code, res.dump())
        self.assertIn("突变 M9 过期：文件 src/none.py 不存在", res.out)


if __name__ == "__main__":
    unittest.main()
