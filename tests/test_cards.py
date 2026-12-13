"""查漏之后加的检查（卡 30a、31–48 里要脚本判断的部分）：门禁文件（31）、交 owner 的 blocker（33）、
以后再说（34）、R 代号（35）、overview / 运维手册 / 总参考的体量和该同步没同步（30a、36）、被删改的规矩（44，在 test_round2_tamper.py）、
--status 的「要你做的」（48）、评审之后允许改的范围（细化）。每条断言都是字面量。"""
import json
import unittest

from helpers import (IMPL, L05, P05, PLAN_DONE, PUSH_ENV, READY, S05, SRC, SRC_JS, TEST_JS, TST, PrCase, approved, implemented_header,
                     load_module, plan_text, review_text, spec_text)

def assert_none(case, res, check, code=0):
    """这个检查一行都没出，并且脚本是正常跑完的。只断言「没有某行」的话，脚本崩了（退出码 2）也是绿的。"""
    case.assertEqual(code, res.code, res.dump())
    case.assertEqual([], res.lines_of(check), res.dump())


GATE_TAIL = "：这类 PR 不开自动合并，由 owner 来合；评审包（--review-pack）会列出这处改动"


def gate(word, label):
    return "%s门禁文件（%s）%s" % (word, label, GATE_TAIL)


class GateFiles(PrCase):
    def test_each_gate_file_change_is_listed_for_the_owner(self):
        cases = [(".github/workflows/ci.yml", "name: ci\n", "name: ci2\n", "CI 流程"),
                 ("lefthook.yml", "a: 1\n", "a: 2\n", "提交钩子"),
                 (".claude/settings.json", "{}\n", "{\"hooks\": {}}\n", "agent 的设置和钩子"),
                 (".sdd/config.json", "{}\n", "{\"target_branch\": \"main\"}\n", "sdd 的配置"),
                 (".sdd/spec-check.py", "# 老\n", "# 新\n", "检查脚本本身"),
                 ("vitest.config.ts", "export default {};\n", "export default { test: {} };\n", "测试运行配置"),
                 ("playwright.config.ts", "export default {};\n", "export default { use: {} };\n", "测试运行配置"),
                 ("pytest.ini", "[pytest]\nminversion = 7\n", "[pytest]\nminversion = 8\n", "测试运行配置"),
                 ("conftest.py", "X = 1\n", "X = 2\n", "测试运行配置"),
                 ("tests/conftest.py", "X = 1\n", "X = 2\n", "测试运行配置"),
                 ("package.json", json.dumps({"scripts": {"test": "vitest run"}}) + "\n", json.dumps({"scripts": {"test": "vitest run --silent"}}) + "\n",
                  "测试脚本 package.json 的 scripts.test*"),
                 ("pyproject.toml", "[tool.pytest.ini_options]\nminversion = \"7\"\n", "[tool.pytest.ini_options]\nminversion = \"8\"\n",
                  "测试运行配置 pyproject.toml 里 pytest 的段落")]
        for path, before, after, label in cases:
            with self.subTest(path=path):
                self.setUp()
                res = self.weaken(path, before, after, spec=False, files={path: before})
                self.assertIn("警 gate-files %s: %s" % (path, gate("改了", label)), res.out)
                self.assertEqual([], [l for l in res.lines_of("gate-files") if l.startswith("拦")])

    def test_added_deleted_and_renamed_gate_files_are_listed_too(self):
        r = self.make({"README.md": "# x\n", "lefthook.yml": "a: 1\n", "vitest.config.ts": "export default {};\n"})
        r.git("rm", "-q", "lefthook.yml")
        r.git("mv", "vitest.config.ts", "vitest.config.ts.bak")
        self.feat(r, {".github/workflows/new.yml": "name: new\n"})
        res = r.run()
        self.assertIn("警 gate-files .github/workflows/new.yml: " + gate("新加了", "CI 流程"), res.out)
        self.assertIn("警 gate-files lefthook.yml: " + gate("删掉了", "提交钩子"), res.out)
        self.assertIn("警 gate-files vitest.config.ts.bak: " + gate("改名了", "测试运行配置"), res.out)

    def test_changes_that_are_not_gate_files_are_not_listed(self):
        before_pkg = json.dumps({"name": "a", "scripts": {"test": "vitest run", "build": "tsc"}}) + "\n"
        after_pkg = json.dumps({"name": "b", "scripts": {"test": "vitest run", "build": "tsc -b"}}) + "\n"
        r = self.make({"README.md": "# x\n", "package.json": before_pkg, "pyproject.toml": "[project]\nname = \"a\"\n", SRC: SRC_JS})
        self.feat(r, {"README.md": "# y\n", "package.json": after_pkg, "pyproject.toml": "[project]\nname = \"b\"\n", SRC: SRC_JS + "// 改\n"})
        assert_none(self, r.run(), "gate-files")

    def test_not_on_a_push_event_not_staged_and_not_in_the_full_report(self):
        r = self.make({".github/workflows/ci.yml": "name: ci\n"})
        self.feat(r, {".github/workflows/ci.yml": "name: ci2\n"})
        assert_none(self, r.run(env=PUSH_ENV), "gate-files")
        assert_none(self, r.run("--all", "--report"), "gate-files")
        r.write(".github/workflows/ci.yml", "name: ci3\n")
        r.stage(".github/workflows/ci.yml")
        assert_none(self, r.run("--staged"), "gate-files")

    def test_new_known_entries_without_a_message_are_reported(self):
        base = json.dumps({"known": [{"check": "todo-files", "file": "OLD.md", "message": "x"}, {"check": "status", "file": "docs/old/spec.md"}]})
        after = json.dumps({"known": [{"check": "todo-files", "file": "OLD.md", "message": "x"}, {"check": "status", "file": "docs/old/spec.md"},
                                      {"check": "todo-files", "file": "TODO.md"}, {"check": "line-refs", "file": "a.md", "message": "第 # 行"}]})
        res = self.weaken(".sdd/config.json", base, after, spec=False)
        self.assertIn("警 gate-files .sdd/config.json: known 里新增了不带 message 的条目（todo-files · TODO.md）：它会放过这个文件里这一类的全部发现，"
                      "包括以后新冒出来的；要登记就跑 --all --report --save 生成带 message 的条目，并请 owner 看过", res.out)
        self.assertEqual(1, len([l for l in res.lines_of("gate-files") if "known 里新增了" in l]), res.dump())

    def test_old_wildcard_entries_and_entries_with_a_message_are_not_reported(self):
        base = json.dumps({"known": [{"check": "status", "file": "docs/old/spec.md"}]})
        after = json.dumps({"known": [{"check": "status", "file": "docs/old/spec.md"}, {"check": "line-refs", "file": "a.md", "message": "第 # 行"}]})
        res = self.weaken(".sdd/config.json", base, after, spec=False)
        self.assertEqual([], [l for l in res.lines_of("gate-files") if "known 里新增了" in l])
        self.assertIn("警 gate-files .sdd/config.json: " + gate("改了", "sdd 的配置"), res.out)

    def test_a_config_that_does_not_parse_does_not_crash_the_check(self):
        res = self.weaken(".sdd/config.json", "{}\n", "{ 这不是 JSON\n", spec=False)
        self.assertEqual(2, res.code, res.dump())

    def test_known_cannot_silence_the_gate_file_warnings(self):
        after = json.dumps({"known": [{"check": "gate-files", "file": ".sdd/config.json"}, {"check": "gate-files", "file": ".github/workflows/ci.yml"}]})
        r = self.make({".sdd/config.json": "{}\n", ".github/workflows/ci.yml": "name: ci\n"})
        self.feat(r, {".sdd/config.json": after, ".github/workflows/ci.yml": "name: ci2\n"})
        res = r.run()
        self.assertEqual(4, len(res.lines_of("gate-files")), res.dump())  # 两个文件各一条，known 里两条新增的无 message 条目各一条
        self.assertNotIn("已知不合规", res.out)

    def test_the_review_pack_lists_the_gate_file_changes(self):
        r = self.make({S05: READY, P05: plan_text(), ".github/workflows/ci.yml": "name: ci\n"})
        self.feat(r, {".github/workflows/ci.yml": "name: ci2\n", P05: PLAN_DONE})
        pack = r.read(r.run("--review-pack").out.strip().splitlines()[-1])
        self.assertIn("## 门禁文件的改动、该同步没同步的文档、被删改的规矩（只报警，评审要逐条核对）", pack)
        self.assertIn("- 警 gate-files .github/workflows/ci.yml: " + gate("改了", "CI 流程"), pack)


class OwnerHandoff(PrCase):
    BLOCKER = "- [blocker] 越权读取 · 证据：测试修前红 · 交 owner"
    WARN = ("警 review docs/architecture/05-demo/log.md: [blocker]「越权读取」带着证据，处置是交 owner：结论照写，但不要开自动合并；"
            "把它写进 plan 的「需要你」，owner 回了（log.md 里加一行「owner 回复：…」）再合")

    def reviewed(self, findings, need="无", replies=""):
        plan = plan_text(["- [x] 1. 做完", "- [ ] 2. owner 验收 → 改 Status"], need=need)
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS})
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: plan}, "feat: 实现")
        self.feat(r, {L05: review_text(c1[:7], findings)}, "docs: 评审记录")
        if replies:
            self.feat(r, {L05: review_text(c1[:7], findings) + replies}, "docs: owner 回复")
        return r

    def test_a_blocker_handed_to_the_owner_warns_but_does_not_block(self):
        res = self.reviewed([self.BLOCKER]).run()
        self.assertIn(self.WARN + "；现在 plan 的「需要你」是空的", res.out)
        self.assertEqual([], [l for l in res.lines_of("review") if l.startswith("拦")], res.dump())

    def test_the_warning_does_not_complain_about_the_plan_when_it_already_has_the_entry(self):
        res = self.reviewed([self.BLOCKER], need="越权读取这条，回「放行」或「修」").run()
        self.assertIn(self.WARN + "\n", res.out)

    def test_a_reply_line_in_the_log_answers_it(self):
        for reply in ("owner 回复：越权读取 · 「放行，下个 spec 再修」\n", "- owner 回复：全部 · 「都放行」\n", "owner 回复：越权 读取、这条放行\n"):
            with self.subTest(reply=reply):
                self.setUp()
                res = self.reviewed([self.BLOCKER], replies=reply).run()
                self.assertEqual([], [l for l in res.lines_of("review") if "交 owner" in l], res.dump())
                self.assertEqual(0, res.code, res.dump())

    def test_a_reply_about_something_else_does_not_answer_it(self):
        res = self.reviewed([self.BLOCKER], replies="owner 回复：别的事 · 「好」\n").run()
        self.assertIn(self.WARN, res.out)

    def test_a_reply_written_before_the_record_belongs_to_an_older_round(self):
        old = "## 评审 · 2026-10-01 · 审过 0000000\n结论：通过\nowner 回复：越权读取 · 「上一轮放行了」\n\n"
        r = self.make({S05: READY, P05: plan_text(), TST: TEST_JS, SRC: SRC_JS, L05: old})
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.feat(r, {L05: old + review_text(c1[:7], [self.BLOCKER])}, "docs: 评审记录")
        self.assertIn(self.WARN, r.run().out)
        self.assertIn("交 owner 还没回（05）：[blocker] 越权读取", r.run("--status").out)

    def test_only_blockers_with_evidence_get_the_warning(self):
        res = self.reviewed(["- [major] 命名 · 证据：复现步骤 · 交 owner", "- [建议] 函数名 · 无证据 · 交 owner",
                             "- [blocker] 感觉不对 · 交 owner"]).run()
        self.assertEqual([], [l for l in res.lines_of("review") if "处置是交 owner" in l], res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_status_lists_every_hand_off_that_has_no_reply(self):
        r = self.reviewed([self.BLOCKER, "- [major] 命名不统一 · 证据：复现步骤 · 交 owner", "- [建议] 注释 · 无证据 · 不修：只算建议"])
        out = r.run("--status").out
        self.assertIn("要你做的（2 条）：\n  - 交 owner 还没回（05）：[blocker] 越权读取\n  - 交 owner 还没回（05）：[major] 命名不统一\n", out)

    def test_status_drops_the_ones_the_owner_has_answered(self):
        r = self.reviewed([self.BLOCKER, "- [major] 命名不统一 · 证据：复现步骤 · 交 owner"], replies="owner 回复：越权读取 · 「放行」\n")
        out = r.run("--status").out
        self.assertIn("要你做的（1 条）：\n  - 交 owner 还没回（05）：[major] 命名不统一\n", out)
        self.assertNotIn("越权读取", out)


LATER_PARAGRAPH = "这一节记说好以后回来做的事，每条一行，格式是：什么事 · 谁做 · 什么时候做或挡着什么 · 出处。\n"
MASTER = ("# 示例 总参考\n\n一句话：示例\n\n## 阶段表\n\n| 阶段 | 目录 | 一句话 | 状态 | 关键决策 |\n|---|---|---|---|---|\n"
          "| 5 | `05-demo` | 同一张发票扫两次只算一次 | ready | 无 |\n\n## 以后再说\n<!-- sdd-note: 例子 · 谁 · 挡着 · 出处 -->\n" + LATER_PARAGRAPH + "\n%s\n")


class Later(PrCase):
    OPEN_PLAN = PLAN_DONE.replace("## Open\n（无）", "## Open\n- 还要不要支持 PDF？")
    OPEN_SPEC_READY = READY.replace("## 开放问题\n（无）", "## 开放问题\n- 要不要支持 PDF？")
    OPEN_SPEC_IMPL = spec_text(status="implemented", header_extra=implemented_header()).replace("## 开放问题\n（无）", "## 开放问题\n- 要不要支持 PDF？")
    MSG = ("改成 implemented 时，%s 还有内容；没了结的挪进总参考的「以后再说」一节（docs/architecture/master-reference.md，lite 是 docs/later.md），"
           "已经定了的，就把那一节改成（无）")

    def transition(self, spec_ready, spec_impl, plan_ready, plan_impl, env=None):
        r = self.make({S05: spec_ready, P05: plan_ready, TST: TEST_JS})
        self.feat(r, {S05: spec_impl, P05: plan_impl}, "docs: implemented")
        return r.run(env=env)

    def test_an_open_item_in_the_plan_is_reported_at_the_transition(self):
        res = self.transition(READY, spec_text(status="implemented", header_extra=implemented_header()), plan_text(), self.OPEN_PLAN)
        self.assertIn("警 later docs/architecture/05-demo/spec.md: " + self.MSG % "plan 的 Open", res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_an_open_question_in_the_spec_is_reported_at_the_transition(self):
        res = self.transition(self.OPEN_SPEC_READY, self.OPEN_SPEC_IMPL, plan_text(), PLAN_DONE)
        self.assertIn("警 later docs/architecture/05-demo/spec.md: " + self.MSG % "spec 的「开放问题」", res.out)

    def test_both_are_named_together(self):
        res = self.transition(self.OPEN_SPEC_READY, self.OPEN_SPEC_IMPL, plan_text(), self.OPEN_PLAN)
        self.assertIn(self.MSG % "spec 的「开放问题」、plan 的 Open", res.out)

    def test_none_written_in_any_of_the_usual_ways_is_fine(self):
        for none in ("（无）", "无", "没有", "（暂无）", "<!-- 以后填 -->\n（无）"):
            with self.subTest(none=none):
                self.setUp()
                res = self.transition(READY, IMPL, plan_text(), PLAN_DONE.replace("## Open\n（无）", "## Open\n" + none))
                assert_none(self, res, "later")

    def test_only_the_transition_itself_is_checked(self):
        # ready 到 ready、已经 implemented 之后再改页头、push 事件，都不报
        r = self.make({S05: READY, P05: plan_text()})
        self.feat(r, {P05: self.OPEN_PLAN})
        assert_none(self, r.run(), "later")
        res = self.transition(READY, spec_text(status="implemented", header_extra=implemented_header()), plan_text(), self.OPEN_PLAN, env=PUSH_ENV)
        assert_none(self, res, "later")
        impl_open = spec_text(status="implemented", header_extra=implemented_header())
        r = self.make({S05: impl_open, P05: self.OPEN_PLAN})
        self.feat(r, {S05: impl_open.replace("Tier: standard — 测试用", "Tier: standard — 测试用\nChanged by: 06（§验收标准）")})
        assert_none(self, r.run(), "later", code=1)  # 06 不存在，pairs 会拦；这里只看 later

    def test_status_counts_the_entries_and_lists_the_ones_that_block_release(self):
        entries = ("- 补 PIA 影响评估 · owner · 挡上线：接第一个真客户之前 · 06 plan\n- 弃用页出现 Haiku 4.5 时换默认模型 · agent · 弃用页更新时 · claude-5-5-models plan\n"
                   "1. 重跑一次 live · owner · 挡 04 验收 · 03 plan\n- [ ] 只写了两段 · agent\n```\n- 围栏里的 · x · 挡y · z\n```\n")
        r = self.make({"docs/architecture/master-reference.md": MASTER % entries})
        out = r.run("--status").out
        self.assertIn("以后再说：共 4 条（docs/architecture/master-reference.md），其中挡上线 2 条：\n"
                      "  - 补 PIA 影响评估 · owner · 挡上线：接第一个真客户之前 · 06 plan\n"
                      "  - 重跑一次 live · owner · 挡 04 验收 · 03 plan\n", out)
        self.assertIn("要你做的（2 条）：\n  - 挡上线的「以后再说」：补 PIA 影响评估 · owner · 挡上线：接第一个真客户之前 · 06 plan\n"
                      "  - 挡上线的「以后再说」：重跑一次 live · owner · 挡 04 验收 · 03 plan\n", out)

    def test_entries_inside_html_comments_are_not_counted(self):
        entries = ("<!--\n- 注释里的 · 谁 · 挡上线 · 出处\n-->\n- 真的一条 · agent · 下个月 · 05 plan\n")
        r = self.make({"docs/architecture/master-reference.md": MASTER % entries})
        out = r.run("--status").out
        self.assertIn("以后再说：共 1 条（docs/architecture/master-reference.md）\n", out)
        self.assertNotIn("其中挡上线", out)

    def test_status_with_an_empty_section_says_zero_and_asks_nothing(self):
        r = self.make({"docs/architecture/master-reference.md": MASTER % "（暂无）"})
        out = r.run("--status").out
        self.assertIn("以后再说：共 0 条（docs/architecture/master-reference.md）\n", out)
        self.assertNotIn("要你做的", out)
        self.assertNotIn("其中挡上线", out)

    def test_status_without_the_section_says_nothing_about_it(self):
        r = self.make({"docs/architecture/master-reference.md": "# 总参考\n\n## 阶段表\n"})
        res = r.run("--status")
        self.assertEqual(0, res.code, res.dump())
        self.assertNotIn("以后再说", res.out)

    def test_lite_projects_keep_theirs_in_docs_later_md(self):
        later = ("# 以后再说\n\n" + LATER_PARAGRAPH + "\n- 补文档 · agent · 下个月 · 02 plan\n- 买域名 · owner · 挡上线 · 03 plan\n")
        r = self.make({"docs/later.md": later}, tier="lite")
        out = r.run("--status").out
        self.assertIn("以后再说：共 2 条（docs/later.md），其中挡上线 1 条：\n  - 买域名 · owner · 挡上线 · 03 plan\n", out)

    def test_a_blocking_marker_in_another_column_does_not_count(self):
        entries = "- 挡着的事 · 挡上线的人 · 下个月 · 挡 04\n"
        r = self.make({"docs/architecture/master-reference.md": MASTER % entries})
        out = r.run("--status").out
        self.assertIn("以后再说：共 1 条（docs/architecture/master-reference.md）\n", out)
        self.assertNotIn("其中挡上线", out)


class ProjectCodes(PrCase):
    def test_r_codes_are_defined_by_headings_in_the_project_decisions_file(self):
        decisions = "# 项目级拍板\n\n### R3 · 用什么许可证\n选 MIT。\n\n## owner 原话\n（无）\n"
        r = self.make({S05: READY, P05: plan_text(), "docs/decisions.md": decisions})
        self.feat(r, {S05: READY + "\n许可证见 R3。还有 R9 没记。\n"})
        res = r.run()
        self.assertIn("警 codes docs/architecture/05-demo/spec.md: 用到的代号 R9 在本仓库没有定义（决策卡 / 证据 / 突变的标题里找不到）；正文先写规则本身", res.out)
        self.assertEqual(1, len(res.lines_of("codes")), res.dump())

    def test_an_existing_adr_folder_is_the_register(self):
        r = self.make({S05: READY, P05: plan_text(), "docs/adr/0004-license.md": "# R4 · 用什么许可证\n"})
        self.feat(r, {S05: READY + "\n见 R4。\n"})
        assert_none(self, r.run(), "codes")

    def test_a_code_only_mentioned_in_the_body_of_the_project_file_is_not_defined(self):
        r = self.make({S05: READY, P05: plan_text(), "docs/decisions.md": "# 拍板\n\n### R1 · x\n后来又提到 R2。\n"})
        self.feat(r, {S05: READY + "\n见 R2。\n"})
        self.assertIn("用到的代号 R2 在本仓库没有定义", r.run().out)

    def test_words_that_merely_end_in_r_and_digits_are_not_codes(self):
        r = self.make({S05: READY, P05: plan_text()})
        self.feat(r, {S05: READY + "\n用 ER2 和 CR7 和 PR12 做例子。\n"})
        assert_none(self, r.run(), "codes")


class SizeAlarms(PrCase):
    def doc(self, n):
        return "".join("行 %d\n" % i for i in range(n))

    def test_the_three_documents_warn_one_line_over_their_limit_and_not_at_it(self):
        cases = [("docs/architecture/overview.md", 200, "overview 共 %d 行，超过上限 200 行；只写现在是什么样；过去为什么这么定放 decisions.md 和各份 spec"),
                 ("docs/ops/runbook.md", 300, "运维手册 共 %d 行，超过上限 300 行；按操作拆开"),
                 ("docs/architecture/master-reference.md", 80, "总参考 共 %d 行，超过上限 80 行；只放目标和不做、阶段表、以后再说；其余挪走")]
        for path, limit, msg in cases:
            with self.subTest(path=path):
                self.setUp()
                r = self.make({"README.md": "# x\n"})
                self.feat(r, {path: self.doc(limit)})
                assert_none(self, r.run(), "shape")
                self.feat(r, {path: self.doc(limit + 1)})
                self.assertIn("警 shape %s: %s" % (path, msg % (limit + 1)), r.run().out)

    def test_limits_in_the_config_override_them(self):
        cfg = {"limits": {"overview_lines": 10, "runbook_lines": 20, "master_lines": 30}}
        r = self.make({"README.md": "# x\n"}, config=cfg)
        self.feat(r, {"docs/architecture/overview.md": self.doc(11), "docs/ops/runbook.md": self.doc(21), "docs/architecture/master-reference.md": self.doc(31)})
        out = r.run().out
        self.assertIn("overview 共 11 行，超过上限 10 行", out)
        self.assertIn("运维手册 共 21 行，超过上限 20 行", out)
        self.assertIn("总参考 共 31 行，超过上限 30 行", out)

    def test_a_document_this_pr_did_not_touch_is_not_measured(self):
        r = self.make({"docs/architecture/overview.md": self.doc(250)})
        self.feat(r, {"README.md": "# y\n"})
        assert_none(self, r.run(), "shape")


class DocsSync(PrCase):
    OVERVIEW = "docs/architecture/overview.md"
    RUNBOOK = "docs/ops/runbook.md"
    SYNC_OVERVIEW = ("却没动 docs/architecture/overview.md；它写的是现在的样子，该跟着改就在同一个 PR 里改"
                     "（spec 还没做完的话，等改成 implemented 的那个 PR 也行），不用改就在评审里说一句")
    SYNC_RUNBOOK = "却没动 docs/ops/runbook.md；改了部署脚本、迁移或环境变量，同一个 PR 里更新运维手册和 .env.example"
    WITH_API = READY.replace("## 接口\n无", "## 接口\n- scan(dir): Record[]")

    def test_a_changed_interface_section_without_the_overview_is_reported(self):
        r = self.make({S05: READY, P05: plan_text(), self.OVERVIEW: "# overview\n"})
        self.feat(r, {S05: self.WITH_API})
        res = r.run()
        self.assertIn("警 docs-sync docs/architecture/overview.md: 本 PR 改了 spec 的「接口」一节（05），%s" % self.SYNC_OVERVIEW, res.out)
        self.assertEqual(0, res.code, res.dump())

    def test_touching_the_overview_too_is_enough(self):
        r = self.make({S05: READY, P05: plan_text(), self.OVERVIEW: "# overview\n"})
        self.feat(r, {S05: self.WITH_API, self.OVERVIEW: "# overview\n新加了 scan\n"})
        assert_none(self, r.run(), "docs-sync")

    def test_a_project_without_an_overview_is_not_nagged_about_interface_changes(self):
        r = self.make({S05: READY, P05: plan_text()})
        self.feat(r, {S05: self.WITH_API})
        assert_none(self, r.run(), "docs-sync")

    def test_other_sections_changing_or_removing_the_interface_content(self):
        r = self.make({S05: self.WITH_API, P05: plan_text(), self.OVERVIEW: "# overview\n"})
        self.feat(r, {S05: self.WITH_API.replace("2. 汇总按月分表\n3.", "2. 汇总按季度分表\n3.")})
        assert_none(self, r.run(), "docs-sync")
        self.feat(r, {S05: READY})
        self.assertIn("本 PR 改了 spec 的「接口」一节（05）", r.run().out)

    def test_a_new_spec_counts_only_when_its_interface_has_content(self):
        r = self.make({self.OVERVIEW: "# overview\n"})
        self.feat(r, {S05: READY, P05: plan_text()})
        assert_none(self, r.run(), "docs-sync")
        r = self.make({self.OVERVIEW: "# overview\n"})
        self.feat(r, {S05: self.WITH_API, P05: plan_text()})
        self.assertIn("本 PR 改了 spec 的「接口」一节（05）", r.run().out)

    def test_registered_architecture_paths_ask_for_the_overview_even_without_a_spec(self):
        cfg = {"architecture_paths": ["src/core/**"]}
        r = self.make({"src/core/a.ts": "export const a = 1;\n", "src/other.ts": "x\n"}, config=cfg)
        self.feat(r, {"src/other.ts": "y\n"})
        assert_none(self, r.run(), "docs-sync")
        self.feat(r, {"src/core/a.ts": "export const a = 2;\n"})
        self.assertIn("警 docs-sync docs/architecture/overview.md: 本 PR 改了 架构路径（src/core/a.ts），%s" % self.SYNC_OVERVIEW, r.run().out)
        self.feat(r, {self.OVERVIEW: "# overview\n"})
        assert_none(self, r.run(), "docs-sync")

    def test_registered_ops_paths_ask_for_the_runbook_and_only_the_runbook(self):
        cfg = {"ops_paths": ["deploy/**", ".env.example"]}
        r = self.make({"deploy/up.sh": "echo 1\n", ".env.example": "A=\n", self.OVERVIEW: "# overview\n"}, config=cfg)
        self.feat(r, {"deploy/up.sh": "echo 2\n", ".env.example": "A=\nB=\n", self.OVERVIEW: "# overview\n新的\n"})
        res = r.run()
        self.assertIn("警 docs-sync docs/ops/runbook.md: 本 PR 动了运维路径（.env.example、deploy/up.sh），%s" % self.SYNC_RUNBOOK, res.out)
        self.assertEqual(1, len(res.lines_of("docs-sync")), res.dump())
        self.feat(r, {self.RUNBOOK: "# 运维手册\n"})
        assert_none(self, r.run(), "docs-sync")

    def test_not_on_a_push_event_and_listed_in_the_review_pack(self):
        r = self.make({S05: READY, P05: plan_text(), self.OVERVIEW: "# overview\n"})
        self.feat(r, {S05: self.WITH_API})
        assert_none(self, r.run(env=PUSH_ENV), "docs-sync")
        pack = r.read(r.run("--review-pack").out.strip().splitlines()[-1])
        self.assertIn("- 警 docs-sync docs/architecture/overview.md: 本 PR 改了 spec 的「接口」一节（05），", pack)


class StatusTodo(PrCase):
    def spec(self, status, need, n, name):
        files = {}
        files["docs/architecture/%s-%s/spec.md" % (n, name)] = spec_text(title="%s · %s" % (n, name), status=status, header_extra=approved(quote="%s 改 ready" % n) if status != "draft" else "")
        files["docs/architecture/%s-%s/plan.md" % (n, name)] = plan_text(["- [x] 1. 做完"], need=need)
        return files

    def test_every_spec_with_something_for_the_owner_is_listed_whatever_its_status(self):
        files = {}
        files.update(self.spec("draft", "读一页，回「01 改 ready」", "01", "a"))
        files.update(self.spec("implemented", "无", "02", "b"))
        files.update(self.spec("implemented", "验收通过后给我一句", "03", "c"))
        files.update(self.spec("ready", "—", "04", "d"))
        out = self.make(files).run("--status").out
        self.assertIn("要你做的（2 条）：\n  - 01（draft）需要你：读一页，回「01 改 ready」\n  - 03（implemented）需要你：验收通过后给我一句\n", out)

    def test_nothing_to_do_prints_no_section(self):
        out = self.make(self.spec("implemented", "无", "02", "b")).run("--status").out
        self.assertNotIn("要你做的", out)

    def test_it_works_without_the_index_module_and_for_features_specs(self):
        files = {"docs/features/login/spec.md": spec_text(title="login", tier="lite — 小", status="draft"),
                 "docs/features/login/plan.md": plan_text(need="回「login 改 ready」")}
        out = self.make(files, tier="lite").run("--status").out
        self.assertIn("要你做的（1 条）：\n  - login（draft）需要你：回「login 改 ready」\n", out)

    def test_all_three_kinds_are_listed_in_order(self):
        files = self.spec("draft", "读一页", "01", "a")
        files["docs/architecture/master-reference.md"] = MASTER % "- 补 PIA · owner · 挡上线 · 06\n"
        out = self.make(files).run("--status").out
        self.assertIn("要你做的（2 条）：\n  - 01（draft）需要你：读一页\n  - 挡上线的「以后再说」：补 PIA · owner · 挡上线 · 06\n", out)


# ---- 评审之后还允许改的范围
MASTER_REF = "docs/architecture/master-reference.md"


class AfterReviewAllowed(PrCase):
    def reviewed(self, extra=None):
        files = {S05: READY, P05: plan_text(), SRC: SRC_JS, TST: TEST_JS, MASTER_REF: MASTER % "（暂无）"}
        files.update(extra or {})
        r = self.make(files)
        c1 = self.feat(r, {SRC: SRC_JS + "// 实现\n", P05: PLAN_DONE}, "feat: 实现")
        self.feat(r, {L05: review_text(c1[:7])}, "docs: 评审记录")
        return r, c1

    def accept(self, r, master=None, extra=None):
        files = {S05: IMPL, P05: PLAN_DONE.replace("[ ] 2.", "[x] 2."), MASTER_REF: master or MASTER % "（暂无）"}
        files.update(extra or {})
        for p, t in files.items():
            r.write(p, t)
        self.assertEqual(0, r.run("--index").code)
        return r.commit("docs: 验收")

    def test_the_acceptance_handoff_of_the_example_passes_review(self):
        r, c1 = self.reviewed()
        r.run("--index")
        r.commit("docs: 入口页")
        self.accept(r, master=(MASTER % "- 补文档 · agent · 下个月 · 05 plan").replace("| ready |", "| implemented |"))
        res = r.run()
        self.assertEqual([], res.lines_of("review"), res.dump())
        self.assertEqual(0, res.code, res.dump())

    def test_other_columns_new_rows_and_other_sections_of_the_master_reference_still_need_a_new_review(self):
        cases = [("一句话", (MASTER % "（暂无）").replace("同一张发票扫两次只算一次", "改了范围")),
                 ("关键决策", (MASTER % "（暂无）").replace("| 无 |", "| 多了一个决定 |")),
                 ("新增一行", (MASTER % "（暂无）").replace("| 5 | `05-demo`", "| 6 | `06-new` | 新阶段 | 待定 | 无 |\n| 5 | `05-demo`")),
                 ("别的小节", (MASTER % "（暂无）").replace("一句话：示例", "一句话：改了定位"))]
        for name, text in cases:
            with self.subTest(name=name):
                self.setUp()
                r, c1 = self.reviewed()
                r.write(MASTER_REF, text)
                r.commit("docs: 评审之后改总参考")
                self.assertIn("又改了 %s（只许改 log.md、plan.md、spec 页头的 Status / Approved、总参考的状态列和「以后再说」、重新生成的 docs/README.md）" % MASTER_REF,
                              r.run().out)

    def test_lite_later_file_is_always_allowed_but_other_docs_are_not(self):
        r, c1 = self.reviewed(extra={"docs/later.md": "# 以后再说\n", "docs/architecture/overview.md": "# overview\n"})
        r.write("docs/later.md", "# 以后再说\n- 补文档 · agent · 下个月 · 05 plan\n")
        r.commit("docs: 记一条")
        assert_none(self, r.run(), "review")
        r.write("docs/architecture/overview.md", "# overview\n评审之后偷偷改的\n")
        r.commit("docs: 偷偷改")
        self.assertIn("又改了 docs/architecture/overview.md", r.run().out)

    def test_a_hand_written_readme_is_not_the_generated_index(self):
        r, c1 = self.reviewed(extra={"docs/README.md": "手写的入口页\n"})
        r.write("docs/README.md", "手写的入口页，评审之后又改\n")
        r.commit("docs: 改 README")
        self.assertIn("又改了 docs/README.md", r.run().out)

    def test_regenerating_the_index_after_review_is_allowed_but_a_generated_header_with_a_hand_written_start_is_not(self):
        r, c1 = self.reviewed()
        r.run("--index")
        r.commit("docs: 入口页")
        r.write("docs/README.md", "手写开头\n" + r.read("docs/README.md"))
        r.commit("docs: 把生成的页头顶下去")
        self.assertIn("又改了 docs/README.md", r.run().out)

    def test_master_reference_normalizer(self):
        core = load_module().master_ref_core
        a = MASTER % "（暂无）"
        self.assertEqual(core(a), core(a.replace("| ready |", "| implemented |")))
        self.assertEqual(core(a), core(a.replace("（暂无）", "- 新加的 · 谁 · 挡上线 · 出处\n- 又一条 · 谁 · 何时 · 出处")))
        self.assertNotEqual(core(a), core(a.replace("| 无 |", "| 有 |")))
        self.assertNotEqual(core(a), core(a.replace("## 阶段表", "## 阶段总表")))
        two = a + "\n## 另一张\n\n| 名 | 状态 |\n|---|---|\n| x | 开 |\n"
        self.assertEqual(core(two), core(two.replace("| x | 开 |", "| x | 关 |")))
        self.assertNotEqual(core(two), core(two.replace("| x | 开 |", "| y | 开 |")))
        plain = "# 总参考\n\n| 阶段 | 目录 |\n|---|---|\n| 5 | a |\n"
        self.assertNotEqual(core(plain), core(plain.replace("| 5 | a |", "| 5 | b |")))


if __name__ == "__main__":
    unittest.main()
