"""总参考的产品简报和「当前阶段的 spec」清单：--status 读页头显示状态，roadmap 检查只警。"""
import unittest

from helpers import PrCase, approved, plan_text, spec_text

MASTER_REF = "docs/architecture/master-reference.md"
S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
S_EXPORT = "docs/features/export/spec.md"
S_OLD = "docs/architecture/00-baseline/spec.md"

BRIEF = "给谁用：小店店主\n典型场景：\n- 月底对账\n怎样算成功：对账不超过十分钟\n永远不做：\n- 代记账\n"
OLD_GOAL = "给谁用：小店店主\n解决什么：对账慢\n永远不做：\n- 代记账\n"
TABLE = "| 阶段 | 目录 | 一句话 | 状态 | 关键决策 |\n|---|---|---|---|---|\n| 1 | `05-demo` | 去重 | draft | 无 |\n"


def master(rows=None, goal=BRIEF):
    text = "# 示例 总参考\n\n一句话：示例\n\n## 目标和不做\n%s\n## 阶段表\n\n%s" % (goal, TABLE)
    if rows is not None:
        text += "\n### 当前阶段的 spec\n\n| spec | 依赖 |\n|---|---|\n" + "".join(r + "\n" for r in rows)
    return text + "\n## 以后再说\n（暂无）\n"


IMPL = spec_text(title="00 · 现状", status="implemented", header_extra=approved("implemented", quote="00 改 implemented"))


class StatusShowsBreakdown(PrCase):
    def test_status_is_read_from_spec_headers_and_missing_folder_is_not_started(self):
        rows = ["| `05-demo` | 无 |", "| `features/export` | 05-demo |", "| `06-report` | export |"]
        r = self.make({MASTER_REF: master(rows), S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(),
                       S_EXPORT: spec_text(title="导出")})
        out = r.run("--status").out
        self.assertIn("当前阶段的 spec（总参考的清单，共 3 条；只是计划，开工仍只认 Status: ready）：\n"
                      "  - 05-demo · ready · 依赖：无\n"
                      "  - features/export · draft · 依赖：05-demo\n"
                      "  - 06-report · 没开始 · 依赖：export\n", out)

    def test_listing_does_not_change_which_spec_is_picked(self):
        # export 排在清单第一行，但它是 draft；开工仍然只挑 ready 的 05
        rows = ["| `features/export` | 无 |", "| `05-demo` | export |"]
        r = self.make({MASTER_REF: master(rows), S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(),
                       S_EXPORT: spec_text(title="导出")})
        self.assertIn("当前 spec：%s" % S05, r.run("--status").out)

    def test_no_listing_prints_nothing(self):
        r = self.make({MASTER_REF: master(), S05: spec_text()})
        self.assertNotIn("当前阶段的 spec", r.run("--status").out)


class RoadmapCheck(PrCase):
    def test_new_spec_missing_from_listing_warns(self):
        r = self.make({MASTER_REF: master(["| `05-demo` | 无 |"]), S05: spec_text()})
        self.feat(r, {S_EXPORT: spec_text(title="导出")})
        res = r.run()
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["警 roadmap %s: 这份 spec（draft）不在总参考「当前阶段的 spec」清单里；属于当前阶段就加一行" % S_EXPORT],
                         res.lines_of("roadmap"))

    def test_listed_by_number_dirname_path_or_link_is_quiet(self):
        for row in ("| 05 | 无 |", "| `05-demo` | 无 |", "| `docs/architecture/05-demo` | 无 |", "| [去重](05-demo/spec.md) | 无 |"):
            r = self.make({MASTER_REF: master([row])})
            self.feat(r, {S05: spec_text()})
            self.assertNoFinding(r.run(), "roadmap")

    def test_finished_specs_from_earlier_phases_are_not_expected_in_listing(self):
        r = self.make({MASTER_REF: master(["| `05-demo` | 无 |"]), S05: spec_text(), S_OLD: IMPL})
        res = r.run("--all", "--report")
        self.assertNoFinding(res, "roadmap")

    def test_hand_written_status_without_spec_warns(self):
        r = self.make({MASTER_REF: master(), S05: spec_text()})
        rows = ["| `05-demo` | 无 |", "| `06-report` | 无 | 在做 |", "| `07-later` | 无 | 没开始 |", "| `08-plain` | 无 |"]
        self.feat(r, {MASTER_REF: master(rows)})
        res = r.run()
        self.assertEqual(["警 roadmap %s: 清单里的「06-report」写了状态「在做」，却找不到对应的 spec；名字要和 spec 的目录名一致，状态不用手填" % MASTER_REF],
                         res.lines_of("roadmap"))

    def test_missing_brief_and_listing_are_reported_only_by_all_report(self):
        r = self.make({MASTER_REF: master(goal=OLD_GOAL), S05: spec_text()})
        self.feat(r, {S_EXPORT: spec_text(title="导出")})
        self.assertNoFinding(r.run(), "roadmap")
        res = r.run("--all", "--report")
        self.assertEqual(0, res.code, res.dump())
        self.assertFinding(res, "警", "roadmap", "「目标和不做」里还没有产品简报的四项")
        self.assertFinding(res, "警", "roadmap", "阶段表下面还没有「### 当前阶段的 spec」清单")
        self.assertEqual(2, len(res.lines_of("roadmap")), res.dump())

    def test_complete_master_reference_is_quiet_under_all_report(self):
        r = self.make({MASTER_REF: master(["| `05-demo` | 无 |"]), S05: spec_text()})
        self.assertNoFinding(r.run("--all", "--report"), "roadmap")

    def test_lite_project_is_not_checked(self):
        r = self.make({MASTER_REF: master(goal=OLD_GOAL), "docs/features/export/spec.md": spec_text(title="导出", tier="lite — 测试用")}, tier="lite")
        self.assertNoFinding(r.run("--all", "--report"), "roadmap")


if __name__ == "__main__":
    unittest.main()
