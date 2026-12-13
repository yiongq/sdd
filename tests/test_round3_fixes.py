"""第三轮评审之后修的脚本问题：（平台）验收部分跳过、「交 owner」看所有评审记录、conftest.py 是门禁文件、
登记成 tamper_files 的 .md 不算「只改文档」、lite 的「本项目要点」算规矩、owner 回复的匹配规则。每条断言都是字面量。"""
import os
import unittest

from helpers import (L05, P05, PLAN_DONE, READY, S05, SRC, SRC_JS, TEST_JS, TST, PrCase, approved, core_block, implemented_header,
                     plan_text, review_text, spec_text, vitest_report)


# ---- 1. （平台）验收：点名的用例全部被跳过才只警
class PlatformPartialSkip(PrCase):
    BODY = "\n## 验收标准\n1. 重复发票只算一次\n2. 按月分表（平台：macOS）\n"
    READY_P = spec_text(status="ready", header_extra=approved(), body=BODY)
    IMPL_P = spec_text(status="implemented", header_extra=implemented_header(), body=BODY)
    SRC_TWO = TEST_JS + "it('05 验收 2: 按月分表 b', () => {\n  expect(split(2)).toBe(3);\n});\n"
    BLOCK = ("拦 trace docs/architecture/05-demo/spec.md: 05 验收 2 有用例点名，但测试报告里没有一条通过的用例（没跑、没出现在报告里或失败了）；"
             "改成 implemented 前，每条验收都要有通过的用例")

    def go(self, cases):
        return self.to_implemented(self.SRC_TWO, report=vitest_report(cases), spec=self.READY_P, impl=self.IMPL_P)

    def test_one_failed_and_one_skipped_blocks_at_the_transition(self):
        res = self.go([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "failed"), ("05 验收 2: 按月分表 b", "skipped")])
        self.assertIn(self.BLOCK, res.out)
        self.assertNotIn("都被跳过了", res.out)
        self.assertEqual(1, res.code, res.dump())

    def test_all_skipped_still_only_warns_and_says_so(self):
        res = self.go([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "skipped"), ("05 验收 2: 按月分表 b", "skipped")])
        self.assertIn("警 trace src/inv.test.ts: 05 验收 2 是（平台）验收，点名的用例在这里都被跳过了：05 验收 2: 按月分表、05 验收 2: 按月分表 b；"
                      "请 owner 或在那个平台上的会话确认", res.out)
        self.assertEqual([], res.blocks(), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_one_passed_and_one_skipped_warns_about_the_skipped_one_only(self):
        res = self.go([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "passed"), ("05 验收 2: 按月分表 b", "skipped")])
        self.assertIn("警 trace src/inv.test.ts: 05 验收 2 有 1 条点名的用例被跳过（另有 1 条通过了）：05 验收 2: 按月分表 b", res.out)
        self.assertNotIn("都被跳过了", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_outside_the_transition_a_failed_plus_skipped_platform_acceptance_is_left_to_the_test_job(self):
        report = vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "failed"), ("05 验收 2: 按月分表 b", "skipped")])
        r = self.make({S05: self.READY_P, P05: plan_text(), TST: self.SRC_TWO, "reports/vitest.json": report},
                      config={"test_reports": {"test": "reports/vitest.json"}})
        self.feat(r, {P05: PLAN_DONE})
        res = r.run()
        self.assertEqual([], res.lines_of("trace"), res.dump())
        self.assertEqual(0, res.code, res.dump())


# ---- 2. 「交 owner」看这份 spec 所有的评审记录
class OwnerHandoffAcrossRecords(PrCase):
    B1 = "- [blocker] 越权读取 · 证据：测试修前红 · 交 owner"
    B2 = "- [blocker] 归档目录可写到用户目录之外 · 证据：复现步骤 · 交 owner"
    NOTE = "- [建议] 命名 · 无证据 · 不修：只算建议"
    WARN1 = "[blocker]「越权读取」带着证据，处置是交 owner：结论照写，但不要开自动合并"
    WARN2 = "[blocker]「归档目录可写到用户目录之外」带着证据，处置是交 owner：结论照写，但不要开自动合并"

    def two_records(self, second, between="", after=""):
        """记录 1 有 B1；between 写在两条记录之间；记录 2 是 second；after 写在记录 2 之后。返回 repo。"""
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        log1 = review_text(c1[:7], [self.B1])
        self.feat(r, {L05: log1}, "docs: 评审记录 1")
        c2 = self.feat(r, {SRC: SRC_JS + "// 实现 2\n"}, "fix: 复审改动")
        self.feat(r, {L05: log1 + between + "\n" + review_text(c2[:7], second, date="2026-10-22") + after}, "docs: 评审记录 2")
        return r

    def pending_lines(self, r):
        return [l.strip() for l in r.run("--status").out.splitlines() if "交 owner" in l]

    def test_a_handoff_in_an_older_record_stays_listed_and_stays_warned_about(self):
        r = self.two_records([self.NOTE])
        self.assertEqual(["- 交 owner 还没回（05）：[blocker] 越权读取"], self.pending_lines(r))
        self.assertIn("要你做的（1 条）：", r.run("--status").out)
        res = r.run()
        self.assertEqual(1, len([l for l in res.lines_of("review") if self.WARN1 in l]), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_the_same_finding_listed_again_in_the_later_record_is_listed_once(self):
        r = self.two_records([self.B1])
        self.assertEqual(["- 交 owner 还没回（05）：[blocker] 越权读取"], self.pending_lines(r))
        res = r.run()
        self.assertEqual(1, len([l for l in res.lines_of("review") if self.WARN1 in l]), res.dump())

    def test_a_matching_reply_after_the_later_record_clears_both_places(self):
        r = self.two_records([self.NOTE], after="owner 回复：越权读取 · 「放行，下个 spec 再修」\n")
        res = r.run()
        self.assertEqual([], self.pending_lines(r))
        self.assertNotIn("要你做的", r.run("--status").out)
        self.assertEqual([], [l for l in res.lines_of("review") if "交 owner" in l], res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_all_covers_only_the_records_before_it(self):
        r = self.two_records([self.B2], between="owner 回复：全部 · 「第一轮的都放行」\n")
        self.assertEqual(["- 交 owner 还没回（05）：[blocker] 归档目录可写到用户目录之外"], self.pending_lines(r))
        res = r.run()
        self.assertEqual(1, len([l for l in res.lines_of("review") if "处置是交 owner" in l]), res.dump())
        self.assertEqual(1, len([l for l in res.lines_of("review") if self.WARN2 in l]), res.dump())

    def test_all_after_the_last_record_covers_every_record(self):
        r = self.two_records([self.B2], after="owner 回复：全部 · 「都放行」\n")
        res = r.run()
        self.assertEqual([], self.pending_lines(r))
        self.assertEqual([], [l for l in res.lines_of("review") if "交 owner" in l], res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_a_specific_reply_between_the_records_clears_only_the_older_finding(self):
        r = self.two_records([self.B2], between="owner 回复：越权读取 · 「放行」\n")
        self.assertEqual(["- 交 owner 还没回（05）：[blocker] 归档目录可写到用户目录之外"], self.pending_lines(r))

    def test_a_reply_for_a_finding_in_the_later_record_does_not_clear_the_older_one(self):
        r = self.two_records([self.B2], after="owner 回复：归档目录可写到用户 · 「放行」\n")
        self.assertEqual(["- 交 owner 还没回（05）：[blocker] 越权读取"], self.pending_lines(r))
        res = r.run()
        self.assertEqual(1, len([l for l in res.lines_of("review") if "处置是交 owner" in l]), res.dump())
        self.assertEqual(1, len([l for l in res.lines_of("review") if self.WARN1 in l]), res.dump())


# ---- 6. owner 回复怎么匹配：发现描述去掉标点后的前 8 个字，不到 8 个字就整段
class OwnerReplyMatching(PrCase):
    LONG = "- [blocker] 归档目录可写到用户目录之外 · 证据：测试修前红 · 交 owner"  # 去掉标点后 13 个字，前 8 个是「归档目录可写到用户」
    SHORT = "- [blocker] 越权读取 · 证据：测试修前红 · 交 owner"  # 4 个字，整段是「越权读取」
    LONG_LINE = "- 交 owner 还没回（05）：[blocker] 归档目录可写到用户目录之外"
    SHORT_LINE = "- 交 owner 还没回（05）：[blocker] 越权读取"

    def pending(self, finding, reply):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.feat(r, {L05: review_text(c1[:7], [finding]) + reply + "\n"}, "docs: 评审记录")
        status = [l.strip() for l in r.run("--status").out.splitlines() if "交 owner" in l]
        res = r.run()
        warned = [l for l in res.lines_of("review") if "处置是交 owner" in l]
        self.assertEqual(len(status), len(warned), res.dump())  # 两处的判断一致
        self.assertEqual(0, res.code, res.dump())
        return status

    def test_the_first_eight_characters_are_enough(self):
        self.assertEqual([], self.pending(self.LONG, "owner 回复：归档目录可写到用户 · 「先合」"))

    def test_the_whole_description_is_enough_too(self):
        self.assertEqual([], self.pending(self.LONG, "owner 回复：归档目录可写到用户目录之外 · 「先合」"))

    def test_punctuation_in_the_reply_does_not_matter(self):
        self.assertEqual([], self.pending(self.LONG, "- owner 回复：归档目录，可写到 用户 · 「先合」"))

    def test_only_the_first_four_characters_do_not_match(self):
        self.assertEqual([self.LONG_LINE], self.pending(self.LONG, "owner 回复：归档目录 · 「先合，下个 spec 修」"))

    def test_a_description_shorter_than_eight_characters_is_matched_whole(self):
        self.assertEqual([], self.pending(self.SHORT, "owner 回复：越权读取 · 「放行」"))
        self.assertEqual([self.SHORT_LINE], self.pending(self.SHORT, "owner 回复：越权 · 「放行」"))

    def test_all_has_to_be_the_thing_replied_to_not_a_word_in_the_quote(self):
        self.assertEqual([self.SHORT_LINE], self.pending(self.SHORT, "owner 回复：别的事 · 「全部放行」"))
        self.assertEqual([self.SHORT_LINE], self.pending(self.SHORT, "owner 回复：别的事 · 「全部」"))
        self.assertEqual([], self.pending(self.SHORT, "owner 回复：全部 · 「放行」"))

    def test_the_description_inside_the_quote_is_not_the_reply_target(self):
        self.assertEqual([self.LONG_LINE], self.pending(self.LONG, "owner 回复：别的事 · 「归档目录可写到用户目录之外，先合」"))
        self.assertEqual([self.SHORT_LINE], self.pending(self.SHORT, "owner 回复：别的事 · 「越权读取这条放行」"))


# ---- 3. conftest.py 算门禁文件（测试运行配置）
GATE_TAIL = "：这类 PR 不开自动合并，由 owner 来合；评审包（--review-pack）会列出这处改动"


class ConftestIsAGateFile(PrCase):
    def test_a_conftest_that_excludes_a_test_is_listed_next_to_the_tamper_warning(self):
        base = {S05: READY, P05: plan_text(), SRC: SRC_JS, "tests/test_a.py": "def test_a():\n    assert 1\n", "conftest.py": "X = 1\n"}
        r = self.make(base)
        self.feat(r, {"conftest.py": "X = 1\ncollect_ignore = [\"tests/test_a.py\"]\n", SRC: SRC_JS + "// x\n", P05: PLAN_DONE})
        res = r.run()
        self.assertIn("警 gate-files conftest.py: 改了门禁文件（测试运行配置）" + GATE_TAIL, res.out)
        self.assertIn("警 tamper conftest.py: 改了测试运行配置（+1/-0 行），没有阻断信号，列给评审看", res.out)
        # 没写评审记录，review 拦；这里只看 conftest 那两行出来了
        self.assertEqual(["拦 review docs/architecture/05-demo/log.md: 没有 log.md：说做完之前要有一条独立评审记录"], res.blocks(), res.dump())

    def test_a_conftest_in_any_directory_counts(self):
        for path in ("conftest.py", "tests/conftest.py", "pkg/sub/tests/conftest.py"):
            with self.subTest(path=path):
                self.setUp()
                res = self.weaken(path, "X = 1\n", "X = 2\n", spec=False)
                self.assertIn("警 gate-files %s: 改了门禁文件（测试运行配置）%s" % (path, GATE_TAIL), res.out)
                self.assertEqual(0, res.code, res.dump())

    def test_adding_deleting_and_renaming_one_are_listed_too(self):
        r = self.make({"README.md": "# x\n", "pkg_a/conftest.py": "X = 1\n", "pkg_b/conftest.py": "Y = 1\n"})
        r.git("rm", "-q", "pkg_a/conftest.py")
        r.git("mv", "pkg_b/conftest.py", "pkg_b/conftest.py.bak")
        self.feat(r, {"pkg_c/conftest.py": "Z = 1\n"})
        res = r.run()
        self.assertIn("警 gate-files pkg_c/conftest.py: 新加了门禁文件（测试运行配置）" + GATE_TAIL, res.out)
        self.assertIn("警 gate-files pkg_a/conftest.py: 删掉了门禁文件（测试运行配置）" + GATE_TAIL, res.out)
        self.assertIn("警 gate-files pkg_b/conftest.py.bak: 改名了门禁文件（测试运行配置）" + GATE_TAIL, res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_a_file_that_merely_has_conftest_in_its_name_is_not_one(self):
        r = self.make({"README.md": "# x\n", "docs/conftest.md": "a\n", "tests/my_conftest.py": "a\n"})
        self.feat(r, {"docs/conftest.md": "b\n", "tests/my_conftest.py": "b\n"})
        res = r.run()
        self.assertEqual([], res.lines_of("gate-files"), res.dump())
        self.assertEqual(0, res.code, res.dump())


# ---- 4. 登记成 tamper_files 的文件，只改它的 PR 不算「只改文档」
class RegisteredMarkdownIsNotDocOnly(PrCase):
    CFG = {"tamper_files": ["docs/evals/**"]}
    BASELINE = "# 基线\n\n| 题 | 分 |\n|---|---|\n| a | 0.92 |\n"

    def test_a_pr_that_only_changes_a_registered_markdown_baseline_runs_tamper(self):
        r = self.make({SRC: SRC_JS, "docs/evals/baseline.md": self.BASELINE}, config=self.CFG)
        self.feat(r, {"docs/evals/baseline.md": self.BASELINE.replace("0.92", "0.41")})
        res = r.run()
        self.assertIn("警 tamper docs/evals/baseline.md: 改了目标分支上已有的文件（+1/-1 行），没有阻断信号，列给评审看", res.out)
        self.assertTrue(res.out.strip().splitlines()[-1].startswith("spec-check 汇总 · 档位 lite（没动 spec，按 lite 列检查；项目默认 standard） · tamper 按 standard 档 · "),
                        res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_renaming_a_registered_markdown_file_away_runs_tamper_too(self):
        r = self.make({SRC: SRC_JS, "docs/evals/baseline.md": self.BASELINE}, config=self.CFG)
        os.makedirs(r.path("docs/old"))
        r.git("mv", "docs/evals/baseline.md", "docs/old/baseline.md")
        self.feat(r, {})
        res = r.run()
        self.assertIn("tamper 按 standard 档", res.out.strip().splitlines()[-1], res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_other_markdown_changes_are_still_doc_only(self):
        r = self.make({SRC: SRC_JS, "docs/evals/baseline.md": self.BASELINE, "docs/notes.md": "a\n"}, config=self.CFG)
        self.feat(r, {"docs/notes.md": "b\n"})
        res = r.run()
        self.assertEqual([], res.lines_of("tamper"), res.dump())
        self.assertNotIn("tamper 按", res.out.strip().splitlines()[-1], res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_without_the_registration_the_same_change_is_doc_only(self):
        r = self.make({SRC: SRC_JS, "docs/evals/baseline.md": self.BASELINE})
        self.feat(r, {"docs/evals/baseline.md": self.BASELINE.replace("0.92", "0.41")})
        res = r.run()
        self.assertEqual([], res.lines_of("tamper"), res.dump())
        self.assertNotIn("tamper 按", res.out.strip().splitlines()[-1], res.dump())


# ---- 5. lite 的硬规矩写在 AGENTS.md 的「本项目要点」里
LITE_AGENTS = ("# 测试项目\n\n一句话。\n不做：x\n\n" + core_block("lite") + "\n## 本项目要点\n- 说做完之前跑：npm test\n"
               "- 常规 PR 的目标分支是 `main`；改了门禁文件的 PR 不开自动合并，等 owner 合\n- 不许删用户目录里的文件（没自动化，靠评审）\n")


class LiteRuleSection(PrCase):
    def run_edit(self, new_text):
        r = self.make({"AGENTS.md": LITE_AGENTS, SRC: SRC_JS}, tier="lite")
        self.feat(r, {"AGENTS.md": new_text}, "chore: 精简")
        return r.run()

    def test_deleting_a_rule_in_the_lite_template_layout_is_listed(self):
        res = self.run_edit(LITE_AGENTS.replace("- 不许删用户目录里的文件（没自动化，靠评审）\n", ""))
        self.assertIn("警 tamper AGENTS.md: 「本项目要点」里有 1 行被删或改掉了：「- 不许删用户目录里的文件（没自动化，靠评审）」；"
                      "删改或放宽这类规矩要 owner 点名批准，提交说明写 `规则改动：哪条 · 为什么 · 「原话」`", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_loosening_half_a_sentence_counts(self):
        res = self.run_edit(LITE_AGENTS.replace("；改了门禁文件的 PR 不开自动合并，等 owner 合", ""))
        self.assertIn("警 tamper AGENTS.md: 「本项目要点」里有 1 行被删或改掉了：「- 常规 PR 的目标分支是 `main`；改了门禁文件的 PR 不开自动合并…」；", res.out)

    def test_adding_a_line_or_editing_outside_the_section_is_not_listed(self):
        res = self.run_edit(LITE_AGENTS.replace("一句话。", "改过的一句话。") + "- 新的一条。（没自动化，靠评审）\n")
        self.assertEqual([], res.lines_of("tamper"), res.dump())
        self.assertEqual(0, res.code, res.dump())


if __name__ == "__main__":
    unittest.main()
