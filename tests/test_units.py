"""纯函数的单元测试：解析、匹配、对比。期望值全是字面量。"""
import unittest

from helpers import load_module


class Parsing(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    # -- Status / Tier --
    def test_parse_status_value(self):
        p = self.m.parse_status_value
        self.assertEqual(("draft", None), p("draft"))
        self.assertEqual(("ready", None), p("Ready"))
        self.assertEqual(("implemented", None), p("implemented (2026-10-09)"))
        self.assertEqual(("superseded", "05"), p("superseded by 05"))
        self.assertEqual(("superseded", "[05-x](../05-x/spec.md)"), p("superseded by [05-x](../05-x/spec.md)"))
        self.assertEqual(("invalid", None), p("done"))
        self.assertEqual(("invalid", None), p("draftish"))

    def test_tier_of_value(self):
        t = self.m.tier_of_value
        self.assertEqual("standard", t("standard — 改了导出文件格式"))
        self.assertEqual("lite", t("lite - 小改"))
        self.assertEqual("heavy", t("Heavy"))
        self.assertIsNone(t("medium — x"))
        self.assertIsNone(t(None))

    # -- 页头条目 --
    def test_split_entries_respects_brackets(self):
        e = self.m.split_entries("00 §A（增补：甲；乙）；[01-x](../01-x/spec.md) §B（替换）；02（取代）")
        self.assertEqual(["00 §A（增补：甲；乙）", "[01-x](../01-x/spec.md) §B（替换）", "02（取代）"], e)

    def test_parse_ref_entry_forms(self):
        p = self.m.parse_ref_entry
        d = p("00 §HostAdapter（增补：HostFs.stat）")
        self.assertEqual(("00", "HostAdapter", "增补"), (d["ref"], d["section"], d["kind"]))
        d = p("00（取代）")
        self.assertEqual(("00", None, "取代"), (d["ref"], d["section"], d["kind"]))
        d = p("05（§HostAdapter）")
        self.assertEqual(("05", "HostAdapter", None), (d["ref"], d["section"], d["kind"]))
        d = p("[02-agent-loop](../02-agent-loop/spec.md)（2026-09-25：HostAdapter 增加 policy 成员）")
        self.assertEqual("[02-agent-loop](../02-agent-loop/spec.md)", d["ref"])
        self.assertIsNone(d["section"])
        d = p("[00-foundation](../00-foundation/spec.md) §HostAdapter、§本地持久化布局、§国际化（裁决 D4）")
        self.assertEqual("HostAdapter", d["section"], "老写法一条里列了好几节，取第一节")
        d = p("00 §对 02 的修补「设置卡」（替换：换成新卡）")
        self.assertEqual(("对 02 的修补「设置卡」", "替换"), (d["section"], d["kind"]))
        d = p("00 §X", default_kind="替换")
        self.assertEqual("替换", d["kind"])

    def test_heading_matches(self):
        h = self.m.heading_matches
        self.assertTrue(h("HostAdapter", "HostAdapter"))
        self.assertTrue(h("HostAdapter", "HostAdapter 与技术选型"))
        self.assertTrue(h("HostAdapter", "HostAdapter（宿主适配器）"))
        self.assertTrue(h("HostAdapter", "HostAdapter(host)"))
        self.assertFalse(h("Host", "HostAdapter"))
        self.assertFalse(h("HostAdapter", "The HostAdapter"))

    def test_header_stops_at_first_h2(self):
        lines = ["# 05 · 示例", "", "Status: ready", "Tier: heavy — 沙箱", "", "## 背景", "Status: draft"]
        title, entries, end = self.m.parse_header(lines, {})
        self.assertEqual("05 · 示例", title)
        self.assertEqual([("status", "ready"), ("tier", "heavy — 沙箱")], [(e.key, e.value) for e in entries])
        self.assertEqual(5, end)

    def test_header_aliases(self):
        lines = ["# x", "Amends: 00 §A", "Amended by: 05", "Supersedes in part: 00 §B", "Owner: me"]
        aliases = self.m.header_alias_map({"header_aliases": {"Supersedes in part": "Changes（替换）"}})
        _, entries, _ = self.m.parse_header(lines, aliases)
        self.assertEqual([("changes", None), ("changed by", None), ("changes", "替换")], [(e.key, e.default_kind) for e in entries])

    # -- 验收、plan、log --
    def test_parse_acceptance(self):
        lines = ["## 验收标准", "1. 甲", "   续行（人工）", "2、乙（live）", "7a. 子编号不算", "- 列表不算", "3. 丙", "", "## 开放问题", "4. 不在这一节"]
        acc, found = self.m.parse_acceptance(lines)
        self.assertTrue(found)
        self.assertEqual([1, 2, 3], [n for n, _ in acc])
        self.assertEqual("manual", self.m.acceptance_tag(acc[0][1]))
        self.assertEqual("live", self.m.acceptance_tag(acc[1][1]))
        self.assertIsNone(self.m.acceptance_tag(acc[2][1]))

    def test_acceptance_tags_accept_both_bracket_widths(self):
        t = self.m.acceptance_tag
        self.assertEqual("manual", t("看一眼 (人工)"))
        self.assertEqual("manual", t("看一眼（人工）"))
        self.assertEqual("live", t("真连 (live)"))
        self.assertEqual("live", t("真连（LIVE）"))

    def test_plan_steps_and_waiting_for_owner(self):
        plan = self.m.Plan("# p\n\n## 步骤\n- [x] 1. 甲\n  - [x] 1.1 子步\n- [ ] 2. owner 验收 → 改 Status\n\n## Open\n- [ ] 不是步骤\n")
        self.assertEqual(3, len(plan.steps))
        self.assertEqual("1.1", plan.steps[1].num)
        self.assertTrue(plan.waiting_for_owner())
        plan2 = self.m.Plan("## 步骤\n- [ ] 1. 甲\n- [ ] 2. owner 验收 → 改 Status\n")
        self.assertFalse(plan2.waiting_for_owner())
        self.assertTrue(plan2.pending())
        self.assertFalse(self.m.Plan("## 步骤\n- [x] 1. 甲\n").pending())

    def test_plan_fields(self):
        plan = self.m.Plan("## 当前 / 需要你\n当前：做 3\n需要你：批 ready\n")
        self.assertEqual("批 ready", plan.field("需要你"))
        self.assertEqual("做 3", plan.field("当前"))
        self.assertIsNone(plan.field("交接"))

    def test_review_records_only_match_review_headings(self):
        log = self.m.Log("## 实施 · 2026-10-20\n x\n## 评审 · 2026-10-21 · 审过 a1b2c3d\n结论：通过\n突变：1 个\n"
                         "- [major] 甲 · 证据：t · 已修 e4f5a6b\n## 挑刺评审 · 2026-10-19 · 审过 1111111\n结论：通过\n")
        recs = log.reviews()
        self.assertEqual(1, len(recs))
        self.assertEqual(("a1b2c3d", "2026-10-21", "通过"), (recs[0].sha, recs[0].date, recs[0].verdict()))
        self.assertTrue(recs[0].has_mutation_line())
        self.assertEqual([("major", "甲 · 证据：t · 已修 e4f5a6b")], recs[0].findings())

    def test_finding_dispositions(self):
        d = self.m.finding_disposition
        self.assertEqual("已修", d("甲 · 证据：x · 已修 e4f5a6b，已复审"))
        self.assertEqual("不修", d("甲 · 无证据 · 不修：只算建议"))
        self.assertEqual("不修", d("甲 · 无证据 · 不修:半角冒号"))
        self.assertEqual("交 owner", d("甲 · 证据：x · 交 owner"))
        self.assertIsNone(d("甲 · 证据：x"))
        self.assertIsNone(d("甲 · 证据：x · 已修"))
        self.assertEqual("已修", d("描述里有 · 点号 · 证据：x · 已修 e4f5a6b"))

    def test_log_line_items(self):
        log = self.m.Log("测试改动：src/a.test.ts · 05 验收 1 · 为什么 · 还有\n- 测试作者提交：a1b2c3d\n撤销突变 M2：等价\n- 撤销突变 M3：代码已删\n")
        self.assertEqual([(1, "src/a.test.ts", "05 验收 1", "为什么 · 还有")], log.test_changes())
        self.assertEqual(["a1b2c3d"], log.test_author_commits())
        self.assertEqual({"M2", "M3"}, log.revoked())

    def test_mutant_block_parsing(self):
        log = self.m.Log("### 突变 M3 · 04 验收 7 · 门禁 test\n文件：src/policy.ts\n原文：\n```\nif (isPrivateHost(url)) return deny(url);\n```\n"
                         "改成：\n```\nif (false) return deny(url);\n```\n\n### 突变 M4 · 04 验收 8 · 门禁 test:unit\n文件：`a.py`\n原文：\n```python\nx = 1\n```\n改成：\n```\n```\n")
        ms = log.mutants()
        self.assertEqual(["M3", "M4"], [m.id for m in ms])
        self.assertEqual(("src/policy.ts", "if (isPrivateHost(url)) return deny(url);", "if (false) return deny(url);", "test"),
                         (ms[0].path, ms[0].original, ms[0].replacement, ms[0].gate))
        self.assertEqual(("a.py", "x = 1", "", "test:unit"), (ms[1].path, ms[1].original, ms[1].replacement, ms[1].gate))

    def test_wait_items_only_bullets(self):
        text = "### 待回流 skill\n\n说明里的 `- ` 不算\n\n- 条目一\n- 条目二\n\n（暂无）\n\n## 下一节\n- 别的\n"
        self.assertEqual(["条目一", "条目二"], self.m.parse_wait_items(text))
        self.assertEqual([], self.m.parse_wait_items("### 待回流 skill\n\n（暂无）\n"))


class Matching(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_find_line_refs(self):
        f = lambda s, aliases=(): self.m.find_line_refs(s, list(aliases))
        self.assertEqual(["spec.md:47"], f("见 spec.md:47"))
        self.assertEqual(["src/a/b.ts:120"], f("在 src/a/b.ts:120 处"))
        self.assertEqual(["a.py:3-9"], f("a.py:3-9"))
        self.assertEqual(["02:983"], f("02:983"))
        self.assertEqual(["02:30-45"], f("02:30-45"))
        self.assertEqual(["M6:614"], f("M6:614", ["M6"]))
        self.assertEqual([], f("M6:614"))
        self.assertEqual([], f("07:02"))
        self.assertEqual([], f("10:30-11:30"))
        self.assertEqual([], f("http://localhost:3000/x 和 https://a.io:8443"))
        self.assertEqual([], f("a1b2c3d:src/foo.ts:12"))
        self.assertEqual([], f("example.com:8080"))
        self.assertEqual([], f("127.0.0.11:8080"))
        self.assertEqual([], f("02:30"), "已知漏洞：当成时间放过去")

    def test_glob_to_re(self):
        g = lambda pat, path: bool(self.m.glob_to_re(pat).match(path))
        self.assertTrue(g("**/*.test.*", "src/a/inv.test.ts"))
        self.assertTrue(g("**/*.test.*", "inv.test.ts"))
        self.assertFalse(g("**/*.test.*", "src/test.ts"))
        self.assertTrue(g("**/tests/**", "pkg/tests/a.py"))
        self.assertTrue(g("**/tests/**", "tests/a.py"))
        self.assertFalse(g("**/tests/**", "src/attests/a.py"))
        self.assertTrue(g("docs/*/spec.md", "docs/x/spec.md"))
        self.assertFalse(g("docs/*/spec.md", "docs/x/y/spec.md"))
        self.assertTrue(g("**/test_*.py", "a/b/test_x.py"))
        self.assertTrue(g("**/__snapshots__/**", "src/__snapshots__/a.snap"))

    def test_diff_texts(self):
        added, removed = self.m.diff_texts("a\nb\nc\n", "a\nB\nc\nd\n")
        self.assertEqual([(2, "B"), (4, "d")], added)
        self.assertEqual([(2, "b")], removed)
        self.assertEqual(([(1, "x"), (2, "y")], []), self.m.diff_texts(None, "x\ny\n"))
        self.assertEqual(([], [(1, "x")]), self.m.diff_texts("x\n", None))
        self.assertEqual(([], []), self.m.diff_texts("same\n", "same\n"))

    def test_fence_lines(self):
        lines = ["a", "```py", "b", "```", "c", "~~~", "d", "~~~", "e"]
        self.assertEqual({2, 3, 4, 6, 7, 8}, self.m.fence_lines(lines))
        self.assertEqual({1, 2, 3, 4}, self.m.fence_lines(["````", "```", "x", "````"]), "长围栏里的短围栏不结束它")

    def test_strip_punct(self):
        s = self.m.strip_punct
        self.assertEqual("继续", s("继续！"))
        self.assertEqual("都按推荐", s("都 按 推荐。"))
        self.assertEqual("ok", s("OK!"))

    def test_name_regex_and_numbers(self):
        class S(object):
            id, name, num = "04", "04-sandbox", "04"

        rx = self.m.name_regex(S())
        n = lambda t: sorted(self.m.named_numbers(rx, t))
        self.assertEqual([7], n("04 验收 7: 沙箱拒绝内网"))
        self.assertEqual([7, 8], n("04 验收 7、8: 两条"))
        self.assertEqual([40], n("04 验收 40 (routes): x"))
        self.assertEqual([3], n("test_04_验收_3"))
        self.assertEqual([5], n("04-sandbox 验收 5"))
        self.assertEqual([], n("验收 7"))
        self.assertEqual([], n("2004 验收 7"))
        self.assertEqual([], n("05 验收 7"))

        class F(object):
            id, name, num = "custom-vendors", "custom-vendors", None

        rx2 = self.m.name_regex(F())
        self.assertEqual([3], sorted(self.m.named_numbers(rx2, "def test_custom_vendors_验收_3(self):")))
        self.assertEqual([4], sorted(self.m.named_numbers(rx2, "custom-vendors 验收 4")))

    def test_case_numbers_prefer_own_title(self):
        class S(object):
            id, name, num = "04", "04-sandbox", "04"

        rx = self.m.name_regex(S())
        c = self.m.Case("04 验收 7、8 04 验收 9: x", "f", "passed", title="04 验收 9: x")
        self.assertEqual({9}, self.m.case_numbers(rx, c))
        c2 = self.m.Case("04 验收 7 沙箱 拒绝内网", "f", "passed", title="拒绝内网")
        self.assertEqual({7}, self.m.case_numbers(rx, c2), "自己的标题没点名，才看外层 describe")

    def test_module_order_and_defaults(self):
        self.assertEqual(["roadmap", "architecture", "index", "decisions", "evidence", "critique", "matrix", "replace", "notes"], self.m.MODULE_ORDER)
        self.assertEqual({"lite": 3000, "standard": 15000, "heavy": 25000}, self.m.DEFAULT_LIMITS["spec_chars"])
        self.assertEqual({"lite": 3000, "standard": 10000, "heavy": 30000}, self.m.DEFAULT_LIMITS["plan_chars"])
        self.assertEqual({"lite": 40, "standard": 200, "heavy": 200}, self.m.DEFAULT_LIMITS["agents_lines"])
        self.assertEqual(24 * 1024, self.m.DEFAULT_LIMITS["agents_bytes"]["standard"])
        self.assertEqual(600, self.m.DEFAULT_LIMITS["line_chars"])
        self.assertEqual(40, self.m.DEFAULT_LIMITS["intro_lines"])


if __name__ == "__main__":
    unittest.main()
