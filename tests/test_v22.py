"""2.2 降噪：只报能照着改的、在改动引入时报一次。

每个类都同时测「该报的还报」和「不该重复报的不报」。"""
import json
import unittest

from helpers import PR_ENV, RepoCase, approved, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
S00 = "docs/architecture/00-foundation/spec.md"


class Case(RepoCase):
    def on_main(self, files, repo=None):
        r = repo or self.repo
        for p, t in files.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")

    def on_feat(self, files, repo=None):
        r = repo or self.repo
        for p, t in files.items():
            r.write(p, t)
        r.commit("work")

    def assertNotHas(self, res, check, contains):
        """这条检查没有含 contains 的发现（assertNoFinding 的第三个参数是级别，不是文字）。"""
        self.assertEqual([], [l for l in res.lines_of(check) if contains in l], res.dump())


class IndexMissingSection(Case):
    OLD = spec_text(title="00 · 地基", status="implemented", header_extra=approved(state="implemented", quote="00 验收通过") +
                    "\nChanged by: 05（§不存在的节）",
                    body="\n## 给你看的一页\n做什么：定下地基\n\n## HostAdapter\n宿主适配器。\n\n## 验收标准\n1. a\n")
    NEW = spec_text(title="05 · 示例", header_extra=approved(quote="05 改 ready").replace("Approved: ready", "Approved: draft") +
                    "\nChanges: 00 §不存在的节（增补）")

    def test_not_repeated_when_the_spec_with_changes_is_untouched(self):
        self.on_main({S00: self.OLD, S05: self.NEW})
        self.on_feat({"README.md": "x\n"})
        self.assertNotHas(self.repo.run(), "index", "Changes 指的节")

    def test_reported_when_the_spec_with_changes_is_edited(self):
        self.on_main({S00: self.OLD, S05: self.NEW})
        self.on_feat({S05: self.NEW + "\n补一句。\n"})
        self.assertFinding(self.repo.run(), "警", "index", "Changes 指的节「不存在的节」在 00 里不存在")

    def test_reported_when_introduced(self):
        self.on_main({S00: self.OLD.replace("\nChanged by: 05（§不存在的节）", "")})
        self.on_feat({S05: self.NEW, S00: self.OLD})
        self.assertFinding(self.repo.run(), "警", "index", "不存在的节")

    def test_full_report_still_lists_it(self):
        self.on_main({S00: self.OLD, S05: self.NEW})
        self.assertFinding(self.repo.run("--all", "--report"), "警", "index", "不存在的节")

    def test_reported_when_a_later_spec_adds_another_reference(self):
        # 05 早就批准、引了不存在的节；这次新加的 06 也引同一节，只动了 06（和 00 的页头）：要报
        s06 = "docs/architecture/06-more/spec.md"
        new06 = spec_text(title="06 · 再改", header_extra=approved(date="2026-10-25", quote="06 改 ready").replace("Approved: ready", "Approved: draft") +
                          "\nChanges: 00 §不存在的节（增补）")
        self.on_main({S00: self.OLD, S05: self.NEW})
        self.on_feat({s06: new06, S00: self.OLD.replace("Changed by: 05（§不存在的节）", "Changed by: 05（§不存在的节）；06（§不存在的节）")})
        self.assertFinding(self.repo.run(), "警", "index", "Changes 指的节「不存在的节」在 00 里不存在")

    def test_reported_when_the_old_spec_renames_the_section(self):
        old = self.OLD.replace("Changed by: 05（§不存在的节）", "Changed by: 05（§HostAdapter）")
        new = self.NEW.replace("§不存在的节", "§HostAdapter")
        self.on_main({S00: old, S05: new})
        self.on_feat({S00: old.replace("## HostAdapter", "## 宿主适配器")})
        self.assertFinding(self.repo.run(), "警", "index", "Changes 指的节「HostAdapter」在 00 里不存在")


class HandoffOnlyLocally(Case):
    def test_quiet_in_ci(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.on_feat({"src/a.ts": "export const a = 1;\n"})
        res = self.repo.run(env=PR_ENV)
        self.assertNoFinding(res, "handoff")

    def test_still_reminds_locally(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.on_feat({"src/a.ts": "export const a = 1;\n"})
        self.assertFinding(self.repo.run(), "警", "handoff", "plan.md 没动")

    def test_stop_hook_mode_still_warns(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.repo.write("src/b.ts", "export const b = 2;\n")
        res = self.repo.run("--handoff")
        self.assertIn("plan.md 没动", res.out + res.err)


class NotesOnlyNewLines(Case):
    CFG = {"modules": {"notes": {"path": "../x-notes", "sensitive": ["定价"]}}}

    def test_old_occurrence_is_not_repeated_on_unrelated_edits(self):
        r = self.new_repo(config=self.CFG)
        self.on_main({"docs/models.md": "# 模型\n各家模型的定价见官网。\n"}, repo=r)
        self.on_feat({"docs/models.md": "# 模型\n各家模型的定价见官网。\n\n补一句无关的话。\n"}, repo=r)
        self.assertNoFinding(r.run(), "notes")

    def test_new_occurrence_warns(self):
        r = self.new_repo(config=self.CFG)
        self.on_main({"docs/models.md": "# 模型\n"}, repo=r)
        self.on_feat({"docs/models.md": "# 模型\n我们的定价策略是……\n"}, repo=r)
        self.assertFinding(r.run(), "警", "notes", "敏感词「定价」")

    def test_full_report_scans_whole_files(self):
        r = self.new_repo(config=self.CFG)
        self.on_main({"docs/models.md": "# 模型\n各家模型的定价见官网。\n"}, repo=r)
        self.assertFinding(r.run("--all", "--report"), "警", "notes", "敏感词「定价」")


class ShapeIntroOnlyNewSpecs(Case):
    OLD_BODY = "\n## 背景\n接入 sdd 之前写的。\n\n## 验收标准\n1. a\n"

    def adopted(self, files):
        """接入已有项目：老 spec 在接入时就有，config 记下 baseline_commit。"""
        r = self.repo
        for p, t in files.items():
            r.write(p, t)
        r.commit("接入前已有")
        cfg = json.loads(r.read(".sdd/config.json")) if r.exists(".sdd/config.json") else {}
        cfg["baseline_commit"] = r.head()
        r.write(".sdd/config.json", json.dumps(cfg))
        r.commit("记下 baseline")
        r.branch("feat")

    def test_old_spec_without_intro_is_not_nagged_when_edited(self):
        self.adopted({S05: spec_text(body=self.OLD_BODY)})
        self.on_feat({S05: spec_text(body=self.OLD_BODY + "\n补一句。\n")})
        self.assertNotHas(self.repo.run(), "shape", "第一节")

    def test_without_a_baseline_every_spec_counts_as_new(self):
        # init 起步的项目没有 baseline_commit，前一个 PR 写的 spec 改坏了第一节也要报
        self.on_main({S05: spec_text(body="\n## 给你看的一页\n做什么：x\n\n## 验收标准\n1. a\n")})
        self.on_feat({S05: spec_text(body=self.OLD_BODY)})
        self.assertFinding(self.repo.run(), "警", "shape", "第一节应该是「给你看的一页」")

    def test_new_spec_without_intro_warns(self):
        self.on_main({})
        self.on_feat({S05: spec_text(body=self.OLD_BODY)})
        self.assertFinding(self.repo.run(), "警", "shape", "第一节应该是「给你看的一页」")

    def test_full_report_checks_every_spec(self):
        self.on_main({S05: spec_text(body=self.OLD_BODY)})
        self.assertFinding(self.repo.run("--all", "--report"), "警", "shape", "第一节应该是「给你看的一页」")


if __name__ == "__main__":
    unittest.main()
