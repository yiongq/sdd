"""完整性类和格式类的「拦」检查：status、approval、pairs、frozen、line-refs、todo-files、leftovers、numbering。
每个检查：埋雷（故意放一个违规，必须在正确的级别被抓到）+ 干净（不该误报）。"""
import json
import unittest

from helpers import RepoCase, approved, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
S00 = "docs/architecture/00-foundation/spec.md"


class IntegrityCase(RepoCase):
    def on_main(self, files):
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")

    def on_feat(self, files, msg="work"):
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit(msg)

    def check(self, *args):
        return self.repo.run(*args)


class StatusCheck(IntegrityCase):
    def test_bad_status_value_blocks(self):
        self.on_main({})
        self.on_feat({S05: spec_text(status="done")})
        res = self.check()
        self.assertFinding(res, "拦", "status", "Status 值「done」不合法")
        self.assertEqual(1, res.code, res.dump())

    def test_missing_status_line_blocks(self):
        self.on_main({})
        self.on_feat({S05: "# 05 · 示例\n\nTier: standard — x\n\n## 给你看的一页\n做什么：x\n"})
        self.assertFinding(self.check(), "拦", "status", "没有 Status 行")

    def test_new_spec_without_tier_blocks(self):
        self.on_main({})
        self.on_feat({S05: spec_text(tier="")})
        self.assertFinding(self.check(), "拦", "status", "缺 Tier")

    def test_invalid_tier_value_blocks(self):
        self.on_main({})
        self.on_feat({S05: spec_text(tier="medium — x")})
        self.assertFinding(self.check(), "拦", "status", "Tier 值")

    def test_old_spec_without_tier_is_not_flagged(self):
        self.on_main({S05: spec_text(tier="")})
        self.on_feat({"README.md": "# x\n"})
        self.assertNoFinding(self.check(), "status")

    def test_superseded_by_missing_spec_blocks(self):
        self.on_main({})
        self.on_feat({S05: spec_text(status="superseded by 99")})
        self.assertFinding(self.check(), "拦", "status", "superseded by 99 指向的 spec 不存在")

    def test_ready_without_plan_blocks(self):
        self.on_main({})
        self.on_feat({S05: spec_text(status="ready", header_extra=approved())})
        self.assertFinding(self.check(), "拦", "status", "没有 plan.md")

    def test_clean_draft_spec(self):
        self.on_main({})
        self.on_feat({S05: spec_text()})
        res = self.check()
        self.assertNoFinding(res, "status")
        self.assertClean(res)

    def test_status_blocks_in_lite_too(self):
        r = self.new_repo(tier="lite")
        r.branch("feat")
        r.write("docs/features/login/spec.md", spec_text(title="login", status="done", tier="lite — 小改"))
        r.commit("x")
        self.assertFinding(r.run(), "拦", "status", "不合法")


class ApprovalCheck(IntegrityCase):
    def ready_change(self, header_extra, plan=True):
        self.on_main({S05: spec_text(), P05: plan_text()})
        files = {S05: spec_text(status="ready", header_extra=header_extra)}
        self.on_feat(files)
        return self.check()

    def test_no_approved_line_blocks(self):
        self.assertFinding(self.ready_change(""), "拦", "approval", "没有同时新增 Approved")

    def test_weak_quote_blocks(self):
        for quote in ("继续", "开工", "好", "都按推荐", "OK", "继续！", "全部 按推荐"):
            with self.subTest(quote=quote):
                self.setUp()
                res = self.ready_change(approved(quote=quote))
                self.assertFinding(res, "拦", "approval", "不算批准")

    def test_quote_not_naming_the_spec_blocks(self):
        self.assertFinding(self.ready_change(approved(quote="这个可以上了")), "拦", "approval", "没点名这份 spec")

    def test_quote_naming_another_spec_blocks(self):
        self.assertFinding(self.ready_change(approved(quote="06 改 ready")), "拦", "approval", "没点名")

    def test_bad_date_blocks(self):
        self.assertFinding(self.ready_change(approved(date="2026-13-45")), "拦", "approval", "不是 YYYY-MM-DD")

    def test_malformed_line_blocks(self):
        self.assertFinding(self.ready_change("Approved: ready 2026-10-20 05 改 ready"), "拦", "approval", "格式不对")

    def test_state_mismatch_blocks(self):
        self.assertFinding(self.ready_change(approved(state="implemented")), "拦", "approval", "对不上")

    def test_missing_source_blocks(self):
        self.assertFinding(self.ready_change("Approved: ready · 2026-10-20 · 「05 改 ready」 · "), "拦", "approval", "缺出处")

    def test_valid_approval_by_number_title_or_dirname(self):
        for quote in ("05 改 ready", "示例 改 ready", "05-demo 可以开工", "批准 05"):
            with self.subTest(quote=quote):
                self.setUp()
                res = self.ready_change(approved(quote=quote))
                self.assertNoFinding(res, "approval")
                self.assertClean(res)

    def test_title_alias_in_parentheses_counts_as_naming(self):
        self.on_main({S05: spec_text(title="05 · 示例（Alpha）"), P05: plan_text()})
        self.on_feat({S05: spec_text(title="05 · 示例（Alpha）", status="ready", header_extra=approved(quote="Alpha 开工"))})
        self.assertNoFinding(self.check(), "approval")

    def test_implemented_also_needs_approval(self):
        self.on_main({S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(["- [x] 1. 做完"])})
        self.on_feat({S05: spec_text(status="implemented", header_extra=approved())})
        res = self.check()
        self.assertFinding(res, "拦", "approval", "没有同时新增 Approved")  # 旧的 ready 行不能当 implemented 的批准
        self.setUp()
        self.on_main({S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(["- [x] 1. 做完"])})
        self.on_feat({S05: spec_text(status="implemented",
                                     header_extra=approved() + "\n" + approved(state="implemented", date="2026-11-01", quote="05 验收通过，改 implemented"))})
        self.assertNoFinding(self.check(), "approval")

    def test_status_unchanged_needs_no_new_approval(self):
        self.on_main({S05: spec_text(status="ready", header_extra=approved()), P05: plan_text()})
        self.on_feat({P05: plan_text(["- [x] 1. 做完", "- [ ] 2. owner 验收 → 改 Status"])})
        self.assertNoFinding(self.check(), "approval")

    def test_staged_mode_checks_head_to_index(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.repo.write(S05, spec_text(status="ready", header_extra=approved(quote="继续")))
        self.repo.stage(S05)
        res = self.repo.run("--staged")
        self.assertFinding(res, "拦", "approval", "不算批准")
        self.assertEqual(1, res.code)


class PairsCheck(IntegrityCase):
    OLD = spec_text(title="00 · 地基", status="implemented", header_extra=approved(state="implemented", quote="00 验收通过"))
    OLD_BY_05 = spec_text(title="00 · 地基", status="implemented",
                          header_extra=approved(state="implemented", quote="00 验收通过") + "\nChanged by: 05（§HostAdapter）")
    OLD_DIR = "docs/architecture/00-foundation/"

    def new05(self, changes):
        return spec_text(title="05 · 示例", header_extra="Changes: " + changes)

    def test_changes_without_changed_by_blocks(self):
        self.on_main({S00: self.OLD})
        self.on_feat({S05: self.new05("00 §HostAdapter（增补）")})
        self.assertFinding(self.check(), "拦", "pairs", "页头缺 Changed by: 05")

    def test_changes_with_matching_changed_by_is_clean(self):
        self.on_main({S00: self.OLD})
        self.on_feat({S05: self.new05("00 §HostAdapter（增补）"), S00: self.OLD_BY_05})
        res = self.check()
        self.assertNoFinding(res, "pairs")
        self.assertNoFinding(res, "frozen")

    def test_changed_by_without_changes_blocks(self):
        self.on_main({S00: self.OLD, S05: spec_text()})
        self.on_feat({S00: self.OLD_BY_05})
        self.assertFinding(self.check(), "拦", "pairs", "页头缺 Changes: 00")

    def test_changes_target_missing_blocks(self):
        self.on_main({})
        self.on_feat({S05: self.new05("77 §X（增补）")})
        self.assertFinding(self.check(), "拦", "pairs", "指向的 77 不存在")

    def test_supersede_needs_status_on_old_spec(self):
        self.on_main({S00: self.OLD})
        self.on_feat({S05: self.new05("00（取代）")})
        self.assertFinding(self.check(), "拦", "pairs", "Status 不是 superseded by 05")

    def test_supersede_pair_is_clean(self):
        self.on_main({S00: self.OLD})
        old = self.OLD.replace("Status: implemented", "Status: superseded by 05")
        self.on_feat({S05: self.new05("00（取代）"), S00: old})
        res = self.check()
        self.assertNoFinding(res, "pairs")
        self.assertNoFinding(res, "frozen")

    def test_superseded_without_changes_on_new_spec_blocks(self):
        self.on_main({S00: self.OLD, S05: spec_text()})
        self.on_feat({S00: self.OLD.replace("Status: implemented", "Status: superseded by 05")})
        self.assertFinding(self.check(), "拦", "pairs", "页头缺 Changes: 00（取代）")

    def test_replace_without_module_blocks_and_with_module_passes(self):
        self.on_main({S00: self.OLD})
        self.on_feat({S05: self.new05("00 §HostAdapter（替换：换成新接口）"), S00: self.OLD_BY_05})
        self.assertFinding(self.check(), "拦", "pairs", "没开逐条替换模块")
        r2 = self.new_repo(config={"modules": {"replace": {"scope": "表现层"}}})
        r2.write(S00, self.OLD)
        r2.commit("base")
        r2.branch("feat")
        r2.write(S05, self.new05("00 §HostAdapter（替换：换成新接口）"))
        r2.write(S00, self.OLD_BY_05)
        r2.commit("x")
        self.assertNoFinding(r2.run(), "pairs")

    def test_legacy_amends_aliases_pair_up(self):
        self.on_main({S00: self.OLD.replace("Status: implemented", "Status: implemented\nAmended by: [05-demo](../05-demo/spec.md)（2026-10-01：加了字段）")})
        self.on_feat({S05: spec_text(header_extra="Amends: [00-foundation](../00-foundation/spec.md) §HostAdapter——只增不改")})
        self.assertNoFinding(self.check(), "pairs")

    def test_legacy_amends_prose_fragments_are_not_taken_as_refs(self):
        self.on_main({S00: self.OLD.replace("Status: implemented", "Status: implemented\nAmended by: [05-demo](../05-demo/spec.md)（2026-10-01：加了字段）")})
        legacy = ("Amends: [00-foundation](../00-foundation/spec.md) §HostAdapter 与 §技术选型——只增不改，按 amend 规则；"
                  "不属纯粹只增的在后者第 2 条说明；碰到旧文字的条目在 X")
        self.on_feat({S05: spec_text(header_extra=legacy)})
        self.assertNoFinding(self.check(), "pairs")

    def test_canonical_changes_with_unknown_target_still_blocks(self):
        self.on_main({})
        self.on_feat({S05: spec_text(header_extra="Changes: 不属纯粹只增的 §X（增补）")})
        self.assertFinding(self.check(), "拦", "pairs", "不存在")

    def test_header_aliases_from_config(self):
        r = self.new_repo(config={"header_aliases": {"Supersedes in part": "Changes（替换）"}, "modules": {"replace": True}})
        r.write(S00, self.OLD)
        r.commit("base")
        r.branch("feat")
        r.write(S05, spec_text(header_extra="Supersedes in part: 00 §HostAdapter"))
        r.commit("x")
        self.assertFinding(r.run(), "拦", "pairs", "页头缺 Changed by: 05")  # 别名被认成 Changes，所以要求成对


class FrozenCheck(IntegrityCase):
    IMPL = spec_text(title="05 · 示例", status="implemented", header_extra=approved(state="implemented", quote="05 验收通过"))

    def test_changing_body_of_implemented_spec_blocks(self):
        self.on_main({S05: self.IMPL})
        self.on_feat({S05: self.IMPL.replace("汇总按月分表", "汇总按季度分表")})
        res = self.check()
        self.assertFinding(res, "拦", "frozen", "正文被改动")
        self.assertEqual(1, res.code)

    def test_changing_header_line_blocks(self):
        self.on_main({S05: self.IMPL})
        self.on_feat({S05: self.IMPL.replace("Tier: standard — 测试用", "Tier: heavy — 偷偷升档")})
        self.assertFinding(self.check(), "拦", "frozen", "页头被改动")

    def test_rolling_back_status_blocks(self):
        self.on_main({S05: self.IMPL, P05: plan_text()})
        self.on_feat({S05: self.IMPL.replace("Status: implemented", "Status: ready")})
        self.assertFinding(self.check(), "拦", "frozen")

    def test_adding_changed_by_is_allowed(self):
        self.on_main({S05: self.IMPL, "docs/architecture/06-next/spec.md": spec_text(title="06 · 下一个", header_extra="Changes: 05 §接口（增补）")})
        self.on_feat({S05: self.IMPL.replace("Tier: standard — 测试用", "Tier: standard — 测试用\nChanged by: 06（§接口）")})
        self.assertNoFinding(self.check(), "frozen")

    def test_marking_superseded_is_allowed(self):
        self.on_main({S05: self.IMPL})
        self.on_feat({S05: self.IMPL.replace("Status: implemented", "Status: superseded by 06")})
        self.assertNoFinding(self.check(), "frozen")

    def test_ready_spec_may_be_edited(self):
        ready = spec_text(status="ready", header_extra=approved())
        self.on_main({S05: ready, P05: plan_text()})
        self.on_feat({S05: ready.replace("汇总按月分表", "汇总按周分表")})
        self.assertNoFinding(self.check(), "frozen")

    def test_decisions_and_plan_are_not_frozen(self):
        self.on_main({S05: self.IMPL, P05: plan_text(), "docs/architecture/05-demo/decisions.md": "# d\n"})
        self.on_feat({P05: plan_text(["- [x] 1. a"]), "docs/architecture/05-demo/decisions.md": "# d\n### D1 · x\n"})
        self.assertNoFinding(self.check(), "frozen")

    def test_staged_frozen_uses_head_state(self):
        self.on_main({S05: self.IMPL})
        self.repo.write(S05, self.IMPL.replace("汇总按月分表", "汇总按季度分表"))
        self.repo.stage(S05)
        res = self.repo.run("--staged")
        self.assertFinding(res, "拦", "frozen")


class LineRefsCheck(IntegrityCase):
    def refs(self, line, path=S05):
        self.on_main({S05: spec_text()})
        base = spec_text()
        self.on_feat({path: base + "\n" + line + "\n"} if path == S05 else {path: line + "\n"})
        return self.check()

    def test_path_with_extension_and_line_blocks(self):
        for line in ("见 spec.md:47 那一节", "实现在 src/a/b.ts:120", "参考 `plan.md:9`"):
            with self.subTest(line=line):
                self.setUp()
                self.assertFinding(self.refs(line), "拦", "line-refs")

    def test_doc_number_line_patterns_block(self):
        for line in ("照 02:983 的写法", "见 02:30-45 一带", "03:1200"):
            with self.subTest(line=line):
                self.setUp()
                self.assertFinding(self.refs(line), "拦", "line-refs")

    def test_registered_alias_blocks(self):
        r = self.new_repo(config={"line_ref_aliases": ["M6", "总参考"]})
        r.write(S05, spec_text())
        r.commit("base")
        r.branch("feat")
        r.write(S05, spec_text() + "\n依 M6:614 办，另见 总参考:12\n")
        r.commit("x")
        res = r.run()
        self.assertFinding(res, "拦", "line-refs", "M6:614")

    def test_unregistered_alias_is_not_flagged(self):
        self.assertNoFinding(self.refs("依 M6:614 办"), "line-refs")

    def test_allowed_forms_pass(self):
        for line in ("会议 07:02 开始", "时段 10:30-11:30", "访问 http://localhost:3000/a 看看", "https://example.com:8443/x",
                     "固定在 a1b2c3d4:src/foo.ts:12", "服务在 example.com:8080", "版本 v1.2:30"):
            with self.subTest(line=line):
                self.setUp()
                self.assertNoFinding(self.refs(line), "line-refs")

    def test_known_hole_two_digit_pair_is_accepted(self):
        self.assertNoFinding(self.refs("02:30"), "line-refs")  # 设计里写明接受这个漏洞

    def test_fenced_code_block_is_exempt(self):
        self.assertNoFinding(self.refs("```\nsee spec.md:47\n```"), "line-refs")

    def test_only_added_lines_are_checked(self):
        self.on_main({S05: spec_text() + "\n老文档里有 spec.md:47\n"})
        self.on_feat({S05: spec_text() + "\n老文档里有 spec.md:47\n新增一行没问题\n"})
        self.assertNoFinding(self.check(), "line-refs")

    def test_log_md_is_not_checked(self):
        self.on_main({S05: spec_text()})
        self.on_feat({"docs/architecture/05-demo/log.md": "## 实施 · 2026-10-20\n证据 src/a.test.ts:12\n"})
        self.assertNoFinding(self.check(), "line-refs")

    def test_agents_md_is_checked(self):
        self.on_main({})
        self.on_feat({"AGENTS.md": self.repo.read("AGENTS.md") + "\n看 docs/x.md:3\n"})
        self.assertFinding(self.check(), "拦", "line-refs")


class TodoFilesCheck(IntegrityCase):
    def test_tracked_todo_and_tasks_files_block(self):
        self.on_main({})
        self.on_feat({"TODO.md": "- x\n", "docs/Tasks.md": "- y\n"})
        res = self.check()
        self.assertFinding(res, "拦", "todo-files", "TODO.md")
        self.assertFinding(res, "拦", "todo-files", "docs/Tasks.md")

    def test_todo_allow_lets_it_through(self):
        r = self.new_repo(config={"todo_allow": ["TODO.md"]})
        r.branch("feat")
        r.write("TODO.md", "- x\n")
        r.commit("x")
        self.assertNoFinding(r.run(), "todo-files")

    def test_clean_repo(self):
        self.on_main({})
        self.on_feat({"docs/notes.md": "# n\n"})
        self.assertNoFinding(self.check(), "todo-files")


class LeftoversCheck(IntegrityCase):
    def put(self, path, text):
        self.on_main({})
        self.on_feat({path: text})
        return self.check()

    def test_unfilled_placeholder_blocks(self):
        self.assertFinding(self.put("docs/features/x/spec.md", spec_text(title="x", body="\n## 做什么\n{{sdd:what}}\n")),
                           "拦", "leftovers", "{{sdd:what}}")

    def test_md_generation_note_blocks(self):
        res = self.put("docs/features/x/spec.md", spec_text(title="x", body="\n## 做什么\n<!-- sdd-note: 这里写什么 -->\n做点事\n"))
        self.assertFinding(res, "拦", "leftovers", "sdd-note")

    def test_yaml_whole_line_note_blocks(self):
        res = self.put("lefthook.yml", "# sdd-note: 提交时跑哪几项\npre-commit:\n  jobs: []\n")
        self.assertFinding(res, "拦", "leftovers", "lefthook.yml")

    def test_indented_yaml_note_blocks(self):
        res = self.put(".github/workflows/ci.yml", "jobs:\n  e2e:\n    # sdd-note: e2e 是可选的\n    runs-on: ubuntu-latest\n")
        self.assertFinding(res, "拦", "leftovers", "sdd-note")

    def test_makefile_note_blocks(self):
        self.assertFinding(self.put("Makefile", "# sdd-note: 先写成占位\ntest:\n\t@echo ok\n"), "拦", "leftovers")

    def test_placeholder_in_yaml_blocks(self):
        self.assertFinding(self.put(".github/workflows/ci.yml", "on:\n  push:\n    branches: [{{sdd:branches}}]\n"), "拦", "leftovers")

    def test_github_expressions_are_not_placeholders(self):
        res = self.put(".github/workflows/ci.yml", "concurrency:\n  group: ci-${{ github.ref }}\n  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n")
        self.assertNoFinding(res, "leftovers")

    def test_placeholder_in_fenced_code_block_is_exempt(self):
        res = self.put("docs/guide.md", "# g\n\n```\n{{sdd:name}}\n<!-- sdd-note: x -->\n```\n\n~~~\n{{sdd:other}}\n~~~\n")
        self.assertNoFinding(res, "leftovers")

    def test_placeholder_in_inline_code_is_still_a_leftover(self):
        # 模板里的 `{{sdd:pr_target}}` 就是写在行内反引号里的，没填也要抓
        res = self.put("CONTRIBUTING.md", "# c\n\n- 目标分支是 `{{sdd:pr_target}}`。\n")
        self.assertFinding(res, "拦", "leftovers", "{{sdd:pr_target}}")

    def test_unstamped_marker_hash_placeholder_blocks(self):
        res = self.put("AGENTS.md", "# P\n\n<!-- sdd:core v=2.0.0 tier=standard hash={{sdd:hash}} -->\nx\n<!-- /sdd:core -->\n")
        self.assertFinding(res, "拦", "leftovers", "AGENTS.md")

    def test_spec_check_itself_is_skipped(self):
        res = self.put(".sdd/spec-check.py", "PLACEHOLDER = '{{sdd:name}}'\n")
        self.assertNoFinding(res, "leftovers")

    def test_leftovers_block_in_lite(self):
        r = self.new_repo(tier="lite")
        r.branch("feat")
        r.write("docs/features/x/spec.md", spec_text(title="x", tier="lite — 小", body="\n## 做什么\n{{sdd:what}}\n"))
        r.commit("x")
        self.assertFinding(r.run(), "拦", "leftovers")


class NumberingCheck(IntegrityCase):
    def test_duplicate_two_digit_number_blocks(self):
        self.on_main({})
        self.on_feat({"docs/architecture/05-a/spec.md": spec_text(title="05 · a"), "docs/architecture/05-b/spec.md": spec_text(title="05 · b")})
        self.assertFinding(self.check(), "拦", "numbering", "编号 05 重复")

    def test_unique_numbers_are_clean(self):
        self.on_main({})
        self.on_feat({"docs/architecture/05-a/spec.md": spec_text(title="05 · a"), "docs/architecture/06-b/spec.md": spec_text(title="06 · b")})
        self.assertNoFinding(self.check(), "numbering")

    def test_not_checked_when_roadmap_is_off(self):
        r = self.new_repo(tier="lite")
        r.branch("feat")
        r.write("docs/architecture/05-a/spec.md", spec_text(title="05 · a", tier="lite — x"))
        r.write("docs/architecture/05-b/spec.md", spec_text(title="05 · b", tier="lite — x"))
        r.commit("x")
        self.assertNoFinding(r.run(), "numbering")

    def test_roadmap_module_can_be_added_to_lite_via_config(self):
        r = self.new_repo(tier="lite", config={"modules": ["roadmap"]})
        r.branch("feat")
        r.write("docs/architecture/05-a/spec.md", spec_text(title="05 · a", tier="lite — x"))
        r.write("docs/architecture/05-b/spec.md", spec_text(title="05 · b", tier="lite — x"))
        r.commit("x")
        self.assertFinding(r.run(), "拦", "numbering")


if __name__ == "__main__":
    unittest.main()
