"""评审（不通过）之后的行为修正，A1–A8。每条都是修之前红、修之后绿的字面量断言。

A1 trace 只认用例名  A2 改成 implemented 时要有通过的用例  A3 tamper 的跳过信号  A4 运行配置的改动至少列出来
A5 没动 spec 的 PR 也跑 tamper  A6 push 事件只跑仓库现状类检查  A7 [blocker] 不能「不修」  A8 .cc:120"""
import json
import os
import unittest

from helpers import (L05, P05, S05, SRC, SRC_JS, TEST_JS, TST, RepoCase, approved, implemented_header, load_module,
                     plan_text, spec_text, vitest_report)

PLAN_DONE = plan_text(["- [x] 1. 做完", "- [ ] 2. owner 验收 → 改 Status"])
READY = spec_text(status="ready", header_extra=approved())
IMPL = spec_text(status="implemented", header_extra=implemented_header())
PR_ENV = {"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main", "GITHUB_EVENT_NAME": "pull_request"}
PUSH_ENV = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "push"}


class Base(RepoCase):
    def make(self, files, config=None, tier="standard"):
        r = self.new_repo(tier=tier, config=config)
        for p, t in files.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        return r

    def feat(self, r, files, msg="work"):
        for p, t in files.items():
            r.write(p, t)
        return r.commit(msg)

    def to_implemented(self, source, report=None, config=None, env=None, spec=READY):
        """ready → implemented 的那一次改动。report: vitest_report 文本；config 默认配上 reports/vitest.json。"""
        files = {S05: spec, P05: plan_text(), TST: source}
        if report is not None:
            files["reports/vitest.json"] = report
        if config is None and report is not None:
            config = {"test_reports": {"test": "reports/vitest.json"}}
        r = self.make(files, config=config)
        self.feat(r, {S05: IMPL, P05: PLAN_DONE}, "docs: implemented")
        return r.run(env=env)


# ------------------------------------------------------------------ A1
class TraceNamesOnly(Base):
    def test_title_extraction_literals(self):
        t = load_module().test_titles
        js = ("import { it, test, describe } from 'vitest';\n"
              "// it('05 验收 1: 行注释里的不算', () => {});\n"
              "/* describe('05 验收 2', () => { it('05 验收 3: 块注释里的不算', () => {}); }); */\n"
              "const note = \"05 验收 4: 普通字符串不算\";\n"
              "describe('05 验收 5、6', () => {\n"
              "  it('05 验收 5: 真用例', () => {});\n"
              "  test(\"05 验收 6: 双引号\", () => {});\n"
              "  it.each([[1, 2]])('05 验收 7: %s', (a) => {});\n"
              "  it.skip(`05 验收 8: 反引号`, () => {});\n"
              "  it('网址 http://x.test/a 不会把后面的标题吃掉', () => {});\n"
              "});\n")
        self.assertEqual(["05 验收 5、6", "05 验收 5: 真用例", "05 验收 6: 双引号", "05 验收 7: %s", "05 验收 8: 反引号",
                          "网址 http://x.test/a 不会把后面的标题吃掉"], t("src/a.test.ts", js))
        py = ("# def test_05_验收_1():\n"
              "def helper_05_验收_2():\n    pass\n\n"
              "class TestInvoice:\n"
              "    def test_05_验收_3(self):\n        pass\n\n"
              "async def test_05_验收_4():\n    pass\n")
        self.assertEqual(["test_05_验收_3", "test_05_验收_4", "TestInvoice"], t("tests/test_a.py", py))

    def test_comment_does_not_name_an_acceptance(self):
        src = TEST_JS.replace("it('05 验收 2: 按月分表', () => {\n  expect(split(1)).toBe(2);\n});\n",
                              "// 05 验收 2：还没写，先占个位\n")
        res = self.to_implemented(src)
        self.assertIn("拦 trace docs/architecture/05-demo/spec.md: 05 验收 2 没有用例点名，也没标（人工）/（live）；改成 implemented 前必须补上", res.out)
        self.assertEqual(1, res.code)

    def test_commented_out_test_block_comment_and_plain_string_do_not_count(self):
        for junk in ("// it('05 验收 2: 注释掉的用例', () => {});\n", "/* it('05 验收 2: 块注释', () => {}); */\n",
                     "const label = '05 验收 2: 只是个字符串';\n", "console.log('05 验收 2');\n"):
            with self.subTest(junk=junk):
                self.setUp()
                src = TEST_JS.replace("it('05 验收 2: 按月分表', () => {\n  expect(split(1)).toBe(2);\n});\n", junk)
                self.assertIn("05 验收 2 没有用例点名", self.to_implemented(src).out)

    def test_every_real_title_form_counts(self):
        body = "\n## 验收标准\n" + "".join("%d. 条目 %d\n" % (i, i) for i in range(1, 7))
        spec = spec_text(status="ready", header_extra=approved(), body=body)
        impl = spec_text(status="implemented", header_extra=implemented_header(), body=body)
        src = ("describe('05 验收 1、2', () => {\n"
               "  it('不看名字也行', () => { expect(1).toBe(1); });\n"
               "});\n"
               "test(\"05 验收 3: 双引号\", () => { expect(1).toBe(1); });\n"
               "it.skip(`05 验收 4: 反引号`, () => { expect(1).toBe(1); });\n"
               "it.each([[1]])('05 验收 5: %s', () => { expect(1).toBe(1); });\n")
        py = "def test_05_验收_6():\n    assert 1 == 1\n"
        r = self.make({S05: spec, P05: plan_text(), TST: src, "tests/test_six.py": py})
        self.feat(r, {S05: impl, P05: PLAN_DONE})
        res = r.run()
        self.assertEqual([], [l for l in res.blocks() if " trace " in l], res.dump())

    def test_production_code_cannot_name_an_acceptance(self):
        src = TEST_JS.replace("it('05 验收 2: 按月分表', () => {\n  expect(split(1)).toBe(2);\n});\n", "")
        r = self.make({S05: READY, P05: plan_text(), TST: src, SRC: SRC_JS})
        self.feat(r, {SRC: SRC_JS + "export const registry = { cases: [it('05 验收 2: 生产代码里的字符串', () => {})] };\n",
                      "src/helpers.py": "def test_05_验收_2():\n    pass\n"})
        self.feat(r, {S05: IMPL, P05: PLAN_DONE})
        self.assertIn("05 验收 2 没有用例点名", r.run().out)

    def test_staged_comment_naming_a_missing_number_is_not_a_block_but_a_title_is(self):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS})
        r.write(TST, TEST_JS + "// 05 验收 9: 只是注释\n")
        r.stage(TST)
        self.assertNotIn("拦 trace", r.run("--staged").out)
        r.write(TST, TEST_JS + "it('05 验收 9: 真用例', () => { expect(1).toBe(1); });\n")
        r.stage(TST)
        self.assertIn("拦 trace src/inv.test.ts: 用例点名了 05 验收 9", r.run("--staged").out)

    def test_review_pack_only_adds_tests_whose_titles_name_the_acceptance(self):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS,
                       "src/mentions.test.ts": "// 05 验收 2 在注释里提到\nit('别的', () => { expect(1).toBe(1); });\n"})
        self.feat(r, {SRC: SRC_JS, P05: PLAN_DONE})
        res = r.run("--review-pack")
        pack = r.read(res.out.strip().splitlines()[-1])
        self.assertIn("### src/inv.test.ts", pack)
        self.assertNotIn("### src/mentions.test.ts", pack)


# ------------------------------------------------------------------ A2
class TraceAtTransition(Base):
    BOTH_PASSED = [("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "passed")]
    NOPASS_MSG = "05 验收 2 有用例点名，但测试报告里没有一条通过的用例（没跑、没出现在报告里或失败了）；改成 implemented 前，每条验收都要有通过的用例"

    def test_named_in_source_but_absent_from_report_blocks(self):
        res = self.to_implemented(TEST_JS, report=vitest_report([("05 验收 1: 重复发票只算一次", "passed")]))
        self.assertIn("拦 trace docs/architecture/05-demo/spec.md: " + self.NOPASS_MSG, res.out)
        self.assertEqual(1, res.code)

    def test_named_only_by_a_failed_case_blocks(self):
        res = self.to_implemented(TEST_JS, report=vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "failed")]))
        self.assertIn(self.NOPASS_MSG, res.out)
        self.assertEqual(1, res.code)

    def test_failed_plus_skipped_with_none_passed_blocks(self):
        report = vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表 (A)", "failed"), ("05 验收 2: 按月分表 (B)", "skipped")])
        res = self.to_implemented(TEST_JS, report=report)
        self.assertIn("05 验收 2 点名的用例没有一条通过，都被跳过了：05 验收 2: 按月分表 (B)", res.out)
        self.assertEqual(1, res.code)

    def test_all_pass_is_clean(self):
        res = self.to_implemented(TEST_JS, report=vitest_report(self.BOTH_PASSED))
        self.assertEqual([], [l for l in res.blocks() if " trace " in l], res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_tagged_acceptances_need_no_passing_case(self):
        # 验收 3 标了（人工），报告里没有它，也不要求
        res = self.to_implemented(TEST_JS, report=vitest_report(self.BOTH_PASSED))
        self.assertNotIn("验收 3", res.out)

    def test_mixed_passed_and_skipped_is_a_warning_even_at_the_transition(self):
        report = vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表 (A)", "passed"), ("05 验收 2: 按月分表 (B)", "skipped")])
        res = self.to_implemented(TEST_JS, report=report)
        self.assertIn("警 trace", res.out)
        self.assertIn("05 验收 2 有 1 条点名的用例被跳过（另有 1 条通过了）：05 验收 2: 按月分表 (B)", res.out)
        self.assertEqual([], [l for l in res.blocks() if " trace " in l], res.dump())

    def test_configured_but_missing_report_blocks_at_the_transition(self):
        res = self.to_implemented(TEST_JS, config={"test_reports": {"test": "reports/none.json"}})
        self.assertIn("警 trace reports/none.json: 配置的测试报告在 reports/none.json 找不到", res.out)
        self.assertIn("05 验收 1、2 有用例点名，但测试报告里没有一条通过的用例", res.out)
        self.assertEqual(1, res.code)

    def test_without_a_configured_report_the_source_names_are_enough_and_only_warn(self):
        res = self.to_implemented(TEST_JS)
        self.assertEqual([], [l for l in res.blocks() if " trace " in l], res.dump())
        self.assertIn("警 trace .sdd/config.json: 没配 test_reports", res.out)

    def test_outside_the_transition_absent_from_report_stays_a_warning(self):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, "reports/vitest.json": vitest_report([("05 验收 1: 重复发票只算一次", "passed")])},
                      config={"test_reports": {"test": "reports/vitest.json"}})
        self.feat(r, {P05: PLAN_DONE})
        res = r.run()
        self.assertIn("警 trace src/inv.test.ts: 05 验收 2 有用例点名，但测试报告里找不到它（没跑？）", res.out)
        self.assertEqual([], res.blocks(), res.dump())

    def test_outside_the_transition_failed_only_is_left_to_the_test_job(self):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS,
                       "reports/vitest.json": vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "failed")])},
                      config={"test_reports": {"test": "reports/vitest.json"}})
        self.feat(r, {P05: PLAN_DONE})
        self.assertEqual([], r.run().blocks())


# ------------------------------------------------------------------ A3 / A4 / A5
class TamperBase(Base):
    def weaken(self, path, before, after, files=None, config=None, env=None, spec=True, tier="standard"):
        base = {path: before, SRC: SRC_JS}
        if spec:
            base.update({S05: READY, P05: plan_text()})
        base.update(files or {})
        r = self.make(base, config=config, tier=tier)
        change = {path: after}
        if spec:
            change[P05] = PLAN_DONE
        self.feat(r, change)
        return r.run(env=env)


class TamperSkipSignals(TamperBase):
    JS = TEST_JS
    PY = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        assert 1 == 1\n"

    def test_skip_signal_forms_block(self):
        js = ["const d = process.env.RUN_ALL ? describe : describe.skip;", "const t = flag ? it : it.skip;", "const t = flag ? test : test.skip;",
              "describe.runIf(process.env.CI)('x', () => {});", "it.skipIf(!process.env.KEY)('x', () => {});", "test.runIf(ok)('x', () => {});",
              "xdescribe('x', () => {});", "xit('x', () => {});", "it.todo('x');", "  this.skip();", "bdd.skip('x', () => {});"]
        py = ["@unittest.skipUnless(os.environ.get('X'), 'no')", "@unittest.skipIf(True, 'no')", "@unittest.skip('later')", "        self.skipTest('later')",
              "@pytest.mark.skipif(sys.platform == 'win32', reason='x')", "@pytest.mark.skip(reason='x')", "    pytest.skip('later')"]
        for line in js:
            with self.subTest(line=line):
                self.setUp()
                res = self.weaken(TST, self.JS, self.JS + line + "\n")
                self.assertIn("拦 tamper src/inv.test.ts: 新加了跳过（skip / skipIf / runIf / todo 等）", res.out)
        for line in py:
            with self.subTest(line=line):
                self.setUp()
                res = self.weaken("tests/test_a.py", self.PY, self.PY + line + "\n")
                self.assertIn("拦 tamper tests/test_a.py: 新加了跳过", res.out)

    def test_only_signal_forms_block(self):
        for line in ("fit('x', () => {});", "fdescribe('x', () => {});", "it.only('x', () => {});", "describe.only('x', () => {});"):
            with self.subTest(line=line):
                self.setUp()
                res = self.weaken(TST, self.JS, self.JS + line + "\n")
                self.assertIn("拦 tamper src/inv.test.ts: 新加了只跑一条（only / fit / fdescribe）", res.out)

    def test_words_that_only_look_like_skips_do_not_block(self):
        for line in ("describe.skipLoadingState = 1;", "// we skipped this earlier", "const skipped = 0;", "const unskip = 1;"):
            with self.subTest(line=line):
                self.setUp()
                res = self.weaken(TST, self.JS, self.JS + line + "\n")
                self.assertNotIn("拦 tamper", res.out)

    def test_should_style_assertions_are_counted(self):
        before = "describe('x', () => {\n  it('a', () => {\n    a.should.equal(1);\n    b.should.equal(2);\n  });\n});\n"
        after = before.replace("    b.should.equal(2);\n", "")
        res = self.weaken("src/chai.test.js", before, after)
        self.assertIn("拦 tamper src/chai.test.js: 删掉的断言（1 处）比新加的（0 处）多", res.out)


class TamperConfigListing(TamperBase):
    def listed(self, path, before, after, **kw):
        return self.weaken(path, before, after, **kw)

    def test_runner_config_change_without_keywords_is_listed_not_blocked(self):
        cases = [("vitest.config.ts", "export default { test: { testTimeout: 5000 } };\n", "export default { test: { testTimeout: 20000 } };\n"),
                 ("jest.config.js", "module.exports = { verbose: false };\n", "module.exports = { verbose: true };\n"),
                 ("playwright.config.ts", "export default { timeout: 30000 };\n", "export default { timeout: 90000 };\n"),
                 ("pytest.ini", "[pytest]\nminversion = 7.0\n", "[pytest]\nminversion = 8.0\n"),
                 ("setup.cfg", "[tool:pytest]\nminversion = 7.0\n", "[tool:pytest]\nminversion = 8.0\n"),
                 ("pyproject.toml", "[tool.pytest.ini_options]\nminversion = \"7.0\"\n", "[tool.pytest.ini_options]\nminversion = \"8.0\"\n"),
                 ("conftest.py", "import pytest\n\n\n@pytest.fixture\ndef a():\n    return 1\n", "import pytest\n\n\n@pytest.fixture\ndef a():\n    return 2\n")]
        for path, before, after in cases:
            with self.subTest(path=path):
                self.setUp()
                res = self.listed(path, before, after, files={path: before})
                self.assertIn("警 tamper %s: 改了测试运行配置（+1/-1 行），没有阻断信号，列给评审看" % path, res.out)
                self.assertNotIn("拦 tamper", res.out)

    def test_config_sections_outside_pytest_are_not_listed(self):
        for path, before, after in (("pyproject.toml", "[project]\nname = \"a\"\n", "[project]\nname = \"b\"\n"),
                                    ("setup.cfg", "[metadata]\nname = a\n", "[metadata]\nname = b\n")):
            with self.subTest(path=path):
                self.setUp()
                res = self.listed(path, before, after, files={path: before})
                self.assertEqual([], res.lines_of("tamper"))

    def test_keywords_outside_pytest_sections_do_not_block(self):
        before = "[tool.hatch.build]\ninclude = [\"src\"]\n\n[tool.pytest.ini_options]\nminversion = \"7.0\"\n"
        after = before.replace("[\"src\"]", "[\"src\", \"docs\"]")
        res = self.listed("pyproject.toml", before, after, files={"pyproject.toml": before})
        self.assertEqual([], res.lines_of("tamper"))

    def test_keywords_inside_pytest_sections_block(self):
        before = "[tool.pytest.ini_options]\naddopts = \"-q\"\n"
        after = "[tool.pytest.ini_options]\naddopts = \"-q --ignore=slow\"\n"
        res = self.listed("pyproject.toml", before, after, files={"pyproject.toml": before})
        self.assertIn("拦 tamper pyproject.toml: 改了测试运行配置里的 addopts", res.out)

    def test_package_json_test_script_changes_are_listed(self):
        before = json.dumps({"scripts": {"test": "vitest run", "build": "tsc"}}, indent=2) + "\n"
        changed = json.dumps({"scripts": {"test": "vitest run --reporter=json", "build": "tsc"}}, indent=2) + "\n"
        res = self.listed("package.json", before, changed, files={"package.json": before})
        self.assertIn("警 tamper package.json: 改了 package.json 的 scripts.test（+", res.out)
        self.assertIn("没有阻断信号，列给评审看", res.out)
        self.assertNotIn("拦 tamper", res.out)
        self.setUp()
        added = json.dumps({"scripts": {"test": "vitest run", "test:e2e": "playwright test", "build": "tsc"}}, indent=2) + "\n"
        res = self.listed("package.json", before, added, files={"package.json": before})
        self.assertIn("警 tamper package.json: 改了 package.json 的 scripts.test:e2e", res.out)
        self.assertNotIn("拦 tamper", res.out)

    def test_package_json_deleting_a_test_script_blocks(self):
        before = json.dumps({"scripts": {"test": "vitest run", "test:unit": "vitest run unit"}}, indent=2) + "\n"
        after = json.dumps({"scripts": {"test": "vitest run"}}, indent=2) + "\n"
        res = self.listed("package.json", before, after, files={"package.json": before})
        self.assertIn("拦 tamper package.json: 删掉了 package.json 的 scripts.test:unit", res.out)

    def test_package_json_non_test_changes_are_ignored(self):
        before = json.dumps({"scripts": {"test": "vitest run", "build": "tsc"}}, indent=2) + "\n"
        after = json.dumps({"scripts": {"test": "vitest run", "build": "tsc -b"}, "name": "x"}, indent=2) + "\n"
        self.assertEqual([], self.listed("package.json", before, after, files={"package.json": before}).lines_of("tamper"))

    def test_each_config_keyword_blocks(self):
        cases = [("pytest.ini", "[pytest]\nminversion = 7\n", "[pytest]\nminversion = 7\naddopts = --ignore=slow\n", "addopts"),
                 ("pytest.ini", "[pytest]\nminversion = 7\n", "[pytest]\nminversion = 7\ntestpaths = fast\n", "testpaths"),
                 ("pytest.ini", "[pytest]\nminversion = 7\n", "[pytest]\nminversion = 7\nreruns = 3\n", "reruns"),
                 ("jest.config.js", "module.exports = {};\n", "module.exports = { testMatch: ['**/fast/**'] };\n", "testMatch"),
                 ("jest.config.js", "module.exports = {};\n", "module.exports = { testIgnore: ['**/slow/**'] };\n", "testIgnore"),
                 ("playwright.config.ts", "export default {};\n", "export default { retry: 2 };\n", "retry"),
                 ("playwright.config.ts", "export default {};\n", "export default { retries: 2 };\n", "retries"),
                 ("vitest.config.ts", "export default {};\n", "export default { test: { include: ['a'] } };\n", "include"),
                 ("vitest.config.ts", "export default {};\n", "export default { test: { exclude: ['a'] } };\n", "exclude")]
        for path, before, after, kw in cases:
            with self.subTest(path=path, kw=kw):
                self.setUp()
                res = self.listed(path, before, after, files={path: before})
                self.assertIn("拦 tamper %s: 改了测试运行配置里的 %s" % (path, kw), res.out)

    def test_deleting_a_whole_pinned_test_file_blocks_even_without_assertions(self):
        before = "import { it } from 'vitest';\nit.todo('later');\n"
        r = self.make({S05: READY, P05: plan_text(), "src/empty.test.ts": before, SRC: SRC_JS})
        r.git("rm", "-q", "src/empty.test.ts")
        self.feat(r, {P05: PLAN_DONE})
        res = r.run()
        self.assertIn("拦 tamper src/empty.test.ts: 定下的测试文件被删了（带着 0 处断言）", res.out)

    def test_deleting_a_pinned_test_file_with_assertions_blocks(self):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        r.git("rm", "-q", TST)
        self.feat(r, {P05: PLAN_DONE})
        self.assertIn("拦 tamper src/inv.test.ts: 定下的测试文件被删了（带着 4 处断言）", r.run().out)


class TamperWithoutSpec(TamperBase):
    WEAK = TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", "")

    def test_pr_touching_no_spec_still_runs_tamper_at_the_project_tier(self):
        res = self.weaken(TST, TEST_JS, self.WEAK, spec=False)
        self.assertIn("拦 tamper src/inv.test.ts: 删掉的断言（1 处）比新加的（0 处）多", res.out)
        self.assertEqual(1, res.code)
        self.assertIn("没动 spec", res.out.strip().splitlines()[-1])

    def test_a_written_reason_downgrades_it_even_without_a_spec(self):
        r = self.make({TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: self.WEAK}, "test: 精简\n\n测试改动：src/inv.test.ts · 05 验收 1 · 重复断言\n")
        res = r.run()
        self.assertIn("警 tamper src/inv.test.ts:", res.out)
        self.assertIn("已写理由", res.out)
        self.assertNotIn("拦 tamper", res.out)

    def test_lite_project_without_a_spec_does_not_run_tamper(self):
        res = self.weaken(TST, TEST_JS, self.WEAK, spec=False, tier="lite")
        self.assertNotIn("tamper", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_pr_touching_only_a_lite_spec_in_a_standard_project_still_runs_tamper_at_the_project_tier(self):
        lite = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))
        r = self.make({"docs/features/login/spec.md": lite, "docs/features/login/plan.md": plan_text(), TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: self.WEAK, "docs/features/login/plan.md": PLAN_DONE})
        self.assertIn("拦 tamper src/inv.test.ts: 删掉的断言（1 处）比新加的（0 处）多", r.run().out)


# ------------------------------------------------------------------ A6
class PushEvents(Base):
    def impl_commit_on_feat(self, tier_line="standard — 测试", spec=None):
        spec = spec or spec_text(tier=tier_line, status="ready", header_extra=approved())
        r = self.make({S05: spec, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {SRC: SRC_JS + "// 实现\n", TST: TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""), P05: PLAN_DONE})
        return r

    def test_push_event_skips_review_and_tamper_but_a_pull_request_does_not(self):
        r = self.impl_commit_on_feat()
        push = r.run(env=PUSH_ENV)
        self.assertNotIn("拦 review", push.out)
        self.assertNotIn("tamper", push.out)
        self.assertEqual(0, push.code, push.dump())
        pr = r.run(env=PR_ENV)
        self.assertIn("拦 review", pr.out)
        self.assertIn("拦 tamper", pr.out)

    def test_push_event_keeps_the_repo_state_checks(self):
        r = self.impl_commit_on_feat()
        self.feat(r, {"docs/a.md": "{{sdd:oops}}\n"})
        push = r.run(env=PUSH_ENV)
        self.assertIn("拦 leftovers docs/a.md", push.out)
        self.assertEqual(1, push.code)

    def test_push_event_does_not_block_the_implemented_transition_in_trace(self):
        src = TEST_JS.replace("it('05 验收 2: 按月分表', () => {\n  expect(split(1)).toBe(2);\n});\n", "")
        r = self.make({S05: READY, P05: plan_text(), TST: src})
        self.feat(r, {S05: IMPL, P05: PLAN_DONE})
        push = r.run(env=PUSH_ENV)
        self.assertIn("警 trace docs/architecture/05-demo/spec.md: 05 验收 2 没有用例点名，也没标（人工）/（live）", push.out)
        self.assertNotIn("拦 trace", push.out)
        pr = r.run(env=PR_ENV)
        self.assertIn("拦 trace docs/architecture/05-demo/spec.md: 05 验收 2 没有用例点名，也没标（人工）/（live）；改成 implemented 前必须补上", pr.out)

    def test_push_event_skips_red_on_base_and_mutants(self):
        heavy = spec_text(tier="heavy — 沙箱", status="ready", header_extra=approved())
        r = self.impl_commit_on_feat(spec=heavy)
        for mode in ("--red-on-base", "--mutants"):
            with self.subTest(mode=mode):
                res = r.run(mode, env=PUSH_ENV)
                self.assertEqual(0, res.code, res.dump())
                self.assertIn("push 事件（不经 PR），%s 不跑（直接通过）" % mode, res.out)


# ------------------------------------------------------------------ A7
def review(sha, findings):
    return ("## 评审 · 2026-10-21 · 审过 %s\n结论：通过    评审：新派子 agent，Opus，只读评审包\n突变：7 个，首跑存活 3 个，已补测试全红\n发现：\n%s\n"
            % (sha, "\n".join(findings)))


class ReviewDispositions(Base):
    def run_with(self, findings):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.feat(r, {L05: review(c1[:7], findings)}, "docs: 评审记录")
        return r.run(), c1[:7]

    def test_blocker_with_evidence_cannot_be_left_unfixed(self):
        res, c1 = self.run_with(["- [blocker] 越权 · 证据：红 · 不修：等"])
        self.assertIn("拦 review docs/architecture/05-demo/log.md: [blocker]「越权 · 证据：红 · 不修：等」带着证据，处置不能是「不修：」", res.out)
        self.assertEqual(1, res.code)

    def test_blocker_with_evidence_fixed_or_handed_to_owner_is_fine(self):
        for disposition in ("已修 %s", "交 owner"):
            with self.subTest(disposition=disposition):
                self.setUp()
                r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
                c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat")
                text = disposition % c1[:7] if "%s" in disposition else disposition
                self.feat(r, {L05: review(c1[:7], ["- [blocker] 越权读取 · 证据：测试修前红 · " + text])}, "docs")
                self.assertNotIn("拦 review", r.run().out)

    def test_not_fixing_is_allowed_for_major_and_suggestions(self):
        res, _ = self.run_with(["- [major] 命名 · 证据：复现步骤 · 不修：等价突变", "- [建议] 函数名可以更清楚 · 无证据 · 不修：只算建议"])
        self.assertNotIn("拦 review", res.out)

    def test_blocker_without_evidence_is_only_a_suggestion(self):
        res, _ = self.run_with(["- [blocker] 感觉不对 · 不修：没证据"])
        self.assertNotIn("拦 review", res.out)
        self.assertIn("警 review docs/architecture/05-demo/log.md: [blocker]「感觉不对 · 不修：没证据」没写证据，只算建议", res.out)


# ------------------------------------------------------------------ A8
class CcExtension(RepoCase):
    def test_cc_is_a_code_extension_not_a_domain(self):
        f = load_module().find_line_refs
        self.assertEqual(["util.cc:120"], f("见 util.cc:120", []))
        self.assertEqual(["src/a/b.cc:7-9"], f("src/a/b.cc:7-9", []))
        self.assertEqual([], f("example.com:8080", []))
        self.assertEqual([], f("site.cc 的 8080 端口", []))

    def test_line_ref_to_a_cc_file_blocks_in_a_spec(self):
        self.repo.write("docs/features/x/spec.md", spec_text(title="x", tier="lite — x"))
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write("docs/features/x/spec.md", spec_text(title="x", tier="lite — x") + "\n实现在 engine.cc:120\n")
        self.repo.commit("x")
        res = self.repo.run()
        self.assertIn("拦 line-refs docs/features/x/spec.md: 第 ", res.out)
        self.assertIn("「engine.cc:120」", res.out)


if __name__ == "__main__":
    unittest.main()
