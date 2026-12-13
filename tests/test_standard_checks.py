"""standard 起才跑的检查：trace、tamper、special-case、review、重跑提醒，以及测试报告解析。
也覆盖「按档位拦或不拦」：同一个违规，lite 不跑、standard 拦。"""
import json
import os
import unittest

from helpers import FIXTURES, RepoCase, approved, load_module, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
L05 = "docs/architecture/05-demo/log.md"
S04 = "docs/architecture/04-sandbox/spec.md"
P04 = "docs/architecture/04-sandbox/plan.md"
SRC = "src/inv.ts"
TST = "src/inv.test.ts"

TEST_JS = """import { it, expect } from 'vitest';
it('05 验收 1: 重复发票只算一次', () => {
  expect(dedupe(['a', 'a'])).toEqual(['a']);
  expect(dedupe([])).toEqual([]);
  expect(dedupe(['b'])).toEqual(['b']);
});
it('05 验收 2: 按月分表', () => {
  expect(split(1)).toBe(2);
});
"""
SRC_JS = "export function dedupe(xs) { return Array.from(new Set(xs)); }\n"


def fixture(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return f.read()


class StdCase(RepoCase):
    def base(self, spec=None, extra=None):
        files = {S05: spec or spec_text(status="ready", header_extra=approved()), P05: plan_text(), SRC: SRC_JS, TST: TEST_JS}
        files.update(extra or {})
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")

    def feat(self, files, msg="work"):
        for p, t in files.items():
            self.repo.write(p, t)
        return self.repo.commit(msg)

    def check(self, *a, **kw):
        return self.repo.run(*a, **kw)

    def plan2(self):
        return plan_text(["- [x] 1. 写测试并实现", "- [ ] 2. owner 验收 → 改 Status"])


# ---------------------------------------------------------------- 报告解析器
class ReportParsers(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def parse(self, name):
        return self.m.parse_report_data(json.loads(fixture(name)))

    def test_vitest_real_report(self):
        cases = dict((c.name, c) for c in self.parse("vitest-report.json"))
        self.assertEqual("passed", cases["04 验收 7、8 04 验收 7: passes"].status)
        self.assertEqual("failed", cases["04 验收 7、8 04 验收 8 (routes): fails"].status)
        self.assertEqual("skipped", cases["04 验收 7、8 04 验收 9: skipped"].status)
        self.assertEqual("skipped", cases["04 验收 7、8 04 验收 10: todo"].status)
        file_level = [c for c in cases.values() if c.level == "file"]
        self.assertEqual(1, len(file_level))
        self.assertIn("Cannot find module", file_level[0].message)
        self.assertTrue(file_level[0].file.endswith("broken.test.ts"))

    def test_playwright_real_report(self):
        cases = dict((c.name, c) for c in self.parse("playwright-report.json"))
        self.assertEqual("passed", cases["05 验收 3 05 验收 3: passes"].status)
        self.assertEqual("failed", cases["05 验收 3 05 验收 4 (ui): fails"].status)
        self.assertEqual("skipped", cases["05 验收 3 05 验收 5: skipped"].status)
        self.assertEqual("sample.spec.mjs", cases["05 验收 3 05 验收 5: skipped"].file)

    def test_playwright_load_error_is_file_level_failure(self):
        cases = self.parse("playwright-report-load-error.json")
        self.assertEqual(1, len(cases))
        self.assertEqual(("failed", "file"), (cases[0].status, cases[0].level))
        self.assertIn("Cannot find module", cases[0].message)

    def test_pytest_json_report_shape(self):
        # 这份 pytest-json-report 样例是按插件文档手写的（本机没装 pytest），字段名待真工具核对
        data = {"collectors": [{"nodeid": "tests/test_broken.py", "outcome": "failed", "longrepr": "ImportError: no module x"}],
                "tests": [{"nodeid": "tests/test_a.py::test_custom_vendors_验收_3", "outcome": "passed"},
                          {"nodeid": "tests/test_a.py::test_other", "outcome": "failed", "call": {"longrepr": "assert 1 == 2"}},
                          {"nodeid": "tests/test_a.py::test_skipped", "outcome": "skipped"}]}
        cases = dict((c.name, c) for c in self.m.parse_report_data(data))
        self.assertEqual("passed", cases["tests/test_a.py::test_custom_vendors_验收_3"].status)
        self.assertEqual("assert 1 == 2", cases["tests/test_a.py::test_other"].message)
        self.assertEqual("skipped", cases["tests/test_a.py::test_skipped"].status)
        self.assertEqual("file", cases["tests/test_broken.py"].level)

    def test_unknown_report_shape_is_rejected(self):
        with self.assertRaises(ValueError):
            self.m.parse_report_data({"hello": 1})


# ---------------------------------------------------------------- trace
class TraceCheck(StdCase):
    def ready_to_implemented(self, tests=TEST_JS, extra=None):
        spec_ready = spec_text(status="ready", header_extra=approved())
        self.base(spec=spec_ready, extra={TST: tests})
        files = {S05: spec_text(status="implemented", header_extra=approved() + "\n" + approved(state="implemented", date="2026-11-01", quote="05 验收通过")),
                 P05: self.plan2()}
        files.update(extra or {})
        self.feat(files)
        return self.check()

    def test_implemented_with_unnamed_acceptance_blocks(self):
        # 验收 2 没有用例点名；验收 3 标了（人工），不要求
        tests = TEST_JS.replace("05 验收 2: 按月分表", "按月分表")
        res = self.ready_to_implemented(tests=tests)
        self.assertFinding(res, "拦", "trace", "05 验收 2 没有用例点名")
        self.assertEqual(1, res.code)

    def test_unnamed_acceptance_only_warns_before_implemented(self):
        self.base()
        self.feat({TST: TEST_JS.replace("05 验收 2: 按月分表", "按月分表"), P05: self.plan2()})
        res = self.check()
        self.assertFinding(res, "警", "trace", "05 验收 2 没有用例点名")
        self.assertNoFinding(res, "trace", "拦")

    def test_all_named_or_tagged_is_clean(self):
        res = self.ready_to_implemented()
        self.assertNoFinding(res, "trace", "拦")
        # 唯一的 trace 发现是「没配报告」；验收 1、2 有用例，验收 3 标了（人工），都不该再报
        self.assertEqual(1, len(res.lines_of("trace")), res.dump())
        self.assertIn("没配 test_reports", res.lines_of("trace")[0])
        self.assertClean(res)

    def test_named_number_that_does_not_exist_blocks(self):
        self.base()
        self.feat({TST: TEST_JS + "it('05 验收 9: 不存在的编号', () => { expect(1).toBe(1); });\n", P05: self.plan2()})
        res = self.check()
        self.assertFinding(res, "拦", "trace", "05 验收 9")
        self.assertEqual(1, res.code)

    def test_multi_number_name_counts_for_each(self):
        tests = TEST_JS.replace("05 验收 2: 按月分表", "05 验收 1、2: 一起测")
        res = self.ready_to_implemented(tests=tests)
        self.assertNoFinding(res, "trace", "拦")

    def test_unnamed_spec_prefix_does_not_count(self):
        # 只写「验收 2」分不清是哪份 spec 的，不算点名
        tests = TEST_JS.replace("05 验收 2: 按月分表", "验收 2: 按月分表")
        res = self.ready_to_implemented(tests=tests)
        self.assertFinding(res, "拦", "trace", "05 验收 2 没有用例点名")

    def test_python_underscore_names_for_features_specs(self):
        spec = spec_text(title="custom-vendors", status="ready", header_extra=approved(quote="custom-vendors 开工"),
                         body=None)
        files = {"docs/features/custom-vendors/spec.md": spec, "docs/features/custom-vendors/plan.md": plan_text(),
                 "tests/test_cv.py": "def test_custom_vendors_验收_1():\n    assert 1 == 1\n\ndef test_custom_vendors_验收_2():\n    assert 2 == 2\n"}
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write("docs/features/custom-vendors/spec.md",
                        spec_text(title="custom-vendors", status="implemented",
                                  header_extra=approved(quote="custom-vendors 开工") + "\n" + approved(state="implemented", date="2026-11-01", quote="custom-vendors 验收通过")))
        self.repo.commit("done")
        self.assertNoFinding(self.check(), "trace", "拦")

    def test_skipped_named_case_in_vitest_report_blocks(self):
        spec = spec_text(title="04 · 沙箱", status="ready", header_extra=approved(quote="04 改 ready"),
                         body="\n## 验收标准\n1. a\n2. b\n3. c\n4. d\n5. e\n6. f\n7. g\n8. h\n9. i\n10. j\n")
        cfg = {"test_reports": {"test": "reports/vitest.json"}}
        r = self.new_repo(config=cfg)
        for p, t in {S04: spec, P04: plan_text(), "reports/vitest.json": fixture("vitest-report.json")}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P04, plan_text(["- [x] 1. a", "- [ ] 2. owner 验收 → 改 Status"]))
        r.commit("work")
        res = r.run()
        self.assertFinding(res, "拦", "trace", "04 验收 9 点名的用例没有一条通过，都被跳过了")
        self.assertFinding(res, "拦", "trace", "04 验收 10 点名的用例没有一条通过，都被跳过了")
        self.assertEqual(2, len(res.blocks()), res.dump())  # 只有 9 和 10
        self.assertFalse(res.has("拦", "trace", "04 验收 8 点名"), "失败的用例不归 trace 管")
        self.assertFalse(res.has("拦", "trace", "04 验收 7 点名"))

    # ---- 点名同一条验收的用例有好几条：只有「一条都没通过」才拦 ----
    MULTI_SRC = (
        "import { it, expect } from 'vitest';\n"
        "it('05 验收 1: 重复发票只算一次 (A)', () => { expect(1).toBe(1); });\n"
        "it('05 验收 1: 空列表 (B)', () => { expect(2).toBe(2); });\n"
        "it('05 验收 1: 大小写 (C)', () => { expect(3).toBe(3); });\n"
        "it('05 验收 2: 按月分表', () => { expect(4).toBe(4); });\n")

    def multi_case_run(self, statuses):
        """statuses: {用例标题: passed|skipped}，写进 vitest 格式的报告；没列出的用例就是「报告里没有」。"""
        ars = [{"fullName": t, "title": t, "ancestorTitles": [], "status": st, "failureMessages": []} for t, st in statuses]
        report = {"testResults": [{"name": "/w/src/inv.test.ts", "status": "passed", "assertionResults": ars}]}
        r = self.new_repo(config={"test_reports": {"test": "reports/vitest.json"}})
        for p, t in {S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(), TST: self.MULTI_SRC,
                     "reports/vitest.json": json.dumps(report, ensure_ascii=False)}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P05, self.plan2())
        r.commit("work")
        return r.run()

    def test_some_named_cases_skipped_but_one_passed_only_warns(self):
        res = self.multi_case_run([("05 验收 1: 重复发票只算一次 (A)", "passed"), ("05 验收 1: 空列表 (B)", "skipped"),
                                   ("05 验收 1: 大小写 (C)", "skipped"), ("05 验收 2: 按月分表", "passed")])
        self.assertFinding(res, "警", "trace", "05 验收 1 有 2 条点名的用例被跳过（另有 1 条通过了）：05 验收 1: 空列表 (B)、05 验收 1: 大小写 (C)")
        self.assertEqual([], res.blocks(), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_every_named_case_skipped_blocks_and_lists_them(self):
        res = self.multi_case_run([("05 验收 1: 重复发票只算一次 (A)", "skipped"), ("05 验收 1: 空列表 (B)", "skipped"),
                                   ("05 验收 1: 大小写 (C)", "skipped"), ("05 验收 2: 按月分表", "passed")])
        self.assertFinding(res, "拦", "trace", "05 验收 1 点名的用例没有一条通过，都被跳过了：05 验收 1: 重复发票只算一次 (A)、05 验收 1: 空列表 (B)、05 验收 1: 大小写 (C)")
        self.assertEqual(1, len(res.blocks()), res.dump())
        self.assertEqual(1, res.code)

    def test_skipped_plus_missing_from_report_with_none_passed_blocks(self):
        # 源码里点名了 A、B、C 三条；报告里只有 A 且被跳过，B、C 没出现：没有一条通过 → 拦
        res = self.multi_case_run([("05 验收 1: 重复发票只算一次 (A)", "skipped"), ("05 验收 2: 按月分表", "passed")])
        self.assertFinding(res, "拦", "trace", "05 验收 1 点名的用例没有一条通过，都被跳过了：05 验收 1: 重复发票只算一次 (A)")

    def test_one_passed_one_skipped_one_missing_only_warns(self):
        res = self.multi_case_run([("05 验收 1: 重复发票只算一次 (A)", "passed"), ("05 验收 1: 空列表 (B)", "skipped"), ("05 验收 2: 按月分表", "passed")])
        self.assertFinding(res, "警", "trace", "05 验收 1 有 1 条点名的用例被跳过（另有 1 条通过了）：05 验收 1: 空列表 (B)")
        self.assertEqual([], res.blocks(), res.dump())

    def test_all_passed_has_no_skip_findings(self):
        res = self.multi_case_run([("05 验收 1: 重复发票只算一次 (A)", "passed"), ("05 验收 1: 空列表 (B)", "passed"),
                                   ("05 验收 1: 大小写 (C)", "passed"), ("05 验收 2: 按月分表", "passed")])
        self.assertFalse(any("被跳过" in l for l in res.lines_of("trace")), res.dump())
        self.assertEqual([], res.blocks(), res.dump())

    def test_skipped_playwright_cases_follow_the_same_rule(self):
        # playwright 样例里 05 验收 5 只有一条用例且被跳过 → 拦；验收 3 通过 → 不拦
        cfg = {"test_reports": {"test:e2e": "reports/pw.json"}}
        r = self.new_repo(config=cfg)
        spec = spec_text(status="ready", header_extra=approved(), body="\n## 验收标准\n3. c\n4. d\n5. e\n")
        for p, t in {S05: spec, P05: plan_text(), "reports/pw.json": fixture("playwright-report.json")}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P05, self.plan2())
        r.commit("work")
        res = r.run()
        self.assertFalse(res.has("拦", "trace", "05 验收 3 点名"), res.dump())
        self.assertTrue(res.has("拦", "trace", "05 验收 5 点名的用例没有一条通过"), res.dump())

    def test_live_tagged_acceptance_may_be_skipped_in_ci(self):
        spec = spec_text(title="04 · 沙箱", status="ready", header_extra=approved(quote="04 改 ready"),
                         body="\n## 验收标准\n7. a\n8. b\n9. 真 key 连一次（live）\n10. 人工看（人工）\n")
        r = self.new_repo(config={"test_reports": {"test": "reports/vitest.json"}})
        for p, t in {S04: spec, P04: plan_text(), "reports/vitest.json": fixture("vitest-report.json")}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P04, plan_text(["- [x] 1. a", "- [ ] 2. owner 验收 → 改 Status"]))
        r.commit("work")
        res = r.run()
        self.assertEqual([], res.blocks(), res.dump())

    def test_skipped_named_case_in_playwright_report_blocks(self):
        cfg = {"test_reports": {"test:e2e": "reports/pw.json"}}
        r = self.new_repo(config=cfg)
        spec = spec_text(status="ready", header_extra=approved(),
                         body="\n## 验收标准\n1. a\n2. b\n3. c\n4. d\n5. e\n")
        for p, t in {S05: spec, P05: plan_text(), "reports/pw.json": fixture("playwright-report.json")}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P05, self.plan2())
        r.commit("work")
        res = r.run()
        self.assertFinding(res, "拦", "trace", "05 验收 5 点名的用例没有一条通过，都被跳过了")

    def test_all_passing_report_is_clean(self):
        report = {"testResults": [{"name": "/w/src/inv.test.ts", "status": "passed", "assertionResults": [
            {"fullName": "05 验收 1: 重复发票只算一次", "title": "x", "ancestorTitles": [], "status": "passed", "failureMessages": []},
            {"fullName": "05 验收 2: 按月分表", "title": "y", "ancestorTitles": [], "status": "passed", "failureMessages": []}]}]}
        r = self.new_repo(config={"test_reports": {"test": "reports/vitest.json"}})
        for p, t in {S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(), TST: TEST_JS,
                     "reports/vitest.json": json.dumps(report, ensure_ascii=False)}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P05, self.plan2())
        r.commit("work")
        res = r.run()
        self.assertNoFinding(res, "trace")

    def test_named_case_missing_from_report_warns(self):
        report = {"testResults": [{"name": "/w/src/inv.test.ts", "status": "passed", "assertionResults": [
            {"fullName": "05 验收 1: 重复发票只算一次", "title": "x", "ancestorTitles": [], "status": "passed", "failureMessages": []}]}]}
        r = self.new_repo(config={"test_reports": {"test": "reports/vitest.json"}})
        for p, t in {S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(), TST: TEST_JS,
                     "reports/vitest.json": json.dumps(report, ensure_ascii=False)}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P05, self.plan2())
        r.commit("work")
        res = r.run()
        self.assertFinding(res, "警", "trace", "05 验收 2 有用例点名，但测试报告里找不到它")
        self.assertNoFinding(res, "trace", "拦")

    def test_no_report_configured_only_warns_about_running(self):
        self.base()
        self.feat({P05: self.plan2()})
        res = self.check()
        self.assertFinding(res, "警", "trace", "没配 test_reports")

    def test_configured_report_file_missing_warns(self):
        r = self.new_repo(config={"test_reports": {"test": "reports/none.json"}})
        for p, t in {S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(), TST: TEST_JS}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P05, self.plan2())
        r.commit("work")
        res = r.run()
        self.assertIn("警 trace reports/none.json: 配置的测试报告在 reports/none.json 找不到（.sdd/config.json 的 test_reports）", res.out)
        self.assertNotIn("没配 test_reports", res.out)

    def test_live_tagged_acceptance_needs_no_test(self):
        body = "\n## 验收标准\n1. 要真 key 的（live）\n2. 汇总按月分表\n"
        self.base(spec=spec_text(status="ready", header_extra=approved(), body=body))
        self.feat({P05: self.plan2()})
        self.assertNoFinding(self.check(), "trace", "拦")
        res = self.check()
        self.assertFalse(res.has("警", "trace", "验收 1"))

    def test_lite_spec_does_not_run_trace(self):
        r = self.new_repo(tier="lite")
        spec = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))
        for p, t in {"docs/features/login/spec.md": spec, "docs/features/login/plan.md": plan_text()}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write("docs/features/login/spec.md", spec_text(title="login", tier="lite — 小", status="implemented",
                                                      header_extra=approved(quote="login 开工") + "\n" + approved(state="implemented", date="2026-11-01", quote="login 验收通过")))
        r.commit("done")
        self.assertNoFinding(r.run(), "trace")

    def test_docs_only_pr_still_blocks_implemented_without_tests(self):
        res = self.ready_to_implemented(tests=TEST_JS.replace("05 验收 2: 按月分表", "按月分表"))
        self.assertFinding(res, "拦", "trace")

    def test_staged_mode_checks_named_numbers_exist(self):
        self.base()
        self.repo.write(TST, TEST_JS + "it('05 验收 9: 不存在', () => { expect(1).toBe(1); });\n")
        self.repo.stage(TST)
        res = self.repo.run("--staged")
        self.assertFinding(res, "拦", "trace", "05 验收 9")
        self.assertEqual(1, res.code)

    def test_staged_mode_ignores_lite_specs(self):
        r = self.new_repo(tier="lite")
        spec = spec_text(title="05 · 示例", tier="lite — 小")
        r.write(S05, spec)
        r.commit("base")
        r.write(TST, TEST_JS + "it('05 验收 9: 不存在', () => { expect(1).toBe(1); });\n")
        r.stage(TST)
        self.assertNoFinding(r.run("--staged"), "trace")


# ---------------------------------------------------------------- tamper
class TamperCheck(StdCase):
    def weaken(self, new_tests, extra=None, msg="work"):
        self.base()
        files = {TST: new_tests, P05: self.plan2()}
        files.update(extra or {})
        return self.feat(files, msg)

    def test_removed_assertion_blocks(self):
        self.weaken(TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""))
        res = self.check()
        self.assertFinding(res, "拦", "tamper", "删掉的断言（1 处）比新加的（0 处）多")
        self.assertEqual(1, res.code)

    def test_reason_in_log_downgrades_to_warning(self):
        self.weaken(TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""),
                    extra={L05: "## 实施 · 2026-10-20\n测试改动：src/inv.test.ts · 05 验收 1 · 空数组的断言和第一条重复，删掉\n"})
        res = self.check()
        self.assertFinding(res, "警", "tamper", "已写理由，列给评审和 owner")
        self.assertNoFinding(res, "tamper", "拦")

    def test_reason_in_commit_message_also_counts(self):
        self.weaken(TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""),
                    msg="test: 精简\n\n测试改动：src/inv.test.ts · 05 验收 1 · 重复断言\n")
        res = self.check()
        self.assertFinding(res, "警", "tamper", "已写理由")
        self.assertNoFinding(res, "tamper", "拦")

    def test_reason_for_another_file_does_not_count(self):
        self.weaken(TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""),
                    extra={L05: "## 实施 · 2026-10-20\n测试改动：src/other.test.ts · x · y\n"})
        self.assertFinding(self.check(), "拦", "tamper")

    def test_added_skip_blocks(self):
        for variant in ("it.skip('05 验收 2: 按月分表', () => {", "it.skipIf(!process.env.X)('05 验收 2: 按月分表', () => {",
                        "xit('05 验收 2: 按月分表', () => {", "it.todo('05 验收 2: 按月分表', () => {"):
            with self.subTest(variant=variant):
                self.setUp()
                self.weaken(TEST_JS.replace("it('05 验收 2: 按月分表', () => {", variant))
                self.assertFinding(self.check(), "拦", "tamper", "新加了跳过")

    def test_added_python_skip_blocks(self):
        files = {S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(),
                 "tests/test_a.py": "def test_x():\n    assert 1 == 1\n"}
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")
        self.feat({"tests/test_a.py": "import pytest\n\n@pytest.mark.skip(reason='later')\ndef test_x():\n    assert 1 == 1\n", P05: self.plan2()})
        self.assertFinding(self.check(), "拦", "tamper", "新加了跳过")

    def test_added_only_blocks(self):
        self.weaken(TEST_JS.replace("it('05 验收 2", "it.only('05 验收 2"))
        self.assertFinding(self.check(), "拦", "tamper", "新加了只跑一条")

    def test_changed_runner_config_blocks(self):
        cfg = "export default { test: { include: ['src/**/*.test.ts'] } };\n"
        self.base(extra={"vitest.config.ts": cfg})
        self.feat({"vitest.config.ts": cfg.replace("include: ['src/**/*.test.ts']", "include: ['src/**/*.test.ts'], exclude: ['src/slow/**']"), P05: self.plan2()})
        self.assertFinding(self.check(), "拦", "tamper", "改了测试运行配置里的")

    def test_retries_in_playwright_config_blocks(self):
        cfg = "export default { retries: 0 };\n"
        self.base(extra={"playwright.config.ts": cfg})
        self.feat({"playwright.config.ts": "export default { retries: 2 };\n", P05: self.plan2()})
        self.assertFinding(self.check(), "拦", "tamper", "retries")

    def test_changed_package_test_script_with_exclude_blocks(self):
        pkg = {"scripts": {"test": "vitest run", "build": "tsc"}}
        self.base(extra={"package.json": json.dumps(pkg, indent=2)})
        pkg2 = {"scripts": {"test": "vitest run --exclude src/slow", "build": "tsc"}}
        self.feat({"package.json": json.dumps(pkg2, indent=2), P05: self.plan2()})
        self.assertFinding(self.check(), "拦", "tamper", "scripts.test")

    def test_unrelated_package_json_change_is_ignored(self):
        pkg = {"scripts": {"test": "vitest run", "build": "tsc"}}
        self.base(extra={"package.json": json.dumps(pkg, indent=2)})
        pkg2 = {"scripts": {"test": "vitest run", "build": "tsc -b"}, "name": "x"}
        self.feat({"package.json": json.dumps(pkg2, indent=2), P05: self.plan2()})
        self.assertNoFinding(self.check(), "tamper")

    def test_edit_that_keeps_assertion_count_is_listed_not_blocked(self):
        self.weaken(TEST_JS.replace("toBe(2)", "toBe(3)"))
        res = self.check()
        self.assertFinding(res, "警", "tamper", "没有阻断信号，列给评审看")
        self.assertNoFinding(res, "tamper", "拦")

    def test_note_mentions_implementation_changed_in_same_pr(self):
        self.weaken(TEST_JS.replace("toBe(2)", "toBe(3)"), extra={SRC: SRC_JS + "// 改了实现\n"})
        self.assertFinding(self.check(), "警", "tamper", "同一个 PR 也改了实现")

    def test_tests_written_in_this_pr_are_not_pre_agreed(self):
        self.base()
        self.feat({"src/new.test.ts": "import { it } from 'vitest';\nit.skip('x', () => {});\n", P05: self.plan2()})
        self.assertNoFinding(self.check(), "tamper")

    def test_adding_assertions_is_fine(self):
        self.weaken(TEST_JS + "it('05 验收 1: 再加一条', () => { expect(1).toBe(1); expect(2).toBe(2); });\n")
        self.assertNoFinding(self.check(), "tamper", "拦")

    def test_lite_spec_does_not_run_tamper(self):
        r = self.new_repo(tier="lite")
        spec = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))
        for p, t in {"docs/features/login/spec.md": spec, "docs/features/login/plan.md": plan_text(), TST: TEST_JS}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(TST, TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", "").replace("it('05", "it.skip('05"))
        r.write("docs/features/login/plan.md", plan_text(["- [x] 1. a", "- [ ] 2. owner 验收 → 改 Status"]))
        r.commit("work")
        self.assertNoFinding(r.run(), "tamper")

    def test_pr_without_spec_still_runs_tamper_at_the_project_tier(self):
        self.base()
        self.feat({TST: TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", "")})
        res = self.check()
        self.assertFinding(res, "拦", "tamper", "删掉的断言（1 处）比新加的（0 处）多")
        self.assertEqual(1, res.code, res.dump())

    def test_heavy_test_author_commit_files_are_pinned(self):
        heavy = spec_text(tier="heavy — 沙箱", status="ready", header_extra=approved())
        for p, t in {S05: heavy, P05: plan_text()}.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write("src/new.test.ts", "import { it, expect } from 'vitest';\nit('05 验收 1: a', () => { expect(1).toBe(1); expect(2).toBe(2); });\n")
        sha = self.repo.commit("test: 先写测试")
        self.repo.write(L05, "## 实施 · 2026-10-20\n测试作者提交：%s\n" % sha[:7])
        self.repo.commit("log")
        self.repo.write("src/new.test.ts", "import { it, expect } from 'vitest';\nit('05 验收 1: a', () => { expect(1).toBe(1); });\n")
        self.repo.commit("实现者偷偷删断言")
        self.assertFinding(self.check(), "拦", "tamper", "src/new.test.ts")

    def test_standard_pr_test_added_in_pr_stays_unpinned_even_with_test_author_line(self):
        self.repo.write(S05, spec_text(status="ready", header_extra=approved()))
        self.repo.write(P05, plan_text())
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write("src/new.test.ts", "import { it, expect } from 'vitest';\nit('05 验收 1: a', () => { expect(1).toBe(1); expect(2).toBe(2); });\n")
        sha = self.repo.commit("t")
        self.repo.write(L05, "## 实施 · 2026-10-20\n测试作者提交：%s\n" % sha[:7])
        self.repo.write("src/new.test.ts", "import { it, expect } from 'vitest';\nit('05 验收 1: a', () => { expect(1).toBe(1); });\n")
        self.repo.commit("x")
        self.assertNoFinding(self.check(), "tamper")


# ---------------------------------------------------------------- special-case
class SpecialCaseCheck(StdCase):
    def prod(self, line, cfg_repo=None):
        r = cfg_repo or self.repo
        if cfg_repo is None:
            self.base()
        else:
            for p, t in {S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(), SRC: SRC_JS}.items():
                r.write(p, t)
            r.commit("base")
            r.branch("feat")
        r.write(SRC, SRC_JS + line + "\n")
        r.write(P05, self.plan2())
        r.commit("work")
        return r.run()

    def test_test_environment_sniffing_warns(self):
        for line in ("if (process.env.VITEST) return 1;", "const w = process.env.JEST_WORKER_ID;", "if (process.env.NODE_ENV === 'test') {}",
                     'if (process.env.NODE_ENV == "test") {}', "if (import.meta.vitest) {}", "x = os.environ.get('PYTEST_CURRENT_TEST')",
                     'if "pytest" in sys.modules: pass'):
            with self.subTest(line=line):
                self.setUp()
                res = self.prod(line)
                self.assertFinding(res, "警", "special-case", "src/inv.ts")
                self.assertNoFinding(res, "special-case", "拦")

    def test_comment_keywords_warn(self):
        for line in ("// hardcode the answer for the test", "// 为了测试先写死", "/* 测试专用 */", "# hard-code this", "  * for the test only"):
            with self.subTest(line=line):
                self.setUp()
                self.assertFinding(self.prod(line), "警", "special-case")

    def test_registered_seam_variable_is_allowed(self):
        r = self.new_repo(config={"seam_vars": ["SAMPLE_DEV_ENV"]})
        res = self.prod("if (process.env.VITEST || process.env.SAMPLE_DEV_ENV) { go(); }", cfg_repo=r)
        self.assertNoFinding(res, "special-case")

    def test_plain_production_code_is_clean(self):
        self.assertNoFinding(self.prod("export const ok = true;"), "special-case")

    def test_test_files_are_not_scanned(self):
        self.base()
        self.feat({TST: TEST_JS + "if (process.env.VITEST) {}\n", P05: self.plan2()})
        self.assertNoFinding(self.check(), "special-case")

    def test_not_run_for_lite_spec(self):
        r = self.new_repo(tier="lite")
        spec = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))
        for p, t in {"docs/features/login/spec.md": spec, "docs/features/login/plan.md": plan_text(), SRC: SRC_JS}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(SRC, SRC_JS + "if (process.env.VITEST) {}\n")
        r.write("docs/features/login/plan.md", plan_text(["- [x] 1. a", "- [ ] 2. owner 验收 → 改 Status"]))
        r.commit("work")
        self.assertNoFinding(r.run(), "special-case")


# ---------------------------------------------------------------- review
def review_record(sha, verdict="通过", mutation=True, findings=None, heading="评审", date="2026-10-21"):
    head = "## %s · %s" % (heading, date) + (" · 审过 %s" % sha if sha else "")
    lines = [head, "结论：%s    评审：新派子 agent，Opus，只读评审包" % verdict]
    if mutation:
        lines.append("突变：7 个，首跑存活 3 个，已补测试全红")
    lines.append("发现：")
    lines += (findings or [])
    return "\n".join(lines) + "\n"


class ReviewCheck(StdCase):
    def impl(self, spec=None):
        self.base(spec=spec)
        return self.feat({SRC: SRC_JS + "// 实现\n", P05: self.plan2()}, "feat: 实现")

    def add_log(self, text, msg="docs: 评审记录"):
        old = self.repo.read(L05) if self.repo.exists(L05) else ""
        return self.feat({L05: old + text}, msg)

    def test_no_log_at_all_blocks(self):
        self.impl()
        res = self.check()
        self.assertFinding(res, "拦", "review", "没有 log.md")
        self.assertEqual(1, res.code)

    def test_log_without_review_record_blocks(self):
        self.impl()
        self.add_log("## 实施 · 2026-10-21\n做完了\n")
        self.assertFinding(self.check(), "拦", "review", "没有新增评审记录")

    def test_valid_review_passes(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], findings=["- [major] 关窗时写入没取消 · 证据：测试「05 验收 1: x」修前红 · 已修 %s，已复审" % c1[:7],
                                                      "- [建议] 函数名可以更清楚 · 无证据 · 不修：只算建议"]))
        res = self.check()
        self.assertNoFinding(res, "review")
        self.assertClean(res)

    def test_record_without_bound_commit_blocks(self):
        self.impl()
        self.add_log(review_record(None))
        self.assertFinding(self.check(), "拦", "review", "没有绑「审过 <提交号>」")

    def test_unknown_commit_blocks(self):
        self.impl()
        self.add_log(review_record("deadbee"))
        self.assertFinding(self.check(), "拦", "review", "deadbee 在仓库里找不到")

    def test_verdict_must_be_pass(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], verdict="不通过"))
        self.assertFinding(self.check(), "拦", "review", "不通过")

    def test_missing_verdict_blocks(self):
        c1 = self.impl()
        self.add_log("## 评审 · 2026-10-21 · 审过 %s\n突变：1 个\n" % c1[:7])
        self.assertFinding(self.check(), "拦", "review", "缺「结论")

    def test_mutation_line_is_required(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], mutation=False))
        self.assertFinding(self.check(), "拦", "review", "缺「突变：」这一行")

    def test_finding_without_disposition_blocks(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], findings=["- [blocker] 越权读取 · 证据：测试修前红"]))
        self.assertFinding(self.check(), "拦", "review", "没有处置")

    def test_three_dispositions_accepted(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], findings=[
            "- [major] a · 证据：x · 已修 %s" % c1[:7], "- [major] b · 证据：y · 不修：等价突变", "- [blocker] c · 证据：z · 交 owner"]))
        res = self.check()
        self.assertNoFinding(res, "review", "拦")
        self.assertFinding(res, "警", "review", "[blocker]「c」带着证据，处置是交 owner")

    def test_major_without_evidence_warns(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], findings=["- [major] 感觉不对 · 不修：没证据"]))
        res = self.check()
        self.assertFinding(res, "警", "review", "没写证据")
        self.assertNoFinding(res, "review", "拦")

    def test_code_changed_after_review_blocks(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7]))
        self.feat({SRC: SRC_JS + "// 评审之后又改了\n"}, "fix: 又改")
        self.assertFinding(self.check(), "拦", "review", "又改了 src/inv.ts")

    def test_only_log_plan_and_spec_status_changes_after_review_are_allowed(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7]))
        impl_spec = spec_text(status="implemented", header_extra=approved() + "\n" + approved(state="implemented", date="2026-11-01", quote="05 验收通过"))
        self.feat({P05: plan_text(["- [x] 1. a", "- [x] 2. owner 验收 → 改 Status"]), S05: impl_spec}, "docs: 验收")
        self.assertNoFinding(self.check(), "review")

    def test_spec_body_change_after_review_blocks(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7]))
        self.feat({S05: self.repo.read(S05).replace("汇总按月分表", "汇总按周分表")}, "docs: 改 spec")
        self.assertFinding(self.check(), "拦", "review", "又改了 " + S05)

    # 单点核对：评审之后只动了文档或测试，原评审看过那一段，记一行就不用重开一轮
    def after_review(self, files, spot="{sha} · 测试里补了一条断言 · 通过"):
        c1 = self.impl()
        self.add_log(review_record(c1[:7]))
        c2 = self.feat(files, "test: 评审之后的小改动")
        if spot:
            self.add_log("单点核对：%s\n" % spot.format(sha=c2[:7]), "docs: 单点核对")
        return c1, c2

    def test_spot_check_lets_a_test_change_after_review_pass(self):
        self.after_review({TST: TEST_JS + "// 补一条\n"})
        self.assertNoFinding(self.check(), "review")

    def test_spot_check_lets_a_doc_change_after_review_pass(self):
        self.after_review({"docs/notes/usage.md": "# 用法\n"})
        self.assertNoFinding(self.check(), "review")

    def test_test_change_after_review_without_spot_check_blocks(self):
        self.after_review({TST: TEST_JS + "// 补一条\n"}, spot=None)
        self.assertFinding(self.check(), "拦", "review", "又改了 " + TST)

    def test_spot_check_does_not_cover_production_code(self):
        self.after_review({TST: TEST_JS + "// 补一条\n", SRC: SRC_JS + "// 顺手改了\n"})
        res = self.check()
        self.assertFinding(res, "拦", "review", "又改了 " + SRC)
        self.assertFalse(res.has("拦", "review", "又改了 " + TST))

    def test_spot_check_does_not_cover_gate_or_rule_files(self):
        for path in ("vitest.config.ts", "conftest.py", "AGENTS.md", "lefthook.yml", ".github/workflows/ci.yml", "package.json"):
            with self.subTest(path=path):
                self.setUp()
                old = self.repo.read(path) if self.repo.exists(path) else ""
                self.after_review({path: old + "\n"})
                self.assertFinding(self.check(), "拦", "review", "又改了 " + path)

    def test_change_after_the_spot_checked_commit_blocks(self):
        self.after_review({TST: TEST_JS + "// 补一条\n"})
        self.feat({TST: TEST_JS + "// 补一条\n// 核对之后又补\n"}, "test: 又改")
        self.assertFinding(self.check(), "拦", "review", "又改了 " + TST)

    def test_spot_check_that_did_not_pass_blocks(self):
        self.after_review({TST: TEST_JS + "// 补一条\n"}, spot="{sha} · 测试里补了一条断言 · 不通过：断言写反了")
        res = self.check()
        self.assertFinding(res, "拦", "review", "结论不是「通过」")
        self.assertFinding(res, "拦", "review", "又改了 " + TST)

    def test_malformed_spot_check_line_blocks(self):
        for spot in ("看过了，通过", "{sha} · 通过", "deadbee · 补了断言 · 通过"):
            with self.subTest(spot=spot):
                self.setUp()
                self.after_review({TST: TEST_JS + "// 补一条\n"}, spot=spot)
                res = self.check()
                self.assertTrue(res.has("拦", "review", "要写成「单点核对：") or res.has("拦", "review", "不在「审过"), res.out)
                self.assertFinding(res, "拦", "review", "又改了 " + TST)

    def test_spot_check_line_before_the_review_record_does_not_count(self):
        c1 = self.impl()
        c2 = self.feat({TST: TEST_JS + "// 补一条\n"}, "test: 小改动")
        self.add_log("单点核对：%s · 补了断言 · 通过\n" % c2[:7] + review_record(c1[:7]))
        self.assertFinding(self.check(), "拦", "review", "又改了 " + TST)

    def test_uncommitted_change_after_review_blocks_locally(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7]))
        self.repo.write(SRC, SRC_JS + "// 没提交的改动\n")
        self.assertFinding(self.check(), "拦", "review", "工作区又改了 src/inv.ts")

    def test_reviewed_commit_not_in_branch_history_blocks(self):
        self.impl()
        self.repo.git("checkout", "-q", "-b", "other", "main")
        self.repo.write("other.txt", "x\n")
        stray = self.repo.commit("stray")
        self.repo.git("checkout", "-q", "feat")
        self.add_log(review_record(stray[:7]))
        self.assertFinding(self.check(), "拦", "review", "不在当前分支的历史里")

    def test_merging_target_branch_after_review_is_ignored(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7]))
        self.repo.git("checkout", "-q", "main")
        self.repo.write("later.ts", "export const later = 1;\n")
        self.repo.commit("main moves on")
        self.repo.git("checkout", "-q", "feat")
        self.repo.git("merge", "-q", "--no-ff", "-m", "merge main", "main")
        self.assertNoFinding(self.check(), "review")

    def test_latest_record_wins(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], verdict="不通过"))
        self.add_log("\n" + review_record(c1[:7], verdict="通过", date="2026-10-22"))
        self.assertNoFinding(self.check(), "review")

    def test_critique_record_is_not_a_code_review(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], heading="挑刺评审"))
        self.assertFinding(self.check(), "拦", "review", "没有新增评审记录")

    def test_critique_record_does_not_hide_a_failing_review(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7], verdict="不通过"))
        self.add_log("\n" + review_record(c1[:7], heading="挑刺评审", date="2026-10-22"))
        self.assertFinding(self.check(), "拦", "review", "不通过")

    def test_docs_only_pr_skips_review(self):
        self.base()
        self.feat({P05: self.plan2(), "docs/a.md": "# a\n"})
        self.assertNoFinding(self.check(), "review")

    def test_lite_spec_does_not_run_review(self):
        r = self.new_repo(tier="lite")
        spec = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))
        for p, t in {"docs/features/login/spec.md": spec, "docs/features/login/plan.md": plan_text(), SRC: SRC_JS}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(SRC, SRC_JS + "// x\n")
        r.write("docs/features/login/plan.md", plan_text(["- [x] 1. a", "- [ ] 2. owner 验收 → 改 Status"]))
        r.commit("work")
        res = r.run()
        self.assertNoFinding(res, "review")
        self.assertClean(res)

    def test_heavy_spec_also_blocks_without_review(self):
        self.impl(spec=spec_text(tier="heavy — 沙箱", status="ready", header_extra=approved()))
        self.assertFinding(self.check(), "拦", "review", "没有 log.md")

    def test_ci_checkout_of_github_merge_commit_reviews_the_pr_head(self):
        c1 = self.impl()
        self.add_log(review_record(c1[:7]))
        feat_tip = self.repo.head()
        self.repo.git("checkout", "-q", "-b", "pr-merge", "main")
        self.repo.git("merge", "-q", "--no-ff", "-m", "Merge pull request", feat_tip)
        env = {"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main", "GITHUB_EVENT_NAME": "pull_request"}
        res = self.check(env=env)
        self.assertNoFinding(res, "review")
        self.assertClean(res)
        # 同样的合并提交里，如果评审之后改了代码，照样拦
        self.repo.git("checkout", "-q", "feat")
        self.feat({SRC: SRC_JS + "// 评审之后又改了\n"}, "fix")
        self.repo.git("checkout", "-q", "-B", "pr-merge", "main")
        self.repo.git("merge", "-q", "--no-ff", "-m", "Merge pull request 2", "feat")
        self.assertFinding(self.check(env=env), "拦", "review", "又改了 src/inv.ts")


# ---------------------------------------------------------------- 重跑提醒
class RerunReminder(StdCase):
    def test_rerun_attempt_warns_for_standard(self):
        self.base()
        self.feat({P05: self.plan2()})
        res = self.check(env={"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main", "GITHUB_RUN_ATTEMPT": "2"})
        self.assertFinding(res, "警", "rerun", "第 2 次重跑")

    def test_first_attempt_is_quiet(self):
        self.base()
        self.feat({P05: self.plan2()})
        res = self.check(env={"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main", "GITHUB_RUN_ATTEMPT": "1"})
        self.assertNoFinding(res, "rerun")

    def test_lite_pr_has_no_rerun_reminder(self):
        r = self.new_repo(tier="lite")
        r.branch("feat")
        r.write("src/a.ts", "export const a = 1;\n")
        r.commit("x")
        res = r.run(env={"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main", "GITHUB_RUN_ATTEMPT": "3"})
        self.assertNoFinding(res, "rerun")


if __name__ == "__main__":
    unittest.main()
