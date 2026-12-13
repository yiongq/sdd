"""只报警的检查：shape、codes、index、notes、handoff、timing。埋雷必须在「警」级别被抓到，且不能变成「拦」。"""
import json
import os
import stat
import unittest

from helpers import RepoCase, approved, plan_text, spec_text, core_block

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
D05 = "docs/architecture/05-demo/decisions.md"
L05 = "docs/architecture/05-demo/log.md"


class WarnCase(RepoCase):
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


class ShapeCheck(WarnCase):
    def test_spec_over_tier_limit_warns_but_does_not_block(self):
        self.on_main({})
        self.on_feat({"docs/features/login/spec.md": spec_text(title="login", tier="lite — 小改", body="\n## 验收标准\n1. 登录成功\n\n## 做什么\n" + "说明。" * 1100)})
        res = self.check()
        self.assertFinding(res, "警", "shape", "超过 lite 档的上限 3000")
        self.assertNoFinding(res, "shape", "拦")

    def test_standard_spec_under_limit_is_clean(self):
        self.on_main({})
        self.on_feat({S05: spec_text()})
        self.assertNoFinding(self.check(), "shape")

    def test_limit_override_from_config(self):
        r = self.new_repo(config={"limits": {"spec_chars": {"standard": 100}}})
        r.branch("feat")
        r.write(S05, spec_text())
        r.commit("x")
        self.assertFinding(r.run(), "警", "shape", "上限 100")

    def test_agents_md_line_limit_standard(self):
        self.on_main({})
        self.on_feat({"AGENTS.md": self.repo.read("AGENTS.md") + "\n".join("- 规矩 %d" % i for i in range(210)) + "\n"})
        self.assertFinding(self.check(), "警", "shape", "超过 standard 档的上限 200 行")

    def test_agents_md_byte_limit_standard(self):
        self.on_main({})
        big = "\n".join("- " + "字" * 60 for _ in range(150)) + "\n"  # 150 行、约 28 KB
        self.on_feat({"AGENTS.md": self.repo.read("AGENTS.md") + big})
        self.assertFinding(self.check(), "警", "shape", "字节")

    def test_agents_md_line_limit_lite_is_40(self):
        r = self.new_repo(tier="lite")
        r.branch("feat")
        r.write("AGENTS.md", r.read("AGENTS.md") + "\n".join("- 点 %d" % i for i in range(45)) + "\n")
        r.commit("x")
        self.assertFinding(r.run(), "警", "shape", "超过 lite 档的上限 40 行")

    def test_long_added_line_warns(self):
        self.on_main({S05: spec_text()})
        self.on_feat({S05: spec_text() + "\n" + "很长的一段。" * 120 + "\n"})
        self.assertFinding(self.check(), "警", "shape", "超过 600 字符")

    def test_long_lines_in_code_tables_and_log_are_exempt(self):
        self.on_main({S05: spec_text()})
        long = "x" * 700
        self.on_feat({S05: spec_text() + "\n```\n" + long + "\n```\n\n| a | " + long + " |\n", L05: "## 实施 · 2026-10-20\n" + long + "\n"})
        self.assertNoFinding(self.check(), "shape")

    def test_plan_with_unknown_heading_warns_and_registered_one_passes(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.on_feat({P05: plan_text() + "\n## 实施记录\n2026-10-20 做了很多事\n"})
        self.assertFinding(self.check(), "警", "shape", "实施记录")
        r = self.new_repo(config={"plan_extra_headings": ["上线后跟进"]})
        r.write(S05, spec_text())
        r.write(P05, plan_text())
        r.commit("base")
        r.branch("feat")
        r.write(P05, plan_text() + "\n## 上线后跟进\n- 观察\n")
        r.commit("x")
        self.assertNoFinding(r.run(), "shape")

    def test_two_handoff_sections_warn(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.on_feat({P05: plan_text() + "\n## 交接\n又一条\n"})
        self.assertFinding(self.check(), "警", "shape", "2 个「## 交接」")

    def test_deleting_lines_from_log_warns(self):
        self.on_main({S05: spec_text(), L05: "## 实施 · 2026-10-20\n做了 A\n做了 B\n"})
        self.on_feat({L05: "## 实施 · 2026-10-20\n做了 A\n"})
        self.assertFinding(self.check(), "警", "shape", "只许往后追加")

    def test_appending_to_log_is_clean(self):
        self.on_main({S05: spec_text(), L05: "## 实施 · 2026-10-20\n做了 A\n"})
        self.on_feat({L05: "## 实施 · 2026-10-20\n做了 A\n\n## 验收 · 2026-10-21\n走了一遍\n"})
        self.assertNoFinding(self.check(), "shape")

    def test_intro_section_must_be_first(self):
        body = "\n## 接口\n无\n\n## 给你看的一页\n做什么：x\n\n## 验收标准\n1. a\n"
        self.on_main({})
        self.on_feat({S05: spec_text(body=body)})
        self.assertFinding(self.check(), "警", "shape", "第一节应该是「给你看的一页」")

    def test_intro_section_too_long(self):
        body = "\n## 给你看的一页\n" + "\n".join("说明 %d" % i for i in range(45)) + "\n\n## 验收标准\n1. a\n"
        self.on_main({})
        self.on_feat({S05: spec_text(body=body)})
        self.assertFinding(self.check(), "警", "shape", "有 46 行，超过 40 行")

    def test_intro_section_with_code_and_unknown_acceptance_number(self):
        body = ("\n## 给你看的一页\n做什么：按 D3 的结论做\n要你定的：D1 和 D2\n怎么算做完：\n1. 能用（验收 9）\n\n"
                "## 验收标准\n1. a\n")
        self.on_main({})
        self.on_feat({S05: spec_text(body=body)})
        res = self.check()
        self.assertFinding(res, "警", "shape", "出现代号 D3")
        self.assertFinding(res, "警", "shape", "引的验收 9")
        self.assertEqual(1, len([l for l in res.lines_of("shape") if "出现代号" in l]), "「要你定的」那一行不算")

    def test_external_basis_section_is_not_flagged(self):
        self.on_main({})
        self.on_feat({S05: spec_text()})
        self.assertNoFinding(self.check(), "shape")


class CodesCheck(WarnCase):
    def spec_with(self, text):
        return spec_text(body="\n## 给你看的一页\n做什么：x\n\n## 一直要成立的规矩\n- " + text + "\n\n## 验收标准\n1. a\n")

    def test_undefined_code_warns(self):
        self.on_main({})
        self.on_feat({S05: self.spec_with("按 D7 办")})
        res = self.check()
        self.assertFinding(res, "警", "codes", "D7")
        self.assertNoFinding(res, "codes", "拦")

    def test_defined_in_decisions_heading_is_clean(self):
        self.on_main({})
        self.on_feat({S05: self.spec_with("按 D7 办"), D05: "# 决策卡\n\n### D7 · 重复怎么判\n- A ★ 按哈希\n"})
        self.assertNoFinding(self.check(), "codes")

    def test_defined_in_log_and_evidence_headings(self):
        self.on_main({})
        self.on_feat({S05: self.spec_with("见 E1 和 P2 以及 M3"), "docs/architecture/05-demo/evidence.md": "### E1 · x\n### P2 · y\n",
                      L05: "### 突变 M3 · 05 验收 1 · 门禁 test\n"})
        self.assertNoFinding(self.check(), "codes")

    def test_lookalikes_are_not_codes(self):
        self.on_main({})
        self.on_feat({S05: self.spec_with("支持 ES2022、E2E 和 H1 标题")})
        self.assertNoFinding(self.check(), "codes")

    def test_code_in_fenced_block_is_exempt(self):
        self.on_main({})
        self.on_feat({S05: self.spec_with("见下") + "\n```\nD9\n```\n"})
        self.assertNoFinding(self.check(), "codes")

    def test_registered_prefix_is_checked(self):
        r = self.new_repo(config={"code_prefixes": ["T"]})
        r.branch("feat")
        r.write(S05, self.spec_with("按 T5 办"))
        r.commit("x")
        self.assertFinding(r.run(), "警", "codes", "T5")
        r2 = self.new_repo()
        r2.branch("feat")
        r2.write(S05, self.spec_with("按 T5 办"))
        r2.commit("x")
        self.assertNoFinding(r2.run(), "codes")


class IndexCheck(WarnCase):
    OLD = spec_text(title="00 · 地基", status="implemented", header_extra=approved(state="implemented", quote="00 验收通过") +
                    "\nChanged by: 05（§HostAdapter）",
                    body="\n## 给你看的一页\n做什么：定下地基\n\n## HostAdapter\n宿主适配器。\n实现位置：src/host.ts → HostAdapter\n\n## 验收标准\n1. a\n")
    NEW = spec_text(title="05 · 示例", header_extra=approved(quote="05 改 ready").replace("Approved: ready", "Approved: draft") +
                    "\nChanges: 00 §HostAdapter（增补）")

    def test_missing_index_warns_then_generated_index_is_clean(self):
        self.on_main({S05: spec_text()})
        self.on_feat({"README.md": "# x\n"})
        res = self.check()
        self.assertFinding(res, "警", "index", "入口页不存在")
        self.assertEqual(0, res.code)
        gen = self.check("--index")
        self.assertEqual(0, gen.code, gen.dump())
        self.assertTrue(self.repo.exists("docs/README.md"))
        self.repo.commit("index")
        self.assertNoFinding(self.check(), "index")

    def test_stale_index_warns(self):
        self.on_main({S05: spec_text()})
        self.check("--index")
        self.repo.commit("idx")
        self.on_feat({S05: spec_text().replace("Status: draft", "Status: draft\n").replace("同一张发票扫两次只算一次", "改了一句")})
        self.assertFinding(self.check(), "警", "index", "入口页过期")

    def test_index_content_lists_specs_and_changed_sections(self):
        self.on_main({"src/host.ts": "export interface HostAdapter {}\n", "docs/architecture/00-foundation/spec.md": self.OLD,
                      S05: self.NEW, P05: plan_text(need="批 ready")})
        self.check("--index")
        text = self.repo.read("docs/README.md")
        self.assertEqual("由 spec-check --index 生成，勿手改", text.splitlines()[0])
        self.assertIn("- [00](architecture/00-foundation/spec.md) · implemented · 定下地基 · 需要你：—", text)
        self.assertIn("- [05](architecture/05-demo/spec.md) · draft · 同一张发票扫两次只算一次 · 需要你：批 ready", text)
        self.assertIn("- 00 §HostAdapter ← 05\n  实现位置：src/host.ts → HostAdapter\n", text)

    def test_missing_section_and_missing_impl_file_warn(self):
        self.on_main({"docs/architecture/00-foundation/spec.md": self.OLD, S05: self.NEW.replace("§HostAdapter", "§不存在的节")})
        res = self.check("--index")
        self.assertIn("警 index", res.out)
        # 2.2：只在写 Changes 的那份 spec 本次动过时报，只改别的文件不报（见 test_v22.IndexMissingSection）
        self.on_feat({S05: self.NEW.replace("§HostAdapter", "§不存在的节") + "\n补一句。\n"})
        res = self.check()
        self.assertFinding(res, "警", "index", "不存在的节")
        self.setUp()
        self.on_main({"docs/architecture/00-foundation/spec.md": self.OLD, S05: self.NEW})
        self.on_feat({"README.md": "x\n"})
        self.assertFinding(self.check(), "警", "index", "实现位置的文件 src/host.ts 不存在")

    def test_impl_name_not_in_file_warns(self):
        self.on_main({"src/host.ts": "export interface Other {}\n", "docs/architecture/00-foundation/spec.md": self.OLD, S05: self.NEW})
        self.on_feat({"README.md": "x\n"})
        self.assertFinding(self.check(), "警", "index", "找不到「HostAdapter」")

    def test_lite_project_has_no_index_check(self):
        r = self.new_repo(tier="lite")
        r.branch("feat")
        r.write("docs/features/login/spec.md", spec_text(title="login", tier="lite — 小"))
        r.commit("x")
        self.assertNoFinding(r.run(), "index")

    def test_index_not_run_in_staged_mode(self):
        self.on_main({S05: spec_text()})
        self.repo.write("notes.txt", "x\n")
        self.repo.stage("notes.txt")
        self.assertNoFinding(self.repo.run("--staged"), "index")


class NotesCheck(WarnCase):
    CFG = {"modules": {"notes": {"path": "../sample-notes", "sensitive": ["定价", "营收"]}}}

    def test_sensitive_word_in_tracked_doc_warns(self):
        r = self.new_repo(config=self.CFG)
        r.branch("feat")
        r.write("docs/plan-notes.md", "# x\n这里讨论了定价策略\n")
        r.commit("x")
        res = r.run()
        self.assertFinding(res, "警", "notes", "敏感词「定价」")
        self.assertEqual(0, res.code, res.dump())

    def test_clean_docs_pass(self):
        r = self.new_repo(config=self.CFG)
        r.branch("feat")
        r.write("docs/a.md", "# x\n普通内容\n")
        r.commit("x")
        self.assertNoFinding(r.run(), "notes")

    def test_notes_dir_not_a_git_repo_warns(self):
        r = self.new_repo(config={"modules": {"notes": {"path": "notes-dir"}}})
        os.makedirs(r.path("notes-dir"))
        r.branch("feat")
        r.write("docs/a.md", "# x\n")
        r.commit("x")
        self.assertFinding(r.run(), "警", "notes", "不是 git 仓库")

    def test_notes_dir_that_is_a_git_repo_passes_and_missing_is_skipped(self):
        r = self.new_repo(config={"modules": {"notes": {"path": "notes-dir"}}})
        os.makedirs(r.path("notes-dir/.git"))
        r.branch("feat")
        r.write("docs/a.md", "# x\n")
        r.commit("x")
        self.assertNoFinding(r.run(), "notes")
        r2 = self.new_repo(config={"modules": {"notes": {"path": "no-such-dir"}}})
        r2.branch("feat")
        r2.write("docs/a.md", "# x\n")
        r2.commit("x")
        self.assertNoFinding(r2.run(), "notes")

    def test_module_off_means_no_scan(self):
        self.on_main({})
        self.on_feat({"docs/plan-notes.md": "# x\n这里讨论了定价策略\n"})
        self.assertNoFinding(self.check(), "notes")

    def test_staged_mode_scans_staged_files(self):
        r = self.new_repo(config=self.CFG)
        r.write("docs/a.md", "# x\n营收预测\n")
        r.stage("docs/a.md")
        self.assertFinding(r.run("--staged"), "警", "notes", "营收")


class HandoffCheck(WarnCase):
    def test_code_change_without_plan_warns(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.on_feat({"src/a.ts": "export const a = 1;\n"})
        res = self.check()
        self.assertFinding(res, "警", "handoff", "plan.md 没动")
        self.assertEqual(0, res.code, res.dump())

    def test_plan_touched_is_clean(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.on_feat({"src/a.ts": "export const a = 1;\n", P05: plan_text(["- [x] 1. 做完", "- [ ] 2. owner 验收 → 改 Status"])})
        self.assertNoFinding(self.check(), "handoff")

    def test_markdown_only_change_is_clean(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.on_feat({"docs/a.md": "# a\n"})
        self.assertNoFinding(self.check(), "handoff")

    def test_project_without_any_plan_is_not_nagged(self):
        self.on_main({})
        self.on_feat({"src/a.ts": "export const a = 1;\n"})
        self.assertNoFinding(self.check(), "handoff")

    def test_uncommitted_changes_count_locally(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.repo.write("src/b.ts", "export const b = 2;\n")
        self.assertFinding(self.check(), "警", "handoff")


def write_rows(repo, rows):
    lines = []
    for r in rows:
        base = {"ts": "2026-10-16T10:00:00", "gate": "lint", "seconds": 1.0, "exit": 0, "scenario": "pre-commit", "tree": "t", "failed": []}
        base.update(r)
        lines.append(json.dumps(base, ensure_ascii=False))
    repo.write(".sdd/local/timing.jsonl", "\n".join(lines) + "\n")


def fake_gh(repo, conclusion):
    d = repo.path("fakebin")
    os.makedirs(d)
    p = os.path.join(d, "gh")
    with open(p, "w") as f:
        f.write("#!/bin/sh\necho '[{\"conclusion\": \"%s\", \"status\": \"completed\"}]'\n" % conclusion)
    os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
    return d


class TimingCheck(WarnCase):
    def setUp(self):
        super(TimingCheck, self).setUp()
        self.on_main({})
        self.repo.branch("work")

    def slow_rows(self):
        rows = []
        for t in ("t1", "t2", "t3"):
            rows += [{"tree": t, "gate": "lint", "seconds": 20}, {"tree": t, "gate": "test", "seconds": 25}]
        return rows

    def test_three_slow_commits_warn(self):
        write_rows(self.repo, self.slow_rows())
        res = self.check()
        self.assertFinding(res, "警", "timing", "最近 3 次提交的检查加总都超过 30 秒")
        self.assertEqual(0, res.code, res.dump())

    def test_two_slow_commits_are_not_enough(self):
        write_rows(self.repo, self.slow_rows()[:4] + [{"tree": "t3", "seconds": 3}])
        self.assertNoFinding(self.check(), "timing")

    def test_fast_commits_are_clean(self):
        write_rows(self.repo, [{"tree": t, "seconds": 2} for t in ("t1", "t2", "t3")])
        self.assertNoFinding(self.check(), "timing")

    def test_configured_limit_raises_the_bar(self):
        r = self.new_repo(config={"commit_time_limit_s": 60})
        write_rows(r, self.slow_rows())
        self.assertNoFinding(r.run(), "timing")

    def test_measured_total_raises_the_default_limit(self):
        # 实测提交检查合计 40 秒 → 上限 max(30, 60) = 60 秒，45 秒的提交不报
        r = self.new_repo(config={"commit_gates": ["lint", "test"], "measured": {"seconds": {"lint": 15, "test": 25}}})
        write_rows(r, self.slow_rows())
        self.assertNoFinding(r.run(), "timing")

    def test_three_local_failures_without_gh(self):
        write_rows(self.repo, [{"gate": "test", "exit": 1, "tree": "t%d" % i} for i in range(3)])
        self.assertFinding(self.check(), "警", "timing", "没有 gh")

    def test_three_local_failures_while_ci_passes(self):
        write_rows(self.repo, [{"gate": "test", "exit": 1, "tree": "t%d" % i, "failed": ["a 用例"]} for i in range(3)])
        d = fake_gh(self.repo, "success")
        res = self.check(env={"SDD_NO_GH": "", "PATH": d + os.pathsep + os.environ["PATH"]})
        self.assertFinding(res, "警", "timing", "用例「a 用例」在本机最近 3 次都失败，而 HEAD 的 CI 通过了")

    def test_ci_also_red_is_not_a_machine_problem(self):
        write_rows(self.repo, [{"gate": "test", "exit": 1, "tree": "t%d" % i} for i in range(3)])
        d = fake_gh(self.repo, "failure")
        res = self.check(env={"SDD_NO_GH": "", "PATH": d + os.pathsep + os.environ["PATH"]})
        self.assertNoFinding(res, "timing")

    def test_an_intervening_pass_resets_the_streak(self):
        write_rows(self.repo, [{"gate": "test", "exit": 1}, {"gate": "test", "exit": 0}, {"gate": "test", "exit": 1}])
        self.assertNoFinding(self.check(), "timing")


if __name__ == "__main__":
    unittest.main()
