"""突变评审发现的测试缺口（standard 起的检查）：TR1–TR3、TA10、RV1–RV4、RV8、TI1–TI2。
TA1–TA8 在 test_review_fixes.py 里（跳过信号、运行配置、删文件）；这里的断言同样是字面量。"""
import json
import unittest

from helpers import (L05, P05, S05, SRC, SRC_JS, TEST_JS, TST, RepoCase, approved, plan_text, review_text, spec_text, vitest_report)

READY = spec_text(status="ready", header_extra=approved())
PLAN_DONE = plan_text(["- [x] 1. 做完", "- [ ] 2. owner 验收 → 改 Status"])
CFG = {"test_reports": {"test": "reports/vitest.json"}}


class S(RepoCase):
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


class TraceGaps(S):
    def test_failed_plus_skipped_with_none_passed_blocks_outside_the_transition_too(self):  # TR2
        report = vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表 (A)", "failed"), ("05 验收 2: 按月分表 (B)", "skipped")])
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, "reports/vitest.json": report}, config=CFG)
        self.feat(r, {P05: PLAN_DONE})
        res = r.run()
        self.assertIn("拦 trace src/inv.test.ts: 05 验收 2 点名的用例没有一条通过，都被跳过了：05 验收 2: 按月分表 (B)", res.out)
        self.assertEqual(1, res.code)

    def test_an_acceptance_named_only_by_a_report_case_is_not_unnamed(self):  # TR3
        # 仓库里没有任何测试源码；报告里的用例已经点名了验收 1、2
        report = vitest_report([("05 验收 1: 重复发票只算一次", "passed"), ("05 验收 2: 按月分表", "passed")], file="/ci/work/tests/x.spec.ts")
        r = self.make({S05: READY, P05: plan_text(), "reports/vitest.json": report}, config=CFG)
        self.feat(r, {P05: PLAN_DONE})
        res = r.run()
        self.assertNotIn("没有用例点名", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_a_title_in_production_code_does_not_name_an_acceptance(self):  # TR1
        r = self.make({S05: READY, P05: plan_text(), SRC: SRC_JS})
        self.feat(r, {"src/registry.ts": "export const x = [it('05 验收 1: 在生产代码里', () => {}), it('05 验收 2: 同上', () => {})];\n"})
        self.feat(r, {S05: spec_text(status="implemented", header_extra=approved() + "\n" + approved(state="implemented", date="2026-11-01", quote="05 验收通过")),
                      P05: PLAN_DONE})
        self.assertIn("05 验收 1、2 没有用例点名，也没标（人工）/（live）；改成 implemented 前必须补上", r.run().out)


class TamperReasonGaps(S):
    def test_a_reason_from_an_earlier_pr_does_not_cover_this_one(self):  # TA10
        old_log = "## 实施 · 2026-10-01\n测试改动：src/inv.test.ts · 05 验收 1 · 上一次 PR 的理由\n"
        r = self.make({S05: READY, P05: plan_text(), L05: old_log, TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""), P05: PLAN_DONE})
        res = r.run()
        self.assertIn("拦 tamper src/inv.test.ts: 删掉的断言（1 处）比新加的（0 处）多；没写理由", res.out)
        self.assertEqual(1, res.code)

    def test_a_reason_from_an_earlier_pr_does_not_cover_this_one_even_if_this_pr_appends_to_the_log(self):  # TA10
        # 这个 PR 碰了 log.md（追加了一条验收记录），但旧的「测试改动」理由不是这次新增的行
        old_log = "## 实施 · 2026-10-01\n测试改动：src/inv.test.ts · 05 验收 1 · 上一次 PR 的理由\n"
        r = self.make({S05: READY, P05: plan_text(), L05: old_log, TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""), P05: PLAN_DONE,
                      L05: old_log + "\n## 验收 · 2026-10-22\n走了一遍，没问题\n"})
        res = r.run()
        self.assertIn("拦 tamper src/inv.test.ts: 删掉的断言（1 处）比新加的（0 处）多；没写理由", res.out)
        self.assertEqual(1, res.code)

    def test_a_reason_added_in_this_pr_log_does_cover_it(self):  # TA10 对照
        old_log = "## 实施 · 2026-10-01\n测试改动：src/other.test.ts · x · 别的文件\n"
        r = self.make({S05: READY, P05: plan_text(), L05: old_log, TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", ""), P05: PLAN_DONE,
                      L05: old_log + "测试改动：src/inv.test.ts · 05 验收 1 · 空数组断言重复\n"})
        res = r.run()
        self.assertIn("警 tamper src/inv.test.ts:", res.out)
        self.assertNotIn("拦 tamper", res.out)


class ReviewGaps(S):
    def reviewed(self, findings=(), extra_files=None):
        files = {S05: READY, P05: plan_text(), SRC: SRC_JS, TST: TEST_JS}
        files.update(extra_files or {})
        r = self.make(files)
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.feat(r, {L05: review_text(c1[:7], findings)}, "docs: 评审记录")
        return r, c1

    def test_a_merge_from_a_non_target_branch_after_review_blocks(self):  # RV1
        r, c1 = self.reviewed()
        r.git("checkout", "-q", "-b", "side", "main")
        r.write("src/evil.ts", "export const evil = 1;\n")
        r.commit("side work")
        r.git("checkout", "-q", "feat")
        r.git("merge", "-q", "--no-ff", "-m", "merge side", "side")
        res = r.run()
        self.assertIn("拦 review docs/architecture/05-demo/log.md: 审过 %s 之后，提交 " % c1[:7], res.out)
        self.assertIn("又改了 src/evil.ts", res.out)

    def test_changing_other_spec_header_lines_after_review_blocks(self):  # RV2
        for old, new in (("Tier: standard — 测试用", "Tier: heavy — 评审之后偷偷升档"),
                         ("Tier: standard — 测试用", "Tier: standard — 测试用\nChanges: 00 §接口（增补）")):
            with self.subTest(new=new):
                self.setUp()
                r, c1 = self.reviewed()
                self.feat(r, {S05: r.read(S05).replace(old, new)}, "docs: 改页头")
                self.assertIn("又改了 docs/architecture/05-demo/spec.md（只许改 log.md、plan.md、spec 页头的 Status / Approved、总参考的状态列和「以后再说」、重新生成的 docs/README.md）", r.run().out)

    def test_changing_status_and_approved_after_review_is_allowed(self):  # RV2 对照
        r, c1 = self.reviewed()
        impl = spec_text(status="implemented", header_extra=approved() + "\n" + approved(state="implemented", date="2026-11-01", quote="05 验收通过"))
        self.feat(r, {S05: impl, P05: PLAN_DONE.replace("[ ] 2.", "[x] 2.")}, "docs: 验收")
        self.assertNotIn("拦 review", r.run().out)

    def test_changing_any_markdown_other_than_log_and_plan_after_review_blocks(self):  # RV3
        for path in ("docs/notes.md", "docs/architecture/05-demo/decisions.md", "README.md"):
            with self.subTest(path=path):
                self.setUp()
                r, c1 = self.reviewed(extra_files={path: "# 老内容\n"})
                self.feat(r, {path: "# 评审之后改的\n"}, "docs: 又改")
                self.assertIn("又改了 %s（只许改 log.md、plan.md、spec 页头的 Status / Approved、总参考的状态列和「以后再说」、重新生成的 docs/README.md）" % path, r.run().out)

    def test_an_old_record_from_an_earlier_pr_is_not_this_prs_review(self):  # RV4
        r = self.new_repo()
        r.write(S05, READY)
        r.write(P05, plan_text())
        r.write(SRC, SRC_JS)
        c0 = r.commit("first")
        r.write(L05, review_text(c0[:7]))
        r.commit("old review")
        r.branch("feat")
        r.write(SRC, SRC_JS + "// 这个 PR 的新代码\n")
        r.write(P05, PLAN_DONE)
        r.commit("feat")
        res = r.run()
        self.assertIn("拦 review docs/architecture/05-demo/log.md: 本次改动里没有新增评审记录（log.md 里要有「## 评审 · 日期 · 审过 <提交号>」）", res.out)

    def test_a_suggestion_line_without_a_disposition_blocks(self):  # RV8
        r, c1 = self.reviewed(findings=["- [建议] 函数名可以更清楚 · 无证据"])
        res = r.run()
        self.assertIn("拦 review docs/architecture/05-demo/log.md: 发现「函数名可以更清楚 · 无证据」没有处置（已修 <提交号> / 不修： / 交 owner）", res.out)


class TierGaps(S):
    WEAK = TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", "")

    def test_two_specs_take_the_higher_tier_for_tamper(self):  # TI1
        lite = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))
        std = spec_text(title="05 · 示例", tier="standard — x", status="ready", header_extra=approved())
        r = self.make({"docs/features/login/spec.md": lite, "docs/features/login/plan.md": plan_text(),
                       S05: std, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        self.feat(r, {TST: self.WEAK, "docs/features/login/plan.md": PLAN_DONE, P05: PLAN_DONE})
        res = r.run()
        self.assertIn("拦 tamper src/inv.test.ts: 删掉的断言（1 处）比新加的（0 处）多", res.out)
        self.assertIn("档位 standard", res.out.strip().splitlines()[-1])

    def test_lite_plus_heavy_takes_heavy(self):  # TI1
        lite = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))
        heavy = spec_text(title="05 · 示例", tier="heavy — 沙箱", status="ready", header_extra=approved())
        r = self.make({"docs/features/login/spec.md": lite, "docs/features/login/plan.md": plan_text(),
                       S05: heavy, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS}, tier="lite")
        self.feat(r, {TST: self.WEAK, "docs/features/login/plan.md": PLAN_DONE, P05: PLAN_DONE})
        res = r.run()
        self.assertIn("拦 tamper src/inv.test.ts:", res.out)
        self.assertIn("档位 heavy", res.out.strip().splitlines()[-1])

    def test_a_pr_that_only_adds_a_pointer_to_an_old_spec_still_gets_that_specs_tier(self):  # TI2
        old = spec_text(title="00 · 地基", tier="heavy — 沙箱", status="implemented", header_extra=approved(state="implemented", quote="00 验收通过"))
        r = self.make({"docs/architecture/00-foundation/spec.md": old,
                       "docs/architecture/06-next/spec.md": spec_text(title="06 · 下一份", header_extra="Changes: 00 §接口（增补）"),
                       TST: TEST_JS, SRC: SRC_JS}, tier="lite")
        self.feat(r, {"docs/architecture/00-foundation/spec.md": old.replace("Tier: heavy — 沙箱", "Tier: heavy — 沙箱\nChanged by: 06（§接口）"),
                      TST: self.WEAK})
        res = r.run()
        self.assertIn("拦 tamper src/inv.test.ts: 删掉的断言（1 处）比新加的（0 处）多", res.out)
        self.assertIn("档位 heavy", res.out.strip().splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
