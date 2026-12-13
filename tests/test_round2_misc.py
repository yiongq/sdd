"""第二轮评审之后补上的、原来没有任何测试会变红的地方：push 事件里的完整性检查、
半角冒号的证据、--save 写进 config 的提示、--stamp 不碰名字相近的目录、入口页的排序、代号只认标题、
长行和「给你看的一页」的边界、敏感词大小写、.sdd/local/、评审包里的验收矩阵。"""
import json
import os
import shutil
import subprocess
import sys
import unittest

from helpers import (L05, P05, PLAN_DONE, PUSH_ENV, READY, S05, SCRIPT, SRC, SRC_JS, TEST_JS, TST, PrCase, Repo, approved,
                     core_block, implemented_header, plan_text, review_text, spec_text)


class PushKeepsIntegrityChecks(PrCase):
    def test_approval_is_still_checked_on_a_push_event(self):
        r = self.make({S05: spec_text(), P05: plan_text()})
        self.feat(r, {S05: spec_text(status="ready")})
        res = r.run(env=PUSH_ENV)
        self.assertIn("拦 approval docs/architecture/05-demo/spec.md: Status 改成 ready，但没有同时新增 Approved: 行（日期、逐字原话、出处）", res.out)
        self.assertEqual(1, res.code)

    def test_pairs_are_still_checked_on_a_push_event(self):
        r = self.make({S05: READY, P05: plan_text()})
        self.feat(r, {S05: spec_text(status="ready", header_extra=approved() + "\nChanges: 06 §接口（增补）")})
        res = r.run(env=PUSH_ENV)
        self.assertIn("拦 pairs docs/architecture/05-demo/spec.md: Changes 指向的 06 不存在", res.out)

    def test_frozen_is_still_checked_on_a_push_event(self):
        impl = spec_text(status="implemented", header_extra=implemented_header())
        r = self.make({S05: impl, P05: PLAN_DONE})
        self.feat(r, {S05: impl.replace("汇总按月分表", "汇总按周分表")})
        res = r.run(env=PUSH_ENV)
        self.assertIn("拦 frozen docs/architecture/05-demo/spec.md: implemented 的 spec 正文被改动（加 2 行、删 2 行）", res.out)


class ReviewEvidenceColon(PrCase):
    def reviewed(self, findings):
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.feat(r, {L05: review_text(c1[:7], findings)}, "docs: 评审记录")
        return r.run()

    def test_a_half_width_colon_still_counts_as_evidence(self):
        res = self.reviewed(["- [blocker] 越权 · 证据: 红 · 不修：等"])
        self.assertIn("拦 review docs/architecture/05-demo/log.md: [blocker]「越权 · 证据: 红 · 不修：等」带着证据，处置不能是「不修：」", res.out)

    def test_a_half_width_colon_evidence_on_a_major_is_not_reported_as_missing(self):
        res = self.reviewed(["- [major] 命名 · 证据: 复现步骤 · 不修：等价突变"])
        self.assertNotIn("没写证据", res.out)
        self.assertEqual([], [l for l in res.blocks() if " review " in l], res.dump())


class SaveWritesNormalizedMessages(PrCase):
    def test_the_message_saved_into_known_has_no_line_numbers_or_commit_ids(self):
        r = self.make({S05: spec_text() + "\n老引用 spec.md:47\n"})
        res = r.run("--all", "--report", "--save")
        self.assertEqual(0, res.code, res.dump())
        known = json.loads(r.read(".sdd/config.json"))["known"]
        self.assertEqual([{"check": "line-refs", "file": S05, "message": "第 # 行有行号引用「spec.md:#」；引用文档写节名，引用代码写路径 + 函数名"}], known)


class StampLeavesNeighbourDirectoriesAlone(PrCase):
    def stale_copy(self, folder):
        os.makedirs(folder)
        dst = os.path.join(folder, "spec-check.py")
        with open(SCRIPT, encoding="utf-8") as f:
            lines = f.read().split("\n")
        lines[1] = "# sdd:spec-check v=1.0.0 hash=000000000000"
        with open(dst, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(lines))
        return dst

    def run_stamp(self, r, script):
        return subprocess.run([sys.executable, script, "--stamp", "--tier", "standard"], cwd=r.dir, env=r.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_a_skill_directory_whose_name_starts_with_the_project_name_is_not_inside_the_project(self):
        r = self.new_repo()
        sibling = r.dir + "-skill"
        self.addCleanup(shutil.rmtree, sibling, True)
        script = self.stale_copy(os.path.join(sibling, "scripts"))
        with open(script, "rb") as f:
            before = f.read()
        p = self.run_stamp(r, script)
        self.assertEqual(0, p.returncode, p.stderr.decode())
        with open(script, "rb") as f:
            self.assertEqual(before, f.read())
        self.assertNotIn("spec-check:", p.stdout.decode())

    def test_a_script_inside_the_project_is_stamped(self):
        r = self.new_repo()
        script = self.stale_copy(os.path.join(r.dir, ".sdd"))
        p = self.run_stamp(r, script)
        self.assertEqual(0, p.returncode, p.stderr.decode())
        with open(script, encoding="utf-8") as f:
            line2 = f.read().split("\n")[1]
        self.assertRegex(line2, r"^# sdd:spec-check v=2\.14\.0 hash=[0-9a-f]{12}$")
        self.assertNotIn("000000000000", line2)


class IndexOrder(PrCase):
    def test_changes_to_the_same_section_are_listed_by_approval_date(self):
        base = spec_text(title="00 · 地基", status="implemented", header_extra=implemented_header().replace("05", "00") +
                         "\nChanged by: 05（§接口）\nChanged by: 06（§接口）")
        s05 = spec_text(title="05 · 示例", status="ready", header_extra=approved(date="2026-10-25") + "\nChanges: 00 §接口（增补）")
        s06 = spec_text(title="06 · 补充", status="ready", header_extra=approved(date="2026-10-20", quote="06 改 ready") + "\nChanges: 00 §接口（增补）")
        r = self.make({"docs/architecture/00-foundation/spec.md": base, "docs/architecture/00-foundation/plan.md": PLAN_DONE,
                       S05: s05, P05: plan_text(), "docs/architecture/06-more/spec.md": s06, "docs/architecture/06-more/plan.md": plan_text()})
        res = r.run("--index")
        self.assertEqual(0, res.code, res.dump())
        text = r.read("docs/README.md")
        self.assertIn("- 00 §接口 ← 06 ← 05\n", text)


class CodesOnlyFromHeadings(PrCase):
    def test_a_code_mentioned_only_in_the_body_of_decisions_is_not_defined(self):
        r = self.make({S05: READY, P05: plan_text(), "docs/architecture/05-demo/decisions.md": "# 决策\n\n### D1 · 选哪个\n正文里顺口提到 D7，但没有它的标题。\n"})
        self.feat(r, {S05: READY + "\n见 D7。\n"})
        res = r.run()
        self.assertIn("警 codes docs/architecture/05-demo/spec.md: 用到的代号 D7 在本仓库没有定义", res.out)

    def test_a_code_with_a_heading_in_decisions_is_defined(self):
        r = self.make({S05: READY, P05: plan_text(), "docs/architecture/05-demo/decisions.md": "# 决策\n\n### D7 · 选哪个\n正文。\n"})
        self.feat(r, {S05: READY + "\n见 D7。\n"})
        self.assertEqual([], r.run().lines_of("codes"))

    def test_a_code_inside_an_html_comment_line_is_not_checked(self):
        r = self.make({S05: READY, P05: plan_text()})
        self.feat(r, {S05: READY + "\n<!-- 以后参考 D9 -->\n"})
        self.assertEqual([], r.run().lines_of("codes"))


class ShapeEdges(PrCase):
    def intro_spec(self, n_lines):
        # 「给你看的一页」的正文行数 = 内容行 + 它和下一节之间的一个空行
        body = "\n## 给你看的一页\n" + "".join("第 %d 行\n" % i for i in range(n_lines - 1)) + "\n## 验收标准\n1. a\n2. b\n"
        return spec_text(status="draft", body=body)

    def test_the_intro_page_warns_above_40_lines_but_not_at_40(self):
        r = self.make({S05: self.intro_spec(30)})
        self.feat(r, {S05: self.intro_spec(40)})
        self.assertEqual([], [l for l in r.run().lines_of("shape") if "给你看的一页" in l])
        r = self.make({S05: self.intro_spec(30)})
        self.feat(r, {S05: self.intro_spec(41)})
        self.assertIn("警 shape docs/architecture/05-demo/spec.md: 「给你看的一页」有 41 行，超过 40 行", r.run().out)

    def test_a_very_long_line_under_research_is_not_reported_but_elsewhere_it_is(self):
        long_line = "很长的一段。" * 160
        r = self.make({"README.md": "# x\n"})
        self.feat(r, {"docs/architecture/05-demo/research/a.md": "# 调研\n" + long_line + "\n"})
        self.assertEqual([], r.run().lines_of("shape"))
        r = self.make({"README.md": "# x\n"})
        self.feat(r, {"docs/notes.md": "# 调研\n" + long_line + "\n"})
        self.assertIn("警 shape docs/notes.md: 有 1 个新增行超过 600 字符（第 2 行）；一段一件事，拆开写", r.run().out)


class NotesAndHandoffEdges(PrCase):
    def test_sensitive_words_are_matched_without_regard_to_case(self):
        r = self.make({"README.md": "# x\n"}, config={"modules": {"notes": {"path": "../x-notes", "sensitive": ["Pricing"]}}})
        self.feat(r, {"docs/a.md": "# x\n这里讨论了 pricing 策略\n"})
        self.assertIn("警 notes docs/a.md: 公开文档里出现了敏感词「Pricing」", r.run().out)

    def test_changes_under_sdd_local_do_not_count_as_code_changes_for_handoff(self):
        r = self.make({S05: READY, P05: plan_text(), ".gitignore": "\n"})
        r.write(".sdd/local/timing.jsonl", "{}\n")
        self.assertEqual([], r.run().lines_of("handoff"))
        r.write("src/x.ts", "export const x = 1;\n")
        self.assertIn("警 handoff plan.md: 有 1 个 .md 以外的文件改动（如 src/x.ts），但 plan.md 没动；停下前请重写 plan 的「当前」和「交接」", r.run().out)


class ReviewPackMatrix(PrCase):
    def test_the_matrix_stops_at_the_next_section(self):
        matrix = ("\n## 验收矩阵\n\n| 验收号 | 层 |\n|---|---|\n| 1 | 单元 |\n\n## 交接\n作者写的交接话，评审不该在矩阵里看到\n\n## Open\n（无）\n")
        heavy = spec_text(tier="heavy — 沙箱", status="ready", header_extra=approved())
        r = self.make({S05: heavy, P05: plan_text() + matrix})
        self.feat(r, {"src/a.ts": "export const a = 1;\n", P05: plan_text() + matrix + "\n"})
        pack = r.read(r.run("--review-pack").out.strip().splitlines()[-1])
        self.assertIn("| 1 | 单元 |", pack)
        self.assertNotIn("作者写的交接话", pack.split("## 验收矩阵（作者写的，待核对）")[1])


if __name__ == "__main__":
    unittest.main()
