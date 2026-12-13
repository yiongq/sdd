"""突变评审发现的测试缺口（完整性类检查）：ST2–ST4、AP1–AP3、PA1–PA4、FR1–FR2、LR1–LR3、TD1、LO1–LO2、NU1。
每条测试对应一个当时存活的突变，断言都写成字面量。"""
import unittest

from helpers import RepoCase, approved, load_module, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
S00 = "docs/architecture/00-foundation/spec.md"
S06 = "docs/architecture/06-next/spec.md"
IMPL00 = spec_text(title="00 · 地基", status="implemented", header_extra=approved(state="implemented", quote="00 验收通过"))


class G(RepoCase):
    def on_main(self, files):
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")

    def on_feat(self, files, msg="work"):
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit(msg)

    def check(self, *a, **kw):
        return self.repo.run(*a, **kw)


class StatusGaps(G):
    def test_superseded_by_an_existing_spec_has_no_status_finding(self):  # ST2
        for ref in ("06", "[06-next](../06-next/spec.md)"):
            with self.subTest(ref=ref):
                self.setUp()
                self.on_main({S05: spec_text(), S06: spec_text(title="06 · 下一份", header_extra="Changes: 05（取代）")})
                self.on_feat({S05: spec_text(status="superseded by " + ref)})
                self.assertEqual([], self.check().lines_of("status"))

    def test_invalid_status_of_an_untouched_old_spec_still_blocks(self):  # ST3
        self.on_main({S05: spec_text(status="done")})
        self.on_feat({"README.md": "# x\n"})
        res = self.check()
        self.assertIn("拦 status docs/architecture/05-demo/spec.md: Status 值「done」不合法，只认 draft / ready / implemented / superseded by <ref>", res.out)

    def test_deleting_the_plan_of_a_ready_spec_blocks(self):  # ST4
        self.on_main({S05: spec_text(status="ready", header_extra=approved()), P05: plan_text()})
        self.repo.git("rm", "-q", P05)
        self.repo.commit("rm plan")
        res = self.check()
        self.assertIn("拦 status docs/architecture/05-demo/spec.md: Status 是 ready，但同目录没有 plan.md", res.out)


class ApprovalGaps(G):
    def test_a_new_spec_written_straight_as_ready_needs_approved(self):  # AP1
        self.on_main({})
        self.on_feat({S05: spec_text(status="ready", header_extra=""), P05: plan_text()})
        res = self.check()
        self.assertIn("拦 approval docs/architecture/05-demo/spec.md: Status 改成 ready，但没有同时新增 Approved: 行（日期、逐字原话、出处）", res.out)

    def test_a_new_spec_written_straight_as_implemented_needs_approved(self):  # AP1
        self.on_main({})
        self.on_feat({S05: spec_text(status="implemented", header_extra="")})
        self.assertIn("拦 approval docs/architecture/05-demo/spec.md: Status 改成 implemented，但没有同时新增 Approved: 行", self.check().out)

    def test_digits_inside_longer_numbers_do_not_name_the_spec(self):  # AP2
        for quote in ("2005 年的计划，改 ready", "105 号方案改 ready", "5000 改 ready"):
            with self.subTest(quote=quote):
                self.setUp()
                self.on_main({S05: spec_text(), P05: plan_text()})
                self.on_feat({S05: spec_text(status="ready", header_extra=approved(quote=quote))})
                self.assertIn("拦 approval docs/architecture/05-demo/spec.md: 原话「%s」没点名这份 spec（要有编号 05、目录名或标题）" % quote, self.check().out)

    def test_every_weak_word_is_reported_as_not_an_approval(self):  # AP3
        for quote in ("继续", "开工", "好", "好的", "可以", "行", "ok", "都按推荐", "按推荐", "全部按推荐"):
            with self.subTest(quote=quote):
                self.setUp()
                self.on_main({S05: spec_text(), P05: plan_text()})
                self.on_feat({S05: spec_text(status="ready", header_extra=approved(quote=quote))})
                self.assertIn("原话「%s」不算批准（要点名是哪份，比如「05 改 ready」）" % quote, self.check().out)


class PairsGaps(G):
    def test_changes_and_changed_by_must_name_the_same_section(self):  # PA1
        self.on_main({S00: IMPL00})
        self.on_feat({S00: IMPL00.replace("Tier: standard — 测试用", "Tier: standard — 测试用\nChanged by: 05（§验收标准）"),
                      S05: spec_text(header_extra="Changes: 00 §接口（增补）")})
        res = self.check()
        self.assertIn("拦 pairs docs/architecture/05-demo/spec.md: Changes: 00 没有对应：00 的页头缺 Changed by: 05（§接口）", res.out)
        self.assertIn("拦 pairs docs/architecture/00-foundation/spec.md: Changed by: 05 没有对应：05 的页头缺 Changes: 00", res.out)

    def test_supersede_must_point_back_at_this_spec(self):  # PA2
        self.on_main({S00: IMPL00, S06: spec_text(title="06 · 下一份")})
        self.on_feat({S00: IMPL00.replace("Status: implemented", "Status: superseded by 06"),
                      S05: spec_text(header_extra="Changes: 00（取代）")})
        res = self.check()
        self.assertIn("拦 pairs docs/architecture/05-demo/spec.md: 写了 Changes: 00（取代），但 00 的 Status 不是 superseded by 05", res.out)

    def test_superseded_by_needs_a_supersede_kind_on_the_other_side(self):  # PA3
        self.on_main({S00: IMPL00})
        old = IMPL00.replace("Status: implemented", "Status: superseded by 05").replace("Tier: standard — 测试用", "Tier: standard — 测试用\nChanged by: 05（§接口）")
        self.on_feat({S00: old, S05: spec_text(header_extra="Changes: 00 §接口（增补）")})
        res = self.check()
        self.assertIn("拦 pairs docs/architecture/00-foundation/spec.md: Status: superseded by 05，但 05 的页头缺 Changes: 00（取代）", res.out)

    def test_legacy_markdown_link_to_a_missing_spec_still_blocks(self):  # PA4
        self.on_main({})
        self.on_feat({S05: spec_text(header_extra="Amends: [99-gone](../99-gone/spec.md) §接口")})
        res = self.check()
        self.assertIn("拦 pairs docs/architecture/05-demo/spec.md: Changes 指向的 [99-gone](../99-gone/spec.md) 不存在", res.out)


class FrozenGaps(G):
    def test_deleting_an_implemented_spec_blocks(self):  # FR1
        self.on_main({S05: IMPL00.replace("00 · 地基", "05 · 示例")})
        self.repo.git("rm", "-q", S05)
        self.repo.commit("rm")
        res = self.check()
        self.assertIn("拦 frozen docs/architecture/05-demo/spec.md: implemented 的 spec 被删除了；要改就新写一份 spec", res.out)
        self.assertEqual(1, res.code)

    def test_removing_an_existing_changed_by_line_blocks(self):  # FR2
        old = IMPL00.replace("Tier: standard — 测试用", "Tier: standard — 测试用\nChanged by: 06（§接口）")
        self.on_main({S00: old, S06: spec_text(title="06 · 下一份", header_extra="Changes: 00 §接口（增补）")})
        self.on_feat({S00: IMPL00})
        res = self.check()
        self.assertIn("拦 frozen docs/architecture/00-foundation/spec.md: implemented 的 spec 页头被改动", res.out)

    def test_editing_an_existing_changed_by_line_blocks(self):  # FR2
        old = IMPL00.replace("Tier: standard — 测试用", "Tier: standard — 测试用\nChanged by: 06（§接口）")
        self.on_main({S00: old, S06: spec_text(title="06 · 下一份", header_extra="Changes: 00 §接口（增补）")})
        self.on_feat({S00: old.replace("06（§接口）", "06（§别的节）")})
        self.assertIn("拦 frozen docs/architecture/00-foundation/spec.md: implemented 的 spec 页头被改动", self.check().out)


class LineRefGaps(G):
    def test_long_extensions_are_caught(self):  # LR1
        f = load_module().find_line_refs
        for ref in ("package.json:9", "ci.yaml:3", "index.html:9", "app.swift:5", "Main.java:88", "styles.scss:14", "README.md:2"):
            with self.subTest(ref=ref):
                self.assertEqual([ref], f("见 " + ref, []))

    def test_json_line_ref_in_a_spec_blocks_end_to_end(self):  # LR1
        self.on_main({S05: spec_text()})
        self.on_feat({S05: spec_text() + "\n配置在 settings.json:12\n"})
        self.assertIn("「settings.json:12」", self.check().out)

    def test_decisions_md_is_checked(self):  # LR2
        self.on_main({S05: spec_text(), "docs/architecture/05-demo/decisions.md": "# 决策卡\n"})
        self.on_feat({"docs/architecture/05-demo/decisions.md": "# 决策卡\n\n### D1 · x\n照 spec.md:47 办\n"})
        res = self.check()
        self.assertIn("拦 line-refs docs/architecture/05-demo/decisions.md: 第 4 行有行号引用「spec.md:47」", res.out)

    def test_plan_md_is_checked(self):  # LR3
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.on_feat({P05: plan_text() + "\n参考 spec.md:47\n"})
        res = self.check()
        self.assertIn("拦 line-refs docs/architecture/05-demo/plan.md: 第 ", res.out)
        self.assertIn("「spec.md:47」", res.out)


class RepoStateGaps(G):
    def test_a_todo_file_the_pr_did_not_touch_still_blocks(self):  # TD1
        self.on_main({"TODO.md": "- 早就在 main 上\n"})
        self.on_feat({"README.md": "# x\n"})
        res = self.check()
        self.assertIn("拦 todo-files TODO.md:", res.out)
        self.assertEqual(1, res.code)

    def test_leftovers_only_look_at_added_lines(self):  # LO1
        self.on_main({"docs/a.md": "# a\n{{sdd:老占位}}\n"})
        self.on_feat({"docs/a.md": "# a\n{{sdd:老占位}}\n新加的一行没问题\n"})
        self.assertEqual([], self.check().lines_of("leftovers"))

    def test_a_generation_note_in_the_middle_of_a_markdown_line_is_caught(self):  # LO2
        self.on_main({})
        self.on_feat({"docs/a.md": "# a\n正文接着写 <!-- sdd-note: 忘了删 -->\n"})
        res = self.check()
        self.assertIn("拦 leftovers docs/a.md: 第 2 行还留着模板的生成说明（sdd-note），产物里要删掉", res.out)

    def test_a_duplicate_number_against_a_directory_already_on_main_blocks(self):  # NU1
        self.on_main({"docs/architecture/05-a/spec.md": spec_text(title="05 · a")})
        self.on_feat({"docs/architecture/05-b/spec.md": spec_text(title="05 · b")})
        res = self.check()
        self.assertIn("拦 numbering docs/architecture: 编号 05 重复：05-a、05-b", res.out)


if __name__ == "__main__":
    unittest.main()
