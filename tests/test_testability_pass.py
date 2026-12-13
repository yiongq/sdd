"""shape：heavy 的 spec 这次改成 ready，log.md 里没有「## 可测性试译 · …」的记录，只警。

只在批 ready 的那次改动里提醒；standard 可选、lite 不做，都不报；它是警，不让检查失败。"""
import unittest

from helpers import RepoCase, approved, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
L05 = "docs/architecture/05-demo/log.md"
MSG = "没有「## 可测性试译"
RECORD = "## 可测性试译 · 2026-12-04 · 审过 abc1234\n- 验收 1 · 「能跑」没说在哪个平台上 · 已改 spec\n"


class TestabilityPass(RepoCase):
    def to_ready(self, tier="heavy — 碰凭据", log=None, status="ready"):
        r = self.repo
        r.write(S05, spec_text(title="05 · 示例", status="draft", tier=tier))
        r.write(P05, plan_text())
        r.commit("draft")
        r.branch("feat")
        r.write(S05, spec_text(title="05 · 示例", status=status, tier=tier, header_extra=approved() if status == "ready" else ""))
        if log is not None:
            r.write(L05, log)
        r.commit("docs: 05 改 ready")
        return r.run()

    def hits(self, res):
        return [l for l in res.lines_of("shape") if MSG in l]

    def test_heavy_going_ready_without_a_record_warns(self):
        res = self.to_ready()
        self.assertFinding(res, "警", "shape", MSG)
        self.assertFalse(res.has("拦", "shape", MSG), "只警，不拦")

    def test_log_without_the_heading_still_warns(self):
        self.assertTrue(self.hits(self.to_ready(log="## 挑刺评审 · 2026-12-04 · 审过 abc1234\n结论：通过\n")))

    def test_heavy_going_ready_with_a_record_is_quiet(self):
        self.assertEqual([], self.hits(self.to_ready(log=RECORD)))

    def test_standard_is_not_asked_for_it(self):
        self.assertEqual([], self.hits(self.to_ready(tier="standard — 改了导出格式")))

    def test_heavy_still_in_draft_is_not_asked_yet(self):
        self.assertEqual([], self.hits(self.to_ready(status="draft")))

    def test_spec_that_was_already_ready_is_left_alone(self):
        r = self.repo
        r.write(S05, spec_text(title="05 · 示例", status="ready", tier="heavy — 碰凭据", header_extra=approved()))
        r.write(P05, plan_text())
        r.commit("ready")
        r.branch("feat")
        r.write(S05, r.read(S05) + "\n- 2026-12-04：澄清一句\n")
        r.commit("docs: 修订")
        self.assertEqual([], self.hits(r.run()))


if __name__ == "__main__":
    unittest.main()
