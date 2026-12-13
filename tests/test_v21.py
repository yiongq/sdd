"""2.1.0：交付面的规则文件（delivery 检查）和评审轮数。"""
import json
import os
import re
import shutil
import tempfile

from helpers import (L05, LITE_BODY, P05, PLAN_DONE, READY, S05, SRC, SRC_JS, STANDARD_BODY, TEST_JS, TST, PrCase, approved,
                     plan_text, review_text, spec_text)

NO_EVIDENCE = "## 外部依据\n无外部依赖，未调研。\n"
NONE = "无外部依赖，未调研。"


def spec_with(evidence, status="draft"):
    assert NO_EVIDENCE in STANDARD_BODY
    body = STANDARD_BODY.replace(NO_EVIDENCE, "## 外部依据\n%s\n" % evidence)
    extra = approved() if status == "ready" else ""
    return spec_text(status=status, header_extra=extra, body=body)


def missing(res):
    """delivery 那条警里列出的规则文件（「…里：a、b。」）。没有这条警返回 []。"""
    out = []
    for line in res.lines_of("delivery"):
        m = re.search(r"没有出现在「外部依据」里：(.*?)。", line)
        if m:
            out += m.group(1).split("、")
    return out


class DeliveryCase(PrCase):
    def setUp(self):
        super().setUp()
        self.base = os.path.realpath(tempfile.mkdtemp(prefix="sdd-delivery-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.ext = os.path.join(self.base, "upstream")
        os.makedirs(self.ext)

    def put(self, rel, text="# 规则\n- 不许覆盖共享组件样式\n"):
        p = os.path.join(self.ext, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def run_spec(self, evidence, config, status="draft"):
        r = self.make({SRC: SRC_JS}, config=config)
        self.feat(r, {S05: spec_with(evidence, status), P05: plan_text()}, "docs: 新 spec")
        res = r.run()
        self.assertNotIn("内部错误", res.err, res.dump())
        self.assertNotIn("Traceback", res.err, res.dump())
        return res

    def cfg(self, **kw):
        c = {"delivery_repo": self.ext}
        c.update(kw)
        return c


class DeliveryRuleFiles(DeliveryCase):
    def test_a_rule_file_the_spec_never_mentions_is_reported_on_the_spec(self):
        self.put("AGENTS.md")
        res = self.run_spec(NONE, self.cfg())
        self.assertIn("警 delivery %s: 目标仓库的规则文件没有出现在「外部依据」里：upstream/AGENTS.md。" % S05, res.out, res.dump())

    def test_writing_repo_name_and_path_in_external_evidence_clears_it(self):
        self.put("AGENTS.md")
        res = self.run_spec("- 目标仓库的规则：`upstream/AGENTS.md`，硬规则已抄进下面一节。", self.cfg())
        self.assertNoFinding(res, "delivery")

    def test_chinese_right_before_the_path_still_counts(self):
        self.put("AGENTS.md")
        res = self.run_spec("- 读了upstream/AGENTS.md，硬规则已抄进下面一节。", self.cfg())
        self.assertNoFinding(res, "delivery")

    def test_a_relative_prefix_before_the_repo_name_still_counts(self):
        self.put("AGENTS.md")
        res = self.run_spec("- 读了 ../upstream/AGENTS.md。", self.cfg())
        self.assertNoFinding(res, "delivery")

    def test_a_bare_file_name_does_not_count_because_the_project_has_its_own(self):
        self.put("AGENTS.md")
        res = self.run_spec("- 本项目 AGENTS.md 的硬规矩照旧；上游仓库没看。", self.cfg())
        self.assertEqual(["upstream/AGENTS.md"], missing(res), res.dump())

    def test_another_repo_whose_name_ends_with_the_target_name_does_not_count(self):
        self.put("AGENTS.md")
        for other in ("other-upstream", "myupstream", "2upstream", "my_upstream", "my.upstream"):
            with self.subTest(other=other):
                res = self.run_spec("- 读了 %s/AGENTS.md（另一个仓库）。" % other, self.cfg())
                self.assertEqual(["upstream/AGENTS.md"], missing(res), res.dump())

    def test_mentioning_only_the_nested_file_does_not_cover_the_root_one(self):
        self.put("AGENTS.md")
        self.put("community/AGENTS.md")
        res = self.run_spec("- 读了 upstream/community/AGENTS.md。", self.cfg(delivery_path="community/apps/demo"))
        self.assertEqual(["upstream/AGENTS.md"], missing(res), res.dump())

    def test_backslashes_are_read_as_path_separators(self):
        self.put("AGENTS.md")
        self.put("community/AGENTS.md")
        res = self.run_spec("- 读了 upstream\\community\\AGENTS.md。", self.cfg(delivery_path="community/apps/demo"))
        self.assertEqual(["upstream/AGENTS.md"], missing(res), res.dump())

    def test_a_mention_outside_external_evidence_does_not_count(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS}, config=self.cfg())
        body = spec_with(NONE).replace("- 重复发票只算一次", "- 重复发票只算一次（出处 upstream/AGENTS.md）")
        self.feat(r, {S05: body, P05: plan_text()}, "docs: 新 spec")
        self.assertEqual(["upstream/AGENTS.md"], missing(r.run()))

    def test_several_missing_files_come_out_as_one_warning(self):
        for rel in ("AGENTS.md", "CONTRIBUTING.md", ".cursorrules"):
            self.put(rel)
        res = self.run_spec(NONE, self.cfg())
        self.assertEqual(1, len(res.lines_of("delivery")), res.dump())
        self.assertEqual(["upstream/AGENTS.md", "upstream/CONTRIBUTING.md", "upstream/.cursorrules"], missing(res), res.dump())


class DeliveryLookup(DeliveryCase):
    def test_contributing_md_is_looked_up(self):
        self.put("CONTRIBUTING.md")
        self.assertEqual(["upstream/CONTRIBUTING.md"], missing(self.run_spec(NONE, self.cfg())))

    def test_every_level_down_to_delivery_path_is_looked_up_and_nothing_beside_it(self):
        for rel in ("AGENTS.md", "community/AGENTS.md", "community/apps/AGENTS.md", "apps/AGENTS.md", "packages/other/AGENTS.md"):
            self.put(rel)
        res = self.run_spec(NONE, self.cfg(delivery_path="community/apps/demo"))
        self.assertEqual(["upstream/AGENTS.md", "upstream/community/AGENTS.md", "upstream/community/apps/AGENTS.md"], missing(res), res.dump())

    def test_without_delivery_path_only_root_level_files_are_checked(self):
        self.put("community/AGENTS.md")
        self.assertNoFinding(self.run_spec(NONE, self.cfg()), "delivery")

    def test_a_delivery_path_that_is_not_a_string_means_root_only(self):
        self.put("AGENTS.md")
        self.put("community/AGENTS.md")
        self.assertEqual(["upstream/AGENTS.md"], missing(self.run_spec(NONE, self.cfg(delivery_path=["community"]))))

    def test_dotdot_inside_delivery_path_is_normalized(self):
        self.put("AGENTS.md")
        self.put("community/AGENTS.md")
        res = self.run_spec("- 读了 upstream/AGENTS.md。", self.cfg(delivery_path="community/../community/apps"))
        self.assertEqual(["upstream/community/AGENTS.md"], missing(res), res.dump())

    def test_a_delivery_path_that_leaves_the_repo_means_root_only(self):
        self.put("AGENTS.md")
        os.makedirs(os.path.join(self.base, "elsewhere"))
        with open(os.path.join(self.base, "elsewhere", "AGENTS.md"), "w") as f:
            f.write("# x\n")
        self.assertEqual(["upstream/AGENTS.md"], missing(self.run_spec(NONE, self.cfg(delivery_path="../elsewhere"))))

    def test_root_only_rule_files_are_not_looked_up_in_sub_levels(self):
        self.put("community/.cursorrules")
        self.assertNoFinding(self.run_spec(NONE, self.cfg(delivery_path="community")), "delivery")

    def test_rule_directories_and_github_files_are_found(self):
        self.put(".cursor/rules/style.mdc")
        self.put(".claude/rules/api.md")
        self.put(".github/copilot-instructions.md")
        res = self.run_spec(NONE, self.cfg())
        self.assertEqual(["upstream/.cursor/rules", "upstream/.claude/rules", "upstream/.github/copilot-instructions.md"], missing(res), res.dump())

    def test_a_file_is_listed_once_under_the_name_it_has_on_disk(self):
        """大小写不敏感的文件系统上，exists 对两种大小写都返回真；只认磁盘上的那个名字。"""
        self.put(".github/PULL_REQUEST_TEMPLATE.md")
        self.assertEqual(["upstream/.github/PULL_REQUEST_TEMPLATE.md"], missing(self.run_spec(NONE, self.cfg())))
        res = self.run_spec("- 读了 upstream/.github/PULL_REQUEST_TEMPLATE.md。", self.cfg())
        self.assertNoFinding(res, "delivery")

    def test_a_claude_md_that_only_imports_agents_md_is_not_a_separate_rule_file(self):
        self.put("AGENTS.md")
        self.put("CLAUDE.md", "@AGENTS.md\n")
        self.assertNoFinding(self.run_spec("- 读了 upstream/AGENTS.md。", self.cfg()), "delivery")

    def test_a_claude_md_with_its_own_rules_is_checked(self):
        self.put("CLAUDE.md", "# 规则\n- 提交前跑 lint\n")
        self.assertEqual(["upstream/CLAUDE.md"], missing(self.run_spec(NONE, self.cfg())))

    def test_a_relative_delivery_repo_is_resolved_from_the_project_root(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS})
        rel = os.path.relpath(self.ext, os.path.realpath(r.dir))
        r.write(".sdd/config.json", json.dumps({"delivery_repo": rel.replace("\\", "/")}))
        r.commit("chore: config")
        self.feat(r, {S05: spec_with(NONE), P05: plan_text()}, "docs: 新 spec")
        self.assertEqual(["upstream/AGENTS.md"], missing(r.run()))

    def test_tilde_and_a_trailing_slash_are_accepted(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS}, config={"delivery_repo": "~/upstream/"})
        self.feat(r, {S05: spec_with(NONE), P05: plan_text()}, "docs: 新 spec")
        self.assertEqual(["upstream/AGENTS.md"], missing(r.run(env={"HOME": self.base})))


class DeliveryWhenItRuns(DeliveryCase):
    def test_no_delivery_repo_in_config_means_no_check(self):
        self.put("AGENTS.md")
        self.assertNoFinding(self.run_spec(NONE, {}), "delivery")

    def test_a_delivery_repo_that_is_not_a_string_is_ignored_without_crashing(self):
        res = self.run_spec(NONE, {"delivery_repo": ["x"]})
        self.assertNoFinding(res, "delivery")
        self.assertIn("spec-check 汇总", res.out, res.dump())

    def test_a_missing_delivery_repo_is_reported_once_on_the_config_file(self):
        res = self.run_spec(NONE, {"delivery_repo": os.path.join(self.base, "nowhere")})
        lines = res.lines_of("delivery")
        self.assertEqual(1, len(lines), res.dump())
        self.assertIn("警 delivery .sdd/config.json: delivery_repo 指的目录不存在", lines[0])

    def test_a_delivery_repo_that_is_a_file_is_reported_the_same_way(self):
        p = os.path.join(self.base, "afile")
        open(p, "w").close()
        self.assertEqual(1, len(self.run_spec(NONE, {"delivery_repo": p}).lines_of("delivery")))

    def test_a_missing_delivery_repo_is_silent_in_ci(self):
        r = self.make({SRC: SRC_JS}, config={"delivery_repo": os.path.join(self.base, "nowhere")})
        self.feat(r, {S05: spec_with(NONE), P05: plan_text()}, "docs: 新 spec")
        res = r.run(env={"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main", "GITHUB_EVENT_NAME": "pull_request"})
        self.assertNoFinding(res, "delivery")

    def test_a_missing_delivery_repo_is_silent_when_no_spec_changed(self):
        r = self.make({SRC: SRC_JS}, config={"delivery_repo": os.path.join(self.base, "nowhere")})
        self.feat(r, {SRC: SRC_JS + "// x\n"}, "feat: x")
        self.assertNoFinding(r.run(), "delivery")

    def test_a_spec_whose_spec_md_this_change_did_not_touch_is_not_checked(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS, S05: spec_with(NONE, "ready"), P05: plan_text()}, config=self.cfg())
        self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.assertNoFinding(r.run(), "delivery")

    def test_a_ready_spec_that_was_touched_is_checked(self):
        self.put("AGENTS.md")
        self.assertEqual(["upstream/AGENTS.md"], missing(self.run_spec(NONE, self.cfg(), status="ready")))

    def test_an_implemented_spec_is_not_checked(self):
        self.put("AGENTS.md")
        res = self.to_implemented(TEST_JS, config=self.cfg())
        self.assertNoFinding(res, "delivery")

    def test_the_commit_hook_mode_runs_it_too(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS}, config=self.cfg())
        r.write(S05, spec_with(NONE))
        r.write(P05, plan_text())
        r.stage(S05, P05)
        res = r.run("--staged")
        self.assertEqual(["upstream/AGENTS.md"], missing(res), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_all_report_runs_it_and_status_does_not(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS}, config=self.cfg())
        self.feat(r, {S05: spec_with(NONE), P05: plan_text()}, "docs: 新 spec")
        a = r.run("--all", "--report")
        self.assertEqual(0, a.code, a.dump())
        self.assertEqual(["upstream/AGENTS.md"], missing(a))
        s = r.run("--status")
        self.assertNotIn("Traceback", s.err, s.dump())
        self.assertNotIn("delivery", s.out, s.dump())

    def test_a_lite_project_gets_the_warning_and_known_can_silence_it(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS}, config=self.cfg(), tier="lite")
        self.feat(r, {S05: spec_text(tier="lite — 测试", body=LITE_BODY), P05: plan_text()}, "docs: 新 spec")
        res = r.run()
        lines = res.lines_of("delivery")
        self.assertEqual(1, len(lines), res.dump())
        self.assertNotIn("一直要成立的规矩", lines[0], "lite 的 spec 没有这一节，提示里不能让人往那里抄")
        cfg = self.cfg(known=[{"check": "delivery", "file": S05, "message": lines[0].split(": ", 1)[1]}])
        r.write(".sdd/config.json", json.dumps(cfg, ensure_ascii=False))
        r.commit("chore: known")
        res2 = r.run()
        self.assertNoFinding(res2, "delivery")
        self.assertIn("已知不合规 1 条已跳过", res2.out, res2.dump())


class DeliverySecondRound(DeliveryCase):
    """第二轮评审补的：左边界、路径规整、名单里的每个名字、磁盘上的大小写。"""

    def test_a_same_named_sub_directory_does_not_cover_the_root_file(self):
        self.put("AGENTS.md")
        self.put("upstream/AGENTS.md")
        res = self.run_spec("- 读了 upstream/upstream/AGENTS.md。", self.cfg(delivery_path="upstream"))
        self.assertEqual(["upstream/AGENTS.md"], missing(res), res.dump())

    def test_another_directory_in_front_of_the_repo_name_does_not_count(self):
        self.put("AGENTS.md")
        res = self.run_spec("- 读了 vendor/upstream/AGENTS.md（另一个仓库的副本）。", self.cfg())
        self.assertEqual(["upstream/AGENTS.md"], missing(res), res.dump())

    def test_dot_slash_in_front_of_the_repo_name_counts(self):
        self.put("AGENTS.md")
        self.assertNoFinding(self.run_spec("- 读了 ./upstream/AGENTS.md。", self.cfg()), "delivery")

    def test_delivery_path_is_normalized_before_walking_the_levels(self):
        for rel in ("AGENTS.md", "other/AGENTS.md", "community/AGENTS.md"):
            self.put(rel)
        res = self.run_spec("- 读了 upstream/AGENTS.md。", self.cfg(delivery_path="other/../community/apps"))
        self.assertEqual(["upstream/community/AGENTS.md"], missing(res), res.dump())

    def test_an_absolute_delivery_path_means_root_only_and_lists_the_root_file_once(self):
        self.put("AGENTS.md")
        self.assertEqual(["upstream/AGENTS.md"], missing(self.run_spec(NONE, self.cfg(delivery_path="/abs/community"))))

    def test_backslashes_in_delivery_path_are_path_separators(self):
        self.put("AGENTS.md")
        self.put("community/AGENTS.md")
        res = self.run_spec("- 读了 upstream/AGENTS.md。", self.cfg(delivery_path="community\\apps"))
        self.assertEqual(["upstream/community/AGENTS.md"], missing(res), res.dump())

    def test_a_differently_cased_file_name_on_disk_is_not_the_rule_file(self):
        self.put("agents.md")
        self.assertEqual([], missing(self.run_spec(NONE, self.cfg())))

    def test_a_differently_cased_directory_on_disk_is_not_that_level(self):
        self.put("Community/AGENTS.md")
        self.assertEqual([], missing(self.run_spec(NONE, self.cfg(delivery_path="community"))))

    def test_contributing_md_is_looked_up_in_sub_levels_too(self):
        self.put("community/CONTRIBUTING.md")
        res = self.run_spec(NONE, self.cfg(delivery_path="community"))
        self.assertEqual(["upstream/community/CONTRIBUTING.md"], missing(res), res.dump())

    def test_github_contributing_and_the_lowercase_pr_template_are_found(self):
        self.put(".github/CONTRIBUTING.md")
        self.put(".github/pull_request_template.md")
        res = self.run_spec(NONE, self.cfg())
        self.assertEqual(["upstream/.github/CONTRIBUTING.md", "upstream/.github/pull_request_template.md"], missing(res), res.dump())

    def test_a_multi_line_claude_md_that_starts_with_an_import_still_has_its_own_rules(self):
        self.put("CLAUDE.md", "@AGENTS.md\n\n- 提交前跑 lint\n")
        self.assertEqual(["upstream/CLAUDE.md"], missing(self.run_spec(NONE, self.cfg())))

    def test_a_spec_without_an_external_evidence_section_is_reported_even_if_it_mentions_the_file_elsewhere(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS}, config=self.cfg())
        body = STANDARD_BODY.replace(NO_EVIDENCE, "").replace("- 重复发票只算一次", "- 重复发票只算一次（出处 upstream/AGENTS.md）")
        self.assertNotIn("## 外部依据", body)
        self.feat(r, {S05: spec_text(body=body), P05: plan_text()}, "docs: 新 spec")
        self.assertEqual(["upstream/AGENTS.md"], missing(r.run()))

    def test_a_spec_without_a_status_line_is_checked(self):
        self.put("AGENTS.md")
        r = self.make({SRC: SRC_JS}, config=self.cfg())
        text = spec_with(NONE).replace("Status: draft\n", "")
        self.assertNotIn("Status:", text)
        self.feat(r, {S05: text, P05: plan_text()}, "docs: 新 spec")
        self.assertEqual(["upstream/AGENTS.md"], missing(r.run()))


class ReviewRounds(PrCase):
    def reviewed(self, n, old=0):
        base = {S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS}
        prior = "".join(review_text("abcdef1", date="2026-09-0%d" % i) + "\n" for i in range(1, old + 1))
        if old:
            base[L05] = prior
        r = self.make(base)
        shas = []
        for i in range(n):  # 每一轮审的提交都不一样，和实际一样
            shas.append(self.feat(r, {SRC: SRC_JS + "// 实现 %d\n" % i, P05: PLAN_DONE}, "feat: 实现 %d" % i))
        log = prior + "".join(review_text(s[:7], date="2026-10-2%d" % i) + "\n" for i, s in enumerate(shas, 1))
        self.feat(r, {L05: log}, "docs: 评审记录")
        return r.run()

    def test_more_than_three_review_records_in_one_change_is_reported(self):
        res = self.reviewed(4)
        self.assertIn("警 review %s: 这次改动里新增了 4 条评审记录，超过三轮" % L05, res.out, res.dump())

    def test_three_review_records_are_fine(self):
        self.assertNotIn("超过三轮", self.reviewed(3).out)

    def test_records_already_on_the_target_branch_are_not_counted(self):
        self.assertNotIn("超过三轮", self.reviewed(1, old=3).out)
