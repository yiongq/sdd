"""shape：heavy 的草稿缺「防谁和怎么定级」一节，只警。

只在起草时提醒：批过 ready 的、已冻结的、不是 heavy 的都不报；它是警，不让检查失败。"""
import unittest

from helpers import RepoCase, approved, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
MSG = "缺「防谁和怎么定级」一节"
BODY = ("\n## 给你看的一页\n做什么：示例\n怎么算做完：\n1. 能跑（验收 1）\n\n## 外部依据\n无外部依赖，未调研\n\n"
        "## 一直要成立的规矩\n- 不丢数据\n%s\n## 验收标准\n1. 能跑（人工）\n\n## 开放问题\n（无）\n\n## 修订记录\n")
SECTION = "\n## 防谁和怎么定级\n- 防谁：能往输入框里贴任意文字的人\n- 不防什么：已经拿到本机账号的人\n- 定级表：\n  - blocker：机密越过边界\n"


class ThreatSection(RepoCase):
    def write_spec(self, tier="heavy — 碰凭据", status="draft", section="", header_extra="", args=()):
        r = self.repo
        r.branch("feat")
        r.write(S05, spec_text(title="05 · 示例", status=status, tier=tier, header_extra=header_extra, body=BODY % section))
        r.write(P05, plan_text())
        r.commit("spec")
        return r.run(*args)

    def hits(self, res):
        return [l for l in res.lines_of("shape") if MSG in l]

    def test_heavy_draft_without_the_section_warns(self):
        res = self.write_spec()
        self.assertFinding(res, "警", "shape", MSG)
        self.assertFalse(res.has("拦", "shape", MSG), "只警，不拦")

    def test_heavy_draft_with_the_section_is_quiet(self):
        self.assertEqual([], self.hits(self.write_spec(section=SECTION)))

    def test_heading_with_a_suffix_still_counts(self):
        self.assertEqual([], self.hits(self.write_spec(section=SECTION.replace("## 防谁和怎么定级", "## 防谁、不防什么和定级"))))

    def test_standard_draft_is_not_asked_for_it(self):
        self.assertEqual([], self.hits(self.write_spec(tier="standard — 改了导出格式")))

    def test_lite_draft_is_not_asked_for_it(self):
        self.assertEqual([], self.hits(self.write_spec(tier="lite — 小改动")))

    def test_heavy_ready_is_not_nagged(self):
        res = self.write_spec(status="ready", header_extra=approved(quote="05 改 ready"))
        self.assertEqual([], self.hits(res))

    def test_full_report_lists_drafts_only(self):
        self.assertEqual(1, len(self.hits(self.write_spec(args=("--all", "--report")))))

    def test_full_report_skips_ready(self):
        res = self.write_spec(status="ready", header_extra=approved(quote="05 改 ready"), args=("--all", "--report"))
        self.assertEqual([], self.hits(res))

    def test_the_section_name_inside_a_code_fence_does_not_count(self):
        res = self.write_spec(section="\n```\n## 防谁和怎么定级\n```\n")
        self.assertEqual(1, len(self.hits(res)))


if __name__ == "__main__":
    unittest.main()
