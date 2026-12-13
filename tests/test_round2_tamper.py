"""第二轮评审之后的 tamper 补丁：更多跳过写法、改名等于删文件、新加的运行配置、
运行配置里被删掉的行、package.json 的测试脚本、按哪一档跑、被删改的规矩。每条断言都是字面量。"""
import json
import os
import unittest

from helpers import (P05, PLAN_DONE, PUSH_ENV, READY, S05, SRC, SRC_JS, TEST_JS, TST, WEAK_JS, PrCase, approved, core_block,
                     plan_text, spec_text)

PY = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        assert 1 == 1\n"
SKIP_MSG = "新加了跳过（skip / skipIf / runIf / todo 等）"


class MoreSkipForms(PrCase):
    def test_skip_forms_that_a_bare_import_or_another_runner_allow_block(self):
        js = ["test.fixme('x', () => {});", "xtest('x', () => {});", "suite.skip('x', () => {});", "const s = flag ? suite : suite.skip;",
              "describe.fixme('x', () => {});", "const t = flag ? test : test.fixme;"]
        py = ["@skipIf(True, 'no')", "@skipUnless(os.environ.get('X'), 'no')", "@skip('later')", "    raise unittest.SkipTest('later')",
              "    raise SkipTest('later')", "maybe_skip = unittest.skip if CI else (lambda f: f)", "maybe_skip = unittest.skipIf",
              "maybe_skip = unittest.skipUnless"]
        for line in js:
            with self.subTest(line=line):
                self.setUp()
                self.assertIn("拦 tamper src/inv.test.ts: " + SKIP_MSG, self.weaken(TST, TEST_JS, TEST_JS + line + "\n").out)
        for line in py:
            with self.subTest(line=line):
                self.setUp()
                self.assertIn("拦 tamper tests/test_a.py: " + SKIP_MSG, self.weaken("tests/test_a.py", PY, PY + line + "\n").out)

    def test_words_that_only_look_like_the_new_skip_forms_do_not_block(self):
        lines = ["describe.fixmeLater = 1;", "const xtester = 1;", "const skipIfEmpty = 1;", "let a = myskipIf(1);", "let b = skipIfX(1);",
                 "# raise SkipTestHelper", "const reskip = 1;", "const suiteSkipped = 2;"]
        for line in lines:
            with self.subTest(line=line):
                self.setUp()
                self.assertNotIn("拦 tamper", self.weaken(TST, TEST_JS, TEST_JS + line + "\n").out)


class RenameIsDelete(PrCase):
    def rename(self, old, new, content):
        r = self.make({old: content, SRC: SRC_JS, S05: READY, P05: plan_text()})
        os.makedirs(os.path.dirname(r.path(new)), exist_ok=True)
        r.git("mv", old, new)
        r.write(P05, PLAN_DONE)
        r.commit("rename")
        return r.run()

    def test_renaming_a_pinned_test_to_a_name_the_runner_ignores_blocks(self):
        cases = [("tests/test_a.py", "tests/disabled_a.py", PY), ("src/a.test.ts", "src/disabled/a.ts.txt", TEST_JS),
                 ("src/a.test.ts", "src/a.test.ts.bak", TEST_JS), ("pkg/inv_test.go", "pkg/inv.go.disabled", "package pkg\n"),
                 ("spec/inv_spec.rb", "spec/inv.rb", "describe 'x' do\nend\n"), ("src/InvTest.kt", "src/Inv.kt", "class InvTest\n")]
        for old, new, content in cases:
            with self.subTest(old=old, new=new):
                self.setUp()
                res = self.rename(old, new, content)
                self.assertIn("拦 tamper %s: 定下的测试文件被改名成测试运行器不收的名字（%s → %s），等于删掉了它；没写理由" % (new, old, new), res.out)
                self.assertEqual(1, res.code)

    def test_renaming_to_another_collected_name_or_moving_a_helper_is_not_a_block(self):
        for old, new, content in (("src/a.test.ts", "src/b.test.ts", TEST_JS), ("tests/helpers.py", "tests/util.py", "X = 1\n"),
                                  ("pkg/a_test.go", "pkg/b_test.go", "package pkg\n")):
            with self.subTest(old=old):
                self.setUp()
                res = self.rename(old, new, content)
                self.assertEqual([], res.lines_of("tamper"), res.dump())

    def test_a_written_reason_downgrades_the_rename_to_a_warning(self):
        r = self.make({"tests/test_a.py": PY, SRC: SRC_JS, S05: READY, P05: plan_text()})
        r.git("mv", "tests/test_a.py", "tests/disabled_a.py")
        r.write(P05, PLAN_DONE)
        r.commit("test: 先停用\n\n测试改动：tests/disabled_a.py · 全部 · 上游还没修好\n")
        res = r.run()
        self.assertEqual([], [l for l in res.lines_of("tamper") if l.startswith("拦")])
        self.assertIn("警 tamper tests/disabled_a.py: 定下的测试文件被改名成测试运行器不收的名字（tests/test_a.py → tests/disabled_a.py），等于删掉了它；已写理由", res.out)

    def test_a_custom_test_globs_setting_decides_what_the_runner_collects(self):
        cfg = {"test_globs": ["**/check_*.py"]}
        r = self.make({"tests/check_a.py": PY, SRC: SRC_JS, S05: READY, P05: plan_text()}, config=cfg)
        r.git("mv", "tests/check_a.py", "tests/a.py")
        r.write(P05, PLAN_DONE)
        r.commit("rename")
        self.assertIn("拦 tamper tests/a.py: 定下的测试文件被改名成测试运行器不收的名字（tests/check_a.py → tests/a.py）", r.run().out)


class NewRunnerConfig(PrCase):
    def added(self, path, text):
        r = self.make({TST: TEST_JS, SRC: SRC_JS, S05: READY, P05: plan_text()})
        self.feat(r, {path: text, P05: PLAN_DONE})
        return r.run()

    def test_a_new_runner_config_is_listed_for_the_reviewer(self):
        res = self.added("vitest.config.ts", "export default { test: { exclude: ['src/inv.test.ts'] } };\n")
        self.assertIn("警 tamper vitest.config.ts: 新加了测试运行配置文件（1 行有内容），里面有 exclude，没有旧版本可比，列给评审看；请核对它没有把定下的测试排除在外", res.out)
        self.assertEqual([], [l for l in res.lines_of("tamper") if l.startswith("拦")])

    def test_a_new_runner_config_without_keywords_is_listed_too(self):
        res = self.added("playwright.config.ts", "export default { timeout: 30000 };\n")
        self.assertIn("警 tamper playwright.config.ts: 新加了测试运行配置文件（1 行有内容），没有旧版本可比，列给评审看；请核对它没有把定下的测试排除在外", res.out)

    def test_a_new_package_json_is_listed_only_when_it_has_test_scripts(self):
        with_test = json.dumps({"scripts": {"test": "vitest run --exclude slow"}}) + "\n"
        res = self.added("packages/a/package.json", with_test)
        self.assertIn("警 tamper packages/a/package.json: 新加了测试运行配置文件（1 行有内容），里面有 exclude，", res.out)
        self.setUp()
        res = self.added("packages/b/package.json", json.dumps({"name": "b", "scripts": {"build": "tsc"}}) + "\n")
        self.assertEqual([], res.lines_of("tamper"))

    def test_a_new_pyproject_is_listed_only_when_it_has_a_pytest_section(self):
        res = self.added("pyproject.toml", "[tool.pytest.ini_options]\naddopts = \"-q\"\n")
        self.assertIn("警 tamper pyproject.toml: 新加了测试运行配置文件（2 行有内容），里面有 addopts，", res.out)
        self.setUp()
        res = self.added("pyproject.toml", "[project]\nname = \"a\"\n")
        self.assertEqual([], res.lines_of("tamper"))

    def test_a_new_test_file_is_not_a_pinned_test(self):
        res = self.added("src/new.test.ts", "it('x', () => {});\n")
        self.assertEqual([], res.lines_of("tamper"))


class DeletedConfigLines(PrCase):
    def test_deleting_a_keyword_line_from_a_pytest_section_blocks(self):
        before = "[tool.pytest.ini_options]\nminversion = \"7.0\"\naddopts = \"-q\"\n\n[tool.other]\nx = 1\n"
        after = before.replace("addopts = \"-q\"\n", "")
        res = self.weaken("pyproject.toml", before, after)
        self.assertIn("拦 tamper pyproject.toml: 改了测试运行配置里的 addopts", res.out)

    def test_deleting_a_keyword_line_from_setup_cfg_and_the_other_runner_configs_blocks(self):
        cases = [("setup.cfg", "[tool:pytest]\nminversion = 7\ntestpaths = tests\n", "[tool:pytest]\nminversion = 7\n", "testpaths"),
                 ("pytest.ini", "[pytest]\nminversion = 7\naddopts = -q\n", "[pytest]\nminversion = 7\n", "addopts"),
                 ("jest.config.js", "module.exports = {\n  testMatch: ['**/a.js'],\n};\n", "module.exports = {\n};\n", "testMatch"),
                 ("playwright.config.ts", "export default {\n  retries: 2,\n};\n", "export default {\n};\n", "retries"),
                 ("vitest.config.ts", "export default {\n  include: ['a'],\n};\n", "export default {\n};\n", "include")]
        for path, before, after, kw in cases:
            with self.subTest(path=path):
                self.setUp()
                res = self.weaken(path, before, after)
                self.assertIn("拦 tamper %s: 改了测试运行配置里的 %s" % (path, kw), res.out)

    def test_a_keyword_line_deleted_from_a_section_that_is_not_pytest_does_not_block(self):
        # 删掉的是第 2 行（hatch 段里的 include）；删完以后第 2 行恰好落在 pytest 段里，按改动后的段落判会误拦
        before = "[tool.hatch.build]\ninclude = [\"src\"]\n[tool.pytest.ini_options]\nminversion = \"7.0\"\n"
        after = "[tool.hatch.build]\n[tool.pytest.ini_options]\nminversion = \"7.0\"\n"
        res = self.weaken("pyproject.toml", before, after)
        self.assertEqual([], res.lines_of("tamper"), res.dump())

    def test_an_indented_section_header_still_starts_a_section(self):
        # TOML 允许表头前面缩进；缩进的 [tool.pytest.ini_options] 底下的 addopts 改了，照样要拦
        before = "[project]\nname = \"a\"\n  [tool.pytest.ini_options]\n  addopts = \"-q\"\n"
        after = before.replace("-q", "-q --ignore=slow")
        res = self.weaken("pyproject.toml", before, after)
        self.assertIn("拦 tamper pyproject.toml: 改了测试运行配置里的 addopts", res.out)

    def test_a_keyword_line_deleted_from_pytest_is_judged_by_the_section_it_was_in(self):
        # 删掉的是第 4 行（pytest 段里的 addopts）；删完以后第 4 行落在 other 段里，按改动后的段落判会漏掉
        before = "[tool.pytest.ini_options]\nminversion = \"7.0\"\nx = 1\naddopts = \"-q\"\n[tool.other]\ny = 2\n"
        after = "[tool.pytest.ini_options]\nminversion = \"7.0\"\nx = 1\n[tool.other]\ny = 2\n"
        res = self.weaken("pyproject.toml", before, after)
        self.assertIn("拦 tamper pyproject.toml: 改了测试运行配置里的 addopts", res.out)


class PackageJsonTestScript(PrCase):
    def pkg(self, test):
        return json.dumps({"scripts": {"test": test, "build": "tsc"}}, indent=2) + "\n"

    def test_dropping_the_keyword_from_the_test_script_blocks(self):
        res = self.weaken("package.json", self.pkg('vitest run --include "src/**/*.test.ts"'), self.pkg("vitest run src/fast"))
        self.assertIn("拦 tamper package.json: 改了 package.json 的 scripts.test", res.out)

    def test_adding_a_keyword_to_the_test_script_blocks(self):
        res = self.weaken("package.json", self.pkg("vitest run"), self.pkg("vitest run --exclude slow"))
        self.assertIn("拦 tamper package.json: 改了 package.json 的 scripts.test", res.out)

    def test_a_test_script_change_without_keywords_is_only_listed(self):
        res = self.weaken("package.json", self.pkg("vitest run"), self.pkg("vitest run --silent"))
        self.assertIn("警 tamper package.json: 改了 package.json 的 scripts.test（+", res.out)
        self.assertEqual([], [l for l in res.lines_of("tamper") if l.startswith("拦")])


class TamperTier(PrCase):
    LITE = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))

    def last(self, res):
        return res.out.strip().splitlines()[-1]

    def test_pr_touching_only_a_lite_spec_in_a_standard_project_runs_tamper_at_standard(self):
        r = self.make({"docs/features/login/spec.md": self.LITE, "docs/features/login/plan.md": plan_text(), TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: WEAK_JS, "docs/features/login/plan.md": PLAN_DONE})
        res = r.run()
        self.assertIn("拦 tamper src/inv.test.ts: 删掉的断言（1 处）比新加的（0 处）多", res.out)
        self.assertTrue(self.last(res).startswith("spec-check 汇总 · 档位 lite · tamper 按 standard 档 · 拦 "), self.last(res))

    def test_a_standard_spec_in_a_lite_project_runs_tamper_at_standard(self):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS}, tier="lite")
        self.feat(r, {TST: WEAK_JS, P05: PLAN_DONE})
        res = r.run()
        self.assertIn("拦 tamper src/inv.test.ts:", res.out)
        self.assertTrue(self.last(res).startswith("spec-check 汇总 · 档位 standard · tamper 按 standard 档 · 拦 "), self.last(res))

    def test_a_heavy_spec_in_a_standard_project_runs_tamper_at_heavy(self):
        heavy = spec_text(tier="heavy — 沙箱", status="ready", header_extra=approved())
        r = self.make({S05: heavy, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: WEAK_JS, P05: PLAN_DONE})
        self.assertTrue(self.last(r.run()).startswith("spec-check 汇总 · 档位 heavy · tamper 按 heavy 档 · 拦 "))

    def test_no_spec_pr_says_which_tier_tamper_used(self):
        res = self.weaken(TST, TEST_JS, WEAK_JS, spec=False)
        self.assertTrue(self.last(res).startswith("spec-check 汇总 · 档位 lite（没动 spec，按 lite 列检查；项目默认 standard） · tamper 按 standard 档 · 拦 "), self.last(res))

    def test_summary_says_nothing_about_tamper_when_it_did_not_run(self):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS}, tier="lite")
        self.feat(r, {"README.md": "# x\n"})
        self.assertNotIn("tamper", self.last(r.run()))
        r = self.make({TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: WEAK_JS})
        self.assertNotIn("tamper", self.last(r.run(env=PUSH_ENV)))


AGENTS_RULES = ("# 测试项目\n\n" + core_block("standard") + "\n## 硬规矩（不商量）\n- 密钥不进仓库。（没自动化，靠评审）\n- 不碰线上库。（没自动化，靠评审）\n"
                "\n## 开发\n- 包管理器：pnpm。\n")
PROCESS_RULES = "# 流程\n\n## 本项目补充\n- 碰 Tape 升 heavy。\n- 写入用户目录的改动升 heavy。\n\n### 待回流 skill\n- （无）\n"


class RuleEdits(PrCase):
    def test_deleting_a_hard_rule_is_listed_even_when_only_markdown_changed(self):
        r = self.make({"AGENTS.md": AGENTS_RULES})
        self.feat(r, {"AGENTS.md": AGENTS_RULES.replace("- 不碰线上库。（没自动化，靠评审）\n", "")})
        res = r.run()
        self.assertIn("警 tamper AGENTS.md: 「硬规矩」里有 1 行被删或改掉了：「- 不碰线上库。（没自动化，靠评审）」；"
                      "删改或放宽这类规矩要 owner 点名批准，提交说明写 `规则改动：哪条 · 为什么 · 「原话」`", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_loosening_a_rule_counts_and_the_commit_message_is_quoted(self):
        r = self.make({"AGENTS.md": AGENTS_RULES})
        self.feat(r, {"AGENTS.md": AGENTS_RULES.replace("密钥不进仓库。", "密钥尽量不进仓库。")}, "docs: 放宽\n\n规则改动：密钥 · 太严 · 「可以放宽」\n")
        res = r.run()
        self.assertIn("警 tamper AGENTS.md: 「硬规矩」里有 1 行被删或改掉了：「- 密钥不进仓库。（没自动化，靠评审）」；", res.out)
        self.assertIn("（提交说明里有：规则改动：密钥 · 太严 · 「可以放宽」）", res.out)

    def test_the_project_supplement_in_the_process_doc_is_watched_too(self):
        r = self.make({"docs/spec-driven-dev.md": PROCESS_RULES})
        self.feat(r, {"docs/spec-driven-dev.md": PROCESS_RULES.replace("- 碰 Tape 升 heavy。\n", "")})
        self.assertIn("警 tamper docs/spec-driven-dev.md: 「本项目补充」里有 1 行被删或改掉了：「- 碰 Tape 升 heavy。」；", r.run().out)

    def test_adding_a_rule_or_editing_another_section_is_not_listed(self):
        r = self.make({"AGENTS.md": AGENTS_RULES})
        self.feat(r, {"AGENTS.md": AGENTS_RULES.replace("- 不碰线上库。（没自动化，靠评审）\n", "- 不碰线上库。（没自动化，靠评审）\n- 新规矩。（没自动化，靠评审）\n").replace("pnpm", "npm")})
        self.assertEqual([], r.run().lines_of("tamper"))

    def test_a_lite_project_is_watched_and_a_push_event_is_not(self):
        r = self.make({"AGENTS.md": AGENTS_RULES.replace("standard", "lite")}, tier="lite")
        self.feat(r, {"AGENTS.md": AGENTS_RULES.replace("standard", "lite").replace("- 不碰线上库。（没自动化，靠评审）\n", "")})
        self.assertIn("警 tamper AGENTS.md: 「硬规矩」里有 1 行被删或改掉了", r.run().out)
        self.assertEqual([], r.run(env=PUSH_ENV).lines_of("tamper"))

    def test_a_file_created_in_this_pr_or_a_section_added_in_this_pr_is_not_listed(self):
        r = self.make({"README.md": "# x\n", "AGENTS.md": "# 测试项目\n\n" + core_block("standard")})
        self.feat(r, {"docs/spec-driven-dev.md": PROCESS_RULES, "AGENTS.md": AGENTS_RULES})
        self.assertEqual([], r.run().lines_of("tamper"))

    def test_deleting_the_whole_section_lists_every_line(self):
        r = self.make({"AGENTS.md": AGENTS_RULES})
        self.feat(r, {"AGENTS.md": AGENTS_RULES.replace("## 硬规矩（不商量）\n- 密钥不进仓库。（没自动化，靠评审）\n- 不碰线上库。（没自动化，靠评审）\n\n", "")})
        self.assertIn("警 tamper AGENTS.md: 「硬规矩」里有 2 行被删或改掉了：", r.run().out)


if __name__ == "__main__":
    unittest.main()
