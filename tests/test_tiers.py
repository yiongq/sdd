"""按档位拦或不拦：设计 7.2 的表，以及 PR 属于哪份 spec、取哪一档。"""
import unittest

from helpers import RepoCase, approved, load_module, plan_text, spec_text

TEST_JS = "import { it, expect } from 'vitest';\nit('login 验收 1: 登录', () => {\n  expect(login()).toBe(true);\n  expect(login(1)).toBe(false);\n});\n"
SRC_JS = "export function login(x) { return !x; }\n"

# 设计 7.2 检查一览，逐格抄成字面量（拦 / 警 / 不跑）
EXPECTED_TABLE = {
    "status": ("block", "block", "block"),
    "approval": ("block", "block", "block"),
    "pairs": ("block", "block", "block"),
    "frozen": ("block", "block", "block"),
    "line-refs": ("block", "block", "block"),
    "todo-files": ("block", "block", "block"),
    "leftovers": ("block", "block", "block"),
    "numbering": ("block", "block", "block"),
    "shape": ("warn", "warn", "warn"),
    "codes": ("warn", "warn", "warn"),
    "index": ("warn", "warn", "warn"),
    "notes": ("warn", "warn", "warn"),
    "handoff": ("warn", "warn", "warn"),
    "timing": ("warn", "warn", "warn"),
    "trace": (None, "block", "block"),
    "tamper": (None, "block", "block"),
    "special-case": (None, "warn", "warn"),
    "review": (None, "block", "block"),
    "red-on-base": (None, None, "warn"),
    "mutants": (None, None, "block"),
    "rerun": (None, "warn", "warn"),
}


class LevelTable(unittest.TestCase):
    def test_table_matches_design_7_2(self):
        self.assertEqual(EXPECTED_TABLE, load_module().LEVEL_TABLE)

    def test_first_eight_checks_block_in_every_tier(self):
        t = load_module().LEVEL_TABLE
        for name in ("status", "approval", "pairs", "frozen", "line-refs", "todo-files", "leftovers", "numbering"):
            self.assertEqual(("block",) * 3, t[name], name)


class TierBehaviour(RepoCase):
    """同一个违规（删断言 + 没评审记录 + 嗅探测试环境），三档的反应不同。"""

    def scenario(self, tier):
        r = self.new_repo(tier="standard" if tier != "lite" else "lite")
        spec = spec_text(title="login", tier="%s — 测试" % tier, status="ready", header_extra=approved(quote="login 开工"))
        files = {"docs/features/login/spec.md": spec, "docs/features/login/plan.md": plan_text(),
                 "src/login.ts": SRC_JS, "src/login.test.ts": TEST_JS}
        for p, t in files.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write("src/login.test.ts", TEST_JS.replace("  expect(login(1)).toBe(false);\n", ""))
        r.write("src/login.ts", SRC_JS + "if (process.env.VITEST) {}\n")
        r.write("docs/features/login/plan.md", plan_text(["- [x] 1. a", "- [ ] 2. owner 验收 → 改 Status"]))
        r.commit("work")
        return r.run()

    def test_lite_runs_none_of_the_standard_checks(self):
        res = self.scenario("lite")
        for check in ("tamper", "review", "trace", "special-case", "rerun"):
            self.assertNoFinding(res, check)
        self.assertEqual(0, res.code, res.dump())

    def test_standard_blocks_tamper_and_review_and_warns_special_case(self):
        res = self.scenario("standard")
        self.assertFinding(res, "拦", "tamper", "删掉的断言")
        self.assertFinding(res, "拦", "review", "没有 log.md")
        self.assertFinding(res, "警", "special-case")
        self.assertEqual(1, res.code, res.dump())

    def test_heavy_blocks_the_same_way(self):
        res = self.scenario("heavy")
        self.assertFinding(res, "拦", "tamper")
        self.assertFinding(res, "拦", "review")
        self.assertFinding(res, "警", "special-case")
        self.assertEqual(1, res.code, res.dump())

    def test_summary_line_names_the_tier(self):
        self.assertIn("档位 lite", self.scenario("lite").out.strip().splitlines()[-1])
        self.assertIn("档位 standard", self.scenario("standard").out.strip().splitlines()[-1])
        self.assertIn("档位 heavy", self.scenario("heavy").out.strip().splitlines()[-1])

    def test_trace_missing_acceptance_blocks_on_implemented_only_from_standard(self):
        for tier, blocked in (("lite", False), ("standard", True), ("heavy", True)):
            with self.subTest(tier=tier):
                self.setUp()
                r = self.new_repo(tier="standard")
                spec_ready = spec_text(title="login", tier="%s — x" % tier, status="ready", header_extra=approved(quote="login 开工"))
                r.write("docs/features/login/spec.md", spec_ready)
                r.write("docs/features/login/plan.md", plan_text())
                r.commit("base")
                r.branch("feat")
                r.write("docs/features/login/spec.md", spec_text(title="login", tier="%s — x" % tier, status="implemented",
                                                               header_extra=approved(quote="login 开工") + "\n" + approved(state="implemented", date="2026-11-01", quote="login 验收通过")))
                r.commit("done")
                res = r.run()
                self.assertEqual(blocked, res.has("拦", "trace"), res.dump())


class PrOwnership(RepoCase):
    def test_pr_without_any_spec_uses_lite_column(self):
        self.repo.branch("feat")
        self.repo.write("AGENTS.md", self.repo.read("AGENTS.md") + "\n看 docs/x.md:3\n")
        self.repo.write("src/a.ts", "export const a = 1;\n")
        self.repo.commit("x")
        res = self.repo.run()
        self.assertFinding(res, "拦", "line-refs")
        for check in ("trace", "tamper", "review", "special-case"):
            self.assertNoFinding(res, check)
        self.assertIn("没动 spec", res.out.strip().splitlines()[-1])

    def test_two_specs_take_the_higher_tier(self):
        lite = spec_text(title="login", tier="lite — 小", status="ready", header_extra=approved(quote="login 开工"))
        std = spec_text(title="05 · 示例", tier="standard — x", status="ready", header_extra=approved())
        files = {"docs/features/login/spec.md": lite, "docs/features/login/plan.md": plan_text(),
                 "docs/architecture/05-demo/spec.md": std, "docs/architecture/05-demo/plan.md": plan_text(), "src/a.ts": SRC_JS}
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write("src/a.ts", SRC_JS + "// x\n")
        self.repo.write("docs/features/login/plan.md", plan_text(["- [x] 1. a"]))
        self.repo.write("docs/architecture/05-demo/plan.md", plan_text(["- [x] 1. a"]))
        self.repo.commit("work")
        res = self.repo.run()
        self.assertFinding(res, "拦", "review", "docs/architecture/05-demo/log.md")
        self.assertFalse(res.has("拦", "review", "docs/features/login/log.md"), "lite 那份不要求评审记录")

    def test_passively_amended_old_spec_does_not_raise_the_pr_tier(self):
        old = spec_text(title="00 · 地基", tier="heavy — 沙箱", status="implemented", header_extra=approved(state="implemented", quote="00 验收通过"))
        new = spec_text(title="05 · 示例", header_extra="Changes: 00 §接口（增补）")
        self.repo.write("docs/architecture/00-foundation/spec.md", old)
        self.repo.write("src/a.ts", SRC_JS)
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write("docs/architecture/00-foundation/spec.md", old.replace("Tier: heavy — 沙箱", "Tier: heavy — 沙箱\nChanged by: 05（§接口）"))
        self.repo.write("docs/architecture/05-demo/spec.md", new)
        self.repo.write("src/a.ts", SRC_JS + "// x\n")
        self.repo.commit("work")
        res = self.repo.run()
        self.assertNoFinding(res, "frozen")
        self.assertNoFinding(res, "pairs")
        self.assertIn("档位 standard", res.out.strip().splitlines()[-1], res.dump())
        mut = self.repo.run("--mutants")
        self.assertIn("不是 heavy", mut.out)

    def test_any_file_in_the_spec_folder_makes_it_the_owner(self):
        spec = spec_text(title="05 · 示例", tier="standard — x", status="ready", header_extra=approved())
        self.repo.write("docs/architecture/05-demo/spec.md", spec)
        self.repo.write("docs/architecture/05-demo/plan.md", plan_text())
        self.repo.write("src/a.ts", SRC_JS)
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write("src/a.ts", SRC_JS + "// x\n")
        self.repo.write("docs/architecture/05-demo/research/notes.md", "# 调研\n")
        self.repo.commit("work")
        self.assertFinding(self.repo.run(), "拦", "review")


if __name__ == "__main__":
    unittest.main()
