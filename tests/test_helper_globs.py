"""helper_globs：测试辅助代码既不算生产代码，也不额外算测试。"""
import unittest

from helpers import PrCase, SRC, SRC_JS, TEST_JS, TST


HELPER = "apps/desktop/evals/checks/support.ts"
COMMENT = "// for the test\n"


class HelperGlobs(PrCase):
    def scan(self, config, files):
        r = self.new_repo(config=config)
        for path in files:
            r.write(path, COMMENT)
        res = r.run("--all", "--report")
        self.assertClean(res)
        return res

    def test_special_case_excludes_helpers_but_still_warns_for_production(self):
        res = self.scan({"helper_globs": ["apps/desktop/evals/**"]}, [HELPER, SRC])
        self.assertEqual([
            "警 special-case src/inv.ts: 生产代码里像是在照顾测试环境：第 1 行 注释「for the test」；列给评审看"
        ], res.lines_of("special-case"), res.dump())

    def test_special_case_without_helper_globs_keeps_existing_behavior(self):
        res = self.scan({}, [HELPER])
        self.assertFinding(res, "警", "special-case", HELPER)

    def test_helper_globs_support_star_globstar_and_question_mark(self):
        paths = [HELPER, "evals/support.ts", "evals/nested/support.ts",
                 "src/testing/tape-conformance.ts", "src/testing/deep/support.ts",
                 "tools/check-a.py", "tools/check-ab.py"]
        res = self.scan({"helper_globs": ["**/evals/**", "src/testing/*.ts", "tools/check-?.py"]}, paths)
        self.assertEqual(2, len(res.lines_of("special-case")), res.dump())
        for path in ("src/testing/deep/support.ts", "tools/check-ab.py"):
            self.assertFinding(res, "警", "special-case", path)

    def test_invalid_helper_globs_fall_back_to_no_exclusions(self):
        for value in (None, True, 7, "**", {"**": True}, [], [None, True, 7, {}, []]):
            with self.subTest(value=value):
                res = self.scan({"helper_globs": value}, [HELPER])
                self.assertFinding(res, "警", "special-case", HELPER)

    def test_mixed_helper_globs_ignore_non_string_entries(self):
        res = self.scan({"helper_globs": [None, True, 7, {}, [], "", "apps/desktop/evals/**"]},
                        [HELPER, SRC])
        self.assertEqual(1, len(res.lines_of("special-case")), res.dump())
        self.assertFinding(res, "警", "special-case", SRC)

    def test_tamper_helper_changes_are_neither_implementation_nor_tests(self):
        # Editing an existing test without weakening it exercises prod_changed's warning suffix.
        # Removing an assertion from a helper must not turn the helper into a tamper input.
        for config, change_prod, suffix in (({}, False, True),
                                          ({"helper_globs": ["apps/desktop/evals/**"]}, False, False),
                                          ({"helper_globs": ["apps/desktop/evals/**"]}, True, True)):
            with self.subTest(config=config, change_prod=change_prod):
                r = self.make({HELPER: TEST_JS, TST: TEST_JS, SRC: SRC_JS}, config=config)
                changes = {HELPER: TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""),
                           TST: TEST_JS + "// clarify the example\n"}
                if change_prod:
                    changes[SRC] = SRC_JS + "export const version = 2;\n"
                self.feat(r, changes)
                res = r.run()
                self.assertClean(res)
                expected = ("警 tamper src/inv.test.ts: 改了目标分支上已有的文件（+1/-0 行），"
                            "没有阻断信号，列给评审看")
                if suffix:
                    expected += "；同一个 PR 也改了实现"
                self.assertEqual([expected], res.lines_of("tamper"), res.dump())


if __name__ == "__main__":
    unittest.main()
