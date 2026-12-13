"""七处后续修正（别的 agent 搭示例时发现的）。每处一组字面量断言；这些测试在修之前都是红的。"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import FIXTURES, ROOT, SCRIPT, Repo, RepoCase, approved, core_block, load_module, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
S04 = "docs/architecture/04-sandbox/spec.md"
P04 = "docs/architecture/04-sandbox/plan.md"

TODO_MSG = "不建 tasks.md / TODO.md；待办只放 plan.md（要放行就加进 config 的 todo_allow）"
LINEREF_MSG = "第 # 行有行号引用「%s」；引用文档写节名，引用代码写路径 + 函数名"


def fixture(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return f.read()


def inproc(repo, argv, patches=None, stdin=None):
    m = load_module()
    old_cwd = os.getcwd()
    os.chdir(repo.dir)
    out, err = io.StringIO(), io.StringIO()
    saved = dict((k, getattr(m, k)) for k in (patches or {}))
    try:
        for k, v in (patches or {}).items():
            setattr(m, k, v)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = m.main(argv)
    finally:
        for k, v in saved.items():
            setattr(m, k, v)
        os.chdir(old_cwd)
    return code, out.getvalue(), err.getvalue()


# ---------------------------------------------------------------- 1. known 按条匹配
class KnownPerFinding(RepoCase):
    def spec_branch(self, extra_lines):
        self.repo.write(S05, spec_text())
        self.repo.commit("base")
        self.repo.branch("feat")
        self.repo.write(S05, spec_text() + "\n" + extra_lines + "\n")
        self.repo.commit("work")

    def test_normalize_message_strips_numbers_and_commit_ids(self):
        n = load_module().norm_msg
        self.assertEqual("第 # 行有行号引用「spec.md:#」；x", n("第 12 行有行号引用「spec.md:47」；x"))
        self.assertEqual("共 # 行，超过上限 # 行", n("共 210 行，超过上限 200 行"))
        self.assertEqual("审过 <sha> 之后 <sha>", n("审过 a1b2c3d 之后 e4f5a6b7c8d9"))
        self.assertEqual("deadbeef 不算", n("deadbeef 不算"), "全是字母的词不当提交号")
        self.assertEqual("a b", n("a    b"), "连续空白并成一个")
        self.assertEqual(n(n("第 12 行 a1b2c3d")), n("第 12 行 a1b2c3d"), "再归一一次不变")

    def test_entry_with_message_suppresses_only_that_finding(self):
        self.repo.write(".sdd/config.json", json.dumps({"known": [{"check": "line-refs", "file": S05, "message": LINEREF_MSG % "spec.md:#"}]}))
        self.spec_branch("见 spec.md:47\n再见 plan.md:9")
        res = self.repo.run()
        self.assertEqual(1, len(res.lines_of("line-refs")), res.dump())
        self.assertIn("「plan.md:9」", res.lines_of("line-refs")[0])
        self.assertIn("已知不合规 1 条已跳过", res.out)

    def test_entry_message_is_matched_after_normalizing_both_sides(self):
        # 手写 known 时消息里带着具体数字也行
        self.repo.write(".sdd/config.json", json.dumps({"known": [{"check": "line-refs", "file": S05,
                        "message": "第 99 行有行号引用「spec.md:1」；引用文档写节名，引用代码写路径 + 函数名"}]}))
        self.spec_branch("见 spec.md:47")
        self.assertEqual([], self.repo.run().lines_of("line-refs"))

    def test_entry_for_another_file_does_not_suppress(self):
        self.repo.write(".sdd/config.json", json.dumps({"known": [{"check": "line-refs", "file": "docs/other.md", "message": LINEREF_MSG % "spec.md:#"}]}))
        self.spec_branch("见 spec.md:47")
        self.assertEqual(1, len(self.repo.run().lines_of("line-refs")))

    def test_entry_without_message_is_a_wildcard_for_check_and_file(self):
        # 老版本 --save 写的 {check, file}：整个 check+file 都放过（向后兼容）
        self.repo.write(".sdd/config.json", json.dumps({"known": [{"check": "line-refs", "file": S05}]}))
        self.spec_branch("见 spec.md:47\n再见 plan.md:9")
        res = self.repo.run()
        self.assertEqual([], res.lines_of("line-refs"))
        self.assertIn("已知不合规 2 条已跳过", res.out)

    def test_save_records_only_blocking_findings_with_normalized_messages(self):
        self.repo.write("TODO.md", "- x\n")
        self.repo.write("docs/long.md", "# 长\n" + "很长的一段。" * 120 + "\n")
        self.repo.commit("legacy")
        res = self.repo.run("--all", "--report", "--save")
        self.assertEqual(0, res.code, res.dump())
        self.assertTrue(res.warns(), "有警告，但不该被记下来")
        cfg = json.loads(self.repo.read(".sdd/config.json"))
        self.assertEqual([{"check": "todo-files", "file": "TODO.md", "message": TODO_MSG}], cfg["known"])

    def test_save_keeps_old_entries_and_does_not_duplicate(self):
        self.repo.write(".sdd/config.json", json.dumps({"known": [{"check": "status", "file": "docs/old/spec.md"}]}))
        self.repo.write("TODO.md", "- x\n")
        self.repo.commit("legacy")
        self.repo.run("--all", "--report", "--save")
        self.repo.run("--all", "--report", "--save")
        known = json.loads(self.repo.read(".sdd/config.json"))["known"]
        self.assertEqual([{"check": "status", "file": "docs/old/spec.md"},
                          {"check": "todo-files", "file": "TODO.md", "message": TODO_MSG}], known)

    def test_after_save_old_findings_are_known_but_a_new_one_in_the_same_file_still_blocks(self):
        self.repo.write(S05, spec_text() + "\n老引用 spec.md:47\n")
        self.repo.commit("legacy")
        self.repo.run("--all", "--report", "--save")
        self.repo.commit("adopt")
        self.repo.branch("feat")
        self.repo.write(S05, spec_text() + "\n老引用 spec.md:47\n新引用 plan.md:9\n")
        self.repo.commit("new ref")
        res = self.repo.run()
        self.assertEqual(1, len(res.lines_of("line-refs")), res.dump())
        self.assertIn("「plan.md:9」", res.lines_of("line-refs")[0])


# ---------------------------------------------------------------- 2/3/4. trace 的报告路径
class TraceReports(RepoCase):
    SPEC10 = spec_text(title="04 · 沙箱", status="ready", header_extra=approved(quote="04 改 ready"),
                       body="\n## 验收标准\n" + "".join("%d. 条目\n" % i for i in range(1, 11)))

    def project(self, config, files):
        r = self.new_repo(config=config)
        files = dict(files)
        files.setdefault(S04, self.SPEC10)
        files.setdefault(P04, plan_text())
        for p, t in files.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P04, plan_text(["- [x] 1. a", "- [ ] 2. owner 验收 → 改 Status"]))
        r.commit("work")
        return r

    def test_configured_report_missing_says_so_and_not_unconfigured(self):
        r = self.project({"test_reports": {"test": "reports/none.json"}}, {"src/a.test.ts": "it('04 验收 1: a', () => {});\n"})
        res = r.run()
        self.assertIn("警 trace reports/none.json: 配置的测试报告在 reports/none.json 找不到", res.out)
        self.assertNotIn("没配 test_reports", res.out)

    def test_configured_report_unreadable_says_so_and_not_unconfigured(self):
        r = self.project({"test_reports": {"test": "reports/bad.json"}}, {"src/a.test.ts": "it('04 验收 1: a', () => {});\n", "reports/bad.json": "{not json"})
        res = r.run()
        self.assertIn("警 trace reports/bad.json: 配置的测试报告 reports/bad.json 读不了或读不懂", res.out)
        self.assertNotIn("没配 test_reports", res.out)

    def test_no_test_reports_key_still_says_not_configured(self):
        r = self.project({}, {"src/a.test.ts": "it('04 验收 1: a', () => {});\n"})
        self.assertIn("没配 test_reports", r.run().out)

    def test_absolute_report_path_inside_repo_becomes_relative(self):
        r = self.new_repo(config={"test_reports": {"test": "reports/vitest.json"}})
        abs_test = os.path.join(r.dir, "src", "inv.test.ts")  # 仓库根的未解析路径（macOS 的 /tmp 是软链）
        report = {"testResults": [{"name": abs_test, "status": "passed", "assertionResults": [
            {"fullName": "04 验收 9: x", "title": "04 验收 9: x", "ancestorTitles": [], "status": "skipped", "failureMessages": []}]}]}
        for p, t in {S04: self.SPEC10, P04: plan_text(), "src/inv.test.ts": "it('04 验收 9: x', () => {});\n",
                     "reports/vitest.json": json.dumps(report)}.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        r.write(P04, plan_text(["- [x] 1. a"]))
        r.commit("work")
        res = r.run()
        self.assertIn("拦 trace src/inv.test.ts: 04 验收 9 点名的用例没有一条通过", res.out)

    def test_foreign_absolute_path_matches_a_tracked_file_by_suffix(self):
        # 报告是别处（比如 CI 机器）生成的，路径是 /work/src/sample.test.ts；仓库里有 src/sample.test.ts
        r = self.project({"test_reports": {"test": "reports/vitest.json"}},
                         {"src/sample.test.ts": "it('04 验收 9: x', () => {});\n", "reports/vitest.json": fixture("vitest-report.json")})
        res = r.run()
        self.assertIn("拦 trace src/sample.test.ts: 04 验收 9 点名的用例没有一条通过", res.out)

    def test_foreign_absolute_path_with_no_tracked_match_falls_back_to_the_report_path(self):
        r = self.project({"test_reports": {"test": "reports/vitest.json"}}, {"reports/vitest.json": fixture("vitest-report.json")})
        res = r.run()
        self.assertIn("拦 trace reports/vitest.json: 04 验收 9 点名的用例没有一条通过", res.out)

    def test_playwright_relative_file_matches_tracked_file_by_suffix(self):
        spec = spec_text(status="ready", header_extra=approved(), body="\n## 验收标准\n3. c\n4. d\n5. e\n")
        r = self.project({"test_reports": {"test:e2e": "reports/pw.json"}},
                         {S05: spec, P05: plan_text(), "e2e/sample.spec.mjs": "test('05 验收 5: x', () => {});\n",
                          "reports/pw.json": fixture("playwright-report.json")})
        r.write(P05, plan_text(["- [x] 1. a"]))
        r.commit("more")
        res = r.run()
        self.assertIn("拦 trace e2e/sample.spec.mjs: 05 验收 5 点名的用例没有一条通过", res.out)

    def test_no_finding_ever_carries_an_absolute_file(self):
        r = self.project({"test_reports": {"test": "reports/vitest.json", "test:e2e": "reports/missing.json"}},
                         {"reports/vitest.json": fixture("vitest-report.json"), "src/sample.test.ts": "it('04 验收 9: x', () => {});\n"})
        r.write("TODO.md", "- x\n")
        r.commit("todo")
        for args in ([], ["--all", "--report", "--tier", "standard"]):
            res = r.run(*args)
            self.assertTrue(res.findings)
            for line in res.findings:
                self.assertFalse(line.split(" ", 2)[2].startswith("/"), line)

    def test_central_guard_makes_absolute_in_repo_files_relative(self):
        r = self.new_repo()
        m = load_module()
        ctx = m.Ctx(os.path.realpath(r.dir), {}, None)
        ctx.add("shape", os.path.join(os.path.realpath(r.dir), "docs", "a.md"), "x", level="warn")
        ctx.add("shape", "/elsewhere/b.md", "y", level="warn")
        self.assertEqual(["docs/a.md", "/elsewhere/b.md"], [f.file for f in ctx.findings])

    def test_missing_from_report_only_warns(self):
        # 第 4 条：用例没出现在报告里，只警不拦
        report = {"testResults": [{"name": "/w/src/a.test.ts", "status": "passed", "assertionResults": [
            {"fullName": "04 验收 2: b", "title": "04 验收 2: b", "ancestorTitles": [], "status": "passed", "failureMessages": []}]}]}
        r = self.project({"test_reports": {"test": "reports/vitest.json"}},
                         {"reports/vitest.json": json.dumps(report), "src/a.test.ts": "it('04 验收 1: a', () => {});\nit('04 验收 2: b', () => {});\n"})
        res = r.run()
        self.assertIn("警 trace src/a.test.ts: 04 验收 1 有用例点名，但测试报告里找不到它（没跑？）", res.out)
        self.assertFalse(res.has("拦", "trace", "04 验收 1 "), res.dump())

    def test_comment_in_chk_trace_no_longer_claims_missing_cases_block(self):
        with open(SCRIPT, encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("或没出现在报告里）：拦", src)
        self.assertIn("缺席只警，全是失败的归测试 job 去拦", src)


# ---------------------------------------------------------------- 5. limits
class Limits(RepoCase):
    def run_with(self, limits, tier="standard", files=None, branch_files=None):
        r = self.new_repo(tier=tier, config={"limits": limits})
        for p, t in (files or {}).items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        for p, t in (branch_files or {}).items():
            r.write(p, t)
        r.commit("work")
        return r.run()

    def test_every_key_accepts_a_plain_number(self):
        spec = spec_text() + "\n" + "长" * 80 + "\n"
        res = self.run_with({"spec_chars": 100, "line_chars": 50, "intro_lines": 3, "plan_chars": 40, "agents_lines": 5, "agents_bytes": 60},
                            branch_files={S05: spec, P05: plan_text(), "AGENTS.md": self.agents()})
        for expect in ("上限 100", "超过 50 字符", "有 9 行，超过 3 行", "上限 40", "上限 5 行", "上限 60 字节"):
            self.assertTrue(any(expect in l for l in res.lines_of("shape")), "%s\n%s" % (expect, res.dump()))
        self.assertEqual(0, res.code, res.dump())

    def agents(self):
        return "# P\n\n" + core_block("standard") + "\n".join("- 行 %d" % i for i in range(10)) + "\n"

    def test_every_key_accepts_a_per_tier_object(self):
        per = lambda n: {"lite": n + 1, "standard": n, "heavy": n + 2}
        spec = spec_text() + "\n" + "长" * 80 + "\n"
        res = self.run_with({"spec_chars": per(100), "line_chars": per(50), "intro_lines": per(3), "plan_chars": per(40),
                             "agents_lines": per(5), "agents_bytes": per(60)},
                            branch_files={S05: spec, P05: plan_text(), "AGENTS.md": self.agents()})
        for expect in ("上限 100", "超过 50 字符", "有 9 行，超过 3 行", "上限 40", "上限 5 行", "上限 60 字节"):
            self.assertTrue(any(expect in l for l in res.lines_of("shape")), "%s\n%s" % (expect, res.dump()))

    def test_per_tier_object_missing_this_tier_falls_back_to_the_default_without_crashing(self):
        keys = {"spec_chars": {"heavy": 10}, "plan_chars": {"heavy": 10}, "agents_lines": {"heavy": 1}, "agents_bytes": {"heavy": 1},
                "line_chars": {"heavy": 10}, "intro_lines": {"heavy": 1}}
        res = self.run_with(keys, branch_files={S05: spec_text() + "\n" + "长" * 80 + "\n", P05: plan_text(), "AGENTS.md": self.agents()})
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual([], res.lines_of("shape"), "用默认值，这些都没超")

    def test_non_number_values_fall_back_to_the_default(self):
        res = self.run_with({"spec_chars": "oops", "line_chars": None, "intro_lines": [1], "plan_chars": True, "agents_lines": "x", "agents_bytes": {}},
                            branch_files={S05: spec_text(), P05: plan_text(), "AGENTS.md": self.agents()})
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual([], res.lines_of("shape"))

    def test_intro_lines_uses_the_spec_tier(self):
        # 项目是 standard，这份 spec 写 heavy：只给 heavy 配的上限要生效
        body = "\n## 给你看的一页\n" + "\n".join("说明 %d" % i for i in range(6)) + "\n\n## 验收标准\n1. a\n"
        res = self.run_with({"intro_lines": {"heavy": 3}}, branch_files={S05: spec_text(tier="heavy — x", body=body)})
        self.assertTrue(res.has("警", "shape", "「给你看的一页」有 7 行，超过 3 行"), res.dump())


# ---------------------------------------------------------------- 6. --measure 的占位判断
class MeasurePlaceholder(RepoCase):
    def measure(self, test_cmd):
        r = self.new_repo(config={"gates": {"format:check": "true", "lint": "true", "typecheck": "true", "test": test_cmd}})
        res = r.run("--measure")
        return res, json.loads(res.out[res.out.index("{"):])

    def only_gates(self, cmds):
        r = self.new_repo(config={"gates": cmds})
        res = r.run("--measure")
        return res

    def test_todo_line_among_other_output_still_counts_as_placeholder(self):
        cmd = "printf 'warning: tool is deprecated\\nTODO: oxlint\\n'"
        res = self.only_gates({"format:check": cmd, "lint": cmd, "typecheck": cmd, "test": cmd})
        self.assertIn("门禁还是占位输出", res.out)
        self.assertEqual(4, res.out.count("占位输出（没接真实工具）"), res.out)

    def test_indented_todo_line_counts(self):
        cmd = "printf '  TODO: pytest\\n'"
        res = self.only_gates({"format:check": cmd, "lint": cmd, "typecheck": cmd, "test": cmd})
        self.assertIn("门禁还是占位输出", res.out)

    def test_lowercase_todo_is_not_a_placeholder(self):
        cmd = "echo 'todo: later'"
        res = self.only_gates({"format:check": cmd, "lint": cmd, "typecheck": cmd, "test": cmd})
        self.assertNotIn("占位输出", res.out)

    def test_todo_in_the_middle_of_a_line_is_not_a_placeholder(self):
        cmd = "echo 'see the TODO: list'"
        res = self.only_gates({"format:check": cmd, "lint": cmd, "typecheck": cmd, "test": cmd})
        self.assertNotIn("占位输出", res.out)

    def test_failing_gate_with_a_todo_line_is_not_a_placeholder(self):
        cmd = "echo 'TODO: x'; exit 1"
        res = self.only_gates({"format:check": cmd, "lint": "true", "typecheck": "true", "test": "true"})
        self.assertIn("没过（退出码 1）", res.out)
        first = [l for l in res.out.splitlines() if l.strip().startswith("format:check")][0]
        self.assertNotIn("占位", first)


# ---------------------------------------------------------------- 7. --stamp 保留换行、不碰 skill 里的脚本
class StampLineEndings(RepoCase):
    CORE_CRLF = "# P\r\n\r\n<!-- sdd:core v={{sdd:version}} tier={{sdd:tier}} hash={{sdd:hash}} -->\r\n## 规格驱动开发（sdd 核心）\r\n1. 两个文件：测试用核心块。\r\n<!-- /sdd:core -->\r\n"
    PROC_CRLF = ("# 规格驱动开发（SDD）\r\n\r\n<!-- sdd:process v={{sdd:version}} tier={{sdd:tier}} modules={{sdd:modules}} hash={{sdd:hash}} -->\r\n"
                 "内容一\r\n内容二\r\n<!-- /sdd:process -->\r\n\r\n## 本项目补充\r\n（暂无）\r\n")

    def install(self, repo, crlf=False):
        os.makedirs(repo.path(".sdd"), exist_ok=True)
        with open(SCRIPT, "rb") as f:
            data = f.read()
        if crlf:
            data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        with open(repo.path(".sdd/spec-check.py"), "wb") as f:
            f.write(data)

    def stamp(self, script, repo, *extra):
        p = subprocess.run([sys.executable, script, "--stamp"] + list(extra), cwd=repo.dir, env=repo.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")

    def raw(self, repo, rel):
        with open(repo.path(rel), "rb") as f:
            return f.read()

    def test_crlf_files_stay_crlf_and_hash_ignores_line_endings(self):
        r = self.new_repo(marker=False)
        self.install(r)
        r.write("AGENTS.md", self.CORE_CRLF)
        r.write("docs/spec-driven-dev.md", self.PROC_CRLF)
        code, out, err = self.stamp(r.path(".sdd/spec-check.py"), r, "--tier", "standard")
        self.assertEqual(0, code, out + err)
        for rel in ("AGENTS.md", "docs/spec-driven-dev.md"):
            data = self.raw(r, rel)
            self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), "%s 里出现了裸 LF" % rel)
        self.assertIn(b"<!-- sdd:core v=2.14.0 tier=standard hash=2bbb65a80f1b -->\r\n", self.raw(r, "AGENTS.md"))
        self.assertIn(b"<!-- sdd:process v=2.14.0 tier=standard modules=roadmap,architecture,index,decisions hash=70c2d95d06ca -->\r\n",
                      self.raw(r, "docs/spec-driven-dev.md"))

    def test_lf_files_stay_lf(self):
        r = self.new_repo(marker=False)
        self.install(r)
        r.write("AGENTS.md", self.CORE_CRLF.replace("\r\n", "\n"))
        code, out, err = self.stamp(r.path(".sdd/spec-check.py"), r, "--tier", "lite")
        self.assertEqual(0, code, out + err)
        self.assertNotIn(b"\r", self.raw(r, "AGENTS.md"))

    def test_file_without_trailing_newline_is_not_given_one(self):
        r = self.new_repo(marker=False)
        self.install(r)
        r.write("AGENTS.md", self.CORE_CRLF.rstrip("\r\n"))
        self.stamp(r.path(".sdd/spec-check.py"), r, "--tier", "lite")
        self.assertTrue(self.raw(r, "AGENTS.md").endswith(b"<!-- /sdd:core -->"))

    def test_installed_crlf_script_keeps_crlf_on_its_own_line_2(self):
        r = self.new_repo()
        self.install(r, crlf=True)
        data = self.raw(r, ".sdd/spec-check.py")
        lines = data.split(b"\r\n")
        lines[1] = b"# sdd:spec-check v=2.0.0 hash=ffffffffffff"
        with open(r.path(".sdd/spec-check.py"), "wb") as f:
            f.write(b"\r\n".join(lines))
        code, out, err = self.stamp(r.path(".sdd/spec-check.py"), r)
        self.assertEqual(0, code, out + err)
        after = self.raw(r, ".sdd/spec-check.py")
        self.assertEqual(after.count(b"\n"), after.count(b"\r\n"))
        self.assertRegex(after.split(b"\r\n")[1].decode(), r"^# sdd:spec-check v=2\.14\.0 hash=[0-9a-f]{12}$")
        self.assertNotIn(b"ffffffffffff", after.split(b"\r\n")[1])
        p = subprocess.run([sys.executable, r.path(".sdd/spec-check.py"), "--fingerprint"], cwd=r.dir, env=r.env, stdout=subprocess.PIPE)
        self.assertIn("spec-check .sdd/spec-check.py: clean", p.stdout.decode())

    def test_script_outside_the_project_root_is_never_rewritten(self):
        r = self.new_repo(marker=False)
        r.write("AGENTS.md", self.CORE_CRLF.replace("\r\n", "\n"))
        skill = tempfile.mkdtemp(prefix="sddskill-")
        self.addCleanup(shutil.rmtree, skill, True)
        os.makedirs(os.path.join(skill, "scripts"))
        script = os.path.join(skill, "scripts", "spec-check.py")
        with open(SCRIPT, encoding="utf-8") as f:
            lines = f.read().split("\n")
        lines[1] = "# sdd:spec-check v=2.0.0 hash=ffffffffffff"
        with open(script, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        with open(script, "rb") as f:
            before = f.read()
        code, out, err = self.stamp(script, r, "--tier", "standard")
        self.assertEqual(0, code, out + err)
        with open(script, "rb") as f:
            self.assertEqual(before, f.read(), "skill 里的脚本一个字节都不能动")
        self.assertIn("<!-- sdd:core v=2.14.0 tier=standard hash=2bbb65a80f1b -->", r.read("AGENTS.md"), "项目里的核心块照常盖章")
        self.assertNotIn("spec-check: ", out)

    def test_script_inside_the_project_root_is_still_stamped(self):
        r = self.new_repo()
        self.install(r)
        lines = self.raw(r, ".sdd/spec-check.py").decode("utf-8").split("\n")
        lines[1] = "# sdd:spec-check v=2.0.0 hash=ffffffffffff"
        r.write(".sdd/spec-check.py", "\n".join(lines))
        code, out, err = self.stamp(r.path(".sdd/spec-check.py"), r)
        self.assertEqual(0, code, out + err)
        self.assertNotIn("ffffffffffff", r.read(".sdd/spec-check.py").split("\n")[1])
        self.assertIn("spec-check: # sdd:spec-check v=2.14.0 hash=", out)


# ---------------------------------------------------------------- 脚本自己出错时的退出码（原来靠坏 config 触发，现在改成打桩）
class InternalErrors(RepoCase):
    def boom(self, *a, **k):
        raise RuntimeError("故意弄坏")

    def test_unexpected_exception_exits_2_not_1(self):
        self.repo.branch("feat")
        self.repo.write("README.md", "x\n")
        self.repo.commit("x")
        code, out, err = inproc(self.repo, [], patches={"run_checks": self.boom})
        self.assertEqual(2, code)
        self.assertIn("spec-check 内部错误（脚本的毛病，不是你的文档有问题）：RuntimeError: 故意弄坏", err)

    def test_unexpected_exception_in_handoff_never_blocks_stopping(self):
        code, out, err = inproc(self.repo, ["--handoff"], patches={"handoff_messages": self.boom})
        self.assertEqual(0, code)
        self.assertIn("spec-check --handoff：内部错误（RuntimeError: 故意弄坏），跳过，不拦停下", out)


if __name__ == "__main__":
    unittest.main()
