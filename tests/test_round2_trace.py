"""第二轮评审之后的 trace 补丁：多种语言的用例名、注释不算点名、（平台）验收、
「改成 implemented」的判断只看之前不是 implemented 的 spec。每条断言都是字面量。"""
import unittest

from helpers import (P05, PLAN_DONE, READY, S05, SRC, SRC_JS, TEST_JS, TST, PrCase, approved, implemented_header, load_module, plan_text,
                     spec_text, vitest_report)

LITE_06 = "# 06 · 补充\n\nStatus: draft\nTier: lite — 小\nChanges: 05 §验收标准（增补）\n\n## 做什么\n补一条。\n"

GO = ("package inv\n\n"
      "// func Test_05_验收_9(t *testing.T) {}\n"
      "func Test_05_验收_1(t *testing.T) {\n"
      "\tt.Run(\"05 验收 2: 按月分表\", func(t *testing.T) {})\n"
      "\tt.Run(`05 验收 3: 原始字符串`, func(t *testing.T) {})\n"
      "\t// t.Run(\"05 验收 8: 注释\", nil)\n"
      "}\n"
      "/* func Test_05_验收_7(t *testing.T) {} */\n")
RUST = ("// #[test]\n// fn test_05_验收_9() {}\n"
        "#[test]\nfn test_05_验收_1() {}\n\n"
        "#[tokio::test]\n#[should_panic]\nasync fn test_05_验收_2() {}\n\n"
        "fn helper_05_验收_7() {}\n")
KOTLIN = ("class InvTest {\n  // @Test fun `05 验收 9 注释`() {}\n  @Test fun `05 验收 1 重复只算一次`() {}\n"
          "  @DisplayName(\"05 验收 2: 按月分表\")\n  @Test fun monthly() {}\n}\n")
JAVA = "class InvTest {\n  @Test\n  @DisplayName(\"05 验收 1: 重复发票只算一次\")\n  void dedupes() {}\n  // @DisplayName(\"05 验收 9\")\n}\n"
CSHARP = ("public class InvTests {\n  // [Fact(DisplayName = \"05 验收 9\")]\n  [Fact(DisplayName = \"05 验收 1: c\")] public void X() {}\n"
          "  [DisplayName(\"05 验收 2\")] public async Task Test_05_验收_3() {}\n}\n")
SWIFT = "// @Test(\"05 验收 9\")\n@Test(\"05 验收 1: s\") func x() {}\nfunc test05验收2() {}\n"
RUBY = "# it \"05 验收 9\" do\ndescribe \"05 验收 1\" do\n  it '05 验收 2: x' do\n  end\n  context \"c\" do\n  end\nend\n"


class TitlesPerLanguage(unittest.TestCase):
    def titles(self, path, text):
        return sorted(load_module().test_titles(path, text))

    def test_go(self):
        self.assertEqual(["05 验收 2: 按月分表", "05 验收 3: 原始字符串", "Test_05_验收_1"], self.titles("pkg/inv_test.go", GO))

    def test_rust_only_counts_functions_marked_as_tests(self):
        self.assertEqual(["test_05_验收_1", "test_05_验收_2"], self.titles("tests/inv.rs", RUST))

    def test_kotlin_backtick_names_and_display_names(self):
        self.assertEqual(["05 验收 1 重复只算一次", "05 验收 2: 按月分表", "monthly"], self.titles("src/InvTest.kt", KOTLIN))

    def test_junit_display_name(self):
        self.assertEqual(["05 验收 1: 重复发票只算一次", "dedupes"], self.titles("src/InvTest.java", JAVA))

    def test_csharp_display_name(self):
        self.assertEqual(["05 验收 1: c", "05 验收 2", "Test_05_验收_3", "X"], self.titles("tests/InvTests.cs", CSHARP))

    def test_swift_testing_title_and_xctest_function(self):
        self.assertEqual(["05 验收 1: s", "test05验收2", "x"], self.titles("Tests/InvTests.swift", SWIFT))

    def test_rspec_it_and_describe(self):
        self.assertEqual(["05 验收 1", "05 验收 2: x", "c"], self.titles("spec/inv_spec.rb", RUBY))

    def test_a_file_with_only_comments_has_no_titles(self):
        cases = [("a_test.go", "// func Test_05_验收_9(t *testing.T) {}\n/* t.Run(\"05 验收 8\", nil) */\n"),
                 ("a.rs", "// #[test]\n// fn test_05_验收_9() {}\n"), ("A.kt", "// @Test fun `05 验收 9`() {}\n"),
                 ("A.java", "/* @DisplayName(\"05 验收 9\") */\n"), ("A.cs", "// [Fact(DisplayName = \"05 验收 9\")]\n"),
                 ("A.swift", "// @Test(\"05 验收 9\")\n"), ("a_spec.rb", "# it \"05 验收 9\" do\n"),
                 ("x.php", "// function test_05_验收_9() {}\n"), ("x.sh", "# function test_05_验收_9\n")]
        for path, text in cases:
            with self.subTest(path=path):
                self.assertEqual([], load_module().test_titles(path, text))

    def test_other_languages_fall_back_to_function_names(self):
        self.assertEqual(["test_05_验收_1"], load_module().test_titles("x.php", "function test_05_验收_1() {}\n// function test_05_验收_9() {}\n"))
        self.assertEqual(["t_05_验收_2"], load_module().test_titles("x.sh", "# function t_05_验收_9\nfunction t_05_验收_2 {\n}\n"))


class JsTitleEdges(unittest.TestCase):
    def test_every_js_family_extension_is_read(self):
        for ext in (".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".ts", ".tsx"):
            with self.subTest(ext=ext):
                self.assertEqual(["05 验收 1: a"], load_module().test_titles("src/x.test" + ext, "it('05 验收 1: a', () => {});\n"))

    def test_an_escaped_quote_inside_a_title_does_not_swallow_the_next_title(self):
        text = "it('05 验收 1: it\\'s ok // see', () => {});\nit('05 验收 2: b', () => {});\n"
        self.assertEqual(["05 验收 1: it\\'s ok // see", "05 验收 2: b"], load_module().test_titles("a.test.ts", text))

    def test_a_quote_inside_a_regex_does_not_hide_the_comment_on_the_next_line(self):
        text = "const re = /'/;\n// it('05 验收 2: 注释掉的', () => {});\nit('05 验收 1: 真的', () => {});\n"
        self.assertEqual(["05 验收 1: 真的"], load_module().test_titles("a.test.ts", text))

    def test_calls_that_merely_end_in_it_or_test_are_not_titles(self):
        text = ("await submit('05 验收 2: 表单提交');\nemit('05 验收 3: x');\nconst r = latest('05 验收 4');\n"
                "attest('05 验收 5');\nit('05 验收 1: 真的', () => {});\n")
        self.assertEqual(["05 验收 1: 真的"], load_module().test_titles("a.test.ts", text))

    def test_python_titles_skip_comments_and_keep_async_and_classes(self):
        text = ("# def test_05_验收_9(self):\nclass TestInv:\n    def test_05_验收_1(self):\n        pass\n\n"
                "    async def test_05_验收_2(self):\n        pass\n")
        self.assertEqual(["TestInv", "test_05_验收_1", "test_05_验收_2"], sorted(load_module().test_titles("tests/test_a.py", text)))


class TagForms(unittest.TestCase):
    def test_platform_tag_forms(self):
        tag = load_module().acceptance_tag
        for text in ("按月分表（平台）", "按月分表（平台：macOS）", "按月分表(平台: Linux)", "按月分表（ 平台 ）", "按月分表（平台：Windows 和 Linux）"):
            with self.subTest(text=text):
                self.assertEqual("platform", tag(text))

    def test_words_that_only_contain_the_word_are_not_tags(self):
        tag = load_module().acceptance_tag
        for text in ("支持多平台", "（平台化）后再看", "平台", "（跨平台）"):
            with self.subTest(text=text):
                self.assertIsNone(tag(text))

    def test_the_older_tags_still_win(self):
        tag = load_module().acceptance_tag
        self.assertEqual("manual", tag("看一眼（人工）（平台）"))
        self.assertEqual("live", tag("连一次（live）"))


class TraceInOtherLanguages(PrCase):
    FILES = [("pkg/inv_test.go", "package inv\n\nfunc Test_05_验收_1(t *testing.T) {}\nfunc TestX(t *testing.T) {\n\tt.Run(\"05 验收 2: 按月分表\", func(t *testing.T) {})\n}\n"),
             ("src/InvTest.kt", "class InvTest {\n  @Test fun `05 验收 1 重复`() {}\n  @DisplayName(\"05 验收 2: 按月\") @Test fun m() {}\n}\n"),
             ("src/InvTest.java", "class InvTest {\n  @DisplayName(\"05 验收 1: a\") void a() {}\n  @DisplayName(\"05 验收 2: b\") void b() {}\n}\n"),
             ("Tests/InvTests.swift", "@Test(\"05 验收 1: a\") func a() {}\n@Test(\"05 验收 2: b\") func b() {}\n"),
             ("spec/inv_spec.rb", "describe '05 验收 1: a' do\nend\nit \"05 验收 2: b\" do\nend\n"),
             ("tests/inv.rs", "#[test]\nfn test_05_验收_1() {}\n#[test]\nfn test_05_验收_2() {}\n"),
             ("src/inv.test.js", TEST_JS), ("src/inv.test.mjs", TEST_JS)]

    def test_titles_in_each_language_name_the_acceptances_at_the_transition(self):
        for path, text in self.FILES:
            with self.subTest(path=path):
                self.setUp()
                res = self.to_implemented(text, test_path=path)
                self.assertEqual([], [l for l in res.blocks() if " trace " in l], res.dump())
                self.assertEqual(0, res.code, res.dump())

    def test_a_commented_out_title_does_not_name_the_acceptance(self):
        go = "package inv\n\nfunc Test_05_验收_1(t *testing.T) {}\n// func Test_05_验收_2(t *testing.T) {}\n"
        res = self.to_implemented(go, test_path="pkg/inv_test.go")
        self.assertIn("拦 trace docs/architecture/05-demo/spec.md: 05 验收 2 没有用例点名，也没标（人工）/（live）；改成 implemented 前必须补上", res.out)
        self.assertEqual(1, res.code)

    def test_a_js_family_file_with_a_missing_title_blocks(self):
        for path in ("src/inv.test.js", "src/inv.test.jsx", "src/inv.test.mjs", "src/inv.test.cjs"):
            with self.subTest(path=path):
                self.setUp()
                src = TEST_JS.replace("it('05 验收 2: 按月分表'", "it('第二条'")
                res = self.to_implemented(src, test_path=path)
                self.assertIn("拦 trace docs/architecture/05-demo/spec.md: 05 验收 2 没有用例点名", res.out)


class PlatformAcceptance(PrCase):
    BODY = "\n## 验收标准\n1. 重复发票只算一次\n2. 按月分表（平台：macOS）\n3. 手工看一眼（人工）\n"
    READY_P = spec_text(status="ready", header_extra=approved(), body=BODY)
    IMPL_P = spec_text(status="implemented", header_extra=implemented_header(), body=BODY)

    def go(self, cases, **kw):
        return self.to_implemented(TEST_JS, report=vitest_report(cases), spec=self.READY_P, impl=self.IMPL_P, **kw)

    def test_all_skipped_platform_cases_only_warn_even_at_the_transition(self):
        res = self.go([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "skipped")])
        self.assertIn("警 trace src/inv.test.ts: 05 验收 2 是（平台）验收，点名的用例在这里都被跳过了：05 验收 2: 按月分表；请 owner 或在那个平台上的会话确认", res.out)
        self.assertEqual([], [l for l in res.blocks() if " trace " in l], res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_the_same_skip_on_an_untagged_acceptance_blocks(self):
        body = self.BODY.replace("（平台：macOS）", "")
        res = self.to_implemented(TEST_JS, report=vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "skipped")]),
                                  spec=spec_text(status="ready", header_extra=approved(), body=body),
                                  impl=spec_text(status="implemented", header_extra=implemented_header(), body=body))
        self.assertIn("拦 trace src/inv.test.ts: 05 验收 2 点名的用例没有一条通过，都被跳过了：05 验收 2: 按月分表", res.out)

    def test_a_platform_acceptance_still_needs_a_named_case(self):
        src = TEST_JS.replace("it('05 验收 2: 按月分表'", "it('第二条'")
        res = self.to_implemented(src, spec=self.READY_P, impl=self.IMPL_P)
        self.assertIn("拦 trace docs/architecture/05-demo/spec.md: 05 验收 2 没有用例点名，也没标（人工）/（live）；改成 implemented 前必须补上", res.out)

    def test_a_failed_platform_case_is_not_excused(self):
        res = self.go([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "failed")])
        self.assertIn("05 验收 2 有用例点名，但测试报告里没有一条通过的用例", res.out)
        self.assertEqual(1, res.code)

    def test_status_lists_platform_items_for_the_owner(self):
        r = self.make({S05: self.READY_P, P05: plan_text(["- [x] 1. 做完", "- [ ] 2. owner 验收 → 改 Status"]), TST: TEST_JS})
        res = r.run("--status")
        self.assertIn("（人工）（live）（平台）条目，要 owner 亲自看、在场，或由在那个平台上的会话确认：", res.out)
        self.assertIn("  （平台）验收 2：按月分表", res.out)
        self.assertIn("  （人工）验收 3：手工看一眼", res.out)


class TransitionOnlyFromAnotherStatus(PrCase):
    def test_touching_the_header_of_an_already_implemented_spec_is_not_the_transition(self):
        # 05 早就是 implemented，验收 2 没有用例点名；这个 PR 只是给页头补一行 Changed by（和 06 成对）
        src = TEST_JS.replace("it('05 验收 2: 按月分表'", "it('第二条'")
        files = {S05: spec_text(status="implemented", header_extra=implemented_header()), P05: PLAN_DONE, TST: src, SRC: SRC_JS}
        r = self.make(files)
        impl = spec_text(status="implemented", header_extra=implemented_header() + "\nChanged by: 06（§验收标准）")
        self.feat(r, {S05: impl, P05: PLAN_DONE + "\n补一行\n", "docs/architecture/06-more/spec.md": LITE_06})
        res = r.run()
        self.assertEqual([], [l for l in res.blocks() if " trace " in l], res.dump())
        self.assertIn("警 trace docs/architecture/05-demo/spec.md: 05 验收 2 没有用例点名，也没标（人工）/（live）", res.out)
        self.assertNotIn("改成 implemented 前必须补上", res.out)


class AbsentVersusFailed(PrCase):
    def test_outside_the_transition_a_failed_only_acceptance_gets_no_not_found_warning(self):
        report = vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "failed")])
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, "reports/vitest.json": report}, config={"test_reports": {"test": "reports/vitest.json"}})
        self.feat(r, {P05: PLAN_DONE})
        res = r.run()
        self.assertNotIn("报告里找不到它", res.out)
        self.assertEqual([], res.blocks(), res.dump())


if __name__ == "__main__":
    unittest.main()
